import os,subprocess,statistics,csv
from pathlib import Path
r=Path(__file__).parent
# Targeted adversarial cases, not a full sign-off matrix.
cases=[(256,160,4,p,g,4) for p in [0,1,2,3,4] for g in [0.5,2.0]]+[(64,3,4,p,g,1000) for p in [0,1] for g in [0.5,2.0]]+[(1024,3,4,0,g,10) for g in [0.45,2.2]]
with open(r/'edge_results.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['width','channels','threads','pattern','gamma','version','run','wall_ms','cpu_ms','rss','hash'])
 for n,c,t,p,g,reps in cases:
  env=dict(os.environ,OMP_NUM_THREADS=str(t),OMP_DYNAMIC='FALSE',OMP_PROC_BIND='TRUE',OMP_PLACES='cores')
  rows={v:[] for v in ['base','helper']}
  for i,v in enumerate(['base','helper','helper','base']):
   x=subprocess.check_output(['taskset','-c',','.join(map(str,sorted(os.sched_getaffinity(0)))),str(r/v),str(n),str(n),str(c),str(g),str(reps),str(p)],env=env,text=True).strip().split(',');w.writerow([n,c,t,p,g,v,i,*x]);f.flush();rows[v].append(tuple(map(float,x[:2])))
  rat=[statistics.median(z[k] for z in rows['base'])/statistics.median(z[k] for z in rows['helper']) for k in [0,1]]
  print(n,c,t,p,g,'wall %.3fx CPU %.3fx'%tuple(rat),flush=True)
