"""Migration preserves installation data across retries and byte-exact rollback."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
provision_spec = importlib.util.spec_from_file_location('migration_provision', ROOT/'provision.py')
provision = importlib.util.module_from_spec(provision_spec)
provision_spec.loader.exec_module(provision)
migration_spec = importlib.util.spec_from_file_location('device_beta_startup_migration', ROOT/'beta_startup_migration.py')
migration = importlib.util.module_from_spec(migration_spec)
# The host test suite also imports runtime/provision.py under the bare name.
with patch.dict(sys.modules, {'provision': provision}):
    migration_spec.loader.exec_module(migration)


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.original = {'runtime/cli.py': b'old runtime', 'recovery-provision.json': b'old proof',
                         'recovery-provision.pending.json': b'old pending'}
        for name, raw in self.original.items():
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o600)
        (self.root/'startup-policy.json').write_text('{"version":2,"sources":{"tv":false,"youtube":true}}')
        self.preferences = (self.root/'startup-policy.json').read_bytes()
        self.targets = {'runtime/cli.py': (b'new runtime', 0o600), 'runtime/new.py': (b'new module', 0o600),
                        'recovery-provision.pending.json': (b'new pending', 0o600),
                        'recovery-provision.json': (b'new proof', 0o600)}
        self.tx = migration.Transaction(self.root, self.targets)
        def read(path):
            path = Path(path)
            if path.is_symlink():
                raise ValueError('Unsafe file')
            return path.read_bytes()
        context = patch.object(migration.p, 'secure', side_effect=read)
        context.start()
        self.addCleanup(context.stop)

    def verify(self):
        for name, (raw, mode) in self.targets.items():
            self.assertEqual((self.root/name).read_bytes(), raw)
            self.assertEqual((self.root/name).stat().st_mode & 0o777, mode)
        self.assertEqual((self.root/'startup-policy.json').read_bytes(), self.preferences)

    def test_publication_is_last_and_completed_retry_only_verifies(self):
        observed = []
        self.tx.apply(self.verify, checkpoint=observed.append)
        self.assertEqual(observed[-1], 'recovery-provision.json')
        with patch.object(migration.p, 'retained_repair_write', side_effect=AssertionError('completed retry wrote')):
            self.tx.apply(self.verify)
        self.assertEqual(self.tx.load()['phase'], 'complete')

    def test_every_interruption_can_resume_and_rollback_without_changing_settings(self):
        steps = ['readiness-revoked', *[n for n in self.targets if n != 'recovery-provision.json'], 'recovery-provision.json']
        for step in steps:
            def interrupt(current):
                if current == step:
                    raise InterruptedError('modeled process loss')
            with self.assertRaises(InterruptedError):
                self.tx.apply(self.verify, checkpoint=interrupt)
            self.tx.apply(self.verify)
            self.tx.rollback()
            for name, raw in self.original.items():
                self.assertEqual((self.root/name).read_bytes(), raw)
            self.assertFalse((self.root/'runtime/new.py').exists())
            self.assertEqual((self.root/'startup-policy.json').read_bytes(), self.preferences)
            # Fresh fixture for the next independent interruption case.
            import shutil
            shutil.rmtree(self.root/migration.BACKUP)
            (self.root/migration.JOURNAL).unlink()

    def test_explicit_reapply_after_rollback_reuses_the_original_inverse(self):
        self.tx.apply(self.verify)
        original = (self.root/migration.BACKUP/'runtime/cli.py').read_bytes()
        self.tx.rollback()
        self.tx.apply(self.verify)
        self.assertEqual((self.root/migration.BACKUP/'runtime/cli.py').read_bytes(), original)

    def test_live_and_backup_drift_are_rejected_before_publication(self):
        self.tx.prepare()
        for path in (self.root/'runtime/cli.py', self.root/migration.BACKUP/'runtime/cli.py'):
            original = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.tx.apply(self.verify)
            path.write_bytes(original)
        self.assertEqual((self.root/'recovery-provision.json').read_bytes(), b'old proof')

    def test_direct_rollback_accepts_only_authenticated_interrupted_write_prefixes(self):
        value = self.tx.prepare()
        target = self.root/'runtime/cli.py.root-preview-tmp'
        target.write_bytes(b'new runt')
        journal = self.root/(migration.JOURNAL+'.root-preview-tmp')
        journal.write_bytes(migration.p.encoded(dict(value, phase='published'))[:40])
        self.tx.rollback()
        self.assertEqual((self.root/'runtime/cli.py').read_bytes(), b'old runtime')
        self.assertFalse(target.exists())
        self.assertFalse(journal.exists())
        target.write_bytes(b'foreign')
        with self.assertRaisesRegex(ValueError, 'Interrupted migration member changed'):
            self.tx.rollback()

    def test_backup_crash_before_journal_is_recoverable_and_symlink_is_rejected(self):
        with patch.object(self.tx, 'save', side_effect=InterruptedError()):
            with self.assertRaises(InterruptedError):
                self.tx.prepare()
        self.tx.apply(self.verify)
        self.tx.rollback()
        link = self.root/'runtime/new.py'
        link.symlink_to(self.root/'startup-policy.json')
        with self.assertRaises(ValueError):
            self.tx.apply(self.verify)

class MigrationAdmissionTests(unittest.TestCase):
    def test_unstarted_removal_requires_exact_original_component_state(self):
        from copy import deepcopy
        from unittest.mock import Mock
        lease = {'id':'a'*32,'owner':'clean-removal','journal':'product-'+'b'*32+'.json','terminal':False}
        previous = {'id':'c'*32,'owner':'deploy','journal':'deploy.json','terminal':True}
        from installation import JOURNALS
        components = {name:None for name in JOURNALS}
        record = {'schema':1,'protocol':'clean-removal-v1','operation':'b'*32,'removal':'d'*32,
                  'lease':lease['id'],'stage':'requested','done':[],'packages':{},
                  'original':{'lease':previous,'components':components}}
        owner = Mock()
        owner.store.read.return_value = record
        with patch('installation.read_journal', return_value=None):
            self.assertEqual(migration.unstarted_removal(owner,lease,('b'*32,'d'*32)),record)
            for field,value in (('done',['original-writers-fenced']),('packages',{'app':{}}),
                                ('stage','package-removal'),('archives',[])):
                damaged=deepcopy(record);damaged[field]=value;owner.store.read.return_value=damaged
                with self.subTest(field=field),self.assertRaises(ValueError):
                    migration.unstarted_removal(owner,lease,('b'*32,'d'*32))
        owner.store.write.assert_not_called()

    def test_controls_restored_retry_restores_root_status_and_preserves_package(self):
        from contextlib import ExitStack, nullcontext
        from copy import deepcopy
        from unittest.mock import Mock
        import deploy
        from installation import JOURNALS

        with tempfile.TemporaryDirectory() as tmp, ExitStack() as patches:
            root = Path(tmp)
            prefs = root/'startup-policy.json'
            package = root/'appinfo.json'
            prefs.write_bytes(b'owner startup settings')
            package.write_bytes(b'existing app package')
            provision_lock = root/'provision.lock'
            provision_lock.touch(mode=0o600)
            def put(name, value):
                (root/name).write_bytes(provision.encoded(value))
                (root/name).chmod(0o600)

            installed = {'version': 1, 'app': deploy.APP, 'stage': 'installed-recovery-only'}
            put('deploy.json', dict(installed, stage='cancellation-admitted'))
            release = {'runtime_variant': 'node012-beta', 'home_backend': 'c1-native-gate',
                       'routing': 'compositor-keyfilter-v1', 'native_sha256': 'a'*64}
            put('release.json', release)
            put('bundle.json', {'files': {}})
            put('home-backend.json', {'native_sha256': 'a'*64})
            backend = (root/'home-backend.json').read_text()
            put('runtime-version.json', {'private': 'old'})
            original = {
                'service': '[D-BUS Service]\nName='+provision.NAME+'\nExec=/usr/bin/run-js-service -n '+str(provision.SERVICE)+'\n',
                'role': json.dumps({'appId': provision.NAME, 'allowedNames': ['*'], 'permissions': []}),
                'client': '{}', 'api': '{}',
            }
            capabilities = provision.COMPOSITOR_CAPABILITIES
            private = provision.plan(original, capabilities)
            files = {key: root/('registration-'+key) for key in original}
            snapshot = {'version': 1, 'service': provision.NAME, 'files': {}, 'capabilities': capabilities}
            for key, path in files.items():
                path.write_bytes(original[key].encode())
                path.chmod(0o644)
                snapshot['files'][str(path)] = {
                    'original': original[key], 'original_sha256': provision.sha(original[key].encode()),
                    'installed_sha256': provision.sha(private[key]), 'uid': os.geteuid(),
                    'gid': os.getegid(), 'mode': 0o644,
                }
            put('ls2-provision-snapshot.json', dict(snapshot, phase='rolled-back'))
            operation, removal = 'b'*32, 'd'*32
            selected = operation, removal
            owner = Mock()
            owner._lock = lambda **kwargs: nullcontext()
            records = {'operation': {'schema': 1, 'id': 'a'*32, 'owner': 'clean-removal',
                                     'journal': 'product-'+operation+'.json',
                                     'stage': 'controls-restored', 'terminal': False}}
            owner.status.side_effect = lambda: deepcopy(records['operation'])
            owner.store.read.side_effect = lambda key: deepcopy(records.get(key))
            owner.store.write.side_effect = lambda key, value: records.__setitem__(key, deepcopy(value))
            components = dict.fromkeys(JOURNALS)
            components['deploy'] = installed
            records['clean-removal-'+operation] = {
                'schema': 1, 'protocol': 'clean-removal-v1', 'operation': operation, 'removal': removal,
                'lease': 'a'*32, 'stage': 'controls-restored', 'packages': {},
                'done': ['original-writers-fenced', 'controls-restored'],
                'routes': {'mode': 'stock-compositor'}, 'fenced_components': components,
                'original': {'components': components}, 'native_restored_sha256': provision.sha(backend.encode())}
            records['owner-backup-'+operation] = {'provision': snapshot}
            records['routing-backup-'+operation] = {'home-backend.json': backend}

            def read_journal(path):
                return json.loads((root/path.name).read_bytes()) if path == JOURNALS['deploy'][0] else None
            def ready_manifest():
                return {'version': 1, 'mode': 'recovery-only',
                        'files': {str(root/'runtime-version.json'): provision.sha((root/'runtime-version.json').read_bytes())}}

            def targets(bundle, original, *, metadata, restore_controls):
                self.assertTrue(restore_controls)
                new = provision.encoded({'private': 'new'})
                proof = dict(original, files={str(root/'runtime-version.json'): provision.sha(new)})
                return {'release.json': (provision.encoded(release), 0o600),
                        'bundle.json': (provision.encoded({'files': {}}), 0o600),
                        'runtime-version.json': (new, 0o600),
                        'recovery-provision.pending.json': (provision.encoded(proof), 0o600),
                        'recovery-provision.json': (provision.encoded(proof), 0o600)}

            replies = {'status': lambda: {'root': all(path.read_bytes() == private[key] for key, path in files.items()),
                'result': {'returnValue': True, 'result': {'recovery': {'integrity_verified':
                    json.loads((root/'recovery-provision.json').read_bytes()) == ready_manifest()}}}},
                       'register': lambda: {'root': True, 'registered': True,
                                            'activityName': provision.NAME+'.recovery'}}
            patchers = (
                patch.object(provision, 'STATE', root),
                patch.object(provision, 'FILES', files),
                patch.object(provision, 'secure', side_effect=Path.read_bytes),
                patch.object(provision, 'manifest', side_effect=ready_manifest),
                patch.object(provision, 'rpc', side_effect=lambda method, **kwargs: replies[method]()),
                patch.object(provision, 'prepare_stock_home'),
                patch('startup_hook.install'),
                patch('deploy.require_device'), patch('deploy.require_node'), patch('deploy.verify_payload'),
                patch('package_identity.bootstrap_inventory'), patch('installation.Ownership', return_value=owner),
                patch('installation.read_journal', side_effect=read_journal),
                patch('runtime.c1_keyfilter.operation', return_value=nullcontext()),
                patch('runtime.c1_keyfilter.read_intent', return_value={'enabled': False, 'phase': 'disabled'}),
                patch.object(migration, 'verify_retired_runtime'),
                patch.object(migration, 'candidate_targets', side_effect=targets),
                patch.object(migration, 'require_quiescent'), patch.object(migration, 'ensure_stock_destination'),
            )
            for context in patchers:
                patches.enter_context(context)

            # A different registration and any package submission evidence
            # must fail before fencing or changing any application state.
            files['service'].write_bytes(b'foreign registration')
            with self.assertRaisesRegex(ValueError, 'registration changed'):
                migration.migrate(root, keep_removal=selected)
            files['service'].write_bytes(original['service'].encode())
            record = records['clean-removal-'+operation]
            record['packages'] = {deploy.APP: {'intent': 'remove'}}
            with self.assertRaisesRegex(ValueError, 'removal record changed'):
                migration.migrate(root, keep_removal=selected)
            record['packages'] = {}
            self.assertEqual(records['operation']['id'], 'a'*32)

            with patch.object(provision, 'refresh', side_effect=[InterruptedError('hub refresh'), {'returnValue': True}]) as refresh:
                with self.assertRaisesRegex(InterruptedError, 'hub refresh'):
                    migration.migrate(root, keep_removal=selected)
                self.assertEqual(files['service'].read_bytes(), private['service'])
                self.assertFalse(records['operation']['terminal'])
                self.assertEqual(json.loads((root/'recovery-provision.json').read_bytes())['mode'], 'startup-migration')
                self.assertEqual(migration.migrate(root, keep_removal=selected)['phase'], 'complete')
                self.assertEqual(migration.migrate(root, keep_removal=selected)['phase'], 'complete')
                self.assertEqual(refresh.call_count, 2)
            self.assertTrue(records['operation']['terminal'])
            self.assertEqual(records['operation']['owner'], 'beta-startup')
            self.assertEqual(records['beta-startup-preserved-'+operation], record)
            self.assertEqual(json.loads((root/'deploy.json').read_bytes()), installed)
            self.assertEqual(prefs.read_bytes(), b'owner startup settings')
            self.assertEqual(package.read_bytes(), b'existing app package')
            self.assertEqual(json.loads((root/'recovery-provision.json').read_bytes()), ready_manifest())

    def test_home_selection_has_one_submission_even_after_uncertain_reply(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(migration.p,'STATE',Path(tmp)), \
                patch.object(migration.p,'secure',side_effect=Path.read_bytes):
            absent={'returnValue':True,'settings':{'defaultApps':{'other':'kept'}}}
            stock={'returnValue':True,'settings':{'defaultApps':{'other':'kept','home':'com.webos.app.home'}}}
            with patch.object(migration.p,'rpc',side_effect=[absent,migration.p.RecoveryRPCError('timeout'),stock]):
                migration.ensure_stock_destination()
            with patch.object(migration.p,'rpc',return_value=stock) as rpc:
                migration.ensure_stock_destination()
                rpc.assert_called_once_with('home-read')
            with patch.object(migration.p,'rpc',return_value=absent) as rpc:
                with self.assertRaisesRegex(ValueError,'unverified'):
                    migration.ensure_stock_destination()
                rpc.assert_called_once_with('home-read')

    def test_wrapper_resumes_between_release_and_bundle_writes_from_original_backup(self):
        from contextlib import nullcontext
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            release={'runtime_variant':'node012-beta','home_backend':'c1-native-gate',
                     'routing':'compositor-keyfilter-v1','native_sha256':'a'*64}
            proof={'files':{},'version':1,'mode':'recovery-only'}
            for name,value in (('release.json',release),('bundle.json',{'old':True}),
                               ('home-backend.json',{}),('deploy.json',{'stage':'installed-recovery-only'}),
                               ('recovery-provision.json',proof)):
                (root/name).write_bytes(migration.p.encoded(value));(root/name).chmod(0o600)
            (root/'provision.lock').touch(mode=0o600)
            from types import SimpleNamespace
            owner=SimpleNamespace(_lock=lambda **kwargs:nullcontext(),status=Mock(),store=Mock())
            current=[{'schema':1,'id':'a'*32,'owner':'deploy','journal':'deploy.json',
                      'stage':'installed-recovery-only','terminal':True}]
            owner.status.side_effect=lambda:dict(current[0])
            owner.store.write.side_effect=lambda name,value:current.__setitem__(0,dict(value)) if name=='operation' else None
            def targets(bundle,original,metadata):
                # Resumption must see exact old source metadata despite live drift.
                self.assertEqual(json.loads((metadata/'bundle.json').read_bytes()),{'old':True})
                self.assertEqual(json.loads((metadata/'release.json').read_bytes()),release)
                return {'release.json':(migration.p.encoded(dict(release,native_sha256='b'*64)),0o600),
                        'bundle.json':(b'{"new":true}',0o600),
                        'recovery-provision.json':(b'{"ready":true}',0o600)}
            original_write=migration.p.retained_repair_write
            failed=[False]
            def interrupted(path,*args,**kwargs):
                result=original_write(path,*args,**kwargs)
                if path==root/'release.json' and not failed[0]:
                    failed[0]=True
                    raise InterruptedError('after release write')
                return result
            with patch.object(migration.p,'STATE',root),patch.object(migration.p,'secure',side_effect=Path.read_bytes), \
                    patch('deploy.require_device'),patch('deploy.require_node'),patch('deploy.verify_payload'), \
                    patch('package_identity.bootstrap_inventory') as inventory,patch('installation.Ownership',return_value=owner), \
                    patch('runtime.c1_keyfilter.operation',return_value=nullcontext()), \
                    patch('runtime.c1_keyfilter.read_intent',return_value={'enabled':False,'phase':'disabled'}), \
                    patch.object(migration.p,'manifest',return_value=proof),patch.object(migration.p,'prepare_stock_home'), \
                    patch.object(migration,'candidate_targets',side_effect=targets), \
                    patch.object(migration,'require_quiescent') as quiet,patch.object(migration,'ensure_stock_destination'), \
                    patch.object(migration,'verify_status'):
                with patch.object(migration.p,'retained_repair_write',side_effect=interrupted):
                    with self.assertRaises(InterruptedError):migration.migrate(root)
                self.assertEqual(migration.migrate(root)['phase'],'complete')
                self.assertEqual(inventory.call_count,1)
                self.assertEqual(quiet.call_count,2)
                self.assertTrue(current[0]['terminal'])
                self.assertNotEqual(current[0]['id'],'a'*32)


if __name__ == '__main__':
    unittest.main()
