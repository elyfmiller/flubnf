"""One round's forecast shape: each arm's median and 97.5% quantile at
h0-h3 beside the shipped Oracle's, and how many locations' medians rise
then fall inside the four weeks, for O, S05, S1 and FluSight-ensemble.
Reads only the tracker's record and the hub; changes nothing.

    shape.py <out_root> <round> [<csv out>]

FLUBNF_HUB names the hub checkout (track.ps1 leaves it at cdcepi main).
Medians and 97.5% quantiles are the values after the output stage (the
`value` column of forecasts.csv.gz), the rows a round would send.

Two readings of "rises then falls", both printed:
  inside   the h0-h3 medians peak at h1 or h2, strictly above both h0
           and h3;
  from the last count
           the path (last count, h0, h1, h2, h3) peaks at h0, h1 or h2,
           strictly above both the last count and h3.
Locations: the 50 states, DC and Puerto Rico (52), and the US alone.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

TARGET = "wk inc flu hosp"
ARMS = ["O", "S05", "S1"]


def _hub(hub: Path, model: str, R: str) -> pd.DataFrame | None:
    p = hub / "model-output" / model / f"{R}-{model}.csv"
    if not p.is_file():
        return None
    d = pd.read_csv(p, dtype={"location": str, "output_type_id": str})
    d = d[(d.target == TARGET) & (d.output_type == "quantile")].copy()
    return pd.DataFrame({"arm": model, "location": d.location.astype(str),
                         "horizon": d.horizon.astype(int),
                         "level": d.output_type_id.astype(float),
                         "value": d.value.astype(float)})


def _wide(F: pd.DataFrame, level: float) -> pd.DataFrame:
    g = F[(F.level.round(4) == level) & F.horizon.between(0, 3)]
    return g.pivot_table(index=["arm", "location"], columns="horizon", values="value")


def _rise_fall(m: pd.DataFrame, last: pd.Series) -> pd.DataFrame:
    """Per (arm, location): the two readings, True or False."""
    out = pd.DataFrame(index=m.index)
    h = m[[0, 1, 2, 3]]
    top = h.max(axis=1)
    arg = h.idxmax(axis=1)
    out["inside"] = arg.isin([1, 2]) & (top > h[0]) & (top > h[3])
    lc = pd.Series([last.get(loc) for _, loc in m.index], index=m.index, dtype=float)
    path = pd.concat([lc.rename(-1), h], axis=1)
    ptop = path.max(axis=1)
    parg = path.idxmax(axis=1)
    out["from_last"] = parg.isin([0, 1, 2]) & (ptop > path[-1]) & (ptop > path[3])
    out.loc[lc.isna(), "from_last"] = False
    return out


def main() -> None:
    out_root, R = Path(sys.argv[1]), sys.argv[2]
    csv_out = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    hub = Path(os.environ["FLUBNF_HUB"])
    d = out_root / "rounds" / R
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    from app.core import groundhog as gh
    n2f = gh._name2fips()
    f2n = {f: n for n, f in n2f.items()}
    last = pd.Series({n2f.get(k, k): v for k, v in meta["last_count"].items()}, dtype=float)

    F = pd.read_csv(d / "forecasts.csv.gz", dtype={"location": str})
    F = F[["arm", "location", "horizon", "level", "value"]]
    parts = [F]
    ens = _hub(hub, "FluSight-ensemble", R)
    if ens is not None:
        parts.append(ens.assign(arm="ensemble"))
    A = pd.concat(parts, ignore_index=True)
    sources = ARMS + (["ensemble"] if ens is not None else [])

    med, hi = _wide(A, 0.5), _wide(A, 0.975)
    rf = _rise_fall(med, last)

    print(f"round {R}: as-of {meta['asof']}, run folder {meta['source_folder']}, "
          f"hub {os.popen(f'git -C {hub} rev-parse --short=8 HEAD').read().strip()}")
    print("\nThe US, medians and 97.5% at h0-h3 (last count "
          f"{last.get('US', float('nan')):,.0f}):")
    print("| source | med h0 | med h1 | med h2 | med h3 | 97.5% h0 | 97.5% h1 | 97.5% h2 | 97.5% h3 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for s in sources:
        if (s, "US") in med.index:
            m, q = med.loc[(s, "US")], hi.loc[(s, "US")]
            print(f"| {s} | " + " | ".join(f"{m[h]:,.0f}" for h in range(4)) + " | "
                  + " | ".join(f"{q[h]:,.0f}" for h in range(4)) + " |")

    print("\nThe 52 (states, DC, Puerto Rico): each source's median over the "
          "locations of value / last count, and the rise-then-fall counts:")
    print("| source | locations | med h0 x | med h3 x | 97.5% h3 x | "
          "rises then falls inside h0-h3 | from the last count |")
    print("|---|---|---|---|---|---|---|")
    rows = []
    for s in sources:
        idx = [(s, loc) for loc in med.loc[s].index if loc != "US"] if s in med.index.get_level_values(0) else []
        if not idx:
            continue
        locs = [loc for _, loc in idx]
        lv = last.reindex(locs).values
        m0 = med.loc[idx][0].values / lv
        m3 = med.loc[idx][3].values / lv
        q3 = hi.loc[idx][3].values / lv
        r = rf.loc[idx]
        print(f"| {s} | {len(idx)} | {pd.Series(m0).median():.2f} | {pd.Series(m3).median():.2f} | "
              f"{pd.Series(q3).median():.2f} | {int(r.inside.sum())} | {int(r.from_last.sum())} |")
        for loc in locs + (["US"] if (s, "US") in med.index else []):
            m, q = med.loc[(s, loc)], hi.loc[(s, loc)]
            rows.append({"source": s, "location": loc, "name": f2n.get(loc, loc),
                         "last_count": last.get(loc),
                         **{f"median_h{h}": m[h] for h in range(4)},
                         **{f"q975_h{h}": q[h] for h in range(4)},
                         "rises_then_falls_inside": bool(rf.loc[(s, loc), "inside"]),
                         "rises_then_falls_from_last": bool(rf.loc[(s, loc), "from_last"])})
    for s in ARMS[1:]:
        both = rf.loc[s].join(rf.loc["O"].add_suffix("_O"))
        both = both[both.index != "US"]
        gained = sorted(f2n.get(x, x) for x in both.index[both.inside & ~both.inside_O])
        print(f"\n{s}: rises then falls inside h0-h3 where O does not: {len(gained)}"
              + (f" ({', '.join(gained)})" if gained else ""))
    if csv_out is not None:
        pd.DataFrame(rows).to_csv(csv_out, index=False, float_format="%.6g")
        print(f"\nwrote {csv_out}")


if __name__ == "__main__":
    main()
