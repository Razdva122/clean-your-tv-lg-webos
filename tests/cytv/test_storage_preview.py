"""The desktop estimate must never enter setup, including on a large TV."""
from contextlib import ExitStack
import os
import threading
import time
import unittest
from unittest.mock import ANY, Mock, patch

from cytv import operations, state, storage
from tests.cytv import test_operations
from tests.cytv.test_lightweight import install_media

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6.QtWidgets import QApplication, QComboBox, QPushButton
    from cytv.gui import Wizard
except ImportError:
    Wizard = None


@unittest.skipIf(Wizard is None, 'Desktop dependencies are optional')
class StoragePreviewTests(unittest.TestCase):
    def setUp(self):
        from cytv import i18n
        self.addCleanup(i18n.set_language, i18n.language_choice())
        self.app = QApplication.instance() or QApplication([])
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(i18n, 'system_languages', return_value=['en']))
        fixture = test_operations.OperationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.store = fixture.store
        self.profile = state.target('192.0.2.10', 'no-root')
        self.store.save(self.profile)
        self.store.save(state.target('192.0.2.11', 'root'))
        self.store.save(state.target('192.0.2.12', 'no-root', connection='root-ssh'))
        self.remote = test_operations.Remote()
        self.remote.close = Mock()
        self.installer = fixture.installer(self.remote)
        install_media(self.installer, 45000)
        (fixture.payload / 'fallback.png').write_bytes(b'fallback')
        stack.enter_context(patch('cytv.state.default_dir', return_value=self.store.root))
        stack.enter_context(patch('cytv.cli.payload_dir', return_value=fixture.payload))
        stack.enter_context(patch('cytv.package.verify_payload', return_value=self.installer.manifest))
        self.connect = stack.enter_context(patch('cytv.transport.SSH.connect', return_value=self.remote))
        self.ssap = stack.enter_context(patch('cytv.storage_preview.SSAP'))
        self.tv = self.ssap.return_value.__enter__.return_value
        self.tv.inventory.return_value = fixture.inventory
        self.tv.inputs_available = self.tv.clear_media_catalogs = True
        self.device = stack.enter_context(patch('cytv.no_root_cleanup._device', return_value=dict(
            present=[], blocked=[], root_present=[], footprints=[], startup_services=[], staging_ids=[],
            legacy_registered=[], resident_installer=False, protected_targets=[], external_update_hint=None)))
        self.runner = Mock()
        self.forbidden = [self.runner] + [stack.enter_context(patch(name)) for name in (
            'cytv.operations.Installer.install', 'cytv.no_root_observer.begin', 'cytv.no_root_observer.invoke',
            'cytv.state.Store.begin', 'cytv.state.Store.finish', 'cytv.state.Store.reconcile_removed_profiles',
            'cytv.storage.InstallBudget.select_staging', 'cytv.storage.install')]
        self.free = 45000
        run = self.remote.run

        def read(command, **kwargs):
            if command == 'LC_ALL=C df -Pk /media/developer':
                return f'/dev/apps 200000 10000 {self.free} 10% /media/developer'
            return run(command, **kwargs)

        self.remote.run = read
        self.w = Wizard(run=self.runner)
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.maintenance_toggle.click()

    def button(self, name):
        return next(b for b in self.w.form.findChildren(QPushButton) if b.text() == name)

    def select(self):
        self.button('Check storage only').click()
        choices = self.w.form.findChild(QComboBox)
        self.assertEqual(choices.count(), 2)
        self.assertFalse(self.button('Check storage only').isEnabled())
        choices.setCurrentIndex(1)

    def check(self):
        self.select()
        self.button('Check storage only').click()
        return self.finish()

    def finish(self):
        deadline = time.monotonic() + 45
        while self.w.running and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.01)
        self.assertFalse(self.w.running)
        self.assertEqual([b.text() for b in self.w.form.findChildren(QPushButton)], ['Back to start'])
        for call in self.forbidden:
            call.assert_not_called()
        self.assertFalse(self.remote.uploads)
        for kind, command, *_ in self.remote.calls:
            if kind == 'luna':
                self.assertTrue(command.endswith(('/getSystemInfo', '/dev/listApps', '/getAppInfo')), command)
            else:
                self.assertEqual(kind, 'run')
                self.assertTrue(command.startswith(('LC_ALL=C df -Pk ', 'if [ -e ')), command)
        if self.connect.called:
            self.assertIs(self.connect.call_args.kwargs['persist'], False)
            self.remote.close.assert_called_once()
        if self.ssap.called:
            self.assertIs(self.ssap.call_args.kwargs['reuse_only'], True)
        return self.w.content.toPlainText()

    def unified_preview(self, free):
        from tests.cytv.test_unified_packages import member
        self.free = free
        self.installer.manifest.clear()
        self.installer.manifest.update(unified_no_root=True, canonical_root=True)
        bundles = {'launcher.ipk': member('1920x1080'), 'helper.ipk': member()}
        with patch('cytv.unified_no_root.packages', return_value=(bundles, {}, {})) as packages:
            text = self.check()
        packages.assert_called_once_with(ANY, '1920x1080')
        self.ssap.assert_not_called()
        self.device.assert_not_called()
        self.assertNotIn('1080p package', text)
        self.assertIn('Full No-root package', text)
        return text

    def test_unified_pair_fits_without_legacy_media_or_pairing(self):
        self.assertIn('No measured shortfall.', self.unified_preview(45000))

    def test_unified_shortfall_keeps_estimate_without_compact_offer(self):
        text = self.unified_preview(1024)
        self.assertIn('/media/developer', text)
        self.assertIn('available 1.0 MiB', text)
        self.assertNotIn('No measured shortfall.', text)

    def test_missing_unified_pair_never_falls_back_to_legacy_media(self):
        self.installer.manifest.update(unified_no_root=True)
        text = self.check()
        self.assertIn('Use a complete installer build.', text)
        self.assertNotIn('Storage estimate (', text)
        self.ssap.assert_not_called()
        self.device.assert_not_called()

    def test_fits_without_staging(self):
        self.free = 160000
        text = self.check()
        self.assertIn('No measured shortfall.', text)
        self.assertNotIn('1080p package', text)
        self.device.assert_not_called()

    def test_full_shortfall_only(self):
        text = self.check()
        self.assertIn('Full No-root package', text)
        self.assertIn('1080p package', text)
        self.assertIn('No measured shortfall.', text)
        self.device.assert_called_once_with(ANY, 'inventory', guard=True, pending={})

    def test_both_shortfalls(self):
        self.free = 16000
        self.assertIn(storage.MEDIA_BLOCKERS['compact-shortfall'], self.check())

    def test_existing_package(self):
        self.remote.installed.append({'id': operations.HOME, 'version': '1.2.2'})
        self.assertIn(storage.MEDIA_BLOCKERS['installation-state'], self.check())
        self.device.assert_not_called()

    def test_unlisted_files_block_the_offer_after_the_full_estimate(self):
        run = self.remote.run
        self.remote.run = lambda command, **kw: (
            'CYTV_REMAINS' if 'CYTV_REMAINS' in command else run(command, **kw))
        text = self.check()
        self.assertIn('Storage estimate (/media/developer)', text)
        self.assertIn(storage.MEDIA_BLOCKERS['installation-state'], text)
        self.assertNotIn('1080p package', text)
        self.device.assert_not_called()

    def test_public_only_legacy_view_previews_compact_without_staging(self):
        from cytv.no_root_cleanup import APPS
        self.device.return_value.update(legacy_layout=True, legacy_registrations_unverified=True,
                                        legacy_public_only=True, legacy_registration_absent=list(APPS[:3]))
        text = self.check()
        self.assertIn('1080p package', text)
        self.assertIn('No measured shortfall.', text)

    def test_unverified_legacy_registry_explains_the_block_without_staging(self):
        self.device.return_value.update(legacy_layout=True, legacy_registrations_unverified=True)
        text = self.check()
        self.assertIn(storage.MEDIA_DETAILS['legacy-unverified'], text)
        self.assertNotIn('1080p package', text)

    def test_incomplete_inventory(self):
        self.tv.clear_media_catalogs = False
        self.assertIn(storage.MEDIA_BLOCKERS['app-catalogs'], self.check())
        self.device.assert_not_called()

    def test_unknown_capacity(self):
        self.free = 'unknown'
        self.assertIn('Available TV storage could not be determined', self.check())
        self.device.assert_not_called()

    def test_cancel_before_connection(self):
        self.select()
        self.button('Cancel').click()
        self.connect.assert_not_called()
        self.runner.assert_not_called()

    def test_cancel_during_connection(self):
        self.select()
        release = threading.Event()
        self.connect.side_effect = lambda *a, **kw: (release.wait(5), self.remote)[1]
        self.button('Check storage only').click()
        self.w.cancel.click()
        release.set()
        self.finish()
        self.assertEqual(self.w.title.text(), 'Cancelled')
        self.ssap.assert_not_called()

    def test_missing_pairing_never_prompts_or_reconnects(self):
        from cytv.errors import UserError
        self.ssap.return_value.__enter__.side_effect = UserError('PRIVATE', reason_code='pairing-required')
        text = self.check()
        self.assertIn('No saved TV remote-control pairing is available.', text)
        self.assertNotIn('PRIVATE', text)
        self.assertEqual(self.ssap.call_count, 1)
        self.device.assert_not_called()

    def test_missing_inputs(self):
        self.tv.inputs_available = False
        self.assertIn(storage.MEDIA_BLOCKERS['tv-inputs'], self.check())
        self.device.assert_not_called()

    def test_pending_unchanged_before_connect(self):
        receipt = self.store.device_path(self.profile) / 'operation.json'
        receipt.write_text('{"action":"install"}')
        original = receipt.read_bytes()
        self.assertIn('Previous operation is unresolved.', self.check())
        self.assertEqual(receipt.read_bytes(), original)
        self.connect.assert_not_called()
