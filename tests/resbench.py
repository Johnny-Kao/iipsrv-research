import os,sys,subprocess,csv,statistics
from pathlib import Path
root=Path(__file__).parent
w=int(sys.argv[1]);threads=int(sys.argv[2]); env=dict(os.environ,OMP_NUM_THREADS=str(threads),OMP_DYNAMIC='FALSE',OMP_PROC_BIND='TRUE',OMP_PLACES='cores')
reps=max(3,min(100,24000000//(w*w*3)))
with open(root/f'resource-{w}-{threads}.csv','w',newline='') as f:
 out=csv.writer(f);out.writerow(['width','threads','gamma','version','run','wall_ms','cpu_ms','vmhwm_kib','hash'])
 for g in [0.5,2.,.45,2.2]:
  versions=['base','helper','helper','base','base','helper','helper','base']
  if g in [.45,2.2]:versions+=['base','base','base','base']
  for i,v in enumerate(versions):
   vals=subprocess.check_output(['taskset','-c',','.join(map(str,sorted(os.sched_getaffinity(0)))),str(root/f'res-{v}'),str(w),str(w),'3',str(g),str(reps)],env=env,text=True).strip().split(',')
   out.writerow([w,threads,g,v,i,*vals]);f.flush()
  print(w,threads,g,flush=True)
