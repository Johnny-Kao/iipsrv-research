import os,struct,socket,subprocess,time,io,hashlib,sys,csv,psutil
import numpy as np,tifffile
from PIL import Image
from pathlib import Path
root=Path(__file__).parent
def record(typ,payload):
 padding=(-len(payload))%8
 return struct.pack('!BBHHBB',1,typ,1,len(payload),padding,0)+payload+b'\0'*padding

def length(n):return bytes([n]) if n<128 else struct.pack('!I',n|0x80000000)
def read_exact(s,n):
 data=b''
 while len(data)<n:
  chunk=s.recv(n-len(data))
  if not chunk:raise EOFError()
  data+=chunk
 return data

def request(sock,q):
 env={'REQUEST_METHOD':'GET','QUERY_STRING':q,'SERVER_PROTOCOL':'HTTP/1.1','SERVER_NAME':'localhost','SCRIPT_NAME':'/iip','REQUEST_URI':'/iip?'+q}
 pars=b''.join(length(len(k))+length(len(v))+k.encode()+v.encode() for k,v in env.items());out=[]
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(10);s.connect(str(sock));s.sendall(record(1,struct.pack('!HB5x',1,0))+record(4,pars)+record(4,b'')+record(5,b''))
  while True:
   v,t,r,n,pad,z=struct.unpack('!BBHHBB',read_exact(s,8));b=read_exact(s,n+pad)[:n]
   if t==6:out.append(b)
   elif t==3:break
 head,body=b''.join(out).split(b'\r\n\r\n',1)
 a=None
 hdr=tuple(x for x in head.splitlines() if not x.lower().startswith((b'date:',b'last-modified:',b'etag:',b'content-length:')))
 return hdr,body,a


path=root/'large.tif'
if not path.exists():
 a=np.random.default_rng(123).integers(0,65536,size=(2048,2048,3),dtype=np.uint16)
 tifffile.imwrite(path,a,photometric='rgb',planarconfig='contig',tile=(256,256))
threads=sys.argv[1]
with open(root/f'server-perf-{threads}.csv','w',newline='') as f:
 out=csv.writer(f);out.writerow(['gamma','threads','version','run','wall_ms','cpu_ms','peak_kib','sha256'])
 for gamma in ['0.5','2','0.45']:
  q=f'FIF={path}&GAM={gamma}&CVT=jpeg'
  for i,version in enumerate(['base','helper','helper','base']):
   sock=root/f'{version}.bench.sock';sock.unlink(missing_ok=True)
   env=dict(os.environ,OMP_NUM_THREADS=threads,VERBOSITY='0',MAX_CVT='2048',OMP_PROC_BIND='TRUE',OMP_PLACES='cores',OMP_DYNAMIC='FALSE')
   proc=subprocess.Popen(['taskset','-c',','.join(map(str,sorted(os.sched_getaffinity(0)))),str(root/f'server-{version}'),'--bind',str(sock)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   try:
    for _ in range(100):
     if sock.exists():break
     if proc.poll() is not None:raise RuntimeError(f'server exited {proc.returncode}')
     time.sleep(.05)
    request(sock,q); p=psutil.Process(proc.pid);cpu0=sum(p.cpu_times()[:2]);start=time.perf_counter()
    for _ in range(6):head,body,_=request(sock,q)
    elapsed=(time.perf_counter()-start)*1000/6;ct=(sum(p.cpu_times()[:2])-cpu0)*1000/6
    rss=next(int(x.split()[1]) for x in open(f'/proc/{proc.pid}/status') if x.startswith('VmHWM:'))
    out.writerow([gamma,threads,version,i,elapsed,ct,rss,hashlib.sha256(body).hexdigest()]);f.flush()
   finally:
    proc.terminate()
    try:proc.wait(timeout=3)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
  print(threads,gamma,flush=True)
