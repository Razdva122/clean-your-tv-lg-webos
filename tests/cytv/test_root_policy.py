"""One Root entry, distinct immutable payloads and operation authority."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from cytv import root_policy, root_runtime, state
from cytv.errors import UserError
from cytv.operations import Installer
from cytv.terminal import Console


class RootPolicy(unittest.TestCase):
    def test_exact_runtime(self):
        for version, expected in (
                ('8.0.0', 'modern'), ('18.2.1', 'modern'), ('0.12.2', 'legacy'),
                ('0.12.3', 'unsupported'), ('0.10.25', 'unsupported'), ('7.9.0', 'unsupported'),
                ('0.12.2-rc', 'unknown'), ('08.0.0', 'unknown'), (None, 'unknown')):
            with self.subTest(version=version):
                self.assertEqual(root_policy.runtime_for(version), expected)

    def test_updates_require_standard_runtime_and_profile(self):
        for variant in (None, 'node012-beta', 'unknown'):
            for backend in ('system-profile', 'c1-native-gate', None):
                for schema in (None, 3, 4, 5):
                    self.assertEqual(root_policy.may_check_updates(variant, backend, schema),
                                     (variant, backend, schema) == (None, 'system-profile', None))

    def test_legacy_selection_never_bypasses_consent_or_retained_state(self):
        for case in ('accept', 'cancel', 'noninteractive', 'retained', 'pending', 'invalid', 'modern', 'w17p'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                store = state.Store(tmp)
                profile = state.target('192.0.2.10', 'root', 2222)
                store.save(profile)
                if case == 'pending':
                    other = state.target(profile['host'], 'no-root')
                    store.save(other)
                    store.begin(other, 'install')
                remote = Mock()
                def run(cmd, **kwargs):
                    if 'CYTV_NODE_VERSION' in cmd:
                        return {'invalid': 'garbage', 'modern': 'CYTV_NODE_VERSION v8.0.0'}.get(
                            case, 'CYTV_NODE_VERSION v0.12.2')
                    if cmd == root_runtime.APPINSTALLD_PROBE:
                        if case == 'w17p':
                            return root_runtime.W17P_APPINSTALLD_SHA256 + '  ' + root_runtime.APPINSTALLD_PATH
                        return ''
                    if cmd == root_runtime.FRESH_PROBE:
                        return 'CYTV_RETAINED_ROOT' if case == 'retained' else 'CYTV_FRESH_ROOT'
                    if 'CYTV_ROOT_STATE' in cmd:
                        return ''
                    raise AssertionError(cmd)
                remote.run.side_effect = run
                installer = Installer(remote, store, profile, Path(tmp), {'legacy_root_beta':'legacy-root-beta'})
                ask = Mock(return_value='' if case == 'cancel' else 'y')
                output = []
                def select():
                    root_runtime.select_for_setup(installer, ask, Console(output.append),
                                                  non_interactive=case == 'noninteractive')
                with patch('cytv.root_runtime.select_payload', return_value=(
                        Path(tmp)/'legacy-root-beta', {'runtime_variant':'node012-beta'})) as payload:
                    if case in ('accept', 'modern'):
                        select()
                    else:
                        with self.assertRaises(EOFError if case == 'cancel' else UserError):
                            select()
                    self.assertEqual(payload.call_count, int(case == 'accept'))
                if case == 'w17p':
                    self.assertNotIn(root_runtime.NOTICE, output)
                self.assertEqual(ask.call_count, int(case in ('cancel', 'accept')))
                self.assertEqual(profile.get('root_variant'), 'node012-beta' if case == 'accept' else None)
                self.assertNotIn('root_variant', store.saved_profile(profile))
                self.assertNotIn('Root Beta', '\n'.join(output))
                remote.upload.assert_not_called()

    def test_old_profile_is_selected_without_variant_for_maintenance(self):
        from cytv import cli
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            saved = state.target('192.0.2.10', 'root', 2222, root_variant='node012-beta')
            store.save(saved)
            store.begin(saved, 'install')
            original = store.pending(saved)
            for name in ('recover', 'uninstall', 'status', 'migrate-root-startup', 'migrate-root-beta'):
                args = cli.parser().parse_args([name, '--host', saved['host'], '--edition', 'root'])
                profile, _ = cli.choose_profile(args, store, self.fail, Console(lambda _: None), None, None)
                self.assertEqual(profile, saved)
                self.assertEqual(store.pending(saved), original)
            self.assertNotIn('beta', cli.parser().format_help().lower())

    def test_doctor_uses_exact_node_probe_without_writing_a_variant(self):
        from tests.cytv.test_operations import Remote
        remote = Remote()
        run = remote.run
        def probe(command, **kwargs):
            if 'CYTV_NODE_VERSION' in command:
                return 'CYTV_NODE_VERSION v0.12.2'
            if command == root_runtime.VENDOR_PROBE:
                return 'CYTV_VENDOR_READY'
            return run(command, **kwargs)
        remote.run = probe
        installer = Installer(remote, None, {'edition': 'root'}, '.', {})
        installer.preflight(diagnose=True)
        self.assertNotIn('root_variant', installer.profile)
        self.assertEqual(installer.checks.results['node-version']['label'], 'TV Node.js 0.12.2')
        self.assertTrue(any(root_runtime.NODE_BETA_PROBE in call[1] for call in remote.calls))
        self.assertFalse(remote.uploads)

    def test_legacy_update_stops_before_supervisor_or_feed_access(self):
        from cytv import root_pc_update
        installer = Mock(profile={'edition':'root', 'root_variant':'node012-beta'})
        installer.store.pending.return_value = None
        with patch.object(root_pc_update, '_supervisor_present') as supervisor:
            with self.assertRaisesRegex(UserError, 'unavailable'):
                root_pc_update.update(installer, self.fail)
            supervisor.assert_not_called()
        installer.remote.run.assert_not_called()
