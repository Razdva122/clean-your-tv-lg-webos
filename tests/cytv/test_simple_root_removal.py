"""Real host adapter and Store, simulated SSH replies only."""
import hashlib
import json
import shlex
import shutil
import unittest
from unittest.mock import patch

from cytv.operations import Installer
from cytv.errors import TVCommandError, UserError
from tests.cytv import test_operations, clean_removal_fixture


class SimpleRootWire(unittest.TestCase):
    setUp=test_operations.OperationTests.setUp

    def prepare(self):
        self.remote=test_operations.Remote()
        clean_removal_fixture.prepare(self)
        original=self.remote.run
        self.restarted=False
        self.error=None
        def run(command,**kwargs):
            words=shlex.split(command)
            if 'clean-target' in words:
                return json.dumps({'operation':words[words.index('--operation')+1],'state':'fresh','target_operation':'e'*32,'target_lease':'f'*32})
            if 'clean-remove' in words:
                self.assertEqual(words[words.index('--operation')+1],'e'*32)
                self.assertEqual(words[words.index('--removal-lease')+1],'f'*32)
                if self.error:raise self.error
                if not self.restarted:
                    return json.dumps({'operation':'e'*32,'state':'recovery_required','stage':'restart-required',
                        'reason':'restart-required','cleanup_boot_id':'11111111-1111-1111-1111-111111111111',
                        'result':{'removed':False,'verified_clean':False,'restart_required':True,
                                  'restart_triggers':['prior-operation-unresolved','PRIVATE',{}]}})
                return json.dumps({'operation':'e'*32,'state':'complete','stage':'verified-clean','current':True,
                    'result':{'removed':True,'verified_clean':True,'private_cleanup_verified':True}})
            return original(command,**kwargs)
        self.remote.run=run
        return Installer(self.remote,self.store,self.profile,self.payload,self.manifest,lambda _:None)

    def interrupted_reinstall(self, error=None):
        installer = self.prepare()
        installer.root_reinstall_payload = 'a' * 64
        self.error = error or TVCommandError(-1)
        run = self.remote.run
        self.actions = []
        self.reconnections = 0
        self.jobs = [[]]

        def commands(command, **kwargs):
            args = shlex.split(command)
            if 'clean-target' in args:
                self.actions.append('target')
            if 'clean-remove' in args:
                self.actions.append('resume' if '--resume-removal' in args else 'remove')
                self.assertEqual(args[args.index('--removal-intent')+1],
                                 self.store.pending(self.profile)['removal_operation'])
            return run(command, **kwargs)

        def reconnect():
            self.reconnections += 1
            self.error = None
            self.restarted = True
            return self.remote

        def luna(uri, payload, **kwargs):
            self.assertEqual(uri, 'com.webos.appInstallService/status')
            self.actions.append('status')
            return {'returnValue': True, 'status': {'apps': self.jobs.pop(0) if len(self.jobs) > 1 else self.jobs[0]}}

        self.remote.run = commands
        self.remote.luna = luna
        installer.reconnect = reconnect
        return installer

    @patch('cytv.operations.sleep')
    def test_reinstall_waits_for_idle_and_resumes_only_the_saved_target(self, _sleep):
        installer = self.interrupted_reinstall()
        self.jobs = [[{'id': 'working'}], []]
        installer.prepare_root_reinstall()
        self.assertEqual(self.actions, ['target', 'remove', 'status', 'status', 'resume'])
        self.assertEqual(self.reconnections, 1)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(self.store.root_reinstall(self.profile).stage, 'removed')

    @patch('cytv.operations.sleep')
    def test_disconnect_during_read_only_check_reconnects_without_another_submission(self, _sleep):
        installer = self.interrupted_reinstall()
        with patch.object(self.remote, 'luna', side_effect=[
                TVCommandError(-1), {'returnValue': True, 'status': {'apps': []}}]):
            installer.prepare_root_reinstall()
        self.assertEqual(self.reconnections, 2)
        self.assertEqual(self.actions, ['target', 'remove', 'resume'])

    @patch('cytv.operations.sleep')
    def test_missing_package_status_does_not_authorize_reinstall(self, _sleep):
        installer = self.interrupted_reinstall()
        self.jobs = [None]
        with self.assertRaises(UserError) as error:
            installer.prepare_root_reinstall()
        self.assertEqual(error.exception.reason_code, 'pending-operation')
        self.assertEqual(self.actions, ['target', 'remove', 'status'])

    @patch('cytv.operations.sleep')
    def test_reinstall_does_not_send_cleanup_while_installer_stays_busy(self, _sleep):
        installer = self.interrupted_reinstall(ConnectionResetError())
        self.jobs = [[{'id': 'working'}]]
        with patch('cytv.operations.time') as clock, self.assertRaises(UserError):
            clock.monotonic.side_effect = [0, 60, 120]
            installer.prepare_root_reinstall()
        self.assertGreater(self.actions.count('status'), 0)
        self.assertNotIn('resume', self.actions)
        self.assertEqual(self.actions.count('remove'), 1)
        self.assertEqual(self.store.root_reinstall(self.profile).stage, 'removing')

    @patch('cytv.operations.sleep')
    def test_reinstall_does_not_follow_changed_pin_after_lost_reply(self, _sleep):
        installer = self.interrupted_reinstall()
        def change_pin(*_):
            (self.store.device_dir(self.profile)/'known_hosts').write_bytes(b'different pin')
        _sleep.side_effect = change_pin
        with self.assertRaises(UserError) as error:
            installer.prepare_root_reinstall()
        self.assertEqual(error.exception.reason_code, 'ssh-identity-unverified')
        self.assertEqual(self.reconnections, 0)
        self.assertEqual(self.actions, ['target', 'remove'])

    def test_regular_command_failure_and_standalone_uninstall_do_not_gain_retries(self):
        installer = self.interrupted_reinstall(TVCommandError(1))
        with self.assertRaises(TVCommandError):
            installer.prepare_root_reinstall()
        self.assertEqual(self.reconnections, 0)
        self.assertEqual(self.actions, ['target', 'remove'])
        self.store.finish(self.profile)
        self.error = TVCommandError(-1)
        with self.assertRaises(TVCommandError):
            installer.uninstall(full_project=True)
        self.assertEqual(self.reconnections, 0)

    @patch('cytv.operations.sleep')
    def test_reinstall_rechecks_saved_target_before_using_reconnected_ssh(self, _sleep):
        installer = self.interrupted_reinstall()
        def reconnect():
            self.store.checkpoint(self.profile, removal_target_operation='c' * 32)
            return self.remote
        installer.reconnect = reconnect
        with self.assertRaisesRegex(UserError, 'Removal evidence changed'):
            installer.prepare_root_reinstall()
        self.assertEqual(self.actions, ['target', 'remove'])

    @patch('cytv.operations.sleep')
    def test_reinstall_stops_on_authentication_failure(self, _sleep):
        from paramiko.ssh_exception import AuthenticationException
        installer = self.interrupted_reinstall()
        def reconnect():
            self.reconnections += 1
            raise AuthenticationException()
        installer.reconnect = reconnect
        with self.assertRaises(AuthenticationException):
            installer.prepare_root_reinstall()
        self.assertEqual(self.reconnections, 1)
        self.assertEqual(self.actions, ['target', 'remove'])

    @patch('cytv.operations.sleep')
    def test_reinstall_does_not_loop_on_lost_replies(self, _sleep):
        installer = self.interrupted_reinstall()
        installer.reconnect = lambda: self.remote
        with self.assertRaises(TVCommandError):
            installer.prepare_root_reinstall()
        self.assertEqual(self.actions.count('remove'), 1)
        self.assertEqual(self.actions.count('resume'), 2)
        self.assertEqual(self.store.root_reinstall(self.profile).stage, 'removing')

    def prepare_legacy_cleanup(self):
        installer = self.prepare()
        self.payload = self.payload.resolve()
        installer.payload = self.payload
        nested = self.payload / 'legacy-root-beta'
        nested.mkdir()
        for component in ('root', 'root-updater', 'installer-support'):
            shutil.copytree(self.payload / component, nested / component)
        for payload, source in ((self.payload, b'ordinary probe'), (nested, b'compatible probe')):
            bundle = payload / 'root-updater'
            (bundle / 'cleanup_tail.js').write_bytes(source)
            manifest = json.loads((bundle / 'bundle.json').read_text())
            manifest['files']['cleanup_tail.js'] = hashlib.sha256(source).hexdigest()
            (bundle / 'bundle.json').write_text(json.dumps(manifest))

        files = {p.relative_to(nested).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in nested.rglob('*') if p.is_file()}
        (nested / 'payload.json').write_text(json.dumps({'runtime_variant': 'node012-beta', 'files': files}))
        self.manifest['legacy_root_beta'] = nested.name
        self.manifest['files'].update({f'{nested.name}/{name}': digest for name, digest in files.items()})
        (self.payload / 'payload.json').write_text(json.dumps(self.manifest))
        return installer, nested

    def test_ordinary_root_uses_compatible_cleanup_for_uninstall_and_recover(self):
        from cytv.desktop import DesktopConsole
        from cytv.recovery import recover

        installer, nested = self.prepare_legacy_cleanup()
        run = self.remote.run
        inspections, uploaded, nodes = [], [], []

        def tv_command(command, **kwargs):
            if 'CYTV_NODE_VERSION' in command:
                nodes.append('0.12.2')
                return 'CYTV_NODE_VERSION v0.12.2'
            args = shlex.split(command)
            if 'cytv-cleanup-tail' in args:
                self.assertEqual(kwargs['data'], b'compatible probe')
                operation, removal = args[-7], args[-1]
                inspections.append((operation, removal))
                return json.dumps({'operation': operation, 'removal': removal, 'state': 'not-ready'})
            return run(command, **kwargs)

        def upload(root_bundle, **kwargs):
            self.assertIs(installer.profile, self.profile)
            self.assertEqual(installer.payload, nested)
            self.assertEqual(root_bundle, nested / 'root')
            uploaded.append(self.store.pending(self.profile)['removal_operation'])
            return upload_product(root_bundle, **kwargs)

        self.remote.run = tv_command
        upload_product = installer.upload_product
        installer.upload_product = upload
        # Stop once the first attempt has entered the compatible coordinator.
        self.error = UserError('fixture refusal')
        with self.assertRaisesRegex(UserError, 'fixture refusal'):
            installer.uninstall(full_project=True)
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['stage'], 'requested')
        self.assertEqual(inspections, [(pending['product_operation'], pending['removal_operation'])])
        self.assertIs(installer.manifest, self.manifest)
        self.assertEqual(installer.payload, self.payload)

        # As in CLI recover, the ordinary manifest may not have been loaded.
        unloaded = {}
        installer.manifest = unloaded
        self.error = None
        self.restarted = True
        recover(installer, lambda _: 'y', DesktopConsole(lambda *_: None))
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(nodes, ['0.12.2', '0.12.2'])
        self.assertEqual(uploaded, [pending['removal_operation']] * 2)
        self.assertEqual(inspections[-1], (pending['removal_target_operation'], pending['removal_operation']))
        self.assertEqual(installer.tv_info['node_version'], '0.12.2')
        self.assertEqual(installer.payload, self.payload)
        self.assertIs(installer.manifest, unloaded)
        self.assertNotIn('root_variant', self.profile)

    def test_legacy_root_rejects_tampered_compatible_code_before_cleanup(self):
        installer, nested = self.prepare_legacy_cleanup()
        (nested / 'root-updater' / 'cleanup_tail.js').write_bytes(b'tampered')
        run = self.remote.run

        def tv_command(command, **kwargs):
            if 'CYTV_NODE_VERSION' in command:
                return 'CYTV_NODE_VERSION v0.12.2'
            return run(command, **kwargs)

        self.remote.run = tv_command
        with patch('cytv.root_clean_tail.resume') as tail, \
             self.assertRaisesRegex(ValueError, 'Embedded payload integrity mismatch'):
            installer.uninstall(full_project=True)
        tail.assert_not_called()
        self.assertEqual(self.store.pending(self.profile)['stage'], 'requested')
        self.assertEqual(installer.payload, self.payload)
        self.assertIs(installer.manifest, self.manifest)

    def test_restart_pending_then_retry_finishes_without_helper_protocol(self):
        installer=self.prepare()
        first=installer.uninstall(full_project=True)
        self.assertFalse(first['removed']);self.assertTrue(first['restart_required'])
        pending=self.store.pending(self.profile)
        self.assertEqual(pending['product_operation'],'d'*32)
        self.assertEqual(pending['removal_target_operation'],'e'*32)
        self.assertEqual(pending['stage'],'restart-required')
        from cytv.diagnostics import create_report
        report = json.loads(create_report(self.store, 'install', self.profile, 'remove-existing-root').read_text())
        self.assertEqual(report['removal']['restart_triggers'], ['prior-operation-unresolved'])
        self.assertNotIn('PRIVATE', str(pending))
        self.assertEqual(first['restart_triggers'], ['prior-operation-unresolved'])
        self.restarted=True
        self.assertTrue(installer.uninstall(full_project=True)['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(any('prepareRemoval' in str(call) or '.cytv-lifecycle' in str(call) for call in self.remote.calls))

    def test_connection_loss_keeps_goal_for_normal_retry(self):
        installer=self.prepare();self.error=ConnectionError('closed')
        with self.assertRaises(ConnectionError):installer.uninstall(full_project=True)
        identifier=self.store.pending(self.profile)['removal_operation']
        self.error=None
        self.assertTrue(installer.uninstall(full_project=True)['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['removal_operation'],identifier)

    def test_saved_transport_failure_keeps_only_evidence_supported_by_ssh(self):
        import errno
        from paramiko.ssh_exception import NoValidConnectionsError, SSHException
        from cytv.desktop import DesktopConsole
        from cytv.recovery import removal_plan

        installer = self.prepare()
        events = []
        write = DesktopConsole(lambda kind, value: events.append((kind, value)))
        cases = [
            (TimeoutError('PRIVATE'), 'connection-interrupted', 'transient'),
            (SSHException('PRIVATE'), 'connection-unverified', 'unverified'),
            (NoValidConnectionsError({
                ('192.0.2.10',22): PermissionError(errno.EACCES, 'PRIVATE'),
                ('192.0.2.11',22): ConnectionRefusedError(errno.ECONNREFUSED, 'PRIVATE'),
            }), 'connection-unverified', 'unverified'),
        ]
        for error, reason, condition in cases:
            with self.subTest(error=type(error)):
                self.error = error
                with self.assertRaises(type(error)):
                    installer.uninstall(full_project=True)
                self.assertEqual(self.store.pending(self.profile)['removal_reason'], reason)
                removal_plan(write, self.store, self.profile)
                result = [value for kind, value in events if kind == 'recovery-plan'][-1]
                self.assertEqual(result['removal_action']['condition'], condition)
                self.assertNotIn('PRIVATE', str(events))

    def test_cleanup_reconnect_authentication_preserves_connection_guidance(self):
        from paramiko.ssh_exception import AuthenticationException
        from cytv.desktop import DesktopConsole
        from cytv.failure_help import for_error
        from cytv.recovery import recover

        installer = self.prepare()
        self.store.request_clean_removal(self.profile)
        self.error = ConnectionError('PRIVATE')
        def reconnect():
            raise AuthenticationException('PRIVATE')
        installer.reconnect = reconnect
        events = []
        write = DesktopConsole(lambda kind, value: events.append((kind, value)))
        with patch('cytv.operations.sleep'), self.assertRaises(AuthenticationException) as error:
            recover(installer, lambda _: 'y', write)
        result = [value for kind, value in events if kind == 'recovery-plan'][-1]
        self.assertEqual(result['removal_action']['condition'], 'unverified')
        self.assertIs(result['connection_failure'], True)
        self.assertIn('SSH', result['next_step'])
        self.assertNotIn('PRIVATE', str(events))
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['removal_reason'], 'connection-unverified')
        self.assertEqual(for_error(error.exception, 'recover', self.profile, pending)['code'], 'ssh-auth-root')

    def test_final_tail_live_process_requests_restart_instead_of_generic_cleanup_error(self):
        installer=self.prepare()
        reply={'state':'recovery_required','stage':'private-cleanup','current':False,
               'reason':'private-cleanup-incomplete','cleanup_error':'owned-process-still-used',
               'restart_required':True}
        with patch('cytv.root_clean_tail.resume',return_value=reply):
            result=installer.uninstall(full_project=True)
        self.assertTrue(result['restart_required'])
        self.assertFalse(result['verified_clean'])
        self.assertEqual(self.store.pending(self.profile)['removal_reason'],'restart-required')

        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['owned-process-still-used'])

        reply['restart_required']=False
        with patch('cytv.root_clean_tail.resume',return_value=reply):
            with self.assertRaises(UserError) as error:
                installer.uninstall(full_project=True)
        self.assertEqual(error.exception.reason_code,'cleanup-check-failed')
        self.assertEqual(self.store.pending(self.profile)['stage'],'private-cleanup')

    def test_tail_boot_retry_cannot_adopt_another_removal_intent(self):
        installer=self.prepare()
        installer.uninstall(full_project=True)
        pending=self.store.pending(self.profile)
        with patch('cytv.root_clean_tail.resume',return_value={'recheck_boot':True}), \
             patch.object(installer,'product_action',return_value={
                 'target_operation':pending['removal_target_operation'],
                 'target_removal':'a'*32,'target_lease':pending['removal_target_lease'],
             }) as product:
            with self.assertRaisesRegex(UserError,'Removal evidence changed'):
                installer.uninstall(full_project=True)
        self.assertEqual(product.call_count,1)
        self.assertEqual(product.call_args.args[0],'clean-target')
        self.assertEqual(self.store.pending(self.profile)['removal_target_intent'],pending['removal_target_intent'])

    def test_completed_cleanup_invalidates_retired_support_and_python_cache(self):
        installer=self.prepare();self.restarted=True
        installer._coordinator_code='/tmp/retired-coordinator'
        installer._recovery_code='/tmp/retired-recovery'
        installer._selected_python='/var/lib/clean-your-tv-python/retired/bin/python'
        installer.uninstall(full_project=True)
        for field in ('_coordinator_code','_recovery_code','_selected_python'):
            self.assertIsNone(getattr(installer,field,None))

    def test_pre_journal_native_pending_selects_current_native_support_for_explicit_cleanup(self):
        import shutil
        installer=self.prepare()
        self.store.finish(self.profile)
        self.store.begin(self.profile,'install',stage='setup',home_backend='c1-native-gate')
        original=self.store.pending(self.profile)
        shutil.copytree(self.payload/'root',self.payload/'root-c1')
        with patch.object(installer,'native_root_present',return_value=False),patch.object(installer,'upload_product',wraps=installer.upload_product) as upload:
            installer.uninstall(full_project=True)
        self.assertEqual(upload.call_args.args[0],self.payload/'root-c1')
        self.assertEqual(self.store.pending(self.profile)['previous'],original)

    def test_connection_message_does_not_mislabel_permission_or_vendor_errors(self):
        from cytv.cli import removal_connection_message
        self.prepare();self.store.request_clean_removal(self.profile)
        self.assertIsNone(removal_connection_message(self.store,self.profile,'uninstall',PermissionError()))
        self.assertIsNone(removal_connection_message(self.store,self.profile,'uninstall',RuntimeError('vendor busy')))
        self.assertEqual(removal_connection_message(self.store,self.profile,'uninstall',ConnectionError()),
                         'Connection to the TV was interrupted. Check the connection and try again.')


if __name__=='__main__':unittest.main()
