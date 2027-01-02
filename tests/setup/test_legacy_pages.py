"""Check static compatibility with legacy browser links."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PAGES = runpy.run_path(str(ROOT / 'scripts/legacy-pages.py'))


class LegacyPages(unittest.TestCase):
    def test_redirect_preserves_private_fragment_and_fixed_destination(self):
        html = PAGES['redirect']('support/homebrew/index.html')
        self.assertIn('href="https://cytv.click/support/homebrew/"', html)
        self.assertIn('content="no-referrer"', html)
        script = re.search('<script>(.*?)</script>', html, re.S)[1]
        cases = ['', '/', '/ru/install/?a=b%20c#help', '/support/homebrew/#a%2Fb%3D',
                 '/demo/?root=1', '/old/path?x#hash', '//example.org/?q=1']
        output = subprocess.check_output(['node', '-e', '''
            const vm = require('node:vm');
            for (const suffix of JSON.parse(process.argv[2])) {
              const location = new URL('https://razdva122.github.io/clean-your-tv-lg-webos' + suffix);
              location.replace = url => console.log(url);
              vm.runInNewContext(process.argv[1], {location, URL});
            }
        ''', script, json.dumps(cases)], text=True)
        self.assertEqual(output.splitlines(), ['https://cytv.click' + (s or '/') for s in cases])

    def test_only_legacy_browser_redirects(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'deploy'
            PAGES['build'](out)
            files = {path.relative_to(out).as_posix() for path in out.rglob('*') if path.is_file()}
            self.assertEqual(len(files), 149)
            self.assertTrue({'404.html', 'index.html', 'support/homebrew/index.html',
                             'demo/root-launcher/index.html', 'ru/install/index.html',
                             'zh-Hant/articles/lg-developer-mode/index.html'} <= files)
            for path in files:
                self.assertTrue(path == '404.html' or path.endswith('index.html'))
                route = '' if path == '404.html' else path.removesuffix('index.html')
                html = (out / path).read_text()
                self.assertIn('location.replace', html)
                self.assertIn(f'<noscript><meta http-equiv="refresh" content="0;url=https://cytv.click/{route}">', html)

    def test_refuse_stale_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'apps.json').write_text('[]')
            with self.assertRaises(FileExistsError):
                PAGES['build'](out)
