"""One-time Root Setup reader migration. Runs on the TV with verified release inputs."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

SYSTEM = Path('/var/lib/clean-your-tv-system-updater')
ORIGIN = 'reader-204.origin'
EXCLUDED = {'system-updater.ipk', 'setup-system-updater.py'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    for parent in path.parents:
        info = parent.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.geteuid())
                and (not info.st_mode & 0o022 or info.st_mode & stat.S_ISVTX), 'unsafe parent')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o022 and info.st_size <= 4194304,
                'unsafe reader file')
        data = f.read(info.st_size + 1)
        require(len(data) == info.st_size, 'reader file changed')
        return data


def write(path, data):
    if os.path.lexists(path):
        read(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


def inventory(bundle):
    return {k: v for k, v in bundle['files'].items() if k not in EXCLUDED}


def record(bundle, size):
    return {'schema': 1, 'bundle': bundle,
            'package': {'size': size, 'sha256': bundle['files']['system-updater.ipk']}}


def encode(obj):
    return json.dumps(obj, sort_keys=True).encode()


def transition(state, source, target, files, size, apply, guard):
    """Only accept an exact prefix of this migration, including on retry."""
    old, new = inventory(source), inventory(target)
    require(old.keys() == new.keys() and source['files']['system-updater.ipk'] ==
            target['files']['system-updater.ipk'], 'different supervisor package')
    anchor = state / 'bootstrap-bundle.json'
    receipt = state / 'infrastructure.json'
    origin = state / ORIGIN
    binding, integrity = read(anchor), read(receipt)
    original = record(source, size)
    updated = record(target, size)
    backup = read(origin) if os.path.lexists(origin) else None
    prior_receipt = {'schema': 1, 'code': old}
    next_receipt = {'schema': 1, 'code': new}
    saved = encode({'anchor': original, 'receipt': prior_receipt})
    if backup is not None:
        require(backup == saved, 'unexpected reader backup')
    entries = []
    # The receipt is the last commit point. Normal integrity checks refuse a
    # partial transition. No package or product transaction is replayed.
    for name in sorted(old):
        path = state / 'code' / name
        actual = sha(read(path))
        if old[name] == new[name]:
            require(actual == old[name], 'unrecognized supervisor code')
            continue
        require(sha(files[name]) == new[name], 'unexpected replacement bytes')
        entries.append((path, actual, old[name], new[name], files[name]))
    entries.extend([
        (anchor, binding, encode(original), encode(updated), encode(updated)),
        (receipt, integrity, encode(prior_receipt), encode(next_receipt), encode(next_receipt)),
    ])
    pending = []
    for path, actual, before, after, data in entries:
        if actual == after:
            require(not pending, 'out of order reader migration')
        else:
            require(actual == before, 'foreign reader or receipt')
            pending.append((path, data))
    require(backup is not None or len(pending) == len(entries), 'unowned partial migration')
    guard()
    if not pending:
        return 'current'
    if not apply:
        return 'resume' if backup else 'eligible'
    require(shutil.disk_usage(state).free > 16 * 1024 * 1024, 'insufficient free space')
    if backup is None:
        write(origin, saved)
        require(read(origin) == saved, 'reader backup verification failed')
    for path, data in pending:
        write(path, data)
        require(read(path) == data, 'reader write verification failed')
    return 'updated'


def offer(code):
    result = subprocess.run(['/usr/bin/node', str(code / 'system_updater/engine-policy.js'), 'offer'],
                            input=b'{}', capture_output=True, timeout=85)
    require(result.returncode == 0, 'signed catalog unavailable')
    response = json.loads(result.stdout)
    check_catalog(response['catalog'])
    return response


# Allow a host-only patch tag only when its signed TV payloads are identical.
ENGINE = 'da80ef4c477b0922215f900a8161006e7463a887d1ec2ab03e1ee692aeb16b9a'
INFRA = '2dae4a364d023a39ae0eeef16072016a97744bd327c0de841336ee2a65b41180'
HOME = {
    'root': '26b3cadb3cdadbafd51ccc30e78eac1da70c4a54db421a5df4d21d5d2ece11a2',
    'root-720p': '7334a502da4f467819b33e9ad657b1c0895691c48815f535c08ffcd1d64ed43f',
}


def check_catalog(catalog):
    engine = catalog['engine']
    require(catalog['schema'] == 2 and engine['version'] == '2.0.5' and engine['sha256'] == ENGINE,
            'changed engine offer')
    release = catalog['releases']['root']['release']
    require(release in ('v1.41.0', 'v1.41.1'), 'unexpected target release')
    for key, digest in HOME.items():
        item = catalog['releases'][key]
        require(item['release'] == release and item['supervisor'] == 4 and
                item['edition'] == 'root', 'changed Root offer')
        parts = item['components']
        require(len(parts) == 2 and all(c['version'] == '0.35.0' for c in parts)
                and {c['name']: c['sha256'] for c in parts} == {'root': digest, 'root-infrastructure': INFRA},
                'changed Root payload')


def populate(state, bundle, files, size):
    for name, digest in inventory(bundle).items():
        require(sha(files[name]) == digest, 'invalid release code')
        path = state / 'code' / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        write(path, files[name])
    write(state / 'bootstrap-bundle.json', encode(record(bundle, size)))
    write(state / 'infrastructure.json', encode({'schema': 1, 'code': inventory(bundle)}))


def original_root(product, device):
    # Setup snapshots use a local sentinel, not the public release tag.
    prior = product.read('baseline')
    require(prior and prior['schema'] == 2 and prior['edition'] == 'root' and
            prior['supervisor'] == 1 and prior['release'] == 'v0.0.0' and
            product.read('current-root') == prior and 'proof' not in prior,
            'not an original Homebrew Root snapshot')
    parts = prior['components']
    require(len(parts) == 2 and {c['name'] for c in parts} == {'root', 'root-infrastructure'}
            and all(c['local'] is True and c['version'] == '0.34.3' for c in parts)
            and next(c for c in parts if c['name'] == 'root')['application'] == 'click.cytv.root.home',
            'unexpected Homebrew Root components')
    device.require_components()
    require(device.verify_baseline(prior), 'installed components differ from cache')
    device.require_split_owner()


def run(payload, mode):
    source, target, size = payload['source'], payload['target'], payload['size']
    files = {k: base64.b64decode(v, validate=True) for k, v in payload['files'].items()}
    with tempfile.TemporaryDirectory(prefix='cytv-reader-', dir='/tmp') as tmp:
        stage = Path(tmp)
        populate(stage, target, files, size)
        if mode == 'rehearse':
            previous = dict(files)
            previous.update({k: base64.b64decode(v, validate=True) for k, v in payload['previous'].items()})
            populate(stage, source, previous, size)
            result = transition(stage, source, target, files, size, True, lambda: None)
            require(result == 'updated', 'incomplete rehearsal')
            code = stage / 'code'
            proof = offer(code)['proof']
            sys.path.insert(0, str(code))
            from system_updater.bootstrap import Bootstrap, policy
            runtime = Bootstrap(stage)
            raw = policy('package', {'proof': proof}, code)
            slot = runtime.slots.stage(proof, raw)
            require(runtime.slots.verify_slot({'slot': slot.name, 'proof': proof}) == slot,
                    'signed engine slot mismatch')
            from system_updater.device import Device
            from system_updater.support.package import root_companions, OVERLAY, RIBBON, SCREENSAVER
            device = Device(runtime.product, code=slot)
            Device.require_stock_chooser()
            variant = 'root-720p' if device.graphics_resolution() == '1280x720' else 'root'
            binding = {'bootstrap': proof, 'variant': variant}
            release = device.fetch('verify', {'proof': binding})
            for component in release['components']:
                raw = device.fetch('package', {'proof': binding, 'name': component['name']}, binary=True)
                require(len(raw) == component['size'] and sha(raw) == component['sha256'],
                        'download differs from signed component')
                if component['name'] == 'root':
                    projected = root_companions(raw, component)
                    require(projected[OVERLAY] and projected[SCREENSAVER] and not projected[RIBBON],
                            'unexpected Root companion set')
            return 'rehearsed ' + variant + ' ' + release['release']
        require(mode in ('check', 'apply') and os.geteuid() == 0, 'Root required')
        require((SYSTEM / 'code').is_dir(), 'no installed System Updater')
        expected = offer(stage / 'code')['catalog']['releases']['root']['release']
        # Import only the authenticated release code in our private directory.
        sys.path.insert(0, str(stage / 'code'))
        from installation import Ownership, pending_journals, STATE
        from system_updater.device import Device
        from system_updater.support.store import Store
        from python_binding import verify_binding
        require(STATE.is_dir(), 'missing product owner')
        owner = Ownership()
        product = Store(SYSTEM)
        device = Device(product, code=stage / 'code')

        def guard():
            pending_journals('reader-upgrade')
            lease = owner.status()
            require(lease and lease['terminal'] is True, 'pending installation')
            require(not any(os.path.lexists(SYSTEM / name) for name in (
                'cytv-removal.json', 'engine-state/trial.json', 'engine-state/qa-window.json',
                'engine-state/active.json', 'engine-state/supervisor-generation.json',
                'engine-state/transaction.json', 'transaction.json')), 'existing update or recovery')
            bootstrap = product.read('bootstrap')
            require(bootstrap and bootstrap['phase'] == 'complete' and bootstrap['edition'] == 'root',
                    'Root provisioning incomplete')
            verify_binding(SYSTEM)
            original_root(product, device)

        with owner._lock(create=False), product.lock(blocking=False):
            result = transition(SYSTEM, source, target, files, size, mode == 'apply', guard)
        if mode == 'apply':
            from system_updater.bootstrap import Bootstrap, pinned_integrity
            pinned_integrity(SYSTEM)
            reply = Bootstrap(SYSTEM).offer('root')
            require(reply['canInstall'] and not reply['engineOnly'] and reply['release'] == expected,
                    'reader current but signed Root offer not confirmed')
        return result
