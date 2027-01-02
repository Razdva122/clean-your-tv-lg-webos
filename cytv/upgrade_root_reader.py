"""Upgrade only the Homebrew Root OTA reader from the two pinned Setup IPKs."""
import base64
from contextlib import closing
import io
import json
from pathlib import Path
import sys
import tarfile
import zlib

from cytv import home_chooser, i18n, operations, package, state, transport
from cytv.root_ota_reader import inventory, require, sha

PINS = {
    '1.0.7': '96f6ee0f5ee4d905cff34838314a68fc342fb33193777b819e5529691574ad2b',
    '1.0.8': 'cdaed3691ff28fbb9de55c9f2b7ef5e9788e4a3c7b32bd3eedd87a43bf081cc0',
}


def release(folder, version):
    raw = (folder / f'click.cytv.installer_{version}_all.ipk').read_bytes()
    require(sha(raw) == PINS[version], 'wrong published Setup package')
    prefix = 'usr/palm/applications/click.cytv.installer/payload/supervisor/'
    with tarfile.open(fileobj=io.BytesIO(package.read_ar(raw)['data.tar.gz']), mode='r:gz') as archive:
        files = {m.name[len(prefix):]: archive.extractfile(m).read()
                 for m in archive if m.isfile() and m.name.startswith(prefix)}
    bundle = json.loads(files.pop('bundle.json'))
    require(bundle['files'] == {k: sha(v) for k, v in files.items()}, 'invalid Setup inventory')
    return bundle, files


def program(folder, mode):
    source, old = release(folder, '1.0.7')
    target, new = release(folder, '1.0.8')
    require(old['system-updater.ipk'] == new['system-updater.ipk'], 'different System IPK')
    files = {k: base64.b64encode(new[k]).decode() for k in inventory(target)}
    previous = {k: base64.b64encode(old[k]).decode() for k in files if old[k] != new[k]}
    payload = dict(source=source, target=target, size=len(old['system-updater.ipk']),
                   files=files, previous=previous)
    packed = base64.b64encode(zlib.compress(json.dumps(payload).encode()))
    script = Path(__file__).with_name('root_ota_reader.py').read_text(encoding='utf-8')
    return (script + f"""
import zlib
try:
    result = run(json.loads(zlib.decompress(base64.b64decode({packed!r}))), {mode!r})
    print(json.dumps({{'result': result}}))
except Exception as error:
    print(json.dumps({{'error': type(error).__name__, 'reason': str(error)[:160] if isinstance(error,ValueError) else 'check connection, ownership and recovery'}}))
""").encode()


def refuse(*args):
    raise ValueError('a saved trusted Root connection is required')


def main(argv):
    from cytv.cli import LanguageParser
    i18n.configure()
    parser = LanguageParser(prog='cytv upgrade-root-reader', description=__doc__, allow_abbrev=False)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--host', help='TV with an existing trusted Root SSH profile')
    target.add_argument('--verify-packages', action='store_true', help='Verify both archives offline')
    parser.add_argument('--packages', type=Path, required=True, help='Directory with Setup 1.0.7 and 1.0.8 IPKs')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--apply', action='store_const', dest='mode', const='apply', help='Replace the verified reader only')
    group.add_argument('--rehearse', action='store_const', dest='mode', const='rehearse', help='Exercise signed downloads in temporary TV storage')
    args = parser.parse_args(argv)
    if args.verify_packages and args.mode:
        parser.error('Offline verification cannot be combined with a TV operation')
    mode = args.mode or 'check'
    data = program(args.packages, mode)
    if args.verify_packages:
        compile(data, '<reader>', 'exec')
        print('Setup packages and reader verified offline. No TV contacted.')
        return
    store = state.Store()
    p = store.saved_profile(state.target(args.host, 'root'))
    require(p and p['edition'] == 'root', 'select an existing Root profile')
    with store.lock(p):
        require(not any(store.pending(q) for q in store.profiles(require_operation_profiles=True)
                        if q['host'] == p['host']), 'finish installer recovery first')
        saved, _ = store.connection_profile(p, create=False)
        with closing(transport.SSH.connect(saved, store.device_path(p), refuse, refuse,
                                           persist=False, require_pin=True)) as remote:
            require(remote.root and home_chooser.observe(remote, releasing=True) ==
                    {'installed': True, 'launcher_active': False}, 'select LG Home in Home Chooser first')
            installer = operations.Installer(remote, store, saved, args.packages, {})
            python = installer._python(operations.SYSTEM_UPDATER_STATE)
            reply = json.loads(remote.run(installer._python_command([python, '-I', '-B', '-']),
                                          data=data, timeout=360))
            if 'error' in reply:
                raise ValueError(reply['error'] + ': ' + reply['reason'])
            print(reply['result'])


def entry(argv):
    try:
        main(argv)
    except Exception as exc:
        sys.exit(f'Reader update not confirmed. Preserve all recovery data. {exc}')
