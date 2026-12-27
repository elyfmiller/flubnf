import sys; sys.path.insert(0,".")
from cand import *
rows=[]
for T in REL:
    for f in FORMS:
        c=corrected(f,T)
        for (l,w),v in c.items():
            raw=V[T].get((l,w)); t=TRUTH.get((l,w),np.nan); k=(pd.Timestamp(T)-pd.Timestamp(w)).days//7
            rows.append((f,T,l,w,k,raw,v,t))
D=pd.DataFrame(rows,columns="form T loc week lag raw cor truth".split()); D.to_pickle("acc.pkl")
