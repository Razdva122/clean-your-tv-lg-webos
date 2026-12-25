import json
import unittest
from unittest.mock import Mock, patch

from cytv import root_pc_update, root_profile_inspector
from cytv.errors import UserError


class RootComputerUpdateTests(unittest.TestCase):
    def setUp(self):
        self.installer = Mock()
        self.installer.profile = {'edition': 'root'}
        self.installer.store.pending.return_value = None
        self.installer.native_root_present.return_value = False
        self.offer = {'edition': 'root', 'release': 'v1.32.0', 'canInstall': True,
                      'components': [{'name': 'root', 'installed': '0.27.0', 'version': '0.28.0'}]}
        self.profile = {'schema': 1, 'inventory': {}, 'config': {}, 'settings': {'tvhome.language': 'ru'}}
        self.tx = {'id': 'a' * 32, 'edition': 'root', 'release': 'v1.32.0', 'phase': 'preparing'}
        self.done = dict(self.tx, phase='complete', homeResumePhase='complete', homeResume={'status': 'restored'})

    def run_update(self, calls, *, installed=True, capture=None, approve=lambda _: True):
        with patch.object(root_pc_update, '_supervisor_present', return_value=installed), \
             patch.object(root_pc_update, '_status_call', side_effect=calls) as call, \
             patch.object(root_pc_update, '_capture', return_value=capture or self.profile) as read, \
             patch.object(root_pc_update, '_installed_root', side_effect=['0.27.0', '0.28.0']), \
             patch.object(root_pc_update.time, 'sleep'):
            result = root_pc_update.update(self.installer, approve)
            return result, call, read

    def test_prepared_system_checks_and_submits_the_actual_profile(self):
        result, calls, _ = self.run_update([None, self.offer, self.tx, self.done])
        self.installer.enable_system_updates.assert_not_called()
        self.assertEqual(result['phase'], 'complete')
        self.assertEqual([x.args[1] for x in calls.call_args_list], ['status', 'check', 'install', 'status'])
        self.assertEqual(calls.call_args_list[2].args[2],
                         {'edition': 'root', 'release': 'v1.32.0', 'profile': self.profile})

    def test_resumes_monitoring_an_existing_transaction_without_submitting(self):
        result, calls, read = self.run_update([self.tx, self.tx, self.done])
        self.assertEqual(result['id'], self.tx['id'])
        self.assertEqual([x.args[1] for x in calls.call_args_list], ['status', 'wake', 'status'])
        read.assert_not_called()
        self.installer.enable_system_updates.assert_not_called()

    def test_declined_offer_submits_nothing(self):
        result, calls, read = self.run_update([None, self.offer], approve=lambda _: False)
        self.assertEqual(result['phase'], 'cancelled')
        self.assertEqual([x.args[1] for x in calls.call_args_list], ['status', 'check'])
        read.assert_not_called()

    def test_lost_submission_without_a_reservation_does_not_send_twice(self):
        with patch.object(root_pc_update, '_supervisor_present', return_value=True), \
             patch.object(root_pc_update, '_status_call', side_effect=[None, self.offer, UserError('lost'), None]) as call, \
             patch.object(root_pc_update, '_installed_root', return_value='0.27.0'), \
             patch.object(root_pc_update, '_capture', return_value=self.profile):
            with self.assertRaisesRegex(UserError, 'lost'):
                root_pc_update.update(self.installer, lambda _: True)
        self.assertEqual([x.args[1] for x in call.call_args_list], ['status', 'check', 'install', 'status'])
        self.installer.store.begin.assert_not_called()

    def test_non_root_cannot_prepare_or_submit(self):
        self.installer.profile = {'edition': 'no-root'}
        with self.assertRaises(UserError):
            self.run_update([], installed=False)
        self.installer.enable_system_updates.assert_not_called()

    def test_compositor_cannot_request_a_standard_offer_or_prepare_a_supervisor(self):
        self.installer.native_root_present.return_value = True
        with patch.object(root_pc_update, '_supervisor_present') as supervisor, \
                self.assertRaisesRegex(UserError, 'unavailable'):
            root_pc_update.update(self.installer, self.fail)
        supervisor.assert_not_called()
        self.installer.store.begin.assert_not_called()

    def test_standalone_uses_the_existing_separate_preparation_action(self):
        with self.assertRaisesRegex(UserError, 'Prepare System Updater'):
            self.run_update([], installed=False)
        self.installer.enable_system_updates.assert_not_called()

    def test_lost_reply_wakes_the_observed_original_reservation(self):
        result, calls, _ = self.run_update([None, self.offer, UserError('lost'), self.tx, self.tx, self.done])
        self.assertEqual(result['phase'], 'complete')
        self.assertEqual([x.args[1] for x in calls.call_args_list], ['status', 'check', 'install', 'status', 'wake', 'status'])
        self.assertEqual(calls.call_args_list[4].args[2], {'transaction': self.tx['id']})

    def test_completed_package_does_not_hide_failed_root_home_readback(self):
        failed = dict(self.done, homeResume={'status': 'failed'})
        with self.assertRaises(UserError):
            self.run_update([None, self.offer, self.tx, failed])
        self.installer.store.finish.assert_not_called()

    def test_only_unique_exact_bound_home_page_is_usable(self):
        app = root_pc_update.package.ROOT_APP
        origin = 'file:///media/developer/apps/usr/palm/applications/' + app + '/index.html'
        row = {'type': 'page', 'url': origin, 'webSocketDebuggerUrl': 'ws://localhost:9998/devtools/page/01'}
        self.assertEqual(root_profile_inspector._page([row], app), (origin, '/devtools/page/01'))
        for entries in ([row, row], [dict(row, url=origin + '?copy')], [dict(row, type='iframe')],
                        [dict(row, url=origin.replace(app, 'com.gathin.tvhome'))],
                        [dict(row, url='https://example.com/' + app + '/index.html')],
                        [dict(row, webSocketDebuggerUrl='ws://localhost:9998/devtools/browser/a')]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                root_profile_inspector._page(entries, app)

    def test_existing_ssh_channels_carry_only_the_fixed_inspector_operation(self):
        from http.client import parse_headers
        import socket
        from concurrent.futures import ThreadPoolExecutor
        from websockets.server import ServerProtocol
        from websockets.sync.server import ServerConnection

        app = root_pc_update.package.ROOT_APP
        origin = 'file:///media/developer/apps/usr/palm/applications/' + app + '/index.html'

        def catalog(sock):
            with sock, sock.makefile('rb') as request:
                # The C3 inspector closes an HTTP/1.0 request without a response.
                if request.readline(256) != b'GET /json/list HTTP/1.1\r\n':
                    return
                headers = parse_headers(request)
                self.assertEqual(headers['Host'], 'localhost:9998')
                self.assertEqual(headers['Connection'], 'close')
                data = json.dumps([{'type':'page','url':origin,
                                    'webSocketDebuggerUrl':'ws://untrusted.invalid:9998/devtools/page/01'}]).encode()
                sock.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(data)).encode()+b'\r\n\r\n'+data)

        def page(sock):
            with sock:
                connection = ServerConnection(sock, ServerProtocol(), ping_interval=None, close_timeout=1)
                connection.handshake(timeout=2)
                self.assertEqual(connection.request.path,'/devtools/page/01')
                with connection:
                    get_window = json.loads(connection.recv(timeout=2))
                    self.assertEqual(get_window['params'], {'expression':'window'})
                    connection.send(json.dumps({'id':1,'result':{'result':{'className':'Window','objectId':'test'}}}))
                    operation = json.loads(connection.recv(timeout=2))
                    self.assertEqual(operation['method'],'Runtime.callFunctionOn')
                    self.assertEqual(operation['params']['functionDeclaration'],root_pc_update._ROOT_PROFILE)
                    self.assertEqual(operation['params']['arguments'],
                                     [{'value': {'version': '0.27.0', 'origin': origin}}])
                    connection.send(json.dumps({'id':2,'result':{'result':{'value':self.profile}}}))

        jobs = []
        servers = iter((catalog,page))
        installer = self.installer
        installer.remote.luna.return_value = {'returnValue': True}
        transport = installer.remote.client.get_transport.return_value
        with ThreadPoolExecutor(max_workers=2) as pool:
            def channel(kind, address, sender, *, timeout):
                self.assertEqual((kind,address,sender), ('direct-tcpip',('127.0.0.1',9998),('127.0.0.1',0)))
                local, peer = socket.socketpair()
                jobs.append(pool.submit(next(servers),peer))
                return local
            transport.open_channel.side_effect=channel
            with patch.object(root_pc_update, '_installed_root', return_value='0.27.0'):
                self.assertEqual(root_pc_update._capture(installer, '0.27.0'), self.profile)
            for job in jobs:
                job.result(timeout=3)

    def test_capture_launches_verified_root_before_waiting_for_the_inspector(self):
        from paramiko import ChannelException
        self.installer.remote.luna.return_value = {'returnValue': True}
        with patch.object(root_pc_update, '_installed_root', return_value='0.27.0'), \
             patch.object(root_profile_inspector, '_call_home_function',
                          side_effect=[ConnectionRefusedError(), ChannelException(1, 'closed'), self.profile]) as inspector, \
             patch.object(root_pc_update.time, 'sleep'):
            self.assertEqual(root_pc_update._capture(self.installer, '0.27.0'), self.profile)
        self.installer.remote.luna.assert_called_once_with('com.webos.applicationManager/launch',
                         {'id': root_pc_update.package.ROOT_APP}, timeout=5)
        self.assertEqual(inspector.call_count, 3)

    def test_supervisor_detection_distinguishes_absence_from_partial_state(self):
        self.installer.remote.run.side_effect = ['absent', 'present', 'invalid']
        self.assertFalse(root_pc_update._supervisor_present(self.installer))
        self.assertTrue(root_pc_update._supervisor_present(self.installer))
        with self.assertRaises(UserError):
            root_pc_update._supervisor_present(self.installer)

    def test_terminal_package_waits_for_the_original_homes_recovery(self):
        incomplete = dict(self.tx, phase='complete')
        result, calls, _ = self.run_update([incomplete, incomplete, self.done])
        self.assertEqual(result['homeResumePhase'], 'complete')
        self.assertEqual([x.args[1] for x in calls.call_args_list], ['status', 'wake', 'status'])
        self.assertEqual(calls.call_args_list[1].args[2], {'transaction': self.tx['id']})

    def test_completed_engine_only_work_is_not_reported_as_root_installation(self):
        repairing = dict(self.tx, engineUpdate=True, repair=True)
        repair_done = dict(repairing, phase='complete')
        current = {'edition': 'root', 'canInstall': False, 'reason': 'current'}
        result, calls, _ = self.run_update([repairing, repairing, repair_done, current])
        self.assertEqual(result['phase'], 'current')
        self.assertEqual([x.args[1] for x in calls.call_args_list], ['status', 'wake', 'status', 'check'])

    def test_a_public_offer_refusal_before_submission_leaves_no_recovery_claim(self):
        with self.assertRaisesRegex(UserError, 'No verified Root update is available'):
            self.run_update([None, UserError('The old published engine was refused')])
        self.installer.store.begin.assert_not_called()
