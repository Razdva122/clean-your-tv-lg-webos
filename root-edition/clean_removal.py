"""Removal adapters for the existing product coordinator; retained code is data.

Removal runs under Ownership.removal. Package terminal authority remains in
observed_install; this module never infers an old install outcome from absence.
"""
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import subprocess
import sys

from updater.store import Store
from updater.package import safe_bytes
from installation import _optional_record, component_locks as locks, terminal_removal

STOCK_HOME = 'com.webos.app.home'

# Populated by the fresh build only. Never extend the removal targets.
PREVIOUS_COMPONENTS = {}
APPS = ('com.cleanyourtv.root.preview', 'com.cleanyourtv.root.updater',
        'com.cleanyourtv.system.updater', 'com.cleanyourtv.updater',
        'com.local.nativehome', 'com.gathin.tvhome', 'com.cleanyourtv.screensaver',
        'com.cleanyourtv.root.ribbon.popup', 'com.gathin.tvhome.ribbon')
if APPS[0] == 'click.cytv.root.home':
    APPS += ('click.cytv.root.overlay',)
# Presence (including dangling links) requires the original routing backend.
ROUTING_EVIDENCE=('profile-trial.json','persistent-intent.json','persistent-binding.json','boot-continuation.json',
                  'profile-candidate.stage','home-backend.json','c1-gate','c1-keyfilter')

PRE_ACTIVATION=('prepared','install-submitting','install-accepted','install-observed','payload-verified','personalization-complete')+tuple(
    'provision-'+step+'-'+phase for step in ('apply','resume_pending','refresh','finalize') for phase in ('starting','complete'))


def unprepared_native_payload(root, original, uid):
    """Validate nonexecuted payload data left before backend preparation.

    This is only an inventory check. Its caller must independently prove no
    routing effects, package registration or live original worker remains.
    """
    import deploy
    root=Path(root)
    store=Store(root,uid=uid)
    os.close(store._directory())
    def read(name):
        path=root/name
        os.close(store._walk(str(path.parent)))
        return safe_bytes(path,uid=uid,limit=32*1024*1024)
    manifest=json.loads(read('bundle.json'))
    release=json.loads(read('release.json'))
    if json.loads(read('deploy.json'))!={'version':1,'app':deploy.APP,'stage':'cancellation-admitted'}:
        raise ValueError('unprepared_native_fence_changed')
    package=manifest.get('package')
    if (not isinstance(package,str) or not re.fullmatch(re.escape(deploy.APP)+r'_\d{1,4}\.\d{1,4}\.\d{1,4}_all\.ipk',package)
            or original!={'version':1,'app':deploy.APP,'stage':'prepared','package':package}
            or release.get('application_id')!=deploy.APP or release.get('home_backend')!='c1-native-gate'
            or release.get('experimental') is not True or release.get('routing')!='compositor-keyfilter-v1'):
        raise ValueError('unprepared_native_payload_unverified')
    retained=set(deploy.SUPPORT_FILES)|{'runtime/'+n for n in deploy.RUNTIME_FILES}
    retained|={'release.json'}|{'runtime/'+n for n in ('c1_gate.py','c1_keyfilter.py','c1-keyfilter-guard',
        'c1-home-filter.js','embedded_home.py','embedded-home.qml','embedded-home.js')}
    files=manifest.get('files')
    if isinstance(files, dict) and 'runtime/c1-ribbon-filter.js' in files:
        retained.add('runtime/c1-ribbon-filter.js')
    # Deploy never copies these build/recovery-only members into private state.
    manifest_only={package,'SHA256SUMS','runtime/c1-home-gate',deploy.BETA_MIGRATION_SCRIPT}
    if (not isinstance(files,dict) or not retained|{package,'SHA256SUMS'}<=set(files)
            or set(files)-retained-manifest_only):
        raise ValueError('unprepared_native_inventory_unverified')
    for name in retained:
        if hashlib.sha256(read(name)).hexdigest()!=files[name]:
            raise ValueError('unprepared_native_bytes_changed')
    expected=retained|{'bundle.json','deploy.json','provision.lock'}
    directories={str(parent) for name in retained for parent in Path(name).parents if str(parent)!='.'}
    def inspect(directory):
        for path in directory.iterdir():
            info=path.lstat();name=str(path.relative_to(root))
            if stat.S_ISDIR(info.st_mode) and name in directories:
                os.close(store._walk(str(path)));inspect(path)
            elif name not in expected or not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
                raise ValueError('unprepared_native_inventory_unverified')
            else:read(name)
    inspect(root)


# Diagnostic context only; never used for recovery admission or progress.
@contextmanager
def cleanup_step(name):
    try:
        yield
    except Exception as error:
        error.cleanup_step=name
        raise


def boot_format(value):
    if not isinstance(value,str):return None
    match=re.fullmatch(r'([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})(:session-[a-f0-9]{32})?',value)
    if not match or match[1]=='00000000-0000-0000-0000-000000000000':return None
    return 'session' if match[2] else 'kernel'


def verified_restart(record):
    baseline=record.get('cleanup_boot_id');verified=record.get('cleanup_verified_boot_id')
    return bool(boot_format(baseline) and boot_format(baseline)==boot_format(verified) and baseline!=verified)



def activities(device):
    """Read the complete activity inventory on both retail API generations."""
    payload={'details':True,'subscribers':True,'current':False,'internal':False}
    try:
        reply=device.rpc('com.palm.activitymanager/list',payload)
    except (RuntimeError,TimeoutError) as error:
        if getattr(error,'luna',{}).get('reason') not in ('timeout','service-missing','method-missing','negative-reply'):
            raise
        reply=device.rpc('com.palm.activitymanager/getActivityInfo',payload)
    rows=reply.get('activities') if isinstance(reply,dict) else None
    if (not isinstance(reply,dict) or reply.get('returnValue') is not True or not isinstance(rows,list)
            or any(not isinstance(row,dict) or ('callback' in row and not isinstance(row['callback'],dict)) for row in rows)):
        raise ValueError('Activity inventory could not be verified')
    return rows


@contextmanager
def restore_check(name):
    try:
        yield
    except Exception as error:
        if not getattr(error, 'restore_check', None):
            error.restore_check = name
        raise


def runtime_restore(payload, uid=0, *, activation_token=None, routing_only=False, missing_preview=None):
    """Called in an isolated interpreter with only the current verified bundle.

    Native restore reads its original inverse/inode journal; the executable is
    selected from the current bundle, never a retained file or volatile copy.
    """
    import sys
    import deploy
    if routing_only and activation_token is None:
        raise ValueError('retained_compositor_activation_required')
    payload=Path(payload)
    with restore_check('root-bundle-unverified'):
        manifest=deploy.verify_bundle(payload,allow_experimental=True)
    sys.path.insert(0,str(payload/'runtime'))
    with restore_check('backend-unverified'):
        import cli
        backend=cli.gate_backend()
        compositor = False
        if backend is not None:
            selected=backend.selection(backend.STATE,uid)
            name='c1-home-gate'
            if selected.get('routing')=='compositor-keyfilter-v1':
                import c1_keyfilter
                backend=c1_keyfilter;name='c1-keyfilter-guard'
                compositor = True
            path=payload/'runtime'/name
            raw=deploy.checked_file(payload,'runtime/'+name)
            if hashlib.sha256(raw).hexdigest()!=manifest['files'].get('runtime/'+name):
                raise ValueError('current_native_recovery_unverified')
            fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
            try:
                info=os.fstat(fd)
                if info.st_uid!=uid or info.st_nlink!=1 or not stat.S_ISREG(info.st_mode):raise ValueError('unsafe_current_native_recovery')
                os.fchmod(fd,0o700)
            finally:os.close(fd)
            backend.binary=lambda root,uid:path
        selection_raw=safe_bytes(backend.STATE/'home-backend.json',uid=uid) if backend is not None else None
    if activation_token is not None:
        if not compositor or not re.fullmatch('[a-f0-9]{32}', activation_token):
            raise ValueError('retained_compositor_activation_required')
        from update_guard import control
        with ExitStack() as locks:
            with restore_check('routing-lock-unavailable'):
                locks.enter_context(control(backend.STATE, uid))
                locks.enter_context(backend.operation(backend.STATE, uid))
            with restore_check('retained-attempt-unverified'):
                if safe_bytes(backend.STATE/'home-backend.json', uid=uid) != selection_raw:
                    raise ValueError('native_recovery_selection_changed')
            with restore_check('native-status-unverified'):
                current = backend.native(['--status'], backend.STATE, uid)
            with restore_check('retained-attempt-unverified'):
                if (current['token'] != activation_token or routing_only
                        and (not backend.stopped_stock(backend.validate_native(current)) or current['reason'] != 'input_expired')):
                    raise ValueError('native_recovery_attempt_changed')
            if routing_only:
                with restore_check('filter-ownership-unverified'):
                    entry = backend.filter_entry(backend.STATE)
                    directory = backend.private_directory(backend.STATE, uid)
                    ownership = json.loads(backend.secure(directory/'ownership.json', uid, 4096))
                    if ownership != {'schema':1, 'entry':entry, 'token':activation_token}:
                        raise ValueError('native_recovery_filter_unverified')
                with restore_check('filter-chain-unverified'):
                    chain = backend.read_chain()
                    if chain.count(entry) != 1:
                        raise ValueError('native_recovery_filter_unverified')
                    stock = backend.stock_chain(backend.reconcile(chain, backend.STATE, False))
                with restore_check('stock-destination-unverified'):
                    admission = selected.get('admission') if selected.get('schema') == 3 else None
                    backend.require_stock_home_destination(recovery_admission=admission, chain=stock, uid=uid)
                restored = backend.restore_locked(backend.STATE, uid, routing_only=True)
            else:
                restored = backend.restore_locked(backend.STATE, uid, explicit_restore=True)
    elif missing_preview is not None:
        if not compositor or selected.get('schema') != 4:
            raise ValueError('unexpected_preview_backend')
        restored = backend.restore_for_removal(backend.STATE, uid, missing_preview=missing_preview)
    else:
        restored = backend.restore_for_removal(backend.STATE, uid) if compositor else cli.main('restore')
    domain_state = Path('/var/lib/clean-your-tv-root')
    if (activation_token is None and restored in ('restored', 'absent')
            and os.path.lexists(domain_state/'domain-blocking.hosts')):
        cli.domain_blocking('off', domain_state, required=True)
    result={'returnValue':True,'result':restored}
    if selection_raw is not None and result['result']=='restored':
        if safe_bytes(backend.STATE/'home-backend.json',uid=uid)!=selection_raw:
            raise ValueError('native_recovery_selection_changed')
        result['native_restored_sha256']=hashlib.sha256(selection_raw).hexdigest()
    return result


def restored_native_schema(record, backup):
    """Bind current authenticated native restoration to its preserved inverse."""
    digest=record.get('native_restored_sha256')
    raw=backup.get('home-backend.json') if isinstance(backup,dict) else None
    if (not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest)
            or not isinstance(raw,str) or hashlib.sha256(raw.encode()).hexdigest()!=digest):return None
    try:selection=json.loads(raw)
    except ValueError:return None
    if (not isinstance(selection,dict) or type(selection.get('schema')) is not int
            or selection['schema'] not in (1,2,3,4,5) or selection.get('backend')!='c1-native-gate'
            or selection.get('experimental') is not True):return None
    allowed={'home-backend.json'}|({'c1-gate/active'} if selection['schema']==1 else
        {'c1-keyfilter/ownership.json','c1-keyfilter/pending.json'})
    if any(name.split('/')[0] in ROUTING_EVIDENCE and name not in allowed for name in backup):return None
    return selection['schema']


def compositor_stock(payload, *, retire_orphan=False):
    """Fresh stock observation from current verified support, never old code."""
    import sys
    import deploy
    payload=Path(payload)
    deploy.verify_bundle(payload,allow_experimental=True)
    release=json.loads(deploy.checked_file(payload,'release.json'))
    if release.get('routing')!='compositor-keyfilter-v1':
        raise ValueError('current_compositor_support_required')
    sys.path.insert(0,str(payload/'runtime'))
    import c1_keyfilter
    observed=c1_keyfilter.probe(removed_apps=APPS,retire_orphan=retire_orphan)
    return {'mode':'stock-compositor','target':{k:observed['target'][k] for k in ('dev','ino','size')},
            'target_sha256':observed['target_sha256']}


def compositor_stock_report(payload, *, retire_orphan=False):
    return _cleanup_child_report(compositor_stock, payload, **({'retire_orphan': True} if retire_orphan else {}))


def runtime_restore_report(payload, uid=0, *, missing_preview=None):
    options = {} if missing_preview is None else {'missing_preview': missing_preview}
    report = _cleanup_child_report(runtime_restore, payload, uid, **options)
    return report['result'] if report['returnValue'] else report


def activation_restore_entry(args):
    """Run the verified restore stage without entering the removal coordinator."""
    import deploy
    from updater.bootstrap import verify_bundle

    if len(args) != 3 or args[1] not in ('--restore-activation', '--restore-activation-routing'):
        raise ValueError('retained_compositor_activation_required')
    try:
        with restore_check('support-start'):
            deploy.require_device()
        with restore_check('updater-bundle-unverified'):
            verify_bundle(Path(__file__).resolve().parent)
        with restore_check('backend-unverified'):
            return runtime_restore(args[0], activation_token=args[2], routing_only=args[1] == '--restore-activation-routing')
    except Exception as error:
        detail = {'restore_check': error.restore_check}
        native_reason = getattr(error, 'native_reason', None)
        destination_check = getattr(error, 'destination_check', None)
        if native_reason is not None or destination_check is not None:
            from transport import root_restore_failure_details
            detail = root_restore_failure_details({**detail, 'native_reason': native_reason,
                                                   'destination_check': destination_check})
        return {'returnValue': False, 'root_restore_failure': detail}


def _cleanup_child_report(action, *args, **kwargs):
    """One current child operation with bounded failure context."""
    try:
        return {'returnValue':True,'result':action(*args, **kwargs)}
    except Exception as error:
        import traceback
        traceback.print_exc()  # Existing private child stderr, never part of the export.
        from install_driver import failure_summary, cleanup_probe_details
        detail=failure_summary(error)
        detail['native_reason']=getattr(error,'native_reason',None)
        detail['close_result']=getattr(error,'close_result',None)
        detail['restore_check']=getattr(error,'restore_check',None)
        detail['surface_result']=getattr(error,'surface_result',None)
        detail['frames']=[{'file':Path(frame.filename).name,'line':frame.lineno}
            for frame in traceback.extract_tb(error.__traceback__)][-8:]
        return {'returnValue':False,'cleanup_probe':cleanup_probe_details(detail)}



MOUNTINFO = Path('/proc/self/mountinfo')


def require_unmounted_tree(path):
    """Reject nested mounts, including bind mounts on the same device."""
    if sys.platform != 'linux' and not MOUNTINFO.exists():
        return
    root = str(path)
    with MOUNTINFO.open(encoding='utf-8', errors='surrogateescape') as table:
        for line in table:
            fields = line.split()
            if len(fields) < 10 or ' - ' not in line:
                raise ValueError('private_mount_table_unverified')
            target = re.sub(r'\\([0-7]{3})', lambda match: chr(int(match[1], 8)), fields[4])
            if target == root or target.startswith(root + '/'):
                raise ValueError('private_mount_present')


def retire_tree(path, allowed, keep=(), uid=0, parent_uid=None, *, expected_identity=None):
    """Confined, pinned unlink of classified owned data; no following links.

    Validate the entire inventory before deleting the first member. Missing
    members support a retry after power loss. Changes to owned preferences do
    not need installation-continuation hashes. Only fixed component stores and
    authenticated component archives may pass allowed=None for the whole tree.
    """
    path=Path(path)
    if not os.path.lexists(path):return 0
    store=Store.__new__(Store);store.root=str(path);store.uid=uid
    with ExitStack() as stack:
        if parent_uid is None:
            root=store._directory()
        else:
            parent=Store.__new__(Store);parent.root=str(path.parent);parent.uid=parent_uid
            fd=parent._directory();stack.callback(os.close,fd)
            root=os.open(path.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            info=os.fstat(root)
            if info.st_uid!=uid or info.st_mode&0o022:
                os.close(root);raise ValueError('unsafe_private_member')
        stack.callback(os.close,root)
        root_info = os.fstat(root)
        if expected_identity is not None and (root_info.st_dev, root_info.st_ino) != expected_identity:
            raise ValueError('private_archive_changed')
        if allowed is None:
            require_unmounted_tree(path)
        plan=[]
        def scan(fd, prefix=''):
            for name in sorted(os.listdir(fd)):
                relative=prefix+name
                if not prefix and name in keep: continue
                if not prefix and allowed is not None and name not in allowed:
                    raise ValueError('unclassified_private_member')
                info=os.stat(name,dir_fd=fd,follow_symlinks=False)
                if allowed is None and info.st_dev != root_info.st_dev:
                    raise ValueError('private_mount_present')
                is_dir = stat.S_ISDIR(info.st_mode)
                if (allowed is not None or is_dir) and (
                        info.st_uid != uid or (not stat.S_ISLNK(info.st_mode) and info.st_mode & 0o022)):
                    raise ValueError('unsafe_private_member')
                if is_dir:
                    child=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                    stack.callback(os.close,child)
                    if (os.fstat(child).st_dev,os.fstat(child).st_ino)!=(info.st_dev,info.st_ino):
                        raise ValueError('private_member_changed')
                    scan(child,relative+'/');plan.append((fd,name,info,True))
                elif stat.S_ISLNK(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                    plan.append((fd,name,info,False))
                else: raise ValueError('unsafe_private_member')
        scan(root)
        if allowed is None:
            require_unmounted_tree(path)
        for fd,name,info,directory in plan:
            current=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if allowed is None and not directory:
                # A leaf is unlinked through its trusted parent. Its owner and
                # access bits do not grant authority over that directory entry.
                before = (info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode), info.st_nlink)
                after = (current.st_dev, current.st_ino, stat.S_IFMT(current.st_mode), current.st_nlink)
            else:
                before = (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink)
                after = (current.st_dev, current.st_ino, current.st_mode, current.st_uid, current.st_nlink)
            if after != before:
                raise ValueError('private_member_changed')
        for fd,name,info,directory in plan:
            current=os.stat(name,dir_fd=fd,follow_symlinks=False)
            if ((current.st_dev,current.st_ino)!=(info.st_dev,info.st_ino)
                    or allowed is None and stat.S_ISREG(current.st_mode) and current.st_nlink != 1):
                raise ValueError('private_member_changed')
            (os.rmdir if directory else os.unlink)(name,dir_fd=fd);os.fsync(fd)
        if set(os.listdir(root))-set(keep):raise ValueError('private_members_remain')
    return len(plan)


def home_readback_error(check, reason, message='route_readback_unverified'):
    error = ValueError(message)
    error.cleanup_readback = {'check': check, 'reason': reason}
    return error


def routes(device, record=None, *, retire_orphan=False):
    if record is not None and device.routing_untouched(record):
        return {'mode':'never-applied'}
    if record is not None and device.compositor_stock_eligible(record):
        if (retire_orphan and record.get('routes') is None
                and record.get('profileless_cleanup_eligible') is True
                and record.get('native_restored_sha256') is None):
            return device.compositor_stock(record, retire_orphan=True)
        proof = device.compositor_stock(record)
        if record.get('native_restored_sha256'):
            backup = device.ownership.store.read('routing-backup-'+record['operation'])
            if restored_native_schema(record, backup) == 4:
                admission = json.loads(backup['home-backend.json'])['admission']
                if (proof.get('target_sha256') != admission['target_sha256'] or
                        proof.get('target') != {k:admission['target'][k] for k in ('dev','ino','size')}):
                    raise ValueError('routing_evidence_changed')
                proof = dict(proof, embedded_qml=True)
        return proof
    missing_settings = False
    try:
        settings = device.rpc('com.webos.settingsservice/getSystemSettings',
                              {'category': 'general', 'keys': ['defaultApps']})
    except RuntimeError as error:
        if getattr(error, 'system_setting_not_found', False) is not True:
            raise
        missing_settings = True
        default_apps = {}
    else:
        values = settings.get('settings')
        default_apps = values.get('defaultApps') if isinstance(values, dict) else None
        if settings.get('returnValue') is not True or not isinstance(default_apps, dict):
            raise home_readback_error('home-settings', 'invalid-reply')
    home = default_apps.get('home')
    previous = (record or {}).get('routes')
    stock_proof = {'mode': 'stock-profiles'}
    # Home Chooser explicitly clears the SAM override when restoring LG Home.
    # A missing key, a malformed value or a different manager cannot use this proof.
    chooser = 'home' in default_apps and home in (None, '')
    if chooser or previous in ({'mode': 'chooser-stock'}, {'mode': 'chooser-profiles'}):
        if not chooser or (record or {}).get('profileless_cleanup_eligible') is not True:
            raise home_readback_error('home-settings', 'destination-unverified')
        chooser_proof = device.chooser_stock_proof(record)
        if not chooser_proof or previous not in (None, chooser_proof):
            raise home_readback_error('home-settings', 'destination-unverified')
    stock_profiles = previous == stock_proof or 'home' not in default_apps
    if chooser:
        stock_proof = chooser_proof
        stock_profiles = True
    elif stock_profiles:
        if previous not in (None, stock_proof) or ('home' in default_apps and home != STOCK_HOME):
            raise home_readback_error('home-settings', 'destination-unverified')
        if record is None or not device.stock_profiles_eligible(record):
            raise home_readback_error('home-settings', 'stock-proof-ineligible')
    elif not isinstance(home, str) or not home or home in APPS:
        raise home_readback_error('home-settings', 'destination-unverified')
    never=not stock_profiles and (record or {}).get('routing_never_applied') is True
    try:reply=device.rpc('com.webos.service.systemprofile/getProfiles',{'names':['defaultApps','idleApp'],'subscribe':False})
    except (OSError,RuntimeError,ValueError,KeyError,subprocess.SubprocessError) as error:
        if never:return {'mode':'never-applied','home':home}
        if (missing_settings and previous is None
                and getattr(error, 'systemprofile_missing', False) is True):
            return device.compositor_stock(record, capture_missing_settings=True)
        # Only the firmware's exact missing-service reply admits stock-only
        # verification. A timeout/ACL failure cannot select another backend.
        stock={'mode':'stock-settings','home':'com.webos.app.home'}
        if (getattr(error,'systemprofile_missing',False) is True and home==stock['home']
                and (record or {}).get('profileless_cleanup_eligible') is True
                and (record.get('routes') is None or record['routes']==stock)):
            return stock
        raise
    if reply.get('returnValue') is not True:
        if never:return {'mode':'never-applied','home':home}
        raise home_readback_error('home-profiles', 'invalid-reply')
    try:
        profiles = reply['profiles']
        result = [home, profiles['defaultApps']['categories']['home'], profiles['idleApp']['appId']]
    except (KeyError, TypeError):
        raise home_readback_error('home-profiles', 'invalid-reply') from None
    if stock_profiles:
        if result[1:] != [STOCK_HOME, STOCK_HOME]:
            raise home_readback_error('home-profiles', 'destination-unverified')
        return stock_proof
    if any(not isinstance(item,str) or not item or item in APPS for item in result):
        raise home_readback_error('home-profiles', 'destination-unverified', 'owned_route_remains')
    if never and isinstance((record or {}).get('routes'),dict):return {'mode':'never-applied','home':home}
    return result


def verify_removed_root_provision(snapshot):
    """Validate the retained receipt without recreating grants for a deleted app."""
    import provision
    if (not isinstance(snapshot,dict) or snapshot.get('version')!=1
            or snapshot.get('service')!=provision.NAME or snapshot.get('phase') not in (None,'restoring','rolled-back')
            or not isinstance(snapshot.get('files'),dict)
            or set(snapshot['files'])!={str(path) for path in provision.FILES.values()}):
        raise ValueError('Invalid provision snapshot')
    provision.snapshot_capabilities(snapshot)
    for name,entry in snapshot['files'].items():
        if (not isinstance(entry,dict) or not isinstance(entry.get('original'),str)
                or entry.get('original_sha256')!=hashlib.sha256(entry['original'].encode()).hexdigest()
                or not isinstance(entry.get('installed_sha256'),str) or not re.fullmatch('[0-9a-f]{64}',entry['installed_sha256'])
                or type(entry.get('mode')) is not int or not 0<=entry['mode']<=0o777 or entry['mode']&0o022
                or entry.get('uid')!=0 or type(entry.get('gid')) is not int or entry['gid']<0):
            raise ValueError('Invalid provision snapshot')
        try:Path(name).lstat()
        except FileNotFoundError:continue
        raise ValueError('registration_ownership_conflict')


def restore_registrations(state, app, base, uid=0, *, package_removed=False):
    """Restore an interrupted bootstrap's fixed original/installed snapshot."""
    from cancel_provision import write_registration
    state,base=Path(state),Path(base)
    store=Store(state,uid=uid)
    saved=_optional_record(store,'registration')
    paths={str(base/folder/(app+'.service'+suffix)) for folder,suffix in (
        ('services.d','.service'),('roles.d','.service.json'),
        ('client-permissions.d','.service.json'),('api-permissions.d','.api.json'))}
    if saved is None:
        # No snapshot means bootstrap never replaced registrations. Reject any
        # private runner reference; SDK-generated bytes stay with package remove.
        for name in paths:
            if os.path.lexists(name) and str(state).encode() in safe_bytes(name,uid=uid):
                raise ValueError('unowned_private_registration')
        return
    if not isinstance(saved,dict) or set(saved.get('files',{}))!=paths:
        raise ValueError('registration_ownership_conflict')
    plan=[]
    for name in sorted(paths):
        entry=saved['files'][name]
        if (not isinstance(entry,dict) or set(entry) not in ({'original','installed'},{'original','installed','mode','uid','gid'})
                or not all(isinstance(entry[k],str) for k in ('original','installed'))):
            raise ValueError('registration_ownership_conflict')
        path=Path(name)
        if package_removed:
            if 'mode' in entry and (any(type(entry[k]) is not int or entry[k]<0 for k in ('mode','uid','gid'))
                    or entry['uid']!=uid or entry['mode']>0o777 or entry['mode']&0o022):
                raise ValueError('registration_metadata_conflict')
            try:path.lstat()
            except FileNotFoundError:continue
            raise ValueError('registration_ownership_conflict')
        raw=safe_bytes(path,uid=uid);info=path.lstat()
        if raw not in (entry['original'].encode(),entry['installed'].encode()):
            raise ValueError('registration_ownership_conflict')
        metadata=dict(mode=stat.S_IMODE(info.st_mode),uid=info.st_uid,gid=info.st_gid)
        if 'mode' in entry:
            recorded={key:entry[key] for key in ('mode','uid','gid')}
            if (any(type(value) is not int or value<0 for value in recorded.values())
                    or recorded['uid']!=uid or recorded['mode']>0o777 or recorded['mode']&0o022
                    or recorded!=metadata):raise ValueError('registration_metadata_conflict')
            metadata=recorded
        # Legacy snapshots prove bytes only. Preserve CURRENT metadata without
        # claiming it was original; these dedicated app registrations are next
        # removed by their package, and final absence is mandatory.
        plan.append((path,dict(original=entry['original'],**metadata)))
    for path,entry in plan:write_registration(path,entry)
    for path,entry in plan:
        if safe_bytes(path,uid=uid)!=entry['original'].encode():raise ValueError('registration_restore_unverified')


def validate_restored_root_api(files,base,root_updater,uid=0):
    """Authenticate the final SDK API state in the two original owner snapshots."""
    from cleanup_system_updater import read
    api=base/'api-permissions.d/com.cleanyourtv.root.updater.service.api.json'
    raw=read(api)
    registration=Path(root_updater)/'registration.json';proof=files.get(str(registration))
    if not isinstance(proof,dict) or set(proof)!={'original','disabled','mode'} or not all(isinstance(proof[k],str) for k in ('original','disabled')):raise ValueError('Legacy lockdown file changed')
    if read(registration) not in (proof['original'].encode(),proof['disabled'].encode()):raise ValueError('Legacy lockdown file changed')
    original=json.loads(proof['original']);disabled=json.loads(proof['disabled'])
    paths={str(base/folder/('com.cleanyourtv.root.updater.service'+suffix)) for folder,suffix in (('services.d','.service'),('roles.d','.service.json'),('client-permissions.d','.service.json'),('api-permissions.d','.api.json'))}
    if not isinstance(original,dict) or set(original)!={'files'} or not isinstance(original['files'],dict) or set(original['files'])!=paths:raise ValueError('Legacy lockdown file changed')
    for entry in original['files'].values():
        if not isinstance(entry,dict) or set(entry) not in ({'original','installed'},{'original','installed','mode','uid','gid'}) or not all(isinstance(entry[k],str) for k in ('original','installed')):raise ValueError('Legacy lockdown file changed')
    entry=original['files'][str(api)]
    if entry['installed']!=files[str(api)]['original'] or raw!=entry['original'].encode():raise ValueError('Legacy lockdown file changed')
    if 'mode' in entry:
        info=api.lstat();metadata={key:entry[key] for key in ('mode','uid','gid')}
        if (any(type(v) is not int or v<0 for v in metadata.values()) or metadata['uid']!=uid
                or metadata['mode']>0o777 or metadata['mode']&0o022
                or metadata!={'mode':stat.S_IMODE(info.st_mode),'uid':info.st_uid,'gid':info.st_gid}):raise ValueError('Legacy lockdown file changed')
    # The only authenticated transition is the System lockdown's API substitution.
    entry['installed']=files[str(api)]['disabled']
    if original!=disabled:raise ValueError('Legacy lockdown file changed')



def validate_package_receipts(record):
    packages=record.get('packages')
    # Older receipts lack the companion. The caller still checks the current
    # catalogue and filesystem for every known app, including the companion.
    compatible = tuple(set(APPS[:size]) for size in range(6, len(APPS) + 1))
    # A completed pre-rename removal proves absence under its original
    # names only. Require the entire generation, including the retired updater.
    if (PREVIOUS_COMPONENTS and record.get('stage') == 'verified-clean'
            and record.get('state') == 'complete' and record.get('current') is True
            and record.get('result', {}).get('private_cleanup_verified') is True):
        compatible += (set(PREVIOUS_COMPONENTS) | {'com.cleanyourtv.updater'},)
    if record.get('root_layout') == 'popup':
        compatible = (set(APPS[:9]),)
    elif record.get('root_layout') == 'expanded':
        compatible = (set(APPS),)
    elif 'root_layout' in record:
        raise ValueError('incomplete_removal_receipts')
    if not isinstance(packages,dict) or set(packages) not in compatible:
        raise ValueError('incomplete_removal_receipts')
    for app,item in packages.items():
        if (not isinstance(item, dict) or item.get('state') != 'absent'
                or item.get('readback') != {'app': app, 'absent': True}
                or item['readback']['absent'] is not True):
            raise ValueError('package_absence_unverified')


def remove_packages(device, record, save, *, present=None, evidence=None, preview_state=None, resume=False):
    """Retry explicit removal against current presence, keeping old outcomes separate."""
    from observed_install import remove
    errors = []
    if present is None:
        present = device.apps()

    def observe_catalog(apps):
        if evidence is not None:
            if 'com.local.nativehome' in apps:
                evidence['packages'] = 'helper-present'
            elif any(app in apps for app in APPS):
                evidence['packages'] = 'present'

    observe_catalog(present)
    # A recorded request may still be taking effect. Only an explicit retry
    # may resubmit it or remove a package that reappeared after verification.
    if resume and not record['packages'].keys().isdisjoint(present):
        raise ValueError('package_removal_unconfirmed')
    checked = {}
    changed = False
    for app in APPS:
        if app == 'click.cytv.root.overlay' and record.get('root_layout') == 'popup':
            # Keep the nine original receipts, but always check the live
            # inventory. Never acquire a new target during a resumed cleanup.
            if app in present or app in record['packages']:
                raise ValueError('project_apps_remain')
            device.absent(app)
            continue
        receipt = {'state': 'absent', 'readback': {'app': app, 'absent': True}}
        preview = app == APPS[0] and preview_state is not None
        # The absent-preview recovery can only observe this app. Never send
        # dev/remove or sweep files if it reappears after the last catalogue.
        if app == APPS[0] and ('preview_absence_boot' in record or preview_state == 'absent'):
            if app in present:
                raise ValueError('preview_absence_changed')
            device.absent(app)
            checked[app] = receipt
            continue
        try:
            if app not in present and record['packages'].get(app) == receipt:
                try:
                    device.absent(app)
                except ValueError as error:
                    if error.args != ('package_remains',):
                        raise
                else:
                    continue
            if app in present or preview:
                if 'package-removal' in record.get('done', []):
                    record['done'].remove('package-removal')
                if not preview or record['packages'].get(app, {}).get('state') != 'terminal':
                    record['packages'][app] = {'state': 'removing'}
                save('package-removal')
                if preview:
                    device.require_idle_preview(record, preview_state)
            if app in present:
                changed = True
                if evidence is not None:
                    evidence.pop('packages', None)
                terminal = remove(app, timeout=150)
                if not terminal_removal(terminal, app):
                    raise ValueError('package_removal_unconfirmed')
                if preview:
                    # Preserve a bound terminal before touching residual slots.
                    # Never resubmit or sweep if the app is registered again.
                    record['packages'][app] = {'state':'terminal', 'terminal':terminal}
                    save('package-removal')
                    _, after = device.preview_checkpoint(record)
                    device.require_idle_preview(record, after)
                    if after == 'absent':
                        checked[app] = receipt
                        continue
            if getattr(type(device), 'sweep_package', None) is not None:
                device.sweep_package(app, record)
            device.absent(app)
            checked[app] = receipt
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            if preview:
                raise
            errors.append(error)

    # A single fresh catalogue confirms all requests submitted in this pass.
    if changed:
        try:
            present = device.apps()
            observe_catalog(present)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            if errors:
                raise errors[0]
            raise
    for app, receipt in checked.items():
        if app in present:
            errors.append(ValueError('package_still_registered'))
        elif record['packages'].get(app) != receipt:
            record['packages'][app] = receipt
            save('package-removal')
    if errors:
        raise errors[0]
    if evidence is not None:
        evidence['packages'] = 'absent'


def compact_audit(record, store):
    """Retain old outcomes/fences and digests, never private product payloads.

    Host original receipts remain immutable. Once TV private cleanup succeeds,
    old workers only need the same request ID/action/state/lease to be refused.
    Raw nested transaction errors/configuration must not survive under 'audit'.
    """
    import re
    def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    phases=set(PRE_ACTIVATION)|{'unknown','pending','prepared','installing-updater','installing-supervisor','reserved','blocked','root-deploy','root-updater','supervisor',
        'readback','complete','submitted','preparing','provisioning','installed-recovery-only','cancellation-admitted',
        'uninstalled-state-retained','remove-submitting','remove-observed','clean-removal-requested','recovery-required',
        'backed-up','installing','awaiting-launch','verifying','rolling-back','rolled-back','aborted','disabled'}
    from deploy import install_failure_details
    from install_driver import cleanup_probe_details, PREVIEW_CHECKS
    from updater.luna import CALLS, REASONS, summary

    def safe_failure(value):
        result={k:v for k,v in value.items() if (k=='exception_type' and v in ('CalledProcessError',
            'TimeoutExpired','ValueError','RuntimeError','OSError','PermissionError','FileNotFoundError',
            'TypeError','KeyError','TimeoutError','AttributeError','unknown'))
            or (k in ('exit_status','errno') and type(v) is int and -255<=v<=4095)}
        if type(value.get('stage')) is str and value['stage'] in phases:
            result['stage']=value['stage']
        if value.get('preview_check') in PREVIEW_CHECKS:
            result['preview_check']=value['preview_check']
        if value.get('package_rejected') is True:
            result['package_rejected']=True
        from installation import cleanup_readback_details, home_conflict_details
        result.update(cleanup_readback_details(value.get('cleanup_readback')))
        result.update(home_conflict_details(value.get('home_conflict_paths')))
        step=value.get('cleanup_step')
        if step in ('routing-inverse','runtime-restore','provision-rollback','startup-hook',
                    'legacy-lockdown','registration-restore','legacy-permissions','home-readback','boot-identity','private-inventory'):
            result['cleanup_step']=step
        # Existing validators assume frame file names are hashable. Ignore
        # malformed optional data without interrupting cleanup.
        for key, validator in (('root_driver', install_failure_details), ('cleanup_probe', cleanup_probe_details)):
            try:
                detail=validator(value.get(key))
            except (TypeError, ValueError):
                continue
            if detail:
                if key=='cleanup_probe' and step!='runtime-restore':
                    detail.pop('native_reason', None)
                    detail.pop('close_result', None)
                    detail.pop('restore_check', None)
                    detail.pop('surface_result', None)
                result[key]=detail
        luna=value.get('luna')
        if (type(luna) is dict and luna.get('call') in (*CALLS.values(),'other')
                and luna.get('reason') in REASONS):
            result['luna']=summary(luna)
        return result

    def safe(value):
        if not isinstance(value,dict):return None
        result={}
        for key,item in value.items():
            if key in ('operation','lease','id') and isinstance(item,str) and re.fullmatch('[a-f0-9]{32}',item):result[key]=item
            elif key in ('candidate_sha256','worker_sha256','profileDigest') and isinstance(item,str) and re.fullmatch('[a-f0-9]{64}',item):result[key]=item
            elif key=='action' and item in ('install','remove'):result[key]=item
            elif key in ('stage','phase') and isinstance(item,str):result[key]=item if item in phases else 'unknown'
            elif key=='state' and item in ('pending','complete','recovery_required','unknown'):result[key]=item
            elif key=='code' and item in ('verified','operation_pending','unknown_operation',
                    'installation_requires_recovery','operation_requires_recovery',
                    'clean_removal_requested','continuation_requires_recovery'):result[key]=item
            elif key in ('schema','version') and type(item) is int and 0<=item<=2:result[key]=item
            elif key in ('home_changed','terminal') and type(item) is bool:result[key]=item
            elif key in ('failure','last_failure') and isinstance(item,dict):
                result[key]=safe_failure(item)
        return result
    def safe_component(key, value):
        # Keep only completed No-root routing evidence, never the transaction payload.
        if isinstance(value, dict) and value.get('edition') == 'no-root':
            phase = value.get('phase')
            if (key == 'system-update' and phase in ('complete', 'rolled-back')
                    and value.get('homeResumePhase') == phase):
                return dict(phase=phase, edition='no-root', homeResumePhase=phase)
            if key == 'system-engine' and phase == 'complete':
                return dict(phase=phase, edition='no-root')
        # Keep the exact inert markers used by final stock-route readback.
        # A malformed journal must remain distinguishable from an absent one.
        if (isinstance(value, dict) and type(value.get('version')) is int
                and value == {'version': 1, 'app': APPS[0], 'stage': 'cancellation-admitted'}):
            return dict(value)
        # Final Chooser validation needs the exact No-root bootstrap identity.
        if (value == {'phase': 'complete', 'edition': 'no-root', 'hardware_validated': False}
                and value['hardware_validated'] is False):
            return dict(value)
        compact = safe(value)
        cancelled = {'phase': 'cancellation-admitted'}
        if (compact == cancelled and value != cancelled) or (compact is None and value is not None):
            return {'stage': 'unknown'}
        return compact

    if record.get('audit_compacted') is True:return
    original=record['original']
    hashes={key:digest(value) for key,value in original.items() if value is not None}
    for key in ('request','submission'):
        value=original.get(key)
        if value is not None:
            original[key]=safe(value)
            store.write(key+'-'+original['operation'],original[key])
    original['components']={key:safe_component(key, value) for key,value in original.get('components',{}).items()}
    if original.get('removal') is not None:original['removal']=safe(original['removal'])
    if 'fenced_components' in record:
        record['fenced_component_digests']={key:digest(value) for key,value in record['fenced_components'].items() if value is not None}
        record['fenced_components']={key:safe_component(key, value) for key,value in record['fenced_components'].items()}
    for app,item in record['packages'].items():
        if item.get('state')=='terminal':
            proof=item['terminal']
            if not terminal_removal(proof,app):raise ValueError('removal_terminal_unknown')
            event=proof['event'];details=event['details']
            bounded={'details':{'state':details['state']}}
            if 'id' in event:bounded['id']=event['id']
            if 'packageId' in details:bounded['details']['packageId']=details['packageId']
            if type(event.get('returnValue')) is bool:bounded['returnValue']=event['returnValue']
            item['terminal_sha256']=digest(proof);item['terminal']={'completed':True,'event':bounded}
    record['original_digests']=hashes;record['audit_compacted']=True
    # Prior generations can also contain raw worker errors or stale inventories.
    # Their compact request/lease bindings continue to reject delayed workers.
    for path in Path(store.root).iterdir():
        if re.fullmatch(r'(?:request|submission|removal)-[a-f0-9]{32}\.json',path.name):
            value=store.read(path.name)
            if isinstance(value,dict):store.write(path.name,safe(value))


if __name__ == '__main__':
    reply = activation_restore_entry(sys.argv[1:])
    print(json.dumps(reply), flush=True)
    sys.exit(0 if reply['returnValue'] is True else 1)
