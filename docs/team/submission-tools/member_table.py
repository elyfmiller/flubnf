"""Spencer Fox's two checks (Decided 2026-10-28) on our files.
(1) RED FLAG: h3 97.5% over the last reported week above 30x, where that week is at least 10.
(2) MEMBER TABLE: each of our files' h3 median over the median of the other NAU-ensemble members'
    h3 medians (ABERT, Copycat, INFLAenza, epymorph, FourCAT and our other model); "apart" is more
    than 1.5x either way, counted where the others' median is at least 10. With fewer than three
    other members in for a location, no comparison.
Usage: member_table.py <truth_csv> <field_dir> <oracle.csv> <groundhog.csv> [<leaders,...>]
The other members' files are read from <field_dir> (field_fetch.sh output); only files with our
files' reference date count (a member file for another round is named and skipped). A location
our file submits without h3 is listed "not compared". With <leaders>, each apart location also
shows our h3 median over the leading teams' median h3 (3 or more in, else every other team's;
FluSight and NAU_PyBNF set apart) and whether it is apart from both (joint recommendation of
2026-12-16, Ely to decide)."""
import sys, os, glob
import pandas as pd
MEMBERS = ["NAU-ABERT", "UGA_flucast-Copycat", "UGA_flucast-INFLAenza", "NAU-epymorph", "NAU-FourCAT"]
if len(sys.argv) < 5: sys.exit(__doc__)
truth, fdir, orc, ghg = sys.argv[1:5]
leaders = sys.argv[5].split(",") if len(sys.argv) > 5 else None
rd = {str(pd.read_csv(f, usecols=["reference_date"]).reference_date.iloc[0]) for f in (orc, ghg)}
if len(rd) != 1: sys.exit(f"our two files have different reference dates: {rd}")
rd = rd.pop()
t = pd.read_csv(truth, dtype={"location": str}); last = t[t.date == t.date.max()].set_index("location").value
def q(path, lev):
    d = pd.read_csv(path, dtype={"location": str, "output_type_id": str})
    d = d[(d.output_type == "quantile") & (d.target == "wk inc flu hosp") & (d.horizon == 3)]
    d = d[(pd.to_numeric(d.output_type_id) - lev).abs() < 1e-9]
    return d.set_index("location").value
others = {}
for m in MEMBERS:
    fs = sorted(glob.glob(os.path.join(fdir, f"*-{m}.csv")))
    ok = [f for f in fs if os.path.basename(f).startswith(rd) and
          set(pd.read_csv(f, usecols=["reference_date"]).reference_date.astype(str)) == {rd}]
    for f in fs:
        if f not in ok: print(f"skipped (not reference date {rd}): {os.path.basename(f)}")
    if len(ok) > 1: sys.exit(f"more than one {m} file for {rd}: {ok}")
    if ok: others[m] = q(ok[0], 0.5)
print(f"reference date {rd}; other NAU members in:", ", ".join(others) or "none")
lref = None
if leaders:
    fl = {os.path.basename(f)[11:-4]: f for f in glob.glob(os.path.join(fdir, f"{rd}-*.csv"))
          if "-FluSight-" not in f and "NAU_PyBNF" not in f}
    allm = {k: q(f, 0.5) for k, f in fl.items()}
    lm = {k: v for k, v in allm.items() if k in leaders}
    def lref(l):
        v = [s[l] for s in lm.values() if l in s.index]
        if len(v) < 3: v = [s[l] for s in allm.values() if l in s.index]
        return pd.Series(v).median() if v else None
    print(f"leading teams in: {len(lm)} of {len(leaders)}")
ours = {"OracleSIHRS": orc, "GroundHogCGR": ghg}
for name, path in ours.items():
    med, hi = q(path, 0.5), q(path, 0.975)
    red = [f"{l} {hi[l] / last[l]:.1f}x" for l in hi.index if l in last and last[l] >= 10 and hi[l] / last[l] > 30]
    print(f"==== {name}: red flag (last week >= 10): {', '.join(red) or 'none'}")
    other = name.replace("OracleSIHRS", "GroundHogCGR") if name == "OracleSIHRS" else "OracleSIHRS"
    pool = dict(others); pool["NAU_PyBNF-" + other] = q(ours[other], 0.5)
    apart, n_cmp, ratios = [], 0, []
    q0 = q(path, 0.5).index
    d0 = pd.read_csv(path, dtype={"location": str}, usecols=["location"]).location.unique()
    nc = [l for l in d0 if l not in q0]
    for l in med.index:
        vals = [s[l] for s in pool.values() if l in s.index]
        if len(vals) < 3: continue
        ref = pd.Series(vals).median()
        if ref < 10: continue
        r = med[l] / ref; n_cmp += 1; ratios.append(r)
        if r > 1.5 or r < 1 / 1.5:
            x = ""
            if lref:
                lr = lref(l)
                if lr: x = f" (leaders {med[l] / lr:.2f}x{', apart from both' if not (1 / 1.5 <= med[l] / lr <= 1.5) else ''})"
            apart.append(f"{l} {r:.2f}x{x}")
    if n_cmp:
        print(f"  member table: {n_cmp} locations compared, typical {pd.Series(ratios).median():.2f}x; apart (>1.5x either way): {len(apart)}: {', '.join(apart)}")
    else:
        print("  member table: fewer than three other members in for every location; no comparison")
    if nc: print(f"  not compared (no h3 submitted): {len(nc)}: {', '.join(nc)}")
