import os,struct,socket,subprocess,time,io,hashlib
import numpy as np,tifffile
from PIL import Image
from pathlib import Path
root=Path(__file__).parent
rng=np.random.default_rng(123)
for tag,dt in [('8',np.uint8),('16',np.uint16),('32f',np.float32)]:
 a=(rng.random((512,512,3))* (1 if tag=='32f' else np.iinfo(dt).max)).astype(dt)
 a[0,0,:]=0;a[0,1,:]=1 if tag=='32f' else np.iinfo(dt).max
 tifffile.imwrite(root/f'image{tag}.tif',a,photometric='rgb',planarconfig='contig',tile=(256,256))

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
 if body.startswith((b'II*\0',b'MM\0*')):a=tifffile.imread(io.BytesIO(body))
 else:a=np.asarray(Image.open(io.BytesIO(body)))
 hdr=tuple(x for x in head.splitlines() if not x.lower().startswith((b'date:',b'last-modified:',b'etag:',b'content-length:')))
 return hdr,body,a

cases=[]
for tag in ['8','16','32f']:
 for g in ['0.5','2','0.45','2.2','1','log']:
  for fmt in ['BPC=32f&CVT=tiff','BPC=16&CVT=tiff','CVT=png','CVT=jpeg','PTL=0,0']:
   cases.append((tag,g,fmt))
 for g in ['0.5','2']:
  for fmt in ['RGN=0.1,0.2,0.4,0.4&WID=200&CVT=png','INV&ROT=90&CVT=png','CNT=1.4&CVT=png','CTW=[1,0,0;0,1,0;0,0,1]&CVT=png']:
   cases.append((tag,g,fmt))
results={}
for version in ['base','helper']:
 sock=root/f'{version}.sock';sock.unlink(missing_ok=True)
 env=dict(os.environ,OMP_NUM_THREADS='4',VERBOSITY='3',LOGFILE=str(root/f'fcgi-{version}.log'),MAX_CVT='2048')
 proc=subprocess.Popen([str(root/f'server-{version}'),'--bind',str(sock)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for _ in range(100):
   if sock.exists():break
   if proc.poll() is not None:raise RuntimeError(f'server exited {proc.returncode}')
   time.sleep(.05)
  for tag,g,fmt in cases:
   q=f'FIF={root}/image{tag}.tif&GAM={g}&{fmt}'
   try:results[version,tag,g,fmt]=request(sock,q)
   except Exception as e:print('FAILED',version,tag,g,fmt,str(e),flush=True)
 finally:
  proc.terminate()
  try:proc.wait(timeout=3)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
for tag,g,fmt in cases:
 if ('base',tag,g,fmt) not in results or ('helper',tag,g,fmt) not in results:continue
 h0,b0,a=results['base',tag,g,fmt];h1,b1,b=results['helper',tag,g,fmt]
 if a.shape!=b.shape or a.dtype!=b.dtype:raise ValueError('shape/type mismatch')
 delta=np.abs(a.astype(np.float64)-b.astype(np.float64));different=int(np.count_nonzero(delta));print('COMPARE',tag,g,fmt,h0==h1,b0==b1,different,float(delta.max()),flush=True)
 if g not in ('0.5','2') and (not np.array_equal(a,b) or h0!=h1):raise ValueError('unaffected path differs')
 if g in ('0.5','2') and fmt=='BPC=32f&CVT=tiff':
  normalized=results['base',tag,'1',fmt][2].astype(np.longdouble)
  ref=(np.sqrt(np.maximum(normalized,0)) if g=='0.5' else np.square(np.maximum(normalized,0))).astype(np.float32)
  print('REFERENCE',tag,g,'base',np.count_nonzero(a!=ref),'helper',np.count_nonzero(b!=ref),flush=True)

assert len(cases)==114 and len(results)==228, (len(cases),len(results))
for tag,g,fmt in cases:
 if g in ('0.5','2') and fmt=='BPC=32f&CVT=tiff':
  normalized=results['base',tag,'1',fmt][2].astype(np.longdouble)
  ref=(np.sqrt(np.maximum(normalized,0)) if g=='0.5' else np.square(np.maximum(normalized,0))).astype(np.float32)
  assert np.array_equal(results['helper',tag,g,fmt][2],ref), (tag,g,fmt)
print('PASS: 114 paired requests, six special float reference cases, unaffected paths identical')
