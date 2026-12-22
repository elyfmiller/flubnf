"""Run the Groundhog outside the console, through the repo's own forecast_week.
FLUBNF_TREE=<dev checkout> FLUBNF_HUB=<hub clone holding the as-of vintage> python gh_run.py <asof> <out_dir> label:stage:trend ...
Writes <out_dir>/<label>.csv (location, horizon, level, value). It sets no week aside."""
import sys,os,json
sys.path.insert(0,os.environ["FLUBNF_TREE"])
from app.core import data,groundhog as gh,knobs as K,retro
from app.core.engines import analogue as eng
import pandas as pd
asof,out=sys.argv[1:3]; os.makedirs(out,exist_ok=True)
v=data.vintages(); print('vintages',v[-3:])
locs=gh.console_locations()+['US']; n2f=gh._name2fips(); base=eng.aux_preset('flusurv')
for a in sys.argv[3:]:
    p=a.split(':'); lab=p[0]; kn={}
    if float(p[1]): kn['groundhog.stage_sd']=float(p[1])
    if float(p[2]): kn['groundhog.trend_sd']=float(p[2])
    nd=K.non_default(K.parse(dict(kn),engine='analogue')); assert nd==kn,(nd,kn)
    ex=K.write_extra(dict(nd),base(asof,0,[asof]),retro=True)
    q=gh.forecast_week('2026-27',asof,locs,ex); rows=[(n2f.get(l,l),int(h),float(L),float(x)) for l,hq in q.items() for h,lv in hq.items() for L,x in lv.items()]
    d=pd.DataFrame(rows,columns=['location','horizon','level','value']); d.to_csv(f'{out}/{lab}.csv',index=False)
    u=d[(d.location=='US')&(d.level==.5)]; print(lab,d.location.nunique(),'locations; US',[round(x) for x in u.sort_values('horizon').value])
