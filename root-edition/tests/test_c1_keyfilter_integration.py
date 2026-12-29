"""Build and LS2 boundaries of the mount-free C1 routing mode."""
import hashlib
import json
import os
import subprocess
import sys
from contextlib import ExitStack, contextmanager
from unittest.mock import patch
from pathlib import Path
import tempfile
import unittest
from test_c1_gate_bundle import load, static_arm

APPINFO = 'usr/palm/applications/com.cleanyourtv.root.preview/appinfo.json'


class KeyfilterIntegrationTests(unittest.TestCase):
    def test_factory_luna_sender_is_limited_to_embedded_recovery(self):
        p = load('provision')
        original = {'service':'Name='+p.NAME+'\nExec=/usr/bin/run-js-service -n '+str(p.SERVICE),
                    'role':json.dumps({'appId':p.NAME})}
        prior = p.plan(original, p.LEGACY_NODE_COMPOSITOR_CAPABILITIES)
        sender = 'com.palm.lunasend'
        self.assertNotIn(sender, json.loads(prior['client']))
        configured = p.plan(original, p.PALM_RECOVERY_CAPABILITIES)
        group, = json.loads(configured['client'])[sender]
        self.assertEqual(json.loads(configured['api'])[group],
                         [p.NAME+'/status', p.NAME+'/restore', p.NAME+'/boot', p.LEASE_NAME+'/c1AdapterStatus'])
        # The factory ActivityManager keeps a legacy role: only 'private'
        # methods are deliverable callbacks there (#410).
        lease = [p.LEASE_NAME+'/c1Lease', p.LEASE_NAME+'/c1Home']
        self.assertEqual(json.loads(prior['api'])['private'], lease)
        self.assertEqual(json.loads(configured['api'])['private'], lease + [p.NAME+'/boot'])
        self.assertEqual(json.loads(configured['api'])['all'], lease)
        self.assertEqual(json.loads(configured['api'])['activities.callbacks'], [p.NAME+'/boot'])
        for role in json.loads(configured['role'])['permissions']:
            self.assertIn(sender, role['inbound'])
        with patch.object(p,'LEGACY_NODE_BETA',True), patch.object(p,'secure') as read:
            read.return_value=json.dumps({'role':{'exeName':'/usr/bin/luna-send','type':'privileged'},
                                          'permissions':[{'service':sender}]}).encode()
            self.assertTrue(p.palm_recovery_supported())
            read.return_value=read.return_value.replace(b'luna-send',b'other')
            self.assertFalse(p.palm_recovery_supported())

    def test_embedded_selection_uses_observed_capabilities_without_version_allowlist(self):
        from runtime import c1_keyfilter
        for model, firmware, webos in (('W17M-observed', '06.10.75', '3.9.0'),
                                       ('unlisted-device', '99.0.1', '88.7.6')):
            marker = {'schema':4, 'backend':c1_keyfilter.BACKEND, 'experimental':True,
                      'routing':c1_keyfilter.ROUTING, 'native_sha256':'a'*64,
                      'admission':{'model':model, 'firmware':firmware, 'webos':webos,
                                   'target_sha256':'b'*64,
                                   'target':{'dev':1, 'ino':2, 'size':4096, 'mtime_ns':3}}}
            with self.subTest(model=model), patch.object(c1_keyfilter.os.path, 'lexists', return_value=True), \
                 patch.object(c1_keyfilter, 'secure', return_value=json.dumps(marker).encode()):
                self.assertEqual(c1_keyfilter.selection(), marker)

    def test_node012_bundle_grants_lease_to_legacy_private_bus(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            helper = root / 'guardian'
            helper.write_bytes(static_arm() + b'CYTV-QML-KEYFILTER-1\0')
            bundle = root / 'bundle'
            package = load('build').build(bundle, experimental_c1_keyfilter=helper, legacy_node_beta=True)
            from cytv.package import data_files
            metadata = json.loads(data_files(package.read_bytes())[APPINFO])
            self.assertIs(metadata.get('supportQuickStart'), True)
            subprocess.run([sys.executable, '-c',
                            "from deploy import verify_bundle; verify_bundle('.', allow_experimental=True)"],
                           cwd=bundle, check=True, capture_output=True)
            # Exercise the packaged files through the real secure reader and
            # prepare boundary. Only factory admission is modeled on the host.
            program = r"""
import hashlib, json, os, shutil, sys
from pathlib import Path
from unittest.mock import patch
from runtime import c1_keyfilter as backend, embedded_home as embedded
root = Path(sys.argv[1]); root.mkdir(mode=0o700)
schema = int(sys.argv[2])
(root/'runtime').mkdir(mode=0o700)
for name in (*embedded.ASSETS, embedded.RIBBON_ASSET, 'c1-keyfilter-guard'):
    target = root/'runtime'/name
    shutil.copyfile(Path('runtime')/name, target)
    target.chmod(0o700 if name == 'c1-keyfilter-guard' else 0o600)
guard = root/'runtime/c1-keyfilter-guard'
info = guard.stat()
admission = dict(model='capability-fixture', firmware='99.0.1', webos='88.7.6',
    target_sha256=embedded.W18H_COMPOSITOR_SHA256 if schema == 5 else 'b'*64,
    target=dict(dev=info.st_dev,ino=info.st_ino,
    size=info.st_size,mtime_ns=info.st_mtime_ns))
with patch.object(embedded, 'COMPOSITOR', guard), patch.object(embedded, 'matches', return_value=True), patch.object(backend, 'boot_identity', return_value='12345678-1234-1234-1234-123456789abc'):
    result = backend.prepare(root, hashlib.sha256(guard.read_bytes()).hexdigest(), admission, uid=os.getuid())
    assert result['schema'] == schema
    assert json.loads((root/'home-backend.json').read_text()) == result
    assert (root/'c1-keyfilter/config').read_bytes().startswith(b'CYTV-QML-KEYFILTER-1\n')
    # Existing size and metadata guards remain effective after packaging fix.
    asset = root/'runtime/embedded-home.js'
    for bad, mode in ((b'x'*(256*1024+1), 0o600), (b'unsafe writable source', 0o622)):
        asset.write_bytes(bad)
        asset.chmod(mode)
        try:
            backend.secure(asset, os.getuid(), 256*1024)
        except ValueError:
            pass
        else:
            raise AssertionError('Unsafe QML asset admitted')
"""
            for schema in (4, 5):
                prepared = subprocess.run(
                    [sys.executable, '-c', program, str(root/f'prepared-{schema}'), str(schema)],
                    cwd=bundle, capture_output=True, text=True)
                self.assertEqual(prepared.returncode, 0, prepared.stderr)
            self.assertEqual((bundle/'runtime/c1-ribbon-filter.js').read_bytes(),
                             b'var cytvC1Ribbon = true;\n' + (bundle/'runtime/c1-home-filter.js').read_bytes())
            release = json.loads((bundle/'release.json').read_bytes())
            deploy = load('deploy')
            self.assertTrue((bundle/deploy.BETA_MIGRATION_SCRIPT).is_file())
            self.assertNotIn(deploy.BETA_MIGRATION_SCRIPT, deploy.SUPPORT_FILES)
            provision = load('provision')
            original = {
                'service': '[D-BUS Service]\nName='+provision.NAME+'\nExec=/usr/bin/run-js-service -n '+str(provision.SERVICE),
                'role': json.dumps({'appId': provision.NAME}),
            }
            legacy = provision.plan(original, release['capabilities'])
            current = provision.plan(original, provision.COMPOSITOR_CAPABILITIES)
            legacy_api = json.loads(legacy['api'])
            self.assertEqual(legacy_api.pop('private'), [provision.LEASE_NAME+'/c1Lease', provision.LEASE_NAME+'/c1Home'])
            self.assertEqual(legacy_api, json.loads(current['api']))
            self.assertEqual({k: v for k, v in legacy.items() if k != 'api'},
                             {k: v for k, v in current.items() if k != 'api'})

    def test_new_bundle_selects_only_compositor_assets_and_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            helper = root / 'guardian'
            helper.write_bytes(static_arm())
            load('build').build(root / 'bundle', experimental_c1_keyfilter=helper)
            manifest = load('deploy').verify_bundle(root / 'bundle', allow_experimental=True)
            release = json.loads((root / 'bundle/release.json').read_bytes())
            self.assertEqual(release['routing'], 'compositor-keyfilter-v1')
            self.assertEqual(release['compositor_admission'],3)
            self.assertIn('c1-keyfilter-v1', release['capabilities'])
            for name in ('c1-keyfilter-guard', 'c1_keyfilter.py', 'c1-home-filter.js', 'c1_gate.py'):
                self.assertIn('runtime/' + name, manifest['files'])
            source = Path(__file__).resolve().parents[1] / 'runtime'
            for installed, filename in (('c1_keyfilter.py', 'compositor_home.py'),
                                        ('c1-home-filter.js', 'compositor-home-filter.js')):
                self.assertEqual((root / 'bundle/runtime' / installed).read_bytes(),
                                 (source / filename).read_bytes())
            self.assertNotIn('runtime/c1-home-gate', manifest['files'])
            from cytv.package import data_files
            package = next((root/'bundle').glob('*.ipk'))
            contents=data_files(package.read_bytes())
            self.assertIs(json.loads(contents[APPINFO]).get('supportQuickStart'), True)
            self.assertEqual(release['files'][APPINFO], hashlib.sha256(contents[APPINFO]).hexdigest())
            self.assertFalse('usr/palm/services/com.cleanyourtv.root.preview.service/compositor-home-lease.js' in contents,'private service inventory remains compatible with retained OTA workers')
            self.assertNotIn(b"require('./compositor-home-lease')",contents['usr/palm/services/com.cleanyourtv.root.preview.service/service.js'])
            services = json.loads(contents['usr/palm/services/com.cleanyourtv.root.preview.service/services.json'])
            self.assertEqual(services['services'], [{'name':'com.cleanyourtv.root.preview.service'}], 'developer IPK must only advertise application-prefixed services')
            with self.assertRaises(ValueError):
                load('deploy').verify_bundle(root / 'bundle')

    def test_lease_and_readonly_adapter_permissions_only_in_compositor_mode(self):
        provision = load('provision')
        original = {'service':'[D-BUS Service]\nName='+provision.NAME+'\nExec=/usr/bin/run-js-service -n ' + str(provision.SERVICE),
                    'role':json.dumps({'appId':provision.NAME}).encode()}
        normal = provision.plan(original, ['theme-receiver-v1','wallpaper-media-v1'])
        revised = provision.plan(original, ['theme-receiver-v1','wallpaper-media-v1','c1-keyfilter-v1'])
        role, api = (json.loads(revised[key]) for key in ('role', 'api'))
        broker = Path(__file__).resolve().parents[1] / 'service/test-c1-lease.cjs'
        result = subprocess.run(
            ['node', str(broker), '--warm-policy'], text=True, capture_output=True,
            input=json.dumps({'service': provision.LEASE_NAME, 'role': role, 'api': api}),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        senders = ['com.webos.surfacemanager', 'com.webos.starfish.keyfilters', 'com.webos.lunasend-*']
        self.assertEqual(role['allowedNames'].pop(), provision.LEASE_NAME)
        self.assertEqual(role['permissions'].pop(), {
            'service': provision.LEASE_NAME, 'inbound': senders, 'outbound': [],
        })
        self.assertEqual(api.pop('all'), [provision.LEASE_NAME+'/c1Lease', provision.LEASE_NAME+'/c1Home'])
        status_group = provision.LEASE_NAME+'.adapter-status'
        self.assertEqual(api.pop(status_group), [provision.LEASE_NAME+'/c1AdapterStatus'])
        clients = json.loads(revised['client'])
        self.assertEqual(clients.pop('com.webos.lunasend-*'), [status_group])
        self.assertEqual(provision.encoded(role), normal['role'])
        self.assertEqual(provision.encoded(clients), normal['client'])
        self.assertEqual(provision.encoded(api), normal['api'])
        self.assertEqual(revised['service'], normal['service'].replace(
            ('Name=' + provision.NAME).encode(), ('Name=' + provision.NAME + ';' + provision.LEASE_NAME).encode(),
        ))


class PrivateAliasProvisionTests(unittest.TestCase):
    @contextmanager
    def fixture(self):
        provision = load('provision')
        with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
            root=Path(folder); state=root/'state';state.mkdir();base=root/'ls2';service=state/'service';service.mkdir()
            files={key:base/sub/(provision.NAME+suffix) for key,sub,suffix in (('service','services.d','.service'),('role','roles.d','.service.json'),('client','client-permissions.d','.service.json'),('api','api-permissions.d','.api.json'))}
            original={'service':'[D-BUS Service]\nName='+provision.NAME+'\nExec=/usr/bin/run-js-service -n '+str(provision.SERVICE)+'\n','role':json.dumps({'appId':provision.NAME}),'client':'{}','api':'{}'}
            for key,path in files.items():path.parent.mkdir(parents=True,exist_ok=True);path.write_text(original[key]);path.chmod(0o600)
            (service/'services.json').write_text(json.dumps({'id':provision.NAME}))
            (state/'release.json').write_text(json.dumps({'capabilities':provision.COMPOSITOR_CAPABILITIES}))
            for name,value in {'STATE':state,'BASE':base,'FILES':files,'PRIVATE_SERVICE':service,'RUNNER':state/'run-recovery-service'}.items():stack.enter_context(patch.object(provision,name,value))
            stack.enter_context(patch.object(provision,'secure',side_effect=lambda path:path.read_bytes()))
            stack.enter_context(patch.object(provision,'prepare_private_service'))
            stack.enter_context(patch.object(provision,'manifest',return_value={'version':1}))
            stack.enter_context(patch.object(provision.os,'geteuid',return_value=0))
            stack.enter_context(patch.object(provision.os,'chown'))
            yield provision,state,base/'services.d'/(provision.LEASE_NAME+'.service'),original,files

    def test_shared_activation_is_snapshotted_and_exactly_restored(self):
        with self.fixture() as (p,state,alias,original,files):
            p.apply();saved=json.loads((state/'ls2-provision-snapshot.json').read_text())
            self.assertEqual(set(saved['files']),{str(path) for path in files.values()})
            self.assertEqual(saved['files'][str(files['service'])]['original'],original['service'])
            self.assertIn('Name='+p.NAME+';'+p.LEASE_NAME,files['service'].read_text());self.assertFalse(alias.exists())
            with patch.object(p,'disable_trials'),patch.object(p,'rpc',return_value={'returnValue':True,'result':{'returnValue':True,'result':'restored'}}),patch('system_permissions.remove'),patch('startup_hook.remove'):
                p.rollback();self.assertTrue(p.rollback()['already_rolled_back'])
            for key,path in files.items():self.assertEqual(path.read_text(),original[key])

    def test_shared_activation_pending_repair_uses_original_four_file_contract(self):
        with self.fixture() as (p,state,alias,original,files):
            p.apply();files['service'].write_text(original['service']);p.repair_pending(allow_original=True)
            self.assertIn('Name='+p.NAME+';'+p.LEASE_NAME,files['service'].read_text());self.assertFalse(alias.exists());p.repair_pending()

    def test_pending_repair_replays_each_saved_lease_policy(self):
        provision = load('provision')
        for capabilities in (provision.COMPOSITOR_CAPABILITIES, provision.LEGACY_NODE_COMPOSITOR_CAPABILITIES):
            with self.subTest(capabilities=capabilities), self.fixture() as (p,state,_,original,files):
                release = state/'release.json'
                release.write_text(json.dumps({'capabilities': capabilities}))
                p.apply()
                installed = files['api'].read_bytes()
                self.assertEqual('private' in json.loads(installed), capabilities == p.LEGACY_NODE_COMPOSITOR_CAPABILITIES)
                release.write_text(json.dumps({'capabilities': p.WALLPAPER_CAPABILITIES}))
                files['api'].write_text(original['api'])
                p.repair_pending(allow_original=True)
                self.assertEqual(files['api'].read_bytes(), installed)
                snapshot = json.loads((state/'ls2-provision-snapshot.json').read_bytes())
                self.assertEqual(snapshot['capabilities'], capabilities)

    def test_foreign_activation_names_or_changed_record_are_never_overwritten(self):
        with self.fixture() as (p,state,alias,original,files):
            foreign=original['service'].replace('Name='+p.NAME,'Name='+p.NAME+';foreign.service')
            files['service'].write_text(foreign)
            with self.assertRaises(ValueError):p.apply()
            self.assertEqual(files['service'].read_text(),foreign)
            files['service'].write_text(original['service']);p.apply();files['service'].write_text('concurrent edit')
            with patch.object(p,'rpc') as rpc,self.assertRaises(ValueError):p.rollback()
            rpc.assert_not_called();self.assertEqual(files['service'].read_text(),'concurrent edit')

    def test_updater_repairs_ordinary_registration_from_recorded_hashes(self):
        from types import SimpleNamespace
        from updater.device import Device

        with self.fixture() as (p, state, alias, original, files):
            (state/'release.json').write_text(json.dumps({'capabilities': p.WALLPAPER_CAPABILITIES}))
            p.apply()
            enrolled = files['service'].read_bytes()
            self.assertNotIn(p.LEASE_NAME.encode(), enrolled)
            self.assertFalse(alias.exists())
            device = Device.__new__(Device)
            device.code = Path(__file__).parents[1]
            device.root_state = state
            spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module: None))
            with patch('importlib.util.spec_from_file_location', return_value=spec), \
                 patch('importlib.util.module_from_spec', return_value=p), \
                 patch('updater.device.safe_bytes', side_effect=lambda path, **kwargs: path.read_bytes()), \
                 patch.object(p, 'refresh') as refresh, patch.object(p, 'rpc', return_value={'root': True}) as rpc:
                files['service'].write_text(original['service'])
                device.repair_registration()
                rpc.assert_called_once_with('status', retry_busy=True)
                self.assertEqual(files['service'].read_bytes(), enrolled)
                refresh.assert_called_once()
                files['service'].write_bytes(b'foreign registration')
                with self.assertRaisesRegex(ValueError, 'Root service registration conflict'):
                    device.repair_registration()
                rpc.assert_called_once_with('status', retry_busy=True)
                self.assertEqual(files['service'].read_bytes(), b'foreign registration')
                refresh.assert_called_once()
