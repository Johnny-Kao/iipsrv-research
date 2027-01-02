#!/usr/bin/env python3
import csv, json, statistics, sys
from pathlib import Path
r=Path(sys.argv[1])
def read_csv(kind,v):
    rows=[]
    for f in sorted(r.glob(f'{v}-{kind}-*.csv')):
        rows+=list(csv.DictReader(f.open()))
    keys=['bpc','ch','fmt','cache','workload','rep'] if kind=='region' else ['codec','cache','case','rep']
    return {tuple(x[k] for k in keys):x for x in rows}
def delta(rows,a,b,metric):
    values=[(float(b[k][metric])/float(a[k][metric])-1)*100 for k in rows if float(a[k][metric])>0]
    return round(statistics.median(values),2) if values else "NOT TESTED"
for kind in ['region','pipeline']:
    a,b,c=[read_csv(kind,v) for v in ['base','candidate','control']]
    k=a.keys()&b.keys();print(kind,'rows',len(a),len(b),len(c),'paired',len(k),'digest/cache/sample mismatches',sum(any(a[i][z]!=b[i][z] for z in ['hash','cache_n','cache_mb','sample']) for i in k))
    metric='cpu_ns' if kind=='region' else 'cpu_us'; field='workload' if kind=='region' else 'case'
    print('all paired CPU median %',delta(k,a,b,metric))
    for case in range(9):
        for cache in [0,1,16]:
            kk=[i for i in k if int(a[i][field])==case and int(a[i]['cache'])==cache]; cc=set(kk)&c.keys()
            if kk: print(case,cache,'candidate %',delta(kk,a,b,metric),'control %',delta(cc,a,c,metric) if cc else 'NOT TESTED')
if (r/'focused-fcgi.json').exists():
    z=json.loads((r/'focused-fcgi.json').read_text());d={(i['rep'],i['cache'],i['case'],i['variant']):i for i in z}
    print('FastCGI', {v:sum(x['requests'] for x in z if x['variant']==v) for v in ['base','candidate','control']})
    print('digest mismatches',sum(d[i['rep'],i['cache'],i['case'],'base']['digest']!=i['digest'] for i in z if (i['rep'],i['cache'],i['case'],'base') in d))
    for case in sorted({i['case'] for i in z}):
        for cache in [0,16]:
            for v in ['candidate','control']:
                pairs=[(d[j,cache,case,'base'],d[j,cache,case,v]) for j in sorted({x['rep'] for x in z}) if (j,cache,case,'base') in d and (j,cache,case,v) in d]
                if pairs: print(case,cache,v,{f:round(statistics.median((b[f]/a[f]-1)*100 for a,b in pairs if a[f]>0),2) if any(a[f]>0 for a,b in pairs) else 'NOT TESTED' for f in ['wall_ms','p50_ms','cpu_ms','rss_kib']})
if (r/'fastcgi-results.json').exists():
    z=json.loads((r/'fastcgi-results.json').read_text());print('functional exact normalized equality',sum(i['equal'] for i in z),'/',len(z),'image responses',sum(i['image'] for i in z))
