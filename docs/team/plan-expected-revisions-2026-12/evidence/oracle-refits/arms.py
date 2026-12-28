"""Every arm against the first reported-data run, the 2025-11-29 week scored as uncorrected (addendum 2). Also arm against arm."""
import json,glob,sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; D=S+'/corrective/D/'
import pandas as pd,numpy as np
src=open(D+'score.py').read().split("a,b=rows(")[0]; exec(src)
R0=rows('raw'); P={}
pk={}
def peak(se,l):
    if (se,l) not in pk:
        y0=int(se[:4]); s=Y[l]; s=s[(s.index>=f'{y0}-10-01')&(s.index<=f'{y0+1}-05-01')]; pk[(se,l)]=s.idxmax()
    return pk[(se,l)]
rng=np.random.default_rng(1)
def boot(d):
    W=d.groupby('T')[['w0','w1']].sum().values; i=rng.integers(0,len(W),(4000,len(W))); b=W[i].sum(1); return np.quantile(b[:,1]/b[:,0],[.025,.975])
r=lambda d:d.w1.sum()/d.w0.sum()
def table(x):
    p=x[x.season<'2026']; o={}
    for n,d in [('all',x)]+[(s,g) for s,g in x.groupby('season')]+[('past',p),('peak 2+ ahead',p[p.k>=2]),('1 before to 2 after',p[p.k.between(-2,1)]),('3+ after',p[p.k<=-3]),('at or after (k<=0)',p[p.k<=0])]+[(f'h{h}',g) for h,g in x.groupby('h')]:
        lo,hi=boot(d); o[n]=f'{r(d):.3f} [{lo:.2f},{hi:.2f}]'
    o['weeks better']=f"{int((x.groupby('T').w1.sum()<x.groupby('T').w0.sum()).sum())} of {x['T'].nunique()}"; o['cover95']=f'{x.c950.mean():.3f} -> {x.c951.mean():.3f}'
    o['median/truth']=f"{np.exp(np.log((x.med0+1)/(x.y+1)).median()):.2f} -> {np.exp(np.log((x.med1+1)/(x.y+1)).median()):.2f}"; return o
arms=sys.argv[1:]; cols={}; 
for m in ('pf','analogue'):
    for arm in arms:
        x=R0.merge(rows(arm),on=['season','T','m','loc','h','y'],suffixes=('0','1')); x=x[x.m==m]
        if arm in ('cor','half'):
            z=x['T']=='2025-11-29'
            for c in ('w','med','c95'): x.loc[z,c+'1']=x.loc[z,c+'0']
        x['k']=[(pd.Timestamp(peak(s,l))-pd.Timestamp(T)).days//7 for s,l,T in zip(x.season,x['loc'],x['T'])]
        cols[(m,arm)]=table(x); x.to_pickle(D+f'pair_{m}_{arm}.pkl')
print(pd.DataFrame(cols).to_string())
