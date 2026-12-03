"""Tracks the Groundhog round by round and scores it as the truth comes in
(docs/team/model.md, Decided 2026-12-03). Three arms: the shipped Groundhog
(G) and two research settings from the base screen, the narrower size
kernel (K05, groundhog.kernel_sd 0.5) and the stage weight (L1,
groundhog.stage_sd 1). Nothing here changes a round's files.

    track.py <out_root> [--first 2026-11-14]

FLUBNF_HUB names a hub checkout at cdcepi main (track.ps1 moves it there).
For each round, reference date R from --first a week apart, whose data week
R - 7 the hub's target data reaches:

1. The forecasts, made once and then kept: each arm through
   app.core.groundhog.forecast_week (as the base screen's run_arm.py), on
   the vintage R - 7, then the round's tail cap on all four horizons
   together (output.tail_cap 10, tail_level larger, tail_mode shrink), as
   app/ui/pipeline.py applies it. So G is the round's Groundhog file before
   any row is left out. The vintage is the hub archive's file. When the
   archive lacks it (this week's, before the archive takes it on Wednesday
   evening; or a week the archive skipped, 2026-11-07), it is the newest
   target-data file in the hub's history that ends at R - 7, put in the
   archive folder for the run and taken out after; a later run compares it
   with the archive's file when that appears.
2. The identity check: the Groundhog file submitted for R, once the hub
   has merged it, against G, every row it holds.
3. The scores: every cell whose target week the current target data holds,
   by app.core.groundhog.score_week (the record's cell rule, against the
   FluSight-baseline), for each arm and for FluSight-ensemble, compared on
   the cells all four have. States and DC are pooled (not the US, not
   Puerto Rico); the US is shown alone.

Writes <out_root>/rounds/<R>/forecasts.csv.gz and meta.json, and remakes
<out_root>/cells.csv.gz, identity.csv and table.md on every run.
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ARMS = {"G": {}, "K05": {"groundhog.kernel_sd": 0.5},
        "L1": {"groundhog.stage_sd": 1.0}}
CAP_N, CAP_LEVEL, CAP_MODE = 10.0, "larger", "shrink"
SEASON, SEASON_START = "2026-27", "2026-08-01"
TEAM = "NAU_PyBNF-GroundHogCGR"
OBS_WEEKS = 15            # the observed weeks app/ui/pipeline.py gives the cap
NOT_POOLED = ("US", "72")
SOURCES = list(ARMS) + ["ensemble"]


def _git(path, *args) -> str:
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True,
                          text=True).stdout.strip()


def _commit(path) -> str:
    dirty = _git(path, "status", "--porcelain", "--untracked-files=no")
    return _git(path, "rev-parse", "--short=8", "HEAD") + ("+dirty" if dirty else "")


def _frame(path) -> pd.DataFrame:
    """A truth file as (date, location, value), for comparing two files."""
    d = pd.read_csv(path, dtype={"location": str})
    d["date"] = d["date"].astype(str).str[:10]
    return d[["date", "location", "value"]].sort_values(["date", "location"]).reset_index(drop=True)


def _vintage(hub: Path, asof: str):
    """(path, source, placed): the archive file for `asof`; else the newest
    target-data file in the hub's history that ends at `asof` (this week's
    before the archive has it, or a week the archive skipped), written into
    the archive folder for the run."""
    archive = hub / "auxiliary-data/target-data-archive" / f"target-hospital-admissions_{asof}.csv"
    if archive.is_file():
        return archive, "hub archive", False, ""
    rel = "target-data/target-hospital-admissions.csv"
    for sha in _git(hub, "log", "-12", "--format=%h", "--", rel).split():
        text = _git(hub, "show", f"{sha}:{rel}") + "\n"
        dates = pd.read_csv(io.StringIO(text), usecols=["date"])["date"].astype(str).str[:10]
        if dates.max() == asof:
            archive.write_bytes(text.encode("utf-8"))
            return archive, "hub target-data (not in the archive)", True, sha
        if dates.max() < asof:
            break
    return None, f"no archive file for {asof} and no target-data file ending then", False, ""


def make_round(R: str, out: Path, hub: Path) -> bool:
    """The arms' forecasts for round R, once. False when its vintage is not
    there yet."""
    from app.core import groundhog as gh, knobs as K
    from app.core.engines import analogue as eng
    from app.core.submit import rows_from_quantiles
    from flubnf import tailcap

    asof = str(date.fromisoformat(R) - timedelta(days=7))
    path, source, placed, vcommit = _vintage(hub, asof)
    if path is None:
        print(f"round {R}: {source}; not made", flush=True)
        return False
    t0 = time.time()
    try:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        v = pd.read_csv(path, dtype={"location": str})
        v["date"] = v["date"].astype(str).str[:10]
        v = v[v["date"] <= asof]
        obs = {f: [float(x) for x in g.sort_values("date").value.tail(OBS_WEEKS)
                   if pd.notna(x)]
               for f, g in v.groupby("location")}
        base = eng.aux_preset("flusurv")
        locations = gh.console_locations() + ["US"]
        n2f = gh._name2fips()
        level = tailcap.member_levels(CAP_LEVEL)["analogue"]
        rows, knobs_seen, capped_cells = [], {}, {}
        for arm, kn in ARMS.items():
            nd = K.non_default(K.parse(dict(kn), engine="analogue"))
            if nd != kn:
                sys.exit(f"{arm}: the knobs parse to {nd}, not {kn}")
            extra = K.write_extra(dict(nd), base(asof, 0, [asof]), retro=True)
            knobs_seen[arm] = extra.get(K.RECORD_KEY)
            q = gh.forecast_week(SEASON, asof, locations, extra)
            raw = [r for loc, hq in q.items()
                   for r in rows_from_quantiles(hq, n2f[loc], asof)]
            lim = {n2f[loc]: tailcap.limit_for(CAP_N, obs.get(n2f[loc], []), level=level)
                   for loc in q}
            capped, capped_cells[arm] = tailcap.cap_rows(raw, lim, mode=CAP_MODE)
            for r0, r1 in zip(raw, capped):
                rows.append({"arm": arm, "location": str(r0["location"]),
                             "horizon": int(r0["horizon"]),
                             "level": float(r0["output_type_id"]),
                             "uncapped": float(r0["value"]), "value": float(r1["value"])})
    finally:
        if placed:
            path.unlink()
    d = out / "rounds" / R
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(d / "forecasts.csv.gz", index=False,
                             compression={"method": "gzip", "mtime": 0})
    meta = {"round": R, "asof": asof, "vintage": source, "vintage_commit": vcommit,
            "vintage_sha256": sha,
            "hub_commit": _commit(hub), "code_commit": _commit(Path(__file__).parents[3]),
            "arms": ARMS, "knobs_recorded": knobs_seen,
            "cap": {"n": CAP_N, "level": CAP_LEVEL, "mode": CAP_MODE,
                    "observed_weeks": OBS_WEEKS, "blocks_changed": capped_cells},
            "locations": len(locations), "seconds": round(time.time() - t0, 1),
            "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (d / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(f"round {R}: made from {source} ({meta['seconds']:.0f} s)", flush=True)
    return True


def check_archive(R: str, out: Path, hub: Path) -> None:
    """A round made before the archive had its vintage: once the archive has
    it, compare the two and keep the answer in meta.json."""
    mp = out / "rounds" / R / "meta.json"
    meta = json.loads(mp.read_text(encoding="utf-8"))
    if meta["vintage"] == "hub archive" or "archive_matches" in meta:
        return
    rel = f"auxiliary-data/target-data-archive/target-hospital-admissions_{meta['asof']}.csv"
    archive = hub / rel
    if not archive.is_file() or _git(hub, "ls-files", rel) == "":
        return
    used = _git(hub, "show", f"{meta['vintage_commit']}:target-data/target-hospital-admissions.csv")
    meta["archive_matches"] = bool(_frame(io.StringIO(used + "\n")).equals(_frame(archive)))
    mp.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")


def _q(df: pd.DataFrame, f2n: dict) -> dict:
    q: dict = {}
    for r in df.itertuples(index=False):
        if r.location in f2n and 0 <= int(r.horizon) <= 3:
            q.setdefault(f2n[r.location], {}).setdefault(str(int(r.horizon)), {})[float(r.level)] = float(r.value)
    return q


def _hub_file(hub: Path, model: str, R: str):
    p = hub / "model-output" / model / f"{R}-{model}.csv"
    if not p.is_file():
        return None
    d = pd.read_csv(p, dtype={"location": str, "output_type_id": str})
    d = d[(d.target == "wk inc flu hosp") & (d.output_type == "quantile")].copy()
    d["level"] = d.output_type_id.astype(float)
    return d


def summarise(out: Path, hub: Path, rounds: list) -> None:
    from app.core import groundhog as gh, scoring
    n2f = gh._name2fips()
    f2n = {f: n for n, f in n2f.items()}
    truth = scoring.load_truth()[0]
    target = hub / "target-data/target-hospital-admissions.csv"
    tdata = _frame(target)
    newest = tdata.date.max()
    cells, ident, fc = [], [], []
    for R in rounds:
        d = out / "rounds" / R
        if not (d / "meta.json").is_file():
            continue
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        asof = meta["asof"]
        F = pd.read_csv(d / "forecasts.csv.gz", dtype={"location": str})
        # the round's forecasts against its own data: last count and record
        v = tdata[tdata.date <= asof]
        last = v[v.date == asof].set_index("location").value
        rec = v[v.date < SEASON_START].groupby("location").value.max()
        h3 = F[(F.horizon == 3) & (F.level == 0.5)]
        for arm, g in h3.groupby("arm"):
            g = g.set_index("location").value
            st = g[~g.index.isin(NOT_POOLED)]
            fc.append({"round": R, "arm": arm, "us_h3": g.get("US"),
                       "us_x": g.get("US") / last.get("US"),
                       "above_record": int((st > rec.reindex(st.index)).sum()),
                       "state_x_median": float((st / last.reindex(st.index)).median())})
        # the submitted file against G
        sub = _hub_file(hub, TEAM, R)
        sent = None
        if sub is not None:
            sent = sorted(int(h) for h in sub.horizon.unique())
            m = sub.merge(F[F.arm == "G"], on=["location", "horizon", "level"], how="left",
                          suffixes=("_sub", ""))
            diff = (m.value_sub - m.value).abs()
            ident.append({"round": R, "rows": len(m), "missing": int(m.value.isna().sum()),
                          "rows_differing": int((diff > 0).sum()), "max_abs_diff": float(diff.max()),
                          "horizons_sent": " ".join(map(str, sent)),
                          "locations_sent": int(sub.location.nunique())})
        # the scores
        srcs = {arm: _q(F[F.arm == arm], f2n) for arm in ARMS}
        ens = _hub_file(hub, "FluSight-ensemble", R)
        if ens is not None:
            srcs["ensemble"] = _q(ens, f2n)
        for name, q in srcs.items():
            c = gh.score_week(q, asof, n2f, truth)[0]
            if c.empty:
                continue
            c = c[["fips", "horizon", "wis", "base_wis"]].copy()
            c["source"], c["round"] = name, R
            c["sent"] = (None if sent is None else c.horizon.isin(sent))
            cells.append(c)
    C = pd.concat(cells, ignore_index=True) if cells else pd.DataFrame(
        columns=["fips", "horizon", "wis", "base_wis", "source", "round", "sent"])
    C["fips"] = C.fips.astype(str)
    C.to_csv(out / "cells.csv.gz", index=False,
          compression={"method": "gzip", "mtime": 0})     # same bytes when unchanged
    pd.DataFrame(ident).to_csv(out / "identity.csv", index=False)
    (out / "table.md").write_text(_table(C, pd.DataFrame(fc), pd.DataFrame(ident), truth,
                                         newest, _commit(hub)), encoding="utf-8")


def _rel(df: pd.DataFrame) -> dict:
    """relWIS per source on the cells every source has."""
    have = df.groupby(["round", "fips", "horizon"]).source.nunique()
    full = have[have == df.source.nunique()].index
    k = df.set_index(["round", "fips", "horizon"])
    k = k[k.index.isin(full)]
    if k.empty:
        return {}
    g = k.groupby("source")
    return {"cells": int(len(full)), **(g.wis.sum() / g.base_wis.sum()).to_dict()}


def _table(C, FC, ID, truth, newest, hub_commit) -> str:
    L = [f"# The Groundhog, round by round",
         "",
         f"Truth: hub {hub_commit}, target data to {newest} (the newest week is "
         "a first report and usually rises when it is revised). relWIS is "
         "against FluSight-baseline, on the cells all of G, K05, L1 and "
         "FluSight-ensemble have; states and DC pooled. G is the shipped "
         "Groundhog with the round's tail cap, before any row is left out.",
         "", "## Each round's forecast, on its own data", "",
         "| round | arm | US h3 median | x the last count | states above record at h3 | states' median h3 x |",
         "|---|---|---|---|---|---|"]
    for r in FC.itertuples(index=False):
        L.append(f"| {r.round} | {r.arm} | {r.us_h3:,.0f} | {r.us_x:.2f}x | "
                 f"{r.above_record} | {r.state_x_median:.2f}x |")
    L += ["", "## The submitted file against G", ""]
    if ID.empty:
        L.append("No submitted file merged on the hub yet.")
    else:
        L += ["| round | rows | rows differing | largest difference | horizons sent | locations sent |",
              "|---|---|---|---|---|---|"]
        for r in ID.itertuples(index=False):
            L.append(f"| {r.round} | {r.rows:,} | {r.rows_differing + r.missing} | "
                     f"{r.max_abs_diff:g} | {r.horizons_sent} | {r.locations_sent} |")
    L += ["", "## Scores so far", ""]
    st = C[~C.fips.isin(NOT_POOLED)]
    if st.empty:
        L.append("No target week has its truth yet.")
    else:
        L += ["| round | horizon | target week | sent | cells | G | K05 | L1 | ensemble |",
              "|---|---|---|---|---|---|---|---|---|"]
        for (R, h), g in st.groupby(["round", "horizon"]):
            r = _rel(g)
            if not r:
                continue
            tw = str((pd.Timestamp(R) + pd.Timedelta(weeks=int(h))).date())
            s = g.sent.dropna()
            sent = "?" if s.empty else ("yes" if bool(s.iloc[0]) else "no")
            L.append(f"| {R} | {h} | {tw} | {sent} | {r['cells']} | "
                     + " | ".join(f"{r.get(x, float('nan')):.3f}" for x in SOURCES) + " |")
        left_out = st.sent.map(lambda s: s is False or s == False)  # noqa: E712
        for label, part in (("left out", st[left_out]), ("all", st)):
            r = _rel(part)
            if r:
                L.append(f"| pooled | {label} | | | {r['cells']} | "
                         + " | ".join(f"{r.get(x, float('nan')):.3f}" for x in SOURCES) + " |")
    us = C[C.fips == "US"]
    if not us.empty:
        L += ["", "## The US", "", "| round | horizon | truth | G WIS | K05 WIS | L1 WIS | ensemble WIS |",
              "|---|---|---|---|---|---|---|"]
        for (R, h), g in us.groupby(["round", "horizon"]):
            w = g.set_index("source").wis
            t = truth.get(("US", pd.Timestamp(R) + pd.Timedelta(weeks=int(h))))
            L.append(f"| {R} | {h} | {t:,.0f} | " + " | ".join(
                f"{w[x]:,.0f}" if x in w else "" for x in SOURCES) + " |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_root")
    # the first round whose submitted file G reproduces row for row
    # (2026-11-07's differs in 2,024 rows)
    ap.add_argument("--first", default="2026-11-14")
    a = ap.parse_args()
    out = Path(a.out_root)
    hub = Path(os.environ["FLUBNF_HUB"])
    target = hub / "target-data/target-hospital-admissions.csv"
    newest = str(pd.read_csv(target, usecols=["date"])["date"].astype(str).str[:10].max())
    rounds, R = [], date.fromisoformat(a.first)
    while str(R - timedelta(days=7)) <= newest:
        rounds.append(str(R))
        R += timedelta(days=7)
    for R in rounds:
        if (out / "rounds" / R / "meta.json").is_file():
            check_archive(R, out, hub)
        else:
            make_round(R, out, hub)
    summarise(out, hub, rounds)
    print((out / "table.md").read_text(encoding="utf-8"), flush=True)


if __name__ == "__main__":
    main()
