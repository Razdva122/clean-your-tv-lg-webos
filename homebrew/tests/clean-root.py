"""Audit the private Root package and its recovery boundary."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from cytv import package, package_identity as ids
from homebrew.transition import components, identity
from homebrew.transition.root import ROOT, INSTALLER, ORIGINAL, VERSION, catalog_reader


def check(output):
    record = json.loads((output / 'installer-build.json').read_bytes())
    raw = (output / f'{INSTALLER}_{VERSION}_all.ipk').read_bytes()
    assert record['application_id'] == INSTALLER and record['version'] == VERSION
    assert record['size'] == len(raw) and record['sha256'] == hashlib.sha256(raw).hexdigest()
    with catalog_reader() as (tree, builder):
        assert builder['installer_metadata'](raw)['id'] == INSTALLER
        files = builder['installer_files'](raw)
        assert files[builder["APP_PREFIX"] + "icon.png"] == (ROOT / "assets/icons/setup-root.png").read_bytes()
        prefix = builder['APP_PREFIX']
        # On stock HBC 0.8.0 the launcher-only list denied the Setup bridge.
        # Keep SDK defaults until an explicit list passes real device acceptance.
        assert 'requiredACG' not in json.loads(files[prefix + 'appinfo.json'])
        payload = prefix + 'payload/'
        assert b'window.CYTVFreshRecovery=true;' in files[prefix + 'candidate.js']
        for name in ('bootstrap.js', 'bridge.js', 'payload/runtime.js', 'payload/root/installation.py',
                     'payload/supervisor/setup-system-updater.py'):
            assert INSTALLER.encode() in files[prefix + name], name
        # The previous installer is an explicit conflict, never an LS2 caller.
        device = payload + 'root-updater/install_device.py'
        assert [path for path, data in files.items() if ORIGINAL.encode() in data] == [device]
        assert files[device] == components.bind_text('root-edition/install_device.py',
            (ROOT / 'root-edition/install_device.py').read_text()).encode()
        assert not any(path.startswith(payload + 'no-root/') for path in files)
        assert payload + 'edition/no_root.py' not in files
        manifest = json.loads(files[payload + 'manifest.json'])
        assert record['payload_manifest_sha256'] == hashlib.sha256(files[payload + 'manifest.json']).hexdigest()
        assert builder['IDENTITIES'] == {'root': ids.ROOT_HOME, 'root-updater': ids.ROOT_UPDATER,
                                         'supervisor': ids.SYSTEM_UPDATER}
        for key, app in builder['IDENTITIES'].items():
            data = files[payload + key + '/' + manifest['packages'][key]]
            version = components.verify_ipk(data, app, app + '.service',
                                            '1920x1080' if key == 'root' else None, split=key == 'root')
            assert version == manifest['versions'][key]
        baseline = json.loads(files[payload + 'baseline/baseline.json'])
        assert baseline['schema'] == 2 and baseline['edition'] == 'root'
        home, = [item for item in baseline['components'] if item['name'] == 'root']
        assert home['application'] == ids.ROOT_HOME
        assert files[payload + 'baseline/cache/' + home['sha256']] == files[payload + 'root/' + manifest['packages']['root']]
        supervisor = package.data_files(files[payload + 'supervisor/system-updater.ipk'])
        stub, = (data for k, data in supervisor.items() if k.endswith('/service.js'))
        assert b"/var/lib/clean-your-tv-system-updater/code/service.js" in stub
        service = (tree / 'system-updater/service.js').read_bytes()
        assert files[payload + 'supervisor/service.js'] == service + b"\nrequire('./local-data')(service);\n"
        plan = json.loads(files[payload + 'supervisor/permissions.json'])
        assert set(plan['client.json']) == {app + suffix
            for app in (ids.HOME, ids.HELPER, ids.ROOT_HOME, INSTALLER) for suffix in ('', '-*')}
        for caller in (INSTALLER, INSTALLER + '-*'):
            groups = plan['client.json'][caller]
            assert {method.rsplit('/', 1)[1] for group in groups for method in plan['api.json'][group]} == {
                'status', 'rollback', 'reconcile'}
        tests = tree / 'tests/system_updates'
        tests.mkdir(parents=True)
        suite = identity.bind_current((ROOT / 'tests/system_updates/service.cjs').read_bytes()).decode()
        assert suite.count(ORIGINAL) == 1
        suite = suite.replace(ORIGINAL, INSTALLER).replace("caller('foreign')", f"caller('{ORIGINAL}')")
        (tests / 'service.cjs').write_text(suite)
        subprocess.run(['node', str(tests / 'service.cjs')], check=True)
        print('Verified', INSTALLER, VERSION, record['sha256'])


if __name__ == '__main__':
    check(Path(sys.argv[1]))
