"""The screen's records beside the report, from the run folder: every arm's
capped quantiles and the scored state cells, gzipped.

    pack.py <out>

data/quantiles-<S|P>.csv.gz: one row per season, as-of, location (FIPS),
horizon and quantile level; one column per arm (score.py's ARMS order),
whole admissions, after the live cap: the values score.py score read from
<out>/arms/<data>/<arm>/<season>/<asof>.json.gz. An arm is packed when it
covers every week L covers; an arm still running is named and left out.
Each file is read back and compared value for value before it is kept.
On P, the column L must equal the weight screen's w0.25-k0.7 column (its
data/quantiles.csv.gz) on every row, and L's scored cells must equal that
arm's cells (its data/cells.csv.gz): the same replays, cap and truth.
data/cells-<S|P>.csv.gz and .json: <out>/cells/<data>.csv.gz and its
meta, as score.py score wrote them.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
# score.py imports the weight screen's score.py as "score", so this one
# loads under its own name
_spec = importlib.util.spec_from_file_location("seeding_score", HERE / "score.py")
SC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SC)

WEIGHT_DATA = HERE.parent / "model-oracle-weight-screen-2026-11" / "data" / "quantiles.csv.gz"
WEIGHT_CELLS = WEIGHT_DATA.with_name("cells.csv.gz")
WEIGHT_L = "w0.25-k0.7"
CELL_COLS = ["wis", "log_wis", "cov50", "cov80", "cov95", "base_wis", "base_log_wis", "rel"]
KEYS = ["season", "asof", "location", "horizon", "quantile"]


def weeks(out: Path, data: str, arm: str) -> list:
    return [(s, fp.name[:10]) for s in SC.DATA[data]
            for fp in sorted((out / "arms" / data / arm / s).glob("*.json.gz"))]


def pack(out: Path, data: str, n2f: dict) -> None:
    ref_weeks = weeks(out, data, "L")
    arms = [a for a in SC.ARMS if weeks(out, data, a) == ref_weeks]
    left = [a for a in SC.ARMS if a not in arms and weeks(out, data, a)]
    rows = []
    for season, asof in ref_weeks:
        res = {a: json.load(gzip.open(out / "arms" / data / a / season / f"{asof}.json.gz",
                                      "rt", encoding="utf-8")) for a in arms}
        ref = res["L"]
        keys = {(L, h, q) for L in ref for h in ref[L] for q in ref[L][h]}
        for a in arms:
            assert {(L, h, q) for L in res[a] for h in res[a][L] for q in res[a][L][h]} == keys, \
                (data, season, asof, a)
        for loc in sorted(ref, key=lambda n: n2f[n]):
            for h in sorted(ref[loc]):
                for q in sorted(ref[loc][h], key=float):
                    rows.append([season, asof, n2f[loc], int(h), q] + [res[a][loc][h][q] for a in arms])
    Q = pd.DataFrame(rows, columns=KEYS + arms)
    vals = Q[arms].to_numpy(dtype=float)
    assert np.all(vals == np.round(vals)), "a capped quantile is not a whole number"
    Q[arms] = Q[arms].astype(np.int64)
    if data == "P":
        W = pd.read_csv(WEIGHT_DATA, dtype={"location": str, "quantile": str},
                        usecols=KEYS + [WEIGHT_L], compression="gzip")
        M = Q[KEYS + ["L"]].merge(W, on=KEYS, how="outer", indicator=True)
        assert (M["_merge"] == "both").all(), "P's L and the weight screen differ in their rows"
        assert (M["L"] == M[WEIGHT_L]).all(), "P's L differs from the weight screen's w0.25-k0.7"
        print(f"P: L equals the weight screen's {WEIGHT_L} on all {len(M)} rows")
        C = pd.read_csv(out / "cells" / "P.csv.gz", dtype={"fips": str})
        WC = pd.read_csv(WEIGHT_CELLS, dtype={"fips": str})
        cell = ["season", "asof", "fips", "horizon"]
        M = C[C.arm == "L"].merge(WC[WC.arm == WEIGHT_L], on=cell, how="outer",
                                  suffixes=("", "_w"), indicator=True)
        assert (M["_merge"] == "both").all(), "P's L cells and the weight screen's differ"
        for c in CELL_COLS:
            assert (M[c] == M[c + "_w"]).all(), f"P's L cells differ from the weight screen's in {c}"
        print(f"P: L's {len(M)} cells equal the weight screen's {WEIGHT_L} cells in {CELL_COLS}")
    d = HERE / "data"
    d.mkdir(exist_ok=True)
    name = f"quantiles-{data}.csv.gz"
    tmp = d / (name + ".tmp")
    Q.to_csv(tmp, index=False, compression="gzip")
    back = pd.read_csv(tmp, dtype={"location": str, "quantile": str}, compression="gzip")
    assert back[KEYS].equals(Q[KEYS]), "keys differ on reading back"
    assert np.array_equal(back[arms].to_numpy(dtype=float), vals), "values differ on reading back"
    tmp.replace(d / name)
    shutil.copyfile(out / "cells" / f"{data}.csv.gz", d / f"cells-{data}.csv.gz")
    shutil.copyfile(out / "cells" / f"{data}.json", d / f"cells-{data}.json")
    print(f"{data}: {len(Q)} rows, arms {arms}, {len(ref_weeks)} weeks, read back identical"
          + (f"; left out (still running or incomplete): {left}" if left else ""))
    for f in (name, f"cells-{data}.csv.gz"):
        print(f"  {f}: {(d / f).stat().st_size / 2**20:.1f} MB")


def main(out: Path) -> None:
    from app.core.oracle import name_to_fips
    n2f = name_to_fips()
    for data in ("P", "S"):
        if (out / "cells" / f"{data}.csv.gz").is_file():
            pack(out, data, n2f)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
