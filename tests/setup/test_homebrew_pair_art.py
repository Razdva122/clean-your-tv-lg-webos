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

    def test_baseline_pin_requires_the_identical_inventory(self):
        import tempfile
        from unittest.mock import Mock
        from homebrew.build import stage_root_baseline
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work).resolve()
            baseline = folder / 'baseline'
            baseline.mkdir()
            data = b'accepted inventory'
            (baseline / 'baseline.json').write_bytes(data)
            supervisor = Mock()
            pin = {'release': 'v1.38.0', 'sha256': hashlib.sha256(data).hexdigest()}
            stage_root_baseline(supervisor, folder, pin)
            supervisor.prepare_baseline.assert_called_once_with(
                folder, 'root', baseline, release='v1.38.0', single_tile=True)
            (baseline / 'baseline.json').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'rollback baseline'):
                stage_root_baseline(supervisor, folder, pin)
            stage_root_baseline(supervisor, folder, None)
            supervisor.prepare_baseline.assert_called_with(
                folder, 'root', baseline, release=None, single_tile=True)
