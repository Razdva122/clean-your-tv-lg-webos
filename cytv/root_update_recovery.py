"""Continue a standalone Root update with an independently observed new install."""
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

from .errors import LocalRecoveryError
from .root_rollback_recovery import STANDALONE_SOURCES
from .state import private_write


UUID = re.compile(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}')
RESTART_TOKEN = re.compile(r'[a-f0-9]{32}')

SCRIPT = STANDALONE_SOURCES + r'''
import shutil

STOCK = 'com.webos.app.home'
KERNEL_ID = r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}'
SESSION_TOKEN = r'[a-f0-9]{32}'
BOOT_STATE = Path('/tmp/clean-your-tv-root-boot')
RESTART_ROOT = Path('/run')
PROC_MOUNTS = Path('/proc/mounts')
HOST_RESTART_ELAPSED = None


class RestartUnverified(ValueError):
    pass


class RestartRequired(ValueError):
    pass


class InstallerOutcomeUnknown(ValueError):
    def __init__(self, *, rollback):
        self.reason = ('root-update-rollback-outcome-unknown' if rollback
                       else 'root-update-install-outcome-unknown')
        super().__init__('Recovery installer outcome unknown; Root update recovery requires inspection')


def require_volatile_directory(path, mountpoint):
    info = path.lstat()
    mounts = re.findall(r'^\S+ ' + re.escape(mountpoint) + r' (\S+) ',
                        PROC_MOUNTS.read_text(), re.MULTILINE)
    if (mounts not in (['tmpfs'], ['ramfs']) or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or (info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX)):
        raise ValueError('Unsafe volatile storage')


def startup_session(kernel):
    # The pinned runtime publishes both records. Never create a session as
    # part of observing it, and reject directories under an unsafe /tmp.
    require_volatile_directory(BOOT_STATE.parent, '/tmp')
    info = BOOT_STATE.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
        raise ValueError('Unsafe Root startup state')
    session = json.loads(read(BOOT_STATE / 'session.json', limit=4096))
    if (not isinstance(session, dict) or set(session) != {'version', 'kernel', 'token'}
            or type(session['version']) is not int or session['version'] != 1
            or session['kernel'] != kernel or not isinstance(session['token'], str)
            or not re.fullmatch(SESSION_TOKEN, session['token'])):
        raise ValueError('Invalid Root startup session')
    boot = kernel + ':session-' + session['token']
    normal = json.loads(read(BOOT_STATE / 'normal.json', limit=4096))
    if normal != {'version': 1, 'boot': boot} or type(normal['version']) is not int:
        raise ValueError('Matching Root startup marker required')
    return boot


def boot_uptime():
    # A time namespace can change /proc/uptime without a new TV boot.
    try:
        offsets = Path('/proc/self/timens_offsets').read_text()
    except FileNotFoundError:
        pass  # Older kernels have no time namespaces.
    else:
        if not re.search(r'^boottime[ \t]+0[ \t]+0[ \t]*$', offsets, re.MULTILINE):
            raise ValueError('Untrusted TV uptime')
    value = Path('/proc/uptime').read_text().strip()
    match = re.fullmatch(r'([0-9]{1,12})\.([0-9]{2})[ \t]+[0-9]+\.[0-9]{2}', value)
    if not match:
        raise ValueError('Invalid TV uptime')
    return int(match[1] + match[2])


def observe_restart(audit, transaction, kernel, *, rollback=False):
    # The original Root startup hook may be disabled while the package result
    # is unknown. Establish an independent witness for this recovery instead.
    if not re.fullmatch(SESSION_TOKEN, transaction):
        raise ValueError('Invalid Root recovery transaction')
    require_volatile_directory(RESTART_ROOT, '/run')
    name = ('rollback-restart-' if rollback else 'restart-') + transaction
    witnesses = type(audit)(RESTART_ROOT / 'clean-your-tv-root-update', uid=audit.uid)
    marker = witnesses.read(name)
    if marker is not None and (not isinstance(marker, dict) or set(marker) != {'token'}
                               or not isinstance(marker['token'], str)
                               or not re.fullmatch(SESSION_TOKEN, marker['token'])):
        raise ValueError('Invalid Root restart marker')
    proof = audit.read(name)
    if proof is not None:
        if (not isinstance(proof, dict) or set(proof) != {'kernel', 'token', 'uptime', 'verified', 'armed'}
                or not isinstance(proof['kernel'], str) or not re.fullmatch(KERNEL_ID, proof['kernel'])
                or (not rollback and proof['kernel'] != kernel)
                or not isinstance(proof['token'], str) or not re.fullmatch(SESSION_TOKEN, proof['token'])
                or type(proof['uptime']) is not int or proof['uptime'] < 0
                or type(proof['verified']) is not bool or type(proof['armed']) is not bool
                or (proof['verified'] and not proof['armed'])):
            raise ValueError('Invalid Root restart witness')
        if marker is not None and (marker['token'] != proof['token'] or proof['verified']):
            raise ValueError('Root restart witness conflicts')
        if proof['verified']:
            return
        if proof['armed'] and marker is not None:
            raise RestartRequired(marker['token'])

    now = boot_uptime()
    if proof is not None and proof['armed']:
        limit = proof['uptime']
        if HOST_RESTART_ELAPSED is not None and HOST_RESTART_ELAPSED[0] == proof['token']:
            elapsed = HOST_RESTART_ELAPSED[1]  # Centiseconds, bounded by the SSH round trips.
            # Allow for clock drift and uptime sampling granularity.
            limit += max(0, elapsed * 999 // 1000 - 200)
        if now < limit or (rollback and proof['kernel'] != kernel):
            audit.write(name, dict(proof, verified=True))
            return
    # An absent marker without an uptime reset is ambiguous. Record a fresh
    # baseline and leave the original installation attempt untouched.
    if marker is None:
        marker = {'token': uuid.uuid4().hex}
    proof = {'kernel': kernel, 'token': marker['token'], 'uptime': now, 'verified': False, 'armed': False}
    audit.write(name, proof)
    witnesses.write(name, marker)
    audit.write(name, dict(proof, armed=True))
    raise RestartRequired(marker['token'])


def stopped_before_recovery(device, transaction, current=None, *, audit=None, rollback=False):
    root = device.root_state
    if json.loads(read(root / 'update-block.json')) != {'transaction': transaction}:
        raise ValueError('Matching Home reservation required')
    ticket = json.loads(read(root / 'update-home-resume.json'))
    if not isinstance(ticket, dict):
        raise ValueError('Invalid update Home suspension ticket')
    if current is None:
        try:
            current = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        except OSError:
            raise RestartUnverified('Verified restart after Root Home suspension required') from None
    boot = ticket.get('boot')
    previous = re.fullmatch(f'({KERNEL_ID})(?::session-({SESSION_TOKEN}))?', boot) if isinstance(boot, str) else None
    if (ticket.get('transaction') != transaction or ticket.get('attempted') is not False
            or 'suspended' not in ticket or 'outcome' in ticket or ticket.get('suspend_result') not in ('restored', 'absent')
            or previous is None):
        raise ValueError('Invalid Root Home suspension evidence')
    if not re.fullmatch(KERNEL_ID, current):
        raise RestartUnverified('Verified restart after Root Home suspension required')
    suspended = ticket['suspended']
    if suspended is not None and (not isinstance(suspended, dict)
                                  or suspended.get('phase') != 'disabled'
                                  or suspended.get('enabled') is not False):
        raise ValueError('Disabled Home suspension required')
    if rollback:
        # Even a different kernel from the Home ticket can predate rollback.
        try:
            observe_restart(audit, transaction, current, rollback=True)
        except RestartRequired:
            raise
        except (OSError, ValueError):
            raise RestartUnverified('Verified restart after rollback submission required') from None
        return suspended, current
    if current != previous[1]:
        return suspended, current
    if previous[2] is not None:
        try:
            session = startup_session(current)
        except (OSError, ValueError):
            pass
        else:
            if session != boot:
                return suspended, session
    if audit is not None:
        try:
            observe_restart(audit, transaction, current)
        except RestartRequired:
            raise
        except (OSError, ValueError):
            pass
        else:
            return suspended, current
    raise RestartUnverified('Verified restart after Root Home suspension required')


def restore_stock_setting(device, store, transaction, suspended, boot, call):
    """Materialize only the missing LG Home value under the retained reservation."""
    def read_settings():
        reply = call('luna://com.webos.settingsservice/getSystemSettings',
                     {'category': 'general', 'keys': ['defaultApps']})
        value = reply['settings']['defaultApps']
        if reply.get('returnValue') is not True or not isinstance(value, dict):
            raise ValueError('Verified Home settings required')
        return value

    def read_profiles():
        reply = call('luna://com.webos.service.systemprofile/getProfiles',
                     {'names': ['defaultApps', 'idleApp'], 'subscribe': False})
        value = reply['profiles']
        if (reply.get('returnValue') is not True
                or value['defaultApps']['categories']['home'] != STOCK
                or value['idleApp']['appId'] != STOCK
                or value['idleApp']['support'] is not True):
            raise ValueError('Verified LG Home profiles required')
        return value

    name = 'install-recovery-home-' + transaction
    pending = store.read(name)
    defaults = read_settings()
    if 'home' in defaults and defaults['home'] != STOCK:
        raise ValueError('Verified LG Home setting required')
    profiles = read_profiles()
    try:
        intent = json.loads(read(device.root_state / 'persistent-intent.json'))
    except FileNotFoundError:
        intent = None
    if intent is not None and (not isinstance(intent, dict) or intent.get('enabled') is not False):
        raise ValueError('Disabled Root Home required')
    recovering = intent is not None and intent.get('phase') == 'recovering'
    if recovering:
        # Boot may have started restoring a previously disabled route before
        # Settings could supply the stock value. Only finish that off transition.
        intent_boot = intent.get('boot')
        if isinstance(intent_boot, str) and ':' not in boot:
            intent_boot = intent_boot.partition(':')[0]
        if (not isinstance(suspended, dict) or suspended.get('phase') != 'disabled'
                or suspended.get('enabled') is not False
                or type(suspended.get('generation')) is not int or type(intent.get('generation')) is not int
                or intent['generation'] <= suspended['generation']
                or intent_boot != boot):
            raise ValueError('Matching post-restart Home recovery required')
    elif intent is not None and intent.get('phase') != 'disabled':
        raise ValueError('Disabled Root Home required')

    if pending is None and 'home' in defaults:
        return recovering
    if pending is None:
        pending = {'defaultApps': defaults, 'profiles': profiles}
        store.write(name, pending)
        if read_settings() != defaults or read_profiles() != profiles:
            raise ValueError('Home routing changed before stock initialization')
        try:
            call('luna://com.webos.service.applicationmanager/setDefaultApp',
                 {'category': 'home', 'appId': STOCK})
        except Exception:
            pass  # An uncertain write is reconciled by independent readback.
        defaults, profiles = read_settings(), read_profiles()
    if (not isinstance(pending, dict) or set(pending) != {'defaultApps', 'profiles'}
            or not isinstance(pending['defaultApps'], dict) or 'home' in pending['defaultApps']
            or defaults != dict(pending['defaultApps'], home=STOCK) or profiles != pending['profiles']):
        raise ValueError('Stock Home initialization unconfirmed; retain recovery data')
    return recovering


def prepare_recovery(device, tx, audit, *, rollback=False):
    from package_identity import TransitionUnknown
    from updater.luna import call
    from updater.package import inspect_package, safe_bytes, verify_payload

    device.integrity()
    try:
        device.require_components()
    except TransitionUnknown:
        pass  # The matching writer owns the unknown Root package; check its bytes below.
    if device.store.read('current') != tx['prior']:
        raise ValueError('Original Root baseline descriptor changed')
    candidate = device.descriptor(tx['candidate'], downloaded=True)
    prior = device.descriptor(tx['prior'])
    device.require_graphics(candidate, device.graphics_resolution())
    before = inspect_package(safe_bytes(device.cached(prior), uid=device.store.uid), prior)
    after = inspect_package(safe_bytes(device.cached(candidate), uid=device.store.uid), candidate)
    if shutil.disk_usage(device.state).free < (prior if rollback else candidate)['size'] + 64 * 1024 * 1024:
        raise ValueError('Insufficient space for Root update recovery')
    if rollback:
        verify_payload(device.installed_root, before, uid=device.store.uid)
    else:
        try:
            verify_payload(device.installed_root, after, uid=device.store.uid)
        except (OSError, ValueError):
            verify_payload(device.installed_root, before, uid=device.store.uid)

    idle = call('luna://com.webos.appInstallService/status', {'subscribe': True})
    if (idle.get('returnValue') is not True or idle.get('subscribed') is not True
            or idle.get('status', {}).get('apps') != []):
        raise ValueError('Idle webOS package installer required')
    suspended, boot = stopped_before_recovery(device, tx['id'], audit=audit, rollback=rollback)
    if restore_stock_setting(device, audit, tx['id'], suspended, boot, call):
        device.restore_route()
    route = device.routing_status()
    if route.get('safe') is not True or route.get('active') is not False:
        raise ValueError('Verified LG Home routing required')


def rollback_outcome_unknown(tx, *, before_reconcile=False):
    rollback = tx['rollbackEvidence']
    stopped = tx['phase'] == 'recovery-required' or (before_reconcile and tx['phase'] == 'rolling-back')
    return (stopped and tx['rollbackAttempted']
            and rollback['submitted'] is not None and rollback['terminal'] is None)


def recover_interrupted_rollback(manager, device, store, ownership, record, tx, audit, app, observe, close):
    from installation import terminal_install
    from observed_install import OutcomeUnknown

    prior = tx['prior']
    package = str(device.cached(prior))
    submitted = {'package': package, 'version': prior['version']}
    if (record['terminal'] or record['stage'] != 'recovery-required'
            or not rollback_outcome_unknown(tx) or 'rollbackRecovery' in tx
            or tx['rollbackEvidence']['submitted'] != submitted
            or device.screensaver_pending(tx)
            or store.read('ready-rollback-' + tx['id']) is not None
            or not manager._receipt(tx, 'ready') or manager._receipt(tx, 'confirm') is not None):
        raise ValueError('Interrupted rollback after unconfirmed Root launch required')

    prepare_recovery(device, tx, audit, rollback=True)
    name = 'rollback-recovery-' + tx['id'] + '-' + digest(encode(tx))
    saved = audit.read(name)
    if saved is not None and saved != tx:
        raise ValueError('Original rollback archive changed')
    if saved is None:
        audit.write(name, tx)
    close()

    def on_ready():
        nonlocal tx
        if 'rollbackRecovery' in tx:
            raise ValueError('Duplicate rollback recovery submission')
        # Reserve once before dev/install. Leave the old unknown outcome in
        # the archive and keep the worker stopped until a new receipt exists.
        tx['rollbackRecovery'] = name
        tx = manager._save(tx)

    def completed(result):
        nonlocal tx
        if (tx.get('rollbackRecovery') != name or not terminal_install(result, app)
                or result['event']['details']['ipkFile'] ==
                tx['installEvidence']['terminal']['event']['details']['ipkFile']):
            raise InstallerOutcomeUnknown(rollback=True)
        tx['rollbackEvidence']['terminal'] = {'success': True, 'event': result['event']}
        tx = manager._save(tx, 'rolling-back', '')
        ownership.stage(record, tx['phase'])

    # Older pinned observers only return the matched event after cleanup.
    import inspect
    options = {'on_completed': completed} if 'on_completed' in inspect.signature(observe).parameters else {}
    try:
        result = observe(app, package, timeout=180, on_ready=on_ready,
                         on_accepted=lambda event: audit.write('rollback-accepted-' + tx['id'], event),
                         **options)
    except OutcomeUnknown:
        if 'rollbackRecovery' not in tx:
            raise
        raise InstallerOutcomeUnknown(rollback=True) from None
    if not options:
        completed(result)
    if tx['phase'] != 'rolling-back':
        raise InstallerOutcomeUnknown(rollback=True)
    return tx


def recover_update(manager, device, store, ownership, check, app, observe, close, *, rollback=False):
    from installation import terminal_install
    from observed_install import OutcomeUnknown

    lease = ownership.status()
    if not lease or (lease['owner'], lease['journal']) != ('root-update', 'transaction.json'):
        raise ValueError('Matching Root Updater ownership required')
    with ownership.operation('root-update', 'transaction.json', resume=lease['id'], check=check) as record:
        with store.lock():
            tx = manager.status()
            if tx is None:
                raise ValueError('Interrupted standalone Root installation required')
            manager._profile(tx)
            package = str(device.cached(tx['candidate']))
            submitted = {'package': package, 'version': tx['candidate']['version']}
            evidence = tx['installEvidence']
            archive_name = tx.get('installRecovery')
            audit = type(store)(Path(store.root) / 'install-recovery', uid=store.uid)
            if rollback and archive_name is None:
                raise ValueError('Original Root recovery archive required')
            if archive_name is not None:
                original = audit.read(archive_name)
                if (not isinstance(original, dict) or original.get('id') != tx['id']
                        or archive_name != 'install-recovery-' + tx['id'] + '-' + digest(encode(original))
                        or any(original.get(key) != tx[key] for key in ('prior', 'candidate', 'profile', 'profileDigest'))
                        or original.get('installEvidence') != {'submitted': submitted, 'terminal': None}):
                    raise ValueError('Original Root recovery archive changed')
                terminal = evidence['terminal']
                if (not terminal or terminal['success'] is not True or evidence['submitted'] != submitted
                        or not terminal_install({'completed': True, 'event': terminal.get('event')}, app)):
                    raise InstallerOutcomeUnknown(rollback=False)
                if rollback:
                    return recover_interrupted_rollback(manager, device, store, ownership, record, tx,
                                                        audit, app, observe, close)
                if rollback_outcome_unknown(tx):
                    raise InstallerOutcomeUnknown(rollback=True)
                if tx['phase'] not in ('installing', 'awaiting-launch', 'verifying', 'complete',
                                       'rolling-back', 'verifying-rollback', 'rolled-back'):
                    raise ValueError('Root Updater recovery requires inspection')
                phase = tx['phase']
                if phase in ('complete', 'rolled-back') and tx.get('homeResumePhase') == phase:
                    ownership.stage(record, phase, terminal=True)
                elif phase in ('installing', 'awaiting-launch'):
                    close()
                return tx
            # A normal OTA can lose the rollback receipt without ever having
            # entered desktop recovery. Never submit the candidate again.
            # Under the exclusive worker lock the journal can still predate
            # boot reconciliation. Live polling must wait for the worker.
            if rollback_outcome_unknown(tx, before_reconcile=True):
                raise InstallerOutcomeUnknown(rollback=True)
            if (record['terminal'] or tx['rollbackAttempted']
                    or tx['phase'] not in ('installing', 'recovery-required')
                    or evidence != {'submitted': submitted, 'terminal': None}):
                raise ValueError('Missing original interrupted Root installation evidence')
            if any(store.read(kind + '-' + tx['id']) is not None for kind in ('ready', 'confirm')):
                raise ValueError('Unexpected retained Root launcher readiness evidence')

            prepare_recovery(device, tx, audit)
            name = 'install-recovery-' + tx['id'] + '-' + digest(encode(tx))
            archived = audit.read(name)
            if archived is not None and archived != tx:
                raise ValueError('Original Root recovery archive changed')
            if archived is None:
                audit.write(name, tx)

            def on_ready():
                nonlocal tx
                if 'installRecovery' in tx:
                    raise ValueError('Duplicate recovery submission')
                # The pinned installer calls this before sending dev/install.
                # An earlier staging or observer failure leaves the attempt available.
                tx.update(installRecovery=name, installEvidence={'submitted': submitted, 'terminal': None}, error='')
                tx = manager._save(tx, 'installing')
                ownership.stage(record, 'installing')

            try:
                result = observe(app, package, timeout=180, on_ready=on_ready,
                                 on_accepted=lambda event: audit.write('installer-accepted-' + tx['id'], event))
            except OutcomeUnknown:
                if tx.get('installRecovery') != name:
                    raise  # The observer failed before reserving a submission.
                raise InstallerOutcomeUnknown(rollback=False) from None
            if tx.get('installRecovery') != name or not terminal_install(result, app):
                raise InstallerOutcomeUnknown(rollback=False)
            tx['installEvidence']['terminal'] = {'success': True, 'event': result['event']}
            tx = manager._save(tx)
            tx = manager._terminal(tx)
            ownership.stage(record, tx['phase'])
        close()
        return tx


def wait_for_recovery(manager, tx, ownership, lease_id, *, timeout, sleep=time.sleep):
    stop = time.monotonic() + timeout
    while True:
        current = manager.status()
        if current is None or (current['id'], current.get('installRecovery')) != (tx['id'], tx['installRecovery']):
            raise ValueError('Root recovery transaction changed')
        lease = ownership.status()
        if (not lease or (lease['id'], lease['owner'], lease['journal']) !=
                (lease_id, 'root-update', 'transaction.json')):
            raise ValueError('Root recovery ownership changed')
        phase = current['phase']
        if (phase in ('complete', 'rolled-back') and current.get('homeResumePhase') == phase
                and lease['terminal'] and lease['stage'] == phase):
            return phase
        if rollback_outcome_unknown(current):
            raise InstallerOutcomeUnknown(rollback=True)
        if phase == 'recovery-required' or time.monotonic() >= stop:
            raise ValueError('Root update recovery requires inspection')
        sleep(.25)


def entry(rollback):
    if os.geteuid() != 0:
        raise PermissionError('Root recovery required')
    load_sources(STATE / 'code', original_code(STATE), standalone=True)
    from installation import Ownership, pending_journals
    from observed_install import install
    from updater.cli import spawn_worker
    from updater.core import HEALTH_SECONDS, Manager
    from updater.device import APP, Device
    from updater.luna import call
    from updater.store import Store

    store = Store(STATE)
    device = Device(store)

    def close():
        # The last process may still show the original recovery screen.
        try:
            call('luna://com.webos.applicationManager/closeByAppId', {'id': APP})
        except Exception as error:
            if getattr(error, 'stopped_launcher', None) != APP:
                raise

    ownership = Ownership()
    manager = Manager(store, device)
    with worker_lock():
        original = ownership.status()
        tx = recover_update(manager, device, store, ownership,
                            lambda: pending_journals('root-update'), APP, install, close, rollback=rollback)
    if tx.get('homeResumePhase') != tx['phase']:
        spawn_worker()
    phase = wait_for_recovery(manager, tx, ownership, original['id'], timeout=2 * HEALTH_SECONDS + 30)
    print(json.dumps({'returnValue': True, 'phase': phase}), flush=True)
'''


def program(elapsed=None, *, rollback=False):
    return SCRIPT + f'\nRECOVER_ROLLBACK = {bool(rollback)!r}\nHOST_RESTART_ELAPSED = {elapsed!r}\n' + r'''
try:
    entry(RECOVER_ROLLBACK)
except RestartRequired as error:
    print(json.dumps({'returnValue': False, 'reason': 'restart-required', 'token': error.args[0]}), flush=True)
except RestartUnverified:
    print(json.dumps({'returnValue': False, 'reason': 'restart-unverified'}), flush=True)
except InstallerOutcomeUnknown as error:
    print(json.dumps({'returnValue': False, 'reason': error.reason}), flush=True)
'''


def _observation(path, session):
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 1024
                or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or (os.name != 'nt' and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600))):
            return None
        flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
        with os.fdopen(os.open(path, flags), 'rb') as stream:
            opened = os.fstat(stream.fileno())
            if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
                return None
            record = json.loads(stream.read(1024))
    except (OSError, ValueError):
        return None
    if (isinstance(record, dict) and record.get('session') == session
            and isinstance(record.get('token'), str) and RESTART_TOKEN.fullmatch(record['token'])
            and type(record.get('observed')) is int and record['observed'] >= 0):
        return record
    return None


def _clock_session():
    try:
        if sys.platform == 'darwin':
            if sys.version_info < (3, 10):
                return None  # Cross-process monotonic time on macOS requires Python 3.10.
            value = subprocess.check_output(['/usr/sbin/sysctl', '-n', 'kern.bootsessionuuid'],
                                            text=True, timeout=2, stderr=subprocess.DEVNULL)
        elif sys.platform.startswith('linux'):
            try:
                offsets = Path('/proc/self/timens_offsets').read_text()
            except FileNotFoundError:
                pass
            else:
                if not re.search(r'^monotonic[ \t]+0[ \t]+0[ \t]*$', offsets, re.MULTILINE):
                    return None
            value = Path('/proc/sys/kernel/random/boot_id').read_text()
        elif sys.platform == 'win32':
            import ctypes
            from uuid import UUID as BootIdentifier

            # SystemBootEnvironmentInformation starts with a Windows GUID.
            info = ctypes.create_string_buffer(32)
            query = ctypes.WinDLL('ntdll.dll').NtQuerySystemInformation
            if query(90, info, ctypes.sizeof(info), None) != 0 or not any(info.raw[:16]):
                return None
            value = str(BootIdentifier(bytes_le=info.raw[:16]))
        else:
            return None
        value = value.strip().lower()
        return value if UUID.fullmatch(value) else None
    except (AttributeError, OSError, subprocess.SubprocessError):
        return None


def run(installer, command, *, rollback=False):
    session = _clock_session()
    path = None
    if session:
        try:
            path = installer.store._capsule_directory(installer.profile) / 'root-update-restart-clock.json'
        except LocalRecoveryError:
            pass
    observation = _observation(path, session) if path is not None else None
    before = time.monotonic_ns()
    elapsed = None
    if observation is not None and before >= observation['observed']:
        elapsed = (observation['token'], (before - observation['observed']) // 10_000_000)
    reply = json.loads(installer.remote.run(command, data=program(elapsed, rollback=rollback).encode(), timeout=570))
    after = time.monotonic_ns()

    restart = {'returnValue': False, 'reason': 'restart-required'}
    token = reply.get('token') if isinstance(reply, dict) else None
    if isinstance(token, str) and RESTART_TOKEN.fullmatch(token) and reply == dict(restart, token=token):
        # A timestamp taken after the TV acknowledged arming is an upper bound
        # on when it measured uptime. A repeated refusal can keep the earlier bound.
        if path is not None and (elapsed is None or elapsed[0] != token):
            try:
                private_write(path, json.dumps(dict(session=session, token=token, observed=after)).encode())
            except OSError:
                pass  # The TV can still verify a lower uptime without a PC sample.
        return restart
    if path is not None and reply in ({'returnValue': True, 'phase': 'complete'},
                                       {'returnValue': True, 'phase': 'rolled-back'}):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    return reply
