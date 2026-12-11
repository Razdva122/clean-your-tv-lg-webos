"""Home Chooser mode (#997): Change Home can never be switched on."""
from pathlib import Path
import importlib.util
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'runtime'))
import update_guard

STOCK = {'sam_home': 'com.webos.app.home',
         'profiles': {'defaultApps': {'categories': {'home': 'com.webos.app.home'}},
                      'idleApp': {'appId': 'com.webos.app.home'}}}
OFF = {'intent': {'phase': 'disabled', 'enabled': False}, 'recovery': {'integrity_verified': True},
       'journal_exists': True, 'guardian_active': False, 'effective': STOCK}
NEVER = {'intent': None, 'recovery': {'integrity_verified': True}, 'journal_exists': False, 'effective': STOCK}
C1_NATIVE = {'backend': 'c1-native-gate', 'profiles': None, 'stock_verified': True, 'mounted': False,
             'healthy': False, 'guardian_pid': 0, 'state': 'stock'}
C1_OFF = {'backend': 'c1-native-gate', 'intent': {'phase': 'disabled', 'enabled': False},
          'recovery': {'integrity_verified': True}, 'effective': C1_NATIVE}
ROUTING_MODES = ('enable', 'setup-enable', 'intent-trial', 'confirm', 'trial', 'emergency-trial')


def load_cli():
    source = Path(__file__).resolve().parents[1]/'runtime/cli.py'
    spec = importlib.util.spec_from_file_location('external_home_cli', source)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    return cli


class ExternalHomeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        os.chmod(self.root, 0o700)
        self.cli = load_cli()
        self.patches = [patch.object(self.cli.d, 'STATE', self.root),
                        patch.object(self.cli.d, 'EXPECTED_UID', os.getuid()),
                        patch.object(self.cli.os, 'geteuid', return_value=0)]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    @property
    def record_path(self):
        return self.root/self.cli.EXTERNAL_HOME


class ExternalHomeRecordTests(ExternalHomeCase):
    def test_absent_record_allows_change_home(self):
        self.assertIsNone(self.cli.external_home_read())
        self.cli.external_home_refuse('enable')
        self.assertEqual(self.cli.external_home_annotate({'intent': None}), {'intent': None})

    def test_record_is_private_exact_and_idempotent(self):
        self.assertEqual(self.cli.external_home_record('home-chooser', OFF),
                         {'external_home': 'home-chooser', 'changed': True})
        self.assertEqual(stat.S_IMODE(self.record_path.stat().st_mode), 0o600)
        self.assertEqual(json.loads(self.record_path.read_text()), {'schema': 1, 'manager': 'home-chooser'})
        self.assertEqual(self.cli.external_home_read(), 'home-chooser')
        # A retried installer step needs no Change Home evidence again.
        self.assertEqual(self.cli.external_home_record('home-chooser', None),
                         {'external_home': 'home-chooser', 'changed': False})
        self.assertEqual([p.name for p in self.root.iterdir()], [self.cli.EXTERNAL_HOME])

    def test_record_requires_verified_off_state(self):
        for status in (
                {'intent': {'phase': 'active', 'enabled': True}, 'recovery': {'integrity_verified': True}},
                {'intent': {'phase': 'trial', 'enabled': False}, 'recovery': {'integrity_verified': True}},
                {'intent': {'phase': 'recovering', 'enabled': False}, 'recovery': {'integrity_verified': True}},
                {'intent': {'phase': 'disabled', 'enabled': False}, 'recovery': {'integrity_verified': False}},
                {'intent': None},
                dict(OFF, recovery={'integrity_verified': False}),
                # A legacy bounded trial: pending journal and live guardian while the intent is None.
                dict(NEVER, journal_exists=True, guardian_active=True),
                dict(NEVER, journal_exists=True),
                dict(OFF, guardian_active=True),
                dict(OFF, effective=dict(STOCK, sam_home='com.cleanyourtv.root.preview')),
                dict(NEVER, effective=dict(STOCK, profiles={'defaultApps': {'categories': {'home': 'x'}},
                                                            'idleApp': {'appId': 'com.webos.app.home'}})),
                dict(C1_OFF, effective=dict(C1_NATIVE, stock_verified=False)),
                dict(C1_OFF, effective=dict(C1_NATIVE, guardian_pid=7)),
                dict(C1_OFF, intent={'phase': 'recovering', 'enabled': False}),
                None):
            with self.subTest(status=status):
                with self.assertRaises(ValueError):
                    self.cli.external_home_record('home-chooser', status)
                self.assertFalse(self.record_path.exists())
        for status in (OFF, NEVER, C1_OFF):
            with self.subTest(off=status):
                self.assertTrue(self.cli.external_home_routing_off(status))

    def test_unknown_manager_is_rejected(self):
        with self.assertRaises(ValueError):
            self.cli.external_home_record('luma', OFF)
        self.assertFalse(self.record_path.exists())

    def test_every_routing_mode_is_refused(self):
        self.cli.external_home_record('home-chooser', OFF)
        for mode in ROUTING_MODES:
            with self.subTest(mode=mode), self.assertRaisesRegex(self.cli.ExternalHomeLocked, 'Home Chooser'):
                self.cli.external_home_refuse(mode)
        for mode in ('boot', 'restore', 'status'):
            self.cli.external_home_refuse(mode)

    def test_damaged_record_fails_closed(self):
        for raw in ('{}', '{"schema":1,"manager":"other"}', '{"schema":2,"manager":"home-chooser"}',
                    '{"schema":1,"manager":"home-chooser","extra":1}', 'not json'):
            with self.subTest(raw=raw):
                self.record_path.write_text(raw)
                with self.assertRaises(self.cli.ExternalHomeLocked):
                    self.cli.external_home_refuse('enable')
                self.assertEqual(self.cli.external_home_annotate({})['external_home'], 'invalid')
        self.record_path.unlink()
        self.record_path.symlink_to('/etc/hosts')
        with self.assertRaises(self.cli.ExternalHomeLocked):
            self.cli.external_home_refuse('enable')

    def test_status_annotation_disables_persistent_enable(self):
        self.cli.external_home_record('home-chooser', OFF)
        result = self.cli.external_home_annotate(dict(OFF, persistent_enable_available=True))
        self.assertEqual(result['external_home'], 'home-chooser')
        self.assertIs(result['persistent_enable_available'], False)


class ExternalHomeCliTests(ExternalHomeCase):
    def setUp(self):
        super().setUp()
        with update_guard.control(self.root, os.getuid()):
            pass

    def test_cli_records_mode_under_control_and_reports_status(self):
        with patch.object(self.cli, '_status', return_value=dict(OFF)) as status, \
                patch.object(self.cli, 'gate_backend', return_value=None):
            self.assertEqual(self.cli.main('external-home', 'home-chooser'),
                             {'external_home': 'home-chooser', 'changed': True})
            self.assertEqual(self.cli.main('status')['external_home'], 'home-chooser')
        self.assertEqual(status.call_count, 2)

    def test_cli_record_waits_for_update_reservation(self):
        update_guard.reserve('a'*32, self.root, os.getuid())
        with patch.object(self.cli, 'execute') as execute, self.assertRaises(RuntimeError):
            self.cli.main('external-home', 'home-chooser')
        execute.assert_not_called()
        self.assertFalse(self.record_path.exists())

    def write_lease(self, stage, terminal=False, owner='product'):
        state = self.root.parent/'clean-your-tv-installation'
        state.mkdir(mode=0o700, exist_ok=True)
        (state/'operation.json').write_text(json.dumps(dict(
            schema=1, id='b'*32, owner=owner, journal='product-' + 'c'*32 + '.json',
            stage=stage, terminal=terminal)))
        os.chmod(state/'operation.json', 0o600)
        self.addCleanup(lambda: (state/'operation.json').unlink(missing_ok=True))

    def test_cli_records_inside_the_setup_lease_at_final_readback(self):
        self.write_lease('readback')
        with patch.object(self.cli, '_status', return_value=dict(NEVER)), \
                patch.object(self.cli, 'gate_backend', return_value=None):
            self.assertEqual(self.cli.main('external-home', 'home-chooser'),
                             {'external_home': 'home-chooser', 'changed': True})
        self.assertEqual(self.cli.external_home_read(), 'home-chooser')

    def test_cli_refuses_other_product_operations(self):
        for stage, terminal, owner in (('root-deploy', False, 'product'), ('readback', False, 'clean-removal')):
            with self.subTest(stage=stage, owner=owner):
                self.write_lease(stage, terminal, owner)
                with patch.object(self.cli, 'execute') as execute, self.assertRaises(ValueError):
                    self.cli.main('external-home', 'home-chooser')
                execute.assert_not_called()
                self.assertFalse(self.record_path.exists())

    def test_cli_rejects_unknown_manager_before_any_read(self):
        with patch.object(self.cli, 'execute') as execute:
            for manager in (None, 'luma', ''):
                with self.subTest(manager=manager), self.assertRaises(ValueError):
                    self.cli.main('external-home', manager)
        execute.assert_not_called()

    def test_cli_refuses_routing_modes_before_execution(self):
        self.cli.external_home_record('home-chooser', OFF)
        with patch.object(self.cli, 'execute') as execute, patch.object(self.cli, 'setup_enable') as setup:
            for mode in ROUTING_MODES:
                with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'Home Chooser'):
                    self.cli.main(mode, 'a'*32 if mode == 'setup-enable' else None)
        execute.assert_not_called()
        setup.assert_not_called()

    def test_boot_recovery_still_runs_in_home_chooser_mode(self):
        self.cli.external_home_record('home-chooser', OFF)
        with patch.object(self.cli, 'execute', return_value='stock') as execute:
            self.assertEqual(self.cli.main('boot'), 'stock')
        execute.assert_called_once_with('boot', None)

    def test_native_gate_external_launcher_is_not_a_recovery_state(self):
        self.cli.external_home_record('home-chooser', OFF)
        mountinfo = self.root/'mountinfo'
        mountinfo.write_text('36 25 0:5 /tmp/hc-gate /usr/bin/com.webos.app.home rw - tmpfs tmpfs rw\n')
        external = dict(C1_OFF, intent={'phase': 'recovering', 'enabled': False},
                        effective=dict(C1_NATIVE, stock_verified=False, state='blocked'))
        gate = type('Gate', (), {})()
        gate.execute = lambda mode, transaction, root, uid: dict(external)
        with patch.object(self.cli, 'gate_backend', return_value=gate), \
                patch.object(self.cli, 'MOUNTINFO', str(mountinfo)):
            result = self.cli.execute('status')
            self.assertEqual(result['intent']['phase'], 'disabled')
            self.assertIs(result['external_home_active'], True)
            # Clean Your TV's own routing keeps the original recovery reporting.
            for effective in (dict(external['effective'], mounted=True), dict(external['effective'], guardian_pid=9),
                              dict(external['effective'], healthy=True)):
                with self.subTest(effective=effective):
                    gate.execute = lambda mode, transaction, root, uid, e=effective: dict(external, effective=e)
                    self.assertEqual(self.cli.execute('status')['intent']['phase'], 'recovering')
            gate.execute = lambda mode, transaction, root, uid: dict(external)
            mountinfo.write_text('36 25 0:5 / /tmp rw - tmpfs tmpfs rw\n')
            self.assertEqual(self.cli.execute('status')['intent']['phase'], 'recovering')

    def test_native_gate_status_is_annotated(self):
        self.cli.external_home_record('home-chooser', OFF)
        gate = type('Gate', (), {})()
        gate.execute = lambda mode, transaction, root, uid: dict(OFF, backend='c1-native-gate', mode=mode)
        with patch.object(self.cli, 'gate_backend', return_value=gate):
            result = self.cli.execute('status')
        self.assertEqual((result['backend'], result['mode'], result['external_home']),
                         ('c1-native-gate', 'status', 'home-chooser'))


if __name__ == '__main__':
    unittest.main()
