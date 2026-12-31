import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cytv import cli, state


class CLITests(unittest.TestCase):
    def test_saved_no_root_modes_are_distinguishable_and_host_is_normalized(self):
        from cytv.desktop import DesktopConsole
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            rooted = state.target('tv.local', 'no-root', connection='root-ssh')
            store.save(rooted)
            write = DesktopConsole(lambda *_: None)
            for host in ('tv.local', ' TV.LOCAL '):
                args = cli.parser().parse_args(['doctor', '--host', host, '--edition', 'no-root'])
                self.assertEqual(cli.choose_profile(args, store, None, write, None, None)[0], rooted)
                args.port = 9922
                self.assertEqual(cli.choose_profile(args, store, None, write, None, None)[0],
                                 state.target('tv.local', 'no-root'))
            store.save(state.target('tv.local', 'no-root'))
            args = cli.parser().parse_args(['doctor'])
            cli.choose_profile(args, store, lambda _: '1', write, None, None)
            self.assertEqual({(host, mode) for key, host, mode in write.options if key != '0'},
                             {('tv.local:22', cli.i18n.translate('No-root (Root SSH)')),
                              ('tv.local:9922', cli.i18n.translate('No-root (Developer Mode)'))})

    def test_single_tile_rejects_unsupported_root_options_before_handoff(self):
        from unittest.mock import Mock
        for option in (['--tv-name', 'New'], ['--migrate-home']):
            with self.subTest(option=option), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.package.verify_payload', return_value={'single_tile': True}), \
                    patch('cytv.single_tile_root.handoff') as handoff:
                code, output, _ = self.run_cli(['install', '--host', 'tv.local', '--edition', 'root',
                                                '--yes', '--data-dir', tmp, *option], remote=Mock())
                self.assertEqual(code, 2, output)
                self.assertIn(option[0], output)
                handoff.assert_not_called()

    def test_single_tile_cancellation_and_pairing_failure_follow_verified_removal(self):
        from unittest.mock import Mock
        for answer, error in [('n', None), ('y', ConnectionRefusedError()), ('y', ValueError())]:
            with self.subTest(error=error), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.package.verify_payload', return_value={'single_tile': True}), \
                    patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                    patch('cytv.cli.Installer') as constructor, patch('cytv.tv.SSAP') as ssap:
                installer = constructor.return_value
                def create(*args, **kwargs):
                    installer.tv_info = kwargs['tv_info']
                    return installer
                constructor.side_effect = create
                installer.single_tile_source.return_value = {'old': '1'}
                installer.uninstall_project.return_value = {'removed': True, 'verified_clean': True}
                installer.version_summary.return_value = []
                installer.home_manager = None
                if isinstance(error, ValueError):
                    installer.may_omit_no_root_inputs = None
                    (Path(tmp) / 'fallback.png').write_bytes(b'fallback')
                    ssap.return_value.__enter__.return_value.inventory.side_effect = error
                else:
                    ssap.return_value.__enter__.side_effect = error
                code, output, _ = self.run_cli(['install', '--host', 'tv.local', '--edition', 'no-root',
                                                '--data-dir', tmp], ['y', 'y', 'y', answer], remote=Mock())
                installer.uninstall_project.assert_called_once_with()
                self.assertEqual(code, (2 if isinstance(error, ConnectionRefusedError) else 1) if error else 0, output)
                output = ' '.join(output.split())
                self.assertIn(cli.REMOVED_BEFORE_INSTALL, output)
                self.assertNotIn('No TV changes were made.', output)
                self.assertNotIn('No TV packages were changed', output)
                installer.install.assert_not_called()

    def test_computer_root_update_uses_its_saved_connection_and_reviews_the_signed_release(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.package.verify_payload', return_value={}), \
                patch('cytv.root_pc_update.update') as update:
            profile = state.target('192.0.2.10', 'root')
            store = state.Store(tmp)
            store.save(profile)
            (store.device_dir(profile) / 'known_hosts').write_bytes(b'original pin')

            def approve_update(installer, approve):
                self.assertEqual(installer.profile, profile)
                self.assertTrue(approve('v1.32.0'))
                return {'phase': 'complete', 'release': 'v1.32.0'}

            update.side_effect = approve_update
            code, output, calls = self.run_cli(['update-root', '--language', 'en', '--data-dir', tmp],
                                               ['y'], remote=Mock())
            self.assertEqual((code, len(calls), update.call_count), (0, 1, 1), output)
            self.assertIn('Root update and saved profile verified.', output)

    def test_retired_migration_is_not_an_installer_command(self):
        for desktop in (False, True):
            with self.subTest(desktop=desktop), patch('sys.stderr', new=io.StringIO()):
                parser = cli.parser(desktop=desktop)
                with self.assertRaises(SystemExit) as rejected:
                    parser.parse_args(['migrate-gen2', '--yes'])
                self.assertEqual(rejected.exception.code, 2)
                self.assertNotIn('migrate-gen2', parser.format_help())

    def test_pending_install_cli_shows_separate_uninstall_command(self):
        from unittest.mock import MagicMock
        from cytv.terminal import Console

        for edition, extra in [('root', []), ('root', ['--root-variant', 'node012-beta']),
                               ('no-root', []), ('no-root', ['--connection', 'root-ssh'])]:
            for frontend, noninteractive, requested in [('console', False, 'install'),
                    ('desktop', False, 'install'), ('android', False, 'install'),
                    ('console', True, 'install'), ('console', False, 'recover')]:
                with self.subTest(edition=edition, extra=extra, frontend=frontend,
                                 noninteractive=noninteractive, requested=requested), \
                        tempfile.TemporaryDirectory() as tmp, \
                        patch('cytv.cli.package.verify_payload', return_value={}), \
                        patch('cytv.cli.Installer') as cls:
                    profile = state.target('192.0.2.10', edition,
                        **({'root_variant': 'node012-beta'} if '--root-variant' in extra else
                           {'connection': 'root-ssh'} if '--connection' in extra else {}))
                    store = state.Store(tmp)
                    store.save(profile)
                    (store.device_dir(profile) / 'known_hosts').write_bytes(b'original pin')
                    store.begin(profile, 'install', stage='setup')
                    original = store.pending(profile)
                    cls.return_value.store, cls.return_value.profile = store, profile
                    output = []
                    write = Console(output.append, interactive=False)
                    write.frontend = frontend
                    flags = ['--non-interactive'] if noninteractive else []
                    with patch('cytv.recovery.recover') as recover:
                        cli.main([requested, '--host', profile['host'], '--edition', edition,
                                  '--data-dir', tmp, '--yes', '--language', 'en'] + extra + flags,
                                 write=write, connect=lambda *_: MagicMock(), ask=lambda _: 'y')
                        self.assertEqual(recover.call_count, 1, '\n'.join(output))
                    command = 'cytv uninstall --edition ' + edition
                    if '--connection' in extra:
                        command += ' ' + ' '.join(extra)
                    self.assertNotIn('--root-variant', '\n'.join(output))
                    text = '\n'.join(output)
                    if frontend == 'console' and not noninteractive and requested == 'install':
                        self.assertIn(command, output)
                        self.assertIn('saved preferences will be removed', text)
                        self.assertIn('same executable', text)
                    else:
                        self.assertNotIn(command, text)
                    self.assertEqual(store.pending(profile), original)
                    cls.return_value.uninstall.assert_not_called()
                    cls.return_value.install.assert_not_called()

    def test_43uk6450plc_legacy_root_refusal_exports_preflight_evidence(self):
        from tests.cytv.test_operations import OperationTests, Remote

        fixture = OperationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.root_graphics_bundle()
        fixture.manifest['legacy_root_beta'] = 'legacy-root-beta'

        class LegacyTV(Remote):
            root = True

            def close(self):
                pass

            def luna(self, uri, payload, **kwargs):
                if uri == 'com.webos.service.tv.systemproperty/getSystemInfo':
                    return {'returnValue': True, 'UHD': True, 'modelName': '43UK6450PLC',
                            'firmwareVersion': '05.50.70', 'sdkVersion': '4.4.0'}
                raise AssertionError(f'Unexpected Luna request before edition selection: {uri}')

            def run(self, command, data=None, timeout=30):
                if command == '/usr/bin/node --version':
                    return 'v0.12.2'
                if 'CYTV_NODE_VERSION' in command:
                    return 'CYTV_NODE_VERSION v0.12.2'
                if 'CYTV_FRESH_ROOT' in command:
                    return 'CYTV_FRESH_ROOT'
                if 'CYTV_ROOT_READY' in command and (
                    '/usr/bin/python3' in command or '/usr/bin/node -e' in command
                ):
                    return 'CYTV_ROOT_MISSING'
                return super().run(command, data, timeout)

        remote = LegacyTV()
        data_dir = fixture.root / 'cli-state'
        output = []
        with patch('cytv.cli.package.verify_payload', return_value=fixture.manifest), \
                patch('cytv.root_runtime.select_payload') as select_beta, \
                patch('cytv.tv.SSAP') as ssap:
            code = cli.main(['install', '--host', '192.0.2.10', '--edition', 'root',
                             '--non-interactive', '--yes', '--language', 'en',
                             '--data-dir', str(data_dir)],
                            connect=lambda *_: remote, ask=lambda _: self.fail('Unexpected prompt'),
                            write=output.append, payload_root=fixture.payload)
        self.assertEqual(code, 2, '\n'.join(output))
        self.assertNotIn('No-root — reduced functionality', '\n'.join(output))
        self.assertNotIn('Root Beta — not sufficiently tested', '\n'.join(output))
        select_beta.assert_not_called()
        ssap.assert_not_called()
        self.assertFalse(remote.uploads)

        report_path, = (data_dir / 'reports').glob('diagnostic-*.json')
        report = json.loads(report_path.read_text())
        self.assertEqual(report['phase'], 'inspect-installation')
        self.assertEqual(report['reason_code'], 'root-requirements')
        self.assertEqual(report['edition'], 'root')
        self.assertIsNone(report['pending'])
        tv = report['tv']
        self.assertEqual(tv['modelName'], '43UK6450PLC')
        self.assertEqual(tv['firmwareVersion'], '05.50.70')
        self.assertEqual(tv['sdkVersion'], '4.4.0')
        self.assertEqual((tv['node_version_status'], tv['node_version']), ('read', '0.12.2'))
        self.assertIn('Root setup requires interactive confirmation', '\n'.join(output))
        self.assertFalse(any(status == 'fail' for status in report['checks'].values()))
        for key in ('home-settings', 'home-profiles', 'inventory'):
            self.assertEqual(report['checks'][key], 'pending')

    def test_ssh_command_cancellation_preserves_pending_removal(self):
        from unittest.mock import Mock
        from cytv.desktop import DesktopConsole, SSH_COMMAND_PROMPT

        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            profile = state.target('192.0.2.10', 'root')
            store.save(profile)
            pending = store.request_clean_removal(profile)
            self.assertTrue(pending['connection_pending'])
            remote = Mock()
            events = []
            def cancel(prompt):
                self.assertEqual(prompt, SSH_COMMAND_PROMPT)
                raise EOFError

            code = cli.main(['ssh-command', '--data-dir', tmp, '--language', 'en'],
                            ask=cancel, connect=lambda *_: remote,
                            write=DesktopConsole(lambda *event: events.append(event)))
            self.assertEqual(code, 130)
            self.assertEqual(store.pending(profile), pending)
            self.assertNotIn('report', [kind for kind, _ in events])
            remote.run_command.assert_not_called()
            remote.close.assert_called_once_with()

    def test_root_node_failure_can_complete_no_root_using_the_same_ssh(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=False)

    def test_root_node_failure_hides_no_root_when_storage_is_full(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=False, storage_full=True)

    def test_root_node_failure_offers_no_choice_during_retained_recovery(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=True, retained_root=True)

    def test_root_beta_ribbon_fallback_completes_no_root_using_the_same_ssh(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=True)

    def test_root_beta_home_refusal_offers_no_root_on_confirmed_ramfs(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=True, generic=True)

    def test_root_beta_home_refusal_hides_no_root_when_storage_is_full(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=True, generic=True, storage_full=True)

    def test_root_beta_home_timeout_does_not_offer_no_root(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=True, home_unknown=True)

    def test_root_native_home_unavailable_uses_the_same_checked_alternative(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=False, native_missing=True)

    def test_root_home_refusal_preserves_recovery_when_the_no_root_alternative_is_blocked(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=False, native_missing=True, retained_root=True)

    def test_root_beta_with_keyfilters_but_without_native_home_offers_no_root(self):
        self.assert_no_root_install_after_root_preflight(choose_beta=True, native_missing=True)

    def assert_no_root_install_after_root_preflight(self, choose_beta, generic=False, storage_full=False,
                                                   native_missing=False, home_unknown=False, retained_root=False):
        from cytv.errors import TVCommandError
        from cytv.root_capabilities import NATIVE_HEADERS, NATIVE_HOME_UNAVAILABLE
        from cytv.root_runtime import VENDOR_PROBE
        from cytv.transport import terminal_reply
        from tests.cytv.test_operations import OperationTests, Remote, split_observer_command
        from cytv import no_root_observer
        import shlex
        fixture=OperationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        # Root graphics admission happens before the Node check. The fallback
        # never stages Root Updater, so only the graphics bundle is needed.
        fixture.root_graphics_bundle()
        (fixture.payload/'fallback.png').write_bytes(b'fallback')
        beta_payload = fixture.payload / 'beta-fixture'
        beta_payload.mkdir()
        import shutil
        for folder in ('root', 'root-720p'):
            source = fixture.payload / folder
            if source.is_dir():
                shutil.copytree(source, beta_payload / folder)
        beta_manifest = dict(fixture.manifest, root_backends={'c1-native-gate': {'admission_schema': 3}})
        if choose_beta:
            import hashlib
            beta_manifest['runtime_variant'] = 'node012-beta'
            beta_manifest['files'] = dict(fixture.manifest['files'])
            for path in beta_payload.glob('root*/release.json'):
                path.write_text(json.dumps(dict(json.loads(path.read_bytes()), runtime_variant='node012-beta')))
                bundle = path.with_name('bundle.json')
                data = json.loads(bundle.read_bytes())
                data['files']['release.json'] = hashlib.sha256(path.read_bytes()).hexdigest()
                bundle.write_text(json.dumps(data))
                for member in (path, bundle):
                    beta_manifest['files'][member.relative_to(beta_payload).as_posix()] = hashlib.sha256(member.read_bytes()).hexdigest()
            fixture.manifest['legacy_root_beta'] = 'legacy-root-beta'
        if native_missing:
            fixture.manifest['root_backends'] = beta_manifest['root_backends']
        class LegacyTV(Remote):
            root=True
            def close(self): pass
            def luna(self, uri, payload, **kwargs):
                if (choose_beta or native_missing) and uri.endswith('/getProfiles'):
                    return {'returnValue': False, 'errorCode': -1,
                            'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
                if native_missing and uri.endswith('/getConfigs'):
                    key = 'com.webos.surfacemanager.keyFilters'
                    return {'returnValue': True, 'configs': {key: [
                        {'file': '/usr/lib/qt5/qml/KeyFilters/systemUi.js', 'handler': 'handleSystemKeys'}]}}
                if choose_beta and uri.endswith('/getConfigs'):
                    if home_unknown:
                        raise TimeoutError
                    if generic:
                        reply = {'missingConfigs': ['com.webos.surfacemanager.keyFilters'],
                                 'errorCode': -1, 'returnValue': True,
                                 'errorText': 'No Entry Found ,fetch record failed'}
                        terminal_reply(reply, uri=uri)
                    return {'returnValue': True, 'configs': {}}
                if choose_beta and uri.endswith('/getCurrentHomeUIState'):
                    if generic:
                        return {'returnValue': False}
                    return {'homeUIState': [{'uiType': 'home', 'visibility': False}]}
                if (choose_beta or native_missing) and 'modelName' in payload.get('keys', []) and uri.endswith('/getSystemInfo'):
                    return {'returnValue': True, 'modelName': 'TEST-LEGACY', 'firmwareVersion': '01.02.03',
                            'sdkVersion': '3.5.0'}
                return super().luna(uri, payload, **kwargs)
            def run(self, command, data=None, timeout=30):
                if 'CYTV_NODE_VERSION' in command and choose_beta: return 'CYTV_NODE_VERSION v0.12.2'
                if command == '/usr/bin/node --version':return 'v0.12.1'
                if command == VENDOR_PROBE: return 'CYTV_VENDOR_READY'
                if 'CYTV_FRESH_ROOT' in command:
                    return 'CYTV_RETAINED_ROOT' if retained_root else 'CYTV_FRESH_ROOT'
                if (native_missing or generic) and command == NATIVE_HEADERS:
                    raise TVCommandError(NATIVE_HOME_UNAVAILABLE)
                if not native_missing and 'process.versions.node.split' in command and 'CYTV_ROOT_READY' in command:
                    return 'CYTV_ROOT_MISSING'
                if generic and command == 'LC_ALL=C df -Pk /tmp':
                    return 'Filesystem 1024-blocks Used Available Capacity Mounted on\ntmp 0 0 0 0% /tmp'
                if generic and command == "LC_ALL=C stat -f -c '%t' /tmp":
                    return '858458f6'
                if storage_full and command == 'LC_ALL=C df -Pk /var/lib':
                    return 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/full 1 1 0 100% /var/lib'
                words=split_observer_command(command)
                if '-e' in words:
                    index=words.index('-e')+1
                    if '"connection":"root-ssh"' in words[-1]:
                        plan = json.loads(words[-1])['plan']
                        request = json.loads(words[-1])
                        if request['command'] == 'storage-inspect':
                            return json.dumps({'operation': plan['operation']})
                        self.observer_plan = plan
                        source = no_root_observer.source_for(True, plan.get('private_root'))
                        words[index]=words[index].replace(source,no_root_observer.PROGRAM)
                        command=shlex.join(words)
                return super().run(command,data,timeout)
        remote=LegacyTV()
        output=[]
        offers=[]
        answers = iter(('1',))
        def ask(prompt):
            if 'Alternative edition' in prompt:
                offers.append(prompt)
                return next(answers)
            return 'y' if 'Continue Root installation?' in prompt else ''

        with patch('cytv.cli.package.verify_payload', return_value=fixture.manifest), \
                patch('cytv.root_runtime.select_payload', return_value=(beta_payload, beta_manifest)), \
                patch('cytv.tv.SSAP') as ssap:
            ssap.return_value.__enter__.return_value.inventory.return_value=fixture.inventory
            ssap.return_value.__enter__.return_value.key='PRIVATE-PAIRING'
            code=cli.main(['install','--host','192.0.2.10','--edition','root','--yes','--language','en',
                           '--data-dir',str(fixture.root/'cli-state'), '--tv-name', 'Living Room'],
                          connect=lambda *_:remote, ask=ask,
                          write=output.append, payload_root=fixture.payload)
        profiles=state.Store(fixture.root/'cli-state').profiles()
        if storage_full or home_unknown or retained_root:
            self.assertEqual(code, 2, '\n'.join(output))
            self.assertEqual(len(offers), 0)
            self.assertNotIn('No-root — reduced functionality', '\n'.join(output))
            if storage_full and choose_beta:
                self.assertNotIn('Root Beta', '\n'.join(output))
            if retained_root and native_missing:
                report_path, = (fixture.root / 'cli-state/reports').glob('diagnostic-*.json')
                report = json.loads(report_path.read_text())
                self.assertEqual(report['guidance']['code'], 'root-home-unsupported')
                self.assertIn('Choose Review recovery options for the same saved TV connection.', '\n'.join(output))
            self.assertFalse(any(profile['edition'] == 'no-root' for profile in profiles))
            self.assertFalse(remote.uploads)
            ssap.assert_not_called()
            return
        self.assertEqual(code,0,'\n'.join(output))
        selected=next(p for p in profiles if p['edition']=='no-root')
        self.assertEqual(selected['connection'],'root-ssh')
        self.assertEqual(selected['port'],22)
        self.assertNotIn('PRIVATE-PAIRING','\n'.join(output))
        self.assertIn('--tv-name was skipped', '\n'.join(output))
        if native_missing or generic:
            self.assertIn('Root cannot control Home on this TV.', '\n'.join(output))
            self.assertIn('Installation stopped before package submission.', '\n'.join(output))
        elif choose_beta:
            self.assertIn('This TV uses the LG Home ribbon', '\n'.join(output))
        if generic:
            self.assertEqual(len(offers), 1)
            self.assertIn('ramfs', '\n'.join(output))
        self.assertFalse(any(call[0] == 'luna' and call[1].endswith('/updateLaunchPoint') for call in remote.calls))
        submitted=[call[2]['id'] for call in remote.calls if call[0]=='luna' and call[1].endswith('/dev/install')]
        self.assertEqual(submitted,['com.local.nativehome','com.gathin.tvhome'])
        if generic:
            self.assertEqual(remote.observer_plan['private_root'], no_root_observer.ROOT_SSH_DISK)

    def test_unknown_graphics_stops_no_root_before_pairing(self):
        from unittest.mock import MagicMock
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as cls, patch('cytv.cli.package.verify_payload', return_value={}), patch('cytv.tv.SSAP') as ssap:
            cls.return_value.select_graphics.side_effect = UserError('TV graphics capability could not be verified')
            code, output, _ = self.run_cli(['install', '--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp, '--yes'], remote=MagicMock())
            self.assertEqual(code, 2, output)
            ssap.assert_not_called()
            cls.return_value.install.assert_not_called()

    def test_unknown_graphics_stops_root_before_runtime_provisioning(self):
        from unittest.mock import MagicMock
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as cls, patch('cytv.cli.package.verify_payload', return_value={}):
            cls.return_value.select_graphics.side_effect = UserError('TV graphics capability could not be verified')
            code, output, _ = self.run_cli(['install', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--yes'], remote=MagicMock())
            self.assertEqual(code, 2, output)
            cls.return_value.preflight.assert_not_called()
            cls.return_value.install.assert_not_called()

    def test_system_updater_replacement_preserves_root_and_rejects_pending_work(self):
        from unittest.mock import MagicMock
        for pending in [None]:
            with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer, patch('cytv.cli.package.verify_payload', return_value={}):
                if pending: state.Store(tmp).begin(state.target('192.0.2.10', 'root'), pending)
                code, output, _ = self.run_cli(['replace-system-updater', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--yes'], remote=MagicMock())
                self.assertEqual(code, 0, output)
                installer.return_value.replace_system_updater.assert_called_once_with()
                installer.return_value.install.assert_not_called(); installer.return_value.uninstall.assert_not_called()
        for edition, pending in [('no-root', None), ('root', 'install'), ('root', 'replace-system-updater')]:
            with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
                if pending: state.Store(tmp).begin(state.target('192.0.2.10', edition), pending)
                code, _, calls = self.run_cli(['replace-system-updater', '--host', '192.0.2.10', '--edition', edition, '--data-dir', tmp, '--yes'])
                self.assertEqual(code, 2); self.assertFalse(calls); installer.assert_not_called()

    def test_system_updater_replacement_confirmation_defaults_to_no(self):
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
            code, _, calls = self.run_cli(['replace-system-updater', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp], [''])
            self.assertEqual(code, 0); self.assertFalse(calls); installer.assert_not_called()

    def test_explicit_rollback_readiness_recovery_never_starts_installation(self):
        from unittest.mock import MagicMock
        for command, method in [('recover-system-rollback', 'recover_system_rollback'),
                                ('recover-root-rollback', 'recover_root_rollback')]:
            with self.subTest(command=command):
                with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer, patch('cytv.cli.package.verify_payload', return_value={}):
                    code, output, _ = self.run_cli([command, '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--yes'], remote=MagicMock())
                    self.assertEqual(code, 0, output)
                    getattr(installer.return_value, method).assert_called_once_with()
                    installer.return_value.install.assert_not_called()
                for edition, pending in [('no-root', False), ('root', True)]:
                    with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
                        if pending:
                            state.Store(tmp).begin(state.target('192.0.2.10', edition), 'install')
                        code, _, calls = self.run_cli([command, '--host', '192.0.2.10', '--edition', edition, '--data-dir', tmp, '--yes'])
                        self.assertEqual(code, 2)
                        self.assertFalse(calls)
                        getattr(installer.return_value, method).assert_not_called()

    def test_root_update_reports_unverified_restart_without_raw_tv_error(self):
        from unittest.mock import Mock
        from cytv.operations import Installer
        from cytv.errors import UserError

        installer = Mock(profile={'edition': 'root'})
        installer.store.pending.return_value = None
        self.enterContext(patch('cytv.root_update_recovery._clock_session', return_value=None))
        installer.remote.run.return_value = '{"returnValue":false,"reason":"restart-unverified"}'
        with self.assertRaisesRegex(UserError, 'TV restart could not be verified') as error:
            Installer.recover_root_update(installer)
        self.assertEqual('restart-unverified', error.exception.reason_code)

        installer.remote.run.return_value = '{"returnValue":false,"reason":"restart-required"}'
        with self.assertRaisesRegex(UserError, 'Restart the TV completely') as error:
            Installer.recover_root_update(installer)
        self.assertEqual('restart-required', error.exception.reason_code)

        installer.remote.run.return_value = '{"returnValue":false,"reason":"private TV details"}'
        with self.assertRaisesRegex(UserError, 'Root update recovery could not continue'):
            Installer.recover_root_update(installer)

    def test_root_update_diagnostic_distinguishes_rollback_and_missing_ssh_exit(self):
        from unittest.mock import Mock
        from cytv import diagnostics
        from cytv.errors import TVCommandError, UserError
        from cytv.operations import Installer

        installer = Mock(profile={'edition': 'root'})
        installer.store.pending.return_value = None
        self.enterContext(patch('cytv.root_update_recovery._clock_session', return_value=None))
        for reason in ('root-update-rollback-outcome-unknown', 'ssh-exit-status-missing', 'user-error'):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as tmp:
                installer.remote.run.side_effect = TVCommandError(-1) if reason == 'ssh-exit-status-missing' else None
                supplied = reason if reason != 'user-error' else 'PRIVATE ATTACHMENT'
                installer.remote.run.return_value = json.dumps({'returnValue': False, 'reason': supplied})
                with self.assertRaisesRegex(UserError, 'Root update recovery could not continue') as error:
                    Installer.recover_root_update(installer)
                report = json.loads(diagnostics.create_report(state.Store(tmp), 'recover-root-update',
                                    state.target('192.0.2.10', 'root'), 'recover-root-update', error.exception).read_text())
                self.assertEqual(reason, report['reason_code'])
                self.assertNotIn('PRIVATE ATTACHMENT', json.dumps(report))

    def test_root_update_carries_elapsed_time_across_invocations(self):
        from unittest.mock import Mock
        from cytv.operations import Installer
        from cytv.errors import UserError

        profile = state.target('192.0.2.10', 'root')
        session = '11111111-1111-1111-1111-111111111111'
        token = 'a' * 32
        with tempfile.TemporaryDirectory() as tmp:
            remote = Mock(root=True)
            installer = Installer(remote, state.Store(tmp), profile, tmp, {})
            remote.run.return_value = json.dumps({'returnValue': False, 'reason': 'restart-required', 'token': token})
            with patch('cytv.root_update_recovery._clock_session', return_value=session), \
                    patch('time.monotonic_ns', side_effect=[10**9, 3 * 10**9]), \
                    patch.object(installer, '_python', return_value='/usr/bin/python3'), \
                    self.assertRaises(UserError) as error:
                installer.recover_root_update()
            self.assertEqual('restart-required', error.exception.reason_code)

            installer = Installer(remote, state.Store(tmp), profile, tmp, {})
            remote.run.return_value = '{"returnValue":false,"reason":"restart-unverified"}'
            for current, value in (('22222222-2222-2222-2222-222222222222', 'None'),
                                   (session, repr((token, 40_000)))):
                with self.subTest(session=current), \
                        patch('cytv.root_update_recovery._clock_session', return_value=current), \
                        patch('time.monotonic_ns', return_value=403 * 10**9), \
                        patch.object(installer, '_python', return_value='/usr/bin/python3'), \
                        self.assertRaises(UserError):
                    installer.recover_root_update()
                    self.assertIn(f'HOST_RESTART_ELAPSED = {value}\n\ntry:'.encode(),
                                  remote.run.call_args.kwargs['data'])

            if os.name != 'nt':
                clock = installer.store.device_path(profile) / 'root-update-restart-clock.json'
                clock.chmod(0o666)
                with patch('cytv.root_update_recovery._clock_session', return_value=session), \
                        patch('time.monotonic_ns', return_value=403 * 10**9), \
                        patch.object(installer, '_python', return_value='/usr/bin/python3'), \
                        self.assertRaises(UserError):
                    installer.recover_root_update()
                self.assertIn(b'HOST_RESTART_ELAPSED = None\n\ntry:', remote.run.call_args.kwargs['data'])

    def test_interrupted_root_update_uses_explicit_recovery(self):
        from unittest.mock import MagicMock

        command = ['recover-root-update', '--host', '192.0.2.10', '--edition', 'root']
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
            args = command + ['--data-dir', tmp]
            code, _, calls = self.run_cli(args, [''])
            self.assertEqual(code, 0)
            self.assertFalse(calls)
            installer.assert_not_called()

            installer.return_value.recover_root_update.return_value = {'phase': 'complete'}
            code, output, _ = self.run_cli(args + ['--yes'], remote=MagicMock())
            self.assertEqual(code, 0, output)
            self.assertIn('Root update and saved profile verified.', output)
            installer.return_value.recover_root_update.assert_called_once_with()
            installer.reset_mock()
            flag = '--recover-interrupted-rollback'
            code, _, _ = self.run_cli(args + [flag], [''])
            self.assertEqual(0, code)
            installer.assert_not_called()
            code, _, _ = self.run_cli(['status', flag, '--edition', 'root'])
            self.assertEqual(2, code)
            installer.return_value.recover_root_update.return_value = {'phase': 'rolled-back'}
            code, output, _ = self.run_cli(args + [flag, '--yes'], remote=MagicMock())
            self.assertEqual(0, code, output)
            installer.return_value.recover_root_update.assert_called_once_with(rollback=True)
            installer.return_value.install.assert_not_called()
            installer.return_value.uninstall.assert_not_called()

            state.Store(tmp).begin(state.target('192.0.2.10', 'root'), 'install')
            installer.reset_mock()
            code, _, calls = self.run_cli(args + ['--yes'])
            self.assertEqual(code, 2)
            self.assertFalse(calls)
            installer.assert_not_called()

    def test_debloat_uses_saved_profile_and_only_selected_settings(self):
        from unittest.mock import Mock
        from cytv.errors import UserError

        scenarios = (
            ('root', None, 'node012-beta', 'verified', True),
            ('no-root', 'root-ssh', None, 'verified', True),
            ('no-root', None, None, 'verified', False),
            ('no-root', None, None, 'write-rejected', False),
            ('no-root', None, None, 'pairing-rejected', False),
            ('root', None, None, 'cancelled', True),
            ('root', None, None, 'declined', True),
        )
        for edition, connection, variant, outcome, root in scenarios:
            with self.subTest(edition=edition, connection=connection, variant=variant, outcome=outcome), \
                    tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.Installer', side_effect=AssertionError('Debloat entered package operations')) as installer, \
                    patch('cytv.cli.package.verify_payload') as payload, \
                    patch.object(state.Store, 'begin') as begin, patch('cytv.debloat.SSAP') as pair:
                store = state.Store(tmp)
                profile = state.target('192.0.2.10', edition, connection=connection, root_variant=variant)
                store.save(profile)
                remote = Mock(root=root)
                if root:
                    # An older Root service can reject the optional domain-status probe.
                    remote.luna.side_effect = [
                        {'returnValue': False},
                        *([{'returnValue': False}] if edition == 'root' else []),
                        {'returnValue': True, 'settings': {'homePromotion': 'on'}},
                        {'returnValue': True},
                        {'returnValue': True, 'settings': {'homePromotion': 'off'}},
                    ]
                else:
                    remote.luna.return_value = {
                        'returnValue': True, 'modelName': '55UK7500PSA', 'firmwareVersion': '05.50.70',
                    }
                    remote.run.side_effect = ['"on"', '"off"']
                ssap = pair.return_value.__enter__.return_value
                ssap.call.return_value = {'returnValue': outcome != 'write-rejected'}
                if outcome == 'pairing-rejected':
                    pair.return_value.__enter__.side_effect = UserError('Refused', reason_code='pairing-rejected')
                answers = ['q'] if outcome == 'cancelled' else ['y', '2', 'y', 'n', '0', '0', '0', 'y']
                if outcome == 'declined':
                    answers[-1] = 'n'
                prompts = iter(answers)
                messages = []
                code = cli.main(['debloat', '--language', 'en', '--data-dir', tmp],
                                ask=lambda _: next(prompts), write=messages.append,
                                connect=lambda selected, *_: remote if selected == profile else self.fail(selected))
                output = '\n'.join(messages)
                self.assertEqual(code, 130 if outcome == 'cancelled' else 0, output)
                installer.assert_not_called()
                payload.assert_not_called()
                begin.assert_not_called()
                remote.upload.assert_not_called()
                remote.upload_file.assert_not_called()
                remote.close.assert_called_once_with()
                self.assertIsNone(store.pending(profile))
                if outcome in ('cancelled', 'declined'):
                    self.assertEqual(remote.luna.call_count, 1 + (edition == 'root'))  # Read-only probes.
                    remote.run.assert_not_called()
                    pair.assert_not_called()
                    continue
                report_path, = (Path(tmp) / 'reports').glob('diagnostic-*.json')
                report = json.loads(report_path.read_text())
                self.assertEqual((report['action'], report['phase']), ('debloat', 'debloat'))
                self.assertEqual(report['debloat'], {'homePromotion': outcome})
                if root:
                    pair.assert_not_called()
                    self.assertEqual(remote.luna.call_count, 4 + (edition == 'root'))  # Probes, original, write, readback.
                    remote.run.assert_not_called()
                    remote.luna.assert_any_call(
                        'com.webos.settingsservice/setSystemSettings',
                        {'category': 'general', 'settings': {'homePromotion': 'off'}}, timeout=8)
                elif outcome != 'pairing-rejected':
                    self.assertEqual(remote.luna.call_count, 1)
                    ssap.call.assert_called_once_with(
                        'ssap://settings/setSystemSettings',
                        {'category': 'general', 'settings': {'homePromotion': 'off'}}, timeout=8)
                else:
                    self.assertEqual(remote.luna.call_count, 1)
                    ssap.call.assert_not_called()
                if outcome == 'write-rejected':
                    self.assertIn('This TV firmware blocks changing this setting in No-root.', ' '.join(output.split()))

    def test_debloat_pending_work_on_same_tv_blocks_before_connecting(self):
        from unittest.mock import Mock
        for action, saved_edition in [('install', 'root'), ('uninstall', 'no-root'), ('recover', 'root')]:
            with self.subTest(action=action, saved_edition=saved_edition), \
                    tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer, \
                    patch('cytv.cli.package.verify_payload') as payload, patch('cytv.debloat.SSAP') as pair:
                store = state.Store(tmp)
                saved = state.target('192.0.2.10', saved_edition)
                store.save(saved)
                store.begin(saved, action)
                pending = store.pending(saved)
                connect, ask = Mock(), Mock()
                messages = []
                code = cli.main(['debloat', '--host', '192.0.2.10', '--edition', 'no-root',
                                 '--language', 'en', '--data-dir', tmp], connect=connect, ask=ask, write=messages.append)
                self.assertEqual(code, 2)
                self.assertIn('cytv recover', '\n'.join(messages))
                connect.assert_not_called()
                ask.assert_not_called()
                installer.assert_not_called()
                payload.assert_not_called()
                pair.assert_not_called()
                self.assertEqual(store.pending(saved), pending)

    def test_new_recovery_attempt_is_explicit_and_scoped_to_recovery(self):
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
            code, output, _ = self.run_cli(['recover-system-rollback', '--new-recovery-attempt', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--yes'], remote=MagicMock())
            self.assertEqual(code, 0, output)
            installer.return_value.recover_system_rollback.assert_called_once_with(new_attempt=True)
        for command in ['install', 'status', 'restore']:
            with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
                code, _, calls = self.run_cli([command, '--new-recovery-attempt', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--yes'])
                self.assertEqual(code, 2); self.assertFalse(calls); installer.assert_not_called()

    def test_system_rollback_recovery_confirmation_defaults_to_no(self):
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer:
            code, _, calls = self.run_cli(['recover-system-rollback', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp], [''])
            self.assertEqual(code, 0)
            self.assertFalse(calls)
            installer.assert_not_called()

    def test_firmware_access_command_checks_root_pending_and_uses_no_install(self):
        from unittest.mock import MagicMock
        for command,enabled in [('enable-firmware-access',True),('disable-firmware-access',False)]:
            with self.subTest(command=command),tempfile.TemporaryDirectory() as tmp,patch('cytv.cli.Installer') as installer,patch('cytv.cli.package.verify_payload',return_value={}):
                remote=MagicMock();code,output,_=self.run_cli([command,'--host','192.0.2.10','--edition','root','--data-dir',tmp,'--yes'],remote=remote)
                self.assertEqual(code,0,output);installer.return_value.configure_firmware_access.assert_called_once_with(enabled)
                installer.return_value.install.assert_not_called()
        for edition,pending in [('no-root',False),('root',True)]:
            with self.subTest(edition=edition),tempfile.TemporaryDirectory() as tmp,patch('cytv.cli.Installer') as installer:
                if pending:state.Store(tmp).begin(state.target('192.0.2.10',edition),'install')
                code,_,calls=self.run_cli(['enable-firmware-access','--host','192.0.2.10','--edition',edition,'--data-dir',tmp,'--yes'])
                self.assertEqual(code,2);self.assertFalse(calls);installer.return_value.configure_firmware_access.assert_not_called()

    def test_sdk_permission_repair_flag_is_explicit_and_enable_only(self):
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as tmp,patch('cytv.cli.Installer') as installer,patch('cytv.cli.package.verify_payload',return_value={}):
            code,output,_=self.run_cli(['enable-firmware-access','--repair-package-permissions','--host','192.0.2.10','--edition','root','--data-dir',tmp,'--yes'],remote=MagicMock())
            self.assertEqual(code,0,output)
            installer.return_value.configure_firmware_access.assert_called_once_with(True,repair=True)
        for command in ['install','disable-firmware-access','status']:
            with tempfile.TemporaryDirectory() as tmp,patch('cytv.cli.Installer') as installer:
                code,output,calls=self.run_cli([command,'--repair-package-permissions','--host','192.0.2.10','--edition','root','--data-dir',tmp,'--yes'])
                self.assertEqual(code,2,output);self.assertFalse(calls)

    def test_wam_cache_cleanup_has_default_no_consent_even_with_yes(self):
        from unittest.mock import MagicMock
        for choice, cleared in [('n', False), ('', False), ('y', True)]:
            with self.subTest(choice=choice), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.wam_cleanup.inspect', return_value={'bytes': 1024, 'available_kib': 511948}), \
                 patch('cytv.wam_cleanup.clean') as clean, patch('cytv.cli.Installer') as installer, \
                 patch('cytv.cli.package.verify_payload') as payload:
                prompts, output = [], []
                remote = MagicMock()
                code = cli.main(['clean-wam-cache', '--host', '192.0.2.10', '--edition', 'root',
                    '--data-dir', tmp, '--yes'], ask=lambda label: (prompts.append(label), choice)[1],
                    write=output.append, connect=lambda *args: remote)
                self.assertEqual(code, 0)
                text = ' '.join(' '.join(output).split())
                self.assertIn('free space yourself', text)
                self.assertIn('next app launch may be slower', text)
                self.assertIn('Session Storage, cookies, Local Storage, Service Worker and databases are excluded', text)
                self.assertIn('docs/WAM-CLEANUP.md', text)
                self.assertEqual(len(prompts), 1)
                self.assertIn('[y/N]', prompts[0])
                self.assertEqual(clean.call_count, int(cleared))
                if cleared: clean.assert_called_once_with(remote)
                installer.return_value.install.assert_not_called()
                payload.assert_not_called()

    def test_wam_codecache_rejection_requires_new_consent_for_cache_only(self):
        import shlex
        from contextlib import nullcontext
        from unittest.mock import MagicMock
        from cytv.desktop import Prompt
        from cytv.transport import SSH
        rejected = b'{"errorCode":3002,"returnValue":false,"errorText":"Unknown data: codecache"}'
        accepted = b'{"returnValue":true}'
        for answer, second, expected in [('', None, 2), ('n', None, 2), ('q', None, 130),
                                         ('y', accepted, 0), ('y', rejected, 2), ('y', b'', 2)]:
            remote = SSH(MagicMock(), root=True)
            with self.subTest(answer=answer, second=second), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.wam_cleanup.inspect', return_value={'bytes': 1024, 'available_kib': 511948}), \
                 patch('cytv.transport.command_output') as command, patch('cytv.cli.Installer') as installer:
                command.side_effect = [nullcontext([rejected]), nullcontext([second])]
                messages, questions = [], []

                def ask(label):
                    questions.append(Prompt(label))
                    return 'y' if len(questions) == 1 else answer

                code = cli.main(['clean-wam-cache', '--host', '192.0.2.10', '--edition', 'root',
                                 '--language', 'en', '--data-dir', tmp, '--yes'], ask=ask,
                                write=messages.append, connect=lambda *args: remote)
                output = ' '.join(' '.join(messages).split())
                self.assertEqual(len(questions), 2)
                self.assertEqual((questions[1].kind, questions[1].default), ('confirm', 'n'))
                self.assertIn('only WAM Cache', questions[1].title)
                self.assertIn('rejected codecache (3002)', output)
                self.assertEqual(code, expected, output)
                requests = [shlex.split(call.args[1])[-2:] for call in command.call_args_list]
                uri = 'luna://com.webos.service.webappmanager/clearBrowsingData'
                wanted = [[uri, '{"types":["cache","codecache"]}']]
                if answer == 'y':
                    wanted.append([uri, '{"types":["cache"]}'])
                self.assertEqual(requests, wanted)
                installer.return_value.install.assert_not_called()
                self.assertEqual('request accepted' in output, expected == 0)
                if expected == 2:
                    report, = (Path(tmp) / 'reports').glob('diagnostic-*.json')
                    reason = json.loads(report.read_text())['reason_code']
                    if answer == 'y':
                        self.assertEqual(reason, 'user-error')
                        self.assertIn('may already have been cleared', output)
                    else:
                        self.assertEqual(reason, 'wam-codecache-unsupported')
                        self.assertIn('No space recovery was confirmed', output)

    def test_desktop_wam_only_offers_cache_for_explicit_codecache_rejection(self):
        from unittest.mock import MagicMock, call
        from cytv.desktop import Channel
        from cytv.errors import TVRejected
        uri = 'com.webos.service.webappmanager/clearBrowsingData'
        rejected = {'returnValue': False, 'errorCode': 3002, 'errorText': 'Unknown data: codecache'}
        for error, offer in [(TVRejected('rejected', rejected, uri), True),
                             (TVRejected('rejected', {**rejected, 'errorText': 'Unknown data: cache'}, uri), False),
                             (OSError(), False)]:
            with self.subTest(offer=offer, error=error), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.wam_cleanup.inspect', return_value={'bytes': 1024, 'available_kib': 511948}):
                remote = MagicMock()
                remote.luna.side_effect = [error, {'returnValue': True}]
                questions = []

                def emit(event, value):
                    if event == 'prompt':
                        questions.append(value)
                        channel.answer('y')

                channel = Channel(emit)
                code = cli.main(['clean-wam-cache', '--host', '192.0.2.10', '--edition', 'root',
                                 '--language', 'en', '--data-dir', tmp], ask=channel.ask,
                                write=channel.console, connect=lambda *args: remote)
                self.assertEqual(code, 0 if offer else 2)
                self.assertEqual([(q.kind, q.default) for q in questions], [('confirm', 'n')] * (2 if offer else 1))
                wanted = [call(uri, {'types': ['cache', 'codecache']}, timeout=60)]
                if offer:
                    self.assertIn('only WAM Cache', questions[-1].title)
                    wanted.append(call(uri, {'types': ['cache']}, timeout=60))
                self.assertEqual(remote.luna.call_args_list, wanted)
                remote.run.assert_not_called()

    def test_wam_cleanup_rechecks_pending_receipt_after_acquiring_lock(self):
        from contextlib import contextmanager
        from unittest.mock import MagicMock
        original = state.Store.lock
        @contextmanager
        def lock(store, profile):
            with original(store, profile):
                store.begin(profile, 'install')
                yield
        with tempfile.TemporaryDirectory() as tmp, patch.object(state.Store, 'lock', lock), \
             patch('cytv.wam_cleanup.inspect') as inspect:
            code, output, calls = self.run_cli(['clean-wam-cache', '--host', '192.0.2.10',
                '--edition', 'root', '--data-dir', tmp, '--yes'], ['y', 'y'], remote=MagicMock())
            self.assertEqual(code, 2, output)
            inspect.assert_not_called()
            self.assertFalse(calls)

    def test_wam_cleanup_refuses_noninteractive_no_root_and_pending_operations(self):
        from unittest.mock import MagicMock
        for mode in ('noninteractive', 'no-root', 'pending'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.wam_cleanup.inspect') as inspect, patch('cytv.wam_cleanup.clean') as clean:
                edition = 'no-root' if mode == 'no-root' else 'root'
                if mode == 'pending':
                    state.Store(tmp).begin(state.target('192.0.2.10', edition), 'install')
                flags = ['--non-interactive'] if mode == 'noninteractive' else []
                code, output, _ = self.run_cli(['clean-wam-cache', '--host', '192.0.2.10',
                    '--edition', edition, '--data-dir', tmp, '--yes'] + flags, remote=MagicMock())
                self.assertEqual(code, 2, output)
                inspect.assert_not_called()
                clean.assert_not_called()

    def test_system_update_bootstrap_is_a_separate_maintenance_action(self):
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as tmp, \
                patch('cytv.cli.Installer') as cls, \
                patch('cytv.cli.package.verify_payload', return_value={'files': {'system-updater/bundle.json': 'hash'}}), \
                patch('cytv.tv.SSAP') as ssap:
            cls.return_value.enable_system_updates.return_value = {'installed': True}
            code, output, _ = self.run_cli(['enable-system-updates', '--host', '192.0.2.10',
                '--edition', 'root', '--data-dir', tmp, '--yes'], [], remote=MagicMock())
            self.assertEqual(code, 0, output)
            cls.return_value.enable_system_updates.assert_called_once_with()
            cls.return_value.install.assert_not_called()
            ssap.assert_not_called()

    def test_failed_inline_removal_keeps_receipt_and_reports_uninstall_phase(self):
        from unittest.mock import MagicMock
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.cli.Installer') as cls, patch('cytv.tv.SSAP') as ssap:
            store = state.Store(tmp)
            profile = state.target('192.0.2.10', 'no-root')
            store.begin(profile, 'uninstall')
            store.save(profile);(store.device_dir(profile)/'known_hosts').write_bytes(b'original pin')
            inst = cls.return_value
            inst.store, inst.profile = store, profile
            inst.remote.luna.return_value = {'returnValue': True, 'status': {'apps': []}}
            inst.observe_recovery.return_value = {'can_resume_root_setup': False}
            inst.uninstall.side_effect = UserError('Removal remains unconfirmed')
            code, output, _ = self.run_cli(['--host', profile['host'], '--edition', 'no-root',
                '--data-dir', tmp, '--yes'], ['y', 'y'], remote=MagicMock())
            self.assertEqual(code, 2, output)
            self.assertIsNotNone(store.pending(profile))
            report = json.loads(next(Path(tmp).glob('reports/*.json')).read_text())
            self.assertEqual(report['phase'], 'recover')
            inst.version_summary.assert_not_called()
            inst.install.assert_not_called()
            ssap.assert_not_called()

    def test_install_offers_to_finish_no_root_removal_with_explicit_consent(self):
        from unittest.mock import MagicMock
        for action, choice in ((a, c) for a in ('install', 'uninstall')
                               for c in ('y', 'n', 'q', 'non-interactive')):
            with self.subTest(action=action, choice=choice), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.cli.package.verify_payload', return_value={}), \
                 patch('cytv.cli.Installer') as cls, patch('cytv.tv.SSAP') as ssap:
                store = state.Store(tmp)
                profile = state.target('192.0.2.10', 'no-root')
                store.begin(profile, action)
                store.save(profile);(store.device_dir(profile)/'known_hosts').write_bytes(b'original pin')
                inst = cls.return_value
                inst.store, inst.profile = store, profile
                inst.remote.luna.return_value = {'returnValue': True, 'status': {'apps': []}}
                inst.observe_recovery.return_value = {'can_resume_root_setup': False}
                inst.uninstall.side_effect = lambda: store.finish(profile)
                inst.version_summary.return_value = []
                flags = ['--yes', '--non-interactive'] if choice == 'non-interactive' else [] if choice == 'y' else ['--yes']
                code, output, _ = self.run_cli(['--host', profile['host'], '--edition', 'no-root',
                    '--data-dir', tmp] + flags,
                    ['y', 'y', 'y'] if choice == 'y' else [] if choice == 'non-interactive' else [choice], remote=MagicMock())
                self.assertEqual(inst.uninstall.call_count, int(choice == 'y'), output)
                self.assertIn('Review recovery options', output)
                if choice == 'y':
                    self.assertIsNone(store.pending(profile))
                    inst.version_summary.assert_not_called()
                else:
                    self.assertIsNotNone(store.pending(profile))
                    inst.version_summary.assert_not_called()
                self.assertEqual(code, 2 if choice == 'non-interactive' else 130 if choice == 'q' else 0, output)
                inst.install.assert_not_called()
                ssap.assert_not_called()

    def test_pending_root_install_never_offers_no_root_removal(self):
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.cli.Installer') as cls:
            store = state.Store(tmp)
            profile = state.target('192.0.2.10', 'root')
            store.begin(profile, 'install')
            cls.return_value.store, cls.return_value.profile = store, profile
            cls.return_value.observe_recovery.return_value = {'can_resume_root_setup': False}
            code, output, _ = self.run_cli(['--host', profile['host'], '--edition', 'root',
                '--data-dir', tmp, '--yes'], ['y'], remote=MagicMock())
            self.assertEqual(code, 2, output)
            self.assertEqual(store.pending(profile)['action'], 'install')
            cls.return_value.uninstall.assert_not_called()
            cls.return_value.install.assert_not_called()

    def test_uninstall_offers_separate_debloat_consent_even_with_yes(self):
        from unittest.mock import MagicMock

        for answer, noninteractive, restores in (('', False, False), ('y', False, True), ('', True, False)):
            with self.subTest(answer=answer, noninteractive=noninteractive), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.Installer') as installer, \
                    patch('cytv.cli.package.verify_payload', return_value={}):
                store = state.Store(tmp)
                profile = state.target('192.0.2.10', 'root')
                store.save(profile)
                record = store.device_dir(profile) / 'debloat.json'
                record.write_text(json.dumps({'schema': 1, 'settings': {
                    'homePromotion': {'original': 'on', 'target': 'off'},
                }}))
                remote = MagicMock(root=True)
                remote.luna.side_effect = [
                    {'returnValue': True, 'settings': {'homePromotion': 'off'}},
                    {'returnValue': True, 'settings': {'homePromotion': 'off'}},
                    {'returnValue': True},
                    {'returnValue': True, 'settings': {'homePromotion': 'on'}},
                ]
                installer.return_value.uninstall.return_value = {}
                args = ['uninstall', '--data-dir', tmp, '--yes', '--language', 'en']
                if noninteractive:
                    args += ['--non-interactive']
                code, output, _ = self.run_cli(args, [answer], remote=remote)
                self.assertEqual(code, 0, output)
                self.assertEqual('Restore saved Debloat settings before removal?' in output, not noninteractive)
                self.assertEqual(remote.luna.call_count, 4 if restores else 0 if noninteractive else 1)
                installer.return_value.uninstall.assert_called_once_with(full_project=True)

    def test_each_maintenance_command_reaches_its_operation_without_installing(self):
        from unittest.mock import MagicMock
        for command in ('status', 'doctor', 'restore', 'uninstall'):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.payload_dir', return_value=Path(tmp) / 'source-payload'), \
                    patch('cytv.cli.Installer') as installer, \
                    patch('cytv.cli.package.verify_payload') as verify:
                operation = installer.return_value
                operation.status.return_value = {}
                operation.restore.return_value = {}
                operation.uninstall.return_value = {}
                code, output, calls = self.run_cli(
                    [command, '--host', '192.0.2.10', '--data-dir', tmp, '--yes'],
                    ['1'], remote=MagicMock())
                self.assertEqual(code, 0, output)
                self.assertTrue(calls)
                if command=='uninstall':verify.assert_called_once()
                else:verify.assert_not_called()
                operation.install.assert_not_called()
                if command == 'doctor':
                    operation.preflight.assert_called_once_with()
                    operation.status.assert_called_once_with()
                elif command == 'uninstall':
                    operation.uninstall.assert_called_once_with(full_project=True)
                else:
                    getattr(operation, command).assert_called_once_with()

    def test_home_chooser_filters_require_stock_readback_before_root_install(self):
        import struct
        from cytv import home_chooser
        from cytv.errors import UserError
        from cytv.root_capabilities import NATIVE_HEADERS
        from tests.cytv.test_operations import Remote

        class TV(Remote):
            root = True
            restored = False
            reads = 0

            def close(self):
                pass

            def run(self, command, data=None, **options):
                if 'CYTV_HOME_CHOOSER' in command:
                    if case == 'missing-app':
                        return 'CYTV_HOME_CHOOSER 0 1 1'
                    return 'CYTV_HOME_CHOOSER 1 0 0' if self.restored else 'CYTV_HOME_CHOOSER 1 1 1'
                if 'function fileState' in command:
                    return json.dumps(['present', 'present', 'missing' if case == 'stale' else 'present'])
                if command == NATIVE_HEADERS:
                    header = struct.pack('<16sHHIIIIIHHHHHH', b'\x7fELF\x01\x01\x01',
                                         3, 40, 1, 64, 52, 0, 0, 52, 32, 2, 0, 0, 0)
                    dump = ' '.join(map(str, header))
                    return '0 1 755 50684\n'+dump+'\nCYTV_HOME_ELF\n'+dump
                return super().run(command, data=data, **options)

            def luna(self, uri, payload, **options):
                if uri.endswith('/getSystemInfo'):
                    return dict(returnValue=True, modelName='55UP8100PCB', firmwareVersion='03.60.96', sdkVersion='6.6.0')
                if uri.endswith('/getProfiles'):
                    return dict(returnValue=False, errorCode=-1,
                                errorText='Service does not exist: com.webos.service.systemprofile.')
                if uri.endswith('/getConfigs'):
                    self.reads += 1
                    path = '/var/lib/webosbrew/homechooser/systemUi-AbC123.js'
                    if self.restored and case != 'filters-remain':
                        path = '/usr/lib/qml/KeyFilters/systemUi.js'
                    rows = [dict(file=path, handler=name) for name in ('handleSystemKeys', 'handleApps', 'handleInput')]
                    if case == 'mixed':
                        rows[-1]['file'] = '/private/another.js'
                    return {'returnValue': True, 'configs': {'com.webos.surfacemanager.keyFilters': rows}}
                return super().luna(uri, payload, **options)

        manifest = {'root_backends': {'c1-native-gate': {'admission_schema': 3}}}
        for case in ('cytv', 'chooser', 'cancel', 'filters-remain', 'missing-app', 'mixed', 'stale', 'unattended'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.package.verify_payload', return_value=manifest), \
                    patch('cytv.operations.Installer.select_graphics'), \
                    patch('cytv.operations.Installer.version_summary', return_value=[]), \
                    patch('cytv.operations.Installer.root_inventory', return_value={'apps': []}), \
                    patch('cytv.home_handoff.takeover') as takeover, \
                    patch('cytv.operations.Installer.install', autospec=True,
                          side_effect=UserError('Reached install boundary')) as install:
                (Path(tmp) / 'fallback.png').write_bytes(b'fixture')
                remote = TV()
                questions = []
                def ask(prompt):
                    questions.append(str(prompt))
                    if 'Check Home Chooser again?' in prompt:
                        if case == 'cancel':
                            return 'n'
                        remote.restored = True
                        return 'y'
                    if home_chooser.PROMPT.strip() in prompt:
                        return '2' if case == 'chooser' else '1'
                    return 'y'
                args = ['install', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--language', 'en']
                if case == 'unattended':
                    args.extend(['--non-interactive', '--yes'])
                output = []
                cli.main(args, ask=ask, write=output.append, connect=lambda *_: remote, payload_root=Path(tmp))
                takeover.assert_not_called()
                if case in ('cytv', 'chooser'):
                    self.assertEqual(install.call_count, 1, (questions, output[-12:]))
                    self.assertEqual(install.call_args.args[0].home_manager, 'home-chooser' if case == 'chooser' else None)
                    self.assertEqual(remote.reads, 2)
                    self.assertTrue(remote.restored)
                else:
                    install.assert_not_called()
                    self.assertFalse(any('Install these versions?' in q for q in questions), questions)
                    self.assertEqual(remote.reads, 2 if case == 'filters-remain' else 1)
                self.assertFalse(remote.uploads)

    def test_root_setup_explains_active_cytv_filter_before_offering_unrelated_packages(self):
        from cytv.root_capabilities import ExistingHomeFilterError
        from tests.cytv.test_operations import Remote

        def preflight(installer, **kwargs):
            installer.tv_info['root_compositor_failure'] = 'keyfilters-incompatible'
            raise ExistingHomeFilterError()

        manifest = {'root_backends': {'c1-native-gate': {'admission_schema': 3}}}
        for pending in (False, True):
            with self.subTest(pending=pending), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.package.verify_payload', return_value=manifest), \
                    patch('cytv.operations.Installer.select_graphics'), \
                    patch('cytv.operations.Installer.preflight', preflight), \
                    patch('cytv.operations.Installer.version_summary', return_value=[]) as versions, \
                    patch('cytv.home_handoff.handoff_pending', return_value=pending), \
                    patch('cytv.home_handoff.takeover', return_value=False) as takeover:
                remote = Remote()
                remote.close = lambda: None
                code, output, _ = self.run_cli(['install', '--host', '192.0.2.10', '--edition', 'root',
                                                '--data-dir', tmp, '--yes', '--language', 'en'], remote=remote)
                self.assertEqual(code, 2, output)
                self.assertFalse(remote.uploads)
                if pending:
                    takeover.assert_called_once()
                    self.assertTrue(takeover.call_args.kwargs['pending'])
                else:
                    self.assertIn('cytv restore', output)
                    self.assertIn('cytv install', output)
                    versions.assert_not_called()
                    takeover.assert_not_called()

    def test_root_setup_requires_owner_choice_for_verified_home_handoff(self):
        from cytv.errors import UserError
        from cytv.home_handoff import PENDING_CHECK, PROGRAM
        from cytv.root_capabilities import NATIVE_HEADERS, NATIVE_HOME_MOUNT_PROBE
        from tests.cytv.test_operations import Remote

        manifest = {'root_backends': {'c1-native-gate': {'admission_schema': 3}}}
        class TV(Remote):
            root = True
            restored = False

            def __init__(self, recognized, pending_unreadable):
                super().__init__()
                self.recognized = recognized
                self.pending_unreadable = pending_unreadable
                self.handoff_steps = []

            def close(self):
                pass

            def run(self, command, data=None, **options):
                if command == PENDING_CHECK and self.pending_unreadable:
                    raise TimeoutError
                if command == NATIVE_HEADERS and not self.restored:
                    return '1001 1 755 4530960\nCYTV_HOME_ELF\nCYTV_HOME_FS\nef53\n'
                if command == NATIVE_HOME_MOUNT_PROBE:
                    return 'file-and-parent-mounts'
                if 'CYTV_HOME_LIBC_READY' in command:
                    return 'CYTV_HOME_LIBC_READY'
                if data == PROGRAM.encode():
                    if command.endswith(' ' + 'a' * 64):
                        self.handoff_steps.append('apply')
                        self.restored = True
                        return 'CYTV_HOME_HANDOFF_COMPLETE'
                    self.handoff_steps.append('inspect')
                    return json.dumps({'plan': 'a' * 64} if self.recognized else {})
                return super().run(command, data=data, **options)

            def luna(self, uri, payload, **options):
                if uri.endswith('/getSystemInfo'):
                    return {'returnValue': True, 'modelName': 'OLED55C16LA',
                            'firmwareVersion': '03.53.45', 'sdkVersion': '6.5.3'}
                if uri.endswith('/getProfiles'):
                    if self.restored:
                        self.handoff_steps.append('recheck')
                    else:
                        return {'returnValue': False, 'errorCode': -1,
                                'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
                if not self.restored and uri.endswith('/getConfigs'):
                    return {'returnValue': True, 'configs': {'com.webos.surfacemanager.keyFilters': [
                        {'file': '/var/lib/third-party/filter.js', 'handler': 'handle'}]}}
                return super().luna(uri, payload, **options)

        for choice, recognized, unattended, pending_unreadable in (
                ('y', True, False, False), ('', True, False, False), ('', True, True, False),
                ('', False, False, False), ('', False, False, True)):
            with self.subTest(choice=choice, recognized=recognized, unattended=unattended,
                              pending_unreadable=pending_unreadable), \
                    tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                    patch('cytv.cli.package.verify_payload', return_value=manifest), \
                    patch('cytv.operations.Installer.select_graphics'), \
                    patch('cytv.operations.Installer.version_summary', return_value=[]), \
                    patch('cytv.operations.Installer._select_python', return_value='/usr/bin/python3') as select_python, \
                    patch('cytv.operations.Installer.root_inventory', return_value={'apps': []}), \
                    patch('cytv.operations.Installer.install', side_effect=UserError('Reached install boundary')) as install:
                (Path(tmp) / 'fallback.png').write_bytes(b'fixture')
                remote = TV(recognized, pending_unreadable)
                args = ['install', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp,
                        '--yes', '--language', 'en']
                if unattended:
                    args.append('--result-json')
                code, output, _ = self.run_cli(args, [choice] if recognized and not unattended else [], remote=remote)
                if choice == 'y':
                    self.assertEqual(code, 2, output)
                    self.assertIn('Reached install boundary', output)
                    self.assertEqual(remote.handoff_steps, ['inspect', 'apply', 'recheck'])
                    install.assert_called_once()
                else:
                    self.assertEqual(code, 130 if recognized and not unattended else 2, output)
                    self.assertEqual(remote.handoff_steps, [] if pending_unreadable else ['inspect'])
                    install.assert_not_called()
                if unattended:
                    self.assertEqual(json.loads(output)['outcome'], {
                        'state': 'owner-input-required', 'action': 'confirm-home-handoff',
                    })
                    select_python.assert_called_once_with(provision=False)
                else:
                    self.assertEqual(output.count('Replace the current Home integration?'),
                                     int(recognized), output)
                if not recognized or unattended:
                    report, = (Path(tmp) / 'reports').glob('diagnostic-*.json')
                    stored = json.loads(report.read_text())
                    self.assertEqual(stored['reason_code'], 'root-home-interfaces')

    def test_root_setup_leaves_unverified_native_home_script_untouched(self):
        import struct
        from cytv.root_capabilities import NATIVE_HEADERS, NATIVE_HOME_MOUNT_PROBE
        from tests.cytv.test_operations import Remote

        elf = ' '.join(map(str, struct.pack('<16sHHIIIIIHHHHHH', b'\x7fELF\x01\x01\x01',
                                            3, 40, 1, 64, 52, 0, 0, 52, 32, 2, 0, 0, 0)))
        script = f'0 1 755 1024\n{elf}\nCYTV_HOME_ELF\n35 33\n'
        manifest = {'root_backends': {'c1-native-gate': {'admission_schema': 3}}}

        class TV(Remote):
            root = True

            def __init__(self, topology):
                super().__init__()
                self.topology, self.observations = topology, []

            def close(self):
                pass

            def run(self, command, *args, **kwargs):
                if command == NATIVE_HEADERS:
                    self.observations.append('headers')
                    return script
                if command == NATIVE_HOME_MOUNT_PROBE:
                    return self.topology
                if 'CYTV_HOME_LIBC_READY' in command:
                    return 'CYTV_HOME_LIBC_READY'
                return super().run(command, *args, **kwargs)

            def luna(self, uri, payload, **kwargs):
                if uri.endswith('/getSystemInfo'):
                    return {'returnValue': True, 'modelName': 'AR-50', 'firmwareVersion': '04.66.75',
                            'sdkVersion': '7.5.9'}
                if uri.endswith('/getProfiles'):
                    return {'returnValue': False, 'errorCode': -1,
                            'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
                if uri.endswith('/getConfigs'):
                    return {'returnValue': True, 'configs': {'com.webos.surfacemanager.keyFilters': [
                        {'file': '/usr/lib/qt5/qml/KeyFilters/systemUi.js', 'handler': 'handleSystemKeys'}]}}
                return super().luna(uri, payload, **kwargs)

        for topology in ('file-mount', 'file-and-parent-mounts'):
            with self.subTest(topology=topology), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.package.verify_payload', return_value=manifest), \
                    patch('cytv.operations.Installer.select_graphics'), \
                    patch('cytv.operations.Installer.version_summary', return_value=[]), \
                    patch('cytv.operations.Installer._select_python', return_value='/usr/bin/python3'), \
                    patch('cytv.operations.Installer.install') as install:
                remote = TV(topology)
                code, output, _ = self.run_cli(
                    ['install', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp, '--yes',
                     '--language', 'en'], remote=remote)
                self.assertEqual(code, 2, output)
                self.assertEqual(remote.observations, ['headers'])
                install.assert_not_called()
                self.assertFalse(remote.uploads)
                report, = (Path(tmp) / 'reports').glob('diagnostic-*.json')
                reason = 'foreign-home-handoff-required' if topology == 'file-and-parent-mounts' else 'native-home-script'
                self.assertEqual(json.loads(report.read_text())['reason_code'], reason)

    def test_root_doctor_exports_qt_failure_from_verified_payload(self):
        import hashlib
        from cytv.errors import TVCommandError, TVRejected
        from cytv.root_capabilities import CALLS, NATIVE_HEADERS, NATIVE_HOME_UNAVAILABLE
        from tests.cytv.test_operations import Remote

        identity = {'returnValue': True, 'modelName': 'AR-50', 'firmwareVersion': '04.66.75',
                    'sdkVersion': '7.5.9'}

        class TV(Remote):
            root = True

            def close(self):
                pass

            def run(self, command, *args, **kwargs):
                if command == NATIVE_HEADERS:
                    raise TVCommandError(NATIVE_HOME_UNAVAILABLE)
                return super().run(command, *args, **kwargs)

            def luna(self, uri, payload, **kwargs):
                if uri.endswith('/getSystemInfo'):
                    return identity
                if uri == CALLS['home-profiles'][0]:
                    raise TVRejected('modeled missing service', {
                        'returnValue': False, 'errorCode': -1,
                        'errorText': 'Service does not exist: com.webos.service.systemprofile.',
                    }, uri)
                if uri == CALLS['home-settings'][0]:
                    raise TVRejected('modeled settings rejection', {'returnValue': False}, uri)
                if uri.endswith('/getConfigs'):
                    if chain is None:
                        raise TimeoutError('modeled config request timeout')
                    return {'returnValue': True, 'configs': {'com.webos.surfacemanager.keyFilters': chain}}
                return super().luna(uri, payload, **kwargs)

        stock_chain = [{'file': '/usr/lib/qt5/qml/KeyFilters/systemUi.js',
                        'handler': 'handleSystemKeys'}]
        for chain, expected in ((None, 'keyfilters-request-failed'), ([], 'keyfilters-not-configured'),
                                (stock_chain, 'native-home-unavailable')):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                payload = root / 'payload'
                payload.mkdir()
                member = b'fixture'
                (payload / 'support.txt').write_bytes(member)
                (payload / 'payload.json').write_text(json.dumps({
                    'files': {'support.txt': hashlib.sha256(member).hexdigest()},
                    'root_backends': {'c1-native-gate': {'admission_schema': 3}},
                }))
                data = root / 'data'
                remote = TV()
                args = ['doctor', '--host', '192.0.2.10', '--edition', 'root',
                        '--data-dir', str(data), '--report', '--language', 'en']
                with patch('cytv.cli.payload_dir', return_value=payload):
                    code, output, _ = self.run_cli(args, remote=remote)
                    self.assertEqual(code, 2, output)
                    report_path, = (data / 'reports').glob('*.json')
                    report = json.loads(report_path.read_text())
                    self.assertEqual(report['phase'], 'preflight')
                    self.assertEqual(report['reason_code'], 'root-home-interfaces')
                    self.assertEqual(report['tv'].get('root_compositor_failure'), expected)
                    self.assertEqual(report['tv']['root_native_home_probe'], 'unavailable')
                    self.assertEqual(report['tv']['root_capabilities']['home-settings'], 'rejected')
                    self.assertIsNone(report['pending'])
                    self.assertFalse(remote.uploads)
                    self.assertFalse(remote.installed)

                    (payload / 'support.txt').write_bytes(b'tampered')
                    code, output, calls = self.run_cli(args, remote=remote)
                    self.assertEqual(code, 1, output)
                    self.assertFalse(calls)
                    rejected_path, = set((data / 'reports').glob('*.json')) - {report_path}
                    rejected = json.loads(rejected_path.read_text())
                    self.assertEqual(rejected['phase'], 'prepare-payload')
                    self.assertEqual(rejected['trace'][-1]['function'], 'verify_payload')
                    self.assertNotIn('root_compositor_failure', rejected['tv'])

    def test_doctor_retains_requirements_failure_while_observing_home(self):
        from cytv.root_capabilities import CALLS, NATIVE_HEADERS
        from tests.cytv.test_operations import Remote

        class TV(Remote):
            root = True

            def close(self):
                pass

            def run(self, command, *args, **kwargs):
                if 'CYTV_ROOT_READY' in command and 'process.versions.node.split' in command:
                    return 'CYTV_ROOT_MISSING'
                if command == NATIVE_HEADERS:
                    return '0 1 775 7582\n'
                return super().run(command, *args, **kwargs)

            def luna(self, uri, payload, **kwargs):
                if uri == CALLS['home-profiles'][0]:
                    return {'returnValue': False, 'errorCode': -1,
                            'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
                if uri.endswith('/getSystemInfo'):
                    return {'returnValue': True, 'modelName': 'AR-50', 'firmwareVersion': '04.66.75',
                            'sdkVersion': '7.5.9'}
                if uri.endswith('/getConfigs'):
                    return {'returnValue': True, 'configs': {}}
                return super().luna(uri, payload, **kwargs)

        manifest = {'root_backends': {'c1-native-gate': {'admission_schema': 3}}}
        with tempfile.TemporaryDirectory() as tmp, \
                patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                patch('cytv.cli.package.verify_payload', return_value=manifest), \
                patch('cytv.operations.Installer.status') as status:
            (Path(tmp) / 'payload.json').write_text('{}')
            remote = TV()
            code, output, _ = self.run_cli(['doctor', '--host', '192.0.2.10', '--edition', 'root',
                                           '--data-dir', tmp, '--report', '--language', 'en'], remote=remote)
            self.assertEqual(code, 2, output)
            report_path, = (Path(tmp) / 'reports').glob('*.json')
            report = json.loads(report_path.read_text())
            self.assertEqual(report['reason_code'], 'root-requirements')
            self.assertEqual(report['tv']['root_requirements']['node-version'], 'fail')
            self.assertEqual(report['tv']['root_native_home_probe'], 'mode-invalid')
            self.assertEqual(report['tv']['root_keyfilters_probe']['state'], 'not-configured')
            self.assertNotIn('home_backend', report['tv'])
            status.assert_not_called()
            self.assertFalse(remote.uploads)
            self.assertFalse(remote.installed)

    def test_root_doctor_from_source_keeps_basic_checks_without_built_payload(self):
        from unittest.mock import MagicMock

        with tempfile.TemporaryDirectory() as tmp, \
                patch('cytv.cli.payload_dir', return_value=Path(tmp) / 'unbuilt'), \
                patch('cytv.cli.Installer') as installer:
            installer.return_value.status.return_value = {}
            code, output, _ = self.run_cli(['doctor', '--host', '192.0.2.10', '--edition', 'root',
                                           '--data-dir', tmp], remote=MagicMock())
            self.assertEqual(code, 0, output)
            installer.return_value.preflight.assert_called_once_with(home_interfaces=True, diagnose=True)

    def test_maintenance_chooses_connection_without_installation_steps(self):
        from cytv.desktop import DesktopConsole
        for command in ('status', 'doctor', 'restore', 'uninstall'):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as tmp:
                events = []
                args = cli.parser().parse_args([command, '--host', '192.0.2.10'])
                profile, partial = cli.choose_profile(args, state.Store(tmp), lambda _: '1',
                    DesktopConsole(lambda *event: events.append(event)),
                    lambda: [], lambda *args: {'developer_ssh': True})
                self.assertEqual(profile['edition'], 'no-root')
                self.assertFalse(partial)
                self.assertIn(('step', (2, 'Choose how you normally connect to this TV.', True)), events)
                self.assertFalse(any(event[0] == 'step' and event[1][1] == 'Choose your edition' for event in events))

    def test_version_review_applies_window_choice_before_install(self):
        from types import SimpleNamespace
        from cytv.desktop import Channel
        from cytv.terminal import Console
        profile = {'edition': 'no-root'}
        for saved, answer, expected in (
                ('popup', 'fullscreen', 'fullscreen'),
                ('fullscreen', 'popup', 'popup'),
                ('fullscreen', 'n', None)):
            events = []
            channel = Channel(lambda *event: events.append(event))
            channel.answer(answer)
            installer = SimpleNamespace(home_window=saved, tv_info={}, profile=profile)
            args = SimpleNamespace(home_window=None, yes=False)
            approved = cli._approve_versions(installer, args, channel.ask, channel.console)
            self.assertEqual(approved, expected is not None)
            self.assertEqual(installer.tv_info.get('home_window'), expected)
            prompt = events[-1][1]
            self.assertEqual((prompt.kind, prompt.title), ('confirm', 'Install these versions?'))
            self.assertEqual(prompt.options, [(saved, 'Full-screen Home', '')])
        for option in ('popup', 'fullscreen', None):
            args = SimpleNamespace(home_window=option, yes=True)
            installer = SimpleNamespace(home_window='fullscreen', tv_info={}, profile=profile)
            self.assertTrue(cli._approve_versions(installer, args, self.fail, Console(lambda _: None)))
            self.assertEqual(installer.home_window, option or 'fullscreen')

    def test_fullscreen_selection_is_limited_to_developer_install(self):
        for args in (['status'], ['install', '--edition', 'root'],
                     ['install', '--edition', 'no-root', '--connection', 'root-ssh']):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmp:
                code, output, calls = self.run_cli([*args, '--home-window', 'fullscreen', '--data-dir', tmp])
                self.assertEqual(code, 2, output)
                self.assertIn('--home-window', output)
                self.assertFalse(calls)

    def test_connected_version_review_can_cancel_before_install_or_pairing(self):
        class Remote:
            def luna(self, uri, payload, timeout=30):
                return {'apps': [{'id': 'com.gathin.tvhome', 'version': '1.2.1'}]}
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={'home_version': '1.2.2', 'helper_version': '0.6.13'}), \
             patch('cytv.operations.Installer.install') as install, patch('cytv.tv.SSAP') as ssap:
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp], ['y', 'n'], remote=Remote())
            self.assertEqual(code, 0, output)
            self.assertTrue(calls)
            self.assertIn('Home: 1.2.1 → 1.2.2 (Update)', output)
            self.assertLess(output.index('Connecting to the TV'), output.index('1.2.1 → 1.2.2'))
            install.assert_not_called()
            ssap.assert_not_called()

    def test_unreadable_versions_stop_even_with_yes_before_install(self):
        class Remote:
            def luna(self, uri, payload, timeout=30): return {'returnValue': True}
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={'home_version': '1.2.2', 'helper_version': '0.6.13'}), \
             patch('cytv.operations.Installer.install') as install, patch('cytv.tv.SSAP') as ssap:
            code, output, _ = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp, '--yes'], remote=Remote())
            self.assertEqual(code, 2, output)
            self.assertIn('Could not read installed applications', output)
            install.assert_not_called()
            ssap.assert_not_called()

    def test_root_removal_confirmation_reminds_home_chooser_owners_without_tv_access(self):
        from cytv.home_chooser import REMOVE_FIRST
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.package.verify_payload', return_value={}):
            profile = state.target('192.0.2.10', 'root')
            store = state.Store(tmp)
            store.save(profile)
            (store.device_dir(profile)/'known_hosts').write_bytes(b'original pin')
            code, output, calls = self.run_cli(['uninstall', '--data-dir', tmp], ['n'])
        self.assertEqual(code, 0, output)
        self.assertIn(' '.join(REMOVE_FIRST.split()), ' '.join(output.split()))
        self.assertIn('No TV changes were made.', output)
        self.assertEqual(calls, [])

    def test_interrupted_removal_explains_how_to_continue_in_the_app(self):
        from unittest.mock import MagicMock
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer, \
                patch('cytv.cli.package.verify_payload',return_value={}):
            profile = state.target('192.0.2.10', 'root')
            store = state.Store(tmp)
            store.save(profile)
            (store.device_dir(profile)/'known_hosts').write_bytes(b'original pin')
            store.begin(profile, 'uninstall', full_project=True, root_submitted=True)
            installer.return_value.uninstall.side_effect = UserError('connection lost')
            code, output, _ = self.run_cli(['uninstall', '--data-dir', tmp], ['y'], remote=MagicMock())
            self.assertEqual(code, 2, output)
            self.assertIn('Check TV and continue removal?', output)
            self.assertNotIn('choose Remove again', output)
            self.assertIn('Continue the remaining cleanup for this TV.', output)
            self.assertTrue(store.pending(profile)['previous']['root_submitted'])

    def setUp(self):
        from cytv import i18n
        i18n.set_language('en')
        self.addCleanup(i18n.set_language, 'en')
        language = patch('cytv.i18n.system_languages', return_value=['en'])
        language.start()
        self.addCleanup(language.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        preferences = patch('cytv.state.default_dir', return_value=Path(directory.name))
        preferences.start()
        self.addCleanup(preferences.stop)

    def test_existing_root_can_be_left_unchanged_without_pairing_or_issue_report(self):
        class Remote:
            def __init__(self): self.calls = []
            def run(self, command, **kwargs):
                self.calls.append(command)
                if 'CYTV_PYTHON_BOUND' in command:return ''
                if 'CYTV_ROOT_READY' in command: return 'CYTV_ROOT_READY'
                if 'CYTV_EXISTING_ROOT' in command: return 'CYTV_EXISTING_ROOT'
                if 'CYTV_EXISTING_UPDATER' in command: return ''
                if 'CYTV_C1_GATE' in command: return ''
                if 'external-home.json' in command: return 'CYTV_HOME absent'
                if 'deploy.json' in command: return '{"stage":"installed-recovery-only"}'
                if 'deploy.py status' in command:
                    return '{"returnValue":true,"result":{"recovery":{"integrity_verified":true},"intent":null}}'
                raise AssertionError('Unexpected remote command: '+command)
            def luna(self,uri,payload,**kwargs):
                from tests.cytv.test_root_capabilities import SETTINGS, PROFILES
                if uri=='com.webos.settingsservice/getSystemSettings':return SETTINGS
                if uri=='com.webos.service.systemprofile/getProfiles':return PROFILES
                return {'returnValue':True}
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.cli.payload_dir', return_value=Path(tmp)/'unbuilt-payload'), patch('cytv.cli.Installer.select_graphics'), \
             patch('cytv.cli.Installer.version_summary', return_value=['Root: 0.1.4 → 0.1.5 (Update)']), \
             patch('cytv.tv.SSAP') as ssap:
            remote = Remote()
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp], ['', ''], remote=remote)
            self.assertEqual(code, 0, output)
            self.assertIn('Reinstall Root using this installer', output)
            self.assertIn('left unchanged', output)
            self.assertFalse(list(Path(tmp).glob('reports/*.json')))
            self.assertIsNone(state.Store(tmp).pending(state.target('192.0.2.10','root')))
            ssap.assert_not_called()
            self.assertFalse(any('uninstall' in command or 'CYTV_HOME_CHOOSER' in command
                                 or 'external-home.json' in command for command in remote.calls))
        for flags, answers, expected in [(['--yes'], [''], 0), (['--yes','--non-interactive'], [], 2)]:
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.cli.Installer.version_summary', return_value=['Root: 0.1.4 → 0.1.5 (Update)']), \
                 patch('cytv.cli.package.verify_payload', return_value={}), \
                 patch('cytv.cli.payload_dir', return_value=Path(tmp)/'unbuilt-payload'), patch('cytv.cli.Installer.select_graphics'), patch('cytv.tv.SSAP') as ssap:
                remote=Remote()
                code, output, _ = self.run_cli(['--host','192.0.2.10','--edition','root','--data-dir',tmp]+flags, answers, remote=remote)
                self.assertEqual(code, expected, output)
                ssap.assert_not_called()
                self.assertFalse(any('uninstall' in command or 'CYTV_HOME_CHOOSER' in command
                                 or 'external-home.json' in command for command in remote.calls))

    def test_install_checks_pending_state_and_offers_inline_completion(self):
        from unittest.mock import MagicMock
        for resolved, resume, accept in ((True, False, False), (False, True, True), (False, True, False), (False, False, False)):
            with self.subTest(resolved=resolved, resume=resume, accept=accept), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.cli.package.verify_payload', return_value={}), \
                 patch('cytv.cli.Installer') as cls, patch('cytv.tv.SSAP') as ssap:
                store = state.Store(tmp); profile = state.target('192.0.2.10', 'root')
                store.begin(profile, 'setup-root-updater', stage='verify', requires_updater=True)
                store.save(profile);(store.device_dir(profile)/'known_hosts').write_bytes(b'original pin')
                inst = cls.return_value
                inst.store, inst.profile = store, profile
                def status():
                    if resolved: store.finish(profile)
                    return {'can_resume_root_setup': resume, 'deployment_stage':'installed-recovery-only', 'device':{'result':{'recovery':{'integrity_verified':True}}}}
                inst.observe_recovery.side_effect = status
                if resolved:
                    from cytv.errors import ExistingRoot
                    inst.preflight.side_effect = ExistingRoot('existing')
                inst.resume_root_setup.return_value = {'updates_ready':True}
                code, output, _ = self.run_cli(['--host','192.0.2.10','--edition','root','--data-dir',tmp], ['', 'y'] + (['1', 'y'] if accept else ['']), remote=MagicMock())
                self.assertEqual(code, 0 if resolved or resume else 2, output)
                inst.observe_recovery.assert_called()
                self.assertEqual(inst.resume_root_setup.call_count, int(resume and accept))
                if resume: inst.select_graphics.assert_not_called()
                inst.install.assert_not_called()
                ssap.assert_not_called()
                if not resolved and not (resume and accept): self.assertIsNotNone(store.pending(profile))

    def test_first_question_explains_how_to_find_the_tv_address(self):
        with tempfile.TemporaryDirectory() as tmp:
            messages = []
            before_question = []
            def ask(prompt):
                before_question.append('\n'.join(messages))
                raise EOFError
            code = cli.main(['--data-dir', tmp], ask=ask, write=messages.append, search=lambda: [])
            self.assertEqual(code, 130)
            for detail in ('Settings', 'Wi-Fi', 'Ethernet', '192.168.'):
                self.assertIn(detail, before_question[0])
            self.assertFalse(list(Path(tmp).glob('reports/*.json')))

    def test_secret_prompt_explains_hidden_tv_passphrase_without_echoing_it(self):
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp:
            output, before_secret = [], []
            def secret(prompt):
                before_secret.append('\n'.join(output))
                return 'PRIVATE-TEST-PASSPHRASE'
            def connect(profile, directory, secret, trust):
                secret('Developer Mode passphrase: ')
                raise UserError('Connection cancelled for this test.')
            code = cli.main(['status', '--host', 'tv.local', '--edition', 'no-root', '--data-dir', tmp],
                            write=output.append, connect=connect, secret=secret)
            self.assertEqual(code, 2)
            self.assertIn('hidden', before_secret[0])
            self.assertIn('Key Server', before_secret[0])
            self.assertNotIn('PRIVATE-TEST-PASSPHRASE', '\n'.join(output))

    def test_mistyped_address_and_menu_choice_can_be_corrected_without_issue_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--data-dir', tmp], ['', '?', '192.168.1.999', '192.0.2.10', '7', '1', 'maybe', 'n'])
            self.assertEqual(code, 0, output)
            self.assertIn('Cancelled', output)
            self.assertFalse(calls)
            self.assertFalse(list(Path(tmp).glob('reports/*.json')))

    def test_saved_tv_can_be_replaced_in_interactive_install_wizard(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            store.save(state.target('192.0.2.10', 'no-root'))
            code, output, calls = self.run_cli(['--data-dir', tmp], ['0', '192.0.2.20', '1', 'n'])
            self.assertEqual(code, 0, output)
            self.assertIn('192.0.2.20', output)
            self.assertFalse(calls)

    def test_discovered_tv_is_selected_without_entering_an_address(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--data-dir', tmp], ['', '1', 'n'],
                search=lambda: [{'host': '192.0.2.20', 'name': 'Living room (OLED C3)'}])
            self.assertEqual(code, 0, output)
            self.assertIn('Living room (OLED C3)', output)
            self.assertIn('TV: 192.0.2.20', output)
            self.assertNotIn('Find the IP address', output)
            self.assertFalse(calls)

    def test_multiple_discovered_tvs_require_an_explicit_choice(self):
        found = [{'host': '192.0.2.20', 'name': 'Living room'},
                 {'host': '192.0.2.21', 'name': 'Bedroom'}]
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--data-dir', tmp], ['', '2', '1', 'n'], search=lambda: found)
        self.assertEqual(code, 0, output)
        self.assertIn('TV: 192.0.2.21', output)
        self.assertNotIn('Enter = first TV', output)
        self.assertFalse(calls)

    def test_multiple_saved_tvs_require_an_explicit_choice(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            for host in ('192.0.2.20', '192.0.2.21'):
                store.save(state.target(host, 'no-root'))
            code, output, calls = self.run_cli(['--data-dir', tmp], ['', 'q'])
            self.assertIn('Enter a number from 0 to 2, or q to quit.', output)
            self.assertEqual(code, 130, output)
            self.assertFalse(calls)

    def test_search_can_be_repeated_then_a_different_tv_selected(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = iter([[], [{'host': '192.0.2.21', 'name': 'Bedroom'}]])
            code, output, calls = self.run_cli(['--data-dir', tmp], ['r', '', '1', 'n'], search=lambda: next(results))
            self.assertEqual(code, 0, output)
            self.assertIn('TV: 192.0.2.21', output)
            self.assertFalse(calls)

    def test_discovery_network_failure_has_manual_fallback_without_error_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            def denied(): raise PermissionError('private network details')
            code, output, calls = self.run_cli(['--data-dir', tmp], ['192.0.2.10', '1', 'n'], search=denied)
            self.assertEqual(code, 0, output)
            self.assertIn('Local Network', output)
            self.assertNotIn('private network details', output)
            self.assertFalse(calls)
            self.assertFalse(list(Path(tmp).glob('reports/*.json')))

    def test_explicit_host_noninteractive_and_disabled_search_do_not_broadcast(self):
        with tempfile.TemporaryDirectory() as tmp:
            def forbidden(): raise AssertionError('must not search')
            for flags, answers, expected in [
                (['--host', '192.0.2.10'], ['1', 'n'], 0),
                (['--non-interactive'], [], 2),
                (['--no-discovery'], ['192.0.2.10', '1', 'n'], 0),
            ]:
                with self.subTest(flags=flags):
                    code, output, calls = self.run_cli(flags + ['--data-dir', tmp], answers, search=forbidden)
                    self.assertEqual(code, expected, output)
                    self.assertFalse(calls)

    def test_discovered_list_always_offers_manual_address_and_validates_choice(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--data-dir', tmp], ['9', '0', '192.0.2.50', '1', 'n'],
                search=lambda: [{'host': '192.0.2.20', 'name': 'Living room'}])
            self.assertEqual(code, 0, output)
            self.assertIn('TV: 192.0.2.50', output)
            self.assertFalse(calls)

    def test_root_connection_sets_current_choice_without_ranking_editions(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--data-dir', tmp], ['', 'n'],
                inspect=lambda host, port: {'root_ssh': True, 'developer_ssh': False, 'root_port': 22})
            self.assertEqual(code, 0, output)
            self.assertIn('Root SSH detected', output)
            self.assertIn('Enter = current choice', output)
            self.assertIn("No-root uses LG's Developer Mode app.", output)
            self.assertIn('Root requires administrator access', output)
            self.assertNotIn('recommended', output)
            self.assertNotIn('Unsure?', output)
            self.assertIn('Edition: Root', output)
            self.assertNotIn('Root Preview', output)
            self.assertFalse(calls)

    def test_root_install_does_not_ask_for_key_before_connecting(self):
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp:
            questions, output = [], []
            answers = iter([''])
            def ask(prompt):
                if any(text in prompt for text in ('Customize Clean Your TV?', 'Apply optional Debloat settings?')):
                    return 'n'
                questions.append(prompt)
                return next(answers)
            def connect(profile, directory, secret, trust):
                self.assertNotIn('identity', profile)
                raise UserError('Stop before TV changes')
            code = cli.main(['--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp],
                            ask=ask, write=output.append, connect=connect)
            self.assertEqual(code, 2, '\n'.join(output))
            self.assertEqual(len(questions), 1, questions)
            self.assertIn('[Y/n]', questions[0])
            self.assertNotIn('Your existing SSH key', '\n'.join(output))

    def test_first_tv_identity_uses_plain_confirmation_not_fingerprint_entry(self):
        from cytv.errors import UserError
        with tempfile.TemporaryDirectory() as tmp:
            output, questions = [], []
            answers = iter(['?', 'y'])
            def ask(prompt):
                questions.append(prompt)
                return next(answers)
            def connect(profile, directory, secret, trust):
                self.assertTrue(trust('SHA256:test-public-key', True))
                raise UserError('Stop before TV changes')
            code = cli.main(['status', '--host', '192.0.2.10', '--edition', 'root', '--data-dir', tmp],
                            ask=ask, write=output.append, connect=connect)
            self.assertEqual(code, 2)
            self.assertTrue(all('Connect and remember' in prompt for prompt in questions))
            self.assertNotIn('Verified SHA256 fingerprint', '\n'.join(output))
            self.assertIn('SHA256:test-public-key', '\n'.join(output))

    def test_sleeping_tv_waits_for_user_before_retry_and_never_starts_install_on_cancel(self):
        from cytv.errors import TVNotReady
        class Remote:
            def close(self): self.closed = True
        remote = Remote()
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer') as installer:
            ssap.return_value.__enter__.side_effect = TVNotReady()
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp], ['', '', 'q'], remote=remote)
            self.assertEqual(code, 130, output)
            self.assertIn('Turn on your TV', output)
            self.assertIn('Installation has not started', output)
            self.assertEqual(ssap.call_count, 1)
            installer.return_value.install.assert_not_called()
            self.assertIsNone(state.Store(tmp).pending(state.target('192.0.2.10', 'no-root')))
            self.assertFalse(list(Path(tmp).glob('reports/*.json')))
            self.assertTrue(remote.closed)

    def test_noninteractive_sleeping_tv_reports_clear_reason_without_retry(self):
        from cytv.errors import TVNotReady
        class Remote:
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer') as installer:
            ssap.return_value.__enter__.side_effect = TVNotReady()
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp,
                                               '--non-interactive', '--yes'], remote=Remote())
            self.assertEqual(code, 2, output)
            self.assertIn('Installation has not started', output)
            self.assertEqual(ssap.call_count, 1)
            installer.return_value.install.assert_not_called()
            report=json.loads(next(Path(tmp).glob('reports/*.json')).read_text())
            self.assertEqual(report['phase'], 'pair-tv')
            self.assertEqual(report['connection'], {'protocol': 'ssap', 'close_code': 1008, 'reason_code': 'tv-not-ready'})

    def test_github_suggestion_is_only_in_interactive_install_output(self):
        from unittest.mock import Mock
        from cytv.installer_update import REPOSITORY
        from cytv.outcomes import GITHUB_STAR, SetupOutcome

        def installer(*args, checks, tv_info, **kwargs):
            outcome = SetupOutcome(checks, tv_info)

            def install(*args):
                outcome.begin()
                outcome.packages_verified()
                outcome.startup_observed('process-observed')
                return {}

            return Mock(profile=args[2], tv_info=tv_info, home_window='popup',
                        outcome=outcome, install=install, version_summary=lambda: [])

        for flags in ([], ['--non-interactive'], ['--result-json']):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as tmp, \
                    patch('cytv.cli.package.verify_payload', return_value={}), \
                    patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                    patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer', installer):
                (Path(tmp) / 'fallback.png').write_bytes(b'icon')
                ssap.return_value.__enter__.return_value.inventory.return_value = {'apps': [], 'inputs': []}
                code, output, _ = self.run_cli(['install', '--host', '192.0.2.10', '--edition', 'no-root',
                                                '--data-dir', tmp, '--yes', *flags], ['4'], remote=Mock())
                self.assertEqual(code, 0, output)
                self.assertEqual(output.count(GITHUB_STAR), 0 if flags else 1)
                self.assertEqual(output.count(REPOSITORY), 0 if flags else 1)

    def test_waking_tv_retries_only_reading_before_single_install(self):
        from cytv.errors import TVNotReady
        class Remote:
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
             patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer') as installer:
            (Path(tmp)/'fallback.png').write_bytes(b'test-fallback')
            inventory = {'apps': [], 'inputs': []}
            session = ssap.return_value
            session.key = None
            session.inventory.return_value = inventory
            session.icon_diagnostics = {'schema': 1, 'status': 'complete', 'fallback': 3}
            session.__enter__.side_effect = [TVNotReady(), session]
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp],
                                               ['', '', ''], remote=Remote())
            self.assertEqual(code, 0, output)
            self.assertEqual(len(calls), 1)
            self.assertEqual(ssap.call_count, 2)
            session.inventory.assert_called_once_with(
                b'test-fallback', allow_missing_inputs=installer.return_value.may_omit_no_root_inputs
            )
            installer.return_value.install.assert_called_once_with(inventory, None, False)
            installer.return_value.trial.assert_not_called()
            self.assertIn('Packages installed. Home Helper launch requested.', output)
            report = json.loads(next(Path(tmp).glob('reports/*.json')).read_text())
            self.assertEqual(report['tv'].get('icon_inventory'), session.icon_diagnostics)
            self.assertNotRegex(output.lower(), r'trial|countdown|keep using|preview release')

    def test_no_root_root_ssh_inventory_uses_existing_connection_for_live_tv(self):
        from unittest.mock import MagicMock

        with tempfile.TemporaryDirectory() as tmp, \
                patch('cytv.cli.package.verify_payload', return_value={}), \
                patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer') as installer:
            (Path(tmp) / 'fallback.png').write_bytes(b'fallback')
            session = ssap.return_value.__enter__.return_value
            session.inventory.return_value = {'apps': [], 'inputs': []}
            remote = MagicMock()
            code, output, _ = self.run_cli([
                'install', '--host', '192.0.2.10', '--edition', 'no-root', '--connection', 'root-ssh',
                '--data-dir', tmp, '--yes', '--non-interactive',
            ], remote=remote)
            self.assertEqual(code, 0, output)
            session.inventory.assert_called_once_with(
                b'fallback', allow_missing_inputs=installer.return_value.may_omit_no_root_inputs,
                live_tv_remote=remote)
            installer.return_value.install.assert_called_once_with(
                session.inventory.return_value, session.key, False)

    def test_pairing_refusal_only_retries_with_confirmation_on_the_same_tv(self):
        from unittest.mock import Mock
        from cytv.errors import TVConnectionError

        for flags, answers, retry in (([], ['y'], True), ([], ['n'], False), (['--non-interactive'], [], False)):
            with self.subTest(flags=flags, answers=answers), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.cli.package.verify_payload', return_value={}), \
                 patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                 patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer') as installer:
                (Path(tmp) / 'fallback.png').write_bytes(b'fallback')
                profile = state.target('192.0.2.10', 'no-root', 19922)
                store = state.Store(tmp)
                store.save(profile)
                session = ssap.return_value
                session.key = 'saved-pairing'
                session.inventory.return_value = {'apps': [], 'inputs': []}
                session.__enter__.side_effect = [TVConnectionError('Refused', reason_code='pairing-rejected'), session]
                code, output, calls = self.run_cli([
                    'install', '--host', profile['host'], '--port', str(profile['port']), '--edition', profile['edition'],
                    '--data-dir', tmp, '--language', 'en', '--yes', *flags,
                ], answers, remote=Mock())
                self.assertEqual(code, 0 if retry else 2, output)
                self.assertEqual(len(calls), 1)
                self.assertEqual(ssap.call_count, 2 if retry else 1)
                self.assertTrue(all(call.args[:2] == (profile['host'], store.device_dir(profile))
                                    for call in ssap.call_args_list))
                self.assertEqual('Try pairing again?' in output, not flags)
                self.assertNotIn('removal', output.lower())
                if retry:
                    installer.return_value.install.assert_called_once_with(session.inventory.return_value, session.key, False)
                else:
                    installer.return_value.install.assert_not_called()
                    self.assertIsNone(store.pending(profile))
                    report = json.loads(next(Path(tmp).glob('reports/*.json')).read_text())
                    self.assertEqual(report['guidance'], {'code': 'tv-pairing-rejected', 'pending': False})
                    self.assertEqual(report['connection']['reason_code'], 'pairing-rejected')

    def test_no_root_tcp_refusal_explains_remote_port_without_retrying(self):
        from unittest.mock import Mock

        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
             patch('websockets.sync.client.connect', side_effect=ConnectionRefusedError('PRIVATE')) as dial, \
             patch('cytv.cli.Installer') as installer:
            profile = state.target('192.0.2.10', 'no-root', 19922)
            store = state.Store(tmp)
            store.save(profile)
            code, output, calls = self.run_cli([
                'install', '--host', profile['host'], '--port', str(profile['port']), '--edition', profile['edition'],
                '--data-dir', tmp, '--language', 'en', '--yes',
            ], remote=Mock())
            self.assertEqual(code, 2, output)
            self.assertEqual(len(calls), 1)
            self.assertIn('TV remote-control connection refused', output)
            self.assertIn('TCP port 3001', output)
            self.assertNotIn('Try pairing again?', output)
            self.assertNotIn('PRIVATE', output)
            dial.assert_called_once()
            installer.return_value.install.assert_not_called()
            self.assertIsNone(store.pending(profile))
            report = json.loads(next(Path(tmp).glob('reports/*.json')).read_text())
            self.assertEqual(report['phase'], 'pair-tv')
            self.assertEqual(report['reason_code'], 'pairing-connection-refused')
            self.assertEqual(report['connection'], {
                'protocol': 'ssap', 'close_code': None, 'reason_code': 'pairing-connection-refused',
            })
            self.assertEqual(report['guidance'], {'code': 'pairing-connection-refused', 'pending': False})

    def test_no_root_partial_inventory_continues_only_for_fresh_setup(self):
        from unittest.mock import Mock
        from cytv.operations import HOME, Installer

        fresh = [{'id': 'video'}]
        missing = {'payload': {}}
        cases = [
            (fresh, {'payload': {'devices': []}}, 0, False),
            (fresh, missing, 0, True),
            (fresh, {'type': 'error', 'error': '401 insufficient permissions'}, 0, True),
            ([{'id': HOME}], missing, 1, False),
            ([{'title': 'No ID'}], missing, 1, False),
        ]
        for apps, input_reply, expected_code, show_warning in cases:
            with self.subTest(apps=apps, input_reply=input_reply), tempfile.TemporaryDirectory() as tmp, \
                 patch('cytv.cli.package.verify_payload', return_value={}), \
                 patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
                 patch.object(Installer, 'version_summary', return_value=[]), \
                 patch.object(Installer, 'preflight'), patch.object(Installer, 'select_graphics'), \
                 patch.object(Installer, 'installed_apps', return_value=apps), \
                 patch.object(Installer, 'install', return_value={}) as install, \
                 patch('websockets.sync.client.connect') as connect:
                (Path(tmp) / 'fallback.png').write_bytes(b'test-fallback')
                profile = state.target('192.0.2.10', 'no-root')
                keyfile = state.Store(tmp).device_dir(profile) / 'ssap.json'
                keyfile.write_text(json.dumps({'key': 'test-key'}))
                socket = connect.return_value
                socket.recv.side_effect = list(map(json.dumps, [
                    {'id': 'register_0', 'type': 'registered', 'payload': {'client-key': 'test-key'}},
                    {'id': 'cytv_1', 'payload': {'launchPoints': [{'id': 'video', 'title': 'Video'}]}},
                    {'id': 'cytv_2', **input_reply},
                    {'id': 'cytv_3', 'payload': {'apps': []}},
                    {'id': 'cytv_4', 'payload': {'launchPoints': [{'id': 'video', 'title': 'Video'}]}},
                ]))
                code, output, _ = self.run_cli(['install', '--host', '192.0.2.10', '--edition', 'no-root',
                                                '--data-dir', tmp, '--non-interactive', '--yes', '--language', 'en'],
                                               remote=Mock())
                warning = 'Warning: TV inputs could not be read. Continuing with applications only.'
                self.assertEqual(code, expected_code, output)
                self.assertEqual(warning in ' '.join(output.split()), show_warning, output)
                if expected_code == 0:
                    install.assert_called_once()
                    inventory, key, migrate = install.call_args.args
                    self.assertEqual([a['id'] for a in inventory['apps']], ['video'])
                    self.assertEqual(inventory['inputs'], [])
                    self.assertEqual(key, 'test-key')
                    self.assertFalse(migrate)
                else:
                    install.assert_not_called()

    def test_no_root_update_prefers_stock_tuner_png_over_root_ssh(self):
        from base64 import b64encode
        from unittest.mock import Mock
        from cytv import package
        from cytv.errors import TVCommandError
        from cytv.operations import HELPER, HOME, Installer
        from PIL import Image

        tuner = 'com.webos.app.livetv'
        image = io.BytesIO()
        Image.new('RGB', (130, 130), 'blue').save(image, 'PNG')
        png = b64encode(image.getvalue()).decode()
        truncated = b64encode(image.getvalue()[:-12]).decode()
        missing_pixels = b64encode(image.getvalue()[:33] + image.getvalue()[-12:]).decode()
        fallback = 'data:image/png;base64,' + b64encode(b'test-fallback').decode()
        metadata = {'id': tuner, 'visible': False, 'title': 'Live TV',
                    'largeIcon': 'assets/icon_livetv_130.png', 'icon': 'assets/icon_livetv_80.png'}
        cases = (
            ('root-ssh', [metadata], {'appInfo': metadata}, [png], ('130',), png),
            ('root-ssh', [metadata], metadata, [truncated, png], ('130', '80'), png),
            ('root-ssh', [metadata], {'appInfo': metadata}, [missing_pixels, png], ('130', '80'), png),
            ('root-ssh', [metadata], {'appInfo': metadata}, ['dHJ1bmNhdGVk', TVCommandError(1)], ('130', '80'), None),
            ('root-ssh', [metadata], {'appInfo': {**metadata, 'largeIcon': '../outside.png',
                                                 'icon': '/etc/icon.png'}}, [], (), None),
            ('root-ssh', [metadata], {'appInfo': {**metadata, 'id': 'other'}}, [], (), None),
            ('root-ssh', [metadata], {'returnValue': False}, [], (), None),
            ('root-ssh', [], {}, [], (), None),
            (None, [metadata], {}, [], (), None),
        )
        for connection, installed, reply, reads, sizes, expected in cases:
            with (self.subTest(connection=connection, reply=reply, sizes=sizes),
                  tempfile.TemporaryDirectory() as tmp,
                  patch('cytv.cli.package.verify_payload', return_value={}),
                  patch('cytv.cli.payload_dir', return_value=Path(tmp)),
                  patch.object(Installer, 'version_summary', return_value=[]),
                  patch.object(Installer, 'preflight'),
                  patch.object(Installer, 'select_graphics'),
                  patch.object(Installer, 'installed_apps', return_value=[{'id': HOME}, {'id': HELPER}]),
                  patch.object(Installer, 'install', return_value={}) as install,
                  patch('websockets.sync.client.connect') as connect):
                (Path(tmp) / 'fallback.png').write_bytes(b'test-fallback')
                profile = state.target('192.0.2.10', 'no-root', connection=connection)
                (state.Store(tmp).device_dir(profile) / 'ssap.json').write_text(json.dumps({'key': 'test-key'}))
                connect.return_value.recv.side_effect = list(map(json.dumps, [
                    {'id': 'register_0', 'type': 'registered', 'payload': {'client-key': 'test-key'}},
                    {'id': 'cytv_1', 'payload': {'launchPoints': [{'id': 'video', 'title': 'Video'}]}},
                    {'id': 'cytv_2', 'payload': {'devices': []}},
                    {'id': 'cytv_3', 'payload': {'apps': installed}},
                ]))
                root = Mock()
                root.luna.side_effect = lambda uri, *_args, **_kwargs: (
                    {'returnValue': True, **reply} if uri.endswith('/getAppInfo') else {'returnValue': True}
                )
                root.run.side_effect = reads
                args = ['install', '--host', profile['host'], '--edition', 'no-root',
                        '--data-dir', tmp, '--non-interactive', '--yes', '--language', 'en']
                if connection:
                    args += ['--connection', connection]
                code, output, _ = self.run_cli(args, remote=root)
                self.assertEqual(code, 0, output)
                install.assert_called_once()
                inventory, key, migrate = install.call_args.args
                self.assertEqual((key, migrate), ('test-key', False))
                apps = {app['id']: app['icon'] for app in inventory['apps']}
                self.assertEqual(apps, ({tuner: 'data:image/png;base64,' + expected if expected else fallback}
                                        if installed else {}) | {'video': fallback})
                self.assertEqual(inventory.get('fallbackIcon'), fallback if expected else None)
                path = f'usr/palm/applications/{HOME}/apps.js'
                original = package.ipk(HOME, '1.0.0', {path: b'window.TV_APPS = {apps:[],inputs:[]};'})
                personalized, _ = package.personalize(original, HOME, inventory)
                installed_script = package.data_files(personalized)[path]
                marker = b'window.CYTVPackagedIconFallback = '
                if expected:
                    self.assertIn(marker + json.dumps(fallback).encode() + b';', installed_script)
                    self.assertIn(('data:image/png;base64,' + expected).encode(), installed_script)
                else:
                    self.assertNotIn(marker, installed_script)
                icon_calls = [call for call in root.luna.call_args_list if call.args[0].endswith('/getAppInfo')]
                if connection and installed:
                    self.assertEqual(len(icon_calls), 1)
                    self.assertEqual(icon_calls[0].args, ('com.webos.applicationManager/getAppInfo', {'id': tuner}))
                    self.assertEqual(icon_calls[0].kwargs, {'timeout': 5})
                else:
                    self.assertEqual(icon_calls, [])
                self.assertTrue(all(call.args[0].endswith(('/getAppInfo', '/getSystemInfo'))
                                    for call in root.luna.call_args_list))
                self.assertEqual(root.run.call_count, len(sizes))
                for size, call in zip(sizes, root.run.call_args_list):
                    self.assertIn(f'/usr/palm/applications/{tuner}/assets/icon_livetv_{size}.png', call.args[0])

    def test_root_install_exports_only_measured_storage_failures(self):
        from tests.cytv.test_operations import OperationTests, Remote
        from cytv import storage

        class StorageTV(Remote):
            def channel(self, command, deadline):
                key = 'apps' if '/listApps' in command else 'devices'
                return io.BytesIO(json.dumps({'returnValue': True, key: []}).encode())

            def chunks(self, channel, timeout):
                return [channel.read()]

            def close(self):
                pass

            def run(self, command, data=None, timeout=30):
                if command == '/usr/bin/node' and b'app-inventory.js' in (data or b''):
                    return json.dumps([fixture.inventory['apps'], {'returnValue': True, 'devices': []}, {}])
                if self.full and command == 'LC_ALL=C df -Pk /var/lib':
                    return 'PRIVATE-device 100 99 1 99% /PRIVATE-mount'
                return super().run(command, data, timeout)

        fixture = OperationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.root_bundle()
        (fixture.payload / 'fallback.png').write_bytes(b'fallback')
        for full in (True, False):
            with self.subTest(full=full), patch('cytv.cli.package.verify_payload', return_value=fixture.manifest):
                remote = StorageTV()
                remote.full = full
                directory = fixture.root / str(full)
                output = []
                code = cli.main(['install', '--host', '192.0.2.10', '--edition', 'root', '--yes',
                                 '--non-interactive', '--language', 'en', '--data-dir', str(directory)],
                                connect=lambda *_: remote, write=output.append, payload_root=fixture.payload)
                self.assertEqual(code, 2 if full else 0, '\n'.join(output))
                path, = (directory / 'reports').glob('diagnostic-*.json')
                raw = path.read_text()
                report = json.loads(raw)
                self.assertNotIn('PRIVATE', raw)
                if full:
                    self.assertEqual(report['phase'], 'install-packages')
                    self.assertEqual(report['error_type'], 'TVStorageShortfall')
                    row, = report['storage_shortfalls']
                    required = row['required_bytes']
                    self.assertGreater(required, storage.RESERVE)
                    self.assertEqual(row, dict(location='/var/lib', required_bytes=required,
                                               available_bytes=1024, shortfall_bytes=required - 1024))
                    self.assertIn(storage.SUMMARY.format(location='/var/lib', required=storage.mib(required),
                                  available=storage.mib(1024, False), shortfall=storage.mib(required - 1024)),
                                  ' '.join(' '.join(output).split()))
                    self.assertEqual(report['previous_attempt_failure']['storage_shortfalls'], [row])
                    self.assertFalse(any(path.endswith('.ipk') for path in remote.uploads))
                else:
                    self.assertNotIn('storage_shortfalls', raw)

    def test_installation_failure_is_never_caught_as_inventory_retry(self):
        from cytv.errors import TVNotReady
        class Remote:
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp, \
             patch('cytv.cli.package.verify_payload', return_value={}), \
             patch('cytv.cli.payload_dir', return_value=Path(tmp)), \
             patch('cytv.tv.SSAP') as ssap, patch('cytv.cli.Installer') as installer:
            (Path(tmp)/'fallback.png').write_bytes(b'test-fallback')
            ssap.return_value.__enter__.return_value.inventory.return_value = {'apps': [], 'inputs': []}
            installer.return_value.install.side_effect = TVNotReady()
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp, '--yes'], remote=Remote())
            self.assertEqual(code, 2, output)
            self.assertEqual(ssap.call_count, 1)
            installer.return_value.install.assert_called_once()
            report=json.loads(next(Path(tmp).glob('reports/*.json')).read_text())
            self.assertEqual(report['phase'], 'install-packages')
            self.assertNotIn('Installation has not started', output)

    def test_no_root_listener_is_not_presented_as_proven_unrooted(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--host', '192.0.2.10', '--data-dir', tmp], ['', 'n'],
                inspect=lambda host, port: {'root_ssh': False, 'developer_ssh': True, 'root_port': 22})
            self.assertEqual(code, 0, output)
            self.assertIn('Root access not confirmed', output)
            self.assertIn('Enter = current choice', output)
            self.assertNotIn('recommended', output)
            self.assertIn('Edition: No-root', output)
            self.assertNotIn('TV is not rooted', output)
            self.assertIn('SSH port: 9922', output)
            self.assertFalse(calls)

    def test_invalid_target_and_explicit_edition_never_run_connection_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            def forbidden(*args): raise AssertionError('must not inspect')
            code, output, _ = self.run_cli(['--host', '192.0.2.10', '--port', '99999', '--data-dir', tmp], inspect=forbidden)
            self.assertEqual(code, 2, output)
            self.assertIn('Invalid TV address or port', output)
            code, output, _ = self.run_cli(['--host', '192.0.2.10', '--edition', 'no-root', '--data-dir', tmp], ['n'], inspect=forbidden)
            self.assertEqual(code, 0, output)
            self.assertNotIn('Checking TV connections', output)

    def run_cli(self, argv, answers=(), remote=None, search=lambda: [], inspect=lambda host, port: {}):
        output, iterator = io.StringIO(), iter(answers)
        calls = []
        def connect(*args):
            calls.append(args)
            if remote is None:
                raise AssertionError('must not connect')
            return remote
        # Existing scenarios keep their settings; dedicated setup tests exercise opt-in.
        def ask(prompt):
            from cytv.i18n import translate
            return 'n' if any(translate(text) in prompt for text in ('Customize Clean Your TV?', 'Apply optional Debloat settings?')) else next(iterator)
        code = cli.main(argv, ask=ask, write=lambda message: output.write(str(message) + '\n'), connect=connect, search=search, inspect=inspect)
        return code, output.getvalue(), calls

    def test_help_and_version_need_no_payload_or_dependencies(self):
        code, output, calls = self.run_cli(['--version'])
        self.assertEqual(code, 0)
        self.assertRegex(output, r'cytv \d+\.\d+\.\d+')
        self.assertFalse(calls)

    def test_wizard_cancel_stops_before_connecting_or_creating_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['--data-dir', tmp], ['192.0.2.10', '1', 'n'])
            self.assertEqual(code, 0)
            self.assertIn('Cancelled', output)
            self.assertFalse(calls)
            self.assertEqual(state.Store(tmp).profiles(), [])

    def test_missing_target_in_noninteractive_input_fails_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output, calls = self.run_cli(['status', '--non-interactive', '--data-dir', tmp])
        self.assertEqual(code, 2)
        self.assertIn('--host', output)
        self.assertFalse(calls)

    def test_saved_profile_is_reused_for_read_only_status(self):
        class Remote:
            def run(self, command):
                return 'CYTV_HELPER_IDLE'
            def luna(self, *args, **kwargs):
                return {'returnValue': True, 'apps': [{'id': 'com.gathin.tvhome', 'version': '1.2.2'}]}
            def close(self):
                self.closed = True
        with tempfile.TemporaryDirectory() as tmp:
            store = state.Store(tmp)
            store.save(state.target('192.0.2.10', 'no-root'))
            remote = Remote()
            code, output, calls = self.run_cli(['status', '--data-dir', tmp], remote=remote)
            self.assertEqual(code, 0)
            self.assertIn('1.2.2', output)
            self.assertEqual(calls[0][0]['port'], 9922)
            self.assertTrue(remote.closed)

    def test_unknown_error_never_prints_secrets_or_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = []
            def bad(*args):
                raise RuntimeError('private-password-123')
            code = cli.main(['status', '--host', 'tv.local', '--edition', 'root', '--data-dir', tmp],
                            ask=lambda _: '', write=output.append, connect=bad)
            self.assertEqual(code, 1)
            self.assertNotIn('private-password-123', '\n'.join(output))
            self.assertNotIn('Traceback', '\n'.join(output))


if __name__ == '__main__':
    unittest.main()
