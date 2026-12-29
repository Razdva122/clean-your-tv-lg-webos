"""Audit the private Root package and its recovery boundary."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

from cytv import package
from homebrew.transition.root import ROOT, BINDINGS, INSTALLER, ORIGINAL, VERSION, bind


def check(output):
    record = json.loads((output / 'installer-build.json').read_bytes())
    raw = (output / f'{INSTALLER}_{VERSION}_all.ipk').read_bytes()
    assert record['application_id'] == INSTALLER and record['version'] == VERSION
    assert record['size'] == len(raw) and record['sha256'] == hashlib.sha256(raw).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        for name in BINDINGS:
            (tree / name).parent.mkdir(exist_ok=True, parents=True)
        bind(ROOT, tree)
        builder = runpy.run_path(str(tree / 'homebrew/build.py'))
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
        assert not any(ORIGINAL.encode() in data for data in files.values())
        supervisor = package.data_files(files[payload + 'supervisor/system-updater.ipk'])
        stub, = (data for k, data in supervisor.items() if k.endswith('/service.js'))
        assert b"/var/lib/clean-your-tv-system-updater/code/service.js" in stub
        service = (tree / 'system-updater/service.js').read_bytes()
        assert files[payload + 'supervisor/service.js'] == service + b"\nrequire('./local-data')(service);\n"
        plan = json.loads(files[payload + 'supervisor/permissions.json'])
        for caller in (INSTALLER, INSTALLER + '-*'):
            groups = plan['client.json'][caller]
            assert {method.rsplit('/', 1)[1] for group in groups for method in plan['api.json'][group]} == {
                'status', 'rollback', 'reconcile'}
        tests = tree / 'tests/system_updates'
        tests.mkdir(parents=True)
        suite = (ROOT / 'tests/system_updates/service.cjs').read_text()
        assert suite.count(ORIGINAL) == 1
        suite = suite.replace(ORIGINAL, INSTALLER).replace("caller('foreign')", f"caller('{ORIGINAL}')")
        (tests / 'service.cjs').write_text(suite)
        subprocess.run(['node', str(tests / 'service.cjs')], check=True)
        print('Verified', INSTALLER, VERSION, record['sha256'])


if __name__ == '__main__':
    check(Path(sys.argv[1]))
