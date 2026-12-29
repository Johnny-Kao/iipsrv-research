from pathlib import Path
import sys,difflib
root=Path(sys.argv[1]); src=(root/'pixel.cc').read_text()
start=src.index('static void map_samples('); end=src.index('static inline double clamp01',start)
helper=src[start:end]; assert 'Op op )' in helper and 'if( in.width*in.height > PARALLEL_THRESHOLD )' in helper
helper=helper.replace('Op op )','Op op, bool force_parallel = false )').replace('if( in.width*in.height > PARALLEL_THRESHOLD )','if( force_parallel || in.width*in.height > PARALLEL_THRESHOLD )')
new=src[:start]+helper+src[end:]
for name,policy in [('sample','np > 3 * PARALLEL_THRESHOLD'),('always','true')]:
    a=new.index('void Transform::gamma('); b=new.index('// Apply log transform',a)
    g=new[a:b]; assert g.count('} );')==2
    g=g.replace('} );','}, '+policy+' );')
    result=new[:a]+g+new[b:]
    (root/(name+'.cc')).write_text(result)
    raw=(root/'base.cc').read_text()
    (root/(name+'.patch')).write_text(''.join(difflib.unified_diff(raw.splitlines(True),result.splitlines(True),fromfile='a/src/Transforms.cc',tofile='b/src/Transforms.cc')))
