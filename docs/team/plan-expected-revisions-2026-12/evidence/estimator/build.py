"""One panel of releases: rows (T, location, date, value) with T the data week of the release.
Sources in order: the hub archive (what the app reads), the shipped snapshots, this season's pack, and for
weeks in none of these the wphase git history (asof_values). Truth = truth_1223.csv."""
import pandas as pd, glob, os, sys
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; R=S+"/round-2026-12-26"
def rd(p):
    d=pd.read_csv(p,dtype={"location":str}); d["location"]=d.location.str.zfill(2); d["value"]=pd.to_numeric(d.value,errors="coerce")
    return d.dropna(subset=["value"])[["date","location","value"]]
src={}
for p in glob.glob(R+"/hub/auxiliary-data/target-data-archive/target-hospital-admissions_*.csv"): src[p[-14:-4]]=("archive",p)
for p in glob.glob(S+"/devtree/data/vintages/target-hospital-admissions_*.csv"): src.setdefault(p[-14:-4],("shipped",p))
for p in glob.glob(R+"/pack/vint/*.csv"): src.setdefault(p[-14:-4],("pack",p))
fr=[]; info=[]
for T,(k,p) in sorted(src.items()):
    d=rd(p); assert not d.duplicated(["date","location"]).any(),p
    info.append((T,k,d.date.max(),len(d))); fr.append(d.assign(T=T,src=k))
a=pd.read_csv(S+"/wphase/vint/asof_values.csv.gz",dtype={"location":str}); a["location"]=a.location.str.zfill(2)
miss=sorted(set(a["T"])-set(src)); print("weeks only in git history:",miss)
for T in miss:
    d=a[a["T"]==T][["date","location","value"]]; info.append((T,"git",d.date.max(),len(d))); fr.append(d.assign(T=T,src="git"))
P=pd.concat(fr,ignore_index=True); P.to_pickle("panel.pkl")
I=pd.DataFrame(info,columns=["T","src","newest","n"]).sort_values("T"); I.to_csv("releases.csv",index=False)
print(I.src.value_counts()); print("newest week is not T:\n",I[I.newest!=I["T"]])
# agreement archive vs first git release
m=a.merge(P[P.src.isin(["archive","shipped","pack"])],on=["T","location","date"],suffixes=("_g","_a"))
m["dif"]=(m.value_g-m.value_a).abs()>0
g=m[m.date>=(pd.to_datetime(m["T"])-pd.Timedelta(days=28)).dt.strftime("%Y-%m-%d")].groupby("T").dif.agg(["sum","size"]); print("releases differing from git first valid release, newest 5 weeks:\n",g[g["sum"]>0])
rd(R+"/truth_1223.csv").to_pickle("truth.pkl")
