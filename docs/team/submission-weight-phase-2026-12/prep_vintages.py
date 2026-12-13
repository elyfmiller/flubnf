"""Weekly hub target-data vintages, per location. A commit's file is valid if it has no
duplicate (location, date) keys. For each location, rel(loc, W) is the earliest valid commit
(UTC) whose latest date for that location is W: the release for week W as a Wednesday saw it.
Writes releases.csv.gz: loc, W, sha, when_utc, and that release's season series (date, value)
for the season of W. Read-only on the hub clone. Usage: prep_vintages.py <out_dir>"""
import io, subprocess, sys
import pandas as pd
HUB = "/home/user/flusight-forecast-hub"; F = "target-data/target-hospital-admissions.csv"
out = sys.argv[1]
log = subprocess.run(["git", "-C", HUB, "log", "--format=%H %cI", "--", F],
                     capture_output=True, text=True, check=True).stdout.split("\n")
season = lambda d: d.year if d.month >= 8 else d.year - 1
meta, rel = [], {}
commits = sorted(((pd.Timestamp(w).tz_convert("UTC"), h) for h, w in (l.split() for l in log if l)))
for when, sha in commits:
    txt = subprocess.run(["git", "-C", HUB, "show", f"{sha}:{F}"], capture_output=True, text=True).stdout
    try:
        d = pd.read_csv(io.StringIO(txt), dtype={"location": str})
    except Exception:
        meta.append((sha, when, "unreadable", 0, 0)); continue
    if not {"date", "location", "value"} <= set(d.columns):
        meta.append((sha, when, "columns", 0, 0)); continue
    d["date"] = pd.to_datetime(d["date"]); d["location"] = d.location.str.zfill(2)
    dup = int(d.duplicated(["location", "date"]).sum())
    states = d[d.location != "US"].location.nunique()
    if dup:
        meta.append((sha, when, f"skipped: {dup} duplicate keys", states, dup)); continue
    meta.append((sha, when, "valid", states, 0))
    d = d.dropna(subset=["value"])
    for loc, g in d.groupby("location"):
        W = g.date.max()
        if (loc, W) in rel:
            continue
        s = season(W)
        g = g[g.date.map(season) == s][["date", "value"]]
        rel[(loc, W)] = g.assign(loc=loc, W=W, sha=sha, when_utc=when)
pd.DataFrame(meta, columns=["sha", "when_utc", "status", "states", "dups"]).to_csv(f"{out}/commits.csv", index=False)
R = pd.concat(rel.values(), ignore_index=True)
R.to_csv(f"{out}/releases.csv.gz", index=False)
m = pd.DataFrame(meta, columns=["sha", "when_utc", "status", "states", "dups"])
print(len(m), "commits;", (m.status == "valid").sum(), "valid;", m[m.status != "valid"].status.value_counts().to_dict())
print(len(rel), "location releases; weeks", R.W.min().date(), "to", R.W.max().date())
