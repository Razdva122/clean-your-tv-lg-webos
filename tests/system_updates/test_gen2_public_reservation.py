"""Normal signed single-tile updates from an installed Ribbon product."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from cytv import package, package_identity as ids
from test_build import load
from test_core import ROOT, Store, single_tile_profile
import installation
from system_updater import bootstrap, cli


VARIANTS = ('root', 'root-720p', 'no-root', 'no-root-720p')
VERIFY = """
const fs = require('node:fs');
const data = JSON.parse(fs.readFileSync(0));
const engine = require(data.reader + '/engine-policy');
const policy = require(data.reader + '/policy');
const catalog = engine.verify(data.envelope, data.bootstrapKey, 2);
for (const [variant, feed] of Object.entries(data.feeds)) {
  const manifest = policy.verify(feed, data.productKey, 2);
  if (!require('node:util').isDeepStrictEqual(manifest, catalog.releases[variant]))
    throw Error('Signed product manifest differs from bootstrap');
}
process.stdout.write(JSON.stringify(catalog));
"""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class PublicReservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = load('build')
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.top = Path(cls.temp.name).resolve()
        cls.key = cls.top / 'fixture-key'
        subprocess.run(['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048',
                        '-out', str(cls.key)], capture_output=True, check=True)
        cls.public = subprocess.check_output(['openssl', 'pkey', '-in', str(cls.key), '-pubout']).decode()
        cls.bundle = cls.top / 'installer-system-updater'
        cls.build.build(cls.bundle, single_tile=True)
        cls.engine_raw = cls.build.engine_archive(cls.bundle)

    def sign(self, value, file):
        import base64
        raw = json.dumps(value).encode()
        signature = subprocess.check_output(['openssl', 'dgst', '-sha256', '-sign', str(self.key)], input=raw)
        file.write_text(json.dumps({k: base64.b64encode(v).decode() for k, v in
                                    [('payload', raw), ('signature', signature)]}))
        return sha(file.read_bytes())

    def make_stage(self, folder, tag, version):
        folder.mkdir()
        releases = {}
        for variant in VARIANTS:
            edition = variant.removesuffix('-720p')
            resolution = '1280x720' if variant.endswith('-720p') else '1920x1080'
            components = []
            for name in (['root'] if edition == 'root' else ['home', 'helper']):
                app = self.build.APPS[name]
                prefix = 'usr/palm/applications/' + app + '/'
                info = dict(id=app, version=version, type='web', main='index.html',
                            visible=False, cytvProductGeneration=2, systemUpdateProtocol=1)
                if app in (ids.HOME, ids.HELPER):
                    del info['cytvProductGeneration']
                    info.update(visible=True, cytvTwoPackage=True, cytvPairOTA=1)
                if name != 'helper':
                    info['resolution'] = resolution
                files = {prefix + 'appinfo.json': json.dumps(info).encode(), prefix + 'index.html': b'Home'}
                files['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(
                    dict(id=app, app=app, version=version, services=[])).encode()
                if name != 'helper' and app != ids.HOME:
                    popup = 'com.cleanyourtv.root.ribbon.popup' if name == 'root' else 'com.gathin.tvhome.ribbon'
                    if app == ids.ROOT_HOME:
                        popup = ids.ROOT_RIBBON
                    resources = {key: prefix + key for key in ('index.html', 'ribbon-popup.js', 'apps.js', 'config.js', 'no-root-entry.js')}
                    files.update({v: b'fixture' for v in resources.values()})
                    resources['appinfo.json'] = prefix + 'ribbon-companion/files/appinfo.json'
                    files[resources['appinfo.json']] = json.dumps(dict(id=popup, version=version,
                        type='web', main='index.html', defaultWindowType='popup', visible=False,
                        resolution=resolution, transparent=True, handlesRelaunch=True, keepAlive=True,
                        requiredACG=['application.launcher','network.query'])).encode()
                    files[prefix + 'ribbon-companion/manifest.json'] = json.dumps(
                        dict(schema=1, version=version, files=resources)).encode()
                if name != 'helper':
                    protocol = package.companion_protocol(files, app)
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
            manifest = dict(schema=2, edition=edition, release=tag, supervisor=protocol,
                            components=components, notes='Offline fixture')
            if protocol == 3:
                manifest['minimumSupervisorVersion'] = '1.2.12'
            releases[variant] = manifest
            self.sign(manifest, folder / ('system-update-v2-' + variant + '.json'))
        catalog = self.build.engine_catalog(self.engine_raw, releases, tag, single_tile=True)
        (folder / catalog['engine']['url'].rsplit('/', 1)[1]).write_bytes(self.engine_raw)
        pin = self.sign(catalog, folder / 'system-bootstrap-v2.json')
        return folder, tag, pin

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=self.top)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.prior = self.make_stage(self.work / 'installed', 'v9.0.0', '1.0.0')
        self.target = self.make_stage(self.work / 'update', 'v9.1.0', '1.1.0')

    def catalog(self, stage):
        folder, _, pin = stage
        envelope = (folder / 'system-bootstrap-v2.json').read_bytes()
        self.assertEqual(sha(envelope), pin)
        feeds = {v: json.loads((folder / ('system-update-v2-' + v + '.json')).read_bytes())
                 for v in VARIANTS}
        proof = dict(envelope=json.loads(envelope), feeds=feeds, reader=str(ROOT / 'system-updater'),
                     bootstrapKey=self.public, productKey=self.public)
        return json.loads(subprocess.check_output(['node', '-e', VERIFY], input=json.dumps(proof).encode(),
                                                  stderr=subprocess.PIPE))

    def test_signed_feed_from_another_release_is_refused(self):
        name = 'system-update-v2-root-720p.json'
        shutil.copyfile(self.prior[0] / name, self.target[0] / name)
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.catalog(self.target)
        self.assertIn(b'Signed product manifest differs from bootstrap', error.exception.stderr)

    def test_invalid_product_signature_is_refused(self):
        path = self.target[0] / 'system-update-v2-no-root.json'
        feed = json.loads(path.read_bytes())
        signature = feed['signature']
        feed['signature'] = ('A' if signature[0] != 'A' else 'B') + signature[1:]
        path.write_text(json.dumps(feed))
        with self.assertRaises(subprocess.CalledProcessError):
            self.catalog(self.target)

    @unittest.skipUnless(os.name == 'posix', 'Disk-backed device journals need POSIX')
    def test_changed_engine_and_product_bytes_are_refused(self):
        harness = runpy.run_path(str(Path(__file__).with_name('product_rehearsal.py')))
        catalog = self.catalog(self.target)
        for item in (catalog['engine'], catalog['releases']['no-root-720p']['components'][0]):
            with self.subTest(asset=item['url'].rsplit('/', 1)[1]):
                path = self.target[0] / item['url'].rsplit('/', 1)[1]
                raw = path.read_bytes()
                path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
                with self.assertRaisesRegex(ValueError, 'differs from the signed manifest'):
                    harness['asset'](self.target[0], item)

    def signed_products(self):
        import uuid
        harness = runpy.run_path(str(Path(__file__).with_name('product_rehearsal.py')))
        first, last = self.catalog(self.prior), self.catalog(self.target)
        proof = json.loads((self.prior[0] / 'system-bootstrap-v2.json').read_bytes())
        archive = harness['asset'](self.prior[0], first['engine'])

        def verify(record):
            self.assertEqual(record, proof)
            return first

        slots = harness['activation'].Slots(harness['Store'](self.work / 'engine-state', uid=os.geteuid()),
                                            self.work / 'original', verify)
        slot = slots.stage(proof, archive)
        operation = uuid.uuid4().hex
        slots.begin(operation, slot)
        slots.confirm(operation)
        self.assertEqual(slots.active(), slot)
        return harness, first, last, slots, slot

    @unittest.skipUnless(os.name == 'posix', 'Disk-backed device journals need POSIX')
    def test_product_update_and_offline_rollback_keep_engine_and_profile(self):
        harness, first, last, slots, slot = self.signed_products()
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                case = self.work / variant
                case.mkdir()
                result = harness['exercise'](case, self.target[0], self.public, variant,
                    first['releases'][variant], last['releases'][variant], self.prior[0], self.target[0],
                    slots, check_again=True)
                self.assertEqual(result['productPhase'], 'rolled-back')
                self.assertTrue(result['originalFilesRestored'])
                self.assertTrue(result['profileRestored'])
                self.assertTrue(result['offlineRollback'])
                self.assertIs(result['helperSettingsRestored'], True if variant.startswith('no-root') else None)
                self.assertEqual(slots.active(), slot)

    def test_provisioned_reader_reserves_the_authenticated_product(self):
        # Recheck the signed catalogs on every request, including confirmation.
        target = self.target
        previous = self.catalog(self.prior)
        offered = self.catalog(target)
        latest = target
        def feed(method, code=None):
            self.assertEqual(method, 'offer')
            envelope = (Path(latest[0]) / 'system-bootstrap-v2.json').read_bytes()
            return {'proof': json.loads(envelope), 'catalog': self.catalog(latest)}

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            runtime = bootstrap.Bootstrap(root / 'system', uid=os.getuid())
            ownership = installation.Ownership(Store(root / 'owner', uid=os.getuid()))
            runtime.product.write('bootstrap-bundle', {'bundle': {
                'product_schema': 2, 'engine_version': offered['engine']['version']}})
            prior = previous['releases']['no-root']
            state = dict(edition='no-root', resolution='1920x1080', release='v0.0.0',
                         components=[{k: c[k] for k in ('name', 'version')} for c in prior['components']])
            def engine_call(code, method, payload):
                self.assertEqual(code, runtime.code)
                if method == 'engine-state':
                    self.assertEqual(payload, {'edition': 'no-root'})
                    return state
                self.assertEqual(method, 'engine-profile')
                return cli.engine_request(method, payload, runtime.product, None)

            journals = {'system-engine': runtime.store, 'system-update': runtime.product}
            paths = {installation.JOURNALS[name][0]: store for name, store in journals.items()}
            def journal(path):
                return paths[path].read('transaction') if path in paths else None

            operation = installation.device_operation
            def local_operation(owner, **kwargs):
                return operation(owner, ownership=ownership, read=journal, **kwargs)

            host_node = shutil.which('node')
            run = subprocess.run
            def host_run(argv, **kwargs):
                if argv == ['/usr/bin/node', '--version']:
                    argv = [host_node, '--version']
                return run(argv, **kwargs)

            request = dict(edition='no-root', release=target[1], profile=single_tile_profile())
            with patch.object(bootstrap, 'policy', side_effect=feed), \
                 patch.object(runtime, 'call', side_effect=engine_call), \
                 patch.object(installation, 'Ownership', return_value=ownership), \
                 patch.object(installation, 'device_operation', side_effect=local_operation), \
                 patch.object(subprocess, 'run', side_effect=host_run), patch.object(runtime, 'wake') as wake:
                offer = runtime.handle('check', {'edition': 'no-root'})
                self.assertTrue(offer['canInstall'])
                self.assertEqual(offer['release'], target[1])
                latest = self.prior
                with self.assertRaisesRegex(ValueError, 'Signed update offer changed'):
                    runtime.handle('install', request)
                latest = target
                with ownership.operation('product', 'other.json') as other:
                    with self.assertRaises(installation.Busy):
                        runtime.handle('install', request)
                    self.assertEqual(ownership.status(), other)
                    ownership.stage(other, 'complete', terminal=True)
                self.assertIsNone(runtime.transaction())
                self.assertFalse(list(Path(runtime.store.root).glob('profile-*.json')))
                wake.assert_not_called()
                result = runtime.handle('install', request)
                tx = runtime.transaction()
                self.assertEqual((result['id'], tx['phase'], tx['release']), (tx['id'], 'preparing', target[1]))
                self.assertFalse(tx['engineOnly'])
                self.assertEqual(tx['proof'], json.loads((Path(target[0]) / 'system-bootstrap-v2.json').read_bytes()))
                self.assertEqual(runtime.store.read(tx['profile']), request['profile'])
                self.assertEqual(tx['profileDigest'], hashlib.sha256(bootstrap.encode(request['profile'])).hexdigest())
                lease = ownership.status()
                self.assertEqual((lease['id'], lease['owner'], lease['terminal']), (tx['lease'], 'system-engine', False))
                wake.assert_called_once_with()
