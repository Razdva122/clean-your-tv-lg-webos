"""The normal No-root packages use one canonical popup and retain the signed companion contract."""
import json
import runpy
import unittest
import hashlib
import tempfile
from pathlib import Path
from cytv import package
from scripts.legacy_home_feed import legacy_home_fields, projected_ribbon, verify_package

ROOT = Path(__file__).resolve().parents[2]


class NoRootWindowPackageTests(unittest.TestCase):
    def test_real_home_packages_use_one_persistent_home_origin(self):
        from cytv import lightweight, storage
        from scripts.screensaver_package import build as screensaver_package
        saver = screensaver_package()
        support = runpy.run_path(str(ROOT / 'root-edition/updater/package.py'))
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
                self.assertEqual(installed['defaultWindowType'], 'popup')
                self.assertIs(installed.get('keepAlive'), True)
                self.assertIs(installed['transparent'], True)
                self.assertIs(installed['handlesRelaunch'], True)
                self.assertIs(installed.get('cytvPreparesHome'), True if single_tile else None)
                self.assertEqual(installed.get('visible', True), not single_tile)
                self.assertIs(installed['noSplashOnLaunch'], True)
                self.assertIs(installed['spinnerOnLaunch'], False)
                self.assertEqual(installed['requiredACG'],
                                 ['application.launcher', 'activity.operation', 'network.query'])
                self.assertEqual(installed['systemUpdateProtocol'], 1)
                entry = files[prefix + 'index.html']
                head = entry.split(b'</head>')[0]
                for script in (b'apps.js', b'system-updates.js'):
                    tag = b'src="' + script + b'"'
                    self.assertEqual(entry.count(tag), 1)
                    self.assertIn(tag, head)
                self.assertLess(head.index(b'src="apps.js"'), head.index(b'src="system-updates.js"'))
                self.assertLess(head.index(b'src="system-updates.js"'), head.index(b'src="no-root-profile-request.js"'))
                self.assertLess(head.index(b'rel="preload" href="app.js" as="script"'), head.index(b'src="no-root-profile-request.js"'))
                self.assertLess(head.index(b'src="no-root-profile-request.js"'), head.index(b'href="style.css"'))
                self.assertIn(b'data-home-presentation="closed"', head.split(b'<head>')[0])
                self.assertIn(b'<body data-home-presentation="closed"', entry)
                self.assertLess(head.index(b'background:transparent'), head.index(b'style.css'))
                appearance = b'ThemeManager.preloadBundledAppearance()'
                self.assertEqual(entry.count(appearance), 1)
                self.assertLess(head.index(appearance), head.index(b'href="style.css"'))
                wallpaper = b'PersonalWallpaper.prefetch()'
                self.assertEqual(entry.count(wallpaper), 1)
                self.assertLess(head.index(b'wallpaper-media-cache.js'), head.index(wallpaper))
                self.assertLess(head.index(b'personal-wallpaper.js'), head.index(wallpaper))
                self.assertLess(head.index(b'no-root-window.js'), head.index(b'src="apps.js"'))
                self.assertLess(head.index(b'home-presentation.js'), head.index(b'no-root-window.js'))
                self.assertLess(head.index(b'page-visibility.js'), head.index(b'no-root-window.js'))
                self.assertIn(prefix + 'page-visibility.js', files)
                self.assertIn(prefix + 'no-root-window.js', files)
                for legacy in (b'no-root-entry.js', b'ribbon-card.js', b'ribbon-home-entry.js', b'ribbon-popup.js'):
                    self.assertNotIn(legacy, entry)
                app = files[prefix + 'app.js']
                self.assertIn(b'window.NoRootHomeWindow = window.installNoRootWindow(callLuna,', app)
                self.assertIn(b'ribbon-rendered', app)
                self.assertEqual(app.count(b'NoRootHomeWindow.startTheme(ThemeManager, presentHome)'), 1)
                self.assertEqual(app.count(b'NoRootHomeWindow.acceptsInput(event.keyCode)'), 1)
                self.assertEqual(app.count(b'NoRootHomeWindow.acceptsInput()'), 1)
                self.assertIn(b'homeWindow.dismissAfterLaunch(launchToken)', app)
                self.assertEqual(files[prefix + 'theme-manager.js'].count(b'NoRootHomeWindow.armBootMarker('), 1)
                self.assertNotIn(b'window.installRibbonHomeEntry(', app)
                self.assertNotIn('splashBackground', installed)
                envelope = json.loads(files['usr/palm/packages/com.gathin.tvhome/packageinfo.json'])
                self.assertEqual(envelope['app'], 'com.gathin.tvhome')
                self.assertEqual(envelope['services'], ['com.gathin.tvhome.renewal'])
                self.assertEqual(envelope['version'], installed['version'])
                popup_files = package.data_files(popup)
                prefix = 'usr/palm/applications/com.gathin.tvhome.ribbon/'
                popup_info = json.loads(popup_files[prefix + 'appinfo.json'])
                self.assertNotIn('cytvPreparesHome', popup_info)
                self.assertEqual(popup_info['version'], installed['version'])
                self.assertEqual(popup_info['resolution'], resolution)
                self.assertIs(popup_info['visible'], False)
                self.assertEqual(popup_info['defaultWindowType'], 'popup')
                self.assertEqual(popup_info['requiredACG'], ['application.launcher', 'network.query'])
                self.assertIn(b'ribbon-popup.js', popup_files[prefix + 'index.html'])
                self.assertNotIn(prefix + 'profile-bootstrap.js', popup_files)
                self.assertNotIn(prefix + 'no-root-window.js', popup_files)
                self.assertNotIn(prefix + 'app.js', popup_files)
                self.assertIn(b'window.close()', popup_files[prefix + 'ribbon-popup.js'])
                self.assertNotIn(b'PalmServiceBridge', popup_files[prefix + 'ribbon-popup.js'])
                self.assertFalse(any(path.startswith('usr/palm/services/') for path in popup_files))
                home_prefix = 'usr/palm/applications/com.gathin.tvhome/'
                self.assertEqual(package.companion_protocol(files, 'com.gathin.tvhome'), 3)
                recipe = json.loads(files[home_prefix + 'ribbon-companion/manifest.json'])
                self.assertEqual(recipe['version'], installed['version'])
                inventory = {'apps': [{'id': 'example.player', 'title': 'Player'}]}
                dev_home, _ = package.personalize(home, 'com.gathin.tvhome', inventory,
                                                   no_root_connection='developer-mode')
                card, _ = package.personalize(home, 'com.gathin.tvhome', inventory,
                                              no_root_connection='developer-mode', home_window='fullscreen')
                card_files = package.data_files(card)
                card_info = json.loads(card_files[home_prefix + 'appinfo.json'])
                expected_card = dict(installed, defaultWindowType='card', transparent=False,
                                     cytvHomeWindow='fullscreen')
                expected_card.pop('cytvPreparesHome', None)
                self.assertEqual(card_info, expected_card)
                original = package.data_files(dev_home)
                self.assertEqual(set(card_files), set(original))
                self.assertEqual({name for name in original if original[name] != card_files[name]},
                                 {home_prefix + 'appinfo.json', home_prefix + 'index.html'})
                self.assertIn(b'data-cytv-window="card"', card_files[home_prefix + 'index.html'])
                self.assertTrue(card_files[home_prefix+'apps.js'].endswith(package.connection_marker('developer-mode')))
                for target, connection in ((popup, 'developer-mode'), (home, 'root-ssh')):
                    with self.assertRaises(ValueError):
                        package.personalize(target, package.RIBBON_APP if target == popup else 'com.gathin.tvhome',
                                            inventory, no_root_connection=connection, home_window='fullscreen')
                dev_popup, _ = package.personalize(popup, package.RIBBON_APP, inventory)
                full = {'launcher.ipk': dev_home, package.SCREENSAVER_IPK: saver, package.RIBBON_IPK: dev_popup}
                light = lightweight.compact(full)
                self.assertLess(storage.install_budget(light).requirements['/media/developer'],
                                storage.install_budget(full).requirements['/media/developer'])
                reduced = package.data_files(light['launcher.ipk'])
                self.assertEqual(reduced[home_prefix + 'appinfo.json'], files[home_prefix + 'appinfo.json'])
                for app, name in ((package.SCREENSAVER_APP, package.SCREENSAVER_IPK),
                                  (package.RIBBON_APP, package.RIBBON_IPK)):
                    recipe = support['companion_files'](reduced, home_prefix, app)
                    self.assertEqual(recipe[1], package.data_files(light[name]))
                    rebuilt = support['companion_archive'](*recipe, app_id=app)
                    self.assertEqual(package.data_files(rebuilt), package.data_files(light[name]))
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
