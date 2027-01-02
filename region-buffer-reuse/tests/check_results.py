import csv,json,sys
from pathlib import Path
r=Path(sys.argv[1])
fail=[]
for kind,expected,keys in [('region',648,['bpc','ch','fmt','cache','workload','rep']),('pipeline',162,['codec','cache','case','rep'])]:
    tables={}
    for v in ('base','candidate','control'):
        rows=[row for p in sorted(r.glob(f'{v}-{kind}-*.csv')) for row in csv.DictReader(p.open())]
        tables[v]={tuple(row[k] for k in keys):row for row in rows}
        if len(rows)!=expected or len(tables[v])!=expected: fail.append(f'{kind} {v} incomplete: {len(rows)}')
    a,b,c=(tables[v] for v in ('base','candidate','control'))
    for v,t in [('candidate',b),('control',c)]:
        mismatches=sum(any(a[k][f]!=t[k][f] for f in ('hash','cache_n','cache_mb','sample')) for k in a.keys()&t.keys())
        print(kind,v, 'differential mismatches',mismatches)
        if mismatches: fail.append(f'{kind} {v} mismatches: {mismatches}')
    if kind=='pipeline' and a.keys()==b.keys():
        import statistics
        for case in (0,1,3,4):
            ks=[k for k in a if int(a[k]['cache'])==16 and int(a[k]['case'])==case]
            if ks: print('warm case',case,'median allocated bytes baseline/candidate',statistics.median(int(a[k]['alloc_bytes']) for k in ks),statistics.median(int(b[k]['alloc_bytes']) for k in ks))
p=r/'fastcgi-results.json'
if p.exists():
    rows=json.loads(p.read_text())
    bad=[x for x in rows if not x['equal']]
    if len(rows)!=1710: fail.append(f'functional count {len(rows)} vs package expectation 1710')
    if bad: fail.append(f'{len(bad)} normalized output differences; inspect TIFF controls, no automatic waiver')
else: fail.append('functional missing')
p=r/'focused-fcgi.json'
if p.exists():
    rows=json.loads(p.read_text()); by={(x['rep'],x['cache'],x['case'],x['variant']):x for x in rows}
    if len(rows)!=108 or len(by)!=108: fail.append('performance incomplete')
    for k,x in by.items():
        b=by.get((*k[:3],'base'))
        if not b or b['digest']!=x['digest']: fail.append(f'timed digest differs: {k}')
else: fail.append('performance missing')
print('Research differential gate:', 'REVIEW REQUIRED' if fail else 'SCOPED PASS')
for x in fail: print(x)
sys.exit(bool(fail))
