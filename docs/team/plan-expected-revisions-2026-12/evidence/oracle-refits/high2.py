"""The season-high rows under the rule's own definition: estimated counts by estimator.py (four weeks), highest since October 1, the latest week if tied, 3 or more weeks back."""
import sys,glob,pandas as pd,numpy as np
W="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective/"; sys.path.insert(0,W+'A'); import estimator as E
N='target-hospital-admissions_'; rel={p[-14:-4]:pd.read_csv(p,dtype={'location':str}) for p in glob.glob(W+'D/hub_raw/auxiliary-data/target-data-archive/'+N+'*.csv')}
X=pd.read_pickle(W+'D/scale.pkl'); h=pd.read_pickle(W+'D/pair_pf_half.pkl').set_index(['T','loc','h']).w1.rename('half'); X=X.join(h,on=['T','loc','h']); A={}
def back(T,l):
    if T not in A:
        r=E.link_factors(rel,T); d=E.correct(rel[T],r); d['date']=d.date.astype(str).str[:10]; y=int(T[:4])-(int(T[5:7])<8); A[T]=d[d.date>=f'{y}-10-01'].pivot_table(index='location_name',columns='date',values='value')
    s=A[T].loc[l].dropna(); hi=s[s==s.max()].index[-1]; return round((pd.Timestamp(T)-pd.Timestamp(hi)).days/7)
X['b']=[back(T,l) for T,l in zip(X['T'],X['loc'])]
for n,g in (('3+ back',X[X.b>=3]),('newer',X[X.b<3])): print(n,len(g),{c:round(g[c].sum()/g.raw.sum(),3) for c in ('scaled','cor','half','flat110','raw2')})
c=X[X.b>=3].groupby('T')['loc'].nunique(); print(c.to_dict())
