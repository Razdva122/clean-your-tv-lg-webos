"""Desktop migration through the ordinary clean-removal and single-tile installers.

The CLI holds Store.lock for the TV across each invocation. This separate local
journal binds their original receipts; it never authorizes a TV operation itself.
"""
import hashlib
import json
import os
import re
import stat
import uuid
from contextlib import contextmanager

from .errors import UserError
from .gen2_pc_reboot import valid as valid_boot
from .state import private_write, require_original_ssh_identity


PHASES = ('prepared', 'authorized', 'removing', 'reboot', 'restarting',
          'clean', 'installing', 'restoring', 'complete')
PLAN = 'gen2-pc-migration.json'


def refuse():
    raise UserError('The original migration could not be verified. Keep the saved backup and recovery records.',
                    reason_code='pending-operation')


def hex_value(value, length):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{%d}' % length, value) is not None


def restarted(device, plan):
    value = device.restarted(plan['boot'])
    if type(value) is not bool:
        refuse()
    return value


def descriptor(value):
    return (isinstance(value, dict) and set(value) == {'generation', 'edition', 'resolution', 'engine', 'sha256'}
            and type(value['generation']) is int and value['generation'] == 2
            and value['edition'] == 'no-root' and value['resolution'] in ('1920x1080', '1280x720')
            and isinstance(value['engine'], str) and re.fullmatch(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}', value['engine'])
            and hex_value(value['sha256'], 64))


def local_json(path, limit, *, mode=None):
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit
            or os.name != 'nt' and (before.st_uid != os.getuid()
                or mode is not None and stat.S_IMODE(before.st_mode) != mode)):
        refuse()
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            refuse()
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        refuse()
    try:
        record = json.loads(raw)
    except (ValueError, UnicodeError):
        refuse()
    if not isinstance(record, dict):
        refuse()
    return record


def save(path, plan, phase):
    plan['phase'] = phase
    private_write(path, json.dumps(plan, sort_keys=True, allow_nan=False).encode())


def save_backup(store, profile, plan, backup):
    operation = uuid.uuid4().hex
    capsule = {k: plan[k] for k in ('device', 'source', 'target', 'inputs')}
    capsule.update(id=operation, backup=backup)
    store.check_capsule_storage(profile)
    digest = store.save_capsule(profile, operation, capsule)
    if store.read_capsule(profile, operation, digest) != capsule:
        refuse()
    plan.update(id=operation, backup=digest)


def check_plan(plan):
    if (set(plan) != {'schema', 'id', 'source', 'target', 'device', 'inputs', 'backup', 'boot', 'phase', 'active', 'finished'}
            or type(plan['schema']) is not int or plan['schema'] != 1 or plan['phase'] not in PHASES
            or not hex_value(plan['id'], 32) or not descriptor(plan['source']) or not descriptor(plan['target'])
            or any(not hex_value(plan[k], 64) for k in ('device','inputs','backup'))
            or plan['source']['engine'] != '2.0.0' or plan['source']['resolution'] != plan['target']['resolution']
            or tuple(map(int, plan['target']['engine'].split('.'))) <= (2, 0, 0)
            or (plan['boot'] is not None if plan['phase'] in ('prepared', 'authorized', 'removing')
                else not valid_boot(plan['boot'], plan['id']))
            or type(plan['finished']) is not dict or set(plan['finished']) - {'install','enable-system-updates'}
            or ('enable-system-updates' in plan['finished'] and 'install' not in plan['finished'])
            or (plan['phase'] in ('complete', 'restoring') and len(plan['finished']) != 2)
            or (plan['phase'] not in ('installing', 'restoring', 'complete') and plan['finished'])
            or any(not isinstance(v, dict) or set(v) != {'id', 'sha256'}
                   or not hex_value(v['id'], 32) or not hex_value(v['sha256'], 64)
                   for v in plan['finished'].values())):
        refuse()
    active = plan['active']
    if active is not None and (
            plan['phase'] != 'installing' or not isinstance(active, dict)
            or set(active) != {'id', 'ticket', 'request'} or not hex_value(active['ticket'], 32)
            or not hex_value(active['request'], 64) or active['id'] is not None and not hex_value(active['id'], 32)):
        refuse()


def removed(receipt, plan):
    return (isinstance(receipt, dict) and receipt.get('action') == 'uninstall' and receipt.get('full_project') is True
            and receipt.get('removal_operation') == plan['id'] and receipt.get('recovery_protocol') == 'clean-removal-v1'
            and receipt.get('product_operation') == plan['id'] and receipt.get('previous') is None
            and receipt.get('root_removal_operation') is None
            and receipt.get('stage') == 'verified-clean' and isinstance(receipt.get('result'), dict)
            and receipt['result'].get('removed') is True and receipt['result'].get('verified_clean') is True
            and not receipt['result'].get('restart_required'))


def removal_child(installer, plan):
    pending = installer.store.pending(installer.profile)
    if pending and (pending.get('action') != 'uninstall' or pending.get('recovery_protocol') != 'clean-removal-v1'
                    or pending.get('removal_operation') != plan['id'] or pending.get('full_project') is not True
                    or pending.get('product_operation') != plan['id'] or not hex_value(pending.get('diagnostic_id'), 32)
                    or pending.get('previous') is not None):
        refuse()
    return pending


def receipt_digest(receipt):
    raw = json.dumps(receipt, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def request_digest(action, receipt):
    fields = ('observer_operation', 'recovery_protocol', 'expected', 'versions', 'bootstrap_digest')
    return receipt_digest([action, {k: receipt[k] for k in fields if k in receipt}])


def installation_child(pending, plan):
    if (not isinstance(pending, dict) or pending.get('gen2_pc_parent') != plan['id']
            or pending.get('action') not in ('install', 'enable-system-updates')
            or (pending['action'] == 'enable-system-updates' and 'install' not in plan['finished'])
            or not hex_value(pending.get('diagnostic_id'), 32)
            or pending.get('previous') is not None):
        refuse()
    finished = plan['finished'].get(pending['action'])
    if finished:
        if plan['active'] is not None or finished != {'id': pending['diagnostic_id'], 'sha256': receipt_digest(pending)}:
            refuse()
    elif (not plan['active'] or pending.get('gen2_pc_child') != plan['active']['ticket']
            or plan['active']['id'] not in (None, pending['diagnostic_id'])
            or plan['active']['request'] != request_digest(pending['action'], pending)):
        refuse()
    return pending['action']


@contextmanager
def bind_child(installer, path, plan):
    original = installer.store

    class BoundStore:
        def __getattr__(self, name):
            return getattr(original, name)

        def begin(self, profile, action, **values):
            if (profile != installer.profile or plan['active'] is not None or action not in ('install', 'enable-system-updates')
                    or action in plan['finished'] or action == 'enable-system-updates' and 'install' not in plan['finished']):
                refuse()
            ticket = uuid.uuid4().hex
            plan['active'] = dict(id=None, ticket=ticket, request=request_digest(action, values))
            save(path, plan, 'installing')
            original.begin(profile, action, gen2_pc_parent=plan['id'], gen2_pc_child=ticket, **values)
            current = original.pending(profile)
            installation_child(current, plan)
            plan['active']['id'] = current['diagnostic_id']
            save(path, plan, 'installing')

        def finish(self, profile):
            if profile != installer.profile:
                refuse()
            current = original.pending(profile)
            action = installation_child(current, plan)
            plan['finished'][action] = {'id': current['diagnostic_id'], 'sha256': receipt_digest(current)}
            plan['active'] = None
            save(path, plan, 'installing')
            return original.finish(profile)

    installer.store = BoundStore()
    try:
        yield
    finally:
        installer.store = original


def _run(installer, device, settings, confirm):
    profile, store = installer.profile, installer.store
    if profile.get('connection') != 'root-ssh' or profile.get('edition') != 'no-root' or profile.get('root_variant'):
        raise UserError('Use the saved No-root connection with root SSH for this migration.',
                        reason_code='unsupported-operation')
    directory = store._capsule_directory(profile, create=False)
    require_original_ssh_identity(directory)
    path = directory / PLAN
    plan = local_json(path, 8192, mode=0o600)
    identity = device.identity()
    target = device.target()
    if not hex_value(identity, 64) or not descriptor(target):
        refuse()
    if plan is None:
        if store.pending(profile):
            refuse()
        source = device.source()
        if (not descriptor(source) or source['engine'] != '2.0.0' or source['resolution'] != target['resolution']
                or tuple(map(int, target['engine'].split('.'))) <= (2, 0, 0)):
            refuse()
        # Capture also establishes that this predecessor has a supported transfer.
        backup = settings.capture(installer)
        settings.verify_backup(installer, backup)
        inputs = device.prepare_install_inputs()
        # Explicitly bind the backup to this operation, TV and source installation.
        plan = dict(schema=1, source=source, target=target, device=identity,
                    inputs=inputs, boot=None, phase='prepared', active=None, finished={})
        save_backup(store, profile, plan, backup)
        check_plan(plan)
        save(path, plan, 'prepared')
    else:
        check_plan(plan)
    if identity != plan['device'] or target != plan['target']:
        refuse()
    capsule = store.read_capsule(profile, plan['id'], plan['backup'])
    if (not isinstance(capsule, dict) or set(capsule) != {'id', 'device', 'source', 'target', 'inputs', 'backup'}
            or any(capsule[k] != plan[k] for k in ('id', 'device', 'source', 'target', 'inputs'))):
        refuse()
    backup = capsule['backup']
    settings.verify_backup(installer, backup)
    if device.prepare_install_inputs(plan['inputs']) != plan['inputs']:
        refuse()
    if plan['phase'] == 'complete':
        if store.pending(profile) or device.installed_readback(plan['finished']['enable-system-updates']['id']) is not True:
            refuse()
        return {'phase':'complete', 'previously_verified':True}
    if plan['phase'] == 'prepared':
        if store.pending(profile) or device.source() != plan['source']:
            refuse()
        if settings.matches(installer, backup) is not True:
            latest = settings.capture(installer)
            settings.verify_backup(installer, latest)
            if settings.matches(installer, latest) is not True:
                refuse()
            save_backup(store, profile, plan, latest)
            save(path, plan, 'prepared')
            backup = latest
        if confirm() is not True:
            return {'phase':'declined'}
        save(path, plan, 'authorized')
    resumed_removal = plan['phase'] == 'removing'
    if plan['phase'] == 'authorized':
        pending = removal_child(installer, plan)
        if device.identity() != identity or device.target() != target or device.source() != plan['source']:
            refuse()
        if settings.matches(installer, backup) is not True:
            refuse()
        if not pending:
            store.request_clean_removal(profile, removal_operation=plan['id'])
        save(path, plan, 'removing')
    if plan['phase'] == 'removing':
        pending = removal_child(installer, plan)
        if pending:
            # The original cleaner records cleanup_restart_evidence on its first
            # inspection. A bare host intent has yet to establish removal progress.
            if (resumed_removal and pending.get('stage') == 'requested'
                    and 'cleanup_restart_evidence' not in pending and 'root_cleanup_lease' not in pending
                    and (device.source() != plan['source'] or settings.matches(installer, backup) is not True)):
                refuse()
            result = device.remove(pending)
            if not isinstance(result, dict):
                refuse()
            if result.get('restart_required') is not True and not removed(
                    local_json(directory/'clean-removal.json', 4*1024*1024), plan):
                refuse()
        elif not removed(local_json(directory/'clean-removal.json', 4*1024*1024), plan):
            refuse()
        boot = device.capture_boot(plan['id'])
        if not valid_boot(boot, plan['id']):
            refuse()
        plan['boot'] = boot
        save(path, plan, 'reboot')
    if plan['phase'] in ('reboot', 'restarting'):
        if not restarted(device, plan):
            if plan['phase'] == 'reboot':
                save(path, plan, 'restarting')
                device.restart(plan['boot'])
            if not restarted(device, plan):
                return {'phase':'restart-required'}
        if device.identity() != identity:
            refuse()
        pending = removal_child(installer, plan)
        if pending:
            device.remove(pending)
        if (store.pending(profile) or not removed(local_json(directory/'clean-removal.json', 4*1024*1024), plan)
                or device.clean_readback() is not True):
            refuse()
        save(path, plan, 'clean')
    if plan['phase'] == 'clean':
        if (store.pending(profile) or device.clean_readback() is not True or not restarted(device, plan)
                or device.target() != target or device.identity() != identity):
            refuse()
        save(path, plan, 'installing')
        with bind_child(installer, path, plan):
            device.install()
    if plan['phase'] == 'installing':
        with bind_child(installer, path, plan):
            pending = store.pending(profile)
            if pending:
                action = installation_child(pending, plan)
                if action in plan['finished']:
                    # The original child already called finish after verification. Only
                    # its host-side receipt retirement was interrupted.
                    store.finish(profile)
                else:
                    if plan['active']['id'] is None:
                        plan['active']['id'] = pending['diagnostic_id']
                        save(path, plan, 'installing')
                    device.resume_install(pending)
            if store.pending(profile) or plan['active'] is not None or 'install' not in plan['finished']:
                refuse()
            if 'enable-system-updates' not in plan['finished']:
                device.resume_provision()
    if (plan['phase'] not in ('installing', 'restoring') or store.pending(profile)
            or set(plan['finished']) != {'install', 'enable-system-updates'}):
        refuse()
    setup_id = plan['finished']['enable-system-updates']['id']
    if device.identity() != identity or device.installed_readback(setup_id) is not True:
        refuse()
    if plan['phase'] == 'installing':
        save(path, plan, 'restoring')
    settings.restore(installer, backup)
    if settings.matches(installer, backup) is not True or device.installed_readback(setup_id) is not True:
        refuse()
    save(path, plan, 'complete')
    return {'phase':'complete'}


def run(installer, *, confirm, reconnect=None):
    from .gen2_pc_device import Device
    from . import gen2_profile
    device = Device(installer, reconnect=reconnect)
    return _run(installer, device, gen2_profile, confirm)
