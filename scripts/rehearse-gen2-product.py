#!/usr/bin/env python3
"""Exercise signed gen2 products and product rollback in private host directories.

Uses real slot, journal, profile, product-policy and companion code. TV installer
events, routing, graphics and launcher health are simulated. No device or network IO.
"""
import argparse
import base64
import importlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import types
import uuid


ROOT = Path(__file__).resolve().parents[1]
if os.name != 'posix':
    raise SystemExit('The host rehearsal needs POSIX file modes and journal locks.')
preflight = runpy.run_path(str(ROOT / 'scripts/check-gen2-migration.py'))
package = preflight['package']
read = preflight['setup']['safe']
digest = preflight['digest']


def host_module(name, folder):
    module = types.ModuleType(name)
    module.__path__ = [str(folder)]
    sys.modules[name] = module


# Execute only checked-out project code; supplied archives are treated as data.
host_module('gen2_rehearsal', ROOT / 'system-updater')
host_module('gen2_rehearsal.support', ROOT / 'root-edition/updater')
sys.path.insert(0, str(ROOT / 'root-edition'))
Device = importlib.import_module('gen2_rehearsal.device').Device
core = importlib.import_module('gen2_rehearsal.core')
activation = importlib.import_module('gen2_rehearsal.activation')
support = importlib.import_module('gen2_rehearsal.support.package')
Store = activation.Store


def checked_catalog(stage):
    raw = read(Path(stage[0]) / 'system-bootstrap-v2.json')
    if digest(raw) != stage[2]:
        raise ValueError('Signed bootstrap pin changed after preflight')
    proof = json.loads(raw)
    return proof, json.loads(base64.b64decode(proof['payload'], validate=True))


def asset(folder, component):
    raw = read(folder / component['url'].rsplit('/', 1)[1])
    if len(raw) != component['size'] or digest(raw) != component['sha256']:
        raise ValueError('Product asset changed after preflight')
    return raw


def inventory(directory):
    return {path.relative_to(directory).as_posix(): digest(path.read_bytes())
            for path in directory.rglob('*') if path.is_file()}


def replace_tree(directory, files):
    # All destinations are below a new TemporaryDirectory; names are validated
    # again before materializing even previously authenticated package DATA.
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(mode=0o700)
    for name, data in files.items():
        package.safe_name(name)
        path = directory / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.write_bytes(data)


def direct_offer(latest, edition, resolution, key, proof=None):
    js = """
const policy = require('./system-updater/policy');
const fs = require('fs'), path = require('path');
const args = JSON.parse(fs.readFileSync(0));
const name = policy.feedName(args.edition, args.resolution, 2);
const proof = args.proof === null ? JSON.parse(fs.readFileSync(path.join(args.latest, name))) : args.proof;
const manifest = policy.verify(proof, args.key, 2);
if (manifest.edition !== args.edition) throw Error('Wrong product edition');
policy.graphics(manifest, args.resolution);
process.stdout.write(JSON.stringify({...manifest, proof}));
"""
    result = subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, timeout=20,
                            input=json.dumps(dict(latest=str(latest), edition=edition,
                                                  resolution=resolution, key=key, proof=proof)).encode())
    if result.returncode:
        raise ValueError('Stage A could not verify the selected direct product feed')
    return json.loads(result.stdout)


class HostProduct:
    """Simulate platform effects by replacing and reading back actual package DATA."""
    now = staticmethod(time.time)

    def __init__(self, directory, latest, key, variant, prior, target, old, new, store, slots):
        self.root, self.latest, self.key = directory, latest, key
        self.edition = variant.removesuffix('-720p')
        self.resolution = '1280x720' if variant.endswith('-720p') else '1920x1080'
        self.original, self.target, self.store, self.slots = prior, target, store, slots
        self.adapter = Device(store, code=slots.active(), root_state=directory/'root-state',
                              root_updater=directory/'standalone', installed=directory/'helper', uid=os.geteuid())
        self.prior = dict(schema=2, edition=self.edition, release='v0.0.0', components=[])
        self.sources = {}
        self.hashes = {}
        self.suspended = False
        self.connected = True
        self.state, self.uid = self.adapter.state, self.adapter.uid
        self.installed_root = directory / 'companions'
        (directory / 'journal/cache').mkdir()
        for manifest, folder in ((prior, old), (target, new)):
            for component in manifest['components']:
                self.sources[component['url']] = folder
                self.hashes[component['sha256']] = {
                    name: digest(raw) for name, raw in self.files(component).items()}
        for component in prior['components']:
            self.adapter.cached(component).write_bytes(self.raw(component))
            local = {k:v for k,v in component.items() if k != 'url'}
            local['local'] = True
            if local['kind'] == 'infrastructure':
                local['files'] = self.hashes[component['sha256']]
                local['absent'] = []
            self.prior['components'].append(local)
            replace_tree(self.root / component['name'], self.files(component))
        self.store.write('baseline', self.prior)
        self.place_companions(prior)
        self.mutable = {}
        if self.edition == 'no-root':
            state = self.adapter.installed_root/'usr/palm/applications/com.local.nativehome/state'
            state.mkdir(parents=True, exist_ok=True)
            self.mutable = {state/'screensaver-preference.json': json.dumps(dict(
                enabled=True, scope='global', mode='video', assetId='ribbon-video', quality='1080p',
                idleTimeoutMs=300000, clockOverlay=False)).encode(),
                state/'control.json': b'{"cmd":"stop"}', state/'stop-generation': b'S'+b'c'*32}
            for path, raw in self.mutable.items():
                path.write_bytes(raw)
                path.chmod(0o660)

    def raw(self, component):
        if not self.connected:
            raise ValueError('Original release directories are offline')
        if 'url' not in component:
            component = next(c for c in self.original['components']
                             if c['name'] == component['name'] and c['sha256'] == component['sha256'])
        return asset(self.sources[component['url']], component)

    def files(self, component, *, cached=False):
        raw = self.cache_bytes(component) if cached else self.raw(component)
        if digest(raw) != component['sha256'] or len(raw) != component['size']:
            raise ValueError('Cached product changed')
        return support.archive(raw) if component['kind'] == 'infrastructure' else package.data_files(raw)

    def companions(self, manifest):
        launcher = next(c for c in manifest['components'] if c['name'] in ('root', 'home'))
        prefix = 'usr/palm/applications/' + launcher['application'] + '/'
        files = self.files(launcher, cached=True)
        popup = support.RIBBON if self.edition == 'root' else support.NO_ROOT_RIBBON
        result = {}
        for app_id in (support.SCREENSAVER, popup):
            selected = support.companion_files(files, prefix, app_id)
            if selected:
                result.update(selected[1])
        return result

    def place_companions(self, manifest):
        replace_tree(self.root / 'companions', self.companions(manifest))

    # The actual engine's check/offer performs version checks, baseline and
    # graphics matching, and signed release readback. Replace its transport only.
    offer = Device.offer
    check = Device.check
    _verify_release = Device._verify_release
    _baseline = Device._baseline
    require_graphics = staticmethod(Device.require_graphics)

    def integrity(self):
        if self.slots.active() != self.adapter.code:
            raise ValueError('Expected confirmed bridge slot')

    def require_components(self):
        if not (self.root / ('root' if self.edition == 'root' else 'home')).is_dir():
            raise ValueError('Host product root missing')

    def product_schema(self):
        return self.adapter.product_schema()

    def graphics_resolution(self):
        return self.resolution

    cached = Device.cached
    cache_bytes = Device.cache_bytes
    companion_targets = Device.companion_targets

    def require_normal_root(self):
        self.adapter.require_normal_root()

    def atomic(self, path, raw, mode, exclusive=False):
        self.adapter.atomic(path, raw, mode, exclusive=exclusive)

    def legacy_no_root_companion(self, *args, **kwargs):
        raise ValueError('Host rehearsal requires original signed companion bytes')

    def inspect(self, raw, component):
        return self.adapter.inspect(raw, component)

    def installed(self, application):
        name = next(c['name'] for c in self.original['components'] if c.get('application') == application)
        path = self.root/name/'usr/palm/applications'/application/'appinfo.json'
        return json.loads(path.read_bytes())['version']

    def fetch(self, method, payload, binary=False):
        if method in ('offer', 'package') and not self.connected:
            raise ValueError('Host artifact transport is disconnected')
        if method != 'offer' and not isinstance(payload.get('proof'), dict):
            raise ValueError('The original signed product proof is missing')
        candidate = direct_offer(self.latest, self.edition, self.resolution, self.key,
                                 payload.get('proof') if method != 'offer' else None)
        manifest = {k:v for k,v in candidate.items() if k != 'proof'}
        if manifest != self.target:
            raise ValueError('Direct product differs from selected target')
        if method == 'offer' and payload == {'edition': self.edition, 'resolution': self.resolution}:
            return {'candidate': candidate}
        if payload.get('proof') != candidate['proof']:
            raise ValueError('Wrong product proof')
        if method == 'verify':
            return manifest
        if method == 'package' and binary:
            return self.raw(next(c for c in manifest['components'] if c['name'] == payload['name']))
        raise ValueError('Unknown host transport operation')

    def prepare(self, candidate, prior):
        Device.prepare(self, candidate, prior)
        self.connected = False  # Simulate losing access to both feeds and download URLs.

    def verify_installed(self, component):
        tree = self.root / component['name']
        observed = inventory(tree)
        if component['name'] == 'helper':
            for path in self.mutable:
                observed.pop(path.relative_to(tree).as_posix(), None)
        return observed == self.hashes[component['sha256']]

    def verify_baseline(self, manifest):
        return all(self.verify_installed(c) for c in manifest['components'])

    def install(self, component, submitted, terminal, intent):
        data = self.files(component, cached=True)
        intent()
        submitted({'hostSimulation': True})
        replace_tree(self.root / component['name'], data)
        if component['name'] == 'helper':
            if any(p.exists() for p in self.mutable):
                raise ValueError('Helper replacement retained test mutable state')
            self.adapter.restore_mutable()
            if any(p.read_bytes()!=raw or p.stat().st_mode & 0o777 != 0o660 for p,raw in self.mutable.items()):
                raise ValueError('Helper preferences or Stop changed on restoration')
        terminal({'success': self.verify_installed(component), 'hostSimulation': True})

    def sync_screensaver(self, tx, rollback):
        self.place_companions(tx['prior' if rollback else 'candidate'])

    def verify_screensaver(self, tx, rollback):
        expected = self.companions(tx['prior' if rollback else 'candidate'])
        return inventory(self.root / 'companions') == {n: digest(b) for n, b in expected.items()}

    def check_legacy(self):
        pass  # No TV services, leases or other device updaters exist on the host.

    def suspend(self, tx):
        self.adapter.snapshot_mutable()
        self.suspended = True

    def routing_safe(self):
        return self.suspended

    def launch(self, edition):
        if edition != self.edition:
            raise ValueError('Foreign launcher')

    def finish(self, tx):
        self.suspended = False
        return {'hostSimulation': True}


def exercise(directory, latest, key, variant, first, last, old, new, slots, *, check_again=False):
    store = Store(directory / 'journal', uid=os.geteuid())
    host = HostProduct(directory, latest, key, variant, first, last, old, new, store, slots)
    profile = dict(schema=1, inventory=dict(apps=[], inputs=[]),
                   config=dict(columns=6, dockApps=[], hiddenApps=[]), settings={'tvhome.language': 'ru'},
                   browserState=dict(schema=1, local={'tvhome.language':'ru', 'tvhome.clockFormat':'24h',
                       'tvhome.theme.choice.v1':'{"id":"builtin:ribbon","title":"Ribbon"}'}, themes=[],
                       wallpapers=[dict(key='slot', value=dict(source='builtin:black-hole', envelope=None))]))
    manager = core.Manager(store, host)
    first_companions = inventory(directory / 'companions')
    offer = host.check(host.edition)
    if not offer['canInstall'] or offer['release'] != last['release']:
        raise ValueError('Product admission refused: ' + offer['reason'])
    tx = manager.install(host.edition, last['release'], profile)

    def advance(phase):
        for _ in range(32):
            # Re-create the coordinator at every boundary using its durable journal.
            current = core.Manager(store, host).run()
            if current['phase'] == phase:
                return
            if current['phase'] in core.FINISHED | {'recovery-required'}:
                raise ValueError('Unexpected rehearsal phase: ' + current['phase'])
        raise ValueError('Product rehearsal did not reach ' + phase)

    for rollback, manifest in ((False, last), (True, host.prior)):
        if rollback:
            manager.rollback()
        advance('verifying-rollback' if rollback else 'verifying')
        launcher = next(c for c in manifest['components'] if c['name'] in ('root', 'home'))
        restored = manager.restore_profile(host.edition)
        if restored['profile'] != profile or restored['transaction'] != tx['id']:
            raise ValueError('Product profile or operation changed')
        manager.healthy(host.edition, tx['id'], launcher['version'])
        advance('rolled-back' if rollback else 'complete')
        if not host.verify_baseline(manifest):
            raise ValueError('Restored product bytes differ')
        if check_again and not rollback:
            host.connected = True
            try:
                current = host.check(host.edition)
                if (current.get('canInstall') is not False or current.get('reason') != 'current'
                        or current.get('installedRelease') != manifest['release']):
                    raise ValueError('The installed release was offered again')
            finally:
                host.connected = False
    if host.connected:
        raise ValueError('Product ran without the offline rollback check')
    if first_companions != inventory(directory / 'companions'):
        raise ValueError('Companion bytes differ after product rollback')
    return dict(variant=variant, productPhase=manager.status()['phase'],
                originalFilesRestored=True, profileRestored=True, offlineRollback=True,
                helperSettingsRestored=True if host.mutable else None, fullMigrationRollback=False)


def rehearse(bridge, target, from_engine, *, bootstrap_key=None, product_key=None):
    key = product_key or (ROOT / 'updater-service/release-public.pem').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        latest = work / 'latest'
        preflight['verify_migration'](bridge, target, from_engine, bootstrap_key=bootstrap_key,
                                      product_key=key, latest=latest)
        proof, first = checked_catalog(bridge)
        _, last = checked_catalog(target)
        archive = asset(Path(bridge[0]), first['engine'])

        def verify_original(record):
            if record != proof:
                raise ValueError('Slot differs from pinned signed bridge')
            return first

        slots = activation.Slots(Store(work / 'engine-state', uid=os.geteuid()), work / 'original', verify_original)
        slot = slots.stage(proof, archive)
        operation = uuid.uuid4().hex
        slots.begin(operation, slot)
        slots.confirm(operation)
        if slots.active() != slot:
            raise ValueError('Bridge slot was not confirmed')
        for installed, source in [('system_updater/' + f, 'system-updater/' + f) for f in
                                  ('core.py', 'device.py', 'policy.js', 'activation.py')] + [
                ('system_updater/support/' + f, 'root-edition/updater/' + f) for f in
                ('store.py', 'profile.py', 'package.py')]:
            if read(slot / installed) != read(ROOT / source):
                raise ValueError('Host rehearsal code differs from confirmed bridge: ' + installed)
        results = []
        for variant in preflight['VARIANTS']:
            case = work / variant
            case.mkdir()
            result = exercise(case, latest, key, variant, first['releases'][variant],
                              last['releases'][variant], Path(bridge[0]), Path(target[0]), slots)
            if slots.active() != slot:
                raise ValueError('Engine changed during product rollback')
            results.append(dict(result, activeEngine=first['engine']['version']))
        return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for stage in ('bridge', 'target'):
        parser.add_argument('--' + stage, required=True, nargs=4,
                            metavar=('SIGNED_DIR', 'TAG', 'CATALOG_SHA256', 'INSTALLER_BUNDLE'))
    parser.add_argument('--from-engine', required=True)
    parser.add_argument('--bootstrap-public-key', type=Path, help='override only for an offline test signature')
    parser.add_argument('--product-public-key', type=Path, help='override only for an offline test signature')
    args = parser.parse_args()
    try:
        results = rehearse(args.bridge, args.target, args.from_engine,
                           bootstrap_key=args.bootstrap_public_key.read_text() if args.bootstrap_public_key else None,
                           product_key=args.product_public_key.read_text() if args.product_public_key else None)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, 'Host rehearsal refused: ' + str(error) + '\n')
    print(json.dumps(results))
