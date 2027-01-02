import importlib.util
import io
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch


def script(name):
    path = Path(__file__).resolve().parents[2]/'scripts'/(name + '.py')
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


qa = script('c3-boot-qa')
probe = script('c3_boot_sample')
CURSOR = ['a'*64, 18, 123]


def observation():
    return dict(session='b'*64, attempt='c'*64, uptime=55.5, guardian=False,
                pulse=True, lease='waiting-input', phase='active', enabled=True,
                gap=False, events=[[1, 54.89, 'keys_held', 'ir']])


class BootQA(unittest.TestCase):
    @unittest.skipIf(sys.platform == "win32", "TV shell command requires POSIX sh")
    def test_system_interpreter_only_without_binding_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            command = qa.COMMAND.replace('/var/lib/clean-your-tv-root', directory)
            command = command.replace('exec "$1" -I -B - ', 'echo "$1"')
            def probe():
                return subprocess.run(['sh', '-c', command], text=True, capture_output=True)
            self.assertEqual(probe().stdout.strip(), '/usr/bin/python3')
            receipt = Path(directory)/'python-runtime.json'
            receipt.touch()
            self.assertNotEqual(probe().returncode, 0)
            launcher = Path(directory)/'python-launcher'
            launcher.touch()
            self.assertEqual(Path(probe().stdout.strip()).name, 'python-launcher')
            receipt.unlink()
            self.assertNotEqual(probe().returncode, 0)
            launcher.unlink()
            launcher.symlink_to('missing')
            self.assertNotEqual(probe().returncode, 0)

    def test_only_new_records_for_this_transaction_and_reader(self):
        def line(pid, reason, tx='current', **fields):
            event = 'input-observer-wait' if reason == 'keys_held' else 'input-observer-progress'
            return json.dumps(dict(event=event, transaction=tx, mode='profile-rescan',
                                   phase='rescan', pid=pid, uptime=54.89,
                                   reason=reason, **fields)).encode() + b'\n'
        old = line(12, 'keys_held')
        stream = io.BytesIO(old + b'noise\n' + line(12, 'ping_sent')
                            + line(13, 'keys_held', 'previous')
                            + line(14, 'keys_held', channel='magic', key='private')
                            + line(14, 'check_sent') + line(14, 'wait_sent')
                            + line(15, 'keys_held', channel='both')
                            + line(15, 'check_sent') + line(15, 'ping_sent'))
        self.assertEqual(probe.events(stream, 'current', len(old), 55), [
            [1, 54.89, 'keys_held', 'magic'], [1, 54.89, 'check_sent', None],
            [1, 54.89, 'wait_sent', None], [2, 54.89, 'keys_held', 'both'],
            [2, 54.89, 'check_sent', None], [2, 54.89, 'ping_sent', None]])

    def run_watch(self, replies, **kw):
        clock = [0]
        self.rows = []
        remote = Mock()
        remote.run.side_effect = [json.dumps({'cursor': CURSOR})] + [
            r if isinstance(r, Exception) else json.dumps(r) for r in replies]
        with patch.object(qa.time, 'monotonic', lambda: clock[0]), patch.object(
                qa.time, 'sleep', lambda delay: clock.__setitem__(0, clock[0]+delay)):
            return qa.watch(lambda: remote, self.rows.append, **kw)

    def test_reconnect_and_wait_for_session_before_starting_window(self):
        first = observation()
        second = dict(first, guardian=True, lease='active', extra='secret',
                      events=first['events']+[[1, 55, 'check_sent', None], [1, 55.1, 'ping_sent', None]])
        status = self.run_watch([{'same': True}, OSError('secret'), first, second], duration=2)
        self.assertEqual(status, 'window-ended')
        self.assertEqual(self.rows[0], {'status': 'armed'})
        self.assertFalse(self.rows[1]['guardian'])
        self.assertTrue(self.rows[2]['guardian'])
        self.assertNotIn('secret', str(self.rows))
        self.assertNotIn(first['session'], str(self.rows))
        self.assertNotIn(first['attempt'], str(self.rows))

    def test_lost_connection_at_end_is_partial(self):
        self.assertEqual(self.run_watch([observation(), OSError()], duration=3),
                         'observation-interrupted')
        self.assertEqual(self.rows[-1], {'status': 'sample-unavailable'})

    def test_no_session_no_success(self):
        self.assertEqual(self.run_watch([{'same': True}, OSError()], timeout=4),
                         'no-new-session-sampled')

    def test_different_boot_or_unexpected_output_rejected(self):
        for row in (dict(observation(), session='d'*64),
                    dict(observation(), events=[[1, 55, 'keys_held', 'secret']]),
                    dict(observation(), guardian='secret')):
            with self.assertRaises(ValueError):
                self.run_watch([observation(), row], duration=2)
            self.assertEqual(len(self.rows), 2)

    def test_sample_keeps_pulse_separate_and_refuses_rotated_history(self):
        d, runtime, health, gate = Mock(), Mock(), Mock(), Mock()
        gate.ROOT = Path('/fake')
        runtime._read_session.return_value = dict(kernel='kernel', token='token')
        d.safe_json.return_value = dict(transaction='tx')
        d.active_guardian.return_value = False
        health.context.return_value = dict(enabled=True, phase='active')
        health.require_fresh.return_value = dict(state='waiting-input')
        with patch.dict(sys.modules, device_adapter=d, intent_runtime=runtime,
                        persistent_health=health, boot_gate=gate), patch.object(sys, 'path', sys.path[:]), \
                patch.object(Path, 'read_text', return_value='kernel'), \
                patch.object(probe, 'os') as system:
            system.fstat.return_value = Mock(st_mode=0o100600, st_uid=0, st_nlink=1,
                                             st_ino=19, st_size=400)
            row = qa.redacted(probe.sample(CURSOR))
            self.assertTrue(row['gap'])
            self.assertFalse(row['guardian'])
            self.assertTrue(row['pulse'])
            self.assertEqual(row['events'], [])
            with self.assertRaises(ValueError):
                probe.sample(None)
            d.active_guardian.return_value = True
            health.require_fresh.return_value = dict(state='active')
            cursor = probe.sample(None)['cursor']
            self.assertEqual(probe.sample(cursor), {'same': True})
