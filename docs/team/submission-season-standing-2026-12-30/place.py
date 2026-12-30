"""Our replays among the real teams of each past season: pairwise relative WIS and place, cumulative from our first replayed round, at each target week."""
import sys; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np; Q=S+'/round-2027-01-02/season/'
def pw(g):
    m=g.pivot_table(index=['round','fips','horizon'],columns='model',values='w'); b=m['FluSight-baseline'].notna(); m=m[[x for x in m if m.loc[b,x].notna().mean()>=.75]]; M=m.to_numpy(float); ok=(~np.isnan(M)).astype(float); s=np.nan_to_num(M).T@ok; r=pd.Series(np.exp(np.log(s/s.T).mean(1)),index=m.columns); return r/r['FluSight-baseline']
k=['season','asof','fips','horizon']; R=pd.read_pickle(S+'/round-2026-12-26/bt/R.pkl')[k+['O','S05','GH_G','GH_L05']]
w=pd.read_csv(S+'/wphase/data/cells.csv.gz',dtype={'fips':str}); w=w[w.arm=='w0.5-k1'].set_index(k).wis.rename('W5'); R=R.join(w,on=k); R=R[R.fips!='US'].reset_index(drop=True); R['round']=(pd.to_datetime(R['asof'])+pd.Timedelta('7D')).dt.strftime('%Y-%m-%d'); R['target']=(pd.to_datetime(R['round'])+pd.to_timedelta(7*R.horizon,unit='D')).dt.strftime('%Y-%m-%d')
N={'O':'Oracle','S05':'Oracle stage .5','GH_G':'Groundhog'}
out=[]
for tag,s,dec in (('s23','2023-24','2023-12-30'),('s24','2024-25','2024-12-28'),('s25','2025-26','2025-12-27')):
    x=pd.read_pickle(Q+tag+'.pkl'); r=R[R.season==s]; x=x[x['round'].isin(r['round'])]
    chk=x[x.model=='FluSight-baseline'].merge(pd.read_pickle(S+'/round-2026-12-26/bt/R.pkl').assign(round=lambda d:(pd.to_datetime(d['asof'])+pd.Timedelta('7D')).dt.strftime('%Y-%m-%d'))[['round','fips','horizon','base']],on=['round','fips','horizon']); print(s,'baseline check',round((chk.w-chk.base).abs().sum()/chk.base.sum(),4))
    Z=pd.concat([x[['round','fips','horizon','target','model','w']]]+[r[['round','fips','horizon','target',c]].rename(columns={c:'w'}).assign(model='US:'+n) for c,n in N.items()]).dropna()
    ends=sorted(Z.target.unique()); pts=[e for e in ends if e[5:7] in ('12','01','02')]+[ends[-1]]
    for e in pts[::1]:
        z=pw(Z[Z.target<=e]); real=z[~z.index.str.startswith('US:')]; d={'season':s,'through':e,'teams':len(real),'ens':round(z['FluSight-ensemble'],2),'ens place':int((real<z['FluSight-ensemble']).sum()+1),'middle':round(real.median(),2)}
        for n in N.values(): v=z.get('US:'+n,np.nan); d[n]=round(v,2); d[n+' pl']=int((real<v).sum()+1)
        out.append(d)
o=pd.DataFrame(out); pd.set_option('display.width',220); print(o.to_string(index=False)); o.to_csv(Q+'places.csv',index=False)
# do places at the end of December last? every real team
for tag,s,dec in (('s23','2023-24','2023-12-30'),('s24','2024-25','2024-12-28'),('s25','2025-26','2025-12-27')):
    x=pd.read_pickle(Q+tag+'.pkl'); a=pw(x[x.target<=dec]); b=pw(x); c=a.index.intersection(b.index); a,b=a[c].rank(),b[c].rank(); mid=len(c); lo=a>.7*mid; print(s,'teams in both',mid,'rank correlation Dec to end',round(a.corr(b),2),'| teams in the bottom 30% in December: median move',round((a-b)[lo].median(),1),'ended in the top half',int((b[lo]<=mid/2).sum()),'of',int(lo.sum()),'| typical move',round((a-b).abs().median(),1))
