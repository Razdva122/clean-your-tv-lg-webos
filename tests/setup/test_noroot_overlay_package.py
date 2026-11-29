"""The normal No-root packages pair persistent Home with a service-free popup."""
import json
import runpy
import unittest
from pathlib import Path
from cytv import package

ROOT = Path(__file__).resolve().parents[2]


class NoRootCardPackageTests(unittest.TestCase):
    def test_real_home_packages_keep_identity_and_persistent_card_runtime(self):
        builder = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))
        for resolution in ('1920x1080', '1280x720'):
            with self.subTest(resolution=resolution):
                single_tile = resolution == '1920x1080'
                home, popup = builder['build_no_root_home'](*builder['no_root_home_sources'](), resolution, single_tile=single_tile)
                files = package.data_files(home)
                prefix = 'usr/palm/applications/com.gathin.tvhome/'
                installed = json.loads(files[prefix + 'appinfo.json'])
                self.assertEqual(installed['id'], 'com.gathin.tvhome')
                self.assertEqual(installed['resolution'], resolution)
                self.assertEqual(installed['defaultWindowType'], 'card')
                self.assertIs(installed.get('keepAlive'), True)
                self.assertIs(installed['transparent'], False)
                self.assertIs(installed['handlesRelaunch'], True)
                self.assertEqual(installed.get('visible', True), not single_tile)
                self.assertIs(installed['noSplashOnLaunch'], True)
                self.assertIs(installed['spinnerOnLaunch'], False)
                self.assertEqual(installed['requiredACG'], ['application.launcher', 'network.query'])
                self.assertEqual(installed['systemUpdateProtocol'], 1)
                self.assertIn(b'home-presentation.js', files[prefix + 'index.html'])
                self.assertIn(b'no-root-entry.js', files[prefix + 'index.html'])
                self.assertIn(b'ribbon-card.js', files[prefix + 'index.html'])
                envelope = json.loads(files['usr/palm/packages/com.gathin.tvhome/packageinfo.json'])
                self.assertEqual(envelope['app'], 'com.gathin.tvhome')
                self.assertEqual(envelope['services'], ['com.gathin.tvhome.renewal'])
                self.assertEqual(envelope['version'], installed['version'])
                popup_files = package.data_files(popup)
                prefix = 'usr/palm/applications/com.gathin.tvhome.ribbon/'
                popup_info = json.loads(popup_files[prefix + 'appinfo.json'])
                self.assertEqual(popup_info['version'], installed['version'])
                self.assertEqual(popup_info['resolution'], resolution)
                self.assertIs(popup_info['visible'], False)
                self.assertEqual(popup_info['defaultWindowType'], 'popup')
                self.assertIn(b'ribbon-popup.js', popup_files[prefix + 'index.html'])
                self.assertNotIn(prefix + 'profile-bootstrap.js', popup_files)
                self.assertFalse(any(path.startswith('usr/palm/services/') for path in popup_files))
