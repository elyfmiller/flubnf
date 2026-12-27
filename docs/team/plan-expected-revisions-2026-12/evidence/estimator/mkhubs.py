"""One hub copy per candidate: archive files of the scored as-of weeks with lags 0-3 corrected from releases dated <= the as-of."""
import os,sys; sys.path.insert(0,".")
from cand import *
import glob
R=S+"/round-2026-12-26"
srcs={}
for pat in (R+"/pack/vint/*.csv",S+"/devtree/data/vintages/target-hospital-admissions_*.csv",R+"/hub/auxiliary-data/target-data-archive/target-hospital-admissions_*.csv"):
    for p in glob.glob(pat): srcs[p[-14:-4]]=p
ASOFS=[T for T in REL if T in srcs and (("2023-12-01"<=T<="2024-02-29") or ("2024-12-01"<=T<="2025-02-28") or ("2025-12-01"<=T<="2026-02-28") or T>="2026-09-26")]
if __name__=="__main__":
    print(len(ASOFS),ASOFS)
    for f in sys.argv[1:] or FORMS:
        h=f"{HERE}hubs/{f}"; ar=h+"/auxiliary-data/target-data-archive"; os.makedirs(ar,exist_ok=True)
        for x in ("hub-config","target-data","model-output"):
            if not os.path.lexists(f"{h}/{x}"): os.symlink(f"{R}/hub/{x}",f"{h}/{x}")
        if not os.path.lexists(h+"/auxiliary-data/locations.csv"): os.symlink(R+"/hub/auxiliary-data/locations.csv",h+"/auxiliary-data/locations.csv")
        for T in ASOFS:
            d=pd.read_csv(srcs[T],dtype={"location":str}); c=corrected(f,T)
            new=[c.get((l.zfill(2),w),v) for l,w,v in zip(d.location,d.date,d.value)]
            if "weekly_rate" in d: d["weekly_rate"]=[r*n/v if v and v==v else r for r,n,v in zip(d.weekly_rate,new,d.value)]
            d["value"]=new; d.to_csv(f"{ar}/target-hospital-admissions_{T}.csv",index=False)
