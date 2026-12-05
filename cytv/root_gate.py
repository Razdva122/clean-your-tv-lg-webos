"""Fresh C1 installation inside the common installer, with native recovery only."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import tempfile
import tarfile
import uuid

from . import package, root_staging
from .errors import TVCommandError, UserError
from .state import private_write

BACKEND = 'c1-native-gate'
NOTICE = 'C1 Beta: native Home control selected automatically. Power recovery and TV controls are still being tested.'
GRAPHICS = {'1920x1080': 'root-c1', '1280x720': 'root-c1-720p'}

RESTORE_GLASSHOUSE_HOME = '''
import json
import os
from pathlib import Path
import stat

root = Path('/var/lib/tvweb')
stage = root / 'home-takeover'
home = Path('/usr/palm/applications/com.webos.app.home')

def settings(name):
    try:
        return json.loads((root / name).read_text())
    except FileNotFoundError:
        return {}

configuration = settings('home.json')
keys = settings('remotekeys.json')
if (configuration.get('enabled') or configuration.get('restorePending') or keys.get('home')
        or keys.get('starting') or (stage.exists() and home.samefile(stage))):
    command = root / 'tvwebctl'
    for path in (root, command):
        info = path.lstat()
        kind = stat.S_ISDIR if path == root else stat.S_ISREG
        if not kind(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError('Unsafe GlassHouse installation')
    os.execv(str(command), [str(command), 'restore-glasshouse-home'])
'''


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
    if schema in (3, 4, 5) and (
            release.get('routing') != 'compositor-keyfilter-v1' or release.get('compositor_admission') != 3):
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
    data = source_bundle(installer, resolution='1920x1080')
    stage = '/tmp/cytv-c1-root-'+uuid.uuid4().hex
    installer.remote.run('umask 077; mkdir '+shlex.quote(stage))
    for name, raw in data.items():
        if name.endswith('.ipk'):
            continue
        target = stage+'/'+name
        installer.remote.run('umask 077; mkdir -p '+shlex.quote(str(PurePosixPath(target).parent)))
        installer.remote.upload(target, raw, mode=0o600)
    return stage


def verify_repair_reply(installer, stage, reply, *, operation=None):
    expected = {'returnValue': True, 'status_verified': True, 'home_changed': False}
    if operation is not None:
        expected['operation'] = operation
    if reply != expected:
        raise UserError('Root recovery status could not be verified. Keep recovery data.',
                        reason_code='root-operation-unconfirmed')
    try:
        installer.remote.run('rm -rf '+shlex.quote(stage))
    except (OSError, RuntimeError):
        pass  # The TV can retire the verified temporary support on restart.
    return reply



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
    if reinstall:
        installer.prepare_root_reinstall()
        installer.preflight(install=True, home_interfaces=True)
        if not getattr(installer, '_native_clean_install', False):
            raise UserError('The previous cleanup could not be verified. Installation has not started.',
                            reason_code='clean-handoff-refused')
    continuation = installer.store.root_reinstall_lineage(installer.profile, installer.root_reinstall_payload)
    from . import storage
    storage.install(installer.remote, prepared, installer.progress, root=True)
    if installer.tv_info.get('home_backend_schema') == 2:
        command = installer._python_command([installer._python(), '-I', '-B', '-c', RESTORE_GLASSHOUSE_HOME])
        try:
            installer.remote.run(command, timeout=90)
        except TVCommandError as error:
            raise UserError('GlassHouse Home could not be restored to LG Home. Installation has not started.',
                            reason_code='foreign-home-restore-failed') from error
    installer.progress('Experimental compositor Home: physical controls and power recovery are unverified.'
                       if installer.tv_info.get('home_backend_schema') in (3, 4, 5) else NOTICE)
    installer.store.begin(installer.profile, 'install', release_sha=digest(prepared['release.json']),
                          bundle_sha=digest(prepared['bundle.json']), migrate=False, requires_updater=False,
                          home_backend=BACKEND, stage='upload', **continuation)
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
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.',reason_code='pending-operation')
        result=reply.get('result')
    else:
        stage = root_staging.create(installer.remote, 'c1-root', required=sum(map(len, prepared.values())))
        installer.store.checkpoint(installer.profile, native_payload=stage)
        for name, raw in prepared.items():
            target = stage+'/'+name
            installer.remote.run('umask 077; mkdir -p '+shlex.quote(str(PurePosixPath(target).parent)))
            installer.remote.upload(target, raw, mode=0o600)
        installer.store.checkpoint(installer.profile, stage='setup', native_payload=stage)
        result = installer.root_action('install', bundle=stage, experimental=True)
    if (not isinstance(result, dict) or result.get('returnValue') is not True
            or result.get('installed') != package.ROOT_APP or result.get('home_changed') is not False):
        raise UserError('C1 installation was not confirmed. Keep recovery state and run cytv status.')
    status = installer.root_action('status')
    device = status.get('result', {}) if isinstance(status, dict) else {}
    if not stock_proof(device) or not isinstance(device.get('recovery'), dict) or device['recovery'].get('integrity_verified') is not True:
        raise UserError('C1 recovery could not be verified. Run cytv status; activation has not started.')
    files = getattr(installer, '_product_files', {}).get(stage, {}) if getattr(installer, '_native_clean_install', False) else prepared
    root_staging.retire(installer.remote, stage, files)
    installer.outcome.packages_verified()
    record_native_installation(installer)
    installer.store.checkpoint(installer.profile, action='activate-root', stage='stop-helper',
                               requires_updater=False, home_backend=BACKEND)
    launched = installer.activate_root()
    return dict(result, home_changed=True, launch_requested=launched, updates_ready=False, beta=True, backend=BACKEND)


PROJECT_APPS = {package.ROOT_APP, 'com.gathin.tvhome', 'com.local.nativehome',
                'com.cleanyourtv.updater', 'com.cleanyourtv.root.updater',
                'com.cleanyourtv.system.updater', package.RIBBON_APP}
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
