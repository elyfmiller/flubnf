"""Influenza test positivity for the turn watch: national (CDC Respiratory Illnesses Data
Channel, data.cdc.gov seuz-s2cv, from 2022-10) and by state (NSSP commercial laboratories:
Labcorp, Quest and others, data.cdc.gov jqxy-cyu2, from 2024-10).

Usage: python -I positivity.py <out_csv> [--since 2024-08-01]

Writes one row per location and week: location (FIPS, or US), week_end, percent_pos, tests,
positives, source. State rows with fewer than 100 tests in the week, or no test count, are
kept but flagged (low_tests = 1); the turn watch does not read a trend from them. Positive
counts under 10 are suppressed in the source (blank here), and those weeks are not read either.

Positivity is a share of tests, so it moves less with hospital reporting than admission
counts do, but it moves with who gets tested: holiday weeks (the week after Thanksgiving, the
weeks ending late December to early January) shift it. A back-check on national clinical-lab
positivity 2016-17 to 2025-26 (Delphi fluview_clinical, against FluSurv-NET; 2026-12-12):
positivity peaked within a week of hospitalizations in most seasons (range -3 to +3 weeks); its
first drop during the active season (2020-21 and 2021-22 left out: 2020-21 had no season and
2021-22's first drop came 17 weeks early) was a false alarm 5, 5, 7 and 10 weeks early in 4 of
8 seasons, all in weeks ending Jan 4-7 (the post-holiday dip), and came at the peak or a week
after it in the other 4.
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request

import pandas as pd

BASE = "https://data.cdc.gov/resource/"
ABBR = {"AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10",
        "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19",
        "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
        "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35",
        "NY": "36", "NC": "37", "ND": "38", "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44",
        "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
        "WV": "54", "WI": "55", "WY": "56", "PR": "72"}
MIN_TESTS = 100


def get(resource, params):
    rows, off = [], 0
    while True:
        q = urllib.parse.urlencode({**params, "$limit": 50000, "$offset": off})
        with urllib.request.urlopen(f"{BASE}{resource}.json?{q}", timeout=120) as r:
            page = json.load(r)
        rows += page
        if len(page) < 50000:
            return rows
        off += 50000


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("out"), ap.add_argument("--since", default="2024-08-01")
    a = ap.parse_args(argv)
    nat = get("seuz-s2cv", {"$where": f"pathogen='Influenza' AND week_end >= '{a.since}T00:00:00.000'"})
    n = pd.DataFrame(nat)
    n = pd.DataFrame({"location": "US", "week_end": n.week_end.str[:10],
                      "percent_pos": pd.to_numeric(n.percent_test_positivity, errors="coerce"),
                      "tests": pd.NA, "positives": pd.NA, "source": "seuz-s2cv", "low_tests": 0})
    st = get("jqxy-cyu2", {"$where": f"pathogen='Influenza' AND geography_type='state' AND "
                                     f"mmwr_week_end >= '{a.since}T00:00:00.000'"})
    s = pd.DataFrame(st)
    s = s[s.geography_value.isin(ABBR)]
    tests = pd.to_numeric(s.test_count, errors="coerce")
    pos = pd.to_numeric(s.positive_count, errors="coerce")
    s = pd.DataFrame({"location": s.geography_value.map(ABBR), "week_end": s.mmwr_week_end.str[:10],
                      "percent_pos": 100 * pos / tests.where(tests > 0), "tests": tests, "positives": pos,
                      "source": "jqxy-cyu2", "low_tests": (tests.isna() | (tests < MIN_TESTS)).astype(int)})
    out = pd.concat([n, s], ignore_index=True).sort_values(["location", "week_end"])
    out.to_csv(a.out, index=False)
    last = out.week_end.max()
    print(f"wrote {a.out}: {len(out)} rows, {out.location.nunique()} locations, latest week {last}; "
          f"low-test state rows in the latest week: {int(out[(out.week_end == last) & (out.low_tests == 1)].shape[0])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
