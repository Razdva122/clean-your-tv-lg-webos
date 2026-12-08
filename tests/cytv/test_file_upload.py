"""Large optional assets use bounded SSH chunks and the existing digest receipt."""
import hashlib
import os
import subprocess
from pathlib import Path
import tempfile
import unittest

from cytv.errors import UserError
from cytv.transport import SSH


class FileUploadTests(unittest.TestCase):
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
        from unittest.mock import Mock, patch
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
                    def channel_for(command, *args):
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
                            remote.upload_file(dest, source, expected_digest=digest)
                            self.assertEqual(dest.read_bytes(), source.read_bytes())
                        else:
                            with self.assertRaises(TVCommandError):
                                remote.upload_file(dest, source, expected_digest=digest)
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
