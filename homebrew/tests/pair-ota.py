"""Offline checks for a locally built transition Desktop payload. Executes its code."""
import io
import json
import tarfile
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

from cytv import package, package_identity as ids
from homebrew.payload import checked_bundle, inventory
from homebrew.transition.components import verify_ipk


payload = Path(sys.argv[1]).resolve()
bundle = payload / 'pair-system-updater'
sys.dont_write_bytecode = True
sys.path.insert(0, str(bundle))
setup = runpy.run_path(str(bundle / 'setup-system-updater.py'))
assert setup['verify_bundle'](bundle)['product_schema'] == 2
from system_updater.core import Manager
from system_updater.device import Device
from system_updater.support.store import Store

catalog = Path(sys.argv[2]).resolve()
manifests = json.loads((catalog / 'ota/system-manifests.json').read_bytes())
root_dir = Path(__file__).resolve().parents[2]
versions = json.loads((root_dir / 'release-versions.json').read_bytes())
release = 'v' + versions['release']
notes = (root_dir / 'docs' / ('RELEASE-' + versions['release'] + '.md')).read_text(encoding='utf-8')[:3800]
bootstrap = json.loads((catalog / 'ota/system-bootstrap-manifest.json').read_bytes())
assert bootstrap['schema'] == 2 and bootstrap['releases'] == manifests
assert set(manifests) == {'root', 'root-720p', 'no-root', 'no-root-720p'}
records = inventory(catalog)
del records['manifest.json']
assert json.loads((catalog / 'manifest.json').read_bytes()) == {
    'schema': 1, 'files': {name: entry['sha256'] for name, entry in records.items()}}
ota_files = {'system-manifests.json', 'system-bootstrap-manifest.json'}


def asset(item):
    filename = item['url'].rsplit('/', 1)[1]
    assert item['url'] == ('https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/'
                           + release + '/' + filename)
    ota_files.add(filename)
    raw = (catalog / 'ota' / filename).read_bytes()
    assert len(raw) == item['size'] and setup['digest'](raw) == item['sha256']
    return raw


def unpack(item):
    files = {}
    with tarfile.open(fileobj=io.BytesIO(asset(item)), mode='r:gz') as archive:
        for member in archive:
            assert member.isfile() and member.name not in files
            files[member.name] = archive.extractfile(member).read()
    return files


def check_engine():
    engine = bootstrap['engine']
    meta = setup['verify_bundle'](bundle)
    assert engine['bootstrap'] == 2 and engine['version'] == meta['engine_version']
    assert json.loads((payload / 'system-updater/bundle.json').read_bytes()).get('product_schema', 1) == 1
    for name in checked_bundle(catalog / 'system-updater'):
        assert (catalog / 'system-updater' / name).read_bytes() == (bundle / name).read_bytes()
    files = unpack(engine)
    marker = json.loads(files.pop('engine.json'))
    expected = {name: sha for name, sha in meta['files'].items() if name != 'setup-system-updater.py'}
    assert marker == {'schema': 1, 'version': engine['version'], 'files': expected}
    assert {name: setup['digest'](raw) for name, raw in files.items()} == expected


def check_root(folder, resolution, app, infrastructure):
    source = catalog / folder
    checked_bundle(source)
    meta = json.loads((source / 'bundle.json').read_bytes())
    raw = asset(app)
    assert raw == (source / meta['package']).read_bytes()
    assert app['application'] == ids.ROOT_HOME and app['version'] == infrastructure['version'] == versions['root']
    assert verify_ipk(raw, ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution, split=True) == versions['root']
    desktop_meta = json.loads((payload / folder / 'bundle.json').read_bytes())
    desktop = (payload / folder / desktop_meta['package']).read_bytes()
    prefix = 'usr/palm/applications/' + ids.ROOT_HOME + '/appinfo.json'
    files = package.data_files(raw)
    homebrew_info = json.loads(files[prefix])
    desktop_info = json.loads(package.data_files(desktop)[prefix])
    assert homebrew_info['cytvProductGeneration'] == 2 and homebrew_info['visible'] is False
    assert desktop_info.get('cytvProductGeneration', 1) == 1 and desktop_info.get('visible', True) is True
    assert desktop_info['id'] == ids.ROOT_HOME and desktop_info['version'] == versions['root']
    assert desktop_info['resolution'] == resolution
    expected = {name: (source / name).read_bytes() for name in meta['files'] if name.startswith('runtime/')}
    for name in ('python_binding.py', 'python_boot.js', 'package_data.py', 'package_identity.py',
                 'updater/store.py', 'updater/package.py', 'startup_guard.py'):
        expected['support/' + name] = (source / name).read_bytes()
    assigned = runpy.run_path(str(root_dir / 'system-updater/build.py'))['assigned']
    for name in assigned(root_dir / 'root-edition/provision.py', 'PRIVATE_FILES'):
        expected['service/' + name] = files['usr/palm/services/' + ids.ROOT_HOME + '.service/' + name]
    assert unpack(infrastructure) == expected


check_engine()
for resolution, launcher in ids.GRAPHICS.items():
    suffix = '' if resolution == '1920x1080' else '-720p'
    for edition, names in [('root', ['root', 'root-infrastructure']), ('no-root', ['overlay','home', 'helper'])]:
        key = edition + suffix
        entry = manifests[key]
        assert entry['schema'] == 2 and entry['edition'] == edition and entry['release'] == release
        assert notes.strip() and entry['notes'] == notes, 'Catalog must carry current release notes'
        Device.require_graphics(entry, resolution)
        assert [item['name'] for item in entry['components']] == names
        if edition == 'root':
            check_root(key, resolution, *entry['components'])
            continue
        assert entry['supervisor'] == 4 and entry['minimumSupervisorVersion'] == '1.2.13'
        for item, filename, app in zip(entry['components'], (ids.OVERLAY_GRAPHICS[resolution],launcher, 'helper.ipk'),
                                        (ids.HOME_OVERLAY,ids.HOME, ids.HELPER), strict=True):
            raw = asset(item)
            assert raw == (catalog / filename).read_bytes() == (payload / 'unified-no-root' / filename).read_bytes()
            info = json.loads(package.data_files(raw)['usr/palm/applications/' + app + '/appinfo.json'])
            assert info['cytvTripleOTA'] == 1 and info['id'] == item['application'] == app
            assert info['version'] == item['version'] == versions['home' if app == ids.HOME_OVERLAY else item['name']]
            if app != ids.HELPER:
                assert info['resolution'] == resolution
assert ota_files == {p.name for p in (catalog / 'ota').iterdir()}
print('Unsigned schema 2 catalog, shared triple, Homebrew Root and engine parity OK')


class Host:
    """Replace network, TV installer and physical routing only in this offline rehearsal."""
    def now(self): return 1000
    def check_legacy(self): pass
    def require_components(self): pass
    def components_present(self): return True
    def routing_safe(self): return True
    def launch(self, edition): pass
    def finish(self, tx): return {'status': 'unchanged'}

    def offer(self, edition):
        return {'candidate': candidate, 'prior': manifest, 'canInstall': True}

    def prepare(self, target, original):
        for c in target['components'] + original['components']:
            device.inspect(archives[c['sha256']], c)

    def verify_baseline(self, release):
        return all(self.verify_installed(c) for c in release['components'])

    def verify_installed(self, c):
        files = package.data_files(archives[c['sha256']])
        return all((installed / path).read_bytes() == data for path, data in files.items())

    def suspend(self, tx):
        device.snapshot_mutable()

    def require_overlay_absent(self):
        for component in ('applications','packages'):
            assert not (installed/'usr/palm'/component/ids.HOME_OVERLAY).exists()

    def remove_new_overlay(self, c, submitted, terminal, intent):
        import shutil
        assert c['application'] == ids.HOME_OVERLAY and self.verify_installed(c)
        intent()
        submitted({'application': c['application']})
        for component in ('applications','packages'):
            shutil.rmtree(installed/'usr/palm'/component/ids.HOME_OVERLAY)
        terminal({'success':True})

    def install(self, c, submitted, terminal, intent):
        intent()
        submitted({'application': c['application']})
        if c['name'] == 'helper':
            for name in fixtures:
                (state / name).unlink()
        for name, data in package.data_files(archives[c['sha256']]).items():
            (installed / name).parent.mkdir(exist_ok=True,parents=True)
            (installed / name).write_bytes(data)
        device.restore_mutable()
        terminal({'success': True})


def advance(phase):
    for _ in range(40):
        result = manager.run()
        if result['phase'] == phase:
            return
    raise AssertionError((phase, result['phase'], result.get('error')))


for resolution, launcher in ids.GRAPHICS.items():
    for migrating in (False, True):
      with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        installed = root / 'installed'
        baseline = root / 'baseline'
        parts = {}
        overlay = ids.OVERLAY_GRAPHICS[resolution]
        for file in (overlay, launcher, 'helper.ipk'):
            if migrating and file == overlay:
                parts[ids.HOME_OVERLAY] = (payload / 'unified-no-root' / file).read_bytes()
                continue
            raw = (payload / 'unified-no-root' / file).read_bytes()
            for name, data in package.data_files(raw).items():
                path = installed / name
                path.parent.mkdir(parents=True, exist_ok=True)
                # Distinct synthetic prior version, never exported or offered to a TV.
                if name.endswith(('/appinfo.json', '/packageinfo.json')) and name.count('/') == 4:
                    meta = dict(json.loads(data), version='0.0.1')
                    if migrating and name.endswith('/appinfo.json'):
                        del meta['cytvTripleOTA'], meta['cytvSplitOverlay']
                        meta['cytvPairOTA'] = 1
                        if file == launcher:
                            meta.update(defaultWindowType='popup', transparent=True)
                    data = json.dumps(meta).encode()
                path.write_bytes(data)
            parts[{overlay:ids.HOME_OVERLAY,launcher:ids.HOME,'helper.ipk':ids.HELPER}[file]] = raw
        state = installed / 'usr/palm/applications' / ids.HELPER / 'state'
        fixtures = {'home-control.json': b'{"enabled":true}', 'standalone-pair.json': b'{"key":"fixture"}',
                    'startup-input.state': b'owned', 'stop-generation': b'S' + b'a' * 32}
        for name, data in fixtures.items():
            (state / name).write_bytes(data)
            (state / name).chmod(0o600)
        setup['snapshot'](bundle, 'no-root', baseline, installed)
        manifest = setup['verify_baseline'](baseline, bundle)
        store = Store(str(baseline), uid=os.getuid())
        device = Device(store, installed=installed, uid=os.getuid())
        assert [c['application'] for c in manifest['components']] == ([] if migrating else [ids.HOME_OVERLAY]) + [ids.HOME, ids.HELPER]
        archives = {}
        candidate = manifests['no-root' if resolution == '1920x1080' else 'no-root-720p']
        for c in candidate['components']:
            raw = (catalog / 'ota' / c['url'].rsplit('/', 1)[1]).read_bytes()
            assert raw == parts[c['application']]
            archives[c['sha256']] = raw
        for c in manifest['components']:
            prior = (baseline / 'cache' / c['sha256']).read_bytes()
            assert not any(name.endswith('standalone-pair.json') for name in package.data_files(prior))
            archives[c['sha256']] = prior
        manager = Manager(store, Host())
        profile = {'schema':1, 'inventory':{'apps':[], 'inputs':[]},
                   'config':{'columns':4, 'dockApps':[], 'hiddenApps':[]}, 'settings':{},
                   'browserState':{'schema':1, 'local':{'tvhome.language':'ru'}, 'themes':[], 'wallpapers':[]}}
        tx = manager.install('no-root', candidate['release'], profile)
        for phase, final, version in [('verifying', 'complete', ids.HOME_VERSION),
                                      ('verifying-rollback', 'rolled-back', '0.0.1')]:
            if final == 'rolled-back':
                manager.rollback()
            advance(phase)
            assert manager.restore_profile('no-root')['profile'] == profile
            manager.healthy('no-root', tx['id'], version)
            advance(final)
            for name, data in fixtures.items():
                assert (state / name).read_bytes() == data
                assert (state / name).stat().st_mode & 0o777 == 0o600
        subprocess.run(['node', 'homebrew/tests/transition.cjs', str(installed / 'usr/palm')], check=True)
        print(resolution, 'pair migration' if migrating else 'triple update', 'and state restoration OK')
