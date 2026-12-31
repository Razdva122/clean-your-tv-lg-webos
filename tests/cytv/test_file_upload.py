"""Large optional assets use bounded SSH chunks and the existing digest receipt."""
import hashlib
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv.errors import UserError
from cytv.transport import SSH


class FileUploadTests(unittest.TestCase):
    def test_timed_file_upload_distinguishes_stalls_limits_and_missing_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'asset'
            path.write_bytes(b'file')
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            for case, expected in (('open', 'upload-open'), ('stall', 'upload-stalled'),
                                   ('deadline', 'upload-deadline'), ('no-receipt', 'upload-receipt'),
                                   ('late-receipt', 'upload-receipt')):
                with self.subTest(case=case):
                    now = 0
                    channel = Mock(closed=False, eof_received=False)
                    channel.recv_ready.return_value = channel.recv_stderr_ready.return_value = False
                    ssh = SSH(None)
                    ssh.channel = Mock(return_value=channel)
                    if case == 'open':
                        ssh.channel.side_effect = TimeoutError('PRIVATE')

                    def send(data):
                        nonlocal now
                        self.assertEqual(channel.settimeout.call_args.args[0], min(30, 100 - now))
                        if case == 'stall' and now:
                            raise TimeoutError('PRIVATE')
                        now += 25 if case == 'deadline' else 5
                        return 1

                    def advance(delay):
                        nonlocal now
                        now += 1

                    def late_reply(connection, timeout):
                        nonlocal now
                        self.assertEqual(timeout, 80)  # Only the remaining file budget.
                        now += timeout + 1
                        return [b'CYTV_UPLOAD_OK']

                    if case == 'late-receipt':
                        ssh.chunks = late_reply
                    channel.send.side_effect = send
                    with patch('cytv.transport.time.monotonic', side_effect=lambda: now), \
                            patch('cytv.transport.time.sleep', side_effect=advance), self.assertRaises(UserError) as caught:
                        ssh.upload_file('/tmp/asset', path, timeout=100, ack_timeout=90, expected_digest=digest)
                    self.assertEqual(caught.exception.reason_code, 'operation-timeout')
                    self.assertEqual(caught.exception.upload_boundary, expected)
                    self.assertEqual(ssh.channel.call_count, 1)
                    self.assertEqual(ssh.channel.call_args.args[1], 90)
                    self.assertEqual(channel.close.call_count, int(case != 'open'))
                    self.assertEqual(channel.shutdown_write.call_count, int(expected == 'upload-receipt'))
                    if case in ('no-receipt', 'deadline'):
                        self.assertEqual(now, 100)

    def test_streams_file_and_requires_verified_receipt(self):
        class Channel:
            def __init__(self): self.sent = []; self.closed = False; self.eof = False
            def settimeout(self, timeout): pass
            def send(self, data): self.sent.append(bytes(data)); return len(data)
            def shutdown_write(self): self.eof = True
            def close(self): self.closed = True

        with tempfile.TemporaryDirectory() as tmp:
            data = b'cytv' * 200000
            source = Path(tmp) / 'runtime.tar.gz'
            source.write_bytes(data)
            for reply in (b'CYTV_UPLOAD_OK', b'UNCONFIRMED'):
                with self.subTest(reply=reply):
                    channel, commands = Channel(), []
                    ssh = SSH(None)
                    ssh.channel = lambda command, deadline: commands.append(command) or channel
                    ssh.chunks = lambda connection, timeout: [reply]
                    if reply == b'CYTV_UPLOAD_OK':
                        ssh.upload_file('/private/runtime.tar.gz', source, timeout=600)
                    else:
                        with self.assertRaises(UserError):
                            ssh.upload_file('/private/runtime.tar.gz', source, timeout=600)
                    self.assertEqual(b''.join(channel.sent), data)
                    self.assertLessEqual(max(map(len, channel.sent)), 256 * 1024)
                    self.assertIn(hashlib.sha256(data).hexdigest(), commands[0])
                    self.assertTrue(channel.eof)
                    self.assertTrue(channel.closed)

    @unittest.skipIf(os.name == 'nt', 'Runs the actual POSIX TV upload command')
    def test_pinned_digest_accepts_only_matching_bytes_before_replacing_destination(self):
        from cytv.errors import TVCommandError

        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / 'asset', Path(tmp) / 'destination'
            source.write_bytes(b'current asset')
            expected = hashlib.sha256(source.read_bytes()).hexdigest()
            for digest in ('0' * 64, expected):
                with self.subTest(digest=digest):
                    remote = SSH(None)
                    channel = Mock()
                    captured = bytearray()
                    channel.send.side_effect = lambda data: captured.extend(data) or len(data)
                    def channel_for(command, deadline, *, session_timeout):
                        def finish():
                            result = subprocess.run(['sh', '-c', command], input=captured, capture_output=True)
                            if result.returncode:
                                raise TVCommandError(result.returncode)
                            return [result.stdout]
                        remote.chunks = lambda *_: finish()
                        return channel
                    remote.channel = channel_for
                    dest.write_bytes(b'original')
                    with patch('cytv.package.stream_sha256', side_effect=AssertionError('Repeated asset prehash')):
                        if digest == expected:
                            remote.upload_file(dest, source, expected_digest=digest, ack_timeout=90)
                            self.assertEqual(dest.read_bytes(), source.read_bytes())
                        else:
                            with self.assertRaises(TVCommandError):
                                remote.upload_file(dest, source, expected_digest=digest, ack_timeout=90)
                            self.assertEqual(dest.read_bytes(), b'original')
                    self.assertEqual(list(Path(tmp).glob('.cytv.*')), [])
                    channel.close.assert_called_once_with()

    def test_rejects_invalid_expected_digest_before_remote_io(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'asset'
            source.write_bytes(b'content')
            remote = SSH(None)
            for value in ('A' * 64, '0' * 63, 42):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    remote.upload_file('/tmp/asset', source, expected_digest=value)

    def test_rejects_symlink_source_before_opening_remote_channel(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'source'
            source.write_bytes(b'cytv')
            link = Path(tmp) / 'link'
            link.symlink_to(source)
            ssh = SSH(None)
            ssh.channel = lambda command, deadline: self.fail('Opened remote channel for indirect file')
            with self.assertRaises(ValueError):
                ssh.upload_file('/private/runtime.tar.gz', link)
