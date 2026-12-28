import unittest
from unittest.mock import Mock, patch
from cytv import failure_help, package, storage
from cytv.errors import UserError

class StorageTests(unittest.TestCase):
    def test_exact_fit_preserves_the_reserve_without_displaying_a_deficit(self):
        remote = Mock()
        remote.run.return_value = '/dev/apps 32768 16256 16512 50% /media/developer'
        messages = []
        # 16 MiB reserve plus 128 KiB fits exactly. One more byte must fail.
        storage.check(remote, {'/media/developer': 131072}, messages.append)
        self.assertIn('required 16.125 MiB; available 16.125 MiB; shortfall 0.0 MiB', messages[0])
        with self.assertRaises(storage.TVStorageShortfall) as caught:
            storage.check(remote, {'/media/developer': 131073}, messages.append)
        self.assertIn('shortfall 0.1 MiB', str(caught.exception))
        self.assertEqual(caught.exception.measurements, [
            dict(location='/media/developer', required_bytes=16908289, available_bytes=16908288)])

    def test_shared_partition_sums_demands_and_reports_shortfall_before_upload(self):
        remote = Mock()
        remote.run.return_value = 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/test 100000 90000 10000 90% /shared\n'
        messages = []
        with self.assertRaises(UserError) as caught:
            storage.check(remote, {'/tmp': 8*1024*1024, '/var/lib': 8*1024*1024}, messages.append)
        self.assertEqual(len(messages), 1)
        self.assertIn('required 32.0 MiB', str(caught.exception))
        self.assertIn('available 9.7 MiB', str(caught.exception))
        self.assertIn('shortfall 22.3 MiB', str(caught.exception))
        guide = failure_help.for_error(caught.exception, 'install-packages', {'edition': 'root'})
        self.assertEqual(guide['code'], 'tv-storage-full')
        self.assertIn('required 32.0 MiB', guide['detail'])
        self.assertIn('available 9.7 MiB', guide['detail'])
        self.assertIn('Free space', guide['next_step'])
        remote.upload.assert_not_called()

    def test_persisted_shortfalls_revalidate_location_and_volumes(self):
        from cytv.diagnostic_context import failure_summary
        row = dict(location='/tmp', required_bytes=20, available_bytes=7)
        report = dict(error_type='TVStorageShortfall', reason_code='tv-storage-full')
        for invalid in (dict(location='/private/path'), dict(available_bytes=True),
                        dict(required_bytes=1 << 80), dict(required_bytes='20'),
                        dict(available_bytes=-1), dict(available_bytes=20)):
            with self.subTest(invalid=invalid):
                result = failure_summary(dict(report, storage_shortfalls=[
                    dict(row, **invalid), dict(row, stderr='PRIVATE', shortfall_bytes='PRIVATE')]))
                self.assertEqual(result['storage_shortfalls'], [dict(row, shortfall_bytes=13)])
        self.assertNotIn('storage_shortfalls', failure_summary(dict(
            report, error_type='UserError', storage_shortfalls=[row])))

    def test_media_detail_is_scoped_and_revalidated_in_history(self):
        from cytv.diagnostic_context import failure_summary
        report = dict(error_type='TVStorageShortfall', reason_code='tv-storage-full',
                      media_blocker='installation-state', media_blocker_detail='legacy-unverified')
        self.assertEqual(failure_summary(report)['media_blocker_detail'], 'legacy-unverified')
        for change in (dict(media_blocker_detail='PRIVATE'), dict(media_blocker_detail=['PRIVATE']),
                       dict(media_blocker='compact-shortfall'), dict(media_blocker=None),
                       dict(error_type='UserError'), dict(reason_code='unknown')):
            with self.subTest(change=change):
                self.assertNotIn('media_blocker_detail', failure_summary(dict(report, **change)))

    def test_unknown_capacity_is_not_invented(self):
        remote = Mock(); remote.run.return_value = 'PRIVATE invalid result'
        messages = []
        with self.assertRaises(UserError) as caught:
            storage.check(remote, {'/tmp': 1024}, messages.append)
        guide = failure_help.for_error(caught.exception, 'install-packages', {'edition': 'root'})
        self.assertIsNotNone(guide)
        self.assertEqual(guide['code'], 'tv-storage-unavailable')
        self.assertIn('Root SSH', guide['next_step'])
        self.assertNotIn('PRIVATE', str(guide))
        self.assertIn('could not be determined', messages[0])
        self.assertNotIn('PRIVATE', str(messages))

    def test_ramfs_zero_blocks_reports_unmeasurable_capacity_before_submission(self):
        import json
        from tempfile import TemporaryDirectory
        from cytv import diagnostic_context, diagnostics, failure_help, state

        remote = Mock()
        remote.run.side_effect = [
            'Filesystem 1024-blocks Used Available Capacity Mounted on\ntmp 0 0 0 0% /tmp',
            '858458f6\n',
        ]
        messages = []
        with self.assertRaises(UserError) as caught:
            storage.check(remote, {'/tmp': 1024}, messages.append)

        self.assertEqual(caught.exception.reason_code, 'tv-storage-ramfs')
        self.assertIn('could not be determined', messages[0])
        self.assertIn('before package submission', str(caught.exception))
        remote.upload.assert_not_called()
        profile = state.target('tv.local', 'no-root')
        guide = failure_help.for_error(caught.exception, 'install-packages', profile)
        self.assertEqual(guide['code'], 'tv-storage-ramfs')
        self.assertIn('ramfs', guide['detail'])
        with TemporaryDirectory() as directory:
            path = diagnostics.create_report(state.Store(directory), 'install', profile,
                                             'install-packages', caught.exception)
            report = json.loads(path.read_text())
        self.assertEqual(report['reason_code'], 'tv-storage-ramfs')
        self.assertEqual(report['previous_attempt_failure']['reason_code'], 'tv-storage-ramfs')
        self.assertEqual(diagnostic_context.failure_summary(report)['reason_code'], 'tv-storage-ramfs')

    def test_ambiguous_zero_blocks_keep_existing_preflight_failure(self):
        zero = 'Filesystem 1024-blocks Used Available Capacity Mounted on\ntmp 0 0 0 0% /tmp'
        for result in ('858458f6\nPRIVATE', '1021994', None, OSError('PRIVATE')):
            with self.subTest(result=result):
                remote = Mock()
                remote.run.side_effect = [zero, result]
                with self.assertRaises(UserError) as caught:
                    storage.check(remote, {'/tmp': 1024}, lambda _: None)
                self.assertEqual(caught.exception.reason_code, 'tv-storage-full')
                self.assertNotIn('PRIVATE', str(caught.exception))

    def test_measured_full_partition_still_takes_precedence(self):
        remote = Mock()
        remote.run.side_effect = [
            'Filesystem 1024-blocks Used Available Capacity Mounted on\ntmp 0 0 0 0% /tmp',
            '858458f6',
            'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/full 100 100 0 100% /var/lib',
        ]
        with self.assertRaises(UserError) as caught:
            storage.check(remote, {'/tmp': 1024, '/var/lib': 1024}, lambda _: None)
        self.assertEqual(caught.exception.reason_code, 'tv-storage-full')
        self.assertIn('(/var/lib)', str(caught.exception))
        self.assertNotIn('(/tmp)', str(caught.exception))

    def test_compressed_ipk_budget_uses_expanded_blocks(self):
        data = package.ipk('test', '1', {'usr/palm/applications/test/data': b'0' * 1024*1024})
        self.assertGreater(storage.unpacked(data), len(data)*10)
        remote = Mock(); remote.run.return_value = 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/test 10000000 0 10000000 0% /shared'
        messages = []; storage.install(remote, {'test.ipk': data}, messages.append)
        self.assertIn('shortfall 0.0 MiB', messages[0])

    def test_root_ssh_noroot_only_accepts_confirmed_ramfs(self):
        header = 'Filesystem 1024-blocks Used Available Capacity Mounted on\n'
        available = header + '/dev/data 1000000 0 1000000 0% /data'
        ramfs = header + 'tmp 0 0 0 0% /tmp'
        full = header + '/dev/tmp 1024 1024 0 100% /tmp'
        for tmp, magic, root, reason in (
                (ramfs, '858458f6', False, None),
                (ramfs, '858458f6', True, 'tv-storage-unavailable'),
                (ramfs, '1021994', False, 'tv-storage-full'),
                (full, '', False, 'tv-storage-full')):
            with self.subTest(tmp=tmp, magic=magic, root=root):
                remote = Mock()
                remote.run.side_effect = [tmp, *([magic] if tmp == ramfs else []), available, available, '']
                options = {'root': True} if root else {'no_root_root_ssh': True}
                if reason is None:
                    storage.install(remote, {'data': b'data'}, lambda _: None, **options)
                else:
                    with self.assertRaises(UserError) as caught:
                        storage.install(remote, {'data': b'data'}, lambda _: None, **options)
                    self.assertEqual(caught.exception.reason_code, reason)

    def test_root_ramfs_budgets_internal_staging_and_vendor_ram(self):
        from cytv import root_staging
        header = 'Filesystem 1024-blocks Used Available Capacity Mounted on\n'
        def read(command, **kwargs):
            if command == "LC_ALL=C stat -f -c '%t' /tmp": return '858458f6'
            if command == 'LC_ALL=C cat /proc/meminfo': return 'MemTotal: 200000 kB\nMemFree: 32768 kB\nMemAvailable: 65536 kB\n'
            if command.endswith(' /tmp'): return header+'tmp 0 0 0 0% /tmp'
            return header+'/dev/data 1000000 0 1000000 0% /var'
        remote = Mock(); remote.run.side_effect = read
        with patch.object(root_staging, 'inspect') as inspect:
            self.assertTrue(storage.install(remote, {'data': b'x'*1048576}, lambda _: None, root=True))
        inspect.assert_called_once_with(remote)

    def test_root_ramfs_first_estimate_includes_disk_copy_and_shared_reserve(self):
        remote = Mock()
        commands = []
        def read(command, **kwargs):
            commands.append(command)
            if command.endswith("stat -f -c '%t' /tmp"): return '858458f6'
            if command.endswith(' /tmp'): return 'tmp 0 0 0 0% /tmp'
            if command.endswith('/proc/meminfo'): return 'MemAvailable: 8192 kB'
            return '/dev/data 100000 0 16384 0% /shared'
        remote.run.side_effect = read
        messages = []
        with patch.object(storage, 'unpacked', return_value=1048576), self.assertRaises(storage.TVStorageShortfall) as caught:
            storage.install(remote, {'app.ipk': b'x'*1048576}, messages.append, root=True)
        self.assertEqual(caught.exception.measurements, [
            dict(location='/var/lib', required_bytes=23*1048576, available_bytes=16*1048576),
            dict(location='Temporary RAM', required_bytes=17*1048576, available_bytes=8*1048576)])
        self.assertEqual(sum('(/var/lib)' in line for line in messages), 1)
        self.assertEqual(sum('df -Pk' in cmd for cmd in commands), 3)
        remote.upload.assert_not_called()

    def test_disk_shortfall_survives_unknown_ram_and_includes_only_required_copy(self):
        for root, expected in ((True, 19), (False, 18)):
            with self.subTest(root=root):
                remote = Mock()
                remote.run.side_effect = ['tmp 0 0 0 0% /tmp', '858458f6',
                                          'disk 50000 0 0 100% /var', 'apps 50000 0 50000 0% /apps',
                                          'PRIVATE']
                with self.assertRaises(storage.TVStorageShortfall) as caught:
                    storage.install(remote, {'data': b'x'*1048576}, lambda _: None,
                                    root=root, no_root_root_ssh=not root)
                self.assertEqual(caught.exception.measurements, [
                    dict(location='/var/lib', required_bytes=expected*1048576, available_bytes=0)])
                self.assertNotIn('PRIVATE', str(caught.exception))
                self.assertEqual(remote.run.call_count, 5 if root else 4)

    def test_draft_recomputes_shortfall_and_ignores_unknown_locations(self):
        from cytv.diagnostics import issue_draft
        row = dict(location='/var/lib', required_bytes=2**21, available_bytes=2**20, shortfall_bytes='PRIVATE')
        report = dict(action='install', reason_code='tv-storage-full', error_type='TVStorageShortfall',
                      storage_shortfalls=[row, dict(row, location='PRIVATE')])
        draft = issue_draft(report)
        self.assertIn('Storage shortfall (/var/lib): 1.0 MiB', draft['body'])
        self.assertNotIn('PRIVATE', str(draft))
        self.assertNotIn('Storage shortfall', issue_draft(dict(report, reason_code='unknown'))['body'])
        self.assertNotIn('Storage shortfall', issue_draft(dict(report, error_type='UserError'))['body'])

    def test_ramfs_memory_fallback_uses_only_reported_free_pages(self):
        for memory in ('MemFree: 65536 kB\n', 'MemAvailable: 65536 kB\nMemFree: 0 kB\n'):
            remote = Mock(); remote.run.return_value = memory
            messages = []
            storage.ramfs_budget(remote, 1024, messages.append)
            self.assertIn('available 64.0 MiB', messages[0])

    def test_root_ramfs_unverified_ram_or_full_disk_never_uploads(self):
        from cytv import root_staging
        header = 'Filesystem 1024-blocks Used Available Capacity Mounted on\n'
        for memory in ('MemAvailable: 0 kB\n', 'MemAvailable: PRIVATE kB', 'MemFree: 0 kB\n', 'MemAvailable: 100000 kB\nMemAvailable: 100000 kB\n'):
            def read(command, **kwargs):
                if command.startswith('LC_ALL=C stat'): return '858458f6'
                if command == 'LC_ALL=C cat /proc/meminfo': return memory
                if command.endswith(' /tmp'): return header+'tmp 0 0 0 0% /tmp'
                return header+'/dev/data 1000000 0 1000000 0% /var'
            remote = Mock(); remote.run.side_effect = read
            with patch.object(root_staging, 'inspect'), self.assertRaises(UserError):
                storage.install(remote, {'data':b'x'}, lambda _: None, root=True)
            remote.upload.assert_not_called()

    def test_noroot_install_stops_before_receipt_or_upload_on_full_partition(self):
        from test_operations import OperationTests, Remote
        from cytv import operations
        fixture = OperationTests(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        remote = Remote()
        original = remote.run
        remote.run = lambda command, **kw: ('Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/full 1 1 0 100% /full' if command.startswith('LC_ALL=C df -Pk ') else original(command, **kw))
        installer = fixture.installer(remote)
        with self.assertRaises(UserError) as caught:
            installer.install(fixture.inventory, ssap_key='PRIVATE')
        self.assertIn('shortfall', str(caught.exception))
        self.assertIsNone(installer.store.pending(installer.profile))
        self.assertEqual(remote.uploads, {})
