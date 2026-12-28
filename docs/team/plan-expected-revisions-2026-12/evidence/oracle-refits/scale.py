"""Independent check: the reported-data Oracle forecast multiplied by a factor, against the refit on corrected data. Factors: the specified estimator (A/estimator.py), newest week; off (1.0) where it is off."""
import json,glob,sys,re; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; D=S+'/corrective/D/'; sys.path.insert(0,S+'/corrective/A')
import pandas as pd,numpy as np, estimator as E
exec(open(D+'score.py').read().split("a,b=rows(")[0].split('def rows')[0])
N='target-hospital-admissions_'; rel={p[-14:-4]:pd.read_csv(p,dtype={'location':str}) for p in glob.glob(D+'hub_raw/auxiliary-data/target-data-archive/'+N+'*.csv')}
F={}
def f(T):
    if T not in F: F[T]=E.link_factors(rel,T)['factors'][0]
    return F[T]
def grid(arm):
    o=[]
    for p in glob.glob(f'{D}bt_{arm}/*/weeks/*/quantiles.json'):
        T=p.split('/')[-2]; q=json.load(open(p)); q=(q.get('members') or q)['pf']
        for l,z in q.items():
            for h in range(1,5):
                d=(pd.Timestamp(T)+pd.Timedelta(days=7*h)).strftime('%Y-%m-%d'); y=Y.get((l,d),np.nan)
                if str(h) not in z or not y==y or d>='2026-12-19': continue
                it=sorted((float(a),float(b)) for a,b in z[str(h)].items()); o.append((T,l,h-1,y,np.array([a for a,_ in it]),np.array([b for _,b in it])))
    return pd.DataFrame(o,columns=['T','loc','h','y','k','v'])
wis=lambda k,v,y:2*np.where(y>=v,k*(y-v),(1-k)*(v-y)).mean()
R=grid('raw'); base=[wis(k,v,y) for k,v,y in zip(R.k,R.v,R.y)]; X=R[['T','loc','h','y']].copy(); X['raw']=base
X['scaled']=[wis(k,v*f(T),y) for T,k,v,y in zip(R['T'],R.k,R.v,R.y)]
X['flat110']=[wis(k,v*1.10,y) for k,v,y in zip(R.k,R.v,R.y)]
X['flat120']=[wis(k,v*1.20,y) for k,v,y in zip(R.k,R.v,R.y)]
X['half_sc']=[wis(k,v*f(T)**.5,y) for T,k,v,y in zip(R['T'],R.k,R.v,R.y)]
R2=grid('raw2'); m=R2.set_index(['T','loc','h']); 
for arm in ('cor','raw2'):
    G=grid(arm).set_index(['T','loc','h']); X[arm]=[wis(*G.loc[(T,l,h),['k','v','y']]) for T,l,h in zip(X['T'],X['loc'],X.h)]
z=X['T']=='2025-11-29'; X.loc[z,'cor']=X.loc[z,'raw']
pp=pd.read_pickle(D+'pair_pf_cor.pkl').set_index(['T','loc','h']); X=X.join(pp[['k','season']],on=['T','loc','h'])
A={}
def age(T,l):
    if T not in A:
        d=pd.read_csv(D+'hub_cor/auxiliary-data/target-data-archive/'+N+T+'.csv'); y=int(T[:4])-(int(T[5:7])<8); d=d[(d.date>=f'{y}-10-01')&(d.date<=T)]; A[T]=d.pivot_table(index='location_name',columns='date',values='value')
    s=A[T].loc[l].dropna(); return round((pd.Timestamp(T)-pd.Timestamp(s.idxmax())).days/7)
X['age']=[age(T,l) for T,l in zip(X['T'],X['loc'])]; X.to_pickle(D+'scale.pkl')
rng=np.random.default_rng(3)
def boot(d,a,b):
    W=d.groupby('T')[[b,a]].sum().values; s=W[rng.integers(0,len(W),(4000,len(W)))].sum(1); return np.quantile(s[:,1]/s[:,0],[.025,.975]).round(2).tolist()
cols=['cor','scaled','half_sc','flat110','flat120','raw2']; p=X[X.season<'2026']
G=[('all',X),*X.groupby('season'),('peak 2+ ahead',p[p.k>=2]),('1 before to 2 after',p[p.k.between(-2,1)]),('3+ after',p[p.k<=-3]),('high 3+ old',X[X.age>=3]),('high newer',X[X.age<3]),*[(f'h{h}',g) for h,g in X.groupby('h')]]
print(pd.DataFrame({n:{c:round(d[c].sum()/d.raw.sum(),3) for c in cols} for n,d in G}).T.to_string())
print('refit / scaled',round(X.cor.sum()/X.scaled.sum(),3),boot(X,'cor','scaled'),{s:round(d.cor.sum()/d.scaled.sum(),3) for s,d in X.groupby('season')}); print('scaled / raw',boot(X,'scaled','raw'),'flat110',boot(X,'flat110','raw'))
