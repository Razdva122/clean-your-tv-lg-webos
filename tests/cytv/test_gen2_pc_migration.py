"""Exercise the private desktop migration journal with observed child operations."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import json
import tempfile
import unittest

from cytv.errors import UserError
from cytv.state import Store


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name).resolve())
        self.profile = {'host': 'fixture.local', 'edition': 'no-root', 'connection': 'root-ssh', 'port': 22}
        self.installer = SimpleNamespace(store=self.store, profile=self.profile)
        self.store.save(self.profile)
        (self.store.device_dir(self.profile) / 'known_hosts').write_text('fixture')
        self.device = Mock()
        self.device.identity.return_value = 'a' * 64
        self.device.source.return_value = dict(edition='no-root', generation=2, resolution='1920x1080',
                                               engine='2.0.0', sha256='b' * 64)
        self.device.target.return_value = dict(self.device.source.return_value, sha256='c' * 64, engine='2.0.1')
        self.device.prepare_install_inputs.return_value = 'f' * 64
        self.boot = '11111111-1111-4111-8111-111111111111'
        self.device.capture_boot.side_effect = lambda op: dict(
            operation=op, kernel=self.boot, dev=5, ino=2276, uptime=7609.1,
            observed=2186.2, host_session=None)
        self.device.restarted.side_effect = lambda proof: None if self.boot is None else proof['kernel'] != self.boot
        self.device.clean_readback.return_value = True
        self.device.installed_readback.return_value = False
        self.settings = Mock()
        self.settings.capture.return_value = {'test': 'private Home settings'}
        self.settings.matches.return_value = False
        self.source_present = True
        self.settings.matches.side_effect = lambda _, backup: (
            backup == self.settings.capture.return_value if self.source_present else self.settings.matches.return_value)
        self.settings.restore.side_effect = lambda *a: setattr(self.settings.matches, 'return_value', True)
        self.confirm = Mock(return_value=True)

        def remove(pending, source):
            self.assertEqual(self.store.pending(self.profile), pending)
            self.source_present = False
            self.store.checkpoint(self.profile, stage='verified-clean', result={'removed':True, 'verified_clean':True})
            self.store.finish_clean_removal(self.profile)
            return {'removed':True, 'verified_clean':True}

        def install():
            store = self.installer.store
            for action in ('install', 'enable-system-updates'):
                store.begin(self.profile, action)
                store.finish(self.profile)
            self.device.installed_readback.return_value = True

        self.device.remove.side_effect = remove
        self.device.install.side_effect = install
        self.device.restart.side_effect = lambda proof: setattr(self, 'boot', '22222222-2222-4222-8222-222222222222')

    def migrate(self):
        from cytv.gen2_pc_migration import _run
        return _run(self.installer, self.device, self.settings, self.confirm)

    def test_public_entry_with_real_adapters_checks_edition_before_device_use(self):
        from cytv.gen2_pc_migration import run
        self.profile['edition'] = 'root'
        with self.assertRaisesRegex(UserError, 'saved No-root connection'):
            run(self.installer, confirm=self.confirm, reconnect=Mock())
        self.confirm.assert_not_called()

    def test_profile_capture_failure_precedes_consent_and_removal(self):
        self.settings.capture.side_effect = UserError('No supported profile transfer')
        with self.assertRaisesRegex(UserError, 'profile transfer'):
            self.migrate()
        self.confirm.assert_not_called()
        self.device.remove.assert_not_called()
        self.assertIsNone(self.store.pending(self.profile))

    def test_capture_that_does_not_match_origin_cannot_proceed(self):
        self.settings.matches.side_effect = None
        self.settings.matches.return_value = False
        with self.assertRaises(UserError):
            self.migrate()
        self.confirm.assert_not_called()
        self.device.remove.assert_not_called()

    def test_completed_migration_is_idempotent_and_private(self):
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.device.install.assert_called_once()
        self.device.remove.assert_called_once()
        self.settings.restore.assert_called_once()
        self.confirm.assert_called_once()
        self.assertNotIn('private Home settings', (self.store.device_dir(self.profile) / 'gen2-pc-migration.json').read_text())

    def test_reconnect_to_another_device_never_resumes(self):
        self.device.restart.side_effect = ConnectionError('connection lost')
        with self.assertRaises(ConnectionError):
            self.migrate()
        self.device.identity.return_value = 'd' * 64
        with self.assertRaises(UserError):
            self.migrate()
        self.device.install.assert_not_called()
        self.device.restart.assert_called_once()

    def test_unconfirmed_restart_not_repeated(self):
        self.device.restart.side_effect = None
        self.assertEqual(self.migrate()['phase'], 'restart-required')
        self.assertEqual(self.migrate()['phase'], 'restart-required')
        self.device.restart.assert_called_once()
        self.device.install.assert_not_called()

    def test_uncertain_install_is_not_repeated(self):
        self.device.install.side_effect = ConnectionError('interrupted without a receipt')
        with self.assertRaises(ConnectionError):
            self.migrate()
        with self.assertRaises(UserError):
            self.migrate()
        self.device.install.assert_called_once()
        self.settings.restore.assert_not_called()

    def test_resume_refuses_unrelated_installer_receipt(self):
        self.device.install.side_effect = ConnectionError('interrupted without a receipt')
        with self.assertRaises(ConnectionError):
            self.migrate()
        self.store.begin(self.profile, 'install')
        with self.assertRaises(UserError):
            self.migrate()
        self.device.resume_install.assert_not_called()

    def test_replaced_pending_diagnostic_identity_cannot_resume_original_child(self):
        def interrupt():
            self.installer.store.begin(self.profile, 'install', observer_operation='f' * 32)
            raise ConnectionError()
        self.device.install.side_effect = interrupt
        with self.assertRaises(ConnectionError):
            self.migrate()
        path = self.store.device_dir(self.profile) / 'operation.json'
        path.write_text(json.dumps(dict(self.store.pending(self.profile), diagnostic_id='e' * 32)))
        with self.assertRaises(UserError):
            self.migrate()
        self.device.resume_install.assert_not_called()

    def test_lost_active_setup_receipt_never_submits_another_setup(self):
        def interrupt():
            self.installer.store.begin(self.profile, 'install')
            self.installer.store.finish(self.profile)
            self.installer.store.begin(self.profile, 'enable-system-updates')
            raise ConnectionError()
        self.device.install.side_effect = interrupt
        with self.assertRaises(ConnectionError):
            self.migrate()
        self.store.finish(self.profile)
        with self.assertRaises(UserError):
            self.migrate()
        self.device.resume_provision.assert_not_called()

    def test_source_drift_while_pristine_removal_is_waiting_prevents_submission(self):
        self.device.remove.side_effect = ConnectionError('before removal began')
        with self.assertRaises(ConnectionError):
            self.migrate()
        self.device.source.return_value = dict(self.device.source.return_value, sha256='1'*64)
        with self.assertRaises(UserError):
            self.migrate()
        self.device.remove.assert_called_once()

    def test_altered_capsule_refused_before_confirmation_on_resume(self):
        self.confirm.return_value = False
        self.assertEqual(self.migrate()['phase'], 'declined')
        directory = self.store.device_dir(self.profile)
        self.assertIsNone(self.store.pending(self.profile))
        (backup,) = directory.glob('capsule-*.json')
        backup.write_bytes(b'{}')
        self.confirm.return_value = True
        with self.assertRaises(UserError):
            self.migrate()
        self.confirm.assert_called_once()
        self.device.remove.assert_not_called()

    def test_known_install_continues_the_original_receipt_and_only_provisions_once(self):
        def interrupt():
            self.installer.store.begin(self.profile, 'install', observer_operation='a'*32)
            raise ConnectionError('original child pending')
        self.device.install.side_effect = interrupt
        with self.assertRaises(ConnectionError):
            self.migrate()
        expected = self.store.pending(self.profile)
        def resume(receipt):
            self.assertEqual(expected, receipt)
            self.installer.store.finish(self.profile)
        self.device.resume_install.side_effect = resume
        def provision(operation):
            self.assertEqual(len(operation), 32)
            self.installer.store.begin(self.profile, 'enable-system-updates')
            self.installer.store.finish(self.profile)
            self.device.installed_readback.return_value = True
        self.device.resume_provision.side_effect = provision
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.device.install.assert_called_once()
        self.device.resume_install.assert_called_once_with(expected)
        self.device.resume_provision.assert_called_once()
        self.settings.restore.assert_called_once_with(self.installer, self.settings.capture.return_value)
        self.assertIsNone(self.store.pending(self.profile))

    def test_changed_target_while_install_child_is_pending_is_refused(self):
        def interrupt():
            self.installer.store.begin(self.profile, 'install')
            raise ConnectionError()
        self.device.install.side_effect = interrupt
        with self.assertRaises(ConnectionError):
            self.migrate()
        expected = self.store.pending(self.profile)
        self.device.target.return_value['sha256'] = 'e'*64
        with self.assertRaises(UserError):
            self.migrate()
        self.assertEqual(self.store.pending(self.profile), expected)
        self.device.resume_install.assert_not_called()

    def interrupt_closed_setup(self):
        original_finish = self.store.finish
        def finish(profile):
            if self.store.pending(profile)['action'] == 'enable-system-updates':
                self.device.installed_readback.return_value = True
                raise ConnectionError('process stopped before verified receipt retirement')
            return original_finish(profile)
        with patch.object(self.store, 'finish', side_effect=finish), self.assertRaises(ConnectionError):
            self.migrate()

    def test_verified_setup_receipt_is_retired_without_restarting_its_worker(self):
        self.interrupt_closed_setup()
        setup_id = self.store.pending(self.profile)['diagnostic_id']
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.device.install.assert_called_once()
        self.device.resume_install.assert_not_called()
        self.device.resume_provision.assert_not_called()
        self.device.installed_readback.assert_called_with(setup_id)

    def test_changed_completed_setup_receipt_is_retained_for_review(self):
        self.interrupt_closed_setup()
        self.store.checkpoint(self.profile, stage='unexpected')
        with self.assertRaises(UserError):
            self.migrate()
        self.assertEqual(self.store.pending(self.profile)['stage'], 'unexpected')
        self.device.resume_install.assert_not_called()

    def test_missing_reboot_evidence_is_not_an_observed_new_kernel(self):
        self.device.restart.side_effect = lambda proof: setattr(self, 'boot', None)
        with self.assertRaises(UserError):
            self.migrate()
        self.device.install.assert_not_called()
        self.device.restart.assert_called_once()

    def test_complete_receipt_cannot_report_newly_missing_product_as_verified(self):
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.device.installed_readback.return_value = False
        with self.assertRaises(UserError):
            self.migrate()
        self.device.install.assert_called_once()
        self.settings.restore.assert_called_once()

    def test_completed_profile_rejects_a_different_desktop_payload_before_removal(self):
        self.assertEqual(self.migrate()['phase'], 'complete')
        directory = self.store.device_dir(self.profile)
        plan = directory / 'gen2-pc-migration.json'
        original = plan.read_bytes()
        self.device.target.return_value = dict(self.device.target.return_value, sha256='e'*64)
        self.device.reset_mock()
        self.settings.reset_mock()
        with self.assertRaises(UserError):
            self.migrate()
        self.assertEqual(plan.read_bytes(), original)
        self.device.remove.assert_not_called()
        self.device.install.assert_not_called()
        self.settings.restore.assert_not_called()

    def test_completed_migration_respects_later_settings_edits(self):
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.settings.matches.return_value = False
        self.assertEqual(self.migrate(), {'phase':'complete','previously_verified':True})
        self.settings.restore.assert_called_once()

    def test_declined_plan_picks_up_changed_settings_before_fresh_approval(self):
        self.confirm.return_value = False
        self.assertEqual(self.migrate()['phase'], 'declined')
        self.settings.capture.return_value = {'test':'new owner setting'}
        self.confirm.return_value = True
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.settings.restore.assert_called_once_with(self.installer, {'test':'new owner setting'})

    def test_boot_before_removal_does_not_satisfy_post_removal_restart(self):
        self.confirm.return_value = False
        self.assertEqual(self.migrate()['phase'], 'declined')
        self.confirm.return_value = True
        self.device.capture_boot.assert_not_called()
        self.boot = '33333333-3333-4333-8333-333333333333'
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.device.restart.assert_called_once()

    def test_foreign_restart_proof_refused_even_if_kernel_has_changed(self):
        self.device.restart.side_effect = ConnectionError('interrupted at restart')
        with self.assertRaises(ConnectionError):
            self.migrate()
        journal = self.store.device_dir(self.profile) / 'gen2-pc-migration.json'
        plan = json.loads(journal.read_bytes())
        self.device.restart.assert_called_once_with(plan['boot'])
        plan['boot']['operation'] = 'a' * 32
        journal.write_text(json.dumps(plan))
        self.device.restarted.side_effect = None
        self.device.restarted.return_value = True
        with self.assertRaises(UserError):
            self.migrate()
        self.device.install.assert_not_called()

    def test_fresh_install_returns_only_after_supervisor_and_settings_readback(self):
        self.settings.restore.side_effect = None
        with self.assertRaises(UserError):
            self.migrate()
        self.settings.matches.return_value = True
        self.assertEqual(self.migrate()['phase'], 'complete')
        self.device.install.assert_called_once()
        self.assertEqual(self.settings.restore.call_count, 2)

    def test_graphics_must_match_even_with_valid_descriptors(self):
        self.device.target.return_value['resolution'] = '1280x720'
        with self.assertRaises(UserError):
            self.migrate()
        self.device.remove.assert_not_called()
        self.device.source.return_value['resolution'] = '1280x720'
        self.assertEqual(self.migrate()['phase'], 'complete')
