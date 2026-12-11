"""Replacement uses verified full removal, then the selected installer payload."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

from cytv import operations
from cytv.errors import ExistingRoot, UserError
from tests.cytv import test_operations as fixture
from cytv import cli, state


class RootReinstallationFlowTests(unittest.TestCase):
    def run_install(self, pending=False, approve=True, non_interactive=False, native=False, extra=(), manifest=None,
                    preflight=None, yes=True, answer=None):
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as cls, \
                patch('cytv.cli.package.verify_payload', return_value=manifest or {}):
            (Path(tmp) / 'fallback.png').write_bytes(b'fallback')
            profile = state.target('192.0.2.10', 'root')
            store = state.Store(tmp)
            if pending:
                store.save(profile)
                (store.device_dir(profile) / 'known_hosts').write_bytes(b'original pin')
                store.begin(profile, 'activate-root', stage='enable')
            inst = cls.return_value
            inst.home_manager = None  # Installer default; a Mock attribute would read as a mode.
            inst.manifest = manifest or {}
            if native:
                def retained_native(**_):
                    cls.call_args.kwargs['tv_info']['home_backend'] = 'c1-native-gate'
                    raise ExistingRoot('existing')
                inst.preflight.side_effect = retained_native
            elif preflight is not None:
                inst.preflight.side_effect = lambda **kw: preflight(cls.call_args.kwargs['tv_info'], **kw)
            else:
                inst.preflight.side_effect = ExistingRoot('existing')
            inst.status.return_value = {'deployment_stage': 'installed-recovery-only',
                                       'device': {'result': {'recovery': {'integrity_verified': True}}}}
            inst.version_summary.return_value = []
            inst.root_inventory.return_value = {'apps': [{'id': 'video', 'title': 'Video'}], 'inputs': []}
            inst.install.return_value = {'home_changed': True, 'updates_ready': True}
            inst.has_root_updater.return_value = True
            questions, output = [], []
            def ask(question):
                questions.append(str(question))
                if answer is not None:
                    return answer(str(question))
                return ('y' if approve else 'n') if 'Reinstall Root?' in question else 'n'
            code = cli.main(['install', '--host', profile['host'], '--edition', 'root',
                             '--data-dir', tmp, '--language', 'en'] + (['--yes'] if yes else []) +
                            (['--non-interactive'] if non_interactive else []) + list(extra),
                            ask=ask, write=output.append, connect=lambda *_: MagicMock(), payload_root=Path(tmp))
            return code, inst, questions, output

    def test_existing_updater_reinstalls_in_the_same_confirmed_setup(self):
        code, inst, questions, output = self.run_install()
        self.assertEqual(code, 0, str(output))
        self.assertTrue(any('Reinstall Root?' in q for q in questions), questions)
        self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})
        inst.uninstall_project.assert_not_called()  # The real install validates its replacement first.

    def test_retained_native_runtime_offers_confirmed_reinstallation(self):
        code, inst, questions, output = self.run_install(native=True)
        self.assertEqual(code, 0, str(output))
        self.assertTrue(any('Reinstall Root?' in q for q in questions), questions)
        self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})

    def test_pending_activation_offers_reinstallation_instead_of_old_runtime_retry(self):
        code, inst, questions, output = self.run_install(pending=True)
        self.assertEqual(code, 0, str(output))
        self.assertTrue(any('Reinstall Root?' in q for q in questions), questions)
        self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})
        inst.observe_recovery.assert_not_called()
        inst.resume_root_setup.assert_not_called()

    def test_home_chooser_option_is_honored_when_replacing_an_unfinished_activation(self):
        # Home Chooser mode (#997): bound before branching; checked before replacement.
        checked = []
        with patch('cytv.home_chooser.require_lg_home',
                   side_effect=lambda installer, **kw: checked.append((installer.home_manager, kw['required']))):
            code, inst, questions, output = self.run_install(pending=True, extra=['--home-manager', 'home-chooser'])
        self.assertEqual(code, 0, str(output))
        self.assertEqual(checked, [('home-chooser', True)])
        self.assertEqual(inst.home_manager, 'home-chooser')
        self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})

    def test_replacing_an_activation_without_the_option_never_checks_home_chooser(self):
        with patch('cytv.home_chooser.require_lg_home', side_effect=AssertionError('not requested')):
            code, inst, _, output = self.run_install(pending=True)
        self.assertEqual(code, 0, str(output))
        self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})

    def test_home_chooser_option_with_missing_home_chooser_stops_before_replacement(self):
        from cytv.errors import UserError as Error
        from cytv import home_chooser
        with patch('cytv.home_chooser.require_lg_home',
                   side_effect=Error(home_chooser.NOT_INSTALLED, reason_code='home-chooser-missing')):
            code, inst, _, output = self.run_install(pending=True, extra=['--home-manager', 'home-chooser'])
        self.assertNotEqual(code, 0)
        inst.install.assert_not_called()
        self.assertIn(home_chooser.NOT_INSTALLED, ' '.join(' '.join(map(str, output)).split()))

    def test_single_tile_setup_rejects_the_option_before_the_tv_handoff(self):
        with patch('cytv.single_tile_root.handoff', side_effect=AssertionError('no handoff')):
            code, inst, _, output = self.run_install(extra=['--home-manager', 'home-chooser'],
                                                     manifest={'single_tile': True})
        self.assertNotEqual(code, 0)
        inst.install.assert_not_called()
        self.assertIn('TV review screen', ' '.join(' '.join(map(str, output)).split()))

    def test_launcher_conflict_cleared_in_home_chooser_reruns_admission(self):
        # The first admission saw Home Chooser's launcher as a Home conflict. After
        # choosing Home Chooser mode and selecting LG Home, admission runs again
        # instead of keeping the stale conflict (#997).
        from cytv.root_capabilities import NativeHomeScriptError
        from cytv import home_chooser
        calls = []

        def preflight(tv_info, **kw):
            calls.append(kw)
            if len(calls) == 1:
                tv_info['root_compositor_failure'] = 'native-home-incompatible'
                raise NativeHomeScriptError()

        with patch('cytv.home_chooser.offer', return_value=home_chooser.MANAGER), \
                patch('cytv.home_chooser.require_lg_home') as selected, \
                patch('cytv.home_handoff.takeover', side_effect=AssertionError('stale conflict')):
            code, inst, _, output = self.run_install(preflight=preflight, yes=False,
                                                     answer=lambda q: 'y' if 'Install these versions?' in q else '')
        self.assertEqual(code, 0, str(output))
        selected.assert_called_once()
        self.assertEqual(calls, [dict(install=True, home_interfaces=True)] * 2)
        self.assertEqual(inst.home_manager, home_chooser.MANAGER)
        inst.install.assert_called_once()

    def test_declining_reinstallation_leaves_the_tv_unchanged(self):
        code, inst, _, output = self.run_install(approve=False)
        self.assertEqual(code, 0, str(output))
        inst.install.assert_not_called()
        inst.uninstall_project.assert_not_called()

    def test_yes_does_not_approve_noninteractive_replacement(self):
        code, inst, _, _ = self.run_install(non_interactive=True)
        self.assertEqual(code, 2)
        inst.install.assert_not_called()
        inst.uninstall_project.assert_not_called()


class RootReinstallationTests(unittest.TestCase):
    setUp = fixture.OperationTests.setUp
    installer = fixture.OperationTests.installer
    root_bundle = fixture.OperationTests.root_bundle

    def test_reinstall_successor_keeps_goal_until_real_install_finishes(self):
        self.root_bundle()
        inst = self.installer(fixture.Remote(), 'root')
        digest = 'a' * 64
        (self.store.device_dir(inst.profile) / 'known_hosts').write_bytes(b'original pin')
        self.store.request_clean_removal(inst.profile, root_reinstall_payload=digest)
        self.store.checkpoint(inst.profile, stage='verified-clean',
                              result={'removed':True, 'verified_clean':True})
        self.store.finish_clean_removal(inst.profile)
        saved = self.store.root_reinstall(inst.profile)
        self.assertEqual((saved.stage, saved.payload), ('removed', digest))
        inst.root_reinstall_payload = digest
        inst.uninstall_project = Mock(side_effect=AssertionError('Completed cleanup cannot run again'))
        original = inst.await_product

        def deliver(*args, **kwargs):
            active = self.store.root_reinstall(inst.profile)
            self.assertEqual((active.stage, active.payload), ('installing', digest))
            self.assertNotEqual(active.operation, saved.operation)
            return original(*args, **kwargs)

        inst.await_product = deliver
        self.assertTrue(inst.install(self.inventory)['home_changed'])
        self.assertIsNone(self.store.root_reinstall(inst.profile))

    def test_reinstall_submission_preserves_blocked_inspection_after_inventory(self):
        self.root_bundle()
        remote = fixture.Remote()
        run = remote.run
        remote.run = lambda command, **kw: ('CYTV_EXISTING_ROOT' if 'CYTV_EXISTING_ROOT' in command
                                           else run(command, **kw))
        inst = self.installer(remote, 'root')
        inst.root_reinstall_payload = 'a' * 64
        (self.store.device_dir(inst.profile) / 'known_hosts').write_bytes(b'original pin')
        self.store.request_clean_removal(inst.profile, root_reinstall_payload=inst.root_reinstall_payload)
        self.store.checkpoint(inst.profile, stage='verified-clean',
                              result={'removed': True, 'verified_clean': True})
        self.store.finish_clean_removal(inst.profile)
        saved = self.store.root_reinstall(inst.profile)
        inst.product_action = Mock(return_value={'state': 'recovery_required', 'stage': 'blocked'})

        with self.assertRaises(UserError) as caught:
            inst.install(self.inventory)

        self.assertNotIsInstance(caught.exception, ExistingRoot)
        self.assertEqual(caught.exception.reason_code, 'root-operation-unconfirmed')
        self.assertEqual(self.store.root_reinstall(inst.profile), saved)
        self.assertIsNone(self.store.pending(inst.profile))

    def test_self_consistent_old_runtime_requires_explicit_reinstallation(self):
        self.root_bundle()
        remote = fixture.Remote()
        original = remote.run
        remote.run = lambda command, **kw: ('CYTV_EXISTING_ROOT' if 'CYTV_EXISTING_ROOT' in command
                                           else original(command, **kw))
        inst = self.installer(remote, 'root')
        inst.root_installation = Mock(return_value={'state': 'installed', 'can_maintain': True})
        with self.assertRaises(ExistingRoot):
            inst.preflight(install=True, home_interfaces=True)
        self.assertIsNone(self.store.pending(inst.profile))

    def test_reinstall_cleans_complete_project_before_delivering_new_runtime(self):
        self.root_bundle()
        inst = self.installer(fixture.Remote(), 'root')
        inst.has_root_updater = Mock(return_value=True)
        order = []
        def remove():
            order.append('remove')
            return {'removed': True, 'verified_clean': True, 'restart_required': False}
        inst.uninstall_project = Mock(side_effect=remove)
        original = inst.await_product
        def deliver(*args, **kw):
            order.append('install')
            return original(*args, **kw)
        inst.await_product = deliver
        inst.root_archive = Mock(side_effect=AssertionError('No retained driver or archive needed'))
        result = inst.install(self.inventory, reinstall='installed')
        self.assertTrue(result['home_changed'])
        self.assertEqual(order, ['remove', 'install'])
        self.assertIsNone(self.store.pending(inst.profile))

    def test_failed_activation_can_be_explicitly_replaced_without_binding_resume(self):
        self.root_bundle()
        inst = self.installer(fixture.Remote(), 'root')
        self.store.begin(inst.profile, 'activate-root', stage='enable')
        original = self.store.pending(inst.profile)
        def remove():
            self.assertEqual(self.store.pending(inst.profile), original)
            self.store.finish(inst.profile)
            return {'removed': True, 'verified_clean': True}
        inst.uninstall_project = Mock(side_effect=remove)
        inst.can_resume_root_activation = Mock(side_effect=AssertionError('Old binding is not retry authority'))
        self.assertTrue(inst.install(self.inventory, reinstall='installed')['home_changed'])
        inst.uninstall_project.assert_called_once()

    def test_selected_runtime_mismatch_never_enables_or_stops_helper(self):
        self.root_bundle()
        remote = fixture.Remote()
        original = remote.run
        def run(command, data=None, **kw):
            if data and b'CYTV_SELECTED_RUNTIME_VERIFIED' in data:
                return 'CYTV_SELECTED_RUNTIME_MISMATCH'
            return original(command, data=data, **kw)
        remote.run = run
        inst = self.installer(remote, 'root')
        self.store.begin(inst.profile, 'activate-root', stage='enable')
        before = self.store.pending(inst.profile)
        inst.root_action = Mock(side_effect=AssertionError('Old runtime must not execute'))
        inst.stop_root_helper_for_activation = Mock()
        with self.assertRaises(UserError) as caught:
            inst.activate_root()
        self.assertEqual(caught.exception.reason_code, 'installer-runtime-mismatch')
        self.assertEqual(self.store.pending(inst.profile), before)
        inst.stop_root_helper_for_activation.assert_not_called()

    def test_worker_runtime_mismatch_keeps_specific_reason(self):
        inst = self.installer(fixture.Remote(), 'root')
        inst.product_action = Mock(return_value={'state': 'recovery_required',
                                                'code': 'installer-runtime-mismatch'})
        with self.assertRaises(UserError) as caught:
            inst.await_product('install', 'a' * 32, '/tmp/selected')
        self.assertEqual(caught.exception.reason_code, 'installer-runtime-mismatch')
        inst.product_action.assert_called_once()

    def test_verified_cleanup_recreates_retired_support_before_inspection(self):
        self.root_bundle()
        remote = fixture.Remote()
        inst = self.installer(remote, 'root')
        old_stage = inst.coordinator_code()
        inst._recovery_code = '/tmp/retired-recovery'
        inst._selected_python = '/retired/python'
        inst.uninstall_project = Mock(return_value={'removed': True, 'verified_clean': True})
        inst.prepare_root_reinstall()
        # Full removal retires these files. Simulate the execution boundary,
        # then exercise staging and inspection rather than only cache values.
        original = remote.run
        def run(command, **kw):
            if old_stage + '/install_driver.py' in command:
                self.fail('Retired coordinator was executed')
            return original(command, **kw)
        remote.run = run
        self.assertNotIn('_recovery_code', vars(inst))
        self.assertNotIn('_selected_python', vars(inst))
        self.assertEqual(inst.root_installation()['state'], 'fresh')
        self.assertNotEqual(inst.coordinator_code(), old_stage)

    def test_replacement_permission_does_not_ignore_another_saved_operation(self):
        with tempfile.TemporaryDirectory() as tmp:
            from cytv.root_runtime import require_idle
            store = state.Store(tmp)
            profile = state.target('192.0.2.10', 'root')
            other = state.target(profile['host'], 'no-root')
            store.save(profile); store.save(other)
            store.begin(profile, 'activate-root', stage='enable')
            pending = store.pending(profile)
            require_idle(store, profile, replacing=pending)
            store.begin(other, 'install')
            with self.assertRaises(UserError):
                require_idle(store, profile, replacing=pending)

    def test_incomplete_removal_never_submits_replacement(self):
        self.root_bundle()
        for result in ({'removed': True}, {'removed': True, 'verified_clean': False},
                       {'removed': True, 'verified_clean': True, 'restart_required': True}):
            with self.subTest(result=result):
                inst = self.installer(fixture.Remote(), 'root')
                inst.uninstall_project = Mock(return_value=result)
                inst.await_product = Mock(side_effect=AssertionError('Replacement must wait'))
                with self.assertRaises(UserError):
                    inst.install(self.inventory, reinstall='installed')
                inst.uninstall_project.assert_called_once()
                inst.await_product.assert_not_called()


if __name__ == '__main__':
    unittest.main()
