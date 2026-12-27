import pandas as pd,numpy as np,sys
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"
x=pd.read_pickle(S+'/corrective/D/cells.pkl'); t=pd.read_csv(S+'/round-2026-12-26/truth_1223.csv',dtype={'location':str}); Y=t.set_index(['location_name','date']).value
pk={}
for se in x.season.unique():
    y0=int(se[:4])
    for l in x['loc'].unique():
        s=Y[l]; s=s[(s.index>=f'{y0}-10-01')&(s.index<=f'{y0+1}-05-01')]; pk[(se,l)]=s.idxmax()
x['k']=[(pd.Timestamp(pk[(s,l)])-pd.Timestamp(T)).days//7 for s,l,T in zip(x.season,x['loc'],x['T'])]
g=x[x.m=='pf']; past=g[g.season<'2026']
r=lambda d:round(d.w1.sum()/d.w0.sum(),3)
rng=np.random.default_rng(1)
def boot(d):
    W=d.groupby('T')[['w0','w1']].sum(); o=[]
    for _ in range(4000):
        i=rng.integers(0,len(W),len(W)); b=W.iloc[i]; o.append(b.w1.sum()/b.w0.sum())
    return np.round(np.quantile(o,[.025,.5,.975]),3).tolist()
print('pooled',r(g),boot(g),'past',r(past),boot(past))
print('past k<=0',r(past[past.k<=0]),len(past[past.k<=0]),boot(past[past.k<=0]),' k==1',r(past[past.k==1]),' k>=2',r(past[past.k>=2]),boot(past[past.k>=2]),' k<=-3',r(past[past.k<=-3]),' -2..1',r(past[past.k.between(-2,1)]),boot(past[past.k.between(-2,1)]))
# national phase: weeks to US peak
usp={se:pk.get((se,'US')) or None for se in x.season.unique()}
for se in ('2024-25','2025-26'):
    y0=int(se[:4]); s=Y['US']; s=s[(s.index>=f'{y0}-10-01')&(s.index<=f'{y0+1}-05-01')]; usp[se]=s.idxmax()
print('US peaks',usp)
past=past.assign(K=[(pd.Timestamp(usp[s])-pd.Timestamp(T)).days//7 for s,T in zip(past.season,past['T'])])
print('by weeks to US peak',past.groupby(['season','K']).apply(r).unstack(0).to_string())
# known at the time: growth of the corrected newest week over the week before, per state (needs hub_cor)
import glob,os
cor={}
for p in glob.glob(S+'/corrective/D/hub_cor/**/target-hospital-admissions_*.csv',recursive=True): cor[p.split('_')[-1][:10]]=p
print(len(cor),'hub_cor files')
G={}
for T in g['T'].unique():
    if T not in cor: continue
    d=pd.read_csv(cor[T],dtype={'location':str}); d=d.pivot_table(index='location_name',columns='date',values='value'); a=T; b=(pd.Timestamp(T)-pd.Timedelta(days=7)).strftime('%Y-%m-%d')
    for l in d.index: G[(T,l)]=(d.loc[l,a]+1)/(d.loc[l,b]+1)
    G[(T,'~US')]=G.get((T,'US'))
g=g.assign(gr=[G.get((T,l),np.nan) for T,l in zip(g['T'],g['loc'])],ug=[G.get((T,'~US'),np.nan) for T in g['T']])
print(g.ug.isna().mean())
g['b']=pd.cut(g.gr,[0,.8,.95,1.1,1.3,1.6,9]); print(g.groupby(['b','season']).apply(r).unstack().to_string()); print(g.groupby('b').apply(r).to_dict()); print(g.groupby('b').size().to_dict())
u=g.groupby(['T']).apply(lambda d:pd.Series(dict(us_growth=round(d.ug.iloc[0],2),ratio=r(d)))); print(u.to_string())
g.to_pickle('pfcells.pkl')
