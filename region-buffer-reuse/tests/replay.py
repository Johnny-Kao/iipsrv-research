#!/usr/bin/env python3
"""Local, external research harness; not intended for the upstream PR tree."""
import argparse, os, shlex, subprocess, sys
from pathlib import Path
S = Path(__file__).resolve().parent
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('mode', choices=['prepare','modules','sanitizers','functional','performance','all'])
p.add_argument('--work', required=True, type=Path, help='short absolute local directory; Unix sockets have a path limit')
p.add_argument('--baseline', type=Path, help='configured/built baseline source tree')
p.add_argument('--candidate', type=Path, help='configured/built candidate source tree')
p.add_argument('--quick', action='store_true', help='only ownership and geometry module tests, no timed probes')
a=p.parse_args(); W=a.work.resolve(); W.mkdir(parents=True,exist_ok=True)
(W/'fixtures').mkdir(exist_ok=True)
E=dict(os.environ, IIP_TEST_WORK=str(W), OMP_NUM_THREADS='1')
mods=['IIPImage','EXIF','TPTImage','TileManager','JPEGCompressor','TIFFCompressor','PNGCompressor','WebPCompressor']
libs=['-fopenmp','-pthread','-lwebpmux','-lwebp','-lpng','-ljpeg','-ltiff','-lm','-lopenjp2']
def run(args, cwd=W, env=E, **kw):
    print('+',shlex.join(map(str,args)),flush=True)
    return subprocess.run(list(map(str,args)),cwd=cwd,env=env,check=True,**kw)
def prepare():
    run([sys.executable,S/'make_fixtures.py'])
    for name in ['make_region','make_packed','make_large']:
        exe=W/name;run(['g++','-O2',S/(name+'.cpp'),'-ltiff','-o',exe]);run([exe])
def flags(tree):
    src=tree/'src'; lines=subprocess.check_output(['make','-n','-W','TileManager.cc','TileManager.o'],cwd=src,text=True).splitlines()
    line=next(l for l in lines if '-c -o TileManager.o' in l)
    f=shlex.split(line); return f[0],f[1:f.index('-MT')]
def build_probes(tree, out, sanitize=False):
    out.mkdir(exist_ok=True);src=tree/'src'; cc,f=flags(tree)
    if sanitize:
        f=[x for x in f if x not in ['-O2','-O3','-g']]+['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie']
        for m in mods: run([cc,*f,'-c',src/(m+'.cc'),'-o',out/(m+'.o')],cwd=src)
        objs=[out/(m+'.o') for m in mods]
    else: objs=[src/(m+'.o') for m in mods]
    names=['ownership','geometry'] if a.quick or sanitize else ['ownership','geometry','region','pipeline']
    for name in names:
        run([cc,*f,'-I'+str(src),S/(name+'.cpp'),*objs,*(['-no-pie'] if sanitize else []),*libs,'-o',out/name],cwd=src)
    return names

def modules(sanitize=False):
    if not (W/'fixtures/region-8-3-1.tif').exists():raise SystemExit('Run prepare first')
    for key,tree in [('base',B),('candidate',C)]:
        out=W/(('san-' if sanitize else '')+key);names=build_probes(tree,out,sanitize)
        for name in ['ownership','geometry']:
            # No argv for geometry: assert regular cases, report the known original large-coordinate defect.
            env=dict(E,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
            with (out/(name+'.log')).open('w') as f:run([out/name],env=env,stdout=f,stderr=subprocess.STDOUT)
            print((out/(name+'.log')).read_text())
    if sanitize or a.quick:return
    cpu=min(os.sched_getaffinity(0))
    for i in range(3):
        for v in (['base','candidate','control'] if i%2==0 else ['control','candidate','base']):
            src=W/('base' if v=='control' else v)
            for t in ['region','pipeline']:
                with (W/f'{v}-{t}-{i}.csv').open('w') as f,(W/f'{v}-{t}-{i}.err').open('w') as err:
                    run(['taskset','-c',cpu,src/t,i],stdout=f,stderr=err)

def functional():
    run([sys.executable,S/'compare.py']);run([sys.executable,S/'tiff_sequence.py'])
def perf():run([sys.executable,S/'focused_fcgi.py'])
if a.mode in ['prepare','all']:prepare()
if a.mode!='prepare':
    if not a.baseline or not a.candidate: p.error('--baseline and --candidate required')
    B=a.baseline.resolve();C=a.candidate.resolve()
    E.update(IIP_BASE_EXE=str(B/'src/iipsrv.fcgi'),IIP_CAND_EXE=str(C/'src/iipsrv.fcgi'))
    if a.mode in ['modules','all']:modules()
    if a.mode in ['sanitizers','all']:modules(True)
    if a.mode in ['functional','all']:functional()
    if a.mode in ['performance','all']:perf()
