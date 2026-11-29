"""Build the two installable Root Ribbon UI candidates from the same personalized Home."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import preview
from cytv.package import inventory_script, ipk
from scripts.tv_web_build import compile_web

VERSION = '0.1.0'
PREFIX = 'com.cleanyourtv.root.ribbon.'


def encoded(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def without_ribbon_video(files):
    catalog = json.loads(files['builtin-themes.json'])
    entry = next(t for t in catalog['themes'] if t['id'] == 'builtin:ribbon')
    path = entry['url']
    theme = json.loads(files[path])
    inventory = json.loads(files['builtin-theme-files.json'])
    for variant in theme.pop('wallpaperVideo')['variants']:
        video = str(Path(path).parent / variant['path'])
        if hashlib.sha256(files.pop(video)).hexdigest() != variant['sha256']:
            raise ValueError('Ribbon video digest mismatch')
        inventory.remove(video)
    theme['requires']['capabilities'].remove('video-wallpaper-v1')
    files[path] = encoded(theme)
    entry['digest'] = hashlib.sha256(files[path]).hexdigest()
    files['builtin-themes.json'] = encoded(catalog)
    files['builtin-theme-files.json'] = encoded(inventory)


def build(output, inventory):
    shared = preview.prepare(VERSION, '1920x1080')
    shared['apps.js'] = inventory_script(inventory)
    # Both candidates have isolated origins. Keep the regular Root profile bootstrap.
    shared['config.js'] += b"""if (!localStorage.getItem('tvhome.theme.choice.v1'))
  localStorage.setItem('tvhome.theme.choice.v1', JSON.stringify({id:'builtin:ribbon', title:'Ribbon'}));
"""
    ready = b'window.RootLauncherRendered = true;'
    if shared['app.js'].count(ready) != 1:
        raise ValueError('Root renderer readiness marker changed')
    shared['app.js'] = shared['app.js'].replace(
        ready, ready + b"\n    document.dispatchEvent(new Event('ribbon-rendered'));")
    shared['ribbon-popup.js'] = (HERE / 'popup.js').read_bytes()
    shared = compile_web(shared)
    output.mkdir(parents=True, exist_ok=True)
    hashes = []
    for mode in ('home', 'popup'):
        files = shared.copy()
        app = PREFIX + mode
        manifest = json.loads(files['appinfo.json'])
        popup = mode == 'popup'
        manifest.update(id=app, title='Root Ribbon ' + mode, visible=False,
                        defaultWindowType='popup' if popup else 'card',
                        transparent=popup, handlesRelaunch=True, keepAlive=True)
        if popup:
            without_ribbon_video(files)
            # Add attributes after compilation so both the root and body are
            # transparent from the first parse, including during hidden preload.
            page = files['index.html'].decode()
            import re
            page, changed = re.subn(r'<html\b', '<html data-home-presentation="overlay"', page, count=1)
            if changed != 1 or '<body>' not in page or '</head>' not in page:
                raise ValueError('Compiled Home markup changed')
            page = page.replace('<body>', '<body data-home-presentation="overlay">', 1)
            page = page.replace('</head>', """<style>
html[data-ribbon-hidden] body { visibility:hidden !important }
body[data-home-presentation="overlay"] #ctvWallpaper { display:none !important }
</style><script src="ribbon-popup.js"></script></head>""", 1)
            files['index.html'] = page.encode()
        else:
            files.pop('ribbon-popup.js')
        files['appinfo.json'] = encoded(manifest)
        payload = {'usr/palm/applications/' + app + '/' + k: v for k, v in files.items()}
        payload['usr/palm/packages/' + app + '/packageinfo.json'] = encoded(
            dict(id=app, version=VERSION, app=app, services=[]))
        package = output / (app + '_' + VERSION + '_all.ipk')
        data = ipk(app, VERSION, payload, shared_directories=True)
        package.write_bytes(data)
        hashes.append(hashlib.sha256(data).hexdigest() + '  ' + package.name)
    (output / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    build(args.output, json.loads(args.inventory.read_text()))
