"""Paired score of the Oracle (pf) and the Groundhog (analogue) refits, raw against cor. Design: prereg.md."""
import json,glob,os,sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"
import pandas as pd,numpy as np
pd.set_option('display.width',200); D=S+'/corrective/D/'
t=pd.read_csv(S+'/round-2026-12-26/truth_1223.csv',dtype={'location':str}); Y=t.set_index(['location_name','date']).value
def rows(arm):
    o=[]
    for p in glob.glob(f'{D}bt_{arm}/*/weeks/*/quantiles.json'):
        T=p.split('/')[-2]; se=p.split('/')[-4]; q=json.load(open(p))
        q=q.get('members') or q
        for m in ('pf','analogue','pf_filter'):
            for l,z in (q.get(m) or {}).items():
                for h in range(1,5):
                    if str(h) not in z: continue
                    d=(pd.Timestamp(T)+pd.Timedelta(days=7*h)).strftime('%Y-%m-%d'); y=Y.get((l,d),np.nan)
                    if not y==y or d>='2026-12-19': continue
                    k=np.array([float(a) for a in z[str(h)]]); v=np.array(list(z[str(h)].values()),float); e=y-v
                    o.append((se,T,m,l,h-1,2*np.where(e>=0,k*e,(k-1)*e).mean(),float(v[np.abs(k-.5)<1e-6][0]),y,float(v[np.abs(k-.025)<1e-6][0])<=y<=float(v[np.abs(k-.975)<1e-6][0])))
    return pd.DataFrame(o,columns=['season','T','m','loc','h','w','med','y','c95'])
a,b=rows('raw'),rows('cor'); x=a.merge(b,on=['season','T','m','loc','h','y'],suffixes=('0','1')); x.to_pickle(D+'cells.pkl')
pk={}
for se in x.season.unique():
    y0=int(se[:4])
    for l in x['loc'].unique():
        s=Y[l]; s=s[(s.index>=f'{y0}-10-01')&(s.index<=f'{y0+1}-05-01')]; pk[(se,l)]=s.idxmax()
x['k']=[(pd.Timestamp(pk[(s,l)])-pd.Timestamp(T)).days//7 for s,l,T in zip(x.season,x['loc'],x['T'])]
def R(g): r=g.w1.sum()/g.w0.sum(); return pd.Series(dict(ratio=round(r,3),n=len(g),weeks=g['T'].nunique(),med0=round(np.exp(np.log((g.med0+1)/(g.y+1)).median()),2),med1=round(np.exp(np.log((g.med1+1)/(g.y+1)).median()),2),c0=round(g.c950.mean(),2),c1=round(g.c951.mean(),2)))
print('weeks paired',x.groupby('season')['T'].nunique().to_dict())
for m,g in x.groupby('m'):
    print('==',m); print('all',R(g).to_dict()); print(g.groupby('season').apply(R).to_string()); print(g.groupby(['season',g.h.map(lambda h:'h0' if h==0 else 'h1-3')]).apply(R).ratio.unstack().to_string()); print(g.groupby('h').apply(R).ratio.to_dict())
    z=g[g.season<'2026']; print('by weeks to state peak',z[z.k.between(-3,6)].groupby('k').apply(R)[['ratio','n']].T.to_string())
    w=g.groupby('T')[['w0','w1']].sum(); w=(w.w1/w.w0).round(3); print('by week',w.to_dict()); lr=np.log(w); print('weeks better',int((w<1).sum()),'of',len(w),'mean log ratio 95%',np.round(np.exp([lr.mean()-2*lr.std()/len(w)**.5,lr.mean(),lr.mean()+2*lr.std()/len(w)**.5]),3).tolist())
