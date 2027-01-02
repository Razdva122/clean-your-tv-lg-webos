"""Home Chooser mode (#997) in the Homebrew TV install driver: never enables Change Home."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from updater.store import Store
from installation import Ownership
import install_device
import install_driver

import test_external_home  # real runtime recorder and status fixtures
import test_install_driver  # shared fixtures; importing TestCase classes would rerun them
from test_install_driver import Device


class ChooserDevice(Device):
    def __init__(self, fail=None):
        super().__init__(fail)
        self.recorded = []

    def record_external_home(self, payload, identifier):
        # Like require_selected_runtime: the staged runtime binding must still exist.
        staged = Path(payload) / 'root/bundle.json'
        self.recorded.append(staged.is_file())
        # The runtime binds the record to the requesting operation (#997).
        self.operations = getattr(self, 'operations', []) + [identifier]
        self.call('external-home')
        if not staged.is_file():
            raise ValueError('staged runtime binding was retired')
        return 'home-chooser'

    # Ordinary final-readback continuation.
    def verify_resume(self, payload, submission):
        return dict(migrate=False, prepare_supervisor=False)

    def continuation_quiescent(self, payload):
        self.call('quiescent')

    def continuation_ready(self, record, submission, store):
        return True

    def prepare_setup_activation(self, identifier, payload):
        raise AssertionError('Home Chooser mode never prepares activation')


class CoordinatorCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name).resolve() / 'state', uid=os.getuid())
        self.owner = Ownership(self.store)
        self.identifier = 'a' * 32

    def driver(self, device, home_manager='home-chooser'):
        # A populated staging inventory, as written by submit(): cleanup retires it.
        data = b'{"files": {}}'
        self.snapshot = Path(self.store.root) / ('request-' + self.identifier)
        (self.snapshot / 'root').mkdir(parents=True, mode=0o700)
        os.chmod(self.snapshot, 0o700)
        (self.snapshot / 'root/bundle.json').write_bytes(data)
        submission = dict(operation=self.identifier, stage='submitted', action='install', candidate_sha256='b' * 64,
                          staging={'root/bundle.json': hashlib.sha256(data).hexdigest()})
        if home_manager:
            submission['home_manager'] = home_manager
        self.store.write('submission-' + self.identifier, submission)
        return install_driver.Coordinator(device, self.owner, read=lambda path: None)


class CoordinatorTests(CoordinatorCase):
    def test_install_records_mode_before_completion_and_cleanup(self):
        device = ChooserDevice()
        record = self.driver(device).install(self.identifier, str(self.snapshot), prepare_supervisor=True,
                                             activate_after_install=True)
        self.assertEqual(record['state'], 'complete')
        self.assertEqual(record['result']['external_home'], 'home-chooser')
        self.assertEqual(device.calls[-2:], ['readback', 'external-home'])
        # Recorded while the staged payload existed; cleanup retired it afterwards.
        self.assertEqual(device.recorded, [True])
        self.assertEqual(device.operations, [self.identifier])
        self.assertFalse((self.snapshot / 'root/bundle.json').exists())
        self.assertTrue(self.owner.status()['terminal'])
        stored = self.store.read('request-' + self.identifier)
        self.assertEqual(stored['home_manager'], 'home-chooser')
        self.assertEqual(stored['result']['external_home'], 'home-chooser')
        self.assertNotIn('tv_activation', stored)

    def test_interrupted_recording_keeps_staging_and_resumes(self):
        device = ChooserDevice(fail='external-home')
        driver = self.driver(device)
        record = driver.install(self.identifier, str(self.snapshot))
        # Completion depends on the durable mode readback.
        self.assertEqual(record['state'], 'recovery_required')
        self.assertEqual(record['stage'], 'readback')
        self.assertFalse(self.owner.status()['terminal'])
        self.assertTrue((self.snapshot / 'root/bundle.json').is_file())
        device.fail = None
        with patch('install_driver.reviewed_candidate', return_value='b' * 64), \
                patch('install_driver._verified_payload', return_value={}):
            resumed = driver.resume(self.identifier, str(self.snapshot), final_readback_only=True)
        self.assertEqual(resumed['state'], 'complete')
        self.assertEqual(resumed['result']['external_home'], 'home-chooser')
        self.assertEqual(device.recorded, [True, True])
        self.assertTrue(self.owner.status()['terminal'])
        self.assertFalse((self.snapshot / 'root/bundle.json').exists())

    def test_plain_install_never_records_mode(self):
        device = ChooserDevice()
        record = self.driver(device, home_manager=None).install(self.identifier, str(self.snapshot))
        self.assertNotIn('external_home', record['result'])
        self.assertNotIn('external-home', device.calls)

    def test_failed_install_never_records_mode(self):
        device = ChooserDevice(fail='deploy')
        record = self.driver(device).install(self.identifier, str(self.snapshot))
        self.assertEqual(record['state'], 'recovery_required')
        self.assertNotIn('external-home', device.calls)

    def test_public_result_is_bounded_for_home_chooser_records(self):
        record = dict(operation=self.identifier, state='pending', home_manager='home-chooser',
                      staging={'x': 'y'}, root_static={'x': 'y'})
        public = install_driver.setup_public_result(record)
        self.assertEqual(public['home_manager'], 'home-chooser')
        self.assertNotIn('staging', public)
        self.assertNotIn('root_static', public)


class RuntimeDevice(ChooserDevice):
    """Coordinator fixture whose recorder is the real runtime command (#997)."""
    def __init__(self, cli):
        super().__init__()
        self.cli = cli

    def record_external_home(self, payload, identifier):
        super().record_external_home(payload, identifier)
        return self.cli.main('external-home', 'home-chooser', identifier)['external_home']

    def resume_install(self, payload, options, stage, checkpoint):
        checkpoint('readback')
        return self.readback()


class RuntimeRecordingTests(CoordinatorCase):
    """The coordinator's records must satisfy the runtime's operation check."""
    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name).resolve()
        # The runtime reads the lease and request beside its own state directory.
        self.store = Store(base / 'clean-your-tv-installation', uid=os.getuid())
        self.owner = Ownership(self.store)
        self.root = base / 'clean-your-tv-root'
        self.root.mkdir(mode=0o700)
        self.cli = test_external_home.load_cli()
        for target, name, value in ((self.cli.d, 'STATE', self.root), (self.cli.d, 'EXPECTED_UID', os.getuid())):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(self.cli.os, 'geteuid', return_value=0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def resume(self, driver, final):
        with patch('install_driver.reviewed_candidate', return_value='b' * 64), \
                patch('install_driver._verified_payload', return_value={}):
            return driver.resume(self.identifier, str(self.snapshot), final_readback_only=final)

    def check_recovery(self, final, failures):
        driver = self.driver(RuntimeDevice(self.cli))
        status = [OSError('bus unavailable')] * failures + [dict(test_external_home.NEVER)]
        with patch.object(self.cli, 'execute', side_effect=status) as execute:
            record = driver.install(self.identifier, str(self.snapshot))
            lease = self.owner.status()['id']
            for _ in range(failures - 1):
                self.assertEqual((record['stage'], record['state']), ('readback', 'recovery_required'))
                record = self.resume(driver, final)
            self.assertEqual((record['stage'], record['state']), ('readback', 'recovery_required'))
            self.assertFalse(self.owner.status()['terminal'])
            self.assertIsNone(self.cli.external_home_read())
            record = self.resume(driver, final)
            # Every attempt reached the runtime's status read: none was refused as a foreign request.
            self.assertEqual(execute.call_count, failures + 1)
        self.assertEqual((record['stage'], record['state']), ('complete', 'complete'))
        self.assertEqual(record['result']['external_home'], 'home-chooser')
        self.assertEqual(self.cli.external_home_read(), 'home-chooser')
        self.assertEqual(record['lease'], lease)
        self.assertEqual((self.owner.status()['id'], self.owner.status()['terminal']), (lease, True))

    def test_final_readback_finishes_after_one_transient_failure(self):
        self.check_recovery(final=True, failures=1)

    def test_final_readback_finishes_after_repeated_transient_failures(self):
        self.check_recovery(final=True, failures=3)

    def test_ordinary_continuation_finishes_after_a_transient_failure(self):
        self.check_recovery(final=False, failures=2)

    def test_final_readback_of_a_standard_install_is_not_reopened(self):
        device = ChooserDevice(fail='readback')
        driver = self.driver(device, home_manager=None)
        self.assertEqual(driver.install(self.identifier, str(self.snapshot))['state'], 'recovery_required')
        device.fail = None
        written = []
        write = self.store.write
        with patch.object(self.store, 'write', side_effect=lambda name, value: (
                written.append((name, value.get('state'))), write(name, value))[1]):
            self.assertEqual(self.resume(driver, True)['state'], 'complete')
        self.assertEqual([state for name, state in written if name.startswith('request-')], ['complete'])


class SubmissionTests(unittest.TestCase):
    fixture = test_install_driver.WorkerDurabilityTests.submission_fixture

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_rejects_activation_removal_or_unreviewed_requests(self):
        for kwargs in (dict(candidate='b' * 64, activate_after_install=True),
                       dict(candidate='b' * 64, action='remove'),
                       dict(candidate=None), dict(candidate='b' * 64, home_chooser='yes')):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, 'invalid_home_chooser_request'):
                install_driver.submit('a' * 32, '/payload', home_chooser=kwargs.pop('home_chooser', True), **kwargs)

    def test_chooser_home_does_not_capture_private_root_inventory(self):
        import deploy
        root_package = Mock()
        _, payload, _, _ = self.fixture()
        (payload/'root/bundle.json').write_text('{"package":"home.ipk"}')
        (payload/'root/home.ipk').write_bytes(b'ipk')
        entry = 'usr/palm/applications/com.cleanyourtv.root.preview/chooser-catalog.js'
        with patch.dict(sys.modules, {'root_package': root_package}), \
             patch.object(root_package, 'data_files', return_value={entry:b'api'}), \
             patch.object(install_device, 'safe_bytes', side_effect=Path.read_bytes), \
             patch('subprocess.run', side_effect=AssertionError('private inventory')), \
             patch.object(deploy, 'install', return_value='installed'):
            device = install_device.LocalDevice()
            self.assertEqual(device.deploy(payload, {'migrate':False}), 'installed')

    def test_native_overlay_refuses_chooser_submission(self):
        _, payload, inventories, owner = self.fixture()
        entry = 'usr/palm/applications/com.cleanyourtv.root.preview/overlay-companion/manifest.json'
        with patch('install_driver._verified_payload', return_value=inventories), \
             patch('install_driver.root_review_binding', return_value={'code': {entry: 'a'*64}}), \
             patch.object(install_device.LocalDevice, 'preflight') as preflight:
            candidate = install_driver.reviewed_candidate(payload, inventories, None)
            with self.assertRaisesRegex(ValueError, 'native_home_required'):
                install_driver.submit('b'*32, payload, candidate=candidate, home_chooser=True, ownership=owner)
            preflight.assert_not_called()

    def test_chooser_package_refuses_local_routing_before_submission(self):
        _, payload, inventories, owner = self.fixture()
        entry = 'usr/palm/applications/com.cleanyourtv.root.preview/chooser-catalog.js'
        with patch('install_driver._verified_payload', return_value=inventories), \
             patch('install_driver.root_review_binding', return_value={'code': {entry: 'a'*64}}), \
             patch.object(install_device.LocalDevice, 'preflight') as preflight:
            with self.assertRaisesRegex(ValueError, 'home_chooser_required'):
                install_driver.submit('b'*32, payload, ownership=owner)
            preflight.assert_not_called()

    def test_chooser_installed_after_review_prevents_activation_approval(self):
        import deploy
        from installation import TV_APPROVAL
        _, payload, inventories, owner = self.fixture()
        candidate = install_driver.reviewed_candidate(payload, inventories, 'absent')
        with patch('install_driver._verified_payload', return_value=inventories), \
             patch('install_driver.root_review_binding', return_value={'identity': {}, 'code': {}}), \
             patch.object(deploy, 'homebrew_migration', return_value=(None, 'absent')), \
             patch.object(install_device.LocalDevice, 'preflight'), \
             patch.object(install_device.LocalDevice, 'home_chooser_state', return_value=dict(
                 installed=True, launcher_active=False, external_home=False)), \
             patch('subprocess.Popen') as spawn:
            with self.assertRaisesRegex(ValueError, 'home_chooser'):
                install_driver.submit('b' * 32, payload, candidate=candidate, ownership=owner,
                                      homebrew_setup=True, activate_after_install=True)
            self.assertIsNone(owner.store.read(TV_APPROVAL))
            self.assertIsNone(owner.store.read('submission-' + 'b' * 32))
            spawn.assert_not_called()
            with self.assertRaisesRegex(TypeError, 'cytv_home'):
                install_driver.submit('c' * 32, payload, candidate=candidate, ownership=owner,
                                      homebrew_setup=True, activate_after_install=True, cytv_home=True)
            self.assertIsNone(owner.store.read('submission-' + 'c' * 32))
            spawn.assert_not_called()

    def test_submission_checks_lg_home_and_binds_mode(self):
        _, payload, inventories, owner = self.fixture()
        candidate = install_driver.candidate_digest(payload, inventories)
        with patch('install_driver._verified_payload', return_value=inventories), \
             patch('install_driver.root_review_binding', return_value={'identity': {}, 'code': {}}), \
             patch.object(install_device.LocalDevice, 'preflight'), \
             patch.object(install_device.LocalDevice, 'require_lg_home_selected') as selected, \
             patch('subprocess.Popen') as spawn:
            record = install_driver.submit('a' * 32, payload, candidate=candidate, ownership=owner, home_chooser=True)
            selected.assert_called_once_with()
            self.assertEqual(record['home_manager'], 'home-chooser')
            self.assertNotIn('tv_activation', record)
            self.assertNotIn('--activate-after-install', spawn.call_args.args[0])
            selected.side_effect = ValueError('home_chooser_launcher_active')
            with self.assertRaisesRegex(ValueError, 'home_chooser_launcher_active'):
                install_driver.submit('c' * 32, payload, candidate=candidate, ownership=owner, home_chooser=True)
            self.assertIsNone(owner.store.read('submission-' + 'c' * 32))
            self.assertEqual(spawn.call_count, 1)


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.app, self.choice, self.root = base / 'app', base / 'choice', base / 'root'
        (base / 'proc/self').mkdir(parents=True)
        self.mountinfo = base / 'proc/self/mountinfo'
        self.mountinfo.write_bytes(b'22 1 0:1 / / rw - ext4 /dev/root rw\n')
        self.root.mkdir()
        for name, value in (('HOME_CHOOSER_APP', str(self.app)), ('HOME_CHOOSER_CHOICE', str(self.choice)),
                            ('PROC', base / 'proc'), ('ROOT', self.root)):
            patcher = patch.object(install_device, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_state_reads_installation_choice_gate_and_record(self):
        device = install_device.LocalDevice
        self.assertEqual(device.home_chooser_state(),
                         dict(installed=False, launcher_active=False, external_home=False))
        self.app.mkdir()
        self.assertEqual(device.home_chooser_state()['installed'], True)
        self.mountinfo.write_bytes(b'40 22 0:5 /x /usr/bin/com.webos.app.home rw - tmpfs t rw\n')
        self.assertTrue(device.home_chooser_state()['launcher_active'])
        self.mountinfo.write_bytes(b'')
        self.choice.write_text('com.example.launcher')
        self.assertTrue(device.home_chooser_state()['launcher_active'])
        (self.root / 'external-home.json').write_text('{}')
        self.assertTrue(device.home_chooser_state()['external_home'])

    def test_choice_reports_only_whether_root_is_selected(self):
        observe = install_device.LocalDevice.home_chooser_state
        self.app.mkdir()
        for value, expected in ((install_device.APP + '\n', True), ('other.launcher', False),
                                ('', None), ('a' * 4097, None), ('invalid id', None)):
            self.choice.write_text(value)
            state = observe()
            self.assertTrue(state['launcher_active'])
            self.assertIs(state.get('root_selected'), expected)
            self.assertNotIn('other.launcher', str(state))
        self.choice.unlink()
        self.choice.symlink_to(self.mountinfo)
        self.assertIsNone(observe().get('cytv_selected'))
        self.choice.unlink()
        self.mountinfo.write_bytes(b'40 22 0:5 /x /usr/bin/com.webos.app.home rw - tmpfs t rw\n')
        self.assertIsNone(observe().get('cytv_selected'))

    def test_old_local_choice_never_overrides_an_installed_chooser(self):
        device = install_device.LocalDevice()
        self.app.mkdir()
        (self.root/'homebrew-setup.json').write_text('{"schema":1,"manager":"cytv"}\n')
        with self.assertRaisesRegex(ValueError, 'home_chooser'):
            device.require_local_home_control()
        device.inspect = lambda: {'state': 'installed'}
        device.validate_root_driver = Mock()
        with patch('deploy.runtime') as runtime:
            with self.assertRaisesRegex(ValueError, 'home_chooser'):
                device.activate()
            runtime.assert_not_called()

    def test_chooser_appears_before_setup_dispatch_or_manual_activation(self):
        import deploy
        device = install_device.LocalDevice()
        device.inspect = lambda: {'state': 'installed'}
        device.require_selected_runtime = Mock()
        device.validate_root_driver = Mock()
        with patch.object(deploy, 'python_command', return_value='/python'), \
             patch.object(deploy, 'command') as command, patch.object(deploy, 'runtime') as runtime:
            run = device.prepare_setup_activation('a' * 32, '/payload')
            self.app.mkdir()
            for activate in (run, device.activate):
                with self.assertRaisesRegex(ValueError, 'home_chooser'):
                    activate()
            command.assert_not_called()
            runtime.assert_not_called()
            self.app.rmdir()
            device.activate()
            runtime.assert_called_once_with('enable')

    def test_unverified_chooser_or_residual_ownership_cannot_activate(self):
        import deploy
        device = install_device.LocalDevice()
        device.inspect = lambda: {'state': 'installed'}
        device.validate_root_driver = Mock()
        with patch.object(deploy, 'runtime') as runtime:
            for marker in (self.choice, self.root / 'external-home.json'):
                marker.touch()
                with self.assertRaisesRegex(ValueError, 'home_chooser'):
                    device.activate()
                marker.unlink()
            self.mountinfo.unlink()
            with self.assertRaisesRegex(ValueError, 'home_chooser'):
                device.activate()
            runtime.assert_not_called()

    def test_empty_or_malformed_mount_table_is_not_evidence_of_stock_home(self):
        device = install_device.LocalDevice()
        for contents in (b'', b'incomplete line\n'):
            with self.subTest(contents=contents):
                self.mountinfo.write_bytes(contents)
                with self.assertRaisesRegex(ValueError, 'home_chooser'):
                    device.require_local_home_control()

    def test_unexpected_app_path_cannot_authorize_either_mode(self):
        device = install_device.LocalDevice()
        self.app.touch()
        with self.assertRaisesRegex(ValueError, 'home_chooser'):
            device.require_local_home_control()
        with self.assertRaisesRegex(ValueError, 'home_chooser'):
            device.require_lg_home_selected()

    def test_lg_home_requirement_fails_closed(self):
        device = install_device.LocalDevice.__new__(install_device.LocalDevice)
        with self.assertRaisesRegex(ValueError, 'home_chooser_missing'):
            device.require_lg_home_selected()
        self.app.mkdir()
        device.require_lg_home_selected()
        self.choice.write_text('com.example.launcher')
        with self.assertRaisesRegex(ValueError, 'home_chooser_launcher_active'):
            device.require_lg_home_selected()
        self.choice.unlink()
        self.mountinfo.unlink()
        with self.assertRaisesRegex(ValueError, 'home_chooser_launcher_active'):
            device.require_lg_home_selected()

    def test_record_calls_only_the_external_home_runtime_mode(self):
        import deploy
        device = install_device.LocalDevice.__new__(install_device.LocalDevice)
        device.require_selected_runtime = Mock()
        device.validate_root_driver = Mock()
        with patch.object(deploy, 'command', return_value={'returnValue': True,
                          'result': {'external_home': 'home-chooser', 'changed': True}}) as command, \
             patch.object(deploy, 'python_command', return_value='/python'):
            command.side_effect = [
                {'returnValue': True, 'result': {'external_home': 'home-chooser', 'changed': True}},
                {'returnValue': True, 'result': {'external_home': 'home-chooser', 'intent': None,
                                                 'persistent_enable_available': False}}]
            self.assertEqual(device.record_external_home('/payload', 'a' * 32), 'home-chooser')
        device.require_selected_runtime.assert_called_once_with('/payload')
        self.assertEqual(command.call_args_list[0].args[0][-3:], ['external-home', 'home-chooser', 'a' * 32])
        self.assertEqual(command.call_args_list[1].args[0][-1], 'status')
        self.assertFalse(any('enable' in call.args[0] for call in command.call_args_list))
        for status in ({}, {'external_home': 'home-chooser'},
                       {'external_home': 'home-chooser', 'persistent_enable_available': False,
                        'intent': {'enabled': True}}):
            with self.subTest(status=status), patch.object(deploy, 'command', side_effect=[
                    {'result': {'external_home': 'home-chooser'}}, {'result': status}]), \
                    patch.object(deploy, 'python_command', return_value='/python'), \
                    self.assertRaisesRegex(ValueError, 'external_home_readback_unconfirmed'):
                device.record_external_home('/payload', 'a' * 32)
        with patch.object(deploy, 'command', return_value={'returnValue': True, 'result': {}}), \
             patch.object(deploy, 'python_command', return_value='/python'), \
             self.assertRaisesRegex(ValueError, 'external_home_unconfirmed'):
            device.record_external_home('/payload', 'a' * 32)


if __name__ == '__main__':
    unittest.main()
