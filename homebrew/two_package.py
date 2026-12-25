"""Private Homebrew No-root feed. The desktop and managed installers keep their own contracts."""
import argparse
import json
from pathlib import Path
import runpy
import tempfile

from cytv import package
from homebrew.component_catalog import NO_ROOT_GRAPHICS, verify_no_root_control

ROOT = Path(__file__).resolve().parents[1]
HOME = 'com.gathin.tvhome'
HELPER = 'com.local.nativehome'


def entry(raw, app, version, architecture, title, description):
    verify_no_root_control(raw, app, version, architecture)
    files = package.data_files(raw)
    prefix = 'usr/palm/applications/' + app + '/'
    info = json.loads(files[prefix + 'appinfo.json'])
    if (info['id'], info['version'], info.get('cytvTwoPackage')) != (app, version, True):
        raise ValueError('Unexpected two-package identity')
    icon = files[prefix + package.safe_name(info['icon'])]
    return raw, dict(info, title=title), icon, sum(map(len, files.values())), architecture, description


def build(resolution, *, eim_qa=False):
    api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
    app, service = api['helper_sources']()
    helper_version = '0.11.18' if eim_qa else '0.11.17'
    if eim_qa:
        app['eim-qa.js'] = (ROOT / 'homebrew/eim-qa.js').read_bytes()
        anchor = b'        preparePreservedHome(worker);'
        app['native.js'] = api['replace_home_source'](app['native.js'], anchor,
            anchor + b"\n        require('./eim-qa').once(data, function () { return child === worker && !stopping && !stopRequested && !readStop() && generationCurrent() && homeControl.enabled(); }, log);")

    for files, key in ((app, 'appinfo.json'), (service, 'package.json')):
        meta = json.loads(files[key])
        meta['version'] = helper_version
        if files is app:
            meta['cytvTwoPackage'] = True
        files[key] = json.dumps(meta).encode()
    for name in ('native.js', 'helper-entry.js', 'open-pair-screen.js'):
        app[name] = api['replace_home_source'](app[name], b"'use strict';\n",
            b"'use strict';\nvar CYTV_TWO_PACKAGE = true;\n")
    work = ROOT / 'build'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        helper = api['compile_no_root_helper'](app, service, work, Path(scratch))
    launcher, renewal = api['no_root_home_sources']()
    home_version = '1.27.4' if eim_qa else '1.27.2'
    app, _ = api['no_root_web_apps'](launcher, resolution, version=home_version)
    info = json.loads(app['appinfo.json'])
    info['requiredACG'].append('application.query')
    app['appinfo.json'] = json.dumps(dict(info, cytvTwoPackage=True)).encode()
    app['screensaver-host.js'] = (ROOT / 'homebrew/screensaver-host.js').read_bytes()
    app['index.html'] = api['replace_home_source'](app['index.html'], b'<script src="no-root-window.js"></script>',
        b'<script src="host-assets.js"></script><script src="screensaver-host.js"></script>'
        b'<script src="no-root-window.js"></script>')
    renewal['package.json'] = json.dumps(dict(json.loads(renewal['package.json']), version=home_version)).encode()
    home = api['pack_app'](app, renewal)
    return [
        entry(home, HOME, home_version, 'all', '1. Home', 'Install Home, then install and open 2. Home Helper.'),
        entry(helper, HELPER, helper_version, 'arm', '2. Home Helper', 'First install: open Helper and approve LG pairing. Updating Helper: fully restart the TV to load the new version.'),
    ]


def write_setup(output, base, entries, resolution):
    catalog = runpy.run_path(str(ROOT / 'single-home/build.py'))
    catalog['write_catalog'](output, base, entries, setup_version='0.2.10' if entries[0][1]['version'] == '1.27.4' else '0.2.8',
                             resolution=resolution, pair_setup=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resolution', choices=sorted(NO_ROOT_GRAPHICS), default='1920x1080')
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--eim-qa', action='store_true')
    args = parser.parse_args()
    write_setup(args.output, args.base_url, build(args.resolution, eim_qa=args.eim_qa), args.resolution)
