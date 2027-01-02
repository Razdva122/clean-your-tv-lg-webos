"""Fresh C1 installation inside the common installer, with native recovery only."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import tempfile
import tarfile
import time
import uuid

from . import package, root_staging
from .errors import UserError
from .state import private_write

BACKEND = 'c1-native-gate'
GRAPHICS = {'1920x1080': 'root-c1', '1280x720': 'root-c1-720p'}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_bundle(data, resolution):
    manifest = json.loads(data['bundle.json'])
    files = manifest['files']
    if (not isinstance(files, dict) or not files or 'bundle.json' in files
            or set(data) != set(files) | {'bundle.json'}):
        raise ValueError('Invalid native bundle inventory')
    for name, expected in files.items():
        package.safe_name(name)
        if not isinstance(expected, str) or not re.fullmatch('[a-f0-9]{64}', expected) or digest(data[name]) != expected:
            raise ValueError('Invalid native bundle hash')
    release = json.loads(data['release.json'])
    routing = release.get('routing')
    if routing not in (None, 'compositor-keyfilter-v1'):
        raise ValueError('Unknown C1 routing payload')
    helper = 'runtime/c1-keyfilter-guard' if routing else 'runtime/c1-home-gate'
    if routing and not {'runtime/c1_keyfilter.py','runtime/c1-home-filter.js'}.issubset(files):
        raise ValueError('Missing compositor routing payload')
    native = files[helper]
    if (release.get('home_backend') != BACKEND or release.get('experimental') is not True
            or release.get('application_id') != package.ROOT_APP
            or release.get('native_sha256') != native or 'runtime/c1_gate.py' not in files
            or manifest.get('package') not in files
            or not isinstance(release.get('version'), str)
            or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}', release['version'])
            or manifest['package'] != package.ROOT_APP+'_'+release['version']+'_all.ipk'):
        raise ValueError('Native backend identity changed')
    raw = data[manifest['package']]
    package.verify_root_rollback_format(raw)
    contents = package.data_files(raw)
    info = json.loads(contents['usr/palm/applications/'+package.ROOT_APP+'/appinfo.json'])
    if (info.get('id') != package.ROOT_APP or info.get('version') != release['version']
            or info.get('resolution') != resolution
            or release.get('files') != {name: digest(raw) for name, raw in contents.items()}):
        raise ValueError('Native package identity changed')
    return manifest, release


def source_bundle(installer, resolution=None):
    capability = installer.manifest['root_backends'][BACKEND]
    if resolution is None:
        resolution = installer.tv_info['graphics_resolution']
    if (capability.get('experimental') is not True or capability.get('hardware_validated') is not False
            or capability.get('graphics') != GRAPHICS or resolution not in GRAPHICS):
        raise ValueError('Invalid native graphics capability')
    variant = capability['graphics'][resolution]
    def read(name):
        name = variant+'/'+package.safe_name(name)
        for parent in (*PurePosixPath(name).parents, PurePosixPath(name)):
            if str(parent) != '.' and (installer.payload/str(parent)).is_symlink():
                raise ValueError('Indirect native bundle path')
        raw = (installer.payload/name).read_bytes()
        if digest(raw) != installer.manifest['files'][name]:
            raise ValueError('Native payload changed')
        return raw
    raw = read('bundle.json')
    manifest = json.loads(raw)
    if not isinstance(manifest.get('files'), dict):
        raise ValueError('Invalid native bundle')
    data = {'bundle.json': raw}
    for name in manifest['files']:
        data[name] = read(name)
    _, release = validate_bundle(data, resolution)
    if release.get('runtime_variant') != installer.profile.get('root_variant'):
        raise ValueError('Home backend runtime does not match the selected Root variant')
    schema = installer.tv_info.get('home_backend_schema')
    if (schema == 4 and release.get('runtime_variant') == 'node012-beta'
            and release.get('embedded_install_receipt') != 'private-ipk-v1'):
        raise ValueError('Embedded Home requires a private package observer')
    if release.get('routing') != 'compositor-keyfilter-v1' or release.get('compositor_admission') != 3:
        raise ValueError('Generic compositor admission requires a matching mount-free payload')
    if schema in (4, 5):
        required = {'runtime/embedded_home.py'}
        required.update(('runtime/embedded-home.qml', 'runtime/embedded-home.js') if schema == 4
                        else ('runtime/c1-ribbon-filter.js',))
        if (not required.issubset(data)
                or b'CYTV-QML-KEYFILTER-1' not in data['runtime/c1-keyfilter-guard']):
            raise ValueError('Embedded Home requires matching adapter and guardian capabilities')
    return data


def beta_repair_available(installer, result):
    stage = result.get('deployment_stage')
    if stage == 'provision-finalize-starting':
        return True
    if stage != 'installed-recovery-only':
        return False
    # Recovery may have verified status and committed the stage just before an
    # interruption prevented the device from marking its deploy lease terminal.
    path = '/var/lib/clean-your-tv-installation/operation.json'
    raw = installer.remote.run(f'if [ -f {path} ] && [ ! -L {path} ]; then head -c 4096 {path}; fi')
    if not raw.strip():
        return False
    lease = json.loads(raw)
    return (isinstance(lease, dict) and lease.get('owner') == 'deploy'
            and lease.get('journal') == 'deploy.json' and lease.get('terminal') is False)


def stage_recovery_support(installer):
    # Only stage the authenticated recovery support. Graphics and the IPK
    # belong to the installed package, which the device checks in place.
    if not installer.manifest:
        # A saved-connection review starts without loading install payloads.
        installer.manifest = package.verify_payload(installer.payload)
    data = source_bundle(installer, resolution='1920x1080')
    selected = [name for name in data if not name.endswith('.ipk')]
    stage = root_staging.create(installer.remote, 'c1-root', support_only=True,
                                required=sum(len(data[name]) for name in selected))
    if stage.startswith(root_staging.ROOT+'/'):
        installer._product_digests[stage] = {name:digest(data[name]) for name in selected}
    root_staging.create_parents(installer.remote, stage, selected)
    for name in selected:
        installer.remote.upload(stage+'/'+name, data[name], mode=0o600)
    return stage


def remove_support(installer, stage):
    if stage.startswith(root_staging.ROOT+'/'):
        root_staging.retire(installer.remote,stage,digests=installer._product_digests.pop(stage))
        return
    try:
        installer.remote.run('rm -rf '+shlex.quote(stage))
    except (OSError, RuntimeError):
        pass  # The TV can retire the verified temporary support on restart.


def verify_repair_reply(installer, stage, reply, *, operation=None):
    expected = {'returnValue': True, 'status_verified': True, 'home_changed': False}
    if operation is not None:
        expected['operation'] = operation
    if reply != expected:
        raise UserError('Root recovery status could not be verified. Keep recovery data.',
                        reason_code='root-operation-unconfirmed')
    remove_support(installer, stage)
    return reply


def native_setup_receipt(profile, pending):
    from .root_passive import is_native_pending
    if (profile['edition'] != 'root' or profile.get('root_variant') or not is_native_pending(pending)
            or pending.get('requires_updater') is not False or pending.get('migrate') is not False
            or any(key in pending for key in ('previous', 'activation_restore_pending', 'recovery_protocol',
                                             'home_manager', 'home_token', 'native_payload'))
            or not root_staging.product_path(pending.get('product_payload'))
            or not all(isinstance(pin, str) and re.fullmatch('[a-f0-9]{64}', pin)
                       for pin in (pending.get('release_sha'), pending.get('bundle_sha')))):
        return False
    return True


def completed_native_setup(profile, pending, result):
    if (not native_setup_receipt(profile, pending) or result.get('active_operation') is not None
            or result.get('pending') != pending):
        return False
    product = result.get('device', {}).get('product')
    return (isinstance(product, dict) and product.get('operation') == pending['product_operation']
            and product.get('passive') == {'schema': 1, 'status': 'native-complete'})


def check_c3_setup(installer, pending, expected=None):
    from .root_install_recovery import run
    operation = pending['product_operation']
    args = ['check_c3_setup', pending['release_sha'], pending['bundle_sha'], '--product-operation', operation]
    if expected is not None:
        args += ['--confirm-stop', expected]
    if installer.store.pending(installer.profile) != pending:
        raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
    installer.tv_info['root_c3_setup'] = 'support'
    stage = stage_recovery_support(installer)
    # Leave support in place on transport loss while the TV may still be reading it.
    raw = run(installer, stage, 'provision.py', args, timeout=180)
    remove_support(installer, stage)
    reply = json.loads(raw)
    if isinstance(reply, dict):
        token = reply.get('token')
        if (reply.get('returnValue') is True and reply.get('operation') == operation
                and reply.get('home_changed') is False and isinstance(token, str)
                and re.fullmatch('[a-f0-9]{32}', token) and (expected is None or token == expected)
                and installer.store.pending(installer.profile) == pending):
            installer.tv_info['root_c3_setup'] = 'verified'
            return token
        if reply.get('check') in ('operation', 'package', 'recovery', 'home'):
            installer.tv_info['root_c3_setup'] = reply['check']
    raise UserError('Root setup could not be verified for continuation. Recovery data was kept.', reason_code='pending-operation')


def finish_c3_setup(installer, pending, token):
    check_c3_setup(installer, pending, token)
    reply = installer.root_action('status')
    device = reply.get('result', {}) if isinstance(reply, dict) and reply.get('returnValue') is True else {}
    if (not stock_proof(device) or c3_stopped_token(device, 'disabled') != token
            or installer.store.pending(installer.profile) != pending):
        installer.tv_info['root_c3_setup'] = 'readback'
        raise UserError('Root setup could not be verified for continuation. Recovery data was kept.', reason_code='pending-operation')
    installer.outcome.begin()
    installer.outcome.packages_verified()
    record_native_installation(installer)
    installer.store.checkpoint(installer.profile, action='activate-root', stage='stop-helper', updates_ready=False)
    installer.activate_root()



def repair_beta_recovery(installer):
    from .root_passive import collect_beta
    from .root_install_recovery import run

    stage = stage_recovery_support(installer)
    try:
        reply = json.loads(run(installer, stage, 'provision.py', ['repair_beta_recovery'], timeout=180))
    finally:
        installer.tv_info['root_beta_state'] = collect_beta(installer.remote)
    return verify_repair_reply(installer, stage, reply)


def record_native_installation(installer):
    private_write(installer.store.device_dir(installer.profile)/'installation.json',
                  json.dumps({'home_backend': BACKEND, 'experimental': True, 'hardware_validated': False}).encode())


def repair_retained_root(installer, ask, write):
    from . import prompts
    from .root_install_recovery import run

    pending = installer.store.pending(installer.profile) or {}
    pins = [pending.get('release_sha'), pending.get('bundle_sha')]
    operation = pending.get('product_operation')
    if (installer.profile['edition'] != 'root' or installer.profile.get('root_variant')
            or pending.get('action') != 'install' or pending.get('stage') != 'setup'
            or pending.get('home_backend') != BACKEND
            or pending.get('migrate') is not False or pending.get('requires_updater') is not False
            or ('product_operation' in pending
                and (not isinstance(operation, str) or not re.fullmatch('[a-f0-9]{32}', operation)))
            or any(key in pending for key in ('recovery_protocol', 'activation_restore_pending', 'previous'))
            or not all(isinstance(pin, str) and re.fullmatch('[a-f0-9]{64}', pin) for pin in pins)):
        raise UserError('The original unfinished Root installation is required. Keep recovery data.',
                        reason_code='pending-operation')
    if not prompts.confirm('Repair the existing Root recovery service?', ask, write):
        return
    stage = stage_recovery_support(installer)
    args = ['repair_root_recovery', *pins]
    if operation is not None:
        args += ['--product-operation', operation]
    reply = json.loads(run(installer, stage, 'provision.py', args, timeout=180))
    verify_repair_reply(installer, stage, reply, operation=operation)
    if operation is not None and installer.store.pending(installer.profile) != pending:
        raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.',
                        reason_code='pending-operation')
    record_native_installation(installer)
    if operation is not None:
        archive = installer.store.device_dir(installer.profile) / ('root-recovery-' + operation + '.json')
        private_write(archive, json.dumps({'original': pending, 'result': reply}).encode())
        installer.store.finish(installer.profile)
    write('Root recovery service answered and its integrity was verified.')
    if operation is not None:
        return
    if prompts.confirm('Finish Root setup and turn on Home control?', ask, write):
        installer.resume_root_setup(expected_pending=pending)
        installer.outcome.review_home(ask, write)


def native_proof(device):
    if not isinstance(device, dict) or device.get('backend') != BACKEND:
        return None
    value = device.get('effective')
    keyfilter = isinstance(value, dict) and value.get('routing') == 'compositor-keyfilter-v1'
    if isinstance(value, dict) and 'routing' in value and not keyfilter:
        return None
    if (not isinstance(value, dict) or value.get('returnValue') is not True
            or value.get('backend') != BACKEND or value.get('profiles', {}) is not None
            or any(type(value.get(k)) is not bool for k in ('stock_verified','mounted','healthy'))
            or type(value.get('guardian_pid')) is not int or value['guardian_pid'] < 0
            or value['stock_verified'] and value['mounted']
            or value['healthy'] and (value['guardian_pid'] <= 1 or not keyfilter and not value['mounted'])):
        return None
    if keyfilter and (value['mounted'] is not False
            or any(type(value.get(k)) is not bool for k in ('filter_installed', 'routing_active', 'stopped'))
            or value['healthy'] and (not value['filter_installed'] or not value['routing_active'] or value['stopped'])
            or value['routing_active'] and not value['healthy']
            or value['stock_verified'] and (value['filter_installed'] or value['routing_active'] or value['guardian_pid'])):
        return None
    return value


def stock_proof(device):
    value = native_proof(device)
    return bool(value and value['stock_verified'] and not value['mounted']
                and not value['healthy'] and value['guardian_pid'] == 0)


def c3_stopped_token(device, phase):
    value = native_proof(device)
    if not value or not isinstance(device.get('recovery'), dict) or device['recovery'].get('integrity_verified') is not True:
        return None
    intent, token = device.get('intent'), value.get('token')
    if (value.get('routing') == 'compositor-keyfilter-v1' and value.get('state') == 'stopped'
            and value['stopped'] and value.get('reason') == 'explicit_off' and not value['guardian_pid']
            and not value['filter_installed'] and not value['routing_active'] and not value['healthy']
            and isinstance(intent, dict) and intent.get('phase') == phase and intent.get('enabled') is False
            and isinstance(token, str) and re.fullmatch('[a-f0-9]{32}', token) and intent.get('token') == token):
        return token
    return None


def setup_status(installer):
    # Registering the boot activity can start a stock readback on an already
    # booted TV. Do not treat its intermediate "recovering" as a final answer.
    # Retry only status, on the same stopped attempt, never the deployment.
    info = installer.tv_info
    c3 = (info.get('modelName'), info.get('firmwareVersion'), info.get('sdkVersion'),
          info.get('home_backend_schema')) == ('OLED55C37LA', '23.20.54', '9.2.1', 3)
    expected = None
    for delay in (0, .25, .5, 1, 2, 3):
        if delay:
            time.sleep(delay)
        status = installer.root_action('status')
        device = status.get('result', {}) if isinstance(status, dict) and status.get('returnValue') is True else {}
        if not c3:
            return device
        if stock_proof(device):
            if expected and c3_stopped_token(device, 'disabled') != expected:
                return {}
            return device
        token = c3_stopped_token(device, 'recovering')
        if not token or expected and token != expected:
            break
        expected = token
    return {}


def install(installer, inventory, migrate=False, reinstall=None):
    """One component submission; uncertainty retains the host/device receipts.

    Device deploy.experimental_admission rechecks the full fresh-install snapshot
    under the installation mutex before creating Root state or submitting IPKs.
    This host path never stages a normal updater or retries a failed native setup.
    """
    if migrate or reinstall not in (None, 'installed'):
        raise UserError('Experimental Home setup requires a fresh installation without migration. Existing recovery data was kept.')
    if installer.store.pending(installer.profile):
        raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.', reason_code='pending-operation')
    manager = getattr(installer, 'home_manager', None)  # Home Chooser mode (#997)
    try:
        data = source_bundle(installer)
        with tempfile.TemporaryDirectory(prefix='cytv-c1-root-') as folder:
            bundle = Path(folder)/'root';bundle.mkdir()
            for name, raw in data.items():
                path = bundle/name;path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(raw)
            package.personalize_root(bundle, inventory)
            prepared = {name: (bundle/name).read_bytes() for name in data}
            validate_bundle(prepared, installer.tv_info['graphics_resolution'])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, tarfile.TarError) as error:
        raise UserError('Experimental Home packages are missing or invalid. Use a complete installer build. Installation has not started.') from error
    from . import storage
    from .operations import prepare_root_delivery
    budget = storage.install_budget(prepared, root=True)
    continuation = prepare_root_delivery(installer, budget, reinstall, native=True)
    installer.progress('Experimental compositor Home: physical controls and power recovery are unverified.')
    installer.store.begin(installer.profile, 'install', release_sha=digest(prepared['release.json']),
                          bundle_sha=digest(prepared['bundle.json']), migrate=False, requires_updater=False,
                          home_backend=BACKEND, stage='upload', **continuation,
                          **({'home_manager': manager} if manager else {}))
    installer.progress('Uploading Root and recovery runtime…')
    if getattr(installer,'_native_clean_install',False):
        with tempfile.TemporaryDirectory(prefix='cytv-c1-root-') as folder:
            bundle=Path(folder)/'root';bundle.mkdir()
            for name,raw in prepared.items():
                path=bundle/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
            stage=installer.upload_product(bundle)
        operation=uuid.uuid4().hex
        installer.store.checkpoint(installer.profile,stage='setup',product_operation=operation,product_payload=stage)
        reply=installer.product_action('native-install',operation,stage)
        if reply.get('code')=='clean-handoff-refused':
            installer.store.finish(installer.profile)
            raise UserError('The previous cleanup could not be verified. Installation has not started. Save the diagnostic report.',reason_code='clean-handoff-refused')
        if reply.get('state')!='complete':
            raise UserError('An earlier operation is unresolved. Choose Review recovery options or run cytv recover with the original TV connection.',reason_code='pending-operation')
        result=reply.get('result')
    else:
        stage = root_staging.create(installer.remote, 'c1-root', required=sum(map(len, prepared.values())))
        installer.store.checkpoint(installer.profile, native_payload=stage,
            **root_staging.retirement_receipt(stage, {name: digest(raw) for name, raw in prepared.items()}))
        root_staging.create_parents(installer.remote, stage, prepared)
        for name, raw in prepared.items():
            installer.remote.upload(stage+'/'+name, raw, mode=0o600)
        installer.store.checkpoint(installer.profile, stage='setup', native_payload=stage)
        result = installer.root_action('install', bundle=stage, experimental=True)
    if (not isinstance(result, dict) or result.get('returnValue') is not True
            or result.get('installed') != package.ROOT_APP or result.get('home_changed') is not False):
        raise UserError('C1 installation was not confirmed. Keep recovery state and run cytv status.')
    device = setup_status(installer)
    if not stock_proof(device) or not isinstance(device.get('recovery'), dict) or device['recovery'].get('integrity_verified') is not True:
        raise UserError('C1 recovery could not be verified. Run cytv status; activation has not started.')
    if getattr(installer, '_native_clean_install', False):
        root_staging.retire(installer.remote, stage, digests=installer._product_digests[stage])
    else:
        root_staging.retire(installer.remote, stage, prepared)
    installer.outcome.packages_verified()
    record_native_installation(installer)
    if manager:
        # Home Chooser mode (#997): no guardian, broker lease or key filter.
        return dict(result, **installer.record_home_manager(), updates_ready=False, backend=BACKEND)
    installer.store.checkpoint(installer.profile, action='activate-root', stage='stop-helper',
                               requires_updater=False, home_backend=BACKEND)
    launched = installer.activate_root()
    return dict(result, home_changed=True, launch_requested=launched, updates_ready=False, backend=BACKEND)


PROJECT_APPS = {package.ROOT_APP, 'com.gathin.tvhome', 'com.local.nativehome',
                'com.cleanyourtv.updater', 'com.cleanyourtv.root.updater',
                'com.cleanyourtv.system.updater', package.RIBBON_APP, 'click.cytv.overlay',
                'click.cytv.root.overlay', 'click.cytv.root.ribbon.popup'}
ROOT_STATE = '/var/lib/clean-your-tv-root'


def project_apps(installer):
    apps = installer.installed_apps()
    if not isinstance(apps, list) or any(not isinstance(app,dict) or not isinstance(app.get('id'),str) for app in apps):
        raise UserError('Installed applications could not be verified. Removal has not started.')
    return {app['id'] for app in apps} & PROJECT_APPS


def remove_project(installer):
    """Remove only a lone native Root; never promise removal of untouched apps."""
    present = project_apps(installer)
    if present - {package.ROOT_APP}:
        raise UserError('Other Clean Your TV components are installed. C1 full removal cannot verify them; no removal was started.')
    pending = installer.store.pending(installer.profile)
    terminal = False
    if pending:
        if pending.get('action') != 'uninstall':
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore before removal.', reason_code='pending-operation')
        status = installer.status()
        if installer.store.pending(installer.profile):
            raise UserError('Previous package removal is not verified. It was not submitted again; keep recovery data.')
        terminal = status.get('deployment_stage') == 'uninstalled-state-retained'
        if not terminal:
            raise UserError('Previous package removal is not verified. It was not submitted again; keep recovery data.')
    status = installer.root_action('status')
    device = status.get('result', {}) if isinstance(status,dict) else {}
    if native_proof(device) is None:
        raise UserError('Native C1 recovery could not be verified. Removal has not started.')
    if not terminal and package.ROOT_APP not in present:
        observed = installer.status()
        terminal = observed.get('deployment_stage') == 'uninstalled-state-retained'
        if not terminal:
            raise UserError('Previous package removal is not verified. It was not submitted again; keep recovery data.')
    if not terminal:
        recovery = device.get('recovery')
        if not isinstance(recovery,dict) or recovery.get('integrity_verified') is not True:
            raise UserError('Native C1 recovery could not be verified. Removal has not started.')
        removed = installer.uninstall(full_project=False)
        if (not isinstance(removed,dict) or removed.get('removed') != package.ROOT_APP
                or removed.get('state_retained') != ROOT_STATE):
            raise UserError('C1 removal was not confirmed. Keep recovery state and run cytv status.')
    status = installer.root_action('status')
    device = status.get('result', {}) if isinstance(status,dict) else {}
    if project_apps(installer) or not stock_proof(device):
        raise UserError('Original LG Home or package removal could not be verified. Keep recovery data; removal is incomplete.')
    installer.verify_project_startup_removed()
    return dict(removed=True, applications_services_startup_removed=True, state_retained=ROOT_STATE)
