"""Safety files for round 12-26: round 12-19's submitted h1-h3 moved to h0-h2 (same target weeks, rows otherwise verbatim), no h3."""
import csv,os,sys
D=os.path.dirname(os.path.abspath(__file__))
for m in ('NAU_PyBNF-OracleSIHRS','NAU_PyBNF-GroundHogCGR'):
    r=list(csv.DictReader(open(f'{D}/mo/{m}/2026-12-19-{m}.csv'))); o=[]
    for x in r:
        h=int(x['horizon'])
        if h>=1: x['horizon']=str(h-1); x['reference_date']='2026-12-26'; o.append(x)
    os.makedirs(f'{D}/safety/{m}',exist_ok=True); p=f'{D}/safety/{m}/2026-12-26-{m}.csv'
    w=csv.DictWriter(open(p,'w',newline=''),fieldnames=r[0].keys(),lineterminator='\n'); w.writeheader(); w.writerows(o); print(m,len(o),{(x['horizon'],x['target_end_date']) for x in o},len({x['location'] for x in o}))
