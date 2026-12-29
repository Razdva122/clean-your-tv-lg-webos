"""Check static compatibility with legacy browser links and JSON clients."""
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

    def test_machine_files_and_redirects(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'site'
            out = Path(tmp) / 'deploy'

            def put(path, data):
                dest = src / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(data)

            for page in ('index.html', '404.html', 'support/homebrew/index.html',
                         'demo/index.html', 'de/install/index.html'):
                put(page, 'old page')
            put('sitemap.xml', '<urlset/>')
            put('CNAME', 'cytv.click')
            put('.git/config', 'private')
            put('demo/preview/themes.json', '[]')
            for name, alias, items in [('installers', 'get', ['root', 'no-root']),
                                       ('components', 'ipk', ['home', 'helper'])]:
                cards = []
                for item in items:
                    url = f'https://cytv.click/{alias}/{item}'
                    cards.append({'id': item, 'iconUri': url + '.png', 'manifestUrl': url + '.json'})
                for prefix in ('homebrew/' + name, alias):
                    put(prefix + '/apps.json', json.dumps({'packages': cards}))
                    for card in cards:
                        put(prefix + '/' + card['id'] + '.json', json.dumps(card))
                        put(prefix + '/' + card['id'] + '.png', 'icon')
            PAGES['build'](src, out)
            self.assertFalse((out / 'CNAME').exists())
            self.assertFalse((out / '.git').exists())
            for path in src.rglob('*.html'):
                self.assertIn('location.replace', (out / path.relative_to(src)).read_text())
            for path in src.rglob('*.json'):
                self.assertEqual(path.read_bytes(), (out / path.relative_to(src)).read_bytes())
            put('ipk/apps.json', '[]')
            with self.assertRaisesRegex(ValueError, 'Inconsistent Homebrew alias'):
                PAGES['build'](src, Path(tmp) / 'invalid')
