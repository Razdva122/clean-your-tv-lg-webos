"""The normal No-root packages pair persistent Home with a service-free popup."""
import json
import runpy
import unittest
import hashlib
import tempfile
from pathlib import Path
from cytv import package
from scripts.legacy_home_feed import legacy_home_fields, projected_ribbon, verify_package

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
                home_prefix = 'usr/palm/applications/com.gathin.tvhome/'
                self.assertEqual(package.companion_protocol(files, 'com.gathin.tvhome'), 3)
                recipe = json.loads(files[home_prefix + 'ribbon-companion/manifest.json'])
                self.assertEqual(recipe['version'], installed['version'])
                inventory = {'apps': [{'id': 'example.player', 'title': 'Player'}]}
                _, selected = package.personalize(home, 'com.gathin.tvhome', inventory,
                                                  no_root_connection='root-ssh')
                _, personalized = package.personalize(popup, 'com.gathin.tvhome.ribbon', inventory)
                for data, companion in ((files, popup_files), (selected, personalized)):
                    self.assertEqual(projected_ribbon(data), (installed['version'], companion))
                self.assertEqual(legacy_home_fields(files), {'schema': 2, 'requires': 'system-updater'})
                with self.assertRaisesRegex(ValueError, 'recipe'):
                    legacy_home_fields({path: data for path, data in files.items()
                                        if path != home_prefix + 'ribbon-companion/manifest.json'})
                if not single_tile:
                    name = 'com.gathin.tvhome_' + installed['version'] + '_720p_all.ipk'
                    descriptor = dict(home=installed['version'], sha256=hashlib.sha256(home).hexdigest(),
                                      url='https://example.invalid/' + name)
                    with tempfile.TemporaryDirectory() as directory:
                        folder = Path(directory)
                        (folder / name).write_bytes(home)
                        verify_package(folder, dict(descriptor, schema=2, requires='system-updater'))
                        with self.assertRaisesRegex(ValueError, 'does not match'):
                            verify_package(folder, dict(descriptor, schema=1))
