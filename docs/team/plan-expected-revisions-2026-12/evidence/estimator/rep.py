import pandas as pd,numpy as np,sys
pd.set_option("display.width",230,"display.max_columns",40,"display.max_rows",400)
C=pd.read_pickle("cells.pkl"); FO=[f for f in ["P1","P2","H","W","T","S"]+sys.argv[1:] if f in set(C.form)]
key=["T","location","horizon"]; rng=np.random.default_rng(1)
def rat(X,by,val="wis"):
    g=X.groupby(by+["form"])[val].sum().unstack("form"); r=g[FO].div(g.N,axis=0); n=X[X.form=="N"].groupby(by); r["cells"]=n.size(); r["weeks"]=n["T"].nunique(); return r.round(3)
def ci(X,f,by=None):
    w=X[X.form.isin(["N",f])].groupby(["season","T","form"]).wis.sum().unstack("form"); o=[]
    G=[g.values for _,g in w[["N",f]].groupby("season")]
    for _ in range(2000):
        s=sum(g[rng.integers(0,len(g),len(g))].sum(0) for g in G); o.append(s[1]/s[0])
    return "%.3f [%.3f, %.3f]"%(w[f].sum()/w.N.sum(),*np.quantile(o,[.025,.975]))
prim=C[~((C.season=="2026-27")&(C.target_end_date>="2026-12-19"))]
for arm in ("G05","G0"):
    X=prim[(prim.arm==arm)&(prim.location!="US")]; U=prim[(prim.arm==arm)&(prim.location=="US")]
    past=X[X.season.isin(["2024-25","2025-26"])]
    print(f"\n######## {arm}: states, WIS / uncorrected"); print(rat(X,["season"]).to_string())
    print("log WIS"); print(rat(X,["season"],"lwis").to_string())
    print("past two pooled, bootstrap over weeks:",{f:ci(past,f) for f in FO}); 
    for s in ("2024-25","2025-26","2026-27"): print(s,{f:ci(X[X.season==s],f) for f in FO})
    print("by horizon"); print(rat(X[X.season>"2023-24"],["season","horizon"]).to_string())
    Y=past.assign(ph=past.phase.clip(-4,6)); print("phase (weeks from as-of to state's peak), past two pooled"); print(rat(Y,["ph"]).to_string())
    Y["side"]=np.where(Y.phase<=0,"at/past","before"); print(rat(Y,["side"]).to_string()); print(rat(Y,["season","side"]).to_string())
    print("US"); print(rat(U,["season"]).to_string()); print(rat(U[U.season>"2023-24"],["season","horizon"]).to_string())
    print("coverage 95 / 50"); print(X.groupby(["season","form"])[["c95","c50"]].mean().unstack("form").round(3).to_string())
late=C[(C.season=="2026-27")&(C.location!="US")&(C.target_end_date=="2026-12-19")]; print("\ntarget 12-19 only (first report)"); print(rat(late,["arm","horizon"]).to_string())
