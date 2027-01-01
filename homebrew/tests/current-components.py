"""Offline cross-channel checks on built IPKs. Never run payload code."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

from cytv import package, package_identity as ids
from homebrew.transition import components, identity, root


def audit(homebrew, desktop, pair):
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        for name in root.BINDINGS:
            (tree / name).parent.mkdir(exist_ok=True, parents=True)
        root.bind(root.ROOT, tree)
        for name in ('homebrew/build.py', 'system-updater/service.js'):
            path = tree / name
            path.write_text(components.bind_text(name, path.read_text()))
        builder = runpy.run_path(str(tree / 'homebrew/build.py'))
        installer, = (homebrew / 'installer').glob('*.ipk')
        raw = installer.read_bytes()
        files = builder['installer_files'](raw)
        assert builder['installer_metadata'](raw)['id'] == ids.ROOT_INSTALLER
        prefix = builder['APP_PREFIX'] + 'payload/'
        assert prefix + 'edition/no_root.py' not in files
        assert not any(key.startswith(prefix + 'no-root/') for key in files)
        for name, folder in [('root','root'), ('root-updater','root-updater'), ('supervisor','system-updater')]:
            ipk, = (homebrew / folder).glob('*.ipk')
            assert files[prefix + name + '/' + ipk.name] == ipk.read_bytes()
        baseline = json.loads(files[prefix + 'baseline/baseline.json'])
        assert baseline['schema'] == 2 and baseline['edition'] == 'root'
        component, = [item for item in baseline['components'] if item['name'] == 'root']
        assert component['application'] == ids.ROOT_HOME
        assert files[prefix + 'baseline/cache/' + component['sha256']] == next((homebrew / 'root').glob('*.ipk')).read_bytes()
        plan = json.loads(files[prefix + 'supervisor/permissions.json'])
        for caller in (ids.ROOT_INSTALLER, ids.ROOT_INSTALLER + '-*'):
            groups = plan['client.json'][caller]
            assert {method.rsplit('/',1)[1] for group in groups for method in plan['api.json'][group]} == {
                'status', 'rollback', 'reconcile'}
        assert all(client.startswith('click.cytv.') for client in plan['client.json'])
        service = (tree / 'system-updater/service.js').read_bytes()
        assert files[prefix + 'supervisor/service.js'] == service + b"\nrequire('./local-data')(service);\n"
        suite = identity.bind_current((root.ROOT / 'tests/system_updates/service.cjs').read_bytes()).decode()
        suite = components.replace_once(suite, root.ORIGINAL, ids.ROOT_INSTALLER)
        suite = suite.replace("caller('foreign')", f"caller('{root.ORIGINAL}')")
        test = tree / 'tests/system_updates/service.cjs'
        test.parent.mkdir(parents=True)
        test.write_text(suite)
        subprocess.run(['node', str(test)], check=True)
    desktop = desktop / 'payload'
    manifest = package.verify_payload(desktop)
    assert manifest['canonical_root'] and manifest['unified_no_root']
    assert not (desktop / 'updater.ipk').exists() and 'legacy_root_beta' not in manifest
    for app, filename in ((ids.HOME, 'launcher.ipk'), (ids.HOME_OVERLAY, 'overlay.ipk'), (ids.HELPER, 'helper.ipk')):
        source, = pair.rglob(app + '_*.ipk')
        data = (desktop / 'unified-no-root' / filename).read_bytes()
        assert source.read_bytes() == data
        print(app, hashlib.sha256(data).hexdigest())
    for directory, generation in [(homebrew, 2), (desktop, 1)]:
        for folder in ('root','root-720p'):
            ipk, = (directory / folder).glob('*.ipk')
            info = json.loads(package.data_files(ipk.read_bytes())['usr/palm/applications/' + ids.ROOT_HOME + '/appinfo.json'])
            assert info.get('cytvProductGeneration', 1) == generation
            assert info.get('visible', True) is (generation == 1)
        plan = json.loads((directory / 'system-updater/permissions.json').read_bytes())
        assert all(client.startswith('click.cytv.') for client in plan['client.json'])
        assert (ids.ROOT_INSTALLER in plan['client.json']) == (generation == 2)
        assert (ids.ROOT_UPDATER in plan['client.json']) == (generation == 1)
    print('Verified both channels, Root baseline, permissions and standalone triple')


if __name__ == '__main__':
    audit(*map(Path, sys.argv[1:]))
