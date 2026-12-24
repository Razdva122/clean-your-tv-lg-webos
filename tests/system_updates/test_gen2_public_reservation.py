"""Positive control: a separately provisioned wire-3 reader receives B at its normal feed."""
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

import test_gen2_migration as migration
from test_core import ROOT, Store, single_tile_profile
import installation
from system_updater import bootstrap, cli


class PublicReservationTests(unittest.TestCase):
    def test_provisioned_reader_reserves_the_authenticated_product(self):
        fixture = migration.Gen2MigrationTests()
        fixture.setUpClass()
        self.addCleanup(fixture.tearDownClass)
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.exercise(fixture.bridge, fixture.target, fixture.public, fixture.public)

    def exercise(self, bridge, target, bootstrap_key, product_key):
        # HTTPS and the platform engine-state read are simulated. Validate the
        # actual signed files again at each request, including at confirmation.
        gate = runpy.run_path(str(ROOT / 'scripts/check-gen2-migration.py'))
        def catalog(stage):
            folder = Path(stage[0])
            envelope = (folder / 'system-bootstrap-v2.json').read_bytes()
            self.assertEqual(hashlib.sha256(envelope).hexdigest(), stage[2])
            feeds = {v: json.loads((folder / ('system-update-v2-' + v + '.json')).read_bytes())
                     for v in gate['VARIANTS']}
            proof = dict(envelope=json.loads(envelope), feeds=feeds, reader=str(ROOT / 'system-updater'),
                         bootstrapKey=bootstrap_key, productKey=product_key)
            return json.loads(subprocess.check_output(['node', '-e', gate['VERIFY']], input=json.dumps(proof).encode()))

        previous = catalog(bridge)
        offered = catalog(target)
        latest = target
        def feed(method, code=None):
            self.assertEqual(method, 'offer')
            envelope = (Path(latest[0]) / 'system-bootstrap-v2.json').read_bytes()
            return {'proof': json.loads(envelope), 'catalog': catalog(latest)}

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
                latest = bridge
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
