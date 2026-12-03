"""Build isolated single-window probes with the ordinary No-root IPK packager."""
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def encoded(value):
    return (json.dumps(value) + '\n').encode()


def build():
    pack = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))['pack_app']
    out = ROOT / 'dist/ribbon-single-window'
    out.mkdir(parents=True, exist_ok=True)
    for suffix, resolution in (('hd', '1280x720'), ('fhd', '1920x1080')):
        app = 'com.cleanyourtv.lab.ribbonwindow.' + suffix
        service = app + '.service'
        manifest = json.loads((HERE.parent / 'app/appinfo.json').read_bytes())
        manifest.update(id=app, title='Ribbon window QA ' + suffix.upper(),
                        defaultWindowType='popup', resolution=resolution,
                        keepAlive=True, visible=False)
        files = {name: (HERE / name).read_bytes() for name in ('index.html', 'ui.js', 'style.css')}
        files['appinfo.json'] = encoded(manifest)
        files['identity.js'] = ('window.ribbonWindowId = ' + json.dumps(app) + ';\n').encode()
        files['icon.png'] = (ROOT / 'launcher/brand-v2-icon.png').read_bytes()
        files['wallpaper.jpg'] = (ROOT / 'launcher/wallpapers/ribbon-preview.jpg').read_bytes()
        services = {
            'service.js': (HERE / 'service.js').read_bytes(),
            'package.json': encoded(dict(name=service, version=manifest['version'], main='service.js')),
            'services.json': encoded(dict(id=service, services=[dict(name=service)]))
        }
        raw = pack(files, services)
        path = out / (app + '_' + manifest['version'] + '_all.ipk')
        path.write_bytes(raw)
        print(hashlib.sha256(raw).hexdigest(), path)


if __name__ == '__main__':
    build()
