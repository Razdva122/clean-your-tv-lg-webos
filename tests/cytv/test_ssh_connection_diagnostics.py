"""Socket evidence crosses the normal export/history boundary without addresses."""
import errno
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from paramiko.ssh_exception import NoValidConnectionsError
from cytv import cli, diagnostics, state
from cytv.failure_help import for_error


class SSHConnectionDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = state.Store(self.tmp.name)
        self.profile = state.target('192.0.2.55', 'root')

    def report(self, error=None, action='install', phase='ssh-connect'):
        path = diagnostics.create_report(self.store, action, self.profile, phase, error)
        text = path.read_text()
        self.assertNotIn('PRIVATE', text)
        self.assertNotIn('192.0.2.55', text)
        return json.loads(text)

    def test_root_recovery_detects_previous_generation_after_ssh(self):
        from cytv import package_identity as ids
        self.store.save(self.profile)
        pending = self.store.request_clean_removal(self.profile)
        remote = Mock()
        remote.luna.return_value = {'apps': [
            {'id': 'com.cleanyourtv.root.preview', 'version': '1.2.3'},
            {'id': 'com.cleanyourtv.root.updater', 'version': 'PRIVATE'},
            {'id': 'PRIVATE', 'version': '8.8.8'}]}
        lines = []
        with (patch('cytv.cli.package.ROOT_APP', ids.ROOT_HOME),
              patch('cytv.cli.package.verify_payload', return_value={'canonical_root': True, 'files': {}})):
            code = cli.main(['recover', '--host', self.profile['host'], '--edition', 'root',
                             '--data-dir', self.tmp.name, '--language', 'en'],
                            connect=Mock(return_value=remote), write=lines.append, ask=lambda _: 'n')
        self.assertEqual(code, 2, lines)
        report = json.loads(next(Path(self.tmp.name).glob('reports/*.json')).read_text())
        self.assertEqual(report['last_passed_check'], 'ssh', lines)
        self.assertEqual(report['phase'], 'inspect-tv', lines)
        self.assertEqual(report['reason_code'], 'previous-generation-conflict')
        self.assertNotIn('connection', report)
        title = diagnostics.issue_draft(report)['title']
        self.assertIn('previous generation conflict', title)
        self.assertIn('earlier generation', ' '.join(lines))
        self.assertNotIn('ssh', title.lower())
        self.assertIn('Save the diagnostic report', ' '.join(' '.join(lines).split()))
        self.assertEqual(report['tv']['previous_components'], {'root': '1.2.3', 'root_updater': 'unknown'})
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertNotIn('com.cleanyourtv.root.preview', json.dumps(report))
        self.assertEqual(self.store.pending(self.profile), dict(pending, connection_pending=False))

    def test_bad_saved_developer_key_stops_cleanup_without_network_retry(self):
        import paramiko
        profile = state.target('192.0.2.55', 'no-root')
        self.store.save(profile)
        directory = self.store.device_path(profile)
        pin = paramiko.ECDSAKey.generate()
        known = directory / 'known_hosts'
        known.write_text(f"[{profile['host']}]:9922 {pin.get_name()} {pin.get_base64()}\n")
        key = directory / 'developer-key.pem'
        key.write_bytes(b'PRIVATE corrupted client key')
        pending = self.store.request_clean_removal(profile)
        original = (known.read_bytes(), key.read_bytes())
        output = []
        with (patch('cytv.cli.package.verify_payload', return_value={'files': {}}),
              patch('cytv.transport.Path.home', return_value=directory),
              patch('cytv.transport.developer_key') as fetch,
              patch('paramiko.SSHClient.connect') as connect, patch('cytv.cli.sleep') as delay,
              patch('cytv.cli.Installer') as installer):
            code = cli.main(['recover', '--host', profile['host'], '--edition', 'no-root',
                             '--data-dir', self.tmp.name, '--language', 'en'], write=output.append)
        delay.assert_not_called()
        connect.assert_not_called()
        fetch.assert_not_called()
        installer.assert_not_called()
        self.assertEqual(code, 2)
        self.assertIn('Check the local SSH key', '\n'.join(output))
        report = json.loads(next(Path(self.tmp.name).glob('reports/*.json')).read_text())
        self.assertEqual(report['reason_code'], 'ssh-key-file')
        self.assertEqual(report['guidance'], {'code': 'ssh-key-file', 'pending': True})
        self.assertNotIn('connection', report)
        self.assertNotIn('PRIVATE', str(output) + json.dumps(report))
        self.assertEqual((known.read_bytes(), key.read_bytes()), original)
        self.assertEqual(self.store.pending(profile), pending)

    def test_existing_or_observed_removal_never_replaces_missing_credentials(self):
        import paramiko
        profile = state.target('192.0.2.55', 'no-root')
        self.store.save(profile)
        directory = self.store.device_path(profile)
        pending = self.store.request_clean_removal(profile)
        pin = paramiko.ECDSAKey.generate()
        known = directory / 'known_hosts'
        known.write_text(f"[{profile['host']}]:9922 {pin.get_name()} {pin.get_base64()}\n")
        for args, changes in (
                (['status', '--read-only'], {}),
                (['doctor'], {}),
                (['recover', '--non-interactive'], {}),
                (['recover'], {'connection_pending': False}),
                (['recover'], {'stage': 'controls-restored'}),
                (['recover'], {'previous': {'action': 'install'}}),
                (['recover'], {'original_receipt': 'removal-original.json'}),
                (['recover'], {'product_operation': 'a' * 32})):
            with (self.subTest(args=args, changes=changes),
                  patch('cytv.cli.package.verify_payload', return_value={'files': {}}),
                  patch('cytv.transport.Path.home', return_value=directory),
                  patch('cytv.transport.developer_key') as fetch,
                  patch('paramiko.SSHClient.connect') as connect):
                receipt = dict(pending, **changes)
                state.private_write(directory / 'operation.json', json.dumps(receipt).encode())
                prompt = Mock(return_value='PRIVATE')
                code = cli.main([*args, '--host', profile['host'], '--edition', 'no-root',
                                 '--data-dir', self.tmp.name, '--language', 'en'],
                                ask=prompt, secret=prompt, write=lambda _: None)
                self.assertEqual(code, 2)
                prompt.assert_not_called()
                fetch.assert_not_called()
                connect.assert_not_called()
                self.assertEqual(self.store.pending(profile), receipt)
                self.assertFalse((directory / 'developer-key.pem').exists())

    def test_external_connector_cannot_finish_the_desktop_first_login(self):
        profile = state.target('192.0.2.55', 'no-root')
        self.store.save(profile)
        directory = self.store.device_path(profile)
        pending = self.store.request_clean_removal(profile)
        (directory / 'known_hosts').write_text('external connector pin')
        connector = Mock()
        with patch('cytv.cli.package.verify_payload', return_value={'files': {}}):
            code = cli.main(['recover', '--host', profile['host'], '--edition', 'no-root',
                             '--data-dir', self.tmp.name, '--language', 'en'],
                            ask=lambda _: 'n', write=lambda _: None, connect=connector)
        self.assertEqual(code, 0)
        connector.assert_called_once()
        self.assertFalse(connector.call_args.kwargs['persist'])
        self.assertEqual(self.store.pending(profile), pending)
        self.assertFalse((directory / 'developer-key.pem').exists())

    def test_interrupted_clean_remove_labels_only_the_local_checkpoint(self):
        from cytv.errors import TVCommandError
        self.store.begin(self.profile, 'uninstall')
        self.store.checkpoint(self.profile, stage='controls-restored')
        for action, code in [('clean-remove', -1), ('clean-remove', 1), ('inspect', -1)]:
            with self.subTest(action=action, code=code):
                error = TVCommandError(code)
                error.root_action = action
                error.root_boundary = 'driver'
                pending = self.report(error, 'recover', 'recover')['pending']
                self.assertEqual(pending['stage'], 'controls-restored')
                if action == 'clean-remove' and code == -1:
                    self.assertEqual(pending['stage_source'], 'installer-checkpoint')
                    self.assertEqual(pending['current_tv_stage'], 'unknown')
                else:
                    self.assertNotIn('current_tv_stage', pending)

    def test_typed_socket_causes_survive_current_and_previous_attempt_export(self):
        cases = [(PermissionError(errno.EACCES, 'PRIVATE'), 'access-denied'),
                 (PermissionError(errno.EPERM, 'PRIVATE'), 'access-denied'),
                 (ConnectionRefusedError(errno.ECONNREFUSED, 'PRIVATE'), 'refused'),
                 (TimeoutError('PRIVATE'), 'timeout'),
                 (OSError(errno.ETIMEDOUT, 'PRIVATE'), 'timeout'),
                 (OSError(errno.EHOSTUNREACH, 'PRIVATE'), 'host-unreachable'),
                 (OSError(errno.ENETUNREACH, 'PRIVATE'), 'network-unreachable'),
                 (socket.gaierror(socket.EAI_NONAME, 'PRIVATE'), 'name-resolution'),
                 (OSError(errno.EIO, 'PRIVATE'), 'unknown')]
        for cause, category in cases:
            for wrapped in (False, True):
                error = NoValidConnectionsError({('PRIVATE-HOST', 22): cause}) if wrapped else cause
                with self.subTest(category=category, wrapped=wrapped):
                    report = self.report(error)
                    expected = {'protocol': 'ssh', 'causes': [category]}
                    self.assertEqual(report.get('connection'), expected)
                    self.assertEqual(report['previous_attempt_failure'].get('connection'), expected)

    def test_mixed_causes_are_bounded_unique_and_do_not_claim_a_single_cause(self):
        error = NoValidConnectionsError({('PRIVATE-A', 22): OSError(errno.EACCES, 'PRIVATE'),
                                        ('PRIVATE-B', 22): OSError(errno.ECONNREFUSED, 'PRIVATE'),
                                        ('PRIVATE-C', 22): OSError(errno.ECONNREFUSED, 'PRIVATE')})
        report = self.report(error)
        self.assertEqual(report.get('connection'), {'protocol': 'ssh', 'causes': ['access-denied', 'refused']})
        self.assertEqual(report['reason_code'], 'ssh-unreachable')
        self.assertEqual(for_error(error, 'ssh-connect', self.profile)['code'], 'ssh-unreachable')

    def test_original_and_observation_history_keep_separate_socket_causes(self):
        self.store.begin(self.profile, 'install')
        original = self.report(OSError(errno.EHOSTUNREACH, 'PRIVATE'))
        expected = {'protocol': 'ssh', 'causes': ['host-unreachable']}
        self.assertEqual(original['first_failure'].get('connection'), expected)
        self.store = state.Store(self.tmp.name)
        later = self.report(TimeoutError('PRIVATE'), action='doctor')
        self.assertEqual(later['first_failure'].get('connection'), expected)
        self.assertEqual(later['observation_failure'].get('connection'), {'protocol': 'ssh', 'causes': ['timeout']})

    def test_reexport_filters_untrusted_and_malformed_categories(self):
        for causes, expected in [(['refused', 'PRIVATE', {'private': 'PRIVATE'}, 'refused', True], ['refused']),
                                 ('PRIVATE', []), ({'PRIVATE': 'refused'}, []), (None, [])]:
            result = diagnostics.context.failure_summary({'connection': {
                'protocol': 'ssh', 'causes': causes, 'address': 'PRIVATE', 'errors': 'PRIVATE'}})
            self.assertEqual(result.get('connection'), {'protocol': 'ssh', 'causes': expected})
            self.assertNotIn('PRIVATE', json.dumps(result))

    def test_no_socket_evidence_for_key_file_authentication_other_phases_or_success(self):
        errors = [PermissionError(errno.EACCES, 'PRIVATE', '/PRIVATE/key.pem'),
                  type('AuthenticationException', (Exception,), {})('PRIVATE'), None]
        for error in errors:
            self.assertNotIn('connection', self.report(error))
        self.assertNotIn('connection', self.report(OSError(errno.EHOSTUNREACH, 'PRIVATE'), phase='install-root'))

    def test_doctor_failure_reaches_normal_report_without_device_work_or_retry(self):
        connect = Mock(side_effect=NoValidConnectionsError({
            ('PRIVATE-HOST', 22): OSError(errno.EHOSTUNREACH, 'PRIVATE')}))
        with patch('cytv.cli.package.verify_payload', return_value={}), patch('cytv.cli.Installer') as installer:
            code = cli.main(['doctor', '--report', '--host', '192.0.2.55', '--edition', 'root',
                             '--data-dir', self.tmp.name, '--language', 'en', '--yes'],
                            write=lambda _: None, connect=connect)
        self.assertEqual(code, 1)
        connect.assert_called_once()
        installer.assert_not_called()
        report = json.loads(next(Path(self.tmp.name).glob('reports/*.json')).read_text())
        self.assertEqual(report['connection'], {'protocol': 'ssh', 'causes': ['host-unreachable']})
        self.assertEqual(report['observation_failure']['connection'], report['connection'])
        self.assertEqual(report['checks']['ssh'], 'fail')
        self.assertEqual(report['checks']['root-user'], 'pending')
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertNotIn('192.0.2.55', json.dumps(report))

    def test_windows_native_errno_constants_preserve_wsa_categories(self):
        # CPython exposes these WSA values as errno's socket constants on Windows.
        native = {'ECONNREFUSED': 10061, 'ETIMEDOUT': 10060,
                  'EHOSTUNREACH': 10065, 'ENETUNREACH': 10051}
        with patch.multiple(errno, **native):
            for number, category in [(10061, 'refused'), (10060, 'timeout'),
                                     (10065, 'host-unreachable'), (10051, 'network-unreachable')]:
                for wrapped in (False, True):
                    cause = OSError(number, 'PRIVATE')
                    error = NoValidConnectionsError({('PRIVATE-HOST', 22): cause}) if wrapped else cause
                    with self.subTest(number=number, wrapped=wrapped):
                        report = self.report(error)
                        self.assertEqual(report.get('connection'), {'protocol': 'ssh', 'causes': [category]})
