import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cytv import cli, diagnostics, state


class DiagnosticTests(unittest.TestCase):
    def test_update_action_and_incomplete_bootstrap_survive_history_and_draft(self):
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('tv.local', 'root')
            for action, reason in [('update-root', 'pending-operation'), ('install', 'system-updates-incomplete')]:
                report = json.loads(diagnostics.create_report(store, action, profile, action,
                                    UserError('PRIVATE', reason_code=reason)).read_text())
                self.assertEqual(report['reason_code'], reason)
                history = diagnostics.context.failure_summary(report)
                self.assertEqual((history['action'], history['phase'], history['reason_code']), (action, action, reason))
                draft = diagnostics.issue_draft(report)['body']
                self.assertIn('Observed operation: ' + action, draft)
                self.assertIn('Reason: ' + reason, draft)
                self.assertNotIn('PRIVATE', draft)

    def test_restart_observations_are_allowlisted_in_saved_and_status_reports(self):
        from cytv.recovery_state import removal_summary
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('tv.local', 'no-root')
            store.request_clean_removal(profile)
            sample = {'kernel_changed': False, 'uptime_reset': True, 'proof_kind': 'kernel-uptime',
                      'uptime_cs': 25720, 'proc_enumerated': False, 'opaque_interpreter': True,
                      'decision': 'observation-blocked', 'phase': 'final-readback',
                      'catalog_conflicts': ['ribbon', 'PRIVATE-APP', 'helper-service', {}],
                      'process_matches': ['renewal-service', 'PRIVATE-PATH', 'helper-service', 'renewal-service', {}],
                      'pid': 12345, 'cmdline': 'PRIVATE-COMMAND', 'boot_id': 'PRIVATE-BOOT',
                      'previous_present': 1, 'unknown': 'PRIVATE-VALUE'}
            store.checkpoint(profile, stage='restart-required', cleanup_restart_evidence=sample)
            pending = store.pending(profile)
            expected = {'kernel_changed': False, 'uptime_reset': True, 'proof_kind': 'kernel-uptime',
                        'proc_enumerated': False, 'opaque_interpreter': True,
                        'decision': 'observation-blocked', 'phase': 'final-readback',
                        'catalog_conflicts': ['ribbon'],
                        'process_matches': ['helper-service', 'renewal-service']}
            report = json.loads(diagnostics.create_report(store, 'uninstall', profile, 'uninstall',
                status={'removal': dict(removal_summary(pending), restart_evidence=sample)}).read_text())
            self.assertEqual(report['pending']['stage'], 'restart-required')
            self.assertEqual(report['removal']['restart_evidence'], expected)
            self.assertEqual(report['status']['removal']['restart_evidence'], expected)
            self.assertNotIn('PRIVATE-', json.dumps(report))
            store.checkpoint(profile, cleanup_restart_evidence={'phase': 'PRIVATE-PHASE', 'decision': []})
            self.assertNotIn('restart_evidence', removal_summary(store.pending(profile)))

    def test_restart_unverified_reason_is_preserved(self):
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('tv.local', 'no-root')
            store.request_clean_removal(profile)
            error = UserError('fixture', reason_code='restart-unverified')
            report = json.loads(diagnostics.create_report(store, 'uninstall', profile,
                                'uninstall', error).read_text())
            self.assertEqual(report['reason_code'], 'restart-unverified')

    def test_current_verified_removal_report_does_not_request_another_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('tv.local', 'root')
            store.diagnostic_removal = {'recovery_protocol':'clean-removal-v1',
                'stage':'verified-clean', 'removal_reason':'removal-verified'}
            proof = {'removed':True, 'verified_clean':True, 'private_cleanup_verified':True}
            def report(error=None, status=None):
                return json.loads(diagnostics.create_report(store, 'uninstall', profile,
                    'uninstall', error, status=status).read_text())
            current = report(status=proof)
            self.assertEqual(current['removal']['state'], 'verified-clean')
            self.assertEqual(current['removal']['reason'], 'removal-verified')
            self.assertIsNone(current['pending'])
            # Saved success or an incomplete/failed new observation is not fresh proof.
            for status in (None, {}, dict(proof, verified_clean=1),
                           dict(proof, private_cleanup_verified=False), dict(proof, restart_required=True)):
                self.assertEqual(report(status=status)['removal']['reason'], 'removal-recheck-required')
            self.assertEqual(report(RuntimeError('interrupted'), proof)['removal']['reason'], 'removal-recheck-required')
            store.request_clean_removal(profile)
            self.assertNotEqual(report(status=proof)['removal']['state'], 'verified-clean')

    def test_issue_draft_distinguishes_completed_install_from_failed_home_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('tv.local', 'no-root')
            checks = {'packages': {'status': 'pass'}}
            for home_status in ('fail', 'pass', 'skipped', None):
                with self.subTest(home_status=home_status):
                    if home_status is not None:
                        checks['home-button'] = {'status': home_status}
                    else:
                        checks.pop('home-button')
                    path = diagnostics.create_report(
                        store, 'install', profile, 'install-complete', checks=checks)
                    draft = diagnostics.load_issue_draft(path, 'install')
                    self.assertIn('Last verified outcome: Installation completed', draft['body'])
                    self.assertEqual('Reason: home-button-check-failed' in draft['body'], home_status == 'fail')
                    self.assertEqual('Home button check: failed' in draft['body'], home_status == 'fail')
                    self.assertEqual('home button check failed' in draft['title'], home_status == 'fail')

    def test_issue_draft_does_not_infer_cause_in_older_report(self):
        report = {'schema': 1, 'cytv_version': '0.13.0', 'edition': 'root',
                  'action': 'doctor', 'phase': 'ssh-connect',
                  'pending': {'action': 'install', 'stage': 'pending'},
                  'error_type': 'OSError', 'reason_code': 'ssh-timeout'}
        draft = diagnostics.issue_draft(report)
        self.assertEqual(draft['title'], '[cytv] Root doctor: ssh connect (ssh timeout)')
        self.assertIn('Goal: install', draft['body'])
        self.assertIn('Observed phase: ssh-connect', draft['body'])
        self.assertIn('Reason: ssh-timeout', draft['body'])
        self.assertNotIn('Earlier failure:', draft['body'])
        self.assertIn('Last passed check: unknown', draft['body'])

    def test_issue_draft_promotes_doctor_blocker_after_ssh_recovers(self):
        for history in ('previous_attempt_failure', 'first_failure'):
            for earlier in ('ssh-authentication', 'ssh-timeout'):
                with self.subTest(history=history, earlier=earlier):
                    report = {
                        'action': 'doctor', 'phase': 'preflight', 'edition': 'root',
                        'cytv_version': '0.26.3', 'reason_code': 'root-requirements',
                        'checks': {'ssh': 'pass', 'python3': 'fail', 'root-user': 'pass'},
                        'last_passed_check': 'root-user',
                        history: {'action': 'install', 'phase': 'ssh-connect',
                                  'reason_code': earlier, 'cytv_version': '0.26.2'},
                    }
                    draft = diagnostics.issue_draft(report)
                    self.assertIn('Root doctor: preflight (root requirements)', draft['title'])
                    self.assertIn('TV Python runtime check failed', draft['title'])
                    for line in ('Goal: install', 'Observed operation: doctor', 'Installer version: 0.26.3',
                                 'Reason: root-requirements', 'Failed checks: TV Python executable',
                                 'Last passed check: root-user', 'Earlier failure: install at ssh-connect (' + earlier + ')'):
                        self.assertIn(line, draft['body'])

    def test_latest_check_uses_observations_instead_of_checklist_display_order(self):
        from cytv.checks import CheckList
        from cytv.diagnostic_context import failure_summary
        checks = CheckList()
        checks.prepare('root', 'doctor')
        checks.update('node-version', 'pass')
        checks.update('ssh', 'pass')
        checks.update('node-version', 'pass')   # Independent recheck.
        with tempfile.TemporaryDirectory() as tmp:
            report = json.loads(diagnostics.create_report(state.Store(tmp), 'doctor', None,
                                'preflight', checks=checks).read_text())
            self.assertEqual(report['last_passed_check'], 'node-version')
            checks.update('node-version', 'fail')   # Its earlier pass no longer applies.
            report = json.loads(diagnostics.create_report(state.Store(tmp), 'doctor', None,
                                'preflight', checks=checks).read_text())
        self.assertEqual(report['last_passed_check'], 'ssh')
        self.assertEqual(failure_summary(report)['last_passed_check'], 'ssh')
        legacy = dict(report, checks={'node-version': 'pass', 'ssh': 'pass'})
        del legacy['last_passed_check']
        for value in (legacy, dict(legacy, last_passed_check='private-address'),
                      dict(legacy, last_passed_check=['ssh']), dict(report, last_passed_check='node-version')):
            self.assertIn('Last passed check: unknown', diagnostics.issue_draft(value)['body'])

    def test_independent_status_and_incomplete_doctor_do_not_inherit_install_result(self):
        previous = {'action': 'install', 'phase': 'ssh-connect', 'reason_code': 'ssh-authentication',
                    'checks': {'ssh': 'pass'}, 'cytv_version': '1.2.3'}
        for action, phase in (('status', 'status'), ('doctor', 'doctor-complete')):
            draft = diagnostics.issue_draft({'action': action, 'phase': phase, 'previous_attempt_failure': previous})
            self.assertIn('Observed operation: ' + action, draft['body'])
            self.assertIn('Goal: ' + ('status' if action == 'status' else 'install'), draft['body'])
            self.assertIn('Installer version: unknown', draft['body'])
            self.assertIn('Last passed check: unknown', draft['body'])
            self.assertIn('Last verified outcome: unknown', draft['body'])
            self.assertIn('Earlier failure: install at ssh-connect (ssh-authentication)', draft['body'])

    def test_issue_draft_keeps_missing_legacy_failure_reason_unknown(self):
        legacy = {'action': 'install', 'edition': 'root', 'phase': 'activate-root',
                  'error_type': 'UserError', 'guidance': {'code': 'pending-operation'}}
        for report in (legacy, dict(legacy, reason_code='user-error')):
            with self.subTest(report=report):
                draft = diagnostics.issue_draft(report)
                self.assertIn('Observed phase: activate-root', draft['body'])
                self.assertIn('Reason: unknown', draft['body'])

    def test_issue_draft_does_not_copy_untrusted_fields(self):
        private = ('192.0.2.55', 'ssh-password', '/Users/owner/private', 'com.private.app', 'raw exception')
        report = {'action': 'install', 'edition': private[0], 'cytv_version': private[1],
                  'phase': private[2], 'reason_code': private[4], 'error_type': private[4],
                  'trace': [{'file': private[2]}], 'apps': [private[3]],
                  'checks': {private[2]: 'pass'}, 'status': {'removed': True, 'verified_clean': 'true'},
                  'luna': {'reason': private[4]}, 'guidance': {'code': private[1]}}
        draft = diagnostics.issue_draft(report)
        self.assertIn('Goal: install', draft['body'])
        self.assertIn('Edition: unknown', draft['body'])
        self.assertIn('Installer version: unknown', draft['body'])
        self.assertIn('Observed phase: unknown', draft['body'])
        self.assertIn('Reason: unknown', draft['body'])
        self.assertIn('Last verified outcome: unknown', draft['body'])
        for value in private:
            self.assertNotIn(value, draft['title'])
            self.assertNotIn(value, draft['body'])

    def test_issue_draft_keeps_pending_details_with_their_own_observation(self):
        report = {
            'edition': 'no-root', 'action': 'recover', 'phase': 'recover',
            'reason_code': 'pending-operation', 'pending': {'action': 'install'},
            'checks': {'ssh': 'pass'},
            'first_failure': {
                'action': 'install', 'phase': 'install-packages', 'cytv_version': '0.26.0',
                'reason_code': 'pending-operation',
                'no_root_observer': {
                    'command': 'start', 'failure': 'observer-error',
                    'observer_reason': 'unexpected-reservation', 'exception_code': 'PRIVATE-CODE',
                },
            },
            'local_recovery': {'reason': 'capsule-missing', 'location': 'PRIVATE-PATH'},
        }

        draft = diagnostics.issue_draft(report)
        self.assertEqual(draft['title'], '[cytv] No-root recover: pending operation')
        self.assertIn('Earlier failure: install at install-packages (pending-operation). No-root observer start (observer-error, unexpected-reservation)',
                      draft['body'])
        self.assertIn('Last verified outcome: SSH connection and sign-in verified', draft['body'])
        self.assertIn('Failure detail: Local recovery (capsule-missing)',
                      draft['body'])
        self.assertNotIn('PRIVATE-', draft['body'])

        unknown = dict(report['first_failure'], no_root_observer={
            'command': 'PRIVATE-COMMAND', 'failure': 'transport-error',
        })
        draft = diagnostics.issue_draft(dict(report, first_failure=unknown))
        self.assertNotIn('No-root observer', draft['body'])
        self.assertNotIn('PRIVATE-', draft['body'])

    def test_issue_draft_uses_allowlisted_package_rejection_reason(self):
        report = {'action': 'install', 'edition': 'no-root', 'phase': 'install-packages',
                  'reason_code': 'user-error', 'luna': {'reason': 'FAILED_IPKG_INSTALL'}}
        draft = diagnostics.issue_draft(report)
        self.assertIn('Reason: FAILED_IPKG_INSTALL', draft['body'])

    def test_closed_ssh_channel_reports_unknown_removal_completion(self):
        from cytv.errors import TVCommandError

        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            error = TVCommandError(-1)
            error.root_action = 'clean-remove'
            error.root_boundary = 'driver'
            path = diagnostics.create_report(store, 'uninstall', None, 'uninstall', error)
            report = json.loads(path.read_text())
            self.assertEqual(report['reason_code'], 'ssh-exit-status-missing')
            self.assertEqual(report['ssh_command'], {'root_action': 'clean-remove', 'root_boundary': 'driver'})
            self.assertEqual(diagnostics.context.failure_summary(report)['reason_code'], 'ssh-exit-status-missing')
            self.assertIn('outcome is unknown', str(error))
            incomplete = TVCommandError(-1, storage_full=True)
            self.assertEqual(incomplete.reason_code, 'ssh-exit-status-missing')
            self.assertIn('outcome is unknown', str(incomplete))

            legacy = dict(report, reason_code='ssh-command-failed',
                          ssh_command=dict(report['ssh_command'], exit_status=-1))
            retained = diagnostics.context.failure_summary(legacy)
            self.assertEqual(retained['reason_code'], report['reason_code'])
            self.assertEqual(retained['ssh_command'], report['ssh_command'])

            error = TVCommandError(1)
            path = diagnostics.create_report(store, 'uninstall', None, 'uninstall', error)
            report = json.loads(path.read_text())
            self.assertEqual(report['reason_code'], 'ssh-command-failed')
            self.assertEqual(report['ssh_command']['exit_status'], 1)

    def test_removal_restart_report_exports_only_known_triggers(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('tv.local', 'no-root')
            store.request_clean_removal(profile)
            store.checkpoint(profile, stage='restart-required', removal_reason='restart-required')

            def report():
                return json.loads(diagnostics.create_report(store, 'status', profile, 'status').read_text())

            self.assertNotIn('restart_triggers', report()['removal'])
            store.checkpoint(profile, cleanup_restart_triggers=[
                'startup-disable-unverified', 'PRIVATE-TOKEN', {'secret': 'PRIVATE-TOKEN'},
                'controller-still-running', 'startup-disable-unverified',
            ])
            saved = report()
            self.assertEqual(saved['removal']['restart_triggers'],
                             ['controller-still-running', 'startup-disable-unverified'])
            self.assertNotIn('PRIVATE-TOKEN', json.dumps(saved))
            store.checkpoint(profile, stage='private-cleanup')
            self.assertNotIn('restart_triggers', report()['removal'])

    def test_cleanup_context_is_revalidated_in_report_and_failure_history(self):
        from cytv.errors import UserError
        error=UserError('Removal could not be checked.')
        error.no_root_cleanup={'action':'boot-create','step':'boot-root',
            'failure':'runtime-error','exception_name':'Error','exception_code':'EINVAL',
            'filesystem_operation':'fsync','reason':'unsafe-path',
            'directory_mode':'1777','directory_owner':'root','directory_type':'directory',
            'private':'PRIVATE-TOKEN'}
        with tempfile.TemporaryDirectory() as tmp:
            store=state.Store(tmp);profile=state.target('tv.local','no-root')
            for key in tuple(error.no_root_cleanup):
                if key=='private':continue
                with self.subTest(key=key):
                    value=dict(error.no_root_cleanup)
                    error.no_root_cleanup=dict(value,**{key:{'secret':'PRIVATE-TOKEN'}})
                    report=json.loads(diagnostics.create_report(store,'uninstall',profile,'uninstall',error).read_text())
                    self.assertEqual(report['no_root_cleanup'][key],'unknown')
                    self.assertNotIn('PRIVATE',json.dumps(report))
                    self.assertEqual(report['no_root_cleanup'],diagnostics.context.failure_summary(report)['no_root_cleanup'])
                    error.no_root_cleanup=value

    def test_icon_counts_are_allowlisted_again_before_report_and_history_export(self):
        counts = {'schema': 'PRIVATE', 'status': 'complete', 'apps': 7, 'embedded': 2,
                  'fallback': 5, 'missing_uri': 1, 'rejected_uri': 2,
                  'fetch_failed': 2, 'invalid_image': 1, 'skipped_apps': 1, 'PRIVATE': 'PRIVATE'}
        with tempfile.TemporaryDirectory() as tmp:
            path = diagnostics.create_report(state.Store(tmp), 'install', None, 'read-inventory',
                                             tv_info={'icon_inventory': counts})
            report = json.loads(path.read_text())
            expected = dict(counts, schema=1)
            del expected['PRIVATE']
            self.assertEqual(report['tv'].get('icon_inventory'), expected)
            from cytv.diagnostic_context import failure_summary, tv_summary
            self.assertEqual(failure_summary(report)['tv']['icon_inventory'], expected)
            self.assertNotIn('PRIVATE', path.read_text())
            for value in (-1, 1801, True, 'PRIVATE', {}, []):
                with self.subTest(value=value):
                    safe = tv_summary({'icon_inventory': {'status': 'PRIVATE', 'apps': value}})
                    self.assertEqual(safe['icon_inventory'], {'schema': 1, 'status': 'unavailable'})

    def test_ssh_report_exports_cause_without_wrapped_addresses_or_error_text(self):
        import errno
        from paramiko.ssh_exception import NoValidConnectionsError
        with tempfile.TemporaryDirectory() as tmp:
            for number, code in [(errno.EACCES, 'ssh-access-denied'),
                                 (errno.ECONNREFUSED, 'ssh-refused'), (errno.ETIMEDOUT, 'ssh-timeout')]:
                error = NoValidConnectionsError({('PRIVATE-HOST', 22): OSError(number, 'PRIVATE-TEXT')})
                path = diagnostics.create_report(state.Store(tmp), 'install', None, 'ssh-connect', error)
                report = json.loads(path.read_text())
                self.assertEqual(report['reason_code'], code)
                self.assertEqual(report['guidance']['code'], code)
                self.assertNotIn('PRIVATE', path.read_text())

    def test_package_failure_states_and_fixed_reasons_survive_report_export(self):
        from cytv.transport import terminal_reply
        from cytv.errors import TVRejected
        for method, terminal, remote_state in (
            ('install', 'installed', 'install failed'),
            ('remove', 'removed', 'remove failed'),
        ):
            for reason in ('FAILED_INTERNAL_ERROR', 'FAILED_CREATE_TMP',
                           'FAILED_NOT_ENOUGH_TEMP_SPACE', 'FAILED_NOT_ENOUGH_INSTALL_SPACE',
                           'FAILED_PACKAGEFILE_NOT_FOUND', 'FAILED_PACKAGEFILE_CORRUPT',
                           'FAILED_VERIFY', 'FAILED_IPKG_INSTALL', 'FAILED_INSTALL'):
                with self.subTest(method=method, reason=reason), tempfile.TemporaryDirectory() as tmp:
                    with self.assertRaises(TVRejected) as caught:
                        terminal_reply({'statusValue': 24, 'details': {
                            'state': remote_state, 'errorCode': -1, 'reason': reason,
                            'ipkFile': 'PRIVATE-PATH'}}, terminal,
                            uri='com.webos.appInstallService/dev/' + method)
                    path = diagnostics.create_report(state.Store(tmp), method, None,
                                                     method + '-helper', caught.exception)
                    luna = json.loads(path.read_text())['luna']
                    self.assertEqual(luna['state'], remote_state)
                    self.assertEqual(luna['reason'], reason)
                    self.assertEqual(luna['details_error_code'], -1)
                    self.assertNotIn('PRIVATE', path.read_text())

    def test_package_reason_is_revalidated_before_export(self):
        from cytv.errors import TVRejected
        for reason in ('PRIVATE-KEY', 'FAILED_VERIFY PRIVATE-PATH',
                       {'reason': 'PRIVATE-KEY'}, ['PRIVATE'], None, True):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp:
                error = TVRejected('PRIVATE-MESSAGE', {'details': {
                    'state': 'install failed', 'reason': reason}})
                self.assertEqual(error.luna.get('reason'), 'unknown')
                error.luna['reason'] = reason
                path = diagnostics.create_report(state.Store(tmp), 'install', None,
                                                 'install-helper', error)
                self.assertEqual(json.loads(path.read_text())['luna']['reason'], 'unknown')
                self.assertNotIn('PRIVATE', path.read_text())

    def test_passive_root_status_exports_fixed_categories_only(self):
        value={'schema':1,'status':'read','operation':'consistent-not-admission',
               'worker':'exception-recorded','python':'private-bytes-match-unexecuted','private':'PRIVATE-PASSWORD'}
        result=diagnostics.context.product_summary({'state':'recovery_required','passive':value})
        self.assertEqual(result['passive'],{k:v for k,v in value.items() if k!='private'})
        value['python']={'secret':'PRIVATE-PATH'}
        self.assertEqual(diagnostics.context.product_summary({'passive':value})['passive']['python'],'unknown')
        self.assertNotIn('PRIVATE',json.dumps(diagnostics.context.product_summary({'passive':value})))

    def test_helper_state_rejects_unknown_or_structured_remote_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ('PRIVATE-PROCESS', {'process': 'PRIVATE-PATH'}, None, True):
                path = diagnostics.create_report(state.Store(tmp), 'install', None, 'preflight',
                                                 tv_info={'helper_state': value})
                self.assertEqual(json.loads(path.read_text())['tv'].get('helper_state'), 'unknown')
                self.assertNotIn('PRIVATE-', path.read_text())

    def test_python_cache_reason_is_revalidated_before_export(self):
        from cytv.errors import PythonCacheError
        with tempfile.TemporaryDirectory() as tmp:
            error = PythonCacheError('network')
            error.reason = 'PRIVATE-URL-AND-PATH'
            path = diagnostics.create_report(state.Store(tmp), 'install', None, 'preflight', error)
            self.assertEqual(json.loads(path.read_text())['python_cache'], {'reason': 'unknown'})
            self.assertNotIn('PRIVATE', path.read_text())

    def test_root_command_context_is_allowlisted_again_at_export(self):
        from cytv.errors import TVCommandError
        with tempfile.TemporaryDirectory() as tmp:
            error=TVCommandError(127)
            error.root_action='PRIVATE-ACTION';error.root_boundary={'private':'PRIVATE-PATH'}
            error.root_interpreter='/tmp/PRIVATE-INTERPRETER'
            text=diagnostics.create_report(state.Store(tmp),'status',None,'status',error).read_text()
            self.assertEqual(json.loads(text)['ssh_command'],{'exit_status':127})
            self.assertNotIn('PRIVATE-',text)

    def test_restore_rejections_identify_only_allowlisted_operations(self):
        from cytv.transport import terminal_reply
        from cytv.errors import TVRejected
        for uri, operation in (
            ('com.local.nativehome.service/disable', 'helper-disable'),
            ('com.webos.service.eim/deleteDevice', 'eim-delete-device'),
            ('com.webos.applicationManager/launch', 'application-launch'),
            ('PRIVATE-SERVICE/PRIVATE-METHOD', 'luna-call'),
        ):
            with self.subTest(uri=uri), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(TVRejected) as caught:
                    terminal_reply({'returnValue': False, 'errorCode': -101,
                                    'errorText': 'PRIVATE-REMOTE-TEXT'}, uri=uri)
                path = diagnostics.create_report(state.Store(tmp), 'restore', None, 'restore', caught.exception)
                self.assertEqual(json.loads(path.read_text())['luna']['operation'], operation)
                self.assertNotIn('PRIVATE-', path.read_text())

    def test_package_rejection_preserves_safe_metadata_from_luna_to_report(self):
        from cytv.transport import SSH
        from cytv.errors import TVRejected
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            ssh=object.__new__(SSH);ssh.root=False
            channel=SimpleNamespace(close=lambda:None)
            ssh.channel=lambda command, deadline:channel
            ssh.chunks=lambda connection,timeout:[json.dumps({
                'returnValue':False,'errorCode':-1,'errorText':'PRIVATE-KEY 192.0.2.55',
                'statusValue':30,'details':{'errorCode':'-17','state':'FAILED',
                'ipkFile':'/private/staging','packageId':'private.app'}}).encode()]
            with self.assertRaises(TVRejected) as caught:
                ssh.luna('com.webos.appInstallService/dev/install',{},terminal='installed')
            path=diagnostics.create_report(state.Store(tmp),'install',None,'install-helper',caught.exception)
            self.assertEqual(json.loads(path.read_text())['luna'],{
                'operation':'package-install','error_code':-1,'details_error_code':-17,
                'status_value':30,'state':'failed','return_value':False})
            for secret in ('PRIVATE-KEY','192.0.2.55','/private/staging','private.app'):
                self.assertNotIn(secret,path.read_text())
                self.assertNotIn(secret,str(caught.exception))

    def test_luna_rejection_metadata_rejects_non_numeric_codes_and_unknown_states(self):
        from cytv.transport import terminal_reply
        from cytv.errors import TVRejected
        with tempfile.TemporaryDirectory() as tmp:
            for code in (True, 1.5, 2**40, '-999999999999', 'PRIVATE-CODE', {'key':'PRIVATE'}):
                with self.subTest(code=code):
                    with self.assertRaises(TVRejected) as caught:
                        terminal_reply({'returnValue':False,'errorCode':code,'statusValue':code,
                            'details':{'state':'PRIVATE-STATE','errorCode':code}},uri='PRIVATE-URI')
                    path=diagnostics.create_report(state.Store(tmp),'install',None,'install-helper',caught.exception)
                    value=json.loads(path.read_text())['luna']
                    self.assertEqual(value,{'operation':'luna-call','error_code':None,
                        'details_error_code':None,'status_value':None,'state':'unknown','return_value':False})
                    self.assertNotIn('PRIVATE',path.read_text())

    def test_failed_package_state_without_error_code_still_exports_reason(self):
        from cytv.transport import terminal_reply
        from cytv.errors import TVRejected
        with self.assertRaises(TVRejected) as caught:
            terminal_reply({'details':{'state':'FAILED'}},'removed',uri='com.webos.appInstallService/dev/remove')
        with tempfile.TemporaryDirectory() as tmp:
            path=diagnostics.create_report(state.Store(tmp),'remove',None,'remove-home',caught.exception)
            value=json.loads(path.read_text())['luna']
            self.assertEqual(value['operation'],'package-remove')
            self.assertEqual(value['state'],'failed')
            self.assertIsNone(value['return_value'])

    def test_project_apps_cleanup_reason_survives_without_remote_text(self):
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp:
            report=diagnostics.create_report(state.Store(tmp),'status',None,'status',
                UserError('PRIVATE',reason_code='project-apps-remain'))
            value=json.loads(report.read_text())
            self.assertEqual(value['reason_code'],'project-apps-remain')
            self.assertNotIn('PRIVATE',report.read_text())

    def test_developer_key_reason_is_allowlisted_without_credentials_or_exception_text(self):
        from cytv.errors import DeveloperKeyError
        with tempfile.TemporaryDirectory() as tmp:
            for reason in ('response-format', 'key-unlock', 'PRIVATE-REASON'):
                error = DeveloperKeyError('PRIVATE-MESSAGE', reason)
                path = diagnostics.create_report(state.Store(tmp), 'install', None, 'ssh-connect', error)
                report = json.loads(path.read_text())
                self.assertEqual(report['connection'], {'protocol': 'developer-key',
                    'reason_code': reason if reason != 'PRIVATE-REASON' else 'unknown'})
                self.assertNotIn('PRIVATE-', path.read_text())

    def setUp(self):
        from cytv import i18n
        i18n.set_language('en')
        self.addCleanup(i18n.set_language, 'en')
        language = patch('cytv.i18n.system_languages', return_value=['en'])
        language.start()
        self.addCleanup(language.stop)

    def test_ssap_protocol_metadata_is_allowlisted_without_remote_reason_text(self):
        from cytv.errors import TVConnectionError
        with tempfile.TemporaryDirectory() as tmp:
            error=TVConnectionError('Installer-owned message', close_code=1008, reason_code='PRIVATE-REMOTE-REASON')
            path=diagnostics.create_report(state.Store(tmp), 'install', None, 'pair-tv', error)
            value=json.loads(path.read_text())
            self.assertEqual(value['connection'], {'protocol':'ssap','close_code':1008,'reason_code':'connection-closed'})
            self.assertNotIn('PRIVATE-REMOTE-REASON', path.read_text())

    def test_report_includes_only_allowlisted_tv_architecture_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            info = {'kernel_arch': 'aarch64', 'userland_abi': 'arm32',
                    'arm32_supported': True, 'raw_elf': 'PRIVATE-ELF', 'host': '192.0.2.55'}
            path = diagnostics.create_report(store, 'install', None, 'preflight', tv_info=info)
            self.assertEqual(json.loads(path.read_text())['tv'], {
                'kernel_arch': 'aarch64', 'userland_abi': 'arm32', 'arm32_supported': True})
            info.update(kernel_arch='PRIVATE-KERNEL', userland_abi='PRIVATE-ABI', arm32_supported='SECRET')
            path = diagnostics.create_report(store, 'install', None, 'preflight', tv_info=info)
            self.assertEqual(json.loads(path.read_text())['tv'], {
                'kernel_arch': 'unknown', 'userland_abi': 'unknown'})
            for private in ('PRIVATE-', '192.0.2.55', 'SECRET'):
                self.assertNotIn(private, path.read_text())

    def test_no_root_install_draft_distinguishes_shell_formats_from_an_unknown_abi(self):
        from cytv.errors import UserError

        checks = {'ssh': {'status': 'pass'}, 'architecture': {'status': 'fail'}}
        for abi, reason in (('arm64', 'shell-elf-not-arm32'), ('other', 'shell-elf-not-arm32'),
                            ('unknown', 'shell-abi-unconfirmed')):
            with self.subTest(abi=abi), tempfile.TemporaryDirectory() as tmp:
                info = {'kernel_arch': 'aarch64', 'userland_abi': abi, 'arm32_supported': False}
                path = diagnostics.create_report(state.Store(tmp), 'install', state.target('tv.local', 'no-root'),
                    'inspect-installation', UserError('PRIVATE'), info, checks=checks)
                draft = diagnostics.load_issue_draft(path, 'install')
                self.assertIn('Reason: ' + reason, draft['body'])
                self.assertIn('Kernel architecture: aarch64', draft['body'])
                self.assertIn('/bin/sh ABI: ' + abi, draft['body'])
                self.assertIn('Last verified outcome: SSH connection and sign-in verified', draft['body'])
                self.assertNotIn('Earlier failure:', draft['body'])
                self.assertNotIn('PRIVATE', str(draft))

    def test_shell_draft_requires_current_matching_evidence_and_revalidates_saved_fields(self):
        tv = {'kernel_arch': 'PRIVATE-KERNEL', 'userland_abi': 'arm64', 'arm32_supported': False,
              'raw_elf': 'PRIVATE-BYTES'}
        report = {'action': 'install', 'edition': 'no-root', 'phase': 'inspect-installation',
                  'error_type': 'UserError', 'reason_code': 'user-error', 'tv': tv,
                  'checks': {'ssh': 'pass', 'architecture': 'fail'}}
        draft = diagnostics.issue_draft(report)
        self.assertIn('Kernel architecture: unknown', draft['body'])
        self.assertNotIn('PRIVATE', str(draft))
        for change in (
            {'edition': 'root'}, {'action': 'status'}, {'phase': 'install-packages'},
            {'checks': {'ssh': 'pass', 'architecture': 'pass'}},
            {'checks': {'ssh': 'fail', 'architecture': 'fail'}},
            {'tv': {}, 'previous_attempt_failure': report}, {'tv': []},
            {'tv': dict(tv, userland_abi='arm32')}, {'tv': dict(tv, userland_abi=['arm64'])},
            {'tv': dict(tv, userland_abi='PRIVATE-ABI')}, {'tv': dict(tv, arm32_supported=0)},
            {'tv': dict(tv, arm32_supported=True)}, {'reason_code': 'ssh-timeout'},
            {'error_type': 'OSError', 'tv': dict(tv, userland_abi='unknown')},
        ):
            with self.subTest(change=change):
                draft = diagnostics.issue_draft(dict(report, **change))
                self.assertNotIn('shell-', str(draft))
                self.assertNotIn('/bin/sh', draft['body'])
                self.assertNotIn('PRIVATE', str(draft))

    def test_report_excludes_exception_text_addresses_keys_and_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('192.0.2.55', 'root', identity='/private/secret-personal-key')
            store.begin(profile, 'install')
            store.checkpoint(profile, expected={'private.app.name': 'privatehash'}, eim_registered='unknown')
            try:
                raise RuntimeError('password=ULTRASECRET 192.0.2.55 client-key=PAIRINGKEY private.app.name')
            except RuntimeError as error:
                report = diagnostics.create_report(store, 'install', profile, 'ssh-connect', error)
            raw = report.read_text()
            value = json.loads(raw)
            for private in ('ULTRASECRET', '192.0.2.55', 'PAIRINGKEY', 'private.app.name', 'secret-personal-key'):
                self.assertNotIn(private, raw)
            self.assertEqual(value['phase'], 'ssh-connect')
            self.assertEqual(value['pending'], {'action': 'install', 'stage': 'pending'})
            self.assertTrue(value['trace'])
            self.assertEqual(value['edition'], 'root')

    def test_cli_architecture_failure_preserves_probe_results_in_report(self):
        class Remote:
            def run(self, command, **kwargs):
                if 'CYTV_NODE_VERSION' in command: return 'CYTV_NODE_MISSING'
                if command == 'uname -m': return 'aarch64'
                if command == 'LC_ALL=C od -An -v -t u1 -N 20 /bin/sh':
                    return '127 69 76 70 2 1 1 0 0 0 0 0 0 0 0 0 2 0 183 0'
                raise AssertionError('Unexpected command')
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp:
            code = cli.main(['doctor', '--host', '192.0.2.55', '--edition', 'no-root',
                             '--data-dir', tmp], write=lambda _: None, connect=lambda *args: Remote())
            self.assertEqual(code, 2)
            reports = list(Path(tmp).glob('reports/*.json'))
            self.assertEqual(len(reports), 1)
            self.assertEqual(json.loads(reports[0].read_text())['tv'], {
                'node_version_status': 'missing',
                'kernel_arch': 'aarch64', 'userland_abi': 'arm64', 'arm32_supported': False})
            draft = diagnostics.load_issue_draft(reports[0], 'doctor')
            self.assertIn('Reason: shell-elf-not-arm32', draft['body'])
            self.assertIn('/bin/sh ABI: arm64', draft['body'])

    def test_root_doctor_exports_python_inventory_through_the_existing_report(self):
        from unittest.mock import Mock
        from cytv.errors import UserError

        for failure in (None, UserError('PRIVATE', reason_code='pending-operation')):
            with self.subTest(failure=bool(failure)), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.Installer') as installer:
                remote = Mock()
                remote.run.return_value = json.dumps({'status': 'generated', 'matching_files': 2,
                    'generated_entries': 1, 'unexpected_entries': 0, 'path': '/PRIVATE/cache'})
                installer.return_value.status.return_value = {'device': {}}
                installer.return_value.preflight.side_effect = failure
                code = cli.main(['doctor', '--report', '--host', '192.0.2.55', '--edition', 'root',
                                 '--data-dir', tmp], write=lambda _: None, connect=lambda *args: remote)
                self.assertEqual(code, 2 if failure else 0)
                report_path, = Path(tmp).glob('reports/*.json')
                report = report_path.read_text()
                self.assertNotIn('PRIVATE', report)
                value = json.loads(report)
                self.assertEqual(value['tv']['root_python_inventory'], {'status': 'generated',
                    'matching_files': 2, 'generated_entries': 1, 'unexpected_entries': 0})
                if failure:
                    self.assertEqual(value['reason_code'], 'pending-operation')
                self.assertEqual(remote.run.call_args.args[0], 'env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node')
                remote.upload.assert_not_called()

    def test_cli_failure_provides_issue_link_report_and_requested_debug_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = []
            def fail(*args):
                raise OSError('PRIVATE TRANSPORT DATA')
            code = cli.main(['status', '--host', '192.0.2.55', '--edition', 'root', '--data-dir', tmp],
                            write=output.append, connect=fail)
            text = '\n'.join(output)
            self.assertEqual(code, 1)
            self.assertIn('https://github.com/Razdva122/clean-your-tv-lg-webos/issues/new', text)
            self.assertIn('diagnostic-', text)
            self.assertIn('expected', text)
            self.assertNotIn('PRIVATE TRANSPORT DATA', text)
            reports = list(Path(tmp).glob('reports/*.json'))
            self.assertEqual(len(reports), 1)
            self.assertEqual(json.loads(reports[0].read_text())['phase'], 'ssh-connect')


if __name__ == '__main__':
    unittest.main()
