import sys,glob,re,pandas as pd,numpy as np
S="/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/"; G=S+'corrective/G/'; sys.path.insert(0,S+'corrective/A'); import estimator as E
rd=lambda p:pd.read_csv(p,dtype={'location':str}); D=lambda d:d.assign(date=d.date.astype(str).str[:10])
rel={p[-14:-4]:D(rd(p)) for p in glob.glob(G+'rel/*.csv')}; l=D(rd(G+'live_1107.csv')); 
if l.date.max()=='2026-11-07': rel['2026-11-07']=l
Y=D(rd(S+'round-2026-12-26/truth_1223.csv')).set_index(['location','date']).value.astype(float)
wk=lambda a,k:(pd.Timestamp(a)+pd.Timedelta(days=7*k)).strftime('%Y-%m-%d')
def load(m):
    o=[]
    for p in sorted(glob.glob(G+f'sub/*-{m}.csv')):
        d=pd.read_csv(p,dtype=str); d=d[(d.output_type=='quantile')&d.target.str.contains('hosp')&d.horizon.isin(list('0123'))]; o.append(d.assign(k=d.output_type_id.astype(float),v=d.value.astype(float),h=d.horizon.astype(int))[['reference_date','location','h','k','v']])
    d=pd.concat(o).sort_values(['reference_date','location','h','k']); return {a:(g.k.values,g.v.values) for a,g in d.groupby(['reference_date','location','h'])}
wis=lambda k,v,y:2*np.where(y>=v,k*(y-v),(1-k)*(v-y)).mean()
F={}; est={}
for T in {wk(r,-1) for r,_,_ in load('NAU_PyBNF-OracleSIHRS')}:
    if T in rel: r=E.link_factors(rel,T); F[T]=r['factors'][0] if r['on'] else 1.0; est[T]=E.correct(rel[T],r)
def back(T,l,c={}):
    if (T,l) not in c:
        d=est[T]; s=d[(d.location==l)&(d.date>='2026-10-01')].set_index('date').value.astype(float).dropna(); c[(T,l)]=round((pd.Timestamp(T)-pd.Timestamp(s[s==s.max()].index[-1])).days/7) if len(s) else 0
    return c[(T,l)]
rep={T:d[d.date==T].set_index('location').value.astype(float) for T,d in rel.items()}
def perfect(T,l):
    a,b=rep[T].get(l,np.nan),Y.get((l,T),np.nan); return float(np.clip(b/a,.5,2)) if a>=10 and b==b else 1.0
if __name__=='__main__':
    ens=load('FluSight-ensemble'); print('factors',{k:round(v,3) for k,v in sorted(F.items())})
    for m in ('NAU_PyBNF-OracleSIHRS','NAU_PyBNF-GroundHogCGR'):
        o=[]
        for (r,l,h),(k,v) in load(m).items():
            T,d=wk(r,-1),wk(r,h); y=Y.get((l,d),np.nan)
            if d>'2026-12-12' or not y==y or T not in F: continue
            e=ens.get((r,l,h)); p=perfect(T,l); o.append(dict(r=r,l=l,h=h,y=y,med=v[len(v)//2],sub=wis(k,v,y),raised=wis(k,v*F[T],y),half=wis(k,v*F[T]**.5,y),flat110=wis(k,v*1.1,y),flat120=wis(k,v*1.2,y),perfect=wis(k,v*p,y),ens=wis(*e,y) if e else np.nan,back=back(T,l),p=p))
        x=pd.DataFrame(o); x.to_pickle(G+m[-6:]+'.pkl'); st=x[x.l!='US']; C=['raised','half','flat110','flat120','perfect']
        R=lambda d:pd.Series({**{c:round(d[c].sum()/d['sub'].sum(),3) for c in C},'sub/ens':round(d.dropna()['sub'].sum()/d.dropna().ens.sum(),3),'raised/ens':round(d.dropna().raised.sum()/d.dropna().ens.sum(),3),'perf/ens':round(d.dropna().perfect.sum()/d.dropna().ens.sum(),3),'med/truth':round(float(np.exp(np.log((d.med+1)/(d.y+1)).median())),2),'n':len(d)})
        print('\n==',m); print(pd.DataFrame({'states':R(st),'US':R(x[x.l=='US']),'high 3+ back':R(st[st.back>=3]),'high newer':R(st[st.back<3])}).T.to_string()); print(st.groupby('r').apply(R).to_string()); print(st.groupby('h').apply(R).to_string())
