import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import package_identity
import startup_guard as guard
import test_package_identity as fixtures

class PrivateGuardTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.IdentityTests();self.fixture.setUp();self.addCleanup(self.fixture.tearDown)
        self.root=self.fixture.base;self.installed=self.fixture.installed;self.owner=package_identity.ROOT
        self.meta=self.installed/'usr/palm/applications'/self.owner/'appinfo.json'
        self.identity=patch.object(guard,'identity',side_effect=lambda owner,**kw:package_identity.identity(owner,states=self.fixture.states,installed=self.installed,uid=os.getuid(),purpose=kw.get('purpose','current'),full=kw.get('full',False)))
        self.identity.start();self.addCleanup(self.identity.stop)
        allowed=patch.object(guard,'worker_allowed',side_effect=lambda owner:package_identity.worker_allowed(owner,states=self.fixture.states,uid=os.getuid()))
        allowed.start();self.addCleanup(allowed.stop)
    def test_shared_startup_bytes_cannot_be_executed_by_private_guard(self):
        (self.meta.parent/'startup.sh').write_text('#!/bin/sh\ntouch /SHOULD_NEVER_RUN\n')
        with patch.object(guard.subprocess,'run') as run:
            self.assertTrue(guard.start(self.owner));command=run.call_args.args[0]
        self.assertEqual(command,['/bin/sh','/var/lib/clean-your-tv-root/service/boot-recover.sh','mark'])
        self.assertNotIn(str(self.installed),' '.join(command))
    def test_changed_or_deleted_metadata_never_marks_or_starts(self):
        original=self.meta.read_bytes()
        for mode in ('foreign','missing','symlink','same-length'):
            with self.subTest(mode=mode),patch.object(guard.subprocess,'run') as run,patch.object(guard.subprocess,'Popen') as spawn:
                if mode=='missing':self.meta.unlink()
                elif mode=='symlink':self.meta.rename(self.meta.with_name('other'));self.meta.symlink_to('other')
                else:self.meta.write_bytes(original.replace(b'1.0.0',b'9.0.0') if mode=='same-length' else b'{"id":"foreign"}')
                self.assertFalse(guard.start(self.owner));run.assert_not_called();spawn.assert_not_called()
                if self.meta.is_symlink():self.meta.unlink();self.meta.with_name('other').unlink()
                self.meta.write_bytes(original);self.meta.chmod(0o777)

    def standalone(self, **fields):
        import shutil
        from updater.store import Store
        states = self.fixture.states
        for other in (package_identity.UPDATER, package_identity.SYSTEM):
            shutil.rmtree(states[other])
        private = self.fixture.stores[self.owner]
        version = self.fixture.prior['version']
        callback_name = 'usr/palm/services/'+self.owner+'.service/boot-recover.sh'
        callback = b'#!/bin/sh\nexit 0\n'
        files = dict(self.fixture.packages[self.owner][2], **{callback_name: package_identity.digest(callback)})
        self.fixture.install(self.owner, (None, {callback_name: callback}))
        (states[self.owner]/'service').mkdir()
        (states[self.owner]/'service/boot-recover.sh').write_bytes(callback)
        release = dict(application_id=self.owner, version=version, routing='compositor-keyfilter-v1',
                       files=files, **fields)
        private.write('release', release)
        private.write('bundle', {'package': self.owner+'_'+version+'_all.ipk',
                                 'files': {'release.json': package_identity.digest((states[self.owner]/'release.json').read_bytes())}})
        private.write('deploy', {'version': 1, 'app': self.owner, 'stage': 'installed-recovery-only'})
        private.write('install-terminal', {'completed': True, 'event': {'id': self.owner, 'statusValue': 30,
            'details': {'packageId': self.owner, 'client': 'com.webos.lunasend-99',
                        'ipkFile': '/var/lib/clean-your-tv-installer/cytv-root-install-fixture/package.ipk'}}})
        for field, value in (('OWNERS', states), ('INSTALLATION', self.root/'operation'), ('INSTALLED', self.installed)):
            patched = patch.object(guard, field, value)
            patched.start()
            self.addCleanup(patched.stop)
        return private, Store(self.root/'operation', uid=os.getuid())

    def compositor_install(self):
        private, operation = self.standalone(home_backend='c1-native-gate', experimental=True,
                                             compositor_admission=3, native_sha256='e'*64)
        admission = dict(model='65NANO926PB', firmware='03.34.55', webos='6.3.2',
                         target_sha256='f'*64, target=dict(dev=1, ino=2, size=128, mtime_ns=3))
        private.write('home-backend', dict(schema=3, backend='c1-native-gate', experimental=True,
                                           routing='compositor-keyfilter-v1', native_sha256='e'*64,
                                           admission=admission))
        identifier = 'b'*32
        lease = dict(schema=1, id='a'*32, owner='product', journal='product-'+identifier+'.json',
                     terminal=True, stage='complete')
        operation.write('operation', lease)
        operation.write('request-'+identifier, dict(
            operation=identifier, lease=lease['id'], action='install', state='complete', stage='complete',
            code='verified', home_changed=False, clean_predecessor='c'*32,
            result=dict(returnValue=True, installed=self.owner, home_changed=False)))
        return private, operation

    def test_fresh_compositor_after_cleanup_supplies_normal_boot_marker(self):
        import boot_gate
        from runtime import c1_keyfilter
        self.compositor_install()
        root = self.fixture.states[self.owner]
        (root/'c1-keyfilter').mkdir(mode=0o700)
        boot = '11111111-1111-1111-1111-111111111111'
        with patch.object(c1_keyfilter, 'boot_identity', return_value=boot):
            saved = c1_keyfilter.write_intent(root, True, '1'*32, 'active', os.getuid(),
                                               session=boot+':session-'+'2'*32)
        marker = self.root/'boot'
        kernel = self.root/'proc/sys/kernel/random'
        kernel.mkdir(parents=True)
        (kernel/'boot_id').write_text(boot)  # A snapshot can reuse the kernel ID.
        with patch.object(boot_gate, 'ROOT', marker), patch.object(boot_gate.d, 'EXPECTED_UID', os.getuid()), \
                patch.object(boot_gate.d, 'FAILSAFE', self.root/'failsafe'), \
                patch.object(boot_gate.d, 'PROC', self.root/'proc'), \
                patch.object(guard.subprocess, 'run', side_effect=lambda *a, **kw: boot_gate.mark()) as run:
            self.assertTrue(guard.start(self.owner))
            run.assert_called_once_with(['/bin/sh', str(root/'service/boot-recover.sh'), 'mark'], check=True)
            self.assertEqual(boot_gate.observation(), (True, False))
            prior, session, normal = c1_keyfilter.boot_resume_observation(root, os.getuid())
            self.assertEqual(prior, saved)
            self.assertNotEqual(session, saved['session'])
            self.assertTrue(normal)

    def test_direct_c1_deploy_marks_new_session_only_after_verified_install(self):
        import boot_gate
        from installation import Ownership, device_operation
        from runtime import c1_keyfilter

        private, operation = self.standalone(home_backend='c1-native-gate', experimental=True,
                                             compositor_admission=3, native_sha256='e'*64)
        root = self.fixture.states[self.owner]
        admission = dict(model='OLED55C15LA', firmware='03.51.15', webos='6.5.0',
                         target_sha256='f'*64, target=dict(dev=1, ino=2, size=128, mtime_ns=3))
        boot = '11111111-1111-1111-1111-111111111111'
        kernel = self.root/'proc/sys/kernel/random'
        kernel.mkdir(parents=True)
        (kernel/'boot_id').write_text(boot)
        failsafe = self.root/'failsafe'
        failsafe.touch()

        def read(path):
            return private.read('deploy') if path.name == 'deploy.json' else None

        with patch.object(boot_gate, 'ROOT', self.root/'boot'), \
                patch.multiple(boot_gate.d, EXPECTED_UID=os.getuid(), FAILSAFE=failsafe, PROC=self.root/'proc'), \
                patch.object(c1_keyfilter, 'boot_identity', return_value=boot), \
                patch.object(guard.subprocess, 'run', side_effect=lambda *a, **kw: boot_gate.mark()) as run:
            with device_operation('deploy', ownership=Ownership(operation), read=read):
                selected = c1_keyfilter.prepare(root, 'e'*64, admission, uid=os.getuid())
                self.assertEqual(selected['schema'], 3)
                self.assertFalse(guard.start(self.owner))
            self.assertFalse((boot_gate.ROOT/'normal.json').exists())
            session = c1_keyfilter.boot_session()
            self.assertFalse(boot_gate.wait(timeout=0))
            self.assertTrue(guard.start(self.owner))
            run.assert_called_once_with(['/bin/sh', str(root/'service/boot-recover.sh'), 'mark'], check=True)
            self.assertEqual(boot_gate.observation(), (True, True))
            self.assertFalse(boot_gate.wait(timeout=0))
            failsafe.unlink()
            self.assertTrue(boot_gate.wait(timeout=0))
            self.assertEqual(c1_keyfilter.boot_session(), session)
            self.assertFalse(c1_keyfilter.read_intent(root, os.getuid())['enabled'])
            # A stale marker and the same kernel ID cannot authorize a legacy selection.
            (boot_gate.ROOT/'session.json').unlink()
            private.write('home-backend', dict(selected, schema=2))
            self.assertFalse(guard.start(self.owner))
            self.assertNotEqual(c1_keyfilter.boot_session(), session)
            self.assertFalse(boot_gate.wait(timeout=0))
            run.assert_called_once()

    def test_compositor_marker_requires_completed_matching_install(self):
        private, operation = self.compositor_install()
        request = 'request-' + 'b'*32
        lease = operation.read('operation')
        receipt = operation.read(request)
        selected = private.read('home-backend')
        with patch.object(guard.subprocess, 'run') as run:
            for target, name, invalid in (
                    (operation, 'operation', dict(lease, terminal=False)),
                    (operation, 'operation', dict(lease, owner='clean-removal')),
                    (operation, 'operation', dict(lease, journal='deploy.json')),
                    (operation, request, dict(receipt, lease='d'*32)),
                    (operation, request, dict(receipt, action='remove')),
                    (operation, request, dict(receipt, state='recovery_required')),
                    (operation, request, dict(receipt, result={'verified': True})),
                    (operation, request, dict(receipt, result=dict(receipt['result'], returnValue=1))),
                    (private, 'home-backend', dict(selected, schema=4)),
                    (private, 'home-backend', dict(selected, native_sha256='0'*64)),
                    (private, 'deploy', dict(private.read('deploy'), stage='provision-finalize-starting')),
                    (private, 'install-terminal', {'completed': True})):
                with self.subTest(name=name, invalid=invalid):
                    original = target.read(name)
                    target.write(name, invalid)
                    self.assertFalse(guard.start(self.owner))
                    target.write(name, original)
            run.assert_not_called()

    def test_compositor_marker_rechecks_package_private_callback_and_ownership(self):
        _, operation = self.compositor_install()
        root = self.fixture.states[self.owner]
        with patch.object(guard.subprocess, 'run') as run:
            for path in (self.meta.parent/'index.html', root/'service/boot-recover.sh', root/'release.json'):
                with self.subTest(path=path):
                    original = path.read_bytes()
                    path.write_bytes(original + b' ')
                    self.assertFalse(guard.start(self.owner))
                    path.write_bytes(original)
            for owner in (package_identity.UPDATER, package_identity.SYSTEM):
                self.fixture.states[owner].mkdir()
                self.assertFalse(guard.start(self.owner))
                self.fixture.states[owner].rmdir()
            lease = operation.read('operation')
            def replace_lease(*args, **kwargs):
                operation.write('operation', dict(lease, terminal=False))
                return read(*args, **kwargs)
            read = package_identity.read_verified
            with patch.object(package_identity, 'read_verified', side_effect=replace_lease):
                self.assertFalse(guard.start(self.owner))
            self.assertFalse(operation.read('operation')['terminal'])
            run.assert_not_called()

    def test_interrupted_beta_finalize_cannot_mark_next_boot_even_if_hook_was_installed(self):
        private, operation = self.standalone(runtime_variant='node012-beta')
        private.write('deploy', dict(version=1, app=self.owner, stage='provision-finalize-starting'))
        lease = dict(schema=1, id='a'*32, owner='product', journal='product-'+'b'*32+'.json',
                     stage='root-deploy', terminal=False)
        operation.write('operation', lease)
        with patch.object(guard.subprocess, 'run') as run:
            self.assertFalse(guard.start(self.owner))
            run.assert_not_called()
        self.assertEqual(operation.read('operation'), lease)
        self.assertEqual(private.read('deploy')['stage'], 'provision-finalize-starting')

    def test_completed_standalone_beta_marks_boot_from_original_package(self):
        private, operation = self.standalone(runtime_variant='node012-beta')
        states = self.fixture.states
        lease = {'schema': 1, 'id': 'a'*32, 'owner': 'beta-startup', 'journal': 'beta-startup-migration.json',
                 'terminal': True, 'stage': 'complete'}
        private.write('beta-startup-migration', {'schema': 1, 'lease': lease['id'], 'phase': 'complete'})
        operation.write('operation', lease)
        with patch.object(guard.subprocess, 'run') as run:
            self.assertTrue(guard.start(self.owner))
            run.assert_called_once_with(['/bin/sh', str(states[self.owner]/'service/boot-recover.sh'), 'mark'], check=True)
            run.reset_mock()
            operation.write('operation', dict(lease, terminal=False, stage='migrating'))
            self.assertFalse(guard.start(self.owner))
            operation.write('operation', lease)
            (self.meta.parent/'index.html').write_bytes(b'changed app')
            self.assertFalse(guard.start(self.owner))
            run.assert_not_called()

    def test_missing_marker_with_transient_failsafe_admits_marks_and_returns(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
        import boot_gate
        from persistent_store import Store
        marker=self.root/'marker';failsafe=self.root/'failsafe';failsafe.touch()
        state=self.fixture.states[self.owner]
        with patch.object(boot_gate,'ROOT',marker),patch.object(boot_gate.d,'STATE',state),patch.object(boot_gate.d,'EXPECTED_UID',os.getuid()),patch.object(boot_gate.d,'FAILSAFE',failsafe),patch('intent_runtime.boot_identity',return_value='boot-a'),patch.object(boot_gate,'wait',side_effect=AssertionError('init must never wait')),patch.object(guard.subprocess,'run',side_effect=lambda *a,**kw:boot_gate.mark()):
            store=Store(state);intent=store.read()
            for kind in ('enable','confirmed','exit','restored'):
                event=dict(kind=kind,generation=intent['generation'],token='emergency-off')
                if kind=='enable':event['boot']='boot-before-emergency'
                intent,_=store.apply(intent,event)
            self.assertEqual((intent['phase'],intent['enabled']),('disabled',False))
            self.assertEqual(store.path,state/'persistent-intent.json')
            disabled_bytes=store.path.read_bytes()
            self.assertFalse(marker.exists());self.assertTrue(guard.start(self.owner))
            self.assertEqual(boot_gate.observation(),(True,True))
            self.assertEqual(json.loads((marker/'normal.json').read_text()),{'version':1,'boot':'boot-a'})
            self.assertEqual(store.path.read_bytes(),disabled_bytes)
    def test_updater_workers_start_only_from_private_code(self):
        with patch.object(guard.subprocess,'Popen') as spawn:
            self.assertTrue(guard.start(package_identity.UPDATER));command=spawn.call_args.args[0]
            state=guard.OWNERS[package_identity.UPDATER]
            self.assertEqual(command[:3],['/usr/bin/node',str(state/'code/python_boot.js'),str(state)])
            self.assertEqual(command[-1],'worker');self.assertNotIn(str(self.installed),' '.join(command))
        with patch.object(guard.subprocess,'Popen') as spawn:
            self.assertFalse(guard.start(package_identity.SYSTEM));spawn.assert_not_called()
    def test_private_reader_still_rejects_writable_sdk_path(self):
        import python_binding
        with patch.object(python_binding,'EXPECTED_UID',os.getuid()),self.assertRaises(ValueError):python_binding._read(self.meta)
