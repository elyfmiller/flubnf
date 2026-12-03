"""The base screen's scores and its rule (PREREG.txt), from run_arm.py's
output.

    score.py <out_root> <n_hub>

FLUBNF_HUB is the scoring hub of R (3a83d410: its settled truth, for the
lower tail); <n_hub> the hub whose 2026-11-28 vintage N read (each state's
record week). Prints the report and writes <out_root>/scores.json.

Cells are the stored scored cells (app.core.groundhog.score_week: the
record's cell rule), the 52 states pooled; the US is reported beside.
relWIS is a ratio of sums over the FluSight baseline's WIS on the same
cells, natural and log scale; coverage is the mean hit over those cells.
ND: as-of dates in November and December. An arm less G is taken on the
cells both scored. Interval: the week-cluster bootstrap, as-of weeks
resampled with replacement within each season, 2,000 resamples, a fresh
numpy default_rng(20261203) for every interval, percentile 95%.

The rule: leave one season out, the arm (G included) with the lowest ND
h2-h3 natural relWIS on the other two seasons pooled is picked and scored
on the held-out season (a tie goes to the arm listed first, G first); the
three held-out seasons joined are the composite. The arm picked on all
three seasons passes when (a) ND h2-h3 natural, composite less G: the
interval's upper end < 0; (b) ALL natural: upper end <= +0.005; (c) ALL
log: point <= +0.005; (d) ALL, that arm's 95% coverage >= 0.90.
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ARMS = ("G", "K05", "K2", "O1", "B4", "A25", "L05", "L1", "T10", "T20")
SEASONS = ("2023-24", "2024-25", "2025-26")
N_ASOF = "2026-11-28"
SEED, B = 20261203, 2000
KEY = ["season", "asof", "fips", "horizon"]


def rel(d, num="wis", den="base_wis"):
    d = d[np.isfinite(d[num]) & np.isfinite(d[den])]
    return float(d[num].sum() / d[den].sum()) if len(d) else float("nan")


def window(d, w):
    return d[d.month.isin((11, 12))] if w == "ND" else d


def hsel(d, hs):
    return d[d.horizon.isin(hs)]


def load_cells(root: Path, arm: str) -> pd.DataFrame:
    parts = []
    for s in SEASONS:
        c = pd.read_csv(root / "R" / arm / s / "cells.csv.gz", dtype={"fips": str})
        c["season"] = s
        parts.append(c)
    c = pd.concat(parts, ignore_index=True)
    c["month"] = pd.to_datetime(c["asof"]).dt.month
    return c


def paired(a: pd.DataFrame, g: pd.DataFrame, num: str, den: str) -> pd.DataFrame:
    """a's and G's cells joined on the cells both scored, finite only."""
    m = a[KEY + [num, den]].merge(g[KEY + [num]], on=KEY, suffixes=("_a", "_g"))
    ok = np.isfinite(m[num + "_a"]) & np.isfinite(m[num + "_g"]) & np.isfinite(m[den])
    return m[ok].rename(columns={num + "_a": "na", num + "_g": "ng", den: "den"})


def diff_ci(m: pd.DataFrame):
    """(point, lo, hi) of relWIS(a) less relWIS(G) on the paired cells."""
    if m.empty:
        return float("nan"), float("nan"), float("nan")
    point = float((m.na.sum() - m.ng.sum()) / m.den.sum())
    w = m.groupby(["season", "asof"])[["na", "ng", "den"]].sum().reset_index()
    rng = np.random.default_rng(SEED)
    groups = [w[w.season == s][["na", "ng", "den"]].to_numpy() for s in SEASONS
              if (w.season == s).any()]
    stats = np.empty(B)
    for b in range(B):
        tot = np.zeros(3)
        for arr in groups:
            tot += arr[rng.integers(0, len(arr), len(arr))].sum(axis=0)
        stats[b] = (tot[0] - tot[1]) / tot[2]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return point, float(lo), float(hi)


def lower_tail(root: Path, arm: str, cells: pd.DataFrame, truth: dict, n2f: dict) -> dict:
    """Share of truths below the 2.5% quantile on the scored state cells
    (ALL, ND) and the median 2.5% quantile over the median at h0."""
    # (cells.asof would be DataFrame.asof, a method)
    scored = set(zip(cells["season"], cells["asof"], cells["fips"],
                     cells["horizon"].astype(int)))
    rows = []
    for s in SEASONS:
        with gzip.open(root / "R" / arm / s / "forecasts.json.gz", "rt", encoding="utf-8") as f:
            F = json.load(f)["forecasts"]
        for asof, locs in F.items():
            T = pd.Timestamp(asof)
            for loc, hq in locs.items():
                fips = n2f.get(loc)
                if not fips or fips == "US":
                    continue
                for h, lv in hq.items():
                    if (s, asof, fips, int(h)) not in scored:
                        continue
                    y = truth.get((fips, T + pd.Timedelta(days=7 * (int(h) + 1))))
                    rows.append((T.month, int(h), float(y), lv[repr(0.025)], lv[repr(0.5)]))
    R = pd.DataFrame(rows, columns=["month", "h", "y", "lo", "med"])
    out = {}
    for w in ("ALL", "ND"):
        d = R[R.month.isin((11, 12))] if w == "ND" else R
        out[w] = {"below_q025": float(np.mean(d.y < d.lo)),
                  "h0_q025_over_median": float(np.median((d.lo / d.med)[d.h == 0]))}
    return out


def n_readout(root: Path, arm: str, n_hub: Path, n2f: dict) -> dict | None:
    p = root / "N" / arm / "2026-27" / "forecasts.json.gz"
    if not p.exists():
        return None
    with gzip.open(p, "rt", encoding="utf-8") as f:
        J = json.load(f)
    F, A = J["forecasts"][N_ASOF], J["anchors"][N_ASOF]
    v = pd.read_csv(n_hub / "auxiliary-data" / "target-data-archive"
                    / f"target-hospital-admissions_{N_ASOF}.csv", dtype={"location": str})
    v["location"] = v.location.str.zfill(2)
    v["value"] = pd.to_numeric(v.value, errors="coerce")
    best = v.groupby("location").value.max().to_dict()
    T3 = pd.Timestamp(N_ASOF) + pd.Timedelta(days=28)
    growth, above, us = [], [], None
    for loc, hq in F.items():
        q = hq.get("3")
        a = A.get(loc)
        if not q or not a or not a["anchor"] > 0:
            continue
        med = q[repr(0.5)]
        k = (T3 - pd.Timestamp(a["anchor_date"])).days / 7
        if loc == "US":
            us = {"h3_median": med, "last_count": a["anchor"],
                  "h3_over_last": med / a["anchor"],
                  "h3_over_record": med / best.get("US", np.nan)}
            continue
        growth.append((med / a["anchor"]) ** (1 / k))
        if med > best.get(n2f.get(loc), np.inf):
            above.append(loc)
    g = np.asarray(growth)
    return {"us": us, "states": len(g),
            "weekly_growth_median": float(np.median(g)),
            "weekly_growth_p10_p90": [float(np.percentile(g, 10)),
                                      float(np.percentile(g, 90))],
            "states_above_record": sorted(above)}


def main(out_root: str, n_hub: str) -> int:
    from app.core import groundhog as gh, scoring
    root, n_hub = Path(out_root), Path(n_hub)
    n2f = gh._name2fips()
    truth = scoring.load_truth()[0]
    cells = {a: load_cells(root, a) for a in ARMS}
    st = {a: c[c.fips != "US"] for a, c in cells.items()}
    us = {a: c[c.fips == "US"] for a, c in cells.items()}
    res = {"arms": {}, "diff_vs_G": {}, "us": {}}
    say = print

    say("EVERY ARM, the 52 states (relWIS natural / log; coverage 50 / 80 / 95; cells)")
    for w in ("ALL", "ND"):
        for hs, name in (((0, 1, 2, 3), "all h"), ((0, 1), "h0-h1"), ((2, 3), "h2-h3")):
            say(f"\n{w}, {name}:")
            for a in ARMS:
                d = hsel(window(st[a], w), hs)
                row = {"natural": rel(d), "log": rel(d, "log_wis", "base_log_wis"),
                       "cov50": float(d.cov50.mean()), "cov80": float(d.cov80.mean()),
                       "cov95": float(d.cov95.mean()), "cells": int(len(d)),
                       "by_season": {s: rel(d[d.season == s]) for s in SEASONS}}
                res["arms"].setdefault(a, {}).setdefault(w, {})[name] = row
                say(f"  {a:4s} {row['natural']:.4f} / {row['log']:.4f}; "
                    f"{row['cov50']:.3f} / {row['cov80']:.3f} / {row['cov95']:.3f}; "
                    f"{row['cells']:,}; by season "
                    + ", ".join(f"{v:.4f}" for v in row["by_season"].values()))
    say("\nBY HORIZON, natural relWIS (ALL | ND):")
    for a in ARMS:
        byh = {w: {h: rel(hsel(window(st[a], w), (h,))) for h in range(4)} for w in ("ALL", "ND")}
        res["arms"][a]["by_horizon"] = byh
        say(f"  {a:4s} " + " ".join(f"{v:.4f}" for v in byh["ALL"].values()) + " | "
            + " ".join(f"{v:.4f}" for v in byh["ND"].values()))

    say("\nEACH ARM LESS G on common cells (point [95% interval]):")
    for a in ARMS[1:]:
        r = {}
        for w, hs, num, den, tag in (("ND", (2, 3), "wis", "base_wis", "ND h2-h3 natural"),
                                     ("ND", (2, 3), "log_wis", "base_log_wis", "ND h2-h3 log"),
                                     ("ALL", (0, 1, 2, 3), "wis", "base_wis", "ALL natural"),
                                     ("ALL", (0, 1, 2, 3), "log_wis", "base_log_wis", "ALL log")):
            m = paired(hsel(window(st[a], w), hs), hsel(window(st["G"], w), hs), num, den)
            r[tag] = diff_ci(m)
        res["diff_vs_G"][a] = r
        say(f"  {a:4s} " + "; ".join(f"{k} {p:+.4f} [{lo:+.4f}, {hi:+.4f}]"
                                     for k, (p, lo, hi) in r.items()))

    say("\nTHE US (natural relWIS, ALL | ND h2-h3):")
    for a in ARMS:
        res["us"][a] = {"ALL": rel(us[a]), "ND h2-h3": rel(hsel(window(us[a], "ND"), (2, 3)))}
        say(f"  {a:4s} {res['us'][a]['ALL']:.4f} | {res['us'][a]['ND h2-h3']:.4f}")

    say("\nTHE LOWER TAIL (truth below the 2.5% quantile ALL | ND; h0 median q2.5/q50):")
    res["lower_tail"] = {}
    for a in ARMS:
        lt = lower_tail(root, a, st[a], truth, n2f)
        res["lower_tail"][a] = lt
        say(f"  {a:4s} {lt['ALL']['below_q025']:.3f} | {lt['ND']['below_q025']:.3f}; "
            f"{lt['ALL']['h0_q025_over_median']:.3f}")

    # the rule
    def nd23(d):
        return rel(hsel(window(d, "ND"), (2, 3)))
    picks = {}
    for s in SEASONS:
        others = [x for x in SEASONS if x != s]
        sc = {a: nd23(st[a][st[a].season.isin(others)]) for a in ARMS}
        picks[s] = min(ARMS, key=lambda a: (sc[a], ARMS.index(a)))
    full = {a: nd23(st[a]) for a in ARMS}
    pick = min(ARMS, key=lambda a: (full[a], ARMS.index(a)))
    comp = pd.concat([st[picks[s]][st[picks[s]].season == s] for s in SEASONS],
                     ignore_index=True)
    g = st["G"]
    ta = diff_ci(paired(hsel(window(comp, "ND"), (2, 3)), hsel(window(g, "ND"), (2, 3)),
                        "wis", "base_wis"))
    tb = diff_ci(paired(comp, g, "wis", "base_wis"))
    tc = diff_ci(paired(comp, g, "log_wis", "base_log_wis"))
    cov = float(st[pick].cov95.mean())
    tests = {"a": ta[2] < 0, "b": tb[2] <= 0.005, "c": tc[0] <= 0.005, "d": cov >= 0.90}
    passes = pick != "G" and all(tests.values())
    res["rule"] = {"fold_picks": picks, "pick_on_all_three": pick,
                   "nd_h23_on_all_three": full,
                   "a_nd_h23_natural": ta, "b_all_natural": tb, "c_all_log": tc,
                   "d_pick_cov95": cov, "tests": tests, "passes": passes}
    say("\nTHE RULE")
    say(f"  fold picks (held-out season: arm): {picks}")
    say(f"  picked on all three seasons: {pick}")
    say(f"  (a) ND h2-h3 natural, composite less G {ta[0]:+.4f} [{ta[1]:+.4f}, {ta[2]:+.4f}]: "
        f"{'holds' if tests['a'] else 'fails'}")
    say(f"  (b) ALL natural {tb[0]:+.4f} [{tb[1]:+.4f}, {tb[2]:+.4f}]: "
        f"{'holds' if tests['b'] else 'fails'}")
    say(f"  (c) ALL log {tc[0]:+.4f} [{tc[1]:+.4f}, {tc[2]:+.4f}]: "
        f"{'holds' if tests['c'] else 'fails'}")
    say(f"  (d) {pick}'s ALL 95% coverage {cov:.3f}: {'holds' if tests['d'] else 'fails'}")
    say(f"  RESULT: {pick + ' replaces the shipped weighting' if passes else 'G stays'}")

    say("\nN, round 2026-12-05 (as-of 2026-11-28), not scored:")
    res["N"] = {}
    for a in ARMS:
        n = n_readout(root, a, n_hub, n2f)
        res["N"][a] = n
        if n is None:
            say(f"  {a:4s} not run")
            continue
        u = n["us"] or {}
        say(f"  {a:4s} US h3 median {u.get('h3_median', float('nan')):,.0f} = "
            f"{u.get('h3_over_last', float('nan')):.2f}x the last count, "
            f"{u.get('h3_over_record', float('nan')):.2f}x the record; states' weekly "
            f"growth to h3 {n['weekly_growth_median']:.3f} "
            f"[{n['weekly_growth_p10_p90'][0]:.3f}, {n['weekly_growth_p10_p90'][1]:.3f}]; "
            f"{len(n['states_above_record'])} states' h3 median above their record")

    d = res["diff_vs_G"]
    nd = {a: d[a]["ND h2-h3 natural"][0] for a in ARMS[1:]}
    usx = {a: ((res["N"].get(a) or {}).get("us") or {}).get("h3_over_last") for a in ARMS}
    pred = {
        "P1": all(nd[a] <= -0.005 for a in ("T10", "T20")),
        "P2": all(abs(nd[a]) <= 0.010 for a in ("K05", "K2", "O1", "B4")),
        "P3": all(abs(d[a]["ALL natural"][0]) <= 0.010 for a in ARMS[1:]),
        "P4": (None if any(usx[a] is None for a in ("L05", "L1", "T10", "T20")) else
               all(usx[a] < 3.0 for a in ("L05", "L1"))
               and all(usx[a] > 3.0 for a in ("T10", "T20"))),
        "P5": not passes,
    }
    res["predictions"] = pred
    say("\nPREDICTIONS: " + "; ".join(f"{k} {'holds' if v else ('n/a' if v is None else 'fails')}"
                                     for k, v in pred.items()))
    (root / "scores.json").write_text(json.dumps(res, indent=1, default=str) + "\n",
                                      encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
