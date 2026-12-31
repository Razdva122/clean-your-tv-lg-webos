"""Recover the retained #892 update with the unchanged standalone manager."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT.parent), str(ROOT / 'runtime')]

from installation import Ownership
from observed_install import OutcomeUnknown
import test_update_core
from test_update_core import profile
from updater.core import Manager
from updater.store import Store


class RootUpdateRecoveryTests(unittest.TestCase):
    def setUp(self):
        fixture = test_update_core.UpdateTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        self.store, self.device, self.manager = fixture.store, fixture.io, fixture.m
        self.root = Path(self.store.root)
        self.audit = Store(self.root / 'install-recovery', uid=os.getuid())
        self.device.root_state = self.root / 'clean-your-tv-root'
        self.owner = Ownership(Store(self.root / 'clean-your-tv-installation', uid=os.getuid()))
        self.device.app = 'com.cleanyourtv.root.preview'
        self.device.prior.update(version='0.24.2', size=10, local=True)
        self.device.candidate.update(version='0.26.0', size=20, proof={})
        self.device.version = '0.24.2'
        self.device.cached = lambda item: self.root / 'cache' / (item['sha256'] + '.ipk')
        self.device.integrity = lambda: None
        self.device.require_components = lambda: None
        self.store.write('current', self.device.prior)

        self.manager.install('0.26.0', profile())
        self.device.install = self.interrupted_install
        with self.assertRaises(KeyboardInterrupt):
            fixture.advance('awaiting-launch')
        self.manager = Manager(self.store, self.device)
        self.original = self.manager.reconcile()
        self.assertEqual('recovery-required', self.original['phase'])
        self.assertIsNone(self.original['installEvidence']['terminal'])
        self.assertEqual('0.24.2', self.manager.restore_profile()['version'])
        with self.owner.operation('root-update', 'transaction.json') as record:
            self.owner.stage(record, 'recovery-required')
        self.eligible = True
        self.lose_receipt = False
        self.busy_before_submission = False
        self.submissions = 0

    def interrupted_install(self, candidate, submitted, _terminal):
        submitted({'package': str(self.device.cached(candidate)), 'version': candidate['version']})
        self.device.version = candidate['version']
        raise KeyboardInterrupt('power lost after replacement')

    def prepare(self, device, tx, audit):
        self.assertEqual(self.original, tx)
        self.assertIs(self.device, device)
        self.assertEqual(self.audit.root, audit.root)
        if not self.eligible:
            raise ValueError('Verified installer and stock Home required')

    def observe(self, app, path, *, timeout, on_ready, on_accepted):
        self.assertEqual(self.device.app, app)
        self.assertEqual(str(self.device.cached(self.original['candidate'])), path)
        if self.busy_before_submission:
            raise OutcomeUnknown('installer became busy before submission')
        on_ready()
        self.assertEqual('installing', self.manager.status()['phase'])
        self.assertIsNotNone(self.manager.status()['installRecovery'])
        self.submissions += 1
        if self.lose_receipt:
            raise OutcomeUnknown('new terminal evidence lost')
        return {'completed': True, 'event': {
            'id': app, 'statusValue': 30, 'details': {'packageId': app,
                'client': 'com.webos.lunasend-42',
                'ipkFile': '/var/lib/clean-your-tv-installer/cytv-root-install-repair/package.ipk'}}}

    def load_program(self):
        from cytv.root_update_recovery import SCRIPT
        namespace = {}
        exec(compile(SCRIPT, 'root-update-recovery', 'exec'), namespace)
        return namespace

    def recover(self):
        namespace = self.load_program()
        namespace['prepare_recovery'] = self.prepare
        return namespace['recover_update'](
            self.manager, self.device, self.store, self.owner, lambda: None,
            self.device.app, self.observe, lambda: None)

    def test_recovers_lost_terminal_event_without_losing_the_profile(self):
        original = self.original
        resumed = self.recover()
        self.assertEqual('awaiting-launch', resumed['phase'])
        self.assertEqual(original['id'], resumed['id'])
        self.assertEqual(original['profileDigest'], resumed['profileDigest'])
        self.assertEqual(original, self.audit.read(resumed['installRecovery']))
        self.assertTrue(resumed['installEvidence']['terminal']['success'])
        self.assertEqual('awaiting-launch', self.owner.status()['stage'])
        self.assertEqual(resumed, self.recover())
        self.assertEqual(1, self.submissions)

        self.assertEqual('verifying', self.manager.run()['phase'])
        self.assertEqual('0.26.0', self.manager.restore_profile()['version'])
        self.assertEqual(profile(), self.manager.restore_profile()['profile'])
        self.manager.ready(original['id'], '0.26.0')
        self.manager.confirm(original['id'], '0.26.0')
        result = self.manager.run()
        self.assertEqual('complete', result['phase'])
        self.assertEqual('0.26.0', self.store.read('current')['version'])
        wait = self.load_program()['wait_for_recovery']
        lease = self.owner.status()['id']
        with self.assertRaisesRegex(ValueError, 'requires inspection'):
            wait(self.manager, resumed, self.owner, lease, timeout=0)
        self.device.finish(result)
        with self.assertRaisesRegex(ValueError, 'requires inspection'):
            wait(self.manager, resumed, self.owner, lease, timeout=0)
        # Interrupted after the Home receipt but before the ownership commit.
        self.recover()
        self.assertEqual('complete', wait(self.manager, resumed, self.owner, lease, timeout=0))
        self.assertEqual(1, self.submissions)

    def test_confirm_can_follow_ready_while_worker_polls_verification(self):
        import io
        import json
        import time
        from contextlib import ExitStack
        import installation
        from updater import cli

        resumed = self.recover()
        self.assertEqual('verifying', self.manager.run()['phase'])
        payload = json.dumps(dict(transaction=resumed['id'], version='0.26.0')).encode()
        with ExitStack() as patches:
            patches.enter_context(patch.object(cli.os, 'geteuid', return_value=0))
            patches.enter_context(patch.object(cli, 'Store', return_value=self.store))
            patches.enter_context(patch.object(cli, 'Device', return_value=self.device))
            patches.enter_context(patch.object(cli, 'spawn_worker'))
            patches.enter_context(patch.object(installation, 'Ownership',
                side_effect=lambda **opts: Ownership(self.owner.store, **opts)))
            device_operation = installation.device_operation

            def guard(*args, **kwargs):
                return device_operation(*args, read=lambda path: self.manager.status()
                    if path == installation.JOURNALS['root-update'][0] else None, **kwargs)
            patches.enter_context(patch.object(installation, 'device_operation', guard))

            def request(method):
                with patch.object(sys, 'argv', ['run-updater.py', method]), \
                     patch.object(sys, 'stdin', buffer=io.BytesIO(payload)):
                    return cli.main()

            self.assertEqual(resumed['id'], request('ready')['transaction'])
            with ExitStack() as worker:
                worker.enter_context(self.owner._lock(create=True))
                with patch.object(time, 'sleep', side_effect=lambda _: worker.close()) as wait:
                    self.assertEqual(resumed['id'], request('confirm')['transaction'])
                    wait.assert_called_once()
            self.assertEqual('complete', self.manager.run()['phase'])
            self.assertEqual(1, self.submissions)

    def test_original_update_rollback_without_archive_reports_missing_terminal(self):
        tx = self.manager.status()
        tx['installEvidence']['terminal'] = {'success': True}
        self.manager._save(tx, 'awaiting-launch')

        # Exercise the updater's file-based loader even when discovery has
        # already imported the unrelated runtime/provision.py as provision.
        import hashlib
        import json
        from unittest.mock import MagicMock
        import importlib.util
        from updater.device import Device

        spec = importlib.util.spec_from_file_location('fixture_provision', ROOT / 'provision.py')
        support = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(support)
        original = {'service': 'Exec=/usr/bin/run-js-service -n ' + str(support.SERVICE),
                    'role': json.dumps({'appId': support.NAME}), 'client': '{}', 'api': '{}'}
        installed = support.plan(original)
        files = {str(path): {'original': original[key],
                             'original_sha256': hashlib.sha256(original[key].encode()).hexdigest(),
                             'installed_sha256': hashlib.sha256(installed[key]).hexdigest()}
                 for key, path in support.FILES.items()}
        device = Device(self.store, code=ROOT, root_state=self.device.root_state)
        reads = {path: installed[key] for key, path in support.FILES.items()}
        reads[device.root_state / 'ls2-provision-snapshot.json'] = json.dumps({'files': files}).encode()
        self.device.verify_installed = lambda manifest: device.repair_registration()
        child = MagicMock()
        child.poll.return_value = 0
        reply = b'{"returnValue":false,"errorText":"Permission denied PRIVATE"}'
        with patch('updater.device.safe_bytes', side_effect=lambda path, **kw: reads[path]), \
                patch.object(Path, 'is_file', return_value=True), patch('subprocess.run'), \
                patch('subprocess.Popen', return_value=child) as start, \
                patch('select.select', return_value=([child.stdout], [], [])), \
                patch('os.read', return_value=reply):
            rejected = self.manager.run()
        start.assert_called_once()
        self.assertEqual(['luna://' + support.NAME + '/status', '{}'], start.call_args.args[0][-2:])
        self.assertEqual('rolling-back', rejected['phase'])
        self.assertEqual('Recovery RPC failed: negative-reply', rejected['error'])
        self.assertEqual({'phase': 'awaiting-launch', 'reason': 'permission-denied'},
                         rejected['candidateStatusFailure'])
        self.assertNotIn('PRIVATE', json.dumps(rejected))
        # A rejected launch alone does not establish a submitted rollback.
        with self.assertRaisesRegex(ValueError, 'Missing original interrupted'):
            self.recover()
        with self.assertRaises(KeyboardInterrupt):
            self.manager.run()
        # Desktop recovery may acquire the worker lock before boot reconciliation.
        interrupted = self.manager.status()
        self.assertEqual('rolling-back', interrupted['phase'])
        self.assertIsNotNone(interrupted['rollbackEvidence']['submitted'])
        self.assertIsNone(interrupted['rollbackEvidence']['terminal'])
        with self.assertRaisesRegex(ValueError, 'outcome unknown') as error:
            self.recover()
        self.assertEqual('root-update-rollback-outcome-unknown', error.exception.reason)
        self.assertEqual(interrupted, self.manager.status())
        self.assertEqual(0, self.submissions)

        pending = self.manager.reconcile()
        self.assertEqual('recovery-required', pending['phase'])
        self.assertNotIn('installRecovery', pending)
        self.assertEqual({'phase': 'awaiting-launch', 'reason': 'permission-denied'},
                         pending['candidateStatusFailure'])
        self.assertIn('installer outcome unknown', pending['error'])
        with self.assertRaisesRegex(ValueError, 'outcome unknown') as error:
            self.recover()
        self.assertEqual('root-update-rollback-outcome-unknown', error.exception.reason)
        self.assertEqual(pending, self.manager.status())
        self.assertEqual(0, self.submissions)
        self.assertFalse(self.owner.status()['terminal'])

    def interrupted_rollback(self):
        resumed = self.recover()
        verifying = self.manager.run()
        self.manager.ready(resumed['id'], '0.26.0')
        self.device.time = verifying['deadline']
        self.assertEqual('rolling-back', self.manager.run()['phase'])
        self.device.install = self.interrupted_install
        with self.assertRaises(KeyboardInterrupt):
            self.manager.run()
        self.manager = Manager(self.store, self.device)
        wait = self.load_program()['wait_for_recovery']
        with self.assertRaisesRegex(ValueError, 'requires inspection') as error:
            wait(self.manager, resumed, self.owner, self.owner.status()['id'], timeout=5,
                 sleep=lambda _: self.manager.reconcile())
        self.assertEqual('root-update-rollback-outcome-unknown', error.exception.reason)
        pending = self.manager.status()
        self.assertEqual('recovery-required', pending['phase'])
        self.assertEqual('0.24.2', self.device.version)
        self.assertTrue(pending['rollbackAttempted'])
        self.assertIsNone(pending['rollbackEvidence']['terminal'])
        self.owner.stage(self.owner.status(), 'recovery-required')
        self.device.screensaver_pending = lambda tx: False
        return resumed, pending

    def test_lost_rollback_terminal_is_reported_without_replaying_install(self):
        resumed, pending = self.interrupted_rollback()
        with self.assertRaisesRegex(ValueError, 'requires inspection') as error:
            self.recover()
        self.assertEqual('root-update-rollback-outcome-unknown', error.exception.reason)
        wait = self.load_program()['wait_for_recovery']
        with self.assertRaisesRegex(ValueError, 'requires inspection') as error:
            wait(self.manager, resumed, self.owner, self.owner.status()['id'], timeout=0)
        self.assertEqual('root-update-rollback-outcome-unknown', error.exception.reason)
        self.assertEqual(pending, self.manager.status())
        self.assertEqual(1, self.submissions)

    def rollback_result(self):
        app = self.device.app
        return {'completed': True, 'event': {
            'id': app, 'statusValue': 30, 'details': {'packageId': app,
                'client': 'com.webos.lunasend-99',
                'ipkFile': '/var/lib/clean-your-tv-installer/cytv-root-install-old/package.ipk'}}}

    def rollback_recovery(self, observer=None):
        namespace = self.load_program()

        def prepare(device, tx, audit, *, rollback):
            self.assertTrue(rollback)
            self.assertEqual(self.manager.status(), tx)

        def legacy(app, path, *, timeout, on_ready, on_accepted):
            self.assertEqual(str(self.device.cached(self.original['prior'])), path)
            on_ready()
            self.submissions += 1
            if self.lose_receipt:
                raise OutcomeUnknown('lost rollback receipt')
            return self.rollback_result()

        namespace['prepare_recovery'] = prepare
        return namespace['recover_update'](
            self.manager, self.device, self.store, self.owner, lambda: None,
            self.device.app, observer or legacy, lambda: None, rollback=True)

    def test_explicit_legacy_rollback_recovery_needs_new_terminal_and_prior_ready(self):
        _, pending = self.interrupted_rollback()
        saved = self.rollback_recovery()
        self.assertEqual(pending, self.audit.read(saved['rollbackRecovery']))
        self.assertEqual('rolling-back', saved['phase'])
        self.assertEqual('com.webos.lunasend-99',
                         saved['rollbackEvidence']['terminal']['event']['details']['client'])
        self.assertEqual('verifying-rollback', self.manager.run()['phase'])
        self.assertEqual('verifying-rollback', self.manager.run()['phase'])
        self.assertEqual(profile(), self.manager.restore_profile()['profile'])
        self.manager.ready(saved['id'], '0.24.2')
        result = self.manager.run()
        self.assertEqual('rolled-back', result['phase'])
        self.device.finish(result)
        self.recover()
        self.assertTrue(self.owner.status()['terminal'])
        self.assertEqual(2, self.submissions)

    def test_explicit_rollback_never_replays_unknown_or_mismatched_submission(self):
        with self.assertRaisesRegex(ValueError, 'archive required'):
            self.rollback_recovery()
        _, pending = self.interrupted_rollback()
        import copy
        changed = copy.deepcopy(pending)
        changed['rollbackEvidence']['submitted']['package'] = 'another.ipk'
        self.store.write('transaction', changed)
        with self.assertRaisesRegex(ValueError, 'Interrupted rollback'):
            self.rollback_recovery()
        self.store.write('transaction', pending)
        self.lose_receipt = True
        with self.assertRaisesRegex(ValueError, 'outcome unknown'):
            self.rollback_recovery()
        with self.assertRaisesRegex(ValueError, 'Interrupted rollback'):
            self.rollback_recovery()
        self.assertEqual(2, self.submissions)
        self.assertEqual('recovery-required', self.manager.run()['phase'])
        self.assertIsNone(self.manager.status()['rollbackEvidence']['terminal'])

    def test_rollback_requires_fresh_observer_result(self):
        _, pending = self.interrupted_rollback()

        def busy(*args, **kwargs):
            raise OutcomeUnknown('busy before submission')

        with self.assertRaises(OutcomeUnknown):
            self.rollback_recovery(busy)
        self.assertEqual(pending, self.manager.status())

        def stale(app, path, *, timeout, on_ready, on_accepted):
            on_ready()
            return {'completed': True, 'event': pending['installEvidence']['terminal']['event']}

        with self.assertRaisesRegex(ValueError, 'outcome unknown'):
            self.rollback_recovery(stale)
        self.assertIsNone(self.manager.status()['rollbackEvidence']['terminal'])
        with self.assertRaisesRegex(ValueError, 'Interrupted rollback'):
            self.rollback_recovery()

    def test_rollback_rejects_missing_ready_and_pending_companion(self):
        _, pending = self.interrupted_rollback()
        self.device.screensaver_pending = lambda tx: True
        with self.assertRaisesRegex(ValueError, 'Interrupted rollback'):
            self.rollback_recovery()
        self.device.screensaver_pending = lambda tx: False
        (self.root / ('ready-' + pending['id'] + '.json')).unlink()
        with self.assertRaisesRegex(ValueError, 'Interrupted rollback'):
            self.rollback_recovery()
        self.assertEqual(pending, self.manager.status())
        self.assertEqual(1, self.submissions)

    def test_rollback_completion_survives_observer_cleanup_interruption(self):
        self.interrupted_rollback()

        def observe(app, path, *, timeout, on_ready, on_accepted, on_completed):
            on_ready()
            on_completed(self.rollback_result())
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.rollback_recovery(observe)
        self.assertEqual('rolling-back', self.recover()['phase'])
        self.assertEqual('verifying-rollback', self.manager.run()['phase'])

    def test_retry_is_available_until_the_observer_submits(self):
        self.busy_before_submission = True
        with self.assertRaisesRegex(OutcomeUnknown, 'busy before submission'):
            self.recover()
        self.assertEqual(self.original, self.manager.status())
        self.assertEqual(0, self.submissions)
        self.busy_before_submission = False
        self.assertEqual('awaiting-launch', self.recover()['phase'])
        self.assertEqual(1, self.submissions)

    def test_second_lost_receipt_keeps_original_and_never_resubmits(self):
        self.lose_receipt = True
        with self.assertRaisesRegex(ValueError, 'outcome unknown') as error:
            self.recover()
        self.assertEqual('root-update-install-outcome-unknown', error.exception.reason)
        pending = self.manager.reconcile()
        self.assertEqual('recovery-required', pending['phase'])
        self.assertEqual(self.original, self.audit.read(pending['installRecovery']))
        self.assertIsNone(pending['installEvidence']['terminal'])
        with self.assertRaisesRegex(ValueError, 'outcome unknown'):
            self.recover()
        self.assertEqual(1, self.submissions)
        self.assertFalse(self.owner.status()['terminal'])

    def test_refused_preflight_does_not_touch_original_transaction(self):
        self.eligible = False
        with self.assertRaisesRegex(ValueError, 'stock Home'):
            self.recover()
        self.assertEqual(self.original, self.manager.status())
        self.assertEqual(0, self.submissions)

    def test_restart_requires_matching_reservation_and_different_kernel(self):
        ids = ('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222')
        transaction = self.original['id']
        namespace = self.load_program()
        reports = {
            'update-block.json': namespace['encode']({'transaction': transaction}),
            'update-home-resume.json': namespace['encode']({
                'transaction': transaction, 'boot': ids[0] + ':session-' + 'a' * 32,
                'suspended': None, 'suspend_result': 'absent', 'attempted': False}),
        }
        namespace['read'] = lambda path: reports[path.name]
        check = namespace['stopped_before_recovery']
        with self.assertRaisesRegex(ValueError, 'Verified restart'):
            check(self.device, transaction, ids[0])
        check(self.device, transaction, ids[1])
        reports['update-block.json'] = b'{}'
        with self.assertRaisesRegex(ValueError, 'Home reservation'):
            check(self.device, transaction, ids[1])

    def test_snapshot_restart_requires_a_new_match_from_the_root_boot_hook(self):
        namespace = self.load_program()
        kernel = '11111111-1111-1111-1111-111111111111'
        previous = kernel + ':session-' + 'a' * 32
        current = kernel + ':session-' + 'b' * 32
        transaction = self.original['id']
        root = self.device.root_state
        root.mkdir()
        boot_dir = self.root / 'boot-state'
        boot_dir.mkdir(mode=0o700)
        mounts = self.root / 'mounts'
        namespace.update(BOOT_STATE=boot_dir, PROC_MOUNTS=mounts)

        def save(path, value):
            path.write_bytes(namespace['encode'](value))

        ticket = {'transaction': transaction, 'boot': previous,
                  'suspended': None, 'suspend_result': 'absent', 'attempted': False}
        save(root / 'update-block.json', {'transaction': transaction})
        save(root / 'update-home-resume.json', ticket)
        mounts.write_text('tmpfs /tmp tmpfs rw 0 0\n')
        check = namespace['stopped_before_recovery']
        with self.assertRaisesRegex(ValueError, 'Verified restart'):
            check(self.device, transaction, kernel)

        save(boot_dir / 'session.json', {'version': 1, 'kernel': kernel, 'token': 'b' * 32})
        save(boot_dir / 'normal.json', {'version': 1, 'boot': previous})
        with self.assertRaisesRegex(ValueError, 'Verified restart'):
            check(self.device, transaction, kernel)

        save(boot_dir / 'normal.json', {'version': 1, 'boot': current})
        self.assertEqual((None, current), check(self.device, transaction, kernel))
        mounts.write_text('dev /tmp ext4 rw 0 0\n')
        with self.assertRaisesRegex(ValueError, 'Verified restart'):
            check(self.device, transaction, kernel)
        mounts.write_text('tmpfs /tmp tmpfs rw 0 0\n')
        for mode, marker, original in (
                (0o1777, current, previous), (0o700, previous, previous),
                (0o700, current, kernel), (0o700, current, current)):
            with self.subTest(mode=mode, marker=marker, original=original):
                boot_dir.chmod(mode)
                save(boot_dir / 'normal.json', {'version': 1, 'boot': marker})
                save(root / 'update-home-resume.json', dict(ticket, boot=original))
                with self.assertRaisesRegex(ValueError, 'Verified restart'):
                    check(self.device, transaction, kernel)

    def test_snapshot_restart_without_root_startup_uses_independent_witness(self):
        namespace = self.load_program()
        kernel = '11111111-1111-1111-1111-111111111111'
        transaction = self.original['id']
        root = self.device.root_state
        root.mkdir()
        mounts = self.root / 'mounts'
        mounts.write_text('tmpfs /run tmpfs rw 0 0\n')
        namespace.update(RESTART_ROOT=self.root, BOOT_STATE=self.root / 'absent', PROC_MOUNTS=mounts)
        (root / 'update-block.json').write_bytes(namespace['encode']({'transaction': transaction}))
        (root / 'update-home-resume.json').write_bytes(namespace['encode']({
            'transaction': transaction, 'boot': kernel + ':session-' + 'a' * 32,
            'suspended': None, 'suspend_result': 'absent', 'attempted': False}))
        check = namespace['stopped_before_recovery']
        namespace['boot_uptime'] = lambda: 20000
        proof_name = 'restart-' + transaction
        marker = self.root / 'clean-your-tv-root-update' / (proof_name + '.json')

        with self.assertRaises(namespace['RestartRequired']):
            check(self.device, transaction, kernel, audit=self.audit)
        self.assertTrue(marker.exists())
        self.assertEqual(self.original, self.manager.status())

        namespace['boot_uptime'] = lambda: 10000
        with self.assertRaises(namespace['RestartRequired']):
            check(self.device, transaction, kernel, audit=self.audit)
        marker.unlink()
        namespace['boot_uptime'] = lambda: 21000
        namespace['HOST_RESTART_ELAPSED'] = (self.audit.read(proof_name)['token'], 1000)
        with self.assertRaises(namespace['RestartRequired']):
            check(self.device, transaction, kernel, audit=self.audit)
        self.assertTrue(marker.exists())
        self.assertEqual(21000, self.audit.read(proof_name)['uptime'])
        self.assertFalse(self.audit.read(proof_name)['verified'])

        # Crash after saving intent but before publishing the volatile marker.
        self.audit.write(proof_name, dict(self.audit.read(proof_name), armed=False))
        marker.unlink()
        namespace['boot_uptime'] = lambda: 11000
        with self.assertRaises(namespace['RestartRequired']):
            check(self.device, transaction, kernel, audit=self.audit)
        self.assertTrue(self.audit.read(proof_name)['armed'])
        self.assertFalse(self.audit.read(proof_name)['verified'])
        marker.unlink()
        namespace['HOST_RESTART_ELAPSED'] = None
        namespace['boot_uptime'] = lambda: 10000
        self.assertEqual((None, kernel), check(self.device, transaction, kernel, audit=self.audit))
        self.assertTrue(self.audit.read(proof_name)['verified'])
        namespace['boot_uptime'] = lambda: 30000
        self.assertEqual((None, kernel), check(self.device, transaction, kernel, audit=self.audit))
        self.assertEqual(self.original, self.manager.status())

        # Neither the forward witness nor a kernel change since suspension
        # proves that the later rollback installer has stopped.
        other = '22222222-2222-2222-2222-222222222222'
        with self.assertRaises(namespace['RestartRequired']):
            check(self.device, transaction, other, audit=self.audit, rollback=True)
        namespace['boot_uptime'] = lambda: 5000
        with self.assertRaises(namespace['RestartRequired']):
            check(self.device, transaction, other, audit=self.audit, rollback=True)
        marker.with_name('rollback-' + marker.name).unlink()
        self.assertEqual((None, other), check(self.device, transaction, other, audit=self.audit, rollback=True))

    def test_snapshot_restart_accepts_late_reconnect_with_matching_host_interval(self):
        namespace = self.load_program()
        kernel = '11111111-1111-1111-1111-111111111111'
        transaction = self.original['id']
        mounts = self.root / 'mounts'
        mounts.write_text('tmpfs /run tmpfs rw 0 0\n')
        namespace.update(RESTART_ROOT=self.root, PROC_MOUNTS=mounts)
        observe = namespace['observe_restart']
        name = 'restart-' + transaction
        marker = self.root / 'clean-your-tv-root-update' / (name + '.json')

        namespace['boot_uptime'] = lambda: 18_000  # 3 minutes at arming
        with self.assertRaises(namespace['RestartRequired']):
            observe(self.audit, transaction, kernel)
        token = self.audit.read(name)['token']
        namespace['HOST_RESTART_ELAPSED'] = (token, 40_000)
        namespace['boot_uptime'] = lambda: 35_000  # 5m50s after the restart
        with self.assertRaises(namespace['RestartRequired']):
            observe(self.audit, transaction, kernel)
        self.assertFalse(self.audit.read(name)['verified'])

        marker.unlink()
        observe(self.audit, transaction, kernel)
        self.assertTrue(self.audit.read(name)['verified'])
        self.assertFalse(marker.exists())
        self.assertEqual(self.original, self.manager.status())

        # A timestamp from a different arming cannot authorize this one.
        self.audit.write(name, dict(self.audit.read(name), token='f' * 32, verified=False))
        with self.assertRaises(namespace['RestartRequired']):
            observe(self.audit, transaction, kernel)
        self.assertTrue(marker.exists())
        self.assertFalse(self.audit.read(name)['verified'])

    def test_missing_home_materializes_only_verified_stock_route(self):
        namespace = self.load_program()
        repair = namespace['restore_stock_setting']
        transaction = self.original['id']
        stock = namespace['STOCK']
        defaults = {'MembershipApp': 'com.webos.app.overlaymembership'}
        profiles = {'defaultApps': {'categories': {'home': stock}},
                    'idleApp': {'appId': stock, 'support': True}}
        writes = []
        from persistent_lifecycle import initial, transition
        kernel = '22222222-2222-2222-2222-222222222222'
        boot = kernel + ':session-' + 'b' * 32
        suspended = initial()
        recovering, effect = transition(suspended, {
            'kind': 'boot', 'generation': suspended['generation'], 'boot': boot,
            'token': 'new-boot-token', 'failsafe': True})
        self.assertEqual('recover', effect)
        namespace['read'] = lambda path: namespace['encode'](recovering)

        def rpc(uri, payload):
            if uri.endswith('/getSystemSettings'):
                return {'returnValue': True, 'settings': {'defaultApps': dict(defaults)}}
            if uri.endswith('/getProfiles'):
                self.assertEqual({'names': ['defaultApps', 'idleApp'], 'subscribe': False}, payload)
                return {'returnValue': True, 'profiles': profiles}
            self.assertEqual('luna://com.webos.service.applicationmanager/setDefaultApp', uri)
            self.assertEqual({'category': 'home', 'appId': stock}, payload)
            writes.append(payload)
            self.assertIsNotNone(self.audit.read('install-recovery-home-' + transaction))
            defaults['home'] = stock
            raise ConnectionError('missing settings acknowledgement')

        with self.assertRaisesRegex(ValueError, 'Matching post-restart'):
            repair(self.device, self.audit, transaction, suspended, kernel + ':session-' + 'a' * 32, rpc)
        self.assertFalse(writes)
        profiles['idleApp']['appId'] = self.device.app
        with self.assertRaisesRegex(ValueError, 'Verified LG Home profiles'):
            repair(self.device, self.audit, transaction, suspended, boot, rpc)
        self.assertFalse(writes)
        profiles['idleApp']['appId'] = stock

        self.assertTrue(repair(self.device, self.audit, transaction, suspended, boot, rpc))
        self.assertTrue(repair(self.device, self.audit, transaction, suspended, boot, rpc))
        self.assertEqual([{'category': 'home', 'appId': stock}], writes)
        self.assertEqual('com.webos.app.overlaymembership', defaults['MembershipApp'])
        defaults.pop('home')
        with self.assertRaisesRegex(ValueError, 'initialization unconfirmed'):
            repair(self.device, self.audit, transaction, suspended, boot, rpc)
        self.assertEqual(1, len(writes))

    def prepare_device(self):
        device = self.device
        device.store = self.store
        device.installed_root = self.root / 'installed'
        device.state = self.root
        device.descriptor = lambda item, downloaded=False: item
        device.graphics_resolution = lambda: '1920x1080'
        device.require_graphics = lambda candidate, resolution: None
        return device

    def test_rollback_preflight_requires_installed_prior_before_any_luna_call(self):
        _, pending = self.interrupted_rollback()
        namespace = self.load_program()
        device = self.prepare_device()
        with (patch('updater.package.safe_bytes', return_value=b'package'),
              patch('updater.package.inspect_package', side_effect=['prior', 'candidate']),
              patch('updater.package.verify_payload', side_effect=ValueError('payload mismatch')) as verify,
              patch('updater.luna.call') as call):
            with self.assertRaisesRegex(ValueError, 'payload mismatch'):
                namespace['prepare_recovery'](device, pending, self.audit, rollback=True)
            verify.assert_called_once_with(device.installed_root, 'prior', uid=self.store.uid)
            call.assert_not_called()
        self.assertEqual(pending, self.manager.status())

    def test_active_installer_refuses_recovery_before_routing_write(self):
        namespace = self.load_program()
        device = self.prepare_device()
        namespace['stopped_before_recovery'] = lambda *args, **kwargs: (None, '')
        namespace['restore_stock_setting'] = lambda *args: self.fail('Home setting changed before installer idle')
        with (patch('updater.package.safe_bytes', return_value=b'package'),
              patch('updater.package.inspect_package', return_value={}),
              patch('updater.package.verify_payload'),
              patch('updater.luna.call', return_value={
                  'returnValue': True, 'subscribed': True, 'status': {'apps': [self.device.app]}})):
            with self.assertRaisesRegex(ValueError, 'Idle webOS package installer'):
                namespace['prepare_recovery'](device, self.original, self.audit)
        self.assertEqual(self.original, self.manager.status())
