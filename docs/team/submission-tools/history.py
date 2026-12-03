"""How a location's counts moved in the weeks after the same point of past
seasons: from the week with the same date offset in each past season (the week
ending nearest the same calendar day, or the Thanksgiving week with
--thanksgiving), the counts at +1 to +4 weeks over that week's count, beside
that week's level and the season's peak.

Usage:
    python -I history.py <truth_csv> <last_week YYYY-MM-DD> [--location US] [--thanksgiving]

The level matters as much as the calendar: at Thanksgiving week 2026 the US was at
17,955, like 2022 (18,136, which peaked the week after), while 2023-25 sat at
4,400-5,200 and grew 3.6-7.2x in four weeks.
"""
import datetime as dt
import sys

import pandas as pd


def thanksgiving_week(year):
    d = dt.date(year, 11, 1)
    thu = [d + dt.timedelta(days=i) for i in range(30) if (d + dt.timedelta(days=i)).weekday() == 3][3]
    return pd.Timestamp(thu + dt.timedelta(days=2))


def main(argv):
    loc = argv[argv.index("--location") + 1] if "--location" in argv else "US"
    tg = "--thanksgiving" in argv
    last = pd.Timestamp(argv[1])
    t = pd.read_csv(argv[0], dtype={"location": str})
    t["date"] = pd.to_datetime(t["date"])
    s = t[t.location == loc].set_index("date").value.sort_index()
    season0 = last.year if last.month >= 8 else last.year - 1
    print(f"{loc}: counts at +1..+4 weeks over the reference week")
    for y in range(2022, season0 + 1):
        if tg:
            w = thanksgiving_week(y)
        else:
            target = last - pd.DateOffset(years=season0 - y)
            w = s.index[abs(s.index - target).argmin()]
        base = s.get(w)
        ratios = [s.get(w + pd.Timedelta(weeks=k)) for k in range(1, 5)]
        season = s[(s.index >= f"{y}-08-01") & (s.index <= f"{y + 1}-07-31")]
        rs = ", ".join("-" if v is None or base in (None, 0) else f"{v / base:.2f}" for v in ratios)
        print(f"  {y}-{(y + 1) % 100:02d}: week {w.date()} level {base:.0f}; {rs}; "
              f"season peak {season.idxmax().date()} at {season.max():.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
