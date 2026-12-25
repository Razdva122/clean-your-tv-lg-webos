import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cytv import gen2_profile as profile
from cytv.errors import UserError


def snapshot(edition):
    layout = '{"version":1,"ids":["b","a"],"hidden":["c"],"catalog":[]}'
    return {
        'schema': 1, 'edition': edition, 'source': '1.22.0', 'target': '1.23.1',
        'resolution': '1920x1080',
        'home': {'schema': 1, 'config': {'columns': 5, 'dockApps': [], 'hiddenApps': ['test']},
                 'inventory': {'apps': [], 'inputs': []}, 'settings': {'tvhome.language': 'ru', 'tvhome.layout': layout}},
        'browser': {'schema': 1, 'themes': [], 'wallpapers': [], 'local': {
            'tvhome.language': 'ru', 'tvhome.layout': layout
        }},
        'screensaver': {'enabled': True, 'scope': 'global', 'mode': 'clock', 'assetId': '',
                        'quality': 'auto', 'clockOverlay': True, 'idleTimeoutMs': 90000,
                        'clock': {'locale': 'en-US', 'hour12': False}}}


class BrowserOriginTests(unittest.TestCase):
    def test_downscaled_poster_readers_must_migrate_together(self):
        # The previous Home supports the same profile format, but its theme
        # reader does not export the personal poster decoder's new dependency.
        old_theme = 'b9add7d29e3c71b6370e89aabbbb8e8e27a57e520bc126c36c8187bc81247359'
        old_personal = '00981de7a00f6808400b7baf6546f53005c7d396d22edf9593e6b2e73c534f4a'
        theme = 'd8038e073308ae1932cacd4bf72618cc5b26984238a5dea2bd6fe08dd434941d'
        personal = 'd350009c727ae1f02af0ab88df7fe60ddffb4a27cd92d2bcad586c8520cd41e3'
        readers = profile._HUNGARIAN_READERS
        profile._verify_poster_readers(readers, old_theme, old_personal)
        profile._verify_poster_readers(readers, theme, personal)
        for group, data, wallpaper in ((readers, old_theme, personal), (readers, theme, old_personal),
                                       (profile._MEDIA_READERS, theme, personal)):
            with self.subTest(data=data, wallpaper=wallpaper), self.assertRaises(ValueError):
                profile._verify_poster_readers(group, data, wallpaper)

    def test_only_unique_exact_bound_home_page_is_usable(self):
        app = 'com.gathin.tvhome'
        origin = 'file:///media/developer/apps/usr/palm/applications/' + app + '/index.html'
        row = {'type': 'page', 'url': origin, 'webSocketDebuggerUrl': 'ws://localhost:9998/devtools/page/01'}
        self.assertEqual(profile._page([row], app), (origin, '/devtools/page/01'))
        for entries in ([row, row], [dict(row, url=origin + '?copy')], [dict(row, type='iframe')],
                        [dict(row, url='https://example.com/' + app + '/index.html')],
                        [dict(row, webSocketDebuggerUrl='ws://localhost:9998/devtools/browser/a')]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                profile._page(entries, app)

    def test_theme_budget_is_separate_from_local_storage(self):
        original = snapshot('no-root')
        original['browser']['themes'] = [dict(digest='a'*64, descriptor={}, files={'image': 'a' * (4*1024*1024)})]
        profile._state(original)
        original['browser']['themes'][0]['files']['image'] *= 2
        with self.assertRaises(ValueError):
            profile._state(original)

    def test_only_the_owner_profile_can_be_replayed(self):
        edition = 'no-root'
        installer = SimpleNamespace(profile={'edition': edition})
        original = snapshot(edition)
        with patch.object(profile, '_target', return_value=('1.23.1', '1.23.1')):
            profile.verify_backup(installer, original)
            for section, key in [('home', 'renewal'), ('browser', 'allOrigins'), ('screensaver', 'service'),
                                 ('browser.local', 'paired-key')]:
                altered = copy.deepcopy(original)
                obj = altered
                for part in section.split('.'):
                    obj = obj[part]
                obj[key] = 'secret'
                with self.assertRaises(UserError):
                    profile.verify_backup(installer, altered)

    def test_preflight_starts_only_the_exact_installed_home_once(self):
        from unittest.mock import Mock
        installer = SimpleNamespace(profile={'edition': 'no-root'}, remote=Mock())
        installer.remote.luna.return_value = {'returnValue': True}
        with patch.object(profile, '_installed', return_value='1.22.0'), patch.object(profile.time,'sleep'), \
                patch.object(profile, '_home_operation', side_effect=[profile._PageMissing(), False, 100]):
            profile._ready(installer, '1.22.0','1920x1080','1.23.1')
        installer.remote.luna.assert_called_once_with('com.webos.applicationManager/launch',
                                                       {'id':'com.gathin.tvhome'}, timeout=5)

    def test_profile_and_media_preflight_rejects_cross_store_mismatch(self):
        installer = SimpleNamespace(profile={'edition':'no-root'})
        with patch.object(profile, '_target', return_value=('1.23.1','1.23.1')):
            for kind in ('language','media','too-large','different-edition'):
                original = snapshot('no-root')
                if kind == 'language':
                    original['browser']['local']['tvhome.language'] = 'en'
                elif kind == 'media':
                    original['screensaver'].update(mode='photo', assetId='personal-photo')
                elif kind == 'too-large':
                    original['browser']['local']['tvhome.layout'] = 'a' * (3*1024*1024)
                else:
                    original['edition'] = 'root'
                with self.subTest(kind=kind), self.assertRaises(UserError):
                    profile.verify_backup(installer, original)

    def test_restore_requires_the_bound_new_version_then_a_new_document_and_matching_state(self):
        installer = SimpleNamespace(profile={'edition':'no-root'})
        backup = snapshot('no-root')
        with patch.object(profile, '_target', return_value=('1.23.1','1.23.1')), \
                patch.object(profile, '_ready') as ready, patch.object(profile, '_home_operation') as operation:
            with patch.object(profile, '_installed', return_value='1.22.0'), self.assertRaises(UserError):
                profile.restore(installer, backup)
            ready.assert_not_called()
            operation.assert_not_called()
            with patch.object(profile, '_installed', return_value='1.23.1'), \
                    patch.object(profile,'matches',return_value=True):
                profile.restore(installer, backup)
            operation.assert_not_called()
            operation.return_value = 123456
            with patch.object(profile, '_installed', return_value='1.23.1'), \
                    patch.object(profile,'matches',side_effect=[False,False]), self.assertRaises(UserError):
                profile.restore(installer, backup)
            self.assertEqual(operation.call_args.args[1], 'restore')
            self.assertEqual(ready.call_args.kwargs, {'previous_navigation':123456})

    def test_existing_ssh_channels_carry_only_the_fixed_inspector_operation(self):
        from http.client import parse_headers
        import socket
        from concurrent.futures import ThreadPoolExecutor
        from unittest.mock import Mock
        from websockets.server import ServerProtocol
        from websockets.sync.server import ServerConnection

        app = 'com.gathin.tvhome'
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
                    self.assertEqual(operation['params']['functionDeclaration'],profile._FUNCTION)
                    self.assertEqual(operation['params']['arguments'][0],{'value':'ready'})
                    connection.send(json.dumps({'id':2,'result':{'result':{'value':True}}}))

        jobs = []
        servers = iter((catalog,page))
        installer = SimpleNamespace(profile={'edition':'no-root'},remote=Mock())
        transport = installer.remote.client.get_transport.return_value
        with ThreadPoolExecutor(max_workers=2) as pool:
            def channel(kind, address, sender, *, timeout):
                self.assertEqual((kind,address,sender), ('direct-tcpip',('127.0.0.1',9998),('127.0.0.1',0)))
                local, peer = socket.socketpair()
                jobs.append(pool.submit(next(servers),peer))
                return local
            transport.open_channel.side_effect=channel
            self.assertTrue(profile._home_operation(installer,'ready','1.22.0','1920x1080','1.23.1'))
            for job in jobs:
                job.result(timeout=3)

    def test_capture_stops_if_target_or_inspector_unavailable(self):
        installer = SimpleNamespace(profile={'edition': 'no-root'}, tv_info={'graphics_resolution':'1920x1080'},
                                    select_graphics=lambda: None)
        with patch.object(profile, '_target', return_value=('1.23.1','1.23.1')), \
                patch.object(profile, '_installed', return_value='1.22.0'), \
                patch.object(profile, '_home_operation', side_effect=ValueError('sensitive TV info')):
            with self.assertRaises(UserError) as caught:
                profile.capture(installer)
            self.assertNotIn('sensitive', str(caught.exception))


def archived_browser():
    # Rehearse the renderer operation with the actual four pinned local product packages.
    import hashlib
    import subprocess
    import tempfile
    from pathlib import Path
    from cytv import package

    products = Path('build/gen2-migration-c50e02b9')
    digests = {
        ('bridge','1920x1080'): 'cac81da41ef7beccff3a00d7c5ee8d5cc355680fd7e5391272571f1b8ca648d0',
        ('bridge','1280x720'): 'bed825ce14143f1e589b3751dc2ea19d1e83de36106681bfeec09368625765e8',
        ('target','1920x1080'): '133e5de5bd91d4c6ade8404c77c209a536d2f48a680da71331645883fcb55bbb',
        ('target','1280x720'): 'b83d84b3ba7061110e00ae1133d34dffce0b4984a996db3ae20424db4a989ba3',
    }
    scripts = ('theme-policy','theme-data','theme-store','wallpaper-library','personal-wallpaper',
               'browser-profile','user-data','profile-bootstrap')
    with tempfile.TemporaryDirectory() as tmp:
        for suffix, resolution in (('', '1920x1080'), ('_720p', '1280x720')):
            data = {'fn': profile._FUNCTION, 'resolution': resolution}
            for name, stage, version in (('before','bridge','1.22.0'),('after','target','1.23.1')):
                asset = products / stage / f'com.gathin.tvhome_{version}{suffix}_all.ipk'
                raw = asset.read_bytes()
                if hashlib.sha256(raw).hexdigest() != digests[stage, resolution]:
                    raise ValueError('Unexpected archived product bytes')
                files = package.data_files(raw)
                owner = 'usr/palm/applications/com.gathin.tvhome/'
                info = json.loads(files[owner+'appinfo.json'])
                assert (info['id'], info['version'], info['resolution']) == ('com.gathin.tvhome', version, resolution)
                for filename, digest in profile._COMMON.items():
                    assert hashlib.sha256(files[owner+filename]).hexdigest() == digest
                assert hashlib.sha256(files[owner+'theme-store.js']).hexdigest() in profile._THEME_STORES
                directory = Path(tmp) / (name+suffix)
                directory.mkdir()
                for script in scripts:
                    filename = script + '.js'
                    (directory / filename).write_bytes(files[owner + filename])
                data[name] = str(directory)
                data['sourceVersion' if name == 'before' else 'targetVersion'] = version
            subprocess.run(['node','tests/cytv/gen2-profile-browser.cjs','--archived'], input=json.dumps(data),
                           text=True, check=True, timeout=60)


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--archived-browser']:
        archived_browser()
    else:
        unittest.main()
