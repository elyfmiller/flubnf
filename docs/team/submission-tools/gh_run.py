"""Run the Groundhog outside the console, through the repo's own forecast_week and
hub row writer (app.core.submit), and write hub files.

FLUBNF_TREE=<dev checkout> FLUBNF_HUB=<hub clone whose archive folder holds the as-of vintage> \
  python gh_run.py <asof> <out_dir> [--set-aside "Wyoming,..."] label:stage:trend ...

stage and trend are groundhog.stage_sd and groundhog.trend_sd (0 is off); every other
setting is the shipped one, and the upper tail is capped as in the lane's console runs
(10x the larger recent level, shrink). --set-aside names states whose
newest week is set aside, as the console's Data issues box does. Writes
<out_dir>/<label>/<reference_date>-NAU_PyBNF-GroundHogCGR.csv."""
import csv, os, sys
sys.path.insert(0, os.environ["FLUBNF_TREE"])
import pandas as pd
from app.core import data, groundhog as gh, knobs as K, submit as SB
from app.core.engines import analogue as eng
from flubnf import tailcap as TC

a = sys.argv[1:]; asof, out = a[:2]; a = a[2:]; aside = []
if a and a[0] == "--set-aside": aside = [s.strip() for s in a[1].split(",") if s.strip()]; a = a[2:]
if asof not in data.vintages(): sys.exit(f"no {asof} vintage; newest {data.vintages()[-1]}")
y = int(asof[:4]) - (int(asof[5:7]) < 8); season = f"{y}-{str(y + 1)[2:]}"
n2f = gh._name2fips(); locs = gh.console_locations() + ["US"]; f = lambda l: n2f.get(l, l)
t = pd.read_csv(os.path.join(os.environ["FLUBNF_HUB"], "target-data", "target-hospital-admissions.csv"), dtype={"location": str})
obs = {l: list(g.value) for l, g in t[t.date <= asof].sort_values("date").groupby("location")}
lim = {l: TC.limit_for(10.0, v, level="larger") for l, v in obs.items()}
t = t[t.date == asof].set_index("location").value
states = {s: {"choice": "set_aside", "reported": [[asof, float(t[f(s)])]]} for s in aside}
base = eng.aux_preset("flusurv")
for x in a:
    lab, st, tr = x.split(":"); kn = {k: float(v) for k, v in (("groundhog.stage_sd", st), ("groundhog.trend_sd", tr)) if float(v)}
    if K.non_default(K.parse(dict(kn), engine="analogue")) != kn: sys.exit(f"{x}: not read as {kn}")
    extra = K.write_extra(dict(kn), base(asof, 0, [asof]), retro=True)
    if states: extra["data_choices"] = {"states": states}
    q = gh.forecast_week(season, asof, locs, extra)
    rows = [r for l in locs if l in q for r in SB.rows_from_quantiles(q[l], f(l), asof)]
    rows, capped = TC.cap_rows(rows, lim, mode="shrink")
    d = pd.DataFrame(rows); bad = SB.validate(d)
    if bad: sys.exit(f"{lab}: {bad[:3]}")
    p = os.path.join(out, lab); os.makedirs(p, exist_ok=True); ref = str(d.reference_date.iloc[0])[:10]
    d = d.sort_values(["location", "horizon", "output_type_id"], key=lambda c: c.astype(float) if c.name != "location" else c, kind="stable")
    d.to_csv(os.path.join(p, f"{ref}-NAU_PyBNF-GroundHogCGR.csv"), index=False)
    u = d[(d.location == "US") & (d.output_type_id.astype(float) == 0.5)]
    print(lab, len(d), "rows,", d.location.nunique(), "locations;", capped, "blocks capped; US", list(u.value), flush=True)
