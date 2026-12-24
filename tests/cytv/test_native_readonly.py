"""Regression tests for interrupted direct Root installs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from cytv import cli, i18n, root_runtime, state, transport
from cytv.operations import Installer
from cytv.recovery_state import setup_actions


class NativeReadOnlyTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.language_choice())
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = state.Store(Path(folder.name))
        self.profile = state.target('192.0.2.10', 'root', 22, root_variant='node012-beta')
        self.store.save(self.profile)
        self.folder = self.store.device_dir(self.profile)
        state.private_write(self.folder/'known_hosts', b'fixture-host-key')
        self.store.begin(self.profile, 'install', stage='setup', home_backend='c1-native-gate',
                         requires_updater=False, release_sha='a'*64, bundle_sha='b'*64, migrate=False,
                         native_payload='/var/lib/clean-your-tv-root-staging/cytv-c1-root-'+'c'*32)
        self.pending = self.store.pending(self.profile)

    def test_password_only_with_explicit_read_only_and_no_receipt_changes(self):
        def snapshot():
            return {p: p.read_bytes() for p in self.store.root.rglob('*') if p.is_file()}
        before = snapshot()
        remote = Mock()
        remote.run.return_value = json.dumps(dict(status='read', deployment_stage='install-submitting',
                                                  request_binding='missing', private='never print'))
        def connect(profile, directory, secret, trust, *, persist):
            self.assertFalse(persist)
            self.assertEqual(directory, self.folder)
            server = Mock()
            server.auth_password.return_value = []
            transport.root_auth(secret, profile, automatic=False, password_fallback=True).authenticate(server)
            return remote
        args = ['status', '--host', self.profile['host'], '--port', '22', '--edition', 'root',
                '--root-variant', 'node012-beta', '--data-dir', str(self.store.root), '--language', 'en']
        for extra in (['--non-interactive'], []):
            password = Mock(return_value='fixture-secret')
            output = []
            with patch.object(cli.package, 'verify_payload', return_value={}), \
                    patch.object(root_runtime, 'select_payload', return_value=(self.folder, {})), \
                    patch.object(Installer, 'root_action', side_effect=AssertionError):
                code = cli.main(args + ['--read-only'] + extra, ask=Mock(side_effect=AssertionError),
                                write=output.append, secret=password, connect=connect)
            self.assertEqual(before, snapshot())
            if extra:
                self.assertNotEqual(code, 0)
                password.assert_not_called()
                remote.run.assert_not_called()
                continue
            self.assertEqual(code, 0, output)
            password.assert_called_once()
            self.assertIn('install-submitting', str(output))
            self.assertIn('request_binding', str(output))
            for private in ('fixture-secret', 'never print', self.pending['native_payload']):
                self.assertNotIn(private, str(output))
            remote.upload.assert_not_called()

    def test_read_only_rejects_mutation_and_never_opens_connection(self):
        import contextlib
        import io
        connect = Mock()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            cli.main(['install', '--read-only', '--data-dir', str(self.store.root)], connect=connect)
        self.assertEqual(stopped.exception.code, 2)
        connect.assert_not_called()

    def test_recovery_requires_stock_home_package_integrity_and_bound_request(self):
        with patch.object(Installer, 'use_runtime_variant'):
            installer = Installer(Mock(), self.store, self.profile, self.folder, {}, Mock())
        installer.collect_root_diagnostics = Mock()
        installer.remote.run.return_value = '{"stage":"installed-recovery-only"}'
        effective = dict(backend='c1-native-gate', profiles=None, returnValue=True,
                         mounted=False, healthy=False, stock_verified=True, guardian_pid=0)
        device = dict(backend='c1-native-gate', recovery={'integrity_verified': True},
                      intent={'enabled': False}, effective=effective)
        installer.root_action = Mock(return_value={'result': device})
        installer.root_files_match = Mock(return_value=True)
        proof = dict(status='read', request_binding='matched', current_app_manifest='present')
        with patch('cytv.root_passive.collect_beta', return_value=proof):
            self.assertTrue(installer.observe_recovery()['native_home_off_verified'])
            for target, key, wrong in ((effective, 'stock_verified', False),
                                       (device['intent'], 'enabled', True),
                                       (device['recovery'], 'integrity_verified', False),
                                       (proof, 'request_binding', 'unverified'),
                                       (proof, 'current_app_manifest', 'unavailable')):
                with patch.dict(target, {key: wrong}), self.assertRaises(RuntimeError):
                    installer.finish_root_setup_disabled(self.pending)
            installer.root_files_match.return_value = False
            with self.assertRaises(RuntimeError):
                installer.finish_root_setup_disabled(self.pending)
        self.assertEqual(self.pending, self.store.pending(self.profile))
        self.assertTrue(all(call.args == ('status',) for call in installer.root_action.call_args_list))

    def test_recover_stops_at_unattributed_submission_without_offering_changes(self):
        from cytv.recovery import recover
        from cytv.terminal import Console
        installer = Mock(profile=self.profile, store=self.store, tv_info={})
        write = Console(lambda text: None)
        write.recovery_plan = Mock()
        ask = Mock(side_effect=AssertionError)
        for stage in ('install-submitting', 'install-accepted'):
            result = dict(deployment_stage=stage, device={'deployment_stage': stage},
                          pending=self.pending, can_resume_root_setup=False)
            recover(installer, ask, write, initial_observation=result)
            plan = write.recovery_plan.call_args.args[0]
            self.assertEqual(plan['state'], 'blocked')
            self.assertEqual(plan['actions'], ['check', 'retain-evidence'])
            self.assertEqual(self.store.pending(self.profile), self.pending)
        installer.finish_root_setup_disabled.assert_not_called()
        installer.resume_root_setup.assert_not_called()
        installer.uninstall.assert_not_called()

    def test_finish_only_after_fresh_bound_stock_readback(self):
        with patch.object(Installer, 'use_runtime_variant'):
            installer = Installer(Mock(), self.store, self.profile, self.folder, {}, Mock())
        observation = dict(device={'result': {}}, deployment_stage='installed-recovery-only',
                           can_resume_root_setup=True, native_home_off_verified=True)
        installer.observe_recovery = Mock(return_value=observation)
        installer.activate_root = Mock()
        self.assertIn('finish-home-off', setup_actions(self.profile, self.pending, observation))
        observation['native_home_off_verified'] = False
        with self.assertRaises(RuntimeError):
            installer.finish_root_setup_disabled(expected_pending=self.pending)
        self.assertEqual(self.pending, self.store.pending(self.profile))
        observation['native_home_off_verified'] = True
        installer.finish_root_setup_disabled(expected_pending=self.pending)
        self.assertIsNone(self.store.pending(self.profile))
        installer.activate_root.assert_not_called()
        receipt = next(self.folder.glob('recovery-*.json'))
        self.assertEqual(json.loads(receipt.read_text())['previous'], self.pending)
        self.assertEqual(json.loads((self.folder/'installation.json').read_text())['home_backend'],
                         'c1-native-gate')
