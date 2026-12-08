"""The Oracle's turn against FluSight-ensemble (PLAN.txt beside this file).

Usage: python -I turn_score.py <data_dir> <out_dir>
<data_dir> holds oracle-quantiles.csv.gz, ensemble/, hub_09c96ec8/{truth.csv,baseline/}.
Writes cells.csv.gz (every source's scored cells with median, h0 median, offsets)
and prints the tables.
"""
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "submission-tools"))
from score_cells import _lv, common_cells, load_truth, read_hub_dir, score  # noqa: E402
from agg import boot_diff  # noqa: E402

SEED = 20261208
ARMS = {"L": "w0.25-k0.7", "W05": "w0.5-k0.8", "F": "F"}
SRC = ["L", "ENS", "W05", "F"]
COLS = ["wis", "base_wis", "log_wis", "base_log_wis"]
SIDES = {"BEFORE": (-2, -1), "AT": (0, 0), "AFTER": (1, 4), "RUNUP": (-99, -3), "TAIL": (5, 99)}


def season_of_date(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"


def load(data):
    truth_p = os.path.join(data, "hub_09c96ec8", "truth.csv")
    truth = load_truth(truth_p)
    base = read_hub_dir(os.path.join(data, "hub_09c96ec8", "baseline"))
    ens = read_hub_dir(os.path.join(data, "ensemble"))
    q = pd.read_csv(os.path.join(data, "oracle-quantiles.csv.gz"), dtype={"location": str})
    q["location"] = q["location"].str.zfill(2)
    q["ref"] = (pd.to_datetime(q["asof"]) + pd.Timedelta(days=7)).dt.strftime("%Y-%m-%d")
    refs = set(q["ref"])
    keys = list(zip(q["ref"], q["location"], q["horizon"].astype(int)))
    lv = [_lv(x) for x in q["quantile"]]
    src = {}
    for name, col in ARMS.items():
        d = defaultdict(dict)
        for k, L, v in zip(keys, lv, q[col].astype(float)):
            d[k][L] = v
        src[name] = dict(d)
    src["ENS"] = {k: v for k, v in ens.items() if k[0] in refs}
    return truth_p, truth, base, src


def peaks(truth_p):
    t = pd.read_csv(truth_p, dtype={"location": str})
    t["date"] = pd.to_datetime(t["date"])
    t = t.dropna(subset=["value"]).sort_values(["location", "date"])
    t["season"] = t["date"].map(season_of_date)
    pk, second = {}, set()
    for (s, loc), g in t.groupby(["season", "location"]):
        g = g.reset_index(drop=True)
        i = int(g["value"].values.argmax())  # first maximum
        pdate, pval = g.loc[i, "date"], g.loc[i, "value"]
        pk[(s, loc)] = pdate
        for j in range(len(g)):
            if abs((g.loc[j, "date"] - pdate).days) < 28:
                continue
            win = g[(g["date"] - g.loc[j, "date"]).abs() <= pd.Timedelta(days=14)]["value"]
            if g.loc[j, "value"] >= 0.8 * pval and g.loc[j, "value"] >= win.max():
                second.add((s, loc))
                break
    return pk, second


def side_of(d):
    for k, (a, b) in SIDES.items():
        if a <= d <= b:
            return k
    return None


def main(data, out):
    truth_p, truth, base, src = load(data)
    cells = common_cells({n: score(d, base, truth) for n, d in src.items()})
    pk, second = peaks(truth_p)
    rows = []
    for n, c in cells.items():
        c = c.copy()
        c["source"] = n
        c["median"] = [src[n][(r, l, h)][0.5] for r, l, h in zip(c.reference_date, c.location, c.horizon)]
        c["h0med"] = [src[n].get((r, l, 0), {}).get(0.5, np.nan) for r, l in zip(c.reference_date, c.location)]
        ref = pd.to_datetime(c.reference_date)
        tgt = ref + pd.to_timedelta(7 * c.horizon, unit="D")
        ts = tgt.map(season_of_date)
        c["tseason"] = ts
        c["d"] = [(r - pk[(s, l)]).days // 7 for r, s, l in zip(ref, ts, c.location)]
        c["d_us"] = [(r - pk[(s, "US")]).days // 7 for r, s in zip(ref, ts)]
        c["double"] = [(s, l) in second for s, l in zip(ts, c.location)]
        rows.append(c)
    allc = pd.concat(rows, ignore_index=True)
    os.makedirs(out, exist_ok=True)
    allc.to_csv(os.path.join(out, "cells.csv.gz"), index=False)
    L = allc[allc.source == "L"]
    print(f"common cells per source {len(L)}; reference weeks {L.reference_date.nunique()}; "
          f"locations {L.location.nunique()}; sources {sorted(allc.source.unique())}")
    sc = set(L.season)
    s1 = sorted(s for s in second if s[0] in sc and s[1] != "US")
    print(f"double-peak jurisdiction-seasons (s1), scored seasons: {len(s1)} {s1}")
    report(allc, "d", "OWN PEAK")
    report(allc, "d_us", "US PEAK", brief=True)
    report(allc[~allc.double], "d", "OWN PEAK, s1 (double peaks out)", brief=True)
    report(allc[allc.location != "72"], "d", "OWN PEAK, s2 (PR out)", brief=True)
    whole(allc)


def stats(c):
    s = c[COLS].sum()
    pos = c[c.truth > 0]
    return {"n": len(c), "rel": s.wis / s.base_wis, "log": s.log_wis / s.base_log_wis,
            "lvl": c["median"].sum() / c.truth.sum(),
            "medr": float(np.median(pos["median"] / pos.truth)) if len(pos) else np.nan,
            "below": float((c.truth < c["median"]).mean()),
            "c50": c.cov50.mean(), "c95": c.cov95.mean()}


def wt(c):
    return c.groupby(["season", "asof"])[COLS].sum()


def verdict(vals_l, vals_e, hi="WORSE", lo="BETTER"):
    if all(a > b for a, b in zip(vals_l, vals_e)):
        return "L " + hi
    if all(a < b for a, b in zip(vals_l, vals_e)):
        return "L " + lo
    return "MIXED"


def report(allc, dcol, title, brief=False):
    allc = allc.copy()
    allc["side"] = allc[dcol].map(side_of)
    seasons = sorted(allc.season.unique())
    print(f"\n==== {title}")
    tab = allc[(allc.source == "L") & (allc.horizon == 3)]
    print("h3 cells per offset and season:")
    print(tab[tab[dcol].between(-2, 4)].groupby([dcol, "season"]).size().unstack(fill_value=0).to_string())
    verd = {}
    for side in ["BEFORE", "AT", "AFTER"] + ([] if brief else ["RUNUP", "TAIL"]):
        for h in ([2, 3] if brief else [2, 3, 0, 1]):
            x = allc[(allc.side == side) & (allc.horizon == h)]
            print(f"\n-- {title} | {side} | h{h}")
            per = {}
            for s in seasons + ["pooled"]:
                xs = x if s == "pooled" else x[x.season == s]
                st = {n: stats(xs[xs.source == n]) for n in SRC}
                per[s] = st
                a, b = xs[xs.source == "L"], xs[xs.source == "ENS"]
                if s == "pooled":
                    dn = boot_diff(wt(a), wt(b), seed=SEED)
                    dl = boot_diff(wt(a), wt(b), log=True, seed=SEED)
                else:
                    dn = boot_diff(wt(a), wt(b), seed=SEED, stratified=False)
                    dl = boot_diff(wt(a), wt(b), log=True, seed=SEED, stratified=False)
                line = " | ".join(f"{n} {st[n]['rel']:.3f}/{st[n]['log']:.3f} lvl {st[n]['lvl']:.2f} "
                                  f"medr {st[n]['medr']:.2f} below {st[n]['below']:.2f} c95 {st[n]['c95']:.2f}"
                                  for n in SRC)
                print(f"  {s:7s} n {st['L']['n']:4d} wk {a.reference_date.nunique():2d} | {line}")
                print(f"          L-ENS natural {dn[0]:+.4f} [{dn[1]:+.4f}, {dn[2]:+.4f}]  log {dl[0]:+.4f} [{dl[1]:+.4f}, {dl[2]:+.4f}]")
            sv = verdict([per[s]["L"]["rel"] for s in seasons], [per[s]["ENS"]["rel"] for s in seasons])
            lv = verdict([per[s]["L"]["lvl"] for s in seasons], [per[s]["ENS"]["lvl"] for s in seasons], "HIGHER", "LOWER")
            verd[(side, h)] = (sv, lv)
            print(f"  VERDICT score: {sv}; level: {lv}")
    print(f"\n-- {title} | verdicts (score; level)")
    for k, v in verd.items():
        print(f"  {k[0]:6s} h{k[1]}: {v[0]}; {v[1]}")
    core = [verd[(s, h)] for s in ["AT", "AFTER"] for h in [2, 3]]
    if all(v == ("L WORSE", "L HIGHER") for v in core):
        overall = "BILL'S PATTERN HELD"
    elif all(v == ("L BETTER", "L LOWER") for v in core):
        overall = "REVERSED"
    else:
        overall = "PARTIAL"
    print(f"  OVERALL (AT and AFTER, h2 and h3): {overall}")
    # Q2
    x = allc[(allc.side == "AFTER") & (allc.horizon == 3) & (allc.source == "ENS")]
    e = [stats(x[x.season == s])["lvl"] for s in seasons]
    q2 = "SHARED" if all(v > 1.2 for v in e) else ("NOT SHARED" if all(v < 1.1 for v in e) else "MIXED")
    print(f"  Q2: ENS AFTER h3 level by season {[round(v, 3) for v in e]} -> {q2}")
    # head to head and timing, by offset
    w = allc[allc[dcol].between(-2, 4)].pivot_table(
        index=["reference_date", "location", "horizon", dcol, "season"], columns="source",
        values=["median", "h0med"]).reset_index()
    print(f"\n-- {title} | by offset: share L median > ENS median (h2, h3); share h3 median > h0 median (L, ENS, W05, F)")
    for dv in range(-2, 5):
        a = w[w[dcol] == dv]
        h2, h3 = a[a.horizon == 2], a[a.horizon == 3]
        up = {n: float((h3[("median", n)] > h3[("h0med", n)]).mean()) for n in SRC}
        print(f"  d {dv:+d} n3 {len(h3):4d}: L>ENS h2 {(h2[('median','L')] > h2[('median','ENS')]).mean():.2f} "
              f"h3 {(h3[('median','L')] > h3[('median','ENS')]).mean():.2f} | rising "
              + " ".join(f"{n} {up[n]:.2f}" for n in SRC))
    if not brief:
        x = allc[(allc.side == "AFTER") & (allc.horizon == 3)]
        g = x.groupby(["location", "source"])[["wis", "base_wis"]].sum().unstack()
        rel = g["wis"] / g["base_wis"]
        worse = int((rel["L"] > rel["ENS"]).sum())
        print(f"\n-- per state, AFTER h3 pooled: L relWIS above ENS in {worse} of {len(rel)} jurisdictions")


def whole(allc):
    print("\n==== WHOLE SEASON (all 84 weeks), h0-h3 together and h3")
    for hs in ([0, 1, 2, 3], [3]):
        x = allc[allc.horizon.isin(hs)]
        for s in sorted(x.season.unique()) + ["pooled"]:
            xs = x if s == "pooled" else x[x.season == s]
            print(f"  h{hs} {s:7s} " + " | ".join(
                f"{n} {stats(xs[xs.source == n])['rel']:.3f} lvl {stats(xs[xs.source == n])['lvl']:.2f}" for n in SRC))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
