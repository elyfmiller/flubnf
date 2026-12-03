"""NHSN hospital reporting for the latest weeks, from CDC's preliminary weekly
dataset (data.cdc.gov mpgq-jmmr; the older numinclocs column no longer exists),
and last week's growth scaled for the change in reporting.

Usage:
    python -I reporting.py <truth_csv> <since YYYY-MM-DD> [<json_out>] [--states CA,FL,...]

Prints the US share of hospitals reporting per week, the lowest-reporting
jurisdictions in the newest week, and, for the US and the listed states, last
week's reported growth beside the growth after scaling the newest count by the
reporting ratio (previous week's share over the newest week's). The scaling
assumes the hospitals that did not report look like those that did: a crude
guide to whether a flat or falling count is a reporting artifact, not an estimate.
First reports get revised: 2026-11-21's US count went from 13,668 at 74.7%
reporting to 14,824 at 83.0% a week later.
"""
import json
import sys
import urllib.parse
import urllib.request

import pandas as pd

URL = "https://data.cdc.gov/resource/mpgq-jmmr.json"
FIPS = {"US": "USA", "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT",
        "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN",
        "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI",
        "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH", "34": "NJ",
        "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA",
        "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA",
        "53": "WA", "54": "WV", "55": "WI", "56": "WY", "72": "PR"}


def fetch(since):
    q = urllib.parse.urlencode({
        "$select": "weekendingdate,jurisdiction,totalconfflunewadm,totalconfflunewadmhosprep,"
                   "totalconfflunewadmperchosprep",
        "$where": f"weekendingdate >= '{since}T00:00:00.000'", "$limit": "5000"})
    with urllib.request.urlopen(f"{URL}?{q}", timeout=60) as r:
        return json.load(r)


def main(argv):
    states = []
    if "--states" in argv:
        i = argv.index("--states")
        states = argv[i + 1].split(",")
        argv = argv[:i] + argv[i + 2:]
    truth_p, since = argv[0], argv[1]
    raw = fetch(since)
    if len(argv) > 2:
        json.dump(raw, open(argv[2], "w"))
    n = pd.DataFrame(raw)
    n["week"] = n.weekendingdate.str[:10]
    for c in ("totalconfflunewadm", "totalconfflunewadmperchosprep"):
        n[c] = pd.to_numeric(n[c], errors="coerce")
    pct = n.pivot_table(index="jurisdiction", columns="week", values="totalconfflunewadmperchosprep")
    weeks = sorted(pct.columns)
    print("US share of hospitals reporting:", ", ".join(f"{w} {pct.loc['USA', w]:.1f}%" for w in weeks))
    low = pct[weeks[-1]].drop(["AS", "GU", "MP", "VI"], errors="ignore").sort_values().head(10)
    print(f"lowest in {weeks[-1]}:", ", ".join(f"{j} {v:.0f}%" for j, v in low.items()))
    t = pd.read_csv(truth_p, dtype={"location": str})
    t = t[t.date.isin(weeks)].pivot_table(index="location", columns="date", values="value")
    abbr = {v: k for k, v in FIPS.items()}
    print(f"\n{'':5s} {'counts':28s} {'reporting %':16s} growth newest week: reported / scaled")
    for j in ["USA"] + [s for s in states if s != "USA"]:
        loc = abbr.get(j)
        if loc is None or loc not in t.index or j not in pct.index:
            continue
        c, p = t.loc[loc], pct.loc[j]
        if len(weeks) < 2 or weeks[-1] not in c or weeks[-2] not in c:
            continue
        scaled = c[weeks[-1]] * p[weeks[-2]] / p[weeks[-1]]
        print(f"{j:5s} {' '.join(f'{c[w]:.0f}' for w in weeks):28s} "
              f"{' '.join(f'{p[w]:.0f}' for w in weeks):16s} "
              f"{c[weeks[-1]] / c[weeks[-2]]:.2f} / {scaled / c[weeks[-2]]:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
