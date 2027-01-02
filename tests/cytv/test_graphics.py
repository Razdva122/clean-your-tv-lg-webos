"""Check mandatory UHD capability and optional No-root compositor output."""
import unittest
from unittest.mock import Mock


class GraphicsTests(unittest.TestCase):
    def test_exact_capability_values_choose_package_resolution(self):
        from cytv import graphics
        for value, expected in [(True, '1920x1080'), ('true', '1920x1080'),
                                (False, '1280x720'), ('false', '1280x720')]:
            with self.subTest(value=value):
                self.assertEqual(graphics.resolution({'returnValue': True, 'UHD': value}), expected)

    def test_missing_rejected_and_ambiguous_capability_fail_closed(self):
        from cytv import graphics
        for info in [None, [], {}, {'UHD': True}, {'returnValue': False, 'UHD': True},
                     {'returnValue': 1, 'UHD': True},
                     *[{'returnValue': True, 'UHD': value} for value in [None, 0, 1, 'TRUE', 'False', [], {}]],
                     {'returnValue': True, 'modelName': 'OLED C3', 'width': 1920, 'height': 1080}]:
            with self.subTest(info=info), self.assertRaises(ValueError):
                graphics.resolution(info)

    def test_probe_distinguishes_real_transport_outcomes(self):
        from cytv import graphics
        from cytv.errors import UserError
        from cytv.transport import SSH

        for chunks, error, outcome, resolution in (
            ([b'{"returnValue":true}'], None, 'missing-field', None),
            ([b'{"returnValue":true,"UHD":"unexpected"}'], None, 'invalid-format', None),
            ([b'{"returnValue":"true","UHD":true}'], None, 'invalid-format', None),
            ([b'{"returnValue":true,"UHD":true,"details":null}'], None, 'invalid-format', None),
            ([b'not JSON'], None, 'invalid-format', None),
            ([b'{"returnValue":false,"errorCode":"ERROR_10"}'], None, 'service-rejected', None),
            ([b'{"returnValue":false,"details":null}'], None, 'service-rejected', None),
            ([], None, 'no-response', None),
            ([b'\n'], None, 'no-response', None),
            ([], UserError('Timed out', reason_code='operation-timeout'), 'no-response', None),
            ([], OSError('Transport unavailable'), 'request-failed', None),
            ([b'{"returnValue":true,"UHD":"true"}'], None, 'verified', '1920x1080'),
            ([b'{"returnValue":true,"UHD":false}'], None, 'verified', '1280x720'),
        ):
            with self.subTest(chunks=chunks, error=error):
                remote = Mock(root=False)
                remote.chunks.return_value = chunks
                remote.chunks.side_effect = error
                remote.luna.side_effect = lambda *args: SSH.luna(remote, *args)
                info = {}
                self.assertEqual(graphics.probe(remote, info), resolution)
                self.assertEqual(info, {'graphics_probe': outcome})
                remote.luna.assert_called_once_with(graphics.URI, {'keys': ['UHD']})
                remote.channel.return_value.close.assert_called_once_with()

    def test_compositor_output_protocol(self):
        import subprocess
        from pathlib import Path
        from cytv import compositor_output
        subprocess.run(['node', str(Path(__file__).with_name('popup-output.cjs'))],
                       input=compositor_output.PROGRAM.encode(), check=True, timeout=15)

    def test_unknown_compositor_output_keeps_hd_and_redacts_raw_data(self):
        from cytv import diagnostic_context, graphics
        for reply in ['1280x720', '1920x1080 extra', 'secret', '1920x1080\n', None, TimeoutError(), OSError(), RuntimeError()]:
            with self.subTest(reply=reply):
                remote = Mock()
                if isinstance(reply, Exception):
                    remote.run.side_effect = reply
                else:
                    remote.run.return_value = reply
                info = {}
                self.assertEqual(graphics.compositor_resolution('1280x720', {'edition': 'no-root'}, remote, info), '1280x720')
                self.assertEqual(info['compositor_output'], '1280x720' if reply == '1280x720' else 'unavailable')
                self.assertEqual(diagnostic_context.tv_summary(info)['compositor_output'], info['compositor_output'])
        self.assertEqual(diagnostic_context.tv_summary({'compositor_output': 'secret'})['compositor_output'], 'unknown')


if __name__ == '__main__': unittest.main()
