import os, pathlib, csv, statistics, contextlib, argparse
from fcgi_test import server, request, q, snapshot, decode, checks, bench, P, fixtures
parser=argparse.ArgumentParser()
for name in ('baseline','adaptive','accurate'): parser.add_argument(name,type=pathlib.Path)
parser.add_argument('--matrix-only',action='store_true')
args=parser.parse_args()
base,adaptive,accurate=(args.baseline.resolve(),args.adaptive.resolve(),args.accurate.resolve())
d=fixtures()
keys=('JSIMD_FORCENONE','JSIMD_FORCESSE2','JSIMD_FORCEAVX2')
@contextlib.contextmanager
def environment(overrides):
    old={k:os.environ.get(k) for k in keys}
    for k in keys: os.environ.pop(k,None)
    os.environ.update(overrides)
    try: yield
    finally:
        for k in keys:
            os.environ.pop(k,None)
            if old[k] is not None: os.environ[k]=old[k]
rows=[]
for mode,env,simd,expect_accurate in [('default',{},True,True),('disabled',{},False,False),('force_sse2',{'JSIMD_FORCESSE2':'1'},True,False),('force_avx2',{'JSIMD_FORCEAVX2':'1'},True,False),('conflicting',{'JSIMD_FORCEAVX2':'1','JSIMD_FORCESSE2':'1'},True,False)]:
    with environment(env), server(base,'base',simd=simd) as (a,_), server(adaptive,'adapt',simd=simd) as (b,_), server(accurate,'accurate',simd=simd) as (c,_):
        for im in ('photo','gray','noise'):
            for path in ('tile','full','edge') if im!='photo' else ('tile','full'):
                for qual in (0,75,90,97,98,99,100,101):
                    query=q(d,im,qual,path)
                    h1,x,_,_=request(a,query); h2,y,_,_=request(b,query)
                    expected=x
                    if expect_accurate and qual>=98: expected=request(c,query)[1]
                    assert x[:2]==y[:2]==b'\xff\xd8',(mode,query)
                    assert y==expected,(mode,query,len(y),len(expected))
                    assert h1.get('content-type')==h2.get('content-type')=='image/jpeg'
                    rows.append(dict(mode=mode,image=im,path=path,quality=qual,base_bytes=len(x),adaptive_bytes=len(y),equal_base=x==y,equal_expected=y==expected))
    print(mode, 'PASS', sum(r['mode']==mode for r in rows), 'paired requests', flush=True)
with open(P/'adaptive-matrix.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
with environment({}):
    checks(base,adaptive,d)
    if not args.matrix_only:
        bench(base,adaptive,d,True)
        bench(base,adaptive,d,False)
