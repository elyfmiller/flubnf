"""Each model's share of the season's state-level hospital-admission targets, against
the evaluation rule (CDC counts a model when it submits at least 75% of the quantile
targets h0-h3 over the weeks and jurisdictions it scores) and the lane's own target
(85%, Decided 2026-12-09).

A target is one state or DC at one horizon (0-3) in one round: 51 x 4 = 204 a round.
The US row and Puerto Rico are left out, as in CDC's 2024-25 and 2025-26 evaluations.
Which weeks CDC counts is not published, so the table also shows the count from a later
start.

Usage: python -I coverage.py <model_output_dir> <first_round> <last_round> [--total 34]
       [--from 2026-11-21] [--staged <Model>=<file.csv> ...]
<model_output_dir>  a hub or fork model-output/ folder holding NAU_PyBNF-<Model>/
--staged            count this round's file from a path instead (before it is committed)
"""
import argparse
import os
import sys

import pandas as pd

MODELS = ["OracleSIHRS", "GroundHogCGR"]
PER_ROUND = 204


def targets(path):
    d = pd.read_csv(path, dtype={"location": str, "output_type_id": str})
    d = d[(d.target == "wk inc flu hosp") & (d.output_type == "quantile") & d.horizon.between(0, 3)]
    d = d[~d.location.isin(["US", "72"])]
    return len(d[["location", "horizon"]].drop_duplicates())


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir"), ap.add_argument("first"), ap.add_argument("last")
    ap.add_argument("--total", type=int, default=34)
    ap.add_argument("--from", dest="start", default="2026-11-21")
    ap.add_argument("--staged", nargs="*", default=[])
    a = ap.parse_args(argv)
    staged = dict(s.split("=", 1) for s in a.staged)
    rounds = pd.date_range(a.first, a.last, freq="7D").strftime("%Y-%m-%d").tolist()
    rem = a.total - len(rounds)
    for m in MODELS:
        per = []
        for r in rounds:
            f = staged[m] if (m in staged and r == rounds[-1]) else os.path.join(a.out_dir, f"NAU_PyBNF-{m}", f"{r}-NAU_PyBNF-{m}.csv")
            per.append(targets(f) if os.path.exists(f) else 0)
        got, n = sum(per), len(rounds)
        late = [p for r, p in zip(rounds, per) if r >= a.start]
        print(f"{m}: {got} of {n * PER_ROUND} ({got / (n * PER_ROUND):.1%}) over {n} rounds; this round {per[-1]} of {PER_ROUND}")
        for tgt in (0.75, 0.85):
            need = (tgt * a.total * PER_ROUND - got) / rem if rem > 0 else float("nan")
            print(f"   to end the season ({a.total} rounds) at {tgt:.0%}: average {need:.0f} of {PER_ROUND} a round "
                  f"({need / PER_ROUND:.0%}) over the {rem} left")
        if late:
            nl = len(late)
            need = (0.85 * (a.total - (n - nl)) * PER_ROUND - sum(late)) / rem if rem > 0 else float("nan")
            print(f"   counted from {a.start}: {sum(late)} of {nl * PER_ROUND} ({sum(late) / (nl * PER_ROUND):.1%}); "
                  f"85% by season end needs {need / PER_ROUND:.0%} a round")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
