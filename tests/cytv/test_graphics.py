"""Graphics selection trusts the explicit UHD capability, never display geometry."""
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


if __name__ == '__main__': unittest.main()
