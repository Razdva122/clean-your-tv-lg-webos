"""Computer bootstrap orchestration; only SSH is replaced by an in-memory TV."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from cytv import operations, package, state
from cytv.errors import UserError


class Remote:
    def __init__(self, root=True, confirmed=True):
        self.root, self.confirmed, self.calls = root, confirmed, []

    def run(self, command, **kwargs):
        self.calls.append(('run', command))
        if command == "LC_ALL=C stat -f -c '%t' /tmp":return 'ef53'
        if command.startswith('LC_ALL=C df -Pk '):
            return 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/test 10000000 0 10000000 0% /shared'
        if 'CYTV_PYTHON_READY' in command:return 'CYTV_PYTHON_READY'
        if 'CYTV_SYSTEM_ROOT_READY' in command:
            return 'CYTV_SYSTEM_ROOT_READY' if self.root else ''
        if 'setup-system-updater.py' in command:
            return json.dumps({'installed': self.confirmed})
        return ''

    def upload(self, path, raw, mode=0o600):
        self.calls.append(('upload', path, raw, mode))

    def luna(self, uri, payload, **kwargs):
        self.calls.append(('luna', uri, payload))
        return {'returnValue':True, 'result':None}


class SystemBootstrapTests(unittest.TestCase):
    def test_cleanup_streams_fixed_source_without_exceeding_ssh_command_limit(self):
        from unittest.mock import MagicMock
        from cytv.system_updater_remove import SCRIPT, COMMAND
        remote = Remote()
        remote.run = MagicMock(return_value='{"present":false}')
        installer = self.installer(remote)
        installer._python = lambda: '/opt/bin/python3'
        self.assertEqual(installer.system_updater_cleanup('status'), {'present':False})
        args, options = remote.run.call_args
        self.assertLess(len(args[0]), 8000)
        self.assertIn('/opt/bin/python3', args[0])
        self.assertEqual(options['data'], SCRIPT.encode())
        self.assertEqual(options['timeout'], 60)
        self.assertLess(len(COMMAND), 1024)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name).resolve()
        self.payload = self.path/'payload'
        bundle = self.payload/'system-updater'
        bundle.mkdir(parents=True)
        files={'setup-system-updater.py':b'# setup', 'system-updater.ipk':package.ipk('com.cleanyourtv.system.updater', '0.0.1', {'usr/palm/applications/com.cleanyourtv.system.updater/appinfo.json': b'{}'}), 'system_updater/core.py':b'# core'}
        for name, raw in files.items():
            target=bundle/name;target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes(raw)
        (bundle/'bundle.json').write_text(json.dumps({'schema':1,'supervisor':1,'files':{n:hashlib.sha256(b).hexdigest() for n,b in files.items()}}))
        self.store=state.Store(self.path/'state')
        self.profile=state.target('192.0.2.10','root')

    def installer(self, remote):
        return operations.Installer(remote,self.store,self.profile,self.payload,{},progress=lambda _:None)

    def test_native_bootstrap_does_not_leave_bytecode_in_verified_staging(self):
        import shlex,subprocess,sys
        from unittest.mock import patch
        work=self.path/'native-stage';work.mkdir()
        (work/'dependency.py').write_text('value=True')
        entry=work/'setup-system-updater.py'
        entry.write_text("import json,sys;from pathlib import Path;sys.path.insert(0,str(Path(__file__).parent));import dependency;print(json.dumps({'installed':dependency.value}))")
        remote=Remote();original=remote.run
        def run(command,**kwargs):
            if 'setup-system-updater.py' not in command:return original(command,**kwargs)
            args=shlex.split(command);index=next(i for i,a in enumerate(args) if a.endswith('/setup-system-updater.py'))
            return subprocess.check_output([*args[:index],str(entry)],text=True)
        remote.run=run
        installer=self.installer(remote)
        with patch.object(installer,'_python',return_value=sys.executable):
            self.assertTrue(installer.enable_system_updates()['installed'])
        self.assertFalse((work/'__pycache__').exists(),'Native bootstrap created an unclassified cache that blocks full removal')

    def test_compositor_refuses_standard_bootstrap_before_staging_or_provisioning(self):
        from unittest.mock import patch
        remote = Remote()
        installer = self.installer(remote)
        with patch.object(installer, 'native_root_present', return_value=True), \
                self.assertRaisesRegex(UserError, 'unavailable'):
            installer.enable_system_updates()
        self.assertFalse(remote.calls)
        self.assertIsNone(self.store.pending(self.profile))

    def test_bootstrap_uploads_verified_bundle_without_reinstalling_home(self):
        remote=Remote();result=self.installer(remote).enable_system_updates()
        self.assertTrue(result['installed'])
        uploads=[c for c in remote.calls if c[0]=='upload']
        self.assertEqual(len(uploads),4)
        self.assertTrue(all(c[3]==0o600 for c in uploads))
        command=next(c[1] for c in remote.calls if c[0]=='run' and 'setup-system-updater.py' in c[1])
        self.assertIn('--edition root --device --apply',command)
        self.assertFalse(any(c[0]=='luna' and '/install' in c[1] for c in remote.calls))
        self.assertIsNone(self.store.pending(self.profile))

    def test_explicit_disabled_completion_unlocks_separate_bootstrap_and_keeps_original(self):
        from unittest.mock import MagicMock
        self.store.begin(self.profile,'activate-root',stage='enable',product_operation='a'*32,baseline_sha='b'*64)
        original=self.store.pending(self.profile)
        remote=Remote();inst=self.installer(remote)
        with self.assertRaisesRegex(UserError,'unresolved'):inst.enable_system_updates()
        self.assertEqual(remote.calls,[])
        # Eligibility itself is exercised with real journals/locks in Root proof tests.
        inst.observe_recovery=MagicMock(return_value={'can_resume_root_setup':True})
        self.assertEqual(inst.finish_root_setup_disabled()['home_control'],'disabled')
        self.assertEqual(remote.calls,[])
        archived=list(self.store.device_dir(self.profile).glob('recovery-*.json'))
        self.assertEqual(json.loads(archived[0].read_text())['previous'],original)
        self.assertTrue(inst.enable_system_updates()['installed'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(json.loads(archived[0].read_text())['previous'],original)
        self.assertFalse(any(c[0]=='luna' or c[0]=='run' and ' enable' in c[1] for c in remote.calls))

    def test_ramfs_low_ram_stops_before_receipt_or_upload(self):
        remote = Remote()
        original = remote.run
        def run(command, **kwargs):
            if command == "LC_ALL=C stat -f -c '%t' /tmp":return '858458f6'
            if command == "LC_ALL=C stat -f -c '%t' /var/lib":return 'ef53'
            if command == 'LC_ALL=C df -Pk /tmp':
                return 'Filesystem 1024-blocks Used Available Capacity Mounted on\nramfs 0 0 0 0% /tmp'
            if command == 'LC_ALL=C cat /proc/meminfo':return 'MemAvailable: 1 kB\n'
            if 'CYTV_ROOT_STAGE_READY' in command:return 'CYTV_ROOT_STAGE_READY'
            return original(command, **kwargs)
        remote.run = run
        with self.assertRaises(UserError) as caught:
            self.installer(remote).enable_system_updates()
        self.assertEqual(caught.exception.reason_code, 'tv-storage-full')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(any(call[0] == 'upload' for call in remote.calls))
        self.assertFalse(any(call[0] == 'run' and 'setup-system-updater.py' in call[1] for call in remote.calls))

    def test_unrooted_or_corrupt_bundle_never_uploads(self):
        remote=Remote(root=False)
        with self.assertRaisesRegex(UserError,'root'):self.installer(remote).enable_system_updates()
        self.assertFalse(any(c[0]=='upload' for c in remote.calls))
        (self.payload/'system-updater/system_updater/core.py').write_bytes(b'tampered')
        remote=Remote()
        with self.assertRaisesRegex(UserError,'integrity'):self.installer(remote).enable_system_updates()
        self.assertFalse(remote.calls)

    @unittest.skipUnless(os.name == 'posix', 'macOS/POSIX payload aliases')
    def test_packaged_payload_root_alias_is_supported(self):
        # PyInstaller uses a Frameworks -> Resources alias in macOS apps;
        # one-file extraction may also use macOS /var -> /private/var.
        framework = self.path/'Frameworks'
        framework.mkdir()
        alias = framework/'payload'
        alias.symlink_to(self.payload, target_is_directory=True)
        remote = Remote()
        installer = operations.Installer(remote, self.store, self.profile, alias, {}, progress=lambda _: None)
        self.assertTrue(installer.enable_system_updates()['installed'])
        self.assertTrue(any(c[0] == 'upload' for c in remote.calls))

    @unittest.skipUnless(os.name == 'posix', 'POSIX symlink tampering')
    def test_link_inside_payload_is_rejected_before_tv_access(self):
        target = self.payload/'system-updater/system_updater/core.py'
        external = self.path/'external.py'
        external.write_bytes(target.read_bytes())
        target.unlink()
        target.symlink_to(external)
        remote = Remote()
        with self.assertRaisesRegex(UserError, 'integrity'):
            self.installer(remote).enable_system_updates()
        self.assertFalse(remote.calls)

    def test_single_tile_rooted_no_root_resumes_only_unchanged_original(self):
        from unittest.mock import patch
        self.profile=state.target('192.0.2.10','no-root',connection='root-ssh')
        metadata=self.payload/'system-updater/bundle.json'
        fields=json.loads(metadata.read_text());fields['product_schema']=2
        metadata.write_text(json.dumps(fields))
        remote=Remote(confirmed=False)
        inst=self.installer(remote);inst.manifest['single_tile']={'version':'2.0.0'}
        with self.assertRaisesRegex(UserError,'confirmed'):inst.enable_system_updates()
        prior=self.store.pending(self.profile)
        self.assertEqual(prior['bootstrap_digest'],hashlib.sha256(json.dumps(fields,sort_keys=True,separators=(',',':')).encode()).hexdigest())
        before=len(remote.calls)
        original=remote.run
        def continued(command,**options):
            if 'setup-system-updater.py' in command:
                self.assertIn('--resume',command)
                self.assertIn(prior['support_upload'],command)
                if not remote.confirmed:raise RuntimeError('unknown submission outcome')
                return json.dumps({'installed':True,'edition':'no-root','setup_id':prior['diagnostic_id']})
            return original(command,**options)
        remote.run=continued
        with patch('cytv.system_bootstrap.retained_stage',return_value=prior['support_upload']):
            with self.assertRaisesRegex(RuntimeError,'unknown submission'):
                inst.enable_system_updates()
            self.assertEqual(self.store.pending(self.profile),prior)
            metadata.write_text(json.dumps(dict(fields,engine_version='2.0.1')))
            with self.assertRaisesRegex(UserError,'integrity'):inst.enable_system_updates()
            metadata.write_text(json.dumps(fields))
            remote.confirmed=True
            self.assertTrue(inst.enable_system_updates()['installed'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(any(call[0]=='upload' for call in remote.calls[before:]))

    def test_homebrew_recovers_partial_supervisor_upload_with_original_identity(self):
        import shlex
        from unittest.mock import patch

        profile = state.target('localhost', 'no-root', connection='root-ssh')
        metadata = self.payload / 'system-updater/bundle.json'
        bundle = json.loads(metadata.read_text())
        bundle['product_schema'] = 2
        metadata.write_text(json.dumps(bundle))
        pin = hashlib.sha256(json.dumps(bundle, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        staging = '/tmp/cytv-system-updater-' + 'a' * 32
        self.store.begin(profile, 'enable-system-updates', stage='upload', bootstrap_digest=pin,
                         support_upload=staging)
        setup = self.store.pending(profile)['diagnostic_id']
        remote = Remote()
        run = remote.run

        def tv_run(command, **options):
            if 'setup-system-updater.py' in command:
                args = shlex.split(command)
                self.assertIn(staging, args)
                self.assertIn('--apply', args)
                self.assertNotIn('--resume', args)
                self.assertEqual(args[args.index('--setup-id') + 1], setup)
                self.assertEqual(self.store.pending(profile)['stage'], 'setup')
                return json.dumps({'edition': 'no-root', 'installed': True, 'setup_id': setup})
            return run(command, **options)

        remote.run = tv_run
        installer = operations.Installer(remote, self.store, profile, self.payload, {},
                                         progress=lambda _: None, homebrew_entry=True)
        with patch('cytv.system_bootstrap.retained_stage', return_value=staging) as retained:
            self.assertEqual(installer.enable_system_updates()['setup_id'], setup)
            self.assertTrue(retained.call_args.kwargs['allow_partial'])
        self.assertIsNone(self.store.pending(profile))

    @unittest.skipUnless(os.name == 'posix', 'TV staging verifier requires POSIX ownership, modes and nofollow')
    def test_reused_root_upload_rejects_changed_bytes_extra_files_and_links(self):
        import subprocess,sys
        from cytv.system_bootstrap import VERIFY
        # Non-root host fixture substitutes only the TV UID and parent chain.
        verify=VERIFY.replace('os.geteuid()!=0','False').replace('info.st_uid!=0','info.st_uid!=os.geteuid()')
        verify=verify.replace('reversed(stage.parents)','[stage.parent]')
        stage=self.path/'retained';stage.mkdir(mode=0o700)
        child=stage/'code';child.mkdir(mode=0o700)
        file=child/'setup';file.write_bytes(b'expected')
        expected=json.dumps({'code/setup':[8,hashlib.sha256(b'expected').hexdigest()]}).encode()
        def check(*args):return subprocess.run([sys.executable,'-I','-B','-c',verify,str(stage),*args],input=expected,capture_output=True)
        self.assertEqual(check().stdout,b'verified\n')
        file.write_bytes(b'modified')
        self.assertNotEqual(check().returncode,0)
        self.assertNotEqual(check('partial').returncode,0)
        file.write_bytes(b'expected');(stage/'extra').mkdir(mode=0o700)
        self.assertNotEqual(check().returncode,0)
        (stage/'extra').rmdir();(stage/'link').symlink_to(file)
        self.assertNotEqual(check().returncode,0)
        (stage/'link').unlink();file.unlink()
        self.assertNotEqual(check().returncode,0)
        self.assertEqual(check('partial').stdout,b'verified\n')
        child.rmdir();stage.rmdir()
        self.assertEqual(check().stdout,b'absent\n')

    def test_unconfirmed_bootstrap_retains_receipt_and_blocks_retry(self):
        remote=Remote(confirmed=False)
        with self.assertRaisesRegex(UserError,'confirmed'):self.installer(remote).enable_system_updates()
        self.assertEqual(self.store.pending(self.profile)['action'],'enable-system-updates')
        before=len(remote.calls)
        with self.assertRaisesRegex(UserError,'unresolved'):self.installer(remote).enable_system_updates()
        self.assertEqual(len(remote.calls),before)

    def test_ramfs_bootstrap_reply_lost_retries_verified_retirement_before_finish(self):
        from unittest.mock import patch, Mock
        from cytv import root_staging
        stage = root_staging.ROOT + '/cytv-system-updater-' + 'b' * 32
        remote = Remote(confirmed=False)
        inst = self.installer(remote)
        with patch.object(root_staging, 'create', return_value=stage), self.assertRaises(UserError):
            inst.enable_system_updates()
        pending = self.store.pending(self.profile)
        expected = {call[1][len(stage) + 1:]: hashlib.sha256(call[2]).hexdigest()
                    for call in remote.calls if call[0] == 'upload'}
        self.assertEqual(pending['staging_digests'], expected)
        inst = self.installer(remote)
        inst.system_updater_cleanup = Mock(return_value={'present': True, 'bootstrap_complete': True, 'disabled': False})
        with patch.object(root_staging, 'retire', side_effect=[UserError('retirement lost'), None]) as retire:
            inst.status(read_only=True)
            retire.assert_not_called()
            with self.assertRaisesRegex(UserError, 'retirement lost'):
                inst.status()
            self.assertEqual(self.store.pending(self.profile), pending)
            self.assertEqual(inst.status()['reconciled'], 'system-updater-bootstrap-verified')
            retire.assert_called_with(remote, stage, digests=expected)
        self.assertIsNone(self.store.pending(self.profile))

    def test_lost_bootstrap_reply_reconciles_only_verified_complete_setup(self):
        from unittest.mock import MagicMock
        for complete in (False,True):
            with self.subTest(complete=complete):
                self.store.begin(self.profile,'enable-system-updates',stage='setup')
                inst=self.installer(Remote())
                inst.system_updater_cleanup=MagicMock(return_value={'present':True,'bootstrap_complete':complete,'disabled':False})
                result=inst.status()
                self.assertEqual(result['reconciled'],'system-updater-bootstrap-verified' if complete else None)
                self.assertEqual(self.store.pending(self.profile) is None,complete)
                if not complete:self.store.finish(self.profile)

    def test_single_tile_host_reconciles_only_its_own_verified_bootstrap(self):
        from unittest.mock import Mock
        self.profile=state.target('192.0.2.10','no-root',connection='root-ssh')
        inst=self.installer(Remote())
        marker = self.store.device_dir(self.profile) / 'update-setup-needed.json'
        marker.write_text('{}')
        self.store.begin(self.profile,'enable-system-updates',stage='setup',bootstrap_digest='b'*64)
        report=dict(present=True,bootstrap_complete=True,disabled=False,ownership_verified=True,
                    edition='no-root',product_schema=2,bootstrap_digest='b'*64,setup_id=self.store.pending(self.profile)['diagnostic_id'])
        for bad in (dict(report,setup_id='f'*32),dict(report,edition='root'),dict(report,bootstrap_digest='e'*64),dict(report,product_schema=1)):
            inst.system_updater_cleanup=Mock(return_value=bad)
            self.assertIsNone(inst.status()['reconciled'])
            self.assertTrue(self.store.pending(self.profile))
            self.assertTrue(marker.exists())
        inst.system_updater_cleanup=Mock(return_value=report)
        self.assertEqual(inst.status()['reconciled'],'system-updater-bootstrap-verified')
        self.assertFalse(marker.exists())
        self.assertIsNone(self.store.pending(self.profile))

    def test_verified_not_started_bootstrap_releases_local_receipt(self):
        from unittest.mock import MagicMock
        self.store.begin(self.profile,'enable-system-updates',stage='setup')
        inst=self.installer(Remote())
        inst.system_updater_cleanup=MagicMock(return_value={'present':False})
        result=inst.status()
        self.assertEqual(result['reconciled'],'system-updater-not-started')
        self.assertIsNone(self.store.pending(self.profile))

    def test_pair_without_edition_updater_does_not_start_generation_one_bootstrap(self):
        self.profile = state.target('localhost', 'no-root', connection='root-ssh')
        remote = Remote()
        installer = self.installer(remote)
        installer.installed_apps = lambda: [{'id': operations.HOME}, {'id': operations.HELPER}]
        with self.assertRaisesRegex(UserError, 'Updater'):
            installer.enable_system_updates()
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(remote.calls)
        installer.installed_apps = lambda: [{'id': 'com.cleanyourtv.updater'}]
        self.assertTrue(installer.enable_system_updates()['installed'])

    def test_tv_removal_program_compiles_on_the_installer_host(self):
        from cytv.system_updater_remove import SCRIPT
        compile(SCRIPT, 'system-updater-remove.py', 'exec')

    @unittest.skipUnless(os.name == 'posix', 'TV ownership fence requires flock and POSIX file descriptors')
    def test_cancelled_fence_needs_completed_no_root_owner_and_no_supervisor(self):
        from cytv.system_updater_remove import SCRIPT
        ns = {'__name__': 'test'}
        exec(SCRIPT, ns)
        supervisor = self.path / 'supervisor'
        owner = self.path / 'clean-your-tv-installation'
        for directory in (owner, supervisor):
            directory.mkdir()
        (owner/'ownership.lock').touch()
        journal = 'no-root-' + 'a'*32 + '.json'
        lease = dict(schema=1, owner='no-root', stage='reserved', terminal=False, journal=journal, id='b'*32)
        (owner/'operation.json').write_text(json.dumps(lease))
        binding = dict(schema=1, protocol='no-root-root-handoff-v1', operation='a'*32,
                       lease=lease['id'], effects_started=True, completed=True)
        marker = supervisor/'bootstrap.json'
        marker.write_text(json.dumps({'phase':'cancellation-admitted'}))
        def check(action='status-no-root'):
            return ns['operate'](action, state=supervisor, base=self.path/'ls2', hook=self.path/'hook',
                                 installed=self.path/'apps', proc=self.path)
        for changes in (dict(completed=False), dict(revoked=True), dict(lease='c'*32)):
            (owner/journal).write_text(json.dumps(dict(binding, **changes)))
            with self.assertRaises(ValueError):
                check()
        (owner/journal).write_text(json.dumps(binding))
        with self.assertRaises(ValueError):
            check('status')
        self.assertEqual(check(), {'present': False})
        self.assertTrue(marker.exists())
        import fcntl
        from unittest.mock import patch
        with (owner/'ownership.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                check()
        with patch.dict(ns, processes=lambda *_: [(1, '1', True)]):
            with self.assertRaises(ValueError):
                check()
        for unexpected in (self.path/'hook', supervisor/'registration.json'):
            unexpected.touch()
            with self.assertRaises(ValueError):
                check()
            unexpected.unlink()
        marker.write_text(json.dumps({'phase':'submitting-supervisor'}))
        with self.assertRaises(ValueError):
            check()

    @unittest.skipUnless(os.name == 'posix', 'Supervisor ownership locks and journals require POSIX')
    def test_signed_pair_setup_reconciles_verified_standalone_removal(self):
        from unittest.mock import patch
        from cytv import root_staging, system_updater_remove
        from homebrew.transition.components import bind_text
        # Run the same identity projection as the clean CLI against real journals.
        source = bind_text('cytv/system_updater_remove.py', Path(system_updater_remove.__file__).read_text())
        module = {'__package__': 'cytv'}
        exec(source, module)
        ns = {'__name__': 'fixture'}
        exec(module['SCRIPT'], ns)
        self.assertEqual(ns['APP'], 'click.cytv.system.updater')
        owner = self.path / 'clean-your-tv-installation'
        system = self.path / 'clean-your-tv-system-updater'
        root = self.path / 'clean-your-tv-root'
        for folder in (owner, system, root):
            folder.mkdir()
        (owner/'ownership.lock').touch()
        op = 'a'*32
        lease = dict(schema=1, owner='clean-removal', journal='product-'+op+'.json',
                     stage='verified-clean', terminal=False, id='b'*32)
        record = dict(schema=1, protocol='clean-removal-v1', operation=op, removal='c'*32,
                      lease='d'*32, final_original_lease='d'*32, final_fence=lease['id'],
                      stage='verified-clean', state='complete', current=True,
                      result=dict(removed=True, applications_services_startup_removed=True,
                                  verified_clean=True, private_cleanup_verified=True))
        journal = owner/'operation.json'
        proof = owner/('clean-removal-'+op+'.json')
        journal.write_text(json.dumps(lease))
        proof.write_text(json.dumps(record))
        marker = system/'bootstrap.json'
        marker.write_text(json.dumps({'phase':'cancellation-admitted'}))
        deploy = root/'deploy.json'
        deploy.write_text(json.dumps(dict(version=1, app='click.cytv.root.home', stage='cancellation-admitted')))
        def check(action='status-pair-setup'):
            return ns['operate'](action, state=system, base=self.path/'ls2', hook=self.path/'hook',
                                 installed=self.path/'apps', proc=self.path)
        before = {path:path.read_bytes() for path in (journal, proof, marker, deploy)}
        for action in ('status', 'status-no-root'):
            with self.assertRaises(ValueError):
                check(action)
        self.assertEqual(check(), {'present': False})
        import fcntl
        with (owner/'ownership.lock').open('rb') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                check()
        for path, value, changes in (
                (journal, lease, [dict(owner='product'), dict(terminal=True), dict(stage='private-cleanup'),
                                  dict(id='e'*32), dict(journal='other.json'), dict(extra=1)]),
                (proof, record, [dict(operation='e'*32), dict(current=False), dict(state='recovery_required'),
                                 dict(final_original_lease='f'*32), dict(final_fence='a'*32),
                                 dict(result=dict(record['result'], private_cleanup_verified=False)),
                                 dict(result=dict(record['result'], verified_clean=False))]),
                (deploy, json.loads(deploy.read_text()), [dict(stage='installing'), dict(app='other')])):
            for change in changes:
                with self.subTest(change=change):
                    path.write_text(json.dumps(dict(value, **change)))
                    with self.assertRaises(ValueError):
                        check()
                    path.write_bytes(before[path])
        for extra in (system/'transaction.json', self.path/'hook',
                      self.path/'apps/applications/click.cytv.system.updater',
                      self.path/'apps/packages/click.cytv.root.home',
                      self.path/'ls2/services.d/click.cytv.system.updater.service.service'):
            extra.parent.mkdir(parents=True, exist_ok=True)
            extra.touch()
            with self.assertRaises(ValueError):
                check()
            extra.unlink()
        worker = self.path/'999991'
        worker.mkdir()
        (worker/'stat').write_text('999991 (python) '+' '.join(['0']*19+['1234']))
        for parent in ('/tmp', root_staging.ROOT):
            command = ['/usr/bin/python3', '-B', parent+'/cytv-system-updater-'+'a'*32+'/setup-system-updater.py',
                       '--device','--apply']
            (worker/'cmdline').write_bytes(b'\0'.join(arg.encode() for arg in command))
            with self.assertRaisesRegex(ValueError, 'absence unconfirmed'):
                check()
        (worker/'cmdline').unlink()
        self.profile = state.target('localhost', 'no-root', connection='root-ssh')
        installer = self.installer(Remote())
        installer.system_updater_cleanup = check
        for parent in ('/tmp', root_staging.ROOT):
            stage = parent+'/cytv-system-updater-'+'a'*32
            digests = {key:'e'*64 for key in ('system-updater.ipk','setup-system-updater.py','bundle.json')}
            self.store.begin(self.profile, 'enable-system-updates', stage='setup', bootstrap_digest='f'*64,
                             support_upload=stage, **root_staging.retirement_receipt(stage, digests))
            pending = self.store.pending(self.profile)
            with patch.object(root_staging, 'retire') as retire:
                self.assertIsNone(installer.status(read_only=True)['reconciled'])
                journal.write_text(json.dumps(dict(lease, stage='private-cleanup')))
                with self.assertRaises(ValueError):
                    installer.status()
                journal.write_bytes(before[journal])
                self.assertEqual(self.store.pending(self.profile), pending)
                retire.assert_not_called()
                if parent == root_staging.ROOT:
                    retire.side_effect = [UserError('retirement lost'), None]
                    with self.assertRaisesRegex(UserError, 'retirement lost'):
                        installer.status()
                    self.assertEqual(self.store.pending(self.profile), pending)
                self.assertEqual(installer.status()['reconciled'], 'system-updater-not-started')
                self.assertIsNone(self.store.pending(self.profile))
                if parent == root_staging.ROOT:
                    retire.assert_called_with(installer.remote, stage, digests=digests)
                else:
                    retire.assert_not_called()
        self.assertEqual(before, {path:path.read_bytes() for path in before})

    def test_pair_setup_incomplete_evidence_never_retires_staging(self):
        from unittest.mock import patch, Mock
        from cytv import root_staging
        self.profile = state.target('localhost', 'no-root', connection='root-ssh')
        installer = self.installer(Remote())
        installer.system_updater_cleanup = Mock(return_value={'present': False})
        stage = root_staging.ROOT + '/cytv-system-updater-' + 'a'*32
        self.store.begin(self.profile, 'enable-system-updates', stage='setup',
                         support_upload=stage, bootstrap_digest='a'*64)
        pending = self.store.pending(self.profile)
        with patch.object(root_staging, 'retire') as retire:
            for digests in (None, {}, {'bundle.json': 'b'*64},
                            {'bundle.json':'bad', 'setup-system-updater.py':'a'*64,'system-updater.ipk':'b'*64}):
                with self.subTest(digests=digests):
                    self.store.checkpoint(self.profile, staging_digests=digests)
                    with self.assertRaisesRegex(UserError, 'retirement'):
                        installer.status()
                    self.assertEqual(self.store.pending(self.profile), dict(pending, staging_digests=digests))
            for change in (dict(bootstrap_digest='bad'), dict(diagnostic_id='bad'),
                           dict(support_upload='/tmp/other'), dict(native_payload=stage)):
                with self.subTest(change=change):
                    changed = dict(pending, **change)
                    state.private_write(self.store.device_dir(self.profile)/'operation.json', json.dumps(changed).encode())
                    self.assertIsNone(installer.status()['reconciled'])
                    self.assertEqual(self.store.pending(self.profile), changed)
                    installer.system_updater_cleanup.assert_called_with('status')
            retire.assert_not_called()

    def test_only_confirmed_idle_pair_setup_reconciles_on_writable_status(self):
        from unittest.mock import Mock
        self.profile = state.target('localhost', 'no-root', connection='root-ssh')
        self.store.begin(self.profile, 'enable-system-updates', stage='setup',
                         support_upload='/tmp/cytv-system-updater-'+'a'*32)
        installer = self.installer(Remote())
        installer.system_updater_cleanup = Mock(return_value={'present': False})
        installer.status(read_only=True)
        installer.system_updater_cleanup.assert_called_once_with('status-no-root')
        self.assertIsNotNone(self.store.pending(self.profile))
        installer.system_updater_cleanup.side_effect = ValueError('active')
        with self.assertRaises(ValueError):
            installer.status()
        self.assertIsNotNone(self.store.pending(self.profile))
        installer.system_updater_cleanup.side_effect = None
        self.assertEqual(installer.status()['reconciled'], 'system-updater-not-started')
        self.assertIsNone(self.store.pending(self.profile))

    def test_updater_maintenance_only_allows_the_root_ssh_updater_slot(self):
        from cytv import no_root_observer as obs
        app = 'com.cleanyourtv.updater'
        def plan(root=True, files=None, **options):
            return obs.make_plan('a'*32, 'b'*32, 'install', files or {'updater.ipk': b'test'},
                                 {app: '1.0.0'}, root_ssh=root, maintenance=['updater.ipk'], **options)
        with self.assertRaises(UserError):
            plan(False)
        with self.assertRaises(UserError):
            plan(files={'updater.ipk': b'1', 'launcher.ipk': b'2'})
        with self.assertRaises(UserError):
            plan(setup_start={'generation':None})
        selected = plan()
        self.assertEqual([s['app'] for s in selected['slots']], [app])
        source = obs._source_for_plan(selected, True)
        self.assertIn('var configSteps=[];', source)
        self.assertIn("apps=['com.cleanyourtv.updater']", source)
        self.assertEqual(hashlib.sha256(source.encode()).hexdigest(), selected['source_sha256'])

    def test_explicit_pair_setup_only_adds_authenticated_missing_updater(self):
        from unittest.mock import Mock, patch
        from cytv.system_bootstrap import install_snapshot_updater
        app = 'com.cleanyourtv.updater'
        raw = package.ipk(app, '1.0.0', {'usr/palm/applications/'+app+'/appinfo.json':
                         json.dumps(dict(id=app, version='1.0.0')).encode()})
        (self.payload/'updater.ipk').write_bytes(raw)
        self.profile = state.target('localhost', 'no-root', connection='root-ssh')
        installer = self.installer(Remote())
        installer.manifest.update(files={'updater.ipk':hashlib.sha256(raw).hexdigest()},
                                  home_version='1', helper_version='2')
        apps = [{'id': operations.HOME, 'version': '1'}, {'id': operations.HELPER, 'version': '2'}]
        installer.installed_apps = lambda: apps
        installer.verify_absent = Mock()
        installer._check_root_routing = Mock()
        installer._read_root_handoff = Mock(return_value=None)
        installer.continue_no_root = Mock(return_value={'maintained':'no-root'})
        def metadata(_, component):
            return dict(version='1' if component == operations.HOME else '2', systemUpdateProtocol=1)
        with patch('cytv.single_tile_setup.app_metadata', side_effect=metadata), \
                patch('cytv.storage.install', return_value=False), \
                patch('cytv.no_root_observer.begin', return_value={'stage':'test'}) as begin:
            for conflict in (app, operations.SYSTEM_UPDATER_APP, package.ROOT_APP, package.TILE_APP):
                apps.append({'id': conflict})
                with self.assertRaises(UserError):
                    install_snapshot_updater(installer)
                apps.pop()
            installer._read_root_handoff.side_effect = [None, {'changed': True}]
            with self.assertRaises(UserError):
                install_snapshot_updater(installer)
            installer._read_root_handoff.side_effect = None
            begin.assert_not_called()
            install_snapshot_updater(installer)
            self.assertEqual(begin.call_args.args[2], {'updater.ipk': raw})
            self.assertEqual(begin.call_args.args[3], {app:'1.0.0'})
            self.assertEqual(begin.call_args.args[5], {})
            self.assertEqual(begin.call_args.kwargs['maintenance'], ['updater.ipk'])
            (self.payload/'updater.ipk').write_bytes(raw + b'changed')
            with self.assertRaises(UserError):
                install_snapshot_updater(installer)
            self.assertEqual(begin.call_count, 1)
