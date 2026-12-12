"""The identity check (PREREG.txt, THE CODE): arm G replayed on the new code
at hub 3a83d410 against the shipped Groundhog's record (code f05e70f7).

    identity.py <out_root> <record_root>

<record_root> holds <season>/forecasts.json.gz and cells.csv.gz as
app.core.groundhog.run_season stored them (app/state/groundhog/flusurv in
the checkout that made the record). Passes when, for every season, the
states' relWIS and cell count match to four decimals, and every stored
quantile of every state, week and horizon equals the record's exactly
(the record has no US; G's US rows are left out). Prints the result and
exits 1 on a failure.
"""
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

SEASONS = ("2023-24", "2024-25", "2025-26")


def _forecasts(p: Path) -> dict:
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)["forecasts"]


def main(out_root: str, record_root: str) -> int:
    out, rec = Path(out_root) / "R" / "G", Path(record_root)
    ok, pooled = True, {"new": [], "rec": []}
    for s in SEASONS:
        cn = pd.read_csv(out / s / "cells.csv.gz", dtype={"fips": str})
        cr = pd.read_csv(rec / s / "cells.csv.gz", dtype={"fips": str})
        cn, cr = cn[cn.fips != "US"], cr[cr.fips != "US"]
        pooled["new"].append(cn)
        pooled["rec"].append(cr)
        rn, rr = cn.wis.sum() / cn.base_wis.sum(), cr.wis.sum() / cr.base_wis.sum()
        fn, fr = _forecasts(out / s / "forecasts.json.gz"), _forecasts(rec / s / "forecasts.json.gz")
        n_val = n_diff = 0
        missing = []
        worst = 0.0
        if set(fn) != set(fr):
            missing.append(f"weeks differ: {sorted(set(fn) ^ set(fr))}")
        for asof, locs in fr.items():
            new_locs = {k: v for k, v in fn.get(asof, {}).items() if k != "US"}
            if set(new_locs) != set(locs):
                missing.append(f"{asof}: locations differ "
                               f"{sorted(set(new_locs) ^ set(locs))}")
            for loc, hq in locs.items():
                for h, lv in hq.items():
                    nv = new_locs.get(loc, {}).get(h)
                    if nv is None or set(nv) != set(lv):
                        missing.append(f"{asof} {loc} h{h}: levels differ")
                        continue
                    for L, v in lv.items():
                        n_val += 1
                        if nv[L] != v:
                            n_diff += 1
                            worst = max(worst, abs(nv[L] - v) / max(abs(v), 1e-12))
        good = (round(rn, 4) == round(rr, 4) and len(cn) == len(cr)
                and n_diff == 0 and not missing)
        ok &= good
        print(f"{s}: relWIS new {rn:.4f} record {rr:.4f}; cells {len(cn):,} / "
              f"{len(cr):,}; quantiles {n_val:,} compared, {n_diff:,} differ "
              f"(worst relative {worst:.3g}); "
              f"{len(missing)} structural differences; "
              f"{'PASS' if good else 'FAIL'}")
        for m in missing[:10]:
            print("   ", m)
    cn, cr = pd.concat(pooled["new"]), pd.concat(pooled["rec"])
    rn, rr = cn.wis.sum() / cn.base_wis.sum(), cr.wis.sum() / cr.base_wis.sum()
    good = round(rn, 4) == round(rr, 4) and len(cn) == len(cr)
    ok &= good
    print(f"pooled: relWIS new {rn:.4f} record {rr:.4f}; cells {len(cn):,} / "
          f"{len(cr):,}; {'PASS' if good else 'FAIL'}")
    print("IDENTITY CHECK:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
