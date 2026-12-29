"""Prepare and stage two Homebrew repositories for the existing GitHub Pages site."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import runpy
import tempfile
from urllib.request import urlopen

from cytv import package
from homebrew import versions
from homebrew.build import APP_ID, APP_PREFIX, installer_files, verify_no_root_control
from homebrew.component_catalog import SOURCE, encode, setup_script
from homebrew.pair_identity import HOME, HELPER

ROOT = Path(__file__).resolve().parents[1]
# Reproduce the exact published Setup bytes. stage() rewrites public links only.
BASE = 'https://razdva122.github.io/clean-your-tv-lg-webos/homebrew'
SETUP = 'io.github.razdva122.cytvdesktopsetup'
RELEASES = SOURCE + '/releases/download/'
CATALOG = ROOT / 'homebrew/catalog'
SUMMARIES = {
    APP_ID: 'For rooted TVs. Install Clean Your TV and configure the Home button.',
    SETUP: 'For TVs without root. Install Home and Helper through Homebrew Channel.',
    HOME: 'Install CYTV Home first, then return to CYTV No-root Setup.',
    HELPER: 'Install after CYTV Home. Open Helper to approve LG pairing.',
}
ROUTES = {
    'installers': [(APP_ID, 'root', 'CYTV Root Setup'), (SETUP, 'no-root', 'CYTV No-root Setup')],
    'components': [(HOME, 'home', '1. CYTV Home'), (HELPER, 'helper', '2. CYTV Helper')],
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_versions(actual, *, setup_version=versions.NO_ROOT_SETUP):
    expected = {APP_ID: versions.ROOT_SETUP, SETUP: setup_version,
                HOME: versions.HOME, HELPER: versions.HELPER}
    require(actual == expected and '0.0.0' not in actual.values(),
            f'Homebrew candidate version mismatch: expected {expected}, got {actual}')


def card_description(app):
    # HBC 0.8.0 clips the first line of bare text with a negative top margin.
    return '<p>' + html.escape(SUMMARIES[app]) + '</p>'


def read_pair(feed):
    setup, = json.loads((feed / 'apps.json').read_bytes())['packages']
    cards = json.loads((feed / 'components/apps.json').read_bytes())['packages']
    require([setup['id'], *[c['id'] for c in cards]] == [SETUP, HOME, HELPER], 'Unexpected feed layout')
    result = {}
    components = []
    for card in [setup, *cards]:
        app = card['id']
        key = card['manifestUrl'].split('/')[-2]
        require(re.fullmatch('[a-f0-9]{64}', key) and
                card['manifestUrl'] == f'{BASE}/{key}/manifest.json', 'Wrong Pages base or digest')
        folder = feed / key
        meta = json.loads((folder / 'manifest.json').read_bytes())
        version = meta['version']
        require(re.fullmatch(r'\d+\.\d+\.\d+', version) and version != '0.0.0', 'Invalid version')
        arch = 'arm' if app == HELPER else 'all'
        name = f'{app}_{version}_{arch}.ipk'
        raw = (folder / name).read_bytes()
        verify_no_root_control(raw, app, version, arch)
        require(key == digest(raw) == meta['ipkHash']['sha256'] and len(raw) == meta['ipkSize']
                and meta['rootRequired'] is False and meta['id'] == app, 'Wrong No-root package')
        files = package.data_files(raw)
        prefix = 'usr/palm/applications/' + app + '/'
        info = json.loads(files[prefix + 'appinfo.json'])
        expected = {HOME: 'CYTV Home', HELPER: 'CYTV Helper', SETUP: 'CYTV No-root Setup'}
        require(info['id'] == app and info['version'] == version and info['title'] == expected[app]
                and meta['type'] == info['type'] and meta['installedSize'] == sum(map(len, files.values()))
                and meta['sourceUrl'] == SOURCE, 'Unexpected appinfo')
        if app == SETUP:
            script = files[prefix + 'components.js']
            tag = 'homebrew-no-root-' + version
        else:
            require(info.get('cytvTwoPackage') is True, 'Expected standalone component')
            components.append({key: meta[key] for key in ('id', 'title', 'version')})
        meta['ipkUrl'] = RELEASES + tag + '/' + name
        result[app] = (meta, files[prefix + info['icon']])
    require(script == setup_script(BASE, components, pair_setup=True), 'Setup component catalog mismatch')
    return result


def generate(root, feed, accepted=False, *, setup_version=versions.NO_ROOT_SETUP):
    gate = runpy.run_path(str(ROOT / 'scripts/homebrew-manifest.py'))
    manifest = (root / gate['MANIFEST_NAME']).read_bytes()
    ipk, = root.glob(APP_ID + '_*_all.ipk')
    raw = ipk.read_bytes()
    if accepted:
        approval = json.loads((ROOT / 'homebrew/release.json').read_bytes())
        gate['verify_accepted'](raw, manifest, approval)
        checks = fetch(RELEASES + approval['release'] + '/SHA256SUMS', 1024 * 1024)
        sums = {name: key for key, name in (line.split('  ', 1) for line in checks.decode().splitlines())}
        meta = gate['verify_publication'](raw, manifest, approval, sums)
        require(fetch(RELEASES + approval['release'] + '/homebrew-manifest.json', len(manifest)) == manifest,
                'Root manifest not published')
    else:
        meta = gate['verify_manifest'](raw, json.loads(manifest))
    require(meta['ipkUrl'].endswith('/' + ipk.name), 'Wrong Root filename')
    items = read_pair(feed)
    items[APP_ID] = (meta, installer_files(raw)[APP_PREFIX + 'icon.png'])
    check_versions({app: data['version'] for app, (data, _) in items.items()}, setup_version=setup_version)
    output = {}
    for route, apps in ROUTES.items():
        cards = []
        for app, slug, title in apps:
            data, icon = items[app]
            require(data['title'] == title, 'Unexpected title for ' + app)
            path = f'{route}/{slug}'
            if route == 'installers':
                require(icon == (ROOT / f'assets/icons/setup-{slug}.png').read_bytes(), 'Unexpected badge')
            if app != APP_ID:
                data['iconUri'] = BASE + '/' + path + '.png'
            output[path + '.png'] = icon
            output[path + '.json'] = encode(data)
            cards.append({'id': app, 'title': title, 'iconUri': BASE + '/' + path + '.png',
                          'manifestUrl': BASE + '/' + path + '.json',
                          'shortDescription': card_description(app),
                          'requirements': {'webosRelease': '>=5.0' if app == APP_ID else '>=9.0'}})
            if accepted:
                verify_download(data)
        output[route + '/apps.json'] = encode({'packages': cards})
    return output


def fetch(url, size):
    with urlopen(url, timeout=90) as response:
        require(response.geturl().startswith('https://'), 'Expected HTTPS')
        return response.read(size + 1)


def verify_download(meta):
    require(meta['ipkUrl'].startswith(RELEASES), 'Unexpected release host')
    data = fetch(meta['ipkUrl'], meta['ipkSize'])
    require(len(data) == meta['ipkSize'] and digest(data) == meta['ipkHash']['sha256'],
            'Published package mismatch: ' + meta['id'])


def write(target, files):
    require(not target.exists(), 'Choose a new output directory')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / 'homebrew'
        for name, data in files.items():
            dest = stage / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        stage.rename(target)


def hashes(files):
    return {name: digest(raw) for name, raw in files.items()}


def approved(files, approval):
    for key in ('human_review', 'hardware_acceptance'):
        require(isinstance(approval.get(key), str) and approval[key].strip(), 'Missing ' + key)
    require(approval.get('sha256') == hashes(files), 'Unreviewed catalog bytes')


def stage(site, catalog=CATALOG):
    source = catalog / 'published'
    record = catalog / 'pages-approval.json'
    if not source.exists() and not record.exists():
        print('No accepted Homebrew catalog yet')
        return
    files = {}
    for route, apps in ROUTES.items():
        for name in ['apps.json', *[slug + ext for _, slug, _ in apps for ext in ('.json', '.png')]]:
            path = route + '/' + name
            files[path] = (source / path).read_bytes()
    approved(files, json.loads(record.read_bytes()))
    # Keep the original release and signed downloads immutable. Only the
    # dedicated site copies of the catalog URLs use the shorter paths.
    routes = {'homebrew': {}}
    for route, short in (('installers', 'get'), ('components', 'ipk')):
        contents = {}
        index = json.loads(files[route + '/apps.json'])
        by_id = {card['id']: card for card in index['packages']}
        require(list(by_id) == [app for app, _, _ in ROUTES[route]]
                and len(by_id) == len(index['packages']), 'Unexpected catalog entries')
        for app, slug, _ in ROUTES[route]:
            card = by_id[app]
            manifest = json.loads(files[f'{route}/{slug}.json'])
            require(manifest['id'] == app, 'Wrong manifest ID')
            url = f'https://cytv.click/{short}/{slug}'
            card['iconUri'] = manifest['iconUri'] = url + '.png'
            card['manifestUrl'] = url + '.json'
            contents[slug + '.png'] = files[f'{route}/{slug}.png']
            contents[slug + '.json'] = encode(manifest)
        contents['apps.json'] = encode(index)
        routes[short] = contents
        routes['homebrew'].update({route + '/' + name: raw for name, raw in contents.items()})
    for route in routes:
        target = site / route
        require(not target.exists() and not target.is_symlink(), f'Site route already exists: {route}')
    for route, contents in routes.items():
        write(site / route, contents)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    sub.add_parser('stage').add_argument('site', type=Path)
    for mode in ('prepare', 'verify'):
        command = sub.add_parser(mode)
        command.add_argument('--root', type=Path, required=True)
        command.add_argument('--feed', type=Path, required=True)
        command.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.mode == 'stage':
        stage(args.site)
        return
    files = generate(args.root, args.feed, args.mode == 'verify')
    if args.mode == 'prepare':
        write(args.output, files)
        print(encode({'hardware_acceptance': '', 'human_review': '', 'sha256': hashes(files)}).decode())
    else:
        approved(files, json.loads((CATALOG / 'pages-approval.json').read_bytes()))
        write(args.output, files)


if __name__ == '__main__':
    main()
