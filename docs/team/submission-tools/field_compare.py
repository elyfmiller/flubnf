"""Where our files sit against the other teams' submissions for the same round.

Usage:
    python -I field_compare.py <truth_csv> <field_dir> <ours.csv> [<ours.csv> ...]

<field_dir> from field_fetch.sh, CSV or parquet (FluSight-* files are reported apart and left out of
the field). Prints, per file: the US median at each horizon against the field
(minimum, median, maximum, our rank), and for the states at each horizon our median
over the field median (typical), how many locations sit above every team, and at the
file's last horizon the highest ratios and the locations above the field maximum.
A partial field (early in submission day) leans on whoever submitted first: say so.
"""
import glob
import sys

import numpy as np
import pandas as pd

TARGET = "wk inc flu hosp"


def medians(path):
    if path.endswith(".parquet"):
        d = pd.read_parquet(path)
        d["location"] = d["location"].astype(str)
        d["output_type_id"] = d["output_type_id"].astype(str)
    else:
        d = pd.read_csv(path, dtype={"location": str, "output_type_id": str})
    d = d[(d.target == TARGET) & (d.output_type == "quantile")]
    d = d[d.output_type_id.astype(float).round(4) == 0.5]
    d["horizon"] = d.horizon.astype(int)
    d = d[d.horizon.between(0, 3)]
    return d.pivot_table(index="location", columns="horizon", values="value")


def main(argv):
    t = pd.read_csv(argv[0], dtype={"location": str})
    names = dict(zip(t.location, t.location_name))
    files = sorted(glob.glob(f"{argv[1]}/*.csv") + glob.glob(f"{argv[1]}/*.parquet"))
    ref = [f for f in files if "FluSight-" in f]
    teams = {f.split("/")[-1][11:].rsplit(".", 1)[0]: medians(f) for f in files if f not in ref}
    print(f"field: {len(teams)} teams; FluSight files set apart: {[f.split('/')[-1][11:].rsplit('.', 1)[0] for f in ref]}")
    for path in argv[2:]:
        ours = medians(path)
        print(f"==== {path.split('/')[-1]}")
        hs = sorted(ours.columns)
        for h in hs:
            vals = np.array(sorted(v.loc["US", h] for v in teams.values() if "US" in v.index and h in v.columns))
            if "US" in ours.index and len(vals):
                o = ours.loc["US", h]
                print(f"US h{h}: field ({len(vals)}) min {vals.min():.0f}, median {np.median(vals):.0f}, "
                      f"max {vals.max():.0f}; ours {o:.0f} ({o / np.median(vals):.2f}x the median, "
                      f"rank {int((vals < o).sum()) + 1} of {len(vals) + 1} from the bottom)")
        for h in hs:
            F = pd.concat({k: v[h] for k, v in teams.items() if h in v.columns}, axis=1)
            F = F[F.index != "US"]
            r = (ours[h] / F.median(axis=1)).dropna()
            r = r[r.index != "US"]
            above = [i for i in r.index if ours.loc[i, h] > F.loc[i].max()]
            print(f"states h{h} ({F.shape[1]} teams): over the field median typical {r.median():.2f}x "
                  f"(range {r.min():.2f}-{r.max():.2f}); above every team in {len(above)} of {len(r)}")
            if h == hs[-1]:
                print("   highest:", ", ".join(f"{names.get(i, i)} {v:.2f}x" for i, v in
                                          r.sort_values(ascending=False).head(10).items()))
                print("   above every team:", ", ".join(f"{names.get(i, i)} ({ours.loc[i, h]:.0f} vs "
                                                   f"{F.loc[i].max():.0f})" for i in above) or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
