"""Run in a fresh POSIX interpreter with a generated compatibility payload."""
import copy
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
payload = Path(sys.argv[1]).resolve()
version = sys.argv[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT/'tests/system_updates'))
from test_core import RootIO, profile

# Reuse simulated TV effects, but load the coordinator and verifier from the bundle.
for module in list(sys.modules):
    if module == 'system_updater' or module.startswith('system_updater.'):
        del sys.modules[module]
sys.path.insert(0, str(payload/'system-updater'))
from system_updater.core import Manager
from system_updater.device import Device
from system_updater.support.store import Store

build = runpy.run_path(str(ROOT/'system-updater/build.py'))
check = TestCase()
sign = """
const fs = require('fs'), crypto = require('crypto'), assert = require('assert');
const {privateKey, publicKey} = crypto.generateKeyPairSync('rsa', {modulusLength: 2048});
const raw = fs.readFileSync(0);
const proof = {payload:raw.toString('base64'),
  signature:crypto.sign('RSA-SHA256',raw,privateKey).toString('base64')};
const key = publicKey.export({type:'spki',format:'pem'});
assert.throws(() => require('./system-updater/policy.js').verify(proof,key));
fs.writeFileSync(process.argv[1],key);
process.stdout.write(JSON.stringify(proof));
"""


class Effects(RootIO):
    def install(self, component, *callbacks):
        # The real infrastructure descriptor has no application field.
        item = dict(component)
        item.setdefault('application', None)
        super().install(item, *callbacks)


def advance(manager, phase):
    for _ in range(40):
        result = manager.run()
        if result['phase'] == phase:
            return result
    raise AssertionError((phase, result['phase'], result.get('error')))


def exercise(work):
    store = Store(work/'state', uid=os.getuid())
    device = Device(store, root_state=work/'root', root_updater=work/'updater',
                    installed=work/'apps', uid=os.getuid())
    verifier = work/'policy.js'
    shutil.copyfile(device.code/'system_updater/policy.js', verifier)
    node = os.environ.get('NODE012') or 'node'
    run = subprocess.run

    def verify(argv, **kwargs):
        check.assertEqual(argv, ['/usr/bin/node', str(device.code/'system_updater/policy.js'), 'verify'])
        return run([node, str(verifier), 'verify'], **kwargs)

    for method, data in [('offer', {}), ('package', {}), ('verify', {'proof': {'bootstrap': {}}})]:
        with check.assertRaisesRegex(ValueError, 'offline'):
            device.fetch(method, data)
    for resolution in ('1280x720', '1920x1080'):
        candidate, components = build['offline_root_candidate'](payload, 'v1.1.0', version, resolution)
        candidate['proof'] = json.loads(run(['node', '-e', sign, str(work/'release-public.pem')],
            cwd=ROOT, input=json.dumps(candidate).encode(), stdout=subprocess.PIPE, check=True).stdout)
        with patch.object(subprocess, 'run', verify):
            check.assertEqual(device._verify_release(candidate, 'root'), candidate)
        device.require_graphics(candidate, resolution)
        with check.assertRaisesRegex(ValueError, 'graphics'):
            device.require_graphics(candidate, '1920x1080' if resolution == '1280x720' else '1280x720')

    # Use distinct launcher versions and a shared standalone updater.
    old = work/'old'
    old.mkdir()
    run([sys.executable, 'root-edition/build.py', '--output', str(old/'root'), '--version', '0.0.0',
         '--resolution', '1920x1080', '--legacy-node-beta'], cwd=ROOT, check=True)
    shutil.copytree(payload/'root-updater', old/'root-updater')
    prior, originals = build['release_set'](old, 'root', 'v1.0.0')
    store.write('baseline', prior)
    (device.state/'cache').mkdir()
    for release, artifacts in ((prior, originals), (candidate, components)):
        for item in release['components']:
            device.cached(item).write_bytes(artifacts[item['name']])
            device.cached(item).chmod(0o600)
    device.graphics_resolution = lambda: '1920x1080'
    device.require_components = device.integrity = lambda: None
    with patch.object(subprocess, 'run', verify):
        with patch('shutil.disk_usage', return_value=SimpleNamespace(free=0)):
            with check.assertRaisesRegex(ValueError, 'Insufficient space'):
                device.prepare(candidate, prior)
        io = Effects()
        io.current, io.candidate = copy.deepcopy(prior), candidate
        io.prepare = device.prepare
        manager = Manager(store, io)
        manager.install('root', 'v1.1.0', profile())
        io.outcomes = [True, True, 'crash']
        with check.assertRaises(KeyboardInterrupt):
            advance(manager, 'verifying')
        manager = Manager(store, io)
        for phase, expected, final in [('verifying', version, 'complete'),
                                       ('verifying-rollback', '0.0.0', 'rolled-back')]:
            tx = advance(manager, phase)
            restored = manager.restore_profile('root')
            check.assertEqual(restored['profile'], profile())
            check.assertEqual(restored['version'], expected)
            manager.healthy('root', tx['id'], expected)
            advance(manager, final)
            if final == 'complete':
                check.assertEqual(io.calls.count('install:root:' + version), 1)
                manager.rollback()
        check.assertEqual(store.read('current-root'), prior)
        io.calls.clear()
        io.outcomes = ['crash']
        manager.install('root', 'v1.1.0', profile())
        with check.assertRaises(KeyboardInterrupt):
            advance(manager, 'verifying')
        manager = Manager(store, io)
        check.assertEqual(manager.run()['phase'], 'recovery-required')
        manager.rollback()
        manager.run()
        check.assertEqual([c for c in io.calls if c.startswith('install:')], ['install:root:' + version])


with tempfile.TemporaryDirectory() as temp:
    exercise(Path(temp).resolve())
