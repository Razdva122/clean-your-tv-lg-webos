"""Audit the private IPKs and exercise their installed scripts with fake LS2."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from cytv import package
from homebrew.build import verify_no_root_control
from homebrew.transition.build import HOME, HELPER, INSTALLER, SETUP
from homebrew.pair_identity import HOME as SOURCE, HELPER as CONTROLLER


def audit(base, work):
    for path, ids in [('bridge/apps.json', [SOURCE, CONTROLLER]),
                      ('target/apps.json', [INSTALLER, SETUP]),
                      ('target/components/apps.json', [HOME, HELPER])]:
        cards = json.loads((base / path).read_bytes())['packages']
        assert [c['id'] for c in cards] == ids
        for card in cards:
            app = card['id']
            folder = base / path.split('/')[0] / card['manifestUrl'].split('/')[-2]
            meta = json.loads((folder / 'manifest.json').read_bytes())
            assert meta['id'] == app and meta['rootRequired'] == (app == INSTALLER)
            raw = (folder / package.safe_name(meta['ipkUrl'].split('/')[-1])).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == meta['ipkHash']['sha256'] == folder.name
            assert meta['ipkSize'] == len(raw)
            files = package.data_files(raw)
            assert meta['installedSize'] == sum(map(len, files.values()))
            arch = 'arm' if app in (HELPER, CONTROLLER) else 'all'
            verify_no_root_control(raw, app, meta['version'], arch)
            prefix = 'usr/palm/applications/' + app + '/'
            info = json.loads(files[prefix + 'appinfo.json'])
            assert info['id'] == app and info['version'] == meta['version']
            pkg = json.loads(files['usr/palm/packages/' + app + '/packageinfo.json'])
            assert pkg['app'] == pkg['id'] == app
            if app in (HOME, SOURCE, HELPER, CONTROLLER):
                service = app + ('.service' if arch == 'arm' else '.renewal')
                assert pkg['services'] == [service]
                assert json.loads(files['usr/palm/services/' + service + '/services.json'])['id'] == service
                if arch == 'arm':
                    assert app.encode() in files[prefix + 'detach']
            for name, data in files.items():
                target = work / package.safe_name(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            print('Verified', app, info['version'])


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        audit(Path(sys.argv[1]), Path(d))
        subprocess.run(['node', 'homebrew/tests/transition.cjs', str(Path(d) / 'usr/palm')], check=True)
        subprocess.run(['node', 'homebrew/tests/transition-ui.cjs', str(Path(d) / 'usr/palm')], check=True)
