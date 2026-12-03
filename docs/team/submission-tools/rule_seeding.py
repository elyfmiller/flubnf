"""The seeding screen's rule (PREREG 50613192, docs/team/
model-oracle-seeding-screen-2026-11/; Submission's request of 2026-11-27,
confirmed by Ely): U (attack rate 0.124) replaces L (0.18) when (a) on the past
seasons P, window A, the natural relWIS difference U - L has a 95% upper end at
or below +0.010; (b) the same for the log difference; (c) on this season S, the
natural difference is at or below +0.010 (cells at least two weeks older than
the truth file's last week). Bootstrap: stratified by season,
default_rng(20261129).

Usage: python -I rule_seeding.py <P_week_sums.csv> <S_week_sums.csv>
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agg import boot_diff, pooled, week_table  # noqa: E402

SEED = 20261129
MARGIN = 0.010


def main(p_path, s_path):
    P, S = pd.read_csv(p_path), pd.read_csv(s_path)
    pl, pu = P[P.arm == "L"], P[P.arm == "U"]
    dn = boot_diff(week_table(pu), week_table(pl), seed=SEED)
    dl = boot_diff(week_table(pu), week_table(pl), log=True, seed=SEED)
    sl, su = pooled(S[S.arm == "L"]), pooled(S[S.arm == "U"])
    dc = su["rel"] - sl["rel"]
    tests = [("(a) P natural", dn, dn[2] <= MARGIN), ("(b) P log", dl, dl[2] <= MARGIN)]
    print(f"P: L {pooled(pl)['rel']:.4f} / {pooled(pl)['log']:.4f}, U {pooled(pu)['rel']:.4f} / "
          f"{pooled(pu)['log']:.4f}; cells per arm {pooled(pl)['n']}; c95 L {pooled(pl)['c95']:.3f} U {pooled(pu)['c95']:.3f}")
    for name, d, ok in tests:
        print(f"  {name}: U - L {d[0]:+.4f} [{d[1]:+.4f}, {d[2]:+.4f}] -> {'passes' if ok else 'fails'}")
    for s in sorted(pl.season.unique()):
        print(f"     {s}: U - L {pooled(pu[pu.season == s])['rel'] - pooled(pl[pl.season == s])['rel']:+.4f}")
    print(f"  (c) S natural: U - L {dc:+.4f} ({sl['n']} cells per arm) -> {'passes' if dc <= MARGIN else 'fails'}")
    ok = all(t[2] for t in tests) and dc <= MARGIN
    print("decision:", "U replaces L" if ok else "L stays (attack rate 0.18)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
