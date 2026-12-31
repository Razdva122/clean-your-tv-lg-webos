"""Offline equality of the report action and its rendered QR in reviewed CLI payloads."""
import base64
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys

from PIL import Image
import zxingcpp
from cytv.package import data_files

ROOT = Path(__file__).resolve().parents[1]


def main(payload):
    compare = runpy.run_path(str(ROOT / 'scripts/c3-report-qa.py'))['compare']
    versions = json.loads((ROOT / 'release-versions.json').read_bytes())
    cases, expected = [], []
    for hd in (False, True):
        folder = payload / ('root-720p' if hd else 'root')
        desktop = folder / json.loads((folder / 'bundle.json').read_bytes())['package']
        launcher = payload / 'unified-no-root' / ('launcher-720p.ipk' if hd else 'launcher.ipk')
        for root, path, helper in [(True, desktop, None), (False, launcher, versions['helper']), (False, launcher, None)]:
            files = data_files(path.read_bytes())
            app = 'click.cytv.root.home' if root else 'click.cytv.home'
            prefix = 'usr/palm/applications/' + app + '/'
            info = dict(model='OLED55C3RLA', firmware='43.21.71', sdk='11.2.0',
                        launcher=json.loads(files[prefix + 'appinfo.json'])['version'], helper=helper)
            scripts = [files[prefix + name + '.js'].decode() for name in ('settings-categories', 'wallpaper-qr')]
            cases.append(dict(scripts=scripts, root=root, info=info))
            expected.append({'TV': info['model'], 'Firmware': info['firmware'], 'webOS SDK': info['sdk'],
                             'Edition': 'Root' if root else 'No-root', 'Home': versions['root' if root else 'home'],
                             'Helper': 'N/A' if root else helper or 'unknown', 'Theme': 'Classic (built-in)', 'UI': 'ru'})
    results = json.loads(subprocess.check_output(['node', 'tests/c3-report-browser.cjs'], cwd=ROOT,
                                                input=json.dumps(cases).encode(), timeout=90))
    for result, fields in zip(results, expected, strict=True):
        with Image.open(io.BytesIO(base64.b64decode(result['png']))) as image:
            code, = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
        if code.text != result['url'] or compare(code.text, fields):
            raise ValueError('Draft or QR mismatch')
    print('PASS 6 packaged report cases, mocked service, no phone or GitHub submission')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
