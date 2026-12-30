"""Exercise denied-service recovery using real Node/filesystem I/O, never a TV."""
import json
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest
from unittest.mock import patch

from cytv.errors import TVRejected, UserError
from cytv.operations import Installer, HELPER, HELPER_STATE


@unittest.skipIf(os.name == 'nt', 'The TV program uses POSIX ownership and permissions')
class HelperStopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / HELPER
        self.directory = self.root / 'state'
        self.directory.mkdir(parents=True, mode=0o770)
        self.directory.chmod(0o770)
        self.calls = []
        self.error = TVRejected('denied', {'returnValue': False, 'errorCode': -1},
                                'com.local.nativehome.service/disable')
        self.stuck = False
        self.node_prefix = ''
        self.shell_prefix = ''
        outer = self

        class Remote:
            def luna(self, uri, payload, timeout=30):
                outer.calls.append(uri)
                if uri.endswith('/dev/listApps'):
                    return {'apps': [{'id': HELPER}]}
                if uri.endswith('/disable') and outer.error is not None:
                    raise outer.error
                return {'returnValue': True}

            def run(self, command, data=None, timeout=30):
                outer.calls.append(command)
                if command.startswith('if [ -f '):
                    command = command.replace(HELPER_STATE, str(outer.directory)).replace('/usr/bin/node', shutil.which('node'))
                    code = data.decode().replace(HELPER_STATE, str(outer.directory))
                    return subprocess.run(['/bin/sh', '-c', outer.shell_prefix + command], input=outer.node_prefix + code,
                                          text=True, capture_output=True, check=True, timeout=timeout).stdout
                if command == '/usr/bin/node':
                    code = data.decode().replace(HELPER_STATE, str(outer.directory))
                    code = code.replace(HELPER_STATE.rsplit('/', 1)[0], str(outer.root))
                    result = subprocess.run([os.environ.get('NODE010', 'node')], input=code, text=True,
                                            capture_output=True, check=True)
                    return result.stdout
                if 'CYTV_HELPER_IDLE' in command:
                    stopped = (outer.directory / 'blocked').exists() and (outer.directory / 'control.json').exists()
                    return 'CYTV_HELPER_ACTIVE' if outer.stuck or not stopped else 'CYTV_HELPER_IDLE'
                raise AssertionError(command)

        self.installer = Installer(Remote(), None, {'edition': 'no-root'}, '.', {}, lambda *_: None)

    def test_denied_disable_latches_stop_before_confirming_processes_gone(self):
        (self.directory / 'home-control.json').write_text('{"enabled":true}')
        (self.directory / 'watchdog').write_text('retained')
        self.installer.stop_helper()
        self.assertEqual((self.directory / 'blocked').read_text(), 'stopped')
        self.assertTrue((self.directory / 'blocked').stat().st_mode & 0o020,
                        'a controller with another UID in the shared group must be able to rewrite the stop latch')
        self.assertEqual((self.directory / 'blocked').stat().st_gid, self.directory.stat().st_gid)
        self.assertEqual(json.loads((self.directory / 'control.json').read_text()), {'cmd': 'stop'})
        self.assertEqual((self.directory / 'home-control.json').read_text(), '{"enabled":true}')
        self.assertEqual((self.directory / 'watchdog').read_text(), 'retained')
        self.assertLess(self.calls.index('/usr/bin/node'), next(i for i, c in enumerate(self.calls) if 'CYTV_HELPER_IDLE' in c))

    def test_existing_stop_latch_is_preserved(self):
        (self.directory / 'blocked').write_text('existing emergency stop')
        self.installer.stop_helper()
        self.assertEqual((self.directory / 'blocked').read_text(), 'existing emergency stop')

    def test_unknown_outcome_and_other_rejection_never_trigger_fallback(self):
        for error in [UserError('timeout'), TVRejected('other', {'errorCode': -101}),
                      TVRejected('other', {'errorCode': -1})]:
            with self.subTest(error=error):
                self.error = error
                with self.assertRaises(UserError):
                    self.installer.stop_helper()
                self.assertFalse((self.directory / 'blocked').exists())
                self.assertFalse((self.directory / 'control.json').exists())

    def test_unsafe_state_or_stop_files_fail_without_touching_symlink_target(self):
        target = Path(self.tmp.name) / 'private'
        target.write_text('untouched')
        for name in ['blocked', 'control.json']:
            with self.subTest(name=name):
                link = self.directory / name
                link.symlink_to(target)
                with self.assertRaises((RuntimeError, subprocess.CalledProcessError)):
                    self.installer.stop_helper()
                self.assertEqual(target.read_text(), 'untouched')
                link.unlink()

    def test_running_or_orphaned_worker_never_confirms_stop(self):
        self.stuck = True
        with patch('cytv.operations.time.sleep'), self.assertRaises(UserError):
            self.installer.stop_helper()
        self.assertTrue((self.directory / 'blocked').exists())

    def test_root_keeps_original_failure_instead_of_using_no_root_fallback(self):
        self.installer.profile['edition'] = 'root'
        with self.assertRaises(TVRejected):
            self.installer.stop_helper()
        self.assertFalse((self.directory / 'blocked').exists())

    def test_world_writable_state_and_symlinked_state_are_refused(self):
        self.directory.chmod(0o777)
        with self.assertRaises(subprocess.CalledProcessError):
            self.installer.stop_helper()
        self.assertFalse((self.directory / 'blocked').exists())
        self.directory.chmod(0o770)
        real = self.root / 'real-state'
        self.directory.rename(real)
        self.directory.symlink_to(real, target_is_directory=True)
        with self.assertRaises(subprocess.CalledProcessError):
            self.installer.stop_helper()
        self.assertEqual(list(real.iterdir()), [])

    def test_controller_finishes_publishing_stop_during_request(self):
        self.error = None
        pid = self.directory / 'controller.pid'
        pid.write_text('123')
        # After the generation changes, the controller retains Stop by link/unlink.
        # Hold its temporary second link until the real adapter takes its snapshot.
        self.node_prefix = """
var fs = require('fs'), rename = fs.renameSync, stat = fs.lstatSync, raced = false;
fs.renameSync = function(from, to) {
    rename(from, to);
    if (!raced && to === 'stop-generation') {
        raced = true;
        fs.writeFileSync('staged-stop', 'stopped', {mode: 436});
        fs.linkSync('staged-stop', 'blocked');
        fs.unlinkSync('controller.pid');
    }
};
fs.lstatSync = function(name) {
    var info = stat(name);
    if (name === 'blocked' && info.nlink === 2) {
        fs.lstatSync = stat;
        var staging = require('path').resolve('staged-stop');
        setTimeout(function() { fs.unlinkSync(staging); }, 5);
    }
    return info;
};
"""
        self.installer.stop_helper()
        self.assertFalse(pid.exists())
        self.assertFalse((self.directory / 'staged-stop').exists())
        self.assertEqual((self.directory / 'blocked').read_text(), 'stopped')
        self.assertEqual(json.loads((self.directory / 'control.json').read_text()), {'cmd': 'stop'})

    def test_persistent_second_link_is_not_a_completed_stop(self):
        self.error = None
        (self.directory / 'controller.pid').write_text('123')
        original = self.directory / 'original'
        original.write_text('unchanged')
        os.link(original, self.directory / 'blocked')
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.installer.stop_helper()
        self.assertEqual(failure.exception.returncode, 1)
        self.assertIn('single-regular-file', failure.exception.stdout)
        self.assertEqual(original.read_text(), 'unchanged')
        self.assertFalse((self.directory / 'control.json').exists())

    def test_pid_timeout_has_distinct_status_after_successful_request(self):
        self.error = None
        (self.directory / 'controller.pid').write_text('123')
        self.shell_prefix = 'sleep() { :; }; '
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.installer.stop_helper()
        self.assertEqual(failure.exception.returncode, 124)
        self.assertEqual(failure.exception.stdout, 'CYTV_HELPER_STOP_REQUESTED')

    def test_normal_disable_uses_checked_writer_before_retaining_the_pid_wait(self):
        self.error = None
        (self.directory/'controller.pid').write_text('123')
        target = self.directory/'retained'
        target.write_text('untouched')
        (self.directory/'control.json').symlink_to(target)
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.installer.stop_helper()
        self.assertEqual(failure.exception.returncode, 1)
        self.assertEqual(target.read_text(), 'untouched')
        self.assertTrue((self.directory/'controller.pid').exists())
        self.assertFalse((self.directory/'blocked').exists())

    def test_normal_disable_without_controller_preserves_absent_helper_semantics(self):
        self.error = None
        self.installer.stop_helper()
        self.assertFalse((self.directory/'blocked').exists())
        self.assertFalse((self.directory/'control.json').exists())

    def test_absent_helper_keeps_stdin_open_until_large_stop_program_is_sent(self):
        outer = self
        class PipeRemote:
            def luna(self, uri, payload, timeout=30):
                return {'apps': []}
            def run(self, command, data=None, timeout=30):
                command = command.replace(HELPER_STATE, str(outer.directory))
                process = subprocess.Popen(['/bin/sh', '-c', command], stdin=subprocess.PIPE,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    # Model an SSH server scheduling the command before sendall.
                    # The original shell exits here; a draining shell waits for EOF.
                    try:
                        process.wait(timeout=0.1)
                    except subprocess.TimeoutExpired:
                        pass
                    try:
                        process.stdin.write(data)
                    except BrokenPipeError:
                        outer.fail('Stop shell closed stdin before the trusted program was sent')
                    process.stdin.close()
                    process.wait(timeout=timeout)
                    output = process.stdout.read()
                    outer.assertEqual(process.returncode, 0, process.stderr.read())
                    return output.decode()
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()
                    for stream in (process.stdin, process.stdout, process.stderr):
                        try:
                            stream.close()
                        except BrokenPipeError:
                            pass
        self.installer.remote = PipeRemote()
        self.installer.profile['edition'] = 'root'
        self.installer.stop_helper()
        self.assertFalse((self.directory/'blocked').exists())
        self.assertFalse((self.directory/'control.json').exists())
