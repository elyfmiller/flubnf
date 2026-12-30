import pandas as pd,numpy as np; pd.set_option('display.width',250); pd.set_option('display.max_columns',40)
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/"
k=['season','asof','fips','horizon']; R=pd.read_pickle(S+'round-2026-12-26/bt/R.pkl')[k+['O','S05','GH_G','GH_L05','ENS','base']]
w=pd.read_csv(S+'wphase/data/cells.csv.gz',dtype={'fips':str}); w=w[w.arm.isin(['w0.5-k1','w0.25-k0.7'])].pivot_table(index=k,columns='arm',values='wis'); R=R.join(w,on=k).dropna(); R=R[R.fips!='US']
R['t']=(pd.to_datetime(R['asof'])+pd.to_timedelta(7*(R.horizon+1),unit='D')); A=['w0.5-k1','O','S05','GH_G','GH_L05','ENS']
n=pd.read_pickle(S+'round-2027-01-02/season/now.pkl'); m={'NAU_PyBNF-OracleSIHRS':'Oracle','NAU_PyBNF-GroundHogCGR':'Groundhog','FluSight-ensemble':'ENS','FluSight-baseline':'base'}
p=n[n.model.isin(m)].assign(model=lambda d:d.model.map(m)).pivot_table(index=['round','location','horizon','target'],columns='model',values='w').reset_index()
print('cumulative WIS over the baseline, by last target week')
for s,g in R.groupby('season'):
    d=g.groupby('t')[A+['base']].sum().sort_index(); c=d.cumsum(); r=c[A].div(c.base,axis=0).round(2); r['share of season so far']=(c.base/c.base.iloc[-1]).round(2); y=d.base
    sel=[x for x in r.index if (x.month in (11,12,1,2)) ]+[r.index[-1]]; print(s); r.index=r.index.strftime('%m-%d'); print(r.loc[[x.strftime('%m-%d') for x in sel]].iloc[::1].T.to_string())
print('2026-27, as submitted, same cells')
for c_ in ('Oracle','Groundhog'):
    d=p.dropna(subset=[c_,'ENS','base']).groupby('target')[[c_,'ENS','base']].sum(); c=d.cumsum(); print(pd.DataFrame({c_:c[c_]/c.base,'ENS':c.ENS/c.base,c_+'/ENS':c[c_]/c.ENS}).round(2).T.to_string())
