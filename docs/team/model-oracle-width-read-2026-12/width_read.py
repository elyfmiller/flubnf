"""The Oracle's width by side of each state's own peak, by stored arm
(Submission's request of 2026-12-08, item 1). A post hoc reading of arms
already replayed; no new replay, no pick, and nothing ships from it.

    width_read.py <turn folder> <data dir> <out dir> <arms json>

<turn folder>: docs/team/submission-turn-vs-ensemble-2026-12 as on the
Submission branch, with its ../submission-tools beside it. Its scorer runs
unchanged (turn_score.main: the cells every source scored, states, DC and
Puerto Rico; each state's own peak; its sides), with only its ARMS set to
<arms json> ({name: column of oracle-quantiles.csv.gz}, "L" among them)
and its SRC to L, ENS and the other arms. With the arms
{"L": "w0.25-k0.7", "W05": "w0.5-k0.8", "F": "F"} its report is
Submission's report.txt (the check; run.sh does it).
<data dir>, as that folder's README says: oracle-quantiles.csv.gz,
ensemble/ and hub_09c96ec8/ (truth.csv, baseline/).

Prints, and writes to <out dir>/width.txt: for each side (RUNUP d <= -3,
BEFORE -2..-1, AT 0, AFTER +1..+4), horizon (h2, h3, and h0-h3 pooled) and
season (and pooled), each source's relWIS against FluSight-baseline split
into dispersion, overprediction and underprediction (each a sum over the
baseline's WIS sum, so the three add to relWIS), the 95% interval's width
over truth (sums), and the level (sum of medians over sum of truth). Then
each arm less L, pooled: natural relWIS with the week-cluster bootstrap of
submission-tools/agg.boot_diff (as-of weeks resampled within each season,
a fresh generator seeded 20261211 for every interval).
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

SIDES = ("RUNUP", "BEFORE", "AT", "AFTER")
SEED = 20261211


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def parts(q, y, alphas, lv):
    """decomp.py's split of one cell's WIS: (dispersion, over, under, w95)."""
    disp = over = under = 0.0
    m = q[0.5]
    over += 0.5 * max(m - y, 0)
    under += 0.5 * max(y - m, 0)
    for a in alphas:
        lo, hi = q[lv(a / 2)], q[lv(1 - a / 2)]
        disp += (a / 2) * (hi - lo)
        over += max(lo - y, 0)
        under += max(y - hi, 0)
    k = len(alphas) + 0.5
    return disp / k, over / k, under / k, q[lv(0.975)] - q[lv(0.025)]


def main(turn: str, data: str, out: str, arms_json: str) -> int:
    tools = os.path.join(turn, "..", "submission-tools")
    sys.path.insert(0, tools)
    ts = _load("turn_score", os.path.join(turn, "turn_score.py"))
    sc = _load("score_cells", os.path.join(tools, "score_cells.py"))
    agg = _load("agg", os.path.join(tools, "agg.py"))
    arms = json.loads(arms_json)
    if "L" not in arms:
        sys.exit("the arms must include L (w0.25-k0.7), the reference")
    ts.ARMS = arms
    ts.SRC = ["L", "ENS"] + [n for n in arms if n != "L"]
    os.makedirs(out, exist_ok=True)
    lines = []

    def say(s=""):
        print(s, flush=True)
        lines.append(s)

    # 1. Submission's scorer, unchanged but for its arms: its report for L
    # against the ensemble must equal the published one (the check)
    ts.main(data, out)
    C = pd.read_csv(os.path.join(out, "cells.csv.gz"), dtype={"location": str})
    C["side"] = C["d"].map(ts.side_of)
    src = ts.load(data)[3]
    names = ["ENS"] + list(arms)
    say("\nTHE WIDTH BY SIDE OF EACH STATE'S OWN PEAK, BY STORED ARM (post hoc; "
        "arms: " + ", ".join(f"{n} = {c}" for n, c in arms.items()) + ")")
    say(f"  cells per source: {len(C[C.source == 'L']):,}; sources {sorted(C.source.unique())}")

    rows = []
    for r in C.itertuples(index=False):
        q = src[r.source][(r.reference_date, r.location, r.horizon)]
        d, o, u, w = parts(q, r.truth, sc.ALPHAS, sc._lv)
        rows.append((r.source, r.side, r.horizon, r.season, r.reference_date, d, o, u, w,
                     q[0.5], r.wis, r.base_wis, r.truth))
    X = pd.DataFrame(rows, columns=["src", "side", "h", "season", "ref", "disp", "over",
                                    "under", "w95", "med", "wis", "base", "truth"])
    X.to_csv(os.path.join(out, "split.csv.gz"), index=False,
             compression={"method": "gzip", "mtime": 0})
    seasons = sorted(X.season.unique())

    def line(z):
        b = z.base.sum()
        return (f"{z.wis.sum() / b:.3f} = {z.disp.sum() / b:.3f} + {z.over.sum() / b:.3f} + "
                f"{z.under.sum() / b:.3f}; w95 {z.w95.sum() / z.truth.sum():.2f}; "
                f"level {z.med.sum() / z.truth.sum():.2f}")

    hsets = (("h2", [2]), ("h3", [3]), ("h0-h3", [0, 1, 2, 3]))
    say("\n  relWIS = dispersion + over + under; w95 = 95% width over truth; level = "
        "medians over truth (sums)")
    for side in SIDES:
        for hn, hs in hsets:
            say(f"\n  {side} {hn}")
            for s in seasons + ["pooled"]:
                y = X[(X.side == side) & X.h.isin(hs)]
                y = y if s == "pooled" else y[y.season == s]
                if y.empty:
                    continue
                say(f"   {s}")
                for n in names:
                    z = y[y.src == n]
                    say(f"     {n:4s} {line(z)}")

    say("\n  each arm less L, pooled seasons, natural relWIS [week-cluster 95%]")
    wk = (C.assign(asof=C.reference_date)
          .groupby(["source", "side", "horizon", "season", "asof"])[["wis", "base_wis"]]
          .sum())
    for side in SIDES:
        for hn, hs in hsets:
            parts_ = []
            for n in arms:
                if n == "L":
                    continue
                a = wk.loc[n].loc[side].loc[hs].groupby(["season", "asof"]).sum()
                b = wk.loc["L"].loc[side].loc[hs].groupby(["season", "asof"]).sum()
                p, lo, hi = agg.boot_diff(a, b, seed=SEED)
                parts_.append(f"{n} {p:+.3f} [{lo:+.3f}, {hi:+.3f}]")
            say(f"  {side:6s} {hn:5s} " + "; ".join(parts_))
    with open(os.path.join(out, "width.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
