import csv, os, sys, subprocess, statistics, json
from pathlib import Path
out=Path(sys.argv[1]); cores=','.join(map(str,sorted(os.sched_getaffinity(0))))
versions=['base','pixel','sample','always','base2']
# Actual regression workload, RGB/small controls, grayscale/high-band boundaries.
cases=[(256,256,160,4,p,g) for p in range(5) for g in (.5,2.)]
cases += [(w,h,c,t,p,g) for w,h,c,t,p in [(64,64,3,4,0),(256,256,3,4,0),(256,256,3,4,1),(128,128,32,4,3),(257,256,1,4,0),(1024,1024,3,4,0),(1024,1024,3,1,0)] for g in (.5,2.)]
cases += [(1024,1024,3,4,0,g) for g in (.45,2.2)]
metrics=['wall_ms','cpu_ms','rss_kib','hash']
results=[]
with (out/'matrix.csv').open('w',newline='') as f:
    fields=['width','height','channels','threads','pattern','gamma','version','round','reps']+metrics
    writer=csv.DictWriter(f,fields);writer.writeheader()
    for w,h,c,t,p,g in cases:
        n=w*h*c; reps=max(4,min(500,24000000//n))
        env=dict(os.environ,OMP_NUM_THREADS=str(t),OMP_DYNAMIC='FALSE',OMP_PROC_BIND='TRUE',OMP_PLACES='cores')
        group=[]
        for rr in range(5):
            order=versions[rr:]+versions[:rr]
            for v in order:
                binary='base' if v=='base2' else v
                val=subprocess.check_output(['taskset','-c',cores,str(out/binary),str(w),str(h),str(c),str(g),str(reps),str(p)],env=env,text=True).strip().split(',')
                row=dict(zip(fields,[w,h,c,t,p,g,v,rr,reps]+val));writer.writerow(row);f.flush();group.append(row)
        vals={v:[r for r in group if r['version']==v] for v in versions}
        for v in ['sample','always']:
            assert {r['hash'] for r in vals[v]}=={r['hash'] for r in vals['pixel']}, (w,h,c,t,p,g,v)
        if g not in (.5,2.):
            assert len({r['hash'] for r in group})==1
        def med(v,k): return statistics.median(float(r[k]) for r in vals[v])
        base=med('base','wall_ms'); baseline2=med('base2','wall_ms')
        # Record both independent baseline series, using their combined sample range for a descriptive noise check.
        baseline=[float(r['wall_ms']) for v in ['base','base2'] for r in vals[v]]
        cell=dict(width=w,height=h,channels=c,threads=t,pattern=p,gamma=g,reps=reps,baseline_range=[min(baseline),max(baseline)],AA_ratio=base/baseline2,variants={})
        for v in versions:
            x=med(v,'wall_ms')
            cell['variants'][v]=dict(wall_ms=x,wall_speedup=base/x,cpu_ms=med(v,'cpu_ms'),cpu_speedup=med('base','cpu_ms')/med(v,'cpu_ms'),rss_kib=med(v,'rss_kib'),outside_baseline_range=not min(baseline)<=x<=max(baseline))
        results.append(cell)
        print(w,h,c,t,p,g,' '.join(f"{v}={cell['variants'][v]['wall_speedup']:.3f}x" for v in versions),flush=True)
(out/'summary.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results))
