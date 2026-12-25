"""Verify a private pair feed, then exercise the actual unpersonalized Home in Chromium."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from cytv import package
from homebrew.two_package import HOME, HELPER


def verify(feed, output):
    index = feed / 'components/apps.json'
    cards = json.loads((index if index.exists() else feed / 'apps.json').read_bytes())['packages']
    assert [card['id'] for card in cards] == [HOME, HELPER]
    migration = json.loads((feed / 'migration/apps.json').read_bytes())['packages']
    assert [card['id'] for card in migration] == ['com.gathin.tvhome']
    for card in cards:
        folder = feed / card['manifestUrl'].split('/')[-2]
        manifest = json.loads((folder / 'manifest.json').read_bytes())
        raw = (folder / package.safe_name(manifest['ipkUrl'].split('/')[-1])).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == folder.name == manifest['ipkHash']['sha256']
        assert manifest['rootRequired'] is False
        app = card['id']
        files = package.data_files(raw)
        prefix = 'usr/palm/applications/' + app + '/'
        assert {k.split('/')[3] for k in files if k.startswith('usr/palm/applications/')} == {app}
        info = json.loads(files[prefix + 'appinfo.json'])
        assert info['cytvTwoPackage'] and info['version'] == manifest['version']
        if app == HOME:
            assert prefix + 'ribbon-companion/manifest.json' not in files
            assets = json.loads(files[prefix + 'host-assets.js'].decode().split(' = ', 1)[1].rstrip(';\n'))
            assert len(assets) == 6
            assert all(path.startswith('../../') and prefix + package.safe_name(path[6:]) in files
                       for path in assets.values())
            for key, data in files.items():
                if key.startswith(prefix):
                    path = output / package.safe_name(key[len(prefix):])
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
        else:
            assert prefix + 'legacy-guard.js' in files
            assert any(k.startswith('usr/palm/services/' + HELPER + '.service/') for k in files)
            assert b'com.local.nativehome' not in files[prefix + 'relay']
            for name in ['relay', 'detach', 'resume', 'pair-screen']:
                assert files[prefix + name].startswith(b'\x7fELF')
        print(app, info['version'], folder.name)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as name:
        verify(Path(sys.argv[1]), Path(name))
        subprocess.run(['node', 'homebrew/tests/two-package.cjs', name], check=True)
