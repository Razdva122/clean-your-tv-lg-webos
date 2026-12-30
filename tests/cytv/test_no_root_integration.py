"""Installer -> trusted adapter -> real detached Node -> simulated vendor process."""
import json
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from cytv import no_root_observer as observer, operations, state, package
from tests.cytv.test_operations import Remote, split_observer_command
from tests.cytv import test_operations as operations_fixture


class ProcessRemote(Remote):
    def __init__(self, root):
        super().__init__()
        self.root_path=root
        self.cut=False
        self.cut_slot=0
        self.observer_timeout_ms=3000
        self.omit=set()
        self.boot = "11111111-1111-1111-1111-111111111111"
        self.cut_after_cleanup=None
        self.transform_cleanup=lambda source: source
        self.close=lambda: None
        self.sender=root/'sender'
        self.sender.write_text('''#!/usr/bin/env python3
import json,sys,os,select
from pathlib import Path
sys.path.insert(0, REPOSITORY)
from cytv import package
root=Path(ROOT)
request=json.loads(sys.argv[-1]); app=request['id']
with (root/'requests').open('a') as stream: stream.write(app+'\\n')
if select.select([sys.stdin],[],[],.05)[0]: sys.exit(12)
apps=json.loads((root/'installed.json').read_text()) if (root/'installed.json').exists() else {}
if sys.argv[-2].endswith('/install'):
 for name,data in package.data_files(Path(request['ipkUrl']).read_bytes()).items():
  destination=root/'apps'/name; destination.parent.mkdir(parents=True,exist_ok=True); destination.write_bytes(data)
 info=json.loads((root/'apps/usr/palm/applications'/app/'appinfo.json').read_text())
 apps[app]=info['version']; terminal='installed'
 if app=='com.local.nativehome':
  state=root/'apps/usr/palm/applications'/app/'state';state.mkdir(exist_ok=True);os.chown(state,-1,os.getgid())
else:
 import shutil
 for kind,suffix in [('applications',''),('packages',''),('services','.renewal' if app=='com.gathin.tvhome' else '.service')]:
  shutil.rmtree(root/'apps/usr/palm'/kind/(app+suffix),ignore_errors=True)
 apps.pop(app,None); terminal='removed'
(root/'installed.json').write_text(json.dumps(apps))
print(json.dumps({'returnValue':True,'details':{'state':terminal}}),flush=True)
sys.stdin.read()
'''.replace('REPOSITORY',repr(str(Path(__file__).resolve().parents[2]))).replace('ROOT',repr(str(root))))
        self.sender.chmod(0o700)

    def run(self, command, data=None, timeout=30):
        if 'CYTV_FRESH_ROOT' in command:
            return 'CYTV_FRESH_ROOT'
        if 'CYTV_NODE_READY' in command:
            return super().run(command,data,timeout)
        if 'CYTV_STOP_RETAINED' in command:
            return subprocess.run(['sh','-c',command],capture_output=True,check=True).stdout.decode()
        if command.startswith('if [ -f ') and '/usr/bin/node || exit 1' in command:
            # Run the actual shell/no-op guard; its PID '-e' predicate is not
            # a Node '-e' argument. The trusted program travels on stdin.
            command=command.replace('/usr/bin/node',shutil.which('node'))
            source=data.replace(b'/media/developer/apps/usr/palm/applications/com.local.nativehome/state',operations.HELPER_STATE.encode())
            result=subprocess.run(['sh','-c',command],input=source,capture_output=True,timeout=timeout)
            if result.returncode:raise RuntimeError(result.stderr.decode())
            return result.stdout.decode()
        if command == '/usr/bin/node' and data.startswith(b'process.argv.push('):
            value, _ = json.JSONDecoder().raw_decode(data.decode()[len('process.argv.push('):])
            request = json.loads(value)
            source = data.decode().replace('/media/developer/apps', str(self.root_path / 'apps'))
            source = source.replace('/var/palm/ls2-dev', str(self.root_path / 'legacy-bus'))
            source = source.replace('/var/lib', str(self.root_path / 'varlib'))
            source = source.replace('/var/webos-profile', str(self.root_path / 'profiles'))
            source = source.replace('/media/developer/temp', str(self.root_path / 'public'))
            source = source.replace('/tmp/.cytv-installer', str(self.root_path / 'private'))
            source = source.replace("'/proc/'", repr(str(self.root_path / 'proc') + '/'))
            boot_id = self.root_path / 'boot'
            boot_id.write_text(self.boot)
            source = source.replace('/proc/sys/kernel/random/boot_id', str(boot_id))
            source = source.replace('/proc/uptime', str(self.root_path / 'proc' / 'uptime'))
            source = source.replace('/proc/self/timens_offsets', str(self.root_path / 'proc' / 'timens_offsets'))
            tmp_root = self.root_path / 'volatile'
            tmp_root.mkdir(exist_ok=True)
            tmp_root.chmod(0o111)
            source = source.replace("'/tmp'", repr(str(tmp_root)))
            source = ('var fixtureFs=require("fs"),lstat=fixtureFs.lstatSync;'
                      'fixtureFs.lstatSync=function(p){var s=lstat(p);if(p===' +
                      json.dumps(str(tmp_root)) + ')s.uid=0;return s;};\n') + source
            result = subprocess.run([os.environ.get('NODE_EXEC') or shutil.which('node')], input=self.transform_cleanup(source).encode(),
                                    capture_output=True, timeout=timeout)
            if result.returncode:
                raise RuntimeError(result.stderr.decode())
            if self.cut_after_cleanup is not None:
                self.cut_after_cleanup(request, json.loads(result.stdout))
            return result.stdout.decode()
        words=split_observer_command(command)
        if '/usr/bin/node' in words and words[words.index('/usr/bin/node')+1:][:1]==['-e']:

            code=words[words.index('-e')+1]
            argument=words[-1]
            # Route all component combinations to the fixture vendor. The real
            # observer still authenticates its plan, source, and package bytes.
            is_observer = "var protocol='no-root-original-stream-v1', apps=" in code
            if is_observer or observer.STORAGE_SELECT in code:
                request=json.loads(argument)
                request['sender']=str(self.sender)
                request['timeout']=self.observer_timeout_ms
                argument=json.dumps(request)
                self.calls.append(('observer',request['command'],request.get('slot')))
            result=subprocess.run([shutil.which('node'),'-e',code]+words[words.index('-e')+2:-1]+[argument],input=data,capture_output=True,timeout=timeout)
            if result.returncode: raise RuntimeError(result.stderr.decode())
            reply=result.stdout.decode()
            if is_observer and self.cut and request['command']=='status':
                value=json.loads(reply)
                if value['slots'][self.cut_slot]['terminal']=='success':
                    self.cut=False
                    raise RuntimeError('simulated host disconnect after durable Helper terminal')
            return reply
        if command.startswith('if ') and 'CYTV_REMAINS' in command:
            paths=[Path(word) for word in words if word.startswith(str(self.root_path))]
            return 'CYTV_REMAINS' if any(path.exists() or path.is_symlink() for path in paths) else 'CYTV_ABSENT'
        return super().run(command,data,timeout)

    def upload(self,path,data,mode=0o600):
        super().upload(path,data,mode)
        if not str(path).startswith(str(self.root_path)+'/'):
            raise RuntimeError('new bound observer staging required')
        from cytv.transport import SSH
        command=SSH._upload_command(path,hashlib.sha256(data).hexdigest(),mode)
        self.run_upload(command,data)

    def run_upload(self,command,data):
        result=subprocess.run(['sh','-c',command],input=data,capture_output=True,timeout=10)
        if result.returncode:raise RuntimeError(result.stderr.decode())
        return result.stdout.decode()

    def luna(self,uri,payload,**kwargs):
        if uri.endswith('/getAppInfo') and payload.get('id') in getattr(self, 'verified_app_paths', (package.TILE_APP,)):
            return {'returnValue': True, 'appInfo': {'id': payload['id'],
                    'folderPath': '/media/developer/apps/usr/palm/applications/' + payload['id']}}
        if uri == 'com.webos.appInstallService/status':
            from cytv.errors import TVRejected
            raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
        if uri.endswith('/dev/remove'):
            self.calls.append(('luna', uri, payload))
            source = self.root_path / 'installed.json'
            apps = json.loads(source.read_text())
            app = payload['id']
            apps.pop(app)
            source.write_text(json.dumps(apps))
            (self.root_path/'legacy-bus/services/pub'/(app+'.service.service')).unlink(missing_ok=True)
            for kind, name in [('applications', app), ('packages', app),
                               ('services', app + ('.renewal' if app == operations.HOME else '.service'))]:
                shutil.rmtree(self.root_path / 'apps/usr/palm' / kind / name, ignore_errors=True)
            return {'returnValue': True, 'id': app, 'details': {'state': 'removed'}}
        if uri.endswith('/dev/listApps'):
            source=self.root_path/'installed.json'
            self.installed=[{'id':app,'version':version} for app,version in json.loads(source.read_text()).items() if app not in self.omit] if source.exists() else []
        return super().luna(uri,payload,**kwargs)


@unittest.skipIf(os.name=='nt','The TV observer requires a POSIX process fixture')
class OriginalOperationIntegration(unittest.TestCase):
    def setUp(self):
        from tests.cytv.test_no_root_observer import PROCESS_TMP
        fixture=operations_fixture.OperationTests()
        with patch('tempfile.tempdir',PROCESS_TMP):fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root=fixture.root.resolve()
        self.root.chmod(0o755)
        self.store=state.Store(self.root/'state')
        self.profile=state.target('test-tv','no-root')
        self.remote=ProcessRemote(self.root)
        (self.root/'public').mkdir()
        self.base=str(self.root/'apps/usr/palm')
        for target,value in ((observer,'ROOT'),(observer,'PUBLIC_ROOT')):
            patcher=patch.object(target,value,str(self.root/('private' if value=='ROOT' else 'public')))
            patcher.start();self.addCleanup(patcher.stop)
        for name,value in (('BASE',self.base),('HELPER_STATE',self.base+'/applications/'+operations.HELPER+'/state')):
            patcher=patch.object(operations,name,value);patcher.start();self.addCleanup(patcher.stop)
        self.installer=operations.Installer(self.remote,self.store,self.profile,fixture.payload,fixture.manifest,lambda *_:None)
        self.inventory=fixture.inventory

    def test_rejected_ipk_identifies_original_slot_across_recovery_without_resubmission(self):
        from cytv import diagnostics
        from cytv.errors import TVRejected
        (self.root / 'proc').mkdir()
        sender = self.remote.sender
        sender.write_text(sender.read_text().replace("apps=json.loads", """
if app=='com.gathin.tvhome':
 print(json.dumps({'statusValue':24,'details':{'state':'install failed','errorCode':-5,
       'reason':'FAILED_IPKG_INSTALL','packageId':'private-name'}}),flush=True)
 sys.stdin.read()
 sys.exit(0)
apps=json.loads"""))
        with self.assertRaises(TVRejected) as caught:
            self.installer.install(self.inventory, 'secret')
        report = diagnostics.create_report(self.store, 'install', self.profile, 'install-packages', caught.exception)
        first = json.loads(report.read_text())['luna']
        self.assertEqual((first['component'], first['reason'], first['details_error_code'], first['status_value']),
                         ('home', 'FAILED_IPKG_INSTALL', -5, 24))
        self.assertNotIn('private-name', report.read_text())
        with self.assertRaises(TVRejected) as retry:
            self.installer.continue_no_root(self.store.pending(self.profile))
        self.assertEqual(retry.exception.luna, first)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.store.request_clean_removal(self.profile)
        from cytv import no_root_cleanup
        observation = no_root_cleanup._device(self.installer, 'inventory', guard=True)
        self.assertEqual(observation['cancellation']['failed_install_component'], 'home')
        self.assertFalse(observation['cancellation']['package_pending'])

    def test_verified_removal_reconciles_other_profile_before_fresh_install(self):
        from cytv.errors import UserError
        from cytv.root_runtime import require_idle
        self.store.save(self.profile)
        other = state.target(self.profile['host'], 'root')
        self.store.save(other)
        self.store.begin(other, 'install', stage='setup')
        original = (self.store.device_dir(other) / 'operation.json').read_bytes()
        with self.assertRaises(UserError) as blocked:
            require_idle(self.store, self.profile)
        self.assertEqual(blocked.exception.reason_code, 'pending-operation')
        # Execute the actual No-root removal and package install adapters; only
        # the transport/vendor commands are local fixtures. No TV is connected.
        (self.root / 'proc').mkdir()
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertIsNone(self.store.pending(other))
        archive, = self.store.device_dir(other).glob('operation-superseded-*.json')
        self.assertEqual(archive.read_bytes(), original)
        require_idle(self.store, self.profile)
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_fresh_install_and_repeated_remove_over_protected_empty_services(self):
        (self.root / 'proc').mkdir()
        # Model the vendor's write access separately from the SDK sweep. The
        # fake vendor owns these inodes and can restore its own parent modes.
        vendor_prepare = """
 services=root/'apps/usr/palm/services'
 if services.exists():
  services.chmod(0o755)
  for directory in services.iterdir():
   if directory.is_dir(): directory.chmod(0o755)
"""
        sender = self.remote.sender.read_text().replace(
            "if sys.argv[-2].endswith('/install'):\n", "if sys.argv[-2].endswith('/install'):\n" + vendor_prepare)
        self.remote.sender.write_text(sender)
        services = self.root / 'apps/usr/palm/services'
        self.addCleanup(lambda: services.chmod(0o755) if services.exists() else None)
        original = self.remote.luna
        def luna(uri, payload, **options):
            if not uri.endswith('/dev/remove'):
                return original(uri, payload, **options)
            if services.exists():
                services.chmod(0o755)
                for directory in services.iterdir():
                    directory.chmod(0o755)
            reply = original(uri, payload, **options)
            app = payload['id']
            service = services / (app + ('.renewal' if app == operations.HOME else '.service'))
            service.mkdir(parents=True, exist_ok=True)
            service.chmod(0o555)
            services.chmod(0o555)
            return reply
        self.remote.luna = luna
        for app, component in ((operations.HELPER, 'helper'), (operations.HOME, 'launcher')):
            filename = self.installer.manifest[component]
            artifact = self.installer.payload / filename
            files = package.data_files(artifact.read_bytes())
            service = app + ('.renewal' if app == operations.HOME else '.service')
            files['usr/palm/services/' + service + '/service.js'] = b'// fixture service\n'
            data = package.ipk(app, self.installer.manifest['helper_version' if component == 'helper' else 'home_version'], files)
            artifact.write_bytes(data)
            self.installer.manifest['files'][filename] = hashlib.sha256(data).hexdigest()
        self.installer.install(self.inventory, 'first-secret')
        first = self.installer.uninstall_project()
        self.assertTrue(first['verified_clean'])
        self.assertTrue(first['empty_service_dirs_retained'])
        self.assertIsNone(self.store.pending(self.profile))
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertIsNone(self.store.pending(self.profile))
        second = self.installer.uninstall_project()
        self.assertTrue(second['verified_clean'])
        self.assertTrue(second['empty_service_dirs_retained'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertTrue(all(not list(p.iterdir()) for p in services.iterdir()))
        from cytv import diagnostics
        report = diagnostics.create_report(self.store, 'uninstall', self.profile, 'uninstall')
        self.assertTrue(json.loads(report.read_text())['removal']['empty_service_dirs_retained'])

    def test_fresh_install_does_not_report_failed_relay_as_successful_home_startup(self):
        from cytv import diagnostics
        with patch('cytv.helper_startup.observe', return_value={
                'state': 'failed', 'controller_running': False, 'relay_exit_code': 22}) as observe:
            self.installer.install(self.inventory, 'fresh-secret')
        observe.assert_called()
        self.assertEqual(self.installer.outcome.values['startup'], 'unverified')
        self.assertEqual(self.installer.tv_info['helper_startup']['relay_exit_code'], 22)
        self.assertIsNone(self.store.pending(self.profile))
        report = diagnostics.create_report(self.store, 'install', self.profile, 'install-complete',
                                           tv_info=self.installer.tv_info)
        value = json.loads(report.read_text())
        self.assertEqual(value['tv']['helper_startup']['state'], 'failed')

    def test_stop_during_startup_readiness_probe_wins_and_does_not_relaunch(self):
        def stopped(installer, generation):
            self.publish_stop()
            return {'state': 'ready', 'controller_running': True, 'home_enabled': True}
        with patch('cytv.helper_startup.observe', side_effect=stopped):
            result = self.installer.install(self.inventory, 'fresh-secret')
        self.assertTrue(result['activation_cancelled'])
        self.assertEqual(self.installer.outcome.values['startup'], 'stopped-during-setup')
        launches = [entry for entry in self.remote.calls if entry[0] == 'luna' and
                    entry[1].endswith('/launch') and entry[2].get('id') == operations.HELPER]
        self.assertEqual(len(launches), 1)

    def include_screensaver_companion(self):
        app = 'com.cleanyourtv.screensaver'
        prefix = 'usr/palm/applications/' + app + '/'
        companion = package.ipk(app, '0.0.3', {
            prefix + 'appinfo.json': json.dumps({
                'id': app, 'type': 'web', 'defaultWindowType': 'popup',
                'version': '0.0.3', 'visible': False,
            }).encode(),
            prefix + 'index.html': b'<html></html>',
            'usr/palm/packages/' + app + '/packageinfo.json': json.dumps({
                'id': app, 'app': app, 'version': '0.0.3', 'services': [],
            }).encode(),
        })
        (self.installer.payload / 'screensaver.ipk').write_bytes(companion)
        self.installer.manifest.update(screensaver='screensaver.ipk', screensaver_version='0.0.3')
        self.installer.manifest.setdefault('files', {})['screensaver.ipk'] = hashlib.sha256(companion).hexdigest()
        return app

    def include_tile(self):
        app = package.TILE_APP
        edition = 'no-root'
        version = '1.0.0'
        name = package.TILE_FILES[edition]
        prefix = 'usr/palm/applications/' + app + '/'
        info = {'type': 'web', 'id': app, 'version': version, 'main': 'index.html',
                'title': 'Clean Your TV', 'requiredACG': ['application.launcher'],
                'cytvTileProtocol': 1, 'cytvTileEdition': edition}
        metadata = {'id': app, 'app': app, 'version': version, 'services': []}
        assets = {prefix + name: b'fixture' for name in ('index.html', 'tile.js', 'recovery.html', 'tile-recovery.js')}
        assets[prefix + 'tile-config.js'] = b'window.CYTVTileEdition = "no-root";\n'
        assets[prefix + 'appinfo.json'] = json.dumps(info).encode()
        assets['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(metadata).encode()
        raw = package.ipk(app, version, assets)
        (self.installer.payload / name).write_bytes(raw)
        self.installer.manifest['single_tile'] = dict(package.TILE_FILES, version=version)
        self.installer.manifest.setdefault('files', {})[name] = hashlib.sha256(raw).hexdigest()
        return app

    def test_single_tile_is_first_durable_slot_and_disconnect_does_not_resubmit(self):
        tile = self.include_tile()
        companion = self.include_screensaver_companion()
        self.remote.cut = True
        from cytv.errors import UserError
        with self.assertRaises(UserError) as cut:
            self.installer.install(self.inventory, 'secret')
        self.assertEqual(cut.exception.no_root_observer, {'command': 'status', 'failure': 'transport-error'})
        pending = self.store.pending(self.profile)
        self.assertIsNotNone(pending)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [tile])
        self.installer.continue_no_root(pending)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(),
                         [tile, operations.HELPER, operations.HOME, companion])

    def test_light_tile_is_removed_once_by_full_product_cleanup(self):
        tile = self.include_tile()
        (self.root / 'proc').mkdir()
        self.installer.install(self.inventory, 'paired-key')
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertNotIn(tile, json.loads((self.root / 'installed.json').read_text()))
        requests = [call for call in self.remote.calls if call[0] == 'luna'
                    and call[1].endswith('/dev/remove') and call[2]['id'] == tile]
        self.assertEqual(len(requests), 1)

    def test_removal_with_wrong_payload_stops_before_removing_other_apps(self):
        self.include_tile()
        self.installer.install(self.inventory, 'paired-key')
        before = (self.root / 'installed.json').read_bytes()
        self.installer.manifest.pop('single_tile')
        with self.assertRaisesRegex(RuntimeError, 'Use the installer'):
            self.installer.uninstall_project()
        self.assertEqual(before, (self.root / 'installed.json').read_bytes())
        self.assertFalse(any(call[0] == 'luna' and call[1].endswith('/dev/remove')
                             for call in self.remote.calls))

    def test_repair_with_newer_home_keeps_home_renewal_and_stopped_helper(self):
        from cytv import single_tile_maintenance
        tile = self.include_tile()
        self.installer.install(self.inventory, 'paired-key')
        self.remote.verified_app_paths = (tile, operations.HOME, operations.HELPER)
        home = Path(self.base) / 'applications' / operations.HOME
        for app in (operations.HOME, operations.HELPER):
            path = Path(self.base) / 'applications' / app / 'appinfo.json'
            info = json.loads(path.read_text())
            info.update(id=app, cytvProductGeneration=2, visible=False)
            path.write_text(json.dumps(info))
        helper_state = Path(operations.HELPER_STATE)
        stop = helper_state / 'control.json'
        stop.write_bytes(b'{"mode":"stopped"}')
        key = (helper_state / 'ssap-key.json').read_bytes()
        apps = (home / 'apps.js').read_bytes()
        renewal = Path(self.base) / 'services' / (operations.HOME + '.renewal') / 'state'
        renewal.mkdir(parents=True, exist_ok=True)
        (renewal / 'settings.json').write_bytes(b'{"enabled":true}')
        original_home = (home / 'appinfo.json').read_bytes()
        launcher_name = self.installer._graphics_paths['launcher']
        artifact = self.installer.payload / launcher_name
        files = package.data_files(artifact.read_bytes())
        name = 'usr/palm/applications/' + operations.HOME + '/appinfo.json'
        files[name] = json.dumps(dict(json.loads(files[name]), id=operations.HOME, version='9.0.0',
                                      visible=False, cytvProductGeneration=2)).encode()
        artifact.write_bytes(package.ipk(operations.HOME, '9.0.0', files))
        self.installer.manifest.update(home_version='9.0.0')
        self.installer.manifest['files'][launcher_name] = hashlib.sha256(artifact.read_bytes()).hexdigest()
        (Path(self.base) / 'packages' / tile / 'packageinfo.json').write_bytes(b'{}')
        before = (self.root / 'requests').read_text().splitlines()
        self.remote.cut = True
        source = self.installer.single_tile_source()
        with self.assertRaises(RuntimeError):
            single_tile_maintenance.run(self.installer, source)
        pending = self.store.pending(self.profile)
        self.assertIsNotNone(pending)
        self.assertFalse(self.installer.continue_no_root(pending)['launch_requested'])
        after = (self.root / 'requests').read_text().splitlines()
        self.assertEqual(after[len(before):], [tile])
        self.assertEqual((home / 'appinfo.json').read_bytes(), original_home)
        self.assertEqual((renewal / 'settings.json').read_bytes(), b'{"enabled":true}')
        self.assertEqual(stop.read_bytes(), b'{"mode":"stopped"}')
        self.assertEqual((helper_state / 'ssap-key.json').read_bytes(), key)
        self.assertEqual((home / 'apps.js').read_bytes(), apps)
        self.assertIsNone(self.store.pending(self.profile))
        current = self.installer.single_tile_source()
        single_tile_maintenance.run(self.installer, current)
        # Transport ownership comes from the installed Home, even without an
        # active System service. A Developer Mode session cannot rewrite it.
        (home/'apps.js').write_bytes(apps.replace(b'"developer-mode"',b'"root-ssh"'))
        with self.assertRaisesRegex(RuntimeError,'saved connection'):
            self.installer.single_tile_source()
        (home/'apps.js').write_bytes(apps)
        self.assertEqual(after, (self.root / 'requests').read_text().splitlines())
        # Simulate the owner removing just the entry outside this installer.
        self.remote.luna('com.webos.appInstallService/dev/remove', {'id': tile})
        single_tile_maintenance.run(self.installer, self.installer.single_tile_source())
        after.append(tile)
        self.assertEqual(after, (self.root / 'requests').read_text().splitlines())
        self.assertEqual(stop.read_bytes(), b'{"mode":"stopped"}')
        self.installer.manifest['helper_version'] = '9.1.0'
        with self.assertRaisesRegex(RuntimeError, 'Use the installer'):
            self.installer.single_tile_source()
        self.assertEqual(after, (self.root / 'requests').read_text().splitlines())

    def test_legacy_owner_can_keep_or_confirm_clean_transition_and_fresh_setup(self):
        from cytv import single_tile_setup
        self.installer.install(self.inventory, 'legacy-pair')
        self.remote.verified_app_paths = (package.TILE_APP, operations.HOME, operations.HELPER)
        tile = self.include_tile()
        source = self.installer.single_tile_source()
        self.assertEqual(set(source), {operations.HOME, operations.HELPER})
        request_file = self.root / 'requests'
        requests_before = request_file.read_text()
        with patch.object(single_tile_setup.prompts, 'confirm', return_value=False):
            self.assertFalse(single_tile_setup.select_source(self.installer, lambda line: None, input,
                                                            non_interactive=False))
        self.assertEqual(request_file.read_text(), requests_before)
        self.assertEqual(self.installer.single_tile_source(), source)
        (self.root / 'proc').mkdir()
        with patch.object(single_tile_setup.prompts, 'confirm', side_effect=[True, True]):
            self.assertTrue(single_tile_setup.select_source(self.installer, lambda line: None, input,
                                                           non_interactive=False))
        self.assertEqual(json.loads((self.root / 'installed.json').read_text()), {})
        self.installer.install(self.inventory, 'new-pair')
        self.assertEqual(set(json.loads((self.root / 'installed.json').read_text())),
                         {tile, operations.HOME, operations.HELPER})
        self.assertIsNone(self.store.pending(self.profile))

    def test_retained_homebrew_entry_is_never_overwritten_by_light_tile(self):
        tile = self.include_tile()
        (self.root / 'installed.json').write_text(json.dumps({tile: '0.0.0'}))
        from cytv.errors import UserError
        with self.assertRaisesRegex(UserError, 'existing Clean Your TV installation'):
            self.installer.install(self.inventory, 'secret')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((self.root / 'requests').exists())

    def include_ribbon_companion(self):
        app = 'com.gathin.tvhome.ribbon'
        prefix = 'usr/palm/applications/' + app + '/'
        version = self.installer.manifest['home_version']
        variant = {'1920x1080': 'ribbon.ipk', '1280x720': 'ribbon-720p.ipk'}
        for resolution, name in variant.items():
            info = dict(id=app, type='web', version=version, main='index.html', visible=False,
                        resolution=resolution, defaultWindowType='popup', transparent=True,
                        handlesRelaunch=True, keepAlive=True, requiredACG=['application.launcher', 'network.query'])
            raw = package.ipk(app, version, {
                prefix + 'appinfo.json': json.dumps(info).encode(),
                prefix + 'index.html': b'<html></html>',
                prefix + 'apps.js': b'window.TV_APPS={apps:[]};',
                prefix + 'no-root-entry.js': b'window.NoRootRibbon={};',
                prefix + 'ribbon-popup.js': b'window.RibbonPopup={};',
                'usr/palm/packages/' + app + '/packageinfo.json': json.dumps(
                    dict(id=app, version=version, app=app, services=[])).encode()})
            (self.installer.payload / name).write_bytes(raw)
            self.installer.manifest['files'][name] = hashlib.sha256(raw).hexdigest()
        self.installer.manifest['ribbon'] = variant
        return app

    def test_matching_single_tile_repairs_missing_ribbon_with_original_inventory(self):
        from cytv import single_tile_maintenance
        from cytv.tv import Inventory
        png = b'\x89PNG\r\n\x1a\n' + bytes(197132)
        self.inventory = Inventory('192.0.2.10', b'fallback', lambda _: png).build(
            [{'id': f'example.{i}', 'title': 'Video', 'icon': 'http://192.0.2.10/icon'} for i in range(34)], [])
        self.assertGreater(len(package.inventory_script(self.inventory)), 8 * 1024 * 1024)
        tile = self.include_tile()
        popup = self.include_ribbon_companion()
        self.installer.install(self.inventory, 'original-pairing')
        self.remote.verified_app_paths = (tile, operations.HOME, operations.HELPER)
        for app in (operations.HOME, operations.HELPER):
            path = Path(self.base) / 'applications' / app / 'appinfo.json'
            info = json.loads(path.read_bytes())
            info.update(id=app, cytvProductGeneration=2, visible=False)
            path.write_text(json.dumps(info))
        self.remote.luna('com.webos.appInstallService/dev/remove', {'id': popup})
        requests = (self.root / 'requests').read_text().splitlines()
        single_tile_maintenance.run(self.installer, self.installer.single_tile_source())
        self.assertEqual((self.root / 'requests').read_text().splitlines(), requests + [popup])
        script = Path(self.base) / 'applications' / popup / 'apps.js'
        self.assertEqual(script.read_bytes(), package.inventory_script(self.inventory))
        single_tile_maintenance.run(self.installer, self.installer.single_tile_source())
        self.assertEqual((self.root / 'requests').read_text().splitlines(), requests + [popup])

    def check_popup_output_pair(self, mode):
        app = self.include_ribbon_companion()
        info = {'id': operations.HOME, 'version': self.installer.manifest['home_version'],
                'resolution': '1280x720'}
        raw = package.ipk(operations.HOME, info['version'], {
            'usr/palm/applications/'+operations.HOME+'/appinfo.json': json.dumps(info).encode()})
        (self.installer.payload / 'launcher-720p.ipk').write_bytes(raw)
        self.installer.manifest['files']['launcher-720p.ipk'] = hashlib.sha256(raw).hexdigest()
        luna = self.remote.luna
        def system_info(uri, payload, **kw):
            if uri == operations.graphics.URI:
                return {'returnValue': True, 'UHD': False}
            return luna(uri, payload, **kw)
        with patch.object(self.remote, 'luna', side_effect=system_info), \
                patch('cytv.popup_output.probe', return_value=mode) as read:
            self.installer.install(self.inventory, 'paired')
        read.assert_called_once_with(self.remote)
        for package_id in (operations.HOME, app):
            installed = Path(self.base) / 'applications' / package_id
            self.assertEqual(json.loads((installed / 'appinfo.json').read_text())['resolution'], mode)
            expected = package.inventory_script(self.inventory)
            if package_id == operations.HOME:
                expected += package.connection_marker('developer-mode')
            self.assertEqual((installed / 'apps.js').read_bytes(), expected)
        self.assertIsNone(self.store.pending(self.profile))

    def test_popup_output_installs_hd_pair(self):
        self.check_popup_output_pair('1280x720')

    def test_popup_output_installs_full_size_pair(self):
        self.check_popup_output_pair('1920x1080')

    def test_ribbon_appearing_after_review_stops_before_helper_or_package_changes(self):
        from cytv.errors import UserError

        app = self.include_ribbon_companion()
        self.installer.tv_info.update(firmwareVersion='05.40.97', sdkVersion='4.10.0')
        self.installer.version_summary()
        catalog = self.root / 'installed.json'
        original = json.dumps({operations.HOME: '1.2.2', app: '1.2.2'})
        catalog.write_text(original)
        with patch.object(self.installer, 'before_no_root_staging') as stop_helper:
            with self.assertRaisesRegex(UserError, 'Ribbon'):
                self.installer.install(self.inventory, 'paired')
            stop_helper.assert_not_called()
        self.assertEqual(catalog.read_text(), original)
        self.assertEqual(self.installer.tv_info['components']['ribbon'], '1.2.2')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((self.root / 'requests').exists())
        self.assertFalse(any((self.root / 'public').iterdir()))
        self.assertFalse(any(call[1].endswith('/dev/remove') for call in self.remote.calls))

    def test_fullscreen_upgrade_verifies_card_and_preserves_ribbon_reinstall_guard(self):
        from cytv.errors import UserError
        self.include_screensaver_companion()
        ribbon = self.include_ribbon_companion()
        installer = self.installer
        installer.tv_info.update(firmwareVersion='05.40.97', sdkVersion='4.10.0')
        launcher = installer.payload / 'launcher.ipk'
        files = package.data_files(launcher.read_bytes())
        prefix = 'usr/palm/applications/' + operations.HOME + '/'
        info = json.loads(files[prefix + 'appinfo.json'])
        info.update(defaultWindowType='popup', transparent=True, handlesRelaunch=True)
        files[prefix + 'appinfo.json'] = json.dumps(info).encode()
        files[prefix + 'no-root-window.js'] = b'void 0;'
        files[prefix + 'index.html'] = b'<!DOCTYPE html><html data-cytv-window="popup"></html>'
        launcher.write_bytes(package.ipk(operations.HOME, info['version'], files))
        installer.manifest['files']['launcher.ipk'] = hashlib.sha256(launcher.read_bytes()).hexdigest()
        (self.root / 'installed.json').write_text(json.dumps({operations.HOME: '1.2.1', ribbon: '1.2.1'}))
        installer.home_window = 'fullscreen'
        installer.install(self.inventory, 'paired')
        app = Path(self.base) / 'applications' / operations.HOME
        self.assertEqual(json.loads((app / 'appinfo.json').read_text())['defaultWindowType'], 'card')
        self.assertIn('data-cytv-window="card"', (app / 'index.html').read_text())
        self.assertIsNone(self.store.pending(self.profile))
        sent = (self.root / 'requests').read_text()
        installer.home_window = 'popup'
        with self.assertRaisesRegex(UserError, 'Ribbon'):
            installer.install(self.inventory, 'paired')
        self.assertEqual((self.root / 'requests').read_text(), sent)

    def test_ribbon_upgrade_on_sdk_410_still_submits_all_four_packages(self):
        saver = self.include_screensaver_companion()
        app = self.include_ribbon_companion()
        self.installer.tv_info.update(firmwareVersion='05.40.97', sdkVersion='4.10.0')
        catalog = self.root / 'installed.json'
        catalog.write_text(json.dumps({operations.HOME: '1.2.1', app: '1.2.1'}))
        self.installer.version_summary()
        self.installer.install(self.inventory, 'paired')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [*observer.APPS, saver, app])
        self.assertEqual(json.loads(catalog.read_text())[app], '1.2.2')
        self.assertIsNone(self.store.pending(self.profile))

    def test_ribbon_is_installed_once_with_the_same_catalog_as_home(self):
        tile = self.include_tile()
        saver = self.include_screensaver_companion()
        app = self.include_ribbon_companion()
        self.installer.install(self.inventory, 'paired')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [tile, *observer.APPS, saver, app])
        installed = Path(self.base) / 'applications' / app
        self.assertEqual((installed / 'apps.js').read_bytes(), package.inventory_script(self.inventory))
        self.assertEqual(json.loads((installed / 'appinfo.json').read_text())['resolution'],
                         self.installer.tv_info['graphics_resolution'])
        self.assertIsNone(self.store.pending(self.profile))

    def test_lost_capsule_recovers_and_removes_the_interrupted_ribbon_slot(self):
        app = self.include_ribbon_companion()
        (self.root / 'proc').mkdir()
        self.remote.cut_slot = 2
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.store._capsule_path(self.profile, pending['observer_operation']).unlink()
        self.store.request_clean_removal(self.profile)
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        requests = (self.root / 'requests').read_text().splitlines()
        self.assertEqual(requests, [*observer.APPS, app])
        removals = [call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')]
        self.assertCountEqual(removals, requests)
        self.assertIsNone(self.store.pending(self.profile))

    def test_lightweight_interrupted_staging_never_replays_unsubmitted_packages(self):
        from cytv.errors import LocalRecoveryError
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        run = self.remote.run

        def interrupt(command, data=None, timeout=30):
            if data and data.startswith(b'!<arch>'):
                raise BrokenPipeError('upload interrupted')
            return run(command, data=data, timeout=timeout)

        self.remote.run = interrupt
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        capsule = self.store._capsule_path(self.profile, pending['observer_operation'])
        from cytv.lightweight import possible_hd_install
        self.assertTrue(possible_hd_install(pending))
        original = capsule.read_bytes()
        capsule.write_bytes(original + b' ')
        self.remote.run = run
        with self.assertRaises(LocalRecoveryError):
            self.installer.continue_no_root(pending)
        self.assertFalse((self.root / 'requests').exists())
        self.assertEqual(self.store.pending(self.profile), pending)
        capsule.write_bytes(original)
        with self.assertRaisesRegex(RuntimeError, 'cannot safely continue'):
            self.installer.continue_no_root(pending)
        self.assertFalse((self.root / 'requests').exists())
        self.assertEqual(self.store.pending(self.profile), pending)

    def test_lightweight_partial_install_never_trusts_catalog_absence(self):
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        self.remote.cut_slot = 0
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        for apps in ([], None, [{'id': operations.HOME, 'version': '9.9.9'}],
                     [{'id': operations.HOME, 'version': self.installer.manifest['home_version']}]):
            with patch.object(self.installer, 'installed_apps', return_value=apps) as catalog:
                self.assertTrue(observer.observe(self.installer, pending)['hd_resume_blocked'])
                with self.assertRaisesRegex(RuntimeError, 'cannot safely continue'):
                    self.installer.continue_no_root(pending)
                catalog.assert_not_called()
                self.assertEqual(self.store.pending(self.profile), pending)
                self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])

    def test_lightweight_resume_only_finishes_configuration_after_last_package(self):
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        self.remote.cut_slot = 2
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [*observer.APPS, package.SCREENSAVER_APP])
        # A new installer or more free space cannot change the pending operation.
        staging = self.root / 'public' / ('cytv-' + pending['observer_operation'])
        capsule = self.store._capsule_path(self.profile, pending['observer_operation'])
        self.assertTrue(staging.is_dir())
        self.assertTrue(capsule.is_file())
        resumed = operations.Installer(self.remote, self.store, self.profile, self.root / 'missing', {}, lambda *_: None)
        resumed.continue_no_root(pending)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [*observer.APPS, package.SCREENSAVER_APP])
        saver = Path(self.base) / 'applications' / package.SCREENSAVER_APP / 'backgrounds'
        self.assertTrue((saver / 'ribbon-video-1080p.mp4').is_file())
        self.assertFalse((saver / 'ribbon-video.mp4').exists())
        self.assertFalse(staging.exists())
        self.assertFalse(capsule.exists())
        self.assertIsNone(self.store.pending(self.profile))

    def test_lightweight_public_only_legacy_view_verifies_each_visible_registration(self):
        from cytv.lightweight import installation_blocker
        public = self.root / 'legacy-bus/services/pub'
        public.mkdir(parents=True)
        self.assertIsNone(installation_blocker(self.installer))
        self.remote.verified_app_paths = (operations.HOME,)
        self.assertEqual(installation_blocker(self.installer), 'project-listed')
        self.remote.verified_app_paths = ()
        registration = public / 'com.gathin.tvhome.renewal.service'
        registration.touch()
        self.assertEqual(installation_blocker(self.installer), 'registration')
        registration.unlink()
        peer = public.parent / 'prv'
        peer.mkdir()
        self.assertEqual(installation_blocker(self.installer), 'legacy-unverified')
        peer.rmdir()
        peer.symlink_to(public)
        self.assertEqual(installation_blocker(self.installer), 'inspection-blocked')
        peer.unlink()
        if os.getuid() != 0:
            public.chmod(0)
            try:
                self.assertEqual(installation_blocker(self.installer), 'legacy-unverified')
            finally:
                public.chmod(0o755)

    def test_lightweight_public_only_rechecks_before_sending_and_completes_clean_install(self):
        from cytv.storage import TVStorageShortfall
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        public = self.root / 'legacy-bus/services/pub'
        public.mkdir(parents=True)
        peer = public.parent / 'prv'

        def change_view():
            peer.mkdir()
            return True

        self.installer.confirm_lightweight = change_view
        with self.assertRaises(TVStorageShortfall) as blocked:
            self.installer.install(self.inventory, 'original-secret')
        self.assertEqual(blocked.exception.media_blocker_detail, 'legacy-unverified')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((self.root / 'requests').exists())
        peer.rmdir()
        self.installer.confirm_lightweight = lambda: True
        self.installer.install(self.inventory, 'original-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [*observer.APPS, package.SCREENSAVER_APP])
        saver = Path(self.base) / 'applications' / package.SCREENSAVER_APP / 'backgrounds'
        self.assertTrue((saver / 'ribbon-video-1080p.mp4').is_file())
        self.assertFalse((saver / 'ribbon-video.mp4').exists())
        self.assertIsNone(self.store.pending(self.profile))

    def test_lightweight_public_only_interruption_limits_removal_to_verified_helper(self):
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        (self.root / 'proc').mkdir()
        public = self.root / 'legacy-bus/services/pub'
        public.mkdir(parents=True)
        self.remote.cut_slot = 0
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.assertTrue(pending['hd_only'])
        (public / 'com.local.nativehome.service.service').touch()
        foreign = public / 'com.gathin.tvhome.renewal.service'
        foreign.touch()
        with self.assertRaises(RuntimeError):
            self.installer.uninstall(full_project=True)
        self.assertEqual(self.store.pending(self.profile), pending)
        self.assertFalse(any(c[1].endswith('/dev/remove') for c in self.remote.calls))
        foreign.unlink()
        result = self.installer.uninstall(full_project=True)
        self.assertTrue(result['verified_clean'])
        self.assertTrue(result['legacy_registrations_unverified'])
        self.assertEqual([c[2]['id'] for c in self.remote.calls if c[1].endswith('/dev/remove')],
                         [operations.HELPER])
        self.assertIsNone(self.store.pending(self.profile))

    def test_lightweight_cleanup_rejects_unsent_and_changed_targets(self):
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        (self.root / 'proc').mkdir()
        self.remote.cut_slot = 0
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.assertTrue(pending['hd_only'])
        catalog = self.root / 'installed.json'
        original = catalog.read_bytes()
        apps = json.loads(original)
        hidden = Path(self.base) / 'applications' / operations.HOME
        helper = Path(self.base) / 'applications' / operations.HELPER / 'appinfo.json'
        info = helper.read_bytes()

        def refused():
            with self.assertRaises(RuntimeError):
                self.installer.uninstall(full_project=True)
            self.assertEqual(self.store.pending(self.profile), pending)
            self.assertFalse(any(c[1].endswith('/dev/remove') for c in self.remote.calls))
            self.assertFalse((self.root / 'private/active/cancel-removal.json').exists())

        for version in (self.installer.manifest['home_version'], '9.9.9'):
            catalog.write_text(json.dumps({**apps, operations.HOME: version}))
            refused()
        catalog.write_bytes(original)
        hidden.mkdir()
        refused()
        hidden.rmdir()
        helper.write_bytes(info + b' ')
        refused()
        helper.write_bytes(info)
        self.assertTrue(self.installer.uninstall(full_project=True)['verified_clean'])
        self.assertEqual([c[2]['id'] for c in self.remote.calls if c[1].endswith('/dev/remove')],
                         [operations.HELPER])
        self.assertIsNone(self.store.pending(self.profile))

    def test_lightweight_cancellation_requires_authenticated_original_slots(self):
        from tests.cytv.test_lightweight import install_media
        install_media(self.installer, 45000)
        (self.root / 'proc').mkdir()
        self.remote.cut_slot = 2
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.store._capsule_path(self.profile, pending['observer_operation']).unlink()
        with self.assertRaises(RuntimeError):
            self.installer.uninstall_project()
        self.assertEqual(self.store.pending(self.profile), pending)
        self.assertFalse(any(c[1].endswith('/dev/remove') for c in self.remote.calls))

    def test_screensaver_install_resumes_without_submitting_the_companion_twice(self):
        app = self.include_screensaver_companion()

        self.remote.cut_slot = 2
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        saved = observer.capsule(self.installer, pending)
        self.assertEqual([slot['app'] for slot in saved['plan']['slots']], [*observer.APPS, app])
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [*observer.APPS, app])

        self.installer.continue_no_root(pending)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [*observer.APPS, app])
        self.assertEqual((Path(self.base) / 'applications' / app / 'index.html').read_bytes(),
                         b'<html></html>')
        self.assertIsNone(self.store.pending(self.profile))

    def test_screensaver_install_can_be_cancelled_when_the_local_capsule_is_missing(self):
        from unittest.mock import Mock
        from cytv.recovery import recover

        self.include_screensaver_companion()
        (self.root / 'proc').mkdir()
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        capsule = self.store.device_dir(self.profile) / ('capsule-' + pending['observer_operation'] + '.json')
        capsule.unlink()
        cancellation = self.root / 'private/active/cancel-removal.json'

        expected = dict(pending['expected'])
        expected[operations.HELPER_STATE + '/apps.json'] = '0' * 64
        self.store.checkpoint(self.profile, expected=expected)
        mismatched = self.store.pending(self.profile)
        ask, write = Mock(return_value='y'), Mock(frontend='desktop')
        recover(self.installer, ask, write, review_confirmed=True)
        ask.assert_not_called()
        refusal = write.recovery_plan.call_args.args[0]
        self.assertEqual(refusal['state'], 'blocked')
        self.assertEqual(refusal['next_step'], 'Save diagnostic report…')
        self.assertEqual(self.store.pending(self.profile), mismatched)
        self.assertFalse(cancellation.exists())
        self.assertFalse(any(call[1].endswith('/dev/remove') for call in self.remote.calls))

        self.store.checkpoint(self.profile, expected=pending['expected'])
        ask.return_value = 'n'
        recover(self.installer, ask, write, review_confirmed=True)
        ask.assert_called_once_with('Remove remaining Clean Your TV packages? [y/N]: ')
        offer = write.recovery_plan.call_args.args[0]
        self.assertEqual(offer['state'], 'ready')
        self.assertEqual(offer['next_step'], 'Continue the remaining cleanup for this TV.')
        self.assertEqual(self.store.pending(self.profile), pending)
        self.assertFalse(cancellation.exists())
        self.assertFalse(any(call[1].endswith('/dev/remove') for call in self.remote.calls))

        ask.return_value = 'y'
        recover(self.installer, ask, write, review_confirmed=True)
        self.assertTrue(write.recovery_plan.call_args.args[0]['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])
        self.assertEqual([call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')],
                         [operations.HELPER])

    def test_unconfirmed_home_launch_requires_exact_foreground_to_remove_then_install_fresh(self):
        from unittest.mock import Mock
        from cytv.errors import TVCommandError, TVRejected, UserError
        from cytv.transport import SSH

        (self.root / 'proc').mkdir()
        self.installer.install(self.inventory, 'original-secret')
        installed = self.root / 'installed.json'
        packages = installed.read_bytes()
        self.assertEqual(set(json.loads(packages)), set(observer.APPS))
        directory = self.store.device_dir(self.profile)
        removal = self.store.request_clean_removal(self.profile)
        self.installer.store = self.store = state.Store(self.store.root)
        manager = 'com.webos.applicationManager/'
        home = 'com.webos.app.home'
        commands = []
        original = self.remote.luna
        ssh = SSH(None)
        launch_output = b''
        launch_status = 0
        self.installer.reconnect = Mock(side_effect=AssertionError('Unexpected automatic reconnect'))

        def channel(command, deadline):
            binary, mode, count, uri, body = shlex.split(command)
            self.assertEqual((binary, mode, count), ('/usr/bin/luna-send-pub', '-n', '1'))
            commands.append((uri, json.loads(body)))
            if uri.endswith('/getForegroundAppInfo'):
                output, status = foreground, 0
            else:
                output, status = launch_output, launch_status
            reply = Mock(closed=status == -1)
            reply.recv_ready.side_effect = [bool(output), False]
            reply.recv.return_value = output
            reply.recv_stderr_ready.return_value = False
            reply.exit_status_ready.return_value = True
            reply.recv_exit_status.return_value = status
            return reply

        def luna(uri, payload, **kwargs):
            if uri in (manager + 'launch', manager + 'getForegroundAppInfo'):
                return ssh.luna(uri, payload, **kwargs)
            return original(uri, payload, **kwargs)

        ssh.channel = channel
        self.remote.luna = luna
        expected = [('luna://' + manager + 'launch', {'id': home}),
                    ('luna://' + manager + 'getForegroundAppInfo', {})]
        for launch_output, launch_status, error_type, reason in (
                (b'{"returnValue":false,"errorCode":-103}', 0, TVRejected, 'user-error'),
                (b'', 1, TVCommandError, 'user-error'),
                (b'', -1, TVCommandError, 'ssh-exit-status-missing')):
            with self.subTest(launch_status=launch_status, launch_output=launch_output):
                commands.clear()
                with self.assertRaises(error_type) as caught:
                    self.installer.uninstall_project()
                self.assertEqual(caught.exception.reason_code, reason)
                self.assertEqual(commands, expected[:1])
                self.installer.reconnect.assert_not_called()
                self.assertEqual(installed.read_bytes(), packages)
                pending = self.store.pending(self.profile)
                self.assertEqual(pending['removal_operation'], removal['removal_operation'])
                self.assertEqual(pending['stage'], 'requested')
                self.assertFalse(pending.get('removals'))
        launch_output, launch_status = b'', 0

        for foreground in (b'', b'{"returnValue":true}', b'{"returnValue":true,"appId":[]}',
                           b'{"returnValue":false,"errorCode":-103,"appId":"com.webos.app.home"}',
                           b'{"returnValue":true,"pairingType":"PROMPT","appId":"com.webos.app.home"}',
                           b'{"returnValue":true,"appId":"com.webos.app.livetv"}',
                           b'{"returnValue":true,"appId":"com.webos.app.hdmi1"}',
                           b'{"returnValue":true,"appId":"com.gathin.tvhome"}'):
            with self.subTest(foreground=foreground):
                commands.clear()
                try:
                    self.installer.uninstall_project()
                except UserError as error:
                    self.assertEqual(error.reason_code, 'controls-unverified')
                else:
                    self.fail('Removal continued without confirmed LG Home foreground')
                self.assertEqual(commands, expected)
                self.assertEqual(installed.read_bytes(), packages)
                self.assertEqual(self.store.pending(self.profile)['removal_operation'], removal['removal_operation'])
                self.assertEqual(self.store.pending(self.profile)['stage'], 'requested')
                self.assertFalse(self.store.pending(self.profile).get('removals'))
                self.assertFalse(any(call[1].endswith('/dev/remove') for call in self.remote.calls))

        commands.clear()
        foreground = b'{"returnValue":false,"errorCode":-1}'
        with patch('websockets.sync.client.connect') as connect, self.assertRaises(UserError) as unpaired:
            self.installer.uninstall_project()
        self.assertEqual(unpaired.exception.reason_code, 'controls-unverified')
        connect.assert_not_called()
        self.assertEqual(commands, expected)
        self.assertEqual(installed.read_bytes(), packages)

        commands.clear()
        foreground = b'{"returnValue":true,"appId":"com.webos.app.home"}'
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertEqual(commands, expected)
        self.assertEqual([call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')],
                         list(observer.APPS))
        self.assertEqual(json.loads(installed.read_bytes()), {})
        self.assertIsNone(self.store.pending(self.profile))
        completed = directory / 'clean-removal.json'
        evidence = completed.read_bytes()
        self.assertEqual(json.loads(evidence)['removal_operation'], removal['removal_operation'])

        self.remote.luna = original
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS) * 2)
        self.assertEqual(installed.read_bytes(), packages)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(completed.exists())
        archives = list(directory.glob('clean-removal-history-*.json'))
        self.assertEqual([file.read_bytes() for file in archives], [evidence])

    def test_removal_review_checks_binding_without_touching_evidence(self):
        from cytv.desktop import DesktopConsole
        from cytv.diagnostic_context import status_summary
        from cytv.errors import UserError
        from cytv.recovery import recover

        run = self.remote.run
        def interrupt(command, data=None, timeout=30):
            if data and data.startswith(b'!<arch>'):
                raise OSError('simulated upload interruption')
            return run(command, data, timeout)

        self.remote.run = interrupt
        with self.assertRaises(UserError):
            self.installer.install(self.inventory, 'fixture')
        self.remote.run = run
        (self.root / 'proc').mkdir()
        stage, = (self.root / 'public').glob('cytv-*')
        stage.chmod(0o777)
        pending = self.store.request_clean_removal(self.profile)
        capsule = self.store._capsule_path(self.profile, pending['previous']['observer_operation'])

        def evidence():
            return {str(path): path.read_bytes()
                    for root in (self.root / 'private', self.store.root)
                    for path in root.rglob('*') if path.is_file()}

        before = evidence()
        status = self.installer.observe_recovery()
        self.assertEqual(status_summary(status)['removal_binding'],
                         {'capsule': 'verified', 'reservation': 'matched'})
        self.assertEqual(evidence(), before)
        capsule.unlink()
        without_capsule = evidence()
        status = self.installer.observe_recovery()
        self.assertEqual(status_summary(status)['removal_binding'],
                         {'capsule': 'capsule-missing', 'reservation': 'matched'})
        self.assertEqual(evidence(), without_capsule)
        console = DesktopConsole(lambda *_: None)
        recover(self.installer, lambda _: 'n', console, initial_observation=status)
        self.assertEqual(evidence(), without_capsule)

        # Even after a successful review, removal must recheck the TV plan.
        plan_path = self.root / 'private/operations' / pending['previous']['observer_operation'] / 'plan.json'
        original = plan_path.read_bytes()
        plan = json.loads(original)
        plan['diagnostic_id'] = '0' * 32
        plan_path.write_text(observer.canonical(plan))
        with self.assertRaisesRegex(UserError, 'reservation could not be verified'):
            recover(self.installer, lambda _: 'y', console, initial_observation=status)
        self.assertFalse((self.root / 'private/active/cancel-removal.json').exists())
        self.assertFalse((self.root / 'requests').exists())
        plan_path.write_bytes(original)

        active = self.root / 'private/active'
        owner, = active.iterdir()
        competing_owner = active / ('owner-' + '0' * 32 + '.json')
        owner.rename(competing_owner)
        before_conflict = evidence()
        conflict = self.installer.observe_recovery()
        self.assertEqual(conflict['removal_binding']['reservation'], 'conflict')
        self.assertNotIn('continue-removal', conflict['assessment']['actions'])
        self.assertEqual(evidence(), before_conflict)
        competing_owner.rename(owner)

        recover(self.installer, lambda _: 'y', console)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((self.root / 'private' / 'active').exists())
        self.assertFalse(capsule.exists())
        self.assertFalse((self.root / 'requests').exists())
        self.assertTrue(self.installer.install(self.inventory, 'fresh-secret')['launch_requested'])
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))

    def test_missing_capsule_with_incomplete_history_requires_only_live_reservation_proof(self):
        from cytv.errors import UserError

        run = self.remote.run

        def interrupt(command, data=None, timeout=30):
            if data and data.startswith(b'!<arch>'):
                raise OSError('simulated upload interruption')
            return run(command, data, timeout)

        self.remote.run = interrupt
        with self.assertRaises(UserError):
            self.installer.install(self.inventory, 'fixture')
        self.remote.run = run
        (self.root / 'proc').mkdir()
        pending = self.store.request_clean_removal(self.profile)
        operation = pending['previous']['observer_operation']
        self.store._capsule_path(self.profile, operation).unlink()
        private = self.root / 'private'
        operation_dir = private / 'operations' / operation
        (operation_dir / 'plan.json').unlink()

        active = private / 'active'
        prepared = operation_dir / 'reservation'
        for reservation in (active, prepared):
            with self.subTest(reservation=reservation.name):
                binding = self.installer.observe_recovery()['removal_binding']
                self.assertEqual(binding, {'capsule': 'capsule-missing', 'reservation': 'unverified'})
                with self.assertRaisesRegex(UserError, 'reservation could not be verified'):
                    self.installer.continue_clean_removal(self.store.pending(self.profile))
                self.assertFalse((reservation / 'cancel-removal.json').exists())
                self.assertFalse((self.root / 'requests').exists())
                if reservation == active:
                    active.rename(prepared)

        shutil.rmtree(prepared)
        binding = self.installer.observe_recovery()['removal_binding']
        self.assertEqual(binding, {'capsule': 'capsule-missing', 'reservation': 'absent'})
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((self.root / 'requests').exists())

    def test_cli_cancels_owned_partial_install_and_can_install_fresh(self):
        from cytv import cli
        (self.root / 'proc').mkdir()
        self.remote.cut = True
        with self.store.lock(self.profile), self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        old = self.store.pending(self.profile)
        plan = observer.capsule(self.installer, old)['plan']
        directory = self.store.device_dir(self.profile)
        original = (directory / 'operation.json').read_bytes()
        self.store.save(self.profile)
        (directory / 'known_hosts').write_text('trusted-by-fixture\n')
        args = ['uninstall', '--host', self.profile['host'], '--edition', 'no-root',
                '--data-dir', str(self.store.root), '--yes', '--non-interactive', '--language', 'en']
        output = []

        def remove():
            with patch('cytv.cli.package.verify_payload', return_value=self.installer.manifest):
                return cli.main(args, write=output.append, connect=lambda *_: self.remote,
                                payload_root=self.installer.payload)

        with self.store.lock(self.profile):
            self.assertNotEqual(remove(), 0)
        self.assertEqual((directory / 'operation.json').read_bytes(), original)
        self.assertEqual(remove(), 0, output)
        self.assertIsNone(self.store.pending(self.profile), output)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])
        self.assertFalse((self.root / 'private/active').exists())
        self.assertEqual([call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')],
                         [operations.HELPER])
        finished = json.loads((directory / 'clean-removal.json').read_text())
        self.assertEqual((directory / finished['original_receipt']).read_bytes(), original)
        self.assertEqual(finished['previous']['observer_operation'], plan['operation'])
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER, *observer.APPS])

    def test_second_recovery_window_can_refresh_the_original_package_result(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from cytv import cli
        from cytv.desktop import DesktopConsole

        # This test synchronizes two windows on a durable terminal. A slow
        # fixture process must not turn it into the lost-terminal scenario.
        self.remote.observer_timeout_ms = 15000
        self.remote.cut = True
        with self.store.lock(self.profile), self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        self.assertFalse(self.remote.cut, 'fixture never observed the original successful terminal')
        self.store.save(self.profile)
        directory = self.store.device_path(self.profile)
        (directory / 'known_hosts').write_text('trusted-by-fixture\n')
        watching, refresh_finished = Event(), Event()
        run = self.remote.run

        def pause_writer(command, data=None, timeout=30):
            result = run(command, data, timeout)
            if not watching.is_set() and self.remote.calls[-1] == ('observer', 'readback', 1):
                watching.set()
                self.assertTrue(refresh_finished.wait(15))
            return result

        self.remote.run = pause_writer
        flags = ['--edition', 'no-root', '--data-dir', str(self.store.root), '--language', 'en']

        def open_window(command, events, connect, *, host=self.profile['host']):
            return cli.main([command, '--host', host, *flags], ask=lambda _: 'y',
                            write=DesktopConsole(lambda *event: events.append(event)), connect=connect)

        writer, second, refreshed, unrelated = [], [], [], []
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(open_window, 'recover', writer, lambda *_: self.remote)
            try:
                first.add_done_callback(lambda _: watching.set())
                self.assertTrue(watching.wait(30), writer)
                if first.done():
                    self.fail(f'Recovery exited before the second window: {first.result()} {writer}')
                original = (directory / 'operation.json').read_bytes()

                def rejected_connect(*_):
                    self.fail('A second recovery window must not connect as a writer')

                self.assertEqual(open_window('recover', second, rejected_connect), 2, second)
                self.assertIn('operation-active', [value['code'] for kind, value in second if kind == 'failure-help'])
                self.assertIn('operation-active', [value.get('disposition') for kind, value in second if kind == 'recovery-plan'])

                def reader_connect(profile, saved, secret, trust, *, persist):
                    self.assertEqual((profile, saved, persist), (self.profile, directory, False))
                    self.assertFalse(trust(None, False))
                    return self.remote

                def changed_receipt(*_, persist):
                    (directory / 'operation.json').unlink()
                    return self.remote

                offset = len(self.remote.calls)
                try:
                    self.assertEqual(open_window('status', [], changed_receipt), 2)
                    self.assertEqual(len(self.remote.calls), offset)
                finally:
                    (directory / 'operation.json').write_bytes(original)

                def receipt_clears_with_the_reply(command, data=None, timeout=30):
                    result = pause_writer(command, data, timeout)
                    if self.remote.calls[-1] == ('observer', 'status', None):
                        (directory / 'operation.json').unlink(missing_ok=True)
                    return result

                cleared = []
                try:
                    self.remote.run = receipt_clears_with_the_reply
                    self.assertEqual(open_window('status', cleared, reader_connect), 2, cleared)
                    self.assertFalse(any(kind == 'text' and '"terminal":' in value
                                         for kind, value in cleared), cleared)
                finally:
                    self.remote.run = pause_writer
                    (directory / 'operation.json').write_bytes(original)

                offset = len(self.remote.calls)
                self.assertEqual(open_window('status', refreshed, reader_connect), 0, refreshed)
                self.assertTrue(any(kind == 'text' and '"terminal": "success"' in value
                                    for kind, value in refreshed), refreshed)
                self.assertTrue(all(call[1] in ('status', 'artifacts') for call in self.remote.calls[offset:]
                                    if call[0] == 'observer'))
                self.assertEqual((directory / 'operation.json').read_bytes(), original)
                self.assertEqual(open_window('status', [], lambda profile, saved, secret, trust: self.remote), 0)

                other = Remote()
                other.close = lambda: None
                self.assertEqual(open_window('status', unrelated, lambda *_: other, host='other-tv'), 0, unrelated)
                self.assertTrue(other.calls)
                self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
            finally:
                refresh_finished.set()
            self.assertEqual(first.result(timeout=15), 0, writer)
        self.assertIsNone(self.store.pending(self.profile))

    def test_owned_fence_survives_lost_acknowledgement_and_blocks_old_attach(self):
        from cytv.errors import UserError
        (self.root / 'proc').mkdir()
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        plan = observer.capsule(self.installer, self.store.pending(self.profile))['plan']
        original_source = self.root / 'private/operations' / plan['operation'] / 'observer.js'
        source_bytes = original_source.read_bytes()
        observed = []

        def disconnect_once(request, reply):
            if not observed and reply.get('cancellation', {}).get('reservation'):
                observed.append(request['removal'])
                raise UserError('Connection interrupted', reason_code='connection-interrupted')

        self.remote.cut_after_cleanup = disconnect_once
        with self.assertRaises(UserError):
            self.installer.uninstall_project()
        active = self.root / 'private/active'
        self.assertEqual(sorted(p.name for p in active.iterdir()),
                         ['cancel-removal.json', 'owner-' + plan['operation'] + '.json'])
        self.assertEqual(original_source.read_bytes(), source_bytes)
        with self.assertRaises(UserError):
            observer.invoke(self.remote, plan, 'attach')
        self.installer.store = state.Store(self.store.root)
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        finished = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(observed, [finished['removal_operation']])
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])

    def test_interrupted_two_link_fence_publication_is_resumable(self):
        (self.root / 'proc').mkdir()
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        old = self.store.pending(self.profile)
        self.remote.transform_cleanup = lambda code: code.replace(
            'fs.linkSync(tmp,fence);', 'fs.linkSync(tmp,fence);process.exit(79);')
        with self.assertRaises(RuntimeError):
            self.installer.uninstall_project()
        goal = self.store.pending(self.profile)['removal_operation']
        marker = self.root / 'private/active/cancel-removal.json'
        self.assertEqual(marker.stat().st_nlink, 2)
        self.remote.transform_cleanup = lambda code: code
        observation = self.installer.observe_recovery()
        self.assertEqual(observation['removal_binding'],
                         {'capsule': 'verified', 'reservation': 'interrupted'})
        self.assertIn('continue-removal', observation['assessment']['actions'])
        self.assertEqual(marker.stat().st_nlink, 2)
        self.store._capsule_path(self.profile, old['observer_operation']).unlink()
        plan_path = self.root / 'private/operations' / old['observer_operation'] / 'plan.json'
        self.remote.transform_cleanup = lambda code: code.replace(
            'if(stat)remove(opdir,stat);',
            'if(stat){fs.unlinkSync(opdir+"/plan.json");process.exit(79);}')
        self.installer.store = state.Store(self.store.root)
        with self.assertRaises(RuntimeError):
            self.installer.uninstall_project()
        self.assertFalse(plan_path.exists())
        self.assertTrue(plan_path.parent.exists())
        self.assertEqual(self.store.pending(self.profile)['stage'], 'verified-clean')
        self.remote.transform_cleanup = lambda code: code
        self.installer.store = state.Store(self.store.root)
        self.assertEqual(self.installer.observe_recovery()['removal_binding'],
                         {'capsule': 'capsule-missing', 'reservation': 'absent'})
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertFalse(marker.exists())
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])
        finished = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(finished['removal_operation'], goal)
        self.assertEqual(finished['previous'], old)
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER, *observer.APPS])

    def test_worker_admitted_before_fence_can_publish_claim_during_drain(self):
        from concurrent.futures import ThreadPoolExecutor
        from time import monotonic, sleep

        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        original = observer.capsule(self.installer, self.store.pending(self.profile))
        plan = original['plan']
        observer.readback(self.installer, original, 0)
        observer.invoke(self.remote, plan, 'readback', 0)
        opdir = self.root / 'private/operations' / plan['operation']
        ready = self.root / 'worker-attached'
        resume = self.root / 'release-worker'
        sender = self.remote.sender.read_text()
        late_sender = self.root / 'late-sender'
        late_sender.write_text(sender.replace(
            "print(json.dumps({'returnValue':True,'details':{'state':terminal}}),flush=True)",
            "sys.exit(0)"))
        late_sender.chmod(0o700)
        data = {'root': str(self.root / 'private'), 'public_root': str(self.root / 'public'),
                'plan': plan, 'command': 'worker', 'slot': 1, 'sender': str(late_sender), 'timeout': 3000}
        # Instrument the bundled observer in memory to hold the real worker just
        # after attached(), before the exclusive package claim. On-disk bytes stay exact.
        hold = 'fs.writeFileSync(' + json.dumps(str(ready)) + ', "ready");' + (
            'while(!exists(' + json.dumps(str(resume)) + ')){}')
        worker = observer.PROGRAM.replace('attached();predecessor(i);', 'attached();' + hold + 'predecessor(i);')
        child = subprocess.Popen([shutil.which('node'), '-e', worker, json.dumps(data)], stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (child.kill(), child.wait()) if child.poll() is None else None)
        fake_proc = self.root / 'proc' / str(child.pid)
        fake_proc.mkdir(parents=True)
        (fake_proc / 'cmdline').write_text('/usr/bin/node\0' + str(opdir / 'observer.js') + '\0')
        deadline = monotonic() + 5
        while not ready.exists() and child.poll() is None and monotonic() < deadline:
            sleep(.01)
        self.assertTrue(ready.exists())
        self.assertFalse((opdir / 'claim-1.json').exists())
        self.store._capsule_path(self.profile, plan['operation']).unlink()

        def release_after_poll_starts():
            deadline = monotonic() + 5
            polling = self.root / 'idle-first-sample'
            while not polling.exists() and monotonic() < deadline:
                sleep(.01)
            resume.touch()
            self.assertTrue(polling.exists())
            self.assertEqual(child.wait(timeout=5), 0)
            shutil.rmtree(fake_proc)

        self.remote.transform_cleanup = lambda code: code.replace(
            'setTimeout(checkIdle,250);return;',
            'fs.writeFileSync(' + json.dumps(str(self.root / 'idle-first-sample')) +
            ',"polling");setTimeout(checkIdle,250);return;')
        with ThreadPoolExecutor(max_workers=1) as executor:
            released = executor.submit(release_after_poll_starts)
            result = self.installer.uninstall_project()
            released.result()
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.assertTrue(result.get('restart_required'), result)
        self.assertTrue((opdir / 'claim-1.json').exists())
        self.assertEqual([call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')],
                         list(observer.APPS))
        self.assertEqual(json.loads((self.root / 'installed.json').read_text()), {})
        self.assertFalse((opdir / 'terminal-1.json').exists())
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['original-package-unverified'])

        luna = self.remote.luna
        def idle(uri, payload, **options):
            if uri.endswith('/status'):
                return {'returnValue': True, 'status': {'apps': []}}
            return luna(uri, payload, **options)

        self.remote.luna = idle
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS)*2)

    def test_legacy_omitted_helper_removes_and_supports_fresh_install(self):
        from cytv.errors import UserError

        for lost in (False, True):
            with self.subTest(lost=lost):
                case = OriginalOperationIntegration()
                case.setUp()
                try:
                    case.run_legacy_omitted_helper_history(lost, UserError)
                finally:
                    case.doCleanups()

    def run_legacy_omitted_helper_history(self, lost, error_type):
        (self.root/'proc').mkdir()
        (self.root/'legacy-bus/services/pub').mkdir(parents=True)
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        app = operations.HELPER
        self.remote.omit.add(app)
        (self.root/'legacy-bus/services/pub'/(app+'.service.service')).write_text('[D-BUS Service]\n')
        goal = self.store.request_clean_removal(self.profile)['removal_operation']
        original_luna = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri.endswith('/dev/remove'):
                reply = original_luna(uri,payload,**kwargs)
                if lost:
                    raise error_type('Connection interrupted', reason_code='connection-interrupted')
                return reply
            if uri.endswith('/getAppInfo'):
                from cytv.errors import TVRejected
                raise TVRejected('Denied',{'returnValue':False,'errorCode':-1},uri)
            return original_luna(uri,payload,**kwargs)

        self.remote.luna = luna
        if lost:
            with self.assertRaises(error_type):
                self.installer.uninstall_project()
            pending = self.store.pending(self.profile)
            self.assertEqual(pending['removal_operation'],goal)
            self.assertEqual(pending['removals'],{app:'submitted'})
            self.installer.store = state.Store(self.store.root)

            def idle(uri, payload, **kwargs):
                if uri.endswith('/status'):
                    return {'returnValue':True,'status':{'apps':[]}}
                return luna(uri,payload,**kwargs)
            self.remote.luna = idle
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual([call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')],[app])
        completed = json.loads((self.store.device_dir(self.profile)/'clean-removal.json').read_text())
        self.assertEqual(completed['removal_operation'],goal)
        self.remote.omit.clear()
        self.installer.install(self.inventory,'fresh-secret')
        self.assertEqual((self.root/'requests').read_text().splitlines(),[app,*observer.APPS])

    def test_unanswered_optional_monitor_allows_supported_remove_and_fresh_install(self):
        for mode in ('empty', 'timeout'):
            with self.subTest(mode=mode):
                case = OriginalOperationIntegration()
                case.setUp()
                try:
                    case.unanswered_monitor_history(mode)
                finally:
                    case.doCleanups()

    def unanswered_monitor_history(self, mode):
        from unittest.mock import Mock
        from cytv.errors import UserError
        from cytv.transport import SSH

        (self.root/'proc').mkdir()
        self.remote.cut = True
        app = operations.HELPER
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        installed = self.root/'installed.json'
        self.assertEqual(set(json.loads(installed.read_text())), {app})
        self.installer.store = self.store = state.Store(self.store.root)
        original = self.remote.luna
        monitor = object.__new__(SSH)
        monitor.root = False
        channel = Mock()
        monitor.channel = Mock(return_value=channel)
        monitor.chunks = (lambda channel, timeout: iter(())) if mode == 'empty' else (
            lambda channel, timeout: SSH.chunks(monitor, channel, 0))
        uri = 'com.webos.appInstallService/status'
        goal = self.store.request_clean_removal(self.profile)
        idle = False
        removals = []

        def luna(endpoint, payload, **options):
            if endpoint == uri:
                if idle:
                    return {'returnValue':True, 'status':{'apps':[]}}
                return monitor.luna(endpoint, payload, **options)
            if endpoint.endswith('/dev/remove'):
                removals.append(payload['id'])
            return original(endpoint, payload, **options)

        self.remote.luna = luna
        with self.assertRaises(UserError) as strict:
            operations.require_removal_idle(monitor, self.profile, goal)
        expected = 'user-error' if mode == 'empty' else 'operation-timeout'
        self.assertEqual(strict.exception.reason_code, expected)
        channel.close.reset_mock()

        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        channel.close.assert_called_once()
        self.assertEqual(removals, [app])
        self.assertEqual(json.loads(installed.read_text()), {})
        self.assertIsNone(self.store.pending(self.profile))
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertIsNone(self.store.pending(self.profile))

        # An already submitted vendor request still needs independent settlement.
        remove = self.remote.luna
        def lose_vendor_reply(endpoint, payload, **options):
            reply = remove(endpoint, payload, **options)
            if endpoint.endswith('/dev/remove') and payload['id'] == app:
                raise UserError('Connection interrupted', reason_code='connection-interrupted')
            return reply

        self.remote.luna = lose_vendor_reply
        with self.assertRaisesRegex(UserError, 'Connection interrupted'):
            self.installer.uninstall_project()
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['removals'], {app:'submitted'})
        self.remote.luna = luna
        self.assertTrue(self.installer.uninstall_project()['restart_required'])
        self.assertEqual(removals.count(app), 2)
        idle = True
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertEqual(removals.count(app), 2)
        completed = json.loads((self.store.device_dir(self.profile)/'clean-removal.json').read_text())
        self.assertEqual(completed['removal_operation'], pending['removal_operation'])

    def test_second_lost_vendor_reply_needs_proof_newer_than_second_request(self):
        from cytv.errors import UserError

        (self.root / 'proc').mkdir()
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        app = operations.HELPER
        residue = Path(self.base) / 'applications' / app / 'appinfo.json'
        registered = self.root / 'installed.json'
        original_luna = self.remote.luna
        submissions = []

        def luna(uri, payload, **kwargs):
            if uri.endswith('/dev/remove'):
                submissions.append((self.remote.boot, payload['id']))
                if len(submissions) == 2:
                    registered.write_text('{}')
                raise UserError('Connection interrupted', reason_code='connection-interrupted')
            return original_luna(uri, payload, **kwargs)

        self.remote.luna = luna
        goal = self.store.request_clean_removal(self.profile)['removal_operation']
        first_kernel = self.remote.boot
        with self.assertRaises(UserError):
            self.installer.uninstall_project()
        self.assertTrue(self.installer.uninstall_project()['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof']['kernel'], first_kernel)

        self.remote.boot = second_kernel = '22222222-2222-2222-2222-222222222222'
        with self.assertRaises(UserError):
            self.installer.uninstall_project()
        self.assertEqual(json.loads(registered.read_text()), {})
        self.assertEqual(submissions, [(first_kernel, app), (second_kernel, app)])
        self.assertEqual(self.store.pending(self.profile)['removals'], {app: 'submitted'})
        self.assertTrue(self.installer.uninstall_project().get('restart_required'))
        self.assertTrue(residue.exists())
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof']['kernel'], second_kernel)
        with self.assertRaises(UserError) as waiting:
            self.installer.uninstall_project()
        self.assertEqual(waiting.exception.reason_code, 'removal-terminal-unknown')
        self.assertTrue(residue.exists())

        self.remote.boot = '33333333-3333-3333-3333-333333333333'
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertFalse(residue.exists())
        self.assertEqual(submissions, [(first_kernel, app), (second_kernel, app)])
        completed = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(completed['removal_operation'], goal)
        self.installer.install(self.inventory, 'fresh-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [app, *observer.APPS])

    def test_mixed_removal_keeps_original_eim_settlement_after_vendor_reply_loss(self):
        from cytv import cli
        from cytv.errors import UserError

        (self.root / 'proc').mkdir()
        status_idle = False
        lose_eim = True
        inputs = set()
        removals = []
        actions = []
        original_luna = self.remote.luna

        def luna(uri, payload, **options):
            if uri.endswith('/status') and status_idle:
                return {'returnValue': True, 'status': {'apps': []}}
            if uri.endswith('/addDevice'):
                inputs.add(payload['appId'])
                if lose_eim:
                    raise UserError('Connection interrupted during EIM reply', reason_code='connection-interrupted')
            if uri.endswith('/getAllInputStatus'):
                return {'returnValue': True, 'devices': [{'appId': app} for app in sorted(inputs)]}
            if uri.endswith('/deleteDevice'):
                inputs.discard(payload['appId'])
            if uri.endswith('/dev/remove'):
                removals.append((self.remote.boot, payload['id']))
                terminal = original_luna(uri, payload, **options)
                if payload['id'] == operations.HELPER:
                    raise UserError('Connection interrupted during vendor reply', reason_code='connection-interrupted')
                return terminal
            return original_luna(uri, payload, **options)

        def remove():
            self.installer.store = self.store = state.Store(self.store.root)
            with self.store.lock(self.profile):
                return self.installer.uninstall_project()

        self.remote.luna = luna
        self.remote.cut_after_cleanup = lambda request, reply: actions.append(request['action'])
        with self.store.lock(self.profile), self.assertRaisesRegex(UserError, 'EIM reply'):
            self.installer.install(self.inventory, 'original-secret')
        old = self.store.pending(self.profile)
        opdir = self.root / 'private/operations' / old['observer_operation']
        self.assertTrue((opdir / 'config-claim-eim.json').exists())
        self.assertFalse((opdir / 'config-result-eim.json').exists())
        self.assertEqual(inputs, {operations.HOME})

        self.assertTrue(remove()['restart_required'])
        first = self.store.pending(self.profile)
        self.assertEqual(first['cleanup_restart_triggers'], ['original-configuration-unverified'])
        self.assertEqual(first['cleanup_boot_proof']['kernel'], self.remote.boot)
        with self.assertRaises(UserError) as waiting:
            remove()
        self.assertEqual(waiting.exception.reason_code, 'removal-terminal-unknown')
        self.assertFalse(removals)

        self.remote.boot = kernel_b = '22222222-2222-2222-2222-222222222222'
        checkpoint = state.Store.checkpoint

        def lose_checkpoint_ack(store, profile, **fields):
            checkpoint(store, profile, **fields)
            if 'cleanup_original_configuration_settled' in fields:
                raise OSError('Host interrupted after configuration settlement')

        with patch.object(state.Store, 'checkpoint', lose_checkpoint_ack):
            with self.assertRaisesRegex(OSError, 'after configuration settlement'):
                remove()
        self.assertFalse(removals)
        self.assertEqual(inputs, {operations.HOME})
        with self.assertRaisesRegex(UserError, 'vendor reply'):
            remove()
        self.assertEqual(self.store.pending(self.profile)['removals'], {operations.HELPER: 'submitted'})
        self.assertEqual(removals, [(kernel_b, operations.HELPER)])
        self.assertFalse(inputs)
        self.assertTrue(remove()['restart_required'])
        second = self.store.pending(self.profile)
        self.assertEqual(second['cleanup_restart_triggers'], ['package-removal-unverified'])
        self.assertEqual(second['cleanup_boot_proof']['kernel'], kernel_b)
        with self.assertRaises(UserError) as waiting:
            remove()
        self.assertEqual(waiting.exception.reason_code, 'removal-terminal-unknown')
        self.assertEqual(removals, [(kernel_b, operations.HELPER)])
        self.assertFalse((opdir / 'config-result-eim.json').exists())

        status_idle = True
        self.store.save(self.profile)
        (self.store.device_dir(self.profile) / 'known_hosts').write_text('trusted-by-fixture\n')
        args = ['uninstall', '--host', self.profile['host'], '--edition', 'no-root',
                '--data-dir', str(self.store.root), '--yes', '--non-interactive', '--language', 'en']
        output = []
        before = len(actions)
        with patch('cytv.cli.package.verify_payload', return_value=self.installer.manifest):
            self.assertEqual(cli.main(args, write=output.append, connect=lambda *_: self.remote,
                                      payload_root=self.installer.payload), 0, output)
        self.assertIsNone(self.store.pending(self.profile), output)
        self.assertNotIn('boot-create', actions[before:])
        self.assertEqual(removals, [(kernel_b, operations.HELPER), (kernel_b, operations.HOME)])
        self.assertEqual(json.loads((self.root / 'installed.json').read_text()), {})
        self.assertFalse((self.root / 'private/active').exists())
        self.assertFalse(inputs)
        finished = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(finished['removal_operation'], first['removal_operation'])

        lose_eim = False
        with self.store.lock(self.profile):
            self.installer.install(self.inventory, 'fresh-secret')
        self.assertEqual(inputs, {operations.HOME})
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS) * 2)
        self.assertIsNone(self.store.pending(self.profile))

    def test_closed_release_cut_with_missing_historical_launch_result_allows_removal(self):
        from cytv.errors import UserError
        (self.root / 'proc').mkdir()
        invoke = observer.invoke
        cut = []

        def lose_release(remote, plan, command, *args, **kwargs):
            if command == 'release' and not cut:
                cut.append(plan)
                installed = self.root / 'private/operations' / plan['operation']
                active = self.root / 'private/active'
                owner = active / ('owner-' + plan['operation'] + '.json')
                # Run the real producer through durable closure, before its
                # owner unlink (equivalent to loss of power or SSH here).
                source = observer.PROGRAM.replace(
                    "if(exists(active+'/'+marker)){",
                    "throw Error('synthetic release cut');if(exists(active+'/'+marker)){", 1)
                original_run = remote.run

                def run(command, **options):
                    words = split_observer_command(command)
                    code = words[words.index('-e') + 1].replace(observer.PROGRAM, source)
                    return original_run('/usr/bin/node -e ' + shlex.quote(code) + ' ' +
                                        shlex.quote(words[-1]), **options)

                with patch.object(remote, 'run', side_effect=run):
                    with self.assertRaises(UserError):
                        invoke(remote, plan, command, *args, **kwargs)
                self.assertTrue(owner.exists())
                self.assertTrue((installed / 'closed.json').exists())
                (installed / 'config-result-launch.json').unlink()
                raise UserError('Connection interrupted', reason_code='connection-interrupted')
            return invoke(remote, plan, command, *args, **kwargs)

        with patch.object(observer, 'invoke', side_effect=lose_release):
            with self.assertRaises(UserError):
                self.installer.install(self.inventory, 'original-secret')
        self.assertTrue(self.installer.uninstall_project()['verified_clean'])
        self.assertFalse((self.root / 'private/active').exists())
        self.assertEqual([call[2]['id'] for call in self.remote.calls if call[1].endswith('/dev/remove')],
                         list(observer.APPS))

    @unittest.skipIf(getattr(os,'getuid',lambda:0)()==0,'Requires an unprivileged Developer Mode user')
    def test_execute_only_tmp_uses_owned_jail_storage_and_resumes_pinned_operation(self):
        jail=self.root/'jail';jail.mkdir(mode=0o755)
        blocked=self.root/'blocked-tmp';blocked.mkdir(mode=0o111)
        self.addCleanup(blocked.chmod,0o755)
        private=str(jail/'.cytv-installer')
        self.remote.cut=True
        with patch.object(observer,'ROOT',str(blocked/'.cytv-installer')), \
             patch.object(observer,'JAIL_ROOT',private,create=True):
            with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
            pending=self.store.pending(self.profile)
            self.assertIsNotNone(pending)
            saved=observer.capsule(self.installer,pending)
            self.assertEqual(saved['plan']['private_root'],private)
            self.assertEqual(Path(private).stat().st_mode&0o777,0o700)
            self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])
            # Continuation must use the original owned leaf even when its
            # parent loses write access, without selecting another root.
            jail.chmod(0o555);self.addCleanup(jail.chmod,0o755)
            before=len(self.remote.calls)
            self.installer.continue_no_root(pending)
            self.assertFalse(any(call[:2]==('observer','storage-select') for call in self.remote.calls[before:]))
            self.assertIsNone(self.store.pending(self.profile))
            self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS))
            self.assertTrue((Path(private)/'operations'/pending['observer_operation']/'closed.json').exists())
            self.assertEqual(list((self.root/'public').iterdir()),[])

    def test_existing_legacy_storage_is_not_bypassed_for_a_new_jail_root(self):
        (self.root/'private').mkdir(mode=0o755)  # Unsafe private leaf; never repair it.
        jail=self.root/'jail';jail.mkdir(mode=0o755)
        with patch.object(observer,'JAIL_ROOT',str(jail/'.cytv-installer'),create=True):
            with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((jail/'.cytv-installer').exists())
        self.assertEqual((self.root/'private').stat().st_mode&0o777,0o755)
        self.assertFalse((self.root/'requests').exists())

    def test_two_existing_private_roots_refuse_setup_without_repair_or_submission(self):
        (self.root/'private').mkdir(mode=0o700)
        jail=self.root/'jail';jail.mkdir(mode=0o755)
        alternative=jail/'.cytv-installer';alternative.mkdir(mode=0o700)
        evidence=alternative/'retained';evidence.write_bytes(b'keep')
        with patch.object(observer,'JAIL_ROOT',str(alternative),create=True):
            with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse((self.root/'requests').exists())
        self.assertEqual(evidence.read_bytes(),b'keep')

    def test_legacy_capsule_stays_bound_and_foreign_private_root_is_rejected(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        original=observer.capsule(self.installer,pending)
        self.assertNotIn('private_root',original['plan'])
        self.assertEqual(observer.private_root(original['plan']),str(self.root/'private'))
        before=len(self.remote.calls)
        for root in ('/media/developer/temp/foreign',None,{},[]):
            changed=dict(original,plan=dict(original['plan'],private_root=root))
            with self.subTest(root=root), patch.object(self.store,'read_capsule',return_value=changed):
                with self.assertRaises(RuntimeError):observer.capsule(self.installer,pending)
        self.assertEqual(len(self.remote.calls),before)
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])
        self.assertEqual(self.store.pending(self.profile),pending)

    def test_devmode_ramfs_allows_install_only_when_developer_storage_fits(self):
        jail=self.root/'jail';jail.mkdir(mode=0o755)
        private=jail/'.cytv-installer';private.mkdir(mode=0o700)
        original=self.remote.run
        def run(command,**kwargs):
            if command == "LC_ALL=C stat -f -c '%t' /tmp":
                return fs_magic
            if command=='LC_ALL=C df -Pk /tmp':
                return 'Filesystem 1024-blocks Used Available Capacity Mounted on\n' + tmp_row
            if command=='LC_ALL=C df -Pk /media/developer':
                return 'Filesystem 1024-blocks Used Available Capacity Mounted on\n' + developer_row
            return original(command,**kwargs)
        self.remote.run=run
        developer_available = '/dev/apps 10000000 0 10000000 0% /media/developer'
        developer_full = '/dev/apps 10000000 10000000 0 100% /media/developer'
        tmp_zero = 'tmp 0 0 0 0% /tmp'
        for tmp_row, fs_magic, developer_row, full_path in (
            ('/dev/tmp 1024 1024 0 100% /tmp', '1021994', developer_available, '/tmp'),
            (tmp_zero, '', developer_available, '/tmp'),
            (tmp_zero, '858458f6', developer_full, '/media/developer'),
        ):
            with self.subTest(tmp=tmp_row, fs_magic=fs_magic, full_path=full_path), \
                 patch.object(observer, 'JAIL_ROOT', str(private)):
                with self.assertRaises(RuntimeError) as caught:
                    self.installer.install(self.inventory, 'original-secret')
                self.assertEqual(caught.exception.reason_code, 'tv-storage-full')
                self.assertIn(f'({full_path})', str(caught.exception))
                self.assertIsNone(self.store.pending(self.profile))
                self.assertFalse(any(call[:2] == ('observer', 'storage-select')
                                     for call in self.remote.calls))
                self.assertFalse((self.root/'requests').exists())
                self.assertEqual(list(private.iterdir()), [])

        tmp_row, fs_magic, developer_row = tmp_zero, '858458f6', developer_available
        with patch.object(observer, 'JAIL_ROOT', str(private)):
            self.installer.install(self.inventory, 'original-secret')
        launcher_apps = Path(self.base) / 'applications' / operations.HOME / 'apps.js'
        self.assertIn('window.CYTVNoRootConnection = "developer-mode";', launcher_apps.read_text())
        self.assertEqual((self.root/'requests').read_text().splitlines(), list(observer.APPS))
        self.assertIsNone(self.store.pending(self.profile))

    def use_root_ssh_observer(self):
        # Host fixture substitutes UID and fixed TV paths only. Run the actual
        # root-transport observer, its private sender and durable package stream.
        self.profile.update(connection='root-ssh', port=22)
        self.remote.root=True
        root_private=str(self.root/'root-private')
        root_public=str(self.root/'root-public')
        source=observer.ROOT_PROGRAM.replace("uid!==0||root!==", 'uid!=='+str(os.geteuid())+'||root!==')
        source=source.replace('/tmp/.cytv-installer-root',root_private).replace('/var/lib/clean-your-tv-installer',root_public)
        ownership_log=str(self.root/'configuration-owners')
        source=source.replace('var uid=process.getuid()',
            'var originalChown=fs.fchownSync;fs.fchownSync=function(fd,uid,gid){fs.appendFileSync('+json.dumps(ownership_log)+',uid+":"+gid+"\\n");return originalChown(fd,uid,gid);};var uid=process.getuid()')
        # ProcessRemote supplies the fixture sender instead of the TV binary.
        source=source.replace("input.sender!=='/usr/bin/luna-send'", 'input.sender!=='+json.dumps(str(self.remote.sender)))
        for name,value in [('ROOT_PROGRAM',source),('ROOT_SSH_PRIVATE',root_private),('ROOT_SSH_PUBLIC',root_public)]:
            patched=patch.object(observer,name,value);patched.start();self.addCleanup(patched.stop)
        return ownership_log

    def test_single_tile_root_ssh_seeds_updates_after_verified_home_install(self):
        self.use_root_ssh_observer()
        tile=self.include_tile()
        def bootstrap():
            self.assertIsNone(self.store.pending(self.profile))
            self.assertTrue(self.store.needs_update_setup(self.profile))
            self.assertEqual((self.root/'requests').read_text().splitlines(), [tile,*observer.APPS])
            apps=Path(self.base)/'applications'/operations.HOME/'apps.js'
            self.assertTrue(apps.read_text().endswith('window.CYTVNoRootConnection = "root-ssh";\n'))
            return {'installed':True,'edition':'no-root'}
        with patch.object(self.installer,'enable_system_updates',side_effect=bootstrap) as call:
            self.assertTrue(self.installer.install(self.inventory,'original-secret')['system_updates'])
            call.assert_called_once_with()

    def test_root_ssh_tile_recovery_keeps_updater_step_without_reinstalling(self):
        from cytv.recovery import recover
        from cytv.desktop import DesktopConsole
        self.use_root_ssh_observer()
        tile = self.include_tile()
        self.remote.cut_slot = 1
        self.remote.cut = True
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        self.assertFalse(self.store.needs_update_setup(self.profile))
        events = []
        console = DesktopConsole(lambda kind, value: events.append((kind, value)))
        recover(self.installer, lambda _: 'y', console, initial_observation=self.installer.observe_recovery())
        plan = [v for k, v in events if k == 'recovery-plan'][-1]
        self.assertIn('cytv enable-system-updates', plan['next_step'])
        self.assertTrue(self.store.needs_update_setup(self.profile))
        events.clear()
        recover(self.installer, lambda _: 'y', console, initial_observation=self.installer.observe_recovery())
        self.assertEqual([v for k, v in events if k == 'recovery-plan'][-1], plan)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [tile, *observer.APPS])

    def test_root_ssh_ribbon_retry_requires_bound_receipt_and_submits_once(self):
        self.use_root_ssh_observer()
        popup = self.include_ribbon_companion()
        self.remote.cut_slot = 2
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'paired')
        pending = self.store.pending(self.profile)
        requests = (self.root / 'requests').read_text().splitlines()
        self.assertEqual(requests, [*observer.APPS, popup])
        saved = observer.capsule(self.installer, pending)
        digest = saved['plan']['source_sha256']
        self.assertEqual(pending['observer_source_sha256'], digest)
        self.store.checkpoint(self.profile, observer_source_sha256='0' * 64)
        with self.assertRaises(observer.UserError):
            self.installer.continue_no_root(self.store.pending(self.profile))
        self.store.checkpoint(self.profile, observer_source_sha256=digest)
        self.installer.continue_no_root(self.store.pending(self.profile))
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), requests)

    def test_failed_auto_bootstrap_preserves_verified_home_and_pairing(self):
        self.use_root_ssh_observer()
        tile=self.include_tile()
        with patch.object(self.installer,'enable_system_updates',side_effect=ValueError('unknown submission')):
            with self.assertRaisesRegex(RuntimeError,'Clean Your TV is installed'):
                self.installer.install(self.inventory,'original-secret')
        self.assertEqual((self.root/'requests').read_text().splitlines(),[tile,*observer.APPS])
        self.assertTrue((Path(operations.HELPER_STATE)/'ssap-key.json').is_file())

    def test_root_ssh_observer_install_and_remove_keep_original_receipts(self):
        ownership_log=self.use_root_ssh_observer()
        self.installer.install(self.inventory,'original-secret')
        launcher_apps = Path(self.base) / 'applications' / operations.HOME / 'apps.js'
        self.assertIn('window.CYTVNoRootConnection = "root-ssh";', launcher_apps.read_text())
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS))
        owner=Path(operations.HELPER_STATE).stat()
        self.assertEqual(Path(ownership_log).read_text().splitlines(),[str(owner.st_uid)+':'+str(owner.st_gid)]*2,
                         'Both configuration files must inherit the checked sandbox owner/group')
        self.installer.uninstall()
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS)*2)
        self.assertEqual(list(Path(observer.ROOT_SSH_PUBLIC).iterdir()),[])

    def test_storage_failure_before_journal_does_not_block_another_setup(self):
        # A valid private namespace, but no writable/usable staging parent.
        with patch.object(observer, 'PUBLIC_ROOT', str(self.root/'missing'/'public')):
            with self.assertRaises(RuntimeError):
                self.installer.install(self.inventory, 'original-secret')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(list(self.store.device_dir(self.profile).glob('capsule-*.json')))
        self.assertFalse((self.root/'requests').exists())
        self.installer.install(self.inventory, 'original-secret')
        self.assertEqual((self.root/'requests').read_text().splitlines(), list(observer.APPS))

    def test_local_storage_refusal_precedes_helper_stop_and_package_submission(self):
        import errno
        from cytv.errors import LocalRecoveryError

        for number in (errno.EROFS, errno.ENOSPC):
            with self.subTest(errno=number):
                with patch.object(self.installer, 'helper_state', return_value='running'), \
                     patch.object(self.installer, 'stop_helper_for_install', return_value='idle') as stop, \
                     patch('cytv.state.tempfile.TemporaryFile', side_effect=OSError(number, 'PRIVATE-DATA')):
                    with self.assertRaises(LocalRecoveryError):
                        self.installer.install(self.inventory, 'original-secret')
                stop.assert_not_called()
                self.assertIsNone(self.store.pending(self.profile))
                self.assertFalse((self.root / 'requests').exists())
        self.installer.install(self.inventory, 'original-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))

    def test_removal_transport_loss_cannot_be_sealed_by_empty_eim_inventory(self):
        self.installer.install(self.inventory,'original-secret')
        (self.root/'requests').write_text('')
        original=self.remote.luna;deletions=[]
        def luna(uri,payload,**kwargs):
            if uri.endswith('/deleteDevice'):
                deletions.append(payload)
                raise RuntimeError('transport timeout after possible delete submission')
            if uri.endswith('/getAllInputStatus'):return {'returnValue':True,'devices':[]}
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        with self.assertRaises(RuntimeError):self.installer.uninstall()
        pending=self.store.pending(self.profile)
        self.assertIsNotNone(pending)
        with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        self.assertEqual(len(deletions),1)
        self.assertEqual((self.root/'requests').read_text(),'')
        observed=self.installer.observe_recovery()
        self.assertNotIn('continue-no-root',observed['assessment']['actions'])

    def publish_stop(self, name='blocked'):
        from cytv.tv_sources import node_adapter
        program=node_adapter('state-permissions',"contract.publishStopGeneration(process.argv[process.argv.length-1]);")
        self.remote.run('/usr/bin/node -e '+shlex.quote(program)+' '+shlex.quote(operations.HELPER_STATE))
        (Path(operations.HELPER_STATE)/name).write_bytes(b'explicit-stop')

    def test_running_helper_upgrade_restarts_only_from_its_own_stop(self):
        from cytv.helper_stop import INSTALL_PROGRAM
        self.installer.install(self.inventory, 'original-secret')
        state_dir = Path(operations.HELPER_STATE)
        original = self.remote.run

        for race in ('none', 'before-publication', 'before-capsule', 'after-capsule', 'watchdog'):
            with self.subTest(race=race):
                active = True
                interrupted = False

                def run(command, data=None, timeout=30):
                    nonlocal active, interrupted
                    if command == '/usr/bin/node' and data == INSTALL_PROGRAM.encode():
                        source = data.replace(b'/media/developer/apps/usr/palm/applications/com.local.nativehome/state',
                                              operations.HELPER_STATE.encode())
                        if race == 'before-publication':
                            self.publish_stop()
                        result = subprocess.run(['node'], input=source, capture_output=True)
                        active = False
                        if result.returncode:
                            self.assertEqual(race, 'before-publication')
                            self.assertEqual((state_dir / 'blocked').read_bytes(), b'explicit-stop')
                            raise RuntimeError('a Stop already exists')
                        if race == 'before-capsule':
                            self.publish_stop()
                        return result.stdout.decode()
                    words = split_observer_command(command)
                    if (not interrupted and race in ('after-capsule', 'watchdog') and '-e' in words
                            and observer.PROGRAM in words[words.index('-e')+1]
                            and json.loads(words[-1])['command'] == 'start'):
                        interrupted = True
                        if race == 'after-capsule':
                            self.publish_stop()
                        else:
                            (state_dir / 'watchdog').write_bytes(b'watchdog')
                    return original(command, data, timeout)

                self.remote.run = run
                self.installer.helper_state = lambda timeout=None: 'running' if active else 'stopped'
                before = len(self.remote.calls)
                result = self.installer.install(self.inventory, 'original-secret')
                self.assertEqual(result['launch_requested'], race == 'none')
                generation = (state_dir / 'stop-generation').read_text()
                self.assertRegex(generation, r'^S[a-f0-9]{32}$')
                launches = [row[2].get('params') for row in self.remote.calls[before:]
                            if row[0] == 'luna' and row[1].endswith('/launch')]
                self.assertEqual(launches, [{'nativeHomeSetup': generation}] if race == 'none' else [])
                self.assertIsNone(self.store.pending(self.profile))
                # The fixture's Luna endpoint acknowledges launch without running native.js.
                (state_dir / 'blocked').unlink(missing_ok=True)
                (state_dir / 'watchdog').unlink(missing_ok=True)

    def test_status_retries_during_the_first_write_of_a_slot_claim(self):
        original = self.remote.run
        sampled = False

        def run(command, data=None, timeout=30):
            nonlocal sampled
            words = split_observer_command(command)
            if '-e' in words and observer.PROGRAM in words[words.index('-e') + 1]:
                request = json.loads(words[-1])
                if request['command'] == 'status' and not sampled:
                    # Present a partial claim to one status read, without changing
                    # what the worker writes or allowing a second submission.
                    code = words[words.index('-e') + 1]
                    hook = ("var originalJson=json;json=function(name){"
                            "if(name.slice(-13)==='/claim-0.json')JSON.parse('');"
                            "return originalJson(name);};")
                    probe = "function claimName(i)"
                    code = code.replace(probe, hook + probe, 1)
                    result = subprocess.run([shutil.which('node'), '-e', code, words[-1]],
                                            capture_output=True, check=True, timeout=timeout)
                    reply = json.loads(result.stdout)
                    error = reply.get('observer_error')
                    if error:
                        self.assertEqual(error['exception_name'], 'SyntaxError')
                        sampled = True
                        return json.dumps(reply)
            return original(command, data, timeout)

        self.remote.run = run
        self.installer.install(self.inventory, 'original-secret')
        self.assertTrue(sampled)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))

    def test_status_retries_while_terminal_hardlink_is_being_published(self):
        original = self.remote.run
        sampled = False

        def run(command, data=None, timeout=30):
            nonlocal sampled
            words = split_observer_command(command)
            if '-e' in words and observer.PROGRAM in words[words.index('-e') + 1]:
                request = json.loads(words[-1])
                if request['command'] == 'status' and not sampled:
                    op = request['plan']['operation']
                    journal = self.root / 'private' / 'operations' / op
                    terminal = journal / 'terminal-0.json'
                    if terminal.is_file():
                        # atomicNew briefly leaves two links to the terminal inode.
                        temporary = journal / ('.pending-' + 'a' * 32)
                        os.link(terminal, temporary)
                        try:
                            reply = json.loads(original(command, data, timeout))
                            self.assertEqual(reply['observer_error']['observer_reason'],
                                             'unsafe-file')
                            sampled = True
                            return json.dumps(reply)
                        finally:
                            temporary.unlink()
            return original(command, data, timeout)

        self.remote.run = run
        self.installer.install(self.inventory, 'original-secret')
        self.assertTrue(sampled)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))

    def test_reinstall_preserves_explicit_stop_and_legacy_latches(self):
        self.installer.install(self.inventory,'original-secret')
        directory=Path(operations.HELPER_STATE)
        for name in ('blocked', 'watchdog'):
            with self.subTest(name=name):
                self.publish_stop(name)
                generation=directory/'stop-generation'
                if name=='watchdog':
                    generation.unlink()
                else:
                    generation.chmod(0o775)
                (directory/name).chmod(0o775)
                if name == 'watchdog':
                    directory.chmod(0o777)
                expected=generation.read_bytes() if generation.exists() else None
                before=len(self.remote.calls)
                result=self.installer.install(self.inventory,'original-secret')
                self.assertIsNone(self.store.pending(self.profile))
                self.assertTrue(result['activation_cancelled'])
                self.assertFalse(result['launch_requested'])
                self.assertEqual((directory/name).read_bytes(),b'explicit-stop')
                self.assertEqual((directory/name).stat().st_mode & 0o7777, 0o775)
                self.assertEqual(generation.read_bytes() if generation.exists() else None,expected)
                self.assertFalse(any(row[0]=='luna' and row[1].endswith('/launch') and
                                     row[2]['id']==operations.HELPER for row in self.remote.calls[before:]))
                (directory/name).unlink()
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS)*3)

    def test_new_stop_cancels_bound_setup_even_after_latch_disappears(self):
        self.installer.install(self.inventory,'original-secret')
        self.publish_stop();(Path(operations.HELPER_STATE)/'blocked').unlink()
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile);saved=observer.capsule(self.installer,pending)
        captured = saved['plan']['setup_start']['generation']
        self.assertRegex(captured, r'^S[a-f0-9]{32}$')
        generation = Path(operations.HELPER_STATE)/'stop-generation'
        generation.chmod(0o775)
        self.publish_stop()
        self.assertNotEqual(generation.read_text(), captured)
        self.assertEqual(generation.stat().st_mode & 0o7777, 0o664)
        (generation.parent/'blocked').unlink()
        before=len(self.remote.calls)
        result=self.installer.continue_no_root(pending)
        self.assertTrue(result['activation_cancelled'])
        self.assertFalse(result['launch_requested'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(any(row[0]=='luna' and row[1].endswith('/launch') for row in self.remote.calls[before:]))
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS)*2)

    def test_closed_setup_retry_does_not_repeat_launch_or_reinstall(self):
        self.installer.install(self.inventory,'original-secret')
        original=self.remote.run
        def cut(command,data=None,timeout=30):
            words=split_observer_command(command)
            if '-e' in words and observer.PROGRAM in words[words.index('-e')+1] and json.loads(words[-1])['command']=='retire':
                raise RuntimeError('lost retire acknowledgement')
            return original(command,data,timeout)
        self.remote.run=cut
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.remote.run=original;pending=self.store.pending(self.profile)
        requests=(self.root/'requests').read_bytes();before=len(self.remote.calls)
        self.installer.continue_no_root(pending)
        self.assertEqual((self.root/'requests').read_bytes(),requests)
        self.assertFalse(any(row[0]=='luna' and row[1].endswith('/launch') for row in self.remote.calls[before:]))
        self.assertIsNone(self.store.pending(self.profile))

    def test_lost_profile_setup_keeps_foreign_reservation_and_offers_verified_removal(self):
        from cytv.failure_help import for_error
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        before={str(p.relative_to(self.root/'private')):p.read_bytes() for p in (self.root/'private').rglob('*') if p.is_file()}
        requests=(self.root/'requests').read_bytes()
        other=operations.Installer(self.remote,state.Store(self.root/'new-computer'),self.profile,
                                  self.installer.payload,self.installer.manifest,lambda *_:None)
        with self.assertRaises(RuntimeError) as caught:other.install(self.inventory,'new-pairing')
        guide=for_error(caught.exception,'install-packages',self.profile,other.store.pending(self.profile))
        self.assertEqual(guide['code'],'no-root-reservation')
        self.assertIsNone(other.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_bytes(),requests)
        self.assertEqual({str(p.relative_to(self.root/'private')):p.read_bytes() for p in (self.root/'private').rglob('*') if p.is_file()},before)

    def test_stop_during_release_is_reported_as_cancelled_activation(self):
        original=self.remote.run;stopped=False
        def run(command,data=None,timeout=30):
            nonlocal stopped
            result=original(command,data,timeout)
            words=split_observer_command(command)
            if not stopped and '-e' in words and observer.PROGRAM in words[words.index('-e')+1] and json.loads(words[-1])['command']=='release':
                stopped=True;self.publish_stop()
            return result
        self.remote.run=run
        result=self.installer.install(self.inventory,'original-secret')
        self.assertTrue(stopped)
        self.assertTrue(result['activation_cancelled'])
        self.assertTrue(result['launch_requested'])
        self.assertEqual(self.installer.outcome.values['startup'],'stopped-during-setup')
        from cytv.outcomes import summary
        self.assertEqual(summary(self.installer.outcome.values)['activation_guard'], 'generation-changed')
        self.assertIsNone(self.store.pending(self.profile))

    def test_invalidated_generation_during_release_never_reports_normal_completion(self):
        original=self.remote.run
        def run(command,data=None,timeout=30):
            result=original(command,data,timeout)
            words=split_observer_command(command)
            if '-e' in words and observer.PROGRAM in words[words.index('-e')+1] and json.loads(words[-1])['command']=='release':
                (Path(operations.HELPER_STATE)/'stop-generation').write_bytes(b'')
            return result
        self.remote.run=run
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.assertEqual(self.installer.outcome.values['packages'],'verified')
        self.assertEqual(self.installer.outcome.values['home_button'],'not-tested')
        self.assertIsNone(self.store.pending(self.profile))

    def test_invalid_setup_generation_stops_before_package_requests(self):
        self.installer.install(self.inventory,'original-secret')
        (Path(operations.HELPER_STATE)/'stop-generation').write_text('invalid')
        requests=(self.root/'requests').read_bytes()
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.assertEqual((self.root/'requests').read_bytes(),requests)
        self.assertIsNone(self.store.pending(self.profile))

    def test_reinstall_repairs_vendor_stop_generation_mode_before_setup_start(self):
        self.installer.install(self.inventory, 'original-secret')
        generation = Path(operations.HELPER_STATE)/'stop-generation'
        original = generation.read_text()
        generation.chmod(0o775)

        result = self.installer.install(self.inventory, 'original-secret')

        repaired = generation.read_text()
        self.assertRegex(repaired, r'^S[a-f0-9]{32}$')
        self.assertNotEqual(repaired, original)
        self.assertEqual(generation.stat().st_mode & 0o7777, 0o664)
        self.assertTrue(result['launch_requested'])
        self.assertFalse(result.get('activation_cancelled', False))
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_text().splitlines(), list(observer.APPS)*2)

    def test_update_repairs_vendor_key_mode_before_setup_start(self):
        self.installer.install(self.inventory,'original-secret')
        directory=Path(operations.HELPER_STATE);key=directory/'ssap-key.json'
        key.chmod(0o775);(directory/'apps.json').chmod(0o775)
        result=self.installer.install(self.inventory,'original-secret')
        self.assertEqual(key.stat().st_mode&0o777,0o640)
        self.assertTrue(result['launch_requested'])
        self.assertIsNone(self.store.pending(self.profile))

    def test_reinstall_after_vendor_mode_drift_across_helper_state(self):
        self.installer.install(self.inventory, 'original-secret')
        directory = Path(operations.HELPER_STATE)
        # The simulated vendor installs the packages but does not run Helper.
        # Populate ordinary runtime files that can be left by a previous run.
        runtime_records = {
            'bootstrap.log': 'BOOTSTRAP\n',
            'controller.lock': '',
            'controller.log': '{"event":"controller-start"}\n',
            'controller.log.previous': '{"event":"controller-stop"}\n',
            'controller.pid': '2147483647',
            'control.json': '{}',
            'home-control.json': '{"enabled":true}',
            'relay.lock': '',
        }
        for name, contents in runtime_records.items():
            (directory/name).write_text(contents)
        generation = directory/'stop-generation'
        original_generation = generation.read_bytes()
        key = directory/'ssap-key.json'
        original_key = key.read_bytes()
        for path in (directory, *directory.rglob('*')):
            path.chmod(0o775)

        result = self.installer.install(self.inventory, 'original-secret')

        self.assertTrue(result['launch_requested'])
        self.assertFalse(result.get('activation_cancelled', False))
        self.assertEqual(self.installer.outcome.values['packages'], 'verified')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_text().splitlines(), list(observer.APPS)*2)
        self.assertEqual(directory.stat().st_mode & 0o7777, 0o770)
        self.assertEqual(generation.stat().st_mode & 0o7777, 0o664)
        self.assertNotEqual(generation.read_bytes(), original_generation)
        self.assertEqual(key.stat().st_mode & 0o7777, 0o640)
        self.assertEqual(key.read_bytes(), original_key)
        self.assertEqual((directory/'apps.json').stat().st_mode & 0o7777, 0o644)
        for name, contents in runtime_records.items():
            self.assertEqual((directory/name).read_text(), contents, name)

    def test_reinstall_after_vendor_expands_foreign_owned_state(self):
        self.check_reinstall_after_vendor_expands_foreign_owned_state()

    def test_resume_reinstall_with_expanded_state_preserves_stop(self):
        self.check_reinstall_after_vendor_expands_foreign_owned_state(interrupt=True)

    def check_reinstall_after_vendor_expands_foreign_owned_state(self, interrupt=False):
        self.installer.install(self.inventory, 'original-secret')
        directory = Path(operations.HELPER_STATE)
        generation = directory / 'stop-generation'
        old_generation = generation.read_bytes()
        for path in (directory, *directory.iterdir()):
            path.chmod(0o777)

        # The test runner owns the real inodes. Model LG's packaged UID/GID
        # on the directory independently of the SSH caller and its files.
        packaged_inodes = [directory.stat().st_ino]
        if interrupt:
            # Also cover packaged inventory the SSH caller cannot chmod.
            retained_apps = (directory / 'apps.json').open('rb')
            self.addCleanup(retained_apps.close)
            packaged_inodes.append(os.fstat(retained_apps.fileno()).st_ino)
        add_owner = (
            "var fs=require('fs');['lstatSync','fstatSync','statSync'].forEach(function(name){"
            "var stat=fs[name];fs[name]=function(){var s=stat.apply(fs,arguments);"
            f"s.gid=5000;if({json.dumps(packaged_inodes)}.indexOf(s.ino)>=0)s.uid=5999;"
            "return s;};});"
            "var groups=process.getgroups();process.getgroups=function(){return groups.concat(5000);};"
        )
        run = self.remote.run

        def packaged_state(command, data=None, timeout=30):
            words = split_observer_command(command)
            if '/usr/bin/node' in words and '-e' in words:
                index = words.index('-e') + 1
                if any(source in words[index] for source in (observer.GENERATION_CHECK, observer.STATE_CHECK,
                                                             observer.PACKAGED_STATE_PROGRAM)):
                    words[index] = add_owner + words[index]
                    command = shlex.join(words)
            return run(command, data, timeout)

        self.remote.run = packaged_state
        if interrupt:
            blocked = directory / 'blocked'
            blocked.write_bytes(b'explicit-stop')
            blocked.chmod(0o777)
            self.remote.cut = True
            with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
                self.installer.install(self.inventory, 'new-key')
            pending = self.store.pending(self.profile)
            value = observer.capsule(self.installer, pending)
            self.assertEqual(value['plan']['configuration_directory'], str(directory))
            self.assertEqual(value['source'], observer.PACKAGED_STATE_PROGRAM)
            result = self.installer.continue_no_root(pending)
            self.assertEqual(blocked.read_bytes(), b'explicit-stop')
            self.assertEqual(blocked.stat().st_mode & 0o7777, 0o777)
        else:
            result = self.installer.install(self.inventory, 'new-key')

        self.assertEqual(self.installer.outcome.values['packages'], 'verified')
        self.assertTrue(result['activation_cancelled'])
        self.assertFalse(result['launch_requested'])
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS) * 2)
        self.assertIsNone(self.store.pending(self.profile))
        from cytv.outcomes import summary
        self.assertEqual(summary(self.installer.outcome.values)['activation_guard'], 'expanded-storage')
        self.assertEqual(directory.stat().st_mode & 0o7777, 0o777)
        self.assertEqual((directory / 'ssap-key.json').stat().st_mode & 0o7777, 0o640)
        self.assertEqual(json.loads((directory / 'ssap-key.json').read_text()), {'key': 'new-key'})
        self.assertEqual((directory / 'apps.json').stat().st_mode & 0o7777, 0o644)
        self.assertEqual(generation.read_bytes(), old_generation)

    def test_pending_update_reclaims_capsule_matched_helper_key_without_package_replay(self):
        self.installer.install(self.inventory,'original-secret')
        directory=Path(operations.HELPER_STATE);os.chown(directory,-1,os.getgid())
        key=directory/'ssap-key.json';os.chown(key,-1,os.getgid());key.chmod(0o640)
        inode=key.stat().st_ino
        # The UID double identifies this inode. Keep it allocated after rename
        # so Linux cannot recycle its number for unrelated observer evidence.
        retained_key=key.open('rb');self.addCleanup(retained_key.close)
        blocked=directory/'blocked'
        original=self.remote.run
        interrupted=True
        def run(command,data=None,timeout=30):
            nonlocal interrupted
            words=split_observer_command(command)
            if '-e' in words and '/usr/bin/node' in words:
                i=words.index('-e')+1
                if observer.STATE_CHECK in words[i] and interrupted:
                    interrupted=False
                    raise RuntimeError('original installer refused Helper-owned key')
                prefix="var fs=require('fs');['lstatSync','fstatSync'].forEach(function(name){var original=fs[name];fs[name]=function(){var s=original.apply(fs,arguments);if(s.ino===INO)s.uid=5509;return s;};});".replace('INO',str(inode))
                words[i]=prefix+words[i];command=' '.join(shlex.quote(x) for x in words)
            return original(command,data=data,timeout=timeout)
        self.remote.run=run
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile);saved=observer.capsule(self.installer,pending)
        self.publish_stop()
        before=(self.root/'requests').read_bytes()
        self.assertTrue(self.installer.continue_no_root(pending)['activation_cancelled'])
        self.assertEqual(blocked.read_bytes(),b'explicit-stop')
        self.assertNotEqual(key.stat().st_ino,inode)
        self.assertEqual(key.stat().st_mode&0o777,0o640)
        self.assertEqual(key.read_text(),json.dumps({'key':'original-secret'}))
        observed=observer.snapshot(self.installer,saved)
        self.assertEqual(observed['configuration']['files'],'complete')
        self.assertEqual(observed['configuration']['launch'],'complete')
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_bytes(),before)
        # Only a separately modeled explicit owner resume removes the latch.
        blocked.unlink()
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_bytes(),before)

    def test_pending_update_replaces_stale_key_without_replaying_packages_or_clearing_stop(self):
        from unittest.mock import Mock
        from cytv.errors import UserError

        self.installer.install(self.inventory, 'old-secret')
        directory = Path(operations.HELPER_STATE)
        key = directory / 'ssap-key.json'
        old_bytes = key.read_bytes()
        # Keep the original inode allocated after rename and model Helper ownership.
        retained = key.open('rb')
        self.addCleanup(retained.close)
        inode = key.stat().st_ino
        original = self.remote.run
        lose_replacement_reply = False

        def run(command, data=None, timeout=30):
            nonlocal lose_replacement_reply
            words = split_observer_command(command)
            if '/usr/bin/node' in words and '-e' in words:
                i = words.index('-e') + 1
                prefix = (
                    "var fs=require('fs');['lstatSync','fstatSync'].forEach(function(name){"
                    "var original=fs[name];fs[name]=function(){var s=original.apply(fs,arguments);"
                    "if(s.ino===INO)s.uid=6773;return s;};});"
                ).replace('INO', str(inode))
                words[i] = prefix + words[i]
                command = shlex.join(words)
            response = original(command, data=data, timeout=timeout)
            if lose_replacement_reply and any(word.startswith('replace-stale-key:') for word in words):
                lose_replacement_reply = False
                raise RuntimeError('lost replacement reply')
            return response

        self.remote.run = run
        keyfile = self.store.device_dir(self.profile) / 'ssap.json'
        state.private_write(keyfile, json.dumps({'key': 'new-secret'}).encode())
        socket = Mock()
        socket.recv.return_value = json.dumps({'id': 'register_0', 'type': 'error'})
        with patch('websockets.sync.client.connect', return_value=socket):
            with self.assertRaises(RuntimeError):
                self.installer.install(self.inventory, 'new-secret')
            pending = self.store.pending(self.profile)
            self.assertIsNotNone(pending)
            saved = observer.capsule(self.installer, pending)
            requests = (self.root / 'requests').read_bytes()
            self.assertEqual(requests.splitlines(), [app.encode() for app in observer.APPS] * 2)
            self.assertEqual(key.read_bytes(), old_bytes)
            self.assertEqual(key.stat().st_ino, inode)
            self.publish_stop()
            generation = (directory / 'stop-generation').read_bytes()

            with self.assertRaisesRegex(UserError, 'pairing'):
                self.installer.continue_no_root(pending)
            self.assertEqual(key.read_bytes(), old_bytes)
            self.assertEqual(self.store.pending(self.profile), pending)
            self.assertEqual((self.root / 'requests').read_bytes(), requests)

            socket.recv.return_value = json.dumps({
                'id': 'register_0', 'type': 'registered', 'payload': {'client-key': 'new-secret'},
            })
            lose_replacement_reply = True
            with self.assertRaisesRegex(RuntimeError, 'lost replacement reply'):
                self.installer.continue_no_root(pending)
            self.assertEqual(key.read_text(), json.dumps({'key': 'new-secret'}))
            self.assertEqual(self.store.pending(self.profile), pending)
            self.assertEqual((self.root / 'requests').read_bytes(), requests)
            self.assertEqual((directory / 'blocked').read_bytes(), b'explicit-stop')
            result = self.installer.continue_no_root(pending)

        self.assertEqual(socket.send.call_count, 3)
        registration = json.loads(socket.send.call_args.args[0])['payload']
        self.assertEqual(registration['client-key'], 'new-secret')
        self.assertFalse(registration['forcePairing'])
        self.assertNotIn('pairingType', registration)
        self.assertTrue(result['activation_cancelled'])
        self.assertFalse(result['launch_requested'])
        self.assertEqual((directory / 'blocked').read_bytes(), b'explicit-stop')
        self.assertEqual((directory / 'stop-generation').read_bytes(), generation)
        self.assertEqual(key.read_text(), json.dumps({'key': 'new-secret'}))
        self.assertEqual(key.stat().st_mode & 0o777, 0o640)
        self.assertNotEqual(key.stat().st_ino, inode)
        self.assertEqual((self.root / 'requests').read_bytes(), requests)
        self.assertEqual(observer.snapshot(self.installer, saved)['configuration']['files'], 'complete')
        self.assertIsNone(self.store.pending(self.profile))

    def test_closed_retry_requires_original_configuration_readback(self):
        original=self.remote.run
        def cut(command,data=None,timeout=30):
            words=split_observer_command(command)
            if '-e' in words:
                if observer.PROGRAM in words[words.index('-e')+1] and json.loads(words[-1])['command']=='retire':
                    raise RuntimeError('lost retire acknowledgement')
            return original(command,data,timeout)
        self.remote.run=cut
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.remote.run=original
        pending=self.store.pending(self.profile)
        self.assertTrue((self.root/'private/operations'/pending['observer_operation']/'closed.json').exists())
        before=len(self.remote.calls)
        for name in ('ssap-key.json','apps.json'):
            with self.subTest(name=name):
                path=Path(operations.HELPER_STATE)/name;raw=path.read_bytes();path.write_bytes(b'changed')
                self.assertNotIn('continue-no-root',self.installer.observe_recovery()['assessment']['actions'])
                with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
                self.assertEqual(self.store.pending(self.profile),pending)
                path.write_bytes(raw)
        self.assertFalse(any(call[0]=='luna' and not call[1].endswith('/listApps') for call in self.remote.calls[before:]))
        self.installer.continue_no_root(pending)
        self.assertIsNone(self.store.pending(self.profile))

    def test_state_substitution_at_actual_upload_cannot_disclose_key(self):
        original_run=self.remote.run;original_upload=self.remote.run_upload
        destination=self.root/'foreign-state';destination.mkdir();swapped=[]
        def substitute(command,data):
            if data and b'original-secret' in data and not data.startswith(b'!<arch>') and 'ssap-key.json' in command and not swapped:
                target=Path(operations.HELPER_STATE);target.rename(target.with_name('original-state'))
                target.symlink_to(destination,target_is_directory=True);swapped.append(True)
        def run(command,data=None,timeout=30):
            substitute(command,data);return original_run(command,data,timeout)
        def upload(command,data):
            substitute(command,data);return original_upload(command,data)
        self.remote.run=run;self.remote.run_upload=upload
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.assertEqual(swapped,[True])
        self.assertEqual(list(destination.iterdir()),[])
        self.assertIsNotNone(self.store.pending(self.profile))

    def test_delayed_archive_upload_never_replaces_claimed_payload(self):
        original_run=self.remote.run;original_upload=self.remote.run_upload
        def interrupt(command,data=None,timeout=30):
            if data and data.startswith(b'!<arch>'):raise RuntimeError('interrupted before staging')
            return original_run(command,data,timeout)
        def interrupt_upload(command,data):raise RuntimeError('interrupted before staging')
        self.remote.run=interrupt;self.remote.run_upload=interrupt_upload
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        self.remote.run=original_run;self.remote.run_upload=original_upload
        pending=self.store.pending(self.profile);saved=observer.capsule(self.installer,pending)
        destination=Path(json.loads(saved['plan']['slots'][0]['request'])['ipkUrl']);before=[]
        def competing_host(command,data):
            if data and data.startswith(b'!<arch>') and not before:
                before.append(None)
                observer.stage_remaining(self.installer,saved)
                observer.invoke(self.remote,saved['plan'],'start',0)
                import time
                deadline=time.monotonic()+5
                while observer.snapshot(self.installer,saved)['slots'][0]['terminal']=='none' and time.monotonic()<deadline:time.sleep(.02)
                self.assertTrue((self.root/'private/operations'/pending['observer_operation']/'claim-0.json').exists())
                before[0]=(destination.stat().st_ino,destination.read_bytes())
        def run(command,data=None,timeout=30):
            competing_host(command,data);return original_run(command,data,timeout)
        def upload(command,data):
            competing_host(command,data);return original_upload(command,data)
        self.remote.run=run;self.remote.run_upload=upload
        observer.stage_remaining(self.installer,saved)
        self.assertEqual((destination.stat().st_ino,destination.read_bytes()),before[0])
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])

    def test_host_loss_resumes_only_original_home_and_configuration_after_upgrade(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError): self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        self.assertIsNotNone(pending, 'interruption must preserve an original operation')
        self.assertEqual(pending.get('recovery_protocol'),'no-root-original-stream-v1')
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])
        self.installer.manifest=dict(self.installer.manifest,helper_version='9.9.9',home_version='9.9.9')
        before=(self.store.device_dir(self.profile)/'operation.json').read_bytes()
        observed=self.installer.observe_recovery()
        self.assertIn('continue-no-root',observed['assessment']['actions'])
        self.assertEqual((self.store.device_dir(self.profile)/'operation.json').read_bytes(),before)
        self.installer.continue_no_root(pending)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS))
        self.assertEqual(json.loads((Path(operations.HELPER_STATE)/'ssap-key.json').read_text()),{'key':'original-secret'})
        self.assertEqual(list((self.root/'public').iterdir()),[])
        self.assertTrue((self.root/'private/operations'/pending['observer_operation']/'claim-0.json').exists())
        self.assertFalse((self.store.device_dir(self.profile)/('capsule-'+pending['observer_operation']+'.json')).exists())
        self.assertFalse(any(call[0]=='luna' and call[1].endswith('appInstallService/status') for call in self.remote.calls))

    def test_reopened_installer_checks_unknown_package_then_resumes_original(self):
        from cytv import cli
        from cytv.desktop import DesktopConsole
        from cytv.errors import UserError

        fixture = json.loads((Path(__file__).parent / 'fixtures/no-root-terminal-authority.json').read_text())
        case = next(case for case in fixture['cases'] if case['action'] == 'install')
        status_replies = iter((case['late_status_snapshot'], case['unbound_live_terminal']))
        original_luna = self.remote.luna
        vendor_status_checks = []

        def luna(uri, payload, **kwargs):
            if uri == 'com.webos.appInstallService/status':
                vendor_status_checks.append(uri)
                return next(status_replies)
            return original_luna(uri, payload, **kwargs)

        self.remote.luna = luna
        self.remote.cut = True
        with self.assertRaisesRegex(RuntimeError, 'observation could not be verified'):
            self.installer.install(self.inventory, 'original-secret')
        self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])
        pending = self.store.pending(self.profile)
        directory = self.store.device_dir(self.profile)
        self.store.save(self.profile)
        (directory / 'known_hosts').write_text('trusted-by-fixture\n')
        receipt = directory / 'operation.json'
        capsule = directory / ('capsule-' + pending['observer_operation'] + '.json')
        evidence = receipt.read_bytes(), capsule.read_bytes()

        # The vendor has installed Helper. Hold back its bound terminal to
        # simulate a status read before the detached observer publishes it.
        terminal = self.root / 'private/operations' / pending['observer_operation'] / 'terminal-0.json'
        withheld = terminal.rename(self.root / 'withheld-terminal.json')
        events, questions = [], []
        write = DesktopConsole(lambda kind, value: events.append((kind, value)))

        def reopen(command, expected_code=0):
            events.clear()
            questions.clear()

            def ask(question):
                questions.append(question)
                return 'y' if 'Check recovery options?' in question or 'Continue the original No-root' in question else 'n'

            args = [command, '--host', self.profile['host'], '--edition', 'no-root',
                    '--data-dir', str(self.store.root), '--language', 'en']
            self.assertEqual(cli.main(args, write=write, ask=ask, connect=lambda *_: self.remote,
                                      payload_root=self.installer.payload), expected_code, events)

        def check_unknown(command, reason, expected_code=0):
            reopen(command, expected_code)
            self.assertEqual(len(questions), int(command == 'recover'), questions)
            plans = [value for kind, value in events if kind == 'recovery-plan']
            self.assertTrue(plans, events)
            self.assertEqual(plans[-1].get('reason'), reason)
            self.assertEqual(plans[-1]['actions'], ['check', 'retain-evidence'])
            self.assertEqual((receipt.read_bytes(), capsule.read_bytes()), evidence)
            self.assertEqual((self.root / 'requests').read_text().splitlines(), [operations.HELPER])
            self.assertFalse((Path(operations.HELPER_STATE) / 'ssap-key.json').exists())

        for command in ('recover', 'status'):
            with self.subTest(command=command):
                check_unknown(command, 'original-terminal-unknown')

        original_run = self.remote.run

        def disconnected_status(command, data=None, timeout=30):
            words = split_observer_command(command)
            if '-e' in words and observer.PROGRAM in words[words.index('-e') + 1]:
                if json.loads(words[-1])['command'] == 'status':
                    raise UserError('TV SSH connection closed.', reason_code='connection-interrupted')
            return original_run(command, data, timeout)

        with patch.object(self.remote, 'run', disconnected_status):
            with self.subTest(command='recover with disconnected observer'):
                check_unknown('recover', 'connection-interrupted')
            with self.subTest(command='status with disconnected observer'):
                check_unknown('status', 'connection-interrupted', expected_code=2)

        withheld.rename(terminal)
        reopen('status')
        self.assertEqual(questions, [])
        self.assertIn(('recovery', self.profile), events)
        self.assertEqual((receipt.read_bytes(), capsule.read_bytes()), evidence)
        self.publish_stop()
        stop_generation = Path(operations.HELPER_STATE) / 'stop-generation'
        stopped = stop_generation.read_bytes()
        reopen('recover')
        self.assertEqual(len(questions), 2)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.assertEqual(json.loads((Path(operations.HELPER_STATE) / 'ssap-key.json').read_text()),
                         {'key': 'original-secret'})
        self.assertEqual(vendor_status_checks, [])
        self.assertFalse(any(call[1].endswith('/dev/remove') for call in self.remote.calls))
        self.assertFalse(any(call[0] == 'luna' and call[1].endswith('/launch') for call in self.remote.calls))
        self.assertEqual(stop_generation.read_bytes(), stopped)
        self.assertEqual(stop_generation.with_name('blocked').read_bytes(), b'explicit-stop')
        completion = [value for kind, value in events if kind == 'recovery-plan'][-1]
        self.assertEqual(completion['state'], 'complete')
        self.assertIn('choose Start Helper', completion['next_step'])

    def interrupt_install_after_packages(self):
        original_run = self.remote.run

        def disconnect_after_packages(command, data=None, timeout=30):
            reply = original_run(command, data, timeout)
            words = split_observer_command(command)
            if '-e' in words and observer.PROGRAM in words[words.index('-e') + 1]:
                if json.loads(words[-1])['command'] == 'status':
                    if all(slot['terminal'] == 'success' for slot in json.loads(reply)['slots']):
                        raise RuntimeError('disconnected after both package installs')
            return reply

        with patch.object(self.remote, 'run', disconnect_after_packages):
            with self.assertRaises(RuntimeError):
                self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.assertFalse((Path(operations.HELPER_STATE) / 'ssap-key.json').exists())
        return pending

    def test_reopened_installer_offers_configuration_without_staged_packages(self):
        from cytv import cli
        from cytv.desktop import DesktopConsole

        pending = self.interrupt_install_after_packages()
        staging = self.root / 'public' / ('cytv-' + pending['observer_operation'])
        shutil.rmtree(staging)
        self.store.save(self.profile)
        (self.store.device_dir(self.profile) / 'known_hosts').write_text('trusted-by-fixture\n')
        questions, plans = [], []

        def ask(question):
            questions.append(question)
            return 'y' if ('Check recovery options?' in question or 'Finish No-root configuration?' in question) else 'n'

        def emit(kind, value):
            if kind == 'recovery-plan':
                plans.append(value)

        args = ['recover', '--host', self.profile['host'], '--edition', 'no-root',
                '--data-dir', str(self.store.root), '--language', 'en']
        before = len(self.remote.calls)
        self.assertEqual(cli.main(args, write=DesktopConsole(emit), ask=ask, connect=lambda *_: self.remote,
                                  payload_root=self.installer.payload), 0)
        self.assertTrue(any('Finish No-root configuration?' in question for question in questions), questions)
        self.assertEqual(plans[-1]['state'], 'complete')
        self.assertFalse(any(call[0] == 'observer' and call[1] in ('prepare', 'artifacts', 'upload-artifact', 'start')
                             for call in self.remote.calls[before:]))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.assertFalse(staging.exists())
        self.assertEqual(json.loads((Path(operations.HELPER_STATE) / 'ssap-key.json').read_text()),
                         {'key': 'original-secret'})
        self.assertIsNone(self.store.pending(self.profile))

    def test_recovery_finishes_configuration_with_unusable_staging(self):
        from cytv.desktop import DesktopConsole
        from cytv.recovery import recover

        pending = self.interrupt_install_after_packages()
        staging = self.root / 'public' / ('cytv-' + pending['observer_operation'])
        staging.chmod(0o775)
        staged = {file.name: file.read_bytes() for file in staging.iterdir()}
        installed = Path(self.base) / 'applications' / operations.HOME / 'appinfo.json'
        original = installed.read_bytes()
        installed.write_bytes(b'{}')
        self.assertNotIn('continue-no-root', self.installer.observe_recovery()['assessment']['actions'])
        with self.assertRaisesRegex(RuntimeError, 'changed-content'):
            self.installer.continue_no_root(pending)
        self.assertEqual(self.store.pending(self.profile), pending)
        self.assertFalse((Path(operations.HELPER_STATE) / 'ssap-key.json').exists())
        installed.write_bytes(original)
        observation = self.installer.observe_recovery()
        self.assertIn('continue-no-root', observation['assessment']['actions'])
        before = len(self.remote.calls)
        recover(self.installer, lambda _: 'y', DesktopConsole(lambda *_: None),
                initial_observation=observation)
        calls = self.remote.calls[before:]
        self.assertFalse(any(call[0] == 'observer' and call[1] in
                             ('prepare', 'artifacts', 'upload-artifact', 'start') for call in calls))
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.assertEqual(json.loads((Path(operations.HELPER_STATE) / 'ssap-key.json').read_text()),
                         {'key': 'original-secret'})
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(staging.stat().st_mode & 0o777, 0o775)
        self.assertEqual({file.name: file.read_bytes() for file in staging.iterdir()}, staged)
        archives = (json.loads(file.read_text()) for file in
                    self.store.device_dir(self.profile).glob('recovery-*.json'))
        archive = next(entry for entry in archives if entry['action'] == 'finish-no-root-operation')
        self.assertEqual(archive['staging_cleanup']['observer_reason'], 'writable-directory')

    def test_new_removal_uses_null_artifact_and_resumes_only_home(self):
        self.installer.install(self.inventory,'original-secret')
        (self.root/'requests').write_text('')
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.uninstall()
        pending=self.store.pending(self.profile)
        self.assertEqual(pending.get('recovery_protocol'),observer.PROTOCOL)
        saved=observer.capsule(self.installer,pending)
        self.assertTrue(all(slot['artifact_sha256'] is None for slot in saved['plan']['slots']))
        self.installer.continue_no_root(pending)
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS))
        self.assertEqual(json.loads((self.root/'installed.json').read_text()),{})
        self.assertIsNone(self.store.pending(self.profile))

    def test_changed_capsule_or_current_files_never_submit_home(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        source=self.root/'private/operations'/pending['observer_operation']/'observer.js'
        original=source.read_bytes();source.write_bytes(b'changed')
        with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        source.write_bytes(original)
        installed=Path(self.base)/'applications'/operations.HELPER/'appinfo.json'
        installed.write_text('{}')
        with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        capsule=self.store.device_dir(self.profile)/('capsule-'+pending['observer_operation']+'.json')
        capsule.write_text('{}')
        with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])
        self.assertEqual(self.store.pending(self.profile),pending)

    def test_changed_trusted_reader_refuses_original_source_without_remote_effects(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile);before=len(self.remote.calls)
        with patch.object(observer,'PROGRAM',observer.PROGRAM+'\n// changed reader'):
            with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        self.assertEqual(len(self.remote.calls),before)
        self.assertEqual(self.store.pending(self.profile),pending)
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])

    def test_lost_volatile_observer_does_not_authorize_resubmission(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        shutil.rmtree(self.root/'private')  # A boot may clear /tmp evidence.
        with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        self.assertEqual(self.store.pending(self.profile),pending)
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])

    def test_failed_first_stop_publication_cannot_be_adopted_as_initialization(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        marker=Path(operations.HELPER_STATE)/'blocked';marker.write_bytes(b'new-stop')
        self.assertFalse((marker.parent/'stop-generation').exists())
        result=self.installer.continue_no_root(pending)
        self.assertTrue(result['activation_cancelled'])
        self.assertFalse(result['launch_requested'])
        self.assertEqual(marker.read_bytes(),b'new-stop')

    def test_new_stop_prevents_recovery_launch(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        self.publish_stop()
        result=self.installer.continue_no_root(pending)
        self.assertTrue(result['activation_cancelled'])
        self.assertEqual((Path(operations.HELPER_STATE)/'blocked').read_bytes(),b'explicit-stop')
        self.assertFalse(any(row[0]=='luna' and row[1].endswith('/launch') for row in self.remote.calls))
        self.assertIsNone(self.store.pending(self.profile))

    def test_foreign_reservation_blocks_removal_restore_before_any_effect(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        other=operations.Installer(self.remote,state.Store(self.root/'second-computer'),self.profile,
                                   self.installer.payload,self.installer.manifest,lambda *_:None)
        with self.assertRaises(RuntimeError):other.uninstall()
        pending=other.store.pending(self.profile)
        before=len(self.remote.calls)
        with self.assertRaises(RuntimeError):other.continue_no_root(pending)
        self.assertFalse(any(call[0] in ('upload','luna') for call in self.remote.calls[before:]),self.remote.calls[before:])

    def test_original_capsule_completes_interrupted_staging_before_any_request(self):
        run = self.remote.run

        def interrupted(command, data=None, timeout=30):
            if data and data.startswith(b'!<arch>'):
                raise BrokenPipeError('upload interrupted')
            return run(command, data, timeout)

        self.remote.run = interrupted
        with self.assertRaises(RuntimeError):
            self.installer.install(self.inventory, 'original-secret')
        pending = self.store.pending(self.profile)
        self.assertFalse((self.root / 'requests').exists())
        uploaded = []

        def lose_first_upload_reply(command, data=None, timeout=30):
            reply = run(command, data, timeout)
            if data and data.startswith(b'!<arch>'):
                self.assertFalse((self.root / 'requests').exists())
                uploaded.append(data)
                if len(uploaded) == 1:
                    raise BrokenPipeError('upload acknowledgement lost')
            return reply

        self.remote.run = lose_first_upload_reply
        self.installer.continue_no_root(pending)
        self.assertEqual(len(uploaded), 2)
        self.assertNotEqual(uploaded[0], uploaded[1])
        self.assertEqual((self.root / 'requests').read_text().splitlines(), list(observer.APPS))
        self.assertIsNone(self.store.pending(self.profile))

    def test_recovery_requires_explicit_confirmation_and_status_has_no_writes(self):
        from cytv.recovery import recover
        from cytv.desktop import DesktopConsole
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        def evidence():return {str(path):path.read_bytes() for root in (self.root/'private',self.store.root) for path in root.rglob('*') if path.is_file()}
        before=evidence();result=self.installer.observe_recovery()
        events=[];console=DesktopConsole(lambda kind,value:events.append((kind,value)))
        recover(self.installer,lambda _: '',console,initial_observation=result)
        self.assertEqual(evidence(),before)
        self.assertEqual((self.root/'requests').read_text().splitlines(),[operations.HELPER])
        recover(self.installer,lambda _: 'y',console,initial_observation=result)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((self.root/'requests').read_text().splitlines(),list(observer.APPS))

    def test_native_entry_preserves_stop_arriving_after_host_guard(self):
        original=self.remote.luna
        def luna(uri,payload,**kwargs):
            if uri.endswith('/launch') and payload.get('id')==operations.HELPER:
                self.publish_stop()
                source=Path(__file__).resolve().parents[2]/'native/app'
                script=r"""
var fs=require('fs'),vm=require('vm'),path=require('path'),source=process.argv[1],local=process.argv[2],params=JSON.parse(process.argv[3]),captured;
vm.runInNewContext(fs.readFileSync(source+'/helper-entry.js','utf8'),{require:function(name){if(name!=='child_process')throw Error('unexpected');return {spawn:function(binary,args){captured=JSON.parse(args[0]);return {on:function(){},unref:function(){}};}};},process:{argv:['node','entry',JSON.stringify(params)],exit:function(){throw Error('unexpected exit');}}});
if(!captured||captured.nativeHomeSetup!==params.nativeHomeSetup)throw Error('lost setup generation');
var native=fs.readFileSync(source+'/native.js','utf8').replace('/media/developer/apps/usr/palm/applications/com.local.nativehome',path.dirname(local)),exited=false;
try{vm.runInNewContext(native,{require:function(name){
 if(name==='fs')return fs;if(name==='child_process')return {};
 if(name==='./runtime-policy'||name==='./state-permissions')return require(source+'/'+name.slice(2));
 throw Error('unexpected dependency after stop '+name);
},process:{argv:['node','native',JSON.stringify(captured)],exit:function(code){if(code!==0)throw Error('failed');exited=true;throw 'STOP';}},Buffer:Buffer});}catch(e){if(e!=='STOP')throw e;}
if(!exited||fs.readFileSync(local+'/blocked','utf8')!=='explicit-stop')throw Error('stop lost');
"""
                result=subprocess.run([shutil.which('node'),'-e',script,str(source),operations.HELPER_STATE,json.dumps(payload['params'])],capture_output=True,timeout=5)
                self.assertEqual(result.returncode,0,result.stderr.decode())
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        self.assertTrue(self.installer.install(self.inventory,'original-secret')['activation_cancelled'])
        self.assertEqual((Path(operations.HELPER_STATE)/'blocked').read_bytes(),b'explicit-stop')

    def test_copied_capsule_cannot_duplicate_delayed_configuration(self):
        import threading
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        pending=self.store.pending(self.profile)
        other_root=self.root/'other-host';shutil.copytree(self.store.root,other_root)
        other=operations.Installer(self.remote,state.Store(other_root),self.profile,self.installer.payload,self.installer.manifest,lambda *_:None)
        entered=threading.Event();release=threading.Event();effects=[];failures=[]
        luna=self.remote.luna
        def delayed(uri,payload,**kwargs):
            if uri.endswith('/addDevice'):
                effects.append('eim')
                if len(effects)>1:raise RuntimeError('duplicate EIM submission')
                entered.set()
                if not release.wait(10):raise RuntimeError('test barrier timeout')
            return luna(uri,payload,**kwargs)
        self.remote.luna=delayed
        def first():
            try:self.installer.continue_no_root(pending)
            except Exception as error:failures.append(error)
        thread=threading.Thread(target=first);thread.start()
        try:
            self.assertTrue(entered.wait(8))
            with self.assertRaises(RuntimeError):other.continue_no_root(other.store.pending(self.profile))
            self.assertEqual(effects,['eim'])
        finally:release.set();thread.join(10)
        self.assertFalse(thread.is_alive());self.assertEqual(failures,[])

    def test_configuration_symlink_cannot_receive_private_key(self):
        self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.install(self.inventory,'original-secret')
        destination=self.root/'foreign-state';destination.mkdir()
        Path(operations.HELPER_STATE).rmdir()
        Path(operations.HELPER_STATE).symlink_to(destination,target_is_directory=True)
        pending=self.store.pending(self.profile)
        with self.assertRaises(RuntimeError):self.installer.continue_no_root(pending)
        self.assertEqual(list(destination.iterdir()),[])

    def test_terminal_removal_can_finish_only_empty_owned_package_metadata(self):
        self.installer.install(self.inventory,'original-secret')
        sender=self.remote.sender.read_text().replace("apps.pop(app,None); terminal='removed'",
            "apps.pop(app,None); terminal='removed'\n (root/'apps/usr/palm/packages'/app).mkdir(parents=True,exist_ok=True)")
        self.remote.sender.write_text(sender);self.remote.cut=True
        with self.assertRaises(RuntimeError):self.installer.uninstall()
        pending=self.store.pending(self.profile)
        status=self.installer.observe_recovery()
        self.assertIn('continue-no-root',status['assessment']['actions'])
        self.installer.continue_no_root(pending)
        self.assertIsNone(self.store.pending(self.profile))
