import pandas as pd,numpy as np
D="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective/D/"
g=pd.read_pickle(D+'pfcells.pkl'); m=g['T']=='2025-11-29'; g.loc[m,'w1']=g.loc[m,'w0']; g.loc[m,['med1','c951']]=g.loc[m,['med0','c950']].values
r=lambda d:round(d.w1.sum()/d.w0.sum(),3)
rng=np.random.default_rng(1)
def boot(d):
    W=d.groupby('T')[['w0','w1']].sum(); o=[]
    for _ in range(4000):
        b=W.iloc[rng.integers(0,len(W),len(W))]; o.append(b.w1.sum()/b.w0.sum())
    return np.round(np.quantile(o,[.025,.975]),3).tolist()
p=g[g.season<'2026']
print('all',r(g),boot(g)); print('past',r(p),boot(p)); print(g.groupby('season').apply(r).to_dict()); 
for n,d in (('k<=0',p[p.k<=0]),('k>=1',p[p.k>=1]),('-2..1',p[p.k.between(-2,1)]),('k>=2',p[p.k>=2]),('k<=-3',p[p.k<=-3])): print(n,r(d),boot(d),len(d))
print('by h',g.groupby('h').apply(r).to_dict()); print('c95',round(g.c950.mean(),3),round(g.c951.mean(),3))
print('largest 5 weeks share', g.groupby('T').w0.sum().sort_values(ascending=False).head(5).round().to_dict())
