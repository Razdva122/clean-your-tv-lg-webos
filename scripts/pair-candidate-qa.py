#!/usr/bin/env python3
"""Verify a pinned, signed System QA artifact. Only --stage or --cancel contacts the TV.

Run on the current clean release/next checkout. The TV's normal Home UI owns
profile capture, installation, health checks and rollback. This tool neither
reads a browser profile nor accepts one from a file.
"""
import argparse
from contextlib import contextmanager, closing, nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FEEDS = runpy.run_path(str(ROOT / 'scripts/root-candidate-feeds.py'))
ENVELOPE = 'system-bootstrap-v2.json'
STAGE = r'/(?:tmp|var/lib/clean-your-tv-root-staging)/cytv-system-updater-[0-9a-f]{32}'
ORIGINAL = {
    'no-root': {'home': 'com.gathin.tvhome', 'helper': 'com.local.nativehome', 'updater': 'com.cleanyourtv.updater'},
    'root': {'root': 'com.cleanyourtv.root.preview', 'root-updater': 'com.cleanyourtv.root.updater',
             'root-infrastructure': None},
}
ORIGINAL_SYSTEM = 'com.cleanyourtv.system.updater'
PAIR = {'home': 'click.cytv.home', 'helper': 'click.cytv.helper'}
TRIPLE = {**PAIR, 'overlay': 'click.cytv.overlay'}
VARIANTS = {'1920x1080': 'no-root', '1280x720': 'no-root-720p'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(folder, name, limit):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]*', name):
        raise ValueError('Invalid candidate filename')
    fd = os.open(folder / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= limit:
            raise ValueError('Invalid candidate member')
        raw = stream.read(limit + 1)
        if len(raw) != info.st_size:
            raise ValueError('Changed candidate member')
        return raw


def verify_catalog(tree, proof, generation=2):
    # Execute only the policy in the trusted checkout. The archive is data.
    script = """const fs = require('fs');
const policy = require('./engine-policy.js');
const key = fs.readFileSync('bootstrap-public.pem');
const catalog = policy.verify(JSON.parse(fs.readFileSync(0, 'utf8')), key, Number(process.argv[1]));
process.stdout.write(JSON.stringify(catalog));"""
    folder = tree / 'system-updater'
    if (folder / 'bootstrap-public.pem').read_bytes() != (ROOT / 'system-updater/bootstrap-public.pem').read_bytes():
        raise ValueError('Unexpected bootstrap trust root')
    result = subprocess.run(['node', '-e', script, str(generation)], input=proof, cwd=folder, capture_output=True,
                            env={'PATH': os.environ['PATH']}, check=True, timeout=30)
    return json.loads(result.stdout)


def verify_files(folder, metadata, catalog, generation=2):
    """Match all four signed variants and the engine to the exact pinned build."""
    if generation not in (1, 2) or (generation == 1) != ('original_artifact' in metadata):
        raise ValueError('Wrong signing channel')
    if set(catalog['releases']) != {'root', 'root-720p', *VARIANTS.values()} or catalog['schema'] != generation:
        raise ValueError('Expected four generation 2 variants')
    split = [catalog['releases'][key].get('supervisor') == 4 for key in VARIANTS.values()]
    if any(split) and not all(split):
        raise ValueError('Inconsistent No-root graphics variants')
    inventory = metadata['files']
    used = set()

    def asset(name, descriptor=None):
        data = read(folder, name, 64 * 1024 * 1024 if descriptor else 393216)
        if (digest(data) != inventory.get(name) or descriptor is not None and
                (descriptor['sha256'] != inventory[name] or descriptor['size'] != len(data))):
            raise ValueError('Candidate asset changed')
        used.add(name)
        return data

    if (json.loads(asset('system-bootstrap-manifest.json')) != catalog or
            json.loads(asset('system-manifests.json')) != catalog['releases']):
        raise ValueError('Unsigned copy differs from signed catalog')
    for variant, manifest in catalog['releases'].items():
        if manifest['release'] != metadata['release'] or manifest['notes'] != FEEDS['system_notes'](metadata):
            raise ValueError('Signed catalog does not identify this build')
        expected = TRIPLE if manifest.get('supervisor') == 4 else PAIR
        if generation == 1:
            edition = variant.removesuffix('-720p')
            items = manifest['components']
            if (manifest.get('schema') != 1 or manifest['edition'] != edition
                    or [c['name'] for c in items] != list(ORIGINAL[edition])
                    or {c['name']: c.get('application') for c in items} != ORIGINAL[edition]):
                raise ValueError('Original package inventory mismatch')
        elif variant in VARIANTS.values() and (len(manifest['components']) != len(expected)
                or {c['name']: c['application'] for c in manifest['components']} != expected):
            raise ValueError('Unsupported No-root pair')
        if (generation == 2 and variant in VARIANTS.values() and expected is TRIPLE
                and [item['name'] for item in manifest['components']] != ['overlay', 'home', 'helper']):
            raise ValueError('No-root packages out of migration order')
        for component in manifest['components']:
            key = {'root-infrastructure': 'root', 'root-updater': 'updater', 'overlay': 'home'}.get(component['name'], component['name'])
            if component['version'] != metadata['versions'][key]:
                raise ValueError('Unexpected component version')
            asset(component['url'].rsplit('/', 1)[1], component)
    engine = catalog['engine']
    asset(engine['url'].rsplit('/', 1)[1], engine)
    if set(inventory) != used or {item.name for item in folder.iterdir()} != used | {f'system-bootstrap-v{generation}.json', 'PROVENANCE.json'}:
        raise ValueError('Unexpected artifact inventory')


def verify_artifact(folder, tree, generation=2):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('Expected a local candidate directory')
    proof = read(folder, f'system-bootstrap-v{generation}.json', 524288)
    catalog = verify_catalog(tree, proof, generation)
    metadata = json.loads(read(folder, 'PROVENANCE.json', 65536))
    plan = json.loads((ROOT / 'release-plan.json').read_bytes())
    pinned = FEEDS['inspect_build'](plan['build']['run_id'], 'v' + plan['version'], original=generation == 1)
    FEEDS['verify_system_pin'](pinned)
    if {k: v for k, v in metadata.items() if k != 'files'} != pinned:
        raise ValueError('Provenance differs from selected release candidate')
    verify_files(folder, metadata, catalog, generation)
    return proof, catalog, pinned


@contextmanager
def trusted_tools():
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT):
        raise ValueError('Clean release checkout required')
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory(prefix='cytv-qa-tools-') as tmp:
        tree = Path(tmp).resolve() / 'trusted'
        try:
            subprocess.run([sys.executable, '-B', '-m', 'homebrew.transition.qa', str(tree), head],
                           cwd=ROOT, check=True, capture_output=True)
            previous = sys.path[:]
            sys.path.insert(0, str(tree))
            try:
                # The existing GitHub provenance gate imports prepare-release,
                # which prepends its own source path. Bind the package first.
                import cytv
                if Path(cytv.__file__).resolve().parent != tree / 'cytv':
                    raise ValueError('Unbound host package')
                yield tree
            finally:
                sys.path[:] = previous
        finally:
            if (tree / '.git').is_file():
                subprocess.run(['git', 'worktree', 'remove', '--force', str(tree)], cwd=ROOT, check=True)


def check_device(installer, catalog, *, cancelling):
    from cytv import package_identity as ids, unified_no_root
    from cytv.single_tile_setup import app_metadata
    from cytv.single_tile_maintenance import version
    installed = [item['id'] for item in installer.installed_apps()]
    source = TRIPLE if ids.HOME_OVERLAY in installed else PAIR
    blocked = set(unified_no_root.HISTORICAL) | (set(ids.ROOT_CONFLICTS) - {ids.SYSTEM_UPDATER, *source.values()})
    if (blocked.intersection(installed)
            or any(installed.count(app) != 1 for app in (*source.values(), ids.SYSTEM_UPDATER))):
        raise ValueError('Expected only the new pair and its prepared System Updater')
    current = {}
    for key, app in source.items():
        info = app_metadata(installer, app)
        if source is TRIPLE:
            if (not unified_no_root.split_component(app, info) or key == 'overlay' and
                    (info.get('resolution') != home['resolution'] or info['version'] != home['version'])):
                raise ValueError('Incomplete Overlay installation')
        elif ('cytvSplitOverlay' in info or 'cytvTripleOTA' in info
                or info.get('id') != app or info.get('cytvTwoPackage') is not True
                or type(info.get('cytvPairOTA')) is not int or info['cytvPairOTA'] != 1
                or 'cytvProductGeneration' in info or info.get('visible', True) is not True):
            raise ValueError('The installed pair is not OTA-capable')
        current[key] = version(info['version'])
        if key == 'home':
            home = info
            variant = VARIANTS[info['resolution']]
    release = catalog['releases'][variant]
    target = {c['name']: version(c['version']) for c in release['components']}
    if source is TRIPLE and release.get('supervisor') != 4:
        raise ValueError('A split installation cannot consume a pair offer')
    if source is PAIR and release.get('supervisor') == 4 and not cancelling:
        if any(target[k] <= current[k] for k in current):
            raise ValueError('Overlay migration requires a newer Home and Helper')
    if not cancelling and (target == current or any(target[k] < current[k] for k in current)):
        raise ValueError('A newer offer without component downgrades is required')
    return release


def original_device(installer, catalog, edition, cancelling):
    from cytv.single_tile_setup import app_metadata
    from cytv.single_tile_maintenance import version
    ids = ORIGINAL[edition]
    required = {app for app in ids.values() if app} | {ORIGINAL_SYSTEM}
    optional = {'com.cleanyourtv.screensaver',
                'com.gathin.tvhome.ribbon' if edition == 'no-root' else 'com.cleanyourtv.root.ribbon.popup'}
    apps = [row['id'] for row in installer.installed_apps()
            if row['id'].startswith(('click.cytv.', 'io.github.razdva122.cytv', 'com.cleanyourtv.',
                                     'com.gathin.tvhome', 'com.local.nativehome'))]
    if len(set(apps)) != len(apps) or not required <= set(apps) <= required | optional:
        raise ValueError('Expected an isolated original managed installation')
    current = {}
    for key, app in ids.items():
        if not app:
            continue
        info = app_metadata(installer, app)
        if (info['id'] != app or info.get('cytvProductGeneration', 1) != 1
                or info.get('cytvTwoPackage') or info.get('cytvSplitOverlay')):
            raise ValueError('Wrong package generation')
        current[key] = version(info['version'])
        if key in ('root', 'home'):
            resolution = info.get('resolution', '1920x1080')
    if resolution not in VARIANTS:
        raise ValueError('Unknown graphics variant')
    release = catalog['releases'][edition + ('-720p' if resolution == '1280x720' else '')]
    target = {c['name']: version(c['version']) for c in release['components'] if c.get('application')}
    if not cancelling and (target == current or any(target[k] < current[k] for k in current)):
        raise ValueError('A newer original offer without component downgrades is required')
    return release


def command(remote, method, request):
    if method not in ('qa-stage', 'qa-cancel') or not re.fullmatch(STAGE, request['stage']):
        raise ValueError('Invalid QA stage')
    state = '/var/lib/clean-your-tv-system-updater'
    code = state + '/code/'
    argv = ['env', '-u', 'NODE_OPTIONS', '-u', 'NODE_PATH', '-u', 'PYTHONPATH', '-u', 'PYTHONHOME',
            '/usr/bin/node', code + 'python_boot.js', state, code + 'run-system-updater.py', method]
    reply = json.loads(remote.run(shlex.join(argv), data=json.dumps(request).encode(), timeout=120))
    expected = ({'state': 'closed'} if method == 'qa-cancel' else
                {'state': 'ready', 'edition': request['edition'], 'release': request['release'], 'expiresIn': 300})
    if reply.get('returnValue') is not True or reply.get('result') != expected:
        raise ValueError('TV did not confirm the requested QA state')


def transfer(installer, folder, proof, catalog, cancel, original=None):
    from cytv import root_staging
    remote = installer.remote
    if catalog['schema'] != (1 if original else 2):
        raise ValueError('Wrong QA channel')
    release = (original_device(installer, catalog, original, bool(cancel)) if original else
               check_device(installer, catalog, cancelling=bool(cancel)))
    items = [catalog['engine'], *release['components']]
    hashes = {item['sha256']: item['sha256'] for item in items}
    hashes['catalog.json'] = digest(proof)
    expected_assets = 4 if original or release.get('supervisor') == 4 else 3
    if len(items) != expected_assets or len(hashes) != expected_assets + 1:
        raise ValueError('Expected distinct signed assets for the selected topology')
    if cancel:
        command(remote, 'qa-cancel', {'stage': cancel})
        root_staging.retire(remote, cancel, digests=hashes)
        print('QA window closed.' if not cancel.startswith('/tmp/') else
              'QA window closed. Temporary staging expires on the next TV restart.')
        return
    stage = root_staging.create(remote, 'system-updater', required=len(proof) + sum(item['size'] for item in items))
    if not re.fullmatch(STAGE, stage):
        raise ValueError('Unexpected staging location')
    print('Keep this stage for --cancel after completion or before abandoning QA:', stage, flush=True)
    for item in items:
        remote.upload_file(stage + '/' + item['sha256'], folder / item['url'].rsplit('/', 1)[1],
                           expected_digest=item['sha256'])
    remote.upload(stage + '/catalog.json', proof)
    command(remote, 'qa-stage', dict(stage=stage, edition=original or 'no-root', release=release['release'],
                                    catalogSha256=digest(proof)))
    print('Within 300 seconds, open Home → System Updates, check for updates, and select',
          release['release'] + '. The TV will capture the current profile.')


def operate(args, proof, catalog, tree):
    from cytv import state, transport, operations
    edition = args.original or 'no-root'
    connection = 'root-ssh' if edition == 'no-root' else None
    expected = tuple(ORIGINAL['no-root'].values())[:2] if args.original else tuple(PAIR.values())
    if (sys.platform != 'darwin' or Path(operations.__file__).resolve().parent != tree / 'cytv'
            or (operations.HOME, operations.HELPER) != expected):
        raise ValueError('Use the trusted clean macOS QA checkout')
    store = state.Store(args.data_dir)
    target = state.target(args.host, edition, args.port, connection=connection)

    def refuse(*_):
        raise ValueError('Only a previously saved and trusted SSH profile may be used')

    with store.lock(target):
        profile = store.saved_profile(target)
        if not profile or profile.get('connection') != connection or profile['edition'] != edition or profile.get('root_variant'):
            raise ValueError('Expected matching saved Root SSH profile')
        if any(store.pending(p) for p in store.profiles(require_operation_profiles=True)
               if p['host'] == target['host']):
            raise ValueError('Need idle profiles')
        directory = store.device_path(profile)
        saved, _ = store.connection_profile(profile, create=False)
        with closing(transport.SSH.connect(saved, directory, refuse, refuse, persist=False, require_pin=True)) as remote:
            installer = operations.Installer(remote, store, saved, tree, {})
            transfer(installer, args.artifact, proof, catalog, args.cancel, args.original)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact', type=Path, help='Extracted signed System candidate directory')
    parser.add_argument('--original', choices=('root','no-root'), help='Original managed generation 1 channel')
    parser.add_argument('--host', help='Exact TV hostname in a saved No-root Root SSH profile')
    parser.add_argument('--port', type=int, default=22)
    parser.add_argument('--data-dir', type=Path)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--dry-run', action='store_true', help='Verify only, without contacting any TV (default)')
    actions.add_argument('--stage', action='store_true', help='Open a five-minute offer window on the TV')
    actions.add_argument('--cancel', metavar='STAGE', help='Close the exact inactive QA window and retire staging')
    args = parser.parse_args(argv)
    if (args.stage or args.cancel is not None) and not args.host:
        parser.error('Select the saved TV with --host')
    if args.cancel is not None and not re.fullmatch(STAGE, args.cancel):
        parser.error('Invalid stage path')
    phase = 'trusted QA checkout'
    try:
        if args.original and subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT):
            raise ValueError('Clean release checkout required')
        with (nullcontext(ROOT) if args.original else trusted_tools()) as tree:
            phase = 'signature, current GitHub build pin and candidate inventory'
            proof, catalog, pinned = verify_artifact(args.artifact, tree, 1 if args.original else 2)
            print('Verified', pinned['release'], 'run', pinned['run_id'], 'attempt', pinned['attempt'],
                  'and all four variants for generation', catalog['schema'])
            if args.stage or args.cancel:
                phase = 'saved connection, installed pair and TV QA window'
                operate(args, proof, catalog, tree)
            else:
                print('Dry run. No TV contacted.')
        return 0
    except Exception:
        print('QA stopped during ' + phase + '. No installation was requested by this tool.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
