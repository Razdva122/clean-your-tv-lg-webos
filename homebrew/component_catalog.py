"""Write a stock Homebrew Channel catalog from the exact desktop No-root IPKs."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from cytv import package
from homebrew.build import (NO_ROOT_GRAPHICS, desktop_components, desktop_component_hashes,
                            verify_no_root_control)

SOURCE = 'https://github.com/Razdva122/clean-your-tv-lg-webos'


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()


def add_catalog_card(stage, base, raw, info, icon, total, architecture, description, *, root_required=False):
    app = info['id']
    digest = hashlib.sha256(raw).hexdigest()
    filename = f"{app}_{info['version']}_{architecture}.ipk"
    asset = f'{base}/{digest}'
    title = info['title']
    card = {'id': app, 'title': title, 'shortDescription': description,
            'iconUri': asset + '/icon.png', 'manifestUrl': asset + '/manifest.json'}
    manifest = {'id': app, 'title': title, 'version': info['version'], 'type': info['type'],
                'appDescription': description, 'rootRequired': root_required, 'sourceUrl': SOURCE,
                'iconUri': card['iconUri'], 'ipkUrl': asset + '/' + filename,
                'ipkHash': {'sha256': digest}, 'ipkSize': len(raw), 'installedSize': total}
    folder = stage / digest
    folder.mkdir(parents=True)
    (folder / filename).write_bytes(raw)
    (folder / 'icon.png').write_bytes(icon)
    (folder / 'manifest.json').write_bytes(encode(manifest))
    return card


def write_catalog(output, base, entries):
    base = base.rstrip('/')
    uri = urlsplit(base)
    if (uri.scheme not in ('http', 'https') or not uri.hostname or uri.username is not None
            or uri.password is not None or uri.query or uri.fragment):
        raise ValueError('Expected an HTTP(S) base URL')
    if output.exists():
        raise ValueError('Select a new private feed directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / 'feed'
        cards = [add_catalog_card(stage, base, *entry) for entry in entries]
        (stage / 'apps.json').write_bytes(encode({'packages': cards}))
        stage.rename(output)


def desktop_entries(desktop, resolution):
    components = desktop_components(desktop)
    desktop_component_hashes(components)
    manifest = json.loads(components['payload.json'])
    for name, app, version, architecture in (
        (NO_ROOT_GRAPHICS[resolution]['launcher'], 'com.gathin.tvhome', manifest['home_version'], 'all'),
        ('helper.ipk', 'com.local.nativehome', manifest['helper_version'], 'arm'),
        (package.SCREENSAVER_IPK, package.SCREENSAVER_APP, manifest['screensaver_version'], 'all'),
    ):
        raw = components[name]
        verify_no_root_control(raw, app, version, architecture)
        files = package.data_files(raw)
        prefix = 'usr/palm/applications/' + app + '/'
        info = json.loads(files[prefix + 'appinfo.json'])
        if info['id'] != app or info['version'] != version:
            raise ValueError('Desktop application identity mismatch: ' + name)
        if app == 'com.gathin.tvhome' and info.get('resolution') != resolution:
            raise ValueError('Desktop Home resolution mismatch')
        icon = files[prefix + package.safe_name(info['icon'])]
        yield raw, info, icon, sum(map(len, files.values())), architecture, 'Desktop No-root component for installation parity checks.'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--desktop-payload', type=Path, required=True)
    parser.add_argument('--resolution', choices=sorted(NO_ROOT_GRAPHICS), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', required=True)
    args = parser.parse_args()
    write_catalog(args.output, args.base_url, desktop_entries(args.desktop_payload, args.resolution))
