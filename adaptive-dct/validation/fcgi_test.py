#!/usr/bin/env python3
"""Local differential test of two separately built iipsrv binaries, no network service required.
Requires numpy, Pillow, tifffile, scikit-image. FastCGI transport over a private Unix socket.
"""
import argparse, contextlib, csv, io, json, math, os, pathlib, socket, struct, subprocess, time, hashlib, statistics
import numpy as np
from PIL import Image, ImageCms
import tifffile
from skimage import data
P=pathlib.Path(__file__).resolve().parent
XMP=b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about=""/></rdf:RDF></x:xmpmeta>'
ICC=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
def fixtures():
    d=P/'fixtures'; d.mkdir(exist_ok=True)
    for name,arr in [('photo',data.astronaut()),('gray',data.camera()),('noise',np.random.default_rng(42).integers(0,256,(1027,1025,3),dtype=np.uint8))]:
        if name!='noise': arr=np.asarray(Image.fromarray(arr).resize((2048,2048) if name=='photo' else (1025,1027),Image.Resampling.BICUBIC))
        tags=[(700,'B',len(XMP),XMP,False)]
        if name!='gray': tags.append((34675,'B',len(ICC),ICC,False))
        tifffile.imwrite(d/f'{name}.tif',arr,tile=(512,512),photometric='rgb' if arr.ndim==3 else 'minisblack',resolution=(300,300),resolutionunit='INCH',extratags=tags,metadata=None)
    exif=Image.Exif(); exif[271]='Test camera'; exif[272]='Synthetic fixture'; exif[305]='iipsrv validation'
    Image.fromarray(data.astronaut()).save(d/'meta.jpg',quality=92,exif=exif,icc_profile=ICC,xmp=XMP,dpi=(300,300))
    return d

def rec(t,data=b''):
    return struct.pack('!BBHHBB',1,t,1,len(data),0,0)+data

def nlen(n): return bytes([n]) if n<128 else struct.pack('!I',n|0x80000000)
def params(d):
    return b''.join(nlen(len(k.encode()))+nlen(len(v.encode()))+k.encode()+v.encode() for k,v in d.items())
def readn(s,n):
    b=bytearray()
    while len(b)<n:
        x=s.recv(n-len(b))
        if not x: raise EOFError('short FastCGI record')
        b.extend(x)
    return bytes(b)
def request(sock,query):
    start=time.perf_counter_ns()
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(20); s.connect(str(sock))
        p=params({'QUERY_STRING':query,'REQUEST_METHOD':'GET','SERVER_NAME':'localhost','SERVER_PORT':'80','HTTP_HOST':'localhost','SCRIPT_NAME':'/iipsrv.fcgi','REQUEST_URI':'/iipsrv.fcgi?'+query,'SERVER_PROTOCOL':'HTTP/1.1','GATEWAY_INTERFACE':'CGI/1.1'})
        s.sendall(rec(1,struct.pack('!HB5x',1,0))+rec(4,p)+rec(4)+rec(5))
        out=[]; err=[]
        while True:
            ver,typ,req,l,pad,_=struct.unpack('!BBHHBB',readn(s,8)); b=readn(s,l); readn(s,pad)
            if typ==6: out.append(b)
            elif typ==7: err.append(b)
            elif typ==3: break
    elapsed=(time.perf_counter_ns()-start)/1e6
    raw=b''.join(out); sep=b'\r\n\r\n' if b'\r\n\r\n' in raw[:2048] else b'\n\n'
    head,body=raw.split(sep,1)
    headers={k.strip().lower():v.strip() for line in head.decode('latin1').splitlines() if ':' in line for k,v in [line.split(':',1)]}
    return headers,body,elapsed,b''.join(err)

@contextlib.contextmanager
def server(binary,name,simd=True,log=0,cache=0,quality=75):
    sock=P/f'{name}.sock'; sock.unlink(missing_ok=True)
    env={**os.environ,'VERBOSITY':str(log),'LOGFILE':str(P/f'{name}.log'),'MAX_IMAGE_CACHE_SIZE':str(cache),'JPEG_QUALITY':str(quality),'OMP_NUM_THREADS':'1','MEMCACHED_SERVERS':''}
    if simd: env.pop('JSIMD_FORCENONE',None)
    else: env['JSIMD_FORCENONE']='1'
    with open(P/f'{name}.stderr','wb') as out:
        proc=subprocess.Popen(['taskset','-c',str(min(os.sched_getaffinity(0))),str(binary),'--bind',str(sock)],env=env,stdout=out,stderr=out,stdin=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if sock.exists(): break
                if proc.poll() is not None: raise RuntimeError(f'Server exited {proc.returncode}: {name}')
                time.sleep(.05)
            else: raise RuntimeError('socket not ready')
            yield sock,proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=2)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            sock.unlink(missing_ok=True)

def snapshot(proc):
    f=pathlib.Path(f'/proc/{proc.pid}/stat').read_text().rsplit(')',1)[1].split()
    stat=dict(line.split(':',1) for line in pathlib.Path(f'/proc/{proc.pid}/status').read_text().splitlines() if ':' in line)
    return (int(f[11])+int(f[12]))*1000/os.sysconf('SC_CLK_TCK'),int(stat['VmHWM'].split()[0]),int(stat['VmRSS'].split()[0])
def decode(b):
    with Image.open(io.BytesIO(b)) as im:
        im.load(); return np.array(im), {k:im.info.get(k) for k in ('dpi','icc_profile','exif','xmp','comment','jfif_density','jfif_unit')},im.format

def psnr(ref,actual):
    mse=np.mean((ref.astype(np.float64)-actual.astype(np.float64))**2)
    return 10*math.log10(255**2/mse) if mse else 99.

def q(d,im,quality,path,fmt='jpeg'):
    suffix='JTL=0,0' if path=='tile' else f'CVT={fmt}'
    if path=='edge': suffix='JTL=0,8'
    return f'FIF={d}/{im}.tif&QLT={quality}&{suffix}'

def checks(base,cand,d):
    rows=[]
    with server(base,'base-check',log=3) as (a,_),server(cand,'candidate-check',log=3) as (b,_):
        for im in ('photo','gray','noise'):
            ref=tifffile.imread(d/f'{im}.tif')
            for path in ('tile','full','edge') if im!='photo' else ('tile','full'):
                expected=ref[:512,:512] if path=='tile' else ref[1024:,1024:] if path=='edge' else ref
                for qual in (0,75,90,97,98,99,100,101):
                    query=q(d,im,qual,path)
                    h1,x,_,_=request(a,query); h2,y,_,_=request(b,query)
                    if x[:2]!=b'\xff\xd8' or y[:2]!=b'\xff\xd8': raise RuntimeError(f'{query}: {h1}, {x[:100]}, {h2}, {y[:100]}')
                    dx,mx,fx=decode(x); dy,my,fy=decode(y)
                    assert dx.shape==dy.shape==expected.shape,(query,dx.shape,expected.shape)
                    assert mx==my,(query,[k for k in mx if mx[k]!=my[k]])
                    assert h1.get('content-type')==h2.get('content-type')=='image/jpeg'
                    for k in ('cache-control','content-type','last-modified','content-disposition'): assert h1.get(k)==h2.get(k),(query,k)
                    if qual<=97: assert x==y,query
                    p1,p2=psnr(expected,dx),psnr(expected,dy)
                    rows.append(dict(image=im,path=path,quality=qual,base_bytes=len(x),candidate_bytes=len(y),base_psnr=p1,candidate_psnr=p2,identical=x==y,metadata_equal=mx==my,icc_present=bool(mx['icc_profile']),xmp_present=bool(mx['xmp']),exif_present=bool(mx['exif']),dpi=mx['dpi'],width=dx.shape[1],height=dx.shape[0]))
        for fmt,quality in [('png',6),('webp',90),('tiff',75),('avif',70)]:
            query=f'FIF={d}/photo.tif&WID=257&QLT={quality}&CVT={fmt}'
            h1,x,_,_=request(a,query); h2,y,_,_=request(b,query)
            assert x==y and h1.get('content-type')==h2.get('content-type'),(query,h1,h2)
            print('CONTROL',fmt,len(x),h1.get('content-type'),flush=True)
        for query in [f'FIF={d}/photo.tif&QLT=bogus&JTL=0,0',f'FIF={d}/photo.tif&QLT=100&JTL=0,999',f'FIF={d}/missing.tif&CVT=JPEG',f'FIF={d}/meta.jpg&QLT=100&WID=257&CVT=JPEG']:
            h1,x,_,_=request(a,query); h2,y,_,_=request(b,query)
            assert h1.get('content-type')==h2.get('content-type') and h1.get('status')==h2.get('status'),query
            if x.startswith(b'\xff\xd8') and 'meta.jpg' in query:
                dx,mx,_=decode(x); dy,my,_=decode(y); assert dx.shape==dy.shape and mx==my
                print('JPEG SOURCE METADATA', {k:bool(v) for k,v in mx.items()},flush=True)
            else: assert x==y,query
            print('CONTROL',query,h1.get('status'),len(x),len(y),flush=True)
    with open(P/'correctness.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    print('CORRECTNESS',len(rows),'high Q min PSNR delta',min(r['candidate_psnr']-r['base_psnr'] for r in rows if r['quality']>=98),flush=True)
    # cache and default quality controls: repeated requests, cross quality and IIIF, same binary paths.
    with server(base,'base-cache',log=3,cache=10,quality=100) as (a,_),server(cand,'candidate-cache',log=3,cache=10,quality=100) as (b,_):
        for query in [f'FIF={d}/photo.tif&JTL=0,0',q(d,'photo',97,'tile'),q(d,'photo',100,'tile'),f'IIIF={d}/photo.tif/full/max/0/default.jpg']:
            h1,x,_,_=request(a,query); h2,y,_,_=request(b,query)
            assert request(a,query)[1]==x and request(b,query)[1]==y,query
            assert x[:2]==y[:2]==b'\xff\xd8',query
            dx,mx,_=decode(x);dy,my,_=decode(y); assert dx.shape==dy.shape and mx==my
            if 'QLT=97' in query: assert x==y
            print('CACHE/DEFAULT/IIIF',query,len(x),len(y),flush=True)

def bench(base,cand,d,simd=True):
    rows=[]
    mode='simd' if simd else 'nosimd'
    with server(base,f'base-{mode}',simd=simd) as a,server(cand,f'candidate-{mode}',simd=simd) as b:
        # Warm each server, no compressed tile cache; same CPU and order-balanced paired measurements.
        pairs=[('photo','full',v) for v in (97,98,99,100)]+[('gray','full',v) for v in (97,100)]+[('photo','tile',v) for v in (97,98,99,100)] if simd else [('photo','full',v) for v in (97,98,100)]+[('gray','full',100)]
        for im,path,qual in pairs:
            query=q(d,im,qual,path); n=12 if path=='tile' else 4
            for sock,proc in (a,b):
                for _ in range(3): request(sock,query)
            for r,order in enumerate(((a,b),(b,a),(b,a),(a,b),(a,b),(b,a))):
                for sock,proc in order:
                    cpu0,_,_=snapshot(proc); times=[]
                    for _ in range(n):
                        h,body,t,err=request(sock,query); assert body[:2]==b'\xff\xd8'; times.append(t)
                    cpu1,hwm,rss=snapshot(proc)
                    rows.append(dict(mode=mode,image=im,path=path,quality=qual,round=r,variant='base' if sock==a[0] else 'candidate',requests=n,median_ms=statistics.median(times),wall_total_ms=sum(times),cpu_total_ms=cpu1-cpu0,hwm_kib=hwm,rss_kib=rss,bytes=len(body)))
            rr=[r for r in rows if r['image']==im and r['path']==path and r['quality']==qual]
            med=lambda v,k:statistics.median(r[k] for r in rr if r['variant']==v)
            print('BENCH',mode,im,path,qual,round(med('base','median_ms'),3),round(med('candidate','median_ms'),3),round(med('base','median_ms')/med('candidate','median_ms'),3),flush=True)
    with open(P/f'bench-{mode}.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('baseline',type=pathlib.Path);p.add_argument('candidate',type=pathlib.Path);p.add_argument('--mode',choices=['check','bench','nosimd','all'],default='all');args=p.parse_args(); d=fixtures()
    if args.mode in ('check','all'): checks(args.baseline.resolve(),args.candidate.resolve(),d)
    if args.mode in ('bench','all'): bench(args.baseline.resolve(),args.candidate.resolve(),d)
    if args.mode in ('nosimd','all'): bench(args.baseline.resolve(),args.candidate.resolve(),d,False)
