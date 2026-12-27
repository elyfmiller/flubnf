import sys,os,glob,shutil; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+'/corrective/D')
import pandas as pd; from est import *
H=S+'/round-2026-12-26/hub'; TREE=S+'/corrective/engine/flubnf'; N='target-hospital-admissions_'
src={os.path.basename(p)[len(N):-4]:p for p in glob.glob(TREE+'/data/vintages/'+N+'*.csv')}; src.update({os.path.basename(p)[len(N):-4]:p for p in glob.glob(H+'/auxiliary-data/target-data-archive/'+N+'*.csv')})
src={k:v for k,v in src.items() if k>='2024-10-26'}; fr={k:load(v) for k,v in src.items()}; rel={k:by_date(d[d.date>='2024-10-01']) for k,d in fr.items()}
for arm in ('half',):
    B=f'{S}/corrective/D/hub_{arm}'; shutil.rmtree(B,ignore_errors=True); os.makedirs(B+'/auxiliary-data/target-data-archive'); os.makedirs(B+'/target-data')
    shutil.copy(H+'/auxiliary-data/locations.csv',B+'/auxiliary-data/'); shutil.copy(S+'/round-2026-12-26/truth_1223.csv',B+'/target-data/target-hospital-admissions.csv')
    os.symlink(H+'/hub-config',B+'/hub-config'); os.symlink(H+'/model-output',B+'/model-output')
out=[]
for T,d in sorted(fr.items()):
    f,s=factors(rel,T); f={k:v**.5 for k,v in f.items()}; r={'T':T,**{f'f{k}':round(v,4) for k,v in f.items()},**{f'n{j}':s[j][1] for j in s}}; out.append(r)
    for arm in ('half',):
        x=d.copy()
        if arm=='half':
            for k,v in f.items():
                t=(pd.Timestamp(T)-pd.Timedelta(days=7*k)).strftime('%Y-%m-%d'); m=x.date==t; x['value']=x.value.astype(float)
                x.loc[m,'value']=(x.value[m]*v+.5)//1
        x.to_csv(f'{S}/corrective/D/hub_{arm}/auxiliary-data/target-data-archive/{N}{T}.csv',index=False)
o=pd.DataFrame(out); o.to_csv(S+'/corrective/D/factors_half.csv',index=False); print(o[(o['T']>='2024-11-23')&(o['T'].str[5:7].isin(['10','11','12','01','02','03']))].to_string(index=False))
