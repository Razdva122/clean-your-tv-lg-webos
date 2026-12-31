"""Ordinary removal, interrupted setup, reconnect, and full-restart completion."""
import json
import os
import hashlib
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from cytv import operations
from cytv import package
from cytv.errors import TVRejected, UserError
from cytv.state import Store, target


class Remote:
    def __init__(self, root):
        self.root=root;self.apps=set();self.calls=[];self.cut=None;self.broken_service=False;self.reject=None;self.transform=lambda code:code
        self.os_cleanup=False;self.legacy_vendor=set();self.leave_executable=False;self.leave_registration=False;self.sam={};self.cut_boot_create=False;self.command_limit=None;self.commands=[]
        self.boot='11111111-1111-1111-1111-111111111111'

    def run(self, command, data=None, timeout=30):
        from cytv import no_root_cleanup
        self.commands.append(command)
        if self.command_limit is not None and len(command.encode())>self.command_limit:
            raise AssertionError('SSH exec command exceeds the TV command limit')
        words=shlex.split(command)
        stdin=words==['/usr/bin/node']
        self.assert_program=data.decode() if stdin else words[words.index('-e')+1]
        if stdin:
            encoded,_=json.JSONDecoder().raw_decode(self.assert_program[len('process.argv.push('):])
            request=json.loads(encoded)
        else:request=json.loads(words[-1])
        code=self.assert_program.replace('/media/developer',str(self.root/'developer')).replace('/var/luna-service2-dev',str(self.root/'bus'))
        code=code.replace('/var/palm/ls2-dev',str(self.root/'legacy-bus'))
        code=code.replace('/var/lib',str(self.root/'varlib')).replace('/var/webos-profile',str(self.root/'profiles'))
        code=code.replace('/proc/sys/kernel/random/boot_id',str(self.root/'boot'))
        code=code.replace('/proc/uptime',str(self.root/'proc/uptime'))
        code=code.replace('/proc/self/timens_offsets',str(self.root/'proc/timens_offsets'))
        code=code.replace("'/proc/'",json.dumps(str(self.root/'proc')+'/'))
        # Adapt only the fixed volatile root and its root UID for this host fixture.
        volatile=self.root/'volatile';volatile.mkdir(exist_ok=True);volatile.chmod(getattr(self,'volatile_mode',0o1777))
        code=code.replace('/tmp/.cytv-installer',str(volatile/'.cytv-installer'))
        code=code.replace("'/.cytv-installer'",json.dumps(str(self.root/'jail-private')))
        code=code.replace("'/tmp'",json.dumps(str(volatile)))
        code=('var fixtureFs=require("fs"),fixturePath=require("path"),fixtureLstat=fixtureFs.lstatSync;'
              'fixtureFs.lstatSync=function(p){var s=fixtureLstat(p);if(fixturePath.resolve(p)==='
              +json.dumps(str(volatile))+')s.uid=0;return s;};\n')+code
        if request.get('connection') == 'root-ssh':
            code = 'process.getuid=function(){return 0;};\n' + code
        code = self.transform(code)
        if request.get('wait_for_idle'):
            # A case can set a different deadline before the fixture's default.
            code = code.replace('idleDeadline=Date.now()+8000', 'idleDeadline=Date.now()+500')
        (self.root/'boot').write_text(self.boot)
        node=os.environ.get('NODE_EXEC') or shutil.which('node')
        result=subprocess.run([node] if stdin else [node,'-e',code,words[-1]],
                              input=code.encode() if stdin else data,capture_output=True,timeout=timeout)
        if result.returncode:raise RuntimeError(result.stderr.decode())
        if request['action']=='boot-create' and self.cut_boot_create:
            self.cut_boot_create=False;raise UserError('Connection to the TV was interrupted.')
        return result.stdout.decode()

    def luna(self, uri, payload, **kwargs):
        self.calls.append((uri,payload))
        if uri.endswith('/disable') and isinstance(self.broken_service,UserError):raise self.broken_service
        if uri.endswith('/disable') and self.broken_service:raise TVRejected('Service failed to start.',{'returnValue':False,'errorCode':-1},uri)
        if uri.endswith('/dev/listApps'):
            result=[]
            for app in sorted(self.apps):
                file=self.root/'developer/apps/usr/palm/applications'/app/'appinfo.json'
                try:info=json.loads(file.read_text())
                except (FileNotFoundError,PermissionError):info={'id':app}
                result.append(info)
            return {'returnValue':True,'apps':result}
        if uri == 'com.webos.appInstallService/status':return {'returnValue':True,'status':{'apps':[]}}
        if uri.endswith('/getAllInputStatus'):return {'returnValue':True,'devices':[]}
        if uri.endswith('/getAppInfo'):
            if self.sam is None:
                raise TVRejected('Denied', {'returnValue':False,'errorCode':-1},uri)
            return self.sam.get(payload['id'], {'returnValue':False})
        if uri.endswith('/dev/remove'):
            app=payload['id']
            if self.reject:
                reason=self.reject;self.reject=None;raise TVRejected('TV rejected removal.',reason,uri)
            self.apps.discard(app)
            service='com.gathin.tvhome.renewal' if app=='com.gathin.tvhome' else app+'.service'
            if app in self.legacy_vendor:
                self.legacy_vendor.remove(app)
                if self.sam is not None:
                    self.sam.pop(app, None)
                registration = self.root/'legacy-bus/services/pub'/(service+'.service')
                if registration.is_file() and not self.leave_registration:
                    registration.parent.chmod(0o755)  # The vendor has write access.
                    registration.unlink()
            if self.os_cleanup:
                for kind,name in [('applications',app),('packages',app),('services',service)]:
                    directory=self.root/'developer/apps/usr/palm'/kind/name
                    if directory.exists() and not (self.leave_executable and kind=='services'):
                        directory.chmod(0o755)
                        for parent,dirs,files in os.walk(directory):
                            for name in dirs:(Path(parent)/name).chmod(0o755)
                        shutil.rmtree(directory)
            roles=self.root/'bus/roles.d'
            if roles.exists():
                # Model package-manager privilege; SDK sweep itself cannot chmod.
                roles.chmod(0o755)
                for name in (app+'.json',app+'.app.json',service+'.json'):
                    (roles/name).unlink(missing_ok=True)
            if self.cut==app:self.cut=None;raise UserError('Connection to the TV was lost. Reconnect and choose Retry.')
            return {'returnValue':True,'id':app,'details':{'state':'removed'}}
        if uri=='com.gathin.tvhome.renewal/disable':return {'returnValue':True,'state':{'enabled':False}}
        if uri=='com.local.nativehome.service/disable':return {'returnValue':True,'cancel':{'returnValue':True}}
        return {'returnValue':True}


@unittest.skipIf(os.name=='nt' or not shutil.which('node'),'POSIX TV filesystem model requires Node')
class SimpleRemoval(unittest.TestCase):
    def setUp(self):
        from cytv import no_root_cleanup
        self.cleanup=no_root_cleanup
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name).resolve()
        (self.root/'developer').mkdir();(self.root/'bus').mkdir();(self.root/'varlib').mkdir();(self.root/'profiles').mkdir()
        self.store=Store(self.root/'host');self.profile=target('tv.local','no-root');self.remote=Remote(self.root)
        self.installer=operations.Installer.__new__(operations.Installer)
        self.installer.store=self.store;self.installer.profile=self.profile;self.installer.remote=self.remote
        self.progress=[];self.installer.progress=self.progress.append

    def own_file(self, relative, value='private'):
        p=self.root/'developer'/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value);return p

    def remove(self):return self.installer.uninstall(full_project=True)

    def legacy_home(self, foreground='com.webos.app.livetv'):
        original=self.remote.luna
        state={'foreground':foreground}
        def luna(uri,payload,**kwargs):
            if uri.endswith('/launch') and payload['id']=='com.webos.app.home':
                self.remote.calls.append((uri,payload))
                raise TVRejected('App not found',{'returnValue':False,'errorCode':-101},uri)
            if uri.endswith('/getForegroundAppInfo'):
                self.remote.calls.append((uri,payload))
                return {'returnValue':True,'appId':state['foreground']}
            if uri.endswith('/launch') and payload['id']=='com.webos.app.livetv':
                state['foreground']='com.webos.app.livetv'
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        return state

    def test_legacy_home_bar_removes_installed_packages_and_completes_after_restart(self):
        self.remote.apps=set(self.cleanup.APPS[:2])
        self.own_file('apps/usr/palm/applications/com.gathin.tvhome/appinfo.json','{"id":"com.gathin.tvhome"}')
        foreground=self.legacy_home('com.gathin.tvhome')
        try:result=self.remove()
        except UserError as error:self.fail('Legacy Home must not block removal: '+str(error))
        self.assertTrue(result['restart_required'])
        self.assertFalse(self.remote.apps)
        self.assertEqual(foreground['foreground'],'com.webos.app.livetv')
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))

    def test_manually_removed_packages_with_stock_hdmi_foreground_finish_without_stock_home_app(self):
        from cytv.recovery_ui import removal_milestones

        (self.root/'proc').mkdir()
        self.legacy_home('com.webos.app.hdmi2')
        self.installer.tv_info = {}
        self.assertTrue(self.remove()['verified_clean'])
        plan = {'disposition': 'clean-removal', **self.installer.tv_info}
        self.assertIn('Observed HDMI 2.', removal_milestones(plan)[0])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))
        self.assertFalse(any(uri.endswith('/launch') and body['id']=='com.webos.app.livetv'
                             for uri,body in self.remote.calls))

    def test_manually_removed_packages_preserve_legacy_pending_uninstall_until_restart(self):
        from cytv.transport import terminal_reply

        (self.root / 'proc').mkdir()
        self.remote.apps = {'org.example.player'}
        self.store.begin(self.profile, 'uninstall', stage='removing', removals={operations.HELPER: 'submitted'})
        directory = self.store.device_dir(self.profile)
        original_receipt = (directory / 'operation.json').read_bytes()
        original = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri == 'com.webos.appInstallService/status':
                self.remote.calls.append((uri, payload))
                terminal_reply({'returnValue': False, 'errorCode': -1}, uri=uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        self.assertTrue(self.remove()['restart_required'])
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['cleanup_restart_triggers'], ['prior-operation-unresolved'])
        self.assertEqual((directory / pending['original_receipt']).read_bytes(), original_receipt)
        self.assertFalse(self.vendor_removals())

        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(self.remote.apps, {'org.example.player'})
        self.assertFalse(self.vendor_removals())

    def test_unreadable_package_catalog_cannot_verify_manual_removal(self):
        from cytv.transport import terminal_reply

        (self.root / 'proc').mkdir()
        self.installer.tv_info = {}
        original = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri.endswith('/dev/listApps'):
                self.remote.calls.append((uri, payload))
                terminal_reply(reply, uri=uri)
                return reply
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        malformed = ({'returnValue': True, 'apps': [{'id': 'org.example.player'}, {'id': invalid}]}
                     for invalid in (None, '', '   '))
        cases = [({'returnValue': False, 'errorCode': -1}, TVRejected, 'user-error')]
        cases.extend((value, UserError, 'inventory-unavailable') for value in malformed)
        for reply, error_type, reason in cases:
            with self.subTest(reply=reply):
                with self.assertRaises(error_type) as caught:
                    self.remove()
                self.assertEqual(caught.exception.reason_code, reason)
                self.assertEqual(self.store.pending(self.profile)['stage'], 'requested')
                self.assertNotIn('removal_evidence', self.installer.tv_info)
                self.assertFalse(self.vendor_removals())

    def test_inherited_removal_uses_paired_foreground_when_public_luna_refuses(self):
        (self.root / 'proc').mkdir()
        self.store.begin(self.profile, 'install', stage='pending')
        self.legacy_home()
        original = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri.endswith('/getForegroundAppInfo'):
                raise TVRejected('Rejected', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        key_file = self.store.device_dir(self.profile) / 'ssap.json'
        saved_key = '{"key":"saved-key"}\n'
        key_file.write_text(saved_key)
        requests = []

        class Socket:
            denied = True

            def send(self, raw):
                self.request = json.loads(raw)
                requests.append(self.request)

            def recv(self, timeout):
                request_id = self.request['id']
                if self.request['type'] == 'register':
                    return json.dumps({'id': request_id, 'type': 'registered',
                                       'payload': {'client-key': 'saved-key'}})
                payload = {'appId': 'com.webos.app.livetv'}
                if self.denied:
                    payload['returnValue'] = False
                return json.dumps({'id': request_id, 'type': 'response', 'payload': payload})

            def close(self):
                pass

        socket = Socket()
        with patch('websockets.sync.client.connect', return_value=socket) as connect:
            with self.assertRaises(UserError) as caught:
                self.remove()
            self.assertEqual(caught.exception.reason_code, 'controls-unverified')
            self.assertEqual(self.store.pending(self.profile)['stage'], 'requested')
            self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))
            socket.denied = False
            self.assertTrue(self.remove()['verified_clean'])

        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(key_file.read_text(), saved_key)
        self.assertEqual([call.args[0] for call in connect.call_args_list], ['wss://tv.local:3001'] * 2)
        for register, read in zip(requests[::2], requests[1::2]):
            self.assertEqual(register['payload']['client-key'], 'saved-key')
            self.assertNotIn('pairingType', register['payload'])
            self.assertEqual(read['uri'], 'ssap://com.webos.applicationManager/getForegroundAppInfo')

    def test_stock_source_launch_waits_for_fresh_foreground_confirmation(self):
        self.remote.apps=set(self.cleanup.APPS[:2]);state=self.legacy_home('com.gathin.tvhome')
        original=self.remote.luna
        reads=[]
        def luna(uri,payload,**kwargs):
            if uri.endswith('/getForegroundAppInfo'):
                reads.append(True)
                if len(reads)<3:return {'returnValue':True,'appId':'com.gathin.tvhome'}
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        self.assertTrue(self.remove()['restart_required'])
        self.assertGreaterEqual(len(reads),3)
        self.assertFalse(self.remote.apps)

    def test_missing_home_does_not_accept_unrelated_foreground_or_unconfirmed_stock_launch(self):
        (self.root/'proc').mkdir()
        self.legacy_home('third.party.app')
        self.installer.tv_info = {}
        original=self.remote.luna
        def luna(uri,payload,**kwargs):
            if uri.endswith('/launch') and payload['id']=='com.webos.app.livetv':
                self.remote.calls.append((uri,payload))
                return {'returnValue':True}  # Acknowledged launch without foreground change.
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        with self.assertRaises(UserError):self.remove()
        self.assertIsNotNone(self.store.pending(self.profile))
        self.assertNotIn('stock', self.installer.tv_info['removal_evidence'])

    def test_missing_home_with_malformed_foreground_never_launches_another_app_or_removes_packages(self):
        original=self.remote.luna
        for reply in ({'returnValue':True}, {'returnValue':True,'appId':[]},
                      {'returnValue':False,'appId':'com.webos.app.livetv'}, None):
            with self.subTest(reply=reply):
                self.remote.apps=set(self.cleanup.APPS[:2]);self.remote.calls=[]
                def luna(uri,payload,**kwargs):
                    if uri.endswith('/launch'):
                        self.remote.calls.append((uri,payload))
                        raise TVRejected('App not found',{'returnValue':False,'errorCode':-101},uri)
                    if uri.endswith('/getForegroundAppInfo'):return reply
                    return original(uri,payload,**kwargs)
                self.remote.luna=luna
                with self.assertRaises(UserError):self.remove()
                self.assertEqual([body['id'] for uri,body in self.remote.calls if uri.endswith('/launch')],
                                 ['com.webos.app.home'])
                self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))

    def test_missing_home_does_not_hide_foreground_connection_loss(self):
        self.remote.apps=set(self.cleanup.APPS[:2]);self.legacy_home()
        self.installer.tv_info = {}
        original=self.remote.luna
        def luna(uri,payload,**kwargs):
            if uri.endswith('/getForegroundAppInfo'):
                raise UserError('Lost connection',reason_code='connection-interrupted')
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        with self.assertRaises(UserError) as caught:self.remove()
        self.assertEqual(caught.exception.reason_code,'connection-interrupted')
        self.assertTrue(self.remote.apps)
        self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))
        self.assertNotIn('stock', self.installer.tv_info['removal_evidence'])

    def test_other_stock_home_launch_errors_and_connection_loss_still_stop_before_package_remove(self):
        original=self.remote.luna
        for error in (TVRejected('Security',{'returnValue':False,'errorCode':-103},
                                 'com.webos.applicationManager/launch'),
                      UserError('Lost connection',reason_code='connection-interrupted')):
            with self.subTest(error=type(error).__name__):
                self.remote.apps=set(self.cleanup.APPS[:2])
                self.remote.calls=[]
                def luna(uri,payload,**kwargs):
                    if uri.endswith('/launch'):raise error
                    return original(uri,payload,**kwargs)
                self.remote.luna=luna
                with self.assertRaises(type(error)):
                    self.remove()
                pending = self.store.pending(self.profile)
                if isinstance(error, TVRejected):
                    self.assertEqual(pending['removal_failure_phase'], 'controls-unverified')
                else:
                    self.assertIsNone(pending.get('removal_failure_phase'))
                    self.assertEqual(pending['removal_reason'], 'connection-interrupted')
                self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))
                self.assertTrue(self.remote.apps)

    def test_empty_tv_with_verified_idle_processes_needs_no_restart(self):
        (self.root/'proc').mkdir()
        result=self.remove()
        self.assertTrue(result['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))

    def test_installed_packages_finish_without_restart_after_verified_process_absence(self):
        (self.root/'proc').mkdir()
        self.remote.apps=set(self.cleanup.APPS)
        self.own_file('apps/usr/palm/applications/com.local.nativehome/state/ssap-key.json')
        result=self.remove()
        self.assertTrue(result['verified_clean'])
        self.assertFalse(result.get('restart_required',False))
        self.assertFalse(self.remote.apps)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(list((self.root/'volatile').glob('cytv-removal-*.boot')))

    def test_screensaver_is_removed_as_a_service_free_project_package(self):
        (self.root / 'proc').mkdir()
        app = package.SCREENSAVER_APP
        self.remote.apps = {app}
        self.remote.os_cleanup = True
        popup = self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json',
                              json.dumps({'id': app}))
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')],
                         [app])
        self.assertFalse(any(uri.startswith(app) and uri.endswith('/disable')
                             for uri, _ in self.remote.calls))
        self.assertFalse(popup.exists())
        self.assertIsNone(self.store.pending(self.profile))

    def test_ribbon_runtime_must_exit_after_the_vendor_removal(self):
        app = package.RIBBON_APP
        self.remote.apps = {app}
        popup = self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json', json.dumps({'id': app}))
        unrelated = self.own_file('apps/usr/palm/services/' + app + '.service/keep')
        web = self.root / 'proc/987650'
        web.mkdir(parents=True)
        (web / 'cmdline').write_bytes(b'/usr/bin/WebProcess\0' + app.encode() + b'\0')
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.vendor_removals(), [app])
        self.assertTrue(popup.exists())
        evidence = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertEqual(evidence['phase'], 'after-packages')
        self.assertEqual(evidence['process_matches'], ['ribbon'])
        shutil.rmtree(web)
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(popup.exists())
        self.assertTrue(unrelated.exists())
        self.assertEqual(self.vendor_removals(), [app])

    def test_remove_ribbon_before_home_can_erase_its_opkg_file_list(self):
        (self.root / 'proc').mkdir()
        ribbon, home = package.RIBBON_APP, operations.HOME
        self.remote.apps = {ribbon, home, operations.HELPER, package.SCREENSAVER_APP}
        original = self.remote.luna

        def luna(uri, payload, **options):
            reply = original(uri, payload, **options)
            if uri.endswith('/dev/remove') and payload['id'] == ribbon and home in self.vendor_removals():
                # Stock opkg 0.1.8 returns success but leaves Ribbon's appinfo.json.
                self.remote.apps.add(ribbon)
            return reply

        self.remote.luna = luna
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [operations.HELPER, ribbon, home, package.SCREENSAVER_APP])

    def test_terminal_ribbon_still_in_catalog_blocks_sweep(self):
        from cytv import recovery_state
        (self.root / 'proc').mkdir()
        app = package.RIBBON_APP
        other = 'org.example.other'
        self.remote.apps = {app, other, operations.HOME}
        popup = self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json', json.dumps({'id': app}))
        metadata = self.own_file('apps/usr/palm/packages/' + app + '/packageinfo.json')
        original = self.remote.luna

        def luna(uri, payload, **options):
            reply = original(uri, payload, **options)
            if uri.endswith('/dev/remove') and payload['id'] == app:
                self.remote.apps.add(app)
            return reply

        self.remote.luna = luna
        for stage in ('package-removal', 'controls-restored'):
            with self.assertRaises(UserError) as caught:
                self.remove()
            self.assertTrue(popup.exists())
            self.assertTrue(metadata.exists())
            self.assertEqual(caught.exception.reason_code, 'removal-failed')
            pending = self.store.pending(self.profile)
            self.assertEqual(pending['stage'], stage)
            self.assertEqual(pending['removals'], {app: 'terminal'})
            self.assertEqual(pending['removal_failure_phase'], 'removal-terminal-unknown')
            evidence = recovery_state.removal_summary(pending)['restart_evidence']
            self.assertEqual(evidence['catalog_conflicts'], ['ribbon'])
            self.assertEqual(recovery_state.summary(self.profile, pending)['removals'], {'ribbon': 'terminal'})
            self.assertEqual(self.vendor_removals(), [app])

        self.remote.apps.remove(app)
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(popup.exists())
        self.assertFalse(metadata.exists())
        self.assertEqual(self.remote.apps, {other})
        self.assertEqual(self.vendor_removals(), [app, operations.HOME])

    def test_old_home_and_ribbon_terminals_resume_only_when_catalog_clears(self):
        from cytv.diagnostic_context import status_summary
        (self.root / 'proc').mkdir()
        app = package.RIBBON_APP
        self.remote.apps = {app}
        self.store.request_clean_removal(self.profile)
        receipts = {operations.HELPER: 'terminal', operations.HOME: 'terminal',
                    package.SCREENSAVER_APP: 'terminal', app: 'terminal'}
        self.store.checkpoint(self.profile, stage='controls-restored', removals=receipts,
                              removal_reason='removal-failed')
        before = self.store.pending(self.profile)
        self.installer.tv_info = {}
        status = self.installer.observe_clean_removal(before)
        self.assertEqual(status_summary(status)['removal']['catalog_conflicts'], ['ribbon'])
        with patch.object(self.installer, 'installed_apps', side_effect=UserError('unavailable')):
            self.assertNotIn('catalog_conflicts', self.installer.observe_clean_removal(before)['removal'])
        self.assertEqual(self.store.pending(self.profile), before)
        self.assertEqual(self.vendor_removals(), [])
        with self.assertRaises(UserError):
            self.remove()
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['removals'], receipts)
        self.assertEqual(pending['cleanup_restart_evidence']['catalog_conflicts'], ['ribbon'])
        self.remote.apps.remove(app)
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [])

    def test_terminal_ribbon_catalog_lag_can_clear_before_sweep(self):
        (self.root / 'proc').mkdir()
        app = package.RIBBON_APP
        self.remote.apps = {app}
        popup = self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json', json.dumps({'id': app}))
        original = self.remote.luna
        post_terminal_reads = []

        def luna(uri, payload, **options):
            if uri.endswith('/dev/listApps') and self.vendor_removals() and app in self.remote.apps:
                self.assertTrue(popup.exists())
                post_terminal_reads.append(options['timeout'])
                if len(post_terminal_reads) == 2:
                    self.remote.apps.remove(app)
            reply = original(uri, payload, **options)
            if uri.endswith('/dev/remove') and payload['id'] == app:
                self.remote.apps.add(app)
            return reply

        self.remote.luna = luna
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(post_terminal_reads, [30, 5])
        self.assertFalse(popup.exists())
        self.assertEqual(self.vendor_removals(), [app])

    def test_root_ssh_closes_only_the_running_no_root_ribbon_before_vendor_removal(self):
        self.check_ribbon_close('accepted')

    def test_root_ssh_accepts_racing_helper_close_after_confirmed_idle(self):
        self.check_ribbon_close('already-stopped')

    def test_root_ssh_rejects_not_running_when_the_popup_process_remains(self):
        self.check_ribbon_close('still-running')

    def test_root_ssh_uses_dev_close_when_standard_close_is_unavailable(self):
        self.check_ribbon_close('dev')

    def check_ribbon_close(self, mode):
        from cytv.errors import TVRejected, UserError
        from cytv.root_runtime import FRESH_PROBE
        app = package.RIBBON_APP
        self.profile.update(connection='root-ssh', port=22)
        run = self.remote.run
        self.remote.run = lambda command, **kw: 'CYTV_FRESH_ROOT' if command == FRESH_PROBE else run(command, **kw)
        self.remote.apps = {app}
        web = self.root / 'proc/987650'
        web.mkdir(parents=True)
        (web / 'cmdline').write_bytes(b'/usr/bin/WebProcess\0' + app.encode() + b'\0')
        original = self.remote.luna
        closes = []
        def lifecycle(uri, payload, **options):
            if uri.endswith('/running'):
                rows = [{'id': 'org.example.other'}]
                if web.exists():
                    rows.append({'id': app})
                return {'returnValue': True, 'running': rows}
            if uri.endswith('/closeByAppId'):
                closes.append(uri)
                self.assertEqual(payload, {'id': app})
                if mode == 'dev' and '/dev/' not in uri:
                    raise TVRejected('Method unavailable', {'returnValue': False, 'errorCode': -1,
                                     'errorText': 'Unknown method "closeByAppId" for category "/"'}, uri)
                if mode != 'still-running':
                    shutil.rmtree(web)
                if mode in ('already-stopped', 'still-running'):
                    raise TVRejected('Closed concurrently', {'returnValue': False, 'errorCode': 40,
                                     'errorText': app + ' is not running'}, uri)
                return {'returnValue': True}
            if uri.endswith('/dev/remove'):
                self.assertFalse(web.exists())
            return original(uri, payload, **options)
        self.remote.luna = lifecycle
        if mode == 'still-running':
            with self.assertRaises(UserError):
                self.remove()
            self.assertEqual(self.vendor_removals(), [])
            return
        self.assertTrue(self.remove()['verified_clean'])
        expected = ['com.webos.applicationManager/closeByAppId']
        if mode == 'dev':
            expected.append('com.webos.applicationManager/dev/closeByAppId')
        self.assertEqual(closes, expected)
        self.assertEqual(self.vendor_removals(), [app])

    def test_broken_optional_startup_does_not_block_registered_package_removal(self):
        (self.root / 'proc').mkdir()
        self.remote.apps = {'com.local.nativehome'}
        self.remote.broken_service = True
        self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js')
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(self.remote.apps)
        self.assertFalse(list((self.root / 'volatile').glob('cytv-removal-*.boot')))

    def test_removal_waits_for_package_manager_and_continues_without_second_request(self):
        (self.root / 'proc').mkdir()
        self.store.begin(self.profile, 'install', stage='submitted')
        self.remote.apps = {'com.local.nativehome'}
        luna = self.remote.luna
        states = iter([['com.local.nativehome'], []])

        def status(uri, payload, **kwargs):
            if uri == 'com.webos.appInstallService/status':
                return {'returnValue': True, 'status': {'apps': next(states)}}
            return luna(uri, payload, **kwargs)

        self.remote.luna = status
        with patch.object(self.cleanup, 'sleep') as wait:
            self.assertTrue(self.remove()['verified_clean'])
        wait.assert_called_once()
        self.assertIsNone(self.store.pending(self.profile))

    def test_invalid_helper_stop_record_recovers_only_after_new_boot_and_idle(self):
        for name, contents in (('control.json', None), ('controller.pid', None), ('controller.pid', 'invalid')):
            with self.subTest(name=name, contents=contents):
                case = SimpleRemoval()
                self.addCleanup(case.doCleanups)
                case.setUp()
                proc = case.root / 'proc'
                proc.mkdir()
                app = 'com.local.nativehome'
                case.remote.apps = {app}
                state = case.own_file(f'apps/usr/palm/applications/{app}/state/blocked', 'stopped').parent
                invalid = state / name
                if contents is None:
                    invalid.mkdir()
                    (invalid / 'retained').write_text('fixture')
                else:
                    invalid.write_text(contents)
                service = case.own_file(f'apps/usr/palm/services/{app}.service/service.js')
                case.remote.transform = lambda code: code.replace('idleDeadline=Date.now()+8000', 'idleDeadline=Date.now()+50')
                remove_uri = 'com.webos.appInstallService/dev/remove'

                self.assertTrue(case.remove()['restart_required'])
                self.assertEqual(case.store.pending(case.profile)['cleanup_restart_triggers'],
                                 ['invalid-helper-stop-record'])
                case.boot_marker().unlink()
                with self.assertRaises(UserError) as same_boot:
                    case.remove()
                self.assertEqual(same_boot.exception.reason_code, 'restart-unverified')
                self.assertTrue(invalid.exists())
                self.assertFalse(any(uri == remove_uri for uri, _ in case.remote.calls))

                case.reboot()
                case.remote.broken_service = True
                with self.assertRaises(UserError):
                    case.remove()
                self.assertTrue(invalid.exists())
                self.assertFalse(any(uri == remove_uri for uri, _ in case.remote.calls))

                case.remote.broken_service = False
                live = proc / '123'
                live.mkdir()
                (live / 'cmdline').write_bytes(app.encode() + bytes([0]))
                with self.assertRaises(UserError):
                    case.remove()
                self.assertTrue(invalid.exists())
                self.assertFalse(any(uri == remove_uri for uri, _ in case.remote.calls))

                shutil.rmtree(live)
                foreign = proc / '124'
                foreign.mkdir()
                (foreign / 'cmdline').write_bytes(bytes([0]).join(
                    (b'node', b'/usr/bin/run-js-service', b'com.webos.foreign.service')))

                denied = ("var read=fs.readFileSync;fs.readFileSync=function(file){"
                          "if(file===" + json.dumps(str(foreign / 'cmdline')) + "){"
                          "var error=Error('denied');error.code='EACCES';throw error;}"
                          "return read.apply(fs,arguments);};")
                fast_timeout = case.remote.transform
                case.remote.transform = lambda code: fast_timeout(code).replace("if(input.action==='idle'){",
                                                                                "if(input.action==='idle'){" + denied)
                with self.assertRaises(UserError):
                    case.remove()
                self.assertTrue(invalid.exists())
                self.assertFalse(any(uri == remove_uri for uri, _ in case.remote.calls))

                # The /disable reply can arrive before its short-lived service
                # process exits. Link restrictions for foreign processes still apply.
                transient = proc / '125'
                transient.mkdir()
                (transient / 'cmdline').write_bytes(str(service).encode())
                kernel = proc / '2'
                kernel.mkdir()
                (kernel / 'cmdline').touch()
                (kernel / 'stat').write_text('2 (kernel thread) S 0 0 0 0 -1 2097152')
                denied_links = json.dumps([str(foreign), str(kernel)])
                model = ("var link=fs.readlinkSync;fs.readlinkSync=function(file){"
                         "if(" + denied_links + ".indexOf(path.dirname(file))>=0){"
                         "var error=Error('denied');error.code='EACCES';throw error;}"
                         "return link.apply(fs,arguments);};"
                         "var read=fs.readFileSync, polls=0;fs.readFileSync=function(file){"
                         "if(file===" + json.dumps(str(transient / 'cmdline')) + "&&polls++)return '';"
                         "return read.apply(fs,arguments);};")
                case.remote.transform = lambda code: code.replace("if(input.action==='idle'){", "if(input.action==='idle'){" + model)
                disable_uri = app + '.service/disable'
                disable_count = sum(uri == disable_uri for uri, _ in case.remote.calls)
                self.assertTrue(case.remove()['verified_clean'])
                self.assertEqual(sum(uri == disable_uri for uri, _ in case.remote.calls), disable_count + 1)
                self.assertFalse(invalid.exists())
                calls = [uri for uri, _ in case.remote.calls]
                self.assertIn(disable_uri, calls[:calls.index(remove_uri)])

    def test_read_only_shell_command_does_not_block_project_package_removal(self):
        cmdline = self.root / 'proc' / '123' / 'cmdline'
        cmdline.parent.mkdir(parents=True)
        helper = self.cleanup.APPS[0]
        state_dir = self.root / 'developer/apps/usr/palm/applications' / helper
        cmdline.write_bytes(b'\0'.join(
            (b'/bin/sh', b'-c', f'printf "%s" {helper} {state_dir}'.encode())))
        self.remote.apps = {helper}
        self.remote.os_cleanup = True

        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(self.remote.apps)
        self.assertEqual(len(self.vendor_removals()), 1)

    def model_service_exit_after_disable(self, exit_after, *, other_process=None):
        helper = self.cleanup.APPS[0]
        service = helper + '.service'
        self.remote.apps = {helper}
        self.remote.os_cleanup = True
        self.own_file(f'apps/usr/palm/services/{service}/service.js')
        proc = self.root / 'proc' / '123'
        proc.mkdir(parents=True)
        (proc / 'cmdline').touch()
        disabled = False
        vendor_luna = self.remote.luna

        def luna(uri, payload, **options):
            nonlocal disabled
            if uri == service + '/disable':
                disabled = True
            return vendor_luna(uri, payload, **options)

        self.remote.luna = luna

        def model(source):
            if not disabled or helper not in self.remote.apps:
                return source
            mock_clock = r"""
var testTime=0, testRead=fs.readFileSync, testTimer=setTimeout;
Date.now=function(){return testTime;};
setTimeout=function(callback,delay){testTime+=delay;return testTimer(callback,0);};
fs.readFileSync=function(file){
 if(file===CMDLINE)return testTime<EXIT_TIME?PROCESS:'';
 return testRead.apply(fs,arguments);
};
"""
            mock_clock = mock_clock.replace('CMDLINE', json.dumps(str(proc / 'cmdline')))
            mock_clock = mock_clock.replace('EXIT_TIME', str(exit_after))
            mock_clock = mock_clock.replace('PROCESS', json.dumps(other_process or service))
            source = source.replace("if(input.action==='idle'){", "if(input.action==='idle'){" + mock_clock)
            return source.replace('idleDeadline=Date.now()+8000', 'idleDeadline=Date.now() + 8000')

        self.remote.transform = model

    def test_removal_waits_for_slow_service_after_successful_disable(self):
        self.model_service_exit_after_disable(12000)
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), ['com.local.nativehome'])
        self.assertEqual(sum(uri == 'com.local.nativehome.service/disable' for uri, _ in self.remote.calls), 1)

    def test_startup_disable_does_not_extend_wait_for_other_project_processes(self):
        self.model_service_exit_after_disable(12000, other_process='com.gathin.tvhome')
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()
        self.assertFalse(self.vendor_removals())

    def test_acknowledged_startup_service_still_blocks_if_it_outlasts_the_drain(self):
        self.model_service_exit_after_disable(21000)
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()
        self.assertFalse(self.vendor_removals())

    def test_live_project_process_blocks_package_removal(self):
        proc=self.root/'proc'/'123';proc.mkdir(parents=True)
        (proc/'cmdline').write_text('/usr/bin/node\0'+str(self.root/'developer/apps/usr/palm/services/com.gathin.tvhome.renewal/service.js')+'\0')
        helper_service = self.root / 'proc' / '124'
        helper_service.mkdir()
        (helper_service / 'cmdline').write_bytes(b'com.local.nativehome.service\0')
        self.remote.apps={'com.gathin.tvhome'}
        with self.assertRaises(UserError) as error:
            self.remove()
        self.assertEqual(error.exception.reason_code, 'cleanup-check-failed')
        self.assertEqual(self.remote.apps, {'com.gathin.tvhome'})
        self.assertFalse(self.boot_marker().exists())
        blocked = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertEqual(blocked['decision'], 'process-blocked')
        self.assertEqual(blocked['process_matches'], ['helper-service', 'renewal-service'])

    def test_removal_waits_for_project_process_despite_denied_foreign_proc_links(self):
        proc = self.root / 'proc'
        foreign, project = proc / '123', proc / '124'
        foreign.mkdir(parents=True)
        project.mkdir()
        (foreign / 'cmdline').write_bytes(b'/usr/bin/sam\0')
        (project / 'cmdline').write_bytes(b'com.local.nativehome.service\0')
        self.remote.apps = {'com.local.nativehome'}
        self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js')
        model = (
            "var link=fs.readlinkSync, read=fs.readFileSync, polls=0;"
            "fs.readlinkSync=function(file){if(path.dirname(file)===" + json.dumps(str(foreign)) +
            "){var denied=Error();denied.code='EACCES';throw denied;}return link.apply(fs,arguments);};"
            "fs.readFileSync=function(file){if(file===" + json.dumps(str(project / 'cmdline')) +
            "&&polls++)return '';return read.apply(fs,arguments);};"
        )
        self.remote.transform = lambda code: code.replace("if(input.action==='idle'){",
                                                          "if(input.action==='idle'){" + model)
        self.assertTrue(self.remove()['verified_clean'])
        calls = [uri for uri, _ in self.remote.calls]
        self.assertEqual(calls.count('com.local.nativehome.service/disable'), 1)
        self.assertEqual(calls.count('com.webos.appInstallService/dev/remove'), 1)
        self.assertFalse(list((self.root / 'volatile').glob('cytv-removal-*.boot')))
        self.assertIsNone(self.store.pending(self.profile))

    def test_reconnect_reconciles_vendor_and_history_replies_under_one_goal(self):
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        self.remote.os_cleanup = True
        journal = self.own_file('.cytv-installer/operations/' + 'a' * 32 + '/journal.json')
        self.remote.cut = app
        pending = self.store.request_clean_removal(self.profile)
        with self.assertRaises(UserError):
            self.remove()
        self.assertFalse(self.remote.apps)

        original = self.remote.run
        cuts = ['sweep', 'boot-release', 'history']
        def run(command, data=None, **options):
            result = original(command, data, **options)
            if data and cuts:
                value, _ = json.JSONDecoder().raw_decode(data.decode()[len('process.argv.push('):])
                if json.loads(value)['action'] == cuts[0]:
                    cuts.pop(0)
                    raise UserError('Connection interrupted', reason_code='connection-interrupted')
            return result

        proof = self.cleanup._device(self.installer, 'boot-create')['boot_proof']
        self.store.checkpoint(self.profile, cleanup_boot_proof=proof)
        self.remote.run = run
        for _ in range(3):
            self.installer.store = Store(self.store.root)
            with self.assertRaises(UserError):
                self.remove()
            self.assertEqual(self.store.pending(self.profile)['removal_operation'], pending['removal_operation'])
            self.store = self.installer.store
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(cuts)
        self.assertFalse(journal.exists())
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])
        self.assertIsNone(self.store.pending(self.profile))

    def test_denied_monitor_waits_for_real_lost_request_then_finishes(self):
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        self.remote.os_cleanup = True
        self.remote.cut = app
        original = self.remote.luna
        monitor = 'denied'

        def luna(uri, payload, **kwargs):
            if uri.endswith('/status') and monitor == 'denied':
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        pending = self.store.request_clean_removal(self.profile)
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(self.remove()['restart_required'])
        proof = self.store.pending(self.profile)['cleanup_boot_proof']
        with self.assertRaises(UserError) as waiting:
            self.remove()
        self.assertEqual(waiting.exception.reason_code, 'removal-terminal-unknown')
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], proof)
        monitor = 'idle'
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])
        completed = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(completed['removal_operation'], pending['removal_operation'])
        self.assertEqual(self.remote.boot, proof['kernel'])

    def test_lost_vendor_reply_with_absent_target_accepts_new_kernel_and_malformed_status(self):
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        self.remote.os_cleanup = True
        self.remote.cut = app
        original = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri.endswith('/status'):
                return {'returnValue': True, 'status': {}}
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        pending = self.store.request_clean_removal(self.profile)
        with self.assertRaises(UserError):
            self.remove()
        self.assertFalse(self.remote.apps)
        self.assertTrue(self.remove()['restart_required'])
        with self.assertRaises(UserError):
            self.remove()
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])
        completed = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(completed['removal_operation'], pending['removal_operation'])

    def test_malformed_negative_stream_keeps_submitted_until_observed_idle(self):
        from unittest.mock import Mock
        from cytv.transport import SSH

        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        original = self.remote.luna
        ssh = object.__new__(SSH)
        ssh.root = False
        ssh.channel = Mock()
        ssh.chunks = Mock(return_value=iter((
            b'{"returnValue":true,"details":{"state":"removing"}}',
            b'{"returnValue":true,"details":[]}',
        )))
        settled = False
        vendor_calls = []

        def luna(uri, payload, **kwargs):
            if uri.endswith('/status') and not settled:
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            if uri.endswith('/dev/remove'):
                vendor_calls.append(payload['id'])
                if len(vendor_calls) == 1:
                    return ssh.luna(uri, payload, **kwargs)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        with self.assertRaises(TVRejected):
            self.remove()
        self.assertEqual(self.store.pending(self.profile)['removals'], {app: 'submitted'})
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(vendor_calls, [app])
        settled = True
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(vendor_calls, [app, app])
        self.assertIsNone(self.store.pending(self.profile))

    def test_lost_same_boot_marker_release_never_proves_a_restart(self):
        (self.root/'proc').mkdir()
        self.remote.apps={'com.gathin.tvhome'}
        self.store.request_clean_removal(self.profile)
        proof = self.cleanup._device(self.installer, 'boot-create')['boot_proof']
        self.store.checkpoint(self.profile, cleanup_boot_proof=proof)
        run=self.remote.run
        lost=[]
        def interrupted(command,**kwargs):
            result=run(command,**kwargs)
            encoded,_=json.JSONDecoder().raw_decode(self.remote.assert_program[len('process.argv.push('):])
            if json.loads(encoded)['action']=='boot-release' and not lost:
                lost.append(True)
                proc=self.root/'proc/123';proc.mkdir()
                (proc/'cmdline').write_text('/usr/bin/node\0'+str(self.root/'developer/apps/usr/palm/services/com.gathin.tvhome.renewal/service.js')+'\0')
                raise UserError('Connection to the TV was interrupted.',reason_code='connection-interrupted')
            return result
        self.remote.run=interrupted
        with self.assertRaises(UserError):self.remove()
        self.assertTrue(lost)
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()
        self.assertIsNotNone(self.store.pending(self.profile))

    def test_lost_host_completion_after_verified_restart_does_not_request_second_restart(self):
        from unittest.mock import patch
        (self.root/'proc').mkdir()
        self.seed_pending_restart()
        self.reboot()
        with patch.object(self.store,'finish_clean_removal',side_effect=OSError('host interruption')):
            with self.assertRaises(OSError):self.remove()
        self.assertEqual(self.store.pending(self.profile)['stage'],'verified-clean')
        (self.root / 'proc').rmdir()
        self.assertTrue(self.remove()['verified_clean'])

    def test_saved_restart_proof_does_not_hide_a_reappeared_process(self):
        from unittest.mock import patch
        (self.root/'proc').mkdir()
        self.seed_pending_restart()
        self.reboot()
        with patch.object(self.store,'finish_clean_removal',side_effect=OSError('host interruption')):
            with self.assertRaises(OSError):self.remove()
        proc=self.root/'proc/123';proc.mkdir()
        (proc/'cmdline').write_text('/usr/bin/node\0'+str(self.root/'developer/apps/usr/palm/services/com.gathin.tvhome.renewal/service.js')+'\0')
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()
        self.assertIsNotNone(self.store.pending(self.profile))

    def test_empty_files_with_live_or_unreadable_processes_still_block_removal(self):
        proc=self.root/'proc'/'123';proc.mkdir(parents=True)
        for argv in ('/usr/bin/node\0/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/service.js\0',
                     '/bin/sh\0-c\0sleep 1; /usr/bin/node /media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/service.js\0',
                     '/bin/sh\0-c\0printf 1 > /media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/settings\0',
                     "/bin/sh\0-c\0/usr/bin/luna-send-pub -n 1 luna://com.local.nativehome.service/status '{}'\0",
                     '/usr/bin/node\0-e\0setInterval(function(){},1000)\0',
                     '/usr/bin/node\0--eval=setInterval(function(){},1000)\0',
                     '/usr/bin/node\0--eval\0setInterval(function(){},1000)\0',
                     '/usr/bin/node\0--max-old-space-size=64\0',
                     '/usr/bin/python3\0-cimport time; time.sleep(60)\0argument\0',
                     '/usr/bin/python3\0-icprint(1)\0argument\0', None):
            with self.subTest(argv=argv):
                if self.store.pending(self.profile):self.store.finish(self.profile)
                (self.store.device_dir(self.profile)/'clean-removal.json').unlink(missing_ok=True)
                if argv is not None:(proc/'cmdline').write_text(argv.replace('/media/developer',str(self.root/'developer')))
                elif (proc/'cmdline').exists():(proc/'cmdline').unlink()
                if argv and ('com.gathin.tvhome.renewal' in argv or 'com.local.nativehome.service' in argv):
                    with self.assertRaisesRegex(UserError, 'process did not stop'):
                        self.remove()
                else:
                    self.assertTrue(self.remove()['restart_required'])

    def test_foreign_absolute_script_does_not_force_restart_on_empty_tv(self):
        proc=self.root/'proc'/'123';proc.mkdir(parents=True)
        (proc/'cmdline').write_text('/usr/bin/node\0/usr/palm/services/org.foreign/service.js\0')
        self.assertTrue(self.remove()['verified_clean'])

    def test_relative_script_in_deleted_project_cwd_still_blocks_removal(self):
        proc=self.root/'proc'/'123';proc.mkdir(parents=True)
        (proc/'cmdline').write_text('/usr/bin/node\0service.js\0')
        (proc/'cwd').symlink_to(self.root/'developer/apps/usr/palm/services/com.gathin.tvhome.renewal')
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()

    def test_legacy_partial_install_with_idle_package_manager_needs_no_restart(self):
        (self.root/'proc').mkdir()
        self.store.begin(self.profile,'install')
        own = self.own_file('apps/usr/palm/applications/com.local.nativehome/state/settings.json')
        self.remote.boot = 'not-readable-as-a-boot-id'
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(own.exists())
        self.assertIsNone(self.store.pending(self.profile))

    def test_input_read_failure_uses_owned_delete_and_finishes_after_restart(self):
        self.remote.apps={'com.gathin.tvhome'}
        original=self.remote.luna
        def luna(uri,payload,**kwargs):
            if uri.endswith('/getAllInputStatus'):
                raise TVRejected('Unavailable',{'returnValue':False,'errorCode':-1},uri)
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse(self.remote.apps)
        self.assertIn(('com.webos.service.eim/deleteDevice',{'appId':'com.gathin.tvhome'}),self.remote.calls)
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])

    def test_partial_input_list_cannot_hide_a_surviving_home_shortcut(self):
        self.check_unconfirmed_input('partial')

    def test_deferred_input_delete_requires_readback_after_acknowledgement(self):
        self.check_unconfirmed_input('deferred')

    def test_deferred_input_delete_is_unnecessary_when_absence_is_confirmed(self):
        (self.root / 'proc').mkdir()
        original = self.remote.luna
        reads = iter(([{'id': operations.HOME}], []))
        deletes = []

        def luna(uri, payload, **kwargs):
            if uri.endswith('/getAllInputStatus'):
                return {'returnValue': True, 'devices': next(reads)}
            if uri.endswith('/deleteDevice'):
                deletes.append(payload)
                raise TVRejected('Unavailable', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(deletes, [{'appId': operations.HOME}])
        self.assertFalse(self.store.diagnostic_removal['cleanup_inputs_pending'])

    def test_removal_retains_unconfirmed_restore_input_until_absent(self):
        (self.root / 'proc').mkdir()
        original = self.remote.luna
        available = True

        def luna(uri, payload, **kwargs):
            if uri.endswith('/getAllInputStatus'):
                if available:
                    return {'returnValue': True, 'devices': [{'appId': operations.HOME}]}
                raise TVRejected('Unavailable', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        with patch.object(self.installer, 'stop_helper'):
            with self.assertRaisesRegex(UserError, 'input restoration removal is unconfirmed'):
                self.installer.restore()
        available = False
        delete = ('com.webos.service.eim/deleteDevice', {'appId': operations.HOME})
        self.assertEqual(self.remote.calls.count(delete), 1)
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'controls-unverified')
        self.assertTrue(self.store.pending(self.profile)['cleanup_inputs_pending'])
        self.assertEqual(self.remote.calls.count(delete), 1)
        self.remote.luna = original
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse((self.store.device_dir(self.profile) / 'restore-input-observed.json').exists())

    def test_removal_waits_for_live_match_before_retrying_restore_delete(self):
        (self.root / 'proc').mkdir()
        marker = self.store.device_dir(self.profile) / 'restore-input-observed.json'
        marker.write_bytes(b'true')
        original = self.remote.luna
        reads = iter(({}, {'returnValue': True, 'devices': [{'id': operations.HOME}]},
                      {'returnValue': True, 'devices': []}))
        events = []

        def luna(uri, payload, **kwargs):
            if uri.endswith('/getAllInputStatus'):
                events.append('list')
                return next(reads)
            if uri.endswith('/deleteDevice'):
                self.assertEqual(payload, {'appId': operations.HOME})
                events.append('delete')
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(events, ['list', 'list', 'delete', 'list'])
        self.assertFalse(marker.exists())

    def test_restart_does_not_forget_an_observed_input_pending_confirmation(self):
        self.remote.apps = {operations.HOME}
        original = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri.endswith('/getAllInputStatus'):
                if self.remote.apps:
                    return {'returnValue': True, 'devices': [{'id': operations.HOME}]}
                raise TVRejected('Unavailable', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        self.assertTrue(self.remove()['restart_required'])
        self.assertTrue(self.store.pending(self.profile)['cleanup_inputs_pending'])
        self.reboot()
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'controls-unverified')
        self.remote.luna = original
        self.assertTrue(self.remove()['verified_clean'])

    def test_observed_input_needs_confirmation_when_final_list_is_unavailable(self):
        self.check_unconfirmed_input('unavailable')

    def test_no_root_over_root_ssh_checks_for_a_surviving_home_shortcut(self):
        from cytv.root_runtime import FRESH_PROBE
        self.profile.update(connection='root-ssh', port=22)
        run = self.remote.run
        self.remote.run = lambda command, **kw: 'CYTV_FRESH_ROOT' if command == FRESH_PROBE else run(command, **kw)
        self.check_unconfirmed_input('present')

    def check_unconfirmed_input(self, mode):
        (self.root / 'proc').mkdir()
        original = self.remote.luna
        deletes = []

        def luna(uri, payload, **kwargs):
            if uri.endswith('/getAllInputStatus'):
                if mode == 'unavailable' and deletes:
                    raise TVRejected('Unavailable', {'returnValue': False, 'errorCode': -1}, uri)
                devices = [{'appId': operations.HOME}]
                if mode == 'partial':
                    devices.insert(0, {})
                return {'returnValue': True, 'devices': devices}
            if uri.endswith('/deleteDevice'):
                self.assertEqual(payload, {'appId': operations.HOME})
                deletes.append(payload)
                if mode == 'deferred' and len(deletes) == 1:
                    raise TVRejected('Unavailable', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'controls-unverified')
        self.assertTrue(self.store.pending(self.profile)['cleanup_inputs_pending'])
        self.assertEqual(len(deletes), 2 if mode == 'deferred' else 1)
        self.assertIn(('com.webos.applicationManager/launch', {'id': 'com.webos.app.home'}), self.remote.calls)
        self.remote.luna = original
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))

    def test_input_service_failure_defers_only_registration_and_never_claims_clean(self):
        self.remote.apps={'com.gathin.tvhome'}
        original=self.remote.luna
        def luna(uri,payload,**kwargs):
            if uri.startswith('com.webos.service.eim/'):
                raise TVRejected('Unavailable',{'returnValue':False,'errorCode':-1},uri)
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse(self.remote.apps)
        self.reboot()
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'controls-unverified')
        self.assertIsNotNone(self.store.pending(self.profile))
        self.remote.luna=original
        self.assertTrue(self.remove()['verified_clean'])

    def test_input_timeout_or_malformed_reply_does_not_block_package_cleanup(self):
        for error in (UserError('TV command ended without a confirmed result. Run cytv status.'),
                      UserError('TV operation timed out. Run cytv status before retrying.',reason_code='operation-timeout'),
                      ValueError('Invalid TV response')):
            with self.subTest(error=str(error)):
                if self.store.pending(self.profile):self.store.finish(self.profile)
                self.remote.apps={'com.gathin.tvhome'}
                original=self.remote.luna
                def luna(uri,payload,**kwargs):
                    if uri.startswith('com.webos.service.eim/'):raise error
                    return original(uri,payload,**kwargs)
                self.remote.luna=luna
                try:
                    self.assertTrue(self.remove()['restart_required'])
                    self.assertFalse(self.remote.apps)
                    self.assertTrue(self.store.pending(self.profile)['cleanup_inputs_pending'])
                finally:self.remote.luna=original

    def test_input_connection_loss_is_not_hidden_as_an_optional_service_error(self):
        self.remote.apps={'com.gathin.tvhome'}
        original=self.remote.luna
        def luna(uri,payload,**kwargs):
            if uri.endswith('/getAllInputStatus'):
                raise UserError('Lost connection',reason_code='connection-interrupted')
            return original(uri,payload,**kwargs)
        self.remote.luna=luna
        with self.assertRaises(UserError) as caught:self.remove()
        self.assertEqual(caught.exception.reason_code,'connection-interrupted')
        self.assertTrue(self.remote.apps)

    def seed_pending_restart(self):
        self.store.request_clean_removal(self.profile)
        proof = self.cleanup._device(self.installer, 'boot-create')['boot_proof']
        self.store.checkpoint(self.profile, stage='restart-required', cleanup_boot_proof=proof)

    def reboot(self):
        self.remote.boot='22222222-2222-2222-2222-222222222222'
        for p in (self.root/'volatile').glob('cytv-removal-*.boot'):p.unlink()

    def boot_marker(self):
        goal=self.store.pending(self.profile)['removal_operation']
        return self.root/'volatile'/('cytv-removal-'+goal+'.boot')

    def test_ordinary_removal_completes_without_a_usable_boot_marker_directory(self):
        self.remote.volatile_mode = 0o755
        (self.root / 'proc').mkdir()
        self.remote.apps = {'com.local.nativehome', 'com.gathin.tvhome'}
        helper_state = self.own_file('apps/usr/palm/applications/com.local.nativehome/state/ssap-key.json')
        with patch.object(self.cleanup, '_device', wraps=self.cleanup._device) as device:
            self.assertEqual(self.remove(), {'removed': True, 'verified_clean': True})
        self.assertFalse(any(call.args[1].startswith('boot-') for call in device.call_args_list))
        self.assertFalse(self.remote.apps)
        self.assertFalse(helper_state.exists())
        self.assertTrue(any(uri.endswith('/launch') and data == {'id': 'com.webos.app.home'}
                            for uri, data in self.remote.calls))

    def test_ordinary_removal_waits_for_the_helper_service_to_exit(self):
        proc = self.root / 'proc/123'
        proc.mkdir(parents=True)
        service = self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js')
        cmdline = proc / 'cmdline'
        cmdline.write_bytes(b'/usr/bin/node\0' + os.fsencode(service) + b'\0')
        self.remote.apps = {'com.local.nativehome'}
        # The first process sample sees the service, which exits before the next.
        self.remote.transform = lambda code: (
            'var fixtureFs = require("fs"), fixtureRead = fixtureFs.readFileSync; fixtureFs.readFileSync = function(p) {'
            'var value = fixtureRead.apply(this, arguments);'
            'if (p === ' + json.dumps(str(cmdline)) + ') { fixtureFs.unlinkSync(p);'
            'fixtureFs.rmdirSync(' + json.dumps(str(proc)) + '); } return value; };\n' + code)
        original_luna = self.remote.luna

        def luna(uri, payload, **kwargs):
            if uri.endswith('/dev/remove'):
                self.assertFalse(proc.exists(), 'package removal must follow process shutdown')
            return original_luna(uri, payload, **kwargs)

        self.remote.luna = luna
        self.assertEqual(self.remove(), {'removed': True, 'verified_clean': True})

    def test_restricted_tmp_completes_process_verified_removal_without_marker(self):
        self.remote.volatile_mode=0o111
        (self.root/'proc').mkdir()
        self.remote.apps=set(self.cleanup.APPS)
        self.own_file('apps/usr/palm/applications/com.local.nativehome/state/ssap-key.json')
        try:result=self.remove()
        except UserError as error:self.fail('Known Developer Mode tmp layout blocked removal: '+str(error))
        self.assertTrue(result['verified_clean'])
        self.assertFalse(self.remote.apps)
        self.assertFalse(list((self.root/'volatile').glob('cytv-removal-*')))
        self.assertEqual((self.root/'volatile').stat().st_mode&0o7777,0o111)

    def test_marker_based_retry_finishes_after_startup_recovers_without_reboot(self):
        (self.root / 'proc').mkdir()
        self.remote.apps = {'com.local.nativehome'}
        self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js')
        self.seed_pending_restart()
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['cleanup_boot_proof']['schema'], 1)
        self.remote.broken_service = False

        with patch.object(self.cleanup, '_device', wraps=self.cleanup._device) as device:
            self.assertTrue(self.remove()['verified_clean'])
        actions = [call.args[1] for call in device.call_args_list]
        self.assertIn('idle', actions[:actions.index('sweep')])
        self.assertEqual(actions[actions.index('sweep') + 1:], ['inventory', 'idle', 'inventory', 'boot-release', 'history'])
        self.assertIsNone(self.store.pending(self.profile))

    def test_restricted_tmp_rechecks_legacy_restart_request_after_startup_recovers(self):
        self.remote.volatile_mode = 0o111
        (self.root / 'proc').mkdir()
        self.remote.apps = {'com.local.nativehome', 'com.gathin.tvhome'}
        service = self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js')
        self.seed_pending_restart()
        pending = self.store.pending(self.profile)
        proc = self.root / 'proc/123'
        proc.mkdir()
        cmdline = proc / 'cmdline'
        cmdline.write_bytes(b'/usr/bin/node\0' + os.fsencode(service) + b'\0')
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()
        self.assertTrue(service.exists())
        self.assertEqual(len(self.remote.apps), 2)

        cmdline.unlink()
        proc.rmdir()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(service.exists())
        self.assertFalse(self.remote.apps)
        receipt = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(receipt['removal_operation'], pending['removal_operation'])
        self.assertIsNot(receipt.get('cleanup_boot_verified'), True)
        self.assertEqual(receipt['cleanup_boot_proof']['kernel'], self.remote.boot)

    def test_restricted_tmp_rechecks_resident_installer_after_package_manager_becomes_idle(self):
        self.remote.volatile_mode = 0o111
        (self.root / 'proc').mkdir()
        self.remote.apps = {'com.local.nativehome'}
        journal = self.own_file('.cytv-installer/operations/' + 'a' * 32 + '/journal.json')
        original_luna = self.remote.luna
        busy = True

        def luna(uri, payload, **kwargs):
            if uri == 'com.webos.appInstallService/status' and busy:
                return {'returnValue': True, 'status': {'apps': ['com.local.nativehome']}}
            return original_luna(uri, payload, **kwargs)

        self.remote.luna = luna
        self.seed_pending_restart()
        with patch.object(self.cleanup, 'monotonic', side_effect=(0, 20)), self.assertRaises(UserError) as failure:
            self.remove()
        self.assertEqual(failure.exception.reason_code, 'original-writer-active')
        self.assertEqual(self.store.pending(self.profile)['stage'], 'requested')
        self.assertTrue(journal.exists())
        self.assertEqual(self.remote.apps, {'com.local.nativehome'})

        busy = False
        proc = self.root / 'proc/123'
        proc.mkdir()
        (proc / 'cmdline').write_bytes(b'/usr/bin/node\0' + os.fsencode(journal.with_name('observer.js')) + b'\0')
        with self.assertRaisesRegex(UserError, 'original TV operation is still running'):
            self.remove()
        self.assertTrue(journal.exists())
        self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))
        shutil.rmtree(proc)

        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(journal.exists())
        self.assertFalse(self.remote.apps)
        receipt = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertIsNot(receipt.get('cleanup_boot_verified'), True)
        self.assertEqual(receipt['cleanup_boot_proof']['kernel'], self.remote.boot)

    def test_denied_optional_monitor_and_unreadable_history_allow_vendor_removal(self):
        self.remote.volatile_mode = 0o111
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        self.store.begin(self.profile, 'install',
                         recovery_protocol='no-root-original-stream-v1', observer_operation='a' * 32)
        journal = self.own_file('.cytv-installer/operations/' + 'a' * 32 + '/journal.json')
        journal.parent.chmod(0o000)
        self.addCleanup(lambda: journal.parent.chmod(0o700) if journal.parent.exists() else None)
        original = self.remote.luna

        def denied(uri, payload, **kwargs):
            if uri.endswith('/status'):
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = denied
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])
        self.assertIsNone(self.store.pending(self.profile))

    def test_malformed_optional_monitor_allows_first_supported_vendor_remove(self):
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        self.own_file('.cytv-installer/operations/' + 'a' * 32 + '/journal.json')
        original = self.remote.luna
        interrupted = True

        def luna(uri, payload, **kwargs):
            if uri.endswith('/status'):
                if interrupted:
                    raise UserError('Connection interrupted', reason_code='connection-interrupted')
                return {'returnValue': True, 'status': {}}
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        with self.assertRaises(UserError) as disconnected:
            self.remove()
        self.assertEqual(disconnected.exception.reason_code, 'connection-interrupted')
        self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))
        interrupted = False
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])
        self.assertIsNone(self.store.pending(self.profile))

    def test_foreign_active_reservation_arriving_at_stop_preserves_controls(self):
        (self.root / 'proc').mkdir()
        self.remote.apps.add('com.local.nativehome')
        owner = self.root / 'developer/.cytv-installer/active/owner-foreign.json'
        original = self.remote.run

        def run(command, data=None, **options):
            if data and json.loads(json.JSONDecoder().raw_decode(data.decode()[len('process.argv.push('):])[0])['action'] == 'stop' and not appeared:
                appeared.append(True)
                owner.parent.mkdir(parents=True)
                owner.write_text('foreign')
            return original(command, data, **options)

        appeared = []
        self.remote.run = run
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(owner.read_text(), 'foreign')
        self.assertFalse(any(uri.endswith(('/deleteDevice', '/launch', '/dev/remove')) for uri, _ in self.remote.calls))
        owner.unlink()
        self.assertTrue(self.remove()['verified_clean'])

    def test_restricted_tmp_keeps_unresolved_install_when_package_status_is_denied(self):
        from cytv.desktop import DesktopConsole
        from cytv.diagnostics import create_report
        from cytv.recovery import recover

        self.remote.volatile_mode = 0o111
        (self.root / 'proc').mkdir()
        self.store.begin(self.profile, 'install', stage='submitted')
        luna = self.remote.luna

        def denied(uri, payload, **kwargs):
            if uri == 'com.webos.appInstallService/status':
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            return luna(uri, payload, **kwargs)

        self.remote.luna = denied
        self.remote.cut_boot_create = True
        with self.assertRaises(UserError):
            self.remove()
        self.assertIsNone(self.store.pending(self.profile).get('cleanup_boot_proof'))
        self.assertTrue(self.remove()['restart_required'])
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['cleanup_boot_proof'], {'schema': 2, 'kind': 'kernel-only',
            'goal': pending['removal_operation'], 'kernel': self.remote.boot})
        self.installer.tv_info = {}
        events = []
        write = DesktopConsole(lambda kind, value: events.append((kind, value)))
        with patch.object(self.cleanup, '_device', wraps=self.cleanup._device) as device:
            for _ in range(2):
                with self.assertRaises(UserError) as unconfirmed:
                    recover(self.installer, lambda prompt: 'y', write)
                self.assertEqual(unconfirmed.exception.reason_code, 'restart-unverified')
                plan = [value for kind, value in events if kind == 'recovery-plan'][-1]
                self.assertFalse(plan['restart_required'])
                self.assertFalse(plan['verified_clean'])
                self.assertIn('The TV restart could not be verified.', plan['next_step'])
                current = self.store.pending(self.profile)
                self.assertEqual(current['cleanup_boot_proof'], pending['cleanup_boot_proof'])
                self.assertEqual(current['removal_operation'], pending['removal_operation'])
        boot_actions = [call.args[1] for call in device.call_args_list if call.args[1].startswith('boot-')]
        self.assertEqual(boot_actions, ['boot-probe', 'boot-probe'])
        report = json.loads(create_report(self.store, 'status', self.profile, 'status', None).read_text())
        self.assertEqual(report['removal']['restart_triggers'], ['prior-operation-unresolved'])
        self.reboot()
        recover(self.installer, lambda prompt: 'y', write)
        plan = [value for kind, value in events if kind == 'recovery-plan'][-1]
        self.assertTrue(plan['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))

    def seed_unresolved_install_with_uptime(self):
        self.remote.volatile_mode = 0o111
        (self.root / 'proc').mkdir()
        uptime = self.root / 'proc/uptime'
        uptime.write_text('257.20 0.00\n')
        self.store.begin(self.profile, 'install', stage='submitted')
        luna = self.remote.luna

        def denied(uri, payload, **kwargs):
            if uri == 'com.webos.appInstallService/status':
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            return luna(uri, payload, **kwargs)

        self.remote.luna = denied
        self.assertTrue(self.remove()['restart_required'])
        return uptime

    def test_unresolved_install_accepts_lower_uptime_with_the_same_kernel_id(self):
        uptime = self.seed_unresolved_install_with_uptime()
        pending = self.store.pending(self.profile)
        boot = self.remote.boot
        for observation in ('257.20 0.00\n', '290.12 0.00\n', 'invalid'):
            with self.subTest(observation=observation):
                uptime.write_text(observation)
                with self.assertRaises(UserError) as error:
                    self.remove()
                self.assertEqual(error.exception.reason_code, 'restart-unverified')
                self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], pending['cleanup_boot_proof'])
        uptime.write_text('85.60 0.00\n')
        offsets = self.root / 'proc/timens_offsets'
        offsets.write_text('monotonic 0 0\nboottime -150 0\n')
        with self.assertRaises(UserError) as error:
            self.remove()
        self.assertEqual(error.exception.reason_code, 'restart-unverified')
        offsets.write_text('monotonic 0 0\nboottime 0 0\n')

        device = self.cleanup._device
        def interrupted_cleanup(installer, action, *args, **kwargs):
            if action == 'stop':
                # The TV uptime can surpass the baseline before the installer
                # reconnects after an interruption in the remaining cleanup.
                uptime.write_text('300.00 0.00\n')
                raise UserError('Simulated interruption after restart verification')
            return device(installer, action, *args, **kwargs)

        with patch.object(self.cleanup, '_device', side_effect=interrupted_cleanup):
            with self.assertRaisesRegex(UserError, 'Simulated interruption'):
                self.remove()
        saved = self.store.pending(self.profile)
        self.assertTrue(saved['cleanup_boot_uptime_reset'])
        self.assertIsNot(saved.get('cleanup_boot_verified'), True)
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.remote.boot, boot)
        self.assertIsNone(self.store.pending(self.profile))
        receipt = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(receipt['removal_operation'], pending['removal_operation'])
        evidence = receipt['cleanup_restart_evidence']
        self.assertTrue(evidence['uptime_reset'])
        self.assertFalse(evidence['kernel_changed'])

    def test_lower_uptime_does_not_replace_pre_package_process_checks(self):
        uptime = self.seed_unresolved_install_with_uptime()
        uptime.write_text('85.60 0.00\n')
        self.remote.apps = {self.cleanup.APPS[0]}
        self.remote.os_cleanup = True
        device = self.cleanup._device
        stopped = False

        def missing_processes(installer, action, *args, **kwargs):
            nonlocal stopped
            result = device(installer, action, *args, **kwargs)
            if action == 'stop':
                stopped = True
            if stopped and action == 'idle':
                return dict(result, idle=False, proc_enumerated=False, active_project_running=False)
            return result

        with patch.object(self.cleanup, '_device', side_effect=missing_processes):
            self.assertTrue(self.remove()['restart_required'])
        self.assertTrue(stopped)
        self.assertFalse(self.vendor_removals())
        self.assertEqual(self.remote.apps, {self.cleanup.APPS[0]})
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['process-idle-unverified'])
        uptime.write_text('290.12 0.00\n')
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(len(self.vendor_removals()), 1)

    def test_existing_kernel_only_receipt_captures_first_uptime_for_a_future_restart(self):
        uptime = self.seed_unresolved_install_with_uptime()
        pending = self.store.pending(self.profile)
        self.store.checkpoint(self.profile, cleanup_boot_proof={
            'schema': 2, 'kind': 'kernel-only', 'goal': pending['removal_operation'], 'kernel': self.remote.boot,
        })
        uptime.write_text('85.60 0.00\n')
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['removal_operation'], pending['removal_operation'])
        with self.assertRaises(UserError) as error:
            self.remove()
        self.assertEqual(error.exception.reason_code, 'restart-unverified')
        uptime.write_text('69.88 0.00\n')
        self.assertTrue(self.remove()['verified_clean'])

    def test_kernel_only_proof_never_uses_marker_absence_or_retires_same_boot(self):
        self.remote.volatile_mode=0o111
        self.store.request_clean_removal(self.profile)
        try:proof=self.cleanup._device(self.installer,'boot-create')['boot_proof']
        except UserError as error:self.fail('Could not capture kernel-only baseline: '+str(error))
        self.remote.volatile_mode=0o1777
        self.assertFalse(self.cleanup._device(self.installer,'boot-probe',proof=proof)['boot_restarted'])
        with self.assertRaises(UserError):self.cleanup._device(self.installer,'boot-retire',proof=proof)
        self.cleanup._device(self.installer,'boot-release',proof=proof)
        self.assertFalse(self.cleanup._device(self.installer,'boot-probe',proof=proof)['boot_restarted'])
        for bad in (dict(proof,goal='a'*32),dict(proof,kind='marker'),dict(proof,schema=True),dict(proof,extra=True)):
            with self.subTest(proof=bad),self.assertRaises(UserError):
                self.cleanup._device(self.installer,'boot-probe',proof=bad)

    def test_root_ssh_nonsticky_tmp_requires_a_changed_kernel_boot_id(self):
        self.profile.update(connection='root-ssh', port=22)
        self.remote.volatile_mode = 0o777
        self.store.request_clean_removal(self.profile)
        proof = self.cleanup._device(self.installer, 'boot-create')['boot_proof']
        self.assertEqual(proof['kind'], 'kernel-only')
        self.assertFalse(self.cleanup._device(self.installer, 'boot-probe', proof=proof)['boot_restarted'])
        with self.assertRaises(UserError):
            self.cleanup._device(self.installer, 'boot-retire', proof=proof)
        self.remote.boot = '22222222-2222-2222-2222-222222222222'
        self.assertTrue(self.cleanup._device(self.installer, 'boot-retire', proof=proof)['boot_restarted'])
        self.assertFalse(list((self.root / 'volatile').iterdir()))

    def test_root_ssh_recovers_legacy_marker_after_factory_tmp_mode_changes(self):
        from cytv.root_runtime import FRESH_PROBE

        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        state = self.own_file('apps/usr/palm/applications/' + app + '/state/apps.json', '[]').parent
        self.store.request_clean_removal(self.profile)
        marker = self.boot_marker()
        owners = {directory: (0, 0) for directory in (self.root, *self.root.parents)}
        owners[marker] = (0, 0)
        owners[state.parents[2]] = (4242, 4242)
        self.model_owners(owners)
        self.remote.apps.add(app)
        self.remote.os_cleanup = True
        run = self.remote.run
        self.remote.run = lambda command, **kw: 'CYTV_FRESH_ROOT' if command == FRESH_PROBE else run(command, **kw)

        self.assertTrue(self.remove()['restart_required'])
        proof = self.store.pending(self.profile)['cleanup_boot_proof']
        self.assertEqual(proof['schema'], 1)
        self.assertTrue(marker.exists())
        self.remote.volatile_mode = 0o777
        marker.unlink()
        self.assertFalse(self.cleanup._device(self.installer, 'boot-release', proof=proof)['boot_restarted'])
        with self.assertRaises(UserError):
            self.cleanup._device(self.installer, 'boot-retire', proof=proof)
        with self.assertRaises(UserError) as same_boot:
            self.remove()
        self.assertEqual(same_boot.exception.reason_code, 'restart-unverified')
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], proof)
        self.assertFalse(self.vendor_removals())

        self.reboot()
        foreign = self.root / 'foreign'
        foreign.write_text('keep')
        marker.symlink_to(foreign)
        for action in ('boot-probe', 'boot-retire', 'boot-release'):
            with self.subTest(action=action), self.assertRaises(UserError):
                self.cleanup._device(self.installer, action, proof=proof)
        self.assertTrue(marker.is_symlink())
        self.assertEqual(foreign.read_text(), 'keep')
        self.assertFalse(self.vendor_removals())
        marker.unlink()

        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(self.vendor_removals(), [app])
        self.assertEqual(marker.parent.stat().st_mode & 0o7777, 0o777)

    def test_captured_marker_proof_cannot_switch_to_kernel_only_when_tmp_changes(self):
        self.store.request_clean_removal(self.profile)
        proof=self.cleanup._device(self.installer,'boot-create')['boot_proof']
        self.remote.volatile_mode=0o111
        self.remote.boot='22222222-2222-2222-2222-222222222222'
        with self.assertRaises(UserError):self.cleanup._device(self.installer,'boot-probe',proof=proof)
        self.assertTrue(self.boot_marker().exists())

    def test_boot_root_refusal_exports_safe_context_before_package_removal(self):
        from cytv import diagnostics
        self.remote.volatile_mode=0o755
        self.remote.apps={'com.local.nativehome'}
        process = self.root / 'proc/123'
        process.mkdir(parents=True)
        (process / 'cmdline').write_bytes(b'/usr/bin/node\0-e\0')
        self.own_file('.cytv-installer/operations/' + 'a' * 32 + '/journal.json')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, cleanup_boot_proof=None)
        with self.assertRaises(RuntimeError) as caught:self.remove()
        self.assertIsInstance(caught.exception,UserError,'cleanup failure lost its safe diagnostic envelope')
        detail=caught.exception.no_root_cleanup
        self.assertEqual(detail['action'],'boot-create')
        self.assertEqual(detail['step'],'boot-root')
        self.assertEqual(detail['reason'],'unsafe-path')
        self.assertEqual(detail['directory_mode'],'0755')
        self.assertEqual(detail['directory_owner'],'root')
        self.assertEqual(detail['directory_type'],'directory')
        self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))
        self.assertEqual(self.store.pending(self.profile)['stage'],'restart-required')
        report=json.loads(diagnostics.create_report(self.store,'uninstall',self.profile,'uninstall',caught.exception).read_text())
        self.assertEqual(report['no_root_cleanup'],detail)
        self.assertEqual(report['first_failure']['no_root_cleanup'],detail)
        self.assertNotIn(str(self.root),json.dumps(report))
        self.assertNotIn(self.remote.boot,json.dumps(report))

    def test_boot_root_symlink_is_reported_and_never_followed_for_cleanup(self):
        destination=self.root/'foreign';destination.mkdir()
        evidence=destination/'keep';evidence.write_text('preserve')
        (self.root/'volatile').symlink_to(destination,target_is_directory=True)
        self.store.begin(self.profile, 'install', stage='submitted')
        with self.assertRaises(UserError) as caught:self.remove()
        self.assertEqual(caught.exception.no_root_cleanup['step'],'boot-root')
        self.assertEqual(caught.exception.no_root_cleanup['directory_type'],'symlink')
        self.assertEqual(evidence.read_text(),'preserve')
        self.assertFalse(list(destination.glob('cytv-removal-*')))

    def test_boot_storage_failure_preserves_existing_space_guidance(self):
        self.store.begin(self.profile, 'install', stage='submitted')
        self.remote.transform=lambda code:code.replace('fs.fsyncSync(out);',
            "var injected=Error('No space left on device: PRIVATE-PATH');injected.code='ENOSPC';injected.syscall='fsync';throw injected;")
        with self.assertRaises(UserError) as caught:self.remove()
        self.assertEqual(caught.exception.reason_code,'tv-storage-full')
        self.assertEqual(caught.exception.no_root_cleanup['exception_code'],'ENOSPC')
        self.assertNotIn('PRIVATE',str(caught.exception))

    def test_boot_error_envelope_cannot_be_accepted_as_a_success_reply(self):
        from unittest.mock import patch
        for detail in (None,{'step':'PRIVATE-PATH','exception_code':'PRIVATE-TOKEN'}):
            reply={'schema':1,'present':[],'blocked':[],'root_present':[],
                   'boot_proof':{'schema':1},'boot_restarted':True,'cleanup_error':detail}
            with self.subTest(detail=detail),patch.object(self.remote,'run',return_value=json.dumps(reply)):
                with self.assertRaises(UserError) as caught:
                    self.cleanup._device(self.installer,'boot-create')
                self.assertEqual(caught.exception.no_root_cleanup['action'],'boot-create')
                self.assertNotIn('PRIVATE',json.dumps(caught.exception.no_root_cleanup))

    def test_boot_transport_failure_retains_typed_error_and_action(self):
        from cytv.errors import TVCommandError
        from unittest.mock import patch
        error=TVCommandError(1)
        with patch.object(self.remote,'run',side_effect=error):
            with self.assertRaises(TVCommandError) as caught:
                self.cleanup._device(self.installer,'boot-create')
        self.assertIs(caught.exception,error)
        self.assertEqual(error.no_root_cleanup['action'],'boot-create')
        self.assertEqual(error.no_root_cleanup['failure'],'command-failed')
        self.assertEqual(error.exit_status,1)

    def test_boot_fsync_failure_keeps_fixed_error_and_retryable_marker(self):
        from cytv import diagnostics
        self.remote.transform=lambda code:code.replace('fs.fsyncSync(out);',
            "var injected=Error('PRIVATE-TOKEN-PATH');injected.code='EINVAL';injected.syscall='fsync';injected.path='PRIVATE-PATH';throw injected;")
        with self.assertRaises(RuntimeError) as caught:self.remove()
        self.assertIsInstance(caught.exception,UserError,'cleanup failure lost its safe diagnostic envelope')
        detail=caught.exception.no_root_cleanup
        self.assertEqual(detail['step'],'boot-create')
        self.assertEqual(detail['exception_code'],'EINVAL')
        self.assertEqual(detail['filesystem_operation'],'fsync')
        self.assertEqual(detail['reason'],'unknown')
        self.assertTrue(self.boot_marker().exists())
        self.assertIsNone(self.store.pending(self.profile).get('cleanup_boot_proof'))
        report=diagnostics.create_report(self.store,'uninstall',self.profile,'uninstall',caught.exception).read_text()
        self.assertNotIn('PRIVATE',report)
        self.remote.transform=lambda code:code
        self.assertTrue(self.remove()['restart_required'])

    def test_unchanged_kernel_with_cleared_volatile_marker_finishes(self):
        first=self.remove();self.assertTrue(first['restart_required'])
        marker=self.boot_marker();self.assertTrue(marker.exists())
        proof=self.store.pending(self.profile)['cleanup_boot_proof']
        self.assertEqual(proof['kernel'],self.remote.boot)
        with self.assertRaises(UserError) as same_boot:
            self.remove()
        self.assertEqual(same_boot.exception.reason_code, 'restart-unverified')
        self.assertTrue(marker.exists())
        marker.unlink()  # Model the measured C3 volatile reset, kernel UUID reused.
        self.assertTrue(self.remove()['verified_clean'])
        (self.root/'proc').mkdir(exist_ok=True)  # Current idle proof for a new explicit goal.
        self.assertTrue(self.remove()['verified_clean']);self.assertFalse(marker.exists())

    def test_legacy_observer_prepare_failure_uses_confirmed_removal_and_keeps_capsule(self):
        from cytv import recovery, no_root_observer
        from cytv.desktop import DesktopConsole
        operation='a'*32
        self.store.begin(self.profile,'install',recovery_protocol=no_root_observer.PROTOCOL,
                         observer_operation=operation,expected={},versions={})
        digest=self.store.save_capsule(self.profile,operation,{'source':'legacy-source','plan':{}})
        self.store.checkpoint(self.profile,capsule_sha256=digest)
        directory=self.store.device_dir(self.profile)
        original=(directory/'operation.json').read_bytes()
        capsule=(directory/('capsule-'+operation+'.json')).read_bytes()
        self.installer.tv_info={}
        events=[];write=DesktopConsole(lambda kind,value:events.append((kind,value)))
        answers=iter(['y','n'])
        recovery.recover(self.installer,lambda _:next(answers),write)
        self.assertEqual((directory/'operation.json').read_bytes(),original)
        self.assertEqual(self.remote.commands,[])  # No retained source execution.
        from cytv import diagnostics
        diagnostics.create_report(self.store,'recovery',self.profile,'recovery',None)
        self.assertEqual(self.remote.commands,[])  # Report export is local too.
        answers=iter(['y','y'])
        recovery.recover(self.installer,lambda _:next(answers),write)
        pending=self.store.pending(self.profile)
        self.assertEqual(pending['recovery_protocol'],'clean-removal-v1')
        self.assertEqual((directory/pending['original_receipt']).read_bytes(),original)
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((directory/('capsule-'+operation+'.json')).read_bytes(),capsule)
        self.assertFalse(any(uri.endswith(('/dev/install','/dev/remove')) for uri,_ in self.remote.calls))

    def test_new_private_observer_is_included_in_explicit_removal(self):
        private=self.root/'volatile/.cytv-installer/operations'/('a'*32)
        private.mkdir(parents=True);(private/'prepared.json').write_text('owned evidence')
        self.assertTrue(self.remove()['restart_required'])
        self.assertTrue(private.exists())  # A full boot fences the old worker first.
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(private.exists())

    def test_root_transport_project_staging_is_removed_after_restart(self):
        # Substitute only the unavailable host root UID branch; fixed project
        # directory, restart fence and real file sweep remain production code.
        original=self.remote.transform
        self.remote.transform=lambda code:original(code).replace('if(uid===0)installerRoots.push',
            'if(uid==='+str(os.getuid())+')installerRoots.push')
        private=self.root/'varlib/clean-your-tv-installer'
        private.mkdir(mode=0o755)
        artifact=private/('cytv-'+'a'*32)/'launcher.ipk';artifact.parent.mkdir();artifact.write_bytes(b'private project staging')
        operation=self.root/'volatile/.cytv-installer-root/operations'/('a'*32)
        operation.mkdir(parents=True)
        (operation/'prepared.json').write_text('retained original observer')
        self.assertTrue(self.remove()['restart_required'])
        self.assertTrue(artifact.exists())
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(private.exists())

    @unittest.skipIf(getattr(os,'getuid',lambda:0)()==0,'Requires an unprivileged Developer Mode user')
    def test_jail_private_observer_is_preserved_until_restart_then_removed(self):
        private=self.root/'jail-private';private.mkdir(mode=0o700)
        operation=private/'operations'/('a'*32);operation.mkdir(parents=True)
        evidence=operation/'prepared.json';evidence.write_text('original evidence')
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(evidence.read_text(),'original evidence')
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(private.exists())

    @unittest.skipIf(getattr(os,'getuid',lambda:0)()==0,'Requires an unprivileged Developer Mode user')
    def test_unsafe_jail_private_leaf_is_never_deleted_or_repaired(self):
        private=self.root/'jail-private';private.mkdir(mode=0o755)
        evidence=private/'foreign';evidence.write_text('keep')
        (self.root / 'proc').mkdir()
        self.assertTrue(self.remove()['temporary_files_retained'])
        self.assertEqual(evidence.read_text(),'keep')
        self.assertEqual(private.stat().st_mode&0o777,0o755)

    def test_changed_kernel_retires_valid_marker_only_after_boot_proof(self):
        self.remove();marker=self.boot_marker();proof=self.store.pending(self.profile)['cleanup_boot_proof']
        with self.assertRaises((RuntimeError,UserError)):
            self.cleanup._device(self.installer,'boot-retire',proof=proof)
        self.assertTrue(marker.exists())
        self.remote.boot='22222222-2222-2222-2222-222222222222'
        self.assertTrue(self.remove()['verified_clean']);self.assertFalse(marker.exists())

    def test_lost_marker_create_response_reuses_same_goal_before_effects(self):
        self.store.begin(self.profile, 'install', stage='submitted')
        self.remote.cut_boot_create=True
        with self.assertRaisesRegex(UserError,'interrupted'):self.remove()
        marker=self.boot_marker();before=marker.stat()
        self.assertIsNone(self.store.pending(self.profile).get('cleanup_boot_proof'))
        self.assertFalse(any(uri.endswith('/disable') or uri.endswith('/dev/remove') for uri,_ in self.remote.calls))
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual((before.st_dev,before.st_ino),(marker.stat().st_dev,marker.stat().st_ino))
        marker.unlink();self.assertTrue(self.remove()['verified_clean'])

    def test_missing_legacy_baseline_seeds_marker_instead_of_proving_restart(self):
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile,cleanup_boot_id='00000000-0000-0000-0000-000000000000',stage='restart-required')
        self.assertTrue(self.remove()['restart_required']);self.assertTrue(self.boot_marker().exists())
        self.boot_marker().unlink();self.assertTrue(self.remove()['verified_clean'])

    def test_cleanup_failed_generation_publication_invalidates_baseline_and_stops(self):
        for existing in (False,True):
            with self.subTest(existing=existing):
                marker=self.own_file('apps/usr/palm/applications/com.local.nativehome/state/blocked','stopped')
                generation=marker.parent/'stop-generation'
                if existing:generation.write_text('I'+'a'*32);generation.chmod(0o664)
                elif generation.exists():generation.unlink()
                self.remote.transform=lambda code:code.replace("var token = 'S' + crypto.randomBytes(16)", "var token = 'S' + (function(){throw Error('entropy unavailable');})()")
                result=self.cleanup._device(self.installer,'stop')
                self.assertTrue(result['blocked'])
                self.assertEqual(generation.read_bytes(),b'')
                self.assertEqual(marker.read_text(),'stopped')
                self.assertEqual(json.loads((marker.parent/'control.json').read_text()),{'cmd':'stop'})

    def test_marker_tampering_never_proves_restart_or_removes_foreign_data(self):
        for kind in ('contents','mode','hardlink','symlink','replacement'):
            with self.subTest(kind=kind):
                self.store=Store(self.root/('host-'+kind));self.installer.store=self.store
                self.remove();marker=self.boot_marker();original=marker.read_bytes()
                foreign=self.root/('foreign-'+kind);foreign.write_text('preserve')
                if kind=='contents':marker.write_text('changed')
                elif kind=='mode':marker.chmod(0o644)
                elif kind=='hardlink':os.link(marker,self.root/'extra-link')
                elif kind=='symlink':marker.unlink();marker.symlink_to(foreign)
                else:
                    old=marker.with_suffix('.old');marker.rename(old);marker.write_bytes(original);marker.chmod(0o600)
                start=len(self.remote.calls)
                with self.assertRaises((RuntimeError,UserError)):self.remove()
                self.assertFalse(any(uri.endswith('/disable') or uri.endswith('/dev/remove') for uri,_ in self.remote.calls[start:]))
                self.assertEqual(foreign.read_text(),'preserve')


    def test_readonly_inventory_and_unseeded_probe_never_create_a_marker(self):
        self.store.request_clean_removal(self.profile)
        self.cleanup._device(self.installer,'inventory')
        marker=self.boot_marker();self.assertFalse(marker.exists())
        with self.assertRaises((RuntimeError,UserError)):
            self.cleanup._device(self.installer,'boot-probe')
        self.assertFalse(marker.exists())
        marker.write_text('foreign existing file');marker.chmod(0o600)
        with self.assertRaises((RuntimeError,UserError)):self.remove()
        self.assertEqual(marker.read_text(),'foreign existing file')

    def test_forged_or_mixed_kernel_proof_cannot_retire_same_boot_marker(self):
        self.remove();marker=self.boot_marker();proof=self.store.pending(self.profile)['cleanup_boot_proof']
        for value in (self.remote.boot,dict(proof,kernel='22222222-2222-2222-2222-222222222222'),dict(proof,goal='a'*32)):
            with self.subTest(proof=value):
                with self.assertRaises((RuntimeError,UserError)):
                    self.cleanup._device(self.installer,'boot-retire',proof=value)
                self.assertTrue(marker.exists())

    def test_all_cleanup_actions_use_small_ssh_command_and_real_node_stdin(self):
        self.remote.command_limit=8192
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile,cleanup_staging_ids=[format(n,'032x') for n in range(128)])
        self.cleanup._device(self.installer,'inventory')
        self.assertTrue(self.remove()['restart_required'])
        self.reboot();self.assertTrue(self.remove()['verified_clean'])
        self.assertTrue(self.remote.commands)
        self.assertEqual(set(self.remote.commands),{'/usr/bin/node'})

    def model_owners(self, owners, root_state=None):
        # Keep actual POSIX modes/inodes and Node filesystem operations; adapt
        # only ownership that an unprivileged host cannot reproduce with chown.
        prefix=('var reportedOwners='+json.dumps({str(p):ids for p,ids in owners.items()})+';'
                'var rootState='+json.dumps(str(root_state) if root_state else None)+';'
                'function modeledOwner(p,s){return reportedOwners[p]||'
                '(s.isFile()&&rootState&&path.dirname(p||"")===rootState?[0,5000]:null);}'
                'var actualLstat=fs.lstatSync;fs.lstatSync=function(p){var s=actualLstat(p),owner=modeledOwner(path.resolve(p),s);'
                'if(owner){s.uid=owner[0];s.gid=owner[1];}return s;};'
                # Model the packaged owner and group on both the path and
                # pinned FD. Actual permissions, inode and writes stay POSIX.
                'var groups=process.getgroups;process.getgroups=function(){return groups.call(process).concat([5000]);};'
                'var openedPaths={},ownersByInode={},actualOpen=fs.openSync,actualClose=fs.closeSync,actualFstat=fs.fstatSync;'
                'fs.openSync=function(p){var fd=actualOpen.apply(fs,arguments);openedPaths[fd]=path.resolve(p);return fd;};'
                'fs.closeSync=function(fd){delete openedPaths[fd];return actualClose.apply(fs,arguments);};'
                'var actualFchown=fs.fchownSync;fs.fchownSync=function(fd,uid,gid){'
                'if(gid!==5000)return actualFchown.apply(fs,arguments);var s=actualFstat(fd);ownersByInode[s.ino]=gid;};'
                'fs.fstatSync=function(fd){var s=actualFstat(fd),owner=modeledOwner(openedPaths[fd],s);'
                'if(owner){s.uid=owner[0];s.gid=owner[1];}if(ownersByInode[s.ino])s.gid=ownersByInode[s.ino];return s;};'
                'var modelledLstat=fs.lstatSync;fs.lstatSync=function(p){var s=modelledLstat(p);'
                'if(ownersByInode[s.ino])s.gid=ownersByInode[s.ino];return s;};')
        self.remote.transform=lambda code:code.replace('var base=',prefix+'var base=')

    def test_reported_sdk_shared_ancestry_allows_inventory_stop_and_clean_retry(self):
        developer=self.root/'developer';base=developer/'apps/usr/palm'
        parents=[developer,developer/'apps',developer/'apps/usr',base,
                 base/'applications',base/'packages',base/'services',developer/'temp']
        owners={p:(0,0) for p in parents}
        owners.update({p:(4242,20) for p in parents[1:-1]})
        for app,service in [('com.local.nativehome','com.local.nativehome.service'),('com.gathin.tvhome','com.gathin.tvhome.renewal')]:
            for directory in (base/'applications'/app,base/'services'/service):
                directory.mkdir(parents=True,exist_ok=True);directory.chmod(0o777);owners[directory]=(0,0)
                state=directory/'state';state.mkdir();state.chmod(0o777);owners[state]=(5999,5000)
                (state/'private.json').write_text('remove own fixture data')
            (base/'services'/service/'service.js').write_text('published fixture source')
        foreign=self.own_file('apps/usr/palm/services/org.foreign/keep.json','preserve')
        stage=developer/'temp'/('cytv-'+'a'*32);stage.mkdir(parents=True)
        (stage/'helper.ipk').write_bytes(package.ipk('com.local.nativehome','0.7.4',{},architecture='arm'))
        for directory in parents:directory.mkdir(parents=True,exist_ok=True);directory.chmod(0o777)
        self.model_owners(owners)
        inventory=self.cleanup._device(self.installer,'inventory')
        self.assertEqual(inventory['blocked'],[])
        self.assertEqual(set(inventory['startup_services']),{'com.local.nativehome.service','com.gathin.tvhome.renewal'})
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse((base/'applications/com.local.nativehome').exists())
        self.assertFalse(stage.exists())
        self.reboot();self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(foreign.read_text(),'preserve')

    def test_root_ssh_resumes_legacy_removal_through_vendor_owned_sdk_tree(self):
        from cytv.root_runtime import FRESH_PROBE

        run = self.remote.run

        def root_ssh_run(command, **kwargs):
            if command == FRESH_PROBE:
                return 'CYTV_FRESH_ROOT'
            return run(command, **kwargs)

        self.remote.run = root_ssh_run
        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        self.store.begin(self.profile, 'install', stage='pending')
        self.remote.volatile_mode = 0o777
        developer = self.root / 'developer'
        base = developer / 'apps/usr/palm'
        containers = [developer, developer / 'apps', base.parent, base,
                      base / 'applications', base / 'services', base / 'packages']
        for directory in containers:
            directory.mkdir(exist_ok=True)
            directory.chmod(0o777)
        owners = {directory: (1001, 1001) for directory in containers[2:]}
        owners.update({directory: (0, 0) for directory in containers[:2]})
        owned = []
        for app, service in [('com.local.nativehome', 'com.local.nativehome.service'),
                             ('com.gathin.tvhome', 'com.gathin.tvhome.renewal')]:
            self.remote.apps.add(app)
            for kind, name, leaf in [('applications', app, 'appinfo.json'),
                                     ('services', service, 'service.js'),
                                     ('packages', app, 'packageinfo.json')]:
                metadata = {'id': app, 'app': app, 'services': [service]} if kind == 'packages' else {'id': app}
                file = self.own_file(f'apps/usr/palm/{kind}/{name}/{leaf}', json.dumps(metadata))
                if kind == 'services':
                    file = file.parent / 'services.json'
                    file.write_text(json.dumps({'id': service}))
                owners[file] = (0, 0)
                owned.append(file.parent)
                owners[file.parent] = (0, 0)
        state = self.own_file('apps/usr/palm/applications/com.local.nativehome/state/apps.json', '[]').parent
        state.chmod(0o770)
        owners[state] = (5999, 5000)
        luna = self.remote.luna

        def verify_stop_before_removal(uri, payload, **kwargs):
            if uri.endswith('/dev/remove'):
                self.assertEqual(json.loads((state / 'control.json').read_text()), {'cmd': 'stop'})
                self.assertTrue((state / 'blocked').is_file())
            return luna(uri, payload, **kwargs)

        self.remote.luna = verify_stop_before_removal
        foreign = self.own_file('apps/usr/palm/services/org.foreign/keep.json', 'preserve')
        # The host's private temporary ancestors stand in for /media and /.
        owners.update({directory: (0, 0) for directory in (self.root, *self.root.parents)})
        self.model_owners(owners, root_state=state)
        self.store.request_clean_removal(self.profile)

        self.assertTrue(self.remove()['restart_required'])
        self.reboot()
        (self.root / 'proc').mkdir()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertCountEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')],
                              ['com.local.nativehome', 'com.gathin.tvhome'])
        self.assertTrue(all(not directory.exists() for directory in owned))
        self.assertTrue(all(directory.stat().st_mode & 0o777 == 0o777 for directory in containers))
        self.assertEqual(foreign.read_text(), 'preserve')

    def test_root_ssh_catalog_removal_handles_vendor_layout_without_local_access(self):
        from cytv.root_runtime import FRESH_PROBE

        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        app = 'com.gathin.tvhome'
        (self.root / 'proc').mkdir()
        primary = self.own_file('apps/usr/palm/services/com.gathin.tvhome.renewal/service.js')
        alternate = self.own_file('vendor-store/slot-2/' + app + '/appinfo.json', json.dumps({'id': app}))
        self.model_owners({primary.parents[2]: (4242, 4242)})
        self.remote.apps.add(app)
        run = self.remote.run
        self.remote.run = lambda command, **kw: 'CYTV_FRESH_ROOT' if command == FRESH_PROBE else run(command, **kw)
        luna = self.remote.luna

        def vendor(uri, body, **kwargs):
            reply = luna(uri, body, **kwargs)
            if uri.endswith('/dev/listApps') and self.remote.apps:
                reply['apps'][0]['folderPath'] = '/media/developer/vendor-store/slot-2/' + app
            if uri.endswith('/dev/remove'):
                primary.unlink()
                primary.parent.rmdir()
                alternate.unlink()
                alternate.parent.rmdir()
            return reply

        self.remote.luna = vendor
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])

    def test_root_ssh_catalog_removal_waits_for_restart_if_helper_stop_cannot_be_verified(self):
        from cytv.root_runtime import FRESH_PROBE

        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        self.remote.volatile_mode = 0o777
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        state = self.own_file('apps/usr/palm/applications/' + app + '/state/apps.json', '[]').parent
        self.model_owners({state.parents[2]: (4242, 4242)})
        self.remote.apps.add(app)
        self.remote.os_cleanup = True
        run = self.remote.run
        self.remote.run = lambda command, **kw: 'CYTV_FRESH_ROOT' if command == FRESH_PROBE else run(command, **kw)

        self.assertTrue(self.remove()['restart_required'])
        with self.assertRaises(UserError) as same_boot:
            self.remove()
        self.assertEqual(same_boot.exception.reason_code, 'restart-unverified')
        self.assertTrue(state.is_dir())
        self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))

        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(state.exists())
        self.assertEqual([body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')], [app])

    def test_root_ssh_catalog_readback_blocks_sweep_if_package_remains(self):
        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        (self.root / 'proc').mkdir()
        app = 'com.gathin.tvhome'
        manifest = self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json', json.dumps({'id': app}))
        self.model_owners({p: (0, 0) for p in (manifest, *manifest.parents)})
        self.remote.apps.add(app)
        luna = self.remote.luna

        def vendor(uri, body, **kwargs):
            reply = luna(uri, body, **kwargs)
            if uri.endswith('/dev/remove'):
                self.remote.apps.add(app)
            return reply

        self.remote.luna = vendor
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'removal-failed')
        self.assertTrue(manifest.is_file())
        self.assertEqual(self.store.pending(self.profile)['removals'][app], 'terminal')

    def test_root_ssh_sweep_requires_project_identity_for_exact_residue(self):
        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        app = 'com.gathin.tvhome'
        service = 'com.gathin.tvhome.renewal'
        for kind, slot, leaf, area, identity in (
            ('applications', app, 'appinfo.json', 'app', {'id': app}),
            ('services', service, 'services.json', 'service', {'id': service}),
            ('packages', app, 'packageinfo.json', 'package', {'id': app, 'app': app, 'services': [service]}),
        ):
            with self.subTest(area=area):
                manifest = self.own_file(f'apps/usr/palm/{kind}/{slot}/{leaf}',
                                         json.dumps(dict(identity, id='org.foreign.app')))
                directory = manifest.parent
                self.model_owners({p: (0, 0) for p in (manifest, directory, *directory.parents)})
                result = self.cleanup._device(self.installer, 'sweep')
                self.assertTrue(manifest.is_file())
                self.assertIn({'scope': app + ' ' + area, 'reason': 'unsafe-path'}, result['blocked'])

                external = self.root / leaf
                external.write_text(json.dumps(identity))
                manifest.unlink()
                manifest.symlink_to(external)
                result = self.cleanup._device(self.installer, 'sweep')
                self.assertTrue(manifest.is_symlink())
                self.assertIn({'scope': app + ' ' + area, 'reason': 'unsafe-path'}, result['blocked'])

                manifest.unlink()
                manifest.write_text(json.dumps(identity))
                manifest.chmod(0o666)
                result = self.cleanup._device(self.installer, 'sweep')
                self.assertTrue(manifest.is_file())
                self.assertIn({'scope': app + ' ' + area, 'reason': 'unsafe-path'}, result['blocked'])

                manifest.chmod(0o644)
                result = self.cleanup._device(self.installer, 'sweep')
                self.assertEqual(result['blocked'], [])
                self.assertFalse(directory.exists())
                self.assertEqual(json.loads(external.read_text()), identity)

    def test_root_ssh_reports_unsafe_sdk_ancestry_without_removing_packages(self):
        from cytv import diagnostics

        self.installer.profile = self.profile = target('tv.local', 'no-root', connection='root-ssh')
        service = self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js')
        parent = service.parents[2]

        for owner, mode in (((4242, 4242), 0o777), ((1001, 4242), 0o777),
                            ((1001, 1001), 0o775)):
            with self.subTest(owner=owner, mode=mode):
                parent.chmod(mode)
                self.model_owners({parent: owner})
                with self.assertRaises(UserError) as caught:
                    self.remove()
                report = diagnostics.create_report(self.store, 'uninstall', self.profile, 'uninstall', caught.exception)
                detail = json.loads(report.read_text()).get('no_root_cleanup')
                self.assertEqual(detail, {'action': 'inventory', 'reason': 'unsafe-path',
                                          'blocked_areas': ['service']})
                self.assertEqual(diagnostics.context.failure_summary(json.loads(report.read_text()))['no_root_cleanup'],
                                 detail)
                self.assertEqual(self.store.pending(self.profile)['stage'], 'requested')
                self.assertTrue(service.is_file())
        self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))

    def test_shared_sdk_services_symlink_does_not_admit_foreign_tree(self):
        foreign=self.root/'foreign';service=foreign/'com.local.nativehome.service'
        service.mkdir(parents=True);keep=service/'service.js';keep.write_text('preserve')
        base=self.root/'developer/apps/usr/palm';base.mkdir(parents=True)
        shared=base/'services';shared.symlink_to(foreign,target_is_directory=True)
        self.model_owners({shared:(0,0)})
        with self.assertRaises(UserError):self.remove()
        self.assertEqual(keep.read_text(),'preserve')
        self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))

    def test_sweep_refuses_sdk_ancestor_swap_even_when_package_inode_matches(self):
        own=self.own_file('apps/usr/palm/applications/com.local.nativehome/keep.json','preserve')
        container=own.parent.parent
        moved=container.with_name('applications-moved')
        inject=(
            'var originalOpen=fs.openSync,swapped=false,container='+json.dumps(str(container))+
            ',moved='+json.dumps(str(moved))+';'
            'fs.openSync=function(p){var full=path.resolve(p);'
            'if(!swapped&&(full===container||full===container+"/com.local.nativehome")){'
            'swapped=true;fs.renameSync(container,moved);fs.symlinkSync(moved,container);}'
            'return originalOpen.apply(fs,arguments);};'
        )
        def inject_swap(code):
            hook='function remove(p,expected'
            self.assertEqual(code.count(hook),1)
            return code.replace(hook,inject+hook)
        self.remote.transform=inject_swap
        result=self.cleanup._device(self.installer,'sweep')
        self.assertIn({'scope':'com.local.nativehome app','reason':'unsafe-path'},result['blocked'])
        self.assertTrue(container.is_symlink())
        self.assertEqual((moved/own.parent.name/own.name).read_text(),'preserve')

    def test_shared_sdk_ancestry_exception_does_not_admit_writable_uuid_stage(self):
        identifier='a'*32
        own=self.own_file('temp/cytv-'+identifier+'/helper.ipk','partial upload')
        stage=own.parent;stage.chmod(0o777);stage.parent.chmod(0o777)
        self.model_owners({stage:(0,0),stage.parent:(0,0)})
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile,cleanup_staging_ids=[identifier])
        result=self.cleanup._device(self.installer,'sweep')
        self.assertIn({'scope':'installer-staging','reason':'unsafe-path'},result['blocked'])
        self.assertEqual(own.read_text(),'partial upload')

    def removal_payload(self):
        app='com.local.nativehome';service=app+'.service';version='0.7.4'
        files={'usr/palm/applications/'+app+'/appinfo.json':json.dumps({'id':app,'version':version,'main':'detach'}).encode(),
               'usr/palm/packages/'+app+'/packageinfo.json':json.dumps({'id':app,'app':app,'version':version,'services':[service]}).encode(),
               'usr/palm/services/'+service+'/services.json':json.dumps({'id':service,'services':[{'name':service}]}).encode()}
        payload=self.root/'payload';payload.mkdir()
        (payload/'helper.ipk').write_bytes(package.ipk(app,version,files,architecture='arm'))
        self.installer.payload=payload
        self.installer.manifest={'helper':'helper.ipk','files':{str(p.relative_to(payload)):hashlib.sha256(p.read_bytes()).hexdigest() for p in payload.rglob('*') if p.is_file()}}

    def test_partial_setup_removal_archives_original_receipt(self):
        (self.root / 'proc').mkdir()
        self.store.begin(self.profile, 'install', components={}, failure={'reason': 'unknown'}, stage='install-packages')
        directory = self.store.device_dir(self.profile)
        original = (directory / 'operation.json').read_bytes()
        key = self.own_file('apps/usr/palm/applications/com.local.nativehome/state/ssap-key.json')
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(key.exists())
        completed = json.loads((directory / 'clean-removal.json').read_text())
        self.assertEqual((directory / completed['original_receipt']).read_bytes(), original)

    def test_recovery_of_legacy_install_when_global_package_status_is_denied(self):
        from cytv.diagnostics import create_report
        from cytv.recovery import recover
        from cytv.terminal import Console
        from cytv.transport import terminal_reply

        (self.root / 'proc').mkdir()
        self.store.begin(self.profile, 'install')
        original = self.store.pending(self.profile)
        receipt = self.store.device_dir(self.profile) / 'operation.json'
        original_bytes = receipt.read_bytes()
        report = create_report(self.store, 'install', self.profile, 'install-packages', Exception())
        first_failure = json.loads(report.read_text())['first_failure']
        self.remote.apps = {operations.HELPER}
        status_uri = 'com.webos.appInstallService/status'
        luna = self.remote.luna

        def deny_status(uri, payload, **kwargs):
            if uri == status_uri:
                self.remote.calls.append((uri, payload))
                terminal_reply({'returnValue': False, 'errorCode': -1}, uri=uri)
            return luna(uri, payload, **kwargs)

        self.remote.luna = deny_status
        self.removal_payload()
        (self.installer.payload / 'payload.json').write_text(json.dumps(self.installer.manifest))
        self.installer.manifest = {}
        self.installer.tv_info = {}
        write = Console(self.progress.append)
        plans = []
        write.recovery_plan = plans.append

        def run(*answers):
            answers = iter(answers)
            recover(self.installer, lambda _: next(answers), write)

        with patch.object(self.installer, 'observe_recovery',
                          return_value={'device': {'apps': [{'id': operations.HELPER}]}}), \
             patch('cytv.package.verify_payload', wraps=package.verify_payload) as verify_payload:
            run('y', '')
            self.assertEqual(plans[-1]['state'], 'ready')
            self.assertEqual(receipt.read_bytes(), original_bytes)
            self.assertEqual(self.remote.calls, [(status_uri, {'subscribe': True})])
            self.assertEqual(self.remote.commands, [])
            verify_payload.assert_not_called()

            self.remote.reject = {'returnValue': False, 'errorCode': -7}
            with self.assertRaises(TVRejected) as busy:
                run('y', 'y')
            self.assertEqual(busy.exception.luna['operation'], 'package-remove')
            self.assertEqual(busy.exception.luna['error_code'], -7)
            self.assertEqual(self.remote.apps, {operations.HELPER})
            self.assertEqual(plans[-1]['state'], 'blocked')
            pending = self.store.pending(self.profile)
            self.assertEqual(pending['previous'], original)
            self.assertEqual((receipt.parent / pending['original_receipt']).read_bytes(), original_bytes)
            verify_payload.assert_called_once_with(self.installer.payload)

            with self.assertRaises(UserError):
                run('y', 'y')
            self.assertFalse(self.remote.apps)
            self.assertTrue(plans[-1]['restart_required'])
            self.assertFalse(plans[-1]['verified_clean'])
            self.reboot()
            run('y', 'y')

        self.assertTrue(plans[-1]['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual((receipt.parent / pending['original_receipt']).read_bytes(), original_bytes)
        report = create_report(self.store, 'recover', self.profile, 'recover')
        self.assertEqual(json.loads(report.read_text())['first_failure'], first_failure)
        self.assertEqual(sum(uri == status_uri for uri, _ in self.remote.calls), 5)
        self.assertFalse(any(uri.endswith('/dev/install') for uri, _ in self.remote.calls))

    def test_issue_307_unregistered_partial_helper_requires_verified_restart(self):
        from cytv.diagnostics import create_report
        from cytv.recovery import recover
        from cytv.terminal import Console
        from cytv.transport import terminal_reply

        helper = operations.HELPER
        service = helper + '.service'
        app_info = self.own_file(f'apps/usr/palm/applications/{helper}/appinfo.json',
                                 json.dumps({'id': helper, 'version': '0.6.22'}))
        state = self.own_file(f'apps/usr/palm/applications/{helper}/state/settings.json', '{}')
        package_info = self.own_file(f'apps/usr/palm/packages/{helper}/packageinfo.json',
                                     json.dumps({'id': helper, 'services': [service]}))
        files = {file: file.read_bytes() for file in (app_info, state, package_info)}
        self.assertFalse((self.root / 'developer/apps/usr/palm/services').exists())
        self.assertEqual(list((self.root / 'bus').iterdir()), [])
        self.remote.apps = {'com.limelight.webos'}
        self.store.begin(self.profile, 'install')
        directory = self.store.device_dir(self.profile)
        receipt = directory / 'operation.json'
        original = receipt.read_bytes()
        failure = TVRejected('Install failed', {'statusValue': 24, 'details': {'errorCode': -1}},
                             'com.webos.appInstallService/dev/install')
        report = create_report(self.store, 'install', self.profile, 'install-packages', failure)
        first_failure = json.loads(report.read_text())['first_failure']
        self.assertEqual(first_failure['luna']['status_value'], 24)
        history = directory / 'diagnostic-failures'
        retained = {file.name: file.read_bytes() for file in history.iterdir()}

        status_uri = 'com.webos.appInstallService/status'
        denied = {'returnValue': False, 'errorCode': -1}
        active = {'returnValue': True, 'status': {'apps': [helper]}}
        ambiguous = {'returnValue': True, 'status': {}}
        contradictory = dict(denied, status=active['status'])
        status = denied
        luna = self.remote.luna

        def package_status(uri, payload, **kwargs):
            if uri == status_uri:
                self.remote.calls.append((uri, payload))
                terminal_reply(status, uri=uri)
                return status
            return luna(uri, payload, **kwargs)

        self.remote.luna = package_status
        self.removal_payload()
        (self.installer.payload / 'payload.json').write_text(json.dumps(self.installer.manifest))
        self.installer.manifest = {}
        self.installer.tv_info = {}
        write = Console(self.progress.append)
        plans = []
        write.recovery_plan = plans.append

        def run(*answers):
            answers = iter(answers)
            recover(self.installer, lambda _: next(answers), write)

        def assert_files_kept():
            self.assertEqual({file: file.read_bytes() for file in files}, files)
            self.assertEqual({file.name: file.read_bytes() for file in history.iterdir()}, retained)
            self.assertTrue(all(uri in (status_uri, 'com.webos.applicationManager/dev/listApps')
                                for uri, _ in self.remote.calls))

        with patch.object(self.installer, 'observe_recovery', return_value={'device': {'apps': []}}):
            for status in (active, ambiguous):
                with self.subTest(status=status), self.assertRaisesRegex(UserError, 'not confirmed idle'):
                    run('y')
                self.assertEqual(receipt.read_bytes(), original)
                self.assertEqual(self.remote.commands, [])
                assert_files_kept()

            status = contradictory
            with self.assertRaises(TVRejected):
                run('y')
            self.assertEqual(receipt.read_bytes(), original)
            assert_files_kept()

            status = denied
            run('y', '')
            self.assertEqual(receipt.read_bytes(), original)
            self.assertEqual(self.remote.commands, [])
            assert_files_kept()

            run('y', 'y')
            self.assertTrue(plans[-1]['restart_required'])
            self.assertFalse(plans[-1]['verified_clean'])
            archived = directory / self.store.pending(self.profile)['original_receipt']
            self.assertEqual(archived.read_bytes(), original)
            assert_files_kept()

            with self.assertRaises(UserError) as same_boot:
                run('y', 'y')
            self.assertEqual(same_boot.exception.reason_code, 'restart-unverified')
            self.assertFalse(plans[-1]['restart_required'])
            self.assertFalse(plans[-1]['verified_clean'])
            assert_files_kept()

            self.boot_marker().unlink()
            with self.assertRaises(UserError) as unconfirmed:
                run('y', 'y')
            self.assertEqual(unconfirmed.exception.reason_code, 'restart-unverified')
            self.assertFalse(plans[-1]['restart_required'])
            assert_files_kept()

            self.reboot()
            status = active
            with patch.object(self.cleanup, 'monotonic', side_effect=(0, 20)), self.assertRaises(UserError) as failure:
                run('y', 'y')
            self.assertEqual(failure.exception.reason_code, 'original-writer-active')
            self.assertIsNotNone(self.store.pending(self.profile))
            self.assertFalse(plans[-1]['verified_clean'])
            self.assertFalse(plans[-1]['restart_required'])
            assert_files_kept()

            status = ambiguous
            (self.root / 'proc').mkdir()
            with patch.object(self.store, 'finish_clean_removal', side_effect=OSError('host interruption')):
                with self.assertRaisesRegex(OSError, 'host interruption'):
                    run('y', 'y')
            self.assertEqual(self.store.pending(self.profile)['stage'], 'verified-clean')
            self.assertFalse(plans[-1]['verified_clean'])
            run('y', 'y')

        self.assertTrue(plans[-1]['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertTrue(all(not file.exists() for file in files))
        self.assertEqual(self.remote.apps, {'com.limelight.webos'})
        self.assertFalse(any(uri.endswith(('/dev/install', '/dev/remove', '/disable')) for uri, _ in self.remote.calls))
        self.assertEqual(archived.read_bytes(), original)
        self.assertEqual({file.name: file.read_bytes() for file in history.iterdir()}, retained)
        report = create_report(self.store, 'recover', self.profile, 'recover')
        self.assertEqual(json.loads(report.read_text())['first_failure'], first_failure)

    def test_disconnect_retry_rechecks_presence_and_continues_remaining_packages(self):
        self.remote.apps={'com.local.nativehome','com.gathin.tvhome'};self.remote.cut='com.local.nativehome'
        with self.assertRaises(UserError):self.remove()
        self.assertIsNotNone(self.store.pending(self.profile));self.assertTrue(self.remove()['restart_required'])
        requests=[payload['id'] for uri,payload in self.remote.calls if uri.endswith('/dev/remove')]
        self.assertEqual(requests.count('com.local.nativehome'),1);self.assertEqual(requests.count('com.gathin.tvhome'),1)
        self.reboot();self.assertTrue(self.remove()['removed'])

    def test_busy_is_reported_and_user_retry_can_remove_present_app(self):
        self.remote.apps={'com.local.nativehome'};self.remote.reject={'returnValue':False,'errorCode':-7}
        with self.assertRaises(TVRejected) as caught:self.remove()
        self.assertEqual(caught.exception.luna['error_code'],-7)
        self.assertTrue(self.remove()['restart_required']);self.reboot();self.assertTrue(self.remove()['verified_clean'])

    def test_registered_partial_app_without_service_skips_unavailable_disable(self):
        self.remote.apps={'com.local.nativehome','com.gathin.tvhome'}
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse(any(uri.endswith('/disable') for uri,_ in self.remote.calls))

    def test_installed_home_web_process_does_not_shorten_acknowledged_service_drain(self):
        self.model_service_exit_after_disable(12000, other_process='node\0/usr/bin/run-js-service\0com.local.nativehome.service')
        home = self.cleanup.APPS[1]
        self.remote.apps.add(home)
        web = self.root / 'proc/987659'
        web.mkdir()
        (web / 'cmdline').write_bytes(b'/usr/bin/WebProcess\0com.gathin.tvhome\0')
        original = self.remote.luna
        def vendor(uri, payload, **options):
            if uri.endswith('/dev/remove') and payload['id'] == home:
                shutil.rmtree(web)
            return original(uri, payload, **options)
        self.remote.luna = vendor
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(set(self.vendor_removals()), set(self.cleanup.APPS[:2]))

    def test_vendor_terminal_with_surviving_relay_preserves_service_files(self):
        (self.root / 'proc').mkdir()
        app = self.cleanup.APPS[0]
        self.remote.apps = {app}
        file = self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js', '// preserve')
        proc = self.root / 'proc/987650'
        proc.mkdir()
        (proc / 'cmdline').write_bytes(str(self.root / 'developer/apps/usr/palm/applications' / app / 'relay').encode())
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.vendor_removals(), [app])
        self.assertTrue(file.exists())
        evidence = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertEqual(evidence['phase'], 'after-packages')
        self.assertTrue(evidence['helper_relay_running'])
        self.assertEqual(evidence['process_matches'], ['helper'])
        self.assertTrue(evidence['active_project_running'])
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(file.exists())
        self.assertEqual(self.vendor_removals(), [app])
        shutil.rmtree(proc)
        self.assertTrue(self.remove()['verified_clean'])

    def test_installed_controller_uses_vendor_stop_but_failed_service_disable_still_blocks(self):
        (self.root / 'proc').mkdir()
        app = self.cleanup.APPS[0]
        self.remote.apps = {app}
        self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js', '// fixture')
        proc = self.root / 'proc/987650'
        proc.mkdir()
        cmdline = proc / 'cmdline'
        cmdline.write_bytes(('node\0' + str(self.root / 'developer/apps/usr/palm/applications' / app / 'native.js') + '\0').encode())
        original = self.remote.luna
        def vendor(uri, payload, **options):
            if uri.endswith('/dev/remove'):
                cmdline.write_bytes(b'/usr/bin/unrelated\0')
            return original(uri, payload, **options)
        self.remote.luna = vendor
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [app])
        self.remote.apps = {app}
        self.remote.luna = original
        self.remote.calls.clear()
        cmdline.write_bytes(b'node\0/usr/bin/run-js-service\0com.local.nativehome.service\0')
        self.remote.broken_service = True
        with self.assertRaises(UserError):
            self.remove()
        self.assertFalse(self.vendor_removals())

    def test_lost_process_visibility_after_vendor_terminal_preserves_service_before_sweep(self):
        procroot = self.root / 'proc'
        proc = procroot / '987650'
        proc.mkdir(parents=True)
        app = self.cleanup.APPS[0]
        self.remote.apps = {app}
        file = self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js', '// preserve')
        (proc / 'cmdline').write_bytes(str(self.root / 'developer/apps/usr/palm/applications' / app / 'relay').encode())
        original = self.remote.luna
        def vendor(uri, payload, **options):
            reply = original(uri, payload, **options)
            if uri.endswith('/dev/remove'):
                procroot.rename(self.root / 'hidden-proc')
            return reply
        self.remote.luna = vendor
        self.assertTrue(self.remove()['restart_required'])
        self.assertTrue(file.exists())
        self.assertTrue(self.store.pending(self.profile)['cleanup_package_runtime_delegated'])
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(file.exists())
        self.assertEqual(self.store.pending(self.profile)['removals'][app], 'terminal')
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_evidence']['phase'], 'after-packages')

        self.reboot()
        # The new kernel is visible, but one listed process has no readable
        # command line. The terminal package still has a functional service file.
        unreadable = procroot / '987651' / 'cmdline'
        unreadable.mkdir(parents=True)
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(file.exists())
        evidence = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertTrue(evidence['kernel_changed'])
        self.assertTrue(evidence['process_cmdline_unreadable'])
        self.assertEqual(evidence['phase'], 'after-packages')
        shutil.rmtree(unreadable.parent)
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [app])

    def test_unrelated_process_cwd_or_argument_is_not_mistaken_for_helper_controller(self):
        app = self.cleanup.APPS[0]
        self.remote.apps = {app}
        self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js', '// fixture')
        helper = self.root / 'developer/apps/usr/palm/applications' / app
        helper.mkdir(parents=True)
        proc = self.root / 'proc/987650'
        proc.mkdir(parents=True)
        (proc / 'cmdline').write_bytes(('node\0/usr/bin/unrelated.js\0' + str(helper / 'native.js') + '\0').encode())
        with self.assertRaises(UserError):
            self.remove()
        evidence = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertFalse(evidence['helper_controller_running'])
        self.assertTrue(evidence['project_path_reference_running'])
        self.assertFalse(self.vendor_removals())

    def test_present_functional_services_use_normal_disable(self):
        self.remote.apps={'com.local.nativehome','com.gathin.tvhome'}
        for service in ('com.local.nativehome.service','com.gathin.tvhome.renewal'):
            self.own_file('apps/usr/palm/services/'+service+'/service.js','published source')
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(sum(uri.endswith('/disable') for uri,_ in self.remote.calls),2)

    def test_legacy_writable_own_service_directory_does_not_block_removal(self):
        service=self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js','source')
        service.parent.chmod(0o777)
        self.assertTrue(self.remove()['restart_required']);self.assertFalse(service.exists())
        self.reboot();self.assertTrue(self.remove()['verified_clean'])

    def test_unregistered_broken_service_can_be_deleted_after_restart(self):
        broken = self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js',
                               "require('missing dependency');")
        self.remote.broken_service = True
        self.assertTrue(self.remove()['restart_required'])
        self.assertTrue(broken.exists())
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['startup-disable-unverified'])
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(broken.exists())

    def test_optional_service_disconnect_is_reported_without_turning_into_restart_hint(self):
        self.remote.apps={'com.local.nativehome'}
        self.own_file('apps/usr/palm/services/com.local.nativehome.service/service.js','source')
        self.remote.broken_service=UserError('TV connection interrupted. Run cytv status before retrying.')
        with self.assertRaisesRegex(UserError,'connection interrupted'):self.remove()
        self.assertNotIn('cleanup_startup_unavailable',self.store.pending(self.profile))

    def test_foreign_app_and_symlink_target_are_preserved(self):
        foreign=self.root/'foreign';foreign.write_text('preserve')
        app=self.root/'developer/apps/usr/palm/applications/com.local.nativehome';app.mkdir(parents=True)
        (app/'link').symlink_to(foreign)
        unrelated=self.own_file('apps/usr/palm/applications/org.foreign.app/state/prefs','foreign')
        self.remove();self.reboot();self.remove()
        self.assertEqual(foreign.read_text(),'preserve');self.assertEqual(unrelated.read_text(),'foreign')

    def test_repeat_clean_and_fresh_quiescent_removal_finish_without_new_restart(self):
        self.remove();self.reboot();self.assertTrue(self.remove()['verified_clean'])
        (self.root/'proc').mkdir(exist_ok=True)
        self.assertTrue(self.remove()['verified_clean'])
        self.store.begin(self.profile,'install');self.store.finish(self.profile)
        self.remote.apps={'com.gathin.tvhome'}
        self.assertTrue(self.remove()['verified_clean'])

    def test_known_root_installation_requests_root_access(self):
        root=self.root/'varlib/clean-your-tv-root';root.mkdir();(root/'config.json').write_text('root configuration')
        with self.assertRaisesRegex(UserError,'Root access'):self.remove()
        self.assertTrue(root.exists());self.assertIsNotNone(self.store.pending(self.profile))

    def test_no_root_removal_preserves_standalone_python_cache(self):
        cache = self.root / 'varlib/clean-your-tv-python'
        cache.mkdir(mode=0o700)
        lock = cache / '.install.lock'
        lock.touch()
        self.remote.apps = {'com.gathin.tvhome'}
        self.assertTrue(self.remove()['restart_required'])
        self.assertNotIn('com.gathin.tvhome', self.remote.apps)
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertTrue(lock.exists())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_no_root_removal_does_not_require_listing_foreign_ls2_roles(self):
        (self.root / 'proc').mkdir()
        directory = self.root / 'bus/roles.d'
        directory.mkdir()
        foreign = directory / 'org.foreign.app.json'
        foreign.write_text('{}')
        directory.chmod(0o111)
        self.addCleanup(directory.chmod, 0o755)

        self.assertTrue(self.remove()['verified_clean'])

        self.assertTrue(foreign.exists())
        self.assertIsNone(self.store.pending(self.profile))

    def test_public_staging_requires_owned_package_identity_and_preserves_foreign(self):
        own=self.root/'developer/temp'/('cytv-'+'a'*32);own.mkdir(parents=True)
        foreign=self.root/'developer/temp'/('cytv-'+'b'*32);foreign.mkdir()
        (own/'helper.ipk').write_bytes(package.ipk('com.local.nativehome','0.7.4',{},architecture='arm'))
        (foreign/'helper.ipk').write_bytes(package.ipk('org.foreign.app','1.0.0',{},architecture='arm'))
        (own/'ribbon.ipk').write_bytes(package.ipk(package.RIBBON_APP, '1.0.0', {}))
        (foreign/'ribbon.ipk').write_bytes(package.ipk('com.cleanyourtv.root.ribbon.popup', '1.0.0', {}))
        (foreign/'notes.txt').write_text('owner file')
        self.remove();self.assertFalse(own.exists());self.assertTrue((foreign/'helper.ipk').exists())
        self.reboot();self.assertTrue(self.remove()['verified_clean']);self.assertEqual((foreign/'notes.txt').read_text(),'owner file')
        self.assertTrue((foreign/'ribbon.ipk').exists())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_removal_finishes_when_only_temporary_ipks_cannot_be_deleted(self):
        (self.root / 'proc').mkdir()
        self.remote.apps = set(self.cleanup.APPS[:2])
        stage = self.root / 'developer/temp' / ('cytv-' + 'a' * 32)
        stage.mkdir(parents=True)
        ipk = stage / 'helper.ipk'
        ipk.write_bytes(package.ipk('com.local.nativehome', '0.7.4', {}, architecture='arm'))
        stage.chmod(0o555)
        self.addCleanup(stage.chmod, 0o755)

        result = self.remove()

        self.assertEqual(result, {'removed': True, 'verified_clean': True, 'temporary_files_retained': True})
        self.assertFalse(self.remote.apps)
        self.assertTrue(ipk.is_file())
        self.assertIsNone(self.store.pending(self.profile))
        receipt = json.loads((self.store.device_dir(self.profile) / 'clean-removal.json').read_text())
        self.assertEqual(receipt['result'], result)

    def test_directory_replacement_is_not_traversed_or_deleted(self):
        own=self.root/'developer/apps/usr/palm/applications/com.local.nativehome';(own/'child').mkdir(parents=True)
        foreign=self.root/'foreign';foreign.mkdir();(foreign/'valuable').write_text('preserve')
        replacement='if(item.isDirectory()){if(child==="child"){fs.renameSync("child",'+json.dumps(str(self.root/'old-child'))+');fs.renameSync('+json.dumps(str(foreign))+',"child");}walk'
        self.remote.transform=lambda code:code.replace('if(item.isDirectory()){walk',replacement)
        with self.assertRaises(UserError):self.remove()
        self.assertEqual((own/'child/valuable').read_text(),'preserve')

    def test_observed_homebrew_sender_blocks_sweep_after_it_exits_until_restart(self):
        (self.root / 'proc').mkdir()
        app = 'com.local.nativehome'
        self.remote.apps.add(app)
        residue = self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json', json.dumps({'id': app}))
        process = self.root / 'proc/123'
        process.mkdir()
        (process / 'cmdline').write_bytes(
            b'/usr/bin/luna-send-pub\0-i\0luna://org.webosbrew.hbchannel.service/install\0'
            b'{"id":"com.local.nativehome"}\0')
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(residue.exists())
        self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))
        shutil.rmtree(process)
        self.remote.cut = app
        original = self.remote.luna
        idle = False

        def luna(uri, payload, **kwargs):
            if uri.endswith('/status') and not idle:
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            return original(uri, payload, **kwargs)

        self.remote.luna = luna
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse(self.remote.apps)
        self.assertTrue(residue.exists())
        idle = True
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(residue.exists())
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(residue.exists())

    def test_stale_updater_transaction_is_not_current_work(self):
        (self.root / 'proc').mkdir()
        record=self.own_file('apps/usr/palm/services/com.cleanyourtv.updater.service/state/transaction.json',json.dumps({'schema':1,'status':'installing'}))
        self.assertTrue(self.remove()['verified_clean'])
        self.assertFalse(record.exists())
        receipt=json.loads((self.store.device_dir(self.profile)/'clean-removal.json').read_text())
        self.assertEqual(receipt['previous_update_status'],'installing')

    def test_old_resident_installer_moves_restart_before_package_removal(self):
        source=self.own_file('.cytv-installer/operations/'+'a'*32+'/changed-private-data.json','old unknown data')
        self.remote.apps={'com.local.nativehome'}
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['process-idle-unverified'])
        self.assertTrue(source.exists())
        self.assertFalse(any(uri.endswith('/dev/remove') for uri,_ in self.remote.calls))
        self.reboot();self.assertTrue(self.remove()['verified_clean']);self.assertFalse(source.exists())

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'permission boundary requires an unprivileged SDK model')
    def test_actual_registration_permission_denial_requests_root_access(self):
        directory=self.root/'bus/roles.d';directory.mkdir();role=directory/'com.local.nativehome.service.json';role.write_text('{}')
        directory.chmod(0o555)
        try:
            with self.assertRaisesRegex(UserError,'Root access'):self.remove()
            self.assertTrue(role.exists())
        finally:directory.chmod(0o755)

    def test_known_partial_upload_is_removed_after_restart_without_valid_archive(self):
        identifier='a'*32
        self.own_file('.cytv-installer/operations/'+identifier+'/private.json','changed old data')
        partial=self.own_file('temp/cytv-'+identifier+'/helper.ipk','interrupted upload')
        foreign=self.own_file('temp/cytv-'+'b'*32+'/helper.ipk','unrelated unknown file')
        self.assertTrue(self.remove()['restart_required']);self.reboot()
        original=self.remote.transform
        self.remote.transform=lambda code:code.replace('function next(){if(!stages.length)',"if(input.action==='sweep')throw Error('connection interrupted after private sweep');function next(){if(!stages.length)")
        with self.assertRaises(RuntimeError):self.remove()
        self.remote.transform=original
        self.assertTrue(self.remove()['verified_clean']);self.assertFalse(partial.exists());self.assertTrue(foreign.exists())

    @unittest.skipUnless(getattr(os,'getuid',lambda:-1)()==501,'legacy501 shared-container ownership model')
    def test_legacy_shared_package_service_containers_do_not_block_own_cleanup(self):
        for kind,name in [('packages','com.local.nativehome'),('services','com.local.nativehome.service')]:
            self.own_file('apps/usr/palm/'+kind+'/'+name+'/own.json')
            foreign=self.own_file('apps/usr/palm/'+kind+'/org.foreign.app/keep.json','preserve')
            (self.root/'developer/apps/usr/palm'/kind).chmod(0o777)
        self.remove();self.reboot();self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(foreign.read_text(),'preserve')

    def test_shared_container_exception_does_not_cover_foreign_helper_state_owner(self):
        own=self.own_file('apps/usr/palm/applications/com.local.nativehome/state/keep.json')
        own.parent.chmod(0o777)
        self.model_owners({own.parent:(4242,4242)})
        try:
            with self.assertRaises(UserError):self.remove()
            self.assertTrue(own.exists())
        finally:own.parent.chmod(0o755)

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'tests unprivileged rejection')
    def test_root_package_action_rejects_unprivileged_call_and_arbitrary_id(self):
        own=self.own_file('apps/usr/palm/applications/com.cleanyourtv.root.preview/appinfo.json')
        for app in ('com.cleanyourtv.root.preview','org.foreign.app','../../foreign'):
            command='/usr/bin/node -e '+shlex.quote(self.cleanup.PRIVATE_CLEANUP_PROGRAM)+' '+shlex.quote(json.dumps({'action':'root-package','app':app}))
            with self.subTest(app=app),self.assertRaises(RuntimeError):self.remote.run(command)
        self.assertTrue(own.exists())

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK model')
    def test_unlisted_package_with_protected_registration_reports_partial_cleanup(self):
        from cytv import diagnostics

        self.removal_payload()
        app = 'com.local.nativehome'
        directory = self.root / 'bus/roles.d'
        directory.mkdir()
        role = directory / (app + '.service.json')
        role.write_text('{}')
        directory.chmod(0o555)
        self.addCleanup(directory.chmod, 0o755)

        with self.assertRaises(UserError) as caught:
            self.remove()

        self.assertEqual(caught.exception.reason_code, 'root-access-required')
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['stage'], 'private-cleanup')
        self.assertEqual(pending['removal_reason'], 'root-access-required')
        self.assertTrue(role.exists())
        self.assertFalse(any(uri.endswith(('/dev/install', '/dev/remove')) for uri, _ in self.remote.calls))
        report = diagnostics.create_report(self.store, 'uninstall', self.profile, 'uninstall', caught.exception)
        details = {'action': 'sweep', 'blocked_areas': ['ls2-registration']}
        failure = json.loads(report.read_text())
        self.assertEqual(failure['no_root_cleanup'], details)
        self.assertEqual(failure['first_failure']['no_root_cleanup'], details)
        self.assertNotIn(role.name, json.dumps(failure))

    def legacy_paths(self):
        (self.root/'proc').mkdir()
        public = self.root/'legacy-bus/services/pub'
        public.mkdir(parents=True)
        self.addCleanup(lambda: public.chmod(0o755) if public.exists() else None)
        return public

    def legacy_package(self, metadata=None):
        app = self.cleanup.APPS[1]
        self.remote.os_cleanup = True
        self.remote.legacy_vendor.add(app)
        self.remote.sam = None
        public = self.legacy_paths()
        registration = public/'com.gathin.tvhome.renewal.service'
        registration.write_text('[D-BUS Service]\nName=com.gathin.tvhome.renewal\n'
                                'Exec=/usr/bin/run-js-service com.gathin.tvhome.renewal\n')
        public.chmod(0o555)
        source = self.own_file('apps/usr/palm/services/com.gathin.tvhome.renewal/service.js')
        source.parent.chmod(0o555)
        if metadata is not None:
            packageinfo = self.own_file('apps/usr/palm/packages/'+app+'/packageinfo.json',metadata)
            if metadata == 'unreadable':
                packageinfo.chmod(0)
        return app, source, registration

    def vendor_removals(self):
        return [body['id'] for uri, body in self.remote.calls if uri.endswith('/dev/remove')]

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK model')
    def test_legacy_omitted_target_uses_vendor_with_missing_or_inaccessible_optional_metadata(self):
        for metadata in (None, 'not json', 'unreadable'):
            with self.subTest(metadata=metadata):
                case = SimpleRemoval()
                case.setUp()
                try:
                    app, source, registration = case.legacy_package(metadata)
                    case.model_owners({source.parent:(0,0),source.parent.parent:(501,20)})
                    if metadata is None:
                        # The readable legacy registry is not needed for nomination.
                        registration.parent.chmod(0o755)
                        shutil.rmtree(registration.parent)
                        case.remote.leave_registration = True
                    role = case.root/'bus/roles.d'/(app+'.foreign.json')
                    role.parent.mkdir()
                    role.write_text('preserve')
                    result = case.remove()
                    self.assertTrue(result['verified_clean'])
                    self.assertEqual(case.vendor_removals(),[app])
                    self.assertFalse(source.exists())
                    self.assertFalse(registration.exists())
                    self.assertEqual(role.read_text(),'preserve')
                    self.assertEqual(result.get('legacy_registrations_unverified',False),metadata is not None)
                finally:
                    case.doCleanups()

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK model')
    def test_legacy_terminal_does_not_certify_visible_executable_or_registration_remnants(self):
        for remaining in ('executable','registration'):
            with self.subTest(remaining=remaining):
                case = SimpleRemoval()
                case.setUp()
                try:
                    app, source, registration = case.legacy_package()
                    case.remote.leave_executable = remaining == 'executable'
                    case.remote.leave_registration = remaining == 'registration'
                    with self.assertRaises(UserError) as caught:
                        case.remove()
                    pending = case.store.pending(case.profile)
                    self.assertEqual(pending['removals'],{app:'terminal'})
                    self.assertEqual(caught.exception.reason_code,'cleanup-check-failed')
                    self.assertEqual(caught.exception.no_root_cleanup['blocked_areas'],
                                     ['service' if remaining == 'executable' else 'ls2-registration'])
                    self.assertTrue((source if remaining == 'executable' else registration).exists())
                finally:
                    case.doCleanups()

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_helper_with_protected_app_residue_identifies_the_blocked_app(self):
        from cytv import diagnostics

        helper, home = self.cleanup.APPS[:2]
        (self.root / 'proc').mkdir()
        self.store.begin(self.profile, 'uninstall')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={helper: 'terminal'})
        foreign = self.own_file('apps/usr/palm/applications/org.foreign/keep.json', 'preserve')

        for app, component in ((helper, 'helper'), (home, 'home')):
            with self.subTest(component=component):
                residue = self.own_file('apps/usr/palm/applications/' + app + '/private-residue.json')
                residue.parent.chmod(0o555)
                self.addCleanup(residue.unlink, missing_ok=True)
                self.addCleanup(lambda directory=residue.parent: directory.chmod(0o755)
                                if directory.exists() else None)
                with self.assertRaises(UserError) as caught:
                    self.remove()
                pending = self.store.pending(self.profile)
                self.assertEqual(pending['stage'], 'private-cleanup')
                self.assertEqual(pending['removals'][helper], 'terminal')
                self.assertEqual(caught.exception.reason_code, 'cleanup-check-failed')
                path = diagnostics.create_report(self.store, 'recover', self.profile, 'recover', caught.exception)
                report = json.loads(path.read_text())
                self.assertEqual(report['no_root_cleanup'], {
                    'action': 'sweep', 'blocked_areas': ['app'], 'blocked_apps': [component],
                })
                self.assertEqual(report['observation_failure']['no_root_cleanup'], report['no_root_cleanup'])
                report['no_root_cleanup']['blocked_apps'].extend([component, residue.name, {'id': app}])
                self.assertEqual(diagnostics.context.failure_summary(report)['no_root_cleanup']['blocked_apps'],
                                 [component])
                self.assertNotIn(residue.name, path.read_text())
                self.assertNotIn(app, path.read_text())
                self.assertTrue(residue.is_file())
                residue.parent.chmod(0o755)
                residue.unlink()

        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [home])
        self.assertEqual(foreign.read_text(), 'preserve')
        self.assertIsNone(self.store.pending(self.profile))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_empty_package_requires_own_receipt_and_fresh_readback(self):
        helper, home = self.cleanup.APPS[:2]
        (self.root / 'proc').mkdir()
        leaf = self.root / 'developer/apps/usr/palm/packages' / home
        leaf.mkdir(parents=True)
        leaf.parent.chmod(0o555)
        self.addCleanup(leaf.parent.chmod, 0o755)
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={helper: 'terminal'})
        raw = self.cleanup._device(self.installer, 'sweep', guard=True, allow_empty_dirs=True)
        self.assertTrue(raw['blocked'])
        self.assertNotIn('empty_package_dirs_retained', raw)
        self.store.checkpoint(self.profile, removals={helper: 'terminal', home: 'terminal'})
        self.remote.sam[home] = {'returnValue': True, 'appInfo': {
            'id': home, 'folderPath': '/media/developer/apps/usr/palm/applications/' + home}}
        with self.assertRaises(UserError):
            self.remove()
        self.remote.sam.clear()
        original = self.cleanup._device
        def late_file(installer, action, **kwargs):
            if action == 'history':
                (leaf / 'late').write_text('kept')
            return original(installer, action, **kwargs)
        with patch.object(self.cleanup, '_device', side_effect=late_file), self.assertRaises(UserError):
            self.remove()
        self.assertEqual((leaf / 'late').read_text(), 'kept')
        self.assertTrue(self.store.pending(self.profile)['result']['empty_package_dirs_retained'])
        (leaf / 'late').unlink()
        result = self.remove()
        self.assertTrue(result['verified_clean'] and result['empty_package_dirs_retained'])
        self.assertFalse(self.vendor_removals())
        self.assertIsNone(self.store.pending(self.profile))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_retained_package_after_verified_restart_does_not_repeat_terminal_removals(self):
        helper, home, _, saver, ribbon = self.cleanup.APPS
        leaf = self.root / 'developer/apps/usr/palm/packages' / ribbon
        leaf.mkdir(parents=True)
        leaf.parent.chmod(0o555)
        self.addCleanup(leaf.parent.chmod, 0o755)
        opaque = self.root / 'proc/987654'
        opaque.mkdir(parents=True)
        (opaque / 'cmdline').write_bytes(b'/usr/bin/node\0-e\0opaque\0')
        self.legacy_home()
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup',
                              removals=dict.fromkeys((helper, home, saver, ribbon), 'terminal'))
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['process-idle-unverified'])
        self.reboot()
        self.store.checkpoint(self.profile, stage='private-cleanup', removal_reason='cleanup-check-failed')
        self.assertTrue(self.remove()['empty_package_dirs_retained'])
        self.assertFalse(self.vendor_removals())
        self.assertTrue(leaf.is_dir())
        self.assertIsNone(self.store.pending(self.profile))
        observed = self.store.diagnostic_removal['cleanup_restart_evidence']
        self.assertTrue(observed['kernel_changed'] and observed['project_catalog_absent'])
        self.assertTrue(observed['empty_package_dirs_retained'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_protected_package_details_are_bounded_and_keep_recovery(self):
        from cytv import diagnostics
        (self.root / 'proc').mkdir()
        app = self.cleanup.APPS[-1]
        leaf = self.own_file('apps/usr/palm/packages/' + app + '/packageinfo.json')
        leaf.parent.chmod(0o555)
        self.addCleanup(leaf.parent.chmod, 0o755)
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
        with self.assertRaises(UserError) as caught:
            self.remove()
        report = diagnostics.create_report(self.store, 'recover', self.profile, 'recover', caught.exception)
        raw = json.loads(report.read_text())
        detail = raw['no_root_cleanup']
        self.assertEqual(detail, {'action':'sweep', 'blocked_areas':['package'], 'packages':[
            {'component':'ribbon', 'operation':'unlink', 'residue':'metadata', 'code':'EACCES'}]})
        self.assertEqual(raw['observation_failure']['no_root_cleanup'], detail)
        self.assertEqual(self.store.pending(self.profile)['stage'], 'private-cleanup')
        self.assertTrue(leaf.is_file())
        detail['packages'].extend([{'component':app}, None, {'component':'helper', 'operation':str(leaf),
                                                            'residue':{}, 'code':'secret'}])
        clean = diagnostics.context.failure_summary(raw)['no_root_cleanup']
        self.assertNotIn('secret', json.dumps(clean))
        self.assertNotIn(app, json.dumps(clean))
        self.assertNotIn(str(leaf), json.dumps(clean))
        self.assertFalse(self.vendor_removals())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_packages_can_leave_empty_service_trees(self):
        (self.root / 'proc').mkdir()
        services = self.root / 'developer/apps/usr/palm/services'
        for app, service in zip(self.cleanup.APPS, (
                'com.local.nativehome.service', 'com.gathin.tvhome.renewal', 'com.cleanyourtv.updater.service')):
            with self.subTest(service=service):
                leaf = services / service
                (leaf / 'empty').mkdir(parents=True)
                services.chmod(0o555)
                self.addCleanup(services.chmod, 0o755)
                self.store.request_clean_removal(self.profile)
                self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
                result = self.remove()
                self.assertTrue(result['verified_clean'])
                self.assertTrue(result['empty_service_dirs_retained'])
                self.assertIsNone(self.store.pending(self.profile))
                self.assertTrue(leaf.is_dir())
                services.chmod(0o755)
                shutil.rmtree(leaf)

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_service_retention_rejects_files_links_and_missing_own_terminal(self):
        (self.root / 'proc').mkdir()
        app, other = self.cleanup.APPS[:2]
        services = self.root / 'developer/apps/usr/palm/services'
        leaf = services / 'com.gathin.tvhome.renewal'
        (leaf / 'nested').mkdir(parents=True)
        services.chmod(0o555)
        leaf.chmod(0o555)
        self.addCleanup(services.chmod, 0o755)
        self.addCleanup(leaf.chmod, 0o755)
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
        raw = self.cleanup._device(self.installer, 'sweep', guard=True, allow_empty_dirs=True)
        self.assertTrue(raw['blocked'])
        self.assertIsNot(raw.get('empty_service_dirs_retained'), True)
        self.store.checkpoint(self.profile, removals={app: 'terminal', other: 'terminal'})
        residue = leaf / 'keep'
        leaf.chmod(0o755)
        residue.write_text('preserve')
        leaf.chmod(0o555)
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(residue.read_text(), 'preserve')
        leaf.chmod(0o755)
        residue.unlink()
        foreign = self.own_file('unrelated/keep', 'preserve')
        residue.symlink_to(foreign)
        leaf.chmod(0o555)
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(residue.is_symlink())
        self.assertEqual(foreign.read_text(), 'preserve')
        leaf.chmod(0o755)
        residue.unlink()
        leaf.chmod(0o555)
        self.assertTrue(self.remove()['verified_clean'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_new_service_terminal_does_not_hide_surviving_sam_application(self):
        app = self.cleanup.APPS[1]
        (self.root / 'proc').mkdir()
        leaf = self.root / 'developer/apps/usr/palm/services/com.gathin.tvhome.renewal'
        leaf.mkdir(parents=True)
        leaf.parent.chmod(0o555)
        self.addCleanup(leaf.parent.chmod, 0o755)
        self.remote.apps.add(app)
        self.remote.sam[app] = {'returnValue': True, 'appInfo': {
            'id': app, 'folderPath': '/media/developer/apps/usr/palm/applications/' + app}}
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.store.pending(self.profile)['removals'][app], 'terminal')
        self.assertTrue(any(uri.endswith('/getAppInfo') and payload['id'] == app
                            for uri, payload in self.remote.calls))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_final_readback_records_new_empty_service_tree(self):
        app = self.cleanup.APPS[0]
        (self.root / 'proc').mkdir()
        helper = self.root / 'developer/apps/usr/palm/applications' / app
        (helper / 'state').mkdir(parents=True)
        helper.chmod(0o555)
        self.addCleanup(helper.chmod, 0o755)
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
        service = self.root / 'developer/apps/usr/palm/services/com.local.nativehome.service'
        self.addCleanup(lambda: service.parent.chmod(0o755) if service.parent.exists() else None)
        original = self.cleanup._device
        def readback(installer, action, **options):
            if action == 'history':
                service.mkdir(parents=True, exist_ok=True)
                service.parent.chmod(0o555)
            return original(installer, action, **options)
        with patch.object(self.cleanup, '_device', side_effect=readback):
            result = self.remove()
        self.assertTrue(result['empty_helper_dirs_retained'])
        self.assertTrue(result['empty_service_dirs_retained'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_verified_service_retention_is_checked_again_on_retry(self):
        app = self.cleanup.APPS[0]
        (self.root / 'proc').mkdir()
        leaf = self.root / 'developer/apps/usr/palm/services/com.local.nativehome.service'
        leaf.mkdir(parents=True)
        leaf.parent.chmod(0o555)
        leaf.chmod(0o555)
        self.addCleanup(leaf.parent.chmod, 0o755)
        self.addCleanup(leaf.chmod, 0o755)
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
        with patch.object(self.store, 'finish_clean_removal', side_effect=OSError('fixture interruption')):
            with self.assertRaises(OSError):
                self.remove()
        self.assertEqual(self.store.pending(self.profile)['stage'], 'verified-clean')
        leaf.chmod(0o755)
        residue = leaf / 'returned'
        residue.write_text('preserve')
        leaf.chmod(0o555)
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(residue.read_text(), 'preserve')
        leaf.chmod(0o755)
        residue.unlink()
        leaf.chmod(0o555)
        self.assertTrue(self.remove()['verified_clean'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_helper_can_leave_a_tree_containing_only_directories(self):
        (self.root / 'proc').mkdir()
        helper = self.root / 'developer/apps/usr/palm/applications/com.local.nativehome'
        (helper / 'state' / 'nested').mkdir(parents=True)
        (helper / '.extra').mkdir()
        foreign = self.own_file('unrelated/keep.json', 'preserve')
        self.store.begin(self.profile, 'uninstall')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={self.cleanup.APPS[0]: 'terminal'})
        helper.chmod(0o555)
        self.addCleanup(lambda: helper.chmod(0o755) if helper.exists() else None)

        self.assertEqual(self.remove(), {
            'removed': True, 'verified_clean': True, 'empty_helper_dirs_retained': True,
        })
        self.assertTrue(helper.is_dir())
        self.assertFalse(any(path.is_file() for path in helper.rglob('*')))
        self.assertIn('Empty Helper directories were left on the TV.', self.progress)
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(self.vendor_removals())
        self.assertEqual(foreign.read_text(), 'preserve')

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_file_returning_after_helper_sweep_blocks_completion(self):
        (self.root / 'proc').mkdir()
        helper = self.root / 'developer/apps/usr/palm/applications/com.local.nativehome'
        child = helper / 'child'
        child.mkdir(parents=True)
        self.store.begin(self.profile, 'uninstall')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={self.cleanup.APPS[0]: 'terminal'})
        helper.chmod(0o555)
        self.addCleanup(helper.chmod, 0o755)
        original = self.cleanup._device
        checked = False

        def observe(installer, action, **options):
            nonlocal checked
            if action == 'inventory' and checked:
                (child / 'returned').write_text('fixture')
            reply = original(installer, action, **options)
            if action == 'inventory' and reply.get('empty_helper_dirs_retained') is True:
                checked = True
            return reply

        with patch.object(self.cleanup, '_device', side_effect=observe), self.assertRaises(UserError):
            self.remove()
        self.assertTrue((child / 'returned').is_file())
        self.assertIsNotNone(self.store.pending(self.profile))
        self.assertFalse(self.vendor_removals())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_helper_directory_retention_requires_sam_absence(self):
        app = self.cleanup.APPS[0]
        (self.root / 'proc').mkdir()
        helper = self.root / 'developer/apps/usr/palm/applications' / app
        helper.mkdir(parents=True)
        helper.parent.chmod(0o555)
        self.addCleanup(helper.parent.chmod, 0o755)
        self.remote.apps.add(app)
        self.remote.sam[app] = {'returnValue': True, 'appInfo': {
            'id': app, 'folderPath': '/media/developer/apps/usr/palm/applications/' + app,
        }}

        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'cleanup-check-failed')
        self.assertEqual(self.store.pending(self.profile)['removals'], {app: 'terminal'})
        self.assertEqual(self.vendor_removals(), [app])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_verified_helper_directory_retention_is_checked_again_on_retry(self):
        (self.root / 'proc').mkdir()
        helper = self.root / 'developer/apps/usr/palm/applications/com.local.nativehome'
        (helper / 'extra').mkdir(parents=True)
        self.store.begin(self.profile, 'uninstall')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={self.cleanup.APPS[0]: 'terminal'})
        helper.chmod(0o555)
        self.addCleanup(helper.chmod, 0o755)
        with patch.object(self.store, 'finish_clean_removal', side_effect=OSError('fixture interruption')):
            with self.assertRaises(OSError):
                self.remove()
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['stage'], 'verified-clean')
        self.assertTrue(pending['result']['empty_helper_dirs_retained'])

        extra = helper / 'extra'
        link = extra / 'unexpected'
        foreign = self.own_file('unrelated/keep.json', 'preserve')
        link.symlink_to(foreign)
        with self.assertRaises(UserError):
            self.remove()
        self.assertTrue(link.is_symlink())
        self.assertEqual(foreign.read_text(), 'preserve')
        self.assertEqual(self.store.pending(self.profile)['stage'], 'verified-clean')
        link.unlink()
        self.assertTrue(self.remove()['verified_clean'])
        from cytv import diagnostics
        report = diagnostics.create_report(self.store, 'recover', self.profile, 'recover')
        self.assertTrue(json.loads(report.read_text())['removal']['empty_helper_dirs_retained'])
        self.assertFalse(self.vendor_removals())

    def terminal_service_restart_fixture(self, *, helper_tree=True):
        helper, home = self.cleanup.APPS[:2]
        if helper_tree:
            state = self.root / 'developer/apps/usr/palm/applications' / helper / 'state'
            state.mkdir(parents=True)
            state.parent.chmod(0o555)
            self.addCleanup(state.parent.chmod, 0o755)
        service = self.root / 'developer/apps/usr/palm/services/com.gathin.tvhome.renewal'
        service.mkdir(parents=True)
        service.parent.chmod(0o555)
        self.addCleanup(service.parent.chmod, 0o755)
        opaque = self.root / 'proc/987654'
        opaque.mkdir(parents=True)
        cmdline = opaque / 'cmdline'
        cmdline.write_bytes(b'/usr/bin/node\0-e\0opaque\0')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup',
                              removals={helper: 'terminal', home: 'terminal'})
        self.legacy_home()
        return cmdline

    def first_postboot_package_removal_fixture(self):
        self.terminal_service_restart_fixture()
        apps = self.cleanup.APPS[:2]
        self.remote.apps = set(apps)
        self.store.checkpoint(self.profile, stage='requested', removals={})
        history = self.root / 'developer/.cytv-installer/operations' / ('a' * 32)
        history.mkdir(parents=True)
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse(self.vendor_removals())
        self.reboot()
        return apps

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_first_postboot_pass_uses_its_new_package_terminals_without_an_extra_retry(self):
        apps = self.first_postboot_package_removal_fixture()
        result = self.remove()
        self.assertTrue(result['verified_clean'], result)
        self.assertEqual(self.vendor_removals(), list(apps))
        self.assertIsNone(self.store.pending(self.profile))
        observed = self.store.diagnostic_removal['cleanup_restart_evidence']
        self.assertTrue(observed['kernel_changed'])
        self.assertTrue(observed['terminal_cleanup'])
        self.assertTrue(observed['all_targets_terminal'])
        self.assertTrue(observed['project_catalog_absent'])
        self.assertTrue(observed['allow_opaque'])
        self.assertEqual(observed['decision'], 'completed')

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_new_terminals_do_not_cover_a_surviving_catalog_entry_or_project_process(self):
        apps = self.first_postboot_package_removal_fixture()
        original = self.remote.luna
        def vendor(uri, payload, **options):
            value = original(uri, payload, **options)
            if uri.endswith('/dev/remove') and payload['id'] == apps[1]:
                self.remote.apps.add(apps[1])
            return value
        self.remote.luna = vendor
        with self.assertRaises(UserError):
            self.remove()
        observed = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertFalse(observed['project_catalog_absent'])
        self.assertFalse(observed['terminal_cleanup'])
        self.remote.apps.clear()
        (self.root / 'proc/987654/cmdline').write_bytes(b'com.gathin.tvhome.renewal\0')
        with self.assertRaises(UserError):
            self.remove()
        self.assertIsNotNone(self.store.pending(self.profile))
        self.assertTrue(self.store.pending(self.profile)['cleanup_restart_evidence']['project_running'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_new_terminals_without_a_changed_kernel_still_require_restart_proof(self):
        self.first_postboot_package_removal_fixture()
        self.remote.boot = '11111111-1111-1111-1111-111111111111'
        proof = self.store.pending(self.profile)['cleanup_boot_proof']
        with self.assertRaises(UserError):
            self.remove()
        observed = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertFalse(observed['kernel_changed'])
        self.assertFalse(observed.get('allow_opaque', False))
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], proof)
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_services_finish_after_one_restart_with_opaque_processes(self):
        self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'], ['process-idle-unverified'])
        self.reboot()
        result = self.remove()
        self.assertTrue(result['verified_clean'], result)
        self.assertTrue(result['empty_service_dirs_retained'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(self.vendor_removals())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_service_only_restart_finishes_with_foreign_app_and_survives_host_interruption(self):
        cmdline = self.terminal_service_restart_fixture(helper_tree=False)
        cmdline.chmod(0)
        self.addCleanup(cmdline.chmod, 0o600)
        self.remote.apps.add('org.example.keep')
        self.assertTrue(self.remove()['restart_required'])
        first = self.store.pending(self.profile)['cleanup_boot_proof']
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], first)
        self.reboot()
        with patch.object(self.store, 'finish_clean_removal', side_effect=OSError('fixture host interruption')):
            with self.assertRaises(OSError):
                self.remove()
        self.assertEqual(self.store.pending(self.profile)['stage'], 'verified-clean')
        self.assertTrue(self.store.pending(self.profile)['cleanup_helper_kernel_changed'])
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIn('org.example.keep', self.remote.apps)
        self.assertFalse(self.vendor_removals())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_service_restart_still_rejects_visible_project_process_and_missing_proc(self):
        cmdline = self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        self.reboot()
        cmdline.write_bytes(b'com.gathin.tvhome.renewal\0')
        with self.assertRaises(UserError):
            self.remove()
        self.assertIsNotNone(self.store.pending(self.profile))
        cmdline.write_bytes(b'/usr/bin/node\0-e\0opaque\0')
        proc = self.root / 'proc'
        proc.rename(self.root / 'hidden-proc')
        try:
            result = self.remove()
        except UserError:
            pass
        else:
            self.assertIsNot(result.get('verified_clean'), True)
        self.assertIsNotNone(self.store.pending(self.profile))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_restart_with_previous_install_does_not_request_another_boot(self):
        self.terminal_service_restart_fixture()
        self.store.checkpoint(self.profile, previous={'action': 'install', 'stage': 'pending'})
        self.assertTrue(self.remove()['restart_required'])
        self.reboot()
        result = self.remove()
        self.assertTrue(result['verified_clean'], result)
        self.assertIsNone(self.store.pending(self.profile))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_restart_with_settled_cancellation_and_resident_history_finishes(self):
        self.terminal_service_restart_fixture()
        original = self.cleanup._device
        def observation(installer, action, **options):
            value = original(installer, action, **options)
            if action == 'inventory':
                value.update(resident_installer=True, cancellation={'package_pending': False,
                    'eim_pending': False, 'launch_pending': False, 'closed': True})
            return value
        with patch.object(self.cleanup, '_device', side_effect=observation):
            self.assertTrue(self.remove()['restart_required'])
            self.reboot()
            result = self.remove()
        self.assertTrue(result['verified_clean'], result)

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_unavailable_proc_after_observed_restart_does_not_rearm_boot_proof(self):
        self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        proof = self.store.pending(self.profile)['cleanup_boot_proof']
        self.reboot()
        (self.root / 'proc').rename(self.root / 'hidden-proc')
        with self.assertRaises(UserError) as blocked:
            self.remove()
        self.assertEqual(blocked.exception.reason_code, 'cleanup-check-failed')
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], proof)
        from cytv import diagnostics
        report = json.loads(diagnostics.create_report(self.store, 'uninstall', self.profile,
                            'uninstall', blocked.exception).read_text())
        evidence = report['removal']['restart_evidence']
        self.assertTrue(evidence['kernel_changed'])
        self.assertFalse(evidence['proc_enumerated'])
        self.assertEqual(evidence['decision'], 'observation-blocked')

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_lost_marker_without_kernel_change_is_reported_without_rearming(self):
        self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        proof = self.store.pending(self.profile)['cleanup_boot_proof']
        self.boot_marker().unlink()
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], proof)
        observed = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertTrue(observed['boot_probe_returned'])
        self.assertTrue(observed['restart_observed'])
        self.assertFalse(observed['kernel_changed'])
        self.assertEqual(observed['decision'], 'observation-blocked')

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_same_boot_reports_opaque_reason_and_keeps_original_baseline(self):
        self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        proof = self.store.pending(self.profile)['cleanup_boot_proof']
        with self.assertRaises(UserError):
            self.remove()
        saved = self.store.pending(self.profile)
        self.assertEqual(saved['cleanup_boot_proof'], proof)
        observed = saved['cleanup_restart_evidence']
        self.assertTrue(observed['opaque_interpreter'])
        self.assertFalse(observed['process_cmdline_unreadable'])
        self.assertTrue(observed['proc_enumerated'])
        self.assertFalse(observed['kernel_changed'])
        self.assertEqual(observed['decision'], 'awaiting-restart')

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_unsettled_original_configuration_stays_blocking(self):
        self.terminal_service_restart_fixture()
        self.store.checkpoint(self.profile, previous={'action': 'install', 'stage': 'pending',
                              'observer_operation': 'a' * 32})
        original = self.cleanup._device
        def observation(installer, action, **options):
            value = original(installer, action, **options)
            if action == 'inventory':
                value['cancellation'] = {'eim_pending': True}
            return value
        with patch.object(self.cleanup, '_device', side_effect=observation):
            result = self.remove()
        self.assertTrue(result['restart_required'])
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_triggers'],
                         ['original-configuration-unverified'])
        self.assertFalse(self.vendor_removals())

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_late_process_observation_failure_is_reported_and_retry_rechecks_it(self):
        self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        self.reboot()
        proc = self.root / 'proc'
        hidden = self.root / 'hidden-proc'
        original = self.cleanup._device
        def observation(installer, action, **options):
            if action == 'history' and proc.exists():
                proc.rename(hidden)
            return original(installer, action, **options)
        with patch.object(self.cleanup, '_device', side_effect=observation), self.assertRaises(UserError):
            self.remove()
        saved = self.store.pending(self.profile)
        self.assertEqual(saved['stage'], 'verified-clean')
        self.assertEqual(saved['cleanup_restart_evidence']['phase'], 'finish-readback')
        self.assertEqual(saved['cleanup_restart_evidence']['decision'], 'observation-blocked')
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_evidence']['decision'], 'observation-blocked')
        hidden.rename(proc)
        self.assertTrue(self.remove()['verified_clean'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_process_diagnostic_flags_distinguish_unreadable_cmdline_and_links(self):
        cmdline = self.terminal_service_restart_fixture()
        cmdline.chmod(0)
        self.addCleanup(cmdline.chmod, 0o600)
        observed = self.cleanup._device(self.installer, 'idle', guard=True)
        self.assertTrue(observed['process_cmdline_unreadable'])
        self.assertFalse(observed['opaque_interpreter'])
        cmdline.chmod(0o600)
        cmdline.write_bytes(b'/usr/bin/unrelated\0')
        self.remote.transform = lambda code: (
            'var originalLink=require("fs").readlinkSync;require("fs").readlinkSync=function(p){'
            'if(/987654\\/(exe|cwd)$/.test(p)){var e=new Error("fixture");e.code="EACCES";throw e;}'
            'return originalLink(p);};' + code)
        observed = self.cleanup._device(self.installer, 'idle', guard=True)
        self.assertFalse(observed['process_cmdline_unreadable'])
        self.assertTrue(observed['process_links_unreadable'])
        self.assertFalse(observed['idle'])

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_restart_diagnostic_is_not_authority_and_failed_probe_has_a_phase(self):
        self.terminal_service_restart_fixture()
        self.assertTrue(self.remove()['restart_required'])
        self.store.checkpoint(self.profile, cleanup_restart_evidence={
            'kernel_changed': True, 'decision': 'completed', 'terminal_cleanup': True})
        with self.assertRaises(UserError):
            self.remove()
        observed = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertFalse(observed['kernel_changed'])
        self.assertEqual(observed['decision'], 'awaiting-restart')
        original = self.cleanup._device
        def failed_probe(installer, action, **options):
            if action == 'boot-probe':
                raise UserError('fixture probe failure')
            return original(installer, action, **options)
        with patch.object(self.cleanup, '_device', side_effect=failed_probe), self.assertRaises(UserError):
            self.remove()
        observed = self.store.pending(self.profile)['cleanup_restart_evidence']
        self.assertEqual(observed['phase'], 'boot-probe')
        self.assertEqual(observed['proof_kind'], 'volatile-marker')
        self.assertFalse(observed['boot_probe_returned'])
        self.assertEqual(observed['decision'], 'observing')

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_helper_reboots_once_and_can_restore_stock_without_saved_pairing(self):
        app = self.cleanup.APPS[0]
        helper = self.root / 'developer/apps/usr/palm/applications' / app
        state = helper / 'state'
        state.mkdir(parents=True)
        helper.chmod(0o555)
        self.addCleanup(helper.chmod, 0o755)
        opaque = self.root / 'proc/987654'
        opaque.mkdir(parents=True)
        cmdline = opaque / 'cmdline'
        cmdline.write_bytes(b'/usr/bin/node\0-e\0opaque\0')
        self.store.begin(self.profile, 'uninstall')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
        self.legacy_home()
        self.assertTrue(self.remove()['restart_required'])
        self.assertEqual(list(state.iterdir()), [])
        with self.assertRaises(UserError) as same_boot:
            self.remove()
        self.assertEqual(same_boot.exception.reason_code, 'restart-unverified')
        self.assertEqual(list(state.iterdir()), [])

        self.reboot()
        from cytv.errors import TVRejected
        original = self.remote.luna
        attempted = []
        reply = {'returnValue': True, 'appId': 'org.foreign.app'}

        def luna(uri, payload, **options):
            if uri.endswith('/getForegroundAppInfo'):
                raise TVRejected('Denied', {'returnValue': False, 'errorCode': -1}, uri)
            if uri.endswith('/launch') and payload['id'] == 'com.webos.app.livetv':
                attempted.append(payload['id'])
                return reply
            return original(uri, payload, **options)

        self.remote.luna = luna
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'controls-unverified')
        self.assertIsNotNone(self.store.pending(self.profile))

        # Positive launch proof cannot cover an observed surviving Helper.
        reply['appId'] = 'com.webos.app.livetv'
        cmdline.write_bytes((app + '\0').encode())
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'controls-unverified')
        self.assertIsNotNone(self.store.pending(self.profile))
        cmdline.write_bytes(b'/usr/bin/node\0-e\0opaque\0')

        checkpoint = self.store.checkpoint

        def interrupt(profile, **fields):
            if fields.get('stage') == 'verified-clean':
                raise OSError('fixture host interruption after retiring the boot marker')
            checkpoint(profile, **fields)

        with patch.object(self.store, 'checkpoint', side_effect=interrupt), self.assertRaises(OSError):
            self.remove()
        result = self.remove()
        self.assertTrue(result['verified_clean'])
        self.assertTrue(result['empty_helper_dirs_retained'])
        self.assertEqual(list(state.iterdir()), [])
        self.assertEqual(attempted, ['com.webos.app.livetv'] * 3)
        self.assertFalse(self.vendor_removals())
        self.assertIsNone(self.store.pending(self.profile))

    @unittest.skipIf(getattr(os, 'getuid', lambda: -1)() == 0, 'unprivileged SDK model')
    def test_terminal_helper_with_no_process_listing_stays_pending_after_reboot(self):
        app = self.cleanup.APPS[0]
        helper = self.root / 'developer/apps/usr/palm/applications' / app
        (helper / 'state').mkdir(parents=True)
        helper.chmod(0o555)
        self.addCleanup(helper.chmod, 0o755)
        proc = self.root / 'proc'
        (proc / '987654').mkdir(parents=True)
        (proc / '987654/cmdline').write_bytes(b'/bin/sh\0opaque\0')
        self.store.begin(self.profile, 'uninstall')
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, stage='private-cleanup', removals={app: 'terminal'})
        proc.rename(self.root / 'hidden-proc')
        self.assertTrue(self.remove()['restart_required'])
        self.reboot()
        with self.assertRaises(UserError) as blocked:
            self.remove()
        self.assertEqual(blocked.exception.reason_code, 'cleanup-check-failed')
        self.assertEqual(self.store.pending(self.profile)['cleanup_restart_evidence']['decision'], 'observation-blocked')
        self.assertIsNotNone(self.store.pending(self.profile))
        self.assertEqual(list((helper / 'state').iterdir()), [])
        self.assertFalse(self.vendor_removals())

    def test_sweep_permission_denial_without_a_scope_keeps_the_cleanup_error(self):
        with self.assertRaises(UserError) as caught:
            self.cleanup._check_access({
                'root_present': [], 'blocked': [{'reason': 'permission-denied', 'developer_path': True}],
            }, action='sweep', guard=True)
        self.assertEqual(caught.exception.reason_code, 'cleanup-check-failed')
        self.assertEqual(caught.exception.no_root_cleanup, {'action': 'sweep', 'blocked_areas': []})

    def test_legacy_vendor_rejection_keeps_the_actual_failure(self):
        app, source, _ = self.legacy_package()
        independent = self.cleanup.APPS[2]
        self.remote.apps.add(independent)
        self.remote.reject = {'returnValue':False,'errorCode':-102}
        with self.assertRaises(TVRejected) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code,'removal-failed')
        self.assertEqual(self.vendor_removals(),[app,independent])
        self.assertEqual(self.store.pending(self.profile)['removals'],{independent:'terminal'})
        self.assertTrue(source.exists())
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(),[app,independent,app])

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK model')
    def test_unsearchable_legacy_parent_never_nominates_a_target_or_verifies_absence(self):
        self.legacy_paths()
        for real_leaf in (False, True):
            with self.subTest(real_leaf=real_leaf):
                apps = self.root/'developer/apps/usr/palm/applications'
                apps.mkdir(parents=True,exist_ok=True)
                if real_leaf:
                    (apps/self.cleanup.APPS[1]).mkdir()
                apps.chmod(0)
                try:
                    with self.assertRaises(UserError) as caught:
                        self.remove()
                    self.assertEqual(caught.exception.reason_code,'cleanup-check-failed')
                    self.assertEqual(self.vendor_removals(),[])
                    self.assertFalse(self.store.pending(self.profile).get('cleanup_boot_proof'))
                finally:
                    apps.chmod(0o755)

    def test_legacy_exact_sam_can_nominate_but_different_path_cannot(self):
        public = self.legacy_paths()
        app = self.cleanup.APPS[1]
        self.remote.legacy_vendor.add(app)
        info = {'id':app,'folderPath':'/usr/palm/applications/'+app}
        self.remote.sam[app] = {'returnValue':True,'appId':app,'appInfo':info}
        with self.assertRaises(UserError):
            self.remove()
        self.assertEqual(self.vendor_removals(),[])
        info['folderPath'] = '/media/developer/apps/usr/palm/applications/'+app
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(),[app])
        self.assertTrue(public.exists())

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK model')
    def test_unsearchable_legacy_registry_is_only_an_audit_limit(self):
        public = self.legacy_paths()
        public.parent.chmod(0)
        self.addCleanup(public.parent.chmod, 0o755)
        app = self.cleanup.APPS[0]
        self.remote.apps.add(app)
        result = self.remove()
        self.assertTrue(result['verified_clean'])
        self.assertTrue(result['legacy_registrations_unverified'])
        self.assertEqual(self.vendor_removals(), [app])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [app])

    def test_legacy_protected_footprint_does_not_override_conflicting_sam(self):
        app, source, registration = self.legacy_package()
        info = {'id':app, 'folderPath':'/usr/palm/applications/'+app}
        self.remote.sam = {app:{'returnValue':True, 'appId':app, 'appInfo':info}}
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'cleanup-check-failed')
        self.assertEqual(self.vendor_removals(), [])
        self.assertTrue(source.exists())
        self.assertTrue(registration.exists())
        self.remote.sam = None
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [app])

    def test_legacy_exact_sam_still_verifies_removal_if_public_view_disappears(self):
        public = self.legacy_paths()
        app = self.cleanup.APPS[1]
        info = {'id':app, 'folderPath':'/media/developer/apps/usr/palm/applications/'+app}
        self.remote.sam[app] = {'returnValue':True, 'appId':app, 'appInfo':info}
        original = self.remote.luna

        def luna(uri, body, **options):
            reply = original(uri, body, **options)
            if uri.endswith('/dev/remove'):
                public.rmdir()
            return reply

        self.remote.luna = luna
        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertEqual(caught.exception.reason_code, 'cleanup-check-failed')
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['removals'], {app:'terminal'})
        self.assertEqual(pending['removal_failure_phase'], 'removal-terminal-unknown')
        self.assertEqual(pending['removal_reason'], 'cleanup-check-failed')
        with self.assertRaises(UserError):
            self.remove()  # A positive exact result still matters on retry.
        self.remote.sam.clear()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [app])

    def test_legacy_vanished_public_view_is_audited_after_supported_removal(self):
        public = self.legacy_paths()
        app = self.cleanup.APPS[1]
        info = {'id':app, 'folderPath':'/media/developer/apps/usr/palm/applications/'+app}
        self.remote.sam[app] = {'returnValue':True, 'appId':app, 'appInfo':info}
        original = self.remote.luna

        def luna(uri, body, **options):
            reply = original(uri, body, **options)
            if uri.endswith('/dev/remove'):
                public.rmdir()
                self.remote.sam = None
            return reply

        self.remote.luna = luna
        result = self.remove()
        self.assertTrue(result['verified_clean'])
        self.assertTrue(result['legacy_registrations_unverified'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual(self.vendor_removals(), [app])

    def test_legacy_first_vendor_rejection_survives_later_independent_disconnect(self):
        from cytv import diagnostics

        app, source, _ = self.legacy_package()
        independent = self.cleanup.APPS[2]
        self.remote.apps.add(independent)
        self.remote.reject = {'returnValue':False, 'errorCode':-102, 'errorText':'vendor-private-text'}
        self.remote.cut = independent
        goal = self.store.request_clean_removal(self.profile)['removal_operation']
        # Locate the original install's failure independently of cleanup.
        self.store.checkpoint(self.profile, previous={'action':'install', 'stage':'install-packages'})
        self.store = self.installer.store = Store(self.store.root)

        with self.assertRaises(UserError) as caught:
            self.remove()
        self.assertIn('connection to the tv was lost', str(caught.exception).lower())
        pending = self.store.pending(self.profile)
        self.assertEqual(pending['removals'], {independent:'submitted'})
        self.assertEqual(pending['removal_operation'], goal)
        path = diagnostics.create_report(self.store, 'uninstall', self.profile, 'uninstall', caught.exception)
        value = json.loads(path.read_text())
        self.assertIsNone(value['first_failure'])
        rejection, = value['intermediate_failures']
        self.assertEqual(rejection['luna']['error_code'], -102)
        self.assertEqual(rejection['luna']['operation'], 'package-remove')
        self.assertNotIn('vendor-private-text', path.read_text())
        self.assertTrue(source.exists())
        self.assertTrue(self.remove()['verified_clean'])
        self.assertEqual(self.vendor_removals(), [app, independent, app])

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK model')
    def test_legacy_post_terminal_registration_needs_exposed_absence(self):
        for transition in ('hidden-before-observation', 'hidden-after-observation', 'cleared-then-hidden'):
            with self.subTest(transition=transition):
                case = SimpleRemoval()
                case.setUp()
                try:
                    case.legacy_registration_visibility_history(transition)
                finally:
                    case.doCleanups()

    def legacy_registration_visibility_history(self, transition):
        app, source, registration = self.legacy_package()
        independent = self.cleanup.APPS[2]
        self.remote.apps.add(independent)
        self.remote.leave_registration = True
        original_luna = self.remote.luna
        original_device = self.cleanup._device
        ancestor = registration.parent.parent
        self.addCleanup(ancestor.chmod, 0o755)
        saw_survivor = False
        terminal = False
        scope = 'registration ' + registration.name

        def luna(uri, payload, **kwargs):
            nonlocal terminal
            reply = original_luna(uri, payload, **kwargs)
            if uri.endswith('/dev/remove') and payload['id'] == app:
                self.assertEqual(reply['details']['state'], 'removed')
                terminal = True
                if transition == 'hidden-before-observation':
                    ancestor.chmod(0)
            return reply

        def device(installer, action, **options):
            nonlocal saw_survivor
            reply = original_device(installer, action, **options)
            if action == 'inventory' and terminal and scope in reply['present'] and not saw_survivor:
                saw_survivor = True
                if transition == 'hidden-after-observation':
                    ancestor.chmod(0)
                elif transition == 'cleared-then-hidden':
                    registration.parent.chmod(0o755)
            if action == 'sweep' and transition == 'cleared-then-hidden':
                self.assertFalse(registration.exists())
                ancestor.chmod(0)
            return reply

        self.remote.luna = luna
        goal = self.store.request_clean_removal(self.profile)['removal_operation']
        try:
            with patch.object(self.cleanup, '_device', side_effect=device):
                if transition == 'hidden-after-observation':
                    with self.assertRaises(UserError) as caught:
                        self.remove()
                    self.assertEqual(caught.exception.reason_code, 'cleanup-check-failed')
                    self.assertEqual(caught.exception.no_root_cleanup['blocked_areas'], ['ls2-registration'])
                    pending = self.store.pending(self.profile)
                    self.assertEqual(pending['removal_operation'], goal)
                    self.assertEqual(pending['removals'], {app:'terminal', independent:'terminal'})
                else:
                    result = self.remove()
                    self.assertTrue(result['verified_clean'])
                    self.assertTrue(result['legacy_registrations_unverified'])
        finally:
            ancestor.chmod(0o755)
        self.assertFalse(source.exists())
        self.assertEqual(saw_survivor, transition != 'hidden-before-observation')
        self.assertEqual(registration.is_file(), transition != 'cleared-then-hidden')
        if transition == 'hidden-after-observation':
            self.store = self.installer.store = Store(self.store.root)
            registration.parent.chmod(0o755)
            self.assertTrue(self.remove()['verified_clean'])
            self.assertFalse(registration.exists())
        finished = json.loads((self.store.device_dir(self.profile)/'clean-removal.json').read_text())
        self.assertEqual(finished['removal_operation'], goal)
        self.assertEqual(self.vendor_removals(), [app, independent])

    def test_previous_cleanup_package_is_removed_as_a_registered_app(self):
        app = 'com.local.nativehome'
        info = {'id': app, 'title': 'Clean Your TV cleanup', 'visible': False}
        self.own_file('apps/usr/palm/applications/' + app + '/appinfo.json', json.dumps(info))
        self.remote.apps.add(app)
        self.remote.os_cleanup = True
        self.store.request_clean_removal(self.profile)
        self.store.checkpoint(self.profile, cleanup_carriers={app: 'installed'})

        result = self.remove()
        if result['restart_required']:
            self.reboot()
            result = self.remove()

        self.assertTrue(result['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertEqual([(uri.rsplit('/', 1)[-1], body['id']) for uri, body in self.remote.calls
                          if uri.endswith(('/dev/install', '/dev/remove'))], [('remove', app)])

    def test_controller_stop_finishes_before_its_files_are_removed(self):
        native=self.own_file('apps/usr/palm/applications/com.local.nativehome/native.js',
            "var fs=require('fs'),p=__dirname+'/state/';fs.writeFileSync(p+'controller.pid',String(process.pid));"
            "setInterval(function(){if(fs.existsSync(p+'control.json')){setTimeout(function(){"
            "var proc=require('path').dirname(process.argv[2])+'/proc/'+process.pid;"
            "fs.writeFileSync(process.argv[2],'keys released');fs.unlinkSync(p+'controller.pid');"
            "fs.unlinkSync(proc+'/cmdline');fs.rmdirSync(proc);process.exit(0);},250);}},50);")
        state=native.parent/'state';state.mkdir();released=self.root/'released'
        child=subprocess.Popen([shutil.which('node'),str(native),str(released)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def retire():
            if child.poll() is None:child.kill()
            child.wait(timeout=3)
        self.addCleanup(retire)
        deadline=time.monotonic()+5
        while not (state/'controller.pid').exists() and time.monotonic()<deadline:time.sleep(.01)
        self.assertTrue((state/'controller.pid').exists())
        proc=self.root/'proc'/str(child.pid);proc.mkdir(parents=True);(proc/'cmdline').write_text(str(native)+'\0')
        self.remote.transform=lambda code:code.replace("var base=", "if(input.action==='sweep'&&!fs.existsSync("+json.dumps(str(released))+"))throw Error('cleanup before keys released');var base=")
        self.assertTrue(self.remove()['verified_clean'])
        child.wait(timeout=3);self.assertEqual(released.read_text(),'keys released');self.assertFalse(native.exists())

    def test_unresponsive_controller_times_out_before_file_deletion(self):
        pid=self.own_file('apps/usr/palm/applications/com.local.nativehome/state/controller.pid',str(os.getpid()))
        proc=self.root/'proc'/str(os.getpid());proc.mkdir(parents=True);(proc/'cmdline').write_text(str(pid.parent.parent/'native.js')+'\0')
        self.remote.transform=lambda code:code.replace('Date.now()+8000','Date.now()+100')
        with self.assertRaisesRegex(UserError, 'process did not stop'):
            self.remove()
        self.assertTrue(pid.exists())
        self.assertFalse(self.boot_marker().exists())
        self.assertFalse(any(uri.endswith('/dev/remove') for uri, _ in self.remote.calls))
        pid.unlink();shutil.rmtree(proc);self.assertTrue(self.remove()['verified_clean'])

    def test_saved_verified_restart_does_not_create_another_marker_for_opaque_process(self):
        proc=self.root/'proc/123';proc.mkdir(parents=True)
        (proc/'cmdline').write_bytes(b'/usr/bin/node\0-e\0')
        self.remote.transform=lambda code:code.replace('Date.now()+8000','Date.now()+100')
        self.remove();marker=self.boot_marker()
        proof=self.store.pending(self.profile)['cleanup_boot_proof']
        with marker.open('rb'):
            marker.unlink()
            self.store.checkpoint(self.profile, cleanup_boot_verified=True)
            self.remote.cut_boot_create=True
            for _ in range(2):
                with self.assertRaises(UserError) as blocked:
                    self.remove()
                self.assertEqual(blocked.exception.reason_code, 'cleanup-check-failed')
                self.assertFalse(marker.exists())
                self.assertEqual(self.store.pending(self.profile)['cleanup_boot_proof'], proof)
            self.assertTrue(self.remote.cut_boot_create)  # No boot-create was attempted.
        shutil.rmtree(proc)
        self.assertTrue(self.remove()['verified_clean'])

    def test_stale_pid_of_foreign_process_does_not_force_endless_restart(self):
        pid=self.own_file('apps/usr/palm/applications/com.local.nativehome/state/controller.pid',str(os.getpid()))
        proc=self.root/'proc'/str(os.getpid());proc.mkdir(parents=True);(proc/'cmdline').write_text('/usr/bin/foreign\0')
        self.assertTrue(self.remove()['verified_clean']);self.assertFalse(pid.exists())

    def test_legacy_writable_helper_state_is_stopped_and_removed(self):
        key=self.own_file('apps/usr/palm/applications/com.local.nativehome/state/ssap-key.json','private')
        key.parent.chmod(0o777)
        self.assertTrue(self.remove()['restart_required'])
        self.assertFalse(key.exists())
        self.reboot();self.assertTrue(self.remove()['verified_clean'])

    @unittest.skipIf(getattr(os,'getuid',lambda:-1)()==0,'unprivileged SDK permission model')
    def test_registered_packages_use_os_removal_for_protected_namespaces(self):
        self.remote.os_cleanup=True
        (self.root/'proc').mkdir()
        for kind,name,mode in [('applications','com.local.nativehome',0o555),
                               ('applications','com.local.nativehome',0o000),
                               ('applications','com.local.nativehome/state',0o555),
                               ('services','com.local.nativehome.service',0o000),
                               ('packages','com.local.nativehome',0o555)]:
            with self.subTest(kind=kind,mode=mode):
                self.store.begin(self.profile,'install');self.store.finish(self.profile)
                own=self.own_file('apps/usr/palm/'+kind+'/'+name+'/private.json','partial NoRoot data')
                directory=own.parent;directory.chmod(mode)
                self.addCleanup(lambda p=directory:p.chmod(0o755) if p.exists() else None)
                foreign=self.own_file('apps/usr/palm/'+kind+'/org.foreign/keep.json','preserve')
                self.remote.apps={'com.local.nativehome'}
                start=len(self.remote.calls)
                self.assertTrue(self.remove()['verified_clean'])
                self.assertFalse(directory.exists());self.assertEqual(foreign.read_text(),'preserve')
                calls=self.remote.calls[start:]
                self.assertEqual(sum(uri.endswith('/dev/install') for uri,_ in calls),0)
                self.assertEqual(sum(uri.endswith('/dev/remove') for uri,_ in calls),1)

    def test_legacy_state_symlink_does_not_write_into_foreign_directory(self):
        foreign=self.root/'foreign';foreign.mkdir();(foreign/'keep').write_text('preserve')
        app=self.root/'developer/apps/usr/palm/applications/com.local.nativehome';app.mkdir(parents=True)
        (app/'state').symlink_to(foreign,target_is_directory=True)
        with self.assertRaises(UserError):self.remove()
        self.assertEqual(sorted(p.name for p in foreign.iterdir()),['keep'])

    def test_cleanup_repairs_firmware_expanded_stop_without_clearing_latch(self):
        marker = self.own_file('apps/usr/palm/applications/com.local.nativehome/state/blocked', 'stopped')
        directory = marker.parent
        generation = directory / 'stop-generation'
        generation.write_text('I' + 'a' * 32)
        for path in (directory, marker, generation):
            os.chown(path, -1, os.getgid())
            path.chmod(0o777)
        original_inode = marker.stat().st_ino
        result = self.cleanup._device(self.installer, 'stop')
        self.assertEqual(result['blocked'], [])
        self.assertFalse(result['controller_running'])
        self.assertEqual(marker.stat().st_ino, original_inode)
        self.assertEqual(marker.read_text(), 'stopped')
        self.assertRegex(generation.read_text(), r'^S[a-f0-9]{32}$')
        self.assertEqual(generation.stat().st_mode & 0o777, 0o664)
        self.assertEqual(directory.stat().st_mode & 0o777, 0o770)

    def test_original_removal_finishes_after_firmware_expands_stop_on_cold_boot(self):
        app = 'com.local.nativehome'
        self.remote.apps = {app}
        self.remote.broken_service = True
        self.own_file('apps/usr/palm/services/' + app + '.service/service.js', 'published source')
        marker = self.own_file('apps/usr/palm/applications/' + app + '/state/blocked', 'stopped')
        self.seed_pending_restart()
        self.cleanup._device(self.installer, 'stop')
        self.assertIsNotNone(self.store.pending(self.profile))
        generation = marker.parent / 'stop-generation'
        for path in (marker.parent, marker, generation):
            os.chown(path, -1, os.getgid())
            path.chmod(0o777)
        self.reboot()
        self.assertTrue(self.remove()['verified_clean'])
        self.assertIsNone(self.store.pending(self.profile))
        self.assertFalse(marker.exists())
        self.assertEqual(sum(uri.endswith('/dev/remove') for uri, _ in self.remote.calls), 1)

    def test_cleanup_stop_always_advances_generation_even_with_existing_latch(self):
        marker=self.own_file('apps/usr/palm/applications/com.local.nativehome/state/blocked','stopped')
        self.cleanup._device(self.installer,'stop')
        generation=marker.parent/'stop-generation'
        self.assertTrue(generation.exists())
        first=generation.read_text()
        self.assertRegex(first,r'^S[a-f0-9]{32}$')
        self.cleanup._device(self.installer,'stop')
        self.assertNotEqual(generation.read_text(),first)
        self.assertEqual(marker.read_text(),'stopped')
