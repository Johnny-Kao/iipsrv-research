#!/usr/bin/env python3
"""End-to-end regression for stale derived statistics (requires DEBUG+Eigen+PNG).

Usage: python regression.py BASELINE CANDIDATE [--formats tif8,tif16,jpg,jp2]
No network, repository modifications, or committed fixtures.
"""
import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

import numpy as np
from PIL import Image
import tifffile

MODES = {"eq": "CNT=EQ", "stretch": "CNT=STRETCH:95", "binary": "COL=BINARY",
         "pca": "TFM=PCA", "dstretch": "TFM=DSTRETCH", "plain": ""}


def make_image(variant, dtype):
    y, x = np.indices((128, 128))
    # Deliberately disjoint histograms, different inter-channel covariance.
    if variant == 'A':
        a = np.stack([10 + x % 41, 20 + y % 53, 25 + (x + 2*y) % 61], axis=-1)
    else:
        a = np.stack([140 + (x + y) % 59, 150 + (x + y*3) % 83,
                      160 + (2*x - y) % 79], axis=-1)
    return (a * 257).astype(np.uint16) if dtype == 16 else a.astype(np.uint8)


def fixture(path, fmt, variant):
    data = make_image(variant, 16 if fmt == 'tif16' else 8)
    if fmt.startswith('tif'):
        tifffile.imwrite(path, data, tile=(128, 128), photometric='rgb', metadata=None)
    elif fmt == 'jpg':
        Image.fromarray(data).save(path, quality=95, subsampling=0)
    elif fmt == 'jp2':
        Image.fromarray(data).save(path, irreversible=False)
    else:
        raise ValueError(fmt)


def replace_file(target, source, timestamp):
    tmp = target.with_name('replacement' + target.suffix)
    tmp.write_bytes(source.read_bytes())
    os.utime(tmp, (timestamp, timestamp))
    os.replace(tmp, target)


class Server:
    def __init__(self, executable, cwd, *, metadata=1000, tiles=10):
        self.cwd = cwd
        self.log = cwd / 'server.log'
        self.count = 0
        self.log_pos = 0
        env = dict(os.environ, LOGFILE=str(self.log), VERBOSITY='5',
                   OMP_NUM_THREADS='1', MAX_METADATA_CACHE_SIZE=str(metadata),
                   MAX_IMAGE_CACHE_SIZE=str(tiles), FILESYSTEM_PREFIX='', FILESYSTEM_SUFFIX='')
        self.err = open(cwd / 'stderr.txt', 'wb')
        self.process = subprocess.Popen([str(executable)], cwd=cwd, env=env,
                                        stdin=subprocess.PIPE, stdout=self.err, stderr=self.err)

    def request(self, name, mode='plain', route='cvt', *, image=True):
        args = ['FIF=' + name]
        if MODES[mode]:
            args.append(MODES[mode])
        if image:
            args.append('CVT=PNG' if route == 'cvt' else 'PTL=0,0')
        else:
            args.append('OBJ=Max-size')
        self.process.stdin.write(('&'.join(args) + '\n').encode())
        self.process.stdin.flush()
        self.count += 1
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError('Server exited: ' + (self.cwd/'stderr.txt').read_text(errors='replace'))
            text = self.log.read_text(errors='replace') if self.log.exists() else ''
            if re.search(rf'Server count: {self.count}\s', text):
                break
            time.sleep(0.005)
        else:
            raise TimeoutError(f'{self.cwd}: {args}')
        log = text[self.log_pos:]
        self.log_pos = len(text)
        raw = (self.cwd / 'iipsrv.debug').read_bytes()
        if image:
            if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
                raise AssertionError(f'Not PNG: {args}; {raw[:300]!r}; {log}')
            pixels = np.asarray(Image.open(io.BytesIO(raw))).copy()
        else:
            pixels = raw
        return pixels, log

    def close(self):
        self.process.stdin.close()
        try:
            ret = self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            ret = self.process.wait()
        self.err.close()
        if ret:
            raise RuntimeError(f'{self.cwd}: exit {ret}: '+(self.cwd/'stderr.txt').read_text(errors='replace'))

    def __enter__(self):
        return self

    def __exit__(self, typ, value, tb):
        self.close()


def flag(mode, log):
    key = 'Calculated eigenvectors' if mode in ('pca', 'dstretch') else 'Calculated histogram'
    return key in log


def mismatch(a, b):
    if a.shape != b.shape:
        raise AssertionError(f'shape differs {a.shape} {b.shape}')
    return int(np.count_nonzero(a != b))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('baseline', type=Path)
    p.add_argument('candidate', type=Path)
    p.add_argument('--formats', default='tif8,tif16,jpg,jp2')
    opts = p.parse_args()
    old, new = opts.baseline.resolve(), opts.candidate.resolve()
    rows = []
    with tempfile.TemporaryDirectory(prefix='iipsrv-stats-') as td:
        root = Path(td)
        for fmt in opts.formats.split(','):
            suffix = '.tif' if fmt.startswith('tif') else '.'+fmt
            sources = {}
            for v in ('A','B'):
                f = root / (fmt + v + suffix)
                fixture(f, fmt, v)
                sources[v] = f
            # One fresh process per reference mode; both implementations must agree.
            for mode in MODES:
                for route in ('cvt', 'tile'):
                    refs = {}
                    for label, exe in [('old',old),('new',new)]:
                        folder = root / (fmt+mode+route+label+'fresh'); folder.mkdir()
                        target = folder / ('image'+suffix)
                        replace_file(target, sources['B'], 1700000002)
                        with Server(exe, folder) as server:
                            refs[label], log = server.request(target.name, mode, route)
                            if mode != 'plain':
                                assert flag(mode, log), (fmt, mode, route, label, log)
                    assert mismatch(refs['old'], refs['new']) == 0, (fmt,mode,route,'fresh')
                    for label, exe in [('old',old),('new',new)]:
                        folder = root / (fmt+mode+route+label+'warm'); folder.mkdir()
                        target = folder / ('image'+suffix)
                        replace_file(target, sources['A'], 1700000001)
                        with Server(exe, folder) as server:
                            first, log = server.request(target.name, mode, route)
                            if mode != 'plain': assert flag(mode, log), (mode,log)
                            repeated, log = server.request(target.name, mode, route)
                            assert mismatch(first, repeated) == 0
                            if mode != 'plain': assert not flag(mode, log), (mode,log)
                            # Replace without touching any unrelated cache entry.
                            replace_file(target, sources['B'], 1700000002)
                            out, log = server.request(target.name, mode, route)
                            assert 'Image timestamp changed: reloading metadata' in log, log
                            if mode != 'plain':
                                assert flag(mode, log) == (label == 'new'), (mode, label, log)
                            n = mismatch(out, refs['new'])
                            if label == 'new' or mode == 'plain': assert n == 0, (fmt,mode,route,label,n)
                            repeated_b, log = server.request(target.name, mode, route)
                            assert mismatch(out, repeated_b) == 0
                            if mode != 'plain': assert not flag(mode, log), (mode,log)
                            # A second replacement with an earlier mtime must also refresh.
                            replace_file(target, sources['A'], 1700000001)
                            again, log = server.request(target.name, mode, route)
                            assert 'Image timestamp changed: reloading metadata' in log, log
                            if label == 'new' or mode == 'plain': assert mismatch(first, again) == 0
                        rows.append(dict(format=fmt, mode=mode, route=route, build=label,
                                         mismatched_values_after_replacement=n, values=out.size))
                    print(fmt, mode, route, rows[-2]['mismatched_values_after_replacement'], rows[-1]['mismatched_values_after_replacement'], flush=True)
        # Mixed stats: warm histogram and eigenvectors, replace, make a plain request,
        # then exercise other paths. Check a second image remains warm.
        for cache_label, metadata, tiles in [('default',1000,10),('no_tile',1000,0),('no_metadata',0,10)]:
            sources={}
            for v in ('A','B'):
                f=root/('mixed'+v+'.tif'); fixture(f,'tif8',v); sources[v]=f
            for label,exe in [('old',old),('new',new)]:
                folder=root/(cache_label+label+'mixed'); folder.mkdir()
                target=folder/'image.tif'; unrelated=folder/'other.tif'
                replace_file(target,sources['A'],1700000001)
                replace_file(unrelated,sources['A'],1700000001)
                with Server(exe,folder,metadata=metadata,tiles=tiles) as server:
                    for mode in ('eq','pca'):
                        _,log=server.request(target.name,mode,'cvt'); assert flag(mode,log)
                        _,log=server.request(unrelated.name,mode,'tile'); assert flag(mode,log)
                    replace_file(target,sources['B'],1700000002)
                    _,log=server.request(target.name,'plain','cvt')
                    if metadata: assert 'Image timestamp changed: reloading metadata' in log
                    assert 'Calculated histogram' not in log and 'Calculated eigenvectors' not in log
                    for mode in ('stretch','dstretch'):
                        out,log=server.request(target.name,mode,'tile')
                        expected_recalc=label=='new' or metadata==0
                        assert flag(mode,log)==expected_recalc, (cache_label,label,mode,log)
                        fresh_folder=root/(cache_label+label+mode+'mixedref'); fresh_folder.mkdir()
                        fresh_target=fresh_folder/'image.tif'; replace_file(fresh_target,sources['B'],1700000002)
                        with Server(new,fresh_folder) as fresh:
                            ref,log2=fresh.request(fresh_target.name,mode,'tile'); assert flag(mode,log2)
                        n=mismatch(out,ref)
                        if expected_recalc: assert n==0
                        _,log=server.request(unrelated.name,mode,'cvt')
                        assert flag(mode,log)==(metadata==0), (cache_label,label,mode,log)
                        rows.append(dict(format='mixed-tiff',mode=mode,route=cache_label,build=label,
                                         mismatched_values_after_replacement=n,values=out.size))
                        print(cache_label,label,mode,n,flush=True)
        # A failed open must not publish a new cached revision. Restore a newer
        # source and verify a subsequent request still invalidates both families.
        for label,exe in [('old',old),('new',new)]:
            folder=root/(label+'recovery'); folder.mkdir()
            target=folder/'image.tif'
            replace_file(target,sources['A'],1700000001)
            with Server(exe,folder) as server:
                for mode in ('eq','pca'):
                    _,log=server.request(target.name,mode,'cvt'); assert flag(mode,log)
                target.unlink()
                raw,log=server.request(target.name,image=False)
                assert raw.startswith(b'Status: 404'), raw
                replace_file(target,sources['B'],1700000002)
                for mode in ('eq','pca'):
                    out,log=server.request(target.name,mode,'tile')
                    assert flag(mode,log)==(label=='new'), (label,mode,log)
                    fresh_folder=root/(label+mode+'recoveryref'); fresh_folder.mkdir()
                    fresh_target=fresh_folder/'image.tif'
                    replace_file(fresh_target,sources['B'],1700000002)
                    with Server(new,fresh_folder) as fresh:
                        ref,log2=fresh.request(fresh_target.name,mode,'tile'); assert flag(mode,log2)
                    n=mismatch(out,ref)
                    if label=='new': assert n==0
                    rows.append(dict(format='missing-file-recovery',mode=mode,route='tile',build=label,
                                     mismatched_values_after_replacement=n,values=out.size))
                    print('recovery',label,mode,n,flush=True)
    assert any(row['build']=='old' and row['mismatched_values_after_replacement']>0 for row in rows)
    assert all(row['mismatched_values_after_replacement']==0 for row in rows if row['build']=='new')
    print(json.dumps(rows,indent=2))
    print('PASS: '+str(len(rows))+' build/scenario results; every candidate output matches fresh-reference output')


if __name__=='__main__':
    main()
