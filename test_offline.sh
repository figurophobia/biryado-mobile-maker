#!/bin/bash
set -euo pipefail
# Linux smoke test. Pass the private executable and its reference APK.
: "${1:?Pass the maker executable}" "${2:?Pass the reference APK}"
demo="${3:-$HOME/.local/share/Steam/steamapps/common/Biryado Demo/Biryado_Data}"
layout=Biryado_Data
if [[ "$demo" == */Biryado.app/Contents/Resources/Data ]]; then
  layout=Biryado.app/Contents/Resources/Data
fi
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
bwrap --unshare-all --die-with-parent --clearenv --setenv HOME /home/player --setenv PATH /empty \
  --ro-bind /usr/lib /usr/lib --symlink usr/lib /lib --symlink usr/lib /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp --dir /home/player \
  --ro-bind "$1" /app/BiryadoMaker \
  --ro-bind "$demo" "/home/player/.local/share/Steam/steamapps/common/Biryado Demo/$layout" \
  --bind "$out" /output --chdir /output /app/BiryadoMaker -o /output/Biryado.apk
cmp "$out/Biryado.apk" "$2"
sha256sum "$out/Biryado.apk"

# Simulate a double click. Accept only the success dialog, never a folder picker.
mkdir -p "$out/Steam/steamapps"
printf '"path" "/games"\n' > "$out/Steam/steamapps/libraryfolders.vdf"
printf '"installdir" "Demo Test"\n' > "$out/manifest"
cat > "$out/zenity" <<'DIALOG'
#!/bin/bash
echo "$*" >> /home/player/Downloads/dialogs
[[ "$*" == *--info* ]]
DIALOG
chmod +x "$out/zenity"
mkdir "$out/Downloads"
bwrap --unshare-all --die-with-parent --clearenv --setenv HOME /home/player --setenv PATH /bin \
  --ro-bind /usr/lib /usr/lib --symlink usr/lib /lib --symlink usr/lib /lib64 \
  --ro-bind /bin/bash /bin/bash --ro-bind "$out/zenity" /bin/zenity \
  --proc /proc --dev /dev --tmpfs /tmp --dir /home/player \
  --ro-bind "$1" /app/BiryadoMaker \
  --ro-bind "$out/Steam" /home/player/.local/share/Steam \
  --ro-bind "$out/manifest" /games/steamapps/appmanifest_5018420.acf \
  --ro-bind "$demo" "/games/steamapps/common/Demo Test/$layout" \
  --bind "$out/Downloads" /home/player/Downloads --chdir /app /app/BiryadoMaker
cmp "$out/Downloads/Biryado.apk" "$2"
grep -q -- '--info' "$out/Downloads/dialogs"
if grep -q -- '--file-selection' "$out/Downloads/dialogs"; then exit 1; fi
