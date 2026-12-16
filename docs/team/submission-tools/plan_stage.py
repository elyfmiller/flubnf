"""Per-horizon plan and staging for one model's picked (mixed) file, as agreed 2026-12-16 by the lane
and the independent reviewer (consensus_1.md points 3, 4, 9).

Per location: a horizon goes in while the picked run's median is within 1.5x either way of the
reference, from h0 upward without gaps. Reference, by the number of leading teams in for that
location: 5 or more, the leading teams' median alone; 3-4, the leading teams' median or the field
median (either passes); under 3, the field median. The field is every other team's file (FluSight
hub files and NAU_PyBNF set apart). Locations in --out are left out whole. The US row follows the
same rule. Rows are copied verbatim from the picked file, in its order.

--add loc:h,... are Ely's hand calls by name: the location goes in through horizon h (h0 to h, no
gaps) even where the limit cuts it earlier. They are counted apart from the rule's total and
noted in the plan. A hand call on a location in --out, or one the picked file has no rows for,
stops the script.

Prints, per model, the leaders-per-location tiers and the state-target totals (50 states and DC,
204 at most) under this rule, under leaders-only (leaders' median where 3 or more are in, else the
field) and under either-reference everywhere, so the cost of each choice is visible.

Usage: plan_stage.py <field_dir> <leaders,...> <picked.csv> <mix.txt> <model_id> <out_dir> [--out a,b] [--add loc:h,...]
Writes <out_dir>/plan_<model_id>.csv and <out_dir>/<model_id>/<reference_date>-<model_id>.csv."""
import sys, glob, os, re
import numpy as np, pandas as pd

a = sys.argv[1:]
if len(a) < 6: sys.exit(__doc__)
fdir, leaders, picked, mixtxt, model, outdir = a[0], a[1].split(","), a[2], a[3], a[4], a[5]
a = a[6:]; drop = []; add = {}
while a:
    if a[0] == "--out": drop = a[1].split(","); a = a[2:]
    elif a[0] == "--add": add = {k: int(v) for k, v in (x.split(":") for x in a[1].split(","))}; a = a[2:]
    else: sys.exit(f"unknown option {a[0]}")
for k, h in add.items():
    if k in drop: sys.exit(f"--add {k}:{h}: {k} is also in --out")
    if h not in range(4): sys.exit(f"--add {k}:{h}: horizon must be 0-3")
H = list(range(4))
def med(p):
    d = pd.read_csv(p, dtype={"location": str, "output_type_id": str})
    d = d[(d.output_type == "quantile") & (d.target == "wk inc flu hosp")]
    d = d.assign(horizon=pd.to_numeric(d.horizon).astype(int))
    d = d[d.horizon.between(0, 3)]
    return d[pd.to_numeric(d.output_type_id) == 0.5].pivot_table(index="location", columns="horizon", values="value")
team = {os.path.basename(p)[11:-4]: med(p) for p in sorted(glob.glob(os.path.join(fdir, "*.csv")))
        if "-FluSight-" not in p and "NAU_PyBNF" not in p}
lead = {k: v for k, v in team.items() if k in leaders}
run = {}
for line in open(mixtxt):
    m = re.match(r"(\d\d|US)\s+\S+\s+(\S+)\s", line)
    if m: run[m.group(1)] = m.group(2)
raw = pd.read_csv(picked, dtype={"location": str, "output_type_id": str})
o = med(picked)
def refs(l):
    L = [v.loc[l] for v in lead.values() if l in v.index]
    A = [v.loc[l] for v in team.values() if l in v.index]
    lm = pd.concat(L, axis=1).median(axis=1) if L else None
    fm = pd.concat(A, axis=1).median(axis=1)
    return len(L), lm, fm
def within(x, r): return r is not None and pd.notna(r) and pd.notna(x) and 1 / 1.5 <= x / r <= 1.5
def contig(ok):
    hs = []
    for h in H:
        if not ok[h]: break
        hs.append(h)
    return hs
for k in add:
    if k not in o.index: sys.exit(f"--add {k}:{add[k]}: the picked file has no rows for {k}")
rows, tot = [], {"rule": 0, "leaders-only": 0, "either": 0, "hand": 0}
tiers = {"5+": 0, "3-4": 0, "<3": 0}
for l in o.index:
    n, lm, fm = refs(l)
    tier = "5+" if n >= 5 else ("3-4" if n >= 3 else "<3")
    x = o.loc[l].reindex(H)
    okL = [within(x[h], lm[h]) if lm is not None else False for h in H]
    okF = [within(x[h], fm[h]) for h in H]
    okE = [okL[h] or okF[h] for h in H]
    rule = okL if tier == "5+" else (okE if tier == "3-4" else okF)
    lonly = okL if n >= 3 else okF
    out = l in drop
    hs = [] if out else contig(rule)
    nrule = len(hs)
    if l in add and add[l] + 1 > nrule:
        if x.reindex(range(add[l] + 1)).isna().any(): sys.exit(f"--add {l}:{add[l]}: the picked file has no h0-h{add[l]} median for {l}")
        hs = list(range(add[l] + 1))
    if l not in ("US", "72"):
        tiers[tier] += 1
        if not out:
            tot["rule"] += nrule; tot["hand"] += len(hs) - nrule; tot["leaders-only"] += len(contig(lonly)); tot["either"] += len(contig(okE if n >= 3 else okF))
    rl = "/".join(f"{x[h] / lm[h]:.2f}" for h in H) if lm is not None and n >= 3 else "-"
    rf = "/".join(f"{x[h] / fm[h]:.2f}" for h in H)
    rows.append({"model": model, "location": l, "run": run.get(l, "?"), "horizons": ",".join(map(str, hs)),
                 "leaders_in": n, "reference": {"5+": "leaders", "3-4": "leaders or field", "<3": "field"}[tier],
                 "over_leaders": rl, "over_field": rf, "note": "left out by list" if out else (f"hand call through h{hs[-1]} (limit: {nrule} horizons)" if len(hs) > nrule else ("" if len(hs) == 4 else ("none within 1.5x at h0" if not hs else f"cut at h{len(hs)}")))})
P = pd.DataFrame(rows)
os.makedirs(os.path.join(outdir, model), exist_ok=True)
P.to_csv(os.path.join(outdir, f"plan_{model}.csv"), index=False)
keep = {(r.location, int(h)) for r in P.itertuples() for h in r.horizons.split(",") if h != ""}
hz = pd.to_numeric(raw.horizon).astype(int)
st = raw[[(l, h) in keep for l, h in zip(raw.location, hz)]]
rd = str(raw.reference_date.iloc[0])
sp = os.path.join(outdir, model, f"{rd}-{model}.csv")
st.to_csv(sp, index=False)
print(f"{model}: teams in {len(team)}, leading teams in {len(lead)}; locations by leaders in: " + ", ".join(f"{k} {v}" for k, v in tiers.items()))
print(f"  state targets (states+DC): this rule {tot['rule']}, leaders-only {tot['leaders-only']}, either {tot['either']}"
      + (f"; hand calls +{tot['hand']}, staged {tot['rule'] + tot['hand']}" if add else ""))
S = P[~P.location.isin(["US", "72"])]
print("  per horizon (staged): " + ", ".join(f"h{h} {sum(1 for v in S.horizons if str(h) in v.split(','))}" for h in H)
      + f"; US {P.loc[P.location == 'US', 'horizons'].iloc[0] if (P.location == 'US').any() else '-'}")
print("  partial: " + "; ".join(f"{r.location} h{r.horizons}" for r in P.itertuples() if r.horizons and len(r.horizons.split(',')) < 4))
if add: print("  hand calls: " + "; ".join(f"{r.location} {r.note}" if r.note.startswith("hand call") else f"{r.location} already in through h{add[r.location]} by the limit, no change"
                                       for r in P.itertuples() if r.location in add))
print("  out: " + ", ".join(f"{r.location} ({r.note})" for r in P.itertuples() if not r.horizons))
print(f"  wrote {sp}: {len(st)} rows, {st.location.nunique()} locations")
