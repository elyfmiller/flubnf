"""The screen's records beside the report, from the run folder: every arm's
capped quantiles and the scored state cells, gzipped.

    pack.py <out>

data/quantiles.csv.gz: one row per season, as-of, location (FIPS), horizon
and quantile level; one column per arm (score.py's ARMS), whole admissions,
after the live cap: the values score.py score read from
<out>/arms/<season>/<asof>.json.gz. Read back and compared value for value
before it is kept.
data/cells.csv.gz: <out>/cells/cells.csv.gz, the table score.py score wrote.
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
sys.path.insert(0, str(HERE))
import score as SC  # noqa: E402


def main(out: Path) -> None:
    from app.core.oracle import name_to_fips
    n2f = name_to_fips()
    rows = []
    for season in SC.SEASONS:
        for fp in sorted((out / "arms" / season).glob("*.json.gz")):
            asof = fp.name[:10]
            res = json.load(gzip.open(fp, "rt", encoding="utf-8"))
            assert list(res) == SC.ARMS, (season, asof, list(res))
            ref = res[SC.COMPARATOR]
            for a in SC.ARMS:
                assert {(L, h, q) for L in res[a] for h in res[a][L] for q in res[a][L][h]} == \
                    {(L, h, q) for L in ref for h in ref[L] for q in ref[L][h]}, (season, asof, a)
            for loc in sorted(ref, key=lambda n: n2f[n]):
                for h in sorted(ref[loc]):
                    for q in sorted(ref[loc][h], key=float):
                        rows.append([season, asof, n2f[loc], int(h), q]
                                    + [res[a][loc][h][q] for a in SC.ARMS])
    cols = ["season", "asof", "location", "horizon", "quantile"] + SC.ARMS
    Q = pd.DataFrame(rows, columns=cols)
    vals = Q[SC.ARMS].to_numpy(dtype=float)
    assert np.all(vals == np.round(vals)), "a capped quantile is not a whole number"
    Q[SC.ARMS] = Q[SC.ARMS].astype(np.int64)
    d = HERE / "data"
    d.mkdir(exist_ok=True)
    tmp = d / "quantiles.csv.gz.tmp"
    Q.to_csv(tmp, index=False, compression="gzip")
    back = pd.read_csv(tmp, dtype={"location": str, "quantile": str}, compression="gzip")
    assert back[cols[:5]].equals(Q[cols[:5]]), "keys differ on reading back"
    assert np.array_equal(back[SC.ARMS].to_numpy(dtype=float), vals), "values differ on reading back"
    tmp.replace(d / "quantiles.csv.gz")
    shutil.copyfile(out / "cells" / "cells.csv.gz", d / "cells.csv.gz")
    print(f"quantiles: {len(Q)} rows x {len(SC.ARMS)} arms, "
          f"{Q.groupby(['season', 'asof']).ngroups} weeks, read back identical")
    for f in ("quantiles.csv.gz", "cells.csv.gz"):
        print(f"{f}: {(d / f).stat().st_size / 2**20:.1f} MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
