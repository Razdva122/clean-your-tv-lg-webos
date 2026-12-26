"""Verify a private pair feed, then exercise the actual unpersonalized Home in Chromium."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from cytv import package
from homebrew.two_package import HOME, HELPER


def check_permissions(files, app, info):
    """Keep the standalone apps and their services within the reviewed ACGs."""
    if app == HOME:
        groups = {'application.launcher', 'activity.operation', 'network.query', 'application.query'}
        service = HOME + '.renewal'
        service_groups = {'activity.operation'}
    else:
        groups = {'application.launcher', 'activity.operation', 'activity.query',
                  'database.operation', 'securitykey.operation'}
        service = HELPER + '.service'
        service_groups = {'activity.operation', 'application.launcher'}
    assert set(info['requiredACG']) == groups, app
    package_info = json.loads(files[f'usr/palm/packages/{app}/packageinfo.json'])
    assert package_info['id'] == package_info['app'] == app and package_info['version'] == info['version']
    assert package_info['services'] == [service]
    service_info = json.loads(files[f'usr/palm/services/{service}/package.json'])
    assert service_info['name'] == service and service_info['version'] == info['version']
    assert {k.split('/')[3] for k in files if k.startswith('usr/palm/services/')} == {service}
    definitions = json.loads(files[f'usr/palm/services/{service}/services.json'])
    assert definitions['id'] == service and definitions['services'] == [{'name': service}]
    assert set(definitions['requiredACG']) == service_groups, service


def verify(feed, output):
    index = feed / 'components/apps.json'
    cards = json.loads((index if index.exists() else feed / 'apps.json').read_bytes())['packages']
    assert [card['id'] for card in cards] == [HOME, HELPER]
    assert not (feed / 'migration').exists()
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
        check_permissions(files, app, info)
        if app == HOME:
            assert prefix + 'layout-transfer.js' not in files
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
