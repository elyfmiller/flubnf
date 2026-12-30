"""past.py <tag s23|s24|s25>: WIS of every team file of a past season, by cell (states, DC, PR; horizons 0 to 3), on the truth of 12-30."""
import sys,glob,os; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np; from multiprocessing import Pool
tag=sys.argv[1]; Q=S+'/round-2027-01-02/season/'; L=np.array([.01,.025,*[round(.05*i,2) for i in range(1,20)],.975,.99])
t=pd.read_csv(S+'/round-2027-01-02/truth_1230.csv',dtype={'location':str}); Y=t.set_index(['date','location']).value
def one(p):
    try:
        d=pd.read_parquet(p) if p.endswith('parquet') else pd.read_csv(p,dtype=str)
        d=d[(d.output_type.astype(str)=='quantile')&(d.target.astype(str)=='wk inc flu hosp')]
        if not len(d): return None
        d=pd.DataFrame(dict(fips=d.location.astype(str).str.zfill(2),horizon=d.horizon.astype(float).astype(int),k=d.output_type_id.astype(float).round(3),v=d.value.astype(float))); d=d[d.horizon.between(0,3)&(d.fips!='US')]
        x=d.pivot_table(index=['fips','horizon'],columns='k',values='v').reindex(columns=L.round(3)).dropna().reset_index()
        if not len(x): return None
        b=os.path.basename(p); r=b[:10]; x['target']=(pd.Timestamp(r)+pd.to_timedelta(7*x.horizon,unit='D')).dt.strftime('%Y-%m-%d'); y=Y.reindex(pd.MultiIndex.from_arrays([x.target,x.fips])).to_numpy(float)[:,None]; V=x[list(L.round(3))].to_numpy(float)
        o=x[['fips','horizon','target']].copy(); o['w']=(2*np.maximum(L*(y-V),(L-1)*(y-V))).mean(1); o['round']=r; o['model']=b[11:].rsplit('.',1)[0]; return o[o.w.notna()]
    except Exception as e: return p+' '+repr(e)[:80]
if __name__=='__main__':
    fs=[f for f in glob.glob(f'{S}/pastfield/{tag}/model-output/*/*') if f.endswith(('csv','parquet'))]; 
    with Pool(4) as P: r=P.map(one,fs,chunksize=8)
    bad=[x for x in r if isinstance(x,str)]; x=pd.concat([x for x in r if isinstance(x,pd.DataFrame)]); x.to_pickle(Q+f'{tag}.pkl'); print(tag,len(fs),'files',len(bad),'bad',bad[:3],x.model.nunique(),'teams',x['round'].min(),x['round'].max(),len(x))
