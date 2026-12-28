exec(open('/tmp/claude-0/-home-user-flubnf/c19b368a-f5ec-55f1-90bf-d028496f999b/scratchpad/corrective/D/scale.py').read().split("wis=lambda")[0])
R=grid('raw'); at=lambda k,v,q:v[np.abs(k-q).argmin()]
for n,g in (('raw',lambda T:1),('raised',f)):
    c=[at(k,v,.025)*g(T)<=y<=at(k,v,.975)*g(T) for T,k,v,y in zip(R['T'],R.k,R.v,R.y)]; c5=[at(k,v,.25)*g(T)<=y<=at(k,v,.75)*g(T) for T,k,v,y in zip(R['T'],R.k,R.v,R.y)]
    m=[(at(k,v,.5)*g(T)+1)/(y+1) for T,k,v,y in zip(R['T'],R.k,R.v,R.y)]; print(n,'95%',round(np.mean(c),3),'50%',round(np.mean(c5),3),'median/truth',round(float(np.median(m)),2))
