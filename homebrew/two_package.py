"""Build the shared No-root pair and reproduce the previous standalone feed."""
import argparse
import json
from pathlib import Path
import runpy
import tempfile

from cytv import package, package_identity as unified
from homebrew import versions
from homebrew.component_catalog import NO_ROOT_GRAPHICS, verify_no_root_control

from homebrew.pair_identity import HOME, HELPER, native_tree, standalone

ROOT = Path(__file__).resolve().parents[1]


def entry(raw, app, version, architecture, title, description):
    verify_no_root_control(raw, app, version, architecture)
    files = package.data_files(raw)
    prefix = 'usr/palm/applications/' + app + '/'
    info = json.loads(files[prefix + 'appinfo.json'])
    if (info['id'], info['version'], info.get('cytvTwoPackage')) != (app, version, True):
        raise ValueError('Unexpected two-package identity')
    icon = files[prefix + package.safe_name(info['icon'])]
    return raw, dict(info, title=title), icon, sum(map(len, files.values())), architecture, description


def _build_helper(api, clean, *, split=False, public_split=False):
    helper_id = unified.HELPER if clean else HELPER
    app, service = api['helper_sources']()
    helper_version = unified.HELPER_VERSION if clean else versions.HELPER
    app['startup-input.js'] = (ROOT / 'homebrew/startup-input.js').read_bytes()
    for files, key in ((app, 'appinfo.json'), (service, 'package.json')):
        meta = json.loads(files[key])
        meta['version'] = helper_version
        if files is app:
            meta['cytvTwoPackage'] = True
        files[key] = json.dumps(meta).encode()
    for name in ('native.js', 'helper-entry.js', 'open-pair-screen.js'):
        app[name] = api['replace_home_source'](app[name], b"'use strict';\n",
            b"'use strict';\nvar CYTV_TWO_PACKAGE = true;\n")
    app['helper-entry.js'] = api['replace_home_source'](app['helper-entry.js'],
        b"  var child = require('child_process').spawn(",
        b"  require('./legacy-guard').run(function () {\n  var child = require('child_process').spawn(")
    app['helper-entry.js'] = api['replace_home_source'](app['helper-entry.js'],
        b'  child.unref();', b'  child.unref();\n  });')
    app['helper-entry.js'] = api['replace_home_source'](app['helper-entry.js'],
        b"  require('./open-pair-screen')(root, params.nativeHomeLanguage);",
        b"  require('./legacy-guard').run(function () { require('./open-pair-screen')(root, params.nativeHomeLanguage); }, params.nativeHomeLanguage === 'ru' ? 'ru' : 'en');")
    app['legacy-guard.js'] = (ROOT / 'homebrew/legacy-guard.js').read_bytes()
    if clean:
        # Only the standalone click.cytv Helper may select the local store.
        app['file-pair.js'] = (ROOT / 'homebrew/transition/file-pair.js').read_bytes()
        app['state-permissions.js'] += b'\n' + (ROOT / 'homebrew/transition/file-state.js').read_bytes()
        app['tv-enrollment.js'] = api['replace_home_source'](app['tv-enrollment.js'],
            b"require('./pair-store')(bus, true)", b"require('./file-pair')(bus, root)")
        app['pair-store.js'] = api['replace_home_source'](app['pair-store.js'],
            b'reason.platformCode = number;', b'''reason.platformCode = number;
            reason.missingKeymanager = base === KM && method === 'generateKey' &&
              result && result.returnValue === false && number === -1 &&
              (result.errorText === 'Service does not exist: com.webos.service.keymanager3' ||
               result.errorText === 'Service does not exist: com.webos.service.keymanager3.');''')
        app['external-stop.js'] = (ROOT / 'homebrew/transition/external-stop.js').read_bytes()
        app['disable-boot.js'] = (ROOT / 'homebrew/transition/disable-boot.js').read_bytes()
        app['native.js'] = api['replace_home_source'](app['native.js'], b"""  try {
    service.call(
      'luna://com.local.nativehome.service/disable',
      {},
      function (m) {
        log({
          event: 'boot-start-disabled',
          result: !!(m && m.payload && m.payload.returnValue)
        });
        settle();
      }
    );
  } catch (e) {
    settle();
  }""",
            b"  require('./disable-boot')(service, log, settle);")
        service['service.js'] = api['replace_home_source'](service['service.js'], b"""    call(
      'luna://com.palm.activitymanager/cancel',
      { activityName: name },
      function (r) {
        m.respond({ returnValue: true, cancel: r });
      }
    );""",
            b"    m.respond({ returnValue: true });")
        # Run before afterBootOff drains callbacks and releases the singleton.
        anchor = b'  if (decision.block && generationCurrent()) block(!terminalUI);'
        app['native.js'] = api['replace_home_source'](app['native.js'], anchor,
            anchor + b"\n  if (!bootOff) require('./external-stop')(storage, data, startGeneration, startupInput, disableBoot);")
        app['legacy-guard.js'] += b'\n' + (ROOT / 'homebrew/transition/peer-guard.js').read_bytes()
    if public_split:
        if not split:
            raise ValueError('Public Helper requires split packaging')
        meta = json.loads(app['appinfo.json'])
        meta['cytvTripleOTA'] = 1
        app['appinfo.json'] = json.dumps(meta).encode()
    if split:
        if not clean:
            raise ValueError('Split Helper requires current identity')
        from homebrew.split_no_root import configure_helper
        configure_helper(app)
    work = ROOT / 'build'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        helper = api['compile_no_root_helper'](app, service, work, Path(scratch), source_root=native_tree(Path(scratch), clean))
    return standalone(helper, helper_id, helper_version, split=split)


def _build_home(api, resolution, clean, *, split_inventory=None, public_split=False):
    if public_split and split_inventory is not None:
        raise ValueError('Personalized input is not eligible for public distribution')
    split = public_split or split_inventory is not None
    home_id = unified.HOME if clean else HOME
    launcher, renewal = api['no_root_home_sources']()
    if clean:
        # Standalone Home has no Home-only updater. Do not authorize the
        # retired service to pause the new renewal controller.
        renewal['service.js'] = api['replace_home_source'](renewal['service.js'],
            b"raw.senderServiceName() === 'com.cleanyourtv.updater.service'", b"false")
    home_version = unified.HOME_VERSION if clean else versions.HOME
    if split:
        if not clean:
            raise ValueError('Split Home requires current identity')
        from homebrew.split_no_root import configure_home
        app = configure_home(api, launcher, renewal, resolution, home_version, split_inventory)
    else:
        app, _ = api['no_root_web_apps'](launcher, resolution, version=home_version)
        if clean:
            # The shared pair never shipped a separate Ribbon application.
            for marker in ('no-root-entry.js', 'ribbon-card.js'):
                if app.pop(marker) != b'void 0;\n':
                    raise ValueError('Unexpected active Ribbon entry')
    if clean:
        # Only the shared System Updater may restore a browser transaction.
        app['no-root-profile-request.js'] = b'window.CYTVStandalonePair = true;\n'
        for before, after in (
            (b'if (window.CYTVProductGeneration === 2 && !systemRestore) return;',
             b'if ((window.CYTVStandalonePair || window.CYTVProductGeneration === 2) && !systemRestore) return;'),
            (b'if (window.CYTVProductGeneration === 2) {',
             b'if (window.CYTVStandalonePair || window.CYTVProductGeneration === 2) {'),
        ):
            app['profile-bootstrap.js'] = api['replace_home_source'](app['profile-bootstrap.js'], before, after)
    info = json.loads(app['appinfo.json'])
    if public_split:
        info['cytvTripleOTA'] = 1
    info['requiredACG'].append('application.query')
    app['appinfo.json'] = json.dumps(dict(info, cytvTwoPackage=True)).encode()
    if not split:
        cold = (ROOT / 'homebrew/cold-launch.js').read_bytes()
        app['index.html'] = api['replace_home_source'](app['index.html'], b'<head>',
            b'<head><script>' + cold + b'</script>')
    app['screensaver-host.js'] = (ROOT / 'homebrew/screensaver-host.js').read_bytes()
    entry = b'<script src="no-root-window.js"></script>' if not split else b'<script src="split-routing.js"></script>'
    app['index.html'] = api['replace_home_source'](app['index.html'], entry,
        b'<script src="host-assets.js"></script><script src="screensaver-host.js"></script>' + entry)
    renewal['package.json'] = json.dumps(dict(json.loads(renewal['package.json']), version=home_version)).encode()
    label = b'2. CYTV Helper' if not split else b'3. CYTV Helper'
    app['helper-control.js'] = app['helper-control.js'].replace(b'2. Home Helper', label)
    return standalone(api['pack_app'](app, renewal), home_id, home_version, split=split)


def build(resolution, *, clean=False):
    api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    if clean:
        home_id, helper_id = unified.HOME, unified.HELPER
        home_version, helper_version = unified.HOME_VERSION, unified.HELPER_VERSION
    else:
        home_id, helper_id = HOME, HELPER
        home_version, helper_version = versions.HOME, versions.HELPER
    helper = _build_helper(api, clean)
    home = _build_home(api, resolution, clean)
    return [
        entry(home, home_id, home_version, 'all', '1. CYTV Home', 'Install Home, then install and open 2. CYTV Helper.'),
        entry(helper, helper_id, helper_version, 'arm', '2. CYTV Helper', 'First install: open Helper and approve LG pairing. Updating Helper: fully restart the TV to load the new version.'),
    ]


def unified_packages():
    """Compile the native Helper once for both Desktop graphics choices."""
    api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    yield 'helper.ipk', _build_helper(api, True)
    for resolution, name in unified.GRAPHICS.items():
        yield name, _build_home(api, resolution, True)


def write_setup(output, base, entries, resolution):
    catalog = runpy.run_path(str(ROOT / 'single-home/build.py'))
    catalog['write_catalog'](output, base, entries, setup_version=versions.NO_ROOT_SETUP,
                             resolution=resolution, pair_setup=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resolution', choices=sorted(NO_ROOT_GRAPHICS), default='1920x1080')
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    entries = build(args.resolution)
    write_setup(args.output, args.base_url, entries, args.resolution)
