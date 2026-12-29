import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from homebrew import pages, promote


class FirstCatalog(unittest.TestCase):
    def test_first_feed_keeps_its_reviewed_setup_version(self):
        pending = json.loads((pages.CATALOG / 'pending.json').read_bytes())
        setup = pending['packages'][pages.SETUP]
        self.assertEqual(setup['version'], promote.FIRST_NO_ROOT_SETUP)
        self.assertIn('/homebrew-no-root-' + promote.FIRST_NO_ROOT_SETUP + '/', setup['ipkUrl'])

    def test_bad_release_does_not_activate_either_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = root / 'catalog'
            catalog.mkdir()
            (catalog / 'pending.json').write_text('{"approval":{}}')
            (root / 'release.json').write_text(json.dumps({'release': 'v1.0.0', 'manifest_sha256': '0'*64}))
            with patch.object(pages, 'fetch', return_value=b'unexpected'), self.assertRaisesRegex(ValueError, 'Root manifest'):
                promote.promote(catalog)
            self.assertFalse((catalog / 'pages-approval.json').exists())
            self.assertFalse((catalog / 'published').exists())
            (catalog / 'published').mkdir()
            with self.assertRaisesRegex(ValueError, 'overwrite'):
                promote.promote(catalog)

    def test_download_only_the_pinned_release_and_exact_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'feed'
            raw = b'test'
            meta = {'ipkUrl': pages.RELEASES + 'v1.0.0/setup.ipk',
                    'ipkSize': len(raw), 'ipkHash': {'sha256': pages.digest(raw)}}
            with patch.object(pages, 'fetch', return_value=b'fail') as fetch:
                with self.assertRaisesRegex(ValueError, 'URL'):
                    promote.download(meta, target, 'v1.0.1')
                fetch.assert_not_called()
                with self.assertRaisesRegex(ValueError, 'mismatch'):
                    promote.download(meta, target, 'v1.0.0')
                self.assertFalse(target.exists())
                fetch.return_value = raw
                promote.download(meta, target, 'v1.0.0')
                self.assertEqual((target / 'setup.ipk').read_bytes(), raw)
