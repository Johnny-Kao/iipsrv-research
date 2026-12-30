#!/usr/bin/env python3
"""Exercise exact selector isolated from the rest of iipsrv, including conservative preprocessor fallbacks."""
from pathlib import Path
import os, subprocess, tempfile, argparse
parser=argparse.ArgumentParser()
parser.add_argument('--expect-accelerated',action='store_true',help='Require the validated default AVX2 path')
args=parser.parse_args()
p=Path(__file__).resolve().parent
src=(p.parent/'src/JPEGCompressor.cc').read_text()
helper=src[src.index('static J_DCT_METHOD selectDctMethod'):src.index('// Define round()')].strip()
header='#include <cstdio>\n#include <cstdlib>\n#include <jpeglib.h>\n'
main='''
int main() {
  for(int q: {0,75,97,98,99,100,101}) std::printf("%d:%d ",q,selectDctMethod(q));
  std::puts("");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    for name,macros in [('normal',''),('no_simd_header','#undef WITH_SIMD\n'),('no_turbo_header','#undef LIBJPEG_TURBO_VERSION_NUMBER\n'),('simd_disabled_header','#undef WITH_SIMD\n#define WITH_SIMD 0\n')]:
        (t/'gate.cc').write_text(header+'#include <initializer_list>\n'+macros+helper+main)
        subprocess.run(['g++','-O2',str(t/'gate.cc'),'-o',str(t/'gate')],check=True)
        for mode,extra in [('default',{}),('disabled',{'JSIMD_FORCENONE':'1'})]:
            env={k:v for k,v in os.environ.items() if not k.startswith('JSIMD_FORCE')};env.update(extra)
            out=subprocess.check_output([str(t/'gate')],env=env,text=True).strip()
            actual=[int(x.split(':')[1]) for x in out.split()]
            expected=[[1]*7]
            if name=='normal' and mode=='default':
                expected=[[1,1,1,0,0,0,0]] if args.expect_accelerated else [[1]*7,[1,1,1,0,0,0,0]]
            assert actual in expected,(name,mode,actual,expected)
            print(name,mode,'PASS',out)
