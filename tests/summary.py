import csv,statistics,json,sys
from pathlib import Path
p=Path(__file__).parent
result=[]
for pattern in ['resource-*.csv','server-perf-*.csv','followup/edge_results.csv']:
 for file in sorted(p.glob(pattern)):
  rows=list(csv.DictReader(file.open())); groups={}
  for r in rows:
   key=tuple((k,r[k]) for k in ['width','channels','threads','pattern','gamma'] if k in r);groups.setdefault(key,[]).append(r)
  for key,rs in groups.items():
   a=[r for r in rs if r['version']=='base']; b=[r for r in rs if r['version']=='helper'];
   m=lambda z,k:statistics.median(float(r[k]) for r in z)
   wall=m(a,'wall_ms')/m(b,'wall_ms'); cpu=m(a,'cpu_ms')/m(b,'cpu_ms'); rssfield=next(k for k in ['vmhwm_kib','peak_kib','rss'] if k in rs[0]);
   # Baseline range is descriptive, not a universal tolerance. Negative-control median outside baseline range = HOLD.
   lo,hi=min(float(r['wall_ms']) for r in a),max(float(r['wall_ms']) for r in a)
   control=float(dict(key)['gamma']) not in (0.5,2.0)
   if control:
    hashfield='hash' if 'hash' in rs[0] else 'sha256';assert len({r[hashfield] for r in rs})==1,(file,key)
   result.append(dict(file=str(file.relative_to(p)),cell=dict(key),n_base=len(a),n_candidate=len(b),wall_speedup=wall,cpu_speedup=cpu,baseline_wall_range=[lo,hi],candidate_wall_median=m(b,'wall_ms'),baseline_rss=m(a,rssfield),candidate_rss=m(b,rssfield),control=control,hold=control and not lo<=m(b,'wall_ms')<=hi))
print(json.dumps(result,indent=2));(p/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
