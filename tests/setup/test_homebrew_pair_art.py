"""Both Homebrew paths must package the same approved panels on every host."""
import hashlib
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class PairArt(unittest.TestCase):
    def test_art_selection(self):
        api = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
        build = api['compile_helper_sources']
        panels = {
            'pair-en.bmp': 'd5f299dcd42300e3f6f598e1fa6be6c3b6ea0582857143446c608038546d5783',
            'pair-ru.bmp': '5fa5c6b72fdef12c3e68898ea153844ea2ead367eef50bb3c0351611ba4a1dc3',
        }
        app, service = api['helper_sources']()
        with patch('scripts.helper_pair_art.assets', return_value={'pair-en.bmp': b'host'}):
            with patch.dict(build.__globals__, compile_helper=lambda files: files):
                visible, _ = build(app, service)
                self.assertEqual(visible['pair-en.bmp'], b'host')
                for flag in ({'cytvProductGeneration': 2}, {'cytvTwoPackage': True}):
                    meta = {**json.loads(app['appinfo.json']), **flag}
                    staged, _ = build({**app, 'appinfo.json': json.dumps(meta).encode()}, service)
                    self.assertEqual({k: hashlib.sha256(staged[k]).hexdigest() for k in panels}, panels)
