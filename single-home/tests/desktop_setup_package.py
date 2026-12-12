"""Verify the setup card's declared API access and pinned desktop components."""
import hashlib
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
build = runpy.run_path(str(ROOT / 'single-home/build.py'))


class SetupPackage(unittest.TestCase):
    run_browser = False

    def test_private_home_card_requires_the_pairing_api(self):
        with tempfile.TemporaryDirectory() as temp:
            feed = Path(temp) / 'feed'
            info = {'id': build['APP'], 'title': 'Pilot', 'type': 'web', 'version': '1.0.0'}
            build['write_catalog'](feed, 'https://example.org', [(b'fixture', info, b'icon', 7, 'all', 'test')])
            card, = json.loads((feed / 'apps.json').read_bytes())['packages']
            self.assertEqual(card['requirements']['webosRelease'], '>=9.0')

    def test_one_entry_with_a_pinned_component_catalog_and_query_permission(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'feed'
            entries = [(name.encode(), {'id': name, 'title': name, 'type': 'web', 'version': '1.0.0'},
                        b'icon', 10, 'all', 'test') for name in ('com.gathin.tvhome', 'com.local.nativehome', 'screensaver')]
            build['write_catalog'](out, 'https://example.org', entries, setup_version='0.1.1', resolution='1920x1080')
            def fetch(url):
                return (out / urlsplit(url).path.lstrip('/')).read_bytes()
            card, = json.loads((out / 'apps.json').read_bytes())['packages']
            meta = json.loads(fetch(card['manifestUrl']))
            self.assertIs(meta['rootRequired'], False)
            self.assertEqual(card['requirements']['webosRelease'], '>=4.0')
            files = build['package'].data_files(fetch(meta['ipkUrl']))
            prefix = 'usr/palm/applications/' + card['id'] + '/'
            self.assertEqual(set(json.loads(files[prefix + 'appinfo.json'])['requiredACG']),
                             {'application.query', 'application.launcher'})
            originals = json.loads((out / 'components/apps.json').read_bytes())['packages']
            for entry, original in zip(entries, originals, strict=True):
                component = json.loads(fetch(original['manifestUrl']))
                self.assertEqual(entry[0], fetch(component['ipkUrl']))
                self.assertEqual(hashlib.sha256(entry[0]).hexdigest(), component['ipkHash']['sha256'])
                self.assertNotIn(component['ipkUrl'].encode(), files[prefix + 'components.js'])
            self.assertNotIn(prefix + 'install.js', files)
            self.assertIn(b'/components/apps.json', files[prefix + 'components.js'])
            if self.run_browser:
                app = Path(temp) / 'app'
                app.mkdir()
                for path, data in files.items():
                    if path.startswith(prefix):
                        (app / build['package'].safe_name(path[len(prefix):])).write_bytes(data)
                subprocess.run(['node', 'single-home/tests/desktop-setup-ui.cjs', str(app)], cwd=ROOT, check=True)


if __name__ == '__main__':
    if '--browser' in sys.argv:
        sys.argv.remove('--browser')
        SetupPackage.run_browser = True
    unittest.main()
