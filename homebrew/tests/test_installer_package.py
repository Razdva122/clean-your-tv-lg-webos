import hashlib
import io
import json
import runpy
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
from cytv import package
from homebrew import build
from homebrew.component_catalog import desktop_entries, write_catalog

class InstallerPackageTests(unittest.TestCase):
    def raw(self,files):return build.installer_ipk('0.0.0',files)

    def test_setup_packager_control(self):
        for app in ('click.cytv.installer', 'click.cytv.setup'):
            with self.subTest(app=app):
                prefix = f'usr/palm/applications/{app}/'
                info = dict(id=app, version='1.2.3', title='Setup', type='web',
                            main='index.html', icon='icon.png', vendor='CYTV', requiredACG=[])
                files = {
                    prefix + 'appinfo.json': json.dumps(info).encode(),
                    prefix + 'icon.png': (Path(__file__).resolve().parents[2] / 'assets/icons/setup-root.png').read_bytes(),
                    prefix + 'index.html': b'<script src="test.js"></script>',
                    prefix + 'test.js': b'// Preserve exact JS bytes\nwindow.test = true;\n',
                    f'usr/palm/packages/{app}/packageinfo.json':
                        json.dumps(dict(id=app, version='1.2.3', app=app)).encode(),
                }
                if app == 'click.cytv.installer':
                    files[prefix + 'payload/bundle/services.json'] = b'{"id":"other.service"}'
                    files[prefix + 'payload/bundle/offline.ipk'] = b'opaque'
                raw = build.installer_ipk('1.2.3', files, app_id=app)
                self.assertEqual(raw, build.installer_ipk('1.2.3', dict(reversed(files.items())), app_id=app))
                self.assertEqual(package.data_files(raw), files)
                lines = build.ipk_control_lines(raw)
                for field in (f'Installed-Size: {sum(map(len, files.values()))}',
                              'webOS-Package-Format-Version: 2', 'Section: misc', 'Priority: optional'):
                    self.assertEqual(lines.count(field), 1, field)
                self.assertEqual(sum(line.startswith('webOS-Packager-Version: ') for line in lines), 1)
                self.assertFalse(any(line.startswith('X-CYTV-Packager:') for line in lines))
                with patch('homebrew.ares.subprocess.run', side_effect=FileNotFoundError):
                    with self.assertRaises(FileNotFoundError):
                        build.installer_ipk('1.2.3', files, app_id=app)
        legacy = self.raw({'index.html': b'Hello'})
        self.assertFalse(any(line.startswith('webOS-') for line in build.ipk_control_lines(legacy)))

    def test_ares_output_must_match_staged_files(self):
        from homebrew.ares import _payload
        expected = {'file': b'ab'}
        for changed in ({}, {'file': b'cd'}, {'file': b'ab', 'extra': b''}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                _payload(package.tgz(changed), {'file': 'file'}, expected, 'packageinfo.json')

    def test_forced_c3_setup_must_be_visibly_distinct(self):
        with tempfile.TemporaryDirectory() as work, patch('scripts.tv_web_build.compile_web', side_effect=lambda f: f):
            root = Path(work).resolve()
            (root / 'root').mkdir()
            (root / 'root/release.json').write_text('{}')
            (root / 'edition').mkdir()
            (root / 'edition/edition.py').write_text('QA_LOCAL_C3 = True')
            (root / 'manifest.json').write_text('{}')
            manifest = {'versions': {}, 'files': {'edition/edition.py': {'size': 18}},
                        'runtime': {'required_space': 0}}
            with patch.object(build, 'verify_offline', return_value=manifest):
                ipk = build.build_installer(root, root / 'out')
                setup = build.installer_files(ipk.read_bytes())[build.APP_PREFIX + 'setup.html']
                self.assertIn(b'<h1 id="heading">CYTV Root Setup - C3 No-root QA</h1>', setup)
                files = build.tile_web_files('0.0.0', versions={})
                files[build.APP_PREFIX + 'setup.html'] = b'<h1>changed</h1>'
                with patch.object(build, 'tile_web_files', return_value=files):
                    with self.assertRaisesRegex(ValueError, 'QA heading'):
                        build.build_installer(root, root / 'unmarked')

    def test_homebrew_payload_requires_a_hidden_new_generation_home(self):
        info = {'id': build.IDENTITIES['root'], 'cytvProductGeneration': 2, 'visible': False}
        build.require_tile_home(info)
        for incompatible in ({'visible': True}, {'cytvProductGeneration': 1},
                             {'cytvProductGeneration': '2'}, {'id': 'com.gathin.tvhome'}):
            with self.subTest(incompatible), self.assertRaisesRegex(ValueError, 'second-generation'):
                build.require_tile_home(dict(info, **incompatible))

    def test_complete_homebrew_tile_retains_standard_sdk_access(self):
        with patch('scripts.tv_web_build.compile_web', side_effect=lambda files: files):
            files = build.tile_web_files('0.0.0', versions={})
        info = json.loads(files[build.APP_PREFIX + 'appinfo.json'])
        self.assertEqual(info['title'], 'CYTV Root Setup')
        self.assertEqual(files[build.APP_PREFIX+'icon.png'], (Path(__file__).resolve().parents[2]/'assets/icons/setup-root.png').read_bytes())
        self.assertNotIn('requiredACG', info)
        self.assertEqual(info['cytvTileProtocol'], 1)
        self.assertIn(build.APP_PREFIX + 'setup.html', files)

        for name in ('debloat.html', 'debloat-page.js', 'root-settings.css',
                     'root-post-install.js', 'root-post-install-locales.js'):
            self.assertTrue(build.APP_PREFIX + name in files, 'Missing tile asset: ' + name)
        page = files[build.APP_PREFIX + 'debloat.html']
        self.assertLess(page.index(b'src="debloat-page.js"'), page.index(b'src="root-post-install.js"'))

    def test_host_tiles_bind_one_edition_and_exclude_homebrew_installer(self):
        with tempfile.TemporaryDirectory() as temp, patch('scripts.tv_web_build.compile_web', side_effect=lambda files: files):
            for edition in ('root','no-root'):
                target = Path(temp) / (edition+'.ipk')
                self.assertEqual(build.build_tile(target,'1.2.3',edition), target)
                raw = target.read_bytes()
                info = build.installer_metadata(raw)
                self.assertEqual(info['cytvTileEdition'], edition)
                self.assertEqual(info['requiredACG'], ['application.launcher'])
                self.assertEqual((info['cytvTileProtocol'], info['title']), (1, 'Clean Your TV'))
                files = build.installer_files(raw)
                for name in ('debloat.html', 'debloat-page.js', 'root-post-install.js'):
                    self.assertNotIn(build.APP_PREFIX + name, files.keys())
                self.assertIn(json.dumps(edition).encode(), files[build.APP_PREFIX+'tile-config.js'])
                self.assertIn(build.APP_PREFIX+'recovery.html', files)
                self.assertFalse(any(name.endswith(('setup.html','bridge.js','bootstrap.js')) or '/payload/' in name for name in files))
            with self.assertRaises(ValueError):
                build.build_tile(Path(temp)/'unknown.ipk','1.2.3','auto')

    def test_homebrew_catalog_can_read_installed_size_in_bytes(self):
        files = {build.APP_PREFIX + 'index.html': b'x' * 12000,
                 build.PACKAGE_INFO: b'{}'}
        raw = build.installer_ipk('0.0.0', files)
        with tarfile.open(fileobj=io.BytesIO(package.read_ar(raw)['control.tar.gz'])) as archive:
            lines = archive.extractfile('control').read().decode().splitlines()
        self.assertEqual([line for line in lines if line.startswith('Installed-Size:')],
                         ['Installed-Size: 12002'])
        self.assertEqual(build.installer_files(raw), files)

    def test_metadata_rejects_absent_or_incorrect_control_size(self):
        info = {'id': build.APP_ID, 'version': '0.0.0', 'title': 'Clean Your TV',
                'type': 'web', 'main': 'index.html'}
        parts = package.read_ar(self.raw({build.APP_PREFIX + 'appinfo.json': json.dumps(info).encode()}))
        with tarfile.open(fileobj=io.BytesIO(parts['control.tar.gz'])) as archive:
            control = archive.extractfile('control').read().decode()
        line = next(line for line in control.splitlines(keepends=True) if line.startswith('Installed-Size:'))
        for replacement in ('', 'Installed-Size: -1\n', 'Installed-Size: 1\n',
                            'Installed-Size: many\n', line + line):
            with self.subTest(replacement=replacement):
                parts['control.tar.gz'] = package.tgz({'control': control.replace(line, replacement).encode()})
                with self.assertRaisesRegex(ValueError, 'Installed-Size'):
                    build.installer_metadata(package.ar(parts))

    def test_dedicated_metadata_reader_accepts_only_fixed_installer_identity(self):
        prefix='usr/palm/applications/io.github.razdva122.cytvinstaller/'
        raw=self.raw({prefix+'appinfo.json':json.dumps({'id':'io.github.razdva122.cytvinstaller','version':'0.0.0','title':'Clean Your TV','type':'web','main':'index.html'}).encode(),prefix+'payload/runtime.tar.gz':b'x'*(17*1024*1024)})
        with self.assertRaises(ValueError):package.data_files(raw)
        self.assertEqual(build.installer_metadata(raw)['version'],'0.0.0')
        with self.assertRaises(ValueError):build.installer_metadata(self.raw({'usr/palm/applications/foreign/appinfo.json':b'{}'}))
    def test_large_nested_root_package_has_a_scoped_limit(self):
        prefix=build.APP_PREFIX+'payload/'
        root=prefix+'root/com.cleanyourtv.root.preview_0.9.2_all.ipk'
        payload=b'x'*(17*1024*1024)
        raw=self.raw({root:payload})
        self.assertEqual(build.installer_files(raw),{root:payload})
        with self.assertRaises(ValueError):package.data_files(raw)
        for name in (prefix+'root/foreign_0.9.2_all.ipk',
                     prefix+'root/com.cleanyourtv.root.preview_invalid_all.ipk',
                     prefix+'other/com.cleanyourtv.root.preview_0.9.2_all.ipk',
                     prefix+'root/unexpected.bin'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                build.installer_files(self.raw({name:payload}))
        with self.assertRaises(ValueError):
            build.installer_files(self.raw({root:b'x'*(64*1024*1024+1)}))

    def test_large_baseline_cache_package_has_a_scoped_limit(self):
        prefix=build.APP_PREFIX+'payload/baseline/cache/'
        name=prefix+'a'*64
        payload=b'x'*(17*1024*1024)
        self.assertEqual(build.installer_files(self.raw({name:payload})),{name:payload})
        for invalid in (prefix+'a'*63,prefix+'g'*64,
                        build.APP_PREFIX+'payload/other/cache/'+'a'*64):
            with self.subTest(name=invalid),self.assertRaises(ValueError):
                build.installer_files(self.raw({invalid:payload}))
        with self.assertRaises(ValueError):
            build.installer_files(self.raw({name:b'x'*(64*1024*1024+1)}))

    def test_large_no_root_media_only_use_their_fixed_package_paths(self):
        prefix = build.APP_PREFIX + 'payload/no-root/'
        media = b'x' * (17 * 1024 * 1024)
        files = {prefix + name: media for name in ('launcher.ipk', 'launcher-720p.ipk', 'screensaver.ipk',
                                                  'ribbon.ipk', 'ribbon-720p.ipk')}
        self.assertEqual(build.installer_files(self.raw(files)), files)
        for name in ('helper.ipk', 'other.ipk', 'subdir/launcher.ipk'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                build.installer_files(self.raw({prefix + name: media}))

    def no_root_payload(self, folder, change=None, *, ribbon=False):
        graphics = {'1920x1080': {'launcher': 'launcher.ipk', 'root': 'root'},
                    '1280x720': {'launcher': 'launcher-720p.ipk', 'root': 'root-720p'}}
        version = '1.2.3'
        archives = {'fallback.png': b'tile fallback icon'}
        for name, app, service, architecture, kind, main, attributes in (
            ('launcher.ipk', 'com.gathin.tvhome', 'com.gathin.tvhome.renewal', 'all', 'web', 'index.html',
             {'resolution': '1920x1080', 'cytvProductGeneration': 2, 'systemUpdateProtocol': 1}),
            ('launcher-720p.ipk', 'com.gathin.tvhome', 'com.gathin.tvhome.renewal', 'all', 'web', 'index.html',
             {'resolution': '1920x1080' if change == 'graphics' else '1280x720',
              'cytvProductGeneration': 2, 'systemUpdateProtocol': 1}),
            ('helper.ipk', 'com.local.nativehome', 'com.local.nativehome.service', 'arm', 'native', 'detach',
             {'cytvProductGeneration': 2}),
            ('screensaver.ipk', 'com.cleanyourtv.screensaver', None, 'all', 'web', 'index.html',
             {'defaultWindowType': 'popup'}),
        ):
            prefix = 'usr/palm/applications/' + app + '/'
            info = dict(attributes, id=app, version=version, type=kind, main=main, title=app, icon='icon.png',
                        visible=(name == 'helper.ipk' and change == 'visible'))
            metadata = {'id': app, 'version': version, 'app': app, 'services': [service] if service else []}
            members = {prefix + 'appinfo.json': json.dumps(info).encode(), prefix + main: b'entry', prefix + 'icon.png': b'icon',
                       'usr/palm/packages/' + app + '/packageinfo.json': json.dumps(metadata).encode()}
            if service:
                members['usr/palm/services/' + service + '/services.json'] = json.dumps({'id': service}).encode()
                members['usr/palm/services/' + service + '/package.json'] = json.dumps({'version': version}).encode()
            control_app = 'foreign.application' if name == 'helper.ipk' and change == 'control' else app
            archives[name] = package.ipk(control_app, version, members, architecture=architecture)
            if ribbon and app == 'com.gathin.tvhome':
                members[prefix + 'no-root-entry.js'] = b'entry'
                members[prefix + 'ribbon-card.js'] = b'card'
                archives[name] = package.ipk(control_app, version, members)
        popup_names = {'1920x1080': 'ribbon.ipk', '1280x720': 'ribbon-720p.ipk'}
        if ribbon:
            app = 'com.gathin.tvhome.ribbon'
            prefix = 'usr/palm/applications/' + app + '/'
            for resolution, name in popup_names.items():
                info = dict(id=app, version=version, type='web', main='index.html', visible=False,
                            defaultWindowType='popup', transparent=True, handlesRelaunch=True, keepAlive=True,
                            requiredACG=['application.launcher', 'network.query'], resolution=resolution)
                meta = dict(id=app, app=app, version=version, services=[])
                files = {prefix + n: b'entry' for n in ('index.html', 'no-root-entry.js', 'ribbon-popup.js')}
                if change == 'popup-permissions':
                    info['requiredACG'].append('application.operation')
                if change == 'popup-resolution':
                    info['resolution'] = '1280x720'
                if change == 'popup-version':
                    info['version'] = '1.2.2'
                if change == 'popup-service':
                    files['usr/palm/services/foreign/service.js'] = b'entry'
                files[prefix + 'appinfo.json'] = json.dumps(info).encode()
                files['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(meta).encode()
                archives[name] = package.ipk('other' if change == 'popup-control' else app, version, files)
        manifest = {'schema': 1, 'graphics': graphics, 'launcher': 'launcher.ipk', 'helper': 'helper.ipk',
                    'home_version': version, 'helper_version': version, 'screensaver': 'screensaver.ipk',
                    'screensaver_version': version, 'files': {name: hashlib.sha256(data).hexdigest()
                                                             for name, data in archives.items()}}
        if change == 'hash':
            archives['launcher.ipk'] += b'changed'
        if change == 'replace-tile':
            manifest['single_tile'] = {'no-root': 'tile-no-root.ipk'}
        if ribbon:
            manifest['ribbon'] = popup_names
        if change == 'swapped-homes':
            graphics['1920x1080']['launcher'] = 'launcher-720p.ipk'
            graphics['1280x720']['launcher'] = 'launcher.ipk'
        if change == 'missing-companion':
            manifest.pop('ribbon')
            for name in popup_names.values():
                archives.pop(name)
                manifest['files'].pop(name)
        for name, data in archives.items():
            (folder / name).write_bytes(data)
        (folder / 'payload.json').write_text(json.dumps(manifest))
        return manifest

    def test_component_catalog_keeps_original_feed_and_selects_matching_ribbon(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            desktop = root / 'desktop'
            desktop.mkdir()
            manifest = self.no_root_payload(desktop)
            base = 'https://example.invalid/parity'
            original = ['com.gathin.tvhome', 'com.local.nativehome', 'com.cleanyourtv.screensaver']
            def cards(resolution, name):
                output = root / name
                write_catalog(output, base, desktop_entries(desktop, resolution))
                return output, json.loads((output/'apps.json').read_bytes())['packages']
            _, legacy = cards('1920x1080', 'original')
            self.assertEqual([card['id'] for card in legacy], original)

            builder = runpy.run_path(str(Path(__file__).resolve().parents[2]/'scripts/build-cytv.py'))
            sources = builder['no_root_home_sources']()
            variants = {'1920x1080': ('launcher.ipk', 'ribbon.ipk'),
                        '1280x720': ('launcher-720p.ipk', 'ribbon-720p.ipk')}
            manifest['ribbon'] = {resolution: names[1] for resolution, names in variants.items()}
            for resolution, names in variants.items():
                pair = builder['build_no_root_home'](*sources, resolution, single_tile=True, version='1.2.3')
                for name, raw in zip(names, pair):
                    (desktop/name).write_bytes(raw)
                    manifest['files'][name] = hashlib.sha256(raw).hexdigest()
            (desktop/'payload.json').write_text(json.dumps(manifest))
            for resolution, (_, popup) in variants.items():
                output, entries = cards(resolution, resolution)
                self.assertEqual([card['id'] for card in entries], original + ['com.gathin.tvhome.ribbon'])
                card = entries[-1]
                record = json.loads((output / card['manifestUrl'].removeprefix(base + '/')).read_bytes())
                self.assertEqual(record['ipkHash']['sha256'], manifest['files'][popup])
                self.assertEqual((output / record['ipkUrl'].removeprefix(base + '/')).read_bytes(),
                                 (desktop / popup).read_bytes())
            # Internally valid popup with a new manifest hash still has to match its selected Home recipe.
            raw = (desktop/'ribbon.ipk').read_bytes()
            files = package.data_files(raw)
            files['usr/palm/applications/com.gathin.tvhome.ribbon/ribbon-popup.js'] += b'\n'
            changed = package.ipk('com.gathin.tvhome.ribbon', '1.2.3', files, shared_directories=True)
            (desktop/'ribbon.ipk').write_bytes(changed)
            manifest['files']['ribbon.ipk'] = hashlib.sha256(changed).hexdigest()
            (desktop/'payload.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Ribbon'):
                cards('1920x1080', 'mismatch')
            self.assertFalse((root/'mismatch').exists())

    def test_routed_home_requires_matching_service_free_companions(self):
        for change in (None, 'popup-permissions', 'popup-resolution', 'popup-version', 'popup-service',
                       'popup-control', 'missing-companion', 'swapped-homes'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory).resolve()
                manifest = self.no_root_payload(folder, change, ribbon=True)
                if change is None:
                    self.assertEqual(build.verify_no_root_payload(folder), manifest)
                    for resolution, name in manifest['ribbon'].items():
                        self.assertEqual(package.ribbon_payload(folder, manifest, resolution),
                                         ((folder / name).read_bytes(), '1.2.3'))
                else:
                    with self.assertRaises(ValueError):
                        package.verify_payload(folder)

    def test_no_root_payload_carries_only_hidden_desktop_compatible_product_packages(self):
        for change in (None, 'graphics', 'visible', 'hash', 'replace-tile', 'control'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory).resolve()
                manifest = self.no_root_payload(folder, change)
                verify = getattr(build, 'verify_no_root_payload', None)
                self.assertIsNotNone(verify, 'Missing No-root payload validation')
                if change is None:
                    self.assertEqual(verify(folder), manifest)
                    self.assertEqual(package.verify_payload(folder), manifest)
                else:
                    with self.assertRaises(ValueError):
                        verify(folder)

    def test_stage_original_desktop_packages_without_rebuilding(self):
        for ribbon in (False, True):
            with self.subTest(ribbon=ribbon), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                desktop = root / 'desktop'
                desktop.mkdir()
                manifest = self.no_root_payload(desktop, ribbon=ribbon)
                with self.assertRaisesRegex(ValueError, 'single-tile desktop payload'):
                    build.stage_no_root_payload(root, root / 'legacy', root, desktop)
                manifest['single_tile'] = dict(package.TILE_FILES, version='1.2.3')
                (desktop / 'payload.json').write_text(json.dumps(manifest))
                out = root / 'out'
                build.stage_no_root_payload(root, out, root, desktop)
                for name in build.NO_ROOT_FILES | set(manifest.get('ribbon', {}).values()):
                    self.assertEqual((desktop / name).read_bytes(), (out / name).read_bytes(), name)

    def test_no_root_installer_imports_with_only_the_shipped_modules(self):
        source = Path(build.__file__).resolve().parents[1] / 'cytv'
        with tempfile.TemporaryDirectory() as directory:
            staged = Path(directory) / 'cytv'
            staged.mkdir()
            for module in build.NO_ROOT_MODULES:
                name = module + '.py'
                (staged / name).write_bytes((source / name).read_bytes())
            build.stage_sources(staged / 'tv')
            build.stage_websockets(staged.parent)
            completed = subprocess.run([sys.executable, '-I', '-B', '-S', '-c',
                'import sys; sys.path.insert(0, sys.argv[1]); from cytv.operations import Installer; '
                'from cytv.tv import SSAP; from types import SimpleNamespace; '
                'client=SimpleNamespace(host="localhost",call=lambda _:dict(launchPoints=[dict(id="app",title="App")],devices=[],apps=[])); '
                'assert SSAP.inventory(client,b"fallback")["apps"][0]["id"]=="app"',
                directory], capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_no_root_runtime_stages_a_pure_python_websocket_client_and_license(self):
        stage = getattr(build, 'stage_websockets', None)
        self.assertIsNotNone(stage, 'Missing No-root Python dependency staging')
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            stage(folder)
            self.assertTrue((folder / 'websockets-15.0.1.dist-info/LICENSE').stat().st_size)
            self.assertFalse(any(path.suffix != '.py' for path in (folder / 'websockets').rglob('*') if path.is_file()))
            completed = subprocess.run([sys.executable, '-I', '-B', '-S', '-c',
                'import sys; sys.path.insert(0, sys.argv[1]); '
                'from websockets.sync.client import connect; '
                'from websockets import __version__; print(__version__)', str(folder)],
                capture_output=True, check=True, text=True)
            self.assertEqual(completed.stdout.strip(), '15.0.1')

    def test_duplicate_and_link_entries_are_rejected(self):
        prefix='usr/palm/applications/io.github.razdva122.cytvinstaller/'
        for kind in ('duplicate','link','oversize'):
            out=io.BytesIO()
            with tarfile.open(fileobj=out,mode='w:gz') as archive:
                member=tarfile.TarInfo(prefix+'appinfo.json');member.size=2;archive.addfile(member,io.BytesIO(b'{}'))
                if kind=='duplicate':archive.addfile(member,io.BytesIO(b'{}'))
                elif kind=='link':
                    member=tarfile.TarInfo(prefix+'link');member.type=tarfile.SYMTYPE;member.linkname='/etc/passwd';archive.addfile(member)
                else:
                    member=tarfile.TarInfo(prefix+'oversize');member.size=17*1024*1024;archive.addfile(member,io.BytesIO(b'x'*member.size))
            raw=package.ar({'debian-binary':b'2.0\n','control.tar.gz':package.tgz({'control':b'Package: io.github.razdva122.cytvinstaller\nVersion: 0.0.0\n'}),'data.tar.gz':out.getvalue()})
            with self.subTest(kind=kind),self.assertRaises(ValueError):build.installer_metadata(raw)

if __name__=='__main__':unittest.main()
