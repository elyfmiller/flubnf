"""Turn watch: where each location stands against its season peak, and whether this
round's forecast window (target weeks T+1..T+4 after the last data week T) is likely
to hold it. Zones by k = peak week - T: RUNUP k >= 5, WLATE k 3-4, WEARLY k 1-2 (the
Oracle's worst offsets in the turn diagnostic), PAST k <= 0. Features: g1 (latest over
previous week), stage (season-to-date over the median past season total, as the
Oracle's seed rule), level (latest over the median past peak). An analogue table from
2022-23 to 2025-26 (state-weeks Oct-Mar, settled truth, leave-season-out) gives zone
odds, read three ways (raw g1; g1 scaled for NHSN reporting; g1 times the state's own
last revision). Limits (reviewed 2026-12-09, Opus and Fable): December-only skill
+0.32 pooled (+0.08 to +0.50 by season); the early-peak odds describe a 2022-like
season (in the first December week a peak 1-2 weeks ahead happened only in 2022-23);
p(PAST) holds in December only at >= 0.85, so a past call also needs two falling
first-report weeks and reporting that held. Compare growth like for like (g1ff: first
report over first report): the latest week is a first report, revised up 4-9% a week
later nationally this season.

  python -I turnwatch.py backtest <truth_csv>
  python -I turnwatch.py report <new_truth_csv> <old_truth_csv> <nhsn_json> <ensemble_csv> <oracle_csv> <groundhog_csv> [<out_csv>] [--positivity <positivity.py csv>]
"""
import json
import os
import sys

import numpy as np
import pandas as pd

SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26"]
ZONES = ["RUNUP", "WLATE", "WEARLY", "PAST"]
G1B = [-np.inf, 0.9, 1.0, 1.1, 1.25, 1.5, np.inf]
STB = [-np.inf, 0.10, 0.20, 0.35, 0.50, np.inf]
MINN = 15
MIN_WEEKS = 35


def season_of(d):
    y = d.year if d.month >= 8 else d.year - 1
    return f"{y}-{str(y + 1)[2:]}"


def load(path):
    t = pd.read_csv(path, dtype={"location": str})
    t["date"] = pd.to_datetime(t["date"])
    t["season"] = t["date"].map(season_of)
    return t.sort_values(["location", "date"])


def season_stats(t):
    """{(loc, season): (total, peak value, peak date)} for complete seasons."""
    out = {}
    for (loc, s), g in t.groupby(["location", "season"]):
        v = g.dropna(subset=["value"])
        if s in SEASONS and len(v) >= MIN_WEEKS and v.value.sum() > 0:
            i = int(v.value.values.argmax())
            out[(loc, s)] = (float(v.value.sum()), float(v.value.iloc[i]), v.date.iloc[i])
    return out


def zone(k):
    return "RUNUP" if k >= 5 else "WLATE" if k >= 3 else "WEARLY" if k >= 1 else "PAST"


def feats(g, i, ref_seasons, stats, loc):
    """Features at row i of one location-season series g (sorted, finite values)."""
    y = g.value.values
    tot = [stats[(loc, s)][0] for s in ref_seasons if (loc, s) in stats]
    pk = [stats[(loc, s)][1] for s in ref_seasons if (loc, s) in stats]
    if i < 2 or y[i - 1] <= 0 or y[i - 2] <= 0 or not tot:
        return None
    dd = g.date.values
    if (dd[i] - dd[i - 1]) != np.timedelta64(7, "D") or (dd[i - 1] - dd[i - 2]) != np.timedelta64(7, "D"):
        return None
    return {"g1": y[i] / y[i - 1], "g2": y[i - 1] / y[i - 2],
            "stage": y[: i + 1].sum() / np.median(tot), "level": y[i] / np.median(pk),
            "y": y[i], "y1": y[i - 1]}


def past_rows(t, exclude=None):
    """exclude: a held-out season left out of every row's normalisers (back-test)."""
    stats = season_stats(t)
    rows = []
    st = t[(t.location != "US") & t.season.isin(SEASONS)].dropna(subset=["value"])
    for (loc, s), g in st.groupby(["location", "season"]):
        if (loc, s) not in stats:
            continue
        g = g.reset_index(drop=True)
        peak = stats[(loc, s)][2]
        others = [x for x in SEASONS if x != s and x != exclude]
        for i in range(len(g)):
            d = g.date.iloc[i]
            if not ((d.month >= 10) or (d.month <= 3)):
                continue
            f = feats(g, i, others, stats, loc)
            if f is None or f["y1"] < 10:
                continue
            k = (peak - d).days // 7
            sday = (d - pd.Timestamp(f"{int(s[:4])}-08-01")).days
            rows.append({"location": loc, "season": s, "date": d, "sday": sday, **f, "k": k, "zone": zone(k)})
    r = pd.DataFrame(rows)
    r["gb"] = pd.cut(r.g1, G1B, right=False, labels=False)
    r["sb"] = pd.cut(r.stage, STB, right=False, labels=False)
    return r


def table(train):
    base = train.zone.value_counts(normalize=True).reindex(ZONES, fill_value=0)
    cell = {k: (g.zone.value_counts(normalize=True).reindex(ZONES, fill_value=0), len(g))
            for k, g in train.groupby(["gb", "sb"])}
    global CELL_SEASONS
    CELL_SEASONS = {k: g.groupby("season").zone.agg(lambda z: z.value_counts().to_dict()).to_dict()
                    for k, g in train.groupby(["gb", "sb"])}
    marg = {k: (g.zone.value_counts(normalize=True).reindex(ZONES, fill_value=0), len(g))
            for k, g in train.groupby("gb")}
    return base, cell, marg


def predict(tab, gb, sb):
    base, cell, marg = tab
    if (gb, sb) in cell and cell[(gb, sb)][1] >= MINN:
        return cell[(gb, sb)][0], cell[(gb, sb)][1], "cell"
    if gb in marg and marg[gb][1] >= MINN:
        return marg[gb][0], marg[gb][1], "g1 only"
    return base, 0, "base"


def brier(p, z):
    o = np.array([1.0 if x == z else 0.0 for x in ZONES])
    return float(((np.asarray(p) - o) ** 2).sum())


def backtest(truth):
    t = load(truth)
    r = past_rows(t)
    print(f"past state-weeks {len(r)}; by season {r.season.value_counts().sort_index().to_dict()}")
    print("zone shares, all seasons:", r.zone.value_counts(normalize=True).reindex(ZONES).round(3).to_dict())
    allp = []
    for s in SEASONS:
        rx = past_rows(t, exclude=s)
        tr, te = rx[rx.season != s], r[r.season == s]
        tab = table(tr)
        bs_m, bs_b, src = [], [], []
        for x in te.itertuples():
            p, n, how = predict(tab, x.gb, x.sb)
            bs_m.append(brier(p, x.zone)); bs_b.append(brier(tab[0], x.zone)); src.append(how)
            allp.append({"season": s, "zone": x.zone, **{f"p_{z}": float(p[z]) for z in ZONES}})
        print(f"  held out {s}: n {len(te)}  Brier table {np.mean(bs_m):.3f}  base {np.mean(bs_b):.3f}  "
              f"skill {1 - np.mean(bs_m) / np.mean(bs_b):+.3f}  (cells {src.count('cell')}, g1-only {src.count('g1 only')}, base {src.count('base')})")
    a = pd.DataFrame(allp)
    print("December weeks only (season day within 21 days of Dec 5), base = the training seasons' shares in those weeks:")
    CUR = 126
    dec = []
    for s in SEASONS:
        rx = past_rows(t, exclude=s)
        tr = rx[(rx.season != s)]
        te = r[(r.season == s) & r.sday.between(CUR - 21, CUR + 21)]
        tab = table(tr)
        bd = tr[tr.sday.between(CUR - 21, CUR + 21)].zone.value_counts(normalize=True).reindex(ZONES, fill_value=0)
        bm = [brier(predict(tab, x.gb, x.sb)[0], x.zone) for x in te.itertuples()]
        bb = [brier(bd, x.zone) for x in te.itertuples()]
        for x in te.itertuples():
            pp = predict(tab, x.gb, x.sb)[0]
            dec.append({"zone": x.zone, **{f"p_{z}": float(pp[z]) for z in ZONES}})
        print(f"  held out {s}: n {len(te)}  Brier table {np.mean(bm):.3f}  December base {np.mean(bb):.3f}  skill {1 - np.mean(bm) / np.mean(bb):+.3f}")
    dd = pd.DataFrame(dec)
    for z in ["WEARLY", "PAST"]:
        dd["b"] = pd.cut(dd[f"p_{z}"], [0, .1, .2, .35, .5, .7, .85, 1.01], right=False)
        c = dd.groupby("b", observed=True).apply(lambda g: (round(g[f'p_{z}'].mean(), 2), round((g.zone == z).mean(), 2), len(g)))
        print(f"  December calibration {z}: " + "; ".join(f"{v[0]}->{v[1]} ({v[2]})" for v in c.values))
    print("calibration of p(WEARLY) and p(PAST), held-out (predicted bin -> observed share, n):")
    for z in ["WEARLY", "PAST", "RUNUP"]:
        a["b"] = pd.cut(a[f"p_{z}"], [0, .1, .2, .35, .5, .7, 1.01], right=False)
        c = a.groupby("b", observed=True).apply(lambda g: (round(g[f'p_{z}'].mean(), 2), round((g.zone == z).mean(), 2), len(g)))
        print(f"  {z}: " + "; ".join(f"{v[0]}->{v[1]} ({v[2]})" for v in c.values))
    tab = table(r)
    print("\nfull table (all four seasons): g1 bin x stage bin -> zone shares RUNUP/WLATE/WEARLY/PAST (n)")
    gl = ["<0.9", "0.9-1.0", "1.0-1.1", "1.1-1.25", "1.25-1.5", ">=1.5"]
    sl = ["<.10", ".10-.20", ".20-.35", ".35-.50", ">=.50"]
    for gi, gname in enumerate(gl):
        line = []
        for si, sname in enumerate(sl):
            if (gi, si) in tab[1]:
                p, n = tab[1][(gi, si)]
                line.append(f"{sname}: {'/'.join(f'{v:.2f}' for v in p.values)} ({n})")
        print(f"  g1 {gname:9s} " + " | ".join(line))
    return r


def report(new, old, nhsn, ens, orc, ghg):
    t, t0 = load(new), load(old)
    r = past_rows(t)
    tab = table(r)
    stats = season_stats(t)
    T = t.dropna(subset=["value"]).date.max()
    print(f"data through {T.date()}; forecast window target weeks {(T + pd.Timedelta(days=7)).date()} .. {(T + pd.Timedelta(days=28)).date()}")
    rep = pd.DataFrame(json.load(open(nhsn)))
    rep["date"] = pd.to_datetime(rep.weekendingdate).dt.tz_localize(None)
    rep["share"] = rep.totalconfflunewadmperchosprep.astype(float)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from reporting import FIPS
    e = pd.read_csv(ens, dtype={"location": str, "output_type_id": str})
    e = e[(e.target == "wk inc flu hosp") & (e.output_type == "quantile") & (pd.to_numeric(e.output_type_id, errors="coerce") == 0.5)]
    files = {"ORC": orc, "GHG": ghg}
    sub = {}
    for k, f in files.items():
        x = pd.read_csv(f, dtype={"location": str, "output_type_id": str})
        sub[k] = x[(x.target == "wk inc flu hosp") & (x.output_type == "quantile") & (pd.to_numeric(x.output_type_id, errors="coerce") == 0.5)]
    out = []
    cur = t[t.season == "2026-27"].dropna(subset=["value"])
    for loc, g in cur.groupby("location"):
        g = g.reset_index(drop=True)
        i = len(g) - 1
        if g.date.iloc[i] != T:
            continue
        f = feats(g, i, SEASONS, stats, loc)
        if f is None:
            continue
        gb = int(pd.cut([f["g1"]], G1B, right=False, labels=False)[0])
        sb = int(pd.cut([f["stage"]], STB, right=False, labels=False)[0])
        p, n, how = predict(tab, gb, sb)
        prev_old = t0[(t0.location == loc) & (t0.date == T - pd.Timedelta(days=7))].value
        prev2_old = t0[(t0.location == loc) & (t0.date == T - pd.Timedelta(days=14))].value
        # like for like: this week's first report over last week's first report, and last
        # week's first report over the week before as it stood then
        g1ff = g.value.iloc[i] / float(prev_old.iloc[0]) if len(prev_old) and prev_old.iloc[0] > 0 else np.nan
        g1prev = (float(prev_old.iloc[0]) / float(prev2_old.iloc[0])
                  if len(prev_old) and len(prev2_old) and prev2_old.iloc[0] > 0 else np.nan)
        rv = g.value.iloc[i - 1] / float(prev_old.iloc[0]) if len(prev_old) and prev_old.iloc[0] > 0 else np.nan
        ab = FIPS.get(loc, loc)
        rs = rep[rep.jurisdiction == ab].set_index("date").share
        sh_T = rs.get(T, np.nan); sh_1 = rs.get(T - pd.Timedelta(days=7), np.nan)
        g1a = f["g1"] * (sh_1 / sh_T) if sh_T and sh_1 and sh_T > 0 else np.nan
        def rd(gv):
            if not np.isfinite(gv):
                return p * np.nan
            return predict(tab, int(pd.cut([gv], G1B, right=False, labels=False)[0]), sb)[0]
        pa = rd(g1a)
        g1r = f["g1"] * rv if np.isfinite(rv) else np.nan
        pr = rd(g1r)
        el = e[e.location == loc].set_index("horizon").value.astype(float)
        bend = el.get(3, np.nan) / el.get(0, np.nan) if 0 in el.index else np.nan
        eh0 = el.get(0, np.nan) / g.value.iloc[i] if g.value.iloc[i] > 0 else np.nan
        oh0 = {k: (v[v.location == loc].set_index("horizon").value.astype(float).get(0, np.nan) / g.value.iloc[i])
               for k, v in sub.items()}
        out.append({"loc": loc, "name": g.location_name.iloc[i],
                    "last4": "/".join(f"{v:.0f}" for v in g.value.values[-4:]),
                    "g1": f["g1"], "g1adj": g1a, "g2": f["g2"], "rep": sh_T, "rep1": sh_1, "rev": rv,
                    "stage": f["stage"], "level": f["level"], "ens_bend": bend, "ens_h0": eh0,
                    "orc_h0": oh0["ORC"], "ghg_h0": oh0["GHG"],
                    **{z: float(p[z]) for z in ZONES}, "n": n, "how": how,
                    **{f"{z}_adj": float(pa[z]) for z in ZONES},
                    "g1rev": g1r, "g1ff": g1ff, "g1prev": g1prev, **{f"{z}_rev": float(pr[z]) for z in ZONES},
                    "cell_seasons": CELL_SEASONS.get((gb, sb), {}), "level_": f["level"]})
    o = pd.DataFrame(out)
    W3 = o[["WEARLY", "WEARLY_adj", "WEARLY_rev"]]
    P3 = o[["PAST", "PAST_adj", "PAST_rev"]]
    o["WE_mean"] = W3.mean(axis=1)
    o["WE_min"], o["WE_max"] = W3.min(axis=1), W3.max(axis=1)
    # In the first December week of 2022-23 to 2025-26, a peak 1-2 weeks ahead happened only
    # in 2022-23 (12 of 52 states; 0 of 156 otherwise): the flag describes a 2022-like season.
    o["early_flag"] = np.where(o.WE_min >= 0.30, "FLAG (if 2022-like): peak may be in next 2 weeks",
                       np.where(o.WE_max < 0.10, "unlikely", "uncertain"))
    # a past call needs the table (>= 0.85 on all three readings), two falling first-report
    # weeks running, and reporting that did not collapse (>= 70% and not down 10 points)
    bad_rep = (o.rep < 70) | ((o.rep1 - o.rep) >= 10)
    two_down = (o.g1ff < 1) & (o.g1prev < 1)
    table_past = P3.min(axis=1) >= 0.85
    o["past_call"] = np.where(table_past & two_down & ~bad_rep, "likely past peak",
                     np.where((table_past | two_down) & bad_rep, "past? check reporting",
                     np.where(table_past | two_down, "possibly past (one reading)", "not established")))
    o["slowing"] = o.g1ff < o.g1prev - 0.05
    if POSITIVITY:
        o = add_positivity(o, T, bad_rep, two_down)
    pd.set_option("display.width", 250)
    cols = ["name", "last4", "g1", "g1adj", "g2", "rep", "rev", "stage", "level", "ens_bend", "ens_h0",
            "orc_h0", "ghg_h0", "RUNUP", "WLATE", "WEARLY", "PAST", "n", "how",
            "WEARLY_adj", "PAST_adj", "g1rev", "WEARLY_rev", "WE_mean", "g1ff", "g1prev", "early_flag", "past_call", "slowing"]
    if POSITIVITY:
        cols += ["pos_last", "pos_chg", "pos_note"]
    o = pd.concat([o[o["loc"] == "US"], o[o["loc"] != "US"].sort_values("WE_mean", ascending=False)])
    print(o[cols].to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    o.to_csv(OUT, index=False)
    return o


def holiday_week(T):
    """The week after Thanksgiving week, and weeks ending Dec 24 to Jan 17: visit and testing
    patterns shift, so a one- or two-week move in positivity reads weakly. (Jan 17, not Jan 10:
    8 of the 17 state firings before the peak in 2024-25 and 2025-26 were in the week ending
    2025-01-11.)"""
    nov1 = pd.Timestamp(f"{T.year}-11-01")
    thanksgiving = nov1 + pd.Timedelta(days=(3 - nov1.weekday()) % 7 + 21)
    after = thanksgiving + pd.Timedelta(days=2 + 7)  # Saturday ending the following week
    return T == after or (T.month == 12 and T.day >= 24) or (T.month == 1 and T.day <= 17)


def add_positivity(o, T, bad_rep, two_down):
    """Influenza test positivity (positivity.py: national seuz-s2cv, states from commercial
    laboratories jqxy-cyu2). A CONFIRMATION signal, not a lead. Back-check 2026-12-12 on
    2024-25 and 2025-26 against NHSN admission peaks (final data, 104 state-seasons): 56 had no
    readable three-week run at all (suppressed counts, under 100 tests), so the state signal is
    often missing. Of the 43 that fell two weeks running at some point, the first fall came at
    the peak in 3, 1-2 weeks after it in 26, 3+ weeks after in 1, and 3-15 weeks BEFORE it in
    13 (30%; 8 of the 17 pre-peak firings in the week ending 2025-01-11). With admissions also
    falling two weeks, 1 of 201 firings came before the peak. Nationally the fall came 1 week
    after the peak in both seasons. So it can back a past-peak call, never make one.

    Rules: a state week is read only with 100+ tests and an unsuppressed positive count; a
    two-week fall counts only if each week is lower and the total fall exceeds twice its
    binomial standard error (the US rows have percents only, so there it is each week lower).
    pos_chg is the last two weeks over the two before: pooled positives over tests for
    states (readable weeks only, two in each pair), the ratio of mean percents for the US.
    The call is never made from positivity: "likely past peak" gets "(positivity confirms)"
    added, and "possibly past (one reading)" from two falling admission weeks gets
    "(positivity agrees)" added; the table rule (>= 0.85 on all three readings) stands."""
    p = pd.read_csv(POSITIVITY, dtype={"location": str})
    p["week_end"] = pd.to_datetime(p.week_end)
    if "positives" not in p:
        p["positives"] = np.nan
    hol = " (holiday week)" if holiday_week(T) else ""
    last, chg, note, down2 = [], [], [], []
    for loc in o["loc"]:
        g = p[(p.location == loc) & (p.week_end <= T)].sort_values("week_end").tail(4)
        if g.empty:
            last.append(np.nan), chg.append(np.nan), note.append("no data"), down2.append(False)
            continue
        if g.week_end.iloc[-1] != T:
            last.append(np.nan), chg.append(np.nan), down2.append(False)
            note.append(f"stale (latest {g.week_end.iloc[-1]:%Y-%m-%d})")
            continue
        us = loc == "US"
        read = g.percent_pos.notna() & (g.low_tests == 0)
        if not us:
            read &= g.tests.notna() & g.positives.notna()
        if len(g) < 4 or read.iloc[-3:].sum() < 3:
            last.append(g.percent_pos.iloc[-1] if read.iloc[-1] else np.nan), chg.append(np.nan)
            note.append("too few tests"), down2.append(False)
            continue
        v = g.percent_pos.where(read).values
        if us:
            now, before = np.nanmean(v[-2:]), (np.nanmean(v[:2]) if read.iloc[:2].any() else np.nan)
            big = True
        else:
            r = g[read]
            a, b = r[r.week_end > g.week_end.iloc[1]], r[r.week_end <= g.week_end.iloc[1]]
            now = a.positives.sum() / a.tests.sum()
            before = b.positives.sum() / b.tests.sum() if len(b) == 2 else np.nan
            n3, n1 = g.tests.iloc[-3], g.tests.iloc[-1]
            se = np.sqrt(v[-3] * (100 - v[-3]) / n3 + v[-1] * (100 - v[-1]) / n1)
            big = (v[-3] - v[-1]) > 2 * se
        d2 = bool(v[-1] < v[-2] < v[-3]) and big
        d1 = bool(v[-1] < v[-2])
        last.append(v[-1]), chg.append(now / before if before > 0 else np.nan), down2.append(d2)
        note.append(("falling 2 weeks" if d2 else "falling 1 week" if d1 else "rising or flat") + hol)
    o["pos_last"], o["pos_chg"], o["pos_note"] = last, chg, note
    agree = pd.Series(down2, index=o.index) & ~bad_rep
    o["past_call"] = np.where(agree & (o.past_call == "likely past peak"), "likely past peak (positivity confirms)",
                     np.where(agree & two_down & (o.past_call == "possibly past (one reading)"),
                              "possibly past (one reading; positivity agrees)", o.past_call))
    return o


OUT = "turnwatch_out.csv"
CELL_SEASONS = {}
POSITIVITY = None

if __name__ == "__main__":
    if "--positivity" in sys.argv:
        i = sys.argv.index("--positivity")
        POSITIVITY = sys.argv[i + 1]
        del sys.argv[i:i + 2]
    if len(sys.argv) > 8:
        OUT = sys.argv[8]
    if sys.argv[1] == "backtest":
        backtest(sys.argv[2])
    else:
        report(*sys.argv[2:8])
