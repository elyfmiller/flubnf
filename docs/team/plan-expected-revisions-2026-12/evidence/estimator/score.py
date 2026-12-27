import sys; sys.path.insert(0,".")
import pandas as pd,numpy as np
from cand import TRUTH,wk
FORMS=sys.argv[1:] or ["N","P1","P2","H","W","T","S"]
AL=np.array([0.02,0.05]+[i/10 for i in range(1,10)])
def wis(q,y):
    L=np.round(np.array(q.columns,float),4); g=lambda l:q.values[:,np.argmin(abs(L-l))]
    y=np.asarray(y,float); t=.5*abs(y-g(.5))
    for a in AL: lo,hi=g(a/2),g(1-a/2); t+=(a/2)*((hi-lo)+(2/a)*np.maximum(lo-y,0)+(2/a)*np.maximum(y-hi,0))
    return t/11.5
sea=lambda s:f"{int(s[:4])-(s[5:7]<'08')}-{(int(s[2:4])+(s[5:7]>='08')-(0)):02d}" if s[5:7]>='08' else f"{int(s[:4])-1}-{s[2:4]}"
u=TRUTH.reset_index(); u["season"]=u.date.map(sea); pk=u.sort_values("value",kind="stable").groupby(["location","season"]).tail(1).set_index(["location","season"]).date
out=[]
for f in FORMS:
    for arm in ("G05","G0"):
        d=pd.read_csv(f"gh/{f}/{arm}.csv",dtype={"location":str}); q=d.pivot_table(index=["T","location","horizon","target_end_date"],columns="output_type_id",values="value")
        i=q.index.to_frame(index=False); i["y"]=[TRUTH.get((l,t),np.nan) for l,t in zip(i.location,i.target_end_date)]; k=i.y.notna().values
        i=i[k].copy(); qq=q[k]; i["wis"]=wis(qq,i.y); i["lwis"]=wis(np.log1p(qq),np.log1p(i.y)); i["med"]=qq[0.5].values
        c95=(i.y>=qq[0.025].values)&(i.y<=qq[0.975].values); i["c95"]=c95.astype(int); c50=(i.y>=qq[0.25].values)&(i.y<=qq[0.75].values); i["c50"]=c50.astype(int)
        i["form"]=f; i["arm"]=arm; out.append(i)
C=pd.concat(out,ignore_index=True); C["season"]=C["T"].map(sea); C["peak"]=[pk[(l,s)] for l,s in zip(C.location,C.season)]
C["phase"]=(pd.to_datetime(C.peak)-pd.to_datetime(C["T"])).dt.days//7
C.to_pickle("cells.pkl"); print(C.groupby(["form","arm","season"]).size().unstack())
