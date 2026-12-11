import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import cli, diagnostics, i18n, power_off, state
from cytv.errors import TVCommandError, UserError


class PowerOffTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'posix', 'The TV history fixture requires a POSIX shell')
    def test_device_probe_projects_only_known_bounded_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, 'messages')
            kernel = Path(tmp, 'boot_id')
            journalctl = Path(tmp, 'journalctl')
            kernel.write_text('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa\n')

            def write_journal(boot_id, message):
                entry = json.dumps({'_BOOT_ID': boot_id, 'MESSAGE': message})
                journalctl.write_text(f"#!/bin/sh\nprintf '%s\\n' {shlex.quote(entry)}\n")

            write_journal('b' * 32, 'PRIVATE-JOURNAL')
            journalctl.chmod(0o700)
            log.write_text('tvpowerd: NL_POWER_STATE old=Active new=Suspend PowerOffReason=remoteKey\n' * 10 +
                           'tvpowerd[19]: NL_POWER_STATE {"old":"Active Standby","new":"Reboot",'
                           '"PowerOffReason":"rebootByFault","password":"PRIVATE"}\n'
                           'another: NL_POWER_STATE old=Active new=Power Off PowerOffReason=remoteKey\n'
                           'tvpowerd: unrelated SSID=PRIVATE\n'
                           'tvpowerd: PowerOffReason=remoteKey-PRIVATE\n'
                           'tvpowerd: running rebootToSuspend after PRIVATE\n'
                           'tvpowerd: machineReboot(rebootByFault-PRIVATE)\n'
                           'tvpowerd: machineReboot(reason: rebootByFault)\n')
            script = (power_off.HISTORY_COMMAND.replace('/var/log/messages', str(log))
                      .replace('/proc/sys/kernel/random/boot_id', str(kernel))
                      .replace('journalctl -q', str(journalctl) + ' -q'))
            raw = subprocess.check_output(['/bin/sh', '-c', script], text=True)
            self.assertNotIn('PRIVATE', raw)
            self.assertNotIn('bbbbbbbb', raw)
            observation = power_off.parse_history(raw)
            self.assertEqual(observation['boot_identity'], 'different-previous-boot')
            self.assertEqual(observation['history'], 'read')
            self.assertEqual(len(observation['events']), 8)
            self.assertEqual(observation['events'][0], {'event': 'state-transition',
                'previous_state': 'Active', 'state': 'Suspend', 'reason': 'remoteKey'})
            self.assertEqual(observation['events'][-4:], [
                {'event': 'state-transition', 'previous_state': 'Active Standby',
                 'state': 'Reboot', 'reason': 'rebootByFault'},
                {'event': 'power-off-reason'},
                {'event': 'reboot-marker', 'reason': 'rebootToSuspend'},
                {'event': 'reboot-marker', 'reason': 'rebootByFault'}])
            write_journal('a' * 32, '"_BOOT_ID":"' + 'b' * 32 + '"')
            log.unlink()
            observation = power_off.parse_history(subprocess.check_output(['/bin/sh', '-c', script], text=True))
            self.assertEqual(observation, {'boot_identity': 'unknown', 'history': 'unavailable', 'events': []})

    def test_probe_keeps_current_state_if_history_is_unavailable(self):
        remote = Mock()
        remote.run.side_effect = TVCommandError(1)
        remote.luna.return_value = {'returnValue': True, 'state': 'Active',
                                    'processing': 'Request Power Off', 'detail': 'PRIVATE'}
        expected = {'history': 'unavailable', 'events': [], 'boot_identity': 'unknown',
                    'current': {'status': 'read', 'state': 'Active', 'processing': 'Request Power Off'}}
        self.assertEqual(power_off.collect(remote), expected)
        remote.luna.assert_called_once_with('com.webos.service.tvpower/power/getPowerState', {}, timeout=3)
        remote.upload.assert_not_called()

    def test_export_revalidates_report_data(self):
        raw = {'power_off': {'history': 'read', 'boot_identity': 'PRIVATE-BOOT',
               'current': {'status': 'read', 'state': 'Active Standby', 'processing': 'PRIVATE',
                           'account': 'PRIVATE'},
               'events': [{'event': 'PRIVATE'}, {'event': 'state-transition',
                          'previous_state': 'Active', 'state': 'Active Standby',
                          'reason': 'PRIVATE', 'raw': 'PRIVATE'}]}}
        with tempfile.TemporaryDirectory() as tmp:
            report = diagnostics.create_report(state.Store(tmp), 'doctor', None, 'doctor-complete', tv_info=raw)
            exported = json.loads(report.read_text())
        self.assertEqual(exported['tv']['power_off'], {'history': 'read', 'boot_identity': 'unknown',
            'current': {'status': 'read', 'state': 'Active Standby'},
            'events': [{'event': 'state-transition', 'previous_state': 'Active', 'state': 'Active Standby'}]})
        self.assertNotIn('PRIVATE', json.dumps(exported))

    @patch.multiple(i18n, _choice='en', _language='en')
    def test_root_doctor_report_collects_over_the_existing_connection(self):
        cases = (
            (['doctor', '--report'], 'root', None, False, True),
            (['doctor', '--report'], 'root', None, True, True),
            (['status'], 'root', None, False, True),
            (['doctor'], 'root', None, False, False),
            (['status', '--non-interactive'], 'root', None, False, False),
            (['status'], 'no-root', 'root-ssh', False, True),
            (['status'], 'no-root', None, False, False),
        )
        for command, edition, connection, failed, expected in cases:
            with self.subTest(command=command, edition=edition, connection=connection, failed=failed), \
                    tempfile.TemporaryDirectory() as tmp, patch('cytv.cli.Installer') as installer, \
                    patch.object(power_off, 'collect') as collect:
                remote = Mock()
                collect.return_value = {'history': 'read', 'events': []}
                installer.return_value.status.return_value = {'device': {}}
                if failed:
                    installer.return_value.preflight.side_effect = UserError('unavailable')
                args = [*command, '--host', '192.0.2.55', '--edition', edition, '--data-dir', tmp]
                if connection:
                    args.extend(['--connection', connection])
                code = cli.main(args, write=lambda _: None, connect=lambda *args: remote)
                self.assertEqual(code, 2 if failed else 0)
                if expected:
                    collect.assert_called_once_with(remote)
                    report, = Path(tmp).glob('reports/*.json')
                    self.assertEqual(json.loads(report.read_text())['tv']['power_off']['history'], 'read')
                else:
                    collect.assert_not_called()
                remote.upload.assert_not_called()
