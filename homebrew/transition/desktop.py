"""Private clean Desktop build. Retain the SSH installer and visible Root ABI."""
import argparse
from pathlib import Path
import runpy
import shutil
import tempfile

from cytv import package_identity as ids
from homebrew.transition.components import bind_sources, replace_once, verify_ipk
from homebrew.transition.identity import bind_current
from homebrew.transition.root import ROOT, isolated, run_tree

DESKTOP = '''diagnostic_context.py diagnostics.py errors.py helper_startup.py helper_stop.py
    home_chooser.py home_handoff.py install_settings.py no_root_gate.py operations.py
    recovery_state.py root_activation_diagnostics.py root_activity.py root_gate.py
    root_no_root_handoff.py root_passive.py root_runtime.py startup_remove.py
    system_rollback_recovery.py'''


def bind_host(tree):
    for name in DESKTOP.split():
        path = tree / 'cytv' / name
        path.write_bytes(bind_current(path.read_bytes()))
    # Match the controller's process title in addition to the native.js path.
    path = tree / 'cytv/operations.py'
    path.write_bytes(replace_once(path.read_bytes().decode(), 'com[.]local[.]nativehome',
                                 ids.HELPER.replace('.', '[.]')).encode())


def bind_android(tree):
    """Apply the same bindings to the subset of sources shipped by Android."""
    from homebrew.transition.components import SOURCES, bind_text
    from homebrew.transition.root import BINDINGS, INSTALLER, ORIGINAL

    for name in SOURCES['cytv'].split():
        relative = 'cytv/' + name
        path = tree / relative
        text = path.read_bytes().decode()
        if relative in BINDINGS:
            if text.count(ORIGINAL) != BINDINGS[relative] or INSTALLER in text:
                raise ValueError('Unexpected installer binding in ' + relative)
            text = text.replace(ORIGINAL, INSTALLER)
        path.write_bytes(bind_text(relative, text).encode())
    bind_host(tree)


def prepare(tree):
    bind_sources(tree)
    bind_host(tree)
    for name in ('gate.c', 'keyfilter.c'):
        path = tree / 'root-edition/gate' / name
        path.write_bytes(bind_current(path.read_bytes()))


def verify_embedded(read, manifest, versions):
    """Check clean installer contents independently of the packaging host."""
    import hashlib
    import json
    from cytv import package, root_policy
    from homebrew.build import verify_no_root_control

    inventory = manifest['files']
    def member(name):
        package.safe_name(name)
        if name not in inventory:
            raise ValueError('Unlisted clean package member: ' + name)
        raw = read(name)
        if hashlib.sha256(raw).hexdigest() != inventory[name]:
            raise ValueError('Clean package hash mismatch: ' + name)
        return raw

    graphics = {key: {'launcher': value, 'root': 'root' if value == 'launcher.ipk' else 'root-720p'}
                for key, value in ids.GRAPHICS.items()}
    if (manifest.get('unified_no_root') is not True or manifest.get('canonical_root') is not True
            or manifest.get('graphics') != graphics or 'legacy_root_beta' in manifest
            or manifest['home_version'] != versions['home'] or versions['home'] != ids.HOME_VERSION
            or manifest['helper_version'] != versions['helper'] or versions['helper'] != ids.HELPER_VERSION
            or any(name in inventory for name in (*ids.GRAPHICS.values(), 'helper.ipk', 'updater.ipk'))
            or any(name.startswith('legacy-root-beta/') for name in inventory)):
        raise ValueError('Incorrect clean installer baseline')
    from cytv import beta_removal
    if 'beta_removal' in manifest or any(name.startswith(beta_removal.PREFIX) for name in inventory):
        beta_removal.verify(member, manifest, versions['root'])
    prefix = 'unified-no-root/'
    pair = json.loads(member(prefix + 'manifest.json'))
    if pair.get('schema') == 2:
        from cytv.unified_no_root import SPLIT_NAMES, split_manifest, verify_split_package
        hashes = {name: inventory[prefix + name] for name in SPLIT_NAMES}
        if (pair != split_manifest(hashes) or
                {name[len(prefix):] for name in inventory if name.startswith(prefix)} != {*hashes, 'manifest.json'}):
            raise ValueError('Inconsistent No-root split manifest')
        for name in hashes:
            raw = member(prefix + name)
            app, version = verify_split_package(name, raw)
            verify_no_root_control(raw, app, version, 'arm' if app == ids.HELPER else 'all')
        hashes = {}
    else:
        hashes = {name: inventory[prefix + name] for name in (*ids.GRAPHICS.values(), 'helper.ipk')}
    if hashes and pair != dict(schema=1, files=hashes, graphics=ids.GRAPHICS, home=ids.HOME, helper=ids.HELPER,
                    home_version=ids.HOME_VERSION, helper_version=ids.HELPER_VERSION):
        raise ValueError('Inconsistent No-root pair manifest')
    for name in hashes:
        raw = member(prefix + name)
        helper = name == 'helper.ipk'
        if helper:
            app, service, version = ids.HELPER, ids.HELPER_SERVICE, ids.HELPER_VERSION
            verify_no_root_control(raw, app, version, 'arm')
        else:
            app, service, version = ids.HOME, ids.HOME_SERVICE, ids.HOME_VERSION
            resolution = next(key for key, filename in ids.GRAPHICS.items() if filename == name)
            verify_ipk(raw, app, service, resolution)
        files = package.data_files(raw)
        info = json.loads(files['usr/palm/applications/' + app + '/appinfo.json'])
        meta = json.loads(files['usr/palm/packages/' + app + '/packageinfo.json'])
        node = json.loads(files['usr/palm/services/' + service + '/package.json'])
        if (any(item['id'] != app or item['version'] != version for item in (meta, info))
                or meta['services'] != [service] or node['name'] != service or node['version'] != version
                or info.get('visible', True) is not True or info.get('cytvTwoPackage') is not True
                or type(info.get('cytvPairOTA')) is not int or info['cytvPairOTA'] != 1):
            raise ValueError('Incorrect No-root pair identity: ' + name)
    updaters = root_policy.verify_root_build(read, manifest, versions['root'], variant=None, canonical=True)
    if updaters['root-updater'] != versions['updater']:
        raise ValueError('Incorrect Root Updater version')
    for folder, generation in (('system-updater/', 1), ('pair-system-updater/', 2)):
        bundle = json.loads(member(folder + 'bundle.json'))
        schema = bundle.get('product_schema', 1)
        if (type(schema) is not int or schema != generation
                or not {'system-updater.ipk', 'setup-system-updater.py', 'system_updater/policy.js'}
                <= bundle['files'].keys()
                or any(inventory.get(folder + name) != sha for name, sha in bundle['files'].items())):
            raise ValueError('Incorrect System Updater inventory or generation')
        verify_ipk(member(folder + 'system-updater.ipk'), ids.SYSTEM_UPDATER, ids.SYSTEM_UPDATER + '.service')
    if manifest.get('pair_catalog') is not True:
        raise ValueError('Missing generation 2 Root catalog packages')
    for resolution, paths in graphics.items():
        folder = 'pair-catalog/' + paths['root'] + '/'
        bundle = json.loads(member(folder + 'bundle.json'))
        name = package.safe_name(bundle['package'])
        descriptor = json.loads(member(folder + 'release.json'))
        if (descriptor.get('product_generation') != 2 or descriptor['application_id'] != ids.ROOT_HOME
                or descriptor['version'] != versions['root'] or name not in bundle['files']
                or 'release.json' not in bundle['files']
                or any(inventory.get(folder + key) != sha for key, sha in bundle['files'].items())):
            raise ValueError('Incorrect generation 2 Root inventory')
        raw = member(folder + name)
        version = verify_ipk(raw, ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution, split=True)
        files = package.data_files(raw)
        info = json.loads(files['usr/palm/applications/' + ids.ROOT_HOME + '/appinfo.json'])
        if (version != versions['root'] or info.get('visible') is not False
                or info.get('cytvProductGeneration') != 2 or info.get('systemUpdateProtocol') != 1
                or descriptor['files'] != {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}):
            raise ValueError('Incorrect generation 2 Root identity')
    return len(inventory)


def assemble(tree, *, freeze, desktop=False):
    # Compile the shared Home, Overlay and Helper once, from the original guarded source tree.
    builder = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    builder['stage_beta_removal'](tree / 'build')
    # Provision existing desktop installations without changing app identities.
    runpy.run_path(str(ROOT / 'system-updater/build.py'))['build'](tree / 'build/original-updater')
    builder['stage_unified_no_root_packages'](tree / 'build', split=True)
    prepare(tree)
    run_tree(tree, '-c', """import json, runpy, sys, shutil, tempfile
from pathlib import Path
from cytv import package, package_identity as ids, root_policy
tools = runpy.run_path('scripts/build-cytv.py')
work = Path('build/cytv').resolve()
payload = work / 'payload'
payload.mkdir(parents=True)
versions = json.loads(Path('release-versions.json').read_bytes())
tools['_prepare_payload'](payload, work, versions, fresh_pair=Path('build/unified-no-root'))
manifest = package.verify_payload(payload)
from cytv import beta_removal
beta_removal.verify(lambda name: (payload/name).read_bytes(), manifest, versions['root'])
updaters = root_policy.verify_root_build(lambda name: (payload/name).read_bytes(), manifest,
                                         versions['root'], variant=None)
if (updaters['root-updater'] != versions['updater'] or package.ROOT_APP != ids.ROOT_HOME
        or not manifest['canonical_root'] or not manifest['unified_no_root']):
    raise ValueError('Incorrect Desktop component baseline')
# Exercise the exact Desktop personalization and rollback checks on copies.
for relative in ('root', 'root-720p', 'root-c1', 'root-c1-720p', 'root-chooser', 'root-chooser-720p'):
    with tempfile.TemporaryDirectory() as tmp:
        selected = Path(tmp) / 'root'
        shutil.copytree(payload / relative, selected)
        package.personalize_root(selected, {'apps': [{'id':'fixture.app', 'title':'Fixture'}], 'inputs':[]})
        raw = (selected / json.loads((selected / 'bundle.json').read_bytes())['package']).read_bytes()
        package.verify_root_rollback_format(raw)
        files = package.data_files(raw)
        if b'fixture.app' not in files['usr/palm/applications/' + ids.ROOT_HOME + '/apps.js']:
            raise ValueError('Inventory readback failed')
if sys.argv[1] != 'payload':
    sys.path.insert(0, str(Path('scripts').resolve()))
    tools['build_host'](payload, sys.argv[1] == 'desktop')
""", 'desktop' if desktop else 'freeze' if freeze else 'payload')
    payload = tree / 'build/cytv/payload'
    for resolution, name in [('1920x1080', 'root'), ('1280x720', 'root-720p')]:
        ipk, = (payload / name).glob('*.ipk')
        verify_ipk(ipk.read_bytes(), ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution, split=True)
        c1, = (payload / name.replace('root', 'root-c1')).glob('*.ipk')
        verify_ipk(c1.read_bytes(), ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution,
                   split=True, compositor=True)
    for name, app in [('root-updater', ids.ROOT_UPDATER), ('system-updater', ids.SYSTEM_UPDATER)]:
        verify_ipk((payload / name / (name + '.ipk')).read_bytes(), app, app + '.service')
    return payload


def build(output, *, freeze=True, desktop=False):
    if desktop and not freeze:
        raise ValueError('Desktop GUI requires a frozen installer')
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused directory')
    output.parent.mkdir(exist_ok=True, parents=True)
    with isolated() as tree, tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        payload = assemble(tree, freeze=freeze, desktop=desktop)
        stage = Path(tmp) / 'desktop'
        shutil.copytree(payload, stage / 'payload')
        if freeze:
            shutil.copytree(tree / 'dist', stage / 'dist')
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--payload-only', action='store_true')
    modes.add_argument('--desktop', action='store_true', help='Build the CLI and native desktop package')
    args = parser.parse_args()
    build(args.output, freeze=not args.payload_only, desktop=args.desktop)
