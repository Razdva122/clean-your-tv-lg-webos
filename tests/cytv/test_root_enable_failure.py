"""Root enable diagnostics cross both process boundaries without remote prose."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from cytv import diagnostics, operations, state
from cytv.diagnostic_context import failure_summary
from cytv.errors import TVCommandError
from cytv.transport import SSH

ROOT = Path(__file__).resolve().parents[2]
ATTEMPT = 'b' * 32
DETAIL = {'reason': 'observer-exited', 'exception_type': 'RuntimeError'}


class EnableFailureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = state.Store(folder.name)
        self.profile = state.target('tv.local', 'root')
        self.store.begin(self.profile, 'install', stage='enable')
        self.remote = SSH.__new__(SSH)
        self.remote.channel = Mock(return_value=Mock())
        self.installer = operations.Installer(self.remote, self.store, self.profile, Path(folder.name), {})
        self.installer._selected_python = '/usr/bin/python3'
        self.installer.collect_root_diagnostics = Mock()

    def fail(self, response, action='enable'):
        def chunks(channel, timeout):
            command = self.remote.channel.call_args.args[0]
            attempt = re.search(r'CYTV_ROOT_ENABLE_ATTEMPT=([a-f0-9]{32})', command)
            raw = response(attempt[1] if attempt else None)
            for offset in range(0, len(raw), 17):
                yield raw[offset:offset+17]
            raise TVCommandError(1)
        self.remote.chunks = chunks
        self.remote.channel.reset_mock()
        with self.assertRaises(TVCommandError) as caught:
            self.installer.root_action(action)
        self.remote.channel.assert_called_once()
        self.assertNotIn('PRIVATE', str(vars(caught.exception)))
        return caught.exception

    def test_only_current_enable_accepts_fixed_fields_and_recovery_keeps_first_failure(self):
        def response(attempt):
            self.assertRegex(attempt, '^[a-f0-9]{32}$')
            self.attempt = attempt
            detail = dict(DETAIL, attempt=attempt, file='/PRIVATE', line=True, errno=9999, text='PRIVATE')
            return json.dumps(dict(returnValue=False, root_enable_failure=detail)).encode()
        error = self.fail(response)
        report = json.loads(diagnostics.create_report(self.store, 'install', self.profile,
                            'activate-root', error).read_text())
        self.assertEqual(report['ssh_command']['enable_failure'], DETAIL)
        self.assertEqual(report['reason_code'], 'ssh-command-failed')
        later = json.loads(diagnostics.create_report(self.store, 'recover', self.profile,
                           'recover', TVCommandError(1)).read_text())
        self.assertEqual(later['first_failure']['ssh_command']['enable_failure'], DETAIL)
        self.assertNotIn('enable_failure', later['observation_failure']['ssh_command'])
        for data in (report, later):
            self.assertNotIn('PRIVATE', json.dumps(data))
            self.assertNotIn(self.attempt, json.dumps(data))

    @unittest.skipUnless(os.name == 'posix', 'Local private log model')
    def test_deadline_frame_requires_current_enable_and_one_complete_marker(self):
        import hashlib
        from unittest.mock import patch
        import shlex
        from cytv.root_activation_diagnostics import collect as passive_read
        root = self.store.device_dir(self.profile).resolve()
        log = root / 'emergency.log'
        def marker(attempt, frame):
            tag = hashlib.sha256(('input-deadline:v1:' + attempt + ':' + frame).encode()).hexdigest()
            return json.dumps(dict(event='input-deadline', tag=tag)) + '\n'

        del self.installer.collect_root_diagnostics
        def collect(remote, python, cursor, **options):
            def run(command, data, timeout):
                namespace = {'__name__': 'fixture'}
                exec(data, namespace)
                before = json.loads(shlex.split(command)[-1])
                result = namespace['snapshot'](root, root, os.getuid(), before)
                if mode == 'race' and options:
                    log.write_text(marker(self.attempt, 'wait'))
                for tag in namespace.get('DEADLINE_TAGS', {}):
                    self.assertNotIn(tag, command)
                    self.assertNotIn(tag, json.dumps(result))
                self.assertNotIn('input-deadline', json.dumps(result))
                return json.dumps(result)
            return passive_read(Mock(run=run), python, cursor, **options)
        for mode in ('wait', 'late-ping', 'old', 'wrong', 'partial', 'conflict', 'duplicate',
                     'parallel', 'race', 'rotated', 'append', 'unrelated'):
            with self.subTest(mode=mode), patch('cytv.root_activation_diagnostics.collect', side_effect=collect) as read:
                log.unlink(missing_ok=True)
                if mode in ('old', 'rotated', 'append'):
                    log.write_text(marker(ATTEMPT, 'wait'))
                    log.chmod(0o600)
                def response(attempt):
                    self.attempt = attempt
                    if mode == 'rotated':
                        log.replace(root / 'previous.log')
                    record = marker(attempt, 'wait')
                    content = {'old': '', 'race': '', 'wrong': marker(ATTEMPT, 'wait'),
                               'parallel': marker(ATTEMPT, 'late-ping') + record, 'partial': record.rstrip(),
                               'duplicate': record * 2, 'conflict': record + marker(attempt, 'late-ping'),
                               'late-ping': marker(attempt, 'late-ping')}.get(mode, record)
                    with log.open('a') as output:
                        output.write(content)
                    log.chmod(0o600)
                    detail = dict(DETAIL, reason='observer-not-ready', deadline_frame='wait',
                                  attempt=ATTEMPT if mode == 'unrelated' else attempt)
                    return json.dumps(dict(returnValue=False, root_enable_failure=detail)).encode()

                error = self.fail(response)
                self.assertEqual(read.call_count, 2)
                if mode == 'unrelated':
                    self.assertFalse(hasattr(error, 'root_enable_failure'))
                    continue
                expected = {'wait': 'wait', 'late-ping': 'late-ping', 'append': 'wait'}.get(mode, 'unknown')
                self.assertEqual(error.root_enable_failure['deadline_frame'], expected)
                report = json.loads(diagnostics.create_report(self.store, 'install', self.profile,
                    'activate-root', error, self.installer.tv_info).read_text())
                self.assertEqual(report['ssh_command']['enable_failure']['deadline_frame'], expected)
                self.assertEqual(report['first_failure']['ssh_command']['enable_failure']['deadline_frame'], 'wait')
                self.assertNotIn(self.attempt, json.dumps(report))
                self.assertNotIn('deadline_tags', json.dumps(report))
                self.assertNotRegex(json.dumps(report), '[a-f0-9]{64}')
                self.assertEqual(report['reason_code'], 'ssh-command-failed')

    def test_unrelated_or_malformed_failures_keep_the_original_error(self):
        for action, response in (
                ('status', lambda _: dict(returnValue=False, root_enable_failure=dict(DETAIL, attempt=ATTEMPT))),
                ('enable', lambda _: dict(returnValue=False, root_enable_failure=dict(DETAIL, attempt=ATTEMPT))),
                ('enable', lambda a: dict(returnValue=True, root_enable_failure=dict(DETAIL, attempt=a))),
                ('enable', lambda a: dict(returnValue=False, root_enable_failure=dict(DETAIL, attempt=a, reason='PRIVATE'))),
                ('enable', lambda a: dict(returnValue=False, root_enable_failure=dict(DETAIL, attempt=a), pad='x'*4096)),
                ('enable', lambda _: dict(returnValue=False, error='PRIVATE'))):
            error = self.fail(lambda a: json.dumps(response(a)).encode(), action)
            self.assertEqual(error.exit_status, 1)
            self.assertFalse(hasattr(error, 'root_enable_failure'))

    def test_history_revalidates_action_and_callsite(self):
        command = dict(root_action='enable', root_boundary='driver', exit_status=1,
                       enable_failure=dict(DETAIL, file='emergency_trial.py', line=208, errno=13,
                                           attempt=ATTEMPT, raw='PRIVATE'))
        safe = failure_summary({'ssh_command': command})['ssh_command']
        self.assertEqual(safe['enable_failure'], dict(DETAIL, file='emergency_trial.py', line=208, errno=13))
        legacy = dict(DETAIL, reason='observer-not-ready')
        original = dict(command, enable_failure=legacy)
        self.assertEqual(failure_summary({'ssh_command': original})['ssh_command'], original)
        for reason, expected in [('observer-not-ready', 'unknown'), ('guardian-expired', None)]:
            invalid = dict(command, enable_failure=dict(DETAIL, reason=reason, deadline_frame='PRIVATE'))
            projected = failure_summary({'ssh_command': invalid})['ssh_command']['enable_failure']
            self.assertEqual(projected.get('deadline_frame'), expected)
        for change in (dict(root_action='restore'), dict(root_boundary='python-select'),
                       dict(exit_status=True), dict(enable_failure=dict(DETAIL, exception_type='PRIVATE'))):
            self.assertNotIn('enable_failure', failure_summary({'ssh_command': dict(command, **change)})['ssh_command'])

    @unittest.skipUnless(os.name == 'posix', 'TV runtime uses fcntl')
    def test_driver_bounds_child_reply_and_preserves_known_health_refusal(self):
        program = r"""
import json, subprocess, sys
sys.path[:0] = ['root-edition/runtime', 'root-edition']
import cli, deploy, profile_plan
from persistent_health import HealthContextError
def failed(raw):
    return deploy.enable_failure(subprocess.CalledProcessError(1, ['PRIVATE'], output=raw))
reply = cli.runtime_failure('enable', HealthContextError('failsafe-present'))
assert failed(json.dumps(reply).encode())['reason'] == 'failsafe-present'
for raw in (b'PRIVATE', b'\xff', b'['*2000, json.dumps(dict(reply, returnValue=True)).encode(),
            json.dumps(dict(reply, extra='PRIVATE'*1024)).encode()):
    detail = failed(raw)
    assert detail['reason'] == 'child-no-diagnostic' and 'PRIVATE' not in str(detail)
try:
    profile_plan.plan({'returnValue': False}, 'PRIVATE')
except ValueError as exc:
    detail = cli.runtime_failure('enable', exc)['root_enable_failure']
    assert detail['file'] == 'profile_plan.py' and detail['line'] > 0
    assert 'root_enable_failure' not in cli.runtime_failure('restore', exc)
else:
    raise AssertionError('Expected profile refusal')
"""
        subprocess.run([sys.executable, '-B', '-c', program], cwd=ROOT, check=True, timeout=10)

    @unittest.skipUnless(os.name == 'posix', 'TV runtime uses fcntl')
    def test_real_runtime_and_driver_distinguish_two_exit_one_failures(self):
        program = r"""
import json, subprocess, sys
from unittest.mock import patch
sys.path[:0] = ['root-edition/runtime', 'root-edition']
import cli, deploy, transport
from cytv import root_action_failure as host
for field in ('ENABLE_REASONS', 'ENABLE_TYPES', 'ENABLE_FILES'):
    assert set(getattr(transport, field)) == set(getattr(host, field))
try:
    exec(compile('raise RuntimeError(message)', 'bounded_profile_trial.py', 'exec'), {'message': sys.argv[1]})
except RuntimeError as error:
    reply = cli.runtime_failure('enable', error)
assert 'PRIVATE' not in json.dumps(reply)
reply['root_enable_failure']['text'] = 'PRIVATE'
failure = subprocess.CalledProcessError(1, ['PRIVATE'], output=json.dumps(reply).encode())
sys.argv = ['deploy.py', 'enable']
with patch.object(deploy, 'require_device'), patch.object(deploy, 'python_command', return_value=sys.executable), patch.object(subprocess, 'run', side_effect=failure):
    deploy.entrypoint()
"""
        for message, reason in [('Candidate readback mismatch: PRIVATE', 'candidate-readback-mismatch'),
                                ('Emergency observer failed before activation', 'observer-exited'),
                                ('PRIVATE', 'runtime-error')]:
            def response(attempt):
                result = subprocess.run([sys.executable, '-B', '-c', program, message], cwd=ROOT,
                    env=dict(os.environ, CYTV_ROOT_ENABLE_ATTEMPT=attempt), capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertNotIn(b'PRIVATE', result.stdout)
                return result.stdout
            error = self.fail(response)
            self.assertEqual(error.root_enable_failure, dict(reason=reason, exception_type='RuntimeError',
                                                            file='bounded_profile_trial.py', line=1))
