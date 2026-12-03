"""Score a screen's arms from its published quantile table with this lane's own
scorer: the table has columns season, asof, location, horizon, quantile, then
one column per arm (the weight screen's data/quantiles.csv.gz, the seeding
screen's data/quantiles-P.csv.gz and -S.csv.gz). Join: reference_date =
asof + 7. Cells are restricted to those every arm scored. Writes week sums per
arm (column arm; for arms named w<w>-k<k>, also w and k).

Usage:
    python -I score_arms.py <truth_csv> <baseline_dir> <quantiles.csv.gz> <out.csv> [--max-target YYYY-MM-DD]

--max-target keeps cells whose target week is on or before that date (a season
in progress: the seeding screen scores cells two weeks older than the truth
file's last week).
"""
import argparse
import os
import sys
from collections import defaultdict

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score_cells import _lv, common_cells, load_truth, read_hub_dir, score, week_sums  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("truth"), ap.add_argument("baseline_dir"), ap.add_argument("quantiles"), ap.add_argument("out")
    ap.add_argument("--max-target")
    a = ap.parse_args(argv)
    truth, base = load_truth(a.truth), read_hub_dir(a.baseline_dir)
    q = pd.read_csv(a.quantiles, dtype={"location": str})
    q["location"] = q["location"].str.zfill(2)
    q["ref"] = (pd.to_datetime(q["asof"]) + pd.Timedelta(days=7)).dt.strftime("%Y-%m-%d")
    arms = [c for c in q.columns if c not in ("season", "asof", "location", "horizon", "quantile", "ref")]
    keys = list(zip(q["ref"], q["location"], q["horizon"].astype(int)))
    levels = [_lv(x) for x in q["quantile"]]
    cells = {}
    for arm in arms:
        d = defaultdict(dict)
        for k, L, v in zip(keys, levels, q[arm].astype(float)):
            d[k][L] = v
        c = score(d, base, truth)
        if a.max_target:
            end = pd.to_datetime(c["reference_date"]) + pd.to_timedelta(7 * c["horizon"], unit="D")
            c = c[end <= pd.Timestamp(a.max_target)]
        cells[arm] = c
    cells = common_cells(cells)
    rows = []
    for arm, c in cells.items():
        ws = week_sums(c)
        ws["arm"] = arm
        if arm.startswith("w") and "-k" in arm:
            w, k = arm[1:].split("-k")
            ws["w"], ws["k"] = float(w), float(k)
        rows.append(ws)
    out = pd.concat(rows)
    out.to_csv(a.out, index=False)
    print(f"{len(arms)} arms, {len(next(iter(cells.values())))} common cells per arm; wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
