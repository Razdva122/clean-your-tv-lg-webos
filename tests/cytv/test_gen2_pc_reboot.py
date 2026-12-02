import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cytv import gen2_pc_reboot as reboot
from cytv.errors import UserError


class Gen2RestartTests(unittest.TestCase):
    def setUp(self):
        self.kernel = '11499999-1111-2222-3333-444444444444'
        self.operation = 'b' * 32
        self.row = dict(kernel=self.kernel, uptime=2000.0, dev=99, ino=66)
        self.installer = SimpleNamespace(remote=Mock())
        self.probe = self.enterContext(patch.object(reboot, '_probe', side_effect=lambda *_: self.row.copy()))
        self.clock = self.enterContext(patch.object(reboot.time, 'monotonic', return_value=50.0))
        self.session = self.enterContext(patch.object(reboot, '_clock_session', return_value=self.kernel))
        self.proof = reboot.capture(self.installer, self.operation)

    def test_reused_kernel_id_requires_missing_marker_and_uptime_reset(self):
        self.assertFalse(reboot.changed(self.installer, self.proof))
        self.row.update(ino=None, dev=None)
        self.assertFalse(reboot.changed(self.installer, self.proof))
        self.row['uptime'] = 9
        self.assertTrue(reboot.changed(self.installer, self.proof))

    def test_late_resume_uses_lower_bound_only_from_same_pc_boot(self):
        self.clock.return_value += 5000
        self.row.update(ino=None, dev=None, uptime=4000)
        self.assertTrue(reboot.changed(self.installer, self.proof))
        self.session.return_value = None
        self.assertFalse(reboot.changed(self.installer, self.proof))

    def test_replaced_marker_refused(self):
        self.row['ino'] += 1
        with self.assertRaises(UserError):
            reboot.changed(self.installer, self.proof)

    def test_disconnect_waits_for_verified_reboot_without_resending(self):
        original = self.installer.remote
        original.run.side_effect = ConnectionResetError()
        ready = Mock()
        reconnect = Mock(side_effect=[ConnectionRefusedError(), ready, ready])
        with patch.object(reboot, 'changed', side_effect=[False, True]), patch.object(reboot.time, 'sleep'):
            reboot.restart(self.installer, reconnect, self.proof)
        original.run.assert_called_once_with('/sbin/reboot', timeout=10)
        self.assertIs(self.installer.remote, ready)
        self.assertEqual(reconnect.call_count, 3)

    def test_unknown_outcome_with_new_key_fails_without_restarting_again(self):
        reconnect = Mock(side_effect=UserError('Identity changed', reason_code='ssh-identity-unverified'))
        with patch.object(reboot.time, 'sleep'), self.assertRaises(UserError):
            reboot.restart(self.installer, reconnect, self.proof)
        self.installer.remote.run.assert_called_once()
