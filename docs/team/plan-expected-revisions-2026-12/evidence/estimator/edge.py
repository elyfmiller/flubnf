"""Edge cases, post-mandate releases (2024-11 on) unless said: zeros, falls, collapsed newest week, holidays, pairs, clip."""
from cand import *
import warnings; warnings.filterwarnings("ignore")
rows=[]
for a in REL:
    b=wk(a,-1)
    if b not in V or not (a>="2024-11-23"): continue
    x,y=joined(a,b,a); p=week(a,wk(a,1))
    for l in x.index:
        t=TRUTH.get((l,a),np.nan); rows.append((a,l,x[l],y[l],p.get(l,np.nan),t))
E=pd.DataFrame(rows,columns="T loc v0 v1 prev truth".split())
E["season"]=E["T"].map(lambda s:f"{int(s[:4])-(s[5:7]<'08')}")
z=E[E.v0==0]; print("zeros at first report:",len(z),"still 0 a week later:",(z.v1==0).sum(),"max later",z.v1.max(),"truth max",z.truth.max(), "truth==0",(z.truth==0).sum())
B=E[E.v0>=20].copy(); B["r"]=B.v1/B.v0; print("n",len(B),"down",(B.r<1).mean().round(3),"down>5%",(B.r<.95).mean().round(3),"same",(B.r==1).mean().round(3), "quantiles",B.r.quantile([.01,.05,.1,.25,.5,.75,.9,.95,.99]).round(3).to_dict()); print("largest falls\n",B.sort_values("r").head(8).to_string())
B["g"]=B.v0/B.prev; c=E[(E.prev>=20)].copy(); c["g"]=c.v0/c.prev; c["r"]=c.v1/c.v0; c["rt"]=c.truth/c.v0
for lo,hi in ((0,.2),(.2,.5),(.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,1),(1,1.2),(1.2,9)):
    q=c[(c.g>=lo)&(c.g<hi)&(c.v0>0)]; print(f"newest/previous {lo}-{hi}: n {len(q)}, median r1 {q.r.median():.3f}, median truth/v0 {q.rt.median():.3f}, share truth/v0>1.5 {(q.rt>1.5).mean():.2f}, total truth/total v0 {q.truth.sum()/q.v0.sum():.3f}")
# factor history P1
F=[(a,len(pairs(a)),*[round(x,3) for x in factors("P1",a)],*[None if x is None else round(x,3) for x in links(a)]) for a in REL]
F=pd.DataFrame(F,columns="T pairs F0 F1 F2 F3 f0 f1 f2 f3".split()); F.to_csv("factors_history.csv",index=False); m=F[F["T"]>="2024-11-23"]; print(m[["F0","F1","F2","F3","f0","f1","f2","f3"]].describe().round(3).to_string()); print("off (fewer than 3 pairs):",list(F[F.pairs<3]["T"])); print(F[(F.f0<1)|(F.f1<1)|(F.f2<1)|(F.f3<1)].to_string())
print(m[(m["T"]>="2024-11")&(m["T"]<="2025-02")].to_string()); print(m[m["T"]>"2026-09"].to_string())
