import pandas as pd,numpy as np
pd.set_option("display.width",230,"display.max_columns",40,"display.max_rows",400)
D=pd.read_pickle("acc.pkl"); D=D[D.truth.notna()]
D["season"]=D["T"].map(lambda s:f"{int(s[:4])-(s[5:7]<'08')}-{(int(s[2:4])+(s[5:7]>='08')):02d}")
D=D[(D["T"]!="2024-11-09")]
D=D[~((D.season=="2026-27")&(D.week>"2026-11-21"))]
on=lambda s:s.between("%s","%s")
def tab(X,name):
    big=X[(X["loc"]!="US")&(X.raw>=20)]; sm=X[(X["loc"]!="US")&(X.raw<20)]; us=X[X["loc"]=="US"]
    e=lambda g:pd.Series({"sumabs":(g.cor-g.truth).abs().sum()/g.truth.sum(),"bias":g.cor.sum()/g.truth.sum()})
    a=big.groupby(["season","lag","form"]).apply(e,include_groups=False)
    p=big[big.truth>0]; a["mlog"]=p.assign(x=np.log(p.cor/p.truth).abs()).groupby(["season","lag","form"]).x.mean()
    a["medr"]=p.assign(x=p.cor/p.truth).groupby(["season","lag","form"]).x.median()
    s=sm.groupby(["season","lag","form"]).apply(e,include_groups=False); a["small"]=s.sumabs; a["small_bias"]=s.bias
    u=us.assign(x=np.log(us.cor/us.truth)); a["US"]=u.assign(x=u.x.abs()).groupby(["season","lag","form"]).x.mean(); a["USbias"]=u.groupby(["season","lag","form"]).x.mean()
    n=big.groupby(["season","lag"]).size()
    print("\n##",name,"asof weeks:",X.groupby("season")["T"].nunique().to_dict(),"n(20+, lag0):",{k[0]:v for k,v in n.items() if k[1]==0})
    for m in ("sumabs","mlog","US","small"):
        print(m); print(a[m].unstack("form")[["N","P1","P2","H","W","T","S"]].round(4).to_string())
    print("bias total / median / small / US(log), lag 0"); print(pd.concat({m:a[m].unstack("form")[["N","P1","P2","H","W","T","S"]].xs(0,level="lag") for m in ("bias","medr","small_bias","USbias")}).round(3).to_string())
tab(D,"all as-of weeks")
mo=D["T"].str[5:7]
tab(D[mo.isin(["12","01","02"])],"Dec-Feb as-of")
