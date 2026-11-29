"""Prepare a No-root Home and its matching Ribbon window for focused C3 testing."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / 'root-edition')]
from cytv.package import ipk
from ribbon.package_home import configure_card, encoded, popup_files
from scripts.screensaver_package import settings_script
from scripts.tv_web_build import compile_web


def build(output, version, resolution):
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}', version):
        raise ValueError('Expected a numeric webOS version')
    builder = runpy.run_path(str(PROJECT / 'scripts/build-cytv.py'))
    app = builder['tracked_files']('launcher')
    renewal = builder['tracked_files']('renewal-service')
    info = json.loads(app['appinfo.json'])
    info.update(version=version, resolution=resolution, themeEngineVersion=info['version'],
                visible=False, cytvProductGeneration=2)
    app['appinfo.json'] = encoded(info)
    service = json.loads(renewal['package.json'])
    service['version'] = version
    renewal['package.json'] = encoded(service)
    app['index.html'] = app['index.html'].replace(b'<head>', b'<head><script>window.CYTVProductGeneration=2;</script>', 1)
    app['apps.js'] = b'window.TV_APPS={apps:[],inputs:[]};\n'
    app['config.js'] = b'window.CONFIG={columns:5,dockApps:[],hiddenApps:["com.gathin.tvhome","com.local.nativehome","com.gathin.tvhome.ribbon"]};\n'
    app['screensaver-config.js'] = settings_script()
    popup = compile_web(popup_files(app, version, no_root=True))
    popup_id = json.loads(popup['appinfo.json'])['id']
    files = {'usr/palm/applications/' + popup_id + '/' + name: raw for name, raw in popup.items()}
    files['usr/palm/packages/' + popup_id + '/packageinfo.json'] = encoded(dict(id=popup_id, version=version, app=popup_id, services=[]))
    configure_card(app, no_root=True)
    archives = {'launcher.ipk': builder['pack_app'](app, renewal), 'ribbon.ipk': ipk(popup_id, version, files, shared_directories=True)}
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in archives.items():
        (output / name).write_bytes(raw)
    (output / 'SHA256SUMS').write_text(''.join(hashlib.sha256(raw).hexdigest() + '  ' + name + '\n' for name, raw in archives.items()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--version', required=True)
    parser.add_argument('--resolution', choices=['1920x1080', '1280x720'], default='1920x1080')
    args = parser.parse_args()
    build(args.output, args.version, args.resolution)
