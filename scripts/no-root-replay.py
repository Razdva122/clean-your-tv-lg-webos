#!/usr/bin/env python3
"""Replay fixed Magic Remote sequences with the clean No-root package identities."""
import argparse
from contextlib import closing
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASES = ('home', 'hold', 'off', 'back', 'navigation', 'interrupted', 'triple')
SOURCES = ['native/prototype/test_relay_ir.c', 'native/prototype/filter.c']


def prepare(tree):
    from homebrew.pair_identity import bind, native_tree
    native_tree(tree, target_pair=True)
    (tree / 'tests').mkdir()
    (tree / 'build/tests').mkdir(parents=True)
    for path in [*ROOT.glob('native/app/*.js'), ROOT / SOURCES[0],
                 ROOT / 'tests/controller-watchdog.cjs', ROOT / 'tests/storage-fixture.cjs']:
        (tree / path.relative_to(ROOT)).write_bytes(bind(path.read_bytes(), target=True))
    controller = (tree / 'native/app/native.js').read_bytes()
    if b'click.cytv.home' not in controller or b'click.cytv.helper' not in controller:
        raise ValueError('Missing pair identities')


def simulate(tree):
    binary = tree / 'build/tests/test-relay-ir'
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Werror', *SOURCES, '-o', binary],
                   cwd=tree, check=True, timeout=60)
    env = dict(PATH=os.environ['PATH'], CYTV_REPLAY_MAGIC='1')
    result = subprocess.run(['node', '--test', '--test-reporter=tap', '--test-name-pattern=^Magic replay',
                             'tests/controller-watchdog.cjs'], cwd=tree, env=env,
                            stdout=subprocess.PIPE, text=True, timeout=60)
    for name in CASES:
        if not any(line.startswith('ok ') and line.endswith(' - Magic replay through relay and controller: ' + name)
                   for line in result.stdout.splitlines()):
            raise ValueError('Missing or failed replay: ' + name)
    result.check_returncode()
    print('PASS synthetic click.cytv Helper relay → controller:', ', '.join(CASES), flush=True)


def arm_fixture(tree):
    output = tree / 'build/tests/arm-replay'
    subprocess.run([sys.executable, '-m', 'ziglang', 'cc', '-target', 'arm-linux-musleabi',
                    '-Os', '-UNDEBUG', '-static', '-s', *SOURCES, '-o', output], cwd=tree, check=True, timeout=180)
    expected = ''.join(subprocess.check_output([tree / 'build/tests/test-relay-ir', 'replay', name],
                       cwd=tree, env={'CYTV_RELAY_RELEASE_V1': '1'}, text=True, timeout=5) for name in CASES)
    return output.read_bytes(), expected


def compare_arm(remote, binary, expected):
    # Fixed ephemeral test executable, no shell arguments from a device or case file.
    digest = hashlib.sha256(binary).hexdigest()
    command = f'''set -eu
test "$(id -un)" = prisoner
umask 077
dir=$(mktemp -d /tmp/cytv-qa-replay.XXXXXXXX)
trap 'rm -f "$dir/replay" && rmdir "$dir"' EXIT
cat > "$dir/replay"
test "$(sha256sum "$dir/replay" | cut -d " " -f 1)" = {digest}
chmod 700 "$dir/replay"
export CYTV_RELAY_RELEASE_V1=1
for scenario in {' '.join(CASES)}; do "$dir/replay" replay "$scenario"; done
rm -f "$dir/replay"
rmdir "$dir"
trap - EXIT
'''
    if remote.run(command, data=binary, timeout=30) != expected:
        raise ValueError('ARM replay mismatch')


def on_device(binary, expected):
    if sys.platform != 'darwin':
        raise ValueError('Requires maintainer Mac')
    from cytv.state import Store
    from cytv.transport import SSH
    qa = runpy.run_path(str(ROOT / 'scripts/tv-qa.py'))
    host, mac, _ = qa['saved_profile'](qa['PROFILE'].expanduser())
    if qa['neighbor_mac'](host) != mac:
        host = qa['discover_matching_host'](mac)

    def refuse(*_):
        raise ValueError('Existing Developer Mode connection required')

    store = Store()
    with store.lock({'host': host}):
        profiles = [p for p in store.profiles(require_operation_profiles=True) if p['host'] == host]
        matches = [p for p in profiles if p['edition'] == 'no-root' and not p.get('connection')]
        if len(matches) != 1 or any(store.pending(p) for p in profiles):
            refuse()
        profile, _ = store.connection_profile(matches[0], create=False)
        if profile != matches[0]:
            refuse()
        with closing(SSH.connect(profile, store.device_path(profile), refuse, refuse,
                                 persist=False, require_pin=True)) as remote:
            compare_arm(remote, binary, expected)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--device-replay', action='store_true',
                        help='Also compare the isolated ARM simulation on the paired Developer Mode TV')
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    phase = 'host simulation'
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp).resolve()
            prepare(tree)
            simulate(tree)
            if args.device_replay:
                phase = 'ARM compilation'
                binary, expected = arm_fixture(tree)
                phase = 'paired Developer Mode replay or cleanup'
                on_device(binary, expected)
                print('PASS synthetic ARM relay parity. Physical input and installed routing remain unverified.')
    except Exception as error:
        print('Replay failed during', phase, type(error).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
