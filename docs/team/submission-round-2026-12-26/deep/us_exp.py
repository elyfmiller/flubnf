import sys,glob,os; S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad"; sys.path.insert(0,S+"/pylib")
import pandas as pd,numpy as np
D=S+'/round-2026-12-26/'; s=pd.read_pickle(D+'deep/B/scen.pkl'); print(type(s), s.shape if hasattr(s,'shape') else {k:getattr(v,'shape',type(v)) for k,v in s.items()} if isinstance(s,dict) else '')
def L(p):
    d=pd.read_parquet(p) if p.endswith('parquet') else pd.read_csv(p,dtype={'location':str,'output_type_id':str}); d=d[(d.target=='wk inc flu hosp')&(d.output_type=='quantile')]; d=d.assign(q=d.output_type_id.astype(float).round(3),horizon=d.horizon.astype(int)); d=d[d.horizon.between(0,3)&(d.location=='US')]; return d.pivot_table(index='horizon',columns='q',values='value') if len(d) else None
for p in sorted(glob.glob(D+'field/*')):
    w=L(p)
    if w is not None: print(os.path.basename(p)[11:-4], w[.5].round().tolist())
G={l:L(f'{D}in/{l}/2026-12-26-NAU_PyBNF-GroundHogCGR.csv') for l in ('G05','G1','G0','G05T20')}
G['avg05']=(G['G05']+G['G05T20'])/2; G['avg1']=(G['G1']+G['G05T20'])/2; G['avg_1_05']=(G['G1']+G['G05'])/2; G['avg3']=(G['G1']+G['G05T20']+G['G05'])/3
for k,v in G.items(): print(k,'med',v[.5].round().tolist(),'95%',v[.025].round().tolist(),v[.975].round().tolist())
if isinstance(s,dict):
    for k,v in s.items():
        a=np.asarray(v) if not isinstance(v,(str,float,int)) else v; print(k,getattr(a,'shape',a) if hasattr(a,'shape') else a)
Z=np.load(D+'deep/lane/Bc/L.npy'); q=np.array(G['G05'].columns); print('sim medians',np.median(Z,0).round())
def ex(w,Z): 
    V=w.to_numpy(float); return [float((2*np.maximum(q*(Z[:,h:h+1]-V[h]),(q-1)*(Z[:,h:h+1]-V[h]))).mean()) for h in range(4)]
low=Z[Z[:,1]<np.quantile(Z[:,1],.35)]; ref=ex(G['G05'],Z); rl=ex(G['G05'],low)
for k,v in G.items(): a=ex(v,Z); b=ex(v,low); print(f'{k:9s} expected US WIS vs G05: all paths {sum(a)/sum(ref):.3f} by h {[round(x/y,2) for x,y in zip(a,ref)]} | lowest third of paths {sum(b)/sum(rl):.3f}')
