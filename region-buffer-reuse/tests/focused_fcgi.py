import sys,os,time,random,json,hashlib,statistics
from pathlib import Path
from fcgi import Server
R=Path(os.environ['IIP_TEST_WORK']);BASE=Path(os.environ['IIP_BASE_EXE']);CAND=Path(os.environ['IIP_CAND_EXE'])
small=str(R/'fixtures/region-8-3-1.tif'); big=str(R/'fixtures/fixture-7.tif')
sets=[('single-cvt',[f'FIF={small}&RGN=0,0,{256/519:.17g},{256/517:.17g}&WID=256&HEI=256&CVT=jpeg'],100),('small-jpg',[f'IIIF={small}/{12+i},{13+i},64,64/max/0/default.jpg' for i in range(4)],160),('multi-jpg',[f'IIIF={small}/{39+i},{33+i},300,300/max/0/default.jpg' for i in range(4)],48),('multi-webp',[f'IIIF={small}/{39+i},{33+i},300,300/max/0/default.webp' for i in range(4)],24),('large-jpg',[f'IIIF={big}/{65+i},{101+i},1300,900/max/0/default.jpg' for i in range(2)],12),('tile-control',[f'FIF={small}&JTL=0,{i}' for i in range(6)],120)]
cpus=sorted(os.sched_getaffinity(0));cpu=cpus[0]
if len(cpus)>1:os.sched_setaffinity(0,{cpus[1]})
def cput(pid):
 z=Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split();return (int(z[11])+int(z[12]))/os.sysconf('SC_CLK_TCK')
def rss(pid):return int(next(l.split()[1] for l in Path(f'/proc/{pid}/status').read_text().splitlines() if l.startswith('VmHWM:')))
rows=[]
for rep in range(3):
 for cache in (0,16):
  for k,qs,n in sets:
   order=['base','candidate','control'] if (rep+cache)%2==0 else ['control','candidate','base']
   for v in order:
    s=Server('focus-'+v,1,cache,exe=CAND if v=='candidate' else BASE)
    try:
     os.sched_setaffinity(s.p.pid,{cpu})
     for q in qs:
      h,b,e=s.request(q);assert h.get('content-type','').startswith('image/'),(q,h)
     samples=[];digest=hashlib.sha256();cp=cput(s.p.pid);start=time.perf_counter()
     for i in range(n):
      t=time.perf_counter();h,b,e=s.request(qs[i%len(qs)]);samples.append(time.perf_counter()-t);assert h.get('content-type','').startswith('image/');digest.update(b)
     elapsed=time.perf_counter()-start;used=cput(s.p.pid)-cp
     row=dict(rep=rep,cache=cache,case=k,variant=v,requests=n,cpu_ms=used*1000/n,wall_ms=elapsed*1000/n,p50_ms=statistics.median(samples)*1000,rss_kib=rss(s.p.pid),digest=digest.hexdigest());rows.append(row)
     (R/'focused-fcgi.json').write_text(json.dumps(rows,indent=2))
    finally:s.close()
   print(rep,cache,k,flush=True)
