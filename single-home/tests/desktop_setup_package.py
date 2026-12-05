"""Verify the setup card's declared API access and pinned desktop components."""
import json
import runpy
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
build = runpy.run_path(str(ROOT / 'single-home/build.py'))


class SetupPackage(unittest.TestCase):
    def test_one_entry_with_a_pinned_component_catalog_and_query_permission(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'feed'
            entries = [(name.encode(), {'id': name, 'title': name, 'type': 'web', 'version': '1.0.0'},
                        b'icon', 10, 'all', 'test') for name in ('home', 'helper', 'screensaver')]
            build['write_catalog'](out, 'https://example.org', entries, setup_version='0.1.1', resolution='1920x1080')
            def fetch(url):
                return (out / urlsplit(url).path.lstrip('/')).read_bytes()
            card, = json.loads((out / 'apps.json').read_bytes())['packages']
            meta = json.loads(fetch(card['manifestUrl']))
            files = build['package'].data_files(fetch(meta['ipkUrl']))
            prefix = 'usr/palm/applications/' + card['id'] + '/'
            self.assertEqual(set(json.loads(files[prefix + 'appinfo.json'])['requiredACG']),
                             {'application.query', 'application.launcher'})
            originals = json.loads((out / 'components/apps.json').read_bytes())['packages']
            for entry, original in zip(entries, originals, strict=True):
                component = json.loads(fetch(original['manifestUrl']))
                self.assertEqual(entry[0], fetch(component['ipkUrl']))
                self.assertIn(component['ipkHash']['sha256'].encode(), files[prefix + 'components.js'])


if __name__ == '__main__':
    unittest.main()
