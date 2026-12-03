"""The Oracle weight screen's rule (PREREG 0626c2ba, docs/team/
model-oracle-weight-screen-2026-11/; Submission's request of 2026-11-27, item 3,
confirmed by Ely) applied to score_arms.py's week sums. Window B: reference
date (asof + 7) on or after December 1 of the season's first year. Comparator:
w 0.25 at k 0.7. Each candidate w takes its k leave-one-season-out in the same
window. Passes when: (a) the natural relWIS difference's 95% interval is below
0; (b) the log difference is at most +0.010; (c) better in at least two of
three seasons; (d) 95% coverage at least 0.90.

Usage: python -I rule_weight.py <week_sums.csv>
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agg import boot_diff, loso, pooled, week_table  # noqa: E402

KS = (0.6, 0.7, 0.8, 1.0)
WS = (1.0, 0.75, 0.5, 0.375)
COMP = (0.25, 0.7)


def add_window(df):
    ref = pd.to_datetime(df["asof"]) + pd.Timedelta(days=7)
    df = df.copy()
    df["B"] = ref >= pd.to_datetime(df["season"].str[:4] + "-12-01")
    return df


def arm(df, w):
    return df[(df.w - w).abs() < 1e-9]


def evaluate(ws, window="B", out=print):
    df = add_window(ws[ws["w"].notna()])
    if window == "B":
        df = df[df.B]
    comp = df[((df.w - COMP[0]).abs() < 1e-9) & ((df.k - COMP[1]).abs() < 1e-9)]
    pc = pooled(comp)
    seasons = sorted(df.season.unique())
    out(f"window {window}: comparator w 0.25 k 0.7: {pc['rel']:.4f} / {pc['log']:.4f}, "
        f"c95 {pc['c95']:.3f}, {pc['n']} cells")
    res = []
    for w in WS:
        a = arm(df, w)
        if a.empty:
            continue
        picks, ho = loso(a, [k for k in KS if (a.k - k).abs().min() < 1e-9])
        ph = pooled(ho)
        dn = boot_diff(week_table(ho), week_table(comp))
        dl = boot_diff(week_table(ho), week_table(comp), log=True)
        by = {s: (pooled(ho[ho.season == s])["rel"], pooled(comp[comp.season == s])["rel"]) for s in seasons}
        better = sum(x < y for x, y in by.values())
        ok = dn[2] < 0 and dl[0] <= 0.010 and better >= 2 and ph["c95"] >= 0.90
        res.append((w, ph["rel"], ok))
        out(f"  w {w} k {picks}: {ph['rel']:.4f}; natural {dn[0]:+.4f} [{dn[1]:+.4f}, {dn[2]:+.4f}], "
            f"log {dl[0]:+.4f}; better in {better} of {len(seasons)}; c95 {ph['c95']:.3f}; "
            f"{'PASSES' if ok else 'fails'}")
    if window != "B":
        return None
    passing = [r for r in res if r[2]]
    if not passing:
        out("decision (window B): no weight passes; stay at 0.25")
        return 0.25
    best = min(r[1] for r in passing)
    pick = min([r for r in passing if r[1] - best <= 0.005], key=lambda r: abs(r[0] - 0.25))[0]
    out(f"decision (window B): w {pick}")
    return pick


if __name__ == "__main__":
    ws = pd.read_csv(sys.argv[1])
    evaluate(ws, "B")
    evaluate(ws, "A")
