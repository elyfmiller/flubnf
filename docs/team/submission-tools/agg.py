"""Aggregation for the Model lane's screens: pooled ratios of sums, the
week-cluster bootstrap and leave-one-season-out picks, from week sums (one row
per season, asof, arm; columns n, wis, base_wis, log_wis, base_log_wis, cov50,
cov80, cov95).

The bootstrap defaults follow the weight screen's frozen text (PREREG 0626c2ba:
stratified by season, default_rng(20261127), 2,000 resamples, percentile 95%);
the seeding screen's uses seed 20261129; stratified=False, seed=20261022 is the
width screen's README form, which reproduces its report_C0 exactly.
"""
import numpy as np
import pandas as pd

NBOOT = 2000
COLS = ["n", "wis", "base_wis", "log_wis", "base_log_wis", "cov50", "cov80", "cov95"]


def pooled(df):
    s = df[COLS].sum()
    return {"n": int(s.n), "rel": s.wis / s.base_wis, "log": s.log_wis / s.base_log_wis,
            "c50": s.cov50 / s.n, "c80": s.cov80 / s.n, "c95": s.cov95 / s.n}


def week_table(df):
    return df.groupby(["season", "asof"])[COLS].sum()


def boot_diff(a, b, log=False, seed=20261127, stratified=True):
    """Pooled relWIS of a minus b on the same weeks, and its week-cluster
    bootstrap 95% percentile interval. a, b: week tables indexed (season, asof)
    on the same cells; the denominator is a's baseline sum."""
    a, b = a.align(b, join="inner", axis=0)
    num, den = ("log_wis", "base_log_wis") if log else ("wis", "base_wis")
    M = np.c_[a[num].values, b[num].values, a[den].values]
    st = lambda M: (M[:, 0].sum() - M[:, 1].sum()) / M[:, 2].sum()
    rng = np.random.default_rng(seed)
    if stratified:
        groups = [np.flatnonzero(a.index.get_level_values("season") == s)
                  for s in sorted(set(a.index.get_level_values("season")))]
        draw = lambda: np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups])
    else:
        draw = lambda: rng.integers(0, len(M), len(M))
    bs = [st(M[draw()]) for _ in range(NBOOT)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return st(M), lo, hi


def loso(df, ks, key="k"):
    """For each season held out, the k with the lowest pooled natural relWIS on
    the other seasons (ties: the k nearer 0.7, then the larger); returns
    ({season: k}, the held-out rows)."""
    picks, rows = {}, []
    for s in sorted(df.season.unique()):
        train = df[df.season != s]
        best = min(ks, key=lambda k: (round(pooled(train[(train[key] - k).abs() < 1e-9])["rel"], 12),
                                      abs(k - 0.7), -k))
        picks[s] = best
        rows.append(df[(df.season == s) & ((df[key] - best).abs() < 1e-9)])
    return picks, pd.concat(rows)
