from fcgi import Server,ROOT
from pathlib import Path
import json,random,hashlib,io,time,os,sys
from PIL import Image
import tifffile
import concurrent.futures
r=random.Random(26)
fixtures=[]
for p in sorted((ROOT/'fixtures').iterdir()):
 if p.name == "wide-real.tif" or p.name.startswith(("region-", "fixture-")):continue
 if p.suffix=='.tif':
  with tifffile.TiffFile(p) as tf:w,h=tf.pages[0].imagewidth,tf.pages[0].imagelength
 else:
  with Image.open(p) as im:w,h=im.size
 fixtures.append((str(p),w,h))
for n in [1,7,8,50001]:fixtures.append((str(ROOT/'fixtures'/f'fixture-{n}.tif'),4099,3077))
queries=[]
for p,w,h in fixtures:
 # full, corner, single pixel, interior, tile-crossing, edge, random, clipped.
 rs=[(0,0,w,h),(max(0,w-1),max(0,h-1),1,1),(0,0,min(97,w),min(65,h)),(max(0,w-111),max(0,h-87),min(111,w),min(87,h))]
 for _ in range(7):
  x=r.randrange(w);y=r.randrange(h);rs.append((x,y,r.randrange(1,w-x+1),r.randrange(1,h-y+1)))
 for n,(x,y,rw,rh) in enumerate(rs):
  size='max' if n%3==0 and max(rw,rh)<=1024 else f'{max(1,min(333,rw//2))},'
  fmt=['jpg','png','webp'][n%3];qual=['default','gray'][n%2]
  queries.append((p,f'IIIF={p}/{x},{y},{rw},{rh}/{size}/0/{qual}.{fmt}','region'))
 for i in range(3):
  queries.append((p,f'FIF={p}&RGN=0.15,0.13,0.72,0.76&WID={65+i*100}&CVT={"jpeg" if i==0 else "png" if i==1 else "webp"}','cvt'))
 for reg in [f'{w},{h},1,1','0,0,0,0',f'{max(0,w-2)},{max(0,h-2)},9999,9999','-1,-1,2,2']:
  queries.append((p,f'IIIF={p}/{reg}/100,/0/default.jpg','edge_input'))
 queries.append((p,f'FIF={p}&JTL=0,0','tile_control'))
 queries.append((p,f'IIIF={p}/info.json','metadata_control'))
# Requests that exercise color transforms, rotations, explicit quality, resizing.
for p,w,h in fixtures:
 if 'rgb8' in p or 'fixture-' in p:
  for rot in ['90','180','270','!0']:
   queries.append((p,f'IIIF={p}/7,11,100,100/79,/{rot}/default.png','transform'))
  queries.extend([(p,f'FIF={p}&RGN=0.1,0.1,0.5,0.6&WID=250&GAM=1.5&QLT=91&CVT=jpeg','transform'),(p,f'FIF={p}&RGN=0.1,0.1,0.5,0.6&WID=250&CVT=tiff','transform')])

def run(config):
 threads,cache=config
 a,b=Server('base',threads,cache,exe=os.environ['IIP_BASE_EXE']),Server('candidate',threads,cache,exe=os.environ['IIP_CAND_EXE'])
 records=[]
 try:
  for p,q,kind in queries:
   x,y=a.request(q),b.request(q)
   # CGI headers may contain volatile server timing; compare protocol and representation metadata.
   def norm(v):
    h,d,e=v;return {k:v for k,v in h.items() if k not in ('date','expires','server-timing')},hashlib.sha256(d).hexdigest(),e.decode('latin1')
   def image(v):return v[0].get('content-type','').startswith('image/') and bool(v[1])
   records.append(dict(threads=threads,cache=cache,p=p,q=q,kind=kind,equal=norm(x)==norm(y),a_status=x[0].get('status','200'),b_status=y[0].get('status','200'),a_type=x[0].get('content-type'),b_type=y[0].get('content-type'),a_bytes=len(x[1]),b_bytes=len(y[1]),image=image(x),a=norm(x) if norm(x)!=norm(y) else None,b=norm(y) if norm(x)!=norm(y) else None))
  return records
 finally:a.close();b.close()
if __name__=='__main__':
 out=[]
 # Different worker configurations; actual FCGI requests to persistent socket.
 for c in [(1,0),(1,16),(4,16)]:
  z=run(c);out+=z;Path('fastcgi-results.json').write_text(json.dumps(out,indent=2));print(c,len(z),sum(x['equal'] for x in z),sum(x['image'] for x in z),flush=True)
  for x in z:
   if not x['equal']:print('DIFF',x['q'],x['a_status'],x['b_status'],x['a_type'],x['b_type'],x['a_bytes'],x['b_bytes'],flush=True)
