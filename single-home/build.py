#!/usr/bin/env python3
"""Build the isolated one-tile pilot or a private Homebrew feed for its exact IPK."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cytv import package
from homebrew.build import NO_ROOT_GRAPHICS, installer_ipk, ipk_control_lines
from homebrew.component_catalog import add_catalog_card, desktop_entries, encode, setup_script

APP = 'io.github.razdva122.cytvhomepilot'
SERVICE = APP + '.service'
SETUP_APP = 'io.github.razdva122.cytvdesktopsetup'
# Private QA targets for Keymanager3 and getAppLoadStatus respectively.
CARD_RELEASES = {APP: '>=9.0', SETUP_APP: '>=4.0'}

def version_number(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', value):
        raise ValueError('Use a numeric three-part pilot version')
    return value


def inspect(raw):
    files = package.data_files(raw)
    app_dir = f'usr/palm/applications/{APP}/'
    pkg_dir = f'usr/palm/packages/{APP}/'
    svc_dir = f'usr/palm/services/{SERVICE}/'
    if not all(name.startswith((app_dir, pkg_dir, svc_dir)) for name in files):
        raise ValueError('Package contains another application or service')
    app = json.loads(files[app_dir + 'appinfo.json'])
    service = json.loads(files[svc_dir + 'package.json'])
    registration = json.loads(files[svc_dir + 'services.json'])
    metadata = json.loads(files[pkg_dir + 'packageinfo.json'])
    version = version_number(app['version'])
    control = dict(line.split(': ', 1) for line in ipk_control_lines(raw) if ': ' in line)
    if (app['id'] != APP or app['type'] != 'web' or app.get('visible') is False
            or (service['name'], service['version']) != (SERVICE, version)
            or registration['id'] != SERVICE or [s['name'] for s in registration['services']] != [SERVICE]
            or metadata != {'id': APP, 'version': version, 'app': APP, 'services': [SERVICE]}
            or (control['Package'], control['Version'], control['Architecture']) != (APP, version, 'all')):
        raise ValueError('Mismatched pilot identity, version or service registration')
    for directory, name in ((app_dir, app['main']), (svc_dir, service['main'])):
        if not files[directory + package.safe_name(name)]:
            raise ValueError('Empty entry point')
    return app, files[app_dir + package.safe_name(app['icon'])], sum(map(len, files.values()))


# These integrations depend on the other editions' services. The pilot ships
# the product rendering and editing code and provides its own settings host.
OTHER_EDITION_ASSETS = {
    'native-bootstrap.js', 'helper-control.js', 'install-settings.js',
    'no-root-profile-request.js', 'no-root-window.js', 'home-presentation.js',
    'input-sources.js', 'input-preview.js', 'browser-profile.js',
    'theme-receiver.js', 'wallpaper-media-cache.js', 'release-notes.js',
    'system-updates.js', 'update-panel.js', 'screensaver-settings.css',
    'screensaver-config.js', 'screensaver-idle.js', 'screensaver-personal.js',
    'screensaver-settings.js', 'weather-transport.js',
}


def product_app(sources):
    app = {name: data for name, data in sources('launcher').items()
           if name not in OTHER_EDITION_ASSETS and not name.startswith('icons/')}
    setup = sources('single-home/app')
    pilot = json.loads(setup.pop('appinfo.json'))
    product = json.loads(app['appinfo.json'])
    pilot['themeEngineVersion'] = product.get('themeEngineVersion', product['version'])
    pilot['requiredACG'] = sorted(set(product['requiredACG']) | set(pilot['requiredACG']))
    product.pop('systemUpdateProtocol', None)
    app['appinfo.json'] = encode({**product, **pilot, 'icon': product['icon'], 'largeIcon': product['largeIcon']})
    app.update({'setup/' + name: data for name, data in setup.items()})
    app['apps.js'] = b'window.TV_APPS = {apps: [], inputs: []};\n'
    adapter = ROOT / 'single-home/launcher'
    # Keep the desktop Home archive identical to its released version. Only the
    # separately identified pilot needs its library migration and UI hooks.
    modified = ('app-library.js', 'app.js', 'theme-panel.js', 'wallpaper-panel.js', 'weather.js')
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        for name in modified:
            (stage / name).write_bytes(app[name])
        subprocess.run(['git', 'apply', str(adapter / 'pilot.patch')], cwd=stage, check=True)
        app.update({name: (stage / name).read_bytes() for name in modified})
    app['profile-bootstrap.js'] = (adapter / 'profile-bootstrap.js').read_bytes()
    app['renewal-panel.js'] = (adapter / 'settings.js').read_bytes()
    # Keep the product markup and load order verbatim for the included modules.
    def include(match):
        return b'' if match[1].decode() in OTHER_EDITION_ASSETS else match[0]
    app['index.html'] = re.sub(rb'<script src="([^"]+)"></script>', include, app['index.html'])
    app['index.html'] = re.sub(rb'<link rel="stylesheet" href="([^"]+)"\s*/>', include, app['index.html'])
    return app


def build(output, version):
    build_tools = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    sources = build_tools['tracked_files']
    app = product_app(sources)
    service = sources('single-home/service')
    service['storage.js'] = (ROOT / 'native/app/pair-store.js').read_bytes()
    service['pairing.js'] = (ROOT / 'native/app/pair-local.js').read_bytes()
    service.update({'vendor/' + name: data for name, data in sources('native/app/vendor').items()})
    service['app-inventory.js'] = (ROOT / 'native/service/app-inventory.js').read_bytes()
    service['websocket.js'] = (ROOT / 'native/app/websocket.js').read_bytes()
    info = json.loads(app['appinfo.json'])
    version = version_number(version or info['version'])
    app['appinfo.json'] = encode(dict(info, version=version))
    service['package.json'] = encode(dict(json.loads(service['package.json']), version=version))
    raw = build_tools['pack_app'](app, service)
    inspect(raw)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as stream:
        stream.write(raw)
    print(f'{output.name}  {len(raw)} bytes  SHA-256 {hashlib.sha256(raw).hexdigest()}')


def write_catalog(output, base, entries, *, setup_version=None, resolution=None, pair_setup=False, clean=False):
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
        from homebrew.pair_identity import HOME, HELPER
        from cytv.package_identity import ROOT_CONFLICTS
        if clean:
            from homebrew.pair_identity import CLEAN_HOME as HOME, CLEAN_HELPER as HELPER, CLEAN_WEBOS
            if not pair_setup:
                raise ValueError('Clean Setup requires standalone pair')
        expected = [HOME, HELPER]
        if clean and len(cards) == 3:
            from cytv.package_identity import HOME_OVERLAY
            expected.insert(1, HOME_OVERLAY)
            for raw, meta, *_ in entries:
                prefix = 'usr/palm/applications/' + meta['id'] + '/'
                files = package.data_files(raw)
                info = json.loads(files[prefix + 'appinfo.json'])
                if (type(info.get('cytvTripleOTA')) is not int or info['cytvTripleOTA'] != 1
                        or type(info.get('cytvSplitOverlay')) is not int or info['cytvSplitOverlay'] != 1
                        or 'cytvPairOTA' in info or info['id'] != meta['id']
                        or (info['id'] != HELPER and (info['resolution'] != resolution
                            or files[prefix + 'apps.js'] != b'window.TV_APPS = {apps:[],inputs:[]};\n'))):
                    raise ValueError('Unverified public split component')
        if pair_setup and (not setup_version or [c['id'] for c in cards] != expected):
            raise ValueError('Pair Setup needs exactly Home followed by Home Helper')
        if clean:
            for card in cards:
                card['requirements'] = {'webosRelease': CLEAN_WEBOS}
        if setup_version is not None:
            components = stage / 'components'
            components.mkdir()
            (components / 'apps.json').write_bytes(encode({'packages': cards}))
            entry = desktop_setup_entry(stage, base, cards, setup_version, resolution, pair_setup=pair_setup, clean=clean)
            cards = [add_catalog_card(stage, base, *entry)]
        for card in cards:
            if clean:
                card['requirements'] = {'webosRelease': CLEAN_WEBOS}
            elif card['id'] in CARD_RELEASES:
                card['requirements'] = {'webosRelease': '>=9.0' if pair_setup else CARD_RELEASES[card['id']]}
        (stage / 'apps.json').write_bytes(encode({'packages': cards}))
        stage.rename(output)


def catalog(ipk, output, base):
    raw = ipk.read_bytes()
    write_catalog(output, base, [(raw, *inspect(raw), 'all', 'Private Home pilot. TV pairing requires Keymanager3 (webOS TV 24 or later).')])


def desktop_setup_entry(stage, base, cards, version, resolution, *, pair_setup=False, clean=False):
    from homebrew.pair_identity import CLEAN_SETUP
    app = CLEAN_SETUP if clean else SETUP_APP
    info = {'id': app, 'version': version_number(version), 'type': 'web', 'main': 'index.html',
            'title': 'CYTV No-root Setup' if pair_setup else 'Clean Your TV Setup', 'vendor': 'Clean Your TV', 'icon': 'icon.png',
            'resolution': resolution, 'requiredACG': ['application.query', 'application.launcher']}
    components = []
    for card in cards:
        path = card['manifestUrl'][len(base) + 1:]
        manifest = json.loads((stage / path).read_bytes())
        components.append({'id': manifest['id'], 'title': manifest['title'], 'version': manifest['version']})
    if pair_setup:
        info['handlesRelaunch'] = True
    source = ROOT / 'single-home'
    assets = {name: (source / 'desktop-setup' / name).read_bytes()
              for name in ('index.html', 'ui.js')}
    for name in ('style.css', 'icon.png'):
        assets[name] = (source / 'app' / name).read_bytes()
    assets['style.css'] += b'\n' + (source / 'desktop-setup/style.css').read_bytes()
    assets['components.js'] = setup_script(base, components, pair_setup=pair_setup,
                                           short=clean and base == 'https://cytv.click',
                                           resolution=resolution if clean and len(cards) == 3 else None)
    from scripts.tv_web_build import compile_web
    if pair_setup:
        assets['icon.png'] = (ROOT / 'assets/icons/setup-no-root.png').read_bytes()
        assets['index.html'] = assets['index.html'].replace(b'<title>Clean Your TV</title>', b'<title>CYTV No-root Setup</title>')
    if clean:
        from homebrew.pair_identity import HOME, HELPER
        from cytv.package_identity import ROOT_CONFLICTS
        if len(components) == 3:
            from cytv.package_identity import HOME_OVERLAY
            ROOT_CONFLICTS = tuple(k for k in ROOT_CONFLICTS if k != HOME_OVERLAY)
        # Treat previous standalone apps as conflicts, never read their data.
        anchor = b"          'com.gathin.tvhome.ribbon',"
        if assets['ui.js'].count(anchor) != 1:
            raise ValueError('Setup owner list changed')
        assets['ui.js'] = assets['ui.js'].replace(anchor, b','.join(encode(app_id).strip() for app_id in (HOME, HELPER, *ROOT_CONFLICTS)) + b',' + anchor)
    assets = compile_web(assets)
    assets['appinfo.json'] = encode(info)
    files = {'usr/palm/applications/' + app + '/' + name: data for name, data in assets.items()}
    files['usr/palm/packages/' + app + '/packageinfo.json'] = encode({'id': app, 'version': version, 'app': app})
    raw = installer_ipk(version, files, app_id=app) if pair_setup else package.ipk(app, version, files)
    if package.data_files(raw) != files:
        raise ValueError('Desktop setup package readback differs')
    description = ('Install CYTV Home and CYTV Helper using Developer Mode and Homebrew Channel.'
                   if pair_setup else 'Open the desktop component catalog in Homebrew Channel and set up Helper.')
    if clean:
        packages = 'Home, Overlay and Helper' if len(cards) == 3 else 'Home and Helper'
        description = 'Install ' + packages + ' through Homebrew Channel, then approve LG pairing.'
    return raw, info, assets['icon.png'], sum(map(len, files.values())), 'all', description


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    pack = commands.add_parser('build')
    pack.add_argument('--output', type=Path, required=True)
    pack.add_argument('--version')
    feed = commands.add_parser('catalog')
    feed.add_argument('--ipk', type=Path, required=True)
    feed.add_argument('--output', type=Path, required=True)
    feed.add_argument('--base-url', required=True)
    desktop = commands.add_parser('desktop-catalog', help='Create a private feed from unchanged desktop No-root IPKs')
    desktop.add_argument('--setup-version', help='Offer one setup tile with this private version')
    desktop.add_argument('--desktop-payload', type=Path, required=True)
    desktop.add_argument('--resolution', choices=sorted(NO_ROOT_GRAPHICS), required=True)
    desktop.add_argument('--output', type=Path, required=True)
    desktop.add_argument('--base-url', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'build':
            build(args.output, args.version)
        elif args.command == 'desktop-catalog':
            write_catalog(args.output, args.base_url, desktop_entries(args.desktop_payload, args.resolution),
                          setup_version=args.setup_version, resolution=args.resolution)
        else:
            catalog(args.ipk, args.output, args.base_url)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f'Cannot {args.command} pilot: {exc}\n')
