#!/usr/bin/env python3
"""Generate deterministic JPEG fixtures; no binary image files are distributed."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
def make(name, w, h, mode, progressive=False, subsampling=2):
    x = np.arange(w, dtype=np.uint32)[None, :]
    y = np.arange(h, dtype=np.uint32)[:, None]
    n = {'L':1, 'RGB':3, 'CMYK':4}[mode]
    def channel(k):
        return ((x*(k+3) + y*(2*k+5) + (x//17)*(y//23) + 37*k) % 256).astype(np.uint8)
    a = channel(0) if n == 1 else np.stack([channel(k) for k in range(n)], axis=-1)
    kw = dict(quality=85, progressive=progressive)
    if mode == 'RGB': kw['subsampling'] = subsampling
    Image.fromarray(a, mode).save(out/name, **kw)

make('0.jpg',4097,4101,'RGB',False,0)
make('1.jpg',3073,2145,'RGB',True,2)
make('2.jpg',4099,301,'L')
make('3.jpg',3201,2305,'CMYK')
make('4.jpg',2177,2051,'RGB',False,1)
make('5.jpg',513,9,'RGB',True,2)
if '--large' in sys.argv:
    make('large.jpg',8193,8195,'RGB')
