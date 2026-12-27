"""EXPLORATORY (not in prereg.md): P1's effect by what is visible at the as-of: the state's corrected newest change, and the US's."""
from cand import *
C=pd.read_pickle("cells.pkl"); C=C[(C.arm=="G05")&(C.location!="US")&C.form.isin(["N","P1","H"])&(C.season>"2023-24")]; C=C[~((C.season=="2026-27")&(C.target_end_date>="2026-12-19"))]
g={}
for T in C["T"].unique():
    F=factors("P1",T); a,b=week(T,T),week(T,wk(T,1)); g[T]={l:(a[l]*F[0]+1)/(b.get(l,np.nan)*F[1]+1) for l in a.index}
C["g"]=[g[t].get(l,np.nan) for t,l in zip(C["T"],C.location)]; C["gus"]=[g[t]["US"] for t in C["T"]]
def tab(by):
    x=C.groupby([by,"season","form"],observed=True).wis.sum().unstack("form"); r=x[["P1","H"]].div(x.N,axis=0).unstack("season").round(3); r["n"]=C[C.form=="N"].groupby(by,observed=True).size(); print(r.to_string())
C["state"]=pd.cut(C.g,[0,.8,.95,1.05,1.2,1.5,99]); C["us"]=pd.cut(C.gus,[0,.8,.95,1.05,1.2,1.5,99]); tab("state"); tab("us")
w=C.groupby(["T","form"]).wis.sum().unstack("form"); w["P1"]/=w.N; w["H"]/=w.N; w["us"]=[g[t]["US"] for t in w.index]; w["N"]/=C[C.form=="N"].groupby("T").size(); print(w.round(3).to_string())
