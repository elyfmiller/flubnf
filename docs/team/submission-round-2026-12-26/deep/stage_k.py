import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np
pd.set_option('display.width',220); D=S+'/round-2026-12-26/'
t=pd.read_csv(D+'truth_1223.csv',dtype={'location':str}); t=t[t.location!='US'].rename(columns={'location':'fips','date':'target','value':'y'})
q=pd.read_csv(D+'bt/oq.csv.gz',dtype={'location':str}).rename(columns={'location':'fips'})
w=pd.read_csv(S+'/wphase/data/quantiles.csv.gz',dtype={'location':str},nrows=5); print(list(w.columns))
c0='w0.25-k0.7'; w=pd.read_csv(S+'/wphase/data/quantiles.csv.gz',dtype={'location':str},usecols=['season','asof','location','horizon','quantile',c0]).rename(columns={'location':'fips',c0:'O','quantile':'level'})
q=q.merge(w,on=['season','asof','fips','horizon','level'])
q['O_S05']=(q.O+q.S05)/2; q['S1_S05']=(q.S1+q.S05)/2; q['all3']=(q.O+q.S1+q.S05)/3
q['target']=(pd.to_datetime(q['asof'])+pd.to_timedelta(7*(q.horizon+1),unit='D')).dt.strftime('%Y-%m-%d'); q=q.merge(t[['target','fips','y']],on=['target','fips'])
A=['O','S1','S05','O_S05','S1_S05','all3']
for a in A: q['p_'+a]=2*np.maximum(q.level*(q.y-q[a]),(q.level-1)*(q.y-q[a]))
s=q.groupby(['season','asof','fips','horizon'])[['p_'+a for a in A]].mean().rename(columns=lambda c:c[2:]).reset_index()
b=pd.read_csv(D+'bt/ocells.csv.gz',dtype={'fips':str}); b=b[b.arm=='O'][['season','asof','fips','horizon','base_wis','wis']]; s=s.merge(b,on=['season','asof','fips','horizon']); print('O check max diff',(s.O-s.wis).abs().quantile([.5,.99]).tolist(),len(s))
pk={}
for se in s.season.unique():
    y0=int(se[:4]); z=t[t.target.between(f'{y0}-10-01',f'{y0+1}-05-01')]; i=z.groupby('fips').y.idxmax(); 
    for l,j in i.items(): pk[(se,l)]=z.loc[j,'target']
s['peak']=[pk.get((a,l)) for a,l in zip(s.season,s.fips)]; s['k']=((pd.to_datetime(s.peak)-pd.to_datetime(s['asof'])).dt.days//7)
def tab(x,by): 
    g=x.groupby(by,observed=True)[A+['base_wis']].sum(); r=g[A].div(g.base_wis,axis=0).round(3); r['n']=x.groupby(by,observed=True).size(); return r
m=pd.to_datetime(s['asof']).dt.month; w=s[m.isin([12,1,2])]
print('by weeks from last data week to state peak (Dec-Feb)'); print(tab(w[w.k.between(-3,6)],'k'))
print('by season, k 1-3'); print(tab(w[w.k.between(1,3)],['season','k']))
d=s[(pd.to_datetime(s['asof']).dt.strftime('%m-%d')>='12-13')&(pd.to_datetime(s['asof']).dt.strftime('%m-%d')<='12-26')]
print('same calendar weeks'); print(tab(d,['season','asof'])); print(tab(d,'season')); print('h2-3',tab(d[d.horizon>1],'season'))
# expected score under peak-timing weights, using per-cell-weighted pooled relWIS by k
R=tab(w[w.k.between(-3,6)],'k')[A]
for n,p in {'B, US odds':{-2:.04,0:.11,1:.33,2:.35,3:.10,4:.07},'state mix (12 past, 12 flat/at, 27 rising)':{-2:.2,0:.2,1:.25,2:.22,3:.08,4:.05},'pessimist (peaked)':{-2:.4,0:.3,1:.2,2:.1}}.items(): print(n,(sum(R.loc[k]*v for k,v in p.items())/sum(p.values())).round(3).to_dict())
s.to_pickle(D+'deep/lane/stage_cells.pkl')
