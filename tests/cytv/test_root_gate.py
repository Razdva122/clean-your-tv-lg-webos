"""Actual C1 bundles/receipts; only the remote device and activation boundary fake."""
import hashlib
import json
from pathlib import Path
import shlex
import stat
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch
from cytv import package, state
from cytv.errors import UserError
from cytv import root_gate

BACKEND='c1-native-gate'
NOTICE='Experimental compositor Home: physical controls and power recovery are unverified.'

class Remote:
    def __init__(self):self.calls=[];self.uploads={}
    def run(self,command, timeout=30):
        self.calls.append(command)
        if command == "LC_ALL=C stat -c '%u %f' /tmp":
            return '0 43ff'
        if command.startswith('LC_ALL=C df -Pk '):
            return 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/test 10000000 0 10000000 0% /shared'
    def upload(self,path,data,mode=0o600):self.calls.append(('upload',path,mode));self.uploads[path]=data

class RootGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.payload=self.root/'payload';self.payload.mkdir()
        self.variant='root-c1';self.folder=self.payload/self.variant;self.folder.mkdir()
        self.inventory={'apps':[{'id':'com.example.app','name':'Example'}],'inputs':[]}
        app='usr/palm/applications/'+package.ROOT_APP+'/'
        self.ipk=package.ROOT_APP+'_1.2.3_all.ipk'
        files={app+'appinfo.json':json.dumps({'id':package.ROOT_APP,'version':'1.2.3','resolution':'1920x1080'}).encode(),app+'index.html':b'<html>Home</html>'}
        raw=package.ipk(package.ROOT_APP,'1.2.3',files)
        binary=b'fixture: host checks bytes/hash, deployment owns ELF admission'
        release={'application_id':package.ROOT_APP,'version':'1.2.3','home_backend':BACKEND,'experimental':True,'routing':'compositor-keyfilter-v1','compositor_admission':3,'native_sha256':hashlib.sha256(binary).hexdigest(),'files':{n:hashlib.sha256(b).hexdigest() for n,b in files.items()}}
        data={self.ipk:raw,'release.json':json.dumps(release).encode(),'SHA256SUMS':(hashlib.sha256(raw).hexdigest()+'  '+self.ipk+'\n').encode(),'runtime/c1-keyfilter-guard':binary,'runtime/c1_keyfilter.py':b'fixture','runtime/c1-home-filter.js':b'fixture','runtime/c1_gate.py':b'"""fixture"""\n','deploy.py':b'"""fixture"""\n'}
        for name,raw in data.items():p=self.folder/name;p.parent.mkdir(exist_ok=True);p.write_bytes(raw)
        self.refresh()
        self.remote=Remote();self.store=state.Store(self.root/'host');self.profile=state.target('fixture.local','root')
        self.progress=[];self.actions=[]
        self.installer=SimpleNamespace(payload=self.payload,manifest=self.manifest,tv_info={'graphics_resolution':'1920x1080'},store=self.store,profile=self.profile,remote=self.remote,progress=self.progress.append,outcome=SimpleNamespace(packages_verified=Mock()),root_action=self.action,activate_root=self.activate)
        self.installer.root_reinstall_payload = None
        self.installer._product_digests = {'/tmp/cytv-product-' + 'a' * 32: {}}
        self.installer.product_action=Mock(side_effect=AssertionError('normal coordinator used'))
        self.installer.upload_product=Mock(side_effect=AssertionError('normal product uploaded'))
        self.installer.verify_root_updater=Mock(side_effect=AssertionError('normal updater used'))
        self.failure=None
    def refresh(self):
        files={p.relative_to(self.folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.folder.rglob('*') if p.is_file() and p.name!='bundle.json'}
        (self.folder/'bundle.json').write_text(json.dumps({'package':self.ipk,'files':files}))
        self.manifest={'root_backends':{BACKEND:{'experimental':True,'hardware_validated':False,'graphics':{'1920x1080':'root-c1','1280x720':'root-c1-720p'}}},'files':{self.variant+'/'+p.relative_to(self.folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.folder.rglob('*') if p.is_file()}}
        if hasattr(self,'installer'):self.installer.manifest=self.manifest

    def test_generic_admission_cannot_install_legacy_mount_payload(self):
        release_path = self.folder/'release.json'
        release = json.loads(release_path.read_text())
        for field in ('routing', 'compositor_admission'):
            release.pop(field)
        release_path.write_text(json.dumps(release))
        (self.folder/'runtime/c1-keyfilter-guard').rename(self.folder/'runtime/c1-home-gate')
        self.refresh()
        with self.assertRaises(UserError):
            root_gate.install(self.installer,self.inventory)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(self.remote.uploads,{})

    def test_embedded_source_bundle_requires_adapter_guardian_and_admission_contract(self):
        self.installer.tv_info['home_backend_schema'] = 4
        helper = b'fixture guardian CYTV-QML-KEYFILTER-1'
        resources = {'runtime/c1-keyfilter-guard':helper,
                     'runtime/c1_keyfilter.py':b'keyfilter', 'runtime/c1-home-filter.js':b'filter',
                     'runtime/embedded_home.py':b'adapter', 'runtime/embedded-home.qml':b'wrapper',
                     'runtime/embedded-home.js':b'controller'}
        for name, raw in resources.items():
            (self.folder/name).write_bytes(raw)
        release_path = self.folder/'release.json'
        release = json.loads(release_path.read_bytes())
        release.update(routing='compositor-keyfilter-v1', compositor_admission=3,
                       native_sha256=hashlib.sha256(helper).hexdigest())
        release_path.write_text(json.dumps(release)); self.refresh()
        self.assertEqual(root_gate.source_bundle(self.installer)['runtime/embedded-home.qml'], b'wrapper')

        for name in ('runtime/embedded_home.py', 'runtime/embedded-home.qml', 'runtime/embedded-home.js'):
            with self.subTest(missing=name):
                (self.folder/name).unlink(); self.refresh()
                with self.assertRaisesRegex(ValueError, 'matching adapter and guardian'):
                    root_gate.source_bundle(self.installer)
                (self.folder/name).write_bytes(resources[name])
        for admission in (None, 2, 4):
            with self.subTest(admission=admission):
                release_path.write_text(json.dumps(dict(release, compositor_admission=admission))); self.refresh()
                with self.assertRaisesRegex(ValueError, 'matching mount-free payload'):
                    root_gate.source_bundle(self.installer)
        # Even an authentic bundle hash cannot substitute for guardian protocol support.
        unsupported = b'guardian without the embedded protocol'
        (self.folder/'runtime/c1-keyfilter-guard').write_bytes(unsupported)
        release_path.write_text(json.dumps(dict(release, native_sha256=hashlib.sha256(unsupported).hexdigest())))
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'matching adapter and guardian'):
            root_gate.source_bundle(self.installer)
        self.assertEqual(self.remote.calls, [])
        self.assertIsNone(self.store.pending(self.profile))

    def test_beta_storage_shortfall_reaches_report_before_upload(self):
        from cytv import diagnostics, storage
        self.profile['root_variant'] = 'node012-beta'
        path = self.folder / 'release.json'
        path.write_text(json.dumps(dict(json.loads(path.read_bytes()), runtime_variant='node012-beta')))
        self.refresh()
        self.remote.run = Mock(return_value='PRIVATE-device 100 100 0 100% /PRIVATE-mount')
        with self.assertRaises(storage.TVStorageShortfall) as caught:
            root_gate.install(self.installer, self.inventory)
        self.assertFalse(self.remote.uploads)
        report = json.loads(diagnostics.create_report(self.store, 'install', self.profile,
                            'install-packages', caught.exception).read_text())
        row, = report['storage_shortfalls']
        self.assertEqual(row['location'], '/tmp')
        self.assertEqual(row['required_bytes'], row['shortfall_bytes'])
        self.assertEqual(row['available_bytes'], 0)
        self.assertNotIn('PRIVATE', json.dumps(report))

    def test_runtime_variant_cannot_cross_normal_and_beta_payloads(self):
        path = self.folder/'release.json'
        original = json.loads(path.read_bytes())
        for profile_variant, release_variant in ((None, 'node012-beta'), ('node012-beta', None)):
            with self.subTest(profile=profile_variant, release=release_variant):
                self.profile.pop('root_variant', None)
                if profile_variant:
                    self.profile['root_variant'] = profile_variant
                release = dict(original)
                if release_variant:
                    release['runtime_variant'] = release_variant
                path.write_text(json.dumps(release))
                self.refresh()
                with self.assertRaises(UserError):
                    root_gate.install(self.installer,self.inventory)
                self.assertEqual(self.remote.uploads,{})
                self.assertIsNone(self.store.pending(self.profile))
    def test_verified_clean_handoff_uses_current_coordinator_without_old_driver_replay(self):
        self.installer._native_clean_install=True
        self.installer.upload_product=Mock(return_value='/tmp/cytv-product-'+'a'*32)
        self.installer.product_action=Mock(return_value={'state':'complete','result':{'returnValue':True,'installed':package.ROOT_APP,'home_changed':False}})
        result=root_gate.install(self.installer,self.inventory)
        self.assertTrue(result['home_changed'])
        self.assertEqual(self.installer.product_action.call_args.args[0],'native-install')
        self.assertNotIn('install',self.actions)

    def resume_native_reinstall(self):
        digest = 'b' * 64
        (self.store.device_dir(self.profile) / 'known_hosts').write_bytes(b'original pin')
        self.store.request_clean_removal(self.profile, root_reinstall_payload=digest)
        self.store.checkpoint(self.profile, stage='verified-clean',
                              result={'removed': True, 'verified_clean': True})
        self.store.finish_clean_removal(self.profile)
        saved = self.store.root_reinstall(self.profile)
        self.installer.root_reinstall_payload = digest
        self.installer._native_clean_install = True
        return saved

    def test_native_reinstall_tracks_upload_and_submission_without_changing_recovery(self):
        from cytv.root_passive import is_native_pending

        saved = self.resume_native_reinstall()

        def check_lineage(pending):
            step = self.store.root_reinstall(self.profile)
            self.assertIsNotNone(step)
            self.assertEqual((step.stage, step.payload, step.variant, step.pin),
                             ('installing', saved.payload, saved.variant, saved.pin))
            self.assertNotIn('recovery_protocol', pending)
            return step

        def upload(bundle):
            pending = self.store.pending(self.profile)
            self.assertEqual(pending['stage'], 'upload')
            self.assertNotIn('product_operation', pending)
            self.assertFalse(is_native_pending(pending))
            self.assertEqual(check_lineage(pending).operation, pending['diagnostic_id'])
            return '/tmp/cytv-product-' + 'a' * 32

        def submit(action, operation, stage):
            pending = self.store.pending(self.profile)
            self.assertEqual(action, 'native-install')
            self.assertTrue(is_native_pending(pending))
            self.assertEqual(check_lineage(pending).operation, operation)
            return {'state': 'recovery_required'}

        self.installer.upload_product = Mock(side_effect=upload)
        self.installer.product_action = Mock(side_effect=submit)
        with self.assertRaises(UserError) as caught:
            root_gate.install(self.installer, self.inventory)
        self.assertEqual(caught.exception.reason_code, 'pending-operation')
        self.installer.product_action.assert_called_once()
        self.assertEqual(self.store.root_reinstall(self.profile).stage, 'installing')

    def test_rejected_clean_handoff_leaves_no_pending_install(self):
        self.installer._native_clean_install=True
        self.installer.upload_product=Mock(return_value='/tmp/cytv-product-'+'a'*32)
        self.installer.product_action=Mock(return_value={'state':'recovery_required','code':'clean-handoff-refused'})
        with self.assertRaisesRegex(UserError, 'Installation has not started'):
            root_gate.install(self.installer,self.inventory)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(self.actions,[])

    def action(self,action,**kwargs):
        self.actions.append((action,kwargs))
        if self.failure==action:raise RuntimeError('interrupted '+action)
        if action=='install':
            self.assertTrue(kwargs['experimental']);stage=kwargs['bundle']
            manifest=json.loads(self.remote.uploads[stage+'/bundle.json'])
            raw=self.remote.uploads[stage+'/'+manifest['package']]
            contents=package.data_files(raw)
            self.assertIn(b'com.example.app',contents['usr/palm/applications/'+package.ROOT_APP+'/apps.js'])
            self.assertFalse(any('root-updater' in p for p in self.remote.uploads))
            return {'returnValue':True,'installed':package.ROOT_APP,'home_changed':False}
        if action=='status':return {'returnValue':True,'result':{'backend':BACKEND,'recovery':{'integrity_verified':self.failure!='integrity'},'effective':{'returnValue':True,'backend':BACKEND,'profiles':None,'stock_verified':self.failure!='stock-proof','mounted':False,'healthy':False,'guardian_pid':0}}}
        raise AssertionError(action)
    def activate(self):
        pending=self.store.pending(self.profile);self.assertEqual(pending['action'],'activate-root');self.assertEqual(pending['home_backend'],BACKEND);self.assertFalse(pending['requires_updater'])
        if self.failure=='activation':raise RuntimeError('activation interrupted')
        self.store.finish(self.profile)
        return True
    def test_c3_recovery_loads_verified_support_for_saved_connection_without_ipk(self):
        i = self.installer
        i.manifest = {}
        self.store.begin(self.profile, 'install', stage='setup', product_operation='a'*32,
                         release_sha='c'*64, bundle_sha='d'*64)
        pending = self.store.pending(self.profile)
        reply = json.dumps(dict(returnValue=True, operation='a'*32, token='b'*32, home_changed=False))
        with patch.object(package, 'verify_payload', return_value=self.manifest) as verify, \
                patch('cytv.root_install_recovery.run', return_value=reply) as support:
            self.assertEqual(root_gate.check_c3_setup(i, pending), 'b'*32)
            verify.assert_called_once_with(i.payload)
            self.assertEqual(support.call_args.args[3], ['check_c3_setup', 'c'*64, 'd'*64, '--product-operation', 'a'*32])
        self.assertTrue(self.remote.uploads)
        self.assertFalse(any(name.endswith('.ipk') for name in self.remote.uploads))

    def c3_status(self, verified, token):
        device = self.action('status')['result']
        device['intent'] = dict(enabled=False, token=token, phase='disabled' if verified else 'recovering')
        device['effective'].update(routing='compositor-keyfilter-v1', token=token, state='stopped',
                                   stopped=True, reason='explicit_off', stock_verified=verified,
                                   filter_installed=False, routing_active=False)
        return dict(returnValue=True, result=device)

    def test_c3_transient_boot_restore_requires_same_attempt_and_new_proof(self):
        self.installer.tv_info.update(modelName='OLED55C37LA', firmwareVersion='23.20.54',
                                      sdkVersion='9.2.1', home_backend_schema=3)
        self.installer.root_action = Mock(side_effect=[
            dict(returnValue=True, installed=package.ROOT_APP, home_changed=False),
            self.c3_status(False, '1'*32), self.c3_status(True, '1'*32)])
        self.assertTrue(root_gate.install(self.installer, self.inventory)['home_changed'])
        self.assertEqual([call.args[0] for call in self.installer.root_action.call_args_list],
                         ['install', 'status', 'status'])

    def prepare_c3_reinstall(self, final_token):
        from cytv import root_capabilities
        from cytv.checks import CheckList

        # Continuing a saved removal skips the optional desktop metadata read.
        self.resume_native_reinstall()
        info = self.installer.tv_info
        script = '/usr/lib/qml/KeyFilters/systemUi.js'
        entries = [dict(file=f'/usr/lib/qml/KeyFilters/key{i}.js', handler='key') for i in range(17)]
        entries.append(dict(file=script, handler='handleSystemKeys'))
        missing = dict(returnValue=True, settings={'defaultApps': {}})
        remote = Mock()
        remote.luna.side_effect = [
            dict(returnValue=False, errorCode=-1, errorText='Service does not exist: com.webos.service.systemprofile.'),
            dict(returnValue=True, modelName='OLED55C37LA', firmwareVersion='23.20.54', sdkVersion='9.2.1'),
            dict(returnValue=True, configs={'com.webos.surfacemanager.keyFilters': entries}),
            missing, missing,
        ]
        remote.run.side_effect = [
            json.dumps({'keyFilters': entries}),
            root_capabilities.C3_SYSTEM_UI_SHA256 + '  ' + script,
        ]
        with patch.object(root_capabilities, 'probe_native_home', return_value=None):
            root_capabilities.verify(remote, CheckList(), info, allow_compositor=True)
        self.assertEqual(info['root_c3_home']['destination'], 'factory-handler')

        self.installer.upload_product = Mock(return_value='/tmp/cytv-product-' + 'a'*32)
        result = dict(returnValue=True, installed=package.ROOT_APP, home_changed=False)
        self.installer.product_action = Mock(return_value=dict(state='complete', result=result))
        self.installer.root_action = Mock(side_effect=[
            self.c3_status(False, '1'*32), self.c3_status(True, final_token)])

    def test_c3_reinstall_uses_preflight_identity_for_delayed_stock_readback(self):
        self.prepare_c3_reinstall(final_token='1'*32)
        with patch('cytv.root_gate.time.sleep'):
            self.assertTrue(root_gate.install(self.installer, self.inventory)['home_changed'])
        self.installer.product_action.assert_called_once()
        self.assertEqual([call.args[0] for call in self.installer.root_action.call_args_list], ['status', 'status'])

    def test_c3_reinstall_retains_recovery_if_stock_proof_belongs_to_another_attempt(self):
        self.prepare_c3_reinstall(final_token='2'*32)
        self.installer.activate_root = Mock()
        with patch('cytv.root_gate.time.sleep'), self.assertRaisesRegex(UserError, 'C1 recovery'):
            root_gate.install(self.installer, self.inventory)
        self.installer.product_action.assert_called_once()
        self.installer.activate_root.assert_not_called()
        self.installer.outcome.packages_verified.assert_not_called()
        self.assertEqual(self.store.pending(self.profile)['stage'], 'setup')
        self.assertEqual(self.store.root_reinstall(self.profile).stage, 'installing')

    def test_intended_flow_personalizes_and_uses_only_native_component(self):
        result=root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual([a for a,_ in self.actions],['install','status']);self.assertTrue(result['home_changed']);self.assertFalse(result['updates_ready']);self.assertNotIn('beta',result);self.assertEqual(result['backend'],BACKEND)
        self.assertIsNone(self.store.pending(self.profile));self.installer.outcome.packages_verified.assert_called_once()
        self.assertIn(NOTICE,self.progress)
        self.assertEqual(self.remote.calls.count('LC_ALL=C df -Pk /tmp'), 1)
        self.assertTrue(self.remote.uploads)
        self.assertTrue(all(path.startswith('/tmp/cytv-c1-root-') for path in self.remote.uploads))
        marker=json.loads((self.store.device_dir(self.profile)/'installation.json').read_text());self.assertEqual(marker['home_backend'],BACKEND)
    def test_home_chooser_mode_records_mode_instead_of_activation(self):
        self.installer.home_manager='home-chooser'
        self.installer.activate_root=Mock(side_effect=AssertionError('Change Home must stay off'))
        def record():
            pending=self.store.pending(self.profile)
            self.assertEqual((pending['action'],pending['home_manager'],pending['home_backend']),('install','home-chooser',BACKEND))
            self.store.finish(self.profile)
            return {'installed':package.ROOT_APP,'home_changed':False,'launch_requested':False,'external_home':'home-chooser'}
        self.installer.record_home_manager=record
        result=root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual([a for a,_ in self.actions],['install','status'])
        self.assertEqual((result['external_home'],result['home_changed'],result['launch_requested'],result['backend']),
                         ('home-chooser',False,False,BACKEND))
        self.assertFalse(result['updates_ready'])
        self.assertNotIn('beta', result)
        self.installer.activate_root.assert_not_called()
        self.assertIsNone(self.store.pending(self.profile))
    def ramfs_remote(self):
        original = self.remote.run
        def run(command, timeout=30):
            if command == "LC_ALL=C stat -f -c '%t' /tmp":return '858458f6'
            if command == 'LC_ALL=C df -Pk /tmp':
                return 'Filesystem 1024-blocks Used Available Capacity Mounted on\nramfs 0 0 0 0% /tmp'
            if command == "LC_ALL=C stat -f -c '%t' /var/lib":return 'ef53'
            if command == 'LC_ALL=C cat /proc/meminfo':return 'MemAvailable: 1048576 kB\n'
            if 'CYTV_ROOT_STAGE_READY' in command:return 'CYTV_ROOT_STAGE_READY'
            return original(command, timeout=timeout)
        self.remote.run = run

    def test_ramfs_native_install_failure_retains_private_payload(self):
        from cytv.root_staging import ROOT
        self.ramfs_remote()
        self.failure = 'install'
        with self.assertRaisesRegex(RuntimeError, 'interrupted install'):
            root_gate.install(self.installer, self.inventory)
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['stage'], 'setup')
        self.assertTrue(pending['native_payload'].startswith(ROOT+'/cytv-c1-root-'))
        self.assertTrue(self.remote.uploads)
        self.assertTrue(all(path.startswith(pending['native_payload']+'/') for path in self.remote.uploads))
        self.installer.product_action.assert_not_called()
        self.installer.outcome.packages_verified.assert_not_called()

    def test_ramfs_native_success_uses_private_nested_directories_and_retires_exact_uploads(self):
        from cytv import root_staging
        self.ramfs_remote()
        with patch.object(root_staging, 'retire', wraps=root_staging.retire) as retire:
            result = root_gate.install(self.installer, self.inventory)
        self.assertTrue(result['home_changed'])
        retire.assert_called_once()
        remote, stage, files = retire.call_args.args
        self.assertIs(remote, self.remote)
        self.assertTrue(stage.startswith(root_staging.ROOT+'/cytv-c1-root-'))
        self.assertEqual(files, {path[len(stage)+1:]: raw for path, raw in self.remote.uploads.items()})
        nested = [command for command in self.remote.calls if isinstance(command, str) and 'mkdir -p' in command]
        self.assertTrue(nested)
        self.assertTrue(all(command.startswith('umask 077; mkdir -p ') for command in nested))
        self.assertTrue(all(call[2] == 0o600 for call in self.remote.calls if isinstance(call, tuple) and call[0] == 'upload'))
        self.assertIsNone(self.store.pending(self.profile))

    def test_ramfs_native_upload_failure_records_private_path_before_first_byte(self):
        from cytv.root_staging import ROOT
        self.ramfs_remote()
        def upload(path, data, mode=0o600):
            pending = self.store.pending(self.profile)
            self.assertTrue(pending['native_payload'].startswith(ROOT+'/cytv-c1-root-'))
            self.assertTrue(path.startswith(pending['native_payload']+'/'))
            raise OSError('upload interrupted')
        self.remote.upload = Mock(side_effect=upload)
        with self.assertRaisesRegex(OSError, 'upload interrupted'):
            root_gate.install(self.installer, self.inventory)
        self.remote.upload.assert_called_once()
        self.assertEqual(self.store.pending(self.profile)['stage'], 'upload')
        self.assertEqual(self.actions, [])

    def test_migrate_reinstall_and_unknown_resolution_refuse_before_effects(self):
        for migrate,reinstall in [(True,None),(False,'removed')]:
            with self.subTest(migrate=migrate,reinstall=reinstall),self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,migrate,reinstall)
        self.installer.tv_info['graphics_resolution']='unknown'
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual(self.remote.calls,[]);self.assertEqual(self.actions,[]);self.assertIsNone(self.store.pending(self.profile))

    budget_commands = ['LC_ALL=C df -Pk ' + path for path in ('/tmp', '/var/lib', '/media/developer/apps')]

    def test_native_replacement_checks_capacity_before_cleanup(self):
        for reply, reason in [('', 'tv-storage-unavailable'), ('fs 10000 10000 0 100% /shared', 'tv-storage-full')]:
            with self.subTest(reason=reason):
                self.remote.run = Mock(return_value=reply)
                self.installer.prepare_root_reinstall = Mock()
                with self.assertRaises(UserError) as caught:
                    root_gate.install(self.installer, self.inventory, reinstall='installed')
                self.assertEqual(caught.exception.reason_code, reason)
                self.installer.prepare_root_reinstall.assert_not_called()
                self.assertFalse(self.remote.uploads)
                self.assertIsNone(self.store.pending(self.profile))

    def test_confirmed_reinstall_verifies_removal_before_new_native_install(self):
        order = []
        def cleanup():
            self.assertEqual(self.remote.calls, self.budget_commands)
            self.installer._native_clean_install = True
            self.assertNotIn('_cytv_root_ramfs', vars(self.remote))
            order.append('cleanup')
        self.installer.prepare_root_reinstall = Mock(side_effect=cleanup)
        self.installer.preflight = Mock(side_effect=lambda **_: order.append('preflight'))
        self.installer.upload_product = Mock(return_value='/tmp/cytv-product-'+'a'*32)
        self.installer.product_action = Mock(side_effect=lambda *_, **__: (
            order.append('install') or {'state':'complete','result':{
                'returnValue':True,'installed':package.ROOT_APP,'home_changed':False}}))
        result = root_gate.install(self.installer, self.inventory, reinstall='installed')
        self.assertTrue(result['home_changed'])
        self.assertEqual(self.remote.calls, self.budget_commands * 2)
        self.assertEqual(order, ['cleanup', 'preflight', 'install'])
        self.installer.preflight.assert_called_once_with(install=True, home_interfaces=True, after_verified_removal=True)

    def test_corrupt_replacement_never_removes_retained_native_install(self):
        self.installer.prepare_root_reinstall = Mock()
        (self.folder/'runtime/c1-keyfilter-guard').write_bytes(b'changed')
        with self.assertRaises(UserError):
            root_gate.install(self.installer, self.inventory, reinstall='installed')
        self.installer.prepare_root_reinstall.assert_not_called()

    def test_unfinished_cleanup_never_submits_native_replacement(self):
        self.installer.prepare_root_reinstall = Mock(side_effect=UserError('Removal is not finished'))
        self.installer.preflight = Mock()
        with self.assertRaisesRegex(UserError, 'Removal is not finished'):
            root_gate.install(self.installer, self.inventory, reinstall='installed')
        self.assertEqual(self.remote.calls, self.budget_commands)
        self.assertIsNone(self.store.pending(self.profile))
        self.installer.preflight.assert_not_called()

    def test_reinstall_requires_verified_native_handoff_after_cleanup(self):
        self.installer.prepare_root_reinstall = Mock()
        self.installer.preflight = Mock()
        with self.assertRaises(UserError) as caught:
            root_gate.install(self.installer, self.inventory, reinstall='installed')
        self.assertEqual(caught.exception.reason_code, 'clean-handoff-refused')
        self.assertEqual(self.remote.calls, self.budget_commands)
        self.assertIsNone(self.store.pending(self.profile))
    def test_corrupt_payload_refuses_before_upload_or_pending(self):
        (self.folder/'runtime/c1-keyfilter-guard').write_bytes(b'changed')
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual(self.remote.calls,[]);self.assertIsNone(self.store.pending(self.profile))
    def test_backend_flags_native_hash_and_graphics_are_strict(self):
        release_path=self.folder/'release.json';original=json.loads(release_path.read_text())
        for field,value in [('home_backend','system-profile'),('experimental',False),('native_sha256','0'*64),('application_id','com.other.app')]:
            release_path.write_text(json.dumps(dict(original,**{field:value})));self.refresh()
            with self.subTest(field=field),self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
            self.assertEqual(self.remote.calls,[]);self.assertIsNone(self.store.pending(self.profile))
        release_path.write_text(json.dumps(original));self.refresh();self.manifest['root_backends'][BACKEND]['experimental']=1
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
    def test_unsafe_manifest_path_or_symlink_refuses_before_effects(self):
        manifest=json.loads((self.folder/'bundle.json').read_text());manifest['files']['../outside']='0'*64
        (self.folder/'bundle.json').write_text(json.dumps(manifest));self.manifest['files'][self.variant+'/bundle.json']=hashlib.sha256((self.folder/'bundle.json').read_bytes()).hexdigest()
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual(self.remote.calls,[]);self.assertIsNone(self.store.pending(self.profile))
    def test_failures_retain_exact_pending_and_never_retry_or_fall_back(self):
        for failure in ['install','integrity','activation']:
            self.failure=failure
            with self.subTest(failure=failure),self.assertRaises((RuntimeError,UserError)):root_gate.install(self.installer,self.inventory,False,None)
            pending=self.store.pending(self.profile);self.assertEqual(pending['home_backend'],BACKEND);self.assertFalse(pending['requires_updater']);self.assertNotIn('product_operation',pending)
            self.installer.product_action.assert_not_called();self.installer.upload_product.assert_not_called();self.installer.verify_root_updater.assert_not_called()
            self.store.finish(self.profile)
    def test_prior_pending_refuses_even_when_bundle_is_valid(self):
        self.store.begin(self.profile,'install',stage='uncertain');before=self.store.pending(self.profile)
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual(self.store.pending(self.profile),before);self.assertEqual(self.remote.calls,[])
    def test_bad_install_readback_never_activates(self):
        self.installer.root_action=Mock(return_value={'returnValue':True,'installed':package.ROOT_APP,'home_changed':True});self.installer.activate_root=Mock()
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.installer.activate_root.assert_not_called();self.assertIsNotNone(self.store.pending(self.profile))
    def test_720p_native_variant_selected_explicitly(self):
        contents=package.data_files((self.folder/self.ipk).read_bytes());app='usr/palm/applications/'+package.ROOT_APP+'/appinfo.json';info=json.loads(contents[app]);info['resolution']='1280x720';contents[app]=json.dumps(info).encode();(self.folder/self.ipk).write_bytes(package.ipk(package.ROOT_APP,'1.2.3',contents));release_path=self.folder/'release.json';release=json.loads(release_path.read_text());release['files']={name:hashlib.sha256(raw).hexdigest() for name,raw in contents.items()};release_path.write_text(json.dumps(release));self.variant='root-c1-720p';self.folder.rename(self.payload/self.variant);self.folder=self.payload/self.variant;self.refresh();self.installer.tv_info['graphics_resolution']='1280x720'
        result=root_gate.install(self.installer,self.inventory,False,None);self.assertEqual(result['backend'],BACKEND)

    def test_activation_launch_result_does_not_fabricate_duplicate_request(self):
        self.installer.activate_root=lambda:False
        result=root_gate.install(self.installer,self.inventory,False,None)
        self.assertIs(result['launch_requested'],False)
    def test_invalid_stock_proof_blocks_before_packages_verified_or_activation(self):
        self.failure='stock-proof';self.installer.activate_root=Mock()
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.installer.outcome.packages_verified.assert_not_called();self.installer.activate_root.assert_not_called();self.assertIsNotNone(self.store.pending(self.profile))
    def test_package_readback_identity_is_verified_before_upload(self):
        path=self.folder/self.ipk;contents=package.data_files(path.read_bytes());app='usr/palm/applications/'+package.ROOT_APP+'/appinfo.json';info=json.loads(contents[app]);info['id']='com.wrong.app';contents[app]=json.dumps(info).encode();path.write_bytes(package.ipk(package.ROOT_APP,'1.2.3',contents));self.refresh()
        with self.assertRaises(UserError):root_gate.install(self.installer,self.inventory,False,None)
        self.assertEqual(self.remote.calls,[]);self.assertIsNone(self.store.pending(self.profile))
    def removal_fixture(self):
        self.installer.verify_project_startup_removed=Mock()
        self.installer.installed_apps=Mock(return_value=[{'id':package.ROOT_APP}])
        self.installer.status=Mock(return_value={'deployment_stage':'uninstalled-state-retained'})
        def uninstall(full_project=False):
            self.assertIs(full_project,False);self.installer.installed_apps.return_value=[]
            return {'removed':package.ROOT_APP,'state_retained':'/var/lib/clean-your-tv-root'}
        self.installer.uninstall=Mock(side_effect=uninstall)
    def test_lone_native_root_full_removal_verifies_stock_and_absence(self):
        self.removal_fixture();result=root_gate.remove_project(self.installer)
        self.assertTrue(result['removed']);self.assertTrue(result['applications_services_startup_removed']);self.installer.uninstall.assert_called_once_with(full_project=False)
    def test_other_project_apps_refuse_full_removal_before_any_mutation(self):
        self.removal_fixture()
        for app in root_gate.PROJECT_APPS-{package.ROOT_APP}:
            self.installer.installed_apps.return_value=[{'id':package.ROOT_APP},{'id':app}]
            with self.subTest(app=app),self.assertRaises(UserError):root_gate.remove_project(self.installer)
        self.installer.uninstall.assert_not_called();self.assertEqual(self.actions,[]);self.assertEqual(self.remote.calls,[])
    def test_uncertain_prior_removal_never_resubmits(self):
        self.removal_fixture();self.store.begin(self.profile,'uninstall',stage='uncertain')
        with self.assertRaises(UserError):root_gate.remove_project(self.installer)
        self.installer.status.assert_called_once();self.installer.uninstall.assert_not_called();self.assertIsNotNone(self.store.pending(self.profile))
    def test_terminal_prior_removal_is_status_only_even_after_recovery_rollback(self):
        self.removal_fixture();self.store.begin(self.profile,'uninstall',stage='removing');self.installer.installed_apps.return_value=[]
        def status():
            self.store.finish(self.profile);return {'deployment_stage':'uninstalled-state-retained'}
        self.installer.status.side_effect=status;self.failure='integrity'
        result=root_gate.remove_project(self.installer);self.assertTrue(result['removed']);self.installer.uninstall.assert_not_called()
    def test_removal_postcheck_cannot_claim_stock_when_proof_is_missing(self):
        self.removal_fixture();self.failure='stock-proof'
        with self.assertRaises(UserError):root_gate.remove_project(self.installer)
        self.installer.uninstall.assert_called_once()
    def test_orphan_startup_hook_blocks_full_removal_success_with_empty_inventory(self):
        self.removal_fixture()
        self.installer.verify_project_startup_removed.side_effect=UserError('Project startup or service registrations remain. Removal is not complete.')
        with self.assertRaises(UserError):root_gate.remove_project(self.installer)
        self.assertEqual(self.installer.installed_apps.return_value,[])
        self.installer.verify_project_startup_removed.assert_called_once()
if __name__=='__main__':unittest.main()
