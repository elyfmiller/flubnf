"""How often does the correction get the direction of the newest change right, by state? (20+ in both weeks, |change|>5% in truth), and by phase: signed error of the newest value"""
from cand import *
sea=lambda s:f"{int(s[:4])-(s[5:7]<'08')}"
u=TRUTH.reset_index(); u["s"]=u.date.map(sea); pk=u.sort_values("value",kind="stable").groupby(["location","s"]).tail(1).set_index(["location","s"]).date
r=[]
for T in REL:
    if not("2024-11-30"<T<="2026-11-21") : continue
    F=factors("P1",T); a,b=week(T,T),week(T,wk(T,1))
    for l in a.index:
        if l=="US" or a[l]<20 or b.get(l,0)<20: continue
        t0,t1=TRUTH.get((l,T),np.nan),TRUTH.get((l,wk(T,1)),np.nan)
        if not(t0==t0 and t1==t1 and t0>0 and t1>0): continue
        r.append((sea(T),T,l,math.log(a[l]/b[l]),math.log(a[l]*F[0]/(b[l]*F[1])),math.log(t0/t1),a[l],a[l]*F[0],t0,(pd.Timestamp(pk[(l,sea(T))])-pd.Timestamp(T)).days//7))
D=pd.DataFrame(r,columns="s T l xr xc xt raw cor truth ph".split())
E=D[D.xt.abs()>.05]
print("direction right: raw, corrected (n), all"); print(E.groupby("s").apply(lambda g:pd.Series({"raw":((g.xr>0)==(g.xt>0)).mean(),"cor":((g.xc>0)==(g.xt>0)).mean(),"n":len(g)}),include_groups=False).round(3))
D["p"]=D.ph.clip(-4,5); print(D[D.s<"2026"].groupby("p").apply(lambda g:pd.Series({"err_raw":(g.raw-g.truth).abs().sum()/g.truth.sum(),"err_cor":(g.cor-g.truth).abs().sum()/g.truth.sum(),"bias_raw":g.raw.sum()/g.truth.sum(),"bias_cor":g.cor.sum()/g.truth.sum(),"dir_raw":((g.xr>0)==(g.xt>0)).mean(),"dir_cor":((g.xc>0)==(g.xt>0)).mean(),"n":len(g)}),include_groups=False).round(3).to_string())
