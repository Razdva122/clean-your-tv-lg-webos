"""The recovery screen and standard export share the facts of this attempt."""
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import diagnostics, state
from cytv.errors import UserError
from cytv.desktop import DesktopConsole


class RecoveryEvidenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = state.Store(directory.name)
        self.profile = state.target('192.0.2.1', 'root')
        self.events = []
        self.write = DesktopConsole(lambda kind, value: self.events.append((kind, value)))

    def report(self, pending=None, status=None, error=None, action='recover', info=None):
        self.store.diagnostic_pending = pending
        path = diagnostics.create_report(self.store, action, self.profile, action, error, info,
                                         status=status, present_recovery=self.write.recovery_evidence)
        facts = json.loads(path.read_text())['recovery_evidence']
        self.assertIn(('recovery-evidence', facts), self.events)
        return facts

    def test_new_installer_opening_an_older_receipt_requires_fresh_tv_evidence(self):
        pending = {'action':'activate-root', 'stage':'enable', 'activation_restore':'verified',
                   'installer_version':'0.24.0', 'private_field':'PRIVATE'}
        self.store.save(self.profile)
        self.store.begin(self.profile, **pending)
        # Reopen the same saved profile in a new installer process.
        self.store = state.Store(self.store.root)
        pending = self.store.pending(self.profile)
        with patch.object(diagnostics, '__version__', '0.27.1'):
            facts = self.report(pending)
        self.assertEqual(facts['home'], 'Home routing is unknown.')
        self.assertEqual(facts['packages'], 'Package state is unknown.')
        self.assertIn('Home control', facts['remaining'])
        self.assertIn('TV', facts['check'])
        self.assertNotIn('PRIVATE', json.dumps(facts))

    def test_lost_reply_after_submission_does_not_authorize_replay(self):
        pending = {'action':'install', 'stage':'coordinator-submitted', 'product_operation':'a' * 32}
        status = {'device':{'product':{'operation':'a' * 32, 'state':'recovery_required',
                                       'stage':'root-updater', 'home_changed':False,
                                       'resume_reason':'package-terminal-unverified', 'can_resume':False}}}
        facts = self.report(pending, status)
        self.assertEqual(facts['home'], 'Home routing is unknown.')
        self.assertEqual(facts['packages'], 'Package state is unknown.')
        self.assertIn('Root Updater', facts['remaining'])
        self.assertIn('terminal result', facts['check'])
        self.assertNotIn('retry', facts['next_step'].lower())

    def test_restarted_update_separates_boot_proof_from_rollback_outcome(self):
        for reason, check in [('restart-unverified', 'restart'), ('root-update-rollback-outcome-unknown', 'rollback')]:
            with self.subTest(reason=reason):
                facts = self.report(action='recover-root-update', error=UserError('PRIVATE', reason_code=reason))
                self.assertIn(check, facts['check'].lower())
                self.assertEqual(facts['home'], 'Home routing is unknown.')
                self.assertEqual(facts['packages'], 'Package state is unknown.')
                self.assertNotIn('PRIVATE', json.dumps(facts))

    def test_updater_check_requires_a_matching_operation_and_a_known_traceback(self):
        pending = dict(action='install', stage='coordinator-submitted', product_operation='a' * 32)
        product = dict(operation='a' * 32, state='recovery_required', stage='root-updater',
                       home_changed=False, can_resume=False)
        observed = {'device': {'product': product}, 'pending': pending}
        for detail in ({'journal':'complete'}, {'check':'stock-home-routing'},
                       {'boundary':'preflight', 'check':'PRIVATE'}):
            product['updater_failure'] = detail
            facts = self.report(pending, observed, action='status')
            self.assertNotIn('stock-home-routing', facts['check'])
            self.assertNotIn('PRIVATE', json.dumps(facts))
            self.assertEqual(facts['packages'], 'Package state is unknown.')
        product['updater_failure'] = {'boundary':'preflight', 'check':'stock-home-routing'}
        facts = self.report(pending, observed, action='status')
        self.assertIn('stock-home-routing', facts['check'])
        product['operation'] = 'b' * 32
        facts = self.report(pending, observed, action='status')
        self.assertNotIn('stock-home-routing', facts['check'])
        self.assertIn('reservation', facts['check'])

    def test_active_updater_refusal_displays_only_the_known_exception_type(self):
        product = dict(operation='a' * 32, state='recovery_required', stage='root-updater',
                       home_changed=False, can_resume=False, failure={'exception_type':'PRIVATE'})
        observed = {'device': {'product': product}, 'pending': None, 'active_operation': 'a' * 32}
        facts = self.report(status=observed, action='status')
        self.assertNotIn('PRIVATE', json.dumps(facts))
        product['failure'] = {'exception_type':'ValueError', 'message':'PRIVATE'}
        facts = self.report(status=observed, action='status')
        self.assertIn('ValueError', facts['check'])
        self.assertIn('reservation', facts['check'])
        self.assertNotIn('PRIVATE', json.dumps(facts))

    def test_receipt_mismatch_cannot_lend_old_readback_or_continuation(self):
        old = {'action':'activate-root', 'stage':'enable'}
        pending = dict(old, stage='launch')
        status = {'pending':old, 'can_resume_root_setup':True,
                  'device':{'apps':[{'id':'com.cleanyourtv.root.preview','version':'1.0.0'}]}}
        facts = self.report(pending, status)
        self.assertEqual(facts['packages'], 'Package state is unknown.')
        self.assertEqual(facts['next_step'], 'Check TV status')

    def test_resume_rejected_migration_never_reports_an_upgrade_or_requests_activation(self):
        from cytv import no_root_migration, no_root_rollback, recovery
        installer = Mock(profile=state.target('192.0.2.1', 'no-root'), tv_info={})
        pending = dict(action='install', maintenance=no_root_migration.ORDER, observer_operation='a'*32,
                       recovery_protocol='no-root-original-stream-v1')
        installer.store.pending.return_value = pending
        status = dict(pending=pending, no_root_ready=True, migration_rollback=True,
                      device={'observer':{'operation':'a'*32}})
        installer.continue_no_root.return_value = {'rolled_back':'no-root'}
        ask = Mock(side_effect=['n', 'y'])
        recovery.recover(installer, ask, self.write, initial_observation=status)
        installer.continue_no_root.assert_not_called()
        recovery.recover(installer, ask, self.write, initial_observation=status)
        installer.continue_no_root.assert_called_once_with(pending)
        self.assertIn(no_root_rollback.QUESTION, ask.call_args.args[0])
        completed = [value['summary'] for event, value in self.events
                     if event == 'recovery-plan' and value['state'] == 'complete']
        self.assertEqual(completed, [no_root_rollback.RESTORED])

    def test_no_root_lost_reply_keeps_catalog_and_terminal_result_independent(self):
        self.profile = state.target('192.0.2.1', 'no-root')
        pending = {'action':'install', 'stage':'pending', 'recovery_protocol':'no-root-original-stream-v1',
                   'observer_operation':'a' * 32}
        status = {'pending':pending, 'no_root_ready':False, 'no_root_reason':'original-terminal-unknown',
                  'device':{'observer':{'operation':'a' * 32, 'slots':[{'submission':'claimed-possibly-submitted',
                            'terminal':'none', 'readback':'not-checked'}]},
                            'apps':[{'id':'com.gathin.tvhome','version':'1.2.3'},
                                    {'id':'PRIVATE','version':'1.2.3'}]}}
        facts = self.report(pending, status)
        self.assertEqual(facts['packages'], 'Listed in the TV catalog: home 1.2.3')
        self.assertIn('terminal result', facts['check'])
        self.assertEqual(facts['next_step'], 'Save diagnostic report…')
        self.assertNotIn('PRIVATE', json.dumps(facts))

    def test_root_submission_checkpoint_cannot_substitute_for_a_tv_stage(self):
        pending = dict(action='install', stage='coordinator-submitted', product_operation='a' * 32,
                       requires_updater=True, recovery_protocol='root-final-readback-v1')
        product = dict(operation='a' * 32, state='recovery_required', stage='blocked', can_resume=False)
        observed = {'device': {'product': product}, 'pending': pending}
        for read in ('missing', 'unsafe', 'unavailable', 'inconsistent'):
            with self.subTest(read=read):
                product['passive'] = {'schema':1, 'status':read}
                facts = self.report(pending, observed, action='status')
                self.assertEqual(facts['remaining'], 'Unknown')
                self.assertNotIn('terminal result', facts['check'])
        product.pop('passive')
        product.update(stage='readback', resume_reason='current-package-files-unverified')
        facts = self.report(pending, observed)
        self.assertEqual(facts['remaining'], 'Final installation check')
        self.assertEqual(facts['check'], 'Installed applications could not be verified.')
        product.update(operation='c' * 32)
        facts = self.report(pending, observed)
        self.assertEqual(facts['remaining'], 'Unknown')
        self.assertIn('reservation', facts['check'])

    def test_root_upload_has_no_terminal_or_timeout_evidence_by_itself(self):
        pending = dict(action='install', stage='coordinator-upload', product_operation='a' * 32,
                       requires_updater=True, recovery_protocol='root-final-readback-v1')
        facts = self.report(pending)
        self.assertIn('Uploading Root', facts['remaining'])
        self.assertEqual(facts['check'], 'TV upload could not be verified.')
        self.assertEqual(facts['next_step'], 'Check TV status')
        self.assertEqual(facts['packages'], 'Package state is unknown.')

    def test_known_route_does_not_imply_package_or_physical_button_acceptance(self):
        pending = {'action':'activate-root', 'stage':'enable'}
        device = {'result':{'recovery':{'integrity_verified':True}, 'intent':{'enabled':False},
                  'guardian_active':False, 'effective':{'sam_home':'com.webos.app.home',
                  'profiles':{'idleApp':{'appId':'com.webos.app.home'},
                              'defaultApps':{'categories':{'home':'com.webos.app.home'}}}}}}
        facts = self.report(pending, {'device':device})
        self.assertEqual(facts['home'], 'Routing to LG Home was verified.')
        self.assertEqual(facts['packages'], 'Package state is unknown.')

    def test_removal_preserves_specific_current_home_readback_without_raw_device_data(self):
        error = UserError('PRIVATE', reason_code='cleanup-check-failed')
        error.cleanup_readback = {'check':'home-profiles', 'reason':'destination-unverified', 'raw':'PRIVATE'}
        pending = {'action':'uninstall', 'recovery_protocol':'clean-removal-v1', 'stage':'private-cleanup'}
        facts = self.report(pending, error=error)
        self.assertEqual(facts['check'], 'TV readback: home-profiles (destination-unverified)')
        self.assertNotIn('PRIVATE', json.dumps(facts))

    def test_partial_install_preserves_verified_packages_before_home_is_checked(self):
        facts = self.report({'action':'install', 'stage':'setup'},
                            info={'setup_outcome':{'packages':'verified', 'home_button':'not-tested'}})
        self.assertEqual(facts['packages'], 'Installed packages are verified.')
        self.assertEqual(facts['home'], 'Home routing is unknown.')

    def test_saved_restart_stage_requires_current_check_before_another_power_cycle(self):
        pending = {'action':'uninstall', 'recovery_protocol':'clean-removal-v1', 'stage':'restart-required',
                   'removal_reason':'restart-required'}
        facts = self.report(pending)
        self.assertEqual(facts['check'], 'Check the TV state before deciding whether a restart is needed.')
        self.assertEqual(facts['next_step'], 'Check TV status')
