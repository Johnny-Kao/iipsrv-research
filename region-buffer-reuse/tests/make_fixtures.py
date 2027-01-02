from pathlib import Path
import numpy as np,tifffile
from PIL import Image
root=Path.cwd()/'fixtures';root.mkdir(exist_ok=True)
rng=np.random.default_rng(315)
for name,dtype,ch,tile,compression,planar in [('rgb8','uint8',3,(64,96),None,False),('gray8','uint8',1,(64,96),'deflate',False),('rgba8','uint8',4,(64,96),'deflate',False),('rgb16','uint16',3,(64,96),'deflate',False),('gray32','uint32',1,(64,96),None,False),('float32','float32',3,(64,96),None,False),('float16','float16',1,(64,96),None,False),('planar8','uint8',3,(64,96),None,True)]:
 with tifffile.TiffWriter(root/(name+'.tif')) as t:
  for k,(w,h,ts) in enumerate([(519,517,tile),(260,259,(48,64)),(130,129,(32,32)),(65,65,(32,32)),(33,33,(16,16)),(17,17,(16,16))]):
   shape=(h,w,ch) if ch>1 else (h,w)
   a=rng.random(shape,dtype=np.float32)
   a=a.astype(dtype) if 'float' in dtype else (a*np.iinfo(dtype).max).astype(dtype)
   if planar:a=a.transpose(2,0,1)
   t.write(a,photometric='rgb' if ch>=3 else 'minisblack',planarconfig='separate' if planar else None,extrasamples=['unassalpha'] if ch==4 else None,tile=ts,compression=compression,subfiletype=1 if k else 0,metadata=None)
for w,h in [(1,1),(17,15),(256,256),(257,256),(256,257)]:
 a=rng.integers(0,256,(h,w,3),dtype=np.uint8);tifffile.imwrite(root/f'size-{w}-{h}.tif',a,tile=(64,96),photometric='rgb',metadata=None)
a=rng.integers(0,256,(517,519,3),dtype=np.uint8);Image.fromarray(a).save(root/'direct.jpg',quality=91);Image.fromarray(a).save(root/'direct.jp2')
# Explicit SubIFD pyramid with varying tile size.
with tifffile.TiffWriter(root/'subifd.tif') as t:
 for k,(w,h,ts) in enumerate([(519,517,(64,96)),(260,259,(48,64)),(130,129,(32,32)),(65,65,(32,32)),(33,33,(16,16)),(17,17,(16,16))]):
  a=rng.integers(0,256,(h,w,3),dtype=np.uint8)
  t.write(a,photometric='rgb',tile=ts,compression='deflate',subifds=5 if not k else None,subfiletype=1 if k else 0,metadata=None)
print('fixtures',len(list(root.iterdir())))
