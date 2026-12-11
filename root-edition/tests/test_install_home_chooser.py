"""Home Chooser mode (#997) in the Homebrew TV install driver: never enables Change Home."""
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

import test_install_driver  # shared fixtures; importing TestCase classes would rerun them
from test_install_driver import Device


class ChooserDevice(Device):
    def __init__(self, fail=None):
        super().__init__(fail)
        self.recorded = []

    def record_external_home(self, payload):
        self.call('external-home')
        self.recorded.append(payload)
        return 'home-chooser'

    def prepare_setup_activation(self, identifier, payload):
        raise AssertionError('Home Chooser mode never prepares activation')


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name).resolve() / 'state', uid=os.getuid())
        self.owner = Ownership(self.store)
        self.identifier = 'a' * 32

    def driver(self, device, home_manager='home-chooser'):
        submission = dict(operation=self.identifier, stage='submitted', action='install', candidate_sha256='b' * 64)
        if home_manager:
            submission['home_manager'] = home_manager
        self.store.write('submission-' + self.identifier, submission)
        return install_driver.Coordinator(device, self.owner, read=lambda path: None)

    def test_install_records_mode_after_completion_without_activation(self):
        device = ChooserDevice()
        record = self.driver(device).install(self.identifier, '/verified', prepare_supervisor=True,
                                             activate_after_install=True)
        self.assertEqual(record['state'], 'complete')
        self.assertEqual(record['external_home'], 'home-chooser')
        self.assertEqual(device.calls[-2:], ['readback', 'external-home'])
        self.assertEqual(device.recorded, ['/verified'])
        stored = self.store.read('request-' + self.identifier)
        self.assertEqual(stored['home_manager'], 'home-chooser')
        self.assertNotIn('tv_activation', stored)

    def test_plain_install_never_records_mode(self):
        device = ChooserDevice()
        record = self.driver(device, home_manager=None).install(self.identifier, '/verified')
        self.assertNotIn('external_home', record)
        self.assertNotIn('external-home', device.calls)

    def test_failed_install_never_records_mode(self):
        device = ChooserDevice(fail='deploy')
        record = self.driver(device).install(self.identifier, '/verified')
        self.assertEqual(record['state'], 'recovery_required')
        self.assertNotIn('external-home', device.calls)

    def test_record_failure_keeps_installation_and_reports_unconfirmed(self):
        device = ChooserDevice(fail='external-home')
        record = self.driver(device).install(self.identifier, '/verified')
        self.assertEqual(record['state'], 'complete')
        self.assertEqual(record['external_home'], 'unconfirmed')

    def test_public_result_is_bounded_for_home_chooser_records(self):
        record = dict(operation=self.identifier, state='pending', home_manager='home-chooser',
                      staging={'x': 'y'}, root_static={'x': 'y'})
        public = install_driver.setup_public_result(record)
        self.assertEqual(public['home_manager'], 'home-chooser')
        self.assertNotIn('staging', public)
        self.assertNotIn('root_static', public)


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
        base = Path(self.tmp.name)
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
            self.assertEqual(device.record_external_home('/payload'), 'home-chooser')
        self.assertEqual(command.call_args.args[0][-2:], ['external-home', 'home-chooser'])
        self.assertNotIn('enable', command.call_args.args[0])
        with patch.object(deploy, 'command', return_value={'returnValue': True, 'result': {}}), \
             patch.object(deploy, 'python_command', return_value='/python'), \
             self.assertRaisesRegex(ValueError, 'external_home_unconfirmed'):
            device.record_external_home('/payload')


if __name__ == '__main__':
    unittest.main()
