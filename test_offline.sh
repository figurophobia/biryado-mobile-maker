#!/bin/bash
set -euo pipefail
# Linux smoke test. Pass the private executable and its reference APK.
: "${1:?Pass the maker executable}" "${2:?Pass the reference APK}"
demo="${3:-$HOME/.local/share/Steam/steamapps/common/Biryado Demo/Biryado_Data}"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
bwrap --unshare-all --die-with-parent --clearenv --setenv HOME /home/player --setenv PATH /empty \
  --ro-bind /usr/lib /usr/lib --symlink usr/lib /lib --symlink usr/lib /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --dir /home/player \
  --ro-bind "$1" /app/BiryadoMaker \
  --ro-bind "$demo" "/home/player/.local/share/Steam/steamapps/common/Biryado Demo/Biryado_Data" \
  --bind "$out" /output --chdir /output /app/BiryadoMaker -o /output/Biryado.apk
cmp "$out/Biryado.apk" "$2"
sha256sum "$out/Biryado.apk"
