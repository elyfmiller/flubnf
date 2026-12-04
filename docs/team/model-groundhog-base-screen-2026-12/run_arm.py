"""The base screen's replays (PREREG.txt): one arm over the three past
seasons (R) or for round 2026-12-05 (N), the Groundhog alone through
app.core.groundhog.forecast_week, as the shipped record was made.

    run_arm.py <arm> <R|N> <out_root> [--seasons s1,s2]

<out_root>/<data>/<arm>/<season>/ gets forecasts.json.gz (every location,
week, horizon and level; N adds each location's newest count) and, for R,
cells.csv.gz and coverage.csv.gz (app.core.groundhog.score_week, the
record's cell rule), and meta.json, written last: a season with meta.json
is done and is skipped on a rerun.

An arm is the shipped Groundhog (the flusurv preset with its shipped local
pools) with one knob set through app.core.knobs.write_extra; G sets none,
so its weeks are the shipped computation. Locations: the 52 states and the
US. FLUBNF_HUB names the hub: 3a83d410 for R, cdcepi main for N.
"""
import argparse
import gzip
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ARMS = {
    "G": {},
    "K05": {"groundhog.kernel_sd": 0.5},
    "K2": {"groundhog.kernel_sd": 2.0},
    "O1": {"groundhog.own_share": 1.0},
    "B4": {"groundhog.bandwidth": 4},
    "A25": {"groundhog.aux_weight": 0.25},
    "L05": {"groundhog.stage_sd": 0.5},
    "L1": {"groundhog.stage_sd": 1.0},
    "T10": {"groundhog.trend_sd": 0.10},
    "T20": {"groundhog.trend_sd": 0.20},
}
DATA = {"R": ("2023-24", "2024-25", "2025-26"), "N": ("2026-27",)}
N_ASOF = "2026-11-28"          # round 2026-12-05's data week


def _git(path) -> str:
    """The commit, with '+dirty' when the tree differs from it."""
    sha = subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(path), "status", "--porcelain",
                            "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    return (sha or "unknown") + ("+dirty" if dirty else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm", choices=sorted(ARMS))
    ap.add_argument("data", choices=sorted(DATA))
    ap.add_argument("out_root")
    ap.add_argument("--seasons", default="")
    a = ap.parse_args()
    seasons = [s for s in a.seasons.split(",") if s] or list(DATA[a.data])
    if not set(seasons) <= set(DATA[a.data]):
        sys.exit(f"--seasons {a.seasons}: not all in {a.data}'s {DATA[a.data]}")

    import pandas as pd
    from app.core import data as _data, groundhog as gh, knobs as K, retro, scoring
    from app.core.engines import analogue as eng
    from app.core.runs import RunSpec
    import flubnf

    code = Path(flubnf.__file__).resolve().parents[1]
    hub = os.environ["FLUBNF_HUB"]
    # the arm's knobs, checked as the console checks them
    nd = K.non_default(K.parse(dict(ARMS[a.arm]), engine="analogue"))
    if nd != ARMS[a.arm]:
        sys.exit(f"{a.arm}: the knobs parse to {nd}, not {ARMS[a.arm]}")
    base = eng.aux_preset("flusurv")
    locations = gh.console_locations() + ["US"]
    n2f = gh._name2fips()
    truth = scoring.load_truth()[0] if a.data == "R" else None

    for season in seasons:
        out = Path(a.out_root) / a.data / a.arm / season
        if (out / "meta.json").exists():
            print(f"{a.arm} {season}: done before, skipped", flush=True)
            continue
        out.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        if a.data == "R":
            vintages = retro.season_vintages(season)
        else:
            if N_ASOF not in _data.vintages():
                sys.exit(f"N: no {N_ASOF} vintage in {hub}")
            vintages = [N_ASOF]
        forecasts, anchors, cells, cov, abstained, form = {}, {}, [], [], 0, None
        for i, asof in enumerate(vintages):
            extra = K.write_extra(dict(nd), base(asof, i, vintages), retro=True)
            if form is None:
                form = {"local_pools": eng.effective_local_pools(extra),
                        "aux_pools": extra.get("aux_pools"),
                        "knobs": extra.get(K.RECORD_KEY)}
            q = gh.forecast_week(season, asof, locations, extra)
            abstained += len(locations) - len(q)
            forecasts[asof] = {loc: {h: {repr(float(L)): float(v)
                                         for L, v in lv.items()}
                                     for h, lv in hq.items()}
                               for loc, hq in q.items()}
            if a.data == "N":
                spec = RunSpec(engine="retro", forecast_date=asof,
                               locations=locations,
                               season_start=retro.season_bounds(season)[0],
                               replicates=3, particles=10_000,
                               drop_same_day=False, extra=dict(extra))
                anchors[asof] = {loc: {"anchor": r["anchor"],
                                       "anchor_date": r["anchor_date"]}
                                 for loc, r in eng.nowcast(spec).items()}
                continue
            c, v = gh.score_week(q, asof, n2f, truth)
            if not c.empty:
                c["asof"] = asof
                cells.append(c)
            if not v.empty:
                v["asof"] = asof
                cov.append(v)
            print(f"{a.arm} {season} {asof} ({i + 1}/{len(vintages)}) "
                  f"{time.time() - t0:.0f} s", flush=True)
        meta = {"arm": a.arm, "knobs": nd, "data": a.data, "season": season,
                "weeks": len(vintages), "first": vintages[0], "last": vintages[-1],
                "locations": len(locations), "location_weeks_abstained": abstained,
                "form": form, "aux": base.__name__,
                "hub": hub, "hub_commit": _git(hub), "code": str(code),
                "code_commit": _git(code), "seconds": round(time.time() - t0, 1),
                "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        with gzip.open(out / "forecasts.json.gz", "wt", encoding="utf-8") as f:
            json.dump({"meta": meta, "forecasts": forecasts,
                       **({"anchors": anchors} if anchors else {})}, f)
        if a.data == "R":
            C = pd.concat(cells, ignore_index=True)
            V = pd.concat(cov, ignore_index=True)
            for df in (C, V):
                df["season"] = season
                df["arm"] = a.arm
            C.to_csv(out / "cells.csv.gz", index=False)
            V.to_csv(out / "coverage.csv.gz", index=False)
            st = C[C.fips.astype(str) != "US"]
            meta["states_relwis"] = float(st.wis.sum() / st.base_wis.sum())
            meta["states_cells"] = int(len(st))
        (out / "meta.json").write_text(json.dumps(meta, indent=1) + "\n",
                                       encoding="utf-8")
        print(f"{a.arm} {season}: " + (
            f"states relWIS {meta['states_relwis']:.4f} on "
            f"{meta['states_cells']:,} cells; " if a.data == "R" else "")
            + f"{meta['seconds']:.0f} s", flush=True)


if __name__ == "__main__":
    main()
