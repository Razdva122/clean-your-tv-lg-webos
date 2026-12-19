import asyncio
import base64
from contextlib import redirect_stdout
from http.client import IncompleteRead
import io
import json
import os
from pathlib import Path
import runpy
from shutil import copytree
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from cytv.tv import ICON_DOWNLOAD_BUDGET, Inventory, SSAP
from cytv.errors import TVNotReady, TVConnectionError


class InventoryTests(unittest.TestCase):
    def test_catalog_budget_preserves_app_list_and_room_for_marker(self):
        from cytv import package
        png = b'\x89PNG\r\n\x1a\n' + bytes(197132)
        apps = [{'id': f'example.{i}', 'title': 'Video', 'icon': 'http://192.0.2.10/icon'} for i in range(65)]
        inventory = Inventory('192.0.2.10', b'fallback', lambda _: png)
        result = inventory.build(apps, [])
        self.assertEqual([app['id'] for app in result['apps']], [app['id'] for app in apps])
        self.assertEqual(inventory.icon_diagnostics['fallback'], 2)
        script = package.inventory_script(result) + package.connection_marker('developer-mode')
        self.assertLessEqual(len(script), package.MAX_INVENTORY_BYTES)

    def test_icon_timeout_is_shared_by_the_whole_inventory(self):
        elapsed = [0]
        def timeout(url):
            elapsed[0] += 5
            raise TimeoutError()
        apps = [{'id': f'example.{i}', 'title': 'Video', 'icon': 'http://192.0.2.10/icon'} for i in range(50)]
        with patch('cytv.tv.time.monotonic', side_effect=lambda: elapsed[0]):
            inventory = Inventory('192.0.2.10', b'fallback', timeout)
            result = inventory.build(apps, [])
        self.assertEqual(elapsed[0], 30)
        self.assertEqual(len(result['apps']), 50)
        self.assertEqual(inventory.icon_diagnostics['fallback'], 50)

    def test_skip_icons_interrupts_a_slow_read(self):
        import threading
        release = threading.Event()
        def fetch(url):
            inventory.skip_icons.set()
            release.wait(2)
            return b'\x89PNG\r\n\x1a\noriginal'
        inventory = Inventory('192.0.2.10', b'fallback', fetch)
        try:
            self.assertEqual(inventory.icon_data({'icon': 'http://192.0.2.10/icon'}), (b'fallback', 'png'))
            self.assertTrue(inventory.skip_icons.is_set())
        finally:
            release.set()

    def test_interrupted_icon_download_retains_application(self):
        png = b'\x89PNG\r\n\x1a\noriginal'
        app = {'id': 'org.example.video', 'title': 'Video',
               'largeIcon': 'http://192.0.2.10/large', 'icon': 'http://192.0.2.10/small'}
        for alternate in (png, IncompleteRead(b'partial')):
            with self.subTest(alternate=alternate):
                recovered = alternate is png
                fetch = Mock(side_effect=[IncompleteRead(b'partial'), alternate])
                inventory = Inventory('192.0.2.10', b'fallback', fetch)
                result = inventory.build([app], [])
                self.assertEqual([(a['id'], a['title']) for a in result['apps']],
                                 [(app['id'], app['title'])])
                self.assertEqual(fetch.call_count, 2)
                icon = base64.b64decode(result['apps'][0]['icon'].split(',', 1)[1])
                self.assertEqual(icon, png if recovered else b'fallback')
                downloaded = len(b'partial') + (len(png) if recovered else len(b'partial'))
                self.assertEqual(inventory.download_remaining, ICON_DOWNLOAD_BUDGET - downloaded)
                self.assertEqual(inventory.icon_diagnostics, {
                    'schema': 1, 'status': 'complete', 'apps': 1,
                    'embedded': int(recovered), 'fallback': int(not recovered),
                    'missing_uri': 0, 'rejected_uri': 0, 'invalid_image': 0, 'skipped_apps': 0,
                    'fetch_failed': 1 if recovered else 2})

    def test_icon_diagnostics_count_causes_without_retaining_metadata(self):
        png = b'\x89PNG\r\n\x1a\noriginal'
        fetched = []
        def fetch(url):
            fetched.append(url)
            if '/failed' in url: raise OSError('PRIVATE error and address')
            return b'not-an-image' if '/invalid' in url else png
        inventory = Inventory('192.0.2.10', b'fallback', fetch)
        urls = [None, ['PRIVATE'], 'https://PRIVATE/icon',
                'http://192.0.2.10/failed?PRIVATE', 'http://192.0.2.10/invalid',
                'http://192.0.2.10/good', 'http://192.0.2.10/good']
        apps = [dict(id='PRIVATE-' + str(i), title='PRIVATE', icon=url)
                for i, url in enumerate(urls)]
        apps[-1]['largeIcon'] = 'http://192.0.2.10/failed'
        result = inventory.build(apps, [])
        self.assertEqual(len(result['apps']), 7)
        self.assertEqual(len(fetched), 5)
        self.assertEqual(getattr(inventory, 'icon_diagnostics', None), {
            'schema': 1, 'status': 'complete', 'apps': 7, 'embedded': 2,
            'fallback': 5, 'missing_uri': 1, 'rejected_uri': 2,
            'fetch_failed': 2, 'invalid_image': 1, 'skipped_apps': 0})
        self.assertNotIn('PRIVATE', json.dumps(inventory.icon_diagnostics))

    def test_invalid_display_title_uses_installed_metadata_for_the_same_app_id(self):
        inventory = Inventory('192.0.2.10', b'fallback')
        first = {'id': 'org.example.first', 'title': {'PRIVATE': 'malformed'}}
        second = {'id': 'org.example.second', 'title': 'Second'}
        matching = {'id': first['id'], 'title': 'First'}
        result = inventory.build([first, second], [], [None, matching])
        self.assertEqual([(a['id'], a['title']) for a in result['apps']],
                         [(first['id'], 'First'), (second['id'], 'Second')])
        self.assertEqual(inventory.icon_diagnostics['skipped_apps'], 1)
        self.assertNotIn('PRIVATE', json.dumps(inventory.icon_diagnostics))

        for points, installed in (
                ([first, second], None),
                ([first, second], [{'id': 'org.example.different', 'title': 'First'}]),
                ([first, second], [matching] + [None] * 300),
                ([dict(first, id=None), second], [matching])):
            with self.subTest(points=points, installed=installed):
                with self.assertRaisesRegex(ValueError, 'Invalid TV application metadata'):
                    inventory.build(points, [], installed)

    def test_ssap_refuses_an_unusable_application_list_even_with_available_inputs(self):
        session = SSAP('192.0.2.10', '.', lambda _: None)
        with patch.object(session, 'call', side_effect=[
                {'launchPoints': [None, {'id': 'hidden', 'hidden': True}]},
                {'devices': [{'appId': 'com.webos.app.hdmi1'}]},
                {'apps': []}]):
            with self.assertRaisesRegex(ValueError, 'No usable apps were read'):
                session.inventory(b'fallback')
        self.assertEqual(session.icon_diagnostics['skipped_apps'], 1)

    def test_media_offer_requires_both_unfiltered_application_lists(self):
        session = SSAP('192.0.2.10', '.')
        player = {'id': 'player', 'title': 'Player'}
        hidden = {'id': 'com.gathin.tvhome', 'hidden': True}
        for points, apps, expected in [
                ([player], [player], True), ([player], None, False), ([player], [], False),
                ([player, hidden], [player], False), ([player], [player, hidden], False)]:
            with patch.object(session, 'call', side_effect=[
                    {'launchPoints': points}, {'devices': []}, {'apps': apps}]):
                session.inventory(b'fallback')
            self.assertIs(session.clear_media_catalogs, expected)

    def test_ssap_retains_icon_diagnostics_on_inventory_failure(self):
        session = object.__new__(SSAP)
        session.host = '192.0.2.10'
        def call(uri):
            if uri.endswith('/listLaunchPoints'): return {'launchPoints': [{'id': 'PRIVATE', 'title': 'PRIVATE'}]}
            if uri.endswith('/getExternalInputList'): return {'devices': []}
            return {'apps': []}
        session.call = call
        self.assertEqual(len(session.inventory(b'fallback')['apps']), 1)
        self.assertEqual(getattr(session, 'icon_diagnostics', {}).get('fallback'), 1)
        def unavailable(uri): raise TVConnectionError('PRIVATE')
        session.call = unavailable
        with self.assertRaises(TVConnectionError): session.inventory(b'fallback')
        self.assertEqual(session.icon_diagnostics, {'schema': 1, 'status': 'unavailable'})

    def test_fresh_inventory_uses_local_fallback_and_never_fetches_foreign_urls(self):
        requests = []
        inventory = Inventory('192.0.2.10', b'fallback-png', lambda url: requests.append(url) or b'png')
        result = inventory.build([
            {'id': 'youtube', 'title': 'YouTube', 'icon': 'http://192.0.2.10:3000/icon.png'},
            {'id': 'foreign', 'title': 'Foreign', 'icon': 'http://example.com/icon.png'},
            {'id': 'hidden', 'title': 'Hidden', 'hidden': True},
            {'id': 'no-icon', 'title': 'No icon'},
        ], [{'appId': 'com.webos.app.hdmi1', 'id': 'HDMI_1'}])
        self.assertEqual(requests, ['http://192.0.2.10:3000/icon.png'])
        self.assertEqual([a['id'] for a in result['apps']], ['youtube', 'foreign', 'no-icon'])
        self.assertEqual(result['apps'][1]['icon'], 'data:image/png;base64,ZmFsbGJhY2stcG5n')
        self.assertEqual(result['inputs'], [{'appId': 'com.webos.app.hdmi1', 'label': 'HDMI_1'}])

    def test_supplementary_inventory_size_is_bounded(self):
        from cytv.tv import include_tuner
        ordinary = {'id': 'video', 'title': 'Video'}
        tv = {'id': 'com.webos.app.livetv', 'title': 'TV'}
        self.assertEqual(include_tuner([ordinary], [tv] + [None] * 299)[0]['id'], tv['id'])
        self.assertEqual(include_tuner([ordinary], [tv] + [None] * 300), [ordinary])

    def test_ssap_supplements_only_the_discovered_tuner(self):
        from cytv.errors import UserError
        tv = {'id': 'com.webos.app.livetv', 'title': 'Телетрансляция', 'visible': False, 'hidden': True}
        ordinary = {'id': 'video', 'title': 'Video'}
        for extra in ([tv, {'id': 'private-system', 'title': 'System', 'visible': False}], [], None, [None, {}]):
            with self.subTest(extra=extra):
                session = object.__new__(SSAP)
                session.host = '192.0.2.10'
                calls = []
                def call(uri):
                    calls.append(uri)
                    if uri.endswith('/listLaunchPoints'): return {'launchPoints': [ordinary]}
                    if uri.endswith('/getExternalInputList'): return {'devices': []}
                    if extra is None: raise UserError('unavailable')
                    return {'apps': extra}
                session.call = call
                apps = session.inventory(b'fallback')['apps']
                expected = [tv['id'], ordinary['id']] if extra and tv in extra else [ordinary['id']]
                self.assertEqual([a['id'] for a in apps], expected)
                if tv['id'] in expected: self.assertEqual(apps[0]['title'], tv['title'])
                self.assertIn('ssap://com.webos.applicationManager/listApps', calls)

    def test_root_ssh_embeds_stock_live_tv_icon_from_app_info(self):
        tuner = 'com.webos.app.livetv'
        large = 'assets/icon_livetv_130.png'
        small = 'assets/icon_livetv_80.png'
        png = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aMioAAAAASUVORK5CYII='
        fallback = 'data:image/png;base64,ZmFsbGJhY2s='
        session = SSAP('192.0.2.10', '.')
        replies = {
            'listLaunchPoints': {'launchPoints': [{'id': 'video', 'title': 'Video'}]},
            'getExternalInputList': {'devices': []},
            'listApps': {'apps': [{'id': tuner, 'title': 'Live TV', 'visible': False, 'icon': small}]},
        }
        session.call = lambda uri: replies[uri.rsplit('/', 1)[-1]]
        self.assertEqual(session.inventory(b'fallback')['apps'][0]['icon'], fallback)
        info = {'id': tuner, 'visible': False, 'largeIcon': large, 'icon': small}
        remote = Mock()
        remote.luna.return_value = {'returnValue': True, 'appInfo': info}
        remote.run.return_value = png + '\n'

        def inventory():
            return session.inventory(b'fallback', live_tv_remote=remote)['apps']

        self.assertEqual([(app['id'], app['icon']) for app in inventory()],
                         [(tuner, 'data:image/png;base64,' + png), ('video', fallback)])
        remote.luna.assert_called_once_with('com.webos.applicationManager/getAppInfo', {'id': tuner}, timeout=5)
        remote.run.assert_called_once()
        self.assertIn('/usr/palm/applications/' + tuner + '/' + large, remote.run.call_args.args[0])
        self.assertEqual(session.icon_diagnostics['embedded'], 1)

        for first, response in ((large, OSError()), (large, 'invalid PNG'), ('../outside.png', None)):
            with self.subTest(first=first, response=response):
                remote.run.reset_mock()
                info['largeIcon'] = first
                remote.run.side_effect = [response, png] if response is not None else [png]
                self.assertEqual(inventory()[0]['icon'], 'data:image/png;base64,' + png)
                self.assertIn(small, remote.run.call_args.args[0])
                self.assertTrue(all('../outside.png' not in call.args[0] for call in remote.run.call_args_list))

        info.update(largeIcon='/etc/passwd', icon='../outside.png')
        remote.run.reset_mock()
        self.assertEqual(inventory()[0]['icon'], fallback)
        remote.run.assert_not_called()
        info.update(id='org.example.other', largeIcon=large)
        self.assertEqual(inventory()[0]['icon'], fallback)
        remote.run.assert_not_called()

        replies['listApps']['apps'] = []
        remote.luna.reset_mock()
        self.assertEqual([app['id'] for app in inventory()], ['video'])
        remote.luna.assert_not_called()

    def test_launch_points_and_installed_metadata_both_supply_icon_candidates(self):
        png = b'\x89PNG\r\n\x1a\nfixture'
        session = object.__new__(SSAP)
        session.host = '192.0.2.10'
        smart = 'com.tbsniller.smarttwitchwebostv'
        tuner = 'com.webos.app.livetv'
        resource = '/resources/' + 'a' * 40 + '/smart.png'
        sources = {
            'listLaunchPoints': {'launchPoints': [
                {'id': smart, 'title': 'SmartTwitchTV', 'icon': 'http://192.0.2.10:3000/missing'},
                {'id': tuner, 'title': 'Canali', 'icon': 'http://192.0.2.10:3000/good-tuner'},
            ]},
            'listApps': {'apps': [
                {'id': smart, 'title': 'SmartTwitchTV', 'icon': resource},
                {'id': tuner, 'title': 'Canali', 'icon': 'icon.png', 'hidden': True},
                {'id': 'hidden-extra', 'title': 'Hidden', 'icon': 'https://other.invalid/private'},
            ]},
            'getExternalInputList': {'devices': []},
        }
        session.call = lambda uri: sources[uri.rsplit('/', 1)[-1]]
        requested = []
        def fetch(url):
            requested.append(url)
            if 'missing' in url or url == 'https://192.0.2.10:3001' + resource:
                raise OSError('not found')
            return png
        with patch('cytv.tv.Inventory', side_effect=lambda host, fallback: Inventory(host, fallback, fetch)):
            result = session.inventory(b'fallback')
        self.assertEqual([a['id'] for a in result['apps']], [tuner, smart])
        self.assertEqual(session.icon_diagnostics['embedded'], 2)
        self.assertEqual(session.icon_diagnostics['fallback'], 0)
        self.assertIn('https://192.0.2.10:3001' + resource, requested)
        self.assertIn('http://192.0.2.10:3000' + resource, requested)

    def test_oversized_icon_is_reduced_before_personalization(self):
        import base64
        from io import BytesIO
        import random
        from PIL import Image
        from cytv.package import inventory_script

        source = BytesIO()
        Image.frombytes('RGBA', (1200, 1200), random.Random(505).randbytes(1200 * 1200 * 4)).save(source, 'PNG')
        self.assertGreater(len(source.getvalue()), 5 * 1024 * 1024)
        inventory = Inventory('192.0.2.10', b'fallback', lambda _: source.getvalue())
        result = inventory.build([{'id': 'app', 'title': 'App',
                                   'icon': 'https://192.0.2.10:3001/icon.png'}], [])
        encoded = result['apps'][0]['icon'].split(',', 1)[1]
        image = base64.b64decode(encoded)
        self.assertLessEqual(len(image), 256 * 1024)
        with Image.open(BytesIO(image)) as resized:
            self.assertEqual(resized.size, (192, 192))
            self.assertEqual(resized.mode, 'RGBA')
        self.assertEqual(inventory.icon_diagnostics['embedded'], 1)
        self.assertEqual(base64.b64decode(result['fallbackIcon'].split(',', 1)[1]), b'fallback')
        apps_script, marker_script = inventory_script(result).decode().splitlines()
        packaged_inventory = json.loads(apps_script.removeprefix('window.TV_APPS = ').removesuffix(';'))
        self.assertEqual(set(packaged_inventory), {'apps', 'inputs'})
        self.assertIn('window.CYTVPackagedIconFallback', marker_script)

    def test_oversized_invalid_image_leaves_alternate_icon_usable(self):
        png = b'\x89PNG\r\n\x1a\n'
        icon = png + b'alternate'
        inventory = Inventory('192.0.2.10', b'fallback',
                              lambda url: png + bytes(256 * 1024) if url.endswith('/large') else icon)
        self.assertEqual(inventory.icon({'largeIcon': 'http://192.0.2.10/large',
                                         'icon': 'http://192.0.2.10/alternate'}),
                         'data:image/png;base64,iVBORw0KGgphbHRlcm5hdGU=')
        self.assertEqual(inventory.icon_diagnostics['invalid_image'], 1)

    def test_resized_icons_obey_total_output_budget(self):
        png = b'\x89PNG\r\n\x1a\n'
        inventory = Inventory('192.0.2.10', b'fallback', lambda _: png + bytes(256 * 1024))
        apps = [{'id': str(i), 'title': str(i), 'icon': f'http://192.0.2.10/{i}'} for i in range(4)]
        with patch('cytv.tv.resize_icon', return_value=png + bytes(192 * 1024 - len(png))) as resize:
            inventory.build(apps, [])
        self.assertEqual(resize.call_count, 4)
        self.assertEqual(inventory.icon_diagnostics['embedded'], 2)
        self.assertEqual(inventory.icon_diagnostics['fallback'], 2)

    def test_optional_malformed_wire_preserves_baseline_inventory(self):
        cases = [('wire', '{broken'), ('wire', 'null'), ('wire', '[]'),
                 ('payload', None), ('payload', [])]
        for kind, value in cases:
            with self.subTest(kind=kind, value=value):
                class Socket:
                    def send(self, raw): self.request = json.loads(raw)
                    def recv(self, timeout):
                        uri = self.request['uri']
                        if uri.endswith('/listLaunchPoints'): payload = {'launchPoints': [{'id': 'video', 'title': 'Video'}]}
                        elif uri.endswith('/getExternalInputList'): payload = {'devices': [{'appId': 'com.webos.app.hdmi1', 'id': 'HDMI_1'}]}
                        elif kind == 'wire': return value
                        else: payload = value
                        return json.dumps({'id': self.request['id'], 'payload': payload})
                session = object.__new__(SSAP)
                session.host, session.counter, session.ws = '192.0.2.10', 0, Socket()
                inventory = session.inventory(b'fallback')
                self.assertEqual([a['id'] for a in inventory['apps']], ['video'])
                self.assertEqual(inventory['inputs'], [{'appId': 'com.webos.app.hdmi1', 'label': 'HDMI_1'}])

    def test_fresh_paired_inventory_can_continue_without_hdmi(self):
        from websockets.exceptions import ConnectionClosedError
        from cytv.errors import UserError

        denied = {'type': 'error', 'error': '401 insufficient permissions'}
        refused = {'type': 'error', 'error': '404 no such service or method'}
        cases = [
            ('no attached inputs', {'payload': {'devices': []}}, True, None, True),
            ('denied', denied, True, None, False),
            ('unsupported', refused, True, None, False),
            ('missing field', {'payload': {}}, True, None, False),
            ('malformed payload', {'payload': None}, True, None, False),
            ('malformed list', {'payload': {'devices': [None, {}]}}, True, None, False),
            ('unproven fresh setup', denied, False, UserError, None),
            ('update with missing field', {'payload': {}}, False, ValueError, None),
            ('lost pairing', {'type': 'error', 'error': '401 not registered'}, True, UserError, None),
            ('pairing prompt', {'payload': {'pairingType': 'PROMPT'}}, True, UserError, None),
            ('connection closed', ConnectionClosedError(None, None, None), True, TVConnectionError, None),
            ('input query timeout', TimeoutError(), True, UserError, None),
        ]
        for name, input_reply, fresh, failure, inputs_available in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                class Socket:
                    def send(self, raw):
                        self.request = json.loads(raw)

                    def recv(self, timeout):
                        if self.request['type'] == 'register':
                            return json.dumps({'id': self.request['id'], 'type': 'registered',
                                               'payload': {'client-key': 'test-key'}})
                        uri = self.request['uri']
                        if uri.endswith('/listLaunchPoints'):
                            reply = {'payload': {'launchPoints': [{'id': 'video', 'title': 'Video'}]}}
                        elif uri.endswith('/getExternalInputList'):
                            if isinstance(input_reply, Exception):
                                raise input_reply
                            reply = input_reply
                        else:
                            reply = {'payload': {'apps': []}}
                        return json.dumps({'id': self.request['id'], **reply})

                    def close(self):
                        pass

                with patch('websockets.sync.client.connect', return_value=Socket()):
                    with SSAP('192.0.2.10', tmp, lambda _: None) as session:
                        if failure:
                            with self.assertRaises(failure):
                                session.inventory(b'fallback', allow_missing_inputs=lambda: fresh)
                        else:
                            result = session.inventory(b'fallback', allow_missing_inputs=lambda: fresh)
                            self.assertEqual([a['id'] for a in result['apps']], ['video'])
                            self.assertEqual(result['inputs'], [])
                            self.assertIs(session.inputs_available, inputs_available)

    def test_partial_inventory_requires_a_usable_application_query(self):
        from cytv.errors import UserError

        good_apps = {'launchPoints': [{'id': 'video', 'title': 'Video'}]}
        cases = [
            ({}, {'apps': []}, good_apps, ValueError),
            (good_apps, {'apps': []}, {'launchPoints': []}, ValueError),
            (good_apps, {'apps': []}, TVConnectionError('Closed'), TVConnectionError),
            (good_apps, {'apps': []}, UserError('Pairing was lost'), UserError),
            (good_apps, TVConnectionError('Closed'), good_apps, TVConnectionError),
            (good_apps, UserError('Pairing was lost'), good_apps, UserError),
        ]
        for initial, optional_apps, confirmed, failure in cases:
            with self.subTest(initial=initial, optional_apps=optional_apps, confirmed=confirmed):
                session = SSAP('192.0.2.10', '.', lambda _: None)
                session.key = 'test-key'
                with patch.object(session, 'call', side_effect=[initial, {}, optional_apps, confirmed]):
                    with self.assertRaises(failure):
                        session.inventory(b'fallback', allow_missing_inputs=lambda: True)

    def test_ssap_rejects_error_instead_of_empty_success(self):
        session = SSAP('192.0.2.10', '.')
        class Socket:
            def send(self, data):
                self.request = json.loads(data)
            def recv(self, timeout):
                return json.dumps({'id': self.request['id'], 'type': 'error', 'error': 'denied'})
        session.ws = Socket()
        with self.assertRaisesRegex(RuntimeError, 'permission') as caught:
            session.call('ssap://com.webos.applicationManager/listLaunchPoints')
        self.assertEqual(caught.exception.reason_code, 'user-error')

    def test_settings_session_requests_only_settings_scope_and_keeps_inventory_key(self):
        from unittest.mock import Mock

        socket = Mock()
        socket.recv.side_effect = [
            json.dumps({'type': 'registered', 'payload': {'client-key': 'settings-key'}}),
            json.dumps({'id': 'cytv_1', 'type': 'response', 'payload': {'returnValue': True}}),
        ]
        payload = {'category': 'option', 'settings': {'livePlus': 'off'}}
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            inventory_key = directory / 'ssap.json'
            inventory_key.write_text('{"key": "inventory-key"}')
            with patch('websockets.sync.client.connect', return_value=socket):
                with SSAP('192.0.2.10', directory, lambda _: None, settings_write=True) as tv:
                    self.assertEqual(tv.call('ssap://settings/setSystemSettings', payload, timeout=8),
                                     {'returnValue': True})
            self.assertEqual(json.loads(inventory_key.read_text()), {'key': 'inventory-key'})
            self.assertEqual(json.loads((directory / 'ssap-settings.json').read_text()),
                             {'key': 'settings-key'})

        register, request = (json.loads(call.args[0]) for call in socket.send.call_args_list)
        self.assertEqual(register['payload']['manifest']['permissions'], ['READ_SETTINGS', 'WRITE_SETTINGS'])
        self.assertNotIn('client-key', register['payload'])
        self.assertEqual(request['payload'], payload)

    def test_standby_close_before_register_is_actionable_and_closes_socket(self):
        from websockets.exceptions import ConnectionClosedError
        from websockets.frames import Close
        class Socket:
            closed = False
            def send(self, data):
                raise ConnectionClosedError(Close(1008, 'Try Again Later (EWS)'), Close(1008, 'Try Again Later (EWS)'), True)
            def close(self): self.closed = True
        socket = Socket()
        with tempfile.TemporaryDirectory() as tmp, \
             patch('websockets.sync.client.connect', return_value=socket), \
             self.assertRaises(TVNotReady) as caught:
            with SSAP('192.0.2.10', tmp, lambda _: None):
                self.fail('Sleeping TV must not register')
        self.assertTrue(socket.closed)
        self.assertEqual(caught.exception.close_code, 1008)
        self.assertEqual(caught.exception.reason_code, 'tv-not-ready')
        self.assertIn('remote', str(caught.exception))

    def test_saved_pairing_can_prompt_and_wait_for_late_confirmation(self):
        socket = Mock()
        elapsed = 0

        def receive(*, timeout):
            nonlocal elapsed
            if elapsed == 0:
                self.assertGreaterEqual(timeout, 60)
                elapsed = 50
                return json.dumps({'type': 'response', 'payload': {'pairingType': 'PROMPT'}})
            self.assertGreaterEqual(timeout, 10)
            return json.dumps({'type': 'registered', 'payload': {'client-key': 'updated'}})

        socket.recv.side_effect = receive
        progress = Mock()
        with tempfile.TemporaryDirectory() as tmp, \
             patch('websockets.sync.client.connect', return_value=socket), \
             patch('cytv.tv.time', Mock(monotonic=lambda: elapsed)):
            (Path(tmp) / 'ssap.json').write_text('{"key":"saved"}')
            with SSAP('192.0.2.10', tmp, progress) as tv:
                self.assertEqual(tv.key, 'updated')
            register = json.loads(socket.send.call_args.args[0])['payload']
            self.assertEqual(register['client-key'], 'saved')
            self.assertEqual(register['pairingType'], 'PROMPT')
            progress.assert_called_once_with('Accept the remote-control pairing request on the TV if shown…')

    def test_registration_refusal_is_typed_and_preserves_saved_pairing(self):
        from cytv.failure_help import for_error

        socket = Mock()
        socket.recv.return_value = json.dumps({'type': 'error', 'id': 'register_0', 'error': 'PRIVATE'})
        with tempfile.TemporaryDirectory() as tmp, patch('websockets.sync.client.connect', return_value=socket):
            key = Path(tmp) / 'ssap.json'
            key.write_text('{"key":"saved"}')
            with self.assertRaises(TVConnectionError) as caught, SSAP('192.0.2.10', tmp, Mock()):
                self.fail('Rejected pairing must not register')
            self.assertEqual(key.read_text(), '{"key":"saved"}')
        socket.close.assert_called_once()
        self.assertEqual(caught.exception.reason_code, 'pairing-rejected')
        self.assertNotIn('PRIVATE', str(caught.exception))
        guide = for_error(caught.exception, 'pair-tv', {'edition': 'no-root'})
        self.assertEqual(guide['code'], 'tv-pairing-rejected')
        self.assertFalse(guide['can_edit_connection'])

    def test_pairing_timeout_and_other_policy_closes_do_not_become_standby_retry(self):
        from websockets.exceptions import ConnectionClosedError
        from websockets.frames import Close
        class Socket:
            def send(self, data): pass
            def recv(self, timeout): raise TimeoutError
            def close(self): self.closed = True
        socket = Socket()
        with tempfile.TemporaryDirectory() as tmp, patch('websockets.sync.client.connect', return_value=socket), \
             self.assertRaisesRegex(TVConnectionError, 'pairing request'):
            with SSAP('192.0.2.10', tmp, lambda _: None): pass
        self.assertTrue(socket.closed)
        class Denied(Socket):
            def send(self, data):
                raise ConnectionClosedError(Close(1008, 'PRIVATE-REMOTE-TEXT'), Close(1008, ''), True)
        with tempfile.TemporaryDirectory() as tmp, patch('websockets.sync.client.connect', return_value=Denied()), \
             self.assertRaises(TVConnectionError) as caught:
            with SSAP('192.0.2.10', tmp, lambda _: None): pass
        self.assertNotIsInstance(caught.exception, TVNotReady)
        self.assertNotIn('PRIVATE-REMOTE-TEXT', str(caught.exception))



class LegacySyncTunerTests(unittest.TestCase):
    def test_optional_disconnect_preserves_baseline_listing(self):
        import asyncio, contextlib, io, runpy
        from unittest.mock import AsyncMock
        from websockets.exceptions import ConnectionClosedError
        module = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'sync-apps.py'))
        async def call(ws, uri, *, strict=False):
            if uri.endswith('/listLaunchPoints'): return {'launchPoints': [{'id': 'video', 'title': 'Video'}]}
            if uri.endswith('/getExternalInputList'): return {'devices': []}
            raise ConnectionClosedError(None, None)
        out = io.StringIO()
        with patch('lgtv.session', new=AsyncMock(return_value=AsyncMock())), patch('lgtv.call', new=call), contextlib.redirect_stdout(out):
            asyncio.run(module['main']('192.0.2.10', True))
        self.assertIn('Video', out.getvalue())

    def test_optional_malformed_wire_preserves_baseline_listing(self):
        import asyncio, contextlib, io, runpy
        from unittest.mock import AsyncMock
        module = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'sync-apps.py'))
        cases = [('wire', '{broken'), ('wire', 'null'), ('wire', '[]'),
                 ('payload', None), ('payload', [])]
        for kind, value in cases:
            with self.subTest(kind=kind, value=value):
                class Socket:
                    async def send(self, raw): self.request = json.loads(raw)
                    async def recv(self):
                        uri = self.request['uri']
                        if uri.endswith('/listLaunchPoints'): payload = {'launchPoints': [{'id': 'video', 'title': 'Video'}]}
                        elif uri.endswith('/getExternalInputList'): payload = {'devices': []}
                        elif kind == 'wire': return value
                        else: payload = value
                        return json.dumps({'id': self.request['id'], 'payload': payload})
                    async def close(self): pass
                out = io.StringIO()
                with patch('lgtv.session', new=AsyncMock(return_value=Socket())), contextlib.redirect_stdout(out):
                    asyncio.run(module['main']('192.0.2.10', True))
                self.assertIn('Video', out.getvalue())

    def test_ordinary_app_and_discovered_tuner_survive_unavailable_icons(self):
        import asyncio, contextlib, io, runpy
        from unittest.mock import AsyncMock
        module = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'sync-apps.py'))
        async def call(ws, uri, *, strict=False):
            if uri.endswith('/listLaunchPoints'):
                return {'launchPoints': [{'id': 'org.example.video', 'title': 'Video',
                                          'icon': 'http://192.0.2.10/video.png'}]}
            if uri.endswith('/getExternalInputList'): return {'devices': []}
            return {'returnValue': True, 'apps': [{'id': 'com.webos.app.livetv', 'title': 'TV', 'visible': False}]}
        with tempfile.TemporaryDirectory() as directory:
            module['main'].__globals__['APP_DIR'] = directory
            (Path(directory) / 'brand-v2-icon.png').write_bytes(b'fallback')
            with (patch('lgtv.session', new=AsyncMock(return_value=AsyncMock())),
                  patch('lgtv.call', new=call),
                  patch('urllib.request.OpenerDirector.open', side_effect=OSError('no icon')),
                  contextlib.redirect_stdout(io.StringIO())):
                asyncio.run(module['main']('192.0.2.10', False))
            script = (Path(directory) / 'apps.js').read_text()
            data = json.loads(script.split('window.TV_APPS = ', 1)[1].rstrip(';\n'))
            self.assertEqual([(a['id'], a['title'], a['icon']) for a in data['apps']],
                             [('com.webos.app.livetv', 'TV', ''),
                              ('org.example.video', 'Video', 'icons/org.example.video.png')])
            self.assertEqual((Path(directory) / 'icons/org.example.video.png').read_bytes(), b'fallback')
            self.assertFalse((Path(directory) / 'icons/com.webos.app.livetv.png').exists())


class SourceInventorySyncTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.launcher = self.root / 'launcher'
        self.launcher.mkdir()
        (self.launcher / 'appinfo.json').write_text('{"id":"com.gathin.tvhome"}')
        (self.launcher / 'brand-v2-icon.png').write_bytes(b'bundled')
        self.sync = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'sync-apps.py'))['main']
        self.sync.__globals__['APP_DIR'] = str(self.launcher)

    def sync_tv(self, host, arts, inputs=None, list_only=False):
        async def call(ws, uri, *, strict=False):
            if uri.endswith('/listLaunchPoints'):
                return {'launchPoints': [
                    {'id': name, 'title': name.title(), 'art': art} for name, art in arts.items()
                ]}
            if uri.endswith('/getExternalInputList'):
                return {'devices': [] if inputs is None else inputs}
            return {}

        with (patch('lgtv.session', new=AsyncMock(return_value=AsyncMock())),
              patch('lgtv.call', new=call),
              patch.object(Inventory, 'icon_data', side_effect=lambda app: (app['art'], 'png')) as icon,
              redirect_stdout(io.StringIO()) as out):
            asyncio.run(self.sync(host, list_only))
        if list_only:
            icon.assert_not_called()
        return out.getvalue()

    def files(self, directory):
        return {
            path.relative_to(directory).as_posix(): path.read_bytes()
            for path in directory.rglob('*') if path.is_file()
        }

    def test_second_tv_replaces_generated_icons_and_preserves_bundled_art(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'alpha': b'tv-a', 'common': b'common-a'})
        self.sync_tv('192.0.2.20', {'beta': b'tv-b', 'common': b'common-b'})
        output = self.root / 'stage'
        stage(self.launcher, output, compiler=lambda files: files)
        files = self.files(output)
        self.assertEqual(set(files), {'appinfo.json', 'apps.js', 'brand-v2-icon.png',
                                      'icons/beta.png', 'icons/common.png'})
        self.assertEqual(files['brand-v2-icon.png'], b'bundled')
        self.assertEqual(files['icons/beta.png'], b'tv-b')
        self.assertEqual(files['icons/common.png'], b'common-b')
        apps = json.loads(files['apps.js'].split(b'window.TV_APPS = ', 1)[1].rstrip(b';\r\n'))['apps']
        self.assertEqual([app['id'] for app in apps], ['beta', 'common'])
        self.assertFalse((self.launcher / 'icons/alpha.png').exists())

    def test_failed_and_list_only_syncs_preserve_previous_inventory_and_art(self):
        self.sync_tv('192.0.2.10', {'alpha': b'tv-a'})
        old = self.files(self.root)
        self.assertIn('Beta', self.sync_tv('192.0.2.20', {'beta': b'tv-b'},
                                          inputs='unavailable', list_only=True))
        self.assertEqual(self.files(self.root), old)

        with self.assertRaises(KeyError):
            self.sync_tv('192.0.2.20', {'alpha': b'new-a', 'beta': b'tv-b'},
                         inputs=[{'appId': 'missing-label-and-id'}])
        self.assertEqual(self.files(self.root), old)

    def test_empty_sync_preserves_previous_inventory_and_art(self):
        self.sync_tv('192.0.2.10', {'alpha': b'tv-a'})
        old = self.files(self.root)
        with self.assertRaisesRegex(SystemExit, 'No apps were synced'):
            self.sync_tv('192.0.2.20', {})
        self.assertEqual(self.files(self.root), old)

    def test_failed_inventory_publish_restores_previous_art(self):
        self.sync_tv('192.0.2.10', {'alpha': b'tv-a'})
        old = self.files(self.root)
        replace = Path.replace

        def fail_publish(path, target):
            if target == self.launcher / 'apps.js':
                raise OSError('inventory destination is unavailable')
            return replace(path, target)

        with (patch.object(Path, 'replace', autospec=True, side_effect=fail_publish),
              self.assertRaisesRegex(OSError, 'inventory destination is unavailable')):
            self.sync_tv('192.0.2.20', {'alpha': b'new-a', 'beta': b'tv-b'})
        self.assertEqual(self.files(self.root), old)

    def test_publish_excludes_staging_reads_and_other_publishers(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'alpha': b'tv-a'})
        output = self.root / 'stage'

        def build():
            stage(self.launcher, output, compiler=lambda files: files)

        build()
        old = self.files(output)
        replace = Path.replace
        publish = self.sync.__globals__['publish_inventory']

        def during_publish(path, target):
            result = replace(path, target)
            if path.name == 'icons' and target == self.launcher / 'icons':
                # New icons have moved into place while apps.js still describes TV A.
                with self.assertRaises(RuntimeError):
                    build()
                self.assertEqual(self.files(output), old)
                with self.assertRaises(RuntimeError):
                    publish(self.launcher, {'apps': [], 'inputs': []}, {'gamma.png': b'tv-c'})
            return result

        with patch.object(Path, 'replace', autospec=True, side_effect=during_publish):
            self.sync_tv('192.0.2.20', {'beta': b'tv-b'})
        build()
        self.assertEqual(self.files(output / 'icons'), {'beta.png': b'tv-b'})

    def test_stage_rejects_missing_referenced_art_and_keeps_previous_output(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'alpha': b'tv-a'})
        output = self.root / 'stage'
        stage(self.launcher, output, compiler=lambda files: files)
        old = self.files(output)
        (self.launcher / 'icons/alpha.png').unlink()
        with self.assertRaisesRegex(ValueError, 'missing'):
            stage(self.launcher, output, compiler=lambda files: files)
        self.assertEqual(self.files(output), old)

    def test_stage_restores_previous_art_after_interrupted_publish(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'common': b'tv-a'})
        old = self.files(self.launcher)
        other = self.root / 'other-home'
        copytree(self.launcher, other)
        (other / 'icons/common.png').write_bytes(b'other')
        draft = self.root / '.cytv-launcher-inventory-launcher'
        draft.mkdir()
        (draft / '.cytv-source-inventory-v1').touch()
        (self.launcher / 'icons').replace(draft / 'previous-icons')
        (self.launcher / 'icons').mkdir()
        (self.launcher / 'icons/common.png').write_bytes(b'tv-b')
        (draft / 'apps.js').write_bytes(b'uncommitted')

        output = self.root / 'stage'
        stage(other, output, compiler=lambda files: files)
        self.assertEqual((output / 'icons/common.png').read_bytes(), b'other')
        self.assertTrue(draft.exists())
        stage(self.launcher, output, compiler=lambda files: files)
        self.assertEqual(self.files(output), old)
        self.assertEqual(self.files(self.launcher), old)
        self.assertFalse(draft.exists())

    def test_stage_leaves_a_foreign_inventory_directory_untouched(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'common': b'tv-a'})
        old = self.files(self.launcher)
        draft = self.root / '.cytv-launcher-inventory-launcher'
        (draft / 'previous-icons').mkdir(parents=True)
        (draft / 'previous-icons/common.png').write_bytes(b'foreign')
        (draft / 'apps.js').write_bytes(b'foreign')
        foreign = self.files(draft)
        with self.assertRaisesRegex(ValueError, 'Unmanaged launcher inventory workspace'):
            stage(self.launcher, self.root / 'stage', compiler=lambda files: files)
        self.assertEqual(self.files(self.launcher), old)
        self.assertEqual(self.files(draft), foreign)

    @unittest.skipIf(os.name == 'nt', 'Requires POSIX directory permissions')
    def test_stage_accepts_a_read_only_source_without_inventory_state(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'common': b'tv-a'})
        parent = self.root / 'read-only'
        parent.mkdir()
        source = copytree(self.launcher, parent / 'launcher')
        output = self.root / 'stage'
        parent.chmod(0o555)
        try:
            if os.access(parent, os.W_OK):
                self.skipTest('Test user can write to directories with mode 0555')
            stage(source, output, compiler=lambda files: files)
            self.assertEqual(self.files(output), self.files(source))
            self.assertEqual(set(parent.iterdir()), {source})
        finally:
            parent.chmod(0o755)

    def test_stage_with_read_only_inventory_lock_requires_a_completed_sync(self):
        from scripts.tv_web_build import stage

        self.sync_tv('192.0.2.10', {'common': b'tv-a'})
        output = self.root / 'output' / 'stage'
        output.parent.mkdir()
        lock = self.root / '.cytv-launcher-inventory-launcher.lock'
        draft = self.root / '.cytv-launcher-inventory-launcher'
        self.assertTrue(lock.is_file())

        for interrupted in (False, True):
            with self.subTest(interrupted=interrupted):
                if interrupted:
                    draft.mkdir()
                    (draft / '.cytv-source-inventory-v1').touch()
                    (draft / 'apps.js').write_bytes(b'uncommitted')
                lock.chmod(0o444)
                self.root.chmod(0o555)
                try:
                    if os.access(lock, os.W_OK):
                        self.skipTest('Test user can write to files with mode 0444')
                    if interrupted:
                        with self.assertRaisesRegex(RuntimeError, 'requires recovery'):
                            stage(self.launcher, output, compiler=lambda files: files)
                        self.assertEqual((draft / 'apps.js').read_bytes(), b'uncommitted')
                    else:
                        stage(self.launcher, output, compiler=lambda files: files)
                    self.assertEqual(self.files(output), self.files(self.launcher))
                    self.assertEqual(lock.read_bytes(), b'')
                finally:
                    self.root.chmod(0o755)
                    lock.chmod(0o644)

    def test_required_wire_replies_must_contain_valid_lists(self):
        self.sync_tv('192.0.2.10', {'alpha': b'tv-a'})
        old = self.files(self.root)
        baseline = {'listLaunchPoints': {'payload': {'launchPoints': []}},
                    'getExternalInputList': {'payload': {'devices': []}},
                    'listApps': {'payload': {'apps': [{'id': 'com.webos.app.livetv', 'title': 'TV',
                                                     'icon': 'http://192.0.2.20/tv.png'}]}}}

        class Socket:
            async def send(self, raw):
                self.request = json.loads(raw)

            async def recv(self):
                response = replies[self.request['uri'].rsplit('/', 1)[1]]
                return json.dumps({'id': self.request['id'], 'type': 'response', **response})

            async def close(self):
                pass

        for method, field in (('listLaunchPoints', 'launchPoints'), ('getExternalInputList', 'devices')):
            for response in ({'type': 'error'}, {'type': 'error', 'payload': {field: []}},
                             {'payload': {'returnValue': False, field: []}},
                             {'payload': {field: None}}, {'payload': {}}):
                with self.subTest(method=method, response=response):
                    replies = {**baseline, method: response}
                    with (patch('lgtv.session', new=AsyncMock(return_value=Socket())),
                          redirect_stdout(io.StringIO()), self.assertRaises(ValueError)):
                        asyncio.run(self.sync('192.0.2.20', False))
                    self.assertEqual(self.files(self.root), old)

        replies = baseline
        tuner_icon = b'\x89PNG\r\n\x1a\noriginal'
        with (patch('lgtv.session', new=AsyncMock(return_value=Socket())),
              patch('cytv.tv.fetch_icon', return_value=tuner_icon),
              redirect_stdout(io.StringIO())):
            asyncio.run(self.sync('192.0.2.20', False))
        self.assertEqual(self.files(self.launcher / 'icons'), {'com.webos.app.livetv.png': tuner_icon})


class NativeIconQualityTests(unittest.TestCase):
    def test_largest_native_url_precedes_small_and_unreachable_variants_fall_back(self):
        import base64
        calls = []
        png = b'\x89PNG\r\n\x1a\noriginal'
        def fetch(url):
            calls.append(url)
            if url.endswith('extra.png'):
                raise OSError('unavailable')
            return png
        source = {'extraLargeIcon': 'http://192.0.2.10/extra.png',
                  'largeIcon': 'http://192.0.2.10/large.png',
                  'icon': 'http://192.0.2.10/small.png'}
        value = Inventory('192.0.2.10', b'fallback', fetch).icon(source)
        self.assertEqual(calls, ['http://192.0.2.10/extra.png', 'http://192.0.2.10/large.png'])
        self.assertEqual(base64.b64decode(value.split(',')[1]), png)

    def test_optional_native_icon_metadata_with_wrong_type_falls_back(self):
        png = b'\x89PNG\r\n\x1a\noriginal'
        for value in (None, 123, {}, []):
            with self.subTest(value=value):
                result = Inventory('192.0.2.10', b'fallback', lambda _: png).icon({
                    'extraLargeIcon': value, 'icon': 'http://192.0.2.10/icon.png'})
                self.assertTrue(result.startswith('data:image/png;base64,'))


if __name__ == '__main__':
    unittest.main()
