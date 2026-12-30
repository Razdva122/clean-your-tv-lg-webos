"""Offline checks for a locally built transition Desktop payload. Executes its code."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

from cytv import package, package_identity as ids


payload = Path(sys.argv[1]).resolve()
bundle = payload / 'pair-system-updater'
sys.path.insert(0, str(bundle))
setup = runpy.run_path(str(bundle / 'setup-system-updater.py'))
assert setup['verify_bundle'](bundle)['product_schema'] == 2
from system_updater.core import Manager
from system_updater.device import Device
from system_updater.support.store import Store

catalog = Path(sys.argv[2]).resolve()
manifests = json.loads((catalog / 'ota/system-manifests.json').read_bytes())
for name, sha in setup['verify_bundle'](bundle)['files'].items():
    assert setup['digest']((catalog / 'system-updater' / name).read_bytes()) == sha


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

    def install(self, c, submitted, terminal, intent):
        intent()
        submitted({'application': c['application']})
        if c['name'] == 'helper':
            for name in fixtures:
                (state / name).unlink()
        for name, data in package.data_files(archives[c['sha256']]).items():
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
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        installed = root / 'installed'
        baseline = root / 'baseline'
        parts = {}
        for file in (launcher, 'helper.ipk'):
            raw = (payload / 'unified-no-root' / file).read_bytes()
            for name, data in package.data_files(raw).items():
                path = installed / name
                path.parent.mkdir(parents=True, exist_ok=True)
                # Distinct synthetic prior version, never exported or offered to a TV.
                if name.endswith(('/appinfo.json', '/packageinfo.json')) and name.count('/') == 4:
                    data = json.dumps(dict(json.loads(data), version='0.0.1')).encode()
                path.write_bytes(data)
            parts[ids.HELPER if file == 'helper.ipk' else ids.HOME] = raw
        state = installed / 'usr/palm/applications' / ids.HELPER / 'state'
        fixtures = {'home-control.json': b'{"enabled":true}', 'standalone-pair.json': b'{"key":"fixture"}',
                    'stop-generation': b'S' + b'a' * 32}
        for name, data in fixtures.items():
            (state / name).write_bytes(data)
            (state / name).chmod(0o600)
        setup['snapshot'](bundle, 'no-root', baseline, installed)
        manifest = setup['verify_baseline'](baseline, bundle)
        store = Store(str(baseline), uid=os.getuid())
        device = Device(store, installed=installed, uid=os.getuid())
        assert [c['application'] for c in manifest['components']] == [ids.HOME, ids.HELPER]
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
        print(resolution, 'pair baseline and state restoration OK')
