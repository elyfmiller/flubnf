"""Quantile average of two or more hub files of one model (same rows): each value is the
plain mean of the runs' values at that quantile, rounded to whole admissions.
Usage: python -I avg_runs.py <out.csv> <run1.csv> <run2.csv> [...]"""
import os, sys
import pandas as pd
out, fs = sys.argv[1], sys.argv[2:]
if len(fs) < 2: sys.exit(__doc__)
K = ["reference_date", "target", "horizon", "target_end_date", "location", "output_type", "output_type_id"]
d = [pd.read_csv(f, dtype=str) for f in fs]
for f, x in zip(fs, d):
    if len(x) != len(d[0]) or not (x[K].values == d[0][K].values).all(): sys.exit(f"{f}: rows differ from {fs[0]}")
r = d[0].copy(); m = sum(x.value.astype(float) for x in d) / len(d)
r["value"] = (m + 0.5).astype(int).astype(str)
v = r.assign(v=r.value.astype(int), q=r.output_type_id.astype(float)).sort_values(["location", "horizon", "q"])
if (v.groupby(["location", "horizon"]).v.diff() < 0).any(): sys.exit("quantiles not increasing")
os.makedirs(os.path.dirname(out) or ".", exist_ok=True); r.to_csv(out, index=False, lineterminator="\n")
print(out, len(r), "rows,", r.location.nunique(), "locations")
