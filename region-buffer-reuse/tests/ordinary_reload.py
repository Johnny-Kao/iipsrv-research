"""Check ordinary maintenance between completed requests in an isolated synthetic worker."""
from fcgi import Server, ROOT
from pathlib import Path
import os, signal, time
def stable(r):
    h,b,e=r
    assert h.get("status","200").startswith("200") and h.get("content-type","").startswith("image/")
    return {k:v for k,v in h.items() if k not in ("date","expires","server-timing")},b,e
p=ROOT/"fixtures/region-8-3-1.tif"
q=f"IIIF={p}/0,0,256,256/max/0/default.png"
for v,exe in [("base",os.environ["IIP_BASE_EXE"]),("candidate",os.environ["IIP_CAND_EXE"])]:
    for threads in (1,4):
        s=Server("reload-"+v,threads,16,exe=exe)
        try:
            expected=stable(s.request(q))
            assert stable(s.request(q))==expected
            log=ROOT/f"reload-{v}-{threads}-16.log"
            before=log.read_text().count("Emptying internal caches")
            # Requests have fully completed. Exercise routine cache administration only.
            s.p.send_signal(signal.SIGHUP)
            time.sleep(0.1)
            assert stable(s.request(q))==expected
            assert stable(s.request(q))==expected
            assert log.read_text().count("Emptying internal caches")>=before+1
            assert s.p.poll() is None
            print(v,threads,"ordinary reload and subsequent requests PASS",flush=True)
        finally:
            s.close()
