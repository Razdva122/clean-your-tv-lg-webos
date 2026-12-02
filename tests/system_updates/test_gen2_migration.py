"""Offline admission of independently signed, two-stage generation-2 release sets."""
import hashlib
import gzip
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_build import ROOT, load
from cytv import package


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Gen2MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.check = staticmethod(runpy.run_path(str(ROOT / 'scripts/check-gen2-migration.py'))['verify_migration'])
        cls.build = load('build')
        cls.temp = tempfile.TemporaryDirectory()
        cls.top = Path(cls.temp.name).resolve()
        cls.key = cls.top / 'fixture-key'
        subprocess.run(['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048',
                        '-out', str(cls.key)], capture_output=True, check=True)
        cls.public = subprocess.check_output(['openssl', 'pkey', '-in', str(cls.key), '-pubout']).decode()
        cls.bundle = cls.top / 'installer-system-updater'
        cls.build.build(cls.bundle, single_tile=True)
        cls.engine_raw = cls.build.engine_archive(cls.bundle)
        cls.version = json.loads((cls.bundle / 'bundle.json').read_text())['engine_version']

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def sign(self, value, file):
        import base64
        raw = json.dumps(value).encode()
        signature = subprocess.check_output(['openssl', 'dgst', '-sha256', '-sign', str(self.key)], input=raw)
        file.write_text(json.dumps({k: base64.b64encode(v).decode() for k, v in
                                    [('payload', raw), ('signature', signature)]}))
        return sha(file.read_bytes())

    def make_stage(self, folder, tag, with_ribbon):
        folder.mkdir()
        version = '1.1.0' if with_ribbon else '1.0.0'
        releases = {}
        for variant in ['root', 'root-720p', 'no-root', 'no-root-720p']:
            edition = variant.removesuffix('-720p')
            resolution = '1280x720' if variant.endswith('-720p') else '1920x1080'
            components = []
            for name in (['root'] if edition == 'root' else ['home', 'helper']):
                app = self.build.APPS[name]
                prefix = 'usr/palm/applications/' + app + '/'
                info = dict(id=app, version=version, type='web', main='index.html',
                            visible=False, cytvProductGeneration=2, systemUpdateProtocol=1)
                if name != 'helper':
                    info['resolution'] = resolution
                files = {prefix + 'appinfo.json': json.dumps(info).encode(), prefix + 'index.html': b'Home'}
                files['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(
                    dict(id=app, app=app, version=version, services=[])).encode()
                if with_ribbon and name != 'helper':
                    popup = 'com.cleanyourtv.root.ribbon.popup' if name == 'root' else 'com.gathin.tvhome.ribbon'
                    resources = {key: prefix + key for key in ('index.html', 'ribbon-popup.js', 'apps.js', 'config.js', 'no-root-entry.js')}
                    files.update({v: b'fixture' for v in resources.values()})
                    resources['appinfo.json'] = prefix + 'ribbon-companion/files/appinfo.json'
                    files[resources['appinfo.json']] = json.dumps(dict(id=popup, version=version,
                        type='web', main='index.html', defaultWindowType='popup', visible=False,
                        resolution=resolution, transparent=True, handlesRelaunch=True, keepAlive=True,
                        requiredACG=['application.launcher','network.query'])).encode()
                    files[prefix + 'ribbon-companion/manifest.json'] = json.dumps(
                        dict(schema=1, version=version, files=resources)).encode()
                raw = package.ipk(app, version, files, architecture='arm' if name == 'helper' else 'all')
                component = self.build.component(name, raw, False, tag, resolution, single_tile=True)
                (folder / component['url'].rsplit('/', 1)[1]).write_bytes(raw)
                components.append(component)
            if edition == 'root':
                filename = 'root-infrastructure_' + version + '.tar.gz'
                paths = json.loads((self.bundle / 'infrastructure-paths.json').read_text())
                raw = package.tgz({name: b'fixture' for name in paths}, directories=False)
                (folder / filename).write_bytes(raw)
                components.append(dict(name='root-infrastructure', version=version, kind='infrastructure',
                                       url=components[0]['url'].rsplit('/', 1)[0] + '/' + filename,
                                       size=len(raw), sha256=sha(raw)))
            manifest = dict(schema=2, edition=edition, release=tag, supervisor=3 if with_ribbon else 1,
                            components=components, notes='Offline fixture')
            if with_ribbon:
                manifest['minimumSupervisorVersion'] = '1.2.12'
            elif edition == 'root':
                manifest['minimumSupervisorVersion'] = '1.1.1'
            releases[variant] = manifest
            self.sign(manifest, folder / ('system-update-v2-' + variant + '.json'))
        catalog = self.build.engine_catalog(self.engine_raw, releases, tag, single_tile=True)
        (folder / catalog['engine']['url'].rsplit('/', 1)[1]).write_bytes(self.engine_raw)
        pin = self.sign(catalog, folder / 'system-bootstrap-v2.json')
        return (folder, tag, pin, self.bundle), catalog

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=self.top)
        self.addCleanup(temp.cleanup)
        top = Path(temp.name)
        self.bridge, self.first = self.make_stage(top / 'bridge', 'v9.0.0', False)
        self.target, self.last = self.make_stage(top / 'target', 'v9.1.0', True)

    def check_pair(self, bridge=None, target=None, prior='2.0.0'):
        return self.check(bridge or self.bridge, target or self.target, prior,
                          bootstrap_key=self.public, product_key=self.public)

    def test_four_matching_products_and_installer_engines(self):
        self.assertEqual(self.check_pair(), ('v9.0.0', 'v9.1.0'))

    def replace_stage_engine(self, stage, catalog, bundle):
        folder, tag, _, _ = stage
        raw = self.build.engine_archive(bundle)
        catalog = self.build.engine_catalog(raw, catalog['releases'], tag, single_tile=True)
        (folder / catalog['engine']['url'].rsplit('/', 1)[1]).write_bytes(raw)
        pin = self.sign(catalog, folder / 'system-bootstrap-v2.json')
        return folder, tag, pin, bundle

    def test_target_cannot_use_a_separately_valid_newer_engine(self):
        bundle = self.target[0].parent / 'target-only-engine'
        major, minor, point = self.version.split('.')
        with patch.object(self.build, 'SINGLE_TILE_ENGINE_VERSION', f'{major}.{minor}.{int(point) + 1}'):
            self.build.build(bundle, single_tile=True)
            target = self.replace_stage_engine(self.target, self.last, bundle)
        latest = self.target[0].parent / 'latest'
        with self.assertRaisesRegex(ValueError, 'confirmed bridge engine'):
            self.check(self.bridge, target, '2.0.0', bootstrap_key=self.public,
                       product_key=self.public, latest=latest)
        self.assertFalse(latest.exists())

    def test_matching_engine_archives_can_still_have_an_incompatible_product_reader(self):
        bundle = self.target[0].parent / 'bridge-with-original-policy'
        fixture = ROOT / 'scripts/gen2-predecessor-readers.json.gz'
        original_policy = json.loads(gzip.decompress(fixture.read_bytes()))['policy.js'].encode()
        source = self.build.source
        def with_original_reader(path):
            return original_policy if path == ROOT / 'system-updater/policy.js' else source(path)
        with patch.object(self.build, 'source', side_effect=with_original_reader):
            self.build.build(bundle, single_tile=True)
        bridge = self.replace_stage_engine(self.bridge, self.first, bundle)
        target = self.replace_stage_engine(self.target, self.last, bundle)
        with self.assertRaisesRegex(ValueError, 'bridge product reader'):
            self.check_pair(bridge=bridge, target=target)

    @unittest.skipUnless(os.name == 'posix', 'Real disk-backed device journal requires POSIX')
    def test_authenticated_product_rehearsal_keeps_bridge_after_product_rollback(self):
        rehearsal = ROOT / 'scripts/rehearse-gen2-product.py'
        self.assertTrue(rehearsal.is_file(), 'Missing executable offline product rehearsal')
        run = runpy.run_path(str(rehearsal))['rehearse']
        result = run(self.bridge, self.target, '2.0.0', bootstrap_key=self.public, product_key=self.public)
        self.assertEqual({case['variant'] for case in result}, set(self.first['releases']))
        for case in result:
            self.assertEqual(case['productPhase'], 'rolled-back')
            self.assertTrue(case['originalFilesRestored'])
            self.assertTrue(case['profileRestored'])
            self.assertIs(case['helperSettingsRestored'], True if case['variant'].startswith('no-root') else None)
            self.assertTrue(case['offlineRollback'])
            self.assertEqual(case['activeEngine'], self.version)
            self.assertFalse(case['fullMigrationRollback'])

    def test_latest_keeps_exact_bridge_catalog_and_only_target_products(self):
        latest = self.bridge[0].parent / 'latest'
        self.check(self.bridge, self.target, '2.0.0', bootstrap_key=self.public,
                   product_key=self.public, latest=latest)
        bootstrap = 'system-bootstrap-v2.json'
        direct = ['system-update-v2-' + variant + '.json' for variant in self.last['releases']]
        self.assertEqual({p.name for p in latest.iterdir()}, {bootstrap, *direct})
        self.assertEqual((latest / bootstrap).read_bytes(), (self.bridge[0] / bootstrap).read_bytes())
        for name in direct:
            self.assertEqual((latest / name).read_bytes(), (self.target[0] / name).read_bytes())
        with self.assertRaises(FileExistsError):
            self.check(self.bridge, self.target, '2.0.0', bootstrap_key=self.public,
                       product_key=self.public, latest=latest)

    def test_unsigned_static_layout_uses_distinct_stage_inputs(self):
        prepare = runpy.run_path(str(ROOT / 'scripts/prepare-gen2-migration.py'))
        files = prepare['latest_inputs'](self.first, self.last)
        self.assertEqual(len(files), 5)
        self.assertEqual(files['system-bootstrap-v2.json.unsigned'], self.first)
        for variant, manifest in self.last['releases'].items():
            self.assertEqual(files['system-update-v2-' + variant + '.json.unsigned'], manifest)
        with self.assertRaisesRegex(ValueError, 'predecessor archive'):
            prepare['read_predecessor'](self.bridge[0] / 'system-bootstrap-v2.json', self.bridge[0] / 'extract')

    def test_stale_engine_and_catalog_pin(self):
        with self.assertRaisesRegex(ValueError, 'newer.*engine'):
            self.check_pair(prior=self.version)
        with self.assertRaisesRegex(ValueError, 'catalog pin'):
            self.check_pair(bridge=(self.bridge[0], self.bridge[1], '0'*64, self.bundle))

    def test_signed_direct_feed_from_other_stage(self):
        self.sign(self.last['releases']['root-720p'], self.bridge[0] / 'system-update-v2-root-720p.json')
        with self.assertRaisesRegex(ValueError, 'signed.*manifest'):
            self.check_pair()

    def test_wrong_key_and_signed_target_with_old_reader(self):
        with self.assertRaisesRegex(ValueError, 'signed product manifest'):
            self.check(self.bridge, self.target, '2.0.0', bootstrap_key=self.public)
        with self.assertRaisesRegex(ValueError, 'signed product manifest'):
            self.check(self.bridge, self.target, '2.0.0', product_key=self.public)
        folder, tag, _, bundle = self.bridge
        for variant in self.first['releases']:
            with self.subTest(variant=variant):
                manifest = self.first['releases'][variant]
                previous = manifest.copy()
                manifest.update(supervisor=3, minimumSupervisorVersion='1.2.12')
                self.sign(manifest, folder / ('system-update-v2-' + variant + '.json'))
                pin = self.sign(self.first, folder / 'system-bootstrap-v2.json')
                with self.assertRaisesRegex(ValueError, 'signed product manifest'):
                    self.check_pair(bridge=(folder, tag, pin, bundle))
                self.first['releases'][variant] = previous
                self.sign(previous, folder / ('system-update-v2-' + variant + '.json'))

    def test_mixed_versions_between_graphics_variants(self):
        folder, tag, _, bundle = self.bridge
        manifest = self.first['releases']['no-root-720p']
        helper = next(c for c in manifest['components'] if c['name'] == 'helper')
        app = helper['application']
        prefix = 'usr/palm/applications/' + app + '/'
        files = package.data_files((folder / helper['url'].rsplit('/', 1)[1]).read_bytes())
        info = json.loads(files[prefix + 'appinfo.json'])
        info['version'] = '1.0.1'
        files[prefix + 'appinfo.json'] = json.dumps(info).encode()
        raw = package.ipk(app, info['version'], files, architecture='arm')
        helper.update(self.build.component('helper', raw, False, tag, single_tile=True))
        (folder / helper['url'].rsplit('/', 1)[1]).write_bytes(raw)
        self.sign(manifest, folder / 'system-update-v2-no-root-720p.json')
        pin = self.sign(self.first, folder / 'system-bootstrap-v2.json')
        with self.assertRaisesRegex(ValueError, 'graphics variants'):
            self.check_pair(bridge=(folder, tag, pin, bundle))

    def test_rehashed_protocol_alias_rejected_by_package(self):
        folder, tag, _, bundle = self.target
        for variant, manifest in self.last['releases'].items():
            manifest['supervisor'] = 1
            manifest.pop('minimumSupervisorVersion')
            self.sign(manifest, folder / ('system-update-v2-' + variant + '.json'))
        pin = self.sign(self.last, folder / 'system-bootstrap-v2.json')
        with self.assertRaisesRegex(ValueError, 'package protocol'):
            self.check_pair(bridge=(folder, tag, pin, bundle))

    def test_tampered_asset_and_engine(self):
        for component in (self.first['releases']['no-root-720p']['components'][0], self.first['engine']):
            path = self.bridge[0] / component['url'].rsplit('/', 1)[1]
            raw = path.read_bytes()
            path.write_bytes(raw + b'changed')
            with self.assertRaisesRegex(ValueError, 'asset'):
                self.check_pair()
            path.write_bytes(raw)

    def test_other_engine_under_authentic_catalog_is_refused(self):
        folder, tag, _, bundle = self.bridge
        raw = self.engine_raw + b'another engine'
        engine = self.first['engine']
        engine.update(sha256=sha(raw), size=len(raw))
        (folder / engine['url'].rsplit('/', 1)[1]).write_bytes(raw)
        pin = self.sign(self.first, folder / 'system-bootstrap-v2.json')
        with self.assertRaisesRegex(ValueError, 'installer engine'):
            self.check_pair(bridge=(folder, tag, pin, bundle))
