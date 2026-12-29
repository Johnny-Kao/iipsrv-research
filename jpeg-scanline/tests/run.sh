#!/usr/bin/env bash
# Usage: bash tests/run.sh /path/to/unmodified/iipsrv [--benchmark]
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
repo=$(cd "${1:?provide clean iipsrv checkout}" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cxx=${CXX:-g++}
flags=(-std=c++11 -DHAVE_GLOB_H -I"$repo/src")
read -r -a jpegflags <<< "$(pkg-config --cflags --libs libjpeg)"
compile() {
  local decoder=$1 test=$2 output=$3; shift 3
  "$cxx" "${flags[@]}" "$@" "$here/tests/$test.cpp" "$decoder" "$repo/src/IIPImage.cc" "${jpegflags[@]}" -o "$output"
}
# Reject unrelated source revisions rather than comparing unlike baselines.
mkdir -p "$work/check/src"
cp "$repo/src/JPEGImage.cc" "$work/check/src/"
(cd "$work/check" && patch -p1 --fuzz=0 < "$here/jpeg-scanline.patch")
cmp "$work/check/src/JPEGImage.cc" "$here/src/JPEGImage.cc"
if [[ ${2:-} == --benchmark ]]; then
  python3 "$here/tests/generate.py" "$work/images" --large
  test -s "$work/images/large.jpg"
else
  python3 "$here/tests/generate.py" "$work/images"
fi
images=("$work/images/"[0-5].jpg)
compile "$repo/src/JPEGImage.cc" check "$work/old" -O2
compile "$here/src/JPEGImage.cc" check "$work/new" -O2
"$work/old" "${images[@]}" > "$work/old.txt"
"$work/new" "${images[@]}" > "$work/new.txt"
if grep -q EXCEPTION "$work/old.txt" "$work/new.txt"; then cat "$work/old.txt" "$work/new.txt"; exit 1; fi
cmp "$work/old.txt" "$work/new.txt"
count=$(grep -cE '^[0-9]+,[0-9]+,[0-9]+,[0-9]+,[0-9]+$' "$work/new.txt")
test "$count" -eq 92
printf 'Differential: %s/%s PASS\n' "$count" "$count"
compile "$here/src/JPEGImage.cc" target "$work/san" -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie
ASAN_OPTIONS=detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1 "$work/san" "${images[@]}" > "$work/san.txt"
if grep -qi exception "$work/san.txt"; then cat "$work/san.txt"; exit 1; fi
test "$(wc -l < "$work/san.txt")" -eq 10
printf 'Targeted sanitizer: %s cases PASS\n' "$(wc -l < "$work/san.txt")"
compile "$here/src/JPEGImage.cc" fail "$work/fail" -O2
"$work/fail" "$work/images/0.jpg"
if [[ ${2:-} == --benchmark ]]; then
  compile "$repo/src/JPEGImage.cc" target "$work/target-old" -O2
  compile "$here/src/JPEGImage.cc" target "$work/target-new" -O2
  # Separate processes, order-balanced ABBA, with independent native path negative control.
  for mode in manual native; do
    if [[ "$mode" == native ]]; then export IIP_NATIVE_CONTROL=1; else unset IIP_NATIVE_CONTROL; fi
    iteration=0
    for label in old new new old; do
      iteration=$((iteration+1))
      /usr/bin/time -o "$work/time-$mode-$iteration.txt" -f "$mode $label $iteration peak_rss_kib=%M user_s=%U system_s=%S elapsed_s=%e" "$work/target-$label" "$work/images/large.jpg" > "$work/bench-$mode-$iteration.txt"
      cat "$work/time-$mode-$iteration.txt"
      test -s "$work/bench-$mode-$iteration.txt"
      if grep -qi exception "$work/bench-$mode-$iteration.txt"; then cat "$work/bench-$mode-$iteration.txt"; exit 1; fi
      cmp "$work/bench-$mode-1.txt" "$work/bench-$mode-$iteration.txt"
    done
  done
  unset IIP_NATIVE_CONTROL
  echo 'Benchmark output equivalence PASS; RSS/CPU/wall results above are measured, not a predeclared speed claim.'
fi
