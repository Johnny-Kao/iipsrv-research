import sys, pathlib, json, numpy as np, tifffile
sys.path.insert(0,str(pathlib.Path('adaptive-dct/validation').resolve()))
from fcgi_test import fixtures,server,request,q,decode,psnr
d=fixtures()
ref=tifffile.imread(d/'noise.tif')[1024:,1024:]
with server(pathlib.Path(sys.argv[1]).resolve(),'diag-base') as (a,_), server(pathlib.Path(sys.argv[2]).resolve(),'diag-candidate') as (b,_):
 for quality in (97,98,99,100):
  results=[]
  for sock in (a,b):
   headers, data, _, _=request(sock,q(d,'noise',quality,'edge'))
   pixels,_,_=decode(data)
   assert pixels.shape == ref.shape == (3,1,3)
   delta=pixels.astype(int)-ref.astype(int)
   results.append({'pixels':pixels.tolist(),'error':delta.tolist(),'mse':float(np.mean(delta.astype(float)**2)),'psnr':psnr(ref,pixels),'bytes':len(data)})
  print(json.dumps({'quality':quality,'original':ref.tolist(),'baseline':results[0],'candidate':results[1]}),flush=True)
