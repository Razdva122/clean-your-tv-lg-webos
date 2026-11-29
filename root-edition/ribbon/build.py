"""Build the two installable Root Ribbon UI candidates from the same personalized Home."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import preview
from ribbon.package_home import configure_card, encoded, popup_files
from cytv.package import inventory_script, ipk
from scripts.tv_web_build import compile_web

VERSION = '0.2.2'
POPUP_VERSION = '0.2.3'
PREFIX = 'com.cleanyourtv.root.ribbon.'


def build(output, inventory, *, integrated=False):
    if integrated:
        from build import build as build_root
        output.mkdir(parents=True, exist_ok=True)
        build_root(output / 'root', version=VERSION, resolution='1920x1080', ribbon_inventory=inventory)
        return
    shared = preview.prepare(VERSION, '1920x1080')
    shared['apps.js'] = inventory_script(inventory)
    # Each companion owns its theme selection in its isolated app origin.
    shared['config.js'] += b"""if (!localStorage.getItem('tvhome.theme.choice.v1'))
  localStorage.setItem('tvhome.theme.choice.v1', JSON.stringify({id:'builtin:ribbon', title:'Ribbon'}));
"""
    output.mkdir(parents=True, exist_ok=True)
    hashes = []
    for mode in ('home', 'popup'):
        files = shared.copy()
        app = PREFIX + mode
        manifest = json.loads(files['appinfo.json'])
        popup = mode == 'popup'
        version = POPUP_VERSION if popup else VERSION
        manifest.update(id=app, version=version, title='Root Ribbon ' + mode, visible=False,
                        defaultWindowType='popup' if popup else 'card',
                        transparent=popup, handlesRelaunch=True, keepAlive=True)
        if popup:
            files = popup_files(shared, version)
            files['ribbon-popup.js'] = files['ribbon-popup.js'].replace(
                b'com.cleanyourtv.root.preview', (PREFIX + 'home').encode())
        else:
            files['appinfo.json'] = encoded(manifest)
            configure_card(files, isolated=True)
        files = compile_web(files)
        payload = {'usr/palm/applications/' + app + '/' + k: v for k, v in files.items()}
        payload['usr/palm/packages/' + app + '/packageinfo.json'] = encoded(
            dict(id=app, version=version, app=app, services=[]))
        package = output / (app + '_' + version + '_all.ipk')
        data = ipk(app, version, payload, shared_directories=True)
        package.write_bytes(data)
        hashes.append(hashlib.sha256(data).hexdigest() + '  ' + package.name)
    (output / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--integrated', action='store_true',
                        help='Build the normal Root identity and service bundle plus the Ribbon companion')
    args = parser.parse_args()
    build(args.output, json.loads(args.inventory.read_text()), integrated=args.integrated)
