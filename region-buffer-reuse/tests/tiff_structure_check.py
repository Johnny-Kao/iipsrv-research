"""Compare synthetic TIFF results using a strict structural alignment oracle."""
from fcgi import Server,ROOT
from compare import queries
from pathlib import Path
import io, json, os, hashlib, numpy as np, tifffile
from collections import Counter

def inspect(body):
    with tifffile.TiffFile(io.BytesIO(body)) as tf:
        assert len(tf.pages)==1 and not tf.is_bigtiff
        p=tf.pages[0]
        ends=[int(o+c) for o,c in zip(p.dataoffsets,p.databytecounts)]
        last=max(ends)
        # Only permit the single documented word alignment byte between the
        # final encoded strip and the first IFD, not other byte differences.
        pad=last if last%2==1 and p.offset==last+1 else None
        tags={int(t.code):repr(t.value) for t in p.tags.values()}
        pix=p.asarray()
        return pad,tags,(pix.dtype.str,pix.shape,hashlib.sha256(pix.tobytes()).hexdigest())
def compare(a,b):
    ha,ba,ea=a; hb,bb,eb=b
    pa,ta,xa=inspect(ba); pb,tb,xb=inspect(bb)
    header=lambda h:{k:v for k,v in h.items() if k not in ('date','expires','server-timing')}
    sem=header(ha)==header(hb) and ea==eb and ta==tb and xa==xb
    ds=[i for i,(x,y) in enumerate(zip(ba,bb)) if x!=y]
    exact=ba==bb and sem
    alignment=sem and len(ba)==len(bb) and pa is not None and pa==pb and ds==[pa]
    return {"exact":exact,"alignment_only":alignment,"semantic_equal":sem,"difference_count":len(ds),"length_equal":len(ba)==len(bb)}
def run(variant,threads,rep):
    exe=os.environ["IIP_CAND_EXE" if variant=="candidate" else "IIP_BASE_EXE"]
    s=Server(f"{variant}-{rep}",threads,16,exe=exe)
    result={}
    try:
        for i,(p,q,kind) in enumerate(queries):
            v=s.request(q)
            if 'CVT=tiff' in q:
                assert v[0].get("status","200").startswith("200") and v[0].get("content-type","").startswith("image/tiff"), (q,v[0])
                result[i]=v
    finally:
        s.close()
    assert len(result)==5, len(result)
    print(variant,threads,rep,'completed',len(result),'TIFF requests after',len(queries),'total requests',flush=True)
    return result
runs={}
for rep in range(2):
    for threads in (1,4):
        for variant in (("base","candidate") if rep==0 else ("candidate","base")):
            runs[variant,threads,rep]=run(variant,threads,rep)
pairs=[]
def add(name,ka,kb):
    for i,v in runs[ka].items():
        z=compare(v,runs[kb][i])
        pairs.append({"comparison":name,"a":ka,"b":kb,"fixture":Path(queries[i][0]).name,**z})
for rep in range(2):
    for th in (1,4):add("A/B same configuration",("base",th,rep),("candidate",th,rep))
    add("A/A cross thread",("base",1,rep),("base",4,rep))
    add("B/B cross thread",("candidate",1,rep),("candidate",4,rep))
for th in (1,4):
    add("A/A repeat",("base",th,0),("base",th,1))
    add("B/B repeat",("candidate",th,0),("candidate",th,1))
counts={}
for z in pairs:
    n=counts.setdefault(z["comparison"],Counter())
    n["exact" if z["exact"] else "alignment_only" if z["alignment_only"] else "unexplained"]+=1
report={"counts":{k:dict(v) for k,v in counts.items()},"pairs":pairs}
(ROOT/"tiff-structure.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report["counts"],indent=2),flush=True)
assert all(z["exact"] or z["alignment_only"] for z in pairs), "Unexplained TIFF differences remain"
assert any(z["comparison"].startswith("A/A") and z["alignment_only"] for z in pairs), "Baseline variation not reproduced"
print("Structural diagnostic PASS: differences confined to TIFF word-alignment padding; baseline variation independently reproduced.")
