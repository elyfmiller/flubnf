"""The seeding screen's replays: one arm on one data set through
`flubnf retro run`, in today's live form with the arm's attack rate or s0.

    replay.py <out> --data S|P --arm L|U|A10|A26|S70|S95
              [--seasons s1,s2] [--weeks w1,w2] [--locations all|Name,Name]

<out>/<data>/<arm>/replay/<season>/ gets the season roots, as the console
stores them, and <out>/<data>/<arm>/<season>.launch.json what ran.

S is this season (2026-27), P the three past seasons (the weight screen's
84 weeks). Which hub serves which data set is the launcher's (FLUBNF_HUB):
the vintages and the FluSight-baseline files come from it, and a week is
replayed when the baseline for its reference date (as-of + 7 days) is
there, as in the weight screen.

Live form (submission.md, the 2026-11-21 and 11-28 rounds): replicates 3,
particles 10,000, the stage-rule seed (pf.seed_denominator
season_total_early), the Oracle step at weight 0.25, narrowing 0.7. An arm
adds one knob: pf.attack_rate or pf.s0 (flubnf/sihrs_fit.py). L adds none,
so its replays are the shipped computation. The cap is not a replay knob;
the scorer applies it to the hub rows afterwards. The engine is the one
FLUBNF_ENGINE names.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

LIVE_KNOBS = ["pf.seed_denominator=season_total_early", "oracle.w=0.25",
              "oracle.narrow=0.7"]
ARMS = {"L": [], "U": ["pf.attack_rate=0.124"],
        "A10": ["pf.attack_rate=0.10"], "A26": ["pf.attack_rate=0.26"],
        "S70": ["pf.s0=0.70"], "S95": ["pf.s0=0.95"]}
DATA = {"S": ("2026-27",), "P": ("2023-24", "2024-25", "2025-26")}
REPLICATES = 3


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--data", required=True, choices=sorted(DATA))
    ap.add_argument("--arm", required=True, choices=sorted(ARMS))
    ap.add_argument("--seasons", default="", help="a subset of the data set's seasons")
    ap.add_argument("--weeks", default="")
    ap.add_argument("--locations", default="all")
    a = ap.parse_args()
    seasons = [s for s in a.seasons.split(",") if s] or list(DATA[a.data])
    if not set(seasons) <= set(DATA[a.data]):
        sys.exit(f"--seasons {a.seasons}: not all in {a.data}'s {DATA[a.data]}")
    base = Path(a.out).resolve() / a.data / a.arm

    from app.core import retro
    from flubnf import cli_retro
    from flubnf import settings as S

    if not os.environ.get("FLUBNF_ENGINE"):
        sys.exit("name the engine: set FLUBNF_ENGINE (public or private)")
    baseline = S.HUB / "model-output" / "FluSight-baseline"

    def scoreable(asof: str) -> bool:
        ref = (date.fromisoformat(asof) + timedelta(days=7)).isoformat()
        return (baseline / f"{ref}-FluSight-baseline.csv").is_file()

    full = retro.season_vintages
    only = {w for w in a.weeks.split(",") if w}

    def narrowed(season):
        return [v for v in full(season) if scoreable(v) and (not only or v in only)]

    retro.season_vintages = narrowed
    knobs = LIVE_KNOBS + ARMS[a.arm]
    for season in seasons:
        weeks = narrowed(season)
        log = {"data": a.data, "arm": a.arm, "season": season, "weeks": weeks,
               "knobs": knobs, "replicates": REPLICATES, "locations": a.locations,
               "engine": os.environ.get("FLUBNF_ENGINE"),
               "engine_public": S.engine_public(), "hub": str(S.HUB),
               "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        base.mkdir(parents=True, exist_ok=True)
        (base / f"{season}.launch.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
        print(f"{a.data} {a.arm} {season}: {len(weeks)} weeks, engine {log['engine']}", flush=True)
        cli_retro.retro_cmd(season=season, locations=a.locations, width=0,
                            replicates=REPLICATES, root=str(base / "replay" / season),
                            aux="", oracle="", knob=list(knobs))
        log["end_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        (base / f"{season}.launch.json").write_text(json.dumps(log, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
