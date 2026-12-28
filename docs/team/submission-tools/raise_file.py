"""Raise a finished Oracle file by the expected revision of its newest week, for the weekly comparison (never for the hub).

    python raise_file.py <oracle.csv> <hub clone> <asof> <repo checkout> <out folder> [--cells cells.json] [--start FIPS=weeks ...]
                         [--cap 10] [--cap-mode shrink] [--cap-level larger]

The factors come from estimator.py (same folder or the plan folder) on the hub's releases up to <asof>; the as-of release is
the live target file. Every value is multiplied by the factor of the week the state's forecast starts from, rounded, then
capped again at the run's limit (flubnf.tailcap). The start is the run's weeks_dropped in cells.json; without that file, the
state's last week with a number, or --start 17=1 for a state the run's settings list as set aside (one week before the newest).
The US row is raised too but never counts. The rule these files serve: ../plan-expected-revisions-2026-12/spec.md, section 5.
Writes <name>-raised.csv and <name>-raised.json: factors, pairs, per state the reported and estimated count, the week of its
highest estimated count since October 1 (the latest if tied), and whether it is 3 or more weeks back; whether the round counts
(10 or more such states); the refresh check, the cap, and the sha256 of both files. When no copy can be made, the record holds the
reason alone."""
from __future__ import annotations
import argparse, hashlib, json, math, sys
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "plan-expected-revisions-2026-12")]
import estimator as E

ap = argparse.ArgumentParser(); ap.add_argument("oracle"); ap.add_argument("hub"); ap.add_argument("asof"); ap.add_argument("repo"); ap.add_argument("out")
ap.add_argument("--cap", type=float, default=10.0); ap.add_argument("--start", nargs="*", default=[])
ap.add_argument("--cells"); ap.add_argument("--cap-mode", default="shrink"); ap.add_argument("--cap-level", default="larger"); a = ap.parse_args()
sys.path.insert(0, a.repo)
from flubnf import tailcap as TC

sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
hub, T, out = Path(a.hub), a.asof, Path(a.out); out.mkdir(parents=True, exist_ok=True)
def stop(why):
    json.dump({"asof": T, "no_copy": why}, open(out / f"{Path(a.oracle).stem}-raised.json", "w"), indent=1); sys.exit(why)
read = lambda p: pd.read_csv(p, dtype={"location": str})
live = hub / "target-data/target-hospital-admissions.csv"; now = read(live); now["date"] = now.date.astype(str).str[:10]
if now.date.max() != T: stop(f"the live file ends at {now.date.max()}, not {T}")
arch = hub / "auxiliary-data/target-data-archive"; rel, used, refresh = {T: now}, {T: sha(live)}, "not checked"
for p in sorted(arch.glob("target-hospital-admissions_*.csv")):
    w = p.stem[-10:]
    if not (pd.Timestamp(T) - pd.Timedelta(weeks=9)).strftime("%Y-%m-%d") <= w <= T: continue
    d = read(p); d["date"] = d.date.astype(str).str[:10]
    if d.date.max() != w: print("left out, its newest week is not its date:", p.name); continue
    if w == T:
        tot = lambda x: pd.to_numeric(x[(x.date == T) & (x.location != "US")].value, errors="coerce").sum()
        if tot(d) != tot(now): stop("the hub changed the newest week after its first release: no raised file this week")
        refresh = "same"; continue
    rel[w] = d; used[w] = sha(p)
rec = E.link_factors(rel, T)
if not rec["on"]: stop(rec["why"])
F = rec["factors"]
num = now[pd.to_numeric(now.value, errors="coerce").notna()].groupby("location").date.max()
back = {l: k for l, d in num.items() if (k := round((pd.Timestamp(T) - pd.Timestamp(d)).days / 7))}
if a.cells:
    fips = dict(zip(now.location_name, now.location)); back = {fips[c["location"]]: int(c["weeks_dropped"]) for c in json.loads(Path(a.cells).read_text()) if c["weeks_dropped"]}
back.update({k.zfill(2): int(v) for k, v in (s.split("=") for s in a.start)})
fac = lambda f: F[back.get(f, 0)] if back.get(f, 0) < len(F) else 1.0
est = E.correct(now, rec); y0 = int(T[:4]) - (int(T[5:7]) < 8)
val = lambda d: {l: g.set_index("date").value.astype(float).dropna().sort_index() for l, g in d[d.date >= f"{y0}-10-01"].groupby("location")}
rep, es = val(now), val(est)

q = pd.read_csv(a.oracle, dtype=str); isq = (q.output_type == "quantile") & (q.target == TC.TARGET)
q.loc[isq, "value"] = [str(math.floor(float(v) * fac(l) + .5)) for v, l in zip(q[isq].value, q[isq].location)]
rows = q[isq].to_dict("records"); lim = {l: TC.limit_for(a.cap, rep[l].tolist(), level=a.cap_level) for l in rep}
new, _ = TC.cap_rows(rows, lim, mode=a.cap_mode); capped = sorted({r["location"] + " h" + r["horizon"] for r, n in zip(rows, new) if float(r["value"]) != float(n["value"])})
q.loc[isq, "value"] = [str(int(round(float(n["value"])))) for n in new]
name = Path(a.oracle).stem + "-raised"; q.to_csv(out / f"{name}.csv", index=False)
states = {}
for l in sorted(set(q[isq].location)):
    s = es[l]; hi = s[s == s.max()].index[-1]; k = round((pd.Timestamp(T) - pd.Timestamp(hi)).days / 7)
    states[l] = {"factor": round(fac(l), 5), "starts_weeks_back": back.get(l, 0), "reported": rep[l].get(T), "estimated": s.get(T), "high_week": hi, "weeks_since_high": k, "counts": bool(k >= 3 and l != "US")}
n = [l for l, s in states.items() if s["counts"]]
json.dump({"asof": T, "method": "national-links/1", "links": rec["links"], "factors": F, "pairs": rec["pairs"], "releases": used, "refresh": refresh, "start_from": "cells.json" if a.cells else "last week with a number, and --start",
           "cap": {"n": a.cap, "mode": a.cap_mode, "level": a.cap_level}, "capped_again": capped, "counting_states": n, "round_counts": len(n) >= 10, "states": states,
           "oracle_sha256": sha(a.oracle), "raised_sha256": sha(out / f"{name}.csv")}, open(out / f"{name}.json", "w"), indent=1)
older = {l: k for l, k in back.items() if l in states}
print(f"factor {F[0]:.4f}; {len(states)} locations raised; {len(n)} states with their high 3+ weeks back: {' '.join(n)}; the round {'counts' if len(n) >= 10 else 'does not count'}")
print(f"refresh check: {refresh}; starts from an older week: {older or 'none'}; capped again: {len(capped)}")
