"""The screen's records beside the report, from the run folder, gzipped.

    pack.py <run>

Only what no earlier record holds: G's, L05's and L1's forecasts equal the
base screen's quantile for quantile (identity.json), and are in its
data/; O's equal the weight screen's w0.25-k0.7, in its data/.

data/oracle-quantiles.csv.gz: S05, S1, B05 and B1's capped quantiles, one
row per season, as-of, location (FIPS), horizon and level, one column per
arm. data/oracle-cells.csv.gz: the five Oracle arms' scored state cells as
score.py wrote them. data/oracle-draws.csv.gz: the stage draw's record per
arm, week, state and half (weighted, fallback or registered; donors,
readable donors, effective donors; the state's stage).
data/groundhog-quantiles-R.csv.gz and -N.csv.gz: LB05 and LB1's
quantiles in the base screen's layout (N with each location's newest
count). data/groundhog-cells-R.csv.gz: their scored cells as run_arm.py
stored them. data/meta.json: their meta.json per season, and the Oracle
run's code.json. data/scores.json and data/identity.json: copies.
Numbers are written to nine significant digits (quantiles) or exactly
(cells), and every file is read back and compared before it is kept.
"""
from __future__ import annotations

import gzip
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SEASONS = ("2023-24", "2024-25", "2025-26")
OR_NEW = ("S05", "S1", "B05", "B1")
GH_NEW = ("LB05", "LB1")
DATA = {"R": SEASONS, "N": ("2026-27",)}
KEY = ["season", "asof", "location", "horizon", "level"]
FMT = "%.9g"


def _check_q(p: Path, wide: pd.DataFrame, arms) -> None:
    back = pd.read_csv(p, dtype={"location": str})
    for arm in arms:
        a, b = wide[arm].to_numpy(dtype=float), back[arm].to_numpy(dtype=float)
        want = np.array([float(FMT % x) if x == x else np.nan for x in a])
        same = (want == b) | (np.isnan(want) & np.isnan(b))
        if not same.all():
            sys.exit(f"{p.name}: {arm} differs on read-back in {int((~same).sum())} rows")
        fin = np.isfinite(a) & (a != 0)
        worst = float(np.max(np.abs(b[fin] - a[fin]) / np.abs(a[fin]))) if fin.any() else 0.0
        if worst >= 5e-9:
            sys.exit(f"{p.name}: {arm} rounded by {worst:.2g}")
    print(f"{p.name}: {len(wide):,} rows, {p.stat().st_size / 1e6:.1f} MB, read back equal")


def _check_exact(p: Path, C: pd.DataFrame, dtype: dict) -> None:
    back = pd.read_csv(p, dtype=dtype)
    for col in C.columns:
        a, b = C[col], back[col]
        if a.dtype.kind == "f":
            ok = ((a.to_numpy() == b.to_numpy()) | (a.isna() & b.isna()).to_numpy()).all()
        else:
            ok = (a.astype(str) == b.astype(str)).all()
        if not ok:
            sys.exit(f"{p.name}: column {col} differs on read-back")
    print(f"{p.name}: {len(C):,} rows, {p.stat().st_size / 1e6:.1f} MB, read back equal")


def oracle(run: Path, dst: Path) -> None:
    from app.core.oracle import name_to_fips
    n2f = name_to_fips()
    rows, draws = [], []
    for s in SEASONS:
        for fp in sorted((run / "oracle" / "arms" / s).glob("*.json.gz")):
            asof = fp.name[:10]
            res = json.load(gzip.open(fp, "rt", encoding="utf-8"))
            base = res[OR_NEW[0]]
            for loc, hq in base.items():
                for h, lv in hq.items():
                    for L in lv:
                        rows.append([s, asof, n2f[loc], int(h), float(L)]
                                    + [float(res[a][loc][h][L]) for a in OR_NEW])
            D = json.load(gzip.open(run / "oracle" / "draws" / s / fp.name, "rt",
                                    encoding="utf-8"))
            for arm in OR_NEW:
                for loc, r in D[arm].items():
                    for half in ("adm", "aux"):
                        v = r.get(half)
                        if v is None:
                            continue
                        if isinstance(v, dict):
                            st = "fallback" if v["fallback"] else "weighted"
                            n, kept, ess = v["n"], v["kept"], v["ess"]
                        else:
                            st, n, kept, ess = "registered", None, None, None
                        draws.append((s, asof, arm, n2f[loc], half, st, n, kept, ess,
                                      r.get("t_stage")))
    wide = pd.DataFrame(rows, columns=KEY + list(OR_NEW)).sort_values(
        KEY, kind="mergesort").reset_index(drop=True)
    p = dst / "oracle-quantiles.csv.gz"
    wide.to_csv(p, index=False, float_format=FMT)
    _check_q(p, wide, OR_NEW)
    C = pd.read_csv(run / "oracle" / "cells.csv.gz", dtype={"fips": str})
    p = dst / "oracle-cells.csv.gz"
    C.to_csv(p, index=False, float_format="%.17g")
    _check_exact(p, C, {"fips": str})
    Dd = pd.DataFrame(draws, columns=["season", "asof", "arm", "location", "half", "draw",
                                      "donors", "readable", "effective_donors", "state_stage"])
    p = dst / "oracle-draws.csv.gz"
    Dd.to_csv(p, index=False, float_format="%.17g")
    _check_exact(p, Dd, {"location": str})


def groundhog(run: Path, dst: Path) -> dict:
    from app.core import groundhog as gh
    n2f = gh._name2fips()
    root, meta = run / "groundhog", {}

    def fc(data, arm, s):
        with gzip.open(root / data / arm / s / "forecasts.json.gz", "rt", encoding="utf-8") as f:
            return json.load(f)

    for data, seasons in DATA.items():
        wide = None
        for arm in GH_NEW:
            rows = []
            for s in seasons:
                for asof, locs in fc(data, arm, s)["forecasts"].items():
                    for loc, hq in locs.items():
                        for h, lv in hq.items():
                            for L, v in lv.items():
                                rows.append((s, asof, n2f[loc], int(h), float(L), float(v)))
                meta[f"{data}/{arm}/{s}"] = json.loads(
                    (root / data / arm / s / "meta.json").read_text(encoding="utf-8"))
            d = pd.DataFrame(rows, columns=KEY + [arm])
            wide = d if wide is None else wide.merge(d, on=KEY, how="outer")
        if data == "N":
            s = seasons[0]
            A = fc("N", GH_NEW[0], s)["anchors"]
            if fc("N", GH_NEW[1], s)["anchors"] != A:
                sys.exit("N: the arms' newest counts differ")
            an = pd.DataFrame([(s, asof, n2f[loc], r["anchor"], r["anchor_date"])
                               for asof, locs in A.items() for loc, r in locs.items()],
                              columns=["season", "asof", "location", "anchor", "anchor_date"])
            wide = wide.merge(an, on=["season", "asof", "location"], how="left")
        wide = wide.sort_values(KEY, kind="mergesort").reset_index(drop=True)
        p = dst / f"groundhog-quantiles-{data}.csv.gz"
        wide.to_csv(p, index=False, float_format=FMT)
        _check_q(p, wide, GH_NEW)
    C = pd.concat([pd.read_csv(root / "R" / a / s / "cells.csv.gz", dtype={"fips": str})
                   for a in GH_NEW for s in SEASONS], ignore_index=True)
    p = dst / "groundhog-cells-R.csv.gz"
    C.to_csv(p, index=False, float_format="%.17g")
    _check_exact(p, C, {"fips": str})
    return meta


def main(run_s: str) -> int:
    run, dst = Path(run_s), HERE / "data"
    dst.mkdir(exist_ok=True)
    oracle(run, dst)
    meta = groundhog(run, dst)
    meta["oracle/code.json"] = json.loads((run / "oracle" / "code.json").read_text(encoding="utf-8"))
    (dst / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    shutil.copyfile(run / "scores.json", dst / "scores.json")
    shutil.copyfile(run / "groundhog" / "identity.json", dst / "identity.json")
    print(f"meta.json: {len(meta)} entries; scores.json, identity.json copied")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
