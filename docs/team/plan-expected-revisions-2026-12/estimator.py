"""Reference implementation: raise the newest four weeks of NHSN flu admissions by what past releases gained.

A release is the hub's target file as it stood in one data week; `releases` maps that data week (ISO Saturday) to its
frame (columns date, location, value; US row included). Only releases dated at or before the as-of week are read.
The result is an ESTIMATE of what the weeks will read once settled, never reported data.

    link_factors(releases, asof)   -> the four week-to-week gains and the pairs behind them
    correct(release, record)       -> a copy of the as-of release with its newest four weeks raised
Run: python estimator.py <folder of target-hospital-admissions_<week>.csv> <asof>
"""
from __future__ import annotations
import math, statistics, sys
from pathlib import Path
import pandas as pd

WEEKS = 4            # weeks corrected: the as-of week (lag 0) and the three before it
PAIRS = 4            # newest consecutive-release pairs used
MIN_PAIRS = 3        # fewer at any lag: correction off
WINDOW_WEEKS = 8     # a pair's older release is at most this many weeks before the as-of
MIN_LOCATIONS = 40   # a pair counts for a lag only with this many locations in both releases
MIN_TOTAL = 500      # ... and this many admissions in the older one
FACTOR_RANGE = (1.0, 1.25)   # each week's factor; never lowers a count


def _week(asof: str, back: int) -> str:
    return (pd.Timestamp(asof) - pd.Timedelta(days=7 * back)).strftime("%Y-%m-%d")


def _values(release: pd.DataFrame, week: str) -> pd.Series:
    d = release[release["date"].astype(str).str[:10] == week]
    v = pd.to_numeric(d["value"], errors="coerce")
    v.index = d["location"].astype(str).str.zfill(2)
    return v[v.notna() & (v.index != "US")]


def link_factors(releases, asof: str) -> dict:
    """{"on", "why", "links" [f0..f3], "factors" [F0..F3], "pairs" [[(older, newer, ratio), ...] per lag]}."""
    links, used = [], []
    for lag in range(WEEKS):
        rows = []
        for back in range(1, WINDOW_WEEKS + 1):
            older, newer = _week(asof, back), _week(asof, back - 1)
            if older not in releases or newer not in releases:
                continue
            week = _week(older, lag)
            a, b = _values(releases[older], week), _values(releases[newer], week)
            both = a.index.intersection(b.index)
            if len(both) < MIN_LOCATIONS or a[both].sum() < MIN_TOTAL:
                continue
            rows.append((older, newer, float(b[both].sum() / a[both].sum())))
            if len(rows) == PAIRS:
                break
        used.append(rows)
        links.append(statistics.median(r for _, _, r in rows) if len(rows) >= MIN_PAIRS else None)
    rec = {"asof": asof, "on": None not in links, "why": "", "links": links, "pairs": used,
           "factors": [1.0] * WEEKS}
    if not rec["on"]:
        rec["why"] = f"fewer than {MIN_PAIRS} usable release pairs in the last {WINDOW_WEEKS} weeks"
        return rec
    lo, hi = FACTOR_RANGE
    for lag in range(WEEKS):
        rec["factors"][lag] = min(max(math.prod(links[lag:]), lo), hi)
    return rec


def correct(release: pd.DataFrame, rec: dict, keep=()) -> pd.DataFrame:
    """The as-of release with value (and weekly_rate) raised for its newest four weeks. Blank and missing rows stay as
    they are, 0 stays 0. `keep`: (location, week) pairs left as reported (a week the forecaster set aside)."""
    out = release.copy()
    out["value"] = pd.to_numeric(out["value"], errors="coerce").astype(float)
    week = out["date"].astype(str).str[:10]
    loc = out["location"].astype(str).str.zfill(2)
    for lag, f in enumerate(rec["factors"]):
        if f == 1.0:
            continue
        rows = (week == _week(rec["asof"], lag)) & out["value"].notna()
        if keep:
            rows &= ~pd.Series([(l, w) in set(keep) for l, w in zip(loc, week)], index=out.index)
        old = out.loc[rows, "value"]
        new = (old * f + 0.5).map(math.floor).astype(float)
        out.loc[rows, "value"] = new
        if "weekly_rate" in out:
            r = pd.to_numeric(out.loc[rows, "weekly_rate"], errors="coerce")
            out.loc[rows, "weekly_rate"] = (r * new / old).where(old > 0, r)
    return out


if __name__ == "__main__":
    folder, asof = Path(sys.argv[1]), sys.argv[2]
    rel = {p.name[-14:-4]: pd.read_csv(p, dtype={"location": str})
           for p in sorted(folder.glob("target-hospital-admissions_*.csv")) if p.name[-14:-4] <= asof}
    rec = link_factors(rel, asof)
    print("as-of", asof, "on" if rec["on"] else "OFF: " + rec["why"])
    for lag in range(WEEKS):
        f = rec["links"][lag]
        print(f"lag {lag} ({_week(asof, lag)}): link {'-' if f is None else format(f, '.5f')}, factor {rec['factors'][lag]:.5f};",
              ", ".join(f"{a[5:]}>{b[5:]} {r:.4f}" for a, b, r in rec["pairs"][lag]))
    c = correct(rel[asof], rec)
    for name, l in (("US", "US"), ("California", "06"), ("Illinois", "17"), ("Wyoming", "56"), ("Massachusetts", "25"), ("Oregon", "41")):
        g = lambda d: [d[(d.location == l) & (d.date == _week(asof, k))].value.tolist() for k in range(WEEKS)]
        print(name, "reported", sum(g(rel[asof]), []), "corrected", sum(g(c), []))
    n = [_week(asof, k) for k in range(WEEKS)]
    s = c[c.location != "US"]; print("sum of corrected states:", [s[s.date == w].value.sum() for w in n])
