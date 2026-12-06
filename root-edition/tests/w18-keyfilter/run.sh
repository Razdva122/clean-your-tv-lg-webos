#!/bin/sh
# Use a network-disabled Linux container and mount extracted firmware read-only.
set -eu
fixture=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
stock=${1:-/stock}
bsp_libraries=${2:-/bsp/bsp/usr/lib}
object=${3:-}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
printf '%s  %s\n' \
    5b1ff581d4d3ed82630b8eed784739fbc23bbc68eaf71e219fcdd4b49e0e0d07 "$stock/usr/bin/surface-manager-starfish" \
    baa033905c6be10cfa97710bf3888e51f25710b76277f1c3f47539308a10bf1f "$stock/usr/lib/libWebOSCoreCompositor.so.0.0.1" \
    | sha256sum -c
if [ -n "$object" ]; then
    cp "$object" probe.o
else
    clang -target arm-linux-gnueabi -march=armv7-a -marm -mfloat-abi=softfp \
        -fno-stack-protector -ffreestanding -fno-pic -c "$fixture/qt-probe.c" -o probe.o
fi
arm-linux-gnueabihf-ld -m armelf_linux_eabi --dynamic-linker /lib/ld-linux.so.3 \
    -o probe probe.o "$stock/lib/libdl.so.2" "$stock/lib/libc.so.6" \
    -rpath-link="$stock/lib" -rpath-link="$stock/usr/lib"
cp "$fixture/probe.qml" .
{ printf 'var cytvC1Ribbon = true;\n'; cat "$fixture/../../runtime/c1-home-filter.js"; } > ribbon.js
cat > wake.js <<'JS'
function wake(key, pressed, autoRepeat) {
  if (key === Qt.Key_Super_L && pressed) screenSaver.wakeUp(key);
  return KeyPolicy.NextPolicy;
}
JS
markers='attached unleased-stock modal-stock ribbon-policy guarded-pair unrelated-stock ribbon-fallback revoked-stock removed-stock'
for marker in $markers failed; do
    printf '%s\n' 'import QtQuick 2.4' 'Item {}' > "$marker.qml"
done
mkdir -m 700 qt
export LC_ALL=C LANG=C XDG_RUNTIME_DIR="$work/qt"
timeout 15 qemu-arm -L "$stock" -E LD_LIBRARY_PATH="$stock/lib:$stock/usr/lib:$bsp_libraries" \
    -E QT_PLUGIN_PATH="$stock/usr/lib/qt5/plugins" -E QML2_IMPORT_PATH="$stock/usr/lib/qt5/qml" \
    -strace "$work/probe" "$work/probe.qml" > guest.log 2>&1 || { tail -40 guest.log; exit 1; }
for marker in $markers; do
    grep -F "open(\"$work/$marker.qml\"," guest.log | grep -Eq ' = [0-9]+$' ||
        { printf 'Missing marker %s\n' "$marker" >&2; exit 1; }
    printf '%s\n' "$marker"
done
if grep -Fq "open(\"$work/failed.qml\"," guest.log; then exit 1; fi
