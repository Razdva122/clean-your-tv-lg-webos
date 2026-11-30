"""Continue a standalone Root update with an independently observed new install."""
from .root_rollback_recovery import STANDALONE_SOURCES


SCRIPT = STANDALONE_SOURCES + r'''
import shutil

STOCK = 'com.webos.app.home'
KERNEL_ID = r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}'


def stopped_before_recovery(device, transaction, current=None):
    root = device.root_state
    if json.loads(read(root / 'update-block.json')) != {'transaction': transaction}:
        raise ValueError('Matching Home reservation required')
    ticket = json.loads(read(root / 'update-home-resume.json'))
    if not isinstance(ticket, dict):
        raise ValueError('Invalid update Home suspension ticket')
    if current is None:
        current = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    previous = ticket.get('boot')
    previous = previous.split(':', 1)[0] if isinstance(previous, str) else ''
    if (ticket.get('transaction') != transaction or ticket.get('attempted') is not False
            or 'suspended' not in ticket or 'outcome' in ticket or ticket.get('suspend_result') not in ('restored', 'absent')
            or not re.fullmatch(KERNEL_ID, previous) or not re.fullmatch(KERNEL_ID, current)
            or current == previous):
        raise ValueError('Verified restart after Root Home suspension required')
    suspended = ticket['suspended']
    if suspended is not None and (not isinstance(suspended, dict)
                                  or suspended.get('phase') != 'disabled'
                                  or suspended.get('enabled') is not False):
        raise ValueError('Disabled Home suspension required')
    return suspended, current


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
        if (not isinstance(suspended, dict) or suspended.get('phase') != 'disabled'
                or suspended.get('enabled') is not False
                or type(suspended.get('generation')) is not int or type(intent.get('generation')) is not int
                or intent['generation'] <= suspended['generation']
                or not isinstance(intent.get('boot'), str) or intent['boot'].split(':', 1)[0] != boot):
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


def prepare_recovery(device, tx, audit):
    from package_identity import TransitionUnknown
    from updater.luna import call
    from updater.package import inspect_package, safe_bytes, verify_payload

    suspended, boot = stopped_before_recovery(device, tx['id'])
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
    if shutil.disk_usage(device.state).free < candidate['size'] + 64 * 1024 * 1024:
        raise ValueError('Insufficient space for Root update recovery')
    try:
        verify_payload(device.installed_root, after, uid=device.store.uid)
    except (OSError, ValueError):
        verify_payload(device.installed_root, before, uid=device.store.uid)

    idle = call('luna://com.webos.appInstallService/status', {'subscribe': True})
    if (idle.get('returnValue') is not True or idle.get('subscribed') is not True
            or idle.get('status', {}).get('apps') != []):
        raise ValueError('Idle webOS package installer required')
    if restore_stock_setting(device, audit, tx['id'], suspended, boot, call):
        device.restore_route()
    route = device.routing_status()
    if route.get('safe') is not True or route.get('active') is not False:
        raise ValueError('Verified LG Home routing required')


def recover_update(manager, device, store, ownership, check, app, observe, close):
    from installation import terminal_install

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
            if archive_name is not None:
                original = audit.read(archive_name)
                if (not original or archive_name != 'install-recovery-' + tx['id'] + '-' + digest(encode(original))
                        or any(original.get(key) != tx[key] for key in ('prior', 'candidate', 'profile', 'profileDigest'))
                        or original.get('installEvidence') != {'submitted': submitted, 'terminal': None}):
                    raise ValueError('Original Root recovery archive changed')
                terminal = evidence['terminal']
                if (not terminal or terminal['success'] is not True or evidence['submitted'] != submitted
                        or not terminal_install({'completed': True, 'event': terminal.get('event')}, app)):
                    raise ValueError('Recovery installer outcome unknown; retain recovery data')
                if tx['phase'] not in ('installing', 'awaiting-launch', 'verifying', 'complete',
                                       'rolling-back', 'verifying-rollback', 'rolled-back'):
                    raise ValueError('Root Updater recovery requires inspection')
                phase = tx['phase']
                if phase in ('complete', 'rolled-back') and tx.get('homeResumePhase') == phase:
                    ownership.stage(record, phase, terminal=True)
                elif phase in ('installing', 'awaiting-launch'):
                    close()
                return tx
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

            result = observe(app, package, timeout=180, on_ready=on_ready,
                             on_accepted=lambda event: audit.write('installer-accepted-' + tx['id'], event))
            if tx.get('installRecovery') != name or not terminal_install(result, app):
                raise ValueError('Recovery installer outcome unknown; retain recovery data')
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
        if phase == 'recovery-required' or time.monotonic() >= stop:
            raise ValueError('Root update recovery requires inspection')
        sleep(.25)


def entry():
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
                            lambda: pending_journals('root-update'), APP, install, close)
    if tx.get('homeResumePhase') != tx['phase']:
        spawn_worker()
    phase = wait_for_recovery(manager, tx, ownership, original['id'], timeout=2 * HEALTH_SECONDS + 30)
    print(json.dumps({'returnValue': True, 'phase': phase}), flush=True)
'''


def program():
    return SCRIPT + '\nentry()\n'
