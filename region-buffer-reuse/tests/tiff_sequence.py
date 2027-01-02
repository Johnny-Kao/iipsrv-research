from fcgi import Server
from compare import queries
from pathlib import Path
import io, numpy as np, tifffile, hashlib, json, time, os
rows=[]
for threads,cache in [(1,16),(4,16)]:
 servers=[Server('base',threads,cache,exe=os.environ['IIP_BASE_EXE']),Server('control',threads,cache,exe=os.environ['IIP_BASE_EXE']),Server('candidate',threads,cache,exe=os.environ['IIP_CAND_EXE'])]
 try:
  for p,q,kind in queries:
   responses=[s.request(q) for s in servers]
   if not responses[0][0].get('content-type','').startswith('image/tiff'):continue
   h=[x[0] for x in responses];bs=[x[1] for x in responses]; rec={'threads':threads,'query':q,'headers_equal':h[0]==h[1]==h[2],'size':[len(x) for x in bs],'sha256':[hashlib.sha256(x).hexdigest() for x in bs],'diffs':[]}
   for j in [1,2]:
    a,b=bs[0],bs[j]
    positions=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    with tifffile.TiffFile(io.BytesIO(a)) as ta,tifffile.TiffFile(io.BytesIO(b)) as tb:
     pa,pb=ta.pages[0],tb.pages[0];eq=np.array_equal(pa.asarray(),pb.asarray()); tags_a={t.name:repr(t.value) for t in pa.tags.values()};tags_b={t.name:repr(t.value) for t in pb.tags.values()};tags=sorted(k for k in tags_a.keys()|tags_b.keys() if tags_a.get(k)!=tags_b.get(k))
     used=set()
     for off,cnt in zip(pa.dataoffsets,pa.databytecounts):
      for pos in positions:
       if off<=pos<off+cnt:used.add(pos)
     rec['diffs'].append({'other':['','base_control','candidate'][j],'pixel_equal':bool(eq),'tags':tags,'positions':positions[:100],'count':len(positions),'in_image_data':len(used),'length_equal':len(a)==len(b)})
   print(json.dumps(rec),flush=True);rows.append(rec)
 finally:
  for s in servers:s.close()
Path('tiff-sequence.json').write_text(json.dumps(rows,indent=2))
