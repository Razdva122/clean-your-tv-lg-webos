"""Home Chooser mode (#997): Change Home can never be switched on."""
from pathlib import Path
import importlib.util
from contextlib import ExitStack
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
OPERATION = 'c' * 32
GATE = '/usr/bin/com.webos.app.home'
# The line read on a TV with Home Chooser 0.3.0 (device replaced): home-gate is a directory there.
GATE_030 = '398 47 {device} /homechooser-runtime/home-gate/homechooser-home-gate ' + GATE + ' rw,relatime - tmpfs tmpfs rw'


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

    def home_chooser_gate(self, stack, *, lines=None):
        """Mountinfo with Home Chooser's staged gate bound over stock Home."""
        runtime = self.root/'homechooser-runtime'
        runtime.mkdir(mode=0o700, exist_ok=True)
        info = runtime.stat()
        device = '%d:%d' % (os.major(info.st_dev), os.minor(info.st_dev))
        mountinfo = self.root/'mountinfo'
        own = '36 25 %s /homechooser-runtime/home-gate %s rw - tmpfs tmpfs rw\n' % (device, GATE)
        mountinfo.write_text(own if lines is None else ''.join(line.format(device=device) + '\n' for line in lines))
        stack.enter_context(patch.object(self.cli, 'EXTERNAL_HOME_RUNTIME', str(runtime)))
        stack.enter_context(patch.object(self.cli, 'MOUNTINFO', str(mountinfo)))
        return device


class ExternalHomeRecordTests(ExternalHomeCase):
    def test_explicit_cytv_with_idle_chooser(self):
        chooser = self.root/'chooser'
        chooser.mkdir()
        marker = self.root/'homebrew-setup.json'
        marker.write_text('{"schema":1,"manager":"cytv"}')
        marker.chmod(0o600)
        with patch.object(self.cli, 'CHOOSER_APP', chooser):
            self.cli.external_home_refuse('enable')
            with patch.object(self.cli, 'external_home_gate_verified', return_value=True):
                with self.assertRaises(self.cli.ExternalHomeLocked):
                    self.cli.external_home_refuse('enable')

    def test_chooser_added_after_activation(self):
        with patch.object(self.cli, 'CHOOSER_APP', self.root/'chooser'):
            (self.root/'chooser').mkdir()
            # Preserve the desktop installer's existing explicit choice.
            self.cli.external_home_refuse('enable')
            (self.root/'homebrew-setup.json').write_text('{"schema":1}')
            for mode in ROUTING_MODES:
                with self.assertRaises(self.cli.ExternalHomeLocked):
                    self.cli.external_home_refuse(mode)
            self.cli.external_home_refuse('restore')
            status = self.cli.external_home_annotate(OFF)
            self.assertFalse(status['persistent_enable_available'])
            self.assertNotIn('external_home', status)
            self.assertTrue(status['home_chooser_detected'])
            self.assertEqual(self.cli.external_home_boot(), 'external-home')
            (self.root/'persistent-intent.json').write_text('{}')
            self.assertFalse(self.record_path.exists())
            with patch.object(self.cli, '_restore_home') as restore:
                self.cli.external_home_boot()
                restore.assert_called_once_with(cancel_resume=True)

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

    def write_lease(self, stage, terminal=False, owner='product', *, record=None):
        """The held product lease and the install's request record (#997)."""
        state = self.root.parent/'clean-your-tv-installation'
        state.mkdir(mode=0o700, exist_ok=True)
        request = dict(operation=OPERATION, lease='b'*32, action='install', stage=stage, state='pending',
                       code='operation_pending', home_changed=False, home_manager='home-chooser')
        request.update(record or {})
        request = {key: value for key, value in request.items() if value is not None}
        for name, value in (('operation.json', dict(schema=1, id='b'*32, owner=owner,
                                                    journal='product-' + OPERATION + '.json',
                                                    stage=stage, terminal=terminal)),
                            ('request-' + OPERATION + '.json', request)):
            (state/name).write_text(json.dumps(value))
            os.chmod(state/name, 0o600)
            self.addCleanup(lambda path=state/name: path.unlink(missing_ok=True))

    def test_cli_records_inside_the_setup_lease_at_final_readback(self):
        self.write_lease('readback')
        with patch.object(self.cli, '_status', return_value=dict(NEVER)), \
                patch.object(self.cli, 'gate_backend', return_value=None):
            self.assertEqual(self.cli.main('external-home', 'home-chooser', OPERATION),
                             {'external_home': 'home-chooser', 'changed': True})
            # The matching install's retry after an interrupted readback keeps working.
            self.assertEqual(self.cli.main('external-home', 'home-chooser', OPERATION),
                             {'external_home': 'home-chooser', 'changed': False})
        self.assertEqual(self.cli.external_home_read(), 'home-chooser')

    def test_cli_lease_recording_is_bound_to_the_requesting_install(self):
        # A standard install at the same stage, or another request, never writes the record.
        for operation, record in ((None, None), ('d'*32, None), (OPERATION, {'home_manager': None}),
                                  (OPERATION, {'lease': 'e'*32}), (OPERATION, {'operation': 'd'*32}),
                                  (OPERATION, {'action': 'remove'}), (OPERATION, {'state': 'complete'}),
                                  (OPERATION, {'stage': 'root-deploy'})):
            with self.subTest(operation=operation, record=record):
                self.write_lease('readback', record=record)
                with patch.object(self.cli, 'execute') as execute, self.assertRaises(ValueError):
                    self.cli.main('external-home', 'home-chooser', operation)
                execute.assert_not_called()
                self.assertFalse(self.record_path.exists())

    def test_cli_operation_requires_a_running_setup(self):
        with patch.object(self.cli, '_status', return_value=dict(NEVER)), \
                patch.object(self.cli, 'gate_backend', return_value=None), self.assertRaises(ValueError):
            self.cli.main('external-home', 'home-chooser', OPERATION)
        with self.assertRaises(ValueError):
            self.cli.main('status', None, OPERATION)
        self.assertFalse(self.record_path.exists())

    def test_cli_refuses_other_product_operations(self):
        for stage, terminal, owner in (('root-deploy', False, 'product'), ('readback', False, 'clean-removal')):
            with self.subTest(stage=stage, owner=owner):
                self.write_lease(stage, terminal, owner)
                with patch.object(self.cli, 'execute') as execute, self.assertRaises(ValueError):
                    self.cli.main('external-home', 'home-chooser', OPERATION)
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
        external = dict(C1_OFF, intent={'phase': 'recovering', 'enabled': False},
                        effective=dict(C1_NATIVE, stock_verified=False, state='blocked'))
        gate = type('Gate', (), {})()
        gate.execute = lambda mode, transaction, root, uid: dict(external)
        with ExitStack() as stack:
            stack.enter_context(patch.object(self.cli, 'gate_backend', return_value=gate))
            device = self.home_chooser_gate(stack)
            result = self.cli.execute('status')
            self.assertEqual(result['intent']['phase'], 'disabled')
            self.assertIs(result['external_home_active'], True)
            # Clean Your TV's own routing keeps the original recovery reporting,
            # including a leftover filter whose guardian already exited.
            for effective in (dict(external['effective'], mounted=True), dict(external['effective'], guardian_pid=9),
                              dict(external['effective'], healthy=True),
                              dict(external['effective'], filter_installed=True),
                              dict(external['effective'], routing_active=True)):
                with self.subTest(effective=effective):
                    gate.execute = lambda mode, transaction, root, uid, e=effective: dict(external, effective=e)
                    self.assertEqual(self.cli.execute('status')['intent']['phase'], 'recovering')
            gate.execute = lambda mode, transaction, root, uid: dict(external)
            # Only Home Chooser's own staged gate counts, never another mount at that path.
            for lines in (['36 25 {device} / /tmp rw - tmpfs tmpfs rw'],
                          ['36 25 {device} /other/home-gate ' + GATE + ' rw - tmpfs tmpfs rw'],
                          ['36 25 {device} /homechooser-runtime/home-gate/other ' + GATE + ' rw - tmpfs tmpfs rw'],
                          [GATE_030.replace('{device}', '0:9999')],
                          [GATE_030, '399 398 {device} /other/homechooser-home-gate ' + GATE + ' rw - tmpfs tmpfs rw'],
                          ['36 25 0:9999 /homechooser-runtime/home-gate ' + GATE + ' rw - tmpfs tmpfs rw'],
                          ['36 25 {device} /homechooser-runtime/home-gate ' + GATE + ' rw - tmpfs tmpfs rw',
                           '37 36 0:9999 /third-party ' + GATE + ' rw - tmpfs tmpfs rw']):
                with self.subTest(lines=lines):
                    self.home_chooser_gate(stack, lines=lines)
                    self.assertEqual(self.cli.execute('status')['intent']['phase'], 'recovering')
            self.assertTrue(device)
            # Home Chooser 0.3.0 mounts the file inside its home-gate directory.
            self.home_chooser_gate(stack, lines=[GATE_030])
            result = self.cli.execute('status')
            self.assertEqual((result['intent']['phase'], result['external_home_active']), ('disabled', True))

    def test_native_gate_status_is_annotated(self):
        self.cli.external_home_record('home-chooser', OFF)
        gate = type('Gate', (), {})()
        gate.execute = lambda mode, transaction, root, uid: dict(OFF, backend='c1-native-gate', mode=mode)
        with patch.object(self.cli, 'gate_backend', return_value=gate):
            result = self.cli.execute('status')
        self.assertEqual((result['backend'], result['mode'], result['external_home']),
                         ('c1-native-gate', 'status', 'home-chooser'))



class ExternalHomeCompositorBootTests(ExternalHomeCase):
    """C1 boot through the runtime dispatcher and the real compositor backend (#997)."""

    def setUp(self):
        super().setUp()
        import c1_keyfilter
        self.k = c1_keyfilter
        self.uid = os.getuid()
        boot = patch.object(self.k, 'boot_identity', return_value='12345678-1234-1234-1234-123456789abc')
        boot.start()
        self.addCleanup(boot.stop)
        admission = dict(model='OLED65C14LB', firmware='03.51.15', webos='6.5.0',
                         target_sha256='b'*64, target=dict(dev=1, ino=2, size=52, mtime_ns=3))
        marker = self.k.prepare(self.root, 'a'*64, admission, self.uid)
        if self.k.legacy.admission_valid(admission):
            marker['schema'] = 2
            self.k.atomic(self.root/'home-backend.json', marker, self.uid)
        # An earlier boot already left the recovery phase behind.
        self.k.write_intent(self.root, False, '1'*32, 'recovering', self.uid)
        self.cli.external_home_record('home-chooser', OFF)
        self.vendor = [{'file': '/usr/palm/applications/com.webos.app.home/qml/systemUi.js',
                        'handler': 'handleSystemKeys'}]

    def proof(self, **kw):
        # With a launcher selected in Home Chooser, native stock identity is not verified.
        value = dict(returnValue=True, backend='c1-native-gate', routing='compositor-keyfilter-v1',
                     state='stopped', mounted=False, healthy=False, stock_verified=False,
                     stopped=True, token='1'*32, guardian_pid=0, reason='', profiles=None)
        value.update(kw)
        return value

    def boot(self, stack, chain, proof=None):
        native = stack.enter_context(patch.object(
            self.k, 'native', side_effect=lambda args, *a, **kw: self.proof(**(proof or {}))))
        restore = stack.enter_context(patch.object(self.k, 'restore_locked', return_value='restored'))
        stack.enter_context(patch.object(self.k, 'read_chain', side_effect=lambda **kw: list(chain)))
        stack.enter_context(patch.object(self.k, 'verify_ready', return_value={'integrity_verified': True}))
        stack.enter_context(patch.object(self.k, 'reboot_resume_supported', return_value=False))
        result = self.cli.main('boot')
        return result, native, restore

    def test_verified_home_chooser_gate_is_kept_at_boot(self):
        for name, gate in (('staged file', None), ('Home Chooser 0.3.0', [GATE_030])):
            with self.subTest(name=name), ExitStack() as stack:
                self.home_chooser_gate(stack, lines=gate)
                result, native, restore = self.boot(stack, self.vendor)
                restore.assert_not_called()
                self.assertEqual([call.args[0] for call in native.call_args_list], [['--status']])
                self.assertEqual((result['intent']['phase'], result['external_home_active']), ('disabled', True))
                self.assertEqual(result['external_home'], 'home-chooser')

    def test_residual_clean_your_tv_routing_still_recovers_at_boot(self):
        own = self.k.filter_entry(self.root)
        for name, chain, proof, gate in (('leftover filter', [own] + self.vendor, None, None),
                                         ('live guardian', self.vendor, {'guardian_pid': 9}, None),
                                         ('unrelated mount', self.vendor, None,
                                          ['36 25 0:9999 /third-party ' + GATE + ' rw - tmpfs tmpfs rw'])):
            with self.subTest(name=name), ExitStack() as stack:
                self.home_chooser_gate(stack, lines=gate)
                result, _, restore = self.boot(stack, chain, proof)
                self.assertEqual(result, 'restored')
                restore.assert_called_once()

    def test_boot_without_the_record_keeps_ordinary_recovery(self):
        self.record_path.unlink()
        with ExitStack() as stack:
            self.home_chooser_gate(stack)
            result, _, restore = self.boot(stack, self.vendor)
        self.assertEqual(result, 'restored')
        restore.assert_called_once()

    def boot_with_table(self, observed, *, gate=None, failure=None):
        """Boot with saved domain-blocking rules; returns the blocking calls."""
        import boot_gate
        (self.root/'domain-blocking.hosts').touch()
        with ExitStack() as stack:
            self.home_chooser_gate(stack, lines=gate)
            blocking = stack.enter_context(patch.object(self.cli, 'domain_blocking', side_effect=failure))
            stack.enter_context(patch.object(boot_gate, 'observation', side_effect=observed))
            real = boot_gate.wait
            clock = iter(range(1000))
            stack.enter_context(patch.object(boot_gate, 'wait', side_effect=lambda observe, timeout: real(
                observe, timeout=min(5, timeout), clock=lambda: next(clock), sleep=lambda seconds: None)))
            result, _, restore = self.boot(stack, self.vendor)
        return result, restore, blocking

    def test_home_chooser_boot_reapplies_saved_domain_blocking(self):
        for name, observed in (('normal startup', [(True, False)]),
                               ('marker arrives later', [(False, False), (False, False), (True, False)])):
            with self.subTest(name=name):
                result, restore, blocking = self.boot_with_table(observed)
                blocking.assert_called_once_with('boot', self.root)
                restore.assert_not_called()
                self.assertEqual((result['intent']['phase'], result['external_home_active']), ('disabled', True))

    def test_home_chooser_boot_blocks_domains_only_on_normal_startup(self):
        import itertools
        for observed in ((False, False), (True, True), (False, True)):
            with self.subTest(observed=observed):
                result, restore, blocking = self.boot_with_table(itertools.repeat(observed))
                blocking.assert_not_called()
                restore.assert_not_called()
                self.assertIs(result['external_home_active'], True)

    def test_failed_domain_blocking_never_changes_the_home_result(self):
        result, restore, _ = self.boot_with_table([(True, False)], failure=OSError('No mount support'))
        restore.assert_not_called()
        self.assertIs(result['external_home_active'], True)

    def test_domain_blocking_after_ordinary_recovery_is_unchanged(self):
        unrelated = ['36 25 0:9999 /third-party ' + GATE + ' rw - tmpfs tmpfs rw']
        result, restore, blocking = self.boot_with_table([(False, False), (True, False)], gate=unrelated)
        self.assertEqual(result, 'restored')
        restore.assert_called_once()
        blocking.assert_called_once_with('boot', self.root)


if __name__ == '__main__':
    unittest.main()
