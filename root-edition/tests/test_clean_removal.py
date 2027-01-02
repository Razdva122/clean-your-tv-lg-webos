import os
import shutil
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from installation import Ownership, Busy
from updater.store import Store
from install_driver import Coordinator


class Device:
    def __init__(self): self.calls = []; self.fail = None
    def clean_remove(self, record, save, *, resume=False):
        for stage in ('original-writers-fenced', 'controls-restored', 'package-removal', 'private-cleanup'):
            if stage not in record['done']:
                save(stage)
                self.calls.append(stage)
                if stage == self.fail: raise OSError('PRIVATE')
                record['done'].append(stage)
                save(stage)
        return {'removed':True, 'applications_services_startup_removed':True, 'private_cleanup_verified':True}
    def verify_clean(self, record): self.calls.append('verify'); return True


class CoordinatorCleanRemoval(unittest.TestCase):
    def test_old_controls_failure_does_not_mask_volatile_restart_in_cli_reply(self):
        import install_device
        self.original()
        self.device.fail = 'controls-restored'
        failed = self.driver.clean_remove(self.id)
        self.assertEqual(failed['cleanup_error'], 'cleanup-check-failed')
        journal = Path(self.owner.store.root)/('clean-removal-'+self.id+'.json')
        saved = journal.read_bytes()
        volatile = Path(self.tmp.name).resolve()/'volatile'
        old = volatile/('cytv-product-'+'d'*32)
        old.mkdir(parents=True)
        self.device.previous_stages = [old]
        with patch.object(install_device,'TEMP',volatile), patch.object(install_device,'volatile_purge_required',return_value=True):
            waiting = self.driver.clean_remove(self.id)
        self.assertEqual(waiting['stage'], 'restart-required')
        self.assertEqual(waiting['result']['restart_triggers'], ['volatile-cleanup-pending'])
        self.assertIsNone(waiting.get('cleanup_error'))
        self.assertEqual(waiting['last_failure'], failed['last_failure'])
        self.assertEqual(journal.read_bytes(), saved)
        self.assertTrue(old.is_dir())

    def test_nonsticky_ramfs_does_not_adopt_old_upload_on_resuming_removal(self):
        import install_device
        original = self.original()
        volatile = Path(self.tmp.name).resolve()/'volatile'
        volatile.mkdir()
        volatile.chmod(0o777)
        old = volatile/('cytv-product-'+'4'*32)
        old.mkdir()
        self.device.previous_stages = [old]
        with patch.object(install_device,'TEMP',volatile), patch.object(install_device,'volatile_purge_required',return_value=True):
            result = self.driver.clean_remove(self.id)
            self.assertTrue(result['result']['restart_required'])
            self.assertEqual(self.device.calls, [])
            self.assertEqual(result['support_stages'], [])
            self.assertEqual(result['original']['request'], original)
            self.assertTrue(old.is_dir())
            old.rmdir()  # Loss of the old ramfs mount, never removed by the coordinator.
            self.assertEqual(self.driver.clean_remove(self.id)['stage'],'verified-clean')

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.owner = Ownership(Store(Path(self.tmp.name).resolve()/'installation', uid=os.getuid()))
        self.device = Device(); self.id = 'a'*32
        self.driver = Coordinator(self.device, self.owner, read=lambda path:None)

    def original(self):
        with self.owner.operation('product', 'product-'+self.id+'.json') as lease:
            self.owner.stage(lease, 'root-updater')
            original = dict(operation=self.id, action='install', stage='root-updater', state='recovery_required',
                            lease=lease['id'], candidate_sha256='b'*64, failure={'exit_status':127})
            self.owner.store.write('request-'+self.id, original)
        return original

    def test_gen2_terminal_bootstrap_transfers_only_its_original_lease(self):
        with self.owner.operation('system-bootstrap', 'bootstrap.json') as lease:
            self.owner.stage(lease, 'complete', terminal=True)
            original = dict(lease)
        target = self.driver.removal_target(self.id)
        self.assertEqual((target['target_operation'], target['target_lease']), (self.id, original['id']))
        with self.assertRaises(Busy):
            self.driver.clean_remove(self.id, self.id, '1'*32)
        self.assertEqual(self.device.calls, [])
        result = self.driver.clean_remove(self.id, self.id, original['id'])
        self.assertEqual(result['original']['lease'], original)
        self.assertEqual(result['final_original_lease'], original['id'])
        self.assertEqual(result['final_fence'], self.owner.status()['id'])
        self.assertEqual((result['stage'], result['operation'], result['removal']),
                         ('verified-clean', self.id, self.id))

    def test_partial_install_uses_original_lease_and_preserves_first_failure(self):
        original = self.original()
        result = self.driver.clean_remove(self.id)
        self.assertEqual(result['stage'], 'verified-clean')
        self.assertEqual(result['original']['request'], original)
        self.assertEqual(result['lease'], original['lease'])
        self.assertEqual(self.owner.store.read('request-'+self.id), original)
        with self.assertRaises(Busy):
            with self.owner.operation('product', 'product-'+self.id+'.json', resume=original['lease']): pass

    def test_lost_removal_journal_cannot_restart_a_progressed_lease(self):
        original = self.original()
        self.device.fail = 'controls-restored'
        self.driver.clean_remove(self.id)
        target = self.driver.removal_target(self.id)
        lease = self.owner.status()
        self.assertEqual(lease['stage'], 'controls-restored')
        calls = list(self.device.calls)
        journal = Path(self.owner.store.root)/('clean-removal-'+self.id+'.json')
        journal.unlink()
        # The journal can disappear after the host has already selected its target.
        with self.assertRaises(Busy):
            self.driver.clean_remove(self.id, target['target_removal'], target['target_lease'])
        with self.assertRaises(Busy):
            self.driver.removal_target(self.id)
        self.assertFalse(journal.exists())
        self.assertEqual(self.owner.status(), lease)
        self.assertEqual(self.owner.store.read('request-'+self.id), original)
        self.assertEqual(self.device.calls, calls)

    def test_first_removal_reservation_can_still_create_its_journal(self):
        with self.owner.operation('clean-removal', 'product-'+self.id+'.json') as lease:
            reserved = lease['id']
        target = self.driver.removal_target(self.id)
        self.assertEqual(target['target_lease'], reserved)
        result = self.driver.clean_remove(self.id, self.id, reserved)
        self.assertEqual(result['lease'], reserved)
        self.assertEqual(result['stage'], 'verified-clean')

    def test_compaction_preserves_original_worker_cause_and_latest_cleanup(self):
        original = self.original()
        driver = {'exception_type':'ValueError','frames':[{'file':'deploy.py','line':12}]}
        luna = {'call':'apps-dev','reason':'permission-denied','error_code':-1}
        original['failure'].update(root_driver=dict(driver, attempt='PRIVATE'), luna=dict(luna, raw='PRIVATE'))
        self.owner.store.write('request-'+self.id, original)
        def fail(record, save, *, resume=False):
            save('original-writers-fenced')
            error = ValueError('PRIVATE')
            error.cleanup_step = 'runtime-restore'
            error.cleanup_probe = {'exception_type':'ValueError','native_reason':'effect_busy'}
            raise error
        self.device.clean_remove = fail
        failed = self.driver.clean_remove(self.id)
        self.device.clean_remove = Device().clean_remove
        completed = self.driver.clean_remove(self.id)
        self.assertEqual(completed['stage'], 'verified-clean')
        self.assertEqual(completed['last_failure'], failed['last_failure'])
        retained = self.driver.status(self.id)
        self.assertEqual(retained['lease'], original['lease'])
        self.assertEqual(retained['failure'].get('root_driver'), driver)
        self.assertEqual(retained['failure'].get('luna'), luna)
        self.assertNotIn('PRIVATE', str(completed))

    def test_retry_keeps_first_and_latest_failure_separate(self):
        first=RuntimeError('PRIVATE first');first.luna={'call':'apps-dev','reason':'permission-denied','error_code':-1}
        last=TimeoutError('PRIVATE last');last.luna={'call':'home-settings','reason':'timeout'}
        def failed(record,save, *, resume=False):
            save('original-writers-fenced');raise first
        self.device.clean_remove=failed
        one=self.driver.clean_remove(self.id)
        def retried(record,save, *, resume=False):
            save('original-writers-fenced');raise last
        self.device.clean_remove=retried
        two=self.driver.clean_remove(self.id)
        self.assertEqual(two['failure'],one['failure'])
        self.assertEqual(two.get('last_failure'),{'exception_type':'TimeoutError',
            'stage':'original-writers-fenced','luna':{'call':'home-settings','reason':'timeout'}})
        self.assertEqual(two['failure']['luna']['call'],'apps-dev')
        self.assertNotIn('PRIVATE',str(two))

    def test_cleanup_context_rethrows_same_error_and_worker_filters_untrusted_steps(self):
        from clean_removal import cleanup_step
        from install_driver import failure_summary
        error=RuntimeError('PRIVATE')
        with self.assertRaises(RuntimeError) as caught:
            with cleanup_step('home-readback'):
                raise error
        self.assertIs(caught.exception,error)
        self.assertEqual(failure_summary(error),{'exception_type':'RuntimeError','cleanup_step':'home-readback'})
        for unsafe in ('PRIVATE',{'path':'PRIVATE'},['PRIVATE'],True,None):
            error.cleanup_step=unsafe
            self.assertEqual(failure_summary(error),{'exception_type':'RuntimeError'})

    def test_before_first_lease_late_original_worker_cannot_acquire(self):
        result = self.driver.clean_remove(self.id)
        with self.assertRaises(Busy):
            with self.owner.operation('product', 'product-'+self.id+'.json'): pass
        self.assertEqual(result['original']['request'], None)

    def test_clean_native_install_handoff_uses_new_lease_and_never_replays(self):
        first=self.driver.clean_remove(self.id)
        calls=[]
        self.device.preflight=lambda payload,options,product,compositor:calls.append(('preflight',product,compositor))
        self.device.prepare_clean_install=lambda record:calls.append(('handoff',record['operation']))
        self.device.native_deploy=lambda payload:{'returnValue':True,'installed':'com.cleanyourtv.root.preview','home_changed':False}
        identifier='b'*32
        result=self.driver.native_install(identifier,'/verified')
        self.assertEqual(result['state'],'complete')
        self.assertEqual(result['clean_predecessor'],first['operation'])
        self.assertNotEqual(result['lease'],first['lease'])
        self.assertEqual(calls,[('preflight',False,True),('handoff',self.id)])
        self.assertEqual(self.driver.native_install(identifier,'/verified'),result)
        self.assertEqual(len(calls),2)

    def test_refused_native_handoff_reports_only_exact_stock_proof_failure(self):
        import subprocess
        self.driver.clean_remove(self.id)
        original = self.owner.status()
        self.device.preflight = lambda *args, **kwargs: None
        command = ['/usr/bin/node', '/PRIVATE/cleanup_tail.js', 'stock-proof']
        reason = b'CYTV_CLEAN_TAIL: route-changed\n'
        for cmd, stderr, expected in ((command, reason, 'route-changed'),
                                      (command, reason + b'PRIVATE', None),
                                      (command[:2] + ['capture-stock-proof'], reason, None)):
            error = subprocess.CalledProcessError(1, cmd, output=b'PRIVATE', stderr=stderr)
            with self.subTest(cmd=cmd, expected=expected), patch.object(self.device, 'verify_clean', side_effect=error):
                reply = self.driver.native_install('b'*32, '/verified')
                self.assertEqual(reply['code'], 'clean-handoff-refused')
                detail = {'exception_type': 'CalledProcessError', 'exit_status': 1}
                if expected:
                    detail['inspect_check'] = expected
                self.assertEqual(reply['failure'], detail)
                self.assertEqual(self.owner.status(), original)
                self.assertEqual(self.driver.status('b'*32)['state'], 'unknown')

    def test_private_cleanup_interruption_resumes_without_package_replay(self):
        self.original(); self.device.fail = 'private-cleanup'
        first = self.driver.clean_remove(self.id)
        self.assertEqual(first['stage'], 'private-cleanup')
        self.assertEqual(first['reason'], 'private-cleanup-incomplete')
        self.device.fail = None
        result = self.driver.clean_remove(self.id)
        self.assertEqual(result['stage'], 'verified-clean')
        self.assertEqual(self.device.calls.count('package-removal'), 1)
        self.driver.clean_remove(self.id)
        self.assertEqual(self.device.calls.count('package-removal'), 1)

    def test_automatic_reconnect_requires_original_removal_and_can_read_rotated_fence(self):
        first = self.original()
        intent = 'f' * 32
        lease = first['lease']
        with self.assertRaises(ValueError):
            self.driver.clean_remove(self.id, intent, lease, resume=True)
        self.assertEqual(self.device.calls, [])
        self.driver.clean_remove(self.id, intent, lease)
        self.device.calls.clear()
        for goal, original in (('c' * 32, lease), (intent, 'c' * 32)):
            with self.assertRaises(ValueError):
                self.driver.clean_remove(self.id, goal, original, resume=True)
        result = self.driver.clean_remove(self.id, intent, lease, resume=True)
        self.assertTrue(result['current'])
        self.assertEqual(self.device.calls, ['verify'])

    def test_automatic_reconnect_waits_for_the_previous_worker_to_release_its_lock(self):
        from contextlib import ExitStack
        first = self.driver.clean_remove(self.id)
        self.device.calls.clear()
        with ExitStack() as worker:
            worker.enter_context(Store(self.owner.store.root, uid=os.getuid()).lock())
            with patch('time.sleep', side_effect=lambda _: worker.close()):
                reply = self.driver.clean_remove(self.id, self.id, first['lease'], resume=True)
        self.assertTrue(reply['current'])
        self.assertEqual(self.device.calls, ['verify'])

    def test_other_live_ownership_lock_blocks_before_any_effect(self):
        self.original()
        with self.owner.operation('product', 'product-'+self.id+'.json', resume=self.owner.status()['id']):
            with self.assertRaises(Busy): self.driver.clean_remove(self.id)
        self.assertEqual(self.device.calls, [])

    def test_verified_removal_fresh_install_then_new_removal_keeps_old_fence(self):
        first=self.driver.clean_remove(self.id)
        new='b'*32
        self.device.prepare_clean_install=lambda record:self.device.calls.append('handoff')
        result=self.driver._run(new,'install',lambda checkpoint:{'verified':True})
        self.assertEqual(result['state'],'complete')
        self.assertNotEqual(result['lease'],first['lease'])
        self.assertEqual(self.device.calls.count('handoff'),1)
        before=list(self.device.calls)
        old=self.driver._run(self.id,'install',lambda checkpoint:self.fail('old worker executed'))
        self.assertEqual(old['code'],'clean_removal_requested')
        self.assertEqual(self.device.calls,before)
        second=self.driver.clean_remove(new)
        self.assertEqual(second['stage'],'verified-clean')
        self.assertNotEqual(second['lease'],first['lease'])

    def test_old_clean_remove_and_workers_cannot_reclaim_no_root_successor(self):
        original=self.driver.clean_remove(self.id)
        successor=dict(schema=1,id='f'*32,owner='no-root',journal='no-root-'+'e'*32+'.json',stage='reserved',terminal=False)
        self.owner.store.write('operation',successor)
        before=list(self.device.calls)
        for expected in (None,original['lease']):
            with self.subTest(expected=expected),self.assertRaises(Busy):
                self.driver.clean_remove(self.id,intent=original['removal'],expected_lease=expected)
        with self.assertRaises(Busy):
            with self.owner.operation('product','product-'+self.id+'.json',resume=original['lease']):pass
        self.assertEqual(self.device.calls,before)
        self.assertEqual(self.owner.status(),successor)

    def test_completed_removal_rotates_fence_and_old_retry_cannot_sweep_new_apps(self):
        first=self.driver.clean_remove(self.id)
        self.assertNotEqual(first['lease'],self.owner.status()['id'])
        self.assertEqual(first['final_fence'],self.owner.status()['id'])
        before=list(self.device.calls)
        self.device.clean_remove=lambda *args:self.fail('completed goal swept a new installation')
        self.device.verify_clean=lambda record:(_ for _ in ()).throw(ValueError('project_apps_remain'))
        with self.assertRaisesRegex(ValueError,'project_apps_remain'):self.driver.clean_remove(self.id)
        self.assertEqual(before,self.device.calls)

    def test_new_explicit_remove_selects_new_goal_after_completed_fence(self):
        first=self.driver.clean_remove(self.id)
        new='d'*32
        target=self.driver.removal_target(new)
        self.assertEqual(target['target_operation'],new)
        self.assertIsNone(target['target_removal'])
        second=self.driver.clean_remove(new,intent='e'*32,expected_lease=target['target_lease'])
        self.assertEqual(second['stage'],'verified-clean')
        self.assertNotEqual(second['final_fence'],first['final_fence'])
        self.assertEqual(self.owner.store.read('clean-removal-'+self.id),first)

    def test_explicit_new_root_removal_can_retire_bound_no_root_successor(self):
        first=self.driver.clean_remove(self.id)
        binding=dict(schema=1,protocol='no-root-root-handoff-v1',operation='e'*32,lease='f'*32,plan_sha256='0'*64)
        self.owner.store.write('no-root-'+binding['operation'],binding)
        self.owner.store.write('operation',dict(schema=1,id=binding['lease'],owner='no-root',journal='no-root-'+binding['operation']+'.json',stage='reserved',terminal=False))
        second=self.driver.clean_remove('d'*32,intent='9'*32,expected_lease='f'*32)
        self.assertEqual(second['stage'],'verified-clean')
        self.assertNotEqual(second['final_fence'],first['final_fence'])

    def test_terminal_engine_lease_requires_matching_original_journal(self):
        from installation import JOURNALS
        owner = dict(schema=1, id='e'*32, owner='system-engine',
                     journal='transaction.json', stage='complete', terminal=True)
        tx = dict(schema=1, id='d'*32, lease=owner['id'], phase='complete', engineOnly=True)
        for lease, journal in (
                (dict(owner, terminal=False), tx), (dict(owner, journal='other.json'), tx),
                (owner, None), (owner, dict(tx, lease='b'*32)), (owner, dict(tx, phase='aborted')),
                (owner, dict(tx, id='invalid')), (owner, dict(tx, schema=2)),
                (dict(owner, stage='migrating'), dict(tx, phase='migrating'))):
            with self.subTest(lease=lease, journal=journal):
                self.owner.store.write('operation', lease)
                self.driver.read = lambda path: journal if path == JOURNALS['system-engine'][0] else None
                with self.assertRaises(Busy):
                    self.driver.clean_remove(self.id, expected_lease=owner['id'])
                self.assertEqual(self.owner.status(), lease)
                self.assertEqual(self.device.calls, [])
                self.assertIsNone(self.owner.store.read('clean-removal-'+self.id))
        self.owner.store.write('operation', owner)
        self.driver.read = lambda path: tx if path == JOURNALS['system-engine'][0] else None
        with self.assertRaises(Busy):
            self.driver.clean_remove(self.id, expected_lease='b'*32)
        reads = iter([tx, dict(tx, id='c'*32)])
        self.driver.read = lambda path: next(reads) if path == JOURNALS['system-engine'][0] else None
        with self.assertRaises(Busy):
            self.driver.clean_remove(self.id, expected_lease=owner['id'])
        self.assertEqual(self.owner.status(), owner)
        self.assertEqual(self.device.calls, [])
        self.driver.read = lambda path: tx if path == JOURNALS['system-engine'][0] else None
        result = self.driver.clean_remove(self.id, expected_lease=owner['id'])
        self.assertEqual(result['stage'], 'verified-clean')
        self.assertEqual(result['original']['components']['system-engine'],
                         {k: tx[k] for k in ('schema', 'id', 'lease', 'phase')})
        self.assertEqual(result['original']['lease'], owner)

    def test_aborted_engine_lease_can_be_cleaned_up(self):
        from installation import JOURNALS
        owner = dict(schema=1, id='e'*32, owner='system-engine',
                     journal='transaction.json', stage='aborted', terminal=True)
        tx = dict(schema=1, id='d'*32, lease=owner['id'], phase='aborted')
        self.owner.store.write('operation', owner)
        self.driver.read = lambda path: tx if path == JOURNALS['system-engine'][0] else None
        result = self.driver.clean_remove(self.id, expected_lease=owner['id'])
        self.assertEqual(result['stage'], 'verified-clean')
        self.assertEqual(result['original']['components']['system-engine'], tx)

    def test_completed_system_replacement_can_be_cleaned_up(self):
        replacement='f'*32
        self.owner.store.write('operation',dict(schema=1,id=replacement,owner='system-replace',
            journal='system-replacement.json',stage='complete',terminal=True))
        job=dict(schema=1,id=replacement,stage='complete',bundle_sha256='a'*64,
            source_sha256='b'*64,baseline_sha256='c'*64)
        self.owner.store.write('system-replacement',job)
        result=self.driver.clean_remove(self.id,expected_lease=replacement)
        self.assertEqual(result['stage'],'verified-clean')
        self.assertEqual(result['original']['lease']['id'],replacement)
        self.assertEqual(self.owner.store.read('system-replacement'),job)

    def test_incomplete_system_replacement_blocks_cleanup(self):
        replacement='f'*32
        self.owner.store.write('operation',dict(schema=1,id=replacement,owner='system-replace',
            journal='system-replacement.json',stage='verify',terminal=False))
        self.owner.store.write('system-replacement',dict(schema=1,id=replacement,stage='verify',
            bundle_sha256='a'*64,source_sha256='b'*64,baseline_sha256='c'*64))
        with self.assertRaises(Busy):
            self.driver.clean_remove(self.id,expected_lease=replacement)
        self.assertEqual(self.owner.status()['owner'],'system-replace')

    def test_inspect_and_restore_verified_removal_preserve_fences_and_old_request(self):
        original=self.original();self.driver.clean_remove(self.id)
        self.device.inspect=lambda:{'state':'recovery_required','can_install':False,'can_maintain':False}
        self.device.restore=lambda:self.fail('removed driver executed')
        before=self.owner.status().copy()
        result=self.driver.inspect()
        self.assertTrue(result.get('clean_removal_verified'))
        self.assertTrue(result['can_install']);self.assertFalse(result['can_maintain'])
        self.assertTrue(self.driver.restore()['already_removed'])
        self.assertEqual(self.owner.status(),before)
        self.assertEqual(self.owner.store.read('request-'+self.id),original)

    def test_inspect_cli_admits_fresh_install_after_verified_removal(self):
        import io
        import json
        from contextlib import redirect_stdout
        import install_driver
        import install_device

        self.driver.clean_remove(self.id)
        lease = self.owner.status()
        output = io.StringIO()
        with patch.object(sys, 'argv', ['install_driver', 'inspect', '--for-install']), patch.object(
            install_device, 'checked_store', return_value=self.owner.store
        ), patch.object(install_device, 'LocalDevice', return_value=self.device), patch.object(
            self.device, 'log', create=True
        ), redirect_stdout(output):
            install_driver.main()

        reply = json.loads(output.getvalue())
        self.assertEqual(reply['state'], 'fresh')
        self.assertTrue(reply['installation']['can_install'])
        self.assertTrue(reply['installation']['clean_removal_verified'])
        self.assertEqual(self.owner.status(), lease)

    def test_clean_inspection_refuses_incomplete_or_drifted_proof(self):
        self.driver.clean_remove(self.id)
        self.device.inspect=lambda:{'state':'recovery_required','can_install':False,'can_maintain':False}
        original=self.owner.store.read('clean-removal-'+self.id)
        for key,value in [('lease','f'*32),('current',False),('stage','private-cleanup')]:
            with self.subTest(key=key):
                record=dict(original);record[key]=value
                self.owner.store.write('clean-removal-'+self.id,record)
                with self.assertRaises((Busy,ValueError)):self.driver.inspect()
        self.owner.store.write('clean-removal-'+self.id,original)
        self.device.verify_clean=lambda record:False
        with self.assertRaises((Busy,ValueError)):self.driver.inspect()

    def test_clean_inspection_respects_original_global_mutex(self):
        self.driver.clean_remove(self.id)
        lease=self.owner.status()
        with self.owner.operation('clean-removal',lease['journal'],resume=lease['id']):
            with self.assertRaises(Busy):self.driver.inspect()

    def test_inspect_reports_only_fixed_stale_support_restart_reason(self):
        import install_driver,install_device,io,json
        from contextlib import redirect_stdout
        for error,restart in ((ValueError('support_stage_remains'),True),(ValueError('live_original_worker'),True),
                              (ValueError('support_stage_remains private details'),False),(RuntimeError('support_stage_remains'),False)):
            with self.subTest(error=type(error).__name__,restart=restart):
                output=io.StringIO()
                with patch.object(sys,'argv',['install_driver','inspect']),patch.object(Coordinator,'inspect',side_effect=error),patch.object(install_device.LocalDevice,'log'),redirect_stdout(output):
                    install_driver.main()
                result=json.loads(output.getvalue())
                self.assertEqual(result.get('reason'), 'restart-required' if restart else None)
                self.assertEqual(result['state'],'recovery_required')

    def test_inspect_reports_only_fixed_project_apps_cleanup_reason(self):
        import install_driver,install_device,io,json
        from contextlib import redirect_stdout
        for error,reason in ((ValueError('project_apps_remain'),'project-apps-remain'),
                             (ValueError('project_apps_remain PRIVATE'),None),
                             (RuntimeError('project_apps_remain'),None)):
            with self.subTest(error=repr(error)):
                output=io.StringIO()
                with patch.object(sys,'argv',['install_driver','inspect']),patch.object(Coordinator,'inspect',side_effect=error),patch.object(install_device.LocalDevice,'log'),redirect_stdout(output):
                    install_driver.main()
                result=json.loads(output.getvalue())
                self.assertEqual(result.get('reason'),reason)
                self.assertEqual(result['state'],'recovery_required')
                self.assertIs(result['home_changed'],False)
                self.assertNotIn('PRIVATE',output.getvalue())

    def test_blocked_inspect_exports_safe_worker_failure(self):
        import install_driver, install_device, io, json, subprocess
        from contextlib import redirect_stdout
        cases = (
            (ValueError('restored_routes_changed'), 'ValueError', 'restored_routes_changed', None),
            (ValueError('PRIVATE'), 'ValueError', None, None),
            (AttributeError('PRIVATE'), 'AttributeError', None, None),
            (subprocess.CalledProcessError(1, ['/usr/bin/node', '/PRIVATE/cleanup_tail.js', 'stock-proof'],
                                           stderr=b'CYTV_CLEAN_TAIL: route-changed\n'),
             'CalledProcessError', 'route-changed', 1),
            (subprocess.CalledProcessError(1, ['PRIVATE'], stderr=b'CYTV_CLEAN_TAIL: route-changed\n'),
             'CalledProcessError', None, 1),
            (subprocess.CalledProcessError(1, ['/usr/bin/node', '/PRIVATE/cleanup_tail.js', 'stock-proof'],
                                           stderr=b'CYTV_CLEAN_TAIL: route-changed PRIVATE\n'),
             'CalledProcessError', None, 1),
        )
        for error, exception_type, reason, exit_status in cases:
            with self.subTest(exception_type=exception_type, reason=reason):
                output = io.StringIO()
                with patch.object(sys, 'argv', ['install_driver', 'inspect']), patch.object(
                    Coordinator, 'inspect', side_effect=error
                ), patch.object(install_device.LocalDevice, 'log'), redirect_stdout(output):
                    install_driver.main()
                reply = json.loads(output.getvalue())
                self.assertEqual(reply['state'], 'recovery_required')
                self.assertEqual(reply['code'], 'operation_requires_recovery')
                self.assertNotIn('installation', reply)
                detail = reply.get('failure', {})
                self.assertEqual(detail.get('exception_type'), exception_type)
                self.assertEqual(detail.get('inspect_check'), reason)
                self.assertEqual(detail.get('exit_status'), exit_status)
                self.assertNotIn('PRIVATE', output.getvalue())

    def test_reinstalled_apps_keep_the_verified_removal_fence(self):
        self.original();self.driver.clean_remove(self.id)
        lease=self.owner.status().copy()
        record=self.owner.store.read('clean-removal-'+self.id).copy()
        def changed(record):raise ValueError('project_apps_remain')
        self.device.verify_clean=changed
        with self.assertRaisesRegex(ValueError,'project_apps_remain'):self.driver.inspect()
        self.assertEqual(self.owner.status(),lease)
        self.assertEqual(self.owner.store.read('clean-removal-'+self.id),record)

    def test_completed_removal_reports_new_home_conflicts_without_rewriting_fence(self):
        import install_device, install_driver, io, json
        from contextlib import redirect_stdout
        self.original()
        self.driver.clean_remove(self.id)
        receipt = self.owner.store.read('clean-removal-' + self.id)
        conflict = ValueError('PRIVATE')
        conflict.home_conflict_paths = ['/media/developer/cleanyourtv', '/var/lib/luma-home']
        for action, options in [('clean-remove', ['--payload', '/tmp/fixture']), ('clean-status', ['--verify-current'])]:
            output = io.StringIO()
            with self.subTest(action=action), patch.object(install_device, 'LocalDevice', return_value=self.device), \
                    patch('installation.Store', return_value=self.owner.store), \
                    patch.object(install_device, 'checked_store', return_value=self.owner.store), \
                    patch.object(self.device, 'verify_clean', side_effect=conflict), \
                    patch.object(self.device, 'preflight', create=True), patch.object(self.device, 'log', create=True), \
                    patch.object(sys, 'argv', ['install_driver', action, '--operation', self.id, *options]), redirect_stdout(output):
                install_driver.main()
            result = json.loads(output.getvalue())
            self.assertEqual(result['state'], 'recovery_required')
            self.assertEqual(result.get('last_failure', {}).get('home_conflict_paths'), conflict.home_conflict_paths)
            self.assertNotIn('PRIVATE', output.getvalue())
            self.assertEqual(self.owner.store.read('clean-removal-' + self.id), receipt)

    def test_pending_removal_cannot_handoff_to_new_install(self):
        self.device.fail='private-cleanup';self.driver.clean_remove(self.id)
        with self.assertRaises(Busy):self.driver._run('b'*32,'install',lambda checkpoint:self.fail('executed'))

    def test_parent_never_rewrites_receipt_after_tail_retirement_started(self):
        def tail(record):
            self.device.cleanup_tail_started=True
            final=dict(record,stage='verified-clean',state='complete',current=True)
            self.owner.store.write('clean-removal-'+self.id,final)
            raise OSError('parent interpreter stopped reading its retired runtime')
        self.device.finish_clean_tail=tail
        reply=self.driver.clean_remove(self.id)
        self.assertFalse(reply['current'])
        persisted=self.owner.store.read('clean-removal-'+self.id)
        self.assertEqual(persisted['stage'],'verified-clean')
        self.assertTrue(persisted['current'])

    def test_final_tv_audit_keeps_first_failure_and_hashes_without_private_nested_data(self):
        original=self.original()
        original.update(config={'ssap':'PRIVATE_SECRET'},raw_error='PRIVATE_SECRET')
        self.owner.store.write('request-'+self.id,original)
        self.driver.read=lambda path:{'phase':'recovery-required','error':'PRIVATE_SECRET','profile':{'key':'PRIVATE_SECRET'}}
        result=self.driver.clean_remove(self.id)
        self.assertEqual(result['stage'],'verified-clean')
        self.assertTrue(result['audit_compacted'])
        self.assertNotIn('PRIVATE_SECRET',str(result))
        self.assertEqual(result['original']['request']['failure'],{'exit_status':127})
        self.assertEqual(len(result['original_digests']['request']),64)
        self.assertNotIn('PRIVATE_SECRET',str(self.owner.store.read('request-'+self.id)))


class HomebrewRemoval(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.client = 'b'*32
        self.target = 'a'*32
        directory = Path(self.tmp.name).resolve()
        self.store = Store(directory/'state', uid=os.getuid())
        self.owner = Ownership(self.store)
        self.device = Device()
        self.driver = Coordinator(self.device, self.owner, read=lambda path:None)
        self.payload = directory/('cytv-product-'+'c'*32)
        self.payload.mkdir(mode=0o700)
        (self.payload/'root').mkdir(parents=True)
        (self.payload/'root-updater').mkdir()
        self.device.preflight = lambda payload, options, product, **kwargs: None
        private_temp = patch('install_device.PRIVATE_TEMP', directory)
        private_temp.start()
        self.addCleanup(private_temp.stop)

    def prior_product(self, action='install', terminal=True):
        with self.owner.operation('product', 'product-'+self.target+'.json') as lease:
            self.owner.stage(lease, 'complete' if terminal else 'root-updater', terminal=terminal)
            self.store.write('request-'+self.target, dict(operation=self.target, action=action, lease=lease['id'],
                stage=lease['stage'], state='complete' if terminal else 'pending'))
            return lease

    def test_first_submission_binds_client_before_cleanup_and_retries_only_current_proof(self):
        lease = self.prior_product()
        downstream = self.device.clean_remove
        def remove(record, save, *, resume=False):
            self.assertEqual(self.store.read('homebrew-removal-'+self.client),
                dict(schema=1, operation=self.client, target=self.target, lease=lease['id']))
            self.assertEqual(record['removal'], self.client)
            status = self.driver.homebrew_remove_status(self.client)
            self.assertEqual(status['state'], 'pending')
            self.assertFalse(status['can_resume'])
            return downstream(record, save)
        self.device.clean_remove = remove
        expected = dict(action='remove', state='complete', stage='verified-clean', code='removal-verified',
                        current=True, restart_required=False, can_resume=False)
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload), expected)
        files = {path.name: path.read_bytes() for path in Path(self.store.root).iterdir()}
        self.device.clean_remove = lambda *args: self.fail('completed ID must not clean again')
        self.assertEqual(self.driver.homebrew_remove_status(self.client), expected)
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload), expected)
        self.assertEqual({path.name: path.read_bytes() for path in Path(self.store.root).iterdir()}, files)

    def test_completed_removal_is_historical_after_current_proof_changes(self):
        self.prior_product()
        self.driver.homebrew_remove(self.client, self.payload)
        self.device.verify_clean = lambda record: False
        self.device.clean_remove = lambda *args: self.fail('completed ID must not clean again')
        for result in (self.driver.homebrew_remove_status(self.client),
                       self.driver.homebrew_remove(self.client, self.payload)):
            self.assertEqual(result['code'], 'removal-not-current')
            self.assertFalse(result['current'])
            self.assertFalse(result['can_resume'])

    def test_new_client_id_cannot_claim_active_desktop_intent(self):
        self.prior_product()
        self.device.fail = 'package-removal'
        self.driver.clean_remove(self.target, self.client)
        calls = list(self.device.calls)
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload)['code'], 'ownership-conflict')
        self.assertEqual(self.device.calls, calls)
        self.assertIsNone(self.store.read('homebrew-removal-'+self.client))

    def test_legacy_product_removal_continues_owned_by_desktop(self):
        original = self.prior_product(action='remove', terminal=False)
        result = self.driver.homebrew_remove(self.client, self.payload)
        self.assertEqual(result['code'], 'ownership-conflict')
        self.assertEqual(self.owner.status(), original)
        self.assertEqual(self.device.calls, [])

    def test_read_only_unknown_never_creates_lock_or_receipt(self):
        self.assertEqual(self.driver.homebrew_remove_status(self.client),
            dict(action='remove', state='unknown', stage='unknown', code='unknown-operation',
                 current=False, restart_required=False, can_resume=False))
        self.assertEqual(list(Path(self.store.root).iterdir()), [])

    def test_lost_reply_after_first_lease_reservation_keeps_the_original_intent(self):
        binding = dict(schema=1, operation=self.client, target=self.client, lease='-')
        self.store.write('homebrew-removal-'+self.client, binding)
        with self.owner.operation('clean-removal', 'product-'+self.client+'.json') as reserved:
            lease = reserved['id']
        self.assertTrue(self.driver.homebrew_remove_status(self.client)['can_resume'])
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload)['state'], 'complete')
        self.assertEqual(self.store.read('homebrew-removal-'+self.client), binding)
        self.assertEqual(self.store.read('clean-removal-'+self.client)['lease'], lease)

    def test_first_lease_reservation_without_binding_is_foreign(self):
        with self.owner.operation('clean-removal', 'product-'+self.client+'.json'):
            pass
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload)['code'], 'ownership-conflict')
        self.assertIsNone(self.store.read('homebrew-removal-'+self.client))
        self.assertIsNone(self.store.read('clean-removal-'+self.client))

    def test_lost_reply_before_ownership_transfer_can_continue_the_bound_receipt(self):
        previous = self.prior_product()
        write = self.store.write
        def interrupt_transfer(name, value):
            if name == 'operation' and value['owner'] == 'clean-removal':
                raise OSError('interrupted ownership transfer')
            return write(name, value)
        with patch.object(self.store, 'write', side_effect=interrupt_transfer):
            self.assertEqual(self.driver.homebrew_remove(self.client, self.payload)['state'], 'recovery_required')
        self.assertEqual(self.owner.status(), previous)
        self.assertEqual(self.store.read('clean-removal-'+self.target)['stage'], 'requested')
        self.assertTrue(self.driver.homebrew_remove_status(self.client)['can_resume'])
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload)['state'], 'complete')

    def test_cli_status_accepts_only_browser_uuid_and_reads_no_payload(self):
        from contextlib import redirect_stderr, redirect_stdout
        import io
        import json
        import install_driver

        stdout = io.StringIO()
        with patch.object(sys, 'argv', ['driver', 'homebrew-remove-status', '--operation', self.client]), \
                patch('install_device.checked_store', return_value=self.store), redirect_stdout(stdout):
            install_driver.main()
        self.assertEqual(json.loads(stdout.getvalue())['state'], 'unknown')
        for extra in (['--payload', str(self.payload)], ['--verify-current'], ['--removal-intent', self.target]):
            with self.subTest(extra=extra), patch.object(sys, 'argv',
                    ['driver', 'homebrew-remove-status', '--operation', self.client, *extra]), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                install_driver.main()
        self.assertEqual(list(Path(self.store.root).iterdir()), [])

    def test_lost_reply_keeps_restart_required_and_explicit_retry_waits_for_boot(self):
        self.prior_product()
        boot = ['11111111-1111-1111-1111-111111111111:session-'+'d'*32]
        next_boot = '22222222-2222-2222-2222-222222222222:session-'+'e'*32
        self.device.boot_id = lambda: boot[0]
        downstream = self.device.clean_remove
        attempts = []
        def remove(record, save, *, resume=False):
            attempts.append(boot[0])
            baseline = record.setdefault('cleanup_boot_id', boot[0])
            if boot[0] == baseline:
                save('restart-required')
                return {'restart_required': True}
            record['cleanup_verified_boot_id'] = boot[0]
            return downstream(record, save)
        self.device.clean_remove = remove
        expected = dict(action='remove', state='recovery_required', stage='restart-required', code='restart-required',
                        current=False, restart_required=True, can_resume=True)
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload), expected)
        self.assertEqual(self.driver.homebrew_remove_status(self.client), expected)
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload), expected)
        self.assertEqual(len(attempts), 1)
        boot[0] = next_boot
        self.assertEqual(self.driver.homebrew_remove_status(self.client), expected)
        self.assertEqual(self.driver.homebrew_remove(self.client, self.payload)['state'], 'complete')
        self.assertEqual(len(attempts), 2)

    def test_unverified_payload_never_writes_consent(self):
        (self.payload/'unrelated').write_text('private')
        result = self.driver.homebrew_remove(self.client, self.payload)
        self.assertEqual(result['code'], 'cleanup-check-failed')
        self.assertNotIn('private', str(result))
        self.assertIsNone(self.owner.status())
        self.assertIsNone(self.store.read('homebrew-removal-'+self.client))


class ConfinedCleanup(unittest.TestCase):
    def test_external_package_readback_requires_catalog_package_and_all_registrations_absent(self):
        import install_device
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folders = ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d')
            for folder in folders:
                (root/folder).mkdir()
            app = install_device.APP
            device = install_device.LocalDevice()
            device.ownership = Mock()
            device.ownership.store.uid = os.getuid()
            device.apps = Mock(return_value={app})
            device.absent = Mock()
            with patch.object(install_device,'BUS',root):
                absent = lambda: device.package_registrations_gone(app)
                self.assertFalse(absent())
                device.apps.return_value = set()
                self.assertTrue(absent())
                device.absent.assert_called_once_with(app)
                leaf = root/'roles.d'/(app+'.service.service.json')
                leaf.symlink_to(root/'missing')
                self.assertFalse(absent())
                leaf.unlink()
                device.absent.side_effect = ValueError('package_remains')
                self.assertFalse(absent())

    def test_removed_root_provision_checks_the_snapshot_without_recreating_sdk_files(self):
        import hashlib
        from clean_removal import verify_removed_root_provision
        spec=importlib.util.spec_from_file_location('qa_cleanup_provision',Path(__file__).resolve().parents[1]/'provision.py')
        provision=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(provision)
        with tempfile.TemporaryDirectory() as tmp:
            paths = {key: Path(tmp)/key for key in provision.FILES}
            entries = {str(path): dict(original='sdk', original_sha256=hashlib.sha256(b'sdk').hexdigest(),
                        installed_sha256='a'*64, mode=0o644, uid=0, gid=0) for path in paths.values()}
            snapshot = dict(version=1, service=provision.NAME, files=entries)
            with patch.dict(sys.modules,{'provision':provision}),patch.object(provision,'FILES',paths):
                verify_removed_root_provision(snapshot)
                self.assertEqual(list(Path(tmp).iterdir()), [])
                paths['role'].symlink_to(Path(tmp)/'missing')
                with self.assertRaises(ValueError):
                    verify_removed_root_provision(snapshot)
                paths['role'].unlink()
                entries[str(paths['role'])]['original']='different'
                with self.assertRaises(ValueError):
                    verify_removed_root_provision(snapshot)

    def test_homebrew_snapshot_is_inventoried_without_desktop_retirement_authority(self):
        import install_device as device
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            private = root/'private'
            private.mkdir(mode=0o700)
            stage = private/('cytv-homebrew-' + 'a'*32)
            stage.mkdir(mode=0o700)
            with patch.multiple(device, TEMP=root, PRIVATE_TEMP=private):
                self.assertEqual(device.support_stages(os.getuid()), [stage])
                self.assertFalse(device.support_stage_path(stage))
                (private/'unknown').mkdir()
                with self.assertRaisesRegex(ValueError, 'unclassified_private_support'):
                    device.support_stages(os.getuid())

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()/'owned';self.root.mkdir(mode=0o700)

    def test_changed_owned_preferences_are_deleted_but_lock_inode_stays(self):
        from clean_removal import retire_tree
        (self.root/'state').mkdir();(self.root/'state/key.json').write_text('changed private key')
        (self.root/'provision.lock').touch();inode=(self.root/'provision.lock').stat().st_ino
        self.assertEqual(retire_tree(self.root,{'state'},{'provision.lock'},os.getuid()),2)
        self.assertEqual((self.root/'provision.lock').stat().st_ino,inode)
        self.assertEqual(retire_tree(self.root,{'state'},{'provision.lock'},os.getuid()),0)

    def test_symlink_and_unclassified_data_prevent_all_deletions(self):
        from clean_removal import retire_tree
        foreign=self.root.parent/'foreign';foreign.write_text('keep')
        (self.root/'config.json').write_text('private')
        (self.root/'code').symlink_to(foreign)
        retire_tree(self.root,{'config.json','code'},uid=os.getuid())
        self.assertFalse((self.root/'code').exists());self.assertEqual(foreign.read_text(),'keep')
        (self.root/'config.json').write_text('private')
        (self.root/'unknown').write_text('do not classify by prefix')
        with self.assertRaises(ValueError):retire_tree(self.root,{'config.json'},uid=os.getuid())
        self.assertTrue((self.root/'config.json').exists())

    def test_interrupted_cleanup_never_recreates_deleted_private_bytes(self):
        from clean_removal import retire_tree
        for name in ('key.json','code.py'):(self.root/name).write_text('private')
        real=os.unlink;calls=[]
        def interrupted(name,**kwargs):
            calls.append(name)
            if name=='key.json':raise OSError('storage failure')
            return real(name,**kwargs)
        with patch('clean_removal.os.unlink',side_effect=interrupted):
            with self.assertRaises(OSError):retire_tree(self.root,{'key.json','code.py'},uid=os.getuid())
        self.assertEqual(calls,['code.py','key.json']);self.assertFalse((self.root/'code.py').exists())
        self.assertEqual(retire_tree(self.root,{'key.json','code.py'},uid=os.getuid()),1)

    def test_package_deleted_updater_never_recreates_its_registrations(self):
        from clean_removal import restore_registrations
        base=self.root.parent/'bus'
        app='com.cleanyourtv.root.updater'
        files={}
        for folder,suffix in (('services.d','.service'),('roles.d','.service.json'),
                              ('client-permissions.d','.service.json'),('api-permissions.d','.api.json')):
            (base/folder).mkdir(parents=True)
            files[str(base/folder/(app+'.service'+suffix))]={'original':'original','installed':'installed'}
        Store(self.root,uid=os.getuid()).write('registration',{'files':files})
        restore_registrations(self.root,app,base,os.getuid(),package_removed=True)
        self.assertFalse(any(os.path.lexists(name) for name in files))
        path=Path(next(iter(files)))
        path.write_text('foreign')
        with self.assertRaisesRegex(ValueError,'registration_ownership_conflict'):
            restore_registrations(self.root,app,base,os.getuid(),package_removed=True)
        self.assertEqual(path.read_text(),'foreign')

    def test_partial_registration_restore_checks_foreign_bytes_before_any_write(self):
        import clean_removal
        base=self.root.parent/'bus';app='com.cleanyourtv.root.updater';files={}
        for folder,suffix in (('services.d','.service'),('roles.d','.service.json'),('client-permissions.d','.service.json'),('api-permissions.d','.api.json')):
            (base/folder).mkdir(parents=True)
            path=base/folder/(app+'.service'+suffix);path.write_text('installed')
            files[str(path)]={'original':'original','installed':'installed'}
        Store(self.root,uid=os.getuid()).write('registration',{'files':files})
        victim=Path(sorted(files)[-1]);victim.write_text('foreign')
        with self.assertRaisesRegex(ValueError,'ownership_conflict'):
            clean_removal.restore_registrations(self.root,app,base,os.getuid())
        self.assertEqual(victim.read_text(),'foreign')
        self.assertTrue(all(Path(name).read_text()=='installed' for name in files if name!=str(victim)))
        victim.write_text('original')
        clean_removal.restore_registrations(self.root,app,base,os.getuid())
        self.assertTrue(all(Path(name).read_text()=='original' for name in files))

    def test_compositor_stock_subprocess_protocol_returns_fresh_proof(self):
        from install_device import LocalDevice
        import inspect, clean_removal
        payload=self.root/'support';(payload/'root-updater').mkdir(parents=True)
        proof={'mode':'stock-compositor','target':{'dev':45851,'ino':5647,'size':50684},'target_sha256':'a'*64}
        (payload/'root-updater/clean_removal.py').write_text('def compositor_stock(payload):\n    return '+repr(proof)+'\n'+inspect.getsource(clean_removal.compositor_stock_report)+inspect.getsource(clean_removal._cleanup_child_report))
        device=LocalDevice();device.payload=payload
        self.assertEqual(device.compositor_stock({'operation':'c'*32}),proof)

    def test_stock_probe_child_failure_survives_process_boundary_without_private_data(self):
        import subprocess, shutil, inspect, clean_removal, deploy
        from install_device import LocalDevice
        from install_driver import failure_summary
        payload=self.root/'probe-support';support=payload/'root-updater';support.mkdir(parents=True)
        shutil.copyfile(Path(clean_removal.__file__),support/'clean_removal.py')
        # Load the actual producer and its normal dependency closure in a fresh interpreter.
        source=Path(clean_removal.__file__).parent
        for name in ('install_driver.py','installation.py'):
            shutil.copyfile(source/name,support/name)
        shutil.copytree(source/'updater',support/'updater')
        (support/'deploy.py').write_text('def verify_bundle(*args,**kwargs):\n    raise PermissionError(13,"PRIVATE message","/PRIVATE path")\n'
            +inspect.getsource(deploy.install_failure_details))
        device=LocalDevice();device.payload=payload
        with self.assertRaises(subprocess.CalledProcessError) as caught:
            device.compositor_stock({'operation':'c'*32})
        self.assertEqual(caught.exception.returncode,1)
        self.assertIn(b'PRIVATE message',caught.exception.stderr)
        summary=failure_summary(caught.exception)
        detail=summary.get('cleanup_probe',{})
        self.assertEqual(detail.get('exception_type'),'PermissionError')
        self.assertEqual(detail.get('errno'),13)
        self.assertIn({'file':'deploy.py','line':2},detail.get('frames',[]))
        self.assertNotIn('PRIVATE',str(summary))

    def test_stock_proof_failure_exports_only_paths_from_matching_removal(self):
        import json, subprocess
        from install_device import LocalDevice
        from install_driver import failure_summary
        record = {'operation': 'c' * 32, 'removal': 'a' * 32}
        paths = ['/media/developer/cleanyourtv', '/var/lib/webosbrew/homechooser']
        reply = dict(record, cleanup_error='route-changed', state='recovery_required', stage='private-cleanup',
                     current=False, home_conflict_paths=paths)
        for changes, expected in [({}, paths), ({'removal': 'd' * 32}, None),
                                  ({'cleanup_error': 'other'}, None), ({'home_conflict_paths': ['/PRIVATE']}, None)]:
            with self.subTest(changes=changes):
                result = subprocess.CompletedProcess(['node'], 1, json.dumps(dict(reply, **changes)).encode(), b'PRIVATE')
                with patch('subprocess.run', return_value=result), self.assertRaises(subprocess.CalledProcessError) as caught:
                    LocalDevice().compositor_stock(record)
                summary = failure_summary(caught.exception)
                self.assertEqual(summary.get('home_conflict_paths'), expected)
                self.assertNotIn('PRIVATE', str(summary))

    def test_stock_proof_readback_error_survives_only_for_the_current_removal(self):
        import json, subprocess
        from install_device import LocalDevice
        from install_driver import failure_summary
        record = {'operation':'c' * 32, 'removal':'a' * 32}
        detail = {'check':'key-filters', 'reason':'timeout'}
        reply = dict(record, cleanup_error='cleanup-readback-unavailable',
                     cleanup_readback=dict(detail, stderr='PRIVATE', error_code=42))
        for changes, expected in [({}, detail), ({'operation':'f' * 32}, None),
                                  ({'cleanup_readback':dict(detail, reason='PRIVATE')}, None)]:
            with self.subTest(changes=changes):
                result = subprocess.CompletedProcess(['node'], 1, json.dumps(dict(reply, **changes)).encode(), b'PRIVATE')
                with patch('subprocess.run', return_value=result), self.assertRaises(subprocess.CalledProcessError) as caught:
                    LocalDevice().compositor_stock(record)
                summary = failure_summary(caught.exception)
                self.assertEqual(summary.get('cleanup_readback'), expected)
                self.assertNotIn('PRIVATE', str(summary))

    def test_stock_probe_invalid_child_output_cannot_become_route_or_private_diagnostic(self):
        import json, subprocess, deploy
        from install_device import LocalDevice
        from install_driver import failure_summary
        device=LocalDevice();device.payload=self.root/'support'
        outputs=[b'PRIVATE',b'x'*8193,json.dumps({'returnValue':True,'result':{'mode':'PRIVATE'}}).encode(),
            json.dumps({'returnValue':False,'cleanup_probe':{'exception_type':'PRIVATE','frames':[]}}).encode(),
            json.dumps({'returnValue':False,'cleanup_probe':{'exception_type':'ValueError','frames':[{}]*9}}).encode()]
        for output in outputs:
            error=subprocess.CalledProcessError(1,['PRIVATE'],output=output,stderr=b'PRIVATE')
            with patch.object(deploy,'command',side_effect=error),self.assertRaises(subprocess.CalledProcessError) as caught:
                device.compositor_stock({'operation':'c'*32})
            self.assertIs(caught.exception,error)
            self.assertEqual(failure_summary(error),{'exception_type':'CalledProcessError','exit_status':1})

    def test_stock_probe_recursive_diagnostic_keeps_original_subprocess_failure(self):
        import subprocess, deploy, install_device
        from install_device import LocalDevice
        device=LocalDevice();device.payload=self.root/'support'
        error=subprocess.CalledProcessError(1,['PRIVATE'],output=b'['*2000+b']'*2000)
        with patch.object(deploy,'command',side_effect=error),patch.object(install_device.json,'loads',side_effect=RecursionError):
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                device.compositor_stock({'operation':'c'*32})
        self.assertIs(caught.exception,error)

    def test_native_deploy_child_keeps_mutex_and_ignores_only_its_parent_lease(self):
        from install_device import LocalDevice
        payload=self.root/'support';root=payload/'root';root.mkdir(parents=True)
        owner=Ownership(Store(self.root/'installation',uid=os.getuid()))
        (root/'deploy.py').write_text('''import fcntl,json,os
def checked_file(root,name):return b'{"routing":"compositor-keyfilter-v1"}'
def experimental_admission(routing,owned_operation=None):
    assert routing=='compositor-keyfilter-v1'
    path=os.path.dirname(os.path.dirname(__file__))+'/../installation/ownership.lock'
    inherited=int(open(os.path.dirname(__file__)+'/lease-fd').read())
    assert os.fstat(inherited).st_ino==os.stat(path).st_ino
    fd=os.open(path,os.O_RDWR)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:raise AssertionError('child lost original mutex')
    finally:os.close(fd)
    return owned_operation
def install(bundle,experimental_c1_gate=False,_experimental_admission=None):
    assert experimental_c1_gate is True
    return {'returnValue':True,'observed_lease':_experimental_admission}
''')
        device=LocalDevice();device.ownership=owner
        with owner.operation('product','product-'+'c'*32+'.json') as lease:
            device.operation=lease
            (root/'lease-fd').write_text(str(owner.fd))
            result=device.native_deploy(payload)
            self.assertEqual(result,{'returnValue':True,'observed_lease':lease['id']})

    def test_current_native_restore_selects_only_verified_new_bundle_executable(self):
        import hashlib
        import clean_removal
        from unittest.mock import Mock
        payload=self.root/'bundle';(payload/'runtime').mkdir(parents=True)
        native=payload/'runtime/c1-home-gate';native.write_bytes(b'current native');native.chmod(0o600)
        backend=Mock();backend.STATE=self.root/'old';backend.selection.return_value={'routing':'mount-v1','native_sha256':'0'*64}
        cli=Mock();cli.gate_backend.return_value=backend
        backend.STATE.mkdir(mode=0o700)
        selection=backend.STATE/'home-backend.json';selection.write_text('{"schema":1}')
        def restore(mode):
            self.assertEqual(mode,'restore');self.assertEqual(backend.binary(backend.STATE,os.getuid()),native)
            return 'restored'
        cli.main.side_effect=restore
        with patch.dict(sys.modules,{'cli':cli}),patch('deploy.verify_bundle',return_value={'files':{'runtime/c1-home-gate':hashlib.sha256(native.read_bytes()).hexdigest()}}),patch('deploy.checked_file',return_value=native.read_bytes()):
            before=list(sys.path)
            try:
                result=clean_removal.runtime_restore(payload,os.getuid())
                self.assertEqual(result['result'],'restored')
                self.assertEqual(result['native_restored_sha256'],hashlib.sha256(b'{"schema":1}').hexdigest())
                cli.main.side_effect=lambda mode:'absent'
                self.assertNotIn('native_restored_sha256',clean_removal.runtime_restore(payload,os.getuid()))
                def drift(mode):
                    selection.write_text('{"schema":2}')
                    return 'restored'
                cli.main.side_effect=drift
                with self.assertRaisesRegex(ValueError,'native_recovery_selection_changed'):
                    clean_removal.runtime_restore(payload,os.getuid())
            finally:sys.path[:]=before
        self.assertEqual(native.stat().st_mode&0o777,0o700)


    def test_compositor_removal_uses_recovery_with_stock_readback(self):
        import hashlib
        import clean_removal
        from unittest.mock import Mock

        payload = self.root / 'bundle'
        runtime = payload / 'runtime'
        runtime.mkdir(parents=True)
        native = runtime / 'c1-keyfilter-guard'
        native.write_bytes(b'current native')
        native.chmod(0o600)
        backend = Mock()
        backend.STATE = self.root / 'old'
        backend.STATE.mkdir(mode=0o700)
        selection = b'{"schema":3,"routing":"compositor-keyfilter-v1"}'
        (backend.STATE / 'home-backend.json').write_bytes(selection)
        backend.selection.return_value = {'routing': 'compositor-keyfilter-v1'}
        cli = Mock()
        cli.gate_backend.return_value = backend

        def restore(root, uid):
            self.assertEqual(backend.binary(root, uid), native)
            return 'restored'

        backend.restore_for_removal.side_effect = restore
        manifest = {'files': {'runtime/c1-keyfilter-guard': hashlib.sha256(native.read_bytes()).hexdigest()}}
        with patch.dict(sys.modules, {'cli': cli, 'c1_keyfilter': backend}), \
                patch('deploy.verify_bundle', return_value=manifest), \
                patch('deploy.checked_file', return_value=native.read_bytes()), \
                patch.object(sys, 'path', list(sys.path)):
            result = clean_removal.runtime_restore(payload, os.getuid())
        cli.main.assert_not_called()
        backend.restore_for_removal.assert_called_once_with(backend.STATE, os.getuid())
        self.assertEqual(result['result'], 'restored')
        self.assertEqual(result['native_restored_sha256'], hashlib.sha256(selection).hexdigest())


class PackageRemoval(unittest.TestCase):
    def test_automatic_resume_never_reissues_an_unconfirmed_or_reappeared_package(self):
        import clean_removal
        from unittest.mock import Mock
        app, other = clean_removal.APPS[:2]
        device = Mock()
        for outcome in ('removing', 'terminal', 'absent'):
            record = {'packages': {other: {'state': outcome}}}
            with patch('observed_install.remove', side_effect=AssertionError('unexpected submission')):
                with self.assertRaisesRegex(ValueError, 'package_removal_unconfirmed'):
                    clean_removal.remove_packages(device, record, self.fail, present={app, other}, resume=True)

    def test_automatic_resume_skips_missing_package_and_removes_only_the_next_one(self):
        import clean_removal
        from unittest.mock import Mock
        app, other = clean_removal.APPS[:2]
        record = {'packages': {app: {'state': 'removing'}}}
        device = Mock()
        device.apps.return_value = set()
        submitted = []
        def remove(identity, timeout):
            submitted.append(identity)
            return {'completed': True, 'event': {'id': identity, 'details': {'packageId': identity, 'state': 'removed'}}}
        with patch('observed_install.remove', side_effect=remove):
            clean_removal.remove_packages(device, record, lambda stage: None, present={other}, resume=True)
        self.assertEqual(submitted, [other])
        clean_removal.validate_package_receipts(record)

    def test_old_unknown_is_separate_from_new_remove_terminal(self):
        import clean_removal
        from unittest.mock import Mock
        app=clean_removal.APPS[0];present={app};calls=[]
        device=Mock();device.apps.side_effect=lambda:set(present)
        def absent(identity,terminal=None):self.assertNotIn(identity,present)
        device.absent.side_effect=absent
        def remove(identity,timeout):
            calls.append(identity);present.remove(identity)
            return {'completed':True,'event':{'id':identity,'details':{'packageId':identity,'state':'removed'}}}
        record={'packages':{},'original':{'outcome':'unknown'}}
        with patch('observed_install.remove',side_effect=remove):
            clean_removal.remove_packages(device,record,lambda stage:None)
            clean_removal.remove_packages(device,record,lambda stage:None)
        self.assertEqual(calls,[app]);self.assertEqual(record['original']['outcome'],'unknown')

    def test_retry_uses_one_catalog_read_and_sweeps_only_reappeared_packages(self):
        import clean_removal
        app = clean_removal.APPS[0]
        present = set()

        class Device:
            def __init__(self):
                self.reads = 0
                self.sweeps = []
                self.residue = set()

            def apps(self):
                self.reads += 1
                return present.copy()

            def absent(self, identity):
                if identity in self.residue:
                    raise ValueError('package_remains')

            def sweep_package(self, identity, record):
                self.sweeps.append(identity)
                self.residue.discard(identity)

        device = Device()
        record = {'packages': {identity: {'state': 'absent', 'readback': {'app': identity, 'absent': True}}
                               for identity in clean_removal.APPS}}
        clean_removal.remove_packages(device, record, lambda stage: self.fail('replayed package checkpoint'))
        self.assertEqual(device.reads, 1)
        self.assertEqual(device.sweeps, [])

        device.residue.add(app)
        clean_removal.remove_packages(device, record, lambda stage: None)
        self.assertEqual(device.sweeps, [app])
        self.assertEqual(device.reads, 2)

    def test_retry_skips_absent_package_after_connection_loss(self):
        import clean_removal
        from unittest.mock import Mock
        app=clean_removal.APPS[0];device=Mock();device.apps.return_value={app}
        record={'packages':{}}
        with patch('observed_install.remove',side_effect=OSError('lost')) as remove:
            with self.assertRaises(OSError):clean_removal.remove_packages(device,record,lambda stage:None)
            device.apps.return_value=set()
            clean_removal.remove_packages(device,record,lambda stage:None)
        self.assertEqual(remove.call_count,1)


class PartialDeviceRemoval(unittest.TestCase):
    def test_surface_result_revalidated_at_child_boundary(self):
        from install_driver import cleanup_probe_details
        for reason, check, value in (
                ('effect_busy', 'stock-surface-unverified', 'cytv-visible'),
                ('ui_release_failed', 'stock-routing-unverified', 'unknown'),
                ('ui_release_failed', 'stock-surface-unavailable', 'cytv-visible'),
                ('ui_release_failed', 'stock-surface-unverified', ['PRIVATE']),
                ('ui_release_failed', 'stock-surface-unverified', 'cytv-visible/PRIVATE')):
            detail = cleanup_probe_details(dict(exception_type='ValueError', native_reason=reason,
                                                restore_check=check, surface_result=value))
            self.assertNotIn('surface_result', detail)

    def test_isolated_embedded_rollback_requires_live_alias_retirement(self):
        driver, identifier, *_ = self.fixture(fresh=True)
        import provision, hashlib, json
        store = driver.ownership.store
        device = driver.device
        device.ownership=driver.ownership
        descriptor=json.dumps(dict(schema=4,backend='c1-native-gate',experimental=True))
        store.write('routing-backup-'+identifier,{'home-backend.json':descriptor})
        record=dict(operation=identifier,native_restored_sha256=hashlib.sha256(descriptor.encode()).hexdigest())
        snapshot={'phase':'rolled-back'}
        with patch.dict(sys.modules,{'runtime':None,'runtime.c1_gate':None}), \
                patch.object(provision,'verify_embedded_activation_retired',side_effect=ValueError('alias live')) as probe, \
                patch.object(provision,'verify_beta_removal_registration') as generic:
            with self.assertRaisesRegex(ValueError,'alias live'):device.verify_beta_rollback(record,snapshot)
            probe.assert_called_once_with(snapshot)
            generic.assert_not_called()
            record['native_restored_sha256']='0'*64
            device.verify_beta_rollback(record,snapshot)
            generic.assert_called_once_with(device.rpc,snapshot)

    def test_completed_embedded_install_needs_its_original_terminal_before_draining(self):
        import install_device, json
        from test_observed_install import EmbeddedSubmission
        driver, identifier, root, *_ = self.fixture(fresh=True)
        store = driver.ownership.store
        device = driver.device
        device.ownership=driver.ownership
        deploy=dict(version=1,app=install_device.APP,stage='installed-recovery-only')
        request=dict(action='install',stage='complete',state='complete',code='verified',
                     operation=identifier,lease='b'*32,home_changed=False,
                     result=dict(returnValue=True,installed=install_device.APP,home_changed=False))
        record=dict(operation=identifier,lease=request['lease'],done=['original-writers-fenced'],
                    original=dict(request=request,lease=dict(owner='product',terminal=True,
                        stage='complete',id=request['lease'],journal='product-'+identifier+'.json'),
                        components=dict(deploy=deploy)),fenced_components=dict(deploy=deploy))
        descriptor=json.dumps(dict(schema=4,backend='c1-native-gate'))
        (root/'home-backend.json').write_text(descriptor)
        store.write('routing-backup-'+identifier,{'home-backend.json':descriptor})
        store.write('request-'+identifier,request)
        (root/'deploy.json').write_text(json.dumps(dict(deploy,stage='cancellation-admitted')))
        receipt=EmbeddedSubmission().run_pair()
        (root/'install-terminal.json').write_text(json.dumps(receipt))
        (root/'ls2-provision-snapshot.json').write_text(json.dumps({'service':install_device.APP+'.service'}))
        self.assertTrue(device.completed_preview(record))
        with patch.dict(request,home_changed=True):self.assertFalse(device.completed_preview(record))
        (root/'install-terminal.json').write_text('{}')
        self.assertFalse(device.completed_preview(record))

    def lockdown_retry_fixture(self, metadata=True):
        import copy,json,types,install_device
        from cytv.system_updater_remove import SCRIPT
        fixture=self.fixture();driver,identifier,root,updater,payload,calls,present=fixture
        base=install_device.BUS;system=install_device.SUPERVISOR;system.mkdir(mode=0o700)
        app='com.cleanyourtv.root.updater';service=app+'.service'
        paths={key:base/folder/(service+suffix) for key,folder,suffix in (
            ('service','services.d','.service'),('role','roles.d','.service.json'),
            ('client','client-permissions.d','.service.json'),('api','api-permissions.d','.api.json'))}
        installed_api=json.dumps({'fixture.api':[service+'/status',service+'/install']})
        disabled_api=json.dumps({'fixture.api':[service+'/status']})
        registration={'files':{}}
        for key,path in paths.items():
            path.parent.mkdir(parents=True,exist_ok=True)
            original='{"sdk":[]}' if key=='api' else 'SDK '+key
            installed=installed_api if key=='api' else 'private '+key
            path.write_text(installed);path.chmod(0o600)
            registration['files'][str(path)]={'original':original,'installed':installed,
                                             'mode':0o600,'uid':os.getuid(),'gid':os.getgid()}
            if not metadata:
                for name in ('mode','uid','gid'):registration['files'][str(path)].pop(name)
        disabled=copy.deepcopy(registration);disabled['files'][str(paths['api'])]['installed']=disabled_api
        original_raw=json.dumps(registration);disabled_raw=json.dumps(disabled)
        receipt=updater/'registration.json';receipt.write_text(disabled_raw);receipt.chmod(0o600)
        paths['api'].write_text(disabled_api)
        legacy={'schema':1,'files':{str(paths['api']):{'original':installed_api,'disabled':disabled_api,'mode':0o600},
                                   str(receipt):{'original':original_raw,'disabled':disabled_raw,'mode':0o600}}}
        Store(system,uid=os.getuid()).write('legacy-lockdown',legacy)
        module=types.ModuleType('cleanup_system_updater');exec(SCRIPT,module.__dict__);module.ROOT_UPDATER=updater
        patcher=patch.dict(sys.modules,{'cleanup_system_updater':module});patcher.start();self.addCleanup(patcher.stop)
        return fixture,module,system,paths,legacy

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_embedded_no_instance_cannot_retire_a_pending_preview(self):
        import deploy
        from runtime import c1_keyfilter as backend
        from runtime import embedded_home as embedded
        from test_embedded_keyfilter_guard import BOOT, EmbeddedKeyfilterGuardTests

        guard = EmbeddedKeyfilterGuardTests()
        guard.setUp()
        self.addCleanup(guard.tearDown)
        driver, identifier, root, _, _, calls, present = self.fixture(unknown=True)
        request = 'request-' + identifier
        original = driver.ownership.store.read(request)
        (root / 'c1-keyfilter').mkdir(mode=0o700)
        (guard.root / 'luna-close-reply').write_text('{"returnValue":false,"errorText":"app is not running"}')
        selected = dict(schema=4, admission=dict(
            target_sha256='3436252e8f41b1a853d71c52105b84cefbb0f8d447aba68fa1af7cd30df10199'))
        # A queued launch can gain its web process after a valid snapshot.
        row = dict(id='example.player', processid='instance', webprocessid='234')
        rows = [row]

        def restore(args):
            return dict(returnValue=True, result=backend.restore_for_removal(root, os.getuid()))

        with patch.object(backend, 'selection', return_value=selected), \
                patch.object(backend, 'boot_identity', return_value=BOOT), \
                patch.object(backend, 'binary', return_value=guard.binary), \
                patch.object(backend, 'stop_controller'), patch.object(backend, 'change_chain'), \
                patch.object(embedded, 'current', return_value=(42, embedded.STOCK_QML)), \
                patch.object(backend, 'luna', return_value=dict(returnValue=True, running=rows)) as luna, \
                patch.object(deploy, 'command', side_effect=restore), patch.object(driver.device, 'log'):
            for running in (False, True):
                if running:
                    rows.append(dict(row, id=backend.APP, webprocessid='235'))
                result = driver.clean_remove(identifier)
                self.assertEqual(result['stage'], 'original-writers-fenced')
                self.assertEqual(result['state'], 'recovery_required')
                self.assertEqual(result['last_failure']['cleanup_step'], 'runtime-restore')
                self.assertEqual(backend.read_intent(root, os.getuid())['phase'], 'recovering')
                self.assertEqual(driver.ownership.store.read(request), original)
                self.assertTrue(present)
                self.assertFalse(any(call.startswith(('remove-', 'cleanup-')) for call in calls))
            luna.assert_not_called()

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_absent_embedded_preview_requires_two_boot_proof_before_cleanup(self):
        import hashlib
        import json
        import deploy
        import install_device
        from runtime import c1_keyfilter as backend, embedded_home as embedded
        from test_embedded_keyfilter_guard import BOOT, EmbeddedKeyfilterGuardTests

        guard = EmbeddedKeyfilterGuardTests()
        guard.setUp()
        self.addCleanup(guard.tearDown)
        driver, identifier, root, _, _, calls, present = self.fixture(unknown=True)
        import provision
        device = driver.device
        original = dict(driver.store.read('request-'+identifier), home_changed=False)
        driver.store.write('request-'+identifier, original)
        (root/'c1-keyfilter').mkdir(mode=0o700)
        selected = dict(schema=4, backend='c1-native-gate', experimental=True,
                        routing='compositor-keyfilter-v1', native_sha256='a'*64,
                        admission=dict(model='60UJ6050-UA', firmware='06.10.55', webos='3.9.0',
                            target_sha256='3436252e8f41b1a853d71c52105b84cefbb0f8d447aba68fa1af7cd30df10199',
                            target=dict(ino=1, dev=1, size=52, mtime_ns=1)))
        descriptor = root/'home-backend.json'
        descriptor.write_text(json.dumps(selected))
        digest = hashlib.sha256(descriptor.read_bytes()).hexdigest()
        reply = guard.root/'luna-close-reply'
        reply.write_text('{"returnValue":false,"errorText":"no app description"}')
        row = dict(id='other.player', processid='instance', webprocessid='234')
        wam = dict(returnValue=True, running=[row])
        rpc = device.rpc

        def read(method, data):
            if method == 'com.palm.webappmanager/listRunningApps':
                return wam
            return rpc(method, data)

        def restore(args):
            mode = next((v for v in ('checkpoint','restarted') if 'missing_preview='+repr(v) in args[-1]), None)
            result = backend.restore_for_removal(root, os.getuid(), missing_preview=mode)
            return dict(returnValue=True, result=result, native_restored_sha256=digest)

        def held():
            result = driver.clean_remove(identifier)
            self.assertEqual(result['stage'], 'original-writers-fenced', result)
            self.assertEqual(result['done'], ['original-writers-fenced'])
            self.assertEqual(driver.store.read('request-'+identifier), original)
            self.assertTrue(descriptor.exists())
            self.assertFalse(any(c.startswith(('remove-', 'cleanup-')) for c in calls))

        with patch.object(provision, 'LEGACY_NODE_BETA', True), patch.object(device, 'log'), \
             patch.object(device, 'rpc', side_effect=read), patch.object(deploy, 'command', side_effect=restore), \
             patch.object(backend, 'boot_identity', return_value=BOOT), \
             patch.object(backend, 'binary', return_value=guard.binary), patch.object(backend, 'stop_controller'), \
             patch.object(backend, 'change_chain'), patch.object(embedded, 'matches', return_value=True) as matches, \
             patch.object(embedded, 'current', return_value=(42, embedded.STOCK_QML)) as current:
            held()  # A registered app could still have a queued launch.
            present.clear()
            matches.return_value = False
            held()
            matches.return_value = True
            reply.write_text('{"returnValue":false,"errorText":"not authorized"}')
            held()
            reply.write_text('{"returnValue":false,"errorText":"no app description"}')
            for _ in range(2):
                result = driver.clean_remove(identifier)
                self.assertEqual(result['stage'], 'restart-required', result)
                self.assertEqual(result['done'], ['original-writers-fenced'])
                self.assertTrue(descriptor.exists())
                self.assertFalse(any(c.startswith(('remove-', 'cleanup-')) for c in calls))
            # The kernel ID can repeat. The volatile session token must change.
            session = device.boot_id().split(':')[0]+':session-'+'b'*32
            device.boot_id = lambda: session
            driver = Coordinator(device, Ownership(driver.store), driver.read)
            present.add(deploy.APP)
            held()
            present.clear()
            for path in (root/'ls2-provision-snapshot.json', root/'service',
                         install_device.INIT/'50-clean-your-tv-root', device.package_paths(deploy.APP)[0]):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                held()
                path.unlink()
            wam['running'].append(dict(row, id=deploy.APP))
            held()
            wam['running'].pop()
            wam['returnValue'] = False
            held()
            wam['returnValue'] = True
            wam['running'].append({'id':'incomplete'})
            held()
            wam['running'].pop()
            current.return_value = (42, 'foreign')
            held()
            current.return_value = (42, embedded.STOCK_QML)
            reply.write_text('{"returnValue":false,"errorText":"app is not running"}')
            # A late launch after readback must still veto all package work.
            cleanup = device.shared_cleanup
            def delayed(action, record, **kwargs):
                if action == 'stop':
                    wam['running'].append(dict(row, id=deploy.APP))
                return cleanup(action, record, **kwargs)
            with patch.object(device, 'shared_cleanup', side_effect=delayed):
                blocked = driver.clean_remove(identifier)
                self.assertEqual(blocked['stage'], 'controls-restored')
                self.assertEqual(blocked['packages'], {})
                self.assertTrue(descriptor.exists())
            wam['running'].pop()
            # Even with an absent preview receipt, another package failure
            # must not retire the journal needed for the reboot proof.
            with patch.object(device, 'sweep_package', side_effect=OSError('other package unavailable')):
                partial = driver.clean_remove(identifier)
                self.assertEqual(partial['stage'], 'package-removal')
                self.assertEqual(partial['packages'][deploy.APP]['state'], 'absent')
                self.assertTrue(descriptor.exists())
                self.assertEqual(driver.store.read('request-'+identifier), original)
            with patch.object(device, 'sweep_package', wraps=device.sweep_package) as sweep:
                result = driver.clean_remove(identifier)
                self.assertFalse(any(call.args[0] == deploy.APP for call in sweep.call_args_list))
            self.assertEqual(result['stage'], 'verified-clean', result)
            self.assertFalse(any(c.startswith('remove-') for c in calls))
            self.assertFalse(descriptor.exists())
            self.assertTrue(driver.inspect(for_install=True)['can_install'])

    def test_restore_subprocess_failure_names_boundary_and_retains_inverse(self):
        import subprocess, deploy
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        original=driver.ownership.store.read('request-'+identifier)
        inverse='{"fixture":"PRIVATE routing inverse"}'
        (root/'profile-trial.json').write_text(inverse)
        error=subprocess.CalledProcessError(1,['PRIVATE command'],output=b'PRIVATE output',stderr=b'PRIVATE stderr')
        with patch.object(deploy,'command',side_effect=error),patch.object(driver.device,'log'):
            result=driver.clean_remove(identifier)
        self.assertEqual(result['last_failure'],{'exception_type':'CalledProcessError','exit_status':1,
            'stage':'original-writers-fenced','cleanup_step':'runtime-restore'})
        self.assertEqual(result['state'],'recovery_required')
        self.assertFalse(result['current'])
        self.assertEqual(driver.ownership.store.read('request-'+identifier),original)
        self.assertEqual((root/'profile-trial.json').read_text(),inverse)
        self.assertEqual(driver.ownership.store.read('routing-backup-'+identifier)['profile-trial.json'],inverse)
        self.assertFalse(any(call.startswith(('remove-','cleanup-')) for call in calls))
        self.assertNotIn('PRIVATE',str(result['last_failure']))

    def test_current_runtime_child_proof_gates_destructive_removal(self):
        self.current_runtime_child_proof_gates_destructive_removal()

    def test_reported_webos6_content_home_pair_finishes_original_removal(self):
        self.current_runtime_child_proof_gates_destructive_removal(content_home=True)

    def current_runtime_child_proof_gates_destructive_removal(self, content_home=False):
        import hashlib
        import json
        import shutil
        import subprocess
        import deploy
        from runtime import c1_keyfilter as backend
        from test_keyfilter_guard import KeyfilterGuardTests, BOOT, TOKEN
        if not shutil.which('cc'):
            self.skipTest('POSIX compiler required')
        driver, identifier, root, _, payload, calls, present = self.fixture()
        guard = KeyfilterGuardTests()
        self.addCleanup(guard.tearDown)
        guard.setUp()
        admission = dict(model='OLED48A19LA', firmware='03.53.45', webos='6.5.3',
                         target_sha256='b'*64, target=dict(dev=1, ino=2, size=52, mtime_ns=3))
        if content_home:
            admission.update(model='65NANO926PB', firmware='03.34.55', webos='6.3.2')
        else:
            admission.update(model='55UN8060PVB', firmware='04.50.52', webos='5.5.0')
        uid = os.getuid()
        with patch.object(backend, 'boot_identity', return_value=BOOT):
            backend.prepare(root, 'a'*64, admission, uid)
        own = backend.filter_entry(root)
        vendor = dict(file='/usr/lib/qt5/qml/KeyFilters/systemUi.js', handler='handleSystemKeys')
        backend.atomic(root/'c1-keyfilter/ownership.json', dict(schema=1, entry=own, token=TOKEN), uid)
        for name in ('stopped', 'outcome'):
            path = guard.root/'state'/name
            path.write_text(TOKEN+' broker_expired\n')
            path.chmod(0o600)
        (guard.root/'luna-reply').write_text('{"returnValue":false,"errorCode":41}')

        chain = root.parent/'fixture-chain.json'
        chain.write_text(json.dumps([own, vendor]))
        rows = root.parent/'fixture-surfaces.json'
        sam_refusal = root.parent/'sam-refusal'
        surface_refusal = root.parent/'surface-refusal'
        ribbon = root.parent/'ribbon'
        fixture_runtime = payload/'root/runtime'
        source = Path(deploy.__file__).parent
        support = payload/'root-updater'
        for name in ('clean_removal.py', 'install_driver.py', 'installation.py', 'deploy.py',
                     'observed_install.py', 'installer_status.py', 'python_binding.py'):
            shutil.copyfile(source/name, support/name)
        shutil.copytree(source/'updater', support/'updater', ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(source/'runtime', fixture_runtime, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('__pycache__'))
        (fixture_runtime/'compositor_home.py').replace(fixture_runtime/'c1_keyfilter.py')
        (fixture_runtime/'compositor-home-filter.js').replace(fixture_runtime/'c1-home-filter.js')
        native = fixture_runtime/'c1-keyfilter-guard'
        shutil.copyfile(guard.binary, native)

        # Adapt the fixed TV paths, UID and bus for the isolated child.
        with (support/'clean_removal.py').open('a') as stream:
            stream.write(f'\nruntime_restore_report.__defaults__=({uid},)\n')
        with (fixture_runtime/'device_adapter.py').open('a') as stream:
            stream.write(f'\nSTATE=Path({str(root)!r})\nEXPECTED_UID={uid}\n')
        with (fixture_runtime/'c1_gate.py').open('a') as stream:
            stream.write(f'\nSTATE=Path({str(root)!r})\n')
        with (fixture_runtime/'c1_keyfilter.py').open('a') as stream:
            stream.write(f"""
def boot_identity(): return {BOOT!r}
def read_chain(): return json.loads(Path({str(chain)!r}).read_text())
def write_chain(value, **kwargs): Path({str(chain)!r}).write_text(json.dumps(value))
surface_reads = 0
ribbon = Path({str(ribbon)!r})
if ribbon.exists():
    WEBOS5_RIBBON_SYSTEM_UI_SHA256 = hashlib.sha256(b'fixture-handler').hexdigest()
    def vendor_script(path): return b'fixture-handler'

def luna(uri, payload, **kwargs):
    global surface_reads
    if ribbon.exists():
        if uri == 'luna://com.webos.settingsservice/getSystemSettings':
            return dict(returnValue=True, settings=dict(defaultApps=dict(home=STOCK)))
        if uri == 'luna://com.webos.service.applicationmanager/launch':
            assert payload == dict(id=STOCK, params=dict(launchType='homeKey'))
            ribbon.write_text('launched')
            return dict(returnValue=True)
        if uri == 'luna://com.webos.service.applicationmanager/getForegroundAppInfo':
            assert ribbon.read_text() == 'launched'
            return dict(returnValue=True, appId=STOCK)
    if uri == 'luna://com.webos.applicationManager/getForegroundAppInfo':
        if ribbon.exists() and not Path({str(sam_refusal)!r}).exists():
            return dict(returnValue=True, appId='')
        if Path({str(sam_refusal)!r}).exists():
            raise RuntimeError('PRIVATE SAM client error')
        return dict(returnValue=True, appId={'content.youtube' if content_home else backend.STOCK!r})
    if uri == 'luna://com.webos.surfacemanager/getForegroundAppInfo':
        if Path({str(surface_refusal)!r}).exists():
            raise TimeoutError('PRIVATE compositor client error')
        windows = json.loads(Path({str(rows)!r}).read_text())
        surface_reads += 1
        # The content card precedes the LG Home surface on the first read.
        if {content_home!r} and surface_reads == 1 and len(windows) == 2 and windows[1].get('windowType') == HOME:
            windows = windows[:1]
        return dict(returnValue=True, foregroundAppInfo=windows)
    raise AssertionError(uri)
""")
        # Keep current-bundle digest and executable checks real.
        package = deploy.APP+'_0.0.1_all.ipk'
        root_bundle = payload/'root'
        release = dict(application_id=deploy.APP, version='0.0.1', home_backend=backend.BACKEND,
                       experimental=True, routing=backend.ROUTING, native_sha256=hashlib.sha256(native.read_bytes()).hexdigest(),
                       capabilities=['theme-receiver-v1','wallpaper-media-v1','c1-keyfilter-v1'])
        (root_bundle/'release.json').write_text(json.dumps(release))
        for name in (*deploy.SUPPORT_FILES, package, 'SHA256SUMS'):
            path = root_bundle/name
            path.parent.mkdir(exist_ok=True)
            path.touch()
        files = (*deploy.SUPPORT_FILES, *('runtime/'+name for name in deploy.RUNTIME_FILES),
                 'runtime/c1_gate.py', 'runtime/c1_keyfilter.py', 'runtime/c1-home-filter.js',
                 'runtime/c1-keyfilter-guard', package, 'SHA256SUMS', 'release.json')
        (root_bundle/'bundle.json').write_text(json.dumps({'package':package, 'files':{
            name:hashlib.sha256((root_bundle/name).read_bytes()).hexdigest() for name in files}}))

        stock = dict(appId=backend.STOCK, windowType=backend.CARD, displayId=0)
        screensaver = dict(appId='com.webos.app.screensaver',
                           windowType='_WEBOS_WINDOW_TYPE_SCREENSAVER', displayId=0)
        effect_lock = guard.root/'state/effect.lock'
        effect_lock.symlink_to(guard.root/'state/config')
        original = driver.ownership.store.read('request-'+identifier)
        original['failure'] = {'exception_type':'CalledProcessError','exit_status':17}
        driver.ownership.store.write('request-'+identifier, original)
        # Bypass the coordinator fixture's child mock and use the real decoder.
        spec = importlib.util.spec_from_file_location('r4_test_deploy', source/'deploy.py')
        loaded = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(loaded)
        stock_route = {'mode':'stock-compositor','target':{'dev':1,'ino':2,'size':52},'target_sha256':'b'*64}
        with patch.object(deploy, 'command', side_effect=loaded.command), \
                patch.object(driver.device, 'compositor_stock', return_value=stock_route), \
                patch.object(driver.device, 'log'):
            rows.write_text(json.dumps([stock]))
            blocked = driver.clean_remove(identifier)
            self.assertEqual(blocked['stage'], 'original-writers-fenced', blocked.get('last_failure'))
            self.assertEqual(blocked['last_failure']['cleanup_probe']['native_reason'], 'effect_busy')
            effect_lock.unlink()
            for refusal, expected in ((sam_refusal, 'stock-foreground-unavailable'),
                                      (surface_refusal, 'stock-surface-unavailable')):
                with self.subTest(unavailable=expected):
                    refusal.touch()
                    rows.write_text('[]')
                    blocked = driver.clean_remove(identifier)
                    self.assertEqual('original-writers-fenced', blocked['stage'])
                    probe = blocked['last_failure']['cleanup_probe']
                    self.assertEqual('ui_release_failed', probe['native_reason'])
                    self.assertEqual(expected, probe['restore_check'])
                    if content_home and refusal == surface_refusal:
                        self.assertEqual(probe['surface_result'], 'unreadable')
                    else:
                        self.assertNotIn('surface_result', probe)
                    self.assertEqual(probe.get('close_result'), 'rejected-41')
                    self.assertNotIn('PRIVATE', str(probe))
                    self.assertTrue(present)
                    self.assertFalse(any(call.startswith('remove-') for call in calls))
                    refusal.unlink()
            root_over_content = [dict(stock, appId=backend.APP, windowType='_WEBOS_WINDOW_TYPE_OVERLAY'),
                                 dict(stock, appId='content.youtube')]
            for surfaces in (root_over_content, [dict(stock, displayId=False)], [dict(stock, displayId=0.0)],
                             [dict(stock, visible=False)], [], [stock, dict(stock, appId=backend.APP)],
                             [screensaver], [dict(stock, visible=False), screensaver],
                             [stock, dict(screensaver, appId='example.foreign')],
                             [stock, dict(screensaver, windowType=backend.CARD)],
                             [stock, dict(screensaver, displayId=1)],
                             [stock, screensaver, dict(stock, appId=backend.APP)]):
                with self.subTest(surfaces=surfaces):
                    rows.write_text(json.dumps(surfaces))
                    blocked = driver.clean_remove(identifier)
                    self.assertEqual(blocked['stage'], 'original-writers-fenced')
                    probe = blocked['last_failure']['cleanup_probe']
                    self.assertEqual(probe['native_reason'], 'ui_release_failed')
                    self.assertEqual(probe['restore_check'], 'stock-surface-unverified')
                    if not content_home:
                        self.assertNotIn('surface_result', probe)
                    elif surfaces == []:
                        self.assertEqual(probe['surface_result'], 'home-unconfirmed')
                    elif surfaces in (root_over_content, [stock, dict(stock, appId=backend.APP)]):
                        self.assertEqual(probe['surface_result'], 'cytv-visible')
                        self.assertNotIn('content.youtube', str(probe))
                    self.assertTrue(present)
                    self.assertFalse(any(call.startswith('remove-') for call in calls))
                    self.assertEqual(driver.ownership.store.read('request-'+identifier), original)
            restored_surfaces = ([dict(stock, appId='content.youtube'), dict(stock, windowType=backend.HOME)]
                                 if content_home else [stock, screensaver])
            rows.write_text(json.dumps(restored_surfaces))
            def lose_response(args):
                result = loaded.command(args)
                self.assertEqual(result['result'], 'restored')
                raise subprocess.CalledProcessError(1, ['fixture-lost-response'])
            with patch.object(deploy, 'command', side_effect=lose_response):
                blocked = driver.clean_remove(identifier)
            self.assertEqual(blocked['stage'], 'original-writers-fenced')
            self.assertTrue(present)
            if not content_home:
                # Resume the same fenced request with the original package IDs (#143).
                self.assertEqual(present, {'com.cleanyourtv.root.preview'})
                ribbon.touch()
                sam_refusal.touch()
                rows.write_text('[]')
                blocked = driver.clean_remove(identifier)
                self.assertEqual(ribbon.read_text(), 'launched')
                self.assertEqual(blocked['stage'], 'original-writers-fenced')
                self.assertEqual(blocked['last_failure']['cleanup_probe']['restore_check'],
                                 'stock-surface-unverified')
                self.assertFalse(any(call.startswith('remove-') for call in calls))
                self.assertEqual(driver.ownership.store.read('request-'+identifier), original)
                sam_refusal.unlink()
                ribbon.write_text('pending')
                rows.write_text(json.dumps([dict(stock, windowType=backend.HOME)]))
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
            if not content_home:
                self.assertEqual(ribbon.read_text(), 'launched')
            driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
            final = driver.clean_remove(identifier)
        self.assertEqual(final['stage'], 'verified-clean', final.get('last_failure'))
        self.assertEqual(final['original']['request'], original)
        self.assertEqual((guard.root/'state/outcome').read_text(), TOKEN+' broker_expired\n')
        self.assertFalse(present)
        if not content_home:
            self.assertEqual([call for call in calls if call.startswith('remove-')],
                             ['remove-com.cleanyourtv.root.preview'])

    def test_legacy_permissions_failure_does_not_blame_runtime_restore_on_retry(self):
        import subprocess, deploy
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        with patch.object(deploy,'command',side_effect=subprocess.CalledProcessError(1,['PRIVATE'])),patch.object(driver.device,'log'):
            first=driver.clean_remove(identifier)
        cleanup=driver.device.cleanup
        def fail(name,*args):
            if name=='legacy_permissions':raise subprocess.CalledProcessError(7,['PRIVATE'])
            return cleanup(name,*args)
        with patch.object(driver.device,'cleanup',side_effect=fail),patch.object(driver.device,'log'):
            second=driver.clean_remove(identifier)
        self.assertEqual(second['failure'],first['failure'])
        self.assertEqual(second['last_failure']['cleanup_step'],'legacy-permissions')
        self.assertEqual(second['last_failure']['exit_status'],7)
        self.assertTrue(root.exists());self.assertTrue(updater.exists())
        self.assertFalse(any(call.startswith('remove-') for call in calls))

    def test_lockdown_retry_keeps_authenticated_terminal_sdk_api_after_interruption(self):
        import json
        fixture,module,system,paths,legacy=self.lockdown_retry_fixture(metadata=False)
        driver,identifier,root,updater,payload,calls,present=fixture
        present.add('com.gathin.tvhome');rpc=driver.device.rpc;failed=[False]
        def interrupted(method,data):
            if method=='com.gathin.tvhome.renewal/disable':
                if not failed[0]:failed[0]=True;raise RuntimeError('interrupted after registration restoration')
                return {'returnValue':True,'state':{'enabled':False}}
            return rpc(method,data)
        driver.device.rpc=interrupted
        first=driver.clean_remove(identifier)
        self.assertEqual(first['state'],'recovery_required')
        sdk=json.loads(legacy['files'][str(updater/'registration.json')]['original'])['files'][str(paths['api'])]['original']
        self.assertEqual(paths['api'].read_text(),sdk)
        writes=[];write=module.write
        def observed(path,*args,**kwargs):writes.append(path);return write(path,*args,**kwargs)
        with patch.object(module,'write',side_effect=observed):retry=driver.clean_remove(identifier)
        self.assertEqual(retry['stage'],'restart-required',retry)
        self.assertNotIn(paths['api'],writes,'Never republish the intermediate private API on Retry')

    def test_lockdown_terminal_api_requires_complete_exact_lineage_before_writes(self):
        import json
        for damage in ('foreign-api','receipt','installed-link','disabled-snapshot','metadata','missing-receipt'):
            with self.subTest(damage=damage):
                fixture,module,system,paths,legacy=self.lockdown_retry_fixture()
                driver,identifier,root,updater,payload,calls,present=fixture
                receipt=updater/'registration.json';proof=legacy['files'][str(receipt)]
                original=json.loads(proof['original']);api=paths['api']
                api.write_text(original['files'][str(api)]['original']);receipt.write_text(proof['original'])
                if damage=='foreign-api':api.write_text('foreign')
                elif damage=='receipt':receipt.write_text('{"files":{}}')
                elif damage=='installed-link':
                    original['files'][str(api)]['installed']='unlinked';proof['original']=json.dumps(original);receipt.write_text(proof['original'])
                elif damage=='disabled-snapshot':proof['disabled']=json.dumps(original)
                elif damage=='metadata':api.chmod(0o644)
                elif damage=='missing-receipt':legacy['files'].pop(str(receipt))
                Store(system,uid=os.getuid()).write('legacy-lockdown',legacy)
                before={path:path.read_bytes() for path in (*paths.values(),receipt)}
                with patch.object(module,'write',side_effect=AssertionError('Unverified lineage wrote registration')):
                    result=driver.clean_remove(identifier)
                self.assertEqual(result['state'],'recovery_required')
                self.assertEqual(before,{path:path.read_bytes() for path in before})

    def test_terminal_sdk_api_with_metadata_is_scoped_to_explicit_clean_removal(self):
        import json
        fixture,module,system,paths,legacy=self.lockdown_retry_fixture()
        driver,identifier,root,updater,payload,calls,present=fixture
        receipt=updater/'registration.json';proof=legacy['files'][str(receipt)]
        original=json.loads(proof['original']);api=paths['api']
        api.write_text(original['files'][str(api)]['original']);receipt.write_text(proof['original'])
        before=api.stat()
        with self.assertRaisesRegex(ValueError,'Legacy lockdown file changed'):module.lockdown(system,api.parents[1])
        from clean_removal import validate_restored_root_api
        entries=module.lockdown(system,api.parents[1],check=lambda files:validate_restored_root_api(files,api.parents[1],updater,os.getuid()))
        self.assertNotIn(str(api),entries)
        self.assertEqual((before.st_ino,before.st_mode,before.st_uid,before.st_gid),
                         (api.stat().st_ino,api.stat().st_mode,api.stat().st_uid,api.stat().st_gid))

    def test_known_completed_root_and_system_receipts_are_retired_with_inverse_preserved(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.device.ownership=driver.ownership
        system=install_device.SUPERVISOR;system.mkdir(mode=0o700)
        names=[root/'split-route.json', root/'.split-route-interrupted', root/'overlay-install.json',
               root/'completed-profile-12345678-1234-4abc-8def-123456789abc.json',
               root/('system-rollback-anchor-'+'a'*32+'.json'),
               system/'current-root.json',system/'installer-accepted.json']
        for path in names:path.write_text('{"fixture":"owned receipt"}')
        original='{"fixture":"original Home inverse"}'
        (root/'profile-trial.json').write_text(original)
        record={'operation':identifier,'staging_hashes':[]}
        driver.device.preserve_routing_inverse(record)
        driver.device.retire_clean_private(record)
        self.assertTrue(all(not path.exists() for path in names))
        self.assertEqual(driver.ownership.store.read('routing-backup-'+identifier),{'profile-trial.json':original})

    def test_self_update_staged_package_is_classified_before_cache_retirement(self):
        import hashlib, json, install_device, observed_install
        from cytv.package import ipk
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.device.ownership=driver.ownership
        system=install_device.SUPERVISOR;system.mkdir(mode=0o700);engine=Store(system/'engine-state',uid=os.getuid())
        cache=system/'engine-state/cache';cache.mkdir()
        app='com.cleanyourtv.system.updater'
        files={'usr/palm/applications/'+app+'/appinfo.json':json.dumps({'id':app,'type':'web','version':'1.2.12'}).encode(),
               'usr/palm/packages/'+app+'/packageinfo.json':json.dumps({'id':app,'app':app,'version':'1.2.12','services':[app+'.service']}).encode()}
        raw=ipk(app,'1.2.12',files);digest=hashlib.sha256(raw).hexdigest()
        descriptor={'version':'1.2.12','size':len(raw),'sha256':digest}
        (cache/(digest+'.ipk')).write_bytes(raw)
        engine.write('supervisor-migration',{'schema':1,'candidate':descriptor,'prior':descriptor,'phase':'recovery-required'})
        staging=root.parent/'installer-staging';stage=staging/'cytv-root-install-fixture';stage.mkdir(parents=True)
        package=stage/'package.ipk';package.write_bytes(raw)
        record={'operation':identifier}
        with patch.object(observed_install,'STAGING_ROOT',staging):
            driver.device.retire_clean_private(record)
        self.assertIn(digest,record['staging_hashes'])
        self.assertFalse(package.exists())
        self.assertFalse((system/'engine-state').exists())

    def test_dispatcher_is_passive_only_during_writer_preflight(self):
        import install_device
        driver,identifier,*_=self.fixture()
        driver.device.ownership=driver.ownership
        process=install_device.PROC/'12345';process.mkdir()
        state=install_device.SUPERVISOR
        code=state/'code'
        record={'original':{'operation':identifier}}
        import python_binding
        managed=python_binding.MANAGED_ROOT/python_binding.ARCHIVE_SHA256/'bin/python3.13'
        for argv in (['/usr/bin/node',code/'python_boot.js',state,code/'service-entry.py'],
                     [managed,code/'service-entry.py'],
                     ['/usr/bin/python3','-B',code/'service-entry.py']):
            exe=process/'exe'
            exe.unlink(missing_ok=True)
            exe.symlink_to(argv[0])
            def write(*args):
                (process/'cmdline').write_bytes(b'\0'.join(map(os.fsencode,[*argv,*args]))+b'\0')
            write('service')
            driver.device.clean_quiescent(record)
            with self.assertRaisesRegex(ValueError,'live_original_worker'):
                driver.device.clean_quiescent(record,all_processes=True)
            for args in [('worker',),('service','worker')]:
                write(*args)
                with self.assertRaisesRegex(ValueError,'live_original_worker'):
                    driver.device.clean_quiescent(record)

    def test_self_update_live_entries_and_rewritten_service_cannot_be_retired(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.device.ownership=driver.ownership
        process=install_device.PROC/'12345';process.mkdir()
        command=process/'cmdline'
        slot=install_device.SUPERVISOR/'engine-state/slots/a';slot.mkdir(parents=True)
        record={'original':{'operation':identifier}}
        for entry in ('engine-entry.py','service-entry.py'):
            command.write_bytes(b'/usr/bin/python3\0-B\0'+os.fsencode(slot/entry)+b'\0worker\0')
            with self.subTest(entry=entry),self.assertRaisesRegex(ValueError,'live_original_worker'):
                driver.device.clean_quiescent(record)
        command.write_bytes(b'com.cleanyourtv.system.updater.service\0')
        (process/'cwd').symlink_to(slot)
        (process/'exe').symlink_to('/usr/bin/node')
        with self.assertRaisesRegex(ValueError,'live_original_worker'):
            driver.device.clean_quiescent(record,all_processes=True,same_boot=False)

    def test_component_fence_snapshot_includes_original_engine_journal(self):
        import install_device
        from installation import JOURNALS
        self.fixture()
        system=install_device.SUPERVISOR;system.mkdir(mode=0o700)
        engine=Store(system/'engine-state',uid=os.getuid())
        transaction={'schema':1,'id':'a'*32,'phase':'migrating','lease':'b'*32}
        engine.write('transaction',transaction)
        captured=install_device.component_journal_snapshot()
        self.assertEqual(set(captured),set(JOURNALS))
        self.assertEqual(captured['system-engine'],transaction)
        self.assertEqual(engine.read('transaction'),transaction)

    def test_self_update_cleanup_never_classifies_foreign_cached_package(self):
        import hashlib,json,install_device
        from cytv.package import ipk
        self.fixture()
        system=install_device.SUPERVISOR;system.mkdir(mode=0o700);(system/'cache').mkdir()
        engine=Store(system/'engine-state',uid=os.getuid())
        app='com.foreign.package'
        raw=ipk(app,'1.0.0',{'usr/palm/applications/'+app+'/appinfo.json':json.dumps({'id':app,'type':'web','version':'1.0.0'}).encode()})
        descriptor={'version':'1.0.0','sha256':hashlib.sha256(raw).hexdigest(),'size':len(raw)}
        cached=system/'cache'/(descriptor['sha256']+'.ipk');cached.write_bytes(raw)
        engine.write('supervisor-generation',{'schema':1,'package':descriptor})
        with self.assertRaises(ValueError):install_device.supervisor_staging_hashes(system,os.getuid())
        self.assertEqual(cached.read_bytes(),raw)

    def test_old_self_update_staging_survives_multiple_generations_until_clean_removal(self):
        import hashlib,json,install_device,observed_install
        from cytv.package import ipk
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.device.ownership=driver.ownership
        system=install_device.SUPERVISOR;system.mkdir(mode=0o700)
        engine=Store(system/'engine-state',uid=os.getuid());cache=system/'engine-state/cache';cache.mkdir()
        app='com.cleanyourtv.system.updater'
        files={'usr/palm/applications/'+app+'/appinfo.json':json.dumps({'id':app,'type':'web','version':'1.2.12'}).encode(),
               'usr/palm/packages/'+app+'/packageinfo.json':json.dumps({'id':app,'app':app,'version':'1.2.12','services':[app+'.service']}).encode()}
        raw=ipk(app,'1.2.12',files);digest=hashlib.sha256(raw).hexdigest()
        (cache/(digest+'.ipk')).write_bytes(raw)
        # A later operation replaced the only generation/migration references;
        # the old successful installer failed to unlink its public staging file.
        candidate={'version':'1.2.14','size':100,'sha256':'a'*64}
        prior={'version':'1.2.13','size':100,'sha256':'b'*64}
        engine.write('supervisor-generation',{'schema':1,'package':candidate})
        engine.write('supervisor-migration',{'schema':1,'candidate':candidate,'prior':prior,'phase':'complete'})
        staging=root.parent/'installer-staging';stage=staging/'cytv-root-install-retained';stage.mkdir(parents=True)
        package=stage/'package.ipk';package.write_bytes(raw)
        record={'operation':identifier}
        with patch.object(observed_install,'STAGING_ROOT',staging):driver.device.retire_clean_private(record)
        self.assertFalse(package.exists())
        self.assertFalse(cache.exists())
        self.assertIn(digest,driver.ownership.store.read('clean-removal-'+identifier)['staging_hashes'])

    def test_retry_retires_root_update_receipts_from_existing_private_cleanup(self):
        driver, identifier, root, updater, _, calls, _ = self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
        with patch.object(driver.device, 'retire_clean_private', side_effect=ValueError('unclassified_private_member')), \
                patch.object(driver.device, 'log'):
            stuck = driver.clean_remove(identifier)
        self.assertEqual(stuck['stage'], 'private-cleanup')
        self.assertEqual(stuck['cleanup_error'], 'cleanup-check-failed')
        self.assertTrue(stuck['result']['restart_required'])
        self.assertNotIn('private-cleanup', stuck['done'])

        receipts = [root / 'stock-home-initialization.json', updater / 'installer-accepted.json']
        receipts.extend(updater / (kind + '-' + 'a' * 32 + '.json')
                        for kind in ('confirm', 'ready', 'ready-rollback'))
        for path in receipts:
            path.write_text('{}')

        record = driver.clean_remove(identifier, intent=stuck['removal'], expected_lease=stuck['lease'])

        self.assertEqual(record['stage'], 'verified-clean', record.get('last_failure'))
        self.assertEqual(record['removal'], stuck['removal'])
        self.assertNotIn('restart_required', record['result'])
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'), 1)
        self.assertTrue(all(not path.exists() for path in receipts))
        self.assertTrue(driver.inspect()['can_install'])

    def test_new_component_state_does_not_block_removal_or_touch_neighboring_data(self):
        import install_device
        driver, identifier, root, updater, _, calls, _ = self.fixture()
        supervisor = install_device.SUPERVISOR
        supervisor.mkdir(mode=0o700)
        self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
        for component in (root, updater, supervisor):
            Store(component, uid=os.getuid()).write('future-update-state', {'schema': 2})
            (component / 'new-cache').mkdir(mode=0o700)
            (component / 'new-cache' / 'entry').write_text('private')
        neighbor = root.parent / 'foreign-state'
        neighbor.mkdir()
        (neighbor / 'future-update-state.json').write_text('keep')
        (root / 'new-link').symlink_to(neighbor, target_is_directory=True)
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'

        record = driver.clean_remove(identifier)

        self.assertEqual(record['stage'], 'verified-clean', record.get('last_failure'))
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'), 1)
        self.assertTrue(driver.inspect()['can_install'])
        for component in (root, updater, supervisor):
            self.assertFalse((component / 'future-update-state.json').exists())
            self.assertFalse((component / 'new-cache').exists())
        self.assertFalse((root / 'new-link').is_symlink())
        self.assertEqual((neighbor / 'future-update-state.json').read_text(), 'keep')

    def test_mounted_component_subtree_is_not_retired(self):
        driver, identifier, root, _, _, _, _ = self.fixture()
        driver.device.ownership = driver.ownership
        mounted = root / 'mounted data'
        mounted.mkdir()
        (mounted / 'foreign').write_text('keep')
        original = root / 'profile-trial.json'
        original.write_text('{}')
        mountinfo = root.parent / 'mountinfo'
        mountpoint = str(mounted).replace(' ', r'\040')
        mountinfo.write_text(f'33 22 8:1 / {mountpoint} rw - ext4 /dev/sda1 rw\n')
        with patch('clean_removal.MOUNTINFO', mountinfo, create=True):
            with self.assertRaisesRegex(ValueError, 'private_mount_present'):
                driver.device.retire_clean_private({'operation': identifier, 'staging_hashes': []})
        self.assertEqual((mounted / 'foreign').read_text(), 'keep')
        self.assertTrue(original.exists())

    def test_saved_archive_identity_cannot_select_a_path_outside_component_archives(self):
        driver, identifier, root, _, _, _, _ = self.fixture()
        driver.device.ownership = driver.ownership
        foreign = root.parent / 'foreign-archive'
        foreign.mkdir()
        data = foreign / 'data.json'
        data.write_text('keep')
        info = foreign.stat()
        record = {'operation': identifier, 'staging_hashes': [], 'archives': [
            {'component': 0, 'path': str(foreign), 'dev': info.st_dev, 'ino': info.st_ino}
        ]}

        with self.assertRaisesRegex(ValueError, 'unclassified_private_archive'):
            driver.device.retire_clean_private(record)
        self.assertEqual(data.read_text(), 'keep')

    def test_authenticated_archives_retire_new_state_and_preserve_inverse(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.device.ownership=driver.ownership
        archives=[]
        for index,component in enumerate((root,updater,install_device.SUPERVISOR)):
            archive=component.parent/(component.name+'.archive-'+'a'*32)
            store=Store(archive,uid=os.getuid());archives.append(archive)
            if index==0:
                store.write('deploy',{'app':install_device.APP,'stage':'install-submitting'})
                store.write('profile-trial',{'fixture':'original archive inverse'})
                names=['completed-profile-12345678-1234-4abc-8def-123456789abc.json',
                       'system-rollback-anchor-'+'a'*32+'.json']
            else:
                store.write('cytv-removal',{'archive':str(archive),'phase':'disabling'})
                names=['current-root.json','current-no-root.json','installer-accepted.json'] if index==2 else []
            names.append('future-archive-record.json')
            for name in names:(archive/name).write_text('{"fixture":"owned receipt"}')
        driver.device.retire_clean_private({'operation':identifier,'staging_hashes':[]})
        self.assertTrue(all(not archive.exists() for archive in archives))
        self.assertEqual(driver.store.read('archive-backup-'+identifier+'-0'),
                         {'profile-trial':{'fixture':'original archive inverse'}})

    def test_private_file_owner_and_mode_drift_do_not_block_removal(self):
        driver, identifier, root, _, _, _, _ = self.fixture()
        driver.device.ownership = driver.ownership
        path = root / 'firmware-managed.json'
        path.write_text('private state')
        path.chmod(0o666)
        actual = os.stat

        def foreign_owner(name, *args, **kwargs):
            info = actual(name, *args, **kwargs)
            if name == path.name and 'dir_fd' in kwargs:
                fields = list(info)
                fields[4] = os.getuid() + 1
                return os.stat_result(fields)
            return info

        with patch('clean_removal.os.stat', side_effect=foreign_owner):
            driver.device.retire_clean_private({'operation': identifier, 'staging_hashes': []})
        self.assertFalse(path.exists())

    def test_writable_private_subdirectory_blocks_removal(self):
        driver, identifier, root, _, _, _, _ = self.fixture()
        driver.device.ownership = driver.ownership
        directory = root / 'shared'
        directory.mkdir()
        directory.chmod(0o777)
        path = directory / 'data'
        path.write_text('keep')

        with self.assertRaisesRegex(ValueError, 'unsafe_private_member'):
            driver.device.retire_clean_private({'operation': identifier, 'staging_hashes': []})
        self.assertEqual(path.read_text(), 'keep')

    def test_known_completed_receipt_hardlink_is_still_refused(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.device.ownership=driver.ownership
        path=root/'completed-profile-12345678-1234-4abc-8def-123456789abc.json';path.write_text('preserve')
        other=root.parent/'foreign-copy';os.link(path,other)
        with self.assertRaisesRegex(ValueError,'unsafe_private_member'):
            driver.device.retire_clean_private({'operation':identifier,'staging_hashes':[]})
        self.assertEqual(path.read_text(),'preserve');self.assertEqual(other.read_text(),'preserve')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_interrupted_embedded_install_to_verified_removal(self):
        self.interrupted_embedded_install('registered')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_interrupted_embedded_removal_recovers_lost_terminal(self):
        self.interrupted_embedded_install('lost-terminal')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_interrupted_embedded_removal_sweeps_only_verified_residue(self):
        self.interrupted_embedded_install('residue')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_interrupted_embedded_removal_retries_leftovers_without_resubmitting(self):
        self.interrupted_embedded_install('terminal-residue')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_direct_beta_submission_without_product_request_requires_original_upload(self):
        self.interrupted_embedded_install('registered', direct=True)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'POSIX compiler required')
    def test_direct_beta_submission_without_registration_or_files(self):
        self.interrupted_embedded_install('absent', direct=True)

    def interrupted_embedded_install(self, scenario, *, direct=False):
        import hashlib, json, deploy, install_device, observed_install
        from runtime import c1_gate, c1_keyfilter as backend, embedded_home as embedded
        from test_embedded_keyfilter_guard import BOOT, EmbeddedKeyfilterGuardTests
        from test_observed_install import Fake

        guard = EmbeddedKeyfilterGuardTests()
        guard.setUp()
        self.addCleanup(guard.tearDown)
        driver, identifier, root, _, payload, calls, present = self.fixture(fresh=True)
        import provision
        device = driver.device
        (payload/'root/runtime/c1_keyfilter.py').write_text('current verified support')
        (root/'c1-keyfilter').mkdir(mode=0o700)
        proof = dict(mode='stock-compositor',target_sha256='b'*64,target=dict(dev=1,ino=2,size=52))
        descriptor = root/'home-backend.json'
        selected = dict(schema=4,backend='c1-native-gate',experimental=True,
                        routing='compositor-keyfilter-v1',native_sha256='a'*64,
                        admission=dict(model='example',firmware='1.2.3',webos='4.5.6',
                            target_sha256=proof['target_sha256'],target=dict(proof['target'],mtime_ns=3)))
        descriptor.write_text(json.dumps(selected))
        digest = hashlib.sha256(descriptor.read_bytes()).hexdigest()
        procs = []
        def popen(args, **kw):
            p = Fake(41+len(procs))
            procs.append(p)
            self.addCleanup(p.close)
            if len(procs)==1:
                p.send(dict(returnValue=True,subscribed=True,status=dict(apps=[])))
            else:
                ipk = json.loads(args[3])['ipkUrl']
                present.add(deploy.APP)
                for code, state in ((37,'ipk parsing'),(30,'installed')):
                    event = dict(id=deploy.APP,statusValue=code,details=dict(packageId=deploy.APP,ipkFile=ipk,state=state))
                    for stream in procs:
                        stream.send(event)
            return p
        package = '/private/preview.ipk'
        if direct:
            private = root.parent/'private'
            private.mkdir(mode=0o700)
            stage = private/('cytv-c1-root-'+'d'*32)
            stage.mkdir(mode=0o700)
            staging = patch.object(install_device, 'PRIVATE_TEMP', private)
            staging.start()
            self.addCleanup(staging.stop)
            public = root.parent/'public-installer'
            observer_paths = patch.multiple(observed_install, STAGING_ROOT=public, TRUST_ANCHOR=root.parent)
            observer_paths.start()
            self.addCleanup(observer_paths.stop)
            ipk = stage/(deploy.APP+'_0.30.0_all.ipk')
            package = str(ipk)
            ipk.write_bytes(b'original package')
            release = json.dumps(dict(application_id=deploy.APP, version='0.30.0',
                runtime_variant='node012-beta', home_backend=selected['backend'],
                experimental=True, routing=selected['routing'], native_sha256=selected['native_sha256'])).encode()
            manifest = dict(package=ipk.name, files={ipk.name:install_device.sha(ipk.read_bytes()),
                'release.json':install_device.sha(release),'runtime/c1-keyfilter-guard':selected['native_sha256']})
            for folder in (stage, root):
                (folder/'release.json').write_bytes(release)
                (folder/'bundle.json').write_text(json.dumps(manifest))
        def deploy_preview(_):
            def observe(app, package, **kw):
                kw['timeout'] = .05
                if direct:
                    return observed_install.install(app, package, **kw)
                return observed_install._install(app, package, **kw)
            return deploy.observe_root_package(package, observe, True)
        device.preflight=lambda *args,**kw: None
        device.native_deploy=deploy_preview
        device.log=lambda error: None
        with patch.object(deploy,'STATE',root),patch('subprocess.Popen',popen):
            if direct:
                from installation import device_operation
                with self.assertRaises(observed_install.OutcomeUnknown), device_operation(
                        'deploy', ownership=driver.ownership, read=driver.read):
                    deploy_preview(None)
                self.assertFalse((Path(driver.store.root)/('request-'+identifier+'.json')).exists())
            else:
                original=driver.native_install(identifier,payload)
                self.assertEqual(original['stage'],'root-deploy',original)
                self.assertEqual(original['state'],'recovery_required')
                self.assertFalse(original['home_changed'])
                self.assertEqual(driver.native_install(identifier,payload),original)
            self.assertEqual(len(procs),2)
            self.assertEqual(json.loads((root/'deploy.json').read_text())['stage'],'install-submitting')
            self.assertFalse((root/'install-terminal.json').exists())

        reply=guard.root/'luna-close-reply'
        reply.write_text('{"returnValue":false,"errorText":"app is not running"}')
        residue=device.package_paths(deploy.APP)[0]
        if scenario in ('residue', 'absent'):
            present.clear()
        if scenario in ('residue','terminal-residue'):
            residue.mkdir(parents=True)
            cleanup=device.shared_cleanup
            def sweep(action,record,**kw):
                if action=='root-package' and kw.get('app')==deploy.APP:
                    calls.append('sweep-preview')
                    residue.rmdir()
                return cleanup(action,record,**kw)
            device.shared_cleanup=sweep
        rpc=device.rpc
        running=[]
        busy=[]
        def read(uri,data):
            if uri.endswith('/listRunningApps'):return dict(returnValue=True,running=running)
            if uri.endswith('/status'):return dict(returnValue=True,status=dict(apps=busy))
            if uri.endswith(('/getSystemSettings','/getProfiles')):raise RuntimeError('No Home APIs')
            return rpc(uri,data)
        device.rpc=read
        def command(args):
            mode=next((v for v in ('checkpoint','restarted') if 'missing_preview='+repr(v) in args[-1]),None)
            result=backend.restore_for_removal(root,os.getuid(),missing_preview=mode)
            return dict(returnValue=True,result=result,native_restored_sha256=digest)
        missing=dict(returnValue=False,errorCode=-1,errorText='Service does not exist: '+provision.LEASE_NAME+'.')
        select=c1_gate.selection
        with patch.multiple(provision, STATE=root, LEGACY_NODE_BETA=True, refresh=lambda:None,
                            secure=lambda path: Path(path).read_bytes()), \
             patch.object(c1_gate,'selection',side_effect=lambda path:select(path,os.getuid())), \
             patch.object(provision,'_luna_reply',return_value=missing) as alias, \
             patch.object(backend,'boot_identity',return_value=BOOT),patch.object(backend,'binary',return_value=guard.binary), \
             patch.object(backend,'stop_controller'),patch.object(backend,'change_chain'), \
             patch.object(embedded,'current',return_value=(42,embedded.STOCK_QML)),patch.object(embedded,'matches',return_value=True), \
             patch.object(deploy,'command',side_effect=command),patch.object(device,'compositor_stock',return_value=proof):
            if direct:
                target = driver.removal_target(identifier)
                original = ipk.read_bytes()
                submitted = list(public.glob('cytv-root-install-*/package.ipk'))
                self.assertEqual([p.read_bytes() for p in submitted], [original])
                ipk.write_bytes(b'changed')
                held = driver.clean_remove(identifier, expected_lease=target['target_lease'])
                self.assertEqual(held['stage'], 'original-writers-fenced')
                self.assertFalse(held['packages'])
                ipk.write_bytes(original)
            for _ in range(2):
                wait=driver.clean_remove(identifier)
                self.assertEqual(wait['stage'],'restart-required',wait)
                self.assertEqual(wait['packages'],{})
                self.assertTrue(descriptor.exists())
            device.current_boot='22222222-2222-2222-2222-222222222222'
            retry=Coordinator(device,Ownership(driver.store),driver.read)
            if direct:
                self.assertIsNone(wait['original']['request'])
                self.assertEqual(wait['original']['lease']['owner'], 'deploy')
                lease = wait['original']['lease']
                for change in (dict(owner='product'), dict(terminal=True), dict(stage='complete'),
                               dict(id='0'*32), dict(journal='other.json')):
                    with self.subTest(change=change):
                        altered = dict(wait, original=dict(wait['original'], lease=dict(lease, **change)))
                        self.assertFalse(device.interrupted_preview(altered))
                with patch.dict(wait['original'], submission={'action':'install'}):
                    self.assertFalse(device.interrupted_preview(wait))
                with patch.dict(wait['fenced_components']['deploy'], stage='install-accepted'), \
                     patch.dict(wait['original']['components']['deploy'], stage='install-accepted'):
                    self.assertFalse(device.interrupted_preview(wait))
                ipk.write_bytes(b'changed after restart')
                held = retry.clean_remove(identifier)
                self.assertEqual(held['state'], 'recovery_required')
                self.assertFalse(held['packages'])
                ipk.write_bytes(original)
            present.symmetric_difference_update({deploy.APP})
            changed=retry.clean_remove(identifier)
            self.assertFalse(changed['packages'])
            self.assertEqual(changed['last_failure']['preview_check'],'preview_state_changed')
            present.symmetric_difference_update({deploy.APP})
            for veto in (running,busy):
                veto.append(dict(id=deploy.APP,processid='instance',webprocessid='234'))
                held=retry.clean_remove(identifier)
                self.assertEqual(held['state'],'recovery_required')
                self.assertEqual(held['last_failure']['preview_check'],
                                 'preview_process_unverified' if veto is running else 'installer_not_idle')
                self.assertFalse(held['packages'])
                veto.clear()
            if scenario != 'absent':
                alias.side_effect=TimeoutError()
                held=retry.clean_remove(identifier)
                self.assertEqual(held['last_failure']['cleanup_step'],'provision-rollback',held)
                self.assertFalse(held['packages'])
                alias.side_effect=None
            if direct:
                import copy
                retire = device.retire_beta_upload
                before_compaction = []
                def capture(record):
                    before_compaction.append(copy.deepcopy(record))
                    retire(record)
                device.retire_beta_upload = capture
            if scenario=='lost-terminal':
                with patch.object(observed_install,'remove',side_effect=observed_install.OutcomeUnknown('lost terminal')):
                    held=retry.clean_remove(identifier)
                    self.assertEqual(held['packages'][deploy.APP]['state'],'removing',held)
                    self.assertTrue(descriptor.exists())
                with patch.object(observed_install,'remove') as remove,patch.object(device,'sweep_package',wraps=device.sweep_package) as sweep:
                    # The stock daemon remained at 44 after the files vanished.
                    # The catalogue can lag independently of the installer.
                    busy.append(dict(id=deploy.APP,statusValue=44,
                                     details=dict(state='removing data',client='',packageId=deploy.APP)))
                    for registered in (True,False):
                        if not registered:
                            present.clear()
                        blocked=retry.clean_remove(identifier)
                        self.assertEqual(blocked['last_failure']['preview_check'],'installer_not_idle')
                        self.assertEqual(blocked['packages'][deploy.APP]['state'],'removing')
                        self.assertTrue(descriptor.exists())
                        remove.assert_not_called()
                        sweep.assert_not_called()
                    busy.clear()
                    result=retry.clean_remove(identifier)
                    remove.assert_not_called()
                    self.assertFalse(any(c.args[0]==deploy.APP for c in sweep.call_args_list))
            else:
                if scenario=='terminal-residue':
                    with patch.object(device,'sweep_package',side_effect=OSError('interrupted')):
                        incomplete=retry.clean_remove(identifier)
                    self.assertEqual(incomplete['packages'][deploy.APP]['state'],'terminal')
                    self.assertTrue(residue.is_dir())
                    self.assertTrue(descriptor.exists())
                result=retry.clean_remove(identifier)
                self.assertEqual(calls.count('remove-'+deploy.APP),int(scenario not in ('residue', 'absent')))
                self.assertEqual(calls.count('sweep-preview'),int(scenario in ('residue', 'terminal-residue')))
            self.assertEqual(result['stage'],'verified-clean',result)
            self.assertEqual(result['routes'],dict(proof,embedded_qml=True))
            if direct:
                self.assertFalse(submitted[0].exists())
                self.assertFalse(ipk.exists())
                self.assertNotIn('beta_upload', result)
                retire(before_compaction[-1])  # Lost response after unlink.
                ipk.write_bytes(b'other upload')
                with self.assertRaisesRegex(ValueError, 'preview_fence_unverified'):
                    retire(before_compaction[-1])
                self.assertEqual(ipk.read_bytes(), b'other upload')
                self.assertEqual(result['original']['components']['deploy']['stage'], 'install-submitting')
            self.assertTrue(retry.inspect(for_install=True)['can_install'])
            self.assertFalse(descriptor.exists())

    def test_beta_package_retry_retains_and_rechecks_original_ls2_evidence(self):
        import hashlib
        import json
        import deploy
        import observed_install
        from runtime import c1_gate
        driver, identifier, root, _, _, calls, present = self.fixture()
        import provision
        original = driver.store.read('request-'+identifier)
        backend = root/'home-backend.json'
        snapshot = root/'ls2-provision-snapshot.json'
        selected = dict(schema=4, backend='c1-native-gate', experimental=True,
                        routing='compositor-keyfilter-v1', native_sha256='a'*64,
                        admission=dict(model='60UJ6050-UA', firmware='06.10.55', webos='3.9.0',
                                       target_sha256='b'*64, target=dict(dev=1, ino=2, size=52, mtime_ns=3)))
        backend.write_text(json.dumps(selected))
        raw = backend.read_bytes()
        restored = dict(returnValue=True, result='restored', native_restored_sha256=hashlib.sha256(raw).hexdigest())
        files = {key: root.parent/('sdk-'+key) for key in provision.FILES}
        entries = {}
        for key, path in files.items():
            path.write_text('original-'+key)
            info = path.stat()
            entries[str(path)] = dict(original=path.read_text(), original_sha256=provision.sha(path.read_bytes()),
                                      mode=info.st_mode & 0o777, uid=info.st_uid, gid=info.st_gid)
        Store(root, uid=os.getuid()).write('ls2-provision-snapshot',
            dict(version=1, service=provision.NAME, phase='rolled-back', files=entries))
        saved = snapshot.read_bytes()
        missing = dict(returnValue=False, errorCode=-1, errorText='Service does not exist: '+provision.LEASE_NAME+'.')
        rpc = driver.device.rpc

        def readback(uri, data):
            if uri == 'com.webos.service.bus/queryServicePermissions':
                calls.append('generic')
                return {'returnValue': True, 'api': {'/*': ['all']}}
            return rpc(uri, data)

        driver.device.rpc = readback
        selection = c1_gate.selection
        with patch.multiple(provision, STATE=root, FILES=files, LEGACY_NODE_BETA=True,
                            refresh=lambda: None, secure=lambda path: Path(path).read_bytes()), \
             patch.object(c1_gate, 'selection', side_effect=lambda path: selection(path, os.getuid())), \
             patch.object(deploy, 'command', return_value=restored), \
             patch.object(provision, '_luna_reply', return_value=missing) as probe:
            with patch.object(observed_install, 'remove', side_effect=RuntimeError('lost terminal')) as remove:
                failed = driver.clean_remove(identifier)
                self.assertEqual(failed['stage'], 'package-removal', failed)
                self.assertEqual(failed['packages'][deploy.APP]['state'], 'removing')
                self.assertEqual(snapshot.read_bytes(), saved)
                self.assertEqual(backend.read_bytes(), raw)
                retry = Coordinator(driver.device, Ownership(driver.store), driver.read)
                probe.side_effect = TimeoutError()
                blocked = retry.clean_remove(identifier)
                self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
                self.assertEqual(probe.call_count, 2)
                probe.side_effect = None
                stale = json.loads(saved)
                next(iter(stale['files'].values()))['installed_sha256'] = 'f'*64
                for path, data in ((backend, None), (backend, raw+b' '), (snapshot, None),
                                   (snapshot, json.dumps(stale).encode())):
                    with self.subTest(path=path, missing=data is None):
                        if data is None:
                            path.unlink()
                        else:
                            path.write_bytes(data)
                        blocked = retry.clean_remove(identifier)
                        self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
                        path.write_bytes(raw if path == backend else saved)
                self.assertEqual(probe.call_count, 2)

                # SAM may drop the app after the lost terminal. Neither
                # missing evidence nor a surviving LS2 entry permits cleanup.
                present.clear()
                snapshot.unlink()
                blocked = retry.clean_remove(identifier)
                self.assertEqual(blocked['state'], 'recovery_required')
                self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
                self.assertEqual(backend.read_bytes(), raw)
                owner_key = 'owner-backup-'+identifier
                owner = driver.store.read(owner_key)
                (Path(driver.store.root)/(owner_key+'.json')).unlink()
                blocked = retry.clean_remove(identifier)
                self.assertEqual(blocked['state'], 'recovery_required')
                self.assertEqual(backend.read_bytes(), raw)
                driver.store.write(owner_key, owner)
                snapshot.write_bytes(saved)
                import install_device
                entry = install_device.BUS/'services.d'/(deploy.APP+'.service.service')
                entry.parent.mkdir(exist_ok=True)
                entry.touch()
                blocked = retry.clean_remove(identifier)
                self.assertEqual(blocked['state'], 'recovery_required')
                self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
                self.assertEqual(snapshot.read_bytes(), saved)
                self.assertEqual(backend.read_bytes(), raw)
                entry.unlink()
                present.add(deploy.APP)

                def changed_during_readback(*args, **kwargs):
                    backend.unlink()
                    return missing

                probe.side_effect = changed_during_readback
                blocked = retry.clean_remove(identifier)
                self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
                backend.write_bytes(raw)
                probe.side_effect = None
                remove.assert_called_once_with(deploy.APP, timeout=150)
                self.assertNotIn('generic', calls)
                self.assertIn(deploy.APP, present)
                self.assertEqual(driver.store.read('request-'+identifier), original)
            resumed = retry.clean_remove(identifier)
            self.assertEqual(resumed['stage'], 'restart-required', resumed)
            self.assertEqual(probe.call_count, 4)
            self.assertFalse(present)
            self.assertFalse(snapshot.exists())
            self.assertFalse(backend.exists())

    def fixture(self, unknown=False, missing_profiles=False, fresh=False):
        import install_device, clean_removal, deploy, startup_hook
        from contextlib import ExitStack
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve();root=base/'root';root.mkdir(mode=0o700)
        updater=base/'root-updater';updater.mkdir(mode=0o700)
        supervisor=base/'system';installed=base/'apps';bus=base/'bus';bus.mkdir()
        init=base/'init';init.mkdir();proc=base/'proc';proc.mkdir()
        payload=base/'support';(payload/'root/runtime').mkdir(parents=True);(payload/'root-updater').mkdir()
        (payload/'root/runtime/cli.py').write_text('current source')
        (payload/'root-updater/bundle.json').write_text('{"files":{"install_driver.py":"fixture","package.json":"fixture","services.json":"fixture"}}')
        (root/'state').mkdir();(root/'state/ssap.json').write_text('changed key')
        (root/'runtime').mkdir();(root/'runtime/cli.py').write_text('old executable')
        (root/'updater').mkdir();(root/'updater/store.py').write_text('old support')
        (updater/'code').mkdir();(updater/'code/run-updater.py').write_text('old executable')
        Store(root,uid=os.getuid()).write('deploy',{'version':1,'app':install_device.APP,'stage':'install-submitting' if unknown else 'install-observed'})
        Store(updater,uid=os.getuid()).write('bootstrap',{'phase':'prepared'})
        present={install_device.APP};calls=[]
        class Model(install_device.LocalDevice):
            def rpc(self,method,data):
                calls.append(method)
                if method.endswith('/running'):return {'returnValue':True,'running':[]}
                if method.endswith('/status'):return {'returnValue':True,'status':{'apps':[]}}
                if method=='com.palm.activitymanager/list':return {'returnValue':True,'activities':[]}
                if method.endswith('/getAllInputStatus'):return {'returnValue':True,'devices':[]}
                if method.endswith('/getSystemSettings'):return {'returnValue':True,'settings':{'defaultApps':{'home':'third.party.home'}}}
                if method.endswith('/getProfiles'):
                    if missing_profiles:return {'returnValue':False,'errorCode':-1}
                    return {'returnValue':True,'profiles':{'defaultApps':{'categories':{'home':'third.party.home'}},'idleApp':{'appId':'third.party.home'}}}
                raise AssertionError(method)
            def apps(self):return set(present)
            def cleanup(self,name,*args):calls.append('cleanup-'+name);return True
            # This OS model stops at Python readback; actual Node/FD handoff is
            # exercised separately for native and managed Python in test_cleanup_tail.
            def finish_clean_tail(self,record):return None
        device=Model();device.payload=payload
        device.shared_cleanup=lambda action,record,**kwargs:{'schema':1,'present':[],'blocked':[],'root_present':[]}
        device.current_boot="11111111-1111-1111-1111-111111111111"
        device.boot_id=lambda:device.current_boot+':session-'+device.current_boot[0]*32
        owner=Ownership(Store(base/'installation',uid=os.getuid()))
        identifier='c'*32
        if fresh:
            (root/'deploy.json').unlink()
            (updater/'bootstrap.json').unlink()
            present.clear()
        else:
            with owner.operation('product','product-'+identifier+'.json') as lease:
                original={'operation':identifier,'action':'install','stage':'root-deploy','state':'recovery_required','lease':lease['id']}
                owner.store.write('request-'+identifier,original)
        stack=ExitStack();self.addCleanup(stack.close)
        # Discovery also loads runtime/provision.py under the same short name.
        # Production runs coordinator support in its own interpreter; bind that
        # actual source only for this fixture, restoring the runtime module after.
        spec=importlib.util.spec_from_file_location('coordinator_provision_fixture',Path(__file__).resolve().parents[1]/'provision.py')
        provision=importlib.util.module_from_spec(spec);spec.loader.exec_module(provision)
        stack.enter_context(patch.dict(sys.modules,{'provision':provision}))
        temporary=base/'tmp';temporary.mkdir()
        for key,value in {'ROOT':root,'UPDATER':updater,'SUPERVISOR':supervisor,'INSTALLED':installed,'BUS':bus,'INIT':init,'PROC':proc,'TEMP':temporary}.items():stack.enter_context(patch.object(install_device,key,value))
        from installation import _optional_record
        stack.enter_context(patch.object(install_device,'read_journal',side_effect=lambda p:_optional_record(install_device.checked_store(p.parent,os.getuid()),p.name)))
        stack.enter_context(patch.object(startup_hook,'STATE',root));stack.enter_context(patch.object(startup_hook,'HOOK',init/'50-clean-your-tv-root'))
        def current_restore(args):
            calls.append('current-restore');self.assertEqual(args[1:4],['-I','-B','-c'])
            self.assertIn(repr(str(payload/'root-updater')),args[4])
            self.assertIn(repr(str(payload/'root')),args[4])
            return {'returnValue':True,'result':'absent'}
        stack.enter_context(patch.object(deploy,'command',side_effect=current_restore))
        def remove(app,timeout):
            calls.append('remove-'+app);present.remove(app)
            return {'completed':True,'event':{'details':{'state':'removed'}}}
        stack.enter_context(patch('observed_install.remove',side_effect=remove))
        def read(path):
            actual={'deploy':root/'deploy.json','root-bootstrap':updater/'bootstrap.json'}
            import installation
            key=next(k for k,(known,_,_) in installation.JOURNALS.items() if known==path)
            p=actual.get(key)
            return json.loads(p.read_text()) if p and p.exists() else None
        import json
        return Coordinator(device,owner,read),identifier,root,updater,payload,calls,present

    def chooser_fixture(self):
        import install_device, json
        driver, identifier, root, _, _, calls, present = self.fixture()
        import provision
        (root/'external-home.json').write_text(json.dumps({'schema':1, 'manager':'home-chooser'}))
        store = Store(root, uid=os.getuid())
        saved = {'capabilities':provision.COMPOSITOR_CAPABILITIES}
        store.write('ls2-provision-snapshot', saved)
        restored = dict(saved, phase='rolled-back')
        missing = {'returnValue':False, 'errorCode':-1,
                   'errorText':'Service does not exist: '+provision.LEASE_NAME+'.'}
        events = []

        # Use a local, known different hub for ordinary chooser fixtures.
        hub = root/'fixture-hub'
        hub.write_bytes(b'other factory hub')
        reader = install_device.safe_bytes
        def read(path, **kwargs):
            if path == '/usr/sbin/ls-hubd':
                return reader(hub, **dict(kwargs, uid=os.getuid()))
            return reader(path, **kwargs)
        self.enterContext(patch.object(install_device, 'safe_bytes', side_effect=read))

        def rollback(**kwargs):
            events.append('rollback')
            store.write('ls2-provision-snapshot', restored)

        def verify(snapshot):
            self.assertEqual(snapshot, restored)
            events.append('files')

        def probe(uri, payload, *, timeout):
            self.assertEqual((uri, payload), ('luna://'+provision.LEASE_NAME+'/c1AdapterStatus', {}))
            self.assertIn(install_device.APP, present)
            events.append('probe')
            return missing

        self.enterContext(patch.object(provision, 'rollback', side_effect=rollback))
        self.enterContext(patch.object(provision, 'refresh', side_effect=lambda: events.append('scan')))
        self.enterContext(patch.object(provision, 'verify_restored_files', side_effect=verify))
        self.enterContext(patch.object(provision, '_luna_reply', side_effect=probe))
        return driver, identifier, root, calls, present, events

    def test_chooser_null_override_requires_stock_profiles_and_inactive_launcher(self):
        import clean_removal, install_device
        driver, identifier, root, calls, present, _ = self.chooser_fixture()
        device = driver.device
        stock = clean_removal.STOCK_HOME
        profiles = {'defaultApps': {'categories': {'home': stock}}, 'idleApp': {'appId': stock}}
        original = device.rpc
        def rpc(method, data):
            if method.endswith('/getSystemSettings'):
                return {'returnValue': True, 'settings': {'defaultApps': {'home': None}}}
            if method.endswith('/getProfiles'):
                return {'returnValue': True, 'profiles': profiles}
            return original(method, data)
        state = dict(installed=True, launcher_active=False, external_home=True)
        with patch.object(device, 'rpc', side_effect=rpc), patch.object(device, 'home_chooser_state', return_value=state):
            self.assertEqual(clean_removal.routes(device, {'profileless_cleanup_eligible': True}), {'mode': 'chooser-stock'})
            for field in ('installed', 'launcher_active', 'external_home'):
                with patch.dict(state, {field: None}), self.assertRaises(ValueError):
                    clean_removal.routes(device, {'profileless_cleanup_eligible': True})
            with patch.dict(state, launcher_active=True), self.assertRaises(ValueError):
                clean_removal.routes(device, {'profileless_cleanup_eligible': True})
            with patch.object(install_device, 'read_journal', return_value={'schema': 1, 'manager': 'other'}), self.assertRaises(ValueError):
                clean_removal.routes(device, {'profileless_cleanup_eligible': True})
            with self.assertRaises(ValueError):
                clean_removal.routes(device, {'profileless_cleanup_eligible': False})
            with patch.dict(profiles['idleApp'], appId='other'), self.assertRaises(ValueError):
                clean_removal.routes(device, {'profileless_cleanup_eligible': True})
            result = driver.clean_remove(identifier)
            self.assertIn('controls-restored', result['done'])
            self.assertIn('remove-'+install_device.APP, calls)

    def test_chooser_resumes_with_receipt_bound_feature_manifest(self):
        import install_device as device, json
        driver, identifier, root, _, _, calls, present = self.fixture()
        import provision
        app, bus = device.APP, device.BUS
        (root/'external-home.json').write_bytes(provision.encoded(dict(schema=1, manager='home-chooser')))
        # Simulate the old controls-restored receipt with the optional weather
        # grant still attached to the SDK manifest.
        manifest = bus/'manifests.d'/(app+'.json')
        manifest.parent.mkdir()
        original = dict(id=app, version='0.31.0', serviceFiles=[str(provision.FILES['service'])],
                        apiPermissionFiles=[str(provision.FILES['api'])],
                        roleFiles=[str(provision.FILES['role']), str(bus/'roles.d'/(app+'.app.json'))],
                        clientPermissionFiles=[str(provision.FILES['client']), str(bus/'client-permissions.d'/(app+'.app.json'))])
        api = root/'permissions/weather.api.json'
        api.parent.mkdir()
        content = provision.encoded({provision.NAME+'.control': [provision.NAME+'/weatherForecast']})
        api.write_bytes(content)
        attached = dict(original, apiPermissionFiles=original['apiPermissionFiles']+[str(api)])
        manifest.write_bytes(provision.encoded(attached))
        baseline = provision.encoded(original)
        (root/'weather-permissions.json').write_bytes(provision.encoded(dict(
            schema=1, phase='enabled', original=baseline.decode(), version=original['version'],
            original_sha256=device.sha(baseline), api_sha256=device.sha(content))))
        driver.clean_remove(identifier)
        Store(root, uid=os.getuid()).write('ls2-provision-snapshot', {'phase':'rolled-back', 'capabilities':[]})
        def live(*args, **kwargs):
            self.assertEqual(json.loads(manifest.read_bytes()), original)
        with patch.object(provision, 'secure', side_effect=lambda path: path.read_bytes()), \
                patch.object(provision, 'verify_restored_files'), patch.object(provision, 'refresh') as refresh, \
                patch.object(provision, 'verify_chooser_removal_registration', side_effect=live) as probe:
            api.write_bytes(b'changed')
            driver.clean_remove(identifier)
            self.assertIn(app, present)
            self.assertEqual(json.loads(manifest.read_bytes()), attached)
            api.write_bytes(content)
            manifest.write_bytes(provision.encoded(dict(attached, foreign=True)))
            driver.clean_remove(identifier)
            self.assertIn(app, present)
            probe.assert_not_called()
            refresh.assert_not_called()
            manifest.write_bytes(provision.encoded(attached))
            driver.clean_remove(identifier)
            refresh.assert_called_once_with()
            probe.assert_called_once()
            self.assertIn('remove-'+app, calls)

    def test_chooser_unknown_hub_blocks_before_package_request(self):
        import install_device
        driver, identifier, root, calls, present, _ = self.chooser_fixture()
        hub = root/'fixture-hub'
        hub.unlink()
        for case in ('missing', 'empty', 'short'):
            with self.subTest(case=case):
                if case == 'empty':
                    hub.write_bytes(b'')
                if case == 'short':
                    hub.write_bytes(b'other hub')
                real_fdopen = os.fdopen
                def fdopen(fd, *args, **kwargs):
                    stream = real_fdopen(fd, *args, **kwargs)
                    if case == 'short' and os.path.samestat(os.fstat(fd), hub.stat()):
                        stream.read = lambda size: b'other'
                    return stream
                with patch.object(os, 'fdopen', side_effect=fdopen):
                    result = driver.clean_remove(identifier)
                self.assertEqual(result['last_failure']['cleanup_step'], 'provision-rollback')
                self.assertIn(install_device.APP, present)
                self.assertNotIn('remove-'+install_device.APP, calls)

    def test_chooser_scans_once_per_attempt_and_checks_the_alias_before_removal(self):
        import install_device, observed_install
        driver, identifier, _, calls, _, events = self.chooser_fixture()
        with patch.object(observed_install, 'remove', side_effect=OSError('lost reply')) as remove:
            result = driver.clean_remove(identifier)
            remove.assert_called_once_with(install_device.APP, timeout=150)
        self.assertIn('controls-restored', result['done'])
        self.assertEqual(events, ['rollback', 'scan', 'files', 'probe', 'files'])
        events.clear()
        driver.clean_remove(identifier)
        self.assertEqual(events, ['files', 'scan', 'probe', 'files'])
        self.assertIn('remove-'+install_device.APP, calls)

    def test_chooser_on_w21u_requires_a_new_session_after_rollback(self):
        import install_device
        driver, identifier, root, calls, present, events = self.chooser_fixture()
        original = driver.store.read('request-'+identifier)
        driver.store.write('request-'+identifier, dict(original, state='complete'))
        with patch.object(install_device, 'chooser_requires_restart', return_value=True):
            first = driver.clean_remove(identifier)
            self.assertEqual(first['stage'], 'restart-required')
            self.assertIn('controls-restored', first['done'])
            self.assertNotIn('package-removal', first['done'])
            self.assertIn(install_device.APP, present)
            self.assertTrue((root/'external-home.json').exists())
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
            self.assertNotIn('remove-'+install_device.APP, calls)
            self.assertEqual(events.count('scan'), 1)
            events.clear()
            driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
            final = driver.clean_remove(identifier)
            self.assertEqual(events, ['files', 'probe', 'files'])
            self.assertEqual(final['stage'], 'verified-clean')
            self.assertEqual(calls.count('remove-'+install_device.APP), 1)
            self.assertNotIn(install_device.APP, present)

    def test_chooser_on_w21u_blocks_changed_rollback_and_missing_manager(self):
        import install_device
        driver, identifier, root, calls, present, events = self.chooser_fixture()
        with patch.object(install_device, 'chooser_requires_restart', return_value=True):
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
        self.assertIn(install_device.APP, present)
        store = Store(root, uid=os.getuid())
        saved = store.read('ls2-provision-snapshot')
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
        store.write('ls2-provision-snapshot', dict(saved, changed=True))
        events.clear()
        failed = driver.clean_remove(identifier)
        self.assertEqual(failed['last_failure']['cleanup_step'], 'provision-rollback')
        store.write('ls2-provision-snapshot', saved)
        (root/'external-home.json').unlink()
        failed = driver.clean_remove(identifier)
        self.assertEqual(failed['last_failure']['cleanup_step'], 'provision-rollback')
        self.assertEqual(events, [])
        self.assertNotIn('remove-'+install_device.APP, calls)
        self.assertIn(install_device.APP, present)

    def test_chooser_on_w21u_rechecks_live_alias_after_restart_and_lost_reply(self):
        import install_device, observed_install
        driver, identifier, root, calls, present, events = self.chooser_fixture()
        import provision
        with patch.object(install_device, 'chooser_requires_restart', return_value=True):
            first = driver.clean_remove(identifier)
        self.assertEqual(first['stage'], 'restart-required')
        # A cold start can restore the same kernel UUID with a new session.
        driver.device.boot_id = lambda: driver.device.current_boot+':session-'+'b'*32
        events.clear()
        with patch.object(provision, '_luna_reply', side_effect=OSError('no reply')):
            failed = driver.clean_remove(identifier)
        self.assertEqual(failed['last_failure']['cleanup_step'], 'provision-rollback')
        self.assertNotEqual(failed['stage'], 'restart-required')
        self.assertFalse(failed.get('result', {}).get('restart_required'))
        self.assertEqual(events, ['files'])
        self.assertIn(install_device.APP, present)
        events.clear()
        with patch.object(observed_install, 'remove', side_effect=OSError('lost reply')):
            failed = driver.clean_remove(identifier)
        self.assertEqual(failed['packages'][install_device.APP]['state'], 'removing')
        self.assertTrue((root/'ls2-provision-snapshot.json').is_file())
        self.assertEqual(driver.clean_remove(identifier)['stage'], 'verified-clean')
        self.assertEqual(events, ['files', 'probe', 'files'] * 2)
        self.assertEqual(calls.count('remove-'+install_device.APP), 1)

    def test_chooser_on_w21u_shares_a_pending_restart_with_other_cleanup(self):
        import install_device
        driver, identifier, _, calls, present, events = self.chooser_fixture()
        shared = driver.device.shared_cleanup
        def cleanup(action, record, **kwargs):
            result = shared(action, record, **kwargs)
            if action == 'inventory':
                result['resident_installer'] = True
            return result
        driver.device.shared_cleanup = cleanup
        with patch.object(install_device, 'chooser_requires_restart', return_value=True):
            first = driver.clean_remove(identifier)
            self.assertEqual(first['result']['restart_triggers'],
                             ['resident-installer-evidence', 'package-removal-unverified'])
            self.assertIn(install_device.APP, present)
            driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'verified-clean')
        self.assertEqual(events.count('scan'), 1)
        self.assertEqual(calls.count('remove-'+install_device.APP), 1)

    def test_other_chooser_hubs_defer_the_live_probe_while_restart_is_pending(self):
        import install_device
        driver, identifier, _, calls, present, events = self.chooser_fixture()
        shared = driver.device.shared_cleanup
        def cleanup(action, record, **kwargs):
            result = shared(action, record, **kwargs)
            if action == 'inventory':
                result['resident_installer'] = True
            return result
        driver.device.shared_cleanup = cleanup
        first = driver.clean_remove(identifier)
        self.assertEqual(first['result']['restart_triggers'], ['resident-installer-evidence'])
        self.assertIn(install_device.APP, present)
        self.assertEqual(events, ['rollback', 'scan'])
        self.assertNotIn('remove-'+install_device.APP, calls)

    def test_chooser_waits_for_live_rollback_on_resume_and_keeps_evidence_on_lost_reply(self):
        import install_device, json, observed_install
        driver, identifier, root, _, _, calls, present = self.fixture()
        import provision
        manager = root/'external-home.json'
        manager.write_text(json.dumps({'schema':1, 'manager':'home-chooser'}))
        self.enterContext(patch.object(install_device, 'chooser_requires_restart', return_value=False))
        # Simulate the controls-restored checkpoint preceding the A1 failure.
        blocked = driver.clean_remove(identifier)
        self.assertIn('controls-restored', blocked['done'])
        self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
        self.assertNotIn('remove-'+install_device.APP, calls)
        saved = {'phase':'rolled-back', 'capabilities':provision.COMPOSITOR_CAPABILITIES}
        snapshot = root/'ls2-provision-snapshot.json'
        Store(root,uid=os.getuid()).write('ls2-provision-snapshot', saved)
        with patch.object(provision, 'verify_embedded_activation_retired',
                          side_effect=[ValueError('stale'), None, None]) as check:
            blocked = driver.clean_remove(identifier)
            self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
            check.assert_called_once_with(saved, already_refreshed=False)
            self.assertNotIn('remove-'+install_device.APP, calls)
            with patch.object(observed_install, 'remove', side_effect=OSError('lost reply')):
                driver.clean_remove(identifier)
            self.assertTrue(snapshot.exists() and manager.exists())
            self.assertIn(install_device.APP, present)
            driver.clean_remove(identifier)
            self.assertEqual(check.call_count, 3)
            self.assertIn('remove-'+install_device.APP, calls)

    def test_beta_preview_removal_requires_live_ls2_readback_even_after_controls_checkpoint(self):
        import install_device
        driver, identifier, _, _, _, calls, present = self.fixture()
        import provision
        rpc = driver.device.rpc
        replies = iter(({'returnValue': True, 'api': None},
                        {'returnValue': True, 'api': {'/c1AdapterStatus': [provision.LEASE_NAME+'.adapter-status']}},
                        {'returnValue': True, 'api': {'/c1AdapterStatus': [provision.LEASE_NAME+'.adapter-status']}},
                        {'returnValue': True, 'api': {'/*': ['all']}}))
        method = 'com.webos.service.bus/queryServicePermissions'

        def readback(uri, data):
            if uri == method:
                self.assertEqual(data, {'service': provision.LEASE_NAME})
                calls.append('ls2-readback')
                return next(replies)
            return rpc(uri, data)

        driver.device.rpc = readback
        with patch.object(provision, 'LEGACY_NODE_BETA', True), \
             patch.object(provision, 'refresh'), \
             patch.object(provision.time, 'monotonic', side_effect=[0, 4]):
            for _ in range(2):
                blocked = driver.clean_remove(identifier)
                self.assertIn('controls-restored', blocked['done'])
                self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
                self.assertIn(install_device.APP, present)
                self.assertFalse(any(name.startswith('remove-') for name in calls))
            driver.clean_remove(identifier)
            removed = 'remove-'+install_device.APP
            self.assertIn(removed, calls)
            self.assertEqual(calls[calls.index(removed)-1], 'ls2-readback')

    def test_renamed_payload_inspects_completed_old_removal_without_rewriting_it(self):
        import clean_removal, install_device, types
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[2]), *sys.path]):
            from homebrew.transition.components import bind_text

        driver, identifier, _, _, _, _, present = self.fixture()
        driver.clean_remove(identifier)
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
        driver.clean_remove(identifier)
        key = 'clean-removal-' + identifier
        saved = driver.store.read(key)
        self.assertEqual(saved['stage'], 'verified-clean')
        self.assertEqual(set(saved['packages']), set(clean_removal.APPS))

        # Run the actual build transformation. The unbound sources alone
        # would pass this check even with a broken renamed reader.
        def bound(module):
            path = Path(module.__file__)
            result = types.ModuleType(module.__name__)
            exec(bind_text('root-edition/' + path.name, path.read_text(encoding='utf-8')), vars(result))
            return result

        reader = bound(clean_removal)
        adapter = bound(install_device)
        self.assertEqual(reader.APPS[0], 'click.cytv.root.home')
        for name in ('ROOT', 'UPDATER', 'SUPERVISOR', 'INSTALLED', 'BUS', 'INIT', 'PROC', 'TEMP'):
            setattr(adapter, name, getattr(install_device, name))
        self.enterContext(patch.dict(sys.modules, {'clean_removal': reader}))
        device = driver.device
        device.verify_clean = adapter.LocalDevice.verify_clean.__get__(device)
        device.clean_quiescent = adapter.LocalDevice.clean_quiescent.__get__(device)
        device.package_paths = adapter.LocalDevice.package_paths
        result = driver.inspect(for_install=True)
        self.assertTrue(result['can_install'] and result['clean_removal_verified'])
        self.assertEqual(driver.store.read(key), saved)

        for app in (clean_removal.APPS[0], reader.APPS[0]):
            present.add(app)
            with self.assertRaisesRegex(ValueError, 'project_apps_remain'):
                driver.inspect(for_install=True)
            present.clear()
        residue = adapter.INSTALLED / 'usr/palm/services/com.gathin.tvhome.renewal'
        residue.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'package_remains'):
            driver.inspect(for_install=True)
        residue.rmdir()

        process = adapter.PROC / '999999'
        process.mkdir()
        (process / 'cmdline').write_bytes(b'com.local.nativehome.service\0')
        with self.assertRaisesRegex(ValueError, 'live_original_worker'):
            driver.inspect(for_install=True)

        packages = saved['packages']
        old, new = clean_removal.APPS[0], reader.APPS[0]
        renamed = dict(state='absent', readback=dict(app=new, absent=True))
        partial = dict(packages)
        del partial[old]
        for invalid in (partial, {**partial, new: renamed}, {**packages, new: renamed},
                        {**packages, old: renamed}, {**packages, old: dict(state='terminal')},
                        {**packages, old: dict(state='absent', readback=dict(app=old, absent=1))}):
            with self.assertRaises(ValueError):
                reader.validate_package_receipts(dict(saved, packages=invalid))
        with self.assertRaises(ValueError):
            reader.validate_package_receipts(dict(saved, stage='private-cleanup'))

    def test_final_activity_checks_preserve_foreign_prefix_but_refuse_known_services(self):
        from clean_removal import APPS
        driver,identifier,*_=self.fixture();rpc=driver.device.rpc
        foreign=[{'name':'com.cleanyourtv.recoveryprobe.boot','activityId':42,'callback':{'method':'luna://com.cleanyourtv.recoveryprobe.service/boot'}},
                 {'name':'foreign','activityId':43,'callback':{'method':'luna://com.cleanyourtv.root.preview.service.foreign/boot'}}]
        activities=list(foreign);cancelled=[]
        def actual(method,data):
            if method=='com.palm.activitymanager/list':return {'returnValue':True,'activities':activities}
            if method=='com.palm.activitymanager/cancel':cancelled.append(data);return {'returnValue':True}
            return rpc(method,data)
        driver.device.rpc=actual
        driver.clean_remove(identifier);driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'verified-clean',result)
        self.assertEqual(cancelled,[]);self.assertEqual(activities,foreign)
        for app in APPS:
            callback='luna://'+app+('.renewal/' if app=='com.gathin.tvhome' else '.service/')+'unexpected'
            activities[:]=[{'name':'unexpected','activityId':7,'callback':{'method':callback}}]
            with self.subTest(app=app),self.assertRaisesRegex(ValueError,'owned_activity_remains'):
                driver.device.verify_clean(result)
        activities[:]=[{'name':'com.cleanyourtv.root.preview.service.recovery','callback':{'method':'luna://foreign.service/boot'}}]
        with self.assertRaisesRegex(ValueError,'owned_activity_remains'):driver.device.verify_clean(result)

    def test_boot_reader_authenticates_current_runtime_and_requires_session_identity(self):
        import deploy,install_device
        from install_fixture import CurrentInstallation
        with CurrentInstallation() as fixture:
            device=install_device.LocalDevice();device.payload=fixture.payload
            value='11111111-1111-1111-1111-111111111111:session-'+'a'*32
            with patch.object(deploy,'command',return_value={'returnValue':True,'boot':value}) as command:
                self.assertEqual(device.boot_id(),value)
                args=command.call_args.args[0]
                self.assertEqual(args[1:4],['-I','-B','-c'])
                self.assertIn(repr(str(fixture.payload/'root/runtime')),args[4])
                self.assertIn('boot_identity()',args[4])
                self.assertNotIn(str(fixture.root/'runtime'),args[4])
                (fixture.payload/'root/runtime/intent_runtime.py').write_text('changed current code')
                with self.assertRaises(ValueError):device.boot_id()
                self.assertEqual(command.call_count,1)

    def test_malformed_boot_baseline_refuses_without_sampling_or_cleanup(self):
        driver,identifier,*_=self.fixture();driver.clean_remove(identifier)
        name='clean-removal-'+identifier;record=driver.ownership.store.read(name)
        record['cleanup_boot_id']='invalid';driver.ownership.store.write(name,record)
        with patch.object(driver.device,'boot_id',side_effect=AssertionError('must not create marker')):
            result=driver.clean_remove(identifier)
        self.assertNotEqual(result['stage'],'verified-clean')
        self.assertEqual(result['cleanup_boot_id'],'invalid')

    def test_durable_restart_fact_does_not_recreate_retired_boot_marker(self):
        driver,identifier,*_=self.fixture();driver.clean_remove(identifier)
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        self.assertEqual(driver.clean_remove(identifier)['stage'],'verified-clean')
        driver.device.payload=None
        with patch.object(driver.device,'boot_id',side_effect=AssertionError('must not create marker')):
            self.assertEqual(driver.clean_remove(identifier)['stage'],'verified-clean')

    def test_retry_rechecks_boot_of_the_same_removal_before_tail_retirement(self):
        driver,identifier,root,*_=self.fixture()
        store=driver.ownership.store
        name='clean-removal-'+identifier
        record=driver.clean_remove(identifier)
        record.update(stage='private-cleanup',cleanup_without_restart=True,
                      runtime_cleanup={'boot_retirement_started':False})
        store.write(name,record)
        process=root.parent/'proc/123'
        process.mkdir()
        command=b'/usr/bin/node\0-e\0unrelated inline worker\0'
        (process/'cmdline').write_bytes(command)
        driver.device.boot_id=lambda:driver.device.current_boot+':session-'+'b'*32
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'verified-clean',result)
        self.assertEqual(result['removal'],record['removal'])
        self.assertEqual(result['cleanup_verified_boot_id'],driver.device.boot_id())
        self.assertIs(result['cleanup_without_restart'],False)
        self.assertEqual((process/'cmdline').read_bytes(),command)

    def test_retry_does_not_resample_boot_after_concurrent_tail_retirement(self):
        driver,identifier,*_=self.fixture()
        record=driver.clean_remove(identifier)
        record.update(stage='private-cleanup',cleanup_without_restart=True,
                      runtime_cleanup={'boot_retirement_started':True})
        driver.ownership.store.write('clean-removal-'+identifier,record)
        with patch.object(driver.device,'boot_id') as boot:
            result=driver.clean_remove(identifier)
        boot.assert_not_called()
        self.assertEqual(result['cleanup_error'],'cleanup-check-failed')
        self.assertEqual(result['state'],'recovery_required')

    def test_legacy_baseline_reseeds_and_clears_unusable_verified_fact(self):
        driver,identifier,*_=self.fixture()
        first=driver.clean_remove(identifier)
        store=driver.ownership.store
        name='clean-removal-'+identifier
        record=store.read(name);record['cleanup_boot_id']=driver.device.current_boot
        record['cleanup_verified_boot_id']='22222222-2222-2222-2222-222222222222:session-'+'b'*32
        store.write(name,record)
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'restart-required')
        saved=store.read(name)
        self.assertIn(':session-',saved['cleanup_boot_id'])
        self.assertNotIn('cleanup_verified_boot_id',saved)

    def test_lost_package_reply_resumes_after_reboot_without_a_second_remove(self):
        driver, identifier, _, _, _, calls, present = self.fixture()
        intent = 'b' * 32
        lease = driver.ownership.status()['id']

        def disconnected(app, timeout):
            calls.append('remove-' + app)
            present.remove(app)
            raise SystemExit('worker interrupted before receiving the terminal event')

        with patch('observed_install.remove', side_effect=disconnected), self.assertRaises(SystemExit):
            driver.clean_remove(identifier, intent, lease)
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
        result = driver.clean_remove(identifier, intent, lease, resume=True)
        self.assertEqual(result['stage'], 'verified-clean', result)
        self.assertTrue(result['result']['private_cleanup_verified'])
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'), 1)

    def test_automatic_driver_resume_stops_before_removing_a_still_registered_package(self):
        import install_device, install_driver, io, json
        from contextlib import redirect_stdout
        driver, identifier, root, _, payload, calls, _ = self.fixture()
        lease = driver.ownership.status()['id']
        with patch('observed_install.remove', side_effect=SystemExit), self.assertRaises(SystemExit):
            driver.clean_remove(identifier, identifier, lease)
        output = io.StringIO()
        with (patch.object(install_device, 'LocalDevice', return_value=driver.device),
              patch.object(install_driver, 'Coordinator', return_value=driver),
              patch.object(install_driver, 'Ownership', return_value=driver.ownership),
              patch.object(driver.device, 'preflight'), patch.object(driver.device, 'log'),
              patch.object(sys, 'argv', ['driver', 'clean-remove', '--operation', identifier,
                           '--removal-intent', identifier, '--removal-lease', lease,
                           '--payload', str(payload), '--resume-removal']), redirect_stdout(output)):
            install_driver.main()
        reply = json.loads(output.getvalue())
        self.assertEqual(reply.get('cleanup_error'), 'removal-failed', reply)
        self.assertFalse(any(call.startswith('remove-') for call in calls))
        self.assertTrue((root/'state/ssap.json').exists())

    def test_real_partial_trees_clean_without_finishing_install_or_changing_foreign_home(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'verified-clean',result)
        self.assertEqual(set(p.name for p in root.iterdir()),{'deploy.json','provision.lock'})
        self.assertEqual(set(p.name for p in updater.iterdir()),{'bootstrap.json','daemon.lock','worker.lock'})
        self.assertEqual(list(payload.iterdir()),[])
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'),1)
        self.assertLess(calls.index('current-restore'),calls.index('remove-com.cleanyourtv.root.preview'))
        self.assertFalse(any('setDefault' in name or 'launch' in name for name in calls))
        driver.device.payload=None
        self.assertEqual(driver.clean_remove(identifier)['stage'],'verified-clean')
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'),1)

    def optional_startup_restart(self, app, service, outcome, interrupted=False):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        present.add(app)
        rpc=driver.device.rpc;disabled=[];remaining={'owned':True}
        foreign={'name':'foreign.job','activityId':9,'callback':{'method':'luna://org.foreign/tick'}}
        own={'name':'com.local.nativehome.boot','activityId':7,
             'callback':{'method':'luna://com.local.nativehome.service/tick'}}
        def actual(method,data):
            if method==service+'/disable':
                disabled.append(method)
                if isinstance(outcome,Exception):raise outcome
                return outcome
            if method=='com.palm.activitymanager/list':
                return {'returnValue':True,'activities':[foreign]+([own] if remaining['owned'] else [])}
            if method=='com.palm.activitymanager/cancel':
                self.assertEqual(data,{'activityId':7});remaining['owned']=False
                return {'returnValue':True}
            return rpc(method,data)
        driver.device.rpc=actual
        shared=driver.device.shared_cleanup;actions=[]
        def cleanup(action,record,**kwargs):
            actions.append(action);return shared(action,record,**kwargs)
        driver.device.shared_cleanup=cleanup
        if interrupted:
            with patch.object(driver.device,'remove_owned_registrations',side_effect=OSError('interrupted readback')):
                paused=driver.clean_remove(identifier)
            self.assertIn('controls-restored',paused['done'])
            self.assertFalse(any(name.startswith('remove-') for name in calls))
        first=driver.clean_remove(identifier)
        self.assertEqual(first['stage'],'restart-required',first)
        self.assertEqual(first['cleanup_startup_unavailable'],[service])
        self.assertIn('startup-disable-unverified', first['result']['restart_triggers'])
        self.assertIs(first['result']['removed'],False)
        self.assertIs(first['result']['verified_clean'],False)
        self.assertFalse(any(name.startswith('remove-') for name in calls))
        self.assertTrue((root/'state/ssap.json').exists())
        self.assertFalse(remaining['owned']);self.assertIn('stop',actions)
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        final=driver.clean_remove(identifier)
        self.assertEqual(final['stage'],'verified-clean',final)
        self.assertIs(final['result']['verified_clean'],True)
        self.assertEqual(disabled,[service+'/disable'])
        self.assertFalse((root/'state/ssap.json').exists())
        self.assertEqual(actual('com.palm.activitymanager/list',{})['activities'],[foreign])

    def test_unconfirmed_legacy_startup_moves_boot_before_package_and_file_cleanup(self):
        for app,service,reply in (
                ('com.gathin.tvhome','com.gathin.tvhome.renewal',
                 {'returnValue':True,'state':{'enabled':False,'error':'cancel-unconfirmed'}}),
                ('com.local.nativehome','com.local.nativehome.service',
                 {'returnValue':True,'cancel':{'returnValue':False}})):
            with self.subTest(service=service):self.optional_startup_restart(app,service,reply)

    def test_unavailable_optional_startup_moves_boot_before_package_and_file_cleanup(self):
        for error in (RuntimeError('Bus operation rejected'),TimeoutError('Bus response timed out')):
            with self.subTest(error=error):
                self.optional_startup_restart('com.gathin.tvhome','com.gathin.tvhome.renewal',error)

    def test_optional_startup_boot_checkpoint_survives_interrupted_registration_readback(self):
        self.optional_startup_restart('com.gathin.tvhome','com.gathin.tvhome.renewal',
            {'returnValue':True,'state':{'enabled':False,'error':'cancel-unconfirmed'}},interrupted=True)

    def test_optional_fallback_does_not_hide_other_errors_or_owned_activity_refusal(self):
        for activity_refusal in (False,True):
            with self.subTest(activity_refusal=activity_refusal):
                driver,identifier,root,updater,payload,calls,present=self.fixture()
                present.add('com.gathin.tvhome');rpc=driver.device.rpc
                def actual(method,data):
                    if method=='com.gathin.tvhome.renewal/disable':
                        if not activity_refusal:raise RuntimeError('unrelated current failure')
                        return {'returnValue':True,'state':{'enabled':False,'error':'cancel-unconfirmed'}}
                    if activity_refusal and method=='com.palm.activitymanager/list':
                        return {'returnValue':True,'activities':[{'name':'com.gathin.tvhome.renewal.hourly',
                            'activityId':7,'callback':{'method':'luna://com.gathin.tvhome.renewal/tick'}}]}
                    if method=='com.palm.activitymanager/cancel':raise RuntimeError('Bus operation rejected')
                    return rpc(method,data)
                driver.device.rpc=actual
                result=driver.clean_remove(identifier)
                self.assertEqual(result['state'],'recovery_required',result)
                self.assertNotEqual(result['stage'],'restart-required')
                self.assertNotEqual(result['stage'],'verified-clean')
                self.assertFalse(any(name.startswith('remove-') for name in calls))
                self.assertTrue((root/'state/ssap.json').exists())

    def test_unknown_old_outcome_does_not_prevent_owned_file_cleanup(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture(unknown=True)
        present.clear()
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'restart-required')
        self.assertEqual(result['state'],'recovery_required')
        self.assertFalse((root/'state/ssap.json').exists())
        self.assertFalse(any(name.startswith('remove-') for name in calls))

    def test_stale_submitted_receipt_does_not_prevent_retry_cleanup(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        from unittest.mock import patch
        with patch.object(driver.device,'retire_clean_private',side_effect=OSError('interrupted')):
            first=driver.clean_remove(identifier)
        self.assertIn('package-removal',first['done'])
        first['packages']['com.cleanyourtv.root.preview']={'state':'submitted'}
        driver.store.write('clean-removal-'+identifier,first)
        result=driver.clean_remove(identifier)
        self.assertEqual(result['state'],'recovery_required')
        self.assertEqual(result['stage'],'restart-required')
        self.assertFalse((root/'state/ssap.json').exists())
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'),1)

    def test_live_owner_inverse_records_preserved_without_product_secrets(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        (root/'system-permissions.json').write_text('{"original":"foreign permission"}')
        (updater/'registration.json').write_text('{"original":"foreign registration"}')
        driver.device.ownership=driver.ownership
        driver.device.preserve_routing_inverse({'operation':identifier})
        saved=driver.ownership.store.read('routing-backup-'+identifier)
        self.assertIn('system-permissions.json',saved)
        self.assertIn('root-updater/registration.json',saved)
        self.assertNotIn('ssap',str(saved))

    def test_helper_missing_from_sam_with_live_process_requires_full_boot(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        process=install_device.PROC/'12345';process.mkdir()
        (process/'cmdline').write_bytes(str(install_device.INSTALLED/'usr/palm/applications/com.local.nativehome/relay').encode()+b'\0')
        with patch.object(install_device, 'monotonic', side_effect=(0, 5)):
            result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'restart-required')
        self.assertFalse(result['current'])
        self.assertTrue((root/'state/ssap.json').exists())
        self.assertTrue(any(name.startswith('remove-') for name in calls))

    def test_retry_rechecks_a_departed_helper_on_the_same_boot(self):
        import install_device
        driver, identifier, _, _, _, calls, _ = self.fixture()
        original = driver.store.read('request-' + identifier)
        driver.store.write('request-' + identifier, dict(original, state='complete'))
        process = install_device.PROC / '12345'
        process.mkdir()
        cmdline = process / 'cmdline'
        cmdline.write_bytes(os.fsencode(install_device.INSTALLED /
                                       'usr/palm/applications/com.local.nativehome/relay') + b'\0')
        with patch.object(install_device, 'monotonic', side_effect=(0, 5)):
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
        cmdline.unlink()
        process.rmdir()

        result = driver.clean_remove(identifier)

        self.assertEqual(result['stage'], 'verified-clean', result)
        self.assertTrue(result['cleanup_without_restart'])
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'), 1)

    def test_waits_for_helper_exit_and_finishes_root_removal_in_one_call(self):
        import install_device
        driver, identifier, _, _, _, calls, _ = self.fixture()
        original = driver.store.read('request-' + identifier)
        driver.store.write('request-' + identifier, dict(original, state='complete'))
        process = install_device.PROC / '12345'
        process.mkdir()
        cmdline = process / 'cmdline'
        cmdline.write_bytes(os.fsencode(install_device.INSTALLED /
                                       'usr/palm/applications/com.local.nativehome/relay') + b'\0')

        def exit_helper(_delay):
            cmdline.unlink()
            process.rmdir()

        with patch.object(install_device, 'sleep', side_effect=exit_helper) as wait:
            result = driver.clean_remove(identifier)

        wait.assert_called_once()
        self.assertEqual(result['stage'], 'verified-clean', result)
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'), 1)

    def test_interrupted_product_upload_does_not_strand_removal_after_restart(self):
        import install_device
        driver, identifier, _, _, _, calls, _ = self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
        stage = install_device.TEMP / ('cytv-product-' + 'd' * 32)
        stage.mkdir(mode=0o700)
        (stage / 'root').mkdir(mode=0o700)
        partial_file = stage / 'root' / 'release.json'
        partial_file.write_text('incomplete upload')
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
        # Model the released installer rejecting this incomplete upload before
        # the Node handoff. The next installer reads that same durable receipt.
        with patch.object(driver.device, 'retire_clean_private', side_effect=ValueError('unclassified_support_stage')), \
                patch.object(driver.device, 'log'):
            stuck = driver.clean_remove(identifier)
        self.assertEqual(stuck['stage'], 'private-cleanup')
        self.assertEqual(stuck['cleanup_error'], 'cleanup-check-failed')
        self.assertTrue(stuck['result']['restart_required'])
        self.assertNotIn('private-cleanup', stuck['done'])

        record = driver.clean_remove(identifier, intent=stuck['removal'], expected_lease=stuck['lease'])

        self.assertEqual(record['stage'], 'verified-clean', record)
        self.assertEqual(record['removal'], stuck['removal'])
        self.assertTrue(record['result']['temporary_files_retained'])
        self.assertEqual(calls.count('remove-com.cleanyourtv.root.preview'), 1)
        self.assertEqual(partial_file.read_text(), 'incomplete upload')
        self.assertTrue(driver.inspect()['can_install'])
        process = install_device.PROC / '12345'
        process.mkdir()
        (process / 'cmdline').write_bytes(os.fsencode(partial_file) + b'\0')
        with self.assertRaisesRegex(ValueError, 'live_original_worker'):
            driver.device.verify_clean(record)

    def test_untracked_temporary_uploads_are_left_in_place_and_do_not_block_removal(self):
        import install_device
        driver, identifier, _, _, _, _, _ = self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
        stages = []
        for kind in ('product', 'coordinator', 'system-updater', 'c1-root', 'root-tail'):
            stage = install_device.TEMP / ('cytv-' + kind + '-' + 'a' * 32)
            stage.mkdir()
            (stage / 'partial').write_text('keep')
            stages.append(stage)
        driver.device.current_boot = '22222222-2222-2222-2222-222222222222'

        result = driver.clean_remove(identifier)

        self.assertEqual(result['stage'], 'verified-clean', result.get('last_failure'))
        self.assertTrue(result['result']['temporary_files_retained'])
        self.assertTrue(driver.inspect()['can_install'])
        for stage in stages:
            self.assertEqual((stage / 'partial').read_text(), 'keep')

    def test_readonly_clean_proof_runs_current_shared_cleanup_without_payload(self):
        import install_device,json,hashlib,subprocess
        from cytv.no_root_cleanup import PRIVATE_CLEANUP_PROGRAM
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.clean_remove(identifier)
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        driver.clean_remove(identifier)
        base=root.parent
        for name in ('developer','bus-private','varlib','profiles'):(base/name).mkdir()
        source=PRIVATE_CLEANUP_PROGRAM.replace('/media/developer',str(base/'developer')).replace('/var/luna-service2-dev',str(base/'bus-private'))
        source=source.replace('/var/lib',str(base/'varlib')).replace('/var/webos-profile',str(base/'profiles')).replace('/proc/sys/kernel/random/boot_id',str(base/'boot'))
        (base/'boot').write_text('22222222-2222-2222-2222-222222222222')
        if os.getuid()!=0:source=source.replace('if(uid!==0||','if(false||')
        stage=install_device.TEMP/('cytv-coordinator-'+'a'*32);stage.mkdir()
        script=stage/'cleanup_no_root_private.js';script.write_text(source)
        (stage/'bundle.json').write_text(json.dumps({'files':{script.name:hashlib.sha256(script.read_bytes()).hexdigest()}}))
        del driver.device.shared_cleanup
        driver.device.payload=None
        run=subprocess.run
        def actual(args,**kwargs):return run([os.environ.get('NODE8','node'),*args[1:]],**kwargs)
        with patch.object(install_device,'__file__',str(stage/'install_device.py')),patch('coordinator_inventory.BUNDLED_FILES',(script.name,)),patch('install_device.subprocess.run',side_effect=actual):
            self.assertTrue(driver.inspect()['clean_removal_verified'])
            self.assertTrue(driver.restore()['already_removed'])
            script.write_text(source+'\n// changed current support')
            with self.assertRaisesRegex(ValueError,'current_cleanup_support_changed'):driver.inspect()

    def test_clean_process_proof_allows_only_exact_current_readonly_status(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.clean_remove(identifier)
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        record=driver.clean_remove(identifier)
        stage=install_device.TEMP/('cytv-coordinator-'+'a'*32);stage.mkdir()
        for name in ('install_device.py','install_driver.py'):(stage/name).write_bytes(b'current support')
        process=install_device.PROC/'12345';process.mkdir()
        args=[sys.executable,'-B',str(stage/'install_driver.py'),'status','--operation','d'*32]
        command=process/'cmdline';command.write_bytes(b'\0'.join(arg.encode() for arg in args)+b'\0')
        with patch.object(install_device,'__file__',str(stage/'install_device.py')),patch('coordinator_inventory.BUNDLED_FILES',('install_device.py','install_driver.py')):
            self.assertTrue(driver.device.verify_clean(record))
            for tail in (['--resume'],['--worker'],['--payload',str(payload)]):
                command.write_bytes(b'\0'.join(arg.encode() for arg in args+tail)+b'\0')
                with self.assertRaisesRegex(ValueError,'live_original_worker'):driver.device.verify_clean(record)
            command.write_bytes(b'\0'.join(arg.encode() for arg in args)+b'\0')
            other=install_device.TEMP/('cytv-coordinator-'+'b'*32);other.mkdir()
            for name in ('install_device.py','install_driver.py'):(other/name).write_bytes(b'stale support')
            command.write_bytes(b'\0'.join(arg.replace(str(stage),str(other)).encode() for arg in args)+b'\0')
            with self.assertRaisesRegex(ValueError,'live_original_worker'):driver.device.clean_quiescent(record,all_processes=True)

    def test_interrupted_fence_archive_resumes_only_original_inodes(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.clean_remove(identifier)
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        clean=driver.clean_remove(identifier)
        original=driver.ownership.store.read('request-'+identifier)
        rename=os.rename
        def interrupted(source,target,**kwargs):
            if source==updater.name:raise OSError('interrupted archive')
            return rename(source,target,**kwargs)
        with patch.object(install_device.os,'rename',side_effect=interrupted):
            failed=driver._run('d'*32,'install',lambda checkpoint:self.fail('install effects began'))
        self.assertEqual(failed['stage'],'reserved')
        self.assertEqual(failed['state'],'recovery_required')
        self.assertFalse(root.exists());self.assertTrue(updater.exists())
        driver.ownership.store.write('submission-'+'d'*32,dict(operation='d'*32,action='install'))
        driver.device.verify_resume=lambda payload,submission:dict(migrate=False,prepare_supervisor=False)
        def resume(payload,options,stage,checkpoint):
            self.assertFalse(root.exists());self.assertFalse(updater.exists())
            return {'verified':True}
        driver.device.resume_install=resume
        completed=driver.resume('d'*32,payload)
        self.assertEqual(completed['state'],'complete',completed)
        self.assertEqual(driver.ownership.store.read('request-'+identifier),original)
        driver.device.prepare_clean_install(clean)

    def test_interrupted_fence_archive_rejects_replaced_archived_directory(self):
        import install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        driver.clean_remove(identifier)
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        clean=driver.clean_remove(identifier)
        rename=os.rename
        def interrupted(source,target,**kwargs):
            if source==updater.name:raise OSError('interrupted archive')
            return rename(source,target,**kwargs)
        with patch.object(install_device.os,'rename',side_effect=interrupted):
            driver._run('d'*32,'install',lambda checkpoint:self.fail('effects'))
        archive=Path(driver.ownership.store.root)/('component-fences-'+identifier)
        (archive/root.name).rename(archive/'replaced')
        (archive/root.name).mkdir()
        with self.assertRaisesRegex(ValueError,'component_fence_conflict'):driver.device.prepare_clean_install(clean)
        self.assertTrue(updater.exists())

    def test_fresh_install_moves_minimal_fences_without_replacing_lock_inodes(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        first=driver.clean_remove(identifier);self.assertEqual(first['stage'],'verified-clean')
        inodes={path:path.stat().st_ino for path in (root/'provision.lock',updater/'worker.lock')}
        original=driver.owner if hasattr(driver,'owner') else driver.ownership
        before=original.store.read('request-'+identifier)
        second=driver._run('d'*32,'install',lambda checkpoint:{'verified':True})
        self.assertEqual(second['state'],'complete',second)
        self.assertFalse(root.exists());self.assertFalse(updater.exists())
        archived=Path(original.store.root)/('component-fences-'+identifier)
        for path,inode in inodes.items():self.assertEqual((archived/path.parent.name/path.name).stat().st_ino,inode)
        self.assertEqual(original.store.read('request-'+identifier),before)

    def test_catalog_fallback_sweeps_unregistered_residue_without_redundant_removal(self):
        import types,install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        original=driver.device.rpc
        def rpc(method,data):
            if method=='com.webos.applicationManager/dev/listApps':raise RuntimeError('Bus operation rejected')
            if method=='com.webos.applicationManager/listApps':return {'returnValue':True,'apps':[{'id':app} for app in present]}
            return original(method,data)
        driver.device.rpc=rpc
        driver.device.apps=types.MethodType(install_device.LocalDevice.apps,driver.device)
        # SDK can leave an empty package directory after unregistering it.
        # The existing confined sweeper handles it without a new package request.
        leftover=driver.device.package_paths('com.local.nativehome')[1]
        leftover.mkdir(parents=True)
        shared=driver.device.shared_cleanup
        def sweep(action,record,**kwargs):
            if action=='root-package' and kwargs.get('app')=='com.local.nativehome' and leftover.exists():leftover.rmdir()
            return shared(action,record,**kwargs)
        driver.device.shared_cleanup=sweep
        self.assertNotIn('com.local.nativehome',driver.device.apps())
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        self.assertEqual(driver.clean_remove(identifier)['stage'],'verified-clean')
        self.assertNotIn('remove-com.local.nativehome',calls)
        self.assertFalse(leftover.exists())

    def test_catalog_timeout_can_fall_back_but_malformed_catalog_cannot_claim_absence(self):
        import types,install_device
        for failure in (TimeoutError('Bus response timed out'),None):
            driver,identifier,root,updater,payload,calls,present=self.fixture()
            original=driver.device.rpc
            def rpc(method,data):
                if method=='com.webos.applicationManager/dev/listApps':
                    if failure:raise failure
                    return {'returnValue':True,'apps':[{'id':None}]}
                if method=='com.webos.applicationManager/listApps':return {'returnValue':True,'apps':[]}
                return original(method,data)
            driver.device.rpc=rpc
            driver.device.apps=types.MethodType(install_device.LocalDevice.apps,driver.device)
            if failure:self.assertEqual(driver.device.apps(),set())
            else:
                with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
                self.assertEqual(result['last_failure']['luna'],{'call':'apps-dev','reason':'malformed-reply'})
                self.assertEqual(result['stage'],'original-writers-fenced')
                self.assertFalse(any(name.startswith('remove-') for name in calls))

    def test_malformed_rpc_envelope_cannot_be_hidden_by_valid_fallback(self):
        import types,install_device
        from updater.luna import context
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        original=driver.device.rpc
        def rpc(method,data):
            if method=='com.webos.applicationManager/dev/listApps':
                raise context(RuntimeError('Bus operation rejected'),method,'malformed-reply')
            if method=='com.webos.applicationManager/listApps':return {'returnValue':True,'apps':[]}
            return original(method,data)
        driver.device.rpc=rpc
        driver.device.apps=types.MethodType(install_device.LocalDevice.apps,driver.device)
        with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'original-writers-fenced')
        self.assertEqual(result.get('last_failure',{}).get('luna'),{'call':'apps-dev','reason':'malformed-reply'})
        self.assertFalse(any(name.startswith('remove-') for name in calls))

    def test_both_catalog_reads_denied_block_before_package_removal(self):
        import types,install_device
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        def refused(method,data):
            from updater.luna import context
            raise context(RuntimeError('Bus operation rejected'),method,'negative-reply',{'errorCode':-1})
        driver.device.rpc=refused
        driver.device.apps=types.MethodType(install_device.LocalDevice.apps,driver.device)
        with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'original-writers-fenced')
        self.assertEqual(result['last_failure']['luna'],{'call':'apps','reason':'negative-reply','error_code':-1})
        self.assertFalse(any(name.startswith('remove-') for name in calls))
        self.assertTrue((root/'state/ssap.json').exists())

    def test_retry_no_root_removal_when_sam_home_is_unset(self):
        from updater.luna import context
        driver, identifier, root, updater, _, calls, present = self.fixture()
        for path in (root, updater):
            shutil.rmtree(path)
        for name in ('operation.json', 'request-'+identifier+'.json'):
            (Path(driver.store.root)/name).unlink()
        present.clear()
        present.add('com.gathin.tvhome')

        device = driver.device
        original_rpc = device.rpc
        stock = 'com.webos.app.home'
        observed = {'home': 'third.party.home', 'idle': stock, 'settings': {}}
        def reply(method, data):
            if method.endswith('/getSystemSettings'):
                if observed['settings'] is None:
                    response = {'returnValue': False, 'category': 'general', 'method': 'getSystemSettings',
                                'errorText': 'There is no matched result from DB'}
                    raise context(RuntimeError('Bus operation rejected'), method, 'negative-reply', response)
                return {'returnValue': True, 'settings': {'defaultApps': observed['settings']}}
            if method.endswith('/getProfiles'):
                return {'returnValue': True, 'profiles': {
                    'defaultApps': {'categories': {'home': observed['home']}},
                    'idleApp': {'appId': observed['idle']}}}
            if method == 'com.gathin.tvhome.renewal/disable':
                return {'returnValue': True, 'state': {'enabled': False}}
            return original_rpc(method, data)

        device.rpc = reply
        with patch.object(device, 'log'):
            failed = driver.clean_remove(identifier)
            self.assertEqual(failed['stage'], 'original-writers-fenced', failed)
            self.assertIn('com.gathin.tvhome', present)
            observed.update(home=stock, settings={'home': None})
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'original-writers-fenced')
            self.assertFalse(any(call.startswith('remove-') for call in calls))

            observed['settings'] = {}
            present.add('com.cleanyourtv.root.preview')
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'original-writers-fenced')
            self.assertFalse(any(call.startswith('remove-') for call in calls))
            present.remove('com.cleanyourtv.root.preview')

            observed['settings'] = None
            resumed = driver.clean_remove(identifier, failed['removal'], failed['lease'])
            if resumed['stage'] == 'restart-required':
                device.current_boot = '22222222-2222-2222-2222-222222222222'
                resumed = driver.clean_remove(identifier, failed['removal'], failed['lease'])
        self.assertEqual(resumed['stage'], 'verified-clean', resumed)
        self.assertEqual(resumed['removal'], failed['removal'])
        self.assertEqual(calls.count('remove-com.gathin.tvhome'), 1)
        self.assertFalse(present)

    def no_root_successor_fixture(self):
        driver, identifier, root, updater, payload, calls, present = self.fixture()
        for path in (root, updater):
            shutil.rmtree(path)
        Store(root, uid=os.getuid()).write('deploy', {
            'version': 1, 'app': 'com.cleanyourtv.root.preview', 'stage': 'cancellation-admitted'})
        Store(updater, uid=os.getuid()).write('bootstrap', {'phase': 'cancellation-admitted'})
        store = driver.store
        predecessor, successor, lease = '1'*32, '2'*32, '3'*32
        original_lease, final_fence, removal = '4'*32, '5'*32, '6'*32
        store.write('clean-removal-'+predecessor, dict(schema=1, protocol='clean-removal-v1',
            operation=predecessor, removal=removal, lease=original_lease, final_original_lease=original_lease,
            final_fence=final_fence, stage='verified-clean', state='complete', current=True,
            result={'verified_clean': True, 'private_cleanup_verified': True}))
        binding = dict(schema=1, protocol='no-root-root-handoff-v1', operation=successor, lease=lease,
            plan_sha256='a'*64, source_sha256='b'*64, effects_started=True, completed=True,
            predecessor={'operation': predecessor, 'removal': removal, 'lease': final_fence})
        store.write('no-root-'+successor, binding)
        store.write('operation', dict(schema=1, id=lease, owner='no-root',
            journal='no-root-'+successor+'.json', stage='reserved', terminal=False))
        (Path(store.root)/('request-'+identifier+'.json')).unlink()
        present.clear()
        app = 'com.gathin.tvhome'
        present.add(app)
        return driver, identifier, root, calls, present, binding

    def test_no_root_supervisor_chooser_readback(self):
        import clean_removal, installation, install_device
        from unittest.mock import Mock
        device = install_device.LocalDevice.__new__(install_device.LocalDevice)
        device.ownership = Mock()
        device.apps = Mock(return_value={'com.cleanyourtv.system.updater'})
        device.home_chooser_state = Mock(return_value=dict(installed=True, launcher_active=False, external_home=False))
        device.routing_untouched = device.compositor_stock_eligible = Mock(return_value=False)
        components = dict.fromkeys(installation.JOURNALS)
        components['system-bootstrap'] = dict(phase='complete', edition='no-root', hardware_validated=False)
        lease = dict(schema=1, id='a'*32, owner='system-bootstrap', journal='bootstrap.json', stage='complete', terminal=True)
        record = dict(operation='b'*32, lease=lease['id'], profileless_cleanup_eligible=True,
                      fenced_components=components.copy(),
                      original=dict(lease=lease, request=None, submission=None, removal=None, components=components))
        backup = {'system-updater/'+name+'.json':'{}' for name in ('legacy-lockdown','registration','startup-hook')}
        device.ownership.store.read.return_value = backup
        stock = clean_removal.STOCK_HOME
        profiles = dict(defaultApps=dict(categories=dict(home=stock)), idleApp=dict(appId=stock, support=True))
        defaults = {}
        device.rpc = lambda *args: dict(returnValue=True, settings=dict(defaultApps=defaults), profiles=profiles)
        with patch.object(install_device.os.path, 'lexists', side_effect=lambda path: path == install_device.SUPERVISOR), \
                patch.object(install_device, 'checked_store') as store:
            store.return_value.read.return_value = {'phase':'cancellation-admitted'}
            record['packages'] = {}
            with tempfile.TemporaryDirectory() as directory:
                device.ownership.store.root = directory
                clean_removal.compact_audit(record, device.ownership.store)
            components = record['original']['components']
            for value in (None, ''):
                defaults['home'] = value
                self.assertEqual(clean_removal.routes(device, record), {'mode':'chooser-profiles'})
            for target, change in ((lease, dict(terminal=False)), (lease, dict(id='c'*32)),
                                   (components, dict(deploy={})), (backup, {'home-backend.json':'{}'}),
                                   (profiles['idleApp'], dict(appId='other')), (defaults, dict(home=False))):
                with patch.dict(target, change), self.assertRaises(ValueError):
                    clean_removal.routes(device, record)
            defaults.clear()
            with self.assertRaises(ValueError):
                clean_removal.routes(device, record)

    def test_chooser_after_no_root_ota_before_and_after_compaction(self):
        import clean_removal, installation, install_device
        from unittest.mock import Mock
        import copy
        device = install_device.LocalDevice.__new__(install_device.LocalDevice)
        device.ownership = Mock()
        device.apps = Mock(return_value={clean_removal.APPS[2]})
        device.home_chooser_state = Mock(return_value=dict(installed=True, launcher_active=False, external_home=False))
        device.routing_untouched = device.compositor_stock_eligible = Mock(return_value=False)
        device.ownership.store.read.return_value = {
            'system-updater/'+name+'.json':'{}' for name in ('legacy-lockdown','registration','startup-hook')}
        stock = clean_removal.STOCK_HOME
        profiles = dict(defaultApps=dict(categories=dict(home=stock)), idleApp=dict(appId=stock))
        defaults = {}
        device.rpc = lambda *args: dict(returnValue=True, settings=dict(defaultApps=defaults), profiles=profiles)
        for stage in ('complete', 'rolled-back'):
            components = dict.fromkeys(installation.JOURNALS)
            components['system-bootstrap'] = dict(phase='complete', edition='no-root', hardware_validated=False)
            components['system-engine'] = dict(phase='complete', edition='no-root', proof='private')
            components['system-update'] = dict(phase=stage, homeResumePhase=stage, edition='no-root', profile='private')
            lease = dict(schema=1, id='a'*32, owner='system-update', journal='transaction.json', stage=stage, terminal=True)
            record = dict(operation='b'*32, lease=lease['id'], profileless_cleanup_eligible=True, packages={},
                          fenced_components=copy.deepcopy(components),
                          original=dict(lease=lease, request=None, submission=None, removal=None, components=components))
            with patch.object(install_device.os.path, 'lexists', return_value=False), tempfile.TemporaryDirectory() as directory:
                device.ownership.store.root = directory
                for compact in (False, True):
                    if compact:
                        clean_removal.compact_audit(record, device.ownership.store)
                        self.assertNotIn('private', repr(record['fenced_components']))
                    for value in (None, ''):
                        defaults['home'] = value
                        self.assertEqual(clean_removal.routes(device, record), {'mode':'chooser-profiles'})
                    for key, change in [('system-update', dict(homeResumePhase='pending')),
                                        ('system-update', dict(edition='root')), ('system-engine', dict(edition='root')),
                                        ('system-engine', dict(phase='aborted'))]:
                        with patch.dict(record['fenced_components'][key], change), \
                                patch.dict(record['original']['components'][key], change), self.assertRaises(ValueError):
                            clean_removal.routes(device, record)
                    for target, change in [(lease, dict(terminal=False)), (lease, dict(stage='aborted')),
                                           (lease, dict(journal='bootstrap.json')), (profiles['idleApp'], dict(appId='other')),
                                           (record['fenced_components'], dict(deploy={}))]:
                        with patch.dict(target, change), self.assertRaises(ValueError):
                            clean_removal.routes(device, record)

    def test_no_root_successor_with_inactive_chooser_and_explicit_null(self):
        import clean_removal
        driver, identifier, root, calls, present, binding = self.no_root_successor_fixture()
        successor, lease, app = binding['operation'], binding['lease'], 'com.gathin.tvhome'
        device = driver.device
        original_rpc = device.rpc
        stock = clean_removal.STOCK_HOME
        profiles = {'defaultApps': {'categories': {'home': stock}}, 'idleApp': {'appId': stock}}
        state = dict(installed=True, launcher_active=False, external_home=False)

        def reply(method, data):
            if method.endswith('/getSystemSettings'):
                return {'returnValue': True, 'settings': {'defaultApps': {'home': None}}}
            if method.endswith('/getProfiles'):
                return {'returnValue': True, 'profiles': profiles}
            if method == app+'.renewal/disable':
                return {'returnValue': True, 'state': {'enabled': False}}
            return original_rpc(method, data)

        device.rpc = reply
        with patch.object(device, 'log'), patch.object(device, 'home_chooser_state', return_value=state):
            with patch.dict(state, launcher_active=True):
                failed = driver.clean_remove(identifier, expected_lease=lease)
            self.assertEqual(failed['stage'], 'original-writers-fenced')
            def resume():
                return driver.clean_remove(identifier, failed['removal'], lease)
            for change in (dict(installed=False), dict(launcher_active=None), dict(external_home=None)):
                with patch.dict(state, change):
                    self.assertEqual(resume()['stage'], 'original-writers-fenced')
            with patch.dict(profiles['idleApp'], appId='other'):
                self.assertEqual(resume()['stage'], 'original-writers-fenced')
            driver.store.write('no-root-'+successor, {**binding, 'completed': False})
            self.assertEqual(resume()['stage'], 'original-writers-fenced')
            driver.store.write('no-root-'+successor, binding)
            unexpected = root/'foreign-state'
            unexpected.touch()
            self.assertEqual(resume()['stage'], 'original-writers-fenced')
            unexpected.unlink()
            self.assertIn(app, present)
            self.assertFalse(any(call.startswith('remove-') for call in calls))
            result = resume()
            if result['stage'] == 'restart-required':
                with patch.dict(state, launcher_active=True):
                    self.assertNotEqual(resume()['stage'], 'verified-clean')
                device.current_boot = '22222222-2222-2222-2222-222222222222'
                result = resume()
        self.assertEqual(result['stage'], 'verified-clean', result.get('last_failure'))
        self.assertEqual(result['routes'], {'mode': 'chooser-profiles'})
        with patch.object(device, 'home_chooser_state', return_value=state):
            self.assertTrue(driver.inspect()['chooser_stock_verified'])
            # Check the real request stage and archive plan while the next
            # desktop operation owns the lease, before the Root payload runs.
            import provision
            def deploy(payload, options):
                with patch.object(provision, 'secure', lambda path: (Path(driver.store.root)/path.name).read_bytes()):
                    self.assertTrue(provision.chooser_install_pending())
            with patch.object(device, 'preflight'), patch.object(device, 'inspect', return_value={'state': 'fresh'}), \
                    patch.object(device, 'deploy', side_effect=deploy) as submitted, patch.object(device, 'updater'), \
                    patch.object(device, 'readback', return_value={'verified': True}), patch.object(device, 'log'):
                fresh = driver.install('7'*32, device.payload)
            self.assertEqual(fresh['state'], 'complete', fresh)
            submitted.assert_called_once()
        self.assertEqual(result['removal'], failed['removal'])
        self.assertEqual(calls.count('remove-'+app), 1)

    def test_no_root_successor_resumes_old_removal_without_home_settings(self):
        from updater.luna import context

        driver, identifier, root, calls, present, binding = self.no_root_successor_fixture()
        successor, lease, app = binding['operation'], binding['lease'], 'com.gathin.tvhome'
        payload = driver.device.payload
        store = driver.store
        device = driver.device
        original_rpc = device.rpc
        old_support = True

        def reply(method, data):
            if method.endswith('/getSystemSettings'):
                response = {'returnValue': False, 'errorText': 'There is no matched result from DB'}
                error = context(RuntimeError('Bus operation rejected'), method, 'negative-reply', response)
                if old_support:
                    error.system_setting_not_found = False
                raise error
            if method.endswith('/getProfiles'):
                response = {'returnValue': False, 'errorCode': -1,
                            'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
                raise context(RuntimeError('Bus operation rejected'), method, 'negative-reply', response)
            if method == app+'.renewal/disable':
                return {'returnValue': True, 'state': {'enabled': False}}
            return original_rpc(method, data)

        proof = {'mode': 'stock-compositor', 'settings_absent': True}
        device.rpc = reply
        with patch.object(device, 'log'), patch.object(device, 'compositor_stock', return_value=proof) as compositor:
            failed = driver.clean_remove(identifier, expected_lease=lease)
            self.assertEqual(failed['last_failure']['cleanup_step'], 'home-readback')
            self.assertEqual(failed['last_failure']['exception_type'], 'RuntimeError')
            old_support = False
            with patch.object(device, 'stock_profiles_eligible', return_value=False):
                released_retry = driver.clean_remove(identifier, failed['removal'], lease)
            self.assertEqual(released_retry['last_failure']['cleanup_step'], 'home-readback')
            self.assertEqual(released_retry['last_failure']['exception_type'], 'ValueError')
            self.assertEqual(released_retry['last_failure'].get('cleanup_readback'),
                             {'check': 'home-settings', 'reason': 'stock-proof-ineligible'})
            compositor.assert_not_called()
            store.write('no-root-'+successor, {**binding, 'completed': False})
            rejected = driver.clean_remove(identifier, failed['removal'], lease)
            self.assertEqual(rejected['stage'], 'original-writers-fenced')
            self.assertIn(app, present)
            compositor.assert_not_called()

            store.write('no-root-'+successor, binding)
            unexpected = root/'foreign-state'
            unexpected.touch()
            rejected = driver.clean_remove(identifier, failed['removal'], lease)
            self.assertEqual(rejected['stage'], 'original-writers-fenced')
            self.assertIn(app, present)
            compositor.assert_not_called()
            unexpected.unlink()
            resumed = driver.clean_remove(identifier, failed['removal'], lease)
            if resumed['stage'] == 'restart-required':
                device.current_boot = '22222222-2222-2222-2222-222222222222'
                resumed = driver.clean_remove(identifier, failed['removal'], lease)
        self.assertEqual(resumed['stage'], 'verified-clean', resumed)
        self.assertEqual(resumed['removal'], failed['removal'])
        self.assertEqual(calls.count('remove-'+app), 1)
        self.assertEqual(driver.inspect(for_install=True), {
            'state': 'fresh', 'reason': 'verified_clean_removal', 'can_install': True,
            'can_maintain': False, 'clean_removal_verified': True})
        fresh = '7'*32
        installed = {'returnValue': True, 'installed': 'com.cleanyourtv.root.preview', 'home_changed': False}
        with patch.object(device, 'preflight'), patch.object(device, 'log'), \
                patch.object(device, 'native_deploy', return_value=installed) as deploy, \
                patch.object(device, 'compositor_stock', side_effect=ValueError('route changed')) as readback:
            refused = driver.native_install(fresh, payload)
            self.assertEqual(refused['code'], 'clean-handoff-refused')
            deploy.assert_not_called()
            readback.side_effect = None
            readback.return_value = proof
            result = driver.native_install(fresh, payload)
        self.assertEqual(result['state'], 'complete', result)
        self.assertEqual(result['clean_predecessor'], identifier)
        deploy.assert_called_once_with(payload)

    def test_both_home_settings_interfaces_absent_use_read_only_compositor_proof(self):
        from clean_removal import routes
        from updater.luna import context
        driver, *_ = self.fixture()
        device = driver.device
        record = {'routes': None}
        proof = {'mode': 'stock-compositor', 'settings_absent': True}
        settings = 'com.webos.settingsservice/getSystemSettings'
        profiles = 'com.webos.service.systemprofile/getProfiles'
        missing_settings = context(RuntimeError(), settings, 'negative-reply',
            {'returnValue': False, 'errorText': 'There is no matched result from DB'})
        missing_profiles = context(RuntimeError(), profiles, 'negative-reply',
            {'returnValue': False, 'errorCode': -1,
             'errorText': 'Service does not exist: com.webos.service.systemprofile.'})
        with patch.object(device, 'routing_untouched', return_value=False), \
                patch.object(device, 'stock_profiles_eligible', return_value=True), \
                patch.object(device, 'compositor_stock_eligible', return_value=False), \
                patch.object(device, 'compositor_stock', return_value=proof) as compositor:
            with patch.object(device, 'rpc', side_effect=[missing_settings, TimeoutError()]):
                with self.assertRaises(TimeoutError):
                    routes(device, record)
            compositor.assert_not_called()
            with patch.object(device, 'rpc', side_effect=[missing_settings, missing_profiles]):
                self.assertEqual(routes(device, record), proof)
            compositor.assert_called_once_with(record, capture_missing_settings=True)

    def profileless_fixture(self, reply=None, home='com.webos.app.home'):
        from updater.luna import context
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        # Old incomplete provisioning is not a trusted pre-activation stage.
        Store(root,uid=os.getuid()).write('deploy',{'version':1,'app':'com.cleanyourtv.root.preview','stage':'installed-recovery-only'})
        original=driver.device.rpc
        missing={'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: com.webos.service.systemprofile.'}
        response=missing if reply is None else reply
        def rpc(method,data):
            if method.endswith('/getSystemSettings'):
                return {'returnValue':True,'settings':{'defaultApps':{'home':home}}}
            if method.endswith('/getProfiles'):
                if isinstance(response,Exception):raise response
                raise context(RuntimeError('Bus operation rejected'),method,'negative-reply',response)
            return original(method,data)
        driver.device.rpc=rpc
        return driver,identifier,root,updater,payload,calls,present

    def test_unreadable_home_checks_identify_only_the_failed_call_and_keep_removal_pending(self):
        from updater.luna import context
        settings = 'com.webos.settingsservice/getSystemSettings'
        profiles = 'com.webos.service.systemprofile/getProfiles'
        for method, check in ((settings, 'home-settings'), (profiles, 'home-profiles')):
            for reason, expected in (('timeout', 'timeout'), ('malformed-reply', 'invalid-reply'),
                                     ('incomplete', 'invalid-reply')):
                with self.subTest(check=check, reason=reason):
                    driver, identifier, _, _, _, calls, present = self.profileless_fixture()
                    original = driver.device.rpc
                    reads = []

                    def rpc(name, data):
                        if name in (settings, profiles):
                            reads.append(name)
                        if name != method:
                            return original(name, data)
                        if reason == 'incomplete':
                            return {'returnValue': True, 'settings': None, 'profiles': {}, 'raw': 'PRIVATE'}
                        raise context(TimeoutError('PRIVATE'), name, reason)

                    with patch.object(driver.device, 'rpc', side_effect=rpc), patch.object(driver.device, 'log'):
                        result = driver.clean_remove(identifier)
                    self.assertEqual(reads, [settings] if method == settings else [settings, profiles])
                    self.assertEqual(result['stage'], 'original-writers-fenced')
                    self.assertTrue(present)
                    self.assertFalse(any(call.startswith('remove-') for call in calls))
                    failure = result['last_failure']
                    self.assertEqual(failure['cleanup_step'], 'home-readback')
                    self.assertEqual(failure.get('cleanup_readback'), {'check': check, 'reason': expected})
                    if reason != 'incomplete':
                        self.assertEqual(failure['luna'], {'call': check, 'reason': reason})
                    self.assertNotIn('PRIVATE', str(failure))

    def test_webos5_stock_home_can_remove_from_an_old_fenced_attempt(self):
        driver,identifier,root,updater,payload,calls,present=self.profileless_fixture()
        # Model the published remover's failed attempt, before new support exists.
        from updater.luna import context
        method='com.webos.service.systemprofile/getProfiles'
        old_error=context(RuntimeError('Bus operation rejected'),method,'negative-reply',
            {'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: com.webos.service.systemprofile.'})
        with patch.object(driver.device,'log'),patch('clean_removal.routes',side_effect=old_error):
            first=driver.clean_remove(identifier)
        # The old checkpoint predates the new eligibility observation.
        first.pop('profileless_cleanup_eligible',None)
        driver.ownership.store.write('clean-removal-'+identifier,first)
        self.assertEqual(first['stage'],'original-writers-fenced')
        self.assertFalse(first['routing_never_applied'])
        self.assertEqual(first['last_failure']['luna'],{'call':'home-profiles','reason':'service-missing','error_code':-1})
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'verified-clean',result)
        self.assertEqual(result['routes'],{'mode':'stock-settings','home':'com.webos.app.home'})
        self.assertEqual(result['original']['request']['state'],'recovery_required')
        self.assertFalse(present)
        self.assertFalse(any('setSystem' in name or 'setDefault' in name for name in calls))

    def test_webos5_saved_inverse_and_previous_profiles_prevent_backend_downgrade(self):
        for proof in ('backup','profiles','override','refused'):
            with self.subTest(proof=proof):
                driver,identifier,root,updater,payload,calls,present=self.profileless_fixture()
                driver.device.ownership=driver.ownership
                if proof=='backup':
                    # The live journal may already have been consumed by an old
                    # restoration; its original inverse must still block fallback.
                    driver.ownership.store.write('routing-backup-'+identifier,{'profile-trial.json':'{}'})
                if proof=='override':
                    exists=os.path.lexists
                    guard=patch('install_device.os.path.lexists',side_effect=lambda path:
                        str(path)=='/var/webos-profile/override/clean-your-tv-root.json' or exists(path))
                else:
                    from contextlib import nullcontext
                    guard=nullcontext()
                # Seed a fenced checkpoint without performing a TV-side restore.
                with patch.object(driver.device,'clean_remove',side_effect=RuntimeError('old failure')),patch.object(driver.device,'log'):
                    record=driver.clean_remove(identifier)
                if proof=='profiles':record['routes']=['com.webos.app.home']*3
                if proof=='refused':record['profileless_cleanup_eligible']=False
                driver.ownership.store.write('clean-removal-'+identifier,record)
                with guard,patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
                self.assertEqual(result['stage'],'original-writers-fenced')
                self.assertFalse(any(name.startswith('remove-') for name in calls))
                self.assertTrue((root/'state/ssap.json').exists())

    def test_webos5_post_restart_home_drift_preserves_removal_fence(self):
        driver,identifier,root,updater,payload,calls,present=self.profileless_fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        rpc=driver.device.rpc
        def changed(method,data):
            if method.endswith('/getSystemSettings'):
                return {'returnValue':True,'settings':{'defaultApps':{'home':'third.party.home'}}}
            return rpc(method,data)
        driver.device.rpc=changed
        with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
        self.assertEqual(result['state'],'recovery_required')
        self.assertNotEqual(result['stage'],'verified-clean')
        self.assertFalse(result.get('current',False))
        self.assertFalse(driver.ownership.status()['terminal'])

    def test_webos5_cleanup_does_not_hide_other_profile_failures(self):
        replies=[TimeoutError('Bus response timed out'),RuntimeError('Bus operation rejected'),
            {'returnValue':False,'errorCode':-1,'errorText':'Permission denied'},
            {'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: another.service.'},
            {'returnValue':False,'errorCode':True,'errorText':'Service does not exist: com.webos.service.systemprofile.'},
            {'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: com.webos.service.systemprofile. extra'}]
        for reply in replies:
            with self.subTest(reply=reply):
                driver,identifier,root,updater,payload,calls,present=self.profileless_fixture(reply)
                with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
                self.assertEqual(result['stage'],'original-writers-fenced')
                self.assertTrue((root/'state/ssap.json').exists())
                self.assertFalse(any(name.startswith('remove-') for name in calls))

    def test_webos5_profileless_cleanup_requires_stock_home_and_no_routing_evidence(self):
        for marker in ('profile-trial.json','persistent-intent.json','persistent-binding.json',
                       'profile-candidate.stage','home-backend.json','c1-gate','c1-keyfilter'):
            with self.subTest(marker=marker):
                driver,identifier,root,updater,payload,calls,present=self.profileless_fixture()
                (root/marker).write_text('{}')
                with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
                self.assertEqual(result['stage'],'original-writers-fenced')
                self.assertTrue((root/marker).exists())
                self.assertFalse(any(name.startswith('remove-') for name in calls))
        for home in ('third.party.home','com.gathin.tvhome','',None):
            with self.subTest(home=home):
                driver,identifier,root,updater,payload,calls,present=self.profileless_fixture(home=home)
                with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
                self.assertEqual(result['stage'],'original-writers-fenced')
                self.assertFalse(any(name.startswith('remove-') for name in calls))

    def test_never_activated_removal_needs_no_home_apis_even_after_old_failed_attempt(self):
        from updater.luna import context
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        error=context(RuntimeError('Bus operation rejected'),
            'com.webos.settingsservice/getSystemSettings','negative-reply',{'returnValue':False})
        with patch.object(driver.device,'log'),patch('clean_removal.routes',side_effect=error):
            first=driver.clean_remove(identifier)
        self.assertEqual(first['stage'],'original-writers-fenced')
        first.pop('profileless_cleanup_eligible',None)
        driver.store.write('clean-removal-'+identifier,first)
        original=driver.device.rpc
        def unavailable(method,data):
            if method.endswith(('/getSystemSettings','/getProfiles')):
                self.fail('Untouched Home must not require a firmware Home API')
            return original(method,data)
        driver.device.rpc=unavailable
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        final=driver.clean_remove(identifier)
        self.assertEqual(final['stage'],'verified-clean',final)
        self.assertEqual(final['routes'],{'mode':'never-applied'})
        self.assertFalse(present)
        self.assertEqual(final['original']['request']['state'],'recovery_required')

    def retained_native_fixture(self, schema=1):
        import hashlib
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        raw='{"schema":'+str(schema)+',"backend":"c1-native-gate","experimental":true}'
        (root/'home-backend.json').write_text(raw)
        native=root/('c1-gate' if schema==1 else 'c1-keyfilter');native.mkdir()
        (native/('active' if schema==1 else 'ownership.json')).write_text('original native inverse')
        (payload/'root/runtime/c1_keyfilter.py').write_text('current verified support')
        native_hash=hashlib.sha256(raw.encode()).hexdigest()
        proof={'mode':'stock-compositor','target':{'dev':45851,'ino':5647,'size':50684},'target_sha256':'a'*64}
        rpc=driver.device.rpc
        def unavailable(method,data):
            if method.endswith(('/getSystemSettings','/getProfiles')):
                raise RuntimeError('Unavailable Home setting')
            return rpc(method,data)
        driver.device.rpc=unavailable
        return driver,identifier,root,updater,payload,calls,present,native_hash,proof

    def test_retained_native_removal_uses_restoration_proof_without_home_settings(self):
        for schema in (1,2,3):
            with self.subTest(schema=schema):
                driver,identifier,root,updater,payload,calls,present,native_hash,proof=self.retained_native_fixture(schema=schema)
                original=driver.store.read('request-'+identifier)
                with patch.object(driver.device,'log'),patch('clean_removal.routes',side_effect=RuntimeError('old readback failure')):
                    first=driver.clean_remove(identifier)
                self.assertFalse(first['profileless_cleanup_eligible'])
                inverse=driver.store.read('routing-backup-'+identifier)
                with patch('deploy.command',return_value={'returnValue':True,'result':'restored','native_restored_sha256':native_hash}),patch.object(driver.device,'compositor_stock',return_value=proof):
                    result=driver.clean_remove(identifier)
                    self.assertEqual(result['stage'],'restart-required',result)
                    driver.device.current_boot='22222222-2222-2222-2222-222222222222'
                    result=driver.clean_remove(identifier)
                self.assertEqual(result['stage'],'verified-clean',result)
                self.assertEqual(result['routes'],proof)
                self.assertFalse(result['profileless_cleanup_eligible'])
                self.assertEqual(driver.store.read('routing-backup-'+identifier),inverse)
                self.assertEqual(result['original']['request'],original)
                self.assertFalse(present)

    def test_old_compositor_alias_full_removal_and_fresh_enrollment(self):
        import hashlib
        import json
        from contextlib import ExitStack
        from types import SimpleNamespace
        import clean_removal
        import deploy
        import install_device
        import observed_install
        from runtime import c1_keyfilter
        from updater.device import Device

        driver, identifier, root, updater, payload, calls, present = self.fixture()
        device = driver.device
        provision = sys.modules['provision']
        service = root/'service'
        files = {key: install_device.BUS/path.parent.name/path.name
                 for key, path in provision.FILES.items()}
        original = {
            'service': f'[D-BUS Service]\nName={provision.NAME}\nExec=/usr/bin/run-js-service -n {provision.SERVICE}\n',
            'role': json.dumps({'appId': provision.NAME}), 'client': '{}', 'api': '{}',
        }
        old_sender, new_sender = 'com.webos.surfacemanager', 'com.webos.starfish.keyfilters'
        old_group = provision.NAME + '.c1lease'
        current_plan = provision.plan
        stock = 'com.webos.app.home'
        snapshot = root/'ls2-provision-snapshot.json'
        ready = root/'recovery-provision.json'
        uid = os.getuid()
        vendor = {'file': '/usr/lib/qt5/qml/KeyFilters/systemUi.js', 'handler': 'handleSystemKeys'}
        chain = [vendor]
        native = payload/'root/runtime/c1-keyfilter-guard'
        native.write_bytes(b'current guardian fixture')
        digest = hashlib.sha256(native.read_bytes()).hexdigest()
        admission = dict(model='OLED55C37LA', firmware='03.53.45', webos='9.2.2',
                         target_sha256='a'*64, target=dict(dev=1, ino=2, size=52, mtime_ns=3))

        def old_plan(policy, capabilities):
            result = current_plan(policy, capabilities)
            role, client, api = (json.loads(result[key]) for key in ('role', 'client', 'api'))
            role['permissions'][-1]['inbound'] = [old_sender]
            client[old_sender] = [old_group]
            client.pop('com.webos.lunasend-*', None)
            api.pop('all', None)
            api.pop(provision.LEASE_NAME+'.adapter-status', None)
            api[old_group] = [provision.LEASE_NAME+'/c1Lease', provision.LEASE_NAME+'/c1Home']
            return dict(result, role=provision.encoded(role), client=provision.encoded(client),
                        api=provision.encoded(api))

        def sdk_install():
            service.mkdir(parents=True, exist_ok=True)
            (service/'services.json').write_text(json.dumps({'id': provision.NAME}))
            (root/'release.json').write_text(json.dumps({'capabilities': provision.COMPOSITOR_CAPABILITIES}))
            for key, path in files.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(original[key])
                path.chmod(0o640)
            self.assertEqual(c1_keyfilter.prepare(root, digest, admission, uid)['schema'], 3)

        restore_worker = getattr(clean_removal, 'runtime_restore_report', clean_removal.runtime_restore)

        def restore(args):
            self.assertIn(restore_worker.__name__ + '(', args[-1])
            backend = SimpleNamespace(selection=c1_keyfilter.selection, STATE=root)
            cli = SimpleNamespace(gate_backend=lambda: backend,
                                  main=lambda mode: c1_keyfilter.execute(mode, root=root, uid=uid))
            with patch.dict(sys.modules, {'cli': cli, 'c1_keyfilter': c1_keyfilter}), \
                 patch.object(sys, 'path', sys.path.copy()), patch.object(c1_keyfilter, 'binary'):
                return restore_worker(payload/'root', uid)

        def guardian(args, state, owner, *, allow_ui_failure=False):
            self.assertEqual(allow_ui_failure, restore_worker.__name__ == 'runtime_restore_report'
                             and args == ['--restore'])
            self.assertEqual(c1_keyfilter.binary(state, owner), native)
            calls.append(args[0])
            return dict(returnValue=True, backend=c1_keyfilter.BACKEND, routing=c1_keyfilter.ROUTING,
                        state='stopped', mounted=False, healthy=False, stock_verified=True,
                        stopped=True, token='1'*32, guardian_pid=0, reason='', profiles=None)

        def write_chain(entries, *, volatile):
            self.assertTrue(volatile)
            self.assertEqual(calls[-2:], ['--restore', '--status'])
            chain[:] = entries

        def stock_rpc(method, data):
            if method.endswith('/getSystemSettings'):
                self.assertIn('--restore', calls)
                self.assertEqual(chain, [vendor])
                return {'returnValue': True, 'settings': {'defaultApps': {'home': stock}}}
            if method.endswith('/getProfiles'):
                return {'returnValue': True, 'profiles': {
                    'defaultApps': {'categories': {'home': stock}}, 'idleApp': {'appId': stock},
                }}
            return rpc(method, data)

        def remove(app, timeout):
            for key, path in files.items():
                self.assertEqual(path.read_bytes(), original[key].encode())
                info = path.stat()
                self.assertEqual((info.st_mode & 0o777, info.st_uid, info.st_gid), original_metadata[key])
                path.unlink()  # Package manager removes the restored SDK files.
            return package_remove(app, timeout)

        def boot_identity():
            return device.current_boot

        rpc, package_remove = device.rpc, observed_install.remove.side_effect
        driver.store.write('request-'+identifier, dict(driver.status(identifier), state='complete'))
        Store(root, uid=os.getuid()).write('deploy', {'app': deploy.APP, 'stage': 'installed-recovery-only'})

        def provision_rpc(method):
            calls.append(method)
            return {'root': True, 'registered': True, 'activityName': provision.NAME+'.recovery'}

        with ExitStack() as stack:
            stack.enter_context(patch.multiple(c1_keyfilter, STATE=root, boot_identity=boot_identity))
            stack.enter_context(patch.object(c1_keyfilter, 'native', side_effect=guardian))
            stack.enter_context(patch.object(c1_keyfilter, 'read_chain', side_effect=chain.copy))
            stack.enter_context(patch.object(c1_keyfilter, 'write_chain', side_effect=write_chain))
            stack.enter_context(patch.object(deploy, 'verify_bundle', return_value={'files': {'runtime/c1-keyfilter-guard': digest}}))
            stack.enter_context(patch.object(deploy, 'checked_file', side_effect=lambda base, name: (base/name).read_bytes()))
            sdk_install()
            own_filter = c1_keyfilter.filter_entry(root)
            chain.insert(0, own_filter)
            c1_keyfilter.atomic(root/'c1-keyfilter/ownership.json',
                                dict(schema=1, entry=own_filter, token='1'*32), uid)
            original_metadata = {key: (path.stat().st_mode & 0o777, path.stat().st_uid, path.stat().st_gid)
                                 for key, path in files.items()}
            stack.enter_context(patch.multiple(provision, STATE=root, FILES=files, PRIVATE_SERVICE=service,
                                              RUNNER=root/'run-recovery-service'))
            for name, options in {
                'secure': {'side_effect': Path.read_bytes},
                'prepare_private_service': {},
                'manifest': {'return_value': {'version': 1, 'mode': 'recovery-only'}},
                'refresh': {},
                'prepare_stock_home': {},
                'register_firmware_access': {'return_value': False},
                'rpc': {'side_effect': provision_rpc},
            }.items():
                stack.enter_context(patch.object(provision, name, **options))
            stack.enter_context(patch.object(provision.os, 'geteuid', return_value=0))
            stack.enter_context(patch.object(provision.os, 'chown'))
            stack.enter_context(patch('startup_hook.install'))
            stack.enter_context(patch('system_permissions.remove'))
            stack.enter_context(patch.object(device, 'log'))
            stack.enter_context(patch.object(device, 'rpc', side_effect=stock_rpc))
            stack.enter_context(patch.object(observed_install.remove, 'side_effect', remove))
            stack.enter_context(patch.object(deploy.command, 'side_effect', restore))

            with patch.object(provision, 'plan', side_effect=old_plan):
                provision.apply()
                provision.finalize()
            self.assertTrue(ready.exists())
            self.assertEqual(json.loads(files['client'].read_bytes())[old_sender], [old_group])
            self.assertNotIn(new_sender, json.loads(files['client'].read_bytes()))
            with self.assertRaisesRegex(ValueError, 'excluded from normal Root Updater'):
                Device.require_home_resume_runtime(root)

            enrolled = {key: path.read_bytes() for key, path in files.items()}
            saved = json.loads(snapshot.read_bytes())
            files['client'].write_bytes(b'foreign policy')
            blocked = driver.clean_remove(identifier)
            self.assertEqual(blocked['last_failure']['cleanup_step'], 'provision-rollback')
            self.assertEqual(files['client'].read_bytes(), b'foreign policy')
            for key in ('service', 'role', 'api'):
                self.assertEqual(files[key].read_bytes(), enrolled[key])
            self.assertTrue(ready.exists())
            self.assertEqual(chain, [vendor])
            self.assertNotIn('unregister', calls)
            self.assertIn(deploy.APP, present)

            files['client'].write_bytes(enrolled['client'])
            actual_write = provision.write

            def interrupt(path, data, mode=0o600):
                if path == files['role']:
                    raise OSError('interrupted inverse')
                actual_write(path, data, mode)

            with patch.object(provision, 'write', side_effect=interrupt):
                interrupted = driver.clean_remove(identifier)
            self.assertEqual(interrupted['last_failure']['cleanup_step'], 'provision-rollback')
            self.assertEqual(json.loads(snapshot.read_bytes())['phase'], 'restoring')
            self.assertEqual(files['api'].read_text(), original['api'])
            self.assertEqual(files['role'].read_bytes(), enrolled['role'])

            reopened = Coordinator(device, Ownership(driver.store), driver.read)
            clean = reopened.clean_remove(identifier)
            self.assertEqual(clean['stage'], 'verified-clean', clean)
            self.assertEqual(clean['routes'], [stock]*3)
            self.assertEqual(calls.count('unregister'), 1)
            self.assertEqual(calls.count('remove-'+deploy.APP), 1)
            self.assertFalse(present)
            self.assertFalse(snapshot.exists())
            self.assertEqual(reopened.store.read('owner-backup-'+identifier)['provision']['files'], saved['files'])

            def enroll(candidate):
                self.assertEqual(candidate, payload)
                self.assertFalse(root.exists())
                self.assertFalse(updater.exists())
                self.assertFalse(any(path.exists() for path in files.values()))
                c1_keyfilter.stock_chain(chain)
                fresh_state = dict(supported=True, packages_match=False, receipts_match=False,
                                   pending=False, retained=False, complete=False, migration_supported=False)
                with patch('installation.device_snapshot', return_value=fresh_state), \
                     patch.object(c1_keyfilter, 'probe', return_value=admission):
                    self.assertEqual(deploy.experimental_admission(c1_keyfilter.ROUTING, device.operation['id']),
                                     admission)
                sdk_install()
                provision.apply()
                provision.refresh()
                return provision.finalize()

            with patch.object(device, 'preflight'), patch.object(device, 'native_deploy', side_effect=enroll):
                fresh = reopened.native_install('e'*32, payload)
            self.assertEqual(fresh['state'], 'complete', fresh)
            self.assertEqual(fresh['clean_predecessor'], identifier)
            self.assertNotEqual(fresh['lease'], clean['lease'])
            self.assertTrue(ready.exists())
            normal = current_plan(original, provision.WALLPAPER_CAPABILITIES)
            client = json.loads(files['client'].read_bytes())
            status_group = provision.LEASE_NAME+'.adapter-status'
            self.assertEqual(client.pop('com.webos.lunasend-*'), [status_group])
            self.assertEqual(provision.encoded(client), normal['client'])
            self.assertEqual(json.loads(files['role'].read_bytes())['permissions'][-1], {
                'service': provision.LEASE_NAME, 'inbound': [old_sender, new_sender, 'com.webos.lunasend-*'], 'outbound': [],
            })
            api = json.loads(files['api'].read_bytes())
            self.assertEqual(api.pop('all'), [provision.LEASE_NAME+'/c1Lease', provision.LEASE_NAME+'/c1Home'])
            self.assertEqual(api.pop(status_group), [provision.LEASE_NAME+'/c1AdapterStatus'])
            self.assertEqual(provision.encoded(api), normal['api'])

    def test_install_inspection_leaves_live_compositor_probe_to_native_install(self):
        import subprocess
        driver, identifier, _, _, payload, _, present, native_hash, proof = self.retained_native_fixture()
        device = driver.device
        with patch('deploy.command', return_value={'returnValue':True,'result':'restored','native_restored_sha256':native_hash}), \
                patch.object(device, 'compositor_stock', return_value=proof):
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
            device.current_boot = '22222222-2222-2222-2222-222222222222'
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'verified-clean')

        def stock(record):
            if device.payload is None:
                raise subprocess.CalledProcessError(1, ['/usr/bin/node', 'cleanup_tail.js', 'stock-proof'])
            raise ValueError('live Home route changed')

        device.payload = None
        original = driver.ownership.status()
        new = 'f' * 32
        installed = {'returnValue': True, 'installed': 'com.cleanyourtv.root.preview', 'home_changed': False}
        with patch.object(device, 'compositor_stock', side_effect=stock) as check, \
                patch.object(device, 'preflight', side_effect=lambda *args, **kwargs: setattr(device, 'payload', payload)), \
                patch.object(device, 'native_deploy', return_value=installed) as deploy:
            self.assertTrue(driver.inspect(for_install=True)['can_install'])
            check.assert_not_called()
            with self.assertRaises(subprocess.CalledProcessError):
                driver.inspect()
            with patch.object(device, 'log'):
                refused = driver.native_install(new, payload)
            self.assertEqual(refused['code'], 'clean-handoff-refused')
            self.assertEqual(driver.status(new)['state'], 'unknown')
            deploy.assert_not_called()
            self.assertEqual(driver.ownership.status(), original)
            check.side_effect = None
            check.return_value = proof
            result = driver.native_install(new, payload)
            self.assertEqual(result['state'], 'complete', result)
            self.assertEqual(result['clean_predecessor'], identifier)
            deploy.assert_called_once_with(payload)
        self.assertFalse(present)

    def test_restored_native_restart_does_not_erase_new_routing(self):
        driver,identifier,root,updater,payload,calls,present,native_hash,proof=self.retained_native_fixture()
        with patch('deploy.command',return_value={'returnValue':True,'result':'restored','native_restored_sha256':native_hash}),patch.object(driver.device,'compositor_stock',return_value=proof):
            self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
            marker=root/'persistent-intent.json';marker.write_text('new routing')
            before=list(calls)
            driver.device.current_boot='22222222-2222-2222-2222-222222222222'
            with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
        self.assertEqual(result['state'],'recovery_required',result)
        self.assertEqual(marker.read_text(),'new routing')
        self.assertFalse(any(name.startswith('remove-') for name in calls[len(before):]))
        self.assertFalse(result.get('current',False))

    def test_native_restoration_does_not_admit_unrelated_or_changed_routing(self):
        for damage in ('unproven','wrong-hash','profile-backup','profile-live','opposite-backend','changed-selection'):
            with self.subTest(damage=damage):
                driver,identifier,root,updater,payload,calls,present,native_hash,proof=self.retained_native_fixture()
                if damage=='profile-backup':
                    driver.store.write('routing-backup-'+identifier,{'home-backend.json':(root/'home-backend.json').read_text(),'persistent-intent.json':'{}'})
                if damage=='profile-live':(root/'persistent-intent.json').write_text('{}')
                if damage=='opposite-backend':(root/'c1-keyfilter').mkdir()
                restored={'returnValue':True,'result':'restored','native_restored_sha256':native_hash}
                if damage=='unproven':restored.pop('native_restored_sha256')
                if damage=='wrong-hash':restored['native_restored_sha256']='f'*64
                def observe():
                    if damage=='changed-selection':(root/'home-backend.json').write_text('{}')
                    return proof
                with patch('deploy.command',return_value=restored),patch.object(driver.device,'compositor_stock',side_effect=lambda record:observe()),patch.object(driver.device,'log'):
                    result=driver.clean_remove(identifier)
                self.assertEqual(result['state'],'recovery_required',result)
                self.assertFalse(any(name.startswith('remove-') for name in calls))
                self.assertTrue((root/'state/ssap.json').exists())

    def test_pre_journal_compositor_failure_can_explicitly_remove_with_fresh_stock_proof(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        (root/'deploy.json').unlink()
        (payload/'root/runtime/c1_keyfilter.py').write_text('current verified support')
        proof={'mode':'stock-compositor','target':{'dev':45851,'ino':5647,'size':50684},'target_sha256':'a'*64}
        original=driver.device.rpc
        def unavailable(method,data):
            if method.endswith(('/getSystemSettings','/getProfiles')):
                raise RuntimeError('Unavailable Home setting')
            return original(method,data)
        driver.device.rpc=unavailable
        with patch.object(driver.device,'compositor_stock',return_value=proof,create=True) as observe:
            self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
            driver.device.current_boot='22222222-2222-2222-2222-222222222222'
            final=driver.clean_remove(identifier)
        self.assertEqual(final['stage'],'verified-clean',final)
        self.assertEqual(final['routes'],proof)
        self.assertFalse(final['routing_never_applied'])
        self.assertGreater(observe.call_count,1)
        self.assertFalse(present)

    def test_native_install_after_cleaning_a_failed_clean_predecessor_handoff(self):
        import json
        import subprocess
        import deploy
        import package_data
        from cytv.package import data_files
        from runtime import c1_keyfilter
        from test_c1_gate_bundle import load, static_arm

        driver, first, root, updater, payload, calls, present = self.fixture()
        device = driver.device
        self.assertEqual(driver.clean_remove(first)['stage'], 'restart-required')
        device.current_boot = '22222222-2222-2222-2222-222222222222'
        self.assertEqual(driver.clean_remove(first)['stage'], 'verified-clean')

        def preflight(candidate, options, product, *, compositor):
            self.assertFalse(product)
            self.assertTrue(compositor)
            device.payload = Path(candidate)
        device.preflight = preflight
        device.log = lambda error: None
        failed_id, fresh_id = 'e' * 32, 'f' * 32
        failed_upload = root.parent/'tmp'/('cytv-product-' + 'a' * 32)
        (failed_upload/'root').mkdir(parents=True, mode=0o700)
        (failed_upload/'root'/'release.json').write_text('{"fixture":"failed upload"}')
        with patch.object(device, 'native_deploy', side_effect=subprocess.CalledProcessError(1, 'fixture')):
            failed = driver.native_install(failed_id, failed_upload)
        self.assertEqual(failed['stage'], 'root-deploy', failed)
        self.assertEqual(failed['state'], 'recovery_required')
        self.assertEqual(failed['clean_predecessor'], first)
        old_plan = driver.store.read('component-fences-plan-' + first)
        self.assertEqual(old_plan['successor'], failed['lease'])
        self.assertFalse(driver.ownership.status()['terminal'])
        target = driver.removal_target('a'*32)
        self.assertEqual((target['target_operation'], target['target_lease']), (failed_id, failed['lease']))
        self.assertFalse(root.exists())
        self.assertFalse(updater.exists())
        self.assertFalse(present)
        device.previous_stages = (failed_upload,)
        device.payload = payload

        (payload/'root/runtime').mkdir(parents=True, exist_ok=True)
        (payload/'root/runtime/c1_keyfilter.py').touch()
        (payload/'root-updater').mkdir(exist_ok=True)
        (payload/'root-updater/bundle.json').write_text('{"files":{}}')
        proof = {'mode':'stock-compositor','target':{'dev':45851,'ino':5647,'size':50684},'target_sha256':'a'*64}
        rpc = device.rpc
        def profileless(method, data):
            if method.endswith(('/getSystemSettings', '/getProfiles')):
                raise RuntimeError('Unavailable Home setting')
            return rpc(method, data)
        device.rpc = profileless
        command = deploy.command.side_effect
        def current_command(args):
            if 'compositor_stock_report' in args[-1]:
                return {'returnValue': True, 'result': proof}
            return command(args)
        deploy.command.side_effect = current_command
        before = calls.count('remove-' + deploy.APP)
        clean = driver.clean_remove(target['target_operation'], expected_lease=target['target_lease'])
        if clean['stage'] == 'restart-required':
            device.current_boot = '33333333-3333-3333-3333-333333333333'
            clean = driver.clean_remove(failed_id)
        self.assertEqual(clean['stage'], 'verified-clean', clean)
        self.assertEqual(clean['routes'], proof)
        self.assertEqual(calls.count('remove-' + deploy.APP), before)
        self.assertFalse(any(failed_upload.iterdir()))
        old_request = driver.status(failed_id)

        # A fresh desktop preflight uses the ordinary coordinator without
        # the cleanup upload. Only its TV-specific Node observation is modeled.
        from install_device import LocalDevice
        inspection = LocalDevice()
        inspection.rpc = device.rpc
        inspection.apps = device.apps
        inspection.shared_cleanup = device.shared_cleanup
        reopened = Coordinator(inspection, Ownership(driver.store))

        def stock_readback(args, **kwargs):
            self.assertEqual(args[2:], ['stock-proof', failed_id, '-', '-1', '-1', '-1', '-', clean['removal']])
            return subprocess.CompletedProcess(args, 0, json.dumps({'routes': proof}).encode())
        with patch('install_device.subprocess.run', side_effect=stock_readback):
            self.assertTrue(reopened.inspect()['can_install'])
            with patch.object(inspection, 'apps', return_value={deploy.APP}):
                with self.assertRaisesRegex(ValueError, 'project_apps_remain'):
                    reopened.inspect()

        helper = root.parent/'guard'
        helper.write_bytes(static_arm())
        bundle = root.parent/'new-upload'/'root'
        bundle.parent.mkdir()
        load('build').build(bundle, experimental_c1_keyfilter=helper)
        installed = root.parent/'apps'
        admission = dict(model='OLED65C2AUA', firmware='04.40.90', webos='7.4.0',
                         target_sha256=proof['target_sha256'], target=dict(proof['target'], mtime_ns=1))
        provisions = []
        def prepare(state, digest, observed):
            return c1_keyfilter_prepare(state, digest, observed, uid=os.getuid())
        c1_keyfilter_prepare = c1_keyfilter.prepare
        def install_ipk(app, path, *, timeout, on_ready, on_accepted):
            self.assertEqual(app, deploy.APP)
            self.assertNotIn(app, present)
            on_ready()
            for name, data in data_files(Path(path).read_bytes()).items():
                target = installed/name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            present.add(app)
            return {'completed': True, 'event': {'id': app, 'statusValue': 30,
                    'details': {'packageId': app, 'client': 'com.webos.lunasend-99',
                                'ipkFile': '/var/lib/clean-your-tv-installer/cytv-root-install-fixture/package.ipk'}}}
        def provision(args):
            provisions.append(args[-1])
            return {'returnValue': True}
        read_verified = package_data.read_verified
        device.payload = bundle.parent
        def deploy_fresh(candidate):
            self.assertEqual(candidate, bundle.parent)
            self.assertFalse(root.exists())
            self.assertFalse(updater.exists())
            self.assertFalse(present)
            return deploy.install(bundle, run=provision, observe=install_ipk, experimental_c1_gate=True)
        with patch.multiple(deploy, STATE=root, INSTALLED=installed), \
             patch.object(deploy, 'experimental_admission', return_value=admission), \
             patch.object(deploy, 'install_launcher'), patch.object(deploy, 'python_command', return_value=sys.executable), \
             patch.object(c1_keyfilter, 'prepare', side_effect=prepare), \
             patch.object(c1_keyfilter, 'boot_identity', return_value=device.current_boot), \
             patch.object(c1_keyfilter, 'native', return_value={'backend':'c1-native-gate','selfcheck':True}), \
             patch.object(package_data, 'read_verified', side_effect=lambda path, **kwargs: read_verified(path, uid=os.getuid(), **kwargs)), \
             patch.object(device, 'native_deploy', side_effect=deploy_fresh) as install:
            fresh = driver.native_install(fresh_id, bundle.parent)
            self.assertEqual(fresh['state'], 'complete', fresh)
            self.assertEqual(fresh['clean_predecessor'], failed_id)
            self.assertNotEqual(fresh['lease'], failed['lease'])
            self.assertEqual(driver.store.read('component-fences-plan-' + first), old_plan)
            self.assertEqual(driver.store.read('component-fences-plan-' + failed_id)['successor'], fresh['lease'])
            self.assertEqual(driver.native_install(fresh_id, bundle.parent), fresh)
            self.assertEqual(driver.native_install(failed_id, bundle.parent), old_request)
            install.assert_called_once_with(bundle.parent)
        self.assertEqual(provisions, ['apply', 'refresh', 'finalize'])
        self.assertEqual(json.loads((root/'deploy.json').read_text())['stage'], 'installed-recovery-only')
        # Replay the next boot with the actual product request and deployed bundle.
        import package_identity
        callback = installed/'usr/palm/services'/(deploy.APP+'.service')/'boot-recover.sh'
        (root/'service').mkdir(mode=0o700)
        shutil.copyfile(callback, root/'service/boot-recover.sh')
        states = {deploy.APP: root, package_identity.UPDATER: updater, package_identity.SYSTEM: root.parent/'system'}
        package_identity.verify_standalone_boot(states, Path(driver.store.root), installed, uid=os.getuid())

    def test_only_first_profileless_home_readback_can_retire_an_orphan_filter(self):
        import deploy
        driver, identifier, root, _, payload, _, _ = self.profileless_fixture()
        (payload/'root/runtime/c1_keyfilter.py').touch()
        proof = {'mode':'stock-compositor','target':{'dev':1,'ino':2,'size':52},'target_sha256':'a'*64}
        original = deploy.command.side_effect
        attempts = []

        def command(args):
            if 'compositor_stock_report' not in args[-1]:
                return original(args)
            attempts.append('retire_orphan=True' in args[-1])
            return {'returnValue':True,'result':proof}

        with patch.object(deploy.command, 'side_effect', command):
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'restart-required')
            driver.device.current_boot = '22222222-2222-2222-2222-222222222222'
            self.assertEqual(driver.clean_remove(identifier)['stage'], 'verified-clean')
        self.assertEqual(attempts, [True, *([False] * (len(attempts) - 1))])
        self.assertGreater(len(attempts), 1)

    def test_compositor_retry_keeps_new_routing_evidence_before_cleanup(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        (root/'deploy.json').unlink()
        (payload/'root/runtime/c1_keyfilter.py').write_text('current verified support')
        proof={'mode':'stock-compositor','target':{'dev':45851,'ino':5647,'size':50684},'target_sha256':'a'*64}
        with patch.object(driver.device,'compositor_stock',return_value=proof,create=True):
            self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
            marker=root/'persistent-intent.json';marker.write_text('{}')
            driver.device.current_boot='22222222-2222-2222-2222-222222222222'
            with patch.object(driver.device,'log'):final=driver.clean_remove(identifier)
        self.assertEqual(final['state'],'recovery_required')
        self.assertEqual(marker.read_text(),'{}')

    def test_never_applied_restart_preserves_new_routing_marker_before_cleanup(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        marker=root/'persistent-intent.json';marker.write_text('{}')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        original=driver.device.rpc
        def unavailable(method,data):
            if method.endswith(('/getSystemSettings','/getProfiles')):raise RuntimeError('Home API unavailable')
            return original(method,data)
        driver.device.rpc=unavailable
        with patch.object(driver.device,'log'):result=driver.clean_remove(identifier)
        self.assertEqual(result['state'],'recovery_required')
        self.assertNotEqual(result['stage'],'verified-clean')
        self.assertEqual(marker.read_text(),'{}')

    def test_old_pre_activation_readback_upgrades_only_with_fresh_no_effect_proof(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture()
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        record=driver.store.read('clean-removal-'+identifier)
        record['routes']=['third.party.home']*3
        driver.store.write('clean-removal-'+identifier,record)
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        final=driver.clean_remove(identifier)
        self.assertEqual(final['stage'],'verified-clean',final)
        self.assertEqual(final['routes'],{'mode':'never-applied'})

    def test_never_applied_proof_rechecks_live_and_preserved_routing_evidence(self):
        import clean_removal
        for source in ('live','backup','phase','eligibility'):
            with self.subTest(source=source):
                driver,identifier,root,updater,payload,calls,present=self.fixture()
                self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
                record=driver.store.read('clean-removal-'+identifier)
                if source=='live':(root/'persistent-intent.json').write_text('{}')
                if source=='backup':driver.store.write('routing-backup-'+identifier,{'profile-trial.json':'{}'})
                if source=='phase':record['fenced_components']['deploy']['stage']='installed-recovery-only'
                if source=='eligibility':record['profileless_cleanup_eligible']=False
                with patch.object(driver.device,'rpc',side_effect=RuntimeError('Home API unavailable')):
                    with self.assertRaises(RuntimeError):clean_removal.routes(driver.device,record)

    def test_never_activated_partial_can_clean_when_profile_interface_unavailable(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture(missing_profiles=True)
        self.assertEqual(driver.clean_remove(identifier)['stage'],'restart-required')
        driver.device.current_boot='22222222-2222-2222-2222-222222222222'
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'verified-clean',result)
        self.assertEqual(result['routes'],{'mode':'never-applied'})
        self.assertTrue(result['routing_never_applied'])
        self.assertFalse(any('setSystem' in name or 'setProfiles' in name for name in calls))

    def test_possible_old_activation_cannot_claim_missing_profile_interface_is_clean(self):
        driver,identifier,root,updater,payload,calls,present=self.fixture(missing_profiles=True)
        Store(root,uid=os.getuid()).write('deploy',{'version':1,'app':'com.cleanyourtv.root.preview','stage':'installed-recovery-only'})
        result=driver.clean_remove(identifier)
        self.assertEqual(result['stage'],'original-writers-fenced')
        self.assertFalse(result['routing_never_applied'])
        self.assertTrue((root/'state/ssap.json').exists())
        self.assertFalse(any(name.startswith('remove-') for name in calls))


class ActivityInventoryCompatibility(unittest.TestCase):
    def test_missing_or_timed_out_list_uses_checked_get_activity_info(self):
        import clean_removal
        from unittest.mock import Mock
        for reason in ('timeout','service-missing','method-missing','negative-reply'):
            with self.subTest(reason=reason):
                error=TimeoutError('private') if reason=='timeout' else RuntimeError('private')
                error.luna={'call':'activities-list','reason':reason}
                rows=[{'name':'foreign','callback':{'method':'luna://foreign/keep'}}]
                device=Mock();device.rpc.side_effect=[error,{'returnValue':True,'activities':rows}]
                self.assertEqual(clean_removal.activities(device),rows)
                self.assertEqual([c.args[0] for c in device.rpc.call_args_list],
                    ['com.palm.activitymanager/list','com.palm.activitymanager/getActivityInfo'])

    def test_malformed_or_unsafe_inventory_does_not_get_another_chance(self):
        import clean_removal
        from unittest.mock import Mock
        for reply in ({'returnValue':True}, {'returnValue':True,'activities':{}},
                      {'returnValue':True,'activities':[None]},
                      {'returnValue':True,'activities':[{'callback':None}]},
                      {'returnValue':False,'activities':[]}):
            device=Mock();device.rpc.return_value=reply
            with self.subTest(reply=reply),self.assertRaises(ValueError):clean_removal.activities(device)
            self.assertEqual(device.rpc.call_count,1)
        for reason in ('permission-denied','oversized-reply','malformed-reply','client-start-failed'):
            device=Mock();error=RuntimeError('private');error.luna={'reason':reason}
            device.rpc.side_effect=error
            with self.subTest(reason=reason),self.assertRaises(RuntimeError):clean_removal.activities(device)
            self.assertEqual(device.rpc.call_count,1)


if __name__ == '__main__': unittest.main()
