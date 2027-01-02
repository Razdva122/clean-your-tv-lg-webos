import asyncio
import importlib.util
from importlib.metadata import PackageNotFoundError, version
import io
import json
import os
import shlex
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

SPEC = importlib.util.spec_from_file_location(
    'network_tv_qa', Path(__file__).resolve().parents[2] / 'scripts/tv-qa.py'
)


class FakeClient:
    def __init__(self, *, initial='private.initial', start=True, after=(), devices=None):
        self.current = initial
        self.started = start
        self.after = iter(after)
        self.devices = devices
        self.calls = []
        self.home = False
        self.sample_times = []

    async def connect(self):
        self.calls.append('connect')

    async def disconnect(self):
        self.calls.append('disconnect')

    async def get_current_app(self):
        self.calls.append('foreground')
        if self.home:
            self.current = next(self.after, self.current)
            self.sample_times.append(asyncio.get_running_loop().time())
        return self.current

    async def get_inputs(self):
        self.calls.append('inputs')
        return self.devices

    async def launch_app(self, app):
        self.calls.append(('launch', app))
        if self.started:
            self.current = app

    async def button(self, button):
        self.calls.append(('button', button))
        self.home = True


class NetworkTvQaTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(Path(SPEC.origin).is_file(), 'maintainer network QA CLI is missing')
        self.qa = importlib.util.module_from_spec(SPEC)
        SPEC.loader.exec_module(self.qa)

    def invoke(self, client, *args):
        return asyncio.run(self.qa.check(client, self.qa.parse_args(args)))

    def test_default_preflight_only_reads_foreground(self):
        client = FakeClient()
        result = self.invoke(client)
        self.assertEqual('ready', result['status'])
        self.assertEqual(['connect', 'foreground', 'disconnect'], client.calls)
        self.assertEqual('other foreground 1', result['actual'])

    def test_selected_input_reports_only_matching_boolean(self):
        for value, expected in ((True, 'connected'), (False, 'disconnected'), ('true', 'unknown')):
            with self.subTest(value=value):
                client = FakeClient(devices=[
                    {'appId': 'com.webos.app.hdmi2', 'connected': True},
                    {'id': 'HDMI_1', 'connected': value, 'label': 'Private console'},
                ])
                result = self.invoke(client, '--hdmi', '1')
                self.assertEqual(expected, result['hdmi']['connection'])
                self.assertEqual('ready' if value is True else 'blocked', result['status'])
                self.assertEqual(['connect', 'foreground', 'inputs', 'disconnect'], client.calls)
                self.assertNotIn('Private console', str(result))

    def test_input_refusal_reports_unknown_and_keeps_foreground(self):
        client = FakeClient(initial=self.qa.MEDIA_PLAYER)
        async def unavailable():
            raise RuntimeError('private.address')
        client.get_inputs = unavailable
        result = self.invoke(client, '--hdmi', '1')
        self.assertEqual({'port': 'HDMI_1', 'connection': 'unknown'}, result['hdmi'])
        self.assertEqual(self.qa.MEDIA_PLAYER, result['actual'])
        self.assertEqual('blocked', result['status'])
        self.assertNotIn('private.address', str(result))

    def test_conflicting_input_identifiers_do_not_prove_a_connection(self):
        client = FakeClient(devices=[
            {'id': 'HDMI_1', 'appId': 'com.webos.app.hdmi2', 'connected': True},
        ])
        result = self.invoke(client, '--hdmi', '1')
        self.assertEqual('unknown', result['hdmi']['connection'])
        self.assertEqual('blocked', result['status'])

    def test_selected_hdmi_is_read_even_when_foreground_read_fails(self):
        client = FakeClient(devices=[{'id': 'HDMI_1', 'connected': True}])

        async def fail():
            raise RuntimeError('private foreground details')

        client.get_current_app = fail
        result = self.invoke(client, '--hdmi', '1')
        self.assertEqual('connected', result['hdmi']['connection'])
        self.assertEqual('blocked', result['status'])
        self.assertEqual('foreground-failed', result['reason'])
        self.assertEqual('unknown', result['actual'])
        self.assertEqual(['connect', 'inputs', 'disconnect'], client.calls)

    def test_disconnected_hdmi_blocks_home_before_launch(self):
        client = FakeClient(devices=[{'id': 'HDMI_1', 'connected': False}])
        result = self.invoke(client, 'home', '--stock', '--start-app', 'com.webos.app.hdmi1')
        self.assertEqual('blocked', result['status'])
        self.assertEqual(['connect', 'foreground', 'inputs', 'disconnect'], client.calls)
        self.assertFalse(result['home_sent'])

    def test_home_confirms_start_sends_once_and_resamples_stable_destination(self):
        client = FakeClient(after=[self.qa.MEDIA_PLAYER, self.qa.STOCK_HOME])
        result = self.invoke(client, 'home', '--stock')
        self.assertEqual('pass', result['status'])
        self.assertGreaterEqual(result['first_expected_foreground_ms'], 0)
        self.assertGreaterEqual(result['stable_foreground_ms'],
                                result['first_expected_foreground_ms'] + 1000)
        self.assertEqual('network HOME', result['path'])
        self.assertEqual(self.qa.MEDIA_PLAYER, result['start'])
        self.assertEqual(self.qa.STOCK_HOME, result['expected'])
        self.assertEqual(self.qa.STOCK_HOME, result['actual'])
        self.assertEqual(['connect', 'foreground', ('launch', self.qa.MEDIA_PLAYER),
                          'foreground', ('button', 'HOME')], client.calls[:5])
        self.assertEqual(1, client.calls.count(('button', 'HOME')))
        self.assertEqual('disconnect', client.calls[-1])
        self.assertGreaterEqual(client.sample_times[-1] - client.sample_times[1], 1)
        self.assertEqual(0.25, self.qa.POLL_INTERVAL)
        self.assertEqual(['other foreground 1', self.qa.MEDIA_PLAYER, self.qa.STOCK_HOME],
                         result['transitions'])

    def test_wrong_destination_times_out_and_records_last_foreground(self):
        client = FakeClient(after=['private.unexpected'])
        with patch.object(self.qa, 'WINDOW', 0.06), patch.object(self.qa, 'POLL_INTERVAL', 0.01):
            result = self.invoke(client, 'home', '--stock')
        self.assertEqual('destination-timeout', result['reason'])
        self.assertNotIn('first_expected_foreground_ms', result)
        self.assertNotIn('stable_foreground_ms', result)
        self.assertEqual('other foreground 2', result['actual'])
        self.assertEqual(1, client.calls.count(('button', 'HOME')))
        self.assertEqual('disconnect', client.calls[-1])

    def test_transient_destination_fails_and_custom_app_id_is_redacted(self):
        client = FakeClient(after=['private.custom-home', 'private.unexpected'])
        with patch.object(self.qa, 'POLL_INTERVAL', 0.01):
            result = self.invoke(client, 'home', '--expect-app', 'private.custom-home')
        self.assertEqual('destination-unstable', result['reason'])
        self.assertGreaterEqual(result['first_expected_foreground_ms'], 0)
        self.assertNotIn('stable_foreground_ms', result)
        self.assertEqual('requested destination', result['expected'])
        self.assertEqual('other foreground 2', result['actual'])
        self.assertNotIn('private.', str(result))
        self.assertEqual(1, client.calls.count(('button', 'HOME')))

    def test_start_timeout_does_not_send_home(self):
        client = FakeClient(start=False)
        with patch.object(self.qa, 'WINDOW', 0.06), patch.object(self.qa, 'POLL_INTERVAL', 0.01):
            result = self.invoke(client, 'home', '--stock')
        self.assertEqual('start-timeout', result['reason'])
        self.assertFalse(result['home_sent'])
        self.assertNotIn(('button', 'HOME'), client.calls)
        self.assertEqual('disconnect', client.calls[-1])

    def test_blocked_foreground_rpc_has_a_deadline(self):
        client = FakeClient()
        async def hang():
            await asyncio.sleep(10)
        client.get_current_app = hang
        with patch.object(self.qa, 'WINDOW', 0.02):
            result = self.invoke(client)
        self.assertEqual('foreground-timeout', result['reason'])
        self.assertEqual('disconnect', client.calls[-1])

    def test_home_requires_explicit_target_without_echoing_arguments(self):
        for args in (['home'], ['home', '--expect-app', 'My SSID'], ['home', '10.0.0.12']):
            with self.subTest(args=args), redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as exit:
                    self.qa.parse_args(args)
                self.assertEqual(2, exit.exception.code)
                self.assertNotIn('My SSID', stderr.getvalue())
                self.assertNotIn('10.0.0.12', stderr.getvalue())

    def test_failed_connection_redacts_error_and_disconnects(self):
        client = FakeClient()
        async def fail():
            raise RuntimeError('10.0.0.12 aa:bb:cc:dd:ee:ff private-key private SSID')
        client.connect = fail
        result = self.invoke(client)
        self.assertEqual('connect-failed', result['reason'])
        self.assertEqual(['disconnect'], client.calls)
        self.assertNotIn('private', str(result))
        self.assertNotIn('10.0.0.12', str(result))

    def test_no_client_constructed_for_unmatched_identity(self):
        candidates = [{'host': '192.168.10.22', 'name': 'Private TV name'}]
        with patch.object(self.qa.sys, 'platform', 'darwin'), \
                patch.object(self.qa, 'find_tvs', return_value=candidates) as discovery, \
                patch.object(self.qa, 'neighbor_mac', return_value='102030405061'), \
                patch.object(self.qa, 'saved_profile', return_value=('192.168.10.11',
                                                                     '102030405060', 'private-key')), \
                patch.object(self.qa, 'paired_client') as make, redirect_stdout(io.StringIO()) as output:
            self.assertEqual(1, self.qa.main([]))
        make.assert_not_called()
        discovery.assert_called_once()
        self.assertIn('identity-unverified', output.getvalue())
        self.assertNotIn('192.168.', output.getvalue())
        self.assertNotIn('Private TV name', output.getvalue())

    def test_failed_saved_connection_retries_only_the_matching_discovered_host(self):
        old = '192.168.10.11'
        confirmed = '192.168.10.12'
        other = '192.168.10.22'
        key = 'private-key'
        macs = {old: '102030405060', confirmed: '102030405060', other: '102030405061'}
        attempts = []
        def build(host, saved_key):
            attempts.append((host, saved_key))
            client = FakeClient()
            if host == old:
                async def fail():
                    raise RuntimeError('private-key')
                client.connect = fail
            return client

        candidates = [{'host': host, 'name': 'Private TV name'} for host in (confirmed, other)]
        with patch.object(self.qa.sys, 'platform', 'darwin'), \
                patch.object(self.qa, 'find_tvs', return_value=candidates), \
                patch.object(self.qa, 'neighbor_mac', side_effect=macs.get), \
                patch.object(self.qa, 'saved_profile', return_value=(old, macs[old], key)), \
                patch.object(self.qa, 'paired_client', side_effect=build), \
                redirect_stdout(io.StringIO()) as output:
            self.assertEqual(0, self.qa.main([]))
        self.assertEqual([(old, key), (confirmed, key)], attempts)
        self.assertIn('discovered-and-matched', output.getvalue())
        self.assertNotIn('192.168.', output.getvalue())

    @unittest.skipUnless(os.name == 'posix', 'owner-only POSIX profile permissions')
    def test_private_profile_rejects_unsafe_key_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory)
            for name, value in {'host': '192.168.10.12', 'mac': '10:20:30:40:50:60',
                                'client-key': 'private-key'}.items():
                (profile / name).write_text(value + '\n')
                (profile / name).chmod(0o600)
            self.assertEqual(('192.168.10.12', '102030405060', 'private-key'),
                             self.qa.saved_profile(profile))
            (profile / 'client-key').chmod(0o644)
            with self.assertRaisesRegex(self.qa.Blocked, '^profile-permissions$'):
                self.qa.saved_profile(profile)

    def test_pinned_client_reuses_key_without_prompt_or_inventory(self):
        try:
            if version('aiowebostv') != self.qa.AIOWEBOSTV:
                self.skipTest('requires the pinned, optional QA client')
        except PackageNotFoundError:
            self.skipTest('requires the pinned, optional QA client')

        from aiowebostv import WebOsClient
        from aiowebostv.exceptions import WebOsTvRegistrationError

        async def handshake(response):
            client = self.qa.paired_client('192.168.10.11', 'fixture-key')
            socket = AsyncMock()
            with patch.object(client, '_receive_handshake_msg', return_value=response):
                await client._check_registration(socket)
            payload = socket.send_json.await_args.args[0]['payload']
            self.assertEqual('fixture-key', payload['client-key'])
            self.assertFalse(payload['forcePairing'])
            self.assertNotIn('pairingType', payload)
            with patch.object(WebOsClient, '_get_states_and_subscribe_state_updates') as subscribe:
                await client._get_states_and_subscribe_state_updates()
            subscribe.assert_not_called()

        asyncio.run(handshake({'type': 'registered', 'payload': {'client-key': 'fixture-key'}}))
        for response in (
            {'type': 'response', 'payload': {'pairingType': 'PROMPT'}},
            {'type': 'registered', 'payload': {'client-key': 'replacement'}},
        ):
            with self.subTest(response=response), self.assertRaises(WebOsTvRegistrationError):
                asyncio.run(handshake(response))

    def test_pinned_client_rejects_socket_redirect_before_registration(self):
        try:
            if version('aiowebostv') != self.qa.AIOWEBOSTV:
                self.skipTest('requires the pinned, optional QA client')
        except PackageNotFoundError:
            self.skipTest('requires the pinned, optional QA client')

        from aiowebostv import WebOsClient

        async def connect():
            client = self.qa.paired_client('192.168.10.11', 'fixture-key')
            socket = AsyncMock()
            with patch.object(WebOsClient, '_ws_connect', return_value=socket):
                socket.get_extra_info = lambda name: ('192.168.10.22', 3001)
                with self.assertRaisesRegex(self.qa.Blocked, '^unexpected-socket-peer$'):
                    await client._ws_connect('wss://192.168.10.11:3001', 8192)
            socket.close.assert_awaited_once()
            socket.send_json.assert_not_called()

        asyncio.run(connect())


@unittest.skipUnless(os.name == 'posix', 'capture requires private POSIX directories')
class CaptureTests(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        self.qa = importlib.util.module_from_spec(SPEC)
        SPEC.loader.exec_module(self.qa)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name).resolve()
        self.output = self.directory / 'home.png'
        buffer = io.BytesIO()
        Image.new('RGBA', (4, 2)).save(buffer, format='PNG')
        self.png = buffer.getvalue()
        self.requests = []
        self.replies = []

    def run_capture(self, *extra, edition='root', pending=False, cleanup_error=False):
        # Run the remote file guards and cleanup against a temporary fake TV.
        def command(text, **kwargs):
            local = text.replace('/tmp/cytv-', shlex.quote(str(self.directory)) + '/cytv-')
            result = subprocess.check_output(['/bin/sh', '-c', local])
            if cleanup_error and 'rmdir ' in local:
                raise OSError('lost cleanup reply')
            return result

        def channel(text, deadline):
            if 'luna-send' not in text:
                return io.BytesIO(command(text))
            uri, request = shlex.split(text)[-2:]
            payload = json.loads(request)
            self.requests.append((uri, payload))
            path = self.directory / Path(payload['path']).relative_to('/tmp')
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            path.write_bytes(self.png)
            reply = self.replies.pop(0) if self.replies else {'returnValue': True}
            if isinstance(reply, Exception):
                raise reply
            return io.BytesIO(json.dumps(reply).encode())

        host = '192.168.10.11'
        with patch.object(self.qa, 'saved_profile', return_value=(host, 'mac', 'secret')), \
                patch.object(self.qa, 'neighbor_mac', return_value='mac'), \
                patch.object(self.qa, 'paired_client') as pairing, \
                patch('cytv.state.Store') as store, patch('cytv.transport.SSH.connect') as connect:
            store.return_value.profiles.return_value = [{'edition': edition, 'host': host, 'port': 22}]
            store.return_value.pending.return_value = pending
            remote = connect.return_value
            remote.run.side_effect = command
            remote.channel.side_effect = channel
            remote.chunks.side_effect = lambda channel, timeout: [channel.read()]
            args = self.qa.parse_args(['capture', '--output', str(self.output), *extra])
            try:
                return asyncio.run(self.qa.run(args))
            finally:
                pairing.assert_not_called()
                if connect.called:
                    self.assertFalse(connect.call_args.kwargs['persist'])
                    remote.close.assert_called_once()
                self.assertFalse(list(self.directory.glob('cytv-*')))

    def test_private_graphics_without_home_or_pairing(self):
        result = self.run_capture()
        self.assertEqual(result['status'], 'captured')
        self.assertNotIn(str(self.output), str(result))
        self.assertEqual(self.output.read_bytes(), self.png)
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        (uri, payload), = self.requests
        self.assertEqual(uri, 'luna://com.webos.service.capture/executeOneShot')
        self.assertEqual(payload, {'method': 'GRAPHIC', 'format': 'PNG', 'path': payload['path']})

    def test_legacy_size_retry_preserves_explicit_display(self):
        self.replies = [
            {'returnValue': False, 'errorCode': -1, 'errorText': 'Service does not exist: com.webos.service.capture.'},
            {'returnValue': False, 'errorCode': 'CAPTURE_ERROR_03'},
        ]
        self.run_capture('--display')
        first, second, third = self.requests
        self.assertEqual(first[1]['method'], 'DISPLAY')
        self.assertEqual(second, ('luna://com.webos.service.tv.capture/executeOneShot', first[1]))
        self.assertEqual(third, (second[0], dict(second[1], width=1920, height=1080)))

    def test_no_retry_on_denial_wrong_service_or_disconnect(self):
        for reply in ({'returnValue': False, 'errorCode': -1, 'errorText': 'Permission denied'},
                      {'returnValue': False, 'errorCode': -1, 'errorText': 'Service does not exist: other.'},
                      OSError('secret')):
            self.requests.clear()
            self.replies = [reply]
            with self.assertRaises(self.qa.Blocked) as caught:
                self.run_capture()
            self.assertNotIn('secret', str(caught.exception))
            self.assertEqual(len(self.requests), 1)
            self.assertFalse(self.output.exists())

    def test_invalid_truncated_or_oversize_png_is_never_saved(self):
        for raw in (b'not PNG', self.png[:-5], self.png + bytes(8 * 1024 * 1024)):
            self.png = raw
            with self.assertRaises(self.qa.Blocked):
                self.run_capture()
            self.assertFalse(self.output.exists())

    def test_unsafe_outputs_block_before_capture(self):
        private = self.directory / 'original'
        private.write_bytes(b'keep')
        self.output.symlink_to(private)
        with self.assertRaises(self.qa.Blocked):
            self.run_capture()
        self.assertEqual(private.read_bytes(), b'keep')
        self.output.unlink()
        self.directory.chmod(0o755)
        with self.assertRaises(self.qa.Blocked):
            self.run_capture()
        self.directory.chmod(0o700)
        (self.directory / '.git').touch()
        with self.assertRaises(self.qa.Blocked):
            self.run_capture()
        self.assertFalse(self.requests)

    def test_missing_root_profile_and_pending_installer_block_before_capture(self):
        for options in ({'edition': 'no-root'}, {'pending': True}):
            with self.assertRaises(self.qa.Blocked):
                self.run_capture(**options)
            self.assertFalse(self.requests)
            self.assertFalse(self.output.exists())

    def test_pending_operation_on_another_profile_requires_a_known_different_host(self):
        from cytv.state import Store, target

        host = '192.0.2.1'
        store = Store(self.directory)
        store.save(target(host, 'root'))
        other = target('192.0.2.2', 'no-root')
        same = target(host, 'no-root', connection='root-ssh')
        store.save(other)
        store.save(same)
        store.begin(other, 'install')
        with patch('cytv.state.Store', return_value=store), \
                patch('cytv.transport.SSH.connect') as connect, \
                patch.object(self.qa, 'read_capture', return_value=self.png):
            self.assertEqual(self.qa.capture_from_profile(host, 'GRAPHIC'), self.png)
            connect.reset_mock()
            store.begin(same, 'install')
            with self.assertRaisesRegex(self.qa.Blocked, 'capture-installer-operation-pending'):
                self.qa.capture_from_profile(host, 'GRAPHIC')
            connect.assert_not_called()
            self.assertEqual(store.pending(same)['action'], 'install')
            (store.device_path(same) / 'profile.json').unlink()
            with self.assertRaisesRegex(self.qa.Blocked, 'capture-installer-profiles-unavailable'):
                self.qa.capture_from_profile(host, 'GRAPHIC')
            connect.assert_not_called()

    def test_unconfirmed_cleanup_blocks_success(self):
        with self.assertRaisesRegex(self.qa.Blocked, 'capture-cleanup-unconfirmed'):
            self.run_capture(cleanup_error=True)
        self.assertFalse(self.output.exists())

    def test_capture_cannot_be_combined_with_home_or_readiness(self):
        for args in (['capture'], ['--output', 'private.png'], ['home', '--stock', '--display'],
                     ['capture', '--output', 'private.png', '--stock']):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.qa.parse_args(args)


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.qa = importlib.util.module_from_spec(SPEC)
        SPEC.loader.exec_module(self.qa)
        self.qa.WINDOW = 0.2
        self.qa.STABLE_FOR = 0.01
        self.qa.POLL_INTERVAL = 0.005
        self.start = {'appId': self.qa.MEDIA_PLAYER, 'windowType': '_WEBOS_WINDOW_TYPE_CARD'}
        self.overlay = {'appId': 'click.cytv.overlay', 'windowType': '_WEBOS_WINDOW_TYPE_OVERLAY'}

    def invoke(self, before, after, surface='overlay', app='click.cytv.overlay'):
        client = FakeClient(after=[app if surface == 'card' else self.qa.STOCK_HOME])
        async def layers(uri, payload):
            self.assertEqual('com.webos.applicationManager/getForegroundAppInfo', uri)
            self.assertEqual({'extraInfo': True}, payload)
            return {'foregroundAppInfo': after if client.home else before}
        client.request = layers
        args = self.qa.parse_args(['home', '--expect-' + surface, app])
        result = asyncio.run(self.qa.check(client, args))
        self.assertEqual('disconnect', client.calls[-1])
        self.assertEqual(int(result['home_sent']), client.calls.count(('button', 'HOME')))
        return result

    def test_card_must_be_the_only_visible_surface(self):
        for app in ('click.cytv.home', 'click.cytv.root.home'):
            card = dict(self.start, appId=app)
            self.assertEqual('pass', self.invoke([self.start], [card], 'card', app)['status'])
            self.assertEqual('fail', self.invoke([self.start], [card, self.overlay], 'card', app)['status'])

    def test_overlay_above_player(self):
        result = self.invoke([self.start], [self.start, self.overlay])
        self.assertEqual('pass', result['status'])
        self.assertEqual('overlay', result['surface'])
        self.assertNotIn('private.other', str(result))

    def test_dirty_start_never_sends_home(self):
        result = self.invoke([self.start, self.overlay], [self.overlay])
        self.assertFalse(result['home_sent'])

    def test_missing_duplicate_hidden_and_card(self):
        for layers, status in [([], 'blocked'), ([self.overlay]*2, 'fail'),
                               ([self.start, dict(self.overlay, hidden=True)], 'fail'),
                               ([dict(self.start, appId='click.cytv.overlay')], 'fail'),
                               ([dict(self.start, appId='private.other'), self.overlay], 'fail'),
                               ([self.start, dict(self.overlay, displayId=1)], 'fail')]:
            with self.subTest(layers=layers):
                self.assertEqual(status, self.invoke([self.start], layers)['status'])


if __name__ == '__main__':
    unittest.main()
