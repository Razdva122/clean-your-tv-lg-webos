from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
import update_guard as guard


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.uid=os.getuid();self.tx='a'*32
        self.intent=dict(version=1,generation=3,phase='active',enabled=True,boot='boot:1',token='old')
        self.saves=[];self.enables=0;self.restores=0
        for name,fn in [('_intent',lambda:dict(self.intent)),('_boot',lambda:'boot:1'),
                        ('_failsafe',lambda:False),('_restore',self.restore),('_enable',self.enable)]:
            p=patch.object(guard,name,fn,create=True);p.start();self.addCleanup(p.stop)
        guard.reserve(self.tx,self.root,self.uid)

    def restore(self, *, cancel_rearm=True):
        self.restores+=1;self.intent.update(phase='disabled',enabled=False)
        return 'restored'

    def enable(self):
        self.enables+=1;self.intent.update(generation=4,phase='active',enabled=True,token='new')
        return {'intent':dict(self.intent),'persistent':True}

    def suspend(self):return guard.suspend(self.tx,self.root,self.uid)
    def finish(self):return guard.finish(self.tx,self.root,self.uid)

    def test_chooser_suspend_never_withdraws_or_reselects_the_startup_input(self):
        with patch.object(guard, '_intent', return_value=None):
            for _ in range(2):
                self.assertEqual(guard.suspend(self.tx, self.root, self.uid, preserve_card_input=True), 'absent')
            self.assertEqual(self.finish(), {'status': 'skipped'})
            self.assertEqual((self.restores, self.enables), (0, 0))

    def test_preserving_chooser_input_requires_no_native_intent(self):
        with self.assertRaisesRegex(ValueError, 'Native Home intent'):
            guard.suspend(self.tx, self.root, self.uid, preserve_card_input=True)
        self.assertEqual((self.restores, self.enables), (0, 0))

    def test_active_resumes_once_and_finish_receipt_survives_restart(self):
        self.assertEqual(self.suspend(),'restored')
        self.assertFalse(self.intent['enabled'])
        self.assertEqual(self.finish(),{'status':'restored'})
        self.assertTrue(self.intent['enabled']);self.assertEqual(self.enables,1)
        self.assertEqual(self.finish(),{'status':'restored'});self.assertEqual(self.enables,1)
        with guard.control(self.root,self.uid):pass

    def boot_cli(self):
        import importlib.util
        import intent_runtime
        source=Path(__file__).resolve().parents[1]/'runtime/cli.py'
        spec=importlib.util.spec_from_file_location('home_resume_boot_cli',source)
        cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
        for target,name,value in ((cli.d,'STATE',self.root),(cli.d,'EXPECTED_UID',self.uid),
                                  (cli.os,'geteuid',lambda:0),(cli,'inhibit',lambda root:None),
                                  (intent_runtime,'restore',self.restore)):
            self.enterContext(patch.object(target,name,value))
        return cli

    def assert_boot_preserves_resume(self,pending=False):
        cli=self.boot_cli();self.suspend()
        original=(self.root/'update-home-resume.json').read_bytes()
        if pending:
            # The update reservation can appear after boot's first path check.
            exists=os.path.lexists
            checked=[]
            def before_reservation(path):
                if path==self.root/'update-block.json' and not checked:
                    checked.append(True);return False
                return exists(path)
            self.enterContext(patch.object(cli.os.path,'lexists',before_reservation))
            self.enterContext(patch.object(guard,'control',side_effect=guard.ProductPending('update started')))
        self.assertEqual(cli.main('boot'),'restored')
        self.assertEqual(cli.main('boot'),'restored')
        self.assertFalse((self.root/'update-home-cancel.json').exists())
        self.assertEqual((self.root/'update-home-resume.json').read_bytes(),original)
        self.assertFalse(self.intent['enabled'])
        self.assertEqual(self.finish(),{'status':'restored'})
        self.assertTrue(self.intent['enabled']);self.assertEqual(self.enables,1)
        self.assertEqual(self.finish(),{'status':'restored'});self.assertEqual(self.enables,1)

    def pending_boot(self, reserved=True, healthy=True, owner='system-update'):
        import persistent_health
        cli=self.boot_cli()
        # Keep the coordinator and runtime inside a private per-test directory.
        parent=self.root
        self.root=parent/'root'
        self.root.mkdir(mode=0o700)
        cli.d.STATE=self.root
        state=parent/'clean-your-tv-installation'
        state.mkdir(mode=0o700)
        (state/'operation.json').write_text(json.dumps(dict(schema=1,id='c'*32,owner=owner,
            stage='suspending',terminal=False,journal='transaction.json')))
        system=parent/'clean-your-tv-system-updater'
        system.mkdir(mode=0o700)
        (system/'transaction.json').write_text(json.dumps(dict(id=self.tx,phase='suspending',edition='root')))
        if reserved:guard.reserve(self.tx,self.root,self.uid)
        self.enterContext(patch.object(cli.d,'safe_json',return_value={'transaction':'live'}))
        self.enterContext(patch.object(cli.d,'active_guardian',return_value=healthy))
        self.enterContext(patch.object(persistent_health,'authorized',return_value=True))
        return cli

    def test_boot_before_reservation_retains_active_choice(self):
        cli=self.pending_boot(reserved=False)
        self.assertEqual(cli.main('boot'),'guarded-intent-trial')
        guard.reserve(self.tx,self.root,self.uid)
        self.suspend()
        self.assertTrue(guard.ticket(self.root,self.uid)['desired'])
        self.assertEqual(self.finish(),{'status':'restored'})

    def test_boot_after_reservation_still_allows_off(self):
        cli=self.pending_boot()
        self.assertEqual(cli.main('boot'),'guarded-intent-trial')
        self.assertEqual(self.restores,0)
        cli.main('restore')
        self.suspend()
        self.assertEqual(self.finish(),{'status':'cancelled'})

    def test_repeated_boot_through_engine_handoff_and_rollback(self):
        cli=self.pending_boot(reserved=False)
        path=self.root.parent/'clean-your-tv-installation'/'operation.json'
        operation=json.loads(path.read_text())
        for owner,stages in [('system-engine',['reserving-'+'a'*64,'preparing','activating','migrating','handoff']),
                             ('system-update',['preparing','downloading','backed-up','suspending','reserved','rolling-back'])]:
            for stage in stages:
                with self.subTest(stage=stage):
                    path.write_text(json.dumps(dict(operation,owner=owner,stage=stage)))
                    self.assertEqual(cli.main('boot'),'guarded-intent-trial')
        self.assertEqual(self.restores,0)
        self.assertTrue(self.intent['enabled'])

    def bootstrap_boot(self, healthy=True):
        cli=self.pending_boot(reserved=False, healthy=healthy)
        state=self.root.parent/'clean-your-tv-installation'
        system=self.root.parent/'clean-your-tv-system-updater'
        (system/'transaction.json').unlink()
        (system/'bootstrap.json').write_text(json.dumps(dict(phase='provisioning')))
        path=state/'operation.json'
        operation=dict(schema=1,id='c'*32,owner='system-bootstrap',stage='reserved',
                       terminal=False,journal='bootstrap.json')
        path.write_text(json.dumps(operation))
        return cli,path,operation

    def test_repeated_boot_during_system_registration_preserves_live_home(self):
        cli,path,_=self.bootstrap_boot()
        with self.bootstrap_lock(path):
            for _ in range(2):
                self.assertEqual(cli.main('boot'),'guarded-intent-trial')
            self.assertTrue(self.intent['enabled'])
            self.assertEqual((self.restores,self.enables),(0,0))
            cli.main('restore')
            self.assertFalse(self.intent['enabled'])
            self.assertEqual(self.enables,0)

    def bootstrap_lock(self,path):
        import fcntl
        lock=(path.parent/'ownership.lock').open('w')
        self.addCleanup(lock.close)
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return lock

    def test_bootstrap_does_not_authorize_an_inactive_intent(self):
        import persistent_health
        cli,path,_=self.bootstrap_boot()
        with self.bootstrap_lock(path),patch.object(persistent_health,'authorized',return_value=False):
            self.assertEqual(cli.main('boot'),'restored')
            self.assertEqual(self.enables,0)

    def test_abandoned_system_registration_still_recovers(self):
        cli,_,_=self.bootstrap_boot()
        self.assertEqual(cli.main('boot'),'restored')

    def test_system_registration_requires_healthy_guardian(self):
        cli,path,_=self.bootstrap_boot(healthy=False)
        with self.bootstrap_lock(path):
            self.assertEqual(cli.main('boot'),'restored')

    def test_system_registration_rejects_mismatched_evidence(self):
        cli,path,operation=self.bootstrap_boot()
        with self.bootstrap_lock(path):
            for change in (dict(stage='installing'),dict(journal='transaction.json'),
                           dict(terminal=True),dict(owner='remove'),dict(extra=True)):
                with self.subTest(change=change):
                    path.write_text(json.dumps(dict(operation,**change)))
                    self.assertEqual(cli.main('boot'),'restored')
            path.write_text(json.dumps(operation))
            guard.reserve(self.tx,self.root,self.uid)
            self.assertEqual(cli.main('boot'),'restored')

    def test_stale_guardian_during_update_recovers(self):
        self.assertEqual(self.pending_boot(healthy=False).main('boot'),'restored')
        self.assertFalse(self.intent['enabled'])

    def test_other_product_owner_does_not_defer_recovery(self):
        self.assertEqual(self.pending_boot(reserved=False,owner='remove').main('boot'),'restored')

    def test_automatic_boot_during_update_preserves_home_resume(self):
        self.assert_boot_preserves_resume()

    def test_automatic_boot_after_product_race_preserves_home_resume(self):
        self.assert_boot_preserves_resume(pending=True)

    def test_automatic_boot_cannot_clear_explicit_cancellation(self):
        cli=self.boot_cli();self.suspend();guard.cancel(self.root,self.uid)
        original=(self.root/'update-home-cancel.json').read_bytes()
        self.assertEqual(cli.main('boot'),'restored')
        self.assertEqual((self.root/'update-home-cancel.json').read_bytes(),original)
        self.assertEqual(self.finish(),{'status':'cancelled'});self.assertEqual(self.enables,0)

    def test_delayed_published_cli_boot_cancels_forward_ticket_and_new_runtime_cannot_erase_it(self):
        # Old callback already loaded before infrastructure replacement. Both
        # historical boot fallbacks use explicit restore. This reproduces a
        # causal mechanism, not a claim that this caller ran on the reported TV.
        from types import SimpleNamespace
        for pending in (False,True):
            with self.subTest(product_race=pending):
                self.tx=('b' if pending else 'a')*32
                guard.reserve(self.tx,self.root,self.uid);self.intent.update(phase='active',enabled=True)
                self.suspend()
                source=Path(__file__).with_name('fixtures')/'legacy-home-cli-v1.5.2.py.txt'
                namespace=dict(os=os,d=SimpleNamespace(STATE=self.root,EXPECTED_UID=self.uid),inhibit=lambda root:None)
                exec(compile(source.read_text(),str(source),'exec'),namespace)
                cli=self.boot_cli()
                with patch.object(guard,'control',side_effect=guard.ProductPending('replacement in progress')):
                    if pending:
                        exists=os.path.lexists
                        with patch.object(os.path,'lexists',side_effect=lambda path:False if path==self.root/'update-block.json' else exists(path)):
                            self.assertEqual(namespace['main']('boot'),'restored')
                    else:self.assertEqual(namespace['main']('boot'),'restored')
                cancellation=(self.root/'update-home-cancel.json').read_bytes()
                self.assertEqual(cli.main('boot'),'restored')
                self.assertEqual((self.root/'update-home-cancel.json').read_bytes(),cancellation)
                self.assertEqual(self.finish(),{'status':'cancelled'});self.assertEqual(self.enables,0)

    def test_legacy_boot_and_explicit_off_have_identical_cancellation_evidence(self):
        # Characterize the evidence boundary, not the reported TV caller. A new
        # guard cannot discard this legacy receipt without also discarding Off.
        from types import SimpleNamespace
        source=Path(__file__).with_name('fixtures')/'legacy-home-cli-v1.5.2.py.txt'
        namespace=dict(os=os,d=SimpleNamespace(STATE=self.root,EXPECTED_UID=self.uid),inhibit=lambda root:None)
        exec(compile(source.read_text(),str(source),'exec'),namespace)
        self.boot_cli()
        evidence=[]
        for mode in ('boot','restore'):
            with self.subTest(mode=mode):
                guard.reserve(self.tx,self.root,self.uid)
                self.intent.update(generation=3,phase='active',enabled=True,token='old')
                with patch.object(guard.uuid,'uuid4',return_value=SimpleNamespace(hex='f'*32)):
                    self.suspend()
                before=(self.root/'update-home-resume.json').read_bytes()
                self.assertEqual(namespace['main'](mode),'restored')
                self.assertEqual((self.root/'update-home-resume.json').read_bytes(),before)
                evidence.append((before,(self.root/'update-home-cancel.json').read_bytes(),dict(self.intent)))
                self.assertEqual(self.finish(),{'status':'cancelled'})
                self.assertEqual(self.enables,0)
        self.assertEqual(evidence[0],evidence[1])

    def test_disabled_intent_is_not_enabled(self):
        self.intent.update(enabled=False,phase='disabled')
        self.suspend();self.assertEqual(self.finish(),{'status':'skipped'});self.assertEqual(self.enables,0)

    def test_explicit_off_between_reserve_and_suspend_cancels_resume(self):
        guard.cancel(self.root,self.uid)
        self.suspend()
        self.assertEqual(self.finish(),{'status':'cancelled'});self.assertEqual(self.enables,0)

    def test_cancel_while_disabled_wins(self):
        self.suspend();guard.cancel(self.root,self.uid)
        self.assertEqual(self.finish(),{'status':'cancelled'});self.assertEqual(self.enables,0)

    def test_cancel_during_activation_restores_again(self):
        self.suspend();old=self.enable
        def activate():
            result=old();guard.cancel(self.root,self.uid);return result
        with patch.object(guard,'_enable',activate):self.assertEqual(self.finish(),{'status':'cancelled'})
        self.assertFalse(self.intent['enabled']);self.assertEqual(self.restores,2)

    def test_changed_boot_failsafe_or_intent_skips(self):
        for scenario in ('boot','failsafe','intent'):
            with self.subTest(scenario=scenario):
                # Fresh transaction per subcase; completed receipts are never replayed.
                self.tx={'boot':'b','failsafe':'c','intent':'d'}[scenario]*32
                guard.release('a'*32,self.root,self.uid)
                guard.reserve(self.tx,self.root,self.uid)
                self.intent.update(generation=3,phase='active',enabled=True,token='old');self.suspend()
                if scenario=='intent':self.intent['token']='changed'
                with patch.object(guard,'_boot',lambda:'other' if scenario=='boot' else 'boot:1'),patch.object(guard,'_failsafe',lambda:scenario=='failsafe'):
                    self.assertEqual(self.finish(),{'status':'skipped'})
        self.assertEqual(self.enables,0)

    def test_wrong_transaction_cannot_suspend_finish_or_abort(self):
        self.suspend()
        for fn in (guard.suspend,guard.finish,guard.abort):
            with self.assertRaises(ValueError):fn('b'*32,self.root,self.uid)
        self.assertTrue((self.root/'update-block.json').exists());self.assertEqual(self.enables,0)

    def test_suspend_captures_and_disables_before_rollback_anchor_retargets_authority(self):
        observed=[]
        def anchor(*args):
            t=guard.ticket(self.root,self.uid)
            self.assertIsNotNone(t,'rollback authority cannot change before intent capture')
            self.assertTrue(t['desired']);self.assertEqual(t['before']['phase'],'active')
            self.assertFalse(self.intent['enabled'],'restore routing before retargeting package authority')
            observed.append(True)
        with patch.object(guard,'stage_system_rollback_anchor',anchor):self.suspend()
        self.assertEqual(observed,[True]);self.assertEqual(self.finish(),{'status':'restored'})

    def test_interrupted_anchor_never_replays_active_preference(self):
        with patch.object(guard,'stage_system_rollback_anchor',side_effect=KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):self.suspend()
        self.assertFalse(self.intent['enabled']);self.assertIsNone(guard.ticket(self.root,self.uid)['suspended'])
        self.suspend();self.assertEqual(self.finish(),{'status':'skipped'});self.assertEqual(self.enables,0)

    def test_off_during_anchor_remains_authoritative(self):
        with patch.object(guard,'stage_system_rollback_anchor',side_effect=lambda *args:guard.cancel(self.root,self.uid)):
            self.suspend()
        self.assertEqual(self.finish(),{'status':'cancelled'});self.assertEqual(self.enables,0)

    def test_suspend_retry_keeps_original_intent(self):
        self.suspend();self.suspend();self.finish();self.assertEqual(self.enables,1)

    def test_interrupted_suspend_never_resumes(self):
        with patch.object(guard,'_restore',side_effect=RuntimeError('interrupted')):
            with self.assertRaises(RuntimeError):self.suspend()
        self.suspend();self.assertEqual(self.finish(),{'status':'skipped'});self.assertEqual(self.enables,0)

    def test_finish_after_interrupted_suspend_recovers_off_without_enabling(self):
        with patch.object(guard,'_restore',side_effect=KeyboardInterrupt()):
            with self.assertRaises(KeyboardInterrupt):self.suspend()
        self.assertTrue(self.intent['enabled'])
        self.assertEqual(self.finish(),{'status':'skipped'})
        self.assertFalse(self.intent['enabled']);self.assertEqual(self.enables,0)

    def test_interrupted_activation_never_replays_and_restores(self):
        self.suspend()
        def crash():self.enables+=1;raise KeyboardInterrupt()
        with patch.object(guard,'_enable',crash):
            with self.assertRaises(KeyboardInterrupt):self.finish()
        self.assertEqual(self.finish(),{'status':'skipped'});self.assertEqual(self.enables,1)
        self.assertFalse(self.intent['enabled'])

    def test_failed_activation_restores_and_releases(self):
        self.suspend()
        with patch.object(guard,'_enable',side_effect=ValueError('input unavailable')):
            self.assertEqual(self.finish(),{'status':'failed','error':'input unavailable'})
        self.assertFalse(self.intent['enabled'])
        with guard.control(self.root,self.uid):pass

    def test_failed_restore_retains_reservation_and_blocks_enable(self):
        self.suspend()
        with patch.object(guard,'_enable',side_effect=ValueError('not ready')),patch.object(guard,'_restore',side_effect=ValueError('route unresolved')):
            with self.assertRaisesRegex(ValueError,'route unresolved'):self.finish()
        self.assertTrue((self.root/'update-block.json').exists())
        with self.assertRaises(RuntimeError):
            with guard.control(self.root,self.uid):pass

    def test_abort_and_legacy_release_never_enable(self):
        self.assertEqual(guard.finish(self.tx,self.root,self.uid),{'status':'unchanged'})
        self.assertEqual(guard.finish(self.tx,self.root,self.uid),{'status':'unchanged'})
        guard.reserve(self.tx,self.root,self.uid);self.suspend()
        self.assertEqual(guard.abort(self.tx,self.root,self.uid),{'status':'skipped'})
        self.assertEqual(self.finish(),{'status':'skipped'});self.assertEqual(self.enables,0)

    def test_cancel_does_not_take_update_lock(self):
        self.suspend()
        with guard.locked(self.root,self.uid):guard.cancel(self.root,self.uid)
        self.assertEqual(self.finish(),{'status':'cancelled'})

    def test_old_observer_cannot_cancel_another_intent(self):
        self.suspend()
        guard.cancel(self.root,self.uid,dict(self.intent,generation=2,token='stale'))
        self.assertEqual(self.finish(),{'status':'restored'})
    def test_fresh_reservation_same_transaction_starts_new_cycle(self):
        self.suspend();guard.cancel(self.root,self.uid);self.assertEqual(self.finish(),{'status':'cancelled'})
        self.intent.update(phase='active',enabled=True)
        guard.reserve(self.tx,self.root,self.uid);self.suspend()
        self.assertEqual(self.finish(),{'status':'restored'});self.assertEqual(self.enables,1)

    def test_repeated_reservation_does_not_clear_cancellation(self):
        self.suspend();guard.cancel(self.root,self.uid);guard.reserve(self.tx,self.root,self.uid)
        self.assertEqual(self.finish(),{'status':'cancelled'})

    def test_escape_during_new_activation_matches_live_ticket(self):
        self.suspend();old=self.enable
        def activate():
            result=old();guard.cancel(self.root,self.uid,dict(self.intent));return result
        with patch.object(guard,'_enable',activate):self.assertEqual(self.finish(),{'status':'cancelled'})

    def test_unreserved_abort_and_finish_are_unchanged_without_writes(self):
        guard.release(self.tx,self.root,self.uid)
        for fn in (guard.finish,guard.abort):
            self.assertEqual(fn(self.tx,self.root,self.uid),{'status':'unchanged'})
        self.assertFalse((self.root/'update-home-resume.json').exists())

    def test_old_receipt_without_reservation_does_not_block_new_abort(self):
        self.suspend();self.finish()
        before=(self.root/'update-home-resume.json').read_bytes()
        self.assertEqual(guard.abort('b'*32,self.root,self.uid),{'status':'unchanged'})
        self.assertEqual((self.root/'update-home-resume.json').read_bytes(),before)

    def test_corrupt_ticket_fails_closed_and_retains_reservation(self):
        self.suspend()
        path=self.root/'update-home-resume.json';value=json.loads(path.read_text())
        value['desired']='yes';path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):self.finish()
        self.assertTrue((self.root/'update-block.json').exists());self.assertEqual(self.enables,0)


class IntegrationTests(unittest.TestCase):
    def test_automatic_recovery_during_update_preserves_the_persisted_intent_for_resume(self):
        import cli
        import intent_runtime
        from persistent_recovery import Coordinator
        from persistent_store import Store

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            uid = os.getuid()
            transaction = 'a' * 32
            store = Store(root)
            active = dict(version=1, generation=3, phase='active', enabled=True,
                          boot='boot:1', token='old')

            def restore_route(coordinator, intent):
                restored, _ = coordinator.event(intent, 'restored')
                return {'intent': restored, 'restored_transaction': 'route'}

            def enable():
                updated = dict(active, generation=4, token='new')
                store._save(updated)
                return {'intent': updated}

            with patch.multiple(cli.d, STATE=root, EXPECTED_UID=uid), \
                    patch.object(cli.os, 'geteuid', return_value=0), \
                    patch.object(cli.d, 'main', return_value='absent'), \
                    patch.object(cli, 'inhibit'), \
                    patch.object(cli, 'firmware_access'), \
                    patch.object(cli, 'reconcile_firmware_access'), \
                    patch.object(intent_runtime, 'boot_identity', return_value='boot:1'), \
                    patch.object(Coordinator, '_recover_route', restore_route), \
                    patch.object(guard, '_failsafe', return_value=False), \
                    patch.object(guard, '_enable', side_effect=enable) as activation:
                store._save(active)
                guard.reserve(transaction, root, uid)
                self.assertEqual(cli.main('suspend-update', transaction), 'restored')
                suspended = store.path.read_bytes()
                for _ in range(2):
                    self.assertEqual(cli.main('boot'), 'absent')
                self.assertEqual(store.path.read_bytes(), suspended)
                self.assertEqual(cli.main('suspend-update', transaction), 'absent')
                self.assertEqual(store.path.read_bytes(), suspended)
                self.assertEqual(cli.main('finish-update', transaction), {'status': 'restored'})
                activation.assert_called_once_with()
                self.assertTrue(store.read()['enabled'])

    def test_cli_internal_suspend_does_not_cancel_but_explicit_restore_always_does(self):
        import importlib.util
        source=Path(__file__).resolve().parents[1]/'runtime/cli.py'
        spec=importlib.util.spec_from_file_location('home_resume_cli',source)
        cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
        import intent_runtime
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();uid=os.getuid();tx='a'*32
            guard.reserve(tx,root,uid)
            intent=dict(version=1,generation=1,phase='active',enabled=True,boot='boot:1',token='a')
            def restore(*, cancel_rearm=True):
                if intent['phase']=='disabled':return None
                intent.update(phase='disabled',enabled=False);return 'restored'
            with patch.object(cli.d,'main',return_value='absent'),patch.object(cli.d,'STATE',root),patch.object(cli.d,'EXPECTED_UID',uid),patch.object(cli.os,'geteuid',return_value=0),patch.object(guard,'_intent',lambda:dict(intent)),patch.object(guard,'_boot',lambda:'boot:1'),patch.object(intent_runtime,'restore',restore):
                self.assertEqual(cli.main('suspend-update',tx),'restored')
                self.assertFalse((root/'update-home-cancel.json').exists())
                self.assertEqual(cli.main('restore'),'absent')
                self.assertTrue((root/'update-home-cancel.json').exists())
                self.assertEqual(cli.main('finish-update',tx),{'status':'cancelled'})

    def test_explicit_restore_still_recovers_when_cancellation_file_is_corrupt(self):
        import importlib.util
        import intent_runtime
        source=Path(__file__).resolve().parents[1]/'runtime/cli.py'
        spec=importlib.util.spec_from_file_location('home_resume_cli_corrupt',source)
        cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
        restored=[]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();uid=os.getuid();guard.reserve('a'*32,root,uid)
            (root/'update-home-resume.json').write_text('{}')
            with patch.object(cli.d,'STATE',root),patch.object(cli.d,'EXPECTED_UID',uid),patch.object(cli.os,'geteuid',return_value=0),patch.object(intent_runtime,'restore',lambda **_:restored.append(True) or 'restored'):
                with self.assertRaises(ValueError):cli.main('restore')
        self.assertEqual(restored,[True])

    def test_update_commands_are_root_only(self):
        import importlib.util
        source=Path(__file__).resolve().parents[1]/'runtime/cli.py'
        spec=importlib.util.spec_from_file_location('home_resume_cli_root',source)
        cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
        with patch.object(cli.os,'geteuid',return_value=1000):
            for mode in ('suspend-update','finish-update','abort-update'):
                with self.assertRaises(PermissionError):cli.main(mode,'a'*32)



    def test_emergency_exit_cancels_only_current_binding(self):
        import persistent_recovery as recovery
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();uid=os.getuid();tx='a'*32
            intent=dict(version=1,generation=3,phase='active',enabled=True,boot='boot:1',token='old')
            guard.reserve(tx,root,uid)
            def restore(*, cancel_rearm=True):intent.update(phase='disabled',enabled=False);return 'restored'
            with patch.object(guard,'_intent',lambda:dict(intent)),patch.object(guard,'_boot',lambda:'boot:1'),patch.object(guard,'_restore',restore):
                guard.suspend(tx,root,uid)
            binding=root/'persistent-binding.json';binding.write_text('{}')
            c=SimpleNamespace(binding=binding,store=SimpleNamespace(read=lambda:dict(intent)),
                read_binding=lambda:dict(transaction='route',generation=3,token='old'),
                exit=lambda value, *, reason, emergency: dict(restored_transaction='route'))
            with patch.object(recovery.d,'STATE',root),patch.object(recovery.d,'EXPECTED_UID',uid),patch.object(recovery,'Coordinator',return_value=c):
                recovery.bound_exit('stale-route','escape')
                self.assertFalse((root/'update-home-cancel.json').exists())
                recovery.bound_exit('route','fault')
                self.assertFalse((root/'update-home-cancel.json').exists())
                recovery.bound_exit('route','escape')
                self.assertTrue((root/'update-home-cancel.json').exists())


if __name__=='__main__':unittest.main()
