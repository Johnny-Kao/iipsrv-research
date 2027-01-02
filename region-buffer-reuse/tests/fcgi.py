import socket,struct,subprocess,os,time,pathlib,hashlib,json
ROOT=pathlib.Path(os.environ['IIP_TEST_WORK']).resolve()
class Server:
 def __init__(self,variant,threads=1,cache=16,exe=None):
  self.sock=str(ROOT/f'{variant}-{threads}-{cache}.sock');pathlib.Path(self.sock).unlink(missing_ok=True)
  env=dict(os.environ,VERBOSITY='1',LOGFILE=str(ROOT/f'{variant}-{threads}-{cache}.log'),OMP_NUM_THREADS=str(threads),MAX_IMAGE_CACHE_SIZE=str(cache),MAX_CVT='5000',FILESYSTEM_PREFIX='',CODEC_PASSTHROUGH='1')
  self.err=open(ROOT/f'{variant}-{threads}-{cache}.stderr','wb');self.p=subprocess.Popen([str(exe or ROOT/f'server-{variant}'),'--bind',self.sock],env=env,stdout=subprocess.DEVNULL,stderr=self.err)
  for _ in range(200):
   if pathlib.Path(self.sock).exists():break
   if self.p.poll() is not None:raise RuntimeError(f'server {variant} exited {self.p.returncode}')
   time.sleep(.02)
  else:raise RuntimeError('socket missing')
 def close(self):
  self.p.terminate()
  try:self.p.wait(timeout=3)
  except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
  self.err.close();pathlib.Path(self.sock).unlink(missing_ok=True)
 def request(self,q):
  def record(t,b):return struct.pack('!BBHHBB',1,t,1,len(b),0,0)+b
  def enc(n):return bytes([n]) if n<128 else struct.pack('!I',n|0x80000000)
  def param(k,v):
   k=k.encode();v=v.encode();return enc(len(k))+enc(len(v))+k+v
  def exact(s,n):
   b=b''
   while len(b)<n:
    r=s.recv(n-len(b))
    if not r:raise EOFError('truncated response')
    b+=r
   return b
  with socket.socket(socket.AF_UNIX) as s:
   s.settimeout(15);s.connect(self.sock)
   p=b''.join(param(k,v) for k,v in {'REQUEST_METHOD':'GET','QUERY_STRING':q,'SERVER_PROTOCOL':'HTTP/1.1','REQUEST_URI':'/fcgi-bin/iipsrv.fcgi?'+q,'HTTP_HOST':'localhost'}.items())
   s.sendall(record(1,struct.pack('!HB5x',1,0))+record(4,p)+record(4,b'')+record(5,b''));out=b'';err=b''
   while True:
    ver,t,rid,n,pad,_=struct.unpack('!BBHHBB',exact(s,8));b=exact(s,n);exact(s,pad)
    if t==6:out+=b
    elif t==7:err+=b
    elif t==3:break
  if b'\r\n\r\n' in out:header,body=out.split(b'\r\n\r\n',1)
  elif b'\n\n' in out:header,body=out.split(b'\n\n',1)
  else:header,body=out,b''
  headers={}
  for line in header.decode('latin1').splitlines():
   if ':' in line:
    k,v=line.split(':',1);headers[k.lower()]=v.strip()
  return headers,body,err
