#!/bin/sh
# Offline only. Mount the extracted ARM sysroot and --stage directory read-only.
set -eu
sysroot=$(cd "$1" && pwd)
fixture=$(cd "$2" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
cp -R "$fixture/." .
export CYTV_SYSROOT="$sysroot"
cat > node-arm <<'EOF'
#!/bin/sh
r="$CYTV_SYSROOT"
exec qemu-arm -L "$r" -E LD_LIBRARY_PATH="$r/lib:$r/usr/lib" -E NODE_PATH="$r/usr/palm/frameworks:$r/usr/lib/nodejs:$r/usr/lib/node_modules" "$r/usr/bin/node" "$@"
EOF
chmod 700 node-arm
./node-arm --version
./node-arm -e '
var release=require("./root/release.json"), version=process.versions.node;
var expected=version === "0.12.2" ? "node012-beta" : undefined;
require("assert")(expected || Number(version.split(".")[0]) >= 8);
require("assert").strictEqual(release.runtime_variant, expected);
'
test -r "$sysroot/usr/palm/services/jsservicelauncher/bootstrap-node.js"
test -r "$sysroot/usr/palm/services/jsservicelauncher/bootstrap.js"
./node-arm -e 'var S=require("webos-service");require("palmbus");require("pmloglib");process.exit(typeof S === "function" ? 0 : 1)'
echo 'PASS vendor imports'
service="$work/root-ipk/usr/palm/services/com.cleanyourtv.root.preview.service"
status=0
./node-arm root-node-diagnostics.js "$service" || status=$?
test "$status" = 23
./node-arm -e 'var r=require("./root-ipk/usr/palm/services/recovery-service.json");require("assert")(r.phase==="exited" && r.exit_status===23)'
echo 'PASS startup diagnostics'
./node-arm root-node-compat.js "$work" "$work/node-arm"
./node-arm root-node-binding.js "$work"
./node-arm root-node-transport.js "$work"
