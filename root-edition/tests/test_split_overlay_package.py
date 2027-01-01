"""Current Root CARD inventory and lifecycle. No vendor calls or private data."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import types
import unittest
from unittest.mock import patch, Mock

from cytv.package import ipk
from homebrew.transition.components import bind_text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import deploy
import install_device

CARD = 'click.cytv.root.home'
OVERLAY = 'click.cytv.root.overlay'


class SplitOverlayDelivery(unittest.TestCase):
    def setUp(self):
        module = types.ModuleType('bound_overlay_package')
        path = ROOT/'updater/package.py'
        exec(compile(bind_text('root-edition/updater/package.py', path.read_text()),
                     str(path), 'exec'), vars(module))
        self.module = module
        p = self.prefix = module.PREFIX
        self.assertEqual(p, 'usr/palm/applications/' + CARD + '/')
        self.assertEqual(module.COMPANIONS[OVERLAY], 'overlay')
        self.overlay = dict(id=OVERLAY, type='web', version='1.0.2', main='index.html',
                            appCategory=['home'], defaultWindowType='overlay', visible=False,
                            resolution='1920x1080', requiredACG=['application.launcher'],
                            transparent=True, handlesRelaunch=True, keepAlive=True)
        self.files = {
            p+'appinfo.json': json.dumps(dict(self.overlay, id=CARD, defaultWindowType='card',
                cytvProductGeneration=2, transparent=False)).encode(),
            p+'index.html': b'Root',
            p+'split-card.js': b'card', p+'split-routing.js': b'routing',
            module.INFO: json.dumps(dict(id=CARD, version='1.0.2', app=CARD, services=[])).encode(),
        }
        self.sources = {}
        for name in ('appinfo.json', 'index.html', 'apps.js', 'config.js', 'app-library.js',
                     'compat-LICENSE.txt', 'compat-polyfills.js', 'home-root-icon.png',
                     'home-root-largeIcon.png', 'split-overlay.css', 'split-overlay.js'):
            path = p + ('overlay-companion/files/' if name in ('index.html', 'appinfo.json') else '') + name
            self.sources[name] = path
            self.files[path] = name.encode()

    def package(self):
        self.files[self.sources['appinfo.json']] = json.dumps(self.overlay).encode()
        self.files[self.prefix+'overlay-companion/manifest.json'] = json.dumps(
            dict(schema=1, version='1.0.2', files=self.sources)).encode()
        raw = ipk(CARD, '1.0.2', self.files)
        return raw, dict(version='1.0.2', size=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    def test_both_editions_use_overlay_artwork_without_changing_card(self):
        from ribbon.split import overlay_files
        for no_root in (False, True):
            with self.subTest(no_root=no_root):
                names = ('brand-v2-icon.png', 'brand-v2-largeIcon.png') if no_root else (
                    'home-root-icon.png', 'home-root-largeIcon.png')
                card = {'appinfo.json': json.dumps(dict(icon=names[0], largeIcon=names[1],
                                                       version='1.0.2')).encode(),
                        'apps.js': b'', 'config.js': b'', 'app-library.js': b''}
                for name, leaf in zip(names, ('home.png', 'home-large.png')):
                    card[name] = ((ROOT.parent/'launcher'/name) if no_root else (ROOT/'assets'/leaf)).read_bytes()
                before = card.copy()
                overlay = overlay_files(card, no_root=no_root)
                self.assertEqual(card, before)
                info = json.loads(overlay['appinfo.json'])
                for field, size, leaf in (('icon', 80, 'overlay.png'), ('largeIcon', 130, 'overlay-large.png')):
                    raw = overlay[info[field]]
                    self.assertEqual(raw, (ROOT.parent/'assets/icons'/leaf).read_bytes())
                    self.assertEqual(raw[:8], bytes.fromhex('89504e470d0a1a0a'))
                    self.assertEqual(struct.unpack('>II', raw[16:24]), (size, size))
                    self.assertNotEqual(raw, card[info[field]])

    def test_projected_payload_uses_canonical_layout_and_has_no_service(self):
        raw, descriptor = self.package()
        self.module.inspect_package(raw, descriptor)
        profile = {'apps.js': b'new apps', 'config.js': b'new layout', 'icons/a.png': b'new icon'}
        selected = self.module.root_companions(raw, descriptor, profile_files=profile)
        self.assertIsNone(selected[self.module.RIBBON])
        version, files = selected[OVERLAY]
        self.assertEqual(version, '1.0.2')
        self.assertFalse(any(name.startswith('usr/palm/services/') for name in files))
        meta = json.loads(files['usr/palm/packages/' + OVERLAY + '/packageinfo.json'])
        self.assertEqual(meta, dict(id=OVERLAY, app=OVERLAY, services=[], version=version))
        for name, data in profile.items():
            self.assertEqual(files['usr/palm/applications/' + OVERLAY + '/' + name], data)

    def test_native_root_and_c1_require_a_matching_route_service(self):
        for compositor in (True, False):
            with self.subTest(compositor=compositor), patch.dict(self.files):
                parent = json.loads(self.files[self.prefix+'appinfo.json'])
                del parent['cytvProductGeneration']
                parent.update(cytvSplitDesktop=True, cytvNativeOverlay=True, visible=True,
                              requiredACG=['application.query', 'application.launcher'])
                if compositor:
                    parent['supportQuickStart'] = True
                self.files[self.prefix+'appinfo.json'] = json.dumps(parent).encode()
                with self.assertRaisesRegex(ValueError, 'Native Overlay service'):
                    self.module.inspect_package(*self.package())
                self.files[self.module.SERVICE+'package.json'] = json.dumps(dict(
                    name=CARD+'.service', version='1.0.2', nativeSplitOverlay=True)).encode()
                self.module.inspect_package(*self.package())
                parent['requiredPermissions'] = ['org.webosbrew.homechooser.applications']
                self.files[self.prefix+'appinfo.json'] = json.dumps(parent).encode()
                with self.assertRaisesRegex(ValueError, 'Overlay does not match'):
                    self.module.inspect_package(*self.package())

    def test_native_registration_rejects_stale_sam_window(self):
        release = dict(version='1.0.2', native_overlay=True)
        windows = {CARD:'card', OVERLAY:'overlay'}
        def rpc(uri, payload, **kwargs):
            app = payload['id']
            return dict(appInfo=dict(id=app, type='web', appCategory=['home'],
                                     version='1.0.2', defaultWindowType=windows[app]))
        # Other suites cache runtime/provision.py under the same short name.
        # Load the actual support file shipped alongside the isolated worker.
        self.assertIn('provision.py', deploy.SUPPORT_FILES)
        support = types.ModuleType('provision')
        path = ROOT / 'provision.py'
        exec(compile(path.read_text(), str(path), 'exec'), vars(support))
        with patch.dict(sys.modules, {'runtime': None, 'runtime.transport': None, 'provision': support}), \
                patch.object(deploy, 'APP', CARD), patch.object(support, '_luna_reply', side_effect=rpc), patch('time.sleep'):
            deploy.verify_split_registration(release)
            for app in windows:
                with patch.dict(windows, {app:'popup'}), self.assertRaisesRegex(ValueError, 'registration'):
                    deploy.verify_split_registration(release)

    def test_wrong_window_owner_permissions_and_resolution_rejected(self):
        for field, value in (('id', self.module.RIBBON), ('defaultWindowType', 'popup'),
                             ('version', '2.0.0'), ('transparent', False), ('resolution', '1280x720'),
                             ('requiredACG', ['application.query']), ('requiredPermissions', ['extra']),
                             ('appCategory', []), ('privilegedJail', True)):
            with self.subTest(field=field), patch.dict(self.overlay, {field: value}), self.assertRaises(ValueError):
                self.module.inspect_package(*self.package())

    def test_incomplete_dual_and_replaced_catalog_rejected(self):
        self.package()
        with patch.dict(self.files):
            del self.files[self.prefix+'overlay-companion/manifest.json']
            with self.assertRaises(ValueError):
                self.module.companion_files(self.files, self.prefix, OVERLAY)
        with patch.dict(self.files, {self.prefix+'ribbon-companion/manifest.json': b'{}'}), self.assertRaises(ValueError):
            self.module.root_companions(*self.package())
        with patch.dict(self.sources, {'apps.js': self.prefix+'config.js'}), self.assertRaises(ValueError):
            self.module.root_companions(*self.package())

    def test_popup_cleanup_preserves_nine_receipts_and_rechecks_overlay(self):
        import clean_removal
        with patch.object(clean_removal, 'APPS', clean_removal.APPS[:9] + (OVERLAY,)):
            for layout, size in (('popup', 9), ('expanded', 10)):
                record = dict(root_layout=layout, packages={})
                device = Mock(spec=['absent'])
                clean_removal.remove_packages(device, record, Mock(), present=set())
                device.absent.assert_any_call(OVERLAY)
                self.assertEqual(len(record['packages']), size)
                clean_removal.validate_package_receipts(record)
                clean_removal.validate_package_receipts(dict(packages=record['packages']))
                with self.assertRaises(ValueError):
                    clean_removal.remove_packages(device, record, Mock(), present={OVERLAY}, resume=True)
                with self.assertRaises(ValueError):
                    clean_removal.validate_package_receipts(dict(record, root_layout='expanded' if size == 9 else 'popup'))

    def test_rollback_reinstalls_retired_popup_with_bound_terminal_receipt(self):
        import observed_install
        from tempfile import TemporaryDirectory
        module = self.module
        store = Mock(uid=0)
        journal = {}
        store.read, store.write = journal.get, journal.__setitem__
        tx = dict(id='f'*32)
        popup = ('1.0.0', {'popup': b'old'})
        overlay = ('2.0.0', {'overlay': b'new'})
        old = {module.RIBBON:popup, OVERLAY:None}
        new = {module.RIBBON:None, OVERLAY:overlay}
        installed = old.copy()
        events = []
        def check(root, target, uid, app):
            return installed[app] == target
        def install(app, path, *, timeout, on_ready):
            on_ready()
            events.append(('install', app))
            installed[app] = popup if app == module.RIBBON else overlay
            return dict(completed=True, event=dict(id=app, statusValue=30,
                details=dict(packageId=app, client='com.webos.lunasend-123',
                    ipkFile='/var/lib/clean-your-tv-installer/cytv-root-install-a/package.ipk')))
        def remove(app, *, timeout):
            events.append(('remove', app))
            installed[app] = None
            return dict(completed=True, event=dict(id=app, details=dict(packageId=app, state='removed')))
        with TemporaryDirectory() as work, patch.object(module, 'installed_companion', check), \
                patch.object(module, 'companion_archive', return_value=b'fixture'), \
                patch.object(observed_install, 'install', install), patch.object(observed_install, 'remove', remove):
            module.sync_root_companions(None, new, old, store, work, tx, False)
            self.assertEqual(installed, new)
            for _ in range(2):
                module.sync_root_companions(None, old, new, store, work, tx, True)
                self.assertEqual(installed, old)
        self.assertEqual(events, [('install', OVERLAY), ('remove', module.RIBBON),
                                  ('install', module.RIBBON), ('remove', OVERLAY)])
        self.assertEqual(len(journal), 4)

    def test_install_new_companion_before_retiring_old_in_either_direction(self):
        module = self.module
        for source, target in ((module.RIBBON, OVERLAY), (OVERLAY, module.RIBBON)):
            previous = {source: ('1.0.0', {}), target: None}
            desired = {source: None, target: ('1.0.1', {})}
            with patch.object(module, 'sync_companion') as sync:
                module.sync_root_companions(None, desired, previous, type('Store', (), {'uid':0}),
                                            None, {'id':'a'*32}, target == module.RIBBON)
                self.assertEqual([call.kwargs['app_id'] for call in sync.call_args_list], [target, source])
            with patch.object(module, 'sync_companion', side_effect=ValueError('unknown')) as sync:
                with self.assertRaisesRegex(ValueError, 'unknown'):
                    module.sync_root_companions(None, desired, previous, type('Store', (), {'uid':0}),
                                                None, {'id':'a'*32}, target == module.RIBBON)
                self.assertEqual(sync.call_count, 1)
                self.assertEqual(sync.call_args.kwargs['app_id'], target)

    def test_chooser_rechecked_before_startup_input_and_native_result_required(self):
        device = install_device.LocalDevice.__new__(install_device.LocalDevice)
        device.require_selected_runtime = Mock()
        device.validate_root_driver = Mock()
        device.require_lg_home_selected = Mock(side_effect=ValueError('selection changed'))
        with patch.object(install_device, 'APP', CARD), patch.object(
                install_device, 'read_journal', return_value={'companion': OVERLAY}), patch.object(
                deploy, 'python_command', return_value='/python'), patch.object(deploy, 'command') as command:
            with self.assertRaisesRegex(ValueError, 'selection changed'):
                device.record_external_home('/payload', 'a'*32)
            command.assert_not_called()
            device.require_lg_home_selected.side_effect = None
            command.return_value = {'result': {'external_home': 'home-chooser'}}
            with self.assertRaisesRegex(ValueError, 'startup_input_unconfirmed'):
                device.record_external_home('/payload', 'a'*32)
