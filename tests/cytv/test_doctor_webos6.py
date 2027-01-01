"""Root Doctor on webOS 6. Only the TV transport is simulated."""
import json
import struct
import tempfile
import unittest
from unittest.mock import patch

from cytv import cli, diagnostic_context, operations, root_capabilities, state, transport
from cytv.errors import UserError
from tests.cytv.test_operations import Remote


DB_MISS = {'returnValue': False, 'errorText': 'There is no matched result from DB'}
SCRIPT = '/usr/lib/qt5/qml/KeyFilters/systemUi.js'
HANDLER = '3e6a31ecb65cac7a55adb38ae5c6ceed96675a13d2ae18212a825ccebc0d5743'
STOCK = [{'file': '/usr/lib/qml/KeyFilters/other.js', 'handler': 'key', 'vendor': 1},
         {'file': SCRIPT, 'handler': 'handleSystemKeys'}]
CONFIG_KEY = 'com.webos.surfacemanager.keyFilters'
PAYLOAD = {'root_backends': {'c1-native-gate': {'admission_schema': 3}}}


class WebOS6(Remote):
    def __init__(self, *, installed=False, python=True):
        super().__init__()
        self.native = installed
        self.python = python
        self.identity = (dict(modelName='65NANO926PB', firmwareVersion='03.34.55', sdkVersion='6.3.2')
                         if installed else dict(modelName='50UP75006LF', firmwareVersion='03.53.45', sdkVersion='6.5.3'))
        self.live = self.factory = STOCK
        self.digest = HANDLER
        self.settings = [DB_MISS, dict(DB_MISS, errorCode=None)]
        self.selectors = []
        self.config_reads = 0
        self.active = {
            'backend': 'c1-native-gate', 'recovery': {'integrity_verified': True},
            'intent': {'enabled': False, 'phase': 'disabled', 'token': 'PRIVATE'},
            'effective': {'backend': 'c1-native-gate', 'returnValue': True, 'routing': 'compositor-keyfilter-v1',
                          'state': 'stopped', 'healthy': False, 'stopped': True, 'guardian_pid': 0,
                          'mounted': False, 'stock_verified': True, 'profiles': None, 'reason': 'explicit_off',
                          'routing_active': False, 'filter_installed': False, 'token': 'a' * 32}}

    def close(self):
        pass

    def luna(self, uri, payload, **kw):
        if uri.endswith('/getSystemInfo'):
            return dict(self.identity, returnValue=True)
        if uri.endswith('/getProfiles'):
            reply = dict(returnValue=False, errorCode=-1,
                         errorText='Service does not exist: com.webos.service.systemprofile.')
        elif uri.endswith('/getConfigs'):
            self.config_reads += 1
            reply = dict(returnValue=True, configs={CONFIG_KEY: self.live})
        elif uri.endswith('/getSystemSettings'):
            self.selectors.append(payload)
            reply = self.settings['key' in payload]
            if isinstance(reply, Exception):
                raise reply
        else:
            return super().luna(uri, payload, **kw)
        transport.terminal_reply(reply, uri=uri)
        return reply

    def run(self, command, data=None, timeout=30):
        if 'CYTV_ROOT_READY' in command and '/usr/bin/python3' in command and not self.python:
            return 'CYTV_ROOT_MISSING'
        if 'printf CYTV_C1_GATE' in command:
            return 'CYTV_C1_GATE' if self.native else ''
        if self.native and '/deploy.json' in command:
            return '{"stage":"installed-recovery-only"}'
        if command == root_capabilities.NATIVE_HEADERS:
            header = struct.pack('<16sHHIIIIIHHHHHH', b'\x7fELF\x01\x01\x01', 3, 40, 1, 64, 52, 0, 0, 52, 32, 2, 0, 0, 0)
            dump = ' '.join(map(str, header))
            return '0 1 755 50684\n'+dump+'\nCYTV_HOME_ELF\n'+dump
        if 'com.webos.surfacemanager.json' in command:
            return json.dumps({'keyFilters': self.factory})
        if 'sha256sum' in command and 'systemUi.js' in command:
            return self.digest + '  ' + SCRIPT
        if 'w21-home-resume' in command:
            return 'present absent absent'
        if '/sys/class/input' in command:
            return 'home-back home-only'
        return super().run(command, data, timeout)


class DoctorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = state.Store(tmp.name)
        self.profile = state.target('192.0.2.55', 'root')

    def installer(self, remote):
        return operations.Installer(remote, self.store, self.profile, self.store.root, PAYLOAD,
                                    tv_info=dict(remote.identity))

    def report(self, remote, exit_code):
        with patch('cytv.package.verify_payload', return_value=PAYLOAD):
            result = cli.main(['doctor', '--report', '--host', self.profile['host'], '--edition', 'root',
                               '--data-dir', str(self.store.root)], payload_root=self.store.root,
                              write=lambda _: None, ask=lambda _: 'n', connect=lambda *args: remote)
        self.assertEqual(result, exit_code)
        self.assertFalse(remote.uploads or remote.installed)
        self.assertIsNone(self.store.pending(self.profile))
        path, = (self.store.root/'reports').glob('*.json')
        return json.loads(path.read_text())

    def test_existing_install_reports_stopped_state_and_separate_route_checks(self):
        remote = WebOS6(installed=True)
        report = self.report(remote, 0)
        self.assertEqual(report['phase'], 'doctor-complete')
        self.assertEqual(report['status']['native_root']['reason'], 'explicit_off')
        self.assertEqual(report['tv'].get('root_webos6_home'), {
            'bulk': 'db-miss', 'single': 'db-miss', 'chain': 'factory', 'handler': 'known-w21',
            'marker': 'present', 'failsafe': 'absent', 'receipt': 'absent', 'session': 'absent'})
        self.assertEqual(remote.selectors, [{'category': 'general', 'keys': ['defaultApps']},
                                            {'category': 'general', 'key': 'defaultApps'}])
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertNotIn(HANDLER, json.dumps(report))

    def test_w21u_033490_handler_is_recognized_without_exporting_its_digest(self):
        remote = WebOS6(installed=True)
        remote.identity['firmwareVersion'] = '03.34.90'
        remote.digest = 'c2f58455b1f5255171ede3fe0d27b372f41aa3fef45829376ecc16910f1067df'
        report = self.report(remote, 0)
        self.assertEqual(report['tv']['root_webos6_home']['handler'], 'known-w21')
        self.assertNotIn(remote.digest, json.dumps(report))

    def test_up750_doctor_without_python_keeps_original_failure(self):
        remote = WebOS6(python=False)
        report = self.report(remote, 2)
        self.assertEqual(report['reason_code'], 'root-requirements')
        tv = report['tv']
        self.assertEqual(tv['root_native_home_probe'], 'readable')
        self.assertEqual(tv['root_capabilities']['home-settings'], 'not-checked')
        self.assertEqual(tv.get('root_input_sysfs'), {'magic': 'home-back', 'ir': 'home-only'})
        self.assertEqual(tv.get('root_webos6_home'), {
            'bulk': 'db-miss', 'single': 'db-miss', 'chain': 'factory', 'handler': 'known-w21'})
        self.assertEqual(remote.config_reads, 1)

    def test_active_session_and_marker_values_are_never_exported(self):
        remote = WebOS6(installed=True)
        boot = '01234567-89ab-cdef-0123-456789abcdef'
        remote.active['intent'].update(enabled=True, phase='active', boot=boot, token='a' * 32,
                                       session=boot + ':session-' + 'b' * 32)
        remote.active['effective'].update(state='armed', healthy=True, stopped=False, guardian_pid=42,
                                          stock_verified=False, routing_active=True, filter_installed=True,
                                          reason='none')
        remote.live = [root_capabilities.HOME_FILTER, *STOCK]
        report = self.report(remote, 0)
        self.assertEqual(report['tv']['root_webos6_home']['session'], 'present')
        self.assertEqual(report['tv']['root_webos6_home']['chain'], 'cytv-over-factory')
        for secret in (boot, 'a' * 32, 'b' * 32, SCRIPT, HANDLER):
            self.assertNotIn(secret, json.dumps(report))

    def test_optional_failures_cannot_block_installed_doctor(self):
        remote = WebOS6(installed=True)
        remote.settings = [TimeoutError('PRIVATE'), TimeoutError('PRIVATE')]
        command = remote.run
        def disconnected(script, **kw):
            if any(name in script for name in ('w21-home-resume', 'com.webos.surfacemanager.json',
                                               '/sys/class/input')):
                raise TimeoutError('PRIVATE')
            return command(script, **kw)
        remote.run = disconnected
        report = self.report(remote, 0)
        row = report['tv']['root_webos6_home']
        for name in ('bulk', 'single', 'handler', 'chain', 'marker', 'failsafe', 'receipt'):
            self.assertEqual(row[name], 'unavailable')
        self.assertNotIn('PRIVATE', json.dumps(report))

    def test_doctor_is_observational_even_on_unsafe_inputs(self):
        for change, expected in (
                ({'settings': [DB_MISS, dict(DB_MISS, errorCode=-1)]}, {'single': 'rejected'}),
                ({'settings': [dict(DB_MISS, extra='PRIVATE'), TimeoutError('PRIVATE')]},
                 {'bulk': 'rejected', 'single': 'unavailable'}),
                ({'settings': [dict(returnValue=True, settings={'defaultApps': {'home': 'com.webos.app.home'}}),
                               dict(returnValue=True, settings={'defaultApps': {'home': 'PRIVATE'}})]},
                 {'bulk': 'lg', 'single': 'other'}),
                ({'live': STOCK[::-1]}, {'chain': 'different'}),
                ({'live': [dict(STOCK[0], vendor=True), STOCK[1]]}, {'chain': 'different'}),
                ({'digest': 'f' * 64}, {'handler': 'other'}),
                ({'live': [root_capabilities.HOME_FILTER, *STOCK]}, {'chain': 'cytv-over-factory'})):
            with self.subTest(expected=expected):
                remote = WebOS6(installed=True)
                vars(remote).update(change)
                remote.active['effective']['stock_verified'] = False
                inst = self.installer(remote)
                with self.assertRaises(UserError) as caught:
                    inst.preflight(home_interfaces=True, diagnose=True)
                self.assertEqual(caught.exception.reason_code, 'root-operation-unconfirmed')
                result = diagnostic_context.tv_summary(inst.tv_info)
                row = result.get('root_webos6_home', {})
                self.assertEqual({k: row.get(k) for k in expected}, expected)
                self.assertNotIn('PRIVATE', json.dumps(result))
                self.assertNotIn('home_backend', result)

    def test_regular_preflight_never_uses_doctor_observations(self):
        remote = WebOS6()
        inst = self.installer(remote)
        inst.tv_info.update(root_webos6_home={'handler': 'other'}, root_input_sysfs={'ir': 'home-only'})
        inst.preflight(home_interfaces=True)
        self.assertEqual(inst.tv_info['home_backend_schema'], 3)
        self.assertNotIn('root_webos6_home', inst.tv_info)
        self.assertNotIn('root_input_sysfs', inst.tv_info)
        self.assertFalse(remote.selectors)

    def test_untrusted_fields_do_not_reach_current_or_retained_reports(self):
        info = {'root_webos6_home': {'bulk': 'db-miss', 'single': ['PRIVATE'], 'handler': HANDLER,
                                     'receipt': 'PRIVATE', 'token': 'PRIVATE', 'chain': {}},
                'root_input_sysfs': {'magic': 'PRIVATE', 'ir': 'home-only', 'raw': 'PRIVATE'}}
        for source in (info, diagnostic_context.failure_summary({'tv': info})['tv']):
            row = diagnostic_context.tv_summary(source)
            self.assertEqual(row.get('root_webos6_home', {}).get('bulk'), 'db-miss')
            self.assertEqual(row.get('root_input_sysfs', {}).get('ir'), 'home-only')
            self.assertNotIn('PRIVATE', json.dumps(row))
            self.assertNotIn(HANDLER, json.dumps(row))

    def test_sysfs_fallback_handles_duplicates_and_truncated_key_lists(self):
        import os
        import subprocess
        if os.name != 'posix':
            self.skipTest('TV commands require a POSIX shell')
        remote = WebOS6(python=False)
        command = remote.run
        def run(script, **kwargs):
            if '/sys/class/input' in script:
                return subprocess.check_output(['/bin/sh', '-c', script.replace('/sys/class/input', '.')],
                                               cwd=self.store.root, text=True)
            return command(script, **kwargs)
        remote.run = run
        def channel(i, name, keys):
            path = self.store.root/f'event{i}'/'device'
            path.mkdir(parents=True, exist_ok=True)
            (path/'name').write_text(name+'\n')
            (path/'modalias').write_text('input:b0001v0000p0000e0001-e0,1,k'+keys+'ramlsfw\n')
        channel(0, 'LGE M-RCU - Builtin [0]', '19C,305,')
        channel(1, 'LGE RCU', '19C,1305,')
        channel(2, 'PRIVATE', '19C,305,')
        inst = self.installer(remote)
        for expected in ({'magic': 'home-back', 'ir': 'back-only'},
                         {'magic': 'ambiguous', 'ir': 'unavailable'}):
            with self.assertRaises(UserError):
                inst.preflight(home_interfaces=True, diagnose=True)
            self.assertEqual(inst.tv_info.get('root_input_sysfs'), expected)
            channel(1, 'LGE RCU', '305,+,')
            channel(3, 'LGE M-RCU - Builtin [0]', '19C,305,')

    def test_partial_and_negative_settings_never_become_a_confirmed_db_miss(self):
        for rejected in (dict(DB_MISS, category='picture'), dict(DB_MISS, subscribed=0),
                         dict(DB_MISS, method='other'), dict(DB_MISS, settings={}),
                         dict(DB_MISS, errorCode=False), dict(DB_MISS, errorText='Access denied')):
            remote = WebOS6()
            remote.settings = [rejected, dict(returnValue=True, settings={})]
            inst = self.installer(remote)
            inst.preflight(home_interfaces=True, diagnose=True)
            row = inst.tv_info['root_webos6_home']
            self.assertEqual(row['bulk'], 'rejected')
            self.assertEqual(row['single'], 'missing')
            self.assertEqual(inst.tv_info['home_backend_schema'], 3)
            self.assertEqual(inst.checks.results['home-settings']['status'], 'unknown')

    def test_installed_config_failure_keeps_independent_settings_and_handler(self):
        remote = WebOS6(installed=True)
        remote.digest = 'abbe33ff0b1bc44126f7115cdb51cb7bd5c5d51066504f61a15a19913010e3db'
        remote.live = None
        remote.active['intent']['session'] = 'PRIVATE'
        inst = self.installer(remote)
        inst.preflight(home_interfaces=True, diagnose=True)
        row = inst.tv_info['root_webos6_home']
        self.assertEqual((row['chain'], row['handler'], row['bulk']), ('unavailable', 'known-w21', 'db-miss'))
        self.assertEqual(row['session'], 'unavailable')
        self.assertNotIn('PRIVATE', json.dumps(inst.tv_info))

    def test_failed_capability_does_not_repeat_existing_settings_read(self):
        remote = WebOS6()
        command = remote.run
        def duplicate_link(script, **kw):
            if script == root_capabilities.NATIVE_HEADERS:
                return '0 2 755 50684'
            return command(script, **kw)
        remote.run = duplicate_link
        inst = self.installer(remote)
        with self.assertRaises(root_capabilities.RootCapabilityError):
            inst.preflight(home_interfaces=True, diagnose=True)
        self.assertEqual(inst.tv_info['root_native_home_probe'], 'metadata-invalid')
        self.assertEqual(remote.selectors, [{'category': 'general', 'keys': ['defaultApps']}])

    def test_no_extra_reads_for_other_sdk_or_successful_input_sampling(self):
        from cytv.doctor_mrcu import READINESS
        for sdk in ('6.5.3', '9.2.1'):
            remote = WebOS6()
            remote.identity['sdkVersion'] = sdk
            base = remote.run
            def command(script, data=None, **kw):
                if data == READINESS.encode():
                    return 'released released'
                return base(script, data=data, **kw)
            remote.run = command
            inst = self.installer(remote)
            inst.preflight(home_interfaces=True, diagnose=True)
            self.assertNotIn('root_input_sysfs', inst.tv_info)
            self.assertEqual('root_webos6_home' in inst.tv_info, sdk == '6.5.3')
            self.assertEqual(len(remote.selectors), 2 if sdk == '6.5.3' else 0)
