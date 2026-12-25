"""Private Homebrew No-root feed. The desktop and managed installers keep their own contracts."""
import argparse
import json
from pathlib import Path
import runpy
import tempfile

from cytv import package
from homebrew.component_catalog import NO_ROOT_GRAPHICS, verify_no_root_control, write_catalog

ROOT = Path(__file__).resolve().parents[1]
from homebrew.pair_identity import HOME, HELPER, OLD_HOME, native_tree, standalone


def entry(raw, app, version, architecture, title, description):
    verify_no_root_control(raw, app, version, architecture)
    files = package.data_files(raw)
    prefix = 'usr/palm/applications/' + app + '/'
    info = json.loads(files[prefix + 'appinfo.json'])
    if (info['id'], info['version'], info.get('cytvTwoPackage')) != (app, version, True):
        raise ValueError('Unexpected two-package identity')
    icon = files[prefix + package.safe_name(info['icon'])]
    return raw, dict(info, title=title), icon, sum(map(len, files.values())), architecture, description


def build(resolution):
    api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    app, service = api['helper_sources']()
    helper_version = '0.11.21'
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
        b"  require('./legacy-guard').run(function () { require('./open-pair-screen')(root, params.nativeHomeLanguage); });")
    app['legacy-guard.js'] = (ROOT / 'homebrew/legacy-guard.js').read_bytes()
    work = ROOT / 'build'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        helper = api['compile_no_root_helper'](app, service, work, Path(scratch), source_root=native_tree(Path(scratch)))
    helper = standalone(helper, HELPER, helper_version)
    launcher, renewal = api['no_root_home_sources']()
    home_version = '1.27.7'
    app, _ = api['no_root_web_apps'](launcher, resolution, version=home_version)
    info = json.loads(app['appinfo.json'])
    info['requiredACG'].append('application.query')
    app['appinfo.json'] = json.dumps(dict(info, cytvTwoPackage=True)).encode()
    app['screensaver-host.js'] = (ROOT / 'homebrew/screensaver-host.js').read_bytes()
    app['index.html'] = api['replace_home_source'](app['index.html'], b'<script src="no-root-window.js"></script>',
        b'<script src="host-assets.js"></script><script src="screensaver-host.js"></script>'
        b'<script src="no-root-window.js"></script>')
    renewal['package.json'] = json.dumps(dict(json.loads(renewal['package.json']), version=home_version)).encode()
    app['layout-transfer.js'] = (ROOT / 'homebrew/layout-transfer.js').read_bytes()
    app['index.html'] = api['replace_home_source'](app['index.html'], b'<body data-home-presentation="closed">',
        b'<body data-home-presentation="closed"><script src="layout-transfer.js"></script>')
    exporter = dict(app)
    exporter['layout-transfer.js'] = b'window.CYTVLegacyExport = true;\n' + app['layout-transfer.js']
    legacy = api['pack_app'](exporter, renewal)
    app['helper-control.js'] = app['helper-control.js'].replace(b'2. Home Helper', b'2. CYTV Helper')
    home = standalone(api['pack_app'](app, renewal), HOME, home_version)
    return entry(legacy, OLD_HOME, home_version, 'all', 'CYTV Layout Transfer',
                 'Update the previous standalone Home only. Launch it once to copy your layout.'), [
        entry(home, HOME, home_version, 'all', '1. CYTV Home', 'Install Home, then install and open 2. CYTV Helper.'),
        entry(helper, HELPER, helper_version, 'arm', '2. CYTV Helper', 'First install: open Helper and approve LG pairing. Updating Helper: fully restart the TV to load the new version.'),
    ]


def write_setup(output, base, entries, resolution):
    catalog = runpy.run_path(str(ROOT / 'single-home/build.py'))
    catalog['write_catalog'](output, base, entries, setup_version='0.2.13',
                             resolution=resolution, pair_setup=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resolution', choices=sorted(NO_ROOT_GRAPHICS), default='1920x1080')
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    legacy, entries = build(args.resolution)
    write_setup(args.output, args.base_url, entries, args.resolution)
    write_catalog(args.output / 'migration', args.base_url.rstrip('/') + '/migration', [legacy])
