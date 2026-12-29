"""Replacement uses verified full removal, then the selected installer payload."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import ANY, Mock, MagicMock, patch

from cytv import operations
from cytv.errors import ExistingRoot, UserError
from tests.cytv import test_operations as fixture
from cytv import cli, state


class RootReinstallationFlowTests(unittest.TestCase):
    def run_install(self, pending=False, approve=True, non_interactive=False, native=False, extra=(), manifest=None,
                    preflight=None, yes=True, answer=None, home_record='CYTV_HOME absent'):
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
            inst.root_reinstall_home = None
            from cytv.home_chooser import PROBE
            inst.remote.run.side_effect = lambda cmd, **kw: 'CYTV_HOME_CHOOSER 0 0 0' if cmd == PROBE else home_record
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
            self.output = output
            def ask(question):
                questions.append(str(question))
                if 'Reinstall Root using this installer' in question:
                    return 'y'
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

    def test_chooser_recheck_discovers_existing_root_before_any_replacement(self):
        from cytv.root_capabilities import RootCapabilityError
        from cytv import home_chooser
        attempts = []

        def preflight(info, **options):
            attempts.append(options)
            if len(attempts) == 1:
                info['root_compositor_failure'] = 'keyfilters-incompatible'
                info['root_keyfilters_probe'] = {'state': 'incompatible', 'predicate': 'path-outside-contract',
                    'entries': [{'source': 'home-chooser-directory', 'file_state': 'present'}]}
                raise RootCapabilityError()
            raise ExistingRoot('existing')

        with patch('cytv.home_chooser.require_lg_home') as selected, \
                patch('cytv.home_chooser.offer', return_value=home_chooser.STANDARD), \
                patch('cytv.home_handoff.takeover') as takeover:
            _, inst, questions, _ = self.run_install(preflight=preflight, yes=False,
                                                      answer=lambda q: 'n' if 'Reinstall Root?' in q else 'y')
        self.assertTrue(selected.call_args.kwargs['releasing'])
        self.assertTrue(any('Reinstall Root?' in q for q in questions), questions)
        inst.install.assert_not_called()
        takeover.assert_not_called()

    def test_reinstall_offers_the_home_button_step_before_removal(self):
        # Home Chooser mode (#997): a reinstall asks before anything is removed
        # and saves the choice for the removal receipt.
        from cytv import home_chooser
        for choice, manager in ((home_chooser.MANAGER, home_chooser.MANAGER), (home_chooser.STANDARD, None)):
            with self.subTest(choice=choice):
                order = []
                def offer(installer, ask, write, **_):
                    order.append('offer')
                    return choice
                def answer(question):
                    order.append(question)
                    return 'y' if 'Reinstall Root?' in question else ''
                with patch('cytv.home_chooser.offer', side_effect=offer), \
                        patch('cytv.home_chooser.require_lg_home') as selected:
                    code, inst, _, output = self.run_install(yes=False, answer=answer)
                self.assertEqual(code, 0, str(output))
                reinstall = next(i for i, q in enumerate(order) if 'Reinstall Root?' in q)
                self.assertLess(order.index('offer'), reinstall, order)
                self.assertEqual(inst.home_manager, manager)
                self.assertEqual(inst.root_reinstall_home, choice)
                self.assertEqual(selected.call_count, 1 if manager else 0)
                self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})

    def test_recorded_home_mode_is_offered_first_and_kept_with_yes(self):
        from cytv import home_chooser
        manager = home_chooser.MANAGER
        for recorded, yes, expected in ((manager, False, {'current': manager, 'keep': False}),
                                        (None, False, {'current': home_chooser.STANDARD, 'keep': False}),
                                        (manager, True, {'current': manager, 'keep': True}),
                                        (None, True, {'current': home_chooser.STANDARD, 'keep': True})):
            with self.subTest(recorded=recorded, yes=yes), \
                    patch.object(home_chooser, 'recorded', return_value=recorded), \
                    patch.object(home_chooser, 'offer', return_value=recorded) as offer, \
                    patch.object(home_chooser, 'require_lg_home') as selected:
                code, inst, _, output = self.run_install(
                    yes=yes, answer=lambda question: 'y' if 'Reinstall Root?' in question else '')
                self.assertEqual(code, 0, str(output))
                self.assertEqual(offer.call_args.kwargs, expected)
                self.assertEqual(inst.home_manager, recorded)
                self.assertEqual(inst.root_reinstall_home, recorded)
                self.assertEqual(selected.call_count, 1 if recorded else 0)

    def test_yes_keeps_verified_mode_but_still_requires_reinstall_approval(self):
        from cytv import home_chooser
        with patch.object(home_chooser, 'observe', return_value={'installed': True, 'launcher_active': False}):
            code, inst, questions, _ = self.run_install(home_record='CYTV_HOME home-chooser\n', approve=False)
        self.assertEqual(code, 0)
        self.assertEqual(inst.home_manager, home_chooser.MANAGER)
        self.assertTrue(any('Reinstall Root?' in q for q in questions))
        self.assertFalse(any('Home button' in q for q in questions))
        inst.install.assert_not_called()

    def test_yes_asks_for_the_home_mode_when_the_record_is_unreadable(self):
        from cytv import home_chooser
        for answer, manager in (('1', None), ('2', home_chooser.MANAGER)):
            asked = []
            def reply(question):
                if 'Home button' in question:
                    asked.append(question)
                    return answer
                return 'y' if 'Reinstall Root?' in question else 'n'
            with self.subTest(answer=answer), \
                    patch.object(home_chooser, 'observe', return_value={'installed': True, 'launcher_active': False}):
                code, inst, _, output = self.run_install(home_record='CYTV_HOME invalid', answer=reply)
                self.assertEqual(code, 0, str(output))
                self.assertEqual(len(asked), 1)
                self.assertEqual(inst.home_manager, manager)
                self.assertEqual(inst.root_reinstall_home, manager or home_chooser.STANDARD)
                self.assertEqual(inst.install.call_args.kwargs, {'reinstall': 'installed'})

    def test_home_button_choice_is_shown_before_the_confirmation(self):
        # Home Chooser mode (#997): the owner sees the choice between the version
        # list and the question, for an installation and a reinstallation.
        from cytv import home_chooser
        lines = {home_chooser.MANAGER: home_chooser.CHOOSER_DETAIL, home_chooser.STANDARD: home_chooser.CYTV_DETAIL}
        for question, preflight in (('Install these versions?', lambda tv_info, **kw: None),
                                    ('Reinstall Root?', None)):
            for choice in (home_chooser.MANAGER, home_chooser.STANDARD, None):
                with self.subTest(question=question, choice=choice):
                    shown = []
                    def answer(prompt):
                        if question in prompt:
                            shown.append(' '.join(' '.join(map(str, self.output)).split()))
                            return 'n'
                        return ''
                    with patch('cytv.home_chooser.offer', return_value=choice), \
                            patch('cytv.home_chooser.require_lg_home'):
                        code, inst, _, output = self.run_install(preflight=preflight, yes=False, answer=answer)
                    self.assertEqual(code, 0, str(output))
                    inst.install.assert_not_called()
                    self.assertEqual(len(shown), 1, str(output))
                    text = shown[0].split('versions in this installer')[-1]
                    for value, line in lines.items():
                        self.assertEqual(text.count(line), 1 if value == choice else 0, text)

    def test_home_chooser_option_is_shown_before_the_confirmation(self):
        from cytv import home_chooser
        with patch('cytv.home_chooser.require_lg_home'):
            code, _, _, output = self.run_install(preflight=lambda tv_info, **kw: None, yes=False,
                                                  extra=['--home-manager', 'home-chooser'],
                                                  answer=lambda q: 'n' if 'Install these versions?' in q else '')
        self.assertEqual(code, 0, str(output))
        self.assertIn(home_chooser.CHOOSER_DETAIL, ' '.join(' '.join(map(str, output)).split()))

    def test_reinstall_without_home_chooser_records_no_choice(self):
        with patch('cytv.home_chooser.offer', return_value=None) as offered:
            code, inst, _, output = self.run_install(yes=False, answer=lambda q: 'y' if 'Reinstall Root?' in q else '')
        self.assertEqual(code, 0, str(output))
        offered.assert_called_once()
        self.assertIsNone(inst.home_manager)
        self.assertIsNone(inst.root_reinstall_home)

    def test_home_chooser_option_is_saved_for_the_reinstall(self):
        with patch('cytv.home_chooser.require_lg_home'), \
                patch('cytv.home_chooser.offer', side_effect=AssertionError('option already chose')):
            code, inst, _, output = self.run_install(yes=False, extra=['--home-manager', 'home-chooser'],
                                                     answer=lambda q: 'y' if 'Reinstall Root?' in q else '')
        self.assertEqual(code, 0, str(output))
        self.assertEqual(inst.root_reinstall_home, 'home-chooser')

    def test_native_reinstall_after_build_change_reviews_original_setup_only(self):
        from cytv.desktop import DesktopConsole

        with tempfile.TemporaryDirectory() as tmp:
            profile = state.target('192.0.2.10', 'root')
            store = state.Store(tmp)
            store.save(profile)
            pin = store.device_dir(profile) / 'known_hosts'
            pin.write_bytes(b'original pin')
            store.request_clean_removal(profile, root_reinstall_payload='a' * 64)
            store.checkpoint(profile, stage='verified-clean', result={'removed': True, 'verified_clean': True})
            store.finish_clean_removal(profile)
            store.begin(profile, 'install', stage='setup', home_backend='c1-native-gate',
                        migrate=False, requires_updater=False, release_sha='b'*64, bundle_sha='c'*64,
                        product_operation='d'*32, product_payload='/tmp/cytv-product-'+'e'*32,
                        **store.root_reinstall_lineage(profile, 'a'*64))
            original = store.pending(profile)
            connect = Mock(return_value=MagicMock())
            output = []

            def resume():
                return cli.main(['install', '--host', profile['host'], '--edition', 'root',
                                 '--data-dir', tmp, '--language', 'en', '--resume-root-reinstall'],
                                ask=lambda question: 'y', connect=connect, payload_root=Path(tmp),
                                write=DesktopConsole(lambda kind, value=None: output.append(value)))

            with (
                patch('cytv.cli.package.verify_payload', return_value={'files': {}}),
                patch('cytv.root_passive.collect', return_value={'schema': 1, 'status': 'native-complete'}) as read,
                patch('cytv.root_gate.check_c3_setup', return_value='f'*32) as check,
                patch('cytv.prompts.confirm', side_effect=[True, True, False]) as confirm,
                patch.object(operations.Installer, 'continue_clean_removal') as remove,
                patch.object(operations.Installer, 'install') as install,
                patch.object(operations.Installer, 'activate_root') as activate,
            ):
                pin.write_bytes(b'changed pin')
                self.assertNotEqual(resume(), 0)
                connect.assert_not_called()
                pin.write_bytes(b'original pin')
                self.assertEqual(resume(), 0, output)
                read.assert_called_once_with(connect.return_value, original['product_operation'], original)
                check.assert_called_once_with(ANY, original)
                self.assertEqual(confirm.call_args.args[0], 'Finish Root setup and turn on Home control?')
                self.assertEqual(store.pending(profile), original)
                confirm.side_effect = [True, True]
                read.return_value = {'schema': 1, 'status': 'unavailable'}
                self.assertNotEqual(resume(), 0)
                self.assertEqual(store.pending(profile), original)

                def changed(*args):
                    store.checkpoint(profile, product_operation='9'*32)
                    return {'schema': 1, 'status': 'native-complete'}

                read.side_effect = changed
                self.assertNotEqual(resume(), 0)
                self.assertEqual(store.pending(profile)['product_operation'], '9'*32)
                check.assert_called_once_with(ANY, original)
                connect.reset_mock()
                store.checkpoint(profile, stage='coordinator-submitted', requires_updater=True,
                                 recovery_protocol='root-final-readback-v1')
                self.assertNotEqual(resume(), 0)
                connect.assert_not_called()
                remove.assert_not_called()
                install.assert_not_called()
                activate.assert_not_called()

    def test_beta_reinstall_after_build_change_requires_consent_and_verified_cleanup(self):
        from cytv.desktop import DesktopConsole
        from cytv.operations import Installer

        with tempfile.TemporaryDirectory() as tmp:
            profile = state.target('192.0.2.10', 'root', root_variant='node012-beta')
            store = state.Store(tmp)
            store.save(profile)
            (store.device_dir(profile) / 'known_hosts').write_bytes(b'original pin')
            (Path(tmp) / 'fallback.png').write_bytes(b'fallback')
            store.request_clean_removal(profile, root_reinstall_payload='a' * 64, root_reinstall_home='cytv')
            store.checkpoint(profile, stage='controls-restored', removal_reason='cleanup-check-failed')
            original = store.pending(profile)
            outer = {'legacy_root_beta': 'legacy-root-beta', 'files': {}}
            beta = {'runtime_variant': 'node012-beta', 'files': {}}
            connect = Mock(return_value=MagicMock())
            output = []

            def resume(answer):
                return cli.main(['install', '--host', profile['host'], '--edition', 'root',
                                 '--data-dir', tmp, '--language', 'en', '--resume-root-reinstall'],
                                ask=lambda question: answer if '[y/N]' in question else '',
                                write=DesktopConsole(lambda kind, value=None: output.append(value)),
                                connect=connect, payload_root=Path(tmp))

            def cleanup(installer, pending, *, resume_removal):
                self.assertEqual(pending['removal_operation'], original['removal_operation'])
                self.assertEqual(installer.manifest, beta)
                result = {'removed': True, 'verified_clean': True}
                store.checkpoint(profile, stage='verified-clean', result=result)
                store.finish_clean_removal(profile)
                return result

            def install(installer, *args, **kwargs):
                self.assertIsNone(store.pending(profile))
                lineage = store.root_reinstall_lineage(profile, installer.root_reinstall_payload)
                self.assertEqual(lineage['root_reinstall_pin'], original['root_reinstall_pin'])
                self.assertEqual(lineage['root_reinstall_home'], 'cytv')
                self.assertEqual(lineage['root_reinstall_variant'], 'node012-beta')
                self.assertNotEqual(lineage['root_reinstall_payload'], original['root_reinstall_payload'])
                return {'home_changed': True, 'updates_ready': True}

            with (
                patch('cytv.cli.package.verify_payload', side_effect=lambda path: beta if path.name == 'legacy-root-beta' else outer),
                patch.object(Installer, '_continue_clean_removal', autospec=True, side_effect=cleanup) as remove,
                patch.object(Installer, 'preflight') as inspect,
                patch.object(Installer, 'select_graphics'),
                patch.object(Installer, 'root_inventory', return_value={'apps': [], 'inputs': []}),
                patch.object(Installer, 'install', autospec=True, side_effect=install) as deliver,
                patch('cytv.cli.install_settings.read_current', return_value={}),
                patch('cytv.cli.install_settings.collect', return_value={}),
                patch('cytv.cli.sleep'),
            ):
                self.assertEqual(resume('n'), 130, output)
                connect.assert_not_called()
                self.assertEqual(store.pending(profile), original)
                pin = store.device_dir(profile) / 'known_hosts'
                pin.write_bytes(b'changed pin')
                self.assertNotEqual(resume('y'), 0)
                connect.assert_not_called()
                self.assertEqual(store.pending(profile), original)
                pin.write_bytes(b'original pin')
                remove.side_effect = None
                remove.return_value = {'removed': True, 'verified_clean': False}
                self.assertNotEqual(resume('y'), 0)
                deliver.assert_not_called()
                inspect.assert_not_called()
                retained = store.pending(profile)
                self.assertEqual(retained['stage'], 'controls-restored')
                self.assertEqual(retained['removal_operation'], original['removal_operation'])
                remove.side_effect = cleanup
                self.assertEqual(resume('y'), 0, output)
                self.assertEqual(remove.call_count, 2)
                inspect.assert_called_once_with(install=True, home_interfaces=True, after_verified_removal=True)
                deliver.assert_called_once()

    def run_continuation(self, home, extra=(), preflight=None):
        """Reopen the desktop installer after verified removal of a reinstall."""
        import hashlib, json
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as cls, \
                patch('cytv.cli.package.verify_payload', return_value={}):
            (Path(tmp) / 'fallback.png').write_bytes(b'fallback')
            profile = state.target('192.0.2.10', 'root')
            store = state.Store(tmp)
            store.save(profile)
            (store.device_dir(profile) / 'known_hosts').write_bytes(b'original pin')
            payload = hashlib.sha256(json.dumps([None, {}], sort_keys=True).encode()).hexdigest()
            store.request_clean_removal(profile, root_reinstall_payload=payload, root_reinstall_home=home)
            store.checkpoint(profile, stage='verified-clean', result={'removed': True, 'verified_clean': True})
            store.finish_clean_removal(profile)
            self.assertEqual(store.root_reinstall(profile).home, home)
            inst = cls.return_value
            inst.home_manager = None
            inst.root_reinstall_home = None
            inst.manifest = {}
            if preflight:
                inst.preflight.side_effect = lambda **kw: preflight(cls.call_args.kwargs['tv_info'], **kw)
            inst.status.return_value = {'deployment_stage': 'installed-recovery-only',
                                       'device': {'result': {'recovery': {'integrity_verified': True}}}}
            inst.version_summary.return_value = []
            inst.root_inventory.return_value = {'apps': [{'id': 'video', 'title': 'Video'}], 'inputs': []}
            inst.install.return_value = {'home_changed': True, 'updates_ready': True}
            inst.has_root_updater.return_value = True
            from cytv.desktop import DesktopConsole
            output = []
            write = DesktopConsole(lambda kind, value=None: output.append(value))
            code = cli.main(['install', '--host', profile['host'], '--edition', 'root', '--data-dir', tmp,
                             '--language', 'en', '--resume-root-reinstall'] + list(extra),
                            ask=lambda question: 'y', write=write, connect=lambda *_: MagicMock(),
                            payload_root=Path(tmp))
            return code, inst, output

    def test_chooser_retry_keeps_verified_cleanup_and_saved_home_choice(self):
        from cytv.root_capabilities import RootCapabilityError
        attempts = []

        def preflight(info, **options):
            attempts.append(options)
            if len(attempts) == 1:
                info['root_compositor_failure'] = 'keyfilters-incompatible'
                info['root_keyfilters_probe'] = {'state': 'incompatible', 'predicate': 'path-outside-contract',
                    'entries': [{'source': 'home-chooser-directory', 'file_state': 'present'}]}
                raise RootCapabilityError()

        with patch('cytv.home_chooser.require_lg_home') as selected, \
                patch('cytv.home_chooser.offer', side_effect=AssertionError('choice already saved')):
            _, inst, _ = self.run_continuation('cytv', preflight=preflight)
        self.assertTrue(selected.call_args.kwargs['releasing'])
        self.assertEqual(attempts, [dict(install=True, home_interfaces=True, after_verified_removal=True)] * 2)
        self.assertEqual(inst.root_reinstall_home, 'cytv')
        inst.install.assert_called_once()

    def test_resumed_reinstall_keeps_the_saved_home_button_choice(self):
        from cytv import home_chooser
        for home, manager in ((home_chooser.MANAGER, home_chooser.MANAGER), (home_chooser.STANDARD, None)):
            with self.subTest(home=home), \
                    patch('cytv.home_chooser.offer', side_effect=AssertionError('choice was saved')):
                # The mocked installer delivers nothing, so only the bound choice is checked.
                _, inst, output = self.run_continuation(home)
                self.assertIn('Continue Root installation?', output)
                self.assertEqual(inst.home_manager, manager)
                self.assertEqual(inst.root_reinstall_home, home)
                inst.install.assert_called_once()

    def test_resumed_reinstall_rejects_a_different_home_option(self):
        with patch('cytv.home_chooser.offer', side_effect=AssertionError('choice was saved')):
            code, inst, output = self.run_continuation('cytv', extra=['--home-manager', 'home-chooser'])
        self.assertNotEqual(code, 0)
        inst.install.assert_not_called()
        self.assertIn('Home button choice made before removal', ' '.join(' '.join(map(str, output)).split()))

    def test_resumed_reinstall_without_a_saved_choice_offers_the_step(self):
        from cytv import home_chooser
        with patch('cytv.home_chooser.offer', return_value=home_chooser.STANDARD) as offered:
            _, inst, output = self.run_continuation(None)
        offered.assert_called_once()
        inst.install.assert_called_once()
        self.assertIsNone(inst.home_manager)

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

    def test_removal_receipt_keeps_the_home_button_choice(self):
        # Home Chooser mode (#997): saved before removal, readable after verified
        # cleanup and carried into the install receipt's lineage.
        inst = self.installer(fixture.Remote(), 'root')
        digest = 'a' * 64
        (self.store.device_dir(inst.profile) / 'known_hosts').write_bytes(b'original pin')
        with self.assertRaises(ValueError):
            self.store.request_clean_removal(inst.profile, root_reinstall_payload=digest, root_reinstall_home='other')
        with self.assertRaises(ValueError):
            self.store.request_clean_removal(inst.profile, root_reinstall_home='home-chooser')
        self.assertIsNone(self.store.pending(inst.profile))
        self.store.request_clean_removal(inst.profile, root_reinstall_payload=digest, root_reinstall_home='home-chooser')
        self.assertEqual(self.store.root_reinstall(inst.profile).home, 'home-chooser')
        self.store.checkpoint(inst.profile, stage='verified-clean', result={'removed': True, 'verified_clean': True})
        self.store.finish_clean_removal(inst.profile)
        saved = self.store.root_reinstall(inst.profile)
        self.assertEqual((saved.stage, saved.home), ('removed', 'home-chooser'))
        self.assertEqual(self.store.root_reinstall_lineage(inst.profile, digest)['root_reinstall_home'], 'home-chooser')

    def test_receipt_with_an_unknown_home_choice_is_not_a_reinstall(self):
        inst = self.installer(fixture.Remote(), 'root')
        (self.store.device_dir(inst.profile) / 'known_hosts').write_bytes(b'original pin')
        self.store.request_clean_removal(inst.profile, root_reinstall_payload='a' * 64)
        self.assertIsNone(self.store.root_reinstall(inst.profile).home)
        self.store.checkpoint(inst.profile, root_reinstall_home='change-home')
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

    def test_reinstall_rejects_backend_change_after_cleanup(self):
        inst = self.installer(fixture.Remote(), 'root')
        inst.prepare_root_reinstall = Mock()
        inst.preflight = Mock(side_effect=lambda **_: inst.tv_info.update(home_backend='c1-native-gate'))
        budget = Mock()
        with self.assertRaises(UserError) as caught:
            operations.prepare_root_delivery(inst, budget, 'installed')
        self.assertEqual(caught.exception.reason_code, 'clean-handoff-refused')
        budget.select_staging.assert_not_called()
        self.assertIsNone(self.store.pending(inst.profile))

    def test_reinstall_rechecks_capacity_after_cleanup_before_delivery(self):
        self.root_bundle()
        inst = self.installer(fixture.Remote(), 'root')
        inst.uninstall_project = Mock(return_value={'removed': True, 'verified_clean': True})
        inst.upload_product = Mock(side_effect=AssertionError('uploaded after capacity changed'))
        original = inst.remote.run
        def run(command, *args, **kwargs):
            if inst.uninstall_project.called and command.startswith('LC_ALL=C df -Pk '):
                return 'fs 10000 10000 0 100% /shared'
            return original(command, *args, **kwargs)
        inst.remote.run = run
        with self.assertRaises(UserError) as caught:
            inst.install(self.inventory, reinstall='installed')
        self.assertEqual(caught.exception.reason_code, 'tv-storage-full')
        inst.uninstall_project.assert_called_once()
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
