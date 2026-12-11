"""The quantile file for the stage arms' width read: the weight screen's O
(w0.25-k0.7) beside the level screen's S05, S1, B05 and B1, on the same
401,856 rows (season, as-of week, location, horizon, quantile).

    join_stage.py <repo root> <out .csv.gz>
"""
import os
import sys

import pandas as pd

K = ["season", "asof", "location", "horizon", "quantile"]
STAGE = ["S05", "S1", "B05", "B1"]


def main(root: str, out: str) -> int:
    team = os.path.join(root, "docs", "team")
    w = pd.read_csv(os.path.join(team, "model-oracle-weight-screen-2026-11", "data",
                                 "quantiles.csv.gz"), dtype={"location": str})
    s = pd.read_csv(os.path.join(team, "model-level-screen-2026-12", "data",
                                 "oracle-quantiles.csv.gz"), dtype={"location": str})
    s = s.rename(columns={"level": "quantile"})
    m = w[K + ["w0.25-k0.7"]].merge(s[K + STAGE], on=K, how="inner", validate="one_to_one")
    if not len(m) == len(w) == len(s) or m[STAGE].isna().any().any():
        sys.exit(f"the two screens' rows differ: {len(w)} weight screen, {len(s)} level screen, "
                 f"{len(m)} joined")
    m.to_csv(out, index=False, compression={"method": "gzip", "mtime": 0})
    print(f"{len(m):,} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
