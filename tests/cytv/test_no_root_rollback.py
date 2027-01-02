"""Rejected No-root migrations, using the real detached observer and disk journal."""
import base64
import json
import os
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import no_root_observer as observer, no_root_migration as migration, no_root_rollback as rollback
from cytv import package, package_identity as ids
from cytv.errors import UserError
from cytv.single_tile_maintenance import digests
from tests.cytv.test_no_root_migration import archive
from tests.cytv.test_no_root_observer import Harness, PROCESS_TMP


def old_home():
    raw = archive(ids.HOME, '1.29.0')
    return {'version':'1.29.0', 'archive':base64.b64encode(raw).decode(), 'files':digests(raw)}


class Verification(unittest.TestCase):
    def test_control_scripts_and_changed_archive_cannot_be_submitted(self):
        old = old_home()
        m = {'prior':{ids.HOME:old}}
        parts = package.read_ar(rollback.archive(m))
        parts['control.tar.gz'] = package.tgz({'control':b'Package: click.cytv.home','postinst':b'fixture'})
        old['archive'] = base64.b64encode(package.ar(parts)).decode()
        with self.assertRaises(UserError):
            rollback.archive(m)
        old.update(old_home())
        old['files'].clear()
        with self.assertRaises(UserError):
            rollback.archive(m)

    def test_identical_tar_with_another_gzip_encoder_is_supported(self):
        import gzip
        old = old_home()
        m = {'prior':{ids.HOME:old}}
        parts = package.read_ar(rollback.archive(m))
        for key in ('control.tar.gz','data.tar.gz'):
            parts[key] = gzip.compress(gzip.decompress(parts[key]),compresslevel=1,mtime=0)
        raw = package.ar(parts)
        old['archive'] = base64.b64encode(raw).decode()
        self.assertEqual(rollback.archive(m),raw)

    def test_new_stop_must_not_be_replaced(self):
        i=Mock(profile={'edition':'no-root'})
        i.helper_state.return_value='running'
        with self.assertRaises(UserError):
            rollback.verify_state(i,dict(plan={},migration={}),2,[])
        i.remote.luna.assert_not_called()


@unittest.skipIf(os.name=='nt','Observer requires POSIX filesystem and pipes')
class Compensation(unittest.TestCase):
    def setUp(self):
        self.h=h=Harness(self.enterContext(tempfile.TemporaryDirectory(dir=PROCESS_TMP)))
        m=dict(prior={ids.HOME:old_home()},mutable='b'*64,snapshot={'home':{},'browser':{}})
        artifacts={name:name.encode() for name in observer.MIGRATION_FILES}
        versions=dict.fromkeys(migration.TRIPLE,'2.0.0')
        h.plan=observer.make_plan('a'*32,'b'*32,'install',artifacts,versions,public_root=h.config['public_root'],
            maintenance=observer.MIGRATION_FILES,migration_sha256=migration.sha(observer.canonical(m).encode()),
            rollback=rollback.descriptor(m))
        h.source=observer._source_for_plan(h.plan,False)
        self.value=dict(plan=h.plan,migration=m,artifacts={name:base64.b64encode(raw).decode()
                                                         for name,raw in artifacts.items()})
        self.i=i=Mock(profile={'edition':'no-root'})
        i.helper_state.return_value="stopped"
        i.read_eim.return_value=False
        i.remote.run.side_effect=self.run_observer
        i.store.pending.return_value={'observer_operation':h.plan['operation'],'capsule_sha256':'c'*64}
        i.store.checkpoint.side_effect=lambda profile,**updates:i.store.pending.return_value.update(updates)
        self.verify=self.enterContext(patch.object(rollback,'verify_state'))
        self.mutable=self.enterContext(patch.object(migration,'mutable',return_value=m['mutable']))
        self.profile=self.enterContext(patch.object(rollback,'restore_profile'))
        i.store.recovery.return_value=h.root/'archive.json'
        h.call('prepare')
        observer.stage_remaining(i,self.value)
        self.assertEqual((h.root/'public'/('cytv-'+'a'*32)/'prior-home.ipk').read_bytes(),rollback.archive(m))

    def run_observer(self,command,**kwargs):
        program,raw=shlex.split(command)[-2:]
        request=dict(json.loads(raw),**self.h.config)
        return subprocess.check_output([self.h.runtime,'-e',program,json.dumps(request)],
                                       input=kwargs.get('data'),timeout=kwargs['timeout']).decode()

    def fail_slot(self,index,reply=None):
        h=self.h
        for i in range(index):
            h.call('start',i)
            self.assertEqual(h.wait(i)['terminal'],'success')
            h.call('readback',i)
        path=h.root/'reply'
        path.write_text(json.dumps(reply or {'returnValue':False,'details':{'state':'failed'}}))
        h.call('start',index)
        self.assertEqual(h.wait(index)['terminal'],'failure')
        path.unlink()

    def resume(self):
        with patch.object(observer,'capsule',return_value=self.value):
            return observer.continue_operation(self.i,self.i.store.pending.return_value)

    def requests(self):
        return (self.h.root/'requests').read_text().splitlines()

    def test_rejected_helper_restores_original_home_and_removes_overlay(self):
        self.assertIn('predecessor-unverified',self.h.call('start',3,ok=False))
        self.fail_slot(2)
        self.assertIn('predecessor-unverified',self.h.call('start',4,ok=False))
        result=self.resume()
        self.assertEqual(result['rolled_back'],'no-root')
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME,ids.HELPER,ids.HOME,ids.HOME_OVERLAY])
        self.profile.assert_called_once_with(self.i,self.value,changed=True)
        self.assertEqual([call.args[1] for call in self.mutable.call_args_list],['ensure','ensure','restore','retire'])
        archived=json.loads((self.h.root/'archive.json').read_text())
        self.assertTrue(archived['rolled_back'])
        self.assertEqual([s['readback'] for s in archived['observer']['reverse']],['matches','matches'])
        self.assertFalse((self.h.root/'public'/('cytv-'+'a'*32)).exists())

    def test_old_home_remains_on_rejected_home(self):
        self.fail_slot(1)
        self.assertIn('predecessor-unverified',self.h.call('start',3,ok=False))
        self.assertEqual(self.resume()['rolled_back'],'no-root')
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME,ids.HOME_OVERLAY])
        self.profile.assert_called_once_with(self.i,self.value,changed=False)

    def test_no_reverse_requests_if_overlay_rejected(self):
        self.fail_slot(0)
        self.assertEqual(self.resume()['rolled_back'],'no-root')
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY])

    def test_malformed_reply_does_not_authorize_rollback(self):
        self.fail_slot(1,{'returnValue':True,'details':[]})
        with self.assertRaises(UserError):
            self.resume()
        self.assertIn('terminal-unverified',self.h.call('start',4,ok=False))
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME])
        self.i.store.finish.assert_not_called()

    def test_progress_with_zero_code_cannot_trigger_downgrade(self):
        self.fail_slot(2, {'returnValue':True, 'errorCode':0, 'details':{'state':'installing'}})
        with self.assertRaises(UserError):
            self.resume()
        self.assertIn('terminal-unverified', self.h.call('start',3,ok=False))
        self.assertEqual(self.requests(), [ids.HOME_OVERLAY,ids.HOME,ids.HELPER])
        self.i.store.finish.assert_not_called()

    def test_conflicting_success_and_error_cannot_remove_overlay(self):
        self.fail_slot(1, {'returnValue':False, 'details':{'state':'installed','errorCode':-1}})
        with self.assertRaises(UserError):
            self.resume()
        self.assertIn('terminal-unverified', self.h.call('start',4,ok=False))
        self.assertEqual(self.requests(), [ids.HOME_OVERLAY,ids.HOME])

    def test_changed_ownership_blocks_before_reverse_request(self):
        self.fail_slot(2)
        self.verify.side_effect=UserError('owner changed')
        with self.assertRaises(UserError):
            self.resume()
        self.assertEqual(len(self.requests()),3)
        self.i.store.finish.assert_not_called()

    def test_interrupted_readback_continues_without_replay(self):
        self.fail_slot(2)
        self.verify.side_effect=[None,UserError('interrupted')]
        with self.assertRaises(UserError):
            self.resume()
        self.assertEqual(len(self.requests()),4)
        self.verify.side_effect=None
        self.assertEqual(self.resume()['rolled_back'],'no-root')
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME,ids.HELPER,ids.HOME,ids.HOME_OVERLAY])

    def test_downgrade_refusal_or_unobserved_reply_never_retried(self):
        self.fail_slot(2)
        (self.h.root/'reply').write_text('{"returnValue":false,"errorCode":3}')
        for _ in range(2):
            with self.assertRaises(UserError):
                self.resume()
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME,ids.HELPER,ids.HOME])
        self.profile.assert_not_called()
        self.i.store.finish.assert_not_called()

    def test_successful_forward_cannot_start_a_downgrade(self):
        for i in range(3):
            self.h.call('start',i)
            self.assertEqual(self.h.wait(i)['terminal'],'success')
            self.h.call('readback',i)
        self.assertIn('terminal-unverified',self.h.call('start',3,ok=False))
        self.h.call('configured')
        self.h.call('release')
        self.h.call('retire')
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME,ids.HELPER])

    def test_missing_reverse_terminal_cannot_advance_or_replay(self):
        self.fail_slot(1)
        (self.h.root/'reply').write_text('{"returnValue":true,"details":{"state":"installing"}}')
        for _ in range(2):
            with self.assertRaises(UserError):
                self.resume()
        self.assertEqual(self.requests(),[ids.HOME_OVERLAY,ids.HOME,ids.HOME_OVERLAY])
        self.assertEqual(self.h.call('status')['reverse'][1]['terminal'],'none')
        self.i.store.finish.assert_not_called()


class DataRecovery(unittest.TestCase):
    def test_profile_restore_targets_original_then_verifies_after_reopen(self):
        i=Mock(profile={'edition':'no-root'})
        i.store.pending.return_value={'observer_operation':'a'*32}
        i.store.checkpoint.side_effect=lambda profile,**updates:i.store.pending.return_value.update(updates)
        snapshot={'home':{'settings':{'tvhome.language':'ru'}},'browser':{}}
        value=dict(migration=dict(snapshot=snapshot,prior={ids.HOME:old_home()}),plan=dict(operation='a'*32))
        with patch.object(migration,'home') as home, patch.object(migration,'profile_api') as api:
            api.side_effect=[UserError('lost acknowledgement'),snapshot]
            with self.assertRaises(UserError):
                rollback.restore_profile(i,value,changed=True)
            rollback.restore_profile(i,value,changed=True)
            self.assertEqual([c.args[1] for c in api.call_args_list],['restore','verify'])
            self.assertTrue(all(c.args[2]=='1.29.0' and c.kwargs['original'] for c in api.call_args_list))
            self.assertEqual([c.args[1] for c in home.call_args_list],[True,False,True,False])

    def test_exact_owned_overlay_and_unchanged_helper_are_required(self):
        i=Mock(profile={'edition':'no-root'})
        i.helper_state.return_value='stopped'
        i.read_eim.return_value=False
        i.installed_apps.return_value=[{'id':a} for a in migration.TRIPLE]
        value=dict(migration=dict(prior={}),plan=dict(slots=[dict(version='2.0.0')]*3),
                   expected={'/apps/'+ids.HOME_OVERLAY+'/main':'digest'})
        reverse=[dict(terminal='success'),dict(terminal='none')]
        with patch.object(migration,'verify_original') as prior, patch.object(observer,'readback') as read, \
                patch.object(migration,'verify_tree') as tree, \
                patch('cytv.single_tile_setup.app_metadata',return_value={'version':'2.0.0'}) as metadata:
            rollback.verify_state(i,value,2,reverse)
            prior.assert_called_once_with(i,{},migration.PAIR,catalog=i.installed_apps.return_value)
            read.assert_called_once_with(i,value,0)
            tree.assert_called_once_with(i,ids.HOME_OVERLAY,list(value['expected']))
            metadata.return_value={'version':'2.0.1'}
            with self.assertRaises(UserError):
                rollback.verify_state(i,value,2,reverse)
            i.installed_apps.return_value.append({'id':ids.ROOT_HOME})
            with self.assertRaises(UserError):
                rollback.verify_state(i,value,2,reverse)
