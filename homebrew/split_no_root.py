"""Public and private Homebrew Channel builds for No-root Home, Overlay and Helper."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import sys
import subprocess
import tempfile

from cytv import package, package_identity as ids
from homebrew.component_catalog import write_catalog, verify_no_root_control
from homebrew.two_package import ROOT, _build_helper, _build_home, entry

sys.path.insert(0, str(ROOT / 'root-edition'))
from ribbon.split import configure, overlay_files, once


def configure_helper(app):
    app['split-route.js'] = (ROOT / 'homebrew/split-route.js').read_bytes()
    source = once(app['native.js'], b"""        launch(
          'com.gathin.tvhome',
          function (ok, known) {""", b"""        require('./split-route').dispatch(
          reason, storage, renewalChannel, function () {
            return generation === presentation.generation() && child === worker &&
              !visitingLG && !readStop() && !!liveRibbonSession(true);
          }, launch,
          function (ok, known) {""")
    # CARD can also open Overlay before the first physical Home. Include that
    # route in the existing bounded Stop, watchdog and disable cleanup.
    source = once(source, b"""  if (!ribbonSession) return;
  ribbonSession = null;
  if (twoPackage) return;""", b"""  if (ribbonClosing || (!ribbonSession && !require('./split-route').ribbon(storage,renewalChannel))) return;
  ribbonSession = null;""")
    app['native.js'] = source.replace(b'com.gathin.tvhome.ribbon', b'click.cytv.overlay')


def configure_home(api, app, renewal, resolution, version, inventory):
    info = json.loads(app['appinfo.json'])
    info.update(defaultWindowType='card', transparent=False, resolution=resolution,
                version=version, cytvHomeWindow='fullscreen')
    info.pop('splashBackground', None)
    app['appinfo.json'] = json.dumps(info).encode()
    if inventory is not None:
        app['apps.js'] = package.inventory_script(inventory)
    elif app['apps.js'] != b'window.TV_APPS = {apps:[],inputs:[]};\n':
        raise ValueError('Public Home must start with an empty inventory')
    app.pop('no-root-window.js')
    api['configure_profile_prefetch'](app, single_tile=False)
    configure(app, no_root=True)
    renewal['split-route.js'] = (ROOT / 'homebrew/split-route.js').read_bytes()
    renewal['service.js'] += b"""
require('./split-route').register(service, require('./state-permissions'),
  dir + '/home-control', authorizedCaller);
"""
    return app


def companion(home):
    prefix = 'usr/palm/applications/' + ids.HOME + '/'
    assets = {name[len(prefix):]: data for name, data in package.data_files(home).items()
              if name.startswith(prefix)}
    from scripts.tv_web_build import compile_web
    overlay = overlay_files(assets, no_root=True)
    info = json.loads(overlay['appinfo.json'])
    info.pop('cytvHomeWindow')
    info.pop('cytvTwoPackage')
    overlay['appinfo.json'] = json.dumps(info).encode()
    app = info['id']
    if app != ids.HOME_OVERLAY:
        raise ValueError('Unexpected No-root Overlay identity')
    assets = compile_web(overlay)
    payload = {'usr/palm/applications/' + app + '/' + name: raw for name, raw in assets.items()}
    payload['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(
        dict(id=app, app=app, version=info['version'], services=[])).encode()
    raw = package.ipk(app, info['version'], payload, shared_directories=True)
    verify_no_root_control(raw, app, info['version'], 'all')
    return (raw, dict(info, title='2. CYTV Overlay'), assets[info['icon']],
            sum(map(len, payload.values())), 'all', 'Ribbon panel for the matching No-root CARD build.')


def build(inventory, resolution):
    api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    home = _build_home(api, resolution, True, split_inventory=inventory, public_split=inventory is None)
    overlay = companion(home)
    helper = _build_helper(api, True, split=True, public_split=inventory is None)
    return [
        entry(home, ids.HOME, ids.HOME_VERSION, 'all', '1. CYTV Home', 'Install Home, Overlay and Helper before opening Helper.'),
        overlay,
        entry(helper, ids.HELPER, ids.HELPER_VERSION, 'arm', '3. CYTV Helper', 'Open Helper and approve LG pairing.'),
    ]


def unified_packages():
    """Desktop and the Homebrew catalog must use identical standalone archives."""
    api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    yield 'helper.ipk', _build_helper(api, True, split=True, public_split=True)
    for resolution, name in ids.GRAPHICS.items():
        home = _build_home(api, resolution, True, public_split=True)
        yield name, home
        yield ids.OVERLAY_GRAPHICS[resolution], companion(home)[0]


def check(output):
    """Check a locally generated private catalog and exercise its compiled code."""
    with tempfile.TemporaryDirectory() as tmp:
        prefix = Path(tmp) / 'usr/palm'
        ids_in_feed = [c['id'] for c in json.loads((output / 'apps.json').read_bytes())['packages']]
        if ids_in_feed != [ids.HOME, ids.HOME_OVERLAY, ids.HELPER]:
            raise ValueError('Expected No-root Home, Overlay, Helper')
        for app in ids_in_feed:
            ipk, = output.glob('*/' + app + '_*.ipk')
            manifest = json.loads((ipk.parent / 'manifest.json').read_bytes())
            raw = ipk.read_bytes()
            if (manifest['rootRequired'] is not False or manifest['id'] != app
                    or hashlib.sha256(raw).hexdigest() != ipk.parent.name
                    or manifest['ipkHash']['sha256'] != ipk.parent.name):
                raise ValueError('Unexpected Homebrew manifest')
            files = package.data_files(raw)
            info = json.loads(files[f'usr/palm/applications/{app}/appinfo.json'])
            if (info['id'] != app or info.get('cytvSplitOverlay') != 1 or 'cytvPairOTA' in info
                    or app == ids.HOME and info['defaultWindowType'] != 'card'
                    or app == ids.HOME_OVERLAY and (info['defaultWindowType'] != 'overlay'
                        or any(name.startswith('usr/palm/services/') for name in files))):
                raise ValueError('Unexpected No-root window or package generation')
            for name, data in files.items():
                path = Path(tmp) / package.safe_name(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        subprocess.run(['node', 'homebrew/tests/transition.cjs', str(prefix)], check=True)
        subprocess.run(['node', 'homebrew/tests/file-pair.cjs', str(prefix)], check=True)
        dirs = [str(prefix / 'applications' / app) for app in (ids.HOME, ids.HOME_OVERLAY)]
        subprocess.run(['node', 'root-edition/ribbon/check-split.cjs', *dirs, '--no-root'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--resolution', choices=sorted(ids.GRAPHICS), default='1920x1080')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--check', action='store_true', help='Smoke-test the installed web assets with Chrome')
    args = parser.parse_args()
    write_catalog(args.output, args.base_url, build(json.loads(args.inventory.read_text()), args.resolution))
    if args.check:
        check(args.output)
