"""Disk-backed multi-component supervisor recovery tests."""
import copy
import importlib
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'root-edition'))
pkg = types.ModuleType('system_updater'); pkg.__path__ = [str(ROOT/'system-updater')]; sys.modules['system_updater'] = pkg
support = types.ModuleType('system_updater.support'); support.__path__ = [str(ROOT/'root-edition/updater')]; sys.modules['system_updater.support'] = support
from system_updater.support.store import Store

def profile():
    return {'schema':1,'inventory':{'apps':[],'inputs':[]},'config':{'columns':5,'dockApps':[],'hiddenApps':[]},'settings':{}}

def single_tile_profile():
    return dict(profile(), browserState={'schema':1, 'local':{}, 'themes':[], 'wallpapers':[]})

class BrowserProfileTests(unittest.TestCase):
    def setUp(self):
        from system_updater.core import validate_profile
        self.validate = lambda value: validate_profile(value, 'no-root', captured=True)
        self.profile = single_tile_profile()
        self.state = self.profile['browserState']
        self.state['local']['tvhome.clockFormat'] = '24h'

    def test_round_trip_recovers_original_data_only_profile(self):
        import base64, hashlib
        raw = b'poster'
        sha = hashlib.sha256(raw).hexdigest()
        encoded = base64.b64encode(raw).decode('ascii')
        img = dict(mediaType='image/png', width=1, height=1, sha256=sha, data=encoded, size=len(raw))
        ref = 'media:'+sha+':'
        self.state['themes'] = [dict(digest=sha, descriptor=encoded, files={'icons/brand.png':encoded})]
        self.state['wallpapers'] = [
            dict(key='slot',value={'source':'personal','mediaRef':ref}),
            dict(key='library:photo',value=ref),
            dict(key=ref,value=dict(schemaVersion=1,kind='wallpaper',source='phone',image=img,variants=[]))]
        self.assertEqual(self.validate(self.profile)['browserState'], self.state)
        img['sha256'] = '0'*64
        with self.assertRaises(ValueError):
            self.validate(self.profile)

    def test_theme_budget_is_separate_from_media_and_journal_limits(self):
        import base64, hashlib
        descriptor = b'descriptor'
        theme = dict(digest=hashlib.sha256(descriptor).hexdigest(),
                     descriptor=base64.b64encode(descriptor).decode(),
                     files={'image.jpg':base64.b64encode(b'a'*4100749).decode()})
        self.state['themes'] = [theme]
        checked = self.validate(self.profile)
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory).resolve()/'data', uid=os.getuid())
            name = 'profile-' + 'a'*32
            store.write(name, checked)
            self.assertEqual(store.read(name), checked)
            with self.assertRaises(ValueError): store.write('transaction', checked)
        theme['files']['more.jpg'] = theme['files']['image.jpg']
        with self.assertRaises(ValueError): self.validate(self.profile)

    def test_unknown_keys_incomplete_refs_and_oversized_values_fail(self):
        for invalid in (
                {'local':{'foreign.key':'value'}},
                {'local':{'tvhome.language':'x'*65537}},
                {'wallpapers':[dict(key='library:photo',value='media:missing')]},
                {'themes':[{}]*9},
                {'schema':True}):
            with self.subTest(invalid=next(iter(invalid))):
                with self.assertRaises(ValueError):
                    self.validate(dict(self.profile, browserState=dict(self.state,**invalid)))

def release(version):
    return {'schema':1,'edition':'no-root','release':'v'+version,'supervisor':1,'notes':'Test',
            'components':[{'name':name,'application':app,'version':version,'kind':'ipk','sha256':str(i)*64,'size':10,'local':True}
                          for i,(name,app) in enumerate([('home','com.gathin.tvhome'),('helper','com.local.nativehome'),('updater','com.cleanyourtv.updater')],1)]}

class IO:
    def __init__(self):
        self.time=1000; self.calls=[]; self.current=release('1.0.0'); self.candidate=release('1.1.0'); self.outcomes=[]; self.active=True; self.prepare_error=False
    def require_components(self):pass
    def components_present(self):return True
    def now(self):return self.time
    def offer(self,edition):return {'candidate':copy.deepcopy(self.candidate),'prior':copy.deepcopy(self.current),'canInstall':True}
    def check_legacy(self):self.calls.append('legacy')
    def verify_baseline(self,baseline):return all(self.installed(c['application'])==c['version'] for c in baseline['components'])
    def installed(self,app):return next(c['version'] for c in self.current['components'] if c['application']==app)
    def prepare(self,candidate,prior):
        self.calls.append('cache-all')
        if self.prepare_error:raise ValueError('cache failed')
    def suspend(self,tx):self.calls.append('suspend');self.active=False
    def routing_safe(self):return not self.active
    def install(self,c,on_submit,on_terminal,on_intent):
        on_intent()
        self.calls.append('install:'+c['name']+':'+c['version']);on_submit({'application':c['application']})
        outcome=self.outcomes.pop(0) if self.outcomes else True
        if outcome=='crash':raise KeyboardInterrupt('power loss')
        if outcome is None:return
        if outcome:
            for old in self.current['components']:
                if old['name']==c['name']:old['version']=c['version']
        on_terminal({'success':outcome})
    def verify_installed(self,c):return self.installed(c['application'])==c['version']
    def launch(self,edition):self.calls.append('launch')
    def finish(self,tx):self.calls.append('finish');return {'status':'unchanged'}

class CoreBase(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(os.path.realpath(self.tmp.name),uid=os.getuid());self.io=IO()
        try:self.Manager=importlib.import_module('system_updater.core').Manager
        except ModuleNotFoundError:self.fail('independent durable supervisor is missing')
        self.m=self.Manager(self.store,self.io)
    def tearDown(self):self.tmp.cleanup()
    def reserve(self):return self.m.install('no-root','v1.1.0',profile())
    def advance(self,phase,limit=40):
        for _ in range(limit):
            tx=self.m.run()
            if tx['phase']==phase:return tx
        self.fail(tx)

class Tests(CoreBase):
    def test_no_root_capture_admits_empty_discovery_color_before_storing_profile(self):
        captured=profile()
        captured['inventory']['apps']=[
            {'id':'test.app','title':'Test app','icon':'data:image/png;base64,AAAA','iconColor':''},
            {'id':'test.color','title':'Colored app','icon':'data:image/png;base64,AAAA','iconColor':'#123abc'},
        ]
        tx=self.m.install('no-root','v1.1.0',captured)
        self.advance('verifying')
        apps=self.m.restore_profile('no-root')['profile']['inventory']['apps']
        self.assertNotIn('iconColor',apps[0])
        self.assertEqual(apps[1]['iconColor'],'#123abc')
        self.assertEqual(captured['inventory']['apps'][0]['iconColor'],'')
        self.assertEqual(self.m.status()['id'],tx['id'])

    def test_bootstrap_admits_empty_color_before_engine_reservation(self):
        from system_updater.cli import engine_request
        from system_updater.core import validate_profile

        captured=profile()
        captured['inventory']['apps']=[
            {'id':'test.app','title':'Test app','icon':'data:image/png;base64,AAAA','iconColor':''},
        ]
        checked=engine_request('engine-profile',{'edition':'no-root','profile':captured},self.store,self.io)
        self.assertNotIn('iconColor',checked['inventory']['apps'][0])
        with self.assertRaisesRegex(ValueError,'invalid icon color'):
            validate_profile(captured,'no-root')

    def test_both_editions_admit_localized_language_preferences(self):
        from system_updater.cli import engine_request

        for edition in ('root', 'no-root'):
            for language in ('zh-Hans', 'zh-Hant', 'ro', 'auto'):
                with self.subTest(edition=edition, language=language):
                    captured = profile()
                    captured['settings']['tvhome.language'] = language
                    checked = engine_request(
                        'engine-profile', {'edition': edition, 'profile': captured}, self.store, self.io)
                    self.assertEqual(checked, captured)

    def test_no_root_capture_still_rejects_other_invalid_colors(self):
        captured=profile()
        captured['inventory']['apps']=[
            {'id':'test.app','title':'Test app','icon':'data:image/png;base64,AAAA','iconColor':'red'},
        ]
        with self.assertRaisesRegex(ValueError,'invalid icon color'):
            self.m.install('no-root','v1.1.0',captured)
        self.assertIsNone(self.store.read('transaction'))

    def test_reserves_before_mutation_and_caches_whole_set(self):
        tx=self.reserve();self.assertEqual(tx['phase'],'preparing');self.assertFalse(any(c.startswith('install:') for c in self.io.calls))
        self.advance('verifying');self.assertLess(self.io.calls.index('cache-all'),self.io.calls.index('suspend'))
        self.assertEqual(len([c for c in self.io.calls if c.startswith('install:')]),3)
    def test_interrupted_submission_never_replays_or_rolls_back(self):
        self.reserve();self.io.outcomes=['crash']
        with self.assertRaises(KeyboardInterrupt):self.advance('verifying')
        self.m=self.Manager(self.store,self.io);tx=self.m.run();self.assertEqual(tx['phase'],'recovery-required');self.assertFalse(tx['canRollback'])
        self.m.rollback();self.m.run();self.assertEqual(len([c for c in self.io.calls if c.startswith('install:')]),1)
    def test_failed_cache_leaves_device_untouched(self):
        self.reserve();self.io.prepare_error=True;self.advance('aborted');self.assertNotIn('suspend',self.io.calls)
    def test_health_bound_to_transaction_launcher_version_and_restore(self):
        tx=self.reserve();self.advance('verifying');restored=self.m.restore_profile('no-root');self.assertEqual(restored['profile'],profile());self.assertEqual(restored['version'],'1.1.0')
        with self.assertRaises(ValueError):self.m.healthy('no-root',tx['id'],'1.0.0')
        self.m.healthy('no-root',tx['id'],'1.1.0');self.advance('complete');self.assertEqual(self.store.read('current-no-root')['release'],'v1.1.0')
    def test_startup_profile_omits_only_an_exact_already_applied_terminal_backup(self):
        tx = self.reserve()
        marker = f"system:{tx['id']}:1.1.0:install"
        self.advance('verifying')
        self.assertIn('profile', self.m.restore_profile('no-root', marker))
        self.m.healthy('no-root', tx['id'], '1.1.0')
        tx = self.advance('complete')
        self.assertIn('profile', self.m.restore_profile('no-root', marker))
        self.store.write('transaction', dict(tx, homeResumePhase='complete'))
        self.assertEqual(self.m.restore_profile('no-root', marker), {
            'transaction': tx['id'], 'version': '1.1.0', 'phase': 'complete', 'applied': marker,
        })
        for stale in (None, 'browser1:' + marker, marker.replace('1.1.0', '1.0.0'), marker.replace('install', 'rollback')):
            self.assertIn('profile', self.m.restore_profile('no-root', stale))
        self.store.write('transaction', dict(tx, homeResumePhase='complete', profileDigest='0' * 64))
        with self.assertRaisesRegex(ValueError, 'Profile digest mismatch'):
            self.m.restore_profile('no-root', marker)
    def test_startup_state_comes_from_the_same_verified_transaction_read(self):
        self.assertEqual(self.m.restore_profile('root', startup=True), {'startupState': None})
        tx = self.reserve()
        self.assertEqual(self.m.restore_profile('root', startup=True), {'startupState': None})
        self.assertEqual(self.m.restore_profile('no-root', startup=True), {
            'startupState': {'id': tx['id'], 'edition': 'no-root', 'phase': 'preparing'},
        })
        self.assertIsNone(self.m.restore_profile('no-root'))
        self.advance('verifying')
        self.assertEqual(self.m.restore_profile('no-root', startup=True)['profile'], profile())
    def test_timeout_rolls_back_in_reverse_and_requires_rollback_health(self):
        self.reserve();tx=self.advance('verifying');self.io.time+=121;self.advance('verifying-rollback')
        legs=[c for c in self.io.calls if c.startswith('install:')];self.assertEqual(legs[-3:],['install:updater:1.0.0','install:helper:1.0.0','install:home:1.0.0'])
        self.assertEqual(self.m.restore_profile('no-root')['version'],'1.0.0');self.m.healthy('no-root',tx['id'],'1.0.0');self.advance('rolled-back')
    def test_single_tile_update_and_rollback_use_same_generation(self):
        for edition, names in [('no-root', ('home', 'helper')), ('root', ('root', 'root-infrastructure'))]:
            with self.subTest(edition=edition), tempfile.TemporaryDirectory() as tmp:
                from system_updater.core import IDENTITIES
                io = IO()
                for manifest in (io.current, io.candidate):
                    template = manifest['components'][0]
                    manifest.update(schema=2, edition=edition, components=[
                        dict(template, name=name, application=IDENTITIES[name],
                             kind='infrastructure' if name == 'root-infrastructure' else 'ipk')
                        for name in names])
                store = Store(os.path.realpath(tmp), uid=os.getuid())
                manager = self.Manager(store, io)
                with self.assertRaisesRegex(ValueError, 'Complete browser profile'):
                    manager.install(edition, 'v1.1.0', profile())
                self.assertIsNone(store.read('transaction'))
                tx = manager.install(edition, 'v1.1.0', single_tile_profile())
                def advance(phase):
                    for _ in range(40):
                        if manager.run()['phase'] == phase:
                            return
                    self.fail(manager.status())
                advance('verifying')
                manager.healthy(edition, tx['id'], '1.1.0')
                advance('complete')
                manager.rollback()
                advance('verifying-rollback')
                manager.healthy(edition, tx['id'], '1.0.0')
                advance('rolled-back')
                self.assertEqual([c['name'] for c in store.read('current-' + edition)['components']], list(names))

    def test_generation_boundary_is_refused_before_reservation(self):
        for manifest in (self.io.current, self.io.candidate):
            previous = copy.deepcopy(manifest)
            manifest.update(schema=2, components=manifest['components'][:2])
            with self.assertRaisesRegex(ValueError, 'generation'):
                self.reserve()
            self.assertIsNone(self.store.read('transaction'))
            manifest.update(previous)

    def test_explicit_retained_rollback_after_complete(self):
        self.reserve();tx=self.advance('verifying');self.m.healthy('no-root',tx['id'],'1.1.0');self.advance('complete');self.assertTrue(self.m.status()['canRollback']);self.m.rollback();self.advance('verifying-rollback')
    def test_restart_between_component_intent_and_call_is_unknown(self):
        self.reserve();self.advance('installing');tx=self.store.read('transaction');tx['components'][0]['installEvidence']['intent']=True;self.store.write('transaction',tx)
        self.m=self.Manager(self.store,self.io);self.assertEqual(self.m.run()['phase'],'recovery-required');self.assertFalse(any(c.startswith('install:') for c in self.io.calls))
    def test_profile_digest_and_journal_corruption_block_writes(self):
        self.reserve();tx=self.store.read('transaction');tx['profileDigest']='0'*64;self.store.write('transaction',tx);self.assertEqual(self.m.run()['phase'],'recovery-required');self.assertFalse(any(c.startswith('install:') for c in self.io.calls))
    def test_unknown_second_component_does_not_undo_first(self):
        self.reserve();self.io.outcomes=[True,None];self.advance('recovery-required');self.m.rollback();self.assertEqual(len([c for c in self.io.calls if c.startswith('install:')]),2)
    def test_no_root_profile_retains_bounded_renewal_history(self):
        p=profile();p['renewal']={'enabled':False,'lastRenewedAt':123};self.m.install('no-root','v1.1.0',p);self.advance('verifying');self.assertEqual(self.m.restore_profile('no-root')['profile'],p)

if __name__=='__main__':unittest.main()

class LayoutTests(CoreBase):
    # Reuse the disk-backed contract for layout restoration as well.
    def test_existing_json_layout_roundtrips(self):
        p=profile();p['settings']['tvhome.layout']='{"version":1,"ids":["app"],"hidden":[],"catalog":[]}'
        self.m.install('no-root','v1.1.0',p);self.advance('verifying');self.assertEqual(self.m.restore_profile('no-root')['profile'],p)

class TerminalErrorTests(CoreBase):
    def test_terminal_success_followed_by_registration_failure_triggers_rollback(self):
        install=self.io.install
        def fail_after_receipt(c,submitted,terminal,on_intent):
            install(c,submitted,terminal,on_intent)
            raise ValueError('registration restoration failed')
        self.io.install=fail_after_receipt;self.reserve();self.assertEqual(self.advance('rolling-back')['phase'],'rolling-back')

class RootIO(IO):
    def __init__(self):
        super().__init__()
        for release_value in (self.current,self.candidate):
            release_value['edition']='root'
            for c,(name,app) in zip(release_value['components'],[('root','com.cleanyourtv.root.preview'),('root-updater','com.cleanyourtv.root.updater'),('root-infrastructure',None)]):c.update(name=name,application=app,kind='infrastructure' if app is None else 'ipk')
    def verify_baseline(self,baseline):return all(self.verify_installed(c) for c in baseline['components'])
    def verify_installed(self,c):return next(old['version'] for old in self.current['components'] if old['name']==c['name'])==c['version']

class LocalInfrastructureTests(CoreBase):
    def test_interrupted_local_infrastructure_resumes_without_replaying_ipks(self):
        self.io=RootIO();self.m=self.Manager(self.store,self.io);self.m.install('root','v1.1.0',profile());self.io.outcomes=[True,True,'crash']
        with self.assertRaises(KeyboardInterrupt):self.advance('verifying')
        self.io.routing_safe=lambda:self.fail('mixed runtime must not execute during local infrastructure reconciliation')
        self.m=self.Manager(self.store,self.io);tx=self.advance('verifying');self.assertEqual(sum(c=='install:root:1.1.0' for c in self.io.calls),1);self.assertEqual(sum(c=='install:root-infrastructure:1.1.0' for c in self.io.calls),2)
        self.m.healthy('root',tx['id'],'1.1.0');self.advance('complete')

class RollbackPreconditionTests(CoreBase):
    def test_failed_rollback_suspension_blocks_instead_of_retry_loop(self):
        self.reserve();self.advance('verifying');self.io.time+=121;self.advance('rolling-back')
        def fail_suspend(tx):raise ValueError('newer routing intent prevents suspension')
        self.io.suspend=fail_suspend;self.assertEqual(self.m.run()['phase'],'recovery-required');self.assertEqual(self.m.run()['phase'],'recovery-required')

class ComponentVersionTests(CoreBase):
    def test_bootstrap_release_never_allows_component_downgrade(self):
        self.io.current['release']='v0.0.0';self.io.candidate['components'][1]['version']='0.9.0'
        with self.assertRaisesRegex(ValueError,'downgrade'):self.reserve()
        self.assertIsNone(self.store.read('transaction'));self.assertFalse(any(c.startswith('install:') for c in self.io.calls))

class OriginalIntentCallbackTests(CoreBase):
    def test_submission_without_original_intent_callback_is_refused(self):
        self.reserve();self.advance('installing')
        def install(c,submitted,terminal,on_intent):submitted({'application':c['application']})
        self.io.install=install
        result=self.m.run();e=result['components'][0]['installEvidence']
        self.assertEqual(result['phase'],'recovery-required')
        self.assertEqual(e,{'intent':False,'submitted':None,'terminal':None})

    def test_original_intent_callback_cannot_be_invoked_twice(self):
        self.reserve();self.advance('installing')
        def install(c,submitted,terminal,on_intent):
            on_intent();on_intent();submitted({'application':c['application']})
        self.io.install=install
        result=self.m.run();e=result['components'][0]['installEvidence']
        self.assertEqual(result['phase'],'recovery-required')
        self.assertEqual(e,{'intent':True,'submitted':None,'terminal':None})
        self.assertEqual(self.Manager(self.store,self.io).run()['phase'],'recovery-required')

    def test_local_continuation_terminal_requires_this_invocations_intent_callback(self):
        self.io=RootIO();self.m=self.Manager(self.store,self.io)
        self.m.install('root','v1.1.0',profile());self.io.outcomes=[True,True,'crash']
        with self.assertRaises(KeyboardInterrupt):self.advance('verifying')
        def install(c,submitted,terminal,on_intent):terminal({'success':True})
        self.io.install=install
        result=self.Manager(self.store,self.io).run()
        self.assertEqual(result['phase'],'recovery-required')
        self.assertIsNone(result['components'][2]['installEvidence']['terminal'])

class ReservedEngineHandoffTests(CoreBase):
    def test_reserved_profile_survives_crash_before_child_journal(self):
        identifier='e'*32
        self.store.write('profile-'+identifier,profile())
        tx=self.m.install('no-root','v1.1.0',profile(),operation=identifier)
        self.assertEqual(tx['id'],identifier)
        self.assertEqual(tx['profile'],'profile-'+identifier)
        self.assertFalse(any(call.startswith('install:') for call in self.io.calls))
    def test_reserved_handoff_refuses_changed_immutable_profile(self):
        identifier='e'*32
        altered=profile();altered['config']['columns']=6
        self.store.write('profile-'+identifier,altered)
        with self.assertRaises(ValueError):self.m.install('no-root','v1.1.0',profile(),operation=identifier)
        self.assertIsNone(self.store.read('transaction'))


class SplitMigrationTests(CoreBase):
    def setUp(self):
        super().setUp()
        from unittest.mock import patch
        from system_updater.core import IDENTITIES
        identities = patch.dict(IDENTITIES, home='click.cytv.home', helper='click.cytv.helper')
        identities.start()
        self.addCleanup(identities.stop)
        for group in (self.io.current, self.io.candidate):
            group['schema'] = 2
            group['components'].pop()
            for item in group['components']:
                item['application'] = IDENTITIES[item['name']]
        self.io.candidate['supervisor'] = 4
        self.io.candidate['components'].append(dict(self.io.candidate['components'][0],
            name='overlay', application=IDENTITIES['overlay'], sha256='9'*64))
        self.io.require_overlay_absent = lambda: self.io.calls.append('absent')

    def reserve(self):
        return self.m.install('no-root','v1.1.0',single_tile_profile())

    def test_requires_complete_target_and_newer_home_and_helper(self):
        target = copy.deepcopy(self.io.candidate)
        for name, version in [('home','1.0.0'), ('helper','1.0.0'), ('overlay','1.0.0'), ('overlay',None)]:
            self.io.candidate = copy.deepcopy(target)
            components = self.io.candidate['components']
            item = next(c for c in components if c['name']==name)
            if version:
                item['version'] = version
            else:
                components.remove(item)
            with self.assertRaises(ValueError):
                self.reserve()
            self.assertIsNone(self.store.read('transaction'))

    def test_overlay_conflict_before_writes_and_missing_absence_proof(self):
        def conflict():
            raise ValueError('occupied')
        self.io.require_overlay_absent = conflict
        with self.assertRaisesRegex(ValueError, 'occupied'):
            self.reserve()
        self.assertIsNone(self.store.read('transaction'))
        self.io.require_overlay_absent = lambda: None
        self.reserve()
        tx = self.store.read('transaction')
        self.assertTrue(tx.pop('overlayPreviouslyAbsent'))
        self.store.write('transaction',tx)
        with self.assertRaisesRegex(ValueError,'absence'):
            self.m.run()
        self.assertNotIn('suspend',self.io.calls)

    def test_lost_overlay_terminal_never_replays_or_removes(self):
        self.io.outcomes = ['crash']
        self.reserve()
        self.advance('installing')
        with self.assertRaises(KeyboardInterrupt):
            self.m.run()
        resumed = self.Manager(self.store,self.io)
        self.assertEqual(resumed.run()['phase'], 'recovery-required')
        self.assertEqual(resumed.rollback()['phase'], 'recovery-required')
        self.assertEqual([x for x in self.io.calls if x.startswith('install:')], ['install:overlay:1.1.0'])

    def test_rollback_after_home_failure_removes_only_new_overlay_last(self):
        self.io.outcomes = [True,False]
        def remove(c, submitted, terminal, intent):
            self.assertEqual(c['name'], 'overlay')
            intent()
            submitted({'application':c['application']})
            self.io.calls.append('remove:overlay')
            terminal({'success':True})
        self.io.remove_new_overlay = remove
        self.io.verify_installed = lambda c: c['name']=='overlay' or self.io.installed(c['application'])==c['version']
        self.reserve()
        self.advance('verifying-rollback')
        self.assertEqual([c for c in self.io.calls if ':' in c],
                         ['install:overlay:1.1.0','install:home:1.1.0','install:home:1.0.0','remove:overlay'])
