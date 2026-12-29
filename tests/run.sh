#!/usr/bin/env bash
set -euo pipefail
mode=$1
source_dir=$(realpath "$2")
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
read -ra cflags <<< "$(pkg-config --cflags libtiff-4)"
read -ra libs <<< "$(pkg-config --libs libtiff-4)"
flags=(-DVERSION='"1.4"' -std=c++11 -O2 -g -DHAVE_GLOB_H=1 -DHAVE_CHRONO=1 -DHAVE_SYS_TIME_H=1 -DHAVE_TIFF_GPS=1 -I"$source_dir/src")
if [[ "$mode" == sanitizer ]]; then
  flags+=(-O1 -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie)
fi
for unit in TPTImage IIPImage EXIF; do
  g++ "${flags[@]}" "${cflags[@]}" -c "$source_dir/src/$unit.cc" -o "$unit.o"
done
g++ "${flags[@]}" "${cflags[@]}" "$root/tests/subifd_replay.cc" ./*.o -Wl,--wrap=TIFFSetDirectory -Wl,--wrap=TIFFSetSubDirectory "${libs[@]}" -o replay
./replay
