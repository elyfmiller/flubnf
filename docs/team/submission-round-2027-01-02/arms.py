"""Which settings did best in past weeks like this one: the US just rose 15%+ first report to first report to a season high, mid-December to mid-January; and states likewise."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"
import pandas as pd,numpy as np; pd.set_option('display.width',240); pd.set_option('display.max_columns',40)
R=pd.read_csv if 0 else None
R=pd.read_pickle(S+'/round-2026-12-26/bt/R.pkl'); R=R[(R.fr>=10)&(R.fips!='US')]
g=pd.read_csv(S+'/round-2026-12-26/bt/ghpairs.csv'); g=g[g.arm.isin(['L05T20','L1T20','L025'])]; g['fips']=g.fips.astype(str).str.zfill(2); g=g.pivot_table(index=['asof','fips','horizon'],columns='arm',values='wis').add_prefix('GP_'); R=R.join(g,on=['asof','fips','horizon'])
f=pd.read_pickle(S+'/round-2026-12-26/bt/f.pkl'); us=f.drop(columns='US').sum(axis=1)
d=pd.to_datetime(R['asof']); md=d.dt.strftime('%m-%d'); win=(md>='12-15')|(md<='01-15')
print('US weeks in the window'); u=R[win].groupby('asof')[['u1','u0']].first().round(2); print(u.T.to_string())
O=['ENS','O','S1','S05','w0.5-k0.7','B1','B05']; G=['ENS','GH_G','GH_L1','GH_L05','GH_T20','GP_L05T20','GP_L1T20','GP_L025']
def t(x,A,l):
    y=x.dropna(subset=A+['base']); r={'set':l,'weeks':y['asof'].nunique(),'n':len(y)}; r.update({a.replace('GH_','').replace('GP_',''):round(y[a].sum()/y.base.sum(),3) for a in A}); return r
# state at its own season high on first reports
hi={}
def high(a,l):
    if (a,l) not in hi:
        T=pd.Timestamp(a); y=T.year-(T.month<8); s=f[l] if l in f else pd.Series(dtype=float); s=s[(s.index>=f'{y}-10-01')&(s.index<=T)]; hi[(a,l)]=bool(len(s) and s.get(T,-1)>=s.max())
    return hi[(a,l)]
R['hi']=[high(a,l) for a,l in zip(R['asof'],R.fips)]
for A in (O,G):
    rows=[t(R[win&(R.u1>=1.15)],A,'US up 15%+, window'),t(R[win&(R.u1<1.15)],A,'US other, window')]
    x=R[win&(R.u1>=1.15)]; rows+=[t(x[x.horizon==h],A,f'  US up, h{h}') for h in range(4)]+[t(z,A,'  US up, '+s) for s,z in x.groupby('season')]
    x=R[win&(R.g1>=1.2)&R.hi]; rows+=[t(x,A,'state up 20%+ to a high')]+[t(x[x.horizon.isin(h)],A,f'  h{h[0]}-{h[-1]}') for h in ([0,1],[2,3])]+[t(z,A,'  '+s) for s,z in x.groupby('season')]
    rows+=[t(R[win&(R.g1<.95)],A,'state fell')]; print(pd.DataFrame([r for r in rows if r['n']]).to_string(index=False)); print()
for a,z in R[win&(R.u1>=1.15)].groupby('asof'): print(a,round(z.u1.iloc[0],2),{k:v for k,v in t(z,O,'')
 .items() if k not in('set','weeks')})
