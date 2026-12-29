import csv, os, subprocess, statistics, json
from pathlib import Path

# Select only permitted CPUs. This is affinity, not dedicated hardware.
allowed=sorted(os.sched_getaffinity(0))
cores=allowed[:4]
threads=sorted(set([1,len(cores)]))
print("cpu affinity",allowed,"selected",cores,"threads",threads,flush=True)
cpus=",".join(str(c) for c in cores)
fields=['size','bands','threads','rep','version','wall_ms','cpu_ms','rss_kib','hash','ref_diff','max_error','rmse','samples','actual_threads','minor_fault','major_fault']
cases=[(384,3),(384,24),(256,32),(384,32),(384,64),(384,260)]
rows=[]
with open('matrix.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
    for size,c in cases:
        for t in threads:
            env=dict(os.environ,OMP_NUM_THREADS=str(t),OMP_DYNAMIC='FALSE',OMP_PROC_BIND='TRUE')
            cmd=lambda v: ['taskset','-c',cpus,'./'+v,str(c),str(size),str(size)]
            for v in ('baseline','candidate'):
                subprocess.check_output(cmd(v),env=env,text=True,timeout=90)
            for rep,v in enumerate(('baseline','candidate','candidate','baseline')*3):
                raw=subprocess.check_output(cmd(v),env=env,text=True,timeout=90).strip().split(',')
                row=dict(zip(fields,[size,c,t,rep,v]+raw))
                assert int(row['actual_threads'])==t
                rows.append(row);w.writerow(row);f.flush()
            print("completed",size,c,t,flush=True)
summary=[]
for size,c in cases:
    for t in threads:
        g=[r for r in rows if (r['size'],r['bands'],r['threads'])==(size,c,t)]
        a=[r for r in g if r['version']=='baseline']; b=[r for r in g if r['version']=='candidate']
        assert len(a)==len(b)==6
        enabled=c>=32 and size*size>65536
        assert len(set(r['hash'] for r in a))==1 and len(set(r['hash'] for r in b))==1
        if not enabled: assert a[0]['hash']==b[0]['hash'], (size,c,t,'unchanged path differs')
        else: assert all(float(r['max_error'])<=1.1920928955078125e-7 for r in b), (size,c,t,'oracle')
        med=lambda r,k:statistics.median(float(x[k]) for x in r)
        aw,bw=med(a,'wall_ms'),med(b,'wall_ms')
        ar,br=med(a,'rss_kib'),med(b,'rss_kib')
        item=dict(size=size,bands=c,threads=t,enabled=enabled,baseline_ms=aw,candidate_ms=bw,
                  speedup=aw/bw,baseline_cpu_ms=med(a,'cpu_ms'),candidate_cpu_ms=med(b,'cpu_ms'),
                  baseline_rss_kib=ar,candidate_rss_kib=br,baseline_wall_min_ms=min(float(x['wall_ms']) for x in a),
                  baseline_wall_max_ms=max(float(x['wall_ms']) for x in a),candidate_wall_min_ms=min(float(x['wall_ms']) for x in b),
                  candidate_wall_max_ms=max(float(x['wall_ms']) for x in b),
                  diagnostic_control_drift=(not enabled and aw/bw<0.85))
        summary.append(item)
        print(json.dumps(item),flush=True)
Path('summary.json').write_text(json.dumps(summary,indent=2))
print("Decision batch complete; timing is environment-scoped; review negative controls before sign-off.")
