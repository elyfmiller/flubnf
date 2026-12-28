"""Exploratory: weeks since each state's season high on the corrected counts known at the as-of week, against the paired ratios."""
import pandas as pd,numpy as np
D="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective/D/"; N='hub_cor/auxiliary-data/target-data-archive/target-hospital-admissions_'
rng=np.random.default_rng(2)
def boot(d):
    W=d.groupby('T')[['w0','w1']].sum().values; b=W[rng.integers(0,len(W),(4000,len(W)))].sum(1); return np.quantile(b[:,1]/b[:,0],[.025,.975]).round(2).tolist()
A={}
def age(T,l):
    if T not in A:
        d=pd.read_csv(D+N+T+'.csv'); y=int(T[:4])-(int(T[5:7])<8); d=d[(d.date>=f'{y}-10-01')&(d.date<=T)]; A[T]=d.pivot_table(index='location_name',columns='date',values='value')
    s=A[T].loc[l].dropna(); return round((pd.Timestamp(T)-pd.Timestamp(s.idxmax())).days/7)
f=lambda d:f'{d.w1.sum()/d.w0.sum():.3f} {boot(d)} n {len(d)} weeks {d["T"].nunique()}' if len(d) else '-'
for arm in ('cor','half','raw2'):
    x=pd.read_pickle(D+f'pair_pf_{arm}.pkl'); x['age']=[age(T,l) for T,l in zip(x['T'],x['loc'])]
    print('==',arm); 
    for n,g in (('high 3+ weeks old',x[x.age>=3]),('newer',x[x.age<3]),('age 0',x[x.age==0]),('age 1-2',x[x.age.isin([1,2])])): print(n,'|',f(g),'|',{s:round(h.w1.sum()/h.w0.sum(),3) for s,h in g.groupby('season')})
    print({k:round(h.w1.sum()/h.w0.sum(),3) for k,h in x.groupby(x.age.clip(upper=6))})
