import inspect
import os
import shlex
import subprocess
import tempfile
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from cytv import wam_cleanup as wam
from cytv.errors import TVRejected, UserError


class CleanupTests(unittest.TestCase):
    def test_cleanup_requests_only_two_native_types_once(self):
        self.assertEqual(list(inspect.signature(wam.clean).parameters), ['remote'])
        remote = MagicMock()
        remote.luna.return_value = {'returnValue': True}
        wam.clean(remote)
        remote.luna.assert_called_once_with('com.webos.service.webappmanager/clearBrowsingData',
                                            {'types': ['cache', 'codecache']}, timeout=60)
        remote.run.assert_not_called()

    def test_rejection_malformed_reply_and_disconnect_never_retry_or_delete_files(self):
        self.assertEqual(list(inspect.signature(wam.clean).parameters), ['remote'])
        for reply in ({'returnValue': False}, {}, {'returnValue': 1}, None, UserError('remote-private-data'), OSError(), ValueError('remote-private-data'), RuntimeError('remote-private-data')):
            with self.subTest(reply=reply):
                remote = MagicMock()
                if isinstance(reply, Exception): remote.luna.side_effect = reply
                else: remote.luna.return_value = reply
                with self.assertRaises(UserError) as caught: wam.clean(remote)
                self.assertNotIn('remote-private-data', str(caught.exception))
                self.assertIn('may already have been cleared', str(caught.exception))
                self.assertEqual(remote.luna.call_count, 1)
                remote.run.assert_not_called()

    def test_other_rejections_keep_the_generic_unverified_result(self):
        uri = 'com.webos.service.webappmanager/clearBrowsingData'
        reply = {'returnValue': False, 'errorCode': 3002, 'errorText': 'Unknown data: codecache'}
        for method, change in [(uri, {'errorCode': '3002'}), (uri, {'errorCode': 3002.0}),
                               (uri, {'returnValue': True}), (uri, {'errorText': 'Unknown data: cache'}),
                               (uri, {'errorText': 'Unknown data: codecache private'}), ('other', {})]:
            with self.subTest(method=method, change=change):
                remote = MagicMock()
                remote.luna.side_effect = TVRejected('private', {**reply, **change}, method)
                with self.assertRaises(UserError) as caught:
                    wam.clean(remote)
                self.assertEqual(str(caught.exception), wam.ERROR)
                self.assertEqual(caught.exception.reason_code, 'user-error')
                remote.luna.assert_called_once()
                remote.run.assert_not_called()

    def test_inspection_reads_only_bounded_counters(self):
        self.assertTrue(hasattr(wam, 'INSPECT'), 'Native cache inspection is missing')
        remote = MagicMock()
        with patch.object(wam, '_run', return_value='CYTV_WAM_CACHE 101292 511948'):
            self.assertEqual(wam.inspect(remote), {'bytes': 101292 * 1024, 'available_kib': 511948})
        remote.luna.assert_not_called()
        for reply in ('CYTV_WAM_CACHE -1 1', 'CYTV_WAM_CACHE 1 99999999999999999999',
                      'CYTV_WAM_CACHE 1 2\nprivate-data', ''):
            with self.subTest(reply=reply), patch.object(wam, '_run', return_value=reply):
                with self.assertRaises(UserError): wam.inspect(remote)

    @unittest.skipUnless(os.name == 'posix', 'Requires POSIX shell fixture')
    def test_inspect_selects_one_profile_and_rejects_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / 'wam'
            remote = MagicMock()

            def run(command, data, timeout):
                # Model the TV's trusted system tools and ownership. Exercise the
                # actual shell payload, directory and symlink checks, and parser.
                script = shlex.split(command)[2]
                payload = script[script.index(wam.INSPECT):]
                payload = payload.replace('/var/lib/wam', str(root))
                payload = payload.replace('/usr/bin/luna-send', '/bin/sh')
                command = ("set -eu\nsafe_mode() { return 0; }\nancestors() { return 0; }\n"
                           "df() { echo 'dev 1 1 511948'; }\n" + payload)
                result = subprocess.run(['/bin/sh', '-c', command], capture_output=True, text=True)
                if result.returncode:
                    raise UserError('inspection failed')
                return result.stdout

            remote.run.side_effect = run

            def check(*folders):
                kib = sum(int(subprocess.check_output(['du', '-skx', folder]).split()[0])
                          for folder in folders)
                self.assertEqual(wam.inspect(remote), {'bytes': kib * 1024, 'available_kib': 511948})

            check()
            flat = root / 'Cache'
            flat.mkdir(parents=True)
            (flat / 'data').write_bytes(b'x' * 8192)
            check(flat)
            default = root / 'Default'
            default.mkdir()
            check()
            cache = default / 'Cache'
            code = default / 'Code Cache'
            cache.mkdir()
            code.mkdir()
            (default / 'Session Storage').mkdir()
            check(cache, code)
            cache.rename(default / 'real-cache')
            cache.symlink_to(flat)
            with self.assertRaises(UserError):
                wam.inspect(remote)
            default.rename(root / 'other')
            default.symlink_to(root / 'missing')
            with self.assertRaises(UserError):
                wam.inspect(remote)
            remote.luna.assert_not_called()


if __name__ == '__main__': unittest.main()
