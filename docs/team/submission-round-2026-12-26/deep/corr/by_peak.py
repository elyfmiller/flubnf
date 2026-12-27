"""Value of correcting the last week, Oracle stage 0.5 (scaled forecasts as a stand-in for a refit), by weeks from the data week to the peak."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"
import pandas as pd,numpy as np
pd.set_option('display.width',220)
D=S+'/round-2026-12-26/deep/'
o=pd.read_pickle(D+'A/past_cells.pkl'); o=o[o.arm=='Oracle S05']; K=['none','flat','half','state','act']
s=pd.read_pickle(D+'lane/stage_cells.pkl')[['season','asof','fips','horizon','k','peak']].rename(columns={'fips':'location'})
m=o.merge(s,on=['season','asof','location','horizon']); print(len(o),len(m),m.season.unique())
m=m[pd.to_datetime(m['asof']).dt.month.isin([12,1,2])]; m['h']=np.where(m.horizon==0,'h0','h1-3')
def T(g): x=g[K].sum(); r=(x/x.none).round(3); r['n']=len(g); r['weeks']=g['asof'].nunique(); return r
z=m[m.k.between(-3,6)]
print('state peak distance'); print(z.groupby(['h','k']).apply(T).to_string()); a=z.groupby('k').apply(T); print('all horizons'); print(a.to_string())
# national peak distance
t=pd.read_csv(S+'/round-2026-12-26/truth_1223.csv',dtype={'location':str}); u=t[t.location=='US'].set_index('date').value
npk={se:u[(u.index>=f'{se[:4]}-10-01')&(u.index<=f'{int(se[:4])+1}-05-01')].idxmax() for se in m.season.unique()}; print(npk)
m['kn']=(pd.to_datetime(m.season.map(npk))-pd.to_datetime(m['asof'])).dt.days//7
print('US peak distance'); print(m[m.kn.between(-3,6)].groupby(['kn']).apply(T).to_string()); print(m[m.kn.between(-3,6)].groupby(['h','kn']).apply(T).to_string())
P={'B US odds':{-1:.04,0:.11,1:.33,2:.35,3:.10,4:.07},'state mix':{-2:.2,0:.2,1:.25,2:.22,3:.08,4:.05},'peaked':{-2:.4,0:.3,1:.2,2:.1}}
W=z.groupby('k')[K].mean()
for n,p in P.items():
    r=sum(a.loc[k,K]*v for k,v in p.items())/sum(p.values()); print(n,'ratio-weighted',r.round(3).to_dict())
