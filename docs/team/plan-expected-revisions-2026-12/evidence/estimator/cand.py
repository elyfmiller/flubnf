"""Candidates of prereg.md. corrected(form, asof) -> (frame like the as-of release with value corrected at lags 0-3, info)."""
import sys, math, functools
import pandas as pd, numpy as np
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"
sys.path.insert(0,S+"/devtree")
from app.core import completeness as comp
HERE=S+"/corrective/A/"
P=pd.read_pickle(HERE+"panel.pkl"); TRUTH=pd.read_pickle(HERE+"truth.pkl").set_index(["location","date"]).value
V={T:g.set_index(["location","date"]).value.sort_index() for T,g in P.groupby("T")}; REL=sorted(V)
wk=lambda T,k:(pd.Timestamp(T)-pd.Timedelta(days=7*k)).strftime("%Y-%m-%d")
WIN,PAIRS,MINP,CLIP,NLAG=8,4,3,(1.0,1.25),4
@functools.lru_cache(None)
def week(T,w):
    s=V[T]; i=s.index.get_level_values("date")==w; return s[i].droplevel("date")
def pairs(asof,win=WIN):
    """consecutive releases (T, T+7), T+7 <= asof, T >= asof - win weeks; newest first"""
    return [(wk(asof,k),wk(asof,k-1)) for k in range(1,win+1) if wk(asof,k) in V and wk(asof,k-1) in V]
def joined(a,b,w):
    x,y=week(a,w),week(b,w); j=x.index.intersection(y.index).drop("US",errors="ignore"); return x[j],y[j]
def links(asof,how="sum",win=WIN,npairs=PAIRS,minp=MINP):
    out=[]
    for j in range(NLAG):
        r=[];w=[]
        ps=pairs(asof,win)[:npairs]
        for a,b in ps:
            x,y=joined(a,b,wk(a,j))
            if how=="sum":
                if x.sum()>0: r.append(y.sum()/x.sum()); w.append(1)
            else:
                k=x>=20; r+=list(y[k]/x[k]); w+=list(x[k])
        ok=len(ps)>=minp and len(r)
        if not ok: out.append(None); continue
        if how=="sum": out.append(float(np.median(r)))
        else:
            o=np.argsort(r); r=np.array(r)[o]; w=np.array(w,float)[o]; c=np.cumsum(w); out.append(float(r[np.searchsorted(c,c[-1]/2)]))
    return out
def cum(f,clip=CLIP):
    if any(x is None for x in f): return [1.0]*NLAG
    F=[]; p=1.0
    for x in reversed(f): p*=x; F.append(p)
    return [min(max(x,clip[0]),clip[1]) for x in reversed(F)]
class Arc(comp.Archive):
    def dates(self): return REL
    def load(self,d):
        x=V[d].reset_index(); x["date"]=pd.to_datetime(x["date"]); return x
def season_start(T): y=int(T[:4])-(int(T[5:7])<8); return f"{y}-08-01"
@functools.lru_cache(None)
def factors(form,asof):
    if form=="N": return [1.0]*NLAG
    if form in("P1","S","T"): return cum(links(asof))
    if form=="H": return [math.sqrt(x) for x in cum(links(asof))]
    if form=="W": return cum(links(asof,"wmed"))
    if form=="P2":
        c=comp.factors(asof,season_start(asof),Arc())["factors"]; return [1/c[k] for k in (0,1,2)]+[1.0]
def state_part(asof,n0=5,m=8,win=10):
    d={}
    for a,b in pairs(asof,win):
        x,y=joined(a,b,a); nat=y.sum()/x.sum()
        for l in x.index[(x>=20)&(y>0)]: d.setdefault(l,[]).append(min(max(math.log(y[l]/x[l]/nat),-.5),.5))
    return {l:sum(v[:m])/(len(v[:m])+n0) for l,v in d.items()}
rnd=lambda x:math.floor(x+0.5)
def corrected(form,asof):
    """{(loc, date): value} for the changed weeks"""
    if form=="X": return {(l,wk(asof,k)):float(TRUTH.get((l,wk(asof,k)),v)) for k in range(NLAG) for l,v in week(asof,wk(asof,k)).items()}
    F=factors(form,asof); sp=state_part(asof) if form=="S" and F[0]>1 else {}
    out={}
    for k in reversed(range(NLAG)):
        w=wk(asof,k)
        for l,v in week(asof,w).items():
            c=rnd(v*F[k]*(math.exp(sp.get(l,0)) if k==0 else 1))
            if form=="T" and k==0:
                p=week(asof,wk(asof,1)).get(l,np.nan)
                if v<p: c=max(v,min(c,out[(l,wk(asof,1))]))
            if form=="S": c=max(c,v)
            out[(l,w)]=float(c)
    return out
FORMS=["N","P1","P2","H","W","T","S"]
if __name__=="__main__":
    for a in ["2023-12-23","2024-11-30","2024-12-07","2025-02-01","2025-12-20","2026-01-31","2026-10-17","2026-12-19"]:
        print(a,len(pairs(a)),{f:[round(x,3) for x in factors(f,a)] for f in ("P1","P2","H","W")})
        if a>"2026-12": print("links sum",[round(x,4) for x in links(a)],"wmed",[round(x,4) for x in links(a,"wmed")]); sp=state_part(a); print({k:round(v,3) for k,v in sorted(sp.items(),key=lambda t:-abs(t[1]))[:12]})
