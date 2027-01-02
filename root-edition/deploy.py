#!/usr/bin/env python3
"""Fixed Root candidate device driver. Invoke only through an explicit SSH target."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys

from observed_install import install as observed_install, OutcomeUnknown, InstallReplyRejected
from python_binding import command as python_command, install_launcher

APP = 'com.cleanyourtv.root.preview'
LEGACY_NODE_BETA = False
STATE = Path('/var/lib/clean-your-tv-root')
INSTALLED = Path('/media/developer/apps')
RUNTIME_FILES = ('bounded_profile_trial.py', 'cli.py', 'update_guard.py', 'device_adapter.py', 'guardian_device.py',
                 'helper_bridge.py', 'profile_guardian.py', 'profile_plan.py', 'profile_recovery.py', 'provision.py',
                 'staged_publication.py', 'transport.py', 'emergency_gesture.py', 'emergency_reader.py',
                 'emergency_watchdog.py', 'emergency_trial.py', 'persistent_lifecycle.py',
                 'boot_gate.py', 'shutdown_state.py', 'persistent_health.py', 'persistent_lease.py', 'persistent_store.py', 'persistent_recovery.py', 'intent_runtime.py')
BETA_MIGRATION_SCRIPT = 'beta_startup_migration.py'
SUPPORT_FILES = ('installation.py', 'updater/store.py', 'updater/package.py', 'setup.py', 'deploy.py', 'provision.py', 'observed_install.py', 'installer_status.py', 'personalize.py', 'system_permissions.py', 'activity.py', 'startup_hook.py','package_data.py','package_identity.py','startup_guard.py', 'python_binding.py', 'python_boot.js')


def require_device():
    if os.geteuid() != 0:
        raise PermissionError('Root SSH account required')
    if not Path('/usr/bin/luna-send').is_file() or not Path('/media/developer/apps').is_dir():
        raise PermissionError('Device actions require a webOS TV')


def require_node():
    try:
        policy = ('process.versions.node === "0.12.2"' if LEGACY_NODE_BETA else
                  'Number(process.versions.node.split(".")[0]) >= 8')
        result = subprocess.run(['/usr/bin/node', '-e',
            'process.exit((' + policy + ') ? 0 : 1)'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        if result.returncode == 0:
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    raise RuntimeError('Root requires TV Node.js 0.12.2' if LEGACY_NODE_BETA else 'Root requires TV Node.js 8+')


def checked_file(root, name):
    path = PurePosixPath(name)
    if path.is_absolute() or str(path) != name or '..' in path.parts or '\\' in name:
        raise ValueError('Unsafe bundle path')
    target = root / name
    if any(p.is_symlink() for p in (target, *target.parents)):
        raise ValueError('Indirect bundle file')
    info = target.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('Not a regular bundle file')
    return target.read_bytes()


def verify_bundle(bundle, allow_experimental=False):
    bundle = Path(bundle).resolve()
    manifest = json.loads(checked_file(bundle, 'bundle.json'))
    release = json.loads(checked_file(bundle, 'release.json'))
    if release.get('runtime_variant') != ('node012-beta' if LEGACY_NODE_BETA else None):
        raise ValueError('Root runtime variant does not match the device driver')
    experimental = release.get('home_backend') == 'c1-native-gate'
    if 'home_backend' in release or 'experimental' in release or 'native_sha256' in release:
        if (not experimental or release.get('experimental') is not True
                or not allow_experimental):
            raise ValueError('Experimental Home bundle requires the explicit C1 developer entry point')
    import re
    version = release.get('version')
    if not isinstance(version,str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',version):
        raise ValueError('Invalid Root release version')
    package = APP + '_' + version + '_all.ipk'
    expected = set(SUPPORT_FILES) | {'runtime/' + n for n in RUNTIME_FILES} | {package, 'release.json', 'SHA256SUMS'}
    if experimental:
        expected.update(('runtime/c1-home-gate', 'runtime/c1_gate.py'))
    routing = release.get('routing')
    if routing not in (None, 'compositor-keyfilter-v1') or routing and not experimental:
        raise ValueError('Unknown experimental Home routing')
    if experimental and routing:
        expected.remove('runtime/c1-home-gate')
        expected.update(('runtime/c1-keyfilter-guard', 'runtime/c1_keyfilter.py', 'runtime/c1-home-filter.js'))
        embedded = {'runtime/' + name for name in ('embedded_home.py', 'embedded-home.qml', 'embedded-home.js')}
        if embedded & set(manifest.get('files', {})):
            expected.update(embedded)
        if 'runtime/c1-ribbon-filter.js' in manifest.get('files', {}):
            expected.add('runtime/c1-ribbon-filter.js')
        if 'runtime/c1-home-gate' in manifest.get('files',{}):
            expected.add('runtime/c1-home-gate')  # Removal-only schema-1 executor; never fresh install routing.
        capabilities = release.get('capabilities')
        base = ['theme-receiver-v1', 'wallpaper-media-v1']
        contracts = [base + ['c1-keyfilter-v1']]
        if LEGACY_NODE_BETA:
            if BETA_MIGRATION_SCRIPT in manifest.get('files', {}):
                expected.add(BETA_MIGRATION_SCRIPT)
            contracts.append(base + ['c1-keyfilter-v2'])
        if capabilities not in contracts:
            raise ValueError('Invalid compositor routing capabilities')
    if manifest.get('package') != package or set(manifest.get('files', {})) != expected:
        raise ValueError('Unexpected bundle inventory')
    for name, digest in manifest['files'].items():
        if hashlib.sha256(checked_file(bundle, name)).hexdigest() != digest:
            raise ValueError('Bundle integrity mismatch: ' + name)
    if experimental and release.get('native_sha256') != manifest['files']['runtime/c1-keyfilter-guard' if routing else 'runtime/c1-home-gate']:
        raise ValueError('Experimental native recovery identity mismatch')
    if release.get('application_id') != APP:
        raise ValueError('Wrong candidate release')
    return manifest


def write_stage(stage, **extra):
    path = STATE / 'deploy.json'
    temporary = STATE / 'deploy.next'
    data = {'version': 1, 'app': APP, 'stage': stage, **extra}
    with temporary.open('x') as stream:
        os.chmod(temporary, 0o600)
        json.dump(data, stream, sort_keys=True)
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)
    fd = os.open(STATE, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)


def installed_paths():
    return [INSTALLED / 'usr/palm' / kind / name for kind, name in (
        ('applications', APP), ('packages', APP), ('services', APP + '.service'))]


def verify_payload(release):
    prefixes = ('usr/palm/applications/' + APP + '/', 'usr/palm/services/' + APP + '.service/')
    package_info = 'usr/palm/packages/' + APP + '/packageinfo.json'
    files = release.get('files', {})
    if not files:
        raise ValueError('Empty installed payload manifest')
    for name, digest in files.items():
        if not (name.startswith(prefixes) or name == package_info):
            raise ValueError('Unexpected installed payload path')
        from package_data import read_verified
        if hashlib.sha256(read_verified(INSTALLED/name,sha256=digest,limit=32*1024*1024,installed=INSTALLED)).hexdigest() != digest:
            raise ValueError('Installed payload hash mismatch: ' + name)


def command(args):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, check=True,
                            timeout=700 if args[-1] in ('restore', 'rollback') else 100)
    reply = json.loads(result.stdout)
    if not isinstance(reply, dict) or reply.get('returnValue') is not True:
        raise ValueError('Device operation failed: ' + str(reply))
    return reply


def runtime(mode, run=command):
    return run([python_command(STATE), str(STATE / 'runtime/cli.py'), mode])


def enable_failure(error):
    """Keep the original enable refusal across the failed runtime subprocess."""
    import re
    from runtime.transport import enable_failure as describe, enable_failure_details
    detail = {}
    if isinstance(error, subprocess.CalledProcessError):
        if error.returncode == 1 and isinstance(error.stdout, bytes) and len(error.stdout) <= 4096:
            try:
                reply = json.loads(error.stdout)
            except (ValueError, RecursionError):
                reply = None
            if isinstance(reply, dict) and reply.get('returnValue') is False:
                detail = enable_failure_details(reply.get('root_enable_failure'))
        if not detail:
            detail = describe(error, 'child-no-diagnostic')
    else:
        detail = describe(error, 'driver-error')
    attempt = os.environ.get('CYTV_ROOT_ENABLE_ATTEMPT', '')
    if re.fullmatch('[a-f0-9]{32}', attempt):
        detail['attempt'] = attempt
    return detail


def restore(run=command):
    try:
        reply = runtime('restore', run)
    except subprocess.CalledProcessError as error:
        if isinstance(error.stdout, bytes) and len(error.stdout) <= 4096:
            try:
                failure = json.loads(error.stdout)
            except (ValueError, RecursionError):
                failure = None
            if isinstance(failure, dict) and failure.get('returnValue') is False and 'root_restore_failure' in failure:
                from runtime.transport import root_restore_failure_details
                error.root_restore_failure = root_restore_failure_details(failure['root_restore_failure'])
        raise
    if reply.get('result') not in ('absent', 'restored'):
        raise ValueError('Recovery incomplete; state retained: ' + str(reply))
    return reply


def migration_source(*, homebrew=False, data_only=False):
    import personalize
    def present(path):
        if not homebrew:
            return os.path.lexists(path)
        for part in (*reversed(path.parents), path):
            try:
                mode = part.lstat().st_mode
            except FileNotFoundError:
                return False
            if stat.S_ISLNK(mode):
                raise ValueError('Indirect migration source')
        return True
    profile=INSTALLED/'usr/palm/services/com.cleanyourtv.updater.service/state/profile.json'
    if present(profile):
        files=personalize.from_profile(profile)
        source='validated updater profile; browser storage excluded'
    else:
        home=INSTALLED / 'usr/palm/applications/com.gathin.tvhome'
        if not present(home):
            if homebrew:
                return None
            raise ValueError('Home migration source is unavailable; omit --migrate-packaged-home or prepare ordinary Home first')
        files=personalize.prepare(home, data_only=homebrew or data_only)
        source='packaged com.gathin.tvhome only; browser storage excluded'
    return files,source


def homebrew_migration(expected=None):
    prepared = migration_source(homebrew=True)
    binding = 'absent'
    if prepared is not None:
        files, source = prepared
        inventory = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
        binding = hashlib.sha256(json.dumps([source, inventory], sort_keys=True).encode()).hexdigest()
    if expected is not None and binding != expected:
        raise ValueError('Reviewed Home settings changed')
    return prepared, binding


def migrate_packaged_home(prepared=None):
    files,source=migration_source() if prepared is None else prepared
    destination = INSTALLED / ('usr/palm/applications/' + APP)
    write_stage('personalization-starting')
    for name, data in files.items():
        target = destination / name
        if any(p.is_symlink() for p in (target, *target.parents)):
            raise ValueError('Indirect candidate preference path')
        target.parent.mkdir(exist_ok=True)
        temporary = target.with_name(target.name + '.root-preview-tmp')
        with temporary.open('xb') as stream:
            os.chmod(temporary, 0o644)
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, target)
    record = {'source': source,
              'files': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    path = STATE / 'personalization.json'
    with path.open('x') as stream:
        os.chmod(path, 0o600)
        json.dump(record, stream, sort_keys=True)
        stream.flush(); os.fsync(stream.fileno())
    write_stage('personalization-complete', manifest='personalization.json')


def write_binding(path, data, mode=0o600):
    temporary = path.with_name(path.name+'.binding-tmp')
    fd = os.open(temporary, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(fd,'wb') as stream:
            os.fchmod(stream.fileno(),mode)
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:
        if os.path.lexists(temporary): temporary.unlink()


def install_screensaver(bundle, release, observe=observed_install, *, profile_files=None):
    from updater.package import COMPANIONS, root_companions, sync_companion
    root = Path(bundle).resolve()
    manifest = json.loads(checked_file(root, 'bundle.json'))
    raw = checked_file(root, manifest['package'])
    if hashlib.sha256(raw).hexdigest() != manifest['files'][manifest['package']]:
        raise ValueError('Root bundle changed before companion installation')
    selected = root_companions(raw, {'version': release['version'],
                                    'sha256': manifest['files'][manifest['package']], 'size': len(raw)},
                               profile_files=profile_files)
    from updater.store import Store
    store = Store(STATE, uid=os.geteuid())
    for app_id, companion in selected.items():
        name = COMPANIONS[app_id] + '-install'
        def journal(value=None):
            if value is None:
                return store.read(name)
            store.write(name, value)
        sync_companion(INSTALLED, companion, None, journal, STATE, uid=store.uid,
                       install=observe, app_id=app_id)


def verify_split_registration(release):
    """Check SAM after the independent package completions and before activation."""
    if release.get('native_overlay') is not True:
        return
    # The isolated deploy worker ships provision without the runtime package.
    from provision import RecoveryRPCError, _luna_reply as call
    from updater.package import OVERLAY
    import time
    for app, window in ((APP, 'card'), (OVERLAY, 'overlay')):
        for attempt in range(3):
            try:
                reply = call('luna://com.webos.applicationManager/getAppInfo', {'id': app}, timeout=2)
                info = reply.get('appInfo')
                if (isinstance(info, dict) and info.get('id') == app and info.get('type') == 'web'
                        and info.get('version') == release['version'] and info.get('appCategory') == ['home']
                        and info.get('defaultWindowType') == window):
                    break
            except (TimeoutError, RuntimeError, RecoveryRPCError):
                pass
            if attempt < 2:
                time.sleep(.25)
        else:
            raise ValueError('Root window registration unconfirmed: ' + app)


def require_compositor_bundle(release, migrate=False):
    if (release.get('home_backend') != 'c1-native-gate' or migrate
            or release.get('routing') != 'compositor-keyfilter-v1'
            or release.get('compositor_admission') != 3):
        raise ValueError('Experimental Home setup requires a current compositor bundle and a fresh installation')


def observe_root_package(package, observe, experimental_c1_gate, *, private_submission=False):
    acceptance = None

    def accepted(event):
        nonlocal acceptance
        write_stage('install-accepted', package=package, evidence=event)
        acceptance = event

    terminal = observe(APP, package, timeout=120,
            on_ready=lambda: write_stage('install-submitting', package=package),
            on_accepted=accepted, **({'private_submission': True} if private_submission else {}))
    if private_submission:
        from installation import terminal_install
        if not terminal_install(terminal,APP) or acceptance is None or acceptance != terminal.get('acceptance'):
            raise OutcomeUnknown('Private IPK receipt unconfirmed')
    if terminal is not None:
        # Later provisioning stages replace deploy.json. Retain the original
        # upload and the matched acceptance beside the independent completion.
        if experimental_c1_gate and acceptance is not None:
            terminal = dict(terminal, acceptance=acceptance, package=package)
        write_binding(STATE/'install-terminal.json',json.dumps(terminal,sort_keys=True).encode())


def install(bundle, run=command, observe=observed_install, migrate=False, experimental_c1_gate=False, _experimental_admission=None, homebrew_settings=None):
    if sys.version_info < (3, 9):
        raise RuntimeError('Root requires TV Python 3.9+')
    if STATE.exists() or STATE.is_symlink() or any(p.exists() or p.is_symlink() for p in installed_paths()):
        raise FileExistsError('Candidate or state already exists; inspect and recover, never retry blindly')
    admission = None
    private_submission = False
    if experimental_c1_gate:
        manifest = verify_bundle(bundle, allow_experimental=True)
        release = json.loads(checked_file(Path(bundle).resolve(), 'release.json'))
        require_compositor_bundle(release, migrate)
        admission = (_experimental_admission if _experimental_admission is not None else experimental_admission(release.get('routing')))
    else:
        from provision import require_home_interfaces
        require_home_interfaces()
        manifest = verify_bundle(bundle)
    from updater.package import RIBBON, OVERLAY, installed_companion, root_companions
    root = Path(bundle).resolve()
    release = json.loads(checked_file(root, 'release.json'))
    raw = checked_file(root, manifest['package'])
    single_tile = release.get('product_generation') == 2
    if single_tile and migrate:
        raise ValueError('Personalize the single-tile Root package before installation')
    selected = root_companions(raw, {'version': release['version'], 'size': len(raw),
                                     'sha256': manifest['files'][manifest['package']]})
    split = selected.get(OVERLAY) is not None
    if split != ('companion' in release) or (split and (
            release['companion'] != OVERLAY
            or (release.get('home_chooser_required') is True) == (release.get('native_overlay') is True)
            or (not single_tile and (release.get('split_desktop') is not True or migrate))
            or single_tile and ('split_desktop' in release or 'native_overlay' in release)
            or experimental_c1_gate and release.get('native_overlay') is not True)):
        raise ValueError('Root Overlay release and installer contract disagree')
    if OVERLAY in selected and any(not installed_companion(INSTALLED, None, app_id=app_id)
                                   for app_id in (OVERLAY, RIBBON)):
        raise FileExistsError('Existing Root window package requires verified removal')
    has_ribbon = selected[RIBBON] is not None or split
    del selected
    # Validate and retain the exact migration bytes before any install mutation.
    if homebrew_settings is not None:
        prepared, _ = homebrew_migration(expected=homebrew_settings)
        if migrate != (prepared is not None):
            raise ValueError('Reviewed migration selection changed')
    else:
        prepared = migration_source(data_only=has_ribbon) if migrate else None
    STATE.mkdir(mode=0o700, parents=False)
    write_stage('prepared', package=manifest['package'])
    if homebrew_settings is not None:
        # Keep the TV installer's policy after approval tokens are revoked by Restore.
        write_binding(STATE/'homebrew-setup.json', b'{"schema":1}\n')
    if single_tile:
        from package_identity import SINGLE_TILE_ORIGINAL
        if hashlib.sha256(raw).hexdigest() != manifest['files'][manifest['package']]:
            raise ValueError('Reviewed Root package changed')
        write_binding(STATE/SINGLE_TILE_ORIGINAL, raw)
    del raw
    (STATE / 'runtime').mkdir(mode=0o700)
    for name in SUPPORT_FILES + ('release.json', 'bundle.json'):
        target = STATE / name
        target.parent.mkdir(mode=0o700, exist_ok=True)
        target.write_bytes(checked_file(Path(bundle).resolve(), name)); target.chmod(0o600)
    for name in RUNTIME_FILES:
        target = STATE / 'runtime' / name
        target.write_bytes(checked_file(Path(bundle).resolve(), 'runtime/' + name)); target.chmod(0o600)
    if experimental_c1_gate:
        extras = ('c1_gate.py','c1_keyfilter.py','c1-home-filter.js')
        if 'runtime/embedded_home.py' in manifest['files']:
            extras += ('embedded_home.py', 'embedded-home.qml', 'embedded-home.js')
        if 'runtime/c1-ribbon-filter.js' in manifest['files']:
            extras += ('c1-ribbon-filter.js',)
        for name in extras:
            target = STATE / 'runtime' / name
            target.write_bytes(checked_file(Path(bundle).resolve(), 'runtime/' + name)); target.chmod(0o600)
        helper = 'c1-keyfilter-guard'
        target = STATE / 'runtime' / helper
        target.write_bytes(checked_file(Path(bundle).resolve(), 'runtime/' + helper)); target.chmod(0o700)
        from runtime import c1_keyfilter as backend
        selected = backend.prepare(STATE, release['native_sha256'], admission)
        private_submission = LEGACY_NODE_BETA and selected['schema'] == 4
        check = backend.native(['--selfcheck'], STATE)
        if check.get('backend') != 'c1-native-gate' or check.get('selfcheck') is not True:
            raise ValueError('Native C1 executable selfcheck failed before package submission')
    install_launcher(STATE, write_binding, repair_cache=True)
    package = str(Path(bundle).resolve() / manifest['package'])
    observe_root_package(package, observe, experimental_c1_gate, private_submission=private_submission)
    write_stage('install-observed')
    release = json.loads((Path(bundle) / 'release.json').read_text())
    verify_payload(release)
    write_stage('payload-verified')
    install_screensaver(bundle, release, observe, profile_files=prepared[0] if migrate else None)
    verify_split_registration(release)
    if migrate:
        migrate_packaged_home(prepared)
    for step in ('apply', 'refresh', 'finalize'):
        write_stage('provision-' + step + '-starting')
        run([python_command(STATE), str(STATE / 'provision.py'), step])
        write_stage('provision-' + step + '-complete')
    write_stage('installed-recovery-only')
    return {'returnValue': True, 'installed': APP, 'home_changed': False}


def verify_removed(evidence):
    """webOS may retain an empty package directory after terminal removal."""
    paths = installed_paths()
    package = paths[1]
    if package.exists() or package.is_symlink():
        event = evidence.get('event', {})
        details = event.get('details', {})
        valid = (evidence.get('completed') is True and event.get('id') == APP
                 and event.get('statusValue') == 31 and event.get('returnValue') is not False
                 and 'errorCode' not in event and isinstance(details, dict)
                 and details.get('packageId') == APP and details.get('state') == 'removed'
                 and 'errorCode' not in details)
        if (not valid or any(p.is_symlink() for p in (package, *package.parents))
                or not package.is_dir() or any(p.exists() or p.is_symlink() for p in (paths[0], paths[2]))):
            raise OutcomeUnknown('Unverified removal remainder; state retained')
        try:
            package.rmdir()  # Empty only: never recursively remove leftover contents.
        except OSError as exc:
            raise OutcomeUnknown('Nonempty or changed package remainder; state retained') from exc
    if any(p.exists() or p.is_symlink() for p in paths):
        raise OutcomeUnknown('Removal terminal received but candidate files remain; state retained')


def uninstall(run=command):
    journal = {}
    if (STATE / 'deploy.json').exists():
        journal = json.loads(checked_file(STATE, 'deploy.json'))
        previous = journal.get('stage')
        if previous in ('remove-submitting', 'remove-observed', 'uninstalled-state-retained'):
            raise OutcomeUnknown('Removal already submitted or completed; inspect retained evidence, never resubmit blindly')
    # apply writes its snapshot before changing any LS2 registrations. Only an
    # exact pre-apply journal can authorize removal without that snapshot.
    early = journal.get('app') == APP and (journal.get('stage') in (
        'payload-verified', 'personalization-starting', 'personalization-complete', 'provision-apply-starting')
        or (journal.get('stage') in ('uninstall-restored', 'uninstall-refresh-complete')
            and journal.get('provisioning_not_started') is True))
    snapshot = STATE/'ls2-provision-snapshot.json'
    if early and (snapshot.is_symlink() or (not os.path.lexists(snapshot) and any(
            os.path.lexists(STATE/name) for name in ('recovery-provision.pending.json','recovery-provision.json')))):
        raise ValueError('Conflicting provisioning evidence; retain state for recovery')
    if early and not os.path.lexists(snapshot):
        import fcntl
        fd = os.open(STATE/'provision.lock', os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
            if os.path.lexists(snapshot):
                raise ValueError('Provisioning changed; inspect retained state before retrying cleanup')
            return _remove_root(run, {'provisioning_not_started':True})
        finally:
            os.close(fd)
    return _remove_root(run, {})


def _remove_root(run, proof):
    restore(run)
    if proof and any(os.path.lexists(STATE/name) for name in (
            'ls2-provision-snapshot.json','recovery-provision.pending.json','recovery-provision.json')):
        raise ValueError('Conflicting provisioning evidence; retain state for recovery')
    if os.path.lexists(STATE/'domain-blocking.hosts'):
        runtime('retire-domain-blocking', run)
        if os.path.lexists(STATE/'domain-blocking.hosts'):
            raise ValueError('Domain blocking cleanup is incomplete')
    write_stage('uninstall-restored', **proof)
    # No overrides were installed on the pre-provision path. Package removal
    # handles its original registrations; neither rollback nor a scan is needed.
    for step in (() if proof else ('rollback', 'refresh')):
        run([python_command(STATE), str(STATE / 'provision.py'), step])
        write_stage('uninstall-' + step + '-complete', **proof)
    # Removal needs a terminal subscribed result, never just request acceptance.
    from observed_install import remove
    write_stage('remove-submitting', **proof)
    evidence = remove(APP, timeout=120)
    write_stage('remove-observed', evidence=evidence, **proof)
    verify_removed(evidence)
    write_stage('uninstalled-state-retained', evidence=evidence, **proof)
    return {'returnValue': True, 'removed': APP, 'state_retained': str(STATE)}


def experimental_admission(routing, owned_operation=None):
    # Runs under the installation mutex, before its durable reservation.
    from installation import classify, device_snapshot
    if classify(device_snapshot(owned_operation=owned_operation))['state'] != 'fresh':
        raise ValueError('Experimental Home setup requires a completely fresh product installation')
    if routing != 'compositor-keyfilter-v1':
        raise ValueError('Only compositor Home is available for fresh experimental installations')
    from runtime import c1_keyfilter
    admission = c1_keyfilter.probe()
    c1_keyfilter.check_c3_recovery(admission)
    return admission


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('install', 'inspect', 'status', 'trial', 'emergency-trial', 'intent-trial', 'enable', 'confirm', 'restore', 'uninstall', 'external-home'))
    parser.add_argument('--transaction')
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--migrate-packaged-home', action='store_true', help='Copy fixed installed Home packaged preferences; excludes browser storage')
    parser.add_argument('--experimental-c1-gate', action='store_true',
                        help='Explicit developer-only C1 native gate setup/control')
    args = parser.parse_args()
    if args.migrate_packaged_home and args.command != 'install':
        parser.error('migration is only available with install')
    require_device()
    if args.command != 'install' and args.experimental_c1_gate:
        from runtime import c1_gate
        if c1_gate.selection(STATE) is None:
            raise ValueError('This device has no explicitly selected C1 experiment')
    from installation import classify, device_snapshot, device_operation
    from contextlib import nullcontext
    if args.command == 'inspect':
        print(json.dumps({'returnValue':True, 'installation':classify(device_snapshot())}), flush=True)
        return
    # Read-only status remains available during every retained operation.
    # Restore is explicit recovery and does not replace any package.
    if args.command == 'install':
        require_node()
        if args.bundle is None: parser.error('install requires --bundle')
        verify_bundle(args.bundle, allow_experimental=args.experimental_c1_gate)
        if args.experimental_c1_gate:
            release = json.loads(checked_file(Path(args.bundle).resolve(), 'release.json'))
            require_compositor_bundle(release, args.migrate_packaged_home)
    admission = []
    def eligible():
        if args.command == 'install' and args.experimental_c1_gate:
            admission.append(experimental_admission(release.get('routing')))
    guard = (device_operation('deploy', recovery=args.command == 'uninstall', check=eligible)
             if args.command in ('install','uninstall') else nullcontext())
    with guard:
        if args.command == 'install':
            result = install(args.bundle, migrate=args.migrate_packaged_home,
                             experimental_c1_gate=args.experimental_c1_gate,
                             _experimental_admission=admission[0] if admission else None)
        elif args.command == 'uninstall': result = uninstall()
        elif args.command == 'restore': result = restore()
        elif args.command == 'confirm':
            import re
            if not args.transaction or not re.fullmatch(r'[0-9a-f-]{36}',args.transaction): parser.error('confirm requires --transaction')
            result = command([python_command(STATE),str(STATE/'runtime/cli.py'),'confirm',args.transaction])
        elif args.command == 'external-home':
            # Home Chooser mode (#997): record that Change Home stays off.
            result = command([python_command(STATE),str(STATE/'runtime/cli.py'),'external-home','home-chooser'])
        else: result = runtime(args.command)
    print(json.dumps(result), flush=True)


def install_failure(error, *, attempt=None):
    # A diagnostic for this invocation only; never a receipt or recovery authority.
    import re, traceback
    if attempt is None:
        if len(sys.argv)<2 or sys.argv[1]!='install':return None
        attempt=os.environ.get('CYTV_ROOT_INSTALL_ATTEMPT','')
    if not isinstance(attempt,str) or not re.fullmatch('[a-f0-9]{32}',attempt):return None
    files={'deploy.py','installation.py','c1_gate.py','c1_keyfilter.py','package_data.py',
           'python_binding.py','observed_install.py','provision.py','store.py','transport.py','emergency_reader.py'}
    frames=[{'file':Path(frame.filename).name,'line':frame.lineno}
            for frame in traceback.extract_tb(error.__traceback__)
            if Path(frame.filename).name in files and 1<=frame.lineno<=10000][-8:]
    names=('ValueError','RuntimeError','OSError','PermissionError','FileNotFoundError',
           'FileExistsError','CalledProcessError','TimeoutExpired','TimeoutError','TypeError','KeyError','InstallReplyRejected')
    name=type(error).__name__
    result={'schema':1,'attempt':attempt,'exception_type':name if name in names else 'unknown','frames':frames}
    if isinstance(error,OSError) and type(error.errno) is int and 0<=error.errno<=4095:result['errno']=error.errno
    if isinstance(error,subprocess.CalledProcessError) and type(error.returncode) is int and -255<=error.returncode<=255:
        result['exit_status']=error.returncode
        # Only the failed finalize subprocess of this invocation can supply this
        # signal. The parent validates the attempt before journaling the category.
        if (LEGACY_NODE_BETA and error.returncode == 1 and isinstance(error.cmd, list)
                and len(error.cmd) == 3 and error.cmd[1:] == [str(STATE/'provision.py'), 'finalize']):
            for outcome in ('negative-reply', 'access-denied', 'no-reply', 'accepted'):
                if error.stdout == ('activity-create=' + outcome + '\n').encode():
                    result['activity_create'] = outcome
    if isinstance(error,InstallReplyRejected) and error.error_code is not None:
        result['luna_error_code']=error.error_code
    if hasattr(error, 'home_conflict_paths'):
        from installation import home_conflict_details
        result.update(home_conflict_details(error.home_conflict_paths))
    return result


def install_failure_details(value, attempt=None):
    """Revalidate child diagnostics; never retain prose, commands or identifiers."""
    import re
    names=('ValueError','RuntimeError','OSError','PermissionError','FileNotFoundError',
           'FileExistsError','CalledProcessError','TimeoutExpired','TimeoutError','TypeError','KeyError','InstallReplyRejected','unknown')
    files=('deploy.py','installation.py','c1_gate.py','c1_keyfilter.py','package_data.py',
           'python_binding.py','observed_install.py','provision.py','store.py','transport.py','emergency_reader.py')
    if (not isinstance(value,dict) or type(value.get('schema',1)) is not int or value.get('schema',1)!=1
            or value.get('exception_type') not in names):return {}
    if attempt is not None and (not isinstance(attempt,str) or not re.fullmatch('[a-f0-9]{32}',attempt)
            or value.get('attempt')!=attempt):return {}
    frames=value.get('frames',[])
    if not isinstance(frames,list) or len(frames)>8:return {}
    result={'exception_type':value['exception_type'],'frames':[{'file':f['file'],'line':f['line']}
        for f in frames if isinstance(f,dict) and f.get('file') in files
        and type(f.get('line')) is int and 1<=f['line']<=10000]}
    for key,low,high in (('errno',0,4095),('exit_status',-255,255)):
        number=value.get(key)
        if type(number) is int and low<=number<=high:result[key]=number
    code=value.get('luna_error_code')
    if (result['exception_type'] == 'CalledProcessError' and result.get('exit_status') == 1
            and value.get('activity_create') in ('negative-reply', 'access-denied', 'no-reply', 'accepted')):
        result['activity_create'] = value['activity_create']
    if result['exception_type']=='InstallReplyRejected' and type(code) is int and -(2**31)<=code<2**31:
        result['luna_error_code']=code
    if 'home_conflict_paths' in value:
        from installation import home_conflict_details
        result.update(home_conflict_details(value['home_conflict_paths']))
    return result


def entrypoint():
    try: main()
    except Exception as exc:
        reply={'returnValue':False,'instruction':'Stop; retain state and inspect. Do not repeat installation.'}
        detail=install_failure(exc)
        if detail is not None:reply['root_install_failure']=detail
        elif sys.argv[1:2] == ['enable']:
            try:
                reply['root_enable_failure'] = enable_failure(exc)
            except Exception:
                pass  # Missing runtime support must not replace the original exit.
        elif getattr(exc, 'root_restore_failure', None):
            reply['root_restore_failure'] = exc.root_restore_failure
        else:reply['error']=str(exc)
        print(json.dumps(reply),flush=True)
        sys.exit(1)


if __name__ == '__main__':
    entrypoint()
