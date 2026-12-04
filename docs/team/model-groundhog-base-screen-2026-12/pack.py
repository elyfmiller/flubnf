"""The screen's records beside the report, from the run folder: every arm's
quantiles and scored cells, gzipped.

    pack.py <out_root>

data/quantiles-R.csv.gz: one row per season, as-of, location (FIPS),
horizon and level; one column per arm (score.py's ARMS order), empty where
that arm abstained; nine significant digits (relative error under 5e-9;
exact, the file would be 40 MB rather than 24). data/quantiles-N.csv.gz:
the same for round 2026-12-05, with each location's newest count and its
week (the same in every arm). data/cells-R.csv.gz: every arm's scored
cells as run_arm.py stored them (the 52 states and the US), one row per
arm and cell, exact; the scores were computed from the exact quantiles.
data/meta.json: each arm and season's meta.json. Every file is read back
and compared with the run folder (the quantiles as rounded) value for
value before it is kept.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ARMS = ("G", "K05", "K2", "O1", "B4", "A25", "L05", "L1", "T10", "T20")
DATA = {"R": ("2023-24", "2024-25", "2025-26"), "N": ("2026-27",)}
KEY = ["season", "asof", "location", "horizon", "level"]
FMT = "%.9g"                     # the quantiles' significant digits


def _forecasts(root: Path, data: str, arm: str, season: str) -> dict:
    with gzip.open(root / data / arm / season / "forecasts.json.gz", "rt",
                   encoding="utf-8") as f:
        return json.load(f)


def _long(root: Path, data: str, arm: str, n2f: dict) -> pd.DataFrame:
    rows = []
    for s in DATA[data]:
        F = _forecasts(root, data, arm, s)["forecasts"]
        for asof, locs in F.items():
            for loc, hq in locs.items():
                for h, lv in hq.items():
                    for L, v in lv.items():
                        rows.append((s, asof, n2f[loc], int(h), float(L), float(v)))
    return pd.DataFrame(rows, columns=KEY + [arm])


def main(out_root: str) -> int:
    from app.core import groundhog as gh
    root, dst = Path(out_root), HERE / "data"
    dst.mkdir(exist_ok=True)
    n2f = gh._name2fips()
    meta = {}
    for data in DATA:
        wide = None
        for arm in ARMS:
            d = _long(root, data, arm, n2f)
            wide = d if wide is None else wide.merge(d, on=KEY, how="outer")
            for s in DATA[data]:
                meta[f"{data}/{arm}/{s}"] = json.loads(
                    (root / data / arm / s / "meta.json").read_text(encoding="utf-8"))
        if data == "N":
            s = DATA["N"][0]
            A = _forecasts(root, "N", "G", s)["anchors"]
            an = pd.DataFrame([(s, asof, n2f[loc], r["anchor"], r["anchor_date"])
                               for asof, locs in A.items() for loc, r in locs.items()],
                              columns=["season", "asof", "location", "anchor", "anchor_date"])
            for arm in ARMS[1:]:
                other = _forecasts(root, "N", arm, s)["anchors"]
                if other != A:
                    sys.exit(f"N: {arm}'s newest counts differ from G's")
            wide = wide.merge(an, on=["season", "asof", "location"], how="left")
        wide = wide.sort_values(KEY, kind="mergesort").reset_index(drop=True)
        p = dst / f"quantiles-{data}.csv.gz"
        wide.to_csv(p, index=False, float_format=FMT)
        back = pd.read_csv(p, dtype={"location": str})
        for arm in ARMS:
            a, b = wide[arm].to_numpy(), back[arm].to_numpy()
            want = np.array([float(FMT % x) if x == x else np.nan for x in a])
            same = (want == b) | (np.isnan(want) & np.isnan(b))
            if not same.all():
                sys.exit(f"{p.name}: {arm} differs on read-back in {int((~same).sum())} rows")
            fin = np.isfinite(a) & (a != 0)
            worst = float(np.max(np.abs(b[fin] - a[fin]) / np.abs(a[fin]))) if fin.any() else 0.0
            if worst >= 5e-9:
                sys.exit(f"{p.name}: {arm} rounded by {worst:.2g}")
        print(f"{p.name}: {len(wide):,} rows, {p.stat().st_size / 1e6:.1f} MB, read back equal")
    cells = []
    for arm in ARMS:
        for s in DATA["R"]:
            c = pd.read_csv(root / "R" / arm / s / "cells.csv.gz", dtype={"fips": str})
            cells.append(c)
    C = pd.concat(cells, ignore_index=True)
    p = dst / "cells-R.csv.gz"
    C.to_csv(p, index=False, float_format="%.17g")
    back = pd.read_csv(p, dtype={"fips": str})
    for col in C.columns:
        a, b = C[col], back[col]
        if a.dtype.kind == "f":
            ok = ((a.to_numpy() == b.to_numpy()) | (a.isna() & b.isna()).to_numpy()).all()
        else:
            ok = (a.astype(str) == b.astype(str)).all()
        if not ok:
            sys.exit(f"{p.name}: column {col} differs on read-back")
    print(f"{p.name}: {len(C):,} rows, {p.stat().st_size / 1e6:.1f} MB, read back equal")
    (dst / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(f"meta.json: {len(meta)} arm-seasons")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
