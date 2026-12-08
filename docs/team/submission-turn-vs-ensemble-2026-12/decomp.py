"""Post hoc: WIS split into dispersion, overprediction, underprediction for L and ENS
on the frozen plan's cells, by side (own peak), h2 and h3."""
import os, sys, importlib.util, numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location("ts", os.path.join(os.path.dirname(os.path.abspath(__file__)), "turn_score.py"))
ts = importlib.util.module_from_spec(spec); spec.loader.exec_module(ts)
from score_cells import ALPHAS, _lv
truth_p, truth, base, src = ts.load(sys.argv[1])
cells = pd.read_csv(sys.argv[2], dtype={"location": str})
cells = cells[cells.source.isin(["L", "ENS"]) & cells.horizon.isin([2, 3])]
cells["side"] = cells["d"].map(ts.side_of)
def parts(q, y):
    disp = over = under = 0.0
    m = q[0.5]; over += 0.5 * max(m - y, 0); under += 0.5 * max(y - m, 0)
    for a in ALPHAS:
        lo, hi = q[_lv(a / 2)], q[_lv(1 - a / 2)]
        disp += (a / 2) * (hi - lo); over += max(lo - y, 0); under += max(y - hi, 0)
    k = len(ALPHAS) + 0.5
    return disp / k, over / k, under / k, q[_lv(0.975)] - q[_lv(0.025)]
rows = []
for r in cells.itertuples():
    q = src[r.source][(r.reference_date, r.location, r.horizon)]
    d, o, u, w = parts(q, r.truth)
    rows.append((r.source, r.side, r.horizon, r.season, d, o, u, w, r.wis, r.base_wis, r.truth))
x = pd.DataFrame(rows, columns=["src", "side", "h", "season", "disp", "over", "under", "w95", "wis", "base", "truth"])
for side in ["BEFORE", "AT", "AFTER"]:
    for h in [2, 3]:
        print(f"{side} h{h}")
        for s in sorted(x.season.unique()) + ["pooled"]:
            y = x[(x.side == side) & (x.h == h)]; y = y if s == "pooled" else y[y.season == s]
            out = []
            for n in ["L", "ENS"]:
                z = y[y.src == n]; b = z.base.sum()
                out.append(f"{n} disp {z.disp.sum()/b:.3f} over {z.over.sum()/b:.3f} under {z.under.sum()/b:.3f} (sum {z.wis.sum()/b:.3f}) w95/truth {z.w95.sum()/z.truth.sum():.2f}")
            print(f"  {s:7s} " + " | ".join(out))
