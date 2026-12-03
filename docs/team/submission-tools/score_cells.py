"""Per-cell scoring for the Model lane's screens, written independently of the
console (app/core/scoring.py) and the Model lane's scorers.

FluSight's cell rule: settled truth (finite, >= 0) at target_end_date =
reference_date + 7 * horizon; a forecast holding the median with every
quantile finite; FluSight-baseline scored on the same cell. State cells only
(the US row left out). WIS over the 23 FluSight levels (median plus 11 central
intervals), log WIS on log(x + 1), coverage inclusive. Week sums come out as
(season, asof, n, wis, base_wis, log_wis, base_log_wis, cov50, cov80, cov95),
asof = reference_date - 7.

Checked (2026-11-27): WIS and log WIS equal flubnf.wis on 3,000 random cells
(largest relative difference 5e-16); on hub 09c96ec8 it scores the width
screen's 17,466 cells in all 84 weeks and its baseline totals equal the
screen's to stored rounding.
"""
import glob
import math
import os
from collections import defaultdict

import pandas as pd

TARGET = "wk inc flu hosp"
ALPHAS = (0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)


def _lv(x):
    return round(float(x), 4)


def wis(q, y):
    """q: {level: value}. Returns WIS, or None when a level is missing."""
    try:
        m = q[0.5]
        tot = 0.5 * abs(y - m)
        for a in ALPHAS:
            lo, hi = q[_lv(a / 2)], q[_lv(1 - a / 2)]
            tot += (a / 2) * ((hi - lo) + (2 / a) * max(lo - y, 0.0) + (2 / a) * max(y - hi, 0.0))
    except KeyError:
        return None
    return tot / (len(ALPHAS) + 0.5)


def log_wis(q, y):
    f = lambda v: math.log(max(float(v), 0.0) + 1.0)
    return wis({L: f(v) for L, v in q.items()}, f(y))


def covered(q, y, lo, hi):
    return int(q[_lv(lo)] <= y <= q[_lv(hi)])


def scoreable(q):
    return bool(q) and 0.5 in q and all(math.isfinite(v) for v in q.values())


def load_truth(path):
    t = pd.read_csv(path, dtype={"location": str})
    return {(r.location, str(r.date)): float(r.value) for r in t.itertuples()}


def read_quantiles(frame):
    """Hub model-output rows -> {(ref, loc, h): {level: value}} for the target's
    quantile rows at horizons 0 to 3."""
    f = frame[(frame.target == TARGET) & (frame.output_type == "quantile")
              & frame.horizon.between(0, 3)]
    out = defaultdict(dict)
    for r in f.itertuples():
        out[(str(r.reference_date), str(r.location).zfill(2), int(r.horizon))][_lv(r.output_type_id)] = float(r.value)
    return out


def read_hub_dir(d):
    """Every hub CSV in a folder (e.g. a FluSight-baseline model-output folder)."""
    parts = [pd.read_csv(p, dtype={"location": str, "output_type_id": str})
             for p in sorted(glob.glob(os.path.join(d, "*.csv")))]
    f = pd.concat(parts)
    f = f[f.output_type == "quantile"].copy()
    f["output_type_id"] = f.output_type_id.astype(float)
    return read_quantiles(f)


def season_of(ref):
    y, m = int(ref[:4]), int(ref[5:7])
    s = y if m >= 8 else y - 1
    return f"{s}-{(s + 1) % 100:02d}"


def score(model_q, base_q, truth, states_only=True):
    """One row per scored cell."""
    rows = []
    for (ref, loc, h), q in model_q.items():
        if states_only and loc == "US":
            continue
        end = (pd.Timestamp(ref) + pd.Timedelta(days=7 * h)).strftime("%Y-%m-%d")
        y = truth.get((loc, end))
        if y is None or not math.isfinite(y) or y < 0 or not scoreable(q):
            continue
        b = base_q.get((ref, loc, h))
        bw = wis(b, y) if b and scoreable(b) else None
        w = wis(q, y)
        if bw is None or w is None or not math.isfinite(bw):
            continue
        rows.append({"season": season_of(ref), "reference_date": ref,
                     "asof": (pd.Timestamp(ref) - pd.Timedelta(days=7)).strftime("%Y-%m-%d"),
                     "location": loc, "horizon": h, "truth": y,
                     "wis": w, "base_wis": bw, "log_wis": log_wis(q, y), "base_log_wis": log_wis(b, y),
                     "cov50": covered(q, y, .25, .75), "cov80": covered(q, y, .1, .9),
                     "cov95": covered(q, y, .025, .975)})
    return pd.DataFrame(rows)


def week_sums(cells):
    g = cells.groupby(["season", "asof"])
    out = g[["wis", "base_wis", "log_wis", "base_log_wis", "cov50", "cov80", "cov95"]].sum()
    out.insert(0, "n", g.size())
    return out.reset_index()


def common_cells(cells_by_arm):
    """Each arm's cells restricted to the cells every arm scored."""
    key = ["reference_date", "location", "horizon"]
    common = None
    for c in cells_by_arm.values():
        k = set(map(tuple, c[key].values))
        common = k if common is None else common & k
    return {a: c[[tuple(r) in common for r in c[key].values]] for a, c in cells_by_arm.items()}
