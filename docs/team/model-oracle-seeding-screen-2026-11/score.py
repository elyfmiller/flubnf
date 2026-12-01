"""The seeding screen: every arm's capped quantiles, the scored state cells,
the report and the rule (PREREG.txt beside this file).

    score.py build  <out> --data S|P   capped hub quantiles per week (no truth)
    score.py score  <out> --data S|P   the scored state cells (frozen prereg)
    score.py report <out>              the tables, the bootstrap, the rule

<out>/<data>/<arm>/replay/<season>/ are the replays (replay.py). On P, the
arm L is the weight screen's replays (WEIGHT_RUN) once the identity check
passed (check.py). FLUBNF_HUB is read at import, so build and score run
once per data set with that data set's hub: P the clone at 09c96ec8, S the
worktree (its target-data file at the reading's commit is S's truth).

A week's arm: the replay's stored member (the Oracle step at w 0.25, k 0.7,
then the output floor), the hub rows by app.core.submit.quantile_rows, then
the live cap (flubnf.tailcap.cap_rows, shrink, 10x the larger level), as
the weight screen's score.py does (capped_q, obs_by_fips are its own).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "model-oracle-weight-screen-2026-11"))
import score as WS  # noqa: E402

ARMS = ("L", "U", "A10", "A26", "S70", "S95")
DATA = {"S": ("2026-27",), "P": ("2023-24", "2024-25", "2025-26")}
HUB_AT = {"P": "09c96ec8", "S": None}          # S: the reading's commit
WEIGHT_RUN = Path(os.environ["USERPROFILE"]) / "flubnf-model-research" / \
    "oracle-weight-screen-2026-11" / "run"
SEED = 20261129
SETTLE_DAYS = 14        # S: a cell's target week at least two weeks before the truth's last


def root_of(out: Path, data: str, arm: str, season: str) -> Path:
    if data == "P" and arm == "L":
        return WEIGHT_RUN / "replay" / season
    return out / data / arm / "replay" / season


def stored_weeks(out: Path, data: str, arm: str, season: str) -> list:
    from app.core import retro_store as RS
    if data == "P" and arm == "L":
        weeks = WS.weeks_of(WEIGHT_RUN, season)
    else:
        lj = out / data / arm / f"{season}.launch.json"
        rec = json.loads(lj.read_text(encoding="utf-8")) if lj.is_file() else {}
        # a replay still running is left out whole, so no arm is read half done
        weeks = rec.get("weeks", []) if rec.get("end_utc") else []
    r = root_of(out, data, arm, season)
    return [w for w in weeks if RS.week_done(r, w)]


def hub_head() -> str:
    import subprocess
    from flubnf import settings as S
    return subprocess.run(["git", "-C", str(S.HUB), "rev-parse", "--short=8", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def check_hub(data: str) -> str:
    head = hub_head()
    if HUB_AT[data] and head != HUB_AT[data]:
        sys.exit(f"FLUBNF_HUB is at {head}, not {HUB_AT[data]} for {data}")
    return head


def build(out: Path, data: str) -> None:
    from app.core import retro_store as RS
    from app.core.oracle import name_to_fips
    from flubnf import tailcap as TC
    print(f"{data}: hub {check_hub(data)}", flush=True)
    n2f = name_to_fips()
    for arm in ARMS:
        for season in DATA[data]:
            for asof in stored_weeks(out, data, arm, season):
                fp = out / "arms" / data / arm / season / f"{asof}.json.gz"
                if fp.is_file():
                    continue
                member = RS.read_week_samples(root_of(out, data, arm, season), asof)["pf"]
                obs = WS.obs_by_fips(asof)
                lims = {f: TC.limit_for(WS.CAP_N, v, level=WS.CAP_LEVEL) for f, v in obs.items()}
                q = WS.capped_q(member, asof, n2f, lims)
                fp.parent.mkdir(parents=True, exist_ok=True)
                tmp = fp.with_name(fp.name + ".tmp")
                with gzip.open(tmp, "wt", encoding="utf-8") as fh:
                    json.dump(q, fh)
                tmp.replace(fp)
                print(f"{data} {arm} {season} {asof}: {len(q)} locations", flush=True)


def frozen() -> None:
    p, h = HERE / "PREREG.txt", HERE / "PREREG.txt.sha256"
    if not (p.is_file() and h.is_file()):
        sys.exit("no frozen pre-registration (PREREG.txt and its sha256): nothing scored")
    want = h.read_text().split()[0]
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != want:
        sys.exit(f"PREREG.txt hashes to {got}, not {want}: nothing scored")


def score(out: Path, data: str) -> None:
    frozen()
    from app.core import scoring
    head = check_hub(data)
    truth, n2f = scoring.load_truth()
    assert scoring.TRUTH_SOURCE == "settled", scoring.TRUTH_SOURCE
    last = max(t for (_f, t) in truth)
    parts = []
    for arm in ARMS:
        for season in DATA[data]:
            for fp in sorted((out / "arms" / data / arm / season).glob("*.json.gz")):
                asof = fp.name[:10]
                q = json.load(gzip.open(fp, "rt", encoding="utf-8"))
                df = scoring.score_quantiles(q, asof, n2f, truth)
                if df.empty:
                    continue
                df = df[df.fips != "US"].copy()
                df["arm"], df["season"], df["asof"] = arm, season, asof
                parts.append(df)
    C = pd.concat(parts, ignore_index=True)
    C["target"] = [(date.fromisoformat(a) + timedelta(days=7 * (int(h) + 1))).isoformat()
                   for a, h in zip(C["asof"], C["horizon"])]
    if data == "S":
        cut = (pd.Timestamp(last) - pd.Timedelta(days=SETTLE_DAYS)).date().isoformat()
        C = C[C["target"] <= cut].copy()
    (out / "cells").mkdir(exist_ok=True)
    C.to_csv(out / "cells" / f"{data}.csv.gz", index=False)
    meta = {"data": data, "hub": head, "truth_last_week": str(pd.Timestamp(last).date()),
            "cells_per_arm": {a: int((C.arm == a).sum()) for a in ARMS}}
    (out / "cells" / f"{data}.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(meta))


# ---- the report and the rule ---------------------------------------------------
rel, lrel = WS.rel, WS.lrel


def common(A: pd.DataFrame, B: pd.DataFrame) -> tuple:
    key = ["season", "asof", "fips", "horizon"]
    k = A[key].merge(B[key], on=key)
    return A.merge(k, on=key), B.merge(k, on=key)


def boot(A: pd.DataFrame, B: pd.DataFrame, col: str, base: str, seasons, R: int = 2000) -> tuple:
    """A less B in pooled relWIS on `col` over `base`, on their common
    cells; the week-cluster bootstrap stratified by season (percentile 95%)."""
    key = ["season", "asof", "fips", "horizon"]
    M = A[key + [col, base]].merge(B[key + [col]], on=key, suffixes=("_a", "_b"))
    W = M.groupby(["season", "asof"]).agg(a=(f"{col}_a", "sum"), b=(f"{col}_b", "sum"),
                                         base=(base, "sum")).reset_index()
    est = (W.a.sum() - W.b.sum()) / W.base.sum()
    rng = np.random.default_rng(SEED)
    G = [W[W.season == s][["a", "b", "base"]].to_numpy() for s in seasons if (W.season == s).any()]
    bs = []
    for _ in range(R):
        P = np.vstack([x[rng.integers(0, len(x), len(x))] for x in G])
        bs.append((P[:, 0].sum() - P[:, 1].sum()) / P[:, 2].sum())
    return est, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def table(C: pd.DataFrame, seasons) -> pd.DataFrame:
    return pd.DataFrame({a: {"relWIS": rel(d), "log": lrel(d), "cov50": d.cov50.mean(),
                             "cov95": d.cov95.mean(), "cells": len(d),
                             **{s: rel(d[d.season == s]) for s in seasons}}
                         for a in ARMS if len(d := C[C.arm == a])}).T


def report(out: Path) -> None:
    frozen()
    got = {}
    for data in ("P", "S"):
        fp = out / "cells" / f"{data}.csv.gz"
        if not fp.is_file():
            print(f"{data}: no scored cells yet")
            continue
        C = pd.read_csv(fp, dtype={"fips": str})
        C["B"] = C["asof"].map(WS.in_b)
        meta = json.loads((out / "cells" / f"{data}.json").read_text(encoding="utf-8"))
        print(f"\n{data}: hub {meta['hub']}, truth through {meta['truth_last_week']}, "
              f"cells per arm {meta['cells_per_arm']}")
        windows = {"A": C, "B": C[C.B], "early": C[~C.B]}
        for name, Cw in windows.items():
            if not len(Cw):
                continue
            print(f"\n{data}, window {name}, every arm (relWIS natural / log, coverage 50 / 95, by season):")
            print(table(Cw, DATA[data]).round(4).to_string())
            L = Cw[Cw.arm == "L"]
            print(f"\n{data}, window {name}: each arm less L, on common cells"
                  + (" (week-cluster bootstrap, 95%)" if data == "P" else " (point estimates)"))
            for arm in ARMS[1:]:
                A = Cw[Cw.arm == arm]
                if not len(A) or not len(L):
                    continue
                a, l = common(A, L)
                if data == "P":
                    e, lo, hi = boot(a, l, "wis", "base_wis", DATA[data])
                    el, llo, lhi = boot(a, l, "log_wis", "base_log_wis", DATA[data])
                    got[(data, name, arm)] = dict(e=e, hi=hi, el=el, lhi=lhi)
                    print(f"  {arm}: natural {e:+.4f} [{lo:+.4f}, {hi:+.4f}]; log {el:+.4f} "
                          f"[{llo:+.4f}, {lhi:+.4f}]; cov95 {a.cov95.mean():.3f} against "
                          f"{l.cov95.mean():.3f}; cells {len(a)}")
                else:
                    e, el = rel(a) - rel(l), lrel(a) - lrel(l)
                    got[(data, name, arm)] = dict(e=e, el=el)
                    print(f"  {arm}: natural {e:+.4f}; log {el:+.4f}; cov95 {a.cov95.mean():.3f} "
                          f"against {l.cov95.mean():.3f}; cells {len(a)}")
        print(f"\n{data}, by horizon, window A (relWIS):")
        print(pd.DataFrame({a: {h: rel(C[(C.arm == a) & (C.horizon == h)]) for h in (0, 1, 2, 3)}
                            for a in ARMS if (C.arm == a).any()}).T.round(4).to_string())
    print("\nTHE RULE (PREREG.txt): U replaces 0.18 when (a), (b) and (c) hold:")
    p, s = got.get(("P", "A", "U")), got.get(("S", "A", "U"))
    if p is None or s is None:
        print("  not read: U is not scored on both data sets yet")
        return
    t = {"(a) P, A: natural interval's upper end at or below +0.010": p["hi"] <= 0.010,
         "(b) P, A: log interval's upper end at or below +0.010": p["lhi"] <= 0.010,
         "(c) S, A: natural difference at or below +0.010": s["e"] <= 0.010}
    for k, v in t.items():
        print(f"  {k}: {'yes' if v else 'NO'}")
    print("  -> U PASSES: 0.124 replaces 0.18 from the next round (Ely decides)"
          if all(t.values()) else "  -> U fails: 0.18 stays")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "score", "report"])
    ap.add_argument("out")
    ap.add_argument("--data", choices=sorted(DATA))
    a = ap.parse_args()
    if a.cmd != "report" and not a.data:
        sys.exit("build and score take --data S or P")
    if a.cmd == "report":
        report(Path(a.out))
    else:
        {"build": build, "score": score}[a.cmd](Path(a.out), a.data)
