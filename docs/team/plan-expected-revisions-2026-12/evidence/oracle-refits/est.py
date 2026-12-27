"""P: one national factor per lag from the releases known at the as-of week (chain ladder, median of the last 4 known steps), used by the Oracle refit back-test."""
import glob,os,statistics as st
import pandas as pd
def load(path):
    d=pd.read_csv(path,dtype={'location':str}); d['date']=d.date.astype(str).str[:10]; return d
def factors(rel,T,n=4,lags=3,lo=1.0,hi=1.3):
    """rel: {release week: Series(value) by (date, location)}; only releases <= T are used."""
    ks=sorted(k for k in rel if k<=T); W=lambda a,b:(pd.Timestamp(a)+pd.Timedelta(days=7*b)).strftime('%Y-%m-%d'); step={}
    for j in range(lags):
        r=[]
        for t in [W(T,-i) for i in range(j+1,j+1+12)]:
            a,b=W(t,j),W(t,j+1)
            if a in rel and b in rel and b<=T:
                x=rel[a].get(t); y=rel[b].get(t)
                if x is None or y is None: continue
                m=x.index.intersection(y.index); m=[l for l in m if x[l]==x[l] and y[l]==y[l]]
                if len(m)>=40 and x[m].sum()>=500: r.append(y[m].sum()/x[m].sum())
            if len(r)==n: break
        step[j]=(st.median(r) if len(r)>=2 else 1.0,len(r))
    f={}
    for k in range(lags):
        p=1.0
        for j in range(k,lags): p*=step[j][0]
        f[k]=min(max(p,lo),hi)
    return f,step
def by_date(d):
    d=d[d.location!='US']; return {t:g.set_index('location').value.astype(float) for t,g in d.groupby('date')}
