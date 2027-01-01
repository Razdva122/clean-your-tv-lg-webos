"""Offline input discovery and end-to-end IR emergency reader checks."""
import contextlib
import errno
import io
import os
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime'))
import emergency_reader as reader


MAGIC = b'LGE M-RCU - Builtin [0]'
IR = b'LGE RCU'
REAL_FSTAT = os.fstat


def taps(count, start=0):
    return b''.join(reader.EVENT.pack(2, (start + tap * 300 + offset) * 1000, 1, 773, value)
                    for tap in range(count) for offset, value in ((0, 1), (100, 0)))


class InfraredTests(unittest.TestCase):
    @contextlib.contextmanager
    def discover(self, names, capabilities=None):
        """Only kernel discovery/ioctl are modeled, descriptors are real pipes."""
        pipes = [os.pipe() for _ in names]
        paths = [Path('/dev/input/event' + str(index)) for index in range(len(names))]
        by_fd = dict(zip((pair[0] for pair in pipes), names))
        def query(fd, nr, size):
            result = bytearray(size)
            if nr == 6:
                result[:len(by_fd[fd])] = by_fd[fd]
            elif nr == 0x21:
                for key in (capabilities or {}).get(by_fd[fd], (773, 412)):
                    result[key // 8] |= 1 << (key % 8)
            return result
        def opened(path, flags):
            self.assertEqual(flags, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC | os.O_NOFOLLOW)
            return pipes[paths.index(path)][0]
        try:
            with patch.object(reader.struct, 'calcsize', side_effect=lambda fmt: 16 if fmt == '@llHHi' else 4), \
                 patch.object(reader.Path, 'iterdir', return_value=paths), \
                 patch.object(reader.os, 'open', side_effect=opened), \
                 patch.object(reader.os, 'fstat', return_value=Mock(st_mode=0o020600)), \
                 patch.object(reader, 'query', side_effect=query):
                yield pipes
        finally:
            for pair in pipes:
                for fd in pair:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    def test_ir_only_is_admitted_and_its_triple_home_reaches_the_watchdog_protocol(self):
        for names in ((IR,), (MAGIC,), (MAGIC, IR)):
            with self.subTest(names=names), self.discover(names) as pipes:
                remote = reader.open_remote()
                health_read, health_write = os.pipe()
                pending = [True]
                original_select = reader.select.select
                rounds = [0]
                def ready(readers, *args):
                    rounds[0] += 1
                    self.assertLess(rounds[0], 20, 'IR gesture was not observed')
                    if pending:
                        pending.pop()
                        os.write(pipes[-1][1], taps(3))
                    return original_select(readers, *args)
                try:
                    with patch.object(reader.select, 'select', side_effect=ready):
                        reader.observe(remote, health_write, lambda: True)
                    self.assertEqual(os.read(health_read, 128), b'READY\nESCAPE\n')
                finally:
                    os.close(health_read)
                    os.close(health_write)
                    reader.close_remote(remote)

    def test_duplicate_ir_and_missing_ir_capabilities_refuse_admission(self):
        for names, capabilities in (((IR, IR), None), ((MAGIC, MAGIC), None), ((MAGIC, IR), {IR: (773,)}),
                                    ((IR,), {IR: (412,)})):
            with self.subTest(names=names, capabilities=capabilities), self.discover(names, capabilities) as pipes:
                with self.assertRaises(ValueError):
                    reader.open_remote()
                for fd, _ in pipes:
                    with self.assertRaises(OSError):
                        REAL_FSTAT(fd)

    def test_unknown_name_and_unvalidated_abi_cannot_authorize_input(self):
        with self.discover((b'Other IR remote',)):
            with self.assertRaises(reader.InputUnavailable):
                reader.open_remote()
        with patch.object(reader.struct, 'calcsize', return_value=8):
            with self.assertRaisesRegex(ValueError, 'ARM32'):
                reader.open_remote()

    def test_a_failed_ir_open_does_not_fall_back_to_magic(self):
        with self.discover((MAGIC, IR)) as pipes:
            def opened(path, flags):
                if path.name == 'event1':
                    raise PermissionError(errno.EACCES, 'denied')
                return pipes[0][0]
            with patch.object(reader.os, 'open', side_effect=opened):
                with self.assertRaises(PermissionError):
                    reader.open_remote()
            with self.assertRaises(OSError):
                REAL_FSTAT(pipes[0][0])

    def test_events_on_different_channels_cannot_combine_into_one_triple_home(self):
        with self.discover((MAGIC, IR)) as pipes:
            remote = reader.open_remote()
            health_read, health_write = os.pipe()
            def ready(*args):
                os.write(pipes[0][1], taps(2))
                os.write(pipes[1][1], taps(1, 600) + reader.EVENT.pack(3, 0, 0, 3, 0))
                return [], [], []
            try:
                with patch.object(reader.select, 'select', side_effect=ready), contextlib.redirect_stderr(io.StringIO()):
                    reader.observe(remote, health_write, lambda: True)
                self.assertEqual(os.read(health_read, 128), b'READY\nLOST\n')
            finally:
                reader.close_remote(remote)
                os.close(health_read)
                os.close(health_write)


class InfraredRecoveryTests(unittest.TestCase):
    @contextlib.contextmanager
    def channels(self, names=(MAGIC, IR)):
        pairs = [os.pipe() for _ in names]
        remote = reader.InputChannels(dict(zip(names, (pair[0] for pair in pairs))))
        for fd in reader.input_fds(remote):
            os.set_blocking(fd, False)
        try:
            yield remote, [pair[1] for pair in pairs]
        finally:
            reader.close_remote(remote)
            for _, write in pairs:
                try:
                    os.close(write)
                except OSError:
                    pass

    def replay(self, remote, on_select, candidates=(), *, pressed=None, keys=None, missing=False, profile=False):
        def capabilities(fd, nr, size):
            bits = bytearray(size)
            for key in ((keys or {}).get(fd, (773, 412)) if nr == 0x21 else (pressed or {}).get(fd, ())):
                bits[key // 8] |= 1 << (key % 8)
            return bits
        rounds = 0
        def select_inputs(*args):
            nonlocal rounds
            rounds += 1
            self.assertLess(rounds, 20, 'Input recovery did not reach a terminal result')
            return on_select(*args)
        with patch.object(reader, 'query', side_effect=capabilities), \
             patch.object(reader.select, 'select', side_effect=select_inputs), \
             patch.object(reader, 'open_remote', side_effect=candidates) as reopen, \
             patch.object(reader.time, 'sleep'), \
             contextlib.redirect_stderr(io.StringIO()):
            # Keep real pipes for event streams and the existing health protocol.
            health_read, health = os.pipe()
            try:
                reader.observe(None if missing else remote, health,
                               lambda: not any(reader.pressed_keys(remote)), wait_input=True,
                               boot_wait=missing and not profile, recover_profile_input=profile)
                os.close(health)
                health = None
                messages = os.read(health_read, 4096).splitlines()
            finally:
                os.close(health_read)
                if health is not None:
                    os.close(health)
        return messages, reopen.call_count

    def test_channel_appearing_after_start_is_observed_without_losing_first_stream(self):
        for first, later in ((IR, MAGIC), (MAGIC, IR)):
            with self.subTest(first=first), self.channels((first,)) as (remote, writes), self.channels() as (new, extra):
                original = remote.devices[first]
                clock = [0.]
                def ready(fds, *args):
                    clock[0] += .6
                    self.assertIn(original, fds)
                    if len(fds) == 1:
                        os.write(writes[0], taps(2))
                    else:
                        os.write(extra[(MAGIC, IR).index(later)], taps(3))
                    return [], [], []
                with patch.object(reader.time, 'monotonic', side_effect=lambda: clock[0]):
                    messages, scans = self.replay(remote, ready, [new])
                self.assertEqual(messages, [b'READY', b'PING', b'ESCAPE'])
                self.assertEqual(scans, 1)
                self.assertEqual(remote.devices[first], original)

    def test_optional_scan_disconnect_after_input_loss_preserves_replacement_escape(self):
        for error, expected in ((errno.ENODEV, b'ESCAPE'), (errno.EIO, b'LOST')):
            with self.subTest(error=error), self.channels((IR,)) as (remote, _), \
                    self.channels((IR,)) as (replacement, new):
                clock = [0.]
                original = remote.devices[IR]
                read = reader.read_remote

                def ready(*args):
                    clock[0] += .6
                    return [], [], []

                def read_input(source):
                    if clock[0] and source.devices[IR] == original:
                        raise OSError(errno.ENODEV, 'active input removed')
                    return read(source)

                def rescan():
                    if remote.devices[IR] == original:
                        os.write(new[0], taps(3))
                        return replacement
                    raise OSError(error, 'optional channel scan')

                with patch.object(reader.time, 'monotonic', side_effect=lambda: clock[0]), \
                        patch.object(reader, 'read_remote', side_effect=read_input):
                    messages, scans = self.replay(remote, ready, rescan)
                self.assertEqual(scans, 2)
                self.assertEqual([frame.split()[0] for frame in messages], [b'READY', b'WAIT', expected])

    def test_optional_node_vanishing_during_key_query_cannot_renew_input_by_itself(self):
        with self.channels((IR,)) as (remote, writes), self.channels() as (candidate, _), \
                self.channels((IR,)) as (replacement, new):
            rounds = 0
            vanished = candidate.devices[MAGIC]
            state = reader.magic_button_state

            def key_state(fd):
                if fd == vanished:
                    os.close(writes[0])  # The owned stream also disappeared.
                    raise OSError(errno.ENODEV, 'candidate gone')
                return state(fd)

            def ready(*args):
                nonlocal rounds
                rounds += 1
                if rounds == 6:
                    os.write(new[0], taps(3))
                return [], [], []

            with patch.object(reader.time, 'monotonic', side_effect=lambda: .6 if rounds else 0.), \
                    patch.object(reader, 'magic_button_state', side_effect=key_state), \
                    patch.object(reader, 'recheck_acknowledged', return_value=True):
                messages, scans = self.replay(remote, ready, [candidate, replacement])
            self.assertEqual(scans, 2)
            self.assertEqual([frame.split()[0] for frame in messages],
                             [b'READY', b'PING', b'WAIT', b'CHECK', b'PING', b'ESCAPE'])
            with self.assertRaises(OSError):
                REAL_FSTAT(vanished)

    def test_either_channel_loss_waits_for_the_whole_validated_set_before_ir_escape(self):
        for lost in (0, 1):
            with self.subTest(lost=lost), self.channels() as (remote, writes), \
                 self.channels((MAGIC,)) as (incomplete, _), self.channels() as (replacement, new_writes):
                pending = [True]
                def ready(*args):
                    if pending:
                        pending.pop()
                        os.close(writes[lost])
                        os.write(new_writes[1], taps(3))
                    return [], [], []
                messages, scans = self.replay(remote, ready, [incomplete, replacement])
                self.assertEqual(scans, 2)
                self.assertEqual(messages[0], b'READY')
                self.assertTrue(all(frame.startswith(b'WAIT ') for frame in messages[1:-1]))
                self.assertEqual(messages[-1], b'ESCAPE')

    def test_recreated_ir_must_still_advertise_home_and_back(self):
        with self.channels() as (remote, writes), self.channels() as (replacement, _):
            def ready(*args):
                os.close(writes[1])
                return [], [], []
            messages, _ = self.replay(remote, ready, [replacement],
                                      keys={replacement.devices[IR]: (773,)})
            self.assertEqual(messages[0], b'READY')
            self.assertRegex(messages[1], rb'^WAIT [0-9]+$')
            self.assertEqual(messages[2:], [b'LOST'])

    def test_profile_cursor_notification_does_not_hold_input_in_wait(self):
        with self.channels() as (remote, writes):
            held = {remote.devices[MAGIC]: (1198,)}
            def ready(*args):
                os.write(writes[0], taps(3))
                return [], [], []
            messages, _ = self.replay(remote, ready, pressed=held, profile=True)
            self.assertEqual(messages, [b'READY', b'ESCAPE'])

    def test_late_magic_channel_with_cursor_does_not_lose_ir_or_mask_home(self):
        for flags, result in (((1198,), True), ((1198, 773), False)):
            with self.subTest(flags=flags), self.channels((IR,)) as (remote, _), self.channels() as (new, _):
                original = remote.devices[IR]
                bits = bytearray(256)
                for code in flags:
                    bits[code // 8] |= 1 << (code % 8)
                with patch.object(reader, 'open_remote', return_value=new), \
                        patch.object(reader, 'query', return_value=bits):
                    if result:
                        self.assertTrue(remote.discover_missing())
                    else:
                        with self.assertRaisesRegex(ValueError, 'held key'):
                            remote.discover_missing()
                self.assertEqual(MAGIC in remote.devices, result)
                self.assertEqual(remote.devices[IR], original)

    def test_cursor_exclusion_is_per_magic_channel_and_never_masks_a_button(self):
        for channel, code in ((MAGIC, 773), (MAGIC, 412),
                              (MAGIC, 352), (MAGIC, 1199)):
            with self.subTest(channel=channel, code=code), self.channels() as (remote, writes):
                held = {remote.devices[MAGIC]: [1198]}
                held.setdefault(remote.devices[channel], []).append(code)
                rounds = []
                def release(*args):
                    rounds.append(True)
                    if len(rounds) == 2:
                        held.clear()
                    if len(rounds) == 4:
                        os.write(writes[0], taps(3))
                    return [], [], []
                messages, _ = self.replay(remote, release, pressed=held, profile=True)
                self.assertEqual([frame.split()[0] for frame in messages],
                                 [b'WAIT', b'CHECK', b'PING', b'ESCAPE'])

    def test_enable_waits_for_confirm_release_and_still_recognizes_escape(self):
        for key in (28, 352):
            with self.subTest(key=key), self.channels() as (remote, writes):
                held = {remote.devices[MAGIC]: (key,)}
                elapsed = [0.]
                def clock():
                    elapsed[0] += .1
                    if elapsed[0] >= 1.1:
                        held.clear()
                    return elapsed[0]
                def ready(*args):
                    self.assertFalse(held)
                    os.write(writes[1], taps(3))
                    return [], [], []
                with patch.object(reader.time, 'monotonic', side_effect=clock):
                    messages, _ = self.replay(remote, ready, pressed=held)
                self.assertEqual(messages, [b'READY', b'ESCAPE'])

    def test_ir_bitmap_never_blocks_ready_or_counts_as_a_home_press(self):
        for profile in (False, True):
            for names in ((IR,), (MAGIC, IR)):
                with self.subTest(profile=profile, names=names), self.channels(names) as (remote, writes):
                    held = {remote.devices[IR]: (116, 773, 28, 412)}
                    batches = iter((reader.EVENT.pack(1, 0, 1, 773, 0) + taps(2), taps(1, 600)))
                    def ready(*args):
                        os.write(writes[-1], next(batches))
                        return [], [], []
                    messages, _ = self.replay(remote, ready, pressed=held, profile=profile)
                    self.assertEqual(messages[0], b'READY')
                    self.assertEqual(messages[-1], b'ESCAPE')
                    self.assertIsNone(next(batches, None))

    def test_reconnected_ir_with_stale_power_allows_check_and_escape(self):
        with self.channels() as (remote, writes), self.channels() as (new, extra):
            rounds = 0
            def ready(*args):
                nonlocal rounds
                rounds += 1
                if rounds == 1:
                    os.close(writes[1])
                if rounds == 5:
                    os.write(extra[1], taps(3))
                return [], [], []
            with patch.object(reader, 'recheck_acknowledged', return_value=True):
                messages, _ = self.replay(remote, ready, [new], profile=True,
                                           pressed={new.devices[IR]: (116,)})
            kinds = [frame.split()[0] for frame in messages]
            self.assertEqual(kinds[:3], [b'READY', b'WAIT', b'CHECK'])
            self.assertIn(b'PING', kinds[3:-1])
            self.assertEqual(kinds[-1], b'ESCAPE')

    def test_late_ir_and_recheck_skip_key_state_but_validate_capabilities(self):
        with self.channels((MAGIC,)) as (remote, _), self.channels() as (new, _):
            ir = new.devices[IR]
            def query(fd, nr, size):
                if fd == ir:
                    self.assertEqual(nr, 0x21)
                bits = bytearray(size)
                if nr == 0x21:
                    for key in (773, 412):
                        bits[key // 8] |= 1 << (key % 8)
                return bits
            with patch.object(reader, 'open_remote', return_value=new), \
                    patch.object(reader, 'query', side_effect=query) as calls:
                self.assertTrue(remote.discover_missing())
                reader.require_emergency_keys(remote)
                self.assertFalse(any(reader.pressed_keys(remote)))
                calls.assert_any_call(ir, 0x21, 128)
                calls.assert_any_call(remote.devices[MAGIC], 0x18, 256)

    def test_home_during_extended_ok_release_cancels_enable(self):
        with self.channels() as (remote, writes):
            held = {remote.devices[MAGIC]: (28,)}
            elapsed = [0.]
            def clock():
                elapsed[0] += .1
                if elapsed[0] >= 1.1 and held:
                    held.clear()
                    os.write(writes[1], taps(1))
                return elapsed[0]
            with patch.object(reader.time, 'monotonic', side_effect=clock):
                messages, _ = self.replay(remote, lambda *args: ([], [], []), pressed=held)
            self.assertFalse(held)
            self.assertEqual(messages, [b'LOST'])

    def test_ir_enodev_reopens_and_processes_fresh_escape_before_health(self):
        with self.channels() as (remote, writes), self.channels() as (replacement, new_writes):
            original_read = os.read
            old_ir = remote.devices[IR]
            disconnect = [False]
            def read(fd, size):
                if fd == old_ir and disconnect[0]:
                    raise OSError(errno.ENODEV, 'removed')
                return original_read(fd, size)
            def ready(*args):
                disconnect[0] = True
                os.write(new_writes[1], taps(3))
                return [], [], []
            with patch.object(reader.os, 'read', side_effect=read):
                messages, _ = self.replay(remote, ready, [replacement])
            self.assertEqual(messages[0], b'READY')
            self.assertTrue(all(frame.startswith(b'WAIT ') for frame in messages[1:-1]))
            self.assertEqual(messages[-1], b'ESCAPE')

    def test_dual_channel_recovery_requires_guardian_ack_before_ping(self):
        with self.channels() as (remote, writes), self.channels() as (replacement, new_writes):
            disconnected = [False]
            acknowledged = [False]
            after_ack = [0]
            def ready(*args):
                if not disconnected[0]:
                    disconnected[0] = True
                    os.close(writes[1])
                elif acknowledged[0]:
                    after_ack[0] += 1
                    if after_ack[0] == 2:
                        os.write(new_writes[1], taps(3))
                return [], [], []
            def acknowledge(stamp):
                acknowledged[0] = True
                return True
            with patch.object(reader, 'recheck_acknowledged', side_effect=acknowledge):
                messages, _ = self.replay(remote, ready, [replacement])
            self.assertEqual([frame.split()[0] for frame in messages],
                             [b'READY', b'WAIT', b'CHECK', b'PING', b'ESCAPE'])

    def test_missing_at_start_adopts_and_closes_the_whole_set(self):
        for profile in (False, True):
            with self.subTest(profile=profile), self.channels() as (replacement, writes):
                opened_fds = tuple(reader.input_fds(replacement))
                rounds = [0]
                def ready(*args):
                    rounds[0] += 1
                    # Profile CHECK needs no native acknowledgement, Qt CHECK does.
                    if rounds[0] == (3 if profile else 4):
                        os.write(writes[1], taps(3))
                    return [], [], []
                with patch.object(reader, 'recheck_acknowledged', return_value=True):
                    messages, _ = self.replay(replacement, ready, [replacement],
                                               missing=True, profile=profile)
                self.assertEqual([frame.split()[0] for frame in messages],
                                 [b'WAIT', b'CHECK', b'PING', b'ESCAPE'])
                for fd in opened_fds:
                    with self.assertRaises(OSError):
                        os.fstat(fd)

    def test_ir_gesture_does_not_span_recreated_device_instances(self):
        with self.channels() as (remote, writes), self.channels() as (replacement, new_writes):
            phase = [0]
            def ready(*args):
                if phase[0] == 0:
                    os.write(writes[1], taps(2))
                elif phase[0] == 1:
                    os.close(writes[1])
                    os.write(new_writes[1], taps(1, 600) + reader.EVENT.pack(3, 0, 0, 3, 0))
                phase[0] += 1
                return [], [], []
            messages, _ = self.replay(remote, ready, [replacement])
            self.assertEqual(messages[0], b'READY')
            self.assertEqual(messages[-1], b'LOST')
            self.assertNotIn(b'ESCAPE', messages)

    def test_ir_input_faults_revoke_health(self):
        cases = (b'bad', reader.EVENT.pack(3, 0, 0, 3, 0),
                 reader.EVENT.pack(3, 1000000, 1, 773, 1),
                 reader.EVENT.pack(3, 0, 1, 773, 3))
        for data in cases:
            with self.subTest(data=data), self.channels() as (remote, writes):
                def ready(*args):
                    os.write(writes[1], data)
                    return [], [], []
                messages, _ = self.replay(remote, ready)
                self.assertEqual(messages, [b'READY', b'LOST'])

    def test_ir_escape_after_magic_release(self):
        with self.channels() as (remote, writes):
            states = [False, True]
            def released():
                return states.pop(0) if states else True
            health_read, health_write = os.pipe()
            def ready(*args):
                os.write(writes[1], taps(3))
                return [], [], []
            try:
                with patch.object(reader.select, 'select', side_effect=ready), \
                     patch.object(reader.time, 'sleep'):
                    reader.observe(remote, health_write, released)
                self.assertEqual(os.read(health_read, 128), b'READY\nESCAPE\n')
            finally:
                os.close(health_read)
                os.close(health_write)


if __name__ == '__main__':
    unittest.main()
