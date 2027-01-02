"""Desktop staging of the same clean Home/Helper archives used by Homebrew."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

from cytv import package, package_identity as ids


def member(resolution=None, *, state=False, customized=False, service_version=None, ota=1):
    if resolution:
        app, service, version, arch = ids.HOME, ids.HOME_SERVICE, ids.HOME_VERSION, 'all'
    else:
        app, service, version, arch = ids.HELPER, ids.HELPER_SERVICE, ids.HELPER_VERSION, 'arm'
    files = {
        f'usr/palm/applications/{app}/appinfo.json': dict(
            id=app, version=version, resolution=resolution, cytvTwoPackage=True),
        f'usr/palm/packages/{app}/packageinfo.json': dict(
            app=app, id=app, version=version, services=[service]),
        f'usr/palm/services/{service}/services.json': dict(id=service),
        f'usr/palm/services/{service}/package.json': dict(name=service, version=service_version or version)}
    if ota is not None:
        files[f'usr/palm/applications/{app}/appinfo.json']['cytvPairOTA'] = ota
    raw = {name: json.dumps(value).encode() for name, value in files.items()}
    if resolution:
        raw[f'usr/palm/applications/{app}/apps.js'] = (
            b'customized' if customized else b'window.TV_APPS = {apps:[],inputs:[]};\n')
    if state:
        raw[f'usr/palm/applications/{app}/state/ssap-key.json'] = b'fixture'
    return package.ipk(app, version, raw, architecture=arch)


class UnifiedPackages(unittest.TestCase):
    def setUp(self):
        script = Path(__file__).resolve().parents[2] / 'scripts/build-cytv.py'
        self.stage = runpy.run_path(str(script))['stage_unified_no_root_packages']
        self.api = self.stage.__globals__
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.root/'release-versions.json').write_text('{}')
        self.pair = [('helper.ipk', member()), ('launcher.ipk', member('1920x1080')),
                     ('launcher-720p.ipk', member('1280x720'))]

    def test_build_uses_identical_pair_builders_for_both_channels(self):
        from homebrew import two_package
        with patch.object(two_package, '_build_helper', return_value=b'helper') as helper, \
                patch.object(two_package, '_build_home', side_effect=lambda api, res, clean: res.encode()) as home, \
                patch.object(two_package, 'entry', side_effect=lambda raw, *args: raw):
            packages = dict(two_package.unified_packages())
            helper.assert_called_once()
            for resolution, name in ids.GRAPHICS.items():
                self.assertEqual(two_package.build(resolution, clean=True),
                                 [packages[name], packages['helper.ipk']])
            self.assertTrue(all(call.args[-1] is True for call in home.call_args_list + helper.call_args_list))

    def test_opt_in_payload_binds_all_four_files_and_detects_damage(self):
        def prepare(payload, work, versions):
            (payload/'legacy').write_bytes(b'old')
            (payload/'payload.json').write_text(json.dumps({'files': {'legacy': hashlib.sha256(b'old').hexdigest()}}))

        with patch.dict(self.api, ROOT=self.root, _prepare_payload=prepare,
                        verify_release_versions=lambda *_: None), \
                patch('homebrew.two_package.unified_packages', return_value=self.pair) as build:
            with self.api['_payload_build']() as root:
                self.assertNotIn('unified_no_root', package.verify_payload(root))
                build.assert_not_called()
            with self.api['_payload_build'](unified_no_root=True) as root:
                outer = package.verify_payload(root)
                self.assertIs(outer['unified_no_root'], True)
                prefix = root/'unified-no-root'
                inner = json.loads((prefix/'manifest.json').read_bytes())
                self.assertEqual(inner['graphics'], ids.GRAPHICS)
                self.assertEqual(set(outer['files']), {'legacy', 'unified-no-root/manifest.json'} |
                                 {'unified-no-root/' + name for name, _ in self.pair})
                for name, raw in self.pair:
                    self.assertEqual((prefix/name).read_bytes(), raw)
                    self.assertEqual(inner['files'][name], outer['files']['unified-no-root/'+name])
                (prefix/'helper.ipk').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'integrity'):
                    package.verify_payload(root)

    def test_each_package_requires_exact_ota_protocol_before_staging(self):
        for index, (name, resolution) in enumerate([('helper.ipk', None), ('launcher.ipk', '1920x1080'),
                                                    ('launcher-720p.ipk', '1280x720')]):
            for ota in (None, True, '1', 2):
                with self.subTest(name=name, ota=ota):
                    entries = self.pair.copy()
                    entries[index] = (name, member(resolution, ota=ota))
                    with patch('homebrew.two_package.unified_packages', return_value=entries), \
                            self.assertRaisesRegex(ValueError, 'Unexpected unified package contents'):
                        self.stage(self.root)
                    self.assertFalse((self.root/'unified-no-root').exists())

    def test_bad_inventory_is_not_published(self):
        for entries in (self.pair[:-1], self.pair + self.pair[:1],
                        [('helper.ipk', member(state=True))] + self.pair[1:],
                        [('helper.ipk', member(service_version='0.0.0'))] + self.pair[1:],
                        self.pair[:2] + [('launcher-720p.ipk', member('1920x1080'))],
                        self.pair[:2] + [('launcher-720p.ipk', member('1280x720', customized=True))]):
            with patch('homebrew.two_package.unified_packages', return_value=entries), self.assertRaises(ValueError):
                self.stage(self.root)
            self.assertFalse((self.root/'unified-no-root').exists())

    def test_clean_catalog_is_built_and_hashed_separately_from_desktop_root(self):
        from unittest.mock import Mock
        pair = self.root / 'pair'
        pair.mkdir()
        (self.root / 'original-updater').mkdir()
        (self.root / 'original-updater/fixture').write_bytes(b'original')
        (self.root / 'beta-removal').mkdir()
        (self.root / 'beta-removal/fixture').write_bytes(b'recovery')
        payload = self.root / 'payload'
        payload.mkdir()
        versions = dict(root='0.7.8', helper=ids.HELPER_VERSION)
        launcher = {'brand-v2-icon.png': b'icon', 'appinfo.json': b'{"version":"1.0.0"}'}
        builds = {}

        def compile_bundle(command, *, cwd, check):
            if command[1] != 'root-edition/build.py':
                return
            self.assertEqual(command[0], sys.executable)
            self.assertTrue(check)
            folder = Path(command[command.index('--output') + 1])
            folder.mkdir()  # The Root compiler requires an existing parent.
            name = folder.relative_to(payload).as_posix()
            self.assertEqual(command[command.index('--version') + 1], versions['root'])
            graphics = command[command.index('--resolution') + 1]
            builds[name] = (graphics, '--single-tile' in command)
            split = name.startswith(('pair-catalog/', 'root-chooser'))
            self.assertEqual('--home-chooser' in command, split)
            self.assertIn('--split-overlay', command)
            (folder / 'release.json').write_bytes(json.dumps(builds[name]).encode())

        stubs = {name: Mock() for name in ('stage_installer_support', 'stage_theme_previews',
                                           'stage_brand_assets', 'stage_installer_docs', 'stage_c1_root')}
        with patch.dict(self.api, **stubs, no_root_home_sources=lambda: (launcher, {})), \
                patch.object(package, 'ROOT_APP', ids.ROOT_HOME), \
                patch('scripts.chinese_fonts.with_fonts', side_effect=lambda app: app), \
                patch('importlib.metadata.distribution', return_value=Mock(files=[])), \
                patch('subprocess.run', side_effect=compile_bundle):
            self.api['_prepare_payload'](payload, self.root, versions, fresh_pair=pair)
        manifest = package.verify_payload(payload)
        self.assertIs(manifest['pair_catalog'], True)
        self.assertEqual(manifest['beta_removal'], 1)
        self.assertIn('beta-removal/fixture', manifest['files'])
        self.assertEqual(manifest['files']['original-updater/fixture'],
                         hashlib.sha256(b'original').hexdigest())
        self.assertNotIn('legacy_root_beta', manifest)
        self.assertNotIn('single_tile', manifest)
        self.assertIs(manifest['root_chooser'], True)
        self.assertIs(manifest['root_native_overlay'], True)
        self.assertIs(stubs['stage_c1_root'].call_args.kwargs['native_split'], True)
        self.assertEqual(len(builds), 6)
        for graphics, name in [('1920x1080', 'root'), ('1280x720', 'root-720p')]:
            self.assertEqual(manifest['graphics'][graphics]['root'], name)
            self.assertEqual(builds[name], (graphics, False))
            chooser = name.replace('root', 'root-chooser')
            self.assertEqual(builds[chooser], (graphics, False))
            self.assertIn(chooser + '/release.json', manifest['files'])
            self.assertEqual(builds['pair-catalog/' + name], (graphics, True))
            self.assertIn('pair-catalog/' + name + '/release.json', manifest['files'])
        (payload / 'pair-catalog/root-720p/release.json').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'integrity mismatch'):
            package.verify_payload(payload)

    def test_incompatible_unified_build_flags(self):
        import contextlib
        import io
        for args in (['--single-tile'], ['--payload-only','--single-tile'], ['--payload-only','--desktop']):
            with patch.object(sys, 'argv', ['build-cytv.py', '--unified-no-root', *args]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
                self.api['main']()
            self.assertEqual(failure.exception.code, 2)
