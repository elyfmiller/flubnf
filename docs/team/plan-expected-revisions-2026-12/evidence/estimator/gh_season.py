"""gh_run.py (docs/team/submission-tools) as a loop over as-of weeks: FLUBNF_TREE, FLUBNF_HUB, args: out label:stage:trend ... @ asofs.
Changes: the tail cap reads the as-of vintage itself, not the live file; quantiles go to one csv per arm."""
import os, sys
sys.path.insert(0, os.environ["FLUBNF_TREE"])
import pandas as pd
from app.core import data, groundhog as gh, knobs as K, submit as SB
from app.core.engines import analogue as eng
from flubnf import tailcap as TC
a=sys.argv[1:]; out=a[0]; i=a.index("@"); arms=a[1:i]; asofs=a[i+1:]
n2f=gh._name2fips(); locs=gh.console_locations()+["US"]; f=lambda l:n2f.get(l,l); base=eng.aux_preset("flusurv")
os.makedirs(out,exist_ok=True); res={x:[] for x in arms}
for asof in asofs:
    y=int(asof[:4])-(int(asof[5:7])<8); season=f"{y}-{str(y+1)[2:]}"
    t=pd.read_csv(data.vintage_path(asof),dtype={"location":str}); obs={l:list(g.value) for l,g in t[t.value.notna()].sort_values("date").groupby("location")}
    lim={l:TC.limit_for(10.0,v,level="larger") for l,v in obs.items()}
    for x in arms:
        lab,st,tr=x.split(":"); kn={k:float(v) for k,v in (("groundhog.stage_sd",st),("groundhog.trend_sd",tr)) if float(v)}
        if K.non_default(K.parse(dict(kn),engine="analogue"))!=kn: sys.exit(f"{x}: not read as {kn}")
        extra=K.write_extra(dict(kn),base(asof,0,[asof]),retro=True)
        q=gh.forecast_week(season,asof,locs,extra)
        rows=[r for l in locs if l in q for r in SB.rows_from_quantiles(q[l],f(l),asof)]
        rows,_=TC.cap_rows(rows,lim,mode="shrink")
        d=pd.DataFrame(rows); bad=SB.validate(d)
        if bad: sys.exit(f"{lab} {asof}: {bad[:3]}")
        res[x].append(d.assign(T=asof))
for x in arms: pd.concat(res[x]).to_csv(f"{out}/{x.split(':')[0]}.csv",index=False)
print(out,"done",flush=True)
