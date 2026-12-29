import os,struct,socket,subprocess,time,io,hashlib
import numpy as np,tifffile
from pathlib import Path
root=Path.cwd(); files={}
for c in (3,32):
  p=root/f'smoke-{c}.tif'
  a=np.random.default_rng(12).integers(0,65536,size=(272,272,c),dtype=np.uint16)
  kw=dict(photometric='rgb') if c==3 else dict(photometric='minisblack',extrasamples=['unspecified']*(c-1))
  tifffile.imwrite(p,a,planarconfig='contig',tile=(256,256),**kw)
  files[c]=p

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

def request(sname,q):
  env={'REQUEST_METHOD':'GET','QUERY_STRING':q,'SERVER_PROTOCOL':'HTTP/1.1','SERVER_NAME':'localhost','SCRIPT_NAME':'/iip','REQUEST_URI':'/iip?'+q}
  pars=b''.join(length(len(k))+length(len(v))+k.encode()+v.encode() for k,v in env.items())
  out=[]; err=[]
  with socket.socket(socket.AF_UNIX) as s:
    s.settimeout(25);s.connect(str(sname));s.sendall(record(1,struct.pack('!HB5x',1,0))+record(4,pars)+record(4,b'')+record(5,b''))
    while True:
      v,t,r,n,pad,z=struct.unpack('!BBHHBB',read_exact(s,8));b=read_exact(s,n+pad)[:n]
      if t==6:out.append(b)
      elif t==7:err.append(b)
      elif t==3:break
  body=b''.join(out);parts=body.split(b'\r\n\r\n',1)
  if len(parts)!=2:raise ValueError(body[:300])
  head,body=parts
  if not body.startswith((b'II*\0',b'MM\0*')):raise ValueError((head,body[:200]))
  a=tifffile.imread(io.BytesIO(body));return head,a

results={}
for v in ('baseline','candidate'):
  sock=root/f'{v}.sock';sock.unlink(missing_ok=True)
  env=dict(os.environ,OMP_NUM_THREADS='1',VERBOSITY='5',LOGFILE=str(root/f'fcgi-{v}.log'),MAX_CVT='1024')
  proc=subprocess.Popen([str(root/f'server-{v}'),'--bind',str(sock)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
    for _ in range(100):
      if sock.exists():break
      if proc.poll() is not None:raise RuntimeError(f'server exited {proc.returncode}')
      time.sleep(.05)
    for c,p in files.items():
      for mode in ('normal','pca','small-pca','dstretch'):
        tfm='' if mode=='normal' else '&TFM='+('dstretch' if mode=='dstretch' else 'pca')
        crop='&RGN=0,0,0.5,0.5' if mode=='small-pca' else ''
        q=f'FIF={p}'+tfm+crop+'&BPC=32f&CVT=tiff'
        head,a=request(sock,q);results[v,c,mode]=a
        print(v,c,mode,a.shape,a.dtype,flush=True)
  finally:
    proc.terminate()
    try:proc.wait(timeout=3)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
for c in files:
  for mode in ('normal','pca','small-pca','dstretch'):
    a,b=results['baseline',c,mode],results['candidate',c,mode]
    if a.shape!=b.shape or a.dtype!=b.dtype:raise ValueError('shape/type mismatch')
    delta=np.abs(a.astype(np.float64)-b.astype(np.float64));print('compare',c,mode,'different',int(np.count_nonzero(delta)),'max',float(delta.max()),flush=True)
    if (c==3 or mode!='pca') and np.any(delta):raise ValueError('unaffected path differs')
