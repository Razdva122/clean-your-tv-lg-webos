"""Fresh product IDs may never be used to reinterpret legacy installations."""
import ast
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import package, package_identity as ids, unified_no_root
from cytv.errors import UserError
from cytv.operations import Installer
from homebrew import build, pair_identity
from homebrew.transition import components, identity, root


class CurrentIdentities(unittest.TestCase):
    def test_no_opkg_prefix_collision(self):
        apps = (*ids.CURRENT_COMPONENTS.values(), ids.NO_ROOT_SETUP, ids.ROOT_INSTALLER,
                ids.ROOT_OVERLAY, ids.HOME_OVERLAY)
        for app in apps:
            self.assertTrue(app.startswith('click.cytv.'))
            self.assertEqual([x for x in apps if x == app or x.startswith(app + '.')], [app])

    def test_split_companions_are_exclusive_and_share_the_reviewed_inventory(self):
        prefix = 'usr/palm/applications/' + ids.ROOT_HOME + '/'
        manifest = prefix + 'overlay-companion/manifest.json'
        overlay = prefix + 'overlay-companion/files/apps.js'
        files = {manifest: b'{}', overlay: b'old', prefix + 'split-card.js': b'split'}
        self.assertEqual(package.companion_protocol(files, ids.ROOT_HOME), 4)
        inventory = {'apps': [{'id': 'test.app', 'title': 'Example'}]}
        raw = package.ipk(ids.ROOT_HOME, '0.0.1', files)
        data, _ = package.personalize(raw, ids.ROOT_HOME, inventory)
        actual = package.data_files(data)
        self.assertEqual(actual[overlay], actual[prefix + 'apps.js'])
        self.assertEqual(actual[overlay], package.inventory_script(inventory))
        files[prefix + 'ribbon-companion/manifest.json'] = b'{}'
        with self.assertRaises(ValueError):
            package.companion_protocol(files, ids.ROOT_HOME)

    def test_historical_and_nearby_ids_are_not_aliases(self):
        names = ('com.cleanyourtv.updater.service', 'com.cleanyourtv.root.preview_0.4.0_all.ipk',
                 'com.cleanyourtv.root.updatetest', 'com.cleanyourtv.root.preview.service.foreign',
                 'com.gathin.tvhome.ribbon.other', 'com.local.nativehome_0.6.16_arm.ipk',
                 'io.github.razdva122.cytvhelper', 'other.com.local.nativehome')
        for name in names:
            self.assertEqual(identity.bind_current(name.encode()), name.encode())
        self.assertEqual(pair_identity.bind(b'com.gathin.tvhome'), pair_identity.HOME.encode())
        self.assertEqual(pair_identity.bind(b'com.local.nativehome'), pair_identity.HELPER.encode())
        self.assertEqual(pair_identity.bind(b'com.gathin.tvhome.renewal', True), ids.HOME_SERVICE.encode())
        self.assertEqual(pair_identity.bind(b'com.local.nativehome.service', True), ids.HELPER_SERVICE.encode())

    def test_only_selected_current_sources_and_unchanged_legacy_handlers(self):
        for path, (first, last) in components.PROTECTED.items():
            raw = (root.ROOT / path).read_text()
            self.assertIn(raw[raw.index(first):raw.index(last, raw.index(first))],
                          components.bind_text(path, raw))
        sources = {d + '/' + f for d, files in components.SOURCES.items() for f in files.split()}
        self.assertFalse(sources.intersection({'cytv/no_root_observer.py', 'cytv/legacy_permissions_remove.py',
            'scripts/legacy_home_feed.py', 'homebrew/legacy-guard.js', 'system-updater/identity_migration.py'}))
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            for path in root.BINDINGS:
                (tree / path).parent.mkdir(exist_ok=True, parents=True)
            root.bind(root.ROOT, tree)
            path = 'system-updater/service.js'
            js = components.bind_text(path, (tree / path).read_text())
            self.assertIn(ids.ROOT_INSTALLER, js)
            for app in (*ids.CURRENT_COMPONENTS, root.ORIGINAL, 'com.cleanyourtv.updater'):
                self.assertNotIn(app, js)

    def test_rebinding_preserves_utf8_and_lf_on_windows(self):
        # The release job builds the TV payload on Windows as well as macOS
        # and Linux. Simulate a non-UTF-8 system locale on every CI shard.
        original = Path.open

        def windows_open(path, mode='r', buffering=-1, encoding=None, errors=None, newline=None):
            if 'b' not in mode:
                if encoding in (None, 'locale'):
                    encoding = 'cp1252'
                if 'w' in mode and newline is None:
                    newline = '\r\n'
            return original(path, mode, buffering, encoding, errors, newline)

        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            path = tree / 'launcher/helper-control.js'
            path.parent.mkdir()
            source = "const helper = 'com.local.nativehome'; // Сопряжение LG\n".encode()
            path.write_bytes(source)
            with patch.object(components, 'SOURCES', {'launcher': path.name}), patch.object(Path, 'open', windows_open):
                components.bind_sources(tree)
            self.assertEqual(path.read_bytes(), source.replace(b'com.local.nativehome', ids.HELPER.encode()))

    def test_android_and_desktop_bind_the_same_runtime(self):
        from homebrew.transition import desktop
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            host, android = Path(tmp) / 'desktop', Path(tmp) / 'android'
            for folder in (host, android):
                shutil.copytree(root.ROOT / 'cytv', folder / 'cytv', ignore=shutil.ignore_patterns('__pycache__'))
            for name in root.BINDINGS:
                (host / name).parent.mkdir(exist_ok=True, parents=True)
            root.bind(root.ROOT, host)
            for name in components.SOURCES['cytv'].split():
                path = host / 'cytv' / name
                path.write_bytes(components.bind_text('cytv/' + name, path.read_bytes().decode()).encode())
            desktop.bind_host(host)
            desktop.bind_android(android)
            for path in (host / 'cytv').glob('*.py'):
                self.assertEqual(path.read_bytes(), (android / 'cytv' / path.name).read_bytes(), path.name)
            operations = (host / 'cytv/operations.py').read_text()
            self.assertIn('click[.]cytv[.]helper', operations)
            self.assertNotIn('com[.]local[.]nativehome', operations)
            for name in ('no_root_observer.py', 'legacy_permissions_remove.py'):
                self.assertEqual((host / 'cytv' / name).read_bytes(), (root.ROOT / 'cytv' / name).read_bytes())

    def test_clean_root_does_not_read_old_settings(self):
        path = 'root-edition/deploy.py'
        text = components.bind_text(path, (root.ROOT / path).read_text())
        function, = [f for f in ast.parse(text).body if getattr(f, 'name', '') == 'homebrew_migration']
        scope = {'migration_source': Mock(side_effect=AssertionError)}
        exec(compile(ast.Module([function], type_ignores=[]), path, 'exec'), scope)
        self.assertEqual(scope['homebrew_migration'](), (None, 'absent'))
        with self.assertRaises(ValueError):
            scope['homebrew_migration']('wrong')

    @patch('cytv.single_tile_setup.app_metadata')
    def test_pair_update_boundary(self, metadata):
        installer = Mock(profile={'edition':'no-root', 'connection':'root-ssh'})
        apps = [{'id':app} for app in (ids.HOME, ids.HELPER)]
        markers = {app:dict(id=app, cytvTwoPackage=True, cytvPairOTA=1)
                   for app in (ids.HOME, ids.HELPER)}
        metadata.side_effect = lambda _, app: markers[app]
        for extra in ([], [{'id':ids.NO_ROOT_SETUP}]):
            installer.installed_apps.return_value = apps + extra
            unified_no_root.require_pair_updates(installer)
        for extra in (*ids.CURRENT_COMPONENTS, *ids.ROOT_CONFLICTS):
            installer.installed_apps.return_value = apps + [{'id':extra}]
            with self.assertRaises(UserError):
                unified_no_root.require_pair_updates(installer)
        installer.installed_apps.return_value = apps
        for app in markers:
            for changes in (dict(cytvPairOTA=None), dict(cytvPairOTA=True), dict(visible=False),
                            dict(cytvProductGeneration=2), dict(cytvTwoPackage=False)):
                with patch.dict(markers[app], changes), self.assertRaises(UserError):
                    unified_no_root.require_pair_updates(installer)
        installer.profile['connection'] = 'developer-mode'
        with self.assertRaises(UserError):
            unified_no_root.require_pair_updates(installer)
        installer.remote.run.assert_not_called()

    def test_managed_update_boundary(self):
        installer = Mock(profile={'edition':'no-root'}, manifest={'unified_no_root':True}, payload=Path('/'))
        installer.store.pending.return_value = None
        for app in (ids.HOME, ids.HELPER):
            installer.installed_apps.return_value = [{'id':app}]
            with self.assertRaisesRegex(UserError, 'installed Clean Your TV version'):
                Installer.enable_system_updates(installer)
        installer.remote.run.assert_not_called()
        installer.installed_apps.return_value = [{'id':'com.gathin.tvhome'}, {'id':'com.local.nativehome'}]
        unified_no_root.require_managed_updates(installer)
        installer.installed_apps.reset_mock()
        installer.store.pending.return_value = {'action':'install'}
        with self.assertRaisesRegex(UserError, 'Previous operation'):
            Installer.enable_system_updates(installer)
        installer.installed_apps.assert_not_called()
        installer.store.pending.return_value = None
        installer.profile['edition'] = 'root'
        with self.assertRaisesRegex(UserError, 'bundle integrity'):
            Installer.enable_system_updates(installer)
        installer.installed_apps.assert_not_called()

    def test_clean_desktop_requires_empty_slots_before_and_after_preflight(self):
        installer = Mock(profile={'edition':'root'}, manifest={'canonical_root':True})
        installer.store.pending.return_value = None
        for app in unified_no_root.CONFLICTS:
            installer.installed_apps.return_value = [{'id':app}]
            with self.subTest(app=app), self.assertRaises(UserError):
                unified_no_root.require_fresh_desktop_root(installer)
        installer.verify_absent.assert_not_called()
        installer.installed_apps.return_value = []
        installer.remote.run.return_value = 'CYTV_FRESH_ROOT'
        installer._desktop_root_observed = False
        with patch('cytv.root_runtime.require_idle') as idle:
            unified_no_root.check_desktop_root_slots(installer)
            idle.assert_called_once_with(installer.store, installer.profile)
            installer._check_root_routing.assert_called_once_with()
        self.assertEqual([x.args[0] for x in installer.verify_absent.call_args_list],
                         list(unified_no_root.CONFLICTS))

    def test_only_matching_build_can_mutate_historical_apps(self):
        installer = Mock(tv_info={})
        for app in unified_no_root.HISTORICAL:
            installer.installed_apps.return_value = [{'id':app}]
            for command in ('uninstall', 'install', 'enable-system-updates', 'restore'):
                with self.subTest(app=app, command=command), self.assertRaises(UserError):
                    unified_no_root.require_current_owner(installer, command)
            unified_no_root.require_current_owner(installer, 'doctor')
        installer.installed_apps.return_value = [{'id':ids.ROOT_HOME}]
        unified_no_root.require_current_owner(installer, 'uninstall')

    def test_root_only_cannot_skip_historical_checks(self):
        with self.assertRaisesRegex(ValueError, 'fresh component identities'):
            build.build_payload(None, None, None, None, Path.cwd(), root_only=True)

    def test_real_ipk_registration_mismatch(self):
        app = ids.SYSTEM_UPDATER
        service = app + '.service'
        version = '1.0.0'
        prefix = 'usr/palm/services/' + service + '/'
        def make(registration):
            records = {
                'usr/palm/applications/' + app + '/appinfo.json': dict(id=app, version=version),
                'usr/palm/packages/' + app + '/packageinfo.json':
                    dict(id=app, app=app, version=version, services=[service]),
                prefix + 'services.json': dict(id=service, services=[dict(name=registration)]),
                prefix + 'package.json': dict(name=service, version=version, main='service.js'),
                prefix + 'service.js': {},
            }
            return package.ipk(app, version, {k: json.dumps(v).encode() for k,v in records.items()})
        self.assertEqual(components.verify_ipk(make(service), app, service), version)
        with self.assertRaisesRegex(ValueError, 'Service identity'):
            components.verify_ipk(make('com.cleanyourtv.system.updater.service'), app, service)
