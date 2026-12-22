"""Per-location pick among one model's console runs, toward the leading teams (Decided 2026-12-16).
For each location: the reference is, per horizon, the median of the leading teams' medians when at
least 3 of them are in for that location, else the median of every other team in (FluSight hub
files and NAU_PyBNF set apart). A run is eligible at a location unless its phase check flags a
plausibility failure there (outside the phase's range, falls then rises, falls while still growing,
97.5% over the record multiple, below the week before the drop) or its h3 median is above the
location's highest week in the truth file; a hand check ("TOP may come from a reporting drop") and
the run-up flat-or-higher flag are left to the location-level leave-out list. Locations in --allow
have their flags cleared by hand (all runs eligible). Among eligible runs the nearest by the mean
over h0-h3 of |log(run median / reference)| gives the whole location (all horizons and quantiles,
rows verbatim). The first run listed is the base: it is kept unless another eligible run is nearer
by more than --margin (default 0.01 as Decided 12-16; 0.05 is the joint recommendation of 12-16);
if the base is not eligible, the nearest eligible run, ties within 0.01 to the order listed. A run
without all of h0-h3 at a location is not eligible there. Each phase-check file must belong to its
run: its printed medians must match the run's medians, else the tool stops. With --members, a run is also not
eligible where its h3 median is more than 1.5x either way from Spencer's member reference (median of
the NAU members' h3 medians in <dir> and --other, our other model's file; 3 or more in and the
reference at least 10), so the pick keeps a location the member table would otherwise drop. No eligible run: left out. Locations in
--out are left out. Nothing in any row is changed.
--bases A,B names several runs as equal bases: at each location the base is the nearest eligible
one of them (no margin between them).
Usage: mix.py <field_dir> <leaders,...> <truth_csv> <out.csv> [--out a,b] [--allow a,b] [--margin m] [--bases A,B] [--members dir --other csv] label=run.csv:phase_check.txt ..."""
import sys, glob, os, re
import numpy as np, pandas as pd
a = sys.argv[1:]; fdir, leaders, truth_p, outp = a[0], a[1].split(","), a[2], a[3]; a = a[4:]
drop, allow, mdir, other, margin, bases = [], [], None, None, 0.01, []
while a and a[0].startswith("--"):
    if a[0] == "--out": drop = a[1].split(",")
    elif a[0] == "--allow": allow = a[1].split(",")
    elif a[0] == "--members": mdir = a[1]
    elif a[0] == "--other": other = a[1]
    elif a[0] == "--margin": margin = float(a[1])
    elif a[0] == "--bases": bases = a[1].split(",")
    else: sys.exit(f"unknown option {a[0]}")
    a = a[2:]
runs = []
for x in a:
    lab, rest = x.split("=", 1); p, pc = rest.split(":", 1); runs.append((lab, p, pc))
t = pd.read_csv(truth_p, dtype={"location": str}); rec = t.groupby("location").value.max()
OK_FLAGS = ("TOP may come from a reporting drop: hand-check", "flat-or-higher fails")
if set(bases) - {lab for lab, _, _ in runs}: sys.exit(f"--bases names a run not given: {bases}")
bases = bases or [runs[0][0]]
def flags(pc, p):
    model = os.path.basename(p).split("-", 3)[-1].replace(".csv", "")
    sec = [s for s in open(pc).read().split("==== ") if s.split("\n")[0].strip().endswith(model + ".csv")][0]
    out, meds = {}, {}
    for line in sec.split("\n"):
        m = re.match(r"\s*(\w\w)\s+.+?\s+(TOP|RUNUP|PAST|UNREADABLE)\s+[\d.]+\s+[\d.]+\s+[\d.]+\s+(\S+)\s+[\d.]+\s+(FAIL|ok)\s+(.*)$", line)
        if m:
            meds[m.group(1)] = [float(x) for x in m.group(3).split("/")]
            fl = [f.strip() for f in m.group(5).split(";") if f.strip() and f.strip() != "ok"]
            bad = [f for f in fl if f not in OK_FLAGS]
            if bad: out[m.group(1)] = "; ".join(bad)
    if not meds: sys.exit(f"{pc}: no location lines read for {model}")
    return out, meds
def med(p):
    d = pd.read_csv(p, dtype={"location": str, "output_type_id": str})
    d = d[(d.output_type == "quantile") & (d.target == "wk inc flu hosp") & d.horizon.between(0, 3)]
    return d[pd.to_numeric(d.output_type_id) == 0.5].pivot_table(index="location", columns="horizon", values="value")
team = {os.path.basename(p)[11:-4]: med(p) for p in sorted(glob.glob(os.path.join(fdir, "*.csv")))
        if "-FluSight-" not in p and "NAU_PyBNF" not in p}
lead = {k: v for k, v in team.items() if k in leaders}
print(f"teams in: {len(team)}; leading teams in: {len(lead)} of {len(leaders)} ({', '.join(lead) or 'none'})")
def ref(l):
    L = [v.loc[l] for v in lead.values() if l in v.index]
    if len(L) >= 3: return pd.concat(L, axis=1).median(axis=1), f"leaders({len(L)})"
    A = [v.loc[l] for v in team.values() if l in v.index]
    return pd.concat(A, axis=1).median(axis=1), f"field({len(A)})"
MEMBERS = ["NAU-ABERT", "UGA_flucast-Copycat", "UGA_flucast-INFLAenza", "NAU-epymorph", "NAU-FourCAT"]
mem = []
if mdir:
    for mm in MEMBERS:
        fs = glob.glob(os.path.join(mdir, f"*-{mm}.csv"))
        if fs: mem.append(med(fs[0])[3])
    if other: mem.append(med(other)[3])
    print(f"member reference: {len(mem)} files ({len(mem) - (1 if other else 0)} NAU members{' + our other model' if other else ''})")
def mref(l):
    v = [m[l] for m in mem if l in m.index]
    if len(v) < 3: return None
    r = float(pd.Series(v).median()); return r if r >= 10 else None
M = {lab: med(p) for lab, p, _ in runs}
raw = {lab: pd.read_csv(p, dtype={"location": str, "output_type_id": str}) for lab, p, _ in runs}
F = {}
for lab, p, pc in runs:
    F[lab], meds = flags(pc, p)
    bad = [l for l, v in meds.items() if l in M[lab].index and any(abs(v[h] - M[lab].loc[l, h]) > 1 for h in range(4) if pd.notna(M[lab].loc[l, h]))]
    if bad: sys.exit(f"{pc} does not match run {lab} ({p}): medians differ in {','.join(bad[:8])}")
print(f"phase-check files match their runs; base {' or '.join(bases)}, margin {margin}")
pick, lines, none = {}, [], []
H = list(range(4))
for l in M[runs[0][0]].index:
    if l in drop: continue
    r, src = ref(l)
    dist, why = {}, {}
    for lab, _, _ in runs:
        if l not in M[lab].index or M[lab].loc[l].reindex(H).isna().any():
            dist[lab] = float("nan"); why[lab] = "missing horizons"; continue
        dist[lab] = float(np.mean(np.abs(np.log(M[lab].loc[l, H] / r.loc[H]))))
        w = [] if l in allow else ([F[lab][l]] if l in F[lab] else [])
        if l not in allow and l in rec.index and M[lab].loc[l, 3] > rec[l]: w.append(f"h3 median {M[lab].loc[l, 3]:.0f} above record {rec[l]:.0f}")
        mr = mref(l) if mem else None
        if mr is not None and not (1 / 1.5 <= M[lab].loc[l, 3] / mr <= 1.5): w.append(f"member table {M[lab].loc[l, 3] / mr:.2f}x")
        if w: why[lab] = "; ".join(w)
    elig = [lab for lab, _, _ in runs if lab not in why]
    if not elig:
        none.append(l); lines.append((l, src, "-", dist, why, "")); continue
    best = min(elig, key=dist.get)
    eb = [lab for lab in bases if lab in elig]
    if eb:
        base = min(eb, key=dist.get)
        if dist[base] - dist[best] <= margin: best = base
    else:
        best = [lab for lab in elig if dist[lab] <= dist[best] + 0.01][0]
    pick[l] = best
    lines.append((l, src, best, dist, why, "/".join(f"{M[best].loc[l, h] / r.loc[h]:.2f}" for h in H)))
print(f"{'loc':4s} {'reference':11s} {'pick':5s} {'distance by run (x = not eligible)':42s} pick/ref h0-h3")
for l, src, best, dist, why, rr in lines:
    ds = " ".join(f"{lab} {d:.3f}{'x' if lab in why else ''}" for lab, d in dist.items())
    print(f"{l:4s} {src:11s} {best:5s} {ds:42s} {rr}" + (f"   [{' | '.join(f'{k}: {v}' for k, v in why.items())}]" if why else ""))
print("picks:", {lab: sum(1 for v in pick.values() if v == lab) for lab, _, _ in runs},
      "| no eligible run:", ",".join(none) or "none", "| left out by list:", ",".join(drop) or "none")
out = pd.concat([raw[lab][raw[lab].location == l] for l, lab in pick.items()])
out = out[list(raw[runs[0][0]].columns)]
out.to_csv(outp, index=False); print(f"wrote {outp}: {len(out)} rows, {out.location.nunique()} locations")
