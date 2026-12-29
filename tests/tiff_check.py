import os,struct,socket,subprocess,time,io,hashlib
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
 if body.startswith((b'II*\0',b'MM\0*')):a=tifffile.imread(io.BytesIO(body))
 else:a=np.asarray(Image.open(io.BytesIO(body)))
 hdr=tuple(x for x in head.splitlines() if not x.lower().startswith((b'date:',b'last-modified:',b'etag:',b'content-length:')))
 return hdr,body,a


for version in ['base','helper']:
 sock=root/f'{version}.check.sock';sock.unlink(missing_ok=True)
 env=dict(os.environ,OMP_NUM_THREADS='4',VERBOSITY='0',MAX_CVT='2048')
 proc=subprocess.Popen([str(root/f'server-{version}'),'--bind',str(sock)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for _ in range(100):
   if sock.exists():break
   time.sleep(.05)
  _,b,a=request(sock,f'FIF={root}/image32f.tif&GAM=0.45&BPC=32f&CVT=tiff');(root/f'{version}.result.tif').write_bytes(b)
 finally:
  proc.terminate();proc.wait(timeout=3)
a=(root/'base.result.tif').read_bytes();b=(root/'helper.result.tif').read_bytes();print('byte-equal',a==b,'size',len(a),len(b));
with tifffile.TiffFile(io.BytesIO(a)) as x,tifffile.TiffFile(io.BytesIO(b)) as y:
 print('pixel bits equal',np.array_equal(x.asarray().view(np.uint32),y.asarray().view(np.uint32)))
 for t in x.pages[0].tags.values():
  v=y.pages[0].tags.get(t.code);same=repr(t.value)==repr(v.value) if v else False
  if not same:print(t.name,repr(t.value)[:100],repr(v.value)[:100] if v else None)
