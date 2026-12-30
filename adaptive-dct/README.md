# IIPImage PR06: adaptive high-quality DCT (simplified, Research GO)

Replaces the unconditional Q>=98 ISLOW candidate. The sole upstream file changed is `src/JPEGCompressor.cc`. Apply either the patch (`patch -p1 < adaptive-dct.patch`) or the replacement file, not both. The two encoding paths share a cached selector. On x86-64 GCC/Clang, libjpeg-turbo headers >=2.0 with WITH_SIMD, AVX2 CPU support, and no explicit JSIMD_FORCE* overrides affecting x86-64 dispatch, Q>=98 uses ISLOW. All other cases retain the original JDCT_FASTEST. Environment is assumed fixed for the process; detection occurs once, on first high-quality request. Override presence, including a value of 0, conservatively disables the optimization. No private libjpeg symbols are used.

## Local evidence

Supplied iipsrv snapshot archive comment 86bb9ae362b8c646ab4479d917c749eaa044216f; Linux x86-64 Xeon Platinum 8573C, GCC 14.2, libjpeg-turbo 2.1.5. `make check` passed (one official startup check). In 320 paired FastCGI cases across default, FORCENONE, FORCESSE2, FORCEAVX2 and conflicting overrides, fallback outputs were byte-for-byte identical to baseline, and enabled high-quality outputs exactly matched the earlier unconditional ISLOW candidate. All low-quality output checks passed. Additional 64-pair regression suite, cache/IIIF/metadata/non-JPEG/error controls passed. Four tiny 1x3 noise boundary cases still exhibit PSNR declines of up to 0.23 dB when ISLOW is enabled. High-quality output changes are intentional, not bitwise equivalent.

864 default-mode and 192 SIMD-disabled timing requests, with order-balanced batches, warmups, same CPU affinity, tile cache disabled. Default high-quality speedup 1.645--2.346x; CPU per request approximately 50--67% lower by batch medians. Disabled high-quality full-image wall medians: 82.587 -> 82.490 ms (photo Q98), 107.125 -> 105.290 ms (photo Q100), 18.993 -> 17.827 ms (gray Q100). CPU medians respectively +1.6%, 0%, 0%; treat differences as small measurement variation, not proof of a speedup. Default Q97 tile median +7.57% but same CPU median and output; exact-zero overhead not established. Peak RSS 17976 vs 17964 KiB default, 18000 vs 18020 KiB disabled. Assembly confirms cached check, with CPU capability and getenv evaluated only at first high-Q selection. Gate unit probes with macros undefined/disabled pass (simulated headers, not actual alternative library builds). Timing CSVs and run.log are from the earlier adaptive implementation. The simplified selector changes nesting and getenv spelling, not the selection rules. The simplified build passed make check, all 320 paired cases (matrix CSV identical to the earlier revision), and the 64-case regression suite plus controls. Timing was not repeated for this cleanup; see simple-regression.log.

## Reproduce

Build baseline from the supplied untouched archive. Build an unconditional comparison version replacing both DCT assignments with `(Q >= 98) ? JDCT_ISLOW : JDCT_FASTEST`. Build adaptive with this patch. Retain each binary separately. Use `sh autogen.sh`, `./configure`, `make`, `make check`. On Linux, with numpy, Pillow, tifffile, scikit-image and taskset installed, from a short filesystem path:

```
python validation/run_adaptive.py /path/to/baseline.fcgi /path/to/adaptive.fcgi /path/to/unconditional.fcgi
python validation/gate_test.py --expect-accelerated
```

Omit --expect-accelerated on systems where the accelerated default path is not known to be available. The full matrix assumes the validated AVX2 host. Add --matrix-only to skip benchmarks. Fixtures are generated, not bundled. Scripts write logs and CSVs next to themselves. `fcgi_test.py` also supports running baseline/adaptive regression and benchmarks separately. CSV `candidate` refers to adaptive. The test matrix confirms fallback behavior, not actual internal SIMD dispatch.

## Limits

Compile-time header capability plus AVX2 is a conservative proxy, not a runtime libjpeg feature API. Header/library mismatch, other architectures, older CPUs and compilers, true no-SIMD library builds, unusual dispatch settings, upstream HEAD/CI and production load are unverified. Explicit overrides are intentionally excluded even if they could accelerate. No universal no-regression guarantee; local Research GO only, not Production sign-off. Official rationale: https://github.com/libjpeg-turbo/libjpeg-turbo/blob/main/doc/libjpeg.txt ; x86-64 dispatch: https://github.com/libjpeg-turbo/libjpeg-turbo/blob/2.1.5/simd/x86_64/jsimd.c .
