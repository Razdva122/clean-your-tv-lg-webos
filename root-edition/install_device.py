"""Bounded local webOS adapter for the shared product coordinator.

This module executes bundled code only. Retained code is hashed as data before
using its receipts; no module is imported from a retained installation.
"""
import hashlib
import json
import os
import platform
import re
import stat
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep

from installation import TV_INSTALLER, classify, device_snapshot, read_journal, _optional_record
from updater.package import safe_bytes, inspect_package, verify_payload, members
from updater.store import Store

ROOT=Path('/var/lib/clean-your-tv-root')
UPDATER=Path('/var/lib/clean-your-tv-root-updater')
SUPERVISOR=Path('/var/lib/clean-your-tv-system-updater')
INSTALLED=Path('/media/developer/apps')
APP='com.cleanyourtv.root.preview'
BUS=Path('/var/luna-service2-dev')
INIT=Path('/var/lib/webosbrew/init.d')
TEMP=Path('/tmp')
PRIVATE_TEMP=Path('/var/lib/clean-your-tv-root-staging')
SUPPORT_STAGE=re.compile(r'cytv-(?:product|coordinator|system-updater|c1-root|root-tail)-[a-f0-9]{32}')


class InstallerRuntimeMismatch(ValueError):
    """A self-consistent old installation is not the selected installer runtime."""
    reason_code='installer-runtime-mismatch'

    def __init__(self):
        super().__init__('Installed Root runtime differs from this installer; use verified removal and fresh setup')


# Keep in sync with cytv/root_clean_tail.py. The TV coordinator is packaged separately.
# Node 0.12 rejects the "-" entry point. Drain the verified bytes before
# executing them. A fixed first argument preserves the script's selectors and
# prevents modern Node from treating "inspect" as its debugger command.
CLEAN_TAIL_STDIN = """
var chunks = [];
process.stdin.on('data', function (chunk) { chunks.push(chunk); });
process.stdin.on('end', function () {
    eval(Buffer.concat(chunks).toString('utf8'));
});
"""


def checked_store(path, uid=0):
    # Read-only inspection must never provision a state directory.
    store=Store.__new__(Store);store.root=str(path);store.uid=uid
    return store


def support_stage_path(path, kind=None):
    path=Path(path)
    return (path.parent in (TEMP,PRIVATE_TEMP) and SUPPORT_STAGE.fullmatch(path.name) is not None
            and (kind is None or re.fullmatch('cytv-'+re.escape(kind)+'-[a-f0-9]{32}',path.name) is not None))


def volatile_purge_required():
    """Only a genuine root-owned nonsticky ramfs can disappear on a cold boot."""
    import stat
    info = TEMP.lstat()
    if info.st_uid != 0 or info.st_mode != (stat.S_IFDIR | 0o777):
        return False
    output = subprocess.check_output(['stat', '-f', '-c', '%t', str(TEMP)],
                                     env={'PATH':'/usr/bin:/bin', 'LC_ALL':'C'}, timeout=5)
    return output.strip().lower() == b'858458f6'


def volatile_restart():
    return dict(stage='restart-required', reason='restart-required', current=False,
                result=dict(removed=False, verified_clean=False, restart_required=True,
                            restart_triggers=['volatile-cleanup-pending']))


def support_stages(uid=0):
    stages=[path for path in TEMP.iterdir() if SUPPORT_STAGE.fullmatch(path.name)]
    if os.path.lexists(PRIVATE_TEMP):
        directory=checked_store(PRIVATE_TEMP,uid)._directory()
        try:
            info=os.fstat(directory)
            if info.st_uid!=uid or info.st_mode & 0o777 != 0o700:
                raise ValueError('unsafe_private_support_directory')
            for name in os.listdir(directory):
                # Observe Homebrew snapshots for worker/cleanup checks. The desktop
                # retirement API continues to accept only its own staging kinds.
                if not (SUPPORT_STAGE.fullmatch(name) or re.fullmatch(r'cytv-homebrew-[a-f0-9]{32}',name)):
                    raise ValueError('unclassified_private_support')
                path=PRIVATE_TEMP/name
                os.close(checked_store(path,uid)._directory())
                stages.append(path)
        finally:os.close(directory)
    return stages


def sha(raw): return hashlib.sha256(raw).hexdigest()


def chooser_requires_restart():
    # Limit the workaround to the factory hub verified on W21U 03.53.45.
    hub = safe_bytes('/usr/sbin/ls-hubd', uid=0, require_complete=True)
    return sha(hub) == '943d1c6c55aa723d00f288b019fd7424765f24a1e1a3f727937743da25bbb987'


def single_tile_installed():
    from package_identity import SINGLE_TILE_ORIGINAL
    return os.path.lexists(ROOT / SINGLE_TILE_ORIGINAL)


def component_journal_snapshot():
    """Capture the canonical writer inventory using this adapter's fixed roots."""
    from installation import JOURNALS
    roots=((JOURNALS['deploy'][0].parent,ROOT),
           (JOURNALS['root-bootstrap'][0].parent,UPDATER),
           (JOURNALS['system-bootstrap'][0].parent,SUPERVISOR))
    result={}
    for name,(path,_,_) in JOURNALS.items():
        matches=[target/path.relative_to(source) for source,target in roots if path.is_relative_to(source)]
        if len(matches)!=1:raise ValueError('unknown_component_journal_root')
        result[name]=read_journal(matches[0])
    return result


def supervisor_staging_hashes(state,uid):
    """Classify self-update IPKs as owned DATA before retiring their private cache."""
    from package_identity import _package, SYSTEM
    from updater.package import archive
    root=Path(state)/'engine-state'
    if not os.path.lexists(root):return set()
    store=checked_store(root,uid);descriptors=[]
    for name,keys in (('supervisor-generation',('package',)),('supervisor-migration',('candidate','prior'))):
        record=_optional_record(store,name)
        if record is None:continue
        if not isinstance(record,dict) or record.get('schema')!=1:raise ValueError('invalid_supervisor_staging_receipt')
        for key in keys:
            value=record.get(key)
            if not isinstance(value,dict):raise ValueError('invalid_supervisor_staging_receipt')
            descriptors.append(dict(value,local=True))
    hashes=set()
    # Successful installers may retain their public staging directory when
    # unlink fails. Later migrations replace the latest receipts but retain
    # these private own-IPKs, so classify the whole dedicated cache before
    # retiring any of it. Filenames alone never authorize an external unlink.
    cache=root/'cache'
    if os.path.lexists(cache):
        os.close(checked_store(cache,uid)._directory())
        entries=list(cache.iterdir())
        if len(entries)>4096:raise ValueError('supervisor_cache_inventory_too_large')
        for path in entries:
            if not re.fullmatch('[a-f0-9]{64}\\.ipk',path.name):continue
            raw=safe_bytes(path,limit=32*1024*1024,uid=uid)
            digest=path.stem
            if sha(raw)!=digest:raise ValueError('supervisor_cache_digest_mismatch')
            files=archive(members(raw)['data.tar.gz'])
            info=json.loads(files.get('usr/palm/applications/'+SYSTEM+'/appinfo.json',b'{}'))
            descriptor={'version':info.get('version'),'sha256':digest,'size':len(raw),'local':True}
            _package(SYSTEM,path,descriptor,uid)
            hashes.add(digest)
    for descriptor in descriptors:
        digest=descriptor.get('sha256')
        if not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('invalid_supervisor_staging_receipt')
        cached=root/'cache'/(digest+'.ipk')
        if not os.path.lexists(cached):cached=Path(state)/'cache'/(digest+'.ipk')
        # A plan may precede cache creation. Missing bytes grant no authority
        # over an external staging directory, which still fails classification.
        if not os.path.lexists(cached):continue
        _package(SYSTEM,cached,descriptor,uid)
        hashes.add(digest)
    return hashes


def verify_package_modes(raw, installed):
    # Archive modes describe deterministic desired package metadata only. SDK
    # ordinary rwx drift cannot authenticate installed bytes or privileged exec.
    import io
    import tarfile
    with tarfile.open(fileobj=io.BytesIO(members(raw)['data.tar.gz']),mode='r:gz') as tar:
        for member in tar:
            if member.isfile() and member.mode not in (0o644,0o755):
                raise ValueError('unsafe_archive_executable_mode')


def current_root(root=ROOT, updater=UPDATER, installed=INSTALLED, uid=0):
    """Verify current trusted descriptors and mutable profile separately."""
    from updater.device import Device
    from updater.profile import validate
    from updater.store import encode
    store=checked_store(updater,uid)
    device=Device(store,code=updater/'code',root_state=root,installed=installed)
    device.integrity()
    descriptor=store.read('current')
    device.descriptor(descriptor)
    raw=safe_bytes(device.cached(descriptor),uid=uid)
    verify_payload(installed,inspect_package(raw,descriptor),uid=uid)
    verify_package_modes(raw,installed)
    from updater.package import root_companions, installed_companion
    for app_id, companion in root_companions(raw, descriptor).items():
        if companion and not installed_companion(installed, companion, uid, app_id):
            raise ValueError('Installed companion does not match its package: ' + app_id)
    tx=store.read('transaction')
    if tx is not None:
        if tx.get('phase') not in ('complete','rolled-back','aborted') or tx.get('homeResumePhase')!=tx.get('phase'):
            raise ValueError('root_update_requires_recovery')
        profile=validate(store.read(tx['profile']))
        if sha(encode(profile))!=tx['profileDigest']: raise ValueError('profile_integrity_mismatch')
    return descriptor


def current_updater(updater=UPDATER, installed=INSTALLED, uid=0, hashes=None):
    if hashes is None:
        from package_identity import inventory, ROOT as ROOT_OWNER, UPDATER as UPDATER_OWNER, SYSTEM as SYSTEM_OWNER
        hashes=inventory(UPDATER_OWNER,states={ROOT_OWNER:updater.parent/'clean-your-tv-root',UPDATER_OWNER:updater,SYSTEM_OWNER:updater.parent/'clean-your-tv-system-updater'},uid=uid)
    if not isinstance(hashes,dict) or not hashes:raise ValueError('updater_package_inventory_requires_migration')
    prefixes=('usr/palm/applications/com.cleanyourtv.root.updater/',
              'usr/palm/services/com.cleanyourtv.root.updater.service/')
    for name,digest in hashes.items():
        if not (name.startswith(prefixes) or name=='usr/palm/packages/com.cleanyourtv.root.updater/packageinfo.json'):
            raise ValueError('foreign_updater_package_file')
        from package_data import read_verified
        read_verified(installed/name,sha256=digest,limit=32*1024*1024,installed=installed,uid=uid)
    return True


def _has_inventory(files):
    raw=files.get('usr/palm/applications/'+APP+'/apps.js',b'')
    try:
        value=json.loads(raw.decode().split('=',1)[1].strip().rstrip(';'))
        return isinstance(value,dict) and isinstance(value.get('apps'),list) and bool(value['apps'])
    except (ValueError,IndexError,UnicodeError): return False


def _capture_migrated_baseline(bundle):
    """Make rollback match the exact explicitly migrated installed bytes."""
    import io
    import tarfile
    import root_package
    manifest=json.loads(safe_bytes(bundle/'bundle.json'))
    path=bundle/manifest['package'];raw=safe_bytes(path)
    parts=root_package.read_ar(raw);files=root_package.data_files(raw)
    receipt=json.loads(safe_bytes(ROOT/'personalization.json',uid=0))
    for name,digest in receipt['files'].items():
        root_package.safe_name(name)
        target='usr/palm/applications/'+APP+'/'+name
        from package_data import read_verified
        data=read_verified(INSTALLED/target,sha256=digest,limit=32*1024*1024,installed=INSTALLED)
        if sha(data)!=digest: raise ValueError('personalization_changed')
        files[target]=data
    with tarfile.open(fileobj=io.BytesIO(parts['data.tar.gz']),mode='r:gz') as tar:
        executable={m.name for m in tar if m.isfile() and m.mode&0o111}
    parts['data.tar.gz']=root_package.tgz(files,executable=executable,directories=False)
    raw=root_package.ar(parts);path.write_bytes(raw)
    release=json.loads(safe_bytes(bundle/'release.json'))
    release['files']={n:sha(b) for n,b in files.items()}
    (bundle/'release.json').write_text(json.dumps(release))
    (bundle/'SHA256SUMS').write_text(sha(raw)+'  '+manifest['package']+'\n')
    manifest['files']={name:sha(safe_bytes(bundle/name)) for name in manifest['files']}
    (bundle/'bundle.json').write_text(json.dumps(manifest))


def require_product_abi():
    """Product support is independent of the selected Python interpreter."""
    if sys.platform != 'linux' or platform.machine() not in ('armv7l','armv8l','aarch64'):
        raise RuntimeError('unsupported_product_abi')
    executable=Path('/bin/sh').resolve(strict=True)
    header=safe_bytes(executable,uid=0)[:40]
    if (len(header)!=40 or header[:6]!=b'\x7fELF\x01\x01' or
            int.from_bytes(header[18:20],'little')!=40 or header[37]&4 or header[39]!=5):
        raise RuntimeError('unsupported_product_abi')


PROC=Path('/proc')
# Home Chooser mode (#997): read-only observation of the Homebrew Home Chooser.
HOME_CHOOSER_APP='/media/developer/apps/usr/palm/applications/org.webosbrew.homechooser'
HOME_CHOOSER_CHOICE='/var/lib/webosbrew/homechooser/home'
HOME_CHOOSER_GATE=b'/usr/bin/com.webos.app.home'


class LocalDevice:
    def __init__(self):
        self.payload=None

    def preflight(self, payload, options, product=True, *, compositor=False):
        import deploy
        from updater.bootstrap import verify_bundle
        deploy.require_device();deploy.require_node()
        if product:
            require_product_abi()
            from provision import require_home_interfaces
            require_home_interfaces()
        self.payload=Path(payload)
        deploy.verify_bundle(self.payload/'root',allow_experimental=not product)
        release = json.loads(safe_bytes(self.payload/'root/release.json'))
        if compositor:
            deploy.require_compositor_bundle(release)
        verify_bundle(self.payload/'root-updater')
        if (product or compositor) and APP == 'click.cytv.root.home':
            self.require_no_root_overlay_absent(self.apps())
        self.single_tile = release.get('product_generation') == 2
        if options['prepare_supervisor']:
            supervisor = self.system_setup().verify_bundle(self.payload/'supervisor')
            if (supervisor.get('product_schema', 1) == 2) != self.single_tile:
                raise ValueError('Root and supervisor belong to different product generations')
        if product and self.single_tile:
            if not options['prepare_supervisor'] or options['migrate']:
                raise ValueError('Single-tile Root requires a complete prepared product')
            apps = self.apps()
            if TV_INSTALLER not in apps or {'com.gathin.tvhome', 'com.local.nativehome',
                    'com.cleanyourtv.updater', 'com.cleanyourtv.root.updater'} & apps:
                raise ValueError('Single-tile setup requires its entry and a matching edition')
        from python_binding import launcher_bytes
        launcher_bytes(sys.executable)
        self.options=options

    def require_selected_runtime(self, payload):
        """Bind a no-submission handoff to current installer code, not old receipts."""
        import deploy
        selected=Path(payload)/'root'
        manifest=deploy.verify_bundle(selected)
        names=set(deploy.SUPPORT_FILES)|{name for name in manifest['files'] if name.startswith('runtime/')}
        try:
            if any(sha(safe_bytes(ROOT/name,uid=os.geteuid()))!=manifest['files'].get(name) for name in names):
                raise InstallerRuntimeMismatch()
        except (OSError,ValueError):
            raise InstallerRuntimeMismatch() from None

    def system_setup(self):
        import system_setup
        return system_setup

    def inspect(self):
        import deploy
        try:
            deploy.require_device();deploy.require_node();require_product_abi()
            if sys.version_info<(3,9): raise RuntimeError('unsupported_python')
        except (OSError,PermissionError,RuntimeError,ValueError):
            return classify(dict(supported=False,packages_match=False,receipts_match=False,pending=False,retained=False,complete=False,migration_supported=False))
        versions=None
        operation=getattr(self,'operation',None)
        values=device_snapshot(owned_operation=operation['id'] if operation else None)
        # device_snapshot intentionally refuses to bless lifecycle markers alone.
        # Complete descriptor/profile readback adds the missing package evidence.
        if single_tile_installed() and not any(values[k] for k in ('pending','retained')):
            try:
                result = self.readback()
                versions = {'root': result['root_version']}
                values.update(packages_match=True,receipts_match=True,complete=True)
            except (OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.SubprocessError):
                values['retained'] = True
        elif not any(values[k] for k in ('pending','retained')) and os.path.lexists(ROOT) and os.path.lexists(UPDATER):
            try:
                if os.path.lexists(SUPERVISOR): self.verify_supervisor()
                current_updater(UPDATER,INSTALLED,hashes=getattr(self,'supervisor_updater',None))
                descriptor=current_root(ROOT,UPDATER,INSTALLED)
                # Only display versions after exact current package/code readback.
                from package_identity import identity
                info=identity('com.cleanyourtv.root.updater',installed=INSTALLED)
                if info.get('id')!='com.cleanyourtv.root.updater':raise ValueError('updater_identity_mismatch')
                versions={'root':descriptor['version'],'root-updater':info['version']}
                if any(not isinstance(v,str) or not __import__('re').fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',v) for v in versions.values()):raise ValueError('invalid_installed_version')
                values.update(packages_match=True,receipts_match=True,complete=True)
            except (OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.SubprocessError):
                values['retained']=True;versions=None
        result=classify(values)
        if result['state']=='installed' and versions is not None:result['versions']=versions
        if result['state']=='installed' and single_tile_installed():result['tile_protocol']=1
        return result

    def verify_snapshot(self, payload, submission, *, inventories=None):
        """Authenticate retained bytes without admitting installation effects."""
        from install_driver import _verified_payload,root_review_binding
        options=submission.get('options')
        if not isinstance(options,dict) or set(options)!={'migrate','prepare_supervisor'} or any(type(v) is not bool for v in options.values()):raise ValueError('unknown_snapshot_options')
        payload=Path(payload)
        if inventories is None:inventories=_verified_payload(payload,options['prepare_supervisor'])
        if submission.get('action') not in ('install','remove'):raise ValueError('unknown_snapshot_action')
        if root_review_binding(payload,inventories)!=submission.get('root_binding'):raise ValueError('reviewed_root_code_changed')
        if sha(safe_bytes(payload/'root-updater/bundle.json',uid=os.geteuid()))!=submission.get('worker_sha256'):raise ValueError('worker_snapshot_changed')
        static=submission.get('root_static')
        expected=set(inventories['root']['files'])-{inventories['root']['package'],'release.json','SHA256SUMS'}
        if not isinstance(static,dict) or set(static)!=expected:raise ValueError('static_snapshot_required')
        for name,digest in static.items():
            if sha(safe_bytes(payload/'root'/name,uid=os.geteuid()))!=digest:raise ValueError('static_snapshot_changed')
        return options

    def verify_resume(self, payload, submission):
        options=self.verify_snapshot(payload,submission)
        self.homebrew_settings = submission.get('homebrew_settings')
        self.preflight(Path(payload),options,product=submission['action']=='install')
        return options

    def continuation_ready(self, record, submission, store):
        """Read-only final-stage proof; uncertain package submissions stay blocked."""
        if record.get('action')=='install':
            if record.get('stage') not in ('readback','complete'):return False
            if self.inspect()['state']!='installed':return False
            return self.readback().get('verified') is True
        if record.get('action')!='remove' or record.get('stage') not in ('removal-readback','removal-verified','complete'):return False
        from installation import terminal_removal
        journal=store.read('removal-'+record['lease'])
        if not isinstance(journal,dict) or journal.get('schema')!=1:return False
        initial=journal.get('initial_apps')
        if not isinstance(initial,list) or not isinstance(journal.get('removals'),dict):return False
        for app in ('com.cleanyourtv.root.updater','com.cleanyourtv.updater','com.local.nativehome','com.gathin.tvhome','com.cleanyourtv.system.updater'):
            receipt=journal['removals'].get(app)
            if not isinstance(receipt,dict):return False
            if app in initial:
                if receipt.get('state')!='terminal' or not terminal_removal(receipt.get('evidence'),app):return False
            elif receipt.get('state')!='absent-before-submission':return False
        if APP in initial:
            proof=self.root_journal()
            if not isinstance(proof,dict) or not terminal_removal(proof.get('evidence'),APP):return False
        self.verify_removed()
        if os.path.lexists(ROOT) and self.cleanup('root_archive','inspect').get('busy') is not False:return False
        return True

    def continuation_quiescent(self, snapshot):
        """No surviving original mutator may race the final readback."""
        prefixes=tuple(str(p).encode()+b'/' for p in (ROOT,UPDATER,SUPERVISOR,Path(snapshot)))
        mutators=(b'deploy.py',b'provision.py',b'install_driver.py',b'setup-updater.py',b'system_setup.py')
        for process in PROC.iterdir():
            if not process.name.isdigit() or int(process.name)==os.getpid():continue
            try:args=(process/'cmdline').read_bytes().split(b'\0')
            except FileNotFoundError:continue
            if any(arg.startswith(prefixes) and arg.rsplit(b'/',1)[-1] in mutators for arg in args):
                raise ValueError('live_original_worker')

    def resume_install(self, payload, options, stage, checkpoint):
        import deploy
        root=Path(payload)/'root'
        current=self.inspect()['state']
        if current=='fresh' and stage in ('reserved','root-deploy','blocked'):
            checkpoint('root-deploy');self.deploy(payload,options)
        elif current!='installed':
            journal=read_journal(ROOT/'deploy.json')
            if not isinstance(journal,dict):raise ValueError('root_submission_requires_recovery')
            phase=journal.get('stage')
            if phase!='installed-recovery-only':
                from installation import terminal_install
                allowed={'install-observed','payload-verified','personalization-complete'}|{'provision-'+step+'-'+state for step in ('apply','resume_pending','refresh','finalize') for state in ('starting','complete')}
                if phase not in allowed or not terminal_install(read_journal(ROOT/'install-terminal.json'),APP):raise ValueError('root_submission_requires_recovery')
                if options['migrate'] and read_journal(ROOT/'personalization.json') is None:raise ValueError('migration_snapshot_requires_recovery')
                self.validate_root_driver()
                if options['migrate']:_capture_migrated_baseline(root)
                release=json.loads(safe_bytes(root/'release.json'))
                deploy.verify_payload(release)
                deploy.install_screensaver(root, release)
                steps=['refresh','finalize']
                if read_journal(ROOT/'recovery-provision.json') is None:
                    steps.insert(0,'resume_pending' if read_journal(ROOT/'ls2-provision-snapshot.json') is not None else 'apply')
                for step in steps:
                    deploy.write_stage('provision-'+step+'-starting')
                    deploy.command([deploy.python_command(ROOT),str(ROOT/'provision.py'),step])
                    deploy.write_stage('provision-'+step+'-complete')
                deploy.write_stage('installed-recovery-only')
            if options['migrate']:_capture_migrated_baseline(root)
            deploy.verify_payload(json.loads(safe_bytes(root/'release.json')))
            verify_package_modes(safe_bytes(root/json.loads(safe_bytes(root/'bundle.json'))['package']),INSTALLED)
        if getattr(self, 'single_tile', False):
            if os.path.lexists(UPDATER):
                raise ValueError('Standalone Root Updater requires migration')
        elif not os.path.lexists(UPDATER):
            # Bootstrap always writes private state before submission. Also reject
            # foreign/externally retained package and bus artifacts before setup.
            app='com.cleanyourtv.root.updater'
            self.absent(app)
            paths=[Path('/var/lib/webosbrew/init.d/51-clean-your-tv-root-updater')]
            paths += [Path('/var/luna-service2-dev')/folder/(app+'.service'+suffix) for folder,suffix in (('services.d','.service'),('roles.d','.service.json'),('client-permissions.d','.service.json'),('api-permissions.d','.api.json'))]
            if any(os.path.lexists(p) for p in paths):raise ValueError('retained_updater_artifacts')
            checkpoint('root-updater');self.updater(payload,options)
        else:
            bootstrap=read_journal(UPDATER/'bootstrap.json')
            if not isinstance(bootstrap,dict):raise ValueError('updater_submission_requires_recovery')
            if bootstrap.get('phase')!='complete':
                from updater.bootstrap import resume
                checkpoint('root-updater');resume(Path(payload)/'root-updater')
        if options['prepare_supervisor']:
            if os.path.lexists(SUPERVISOR):
                bootstrap=read_journal(SUPERVISOR/'bootstrap.json')
                if not isinstance(bootstrap,dict):raise ValueError('supervisor_submission_requires_recovery')
                if bootstrap.get('phase')!='complete':
                    checkpoint('supervisor');self.system_setup().resume(Path(payload)/'supervisor')
                else:self.verify_supervisor()
            else:
                checkpoint('supervisor');self.supervisor(payload,options)
        checkpoint('readback')
        return self.readback()

    def validate_completion(self, action, lease_id):
        from installation import Ownership,pending_journals,STATE
        owner=Ownership.__new__(Ownership);owner.store=checked_store(STATE)
        lease=owner.status()
        if lease is None or lease['id']!=lease_id or lease['owner']!='product' or not lease['terminal']:return False
        pending_journals('product')
        if action=='install':
            if self.inspect()['state']!='installed':return False
        else:
            self.verify_removed()
            if os.path.lexists(ROOT) and self.cleanup('root_archive','inspect').get('busy') is not False:return False
        return owner.status()==lease

    def native_deploy(self, payload):
        # The parent owns the shared product mutex. Execute only this upload's
        # verified driver in isolation, without taking a second deployment lock.
        root=Path(payload)/'root'
        import uuid
        attempt=uuid.uuid4().hex
        program=('import sys,json;from pathlib import Path\n'
            'sys.path.insert(0,'+repr(str(root))+')\nimport deploy\n'
            'try:\n'
            ' bundle=Path('+repr(str(root))+')\n'
            ' release=json.loads(deploy.checked_file(bundle,"release.json"))\n'
            ' if release.get("routing")!="compositor-keyfilter-v1":raise ValueError("current_compositor_support_required")\n'
            ' admission=deploy.experimental_admission(release["routing"],owned_operation='+repr(self.operation['id'])+')\n'
            ' print(json.dumps(deploy.install(bundle,experimental_c1_gate=True,_experimental_admission=admission)))\n'
            'except Exception as error:\n'
            ' print(json.dumps({"returnValue":False,"root_install_failure":deploy.install_failure(error,attempt='+repr(attempt)+')}))\n'
            ' sys.exit(1)\n')
        try:
            result=subprocess.run([sys.executable,'-I','-B','-c',program],check=True,
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=1080,
                pass_fds=(self.ownership.fd,))
        except subprocess.CalledProcessError as error:
            # The synchronous native path has no detached worker.log. Carry only
            # this invocation's bounded child cause into the durable request.
            import deploy
            try:
                raw=error.stdout
                reply=json.loads(raw) if isinstance(raw,(str,bytes)) and len(raw)<=4096 else None
                detail=(deploy.install_failure_details(reply.get('root_install_failure'),attempt)
                        if isinstance(reply,dict) and reply.get('returnValue') is False else {})
                if detail:error.root_driver=detail
            except (ValueError,TypeError,UnicodeError):pass
            raise
        return json.loads(result.stdout)

    def deploy(self, payload, options):
        import deploy
        root=Path(payload)/'root'
        if not options['migrate']:
            import root_package
            manifest=json.loads(safe_bytes(root/'bundle.json'))
            files=root_package.data_files(safe_bytes(root/manifest['package']))
            # Host cytv provides its inventory; a generic offline Root has the
            # empty placeholder and must discover apps locally before deployment.
            prefix = 'usr/palm/applications/'+APP+'/'
            # Home Chooser supplies inventory in the launcher with its own permission.
            if (prefix+'chooser-catalog.js' not in files and
                    (b'window.TV_APPS = {apps:[],inputs:[]}' in files.get(prefix+'apps.js',b'')
                     or not _has_inventory(files))):
                result=subprocess.run(['/usr/bin/node','-e',"require(process.argv[1])().then(function(a){process.stdout.write(JSON.stringify(a));},function(){process.exit(1);});",str(Path(__file__).parent/'app-inventory.js')],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
                apps=json.loads(result.stdout)
                inventory={'apps':[{k:a[k] for k in ('id','title','icon','iconColor')} for a in apps if not a.get('hidden') and isinstance(a.get('id'),str) and isinstance(a.get('title'),str)],'inputs':[]}
                root_package.personalize_root(root,inventory)
        settings = getattr(self, 'homebrew_settings', None)
        if settings is None:
            result=deploy.install(root,migrate=options['migrate'])
        else:
            result=deploy.install(root,migrate=options['migrate'],homebrew_settings=settings)
        if options['migrate']: _capture_migrated_baseline(root)
        return result

    def updater(self, payload, options):
        from updater.bootstrap import apply
        return apply(Path(payload)/'root-updater',Path(payload)/'root')

    def supervisor(self, payload, options):
        if os.path.lexists(SUPERVISOR): return self.verify_supervisor()
        setup=self.system_setup()
        baseline=Path(payload)/'captured-baseline'
        # Exact personalized installed bytes, never the generic offline baseline.
        setup.snapshot(Path(payload)/'supervisor','root',baseline)
        return setup.provision(Path(payload)/'supervisor',baseline)

    def verify_supervisor(self):
        # Import the trusted bundled implementation, never the retained worker.
        source=Path(__file__).parent/'system_updater/device.py'
        if not source.is_file(): raise ValueError('supervisor_inspector_unavailable')
        from system_updater.device import Device
        store=checked_store(SUPERVISOR)
        device=Device(store,code=SUPERVISOR/'code',root_state=ROOT,root_updater=UPDATER,installed=INSTALLED)
        receipt=store.read('infrastructure')
        if not isinstance(receipt,dict) or receipt.get('schema')!=1 or not isinstance(receipt.get('code'),dict) or not receipt['code']:
            raise ValueError('supervisor_infrastructure_unknown')
        for name,digest in receipt['code'].items():
            from pathlib import PurePosixPath
            relative=PurePosixPath(name)
            if relative.is_absolute() or '..' in relative.parts or str(relative)!=name or sha(safe_bytes(SUPERVISOR/'code'/name,uid=0))!=digest:
                raise ValueError('supervisor_infrastructure_mismatch')
        lockdown=store.read('legacy-lockdown')
        if not isinstance(lockdown,dict) or lockdown.get('schema')!=1: raise ValueError('supervisor_lockdown_unknown')
        for name,entry in lockdown['files'].items():
            if name not in device._legacy_lockdown_paths() or safe_bytes(name,uid=0)!=entry['disabled'].encode():
                raise ValueError('supervisor_lockdown_mismatch')
        from system_updater.core import Manager
        tx=Manager(store,device)._load()
        if tx is not None and (tx['phase'] not in ('complete','rolled-back','aborted') or tx.get('homeResumePhase')!=tx['phase']):
            raise ValueError('system_update_requires_recovery')
        self.supervisor_transaction=tx
        baseline=device._baseline('root')
        # Standalone Root publication is separately proved by current_root(); a
        # historical System Root component cannot override that current writer.
        if not all(device.verify_installed(c) for c in baseline['components'] if c['name']!='root'):raise ValueError('supervisor_baseline_mismatch')
        from package_identity import identity
        identity('com.cleanyourtv.system.updater',installed=INSTALLED,full=True)
        if baseline['schema'] == 1:
            updater=next(item for item in baseline['components'] if item['name']=='root-updater')
            raw=device.cache_bytes(updater)
            self.supervisor_updater=device.inspect(raw,updater)
            verify_package_modes(raw,INSTALLED)
        elif baseline['schema'] != 2 or not single_tile_installed():
            raise ValueError('Original single-tile Root proof required')
        infrastructure=next(item for item in baseline['components'] if item['name']=='root-infrastructure')
        self.supervisor_infrastructure=device.inspect(device.cache_bytes(infrastructure),infrastructure)
        return baseline

    def readback(self):
        if single_tile_installed():
            from package_identity import identity
            from updater.package import root_companions, installed_companion
            baseline = self.verify_supervisor()
            if baseline.get('schema') != 2 or os.path.lexists(UPDATER):
                raise ValueError('Incomplete single-tile installation')
            registered = self.apps()
            if TV_INSTALLER not in registered:
                raise ValueError('Incomplete single-tile installation')
            home = next(item for item in baseline['components'] if item['name'] == 'root')
            actual = identity(APP, installed=INSTALLED, full=True)
            if (actual.get('version') != home['version'] or actual.get('visible') is not False
                    or actual.get('cytvProductGeneration') != 2):
                raise ValueError('Installed single-tile Home does not match the committed release')
            raw = safe_bytes(SUPERVISOR/'cache'/home['sha256'], limit=64*1024*1024, uid=0)
            for app_id, companion in root_companions(raw, home).items():
                if companion is not None and (app_id not in registered or
                        not installed_companion(INSTALLED, companion, app_id=app_id)):
                    raise ValueError('Installed companion does not match its package: ' + app_id)
            return dict(verified=True, installed=APP, home_changed=False, baseline_sha=home['sha256'],
                        root_version=home['version'], tile_protocol=1)
        if os.path.lexists(SUPERVISOR): self.verify_supervisor()
        current_updater(UPDATER,INSTALLED,hashes=getattr(self,'supervisor_updater',None));descriptor=current_root(ROOT,UPDATER,INSTALLED)
        return {'verified':True,'installed':APP,'home_changed':False,'baseline_sha':descriptor['sha256']}

    @staticmethod
    def log(error):
        import traceback
        traceback.print_exception(type(error),error,error.__traceback__,file=sys.stderr)

    def validate_root_driver(self):
        """Hash retained executable support/runtime as data before spawning it."""
        import deploy
        from updater.device import Device
        if not os.path.lexists(ROOT): return
        bundle=read_journal(ROOT/'bundle.json')
        if not isinstance(bundle,dict) or not isinstance(bundle.get('files'),dict):
            raise ValueError('root_recovery_requires_existing_cytv_recovery')
        files=bundle['files']
        support=('provision.py','startup_hook.py','activity.py','python_binding.py','system_permissions.py')
        support+=tuple(name for name in ('package_data.py','package_identity.py','startup_guard.py') if name in files)
        release_raw=safe_bytes(ROOT/'release.json',limit=65536,uid=0)
        if files.get('release.json')!=sha(release_raw):
            raise ValueError('root_recovery_release_mismatch')
        release=json.loads(release_raw)
        version=release.get('version') if isinstance(release,dict) else None
        if (not isinstance(version,str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',version)
                or release.get('application_id')!=APP
                or bundle.get('package')!=APP+'_'+version+'_all.ipk'
                or bundle['package'] not in files):
            raise ValueError('root_recovery_release_identity_mismatch')
        expected=set(deploy.RUNTIME_FILES)
        layout=release.get('runtime_layout')
        if layout is None and version=='0.5.0':
            expected.add('audio_recovery.py')
        elif layout not in (None,'inline-audio-v1'):
            raise ValueError('root_recovery_runtime_inventory_mismatch')
        runtime_names={name[len('runtime/'):] for name in files if name.startswith('runtime/')}
        if runtime_names!=expected:
            raise ValueError('root_recovery_runtime_inventory_mismatch')
        proof=read_journal(ROOT/'recovery-provision.json')
        if proof is not None:
            if proof.get('version')!=1 or proof.get('mode')!='recovery-only' or not isinstance(proof.get('files'),dict):
                raise ValueError('root_recovery_protocol_unknown')
            prefix=str(ROOT/'runtime')+'/'
            if {name[len(prefix):] for name in proof['files'] if name.startswith(prefix)}!=expected:
                raise ValueError('root_recovery_runtime_inventory_mismatch')
            runtime={name:proof['files'].get(str(ROOT/'runtime'/name)) for name in expected}
        else:
            runtime={name:files.get('runtime/'+name) for name in expected}
        changed=any(files.get(name)!=sha(safe_bytes(ROOT/name,uid=0)) for name in support)
        changed=changed or any(digest!=files.get('runtime/'+name) for name,digest in runtime.items())
        infrastructure={}
        if changed:
            if proof is None or not os.path.lexists(SUPERVISOR):
                raise ValueError('root_recovery_current_provenance_required')
            baseline=self.verify_supervisor()
            # Signed bytes alone do not establish a completed writer. The
            # resumed terminal journal must select this exact verified release.
            tx=self.supervisor_transaction
            selected=tx['candidate' if tx['phase']=='complete' else 'prior'] if tx else None
            if 'proof' not in baseline or selected!=baseline:
                raise ValueError('root_recovery_current_provenance_required')
            if baseline.get('schema') == 2:
                self.readback()
            else:
                current_root(ROOT,UPDATER,INSTALLED)
            infrastructure=self.supervisor_infrastructure
            if {name[len('runtime/'):] for name in infrastructure if name.startswith('runtime/')}!=expected:
                raise ValueError('root_recovery_runtime_inventory_mismatch')
            from system_updater.device import Device as SystemDevice
            device=SystemDevice(checked_store(SUPERVISOR),code=SUPERVISOR/'code',root_state=ROOT,root_updater=UPDATER,installed=INSTALLED)
            device.require_components()
            device._root_integrity()
        for name in support:
            original=files.get(name)
            current=sha(safe_bytes(ROOT/name,uid=0))
            if current!=original and (infrastructure.get('support/'+name)!=current or proof['files'].get(str(ROOT/name))!=current):
                raise ValueError('root_recovery_support_mismatch')
        for name,digest in runtime.items():
            expected_digest=infrastructure.get('runtime/'+name) if changed else files.get('runtime/'+name)
            if digest!=expected_digest or digest!=sha(safe_bytes(ROOT/'runtime'/name,uid=0)):
                raise ValueError('root_recovery_runtime_mismatch')
        Device.require_home_resume_runtime(ROOT)

    def prepare_setup_activation(self, identifier, payload):
        import deploy
        self.require_selected_runtime(payload)
        self.validate_root_driver()
        command = [deploy.python_command(ROOT), str(ROOT/'runtime/cli.py'), 'setup-enable', identifier]
        def dispatch():
            # The owner may have installed Home Chooser while setup was running.
            self.require_local_home_control()
            return deploy.command(command)
        return dispatch

    @staticmethod
    def home_chooser_state():
        """Only a missing path proves absence. Report inaccessible paths as unknown."""
        def observe(path, directory=False):
            try:
                info = os.lstat(path)
            except FileNotFoundError:
                return False
            except OSError:
                return None
            if directory and not stat.S_ISDIR(info.st_mode):
                return None
            return True

        installed = observe(HOME_CHOOSER_APP, directory=True)
        launcher = observe(HOME_CHOOSER_CHOICE)
        if launcher is False:
            try:
                launcher = None
                with open(PROC/'self/mountinfo', 'rb') as mounts:
                    for line in mounts:
                        fields = line.split()
                        if len(fields) < 10 or b' - ' not in line:
                            launcher = None
                            break
                        launcher = fields[4] == HOME_CHOOSER_GATE
                        if launcher:
                            break
            except OSError:
                launcher = None
        state = dict(installed=installed, launcher_active=launcher,
                     external_home=observe(ROOT/'external-home.json'))
        # A mount alone does not identify a launcher. Never expose another app ID.
        if installed is True and launcher is True:
            try:
                choice = safe_bytes(HOME_CHOOSER_CHOICE, limit=4096, require_complete=True).strip(b' \t\r\n')
                if re.fullmatch(rb'[A-Za-z0-9][A-Za-z0-9._-]*', choice):
                    state['root_selected'] = choice == APP.encode('ascii') or (
                        APP == 'click.cytv.root.home' and choice == b'click.cytv.root.overlay')
            except (OSError, ValueError):
                pass
        return state

    def require_local_home_control(self):
        state = self.home_chooser_state()
        if (state.get('installed') is not False or state.get('launcher_active') is not False
                or state.get('external_home') is not False):
            raise ValueError('home_chooser_control_unavailable')

    def require_lg_home_selected(self):
        state = self.home_chooser_state()
        if not state['installed']:
            raise ValueError('home_chooser_missing')
        if state['launcher_active'] is not False:
            raise ValueError('home_chooser_launcher_active')

    def record_external_home(self, payload, identifier):
        """Home Chooser mode: record that Change Home stays off; never enables routing.

        Runs inside the product lease while the staged payload still binds the
        installed runtime. Completion requires the durable record readback.
        """
        import deploy
        self.require_selected_runtime(payload)
        self.validate_root_driver()
        runtime = [deploy.python_command(ROOT), str(ROOT/'runtime/cli.py')]
        # The owner may have changed the selection since submission. EIM
        # registration in the split runtime requires a second stock readback.
        split = (APP == 'click.cytv.root.home' and
                 read_journal(ROOT/'release.json').get('companion') == 'click.cytv.root.overlay')
        if split:
            self.require_lg_home_selected()
        # The runtime binds the record to this operation's lease and saved selection.
        reply = deploy.command(runtime + ['external-home', 'home-chooser', identifier])
        if reply.get('result', {}).get('external_home') != 'home-chooser':
            raise ValueError('external_home_unconfirmed')
        if split and reply['result'].get('native_input') not in ('active', 'preserved-startup-setting'):
            raise ValueError('startup_input_unconfirmed')
        status = deploy.command(runtime + ['status']).get('result', {})
        intent = status.get('intent') if isinstance(status, dict) else None
        if (not isinstance(status, dict) or status.get('external_home') != 'home-chooser'
                or status.get('persistent_enable_available') is not False
                or intent is not None and (not isinstance(intent, dict) or intent.get('enabled') is not False)):
            raise ValueError('external_home_readback_unconfirmed')
        return 'home-chooser'

    def setup_worker_live(self, store, identifier, pid):
        if type(pid) is not int or pid <= 1:
            return False
        path = Path(store.root)/('request-' + identifier)
        try:
            args = (PROC/str(pid)/'cmdline').read_bytes().split(b'\0')
        except FileNotFoundError:
            return False
        return (os.fsencode(path/'root-updater/install_driver.py') in args and b'--worker' in args
                and b'--activate-after-install' in args and identifier.encode() in args)

    def setup_activation_active(self, identifier):
        import deploy
        from installation import setup_profile_active
        self.validate_root_driver()
        return setup_profile_active(deploy.runtime('status').get('result', {}), identifier)

    def activate(self):
        import deploy
        if self.inspect()['state']!='installed':raise ValueError('current_installation_required')
        self.validate_root_driver()
        # The existing public runtime gate owns the mutex, emergency/off and input checks.
        self.require_local_home_control()
        return deploy.runtime('enable')

    def restore(self):
        import deploy
        self.validate_root_driver()
        return deploy.restore()

    @staticmethod
    def rpc(method, payload):
        from updater.luna import call
        return call('luna://'+method,payload)

    @staticmethod
    def cleanup(name, *args):
        if name not in ('root_updater','system_updater','legacy_permissions','app_permissions','root_archive'):
            raise ValueError('unsupported_cleanup')
        result=subprocess.run([sys.executable,'-B',str(Path(__file__).parent/('cleanup_'+name+'.py')),*args],
                              check=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
        if name in ('legacy_permissions','app_permissions'):
            expected={'legacy_permissions':b'CYTV_LEGACY_PERMISSIONS_REMOVED','app_permissions':b'CYTV_APP_PERMISSIONS_REMOVED'}[name]
            if result.stdout.strip()!=expected: raise ValueError('cleanup_unconfirmed')
            return True
        return json.loads(result.stdout)

    @staticmethod
    def legacy_status():
        from updater.luna import call
        return call('luna://com.cleanyourtv.updater.service/status',{},app_id='com.gathin.tvhome')

    def apps(self):
        from updater.luna import context
        method='com.webos.applicationManager/dev/listApps'
        try:value=self.rpc(method,{})
        except (RuntimeError,TimeoutError) as error:
            if (str(error) not in ('Bus operation rejected','Bus response timed out')
                    or getattr(error,'luna',{}).get('reason')=='malformed-reply'):raise
            method='com.webos.applicationManager/listApps'
            value=self.rpc(method,{})
        apps=value.get('apps') if isinstance(value,dict) else None
        if not isinstance(apps,list) or not all(isinstance(a,dict) and isinstance(a.get('id'),str) and a['id'] for a in apps):
            raise context(ValueError('invalid_app_inventory'),method,'malformed-reply')
        return {a['id'] for a in apps}

    @staticmethod
    def package_paths(app):
        from clean_removal import PREVIOUS_COMPONENTS
        component = PREVIOUS_COMPONENTS.get(app, app)
        service=app+'.renewal' if component=='com.gathin.tvhome' else app+'.service'
        paths = [('applications', app), ('packages', app)]
        if component not in ('com.cleanyourtv.screensaver', 'com.cleanyourtv.root.ribbon.popup', 'com.gathin.tvhome.ribbon', 'click.cytv.root.overlay'):
            paths.append(('services', service))
        return [INSTALLED/'usr/palm'/folder/name for folder,name in paths]

    def absent(self, app, terminal=None):
        paths=self.package_paths(app)
        package=paths[1]
        # Empty package remainders are removed only with a saved subscribed
        # terminal for this request. Absence never manufactures terminal proof.
        if terminal and terminal.get('completed') is True and os.path.lexists(package):
            if package.is_symlink() or not package.is_dir(): raise ValueError('unsafe_package_remainder')
            package.rmdir()
        if any(os.path.lexists(p) for p in paths): raise ValueError('package_remains')

    def package_registrations_gone(self, app):
        """Prove LG removed this entire package before retiring private state."""
        if app not in (APP,'com.cleanyourtv.root.updater','com.cleanyourtv.system.updater'):
            raise ValueError('foreign_package')
        if app in self.apps():return False
        try:self.absent(app)
        except ValueError as error:
            if str(error)=='package_remains':return False
            raise
        return self.package_ls2_gone(app)

    def package_ls2_gone(self, app):
        for folder in ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d','groups.d'):
            directory=BUS/folder
            if not os.path.lexists(directory):continue
            fd=checked_store(directory,self.ownership.store.uid)._walk(str(directory))
            try:
                if any(name==app or name.startswith(app+'.') for name in os.listdir(fd)):return False
            finally:os.close(fd)
        return True

    def root_journal(self):return read_journal(ROOT/'deploy.json')

    def boot_id(self):
        import deploy
        from clean_removal import boot_format
        root=self.payload/'root'
        deploy.verify_bundle(root,allow_experimental=True)
        program="import sys,json;sys.path.insert(0,%r);from intent_runtime import boot_identity;print(json.dumps({'returnValue':True,'boot':boot_identity()}))"%str(root/'runtime')
        value=deploy.command([sys.executable,'-I','-B','-c',program]).get('boot')
        if boot_format(value)!='session':raise ValueError('boot_id_unavailable')
        return value

    def shared_cleanup(self, action, record, app=None):
        """Current bundled NoRoot namespace cleaner; retained source is never run."""
        name='cleanup_no_root_private.js'
        support=self.payload/'root-updater' if self.payload is not None else Path(__file__).resolve().parent
        raw=safe_bytes(support/name,uid=self.ownership.store.uid)
        manifest=json.loads(safe_bytes(support/'bundle.json',uid=self.ownership.store.uid))
        if sha(raw)!=manifest['files'].get(name):raise ValueError('current_cleanup_support_changed')
        # Reuse the legacy-compatible stdin loader. A full cleanup program in
        # argv can exceed the TV's exec argument/environment budget.
        result=subprocess.run(['/usr/bin/node','-e',CLEAN_TAIL_STDIN,'cytv-private-cleanup',
            json.dumps({'action':action,'app':app,'staging_ids':record.get('cleanup_staging_ids',[]),
                        'checked_preview':app==APP and 'preview_removal' in record})],
            input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90,
            env={key:value for key,value in os.environ.items() if key not in ('NODE_OPTIONS','NODE_PATH')})
        if result.returncode:raise ValueError('private_cleanup_unconfirmed')
        value=json.loads(result.stdout)
        if value.get('schema')!=1 or not all(isinstance(value.get(k),list) for k in ('present','blocked','root_present')):
            raise ValueError('private_cleanup_unconfirmed')
        if value['blocked']:
            if any(item.get('reason')=='permission-denied' for item in value['blocked']):raise PermissionError('private_cleanup_denied')
            raise ValueError('private_cleanup_unsafe_path')
        return value

    def sweep_package(self, app, record):
        from clean_removal import APPS
        if app not in APPS:raise ValueError('foreign_package')
        result=self.shared_cleanup('root-package',record,app=app)
        if result['present']:raise ValueError('package_remains')

    def close_running_ribbons(self, present):
        from clean_removal import APPS
        targets = {'com.gathin.tvhome.ribbon', 'com.cleanyourtv.root.ribbon.popup',
                   'click.cytv.root.overlay'}.intersection(present, APPS)
        if not targets:
            return
        sam = 'com.webos.applicationManager/'
        def running():
            reply = self.rpc(sam + 'running', {})
            rows = reply.get('running') if isinstance(reply, dict) and reply.get('returnValue') is True else None
            if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get('id'), str)
                                                 or not row['id'] for row in rows):
                raise ValueError('ribbon_lifecycle_unverified')
            return targets.intersection(row['id'] for row in rows)

        active = running()
        if not active:
            return
        for app in sorted(active):
            reply = self.rpc(sam + 'closeByAppId', {'id': app})
            if not isinstance(reply, dict) or reply.get('returnValue') is not True:
                raise ValueError('ribbon_close_unconfirmed')
        deadline = monotonic() + 5
        while running():
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ValueError('ribbon_still_running')
            sleep(min(.25, remaining))

    def disable_no_root_startup(self, service):
        try:
            disabled=self.rpc(service+'/disable',{})
        except (RuntimeError,TimeoutError) as error:
            if str(error) not in ('Bus operation rejected','Bus response timed out'):raise
            return False
        if service=='com.local.nativehome.service':
            cancel=disabled.get('cancel',{})
            return disabled.get('returnValue') is True and (cancel.get('returnValue') is True or cancel.get('errorCode')==2)
        state=disabled.get('state',{})
        return disabled.get('returnValue') is True and state.get('enabled') is False and not state.get('error')

    def direct_beta_preview(self, record, deployment, descriptor):
        # A first native install runs under device_operation('deploy'), without
        # a product request. Only the original private upload can identify it.
        original = record['original']
        operation = record['operation']
        lease = original.get('lease')
        store = self.ownership.store
        current = self.ownership.status()
        if (not current or current['owner'] != 'clean-removal' or current['terminal']
                or current['journal'] != 'product-'+operation+'.json' or current['id'] != record['lease']
                or original.get('operation') != operation
                or any(key not in original or original[key] is not None for key in ('request','submission','removal'))
                or original['components'] != record['fenced_components']
                or any(value is not None for key, value in original['components'].items() if key != 'deploy')
                or 'original-writers-fenced' not in record['done']
                or os.path.lexists(ROOT/'install-terminal.json')
                or os.path.lexists(ROOT/'ls2-provision-snapshot.json')
                or _optional_record(store, 'owner-backup-'+operation) is not None
                or lease != dict(schema=1, id=record['lease'], owner='deploy', journal='deploy.json',
                                 stage='reserved', terminal=False)
                or type(lease['schema']) is not int or lease['terminal'] is not False
                or type(descriptor.get('schema')) is not int
                or set(deployment) != {'version','app','stage','package'}
                or deployment['stage'] != 'install-submitting' or not isinstance(deployment['package'], str)
                or _optional_record(store, 'submission-'+operation) is not None
                or store.read('request-'+operation) != dict(operation=operation, action='install', lease=record['lease'],
                    stage='clean-removal-requested', state='recovery_required', code='clean_removal_requested')):
            return False
        package = Path(deployment['package'])
        stage = package.parent
        if (stage.parent != PRIVATE_TEMP or not support_stage_path(stage, 'c1-root')
                or str(package) != deployment['package']
                or not re.fullmatch(re.escape(APP)+r'_\d{1,4}\.\d{1,4}\.\d{1,4}_all\.ipk', package.name)):
            return False
        uid = store.uid
        for directory in (PRIVATE_TEMP, stage):
            fd = checked_store(directory, uid)._directory()
            try:
                if stat.S_IMODE(os.fstat(fd).st_mode) != 0o700:
                    return False
            finally:
                os.close(fd)
        def retained(name):
            raw = safe_bytes(ROOT/name, uid=uid, require_complete=True)
            if raw != safe_bytes(stage/name, uid=uid, require_complete=True):
                raise ValueError('preview_fence_unverified')
            return raw
        bundle = json.loads(retained('bundle.json'))
        raw = retained('release.json')
        release = json.loads(raw)
        files = bundle.get('files') if isinstance(bundle, dict) else None
        return (isinstance(files, dict) and isinstance(release, dict)
                and bundle.get('package') == package.name and files.get('release.json') == sha(raw)
                and release.get('application_id') == APP and release.get('runtime_variant') == 'node012-beta'
                and release.get('experimental') is True and release.get('home_backend') == 'c1-native-gate'
                and release.get('routing') == 'compositor-keyfilter-v1'
                and package.name == APP+'_'+str(release.get('version'))+'_all.ipk'
                and re.fullmatch('[a-f0-9]{64}', str(descriptor.get('native_sha256'))) is not None
                and descriptor['native_sha256'] == release.get('native_sha256') == files.get('runtime/c1-keyfilter-guard')
                and files.get(package.name) == sha(safe_bytes(package, uid=uid, require_complete=True)))

    def interrupted_preview(self, record):
        # The synchronous native Beta path prepares its guardian *before*
        # submitting the IPK. Never infer absence from the journal alone.
        original = record['original']
        request = original.get('request') or {}
        deployment = (record.get('fenced_components') or {}).get('deploy')
        if (not isinstance(deployment, dict) or deployment.get('app') != APP
                or type(deployment.get('version')) is not int or deployment['version'] != 1
                or deployment.get('stage') not in ('install-submitting', 'install-accepted')
                or original['components'].get('deploy') != deployment
                or original.get('submission') is not None
                or record.get('packages') and 'controls-restored' not in record['done']):
            return False
        store = self.ownership.store
        backup = store.read('routing-backup-'+record['operation'])
        raw = backup.get('home-backend.json')
        descriptor = json.loads(raw) if isinstance(raw, str) else None
        if (not isinstance(descriptor, dict) or descriptor.get('schema') != 4
                or safe_bytes(ROOT/'home-backend.json', uid=store.uid) != raw.encode()
                or read_journal(ROOT/'deploy.json') != dict(version=1, app=APP, stage='cancellation-admitted')):
            return False
        if original.get('request') is None:
            return self.direct_beta_preview(record, deployment, descriptor)
        return (request.get('action') == 'install' and request.get('stage') == 'root-deploy'
                and request.get('state') == 'recovery_required' and request.get('home_changed') is False
                and request.get('operation') == record['operation'] and request.get('lease') == record['lease']
                and store.read('request-'+record['operation']) == request)

    def completed_preview(self, record):
        """A never-launched installed app can also yield 'app is not running'.

        Accept the two-boot drain only with this installation's original
        completed lease and receipt. Keep the provision rollback mandatory.
        """
        from installation import terminal_install
        original = record['original']
        request = original.get('request') or {}
        lease = original.get('lease') or {}
        deployment = dict(version=1, app=APP, stage='installed-recovery-only')
        if (lease.get('owner') != 'product' or lease.get('terminal') is not True
                or lease.get('stage') != 'complete' or lease.get('id') != record['lease']
                or lease.get('journal') != 'product-'+record['operation']+'.json'
                or original.get('submission') is not None
                or (record.get('fenced_components') or {}).get('deploy') != deployment
                or original['components'].get('deploy') != deployment
                or request.get('operation') != record['operation'] or request.get('lease') != record['lease']
                or request.get('action') != 'install' or request.get('state') != 'complete'
                or request.get('stage') != 'complete' or request.get('code') != 'verified'
                or request.get('home_changed') is not False
                or request.get('result') != dict(returnValue=True, installed=APP, home_changed=False)):
            return False
        store = self.ownership.store
        raw = store.read('routing-backup-'+record['operation']).get('home-backend.json')
        if (not isinstance(raw,str) or json.loads(raw).get('schema') != 4
                or store.read('request-'+record['operation']) != request
                or safe_bytes(ROOT/'home-backend.json',uid=store.uid) != raw.encode()
                or read_journal(ROOT/'deploy.json') != dict(deployment,stage='cancellation-admitted')):
            return False
        terminal = read_journal(ROOT/'install-terminal.json')
        snapshot = read_journal(ROOT/'ls2-provision-snapshot.json')
        return (terminal_install(terminal,APP) and 'submission' in terminal
                and isinstance(snapshot,dict) and snapshot.get('service') == APP+'.service')

    def preview_state(self):
        try:
            registered = APP in self.apps()
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            raise ValueError('preview_inventory_unavailable') from error
        if registered:
            return 'registered'
        if not self.package_ls2_gone(APP):
            raise ValueError('preview_registration_unverified')
        return 'residue' if any(os.path.lexists(p) for p in self.package_paths(APP)) else 'absent'

    def require_idle_preview(self, record, expected):
        # A new session drains the old queue. Until dev/remove or the confined
        # sweep, the package must still be in the state seen at the checkpoint.
        finished = ('package-removal' in record['done'] and expected == 'absent'
                    and record['packages'].get(APP, {}).get('state') == 'absent'
                    and not os.path.lexists(ROOT/'home-backend.json'))
        if not finished and self.completed_preview(record):
            if 'controls-restored' in record['done']:
                if self.beta_removal_snapshot(record) is None or os.path.lexists(INIT/'50-clean-your-tv-root'):
                    raise ValueError('preview_fence_unverified')
            elif expected != 'registered':
                raise ValueError('preview_state_changed')
        elif (not finished and not self.interrupted_preview(record)
                or _optional_record(self.ownership.store,'owner-backup-'+record['operation']) is not None
                or os.path.lexists(INIT/'50-clean-your-tv-root')
                or any(os.path.lexists(ROOT/name) for name in (
                    'ls2-provision-snapshot.json','recovery-provision.pending.json','recovery-provision.json',
                    'service','run-recovery-service','install-terminal.json','startup-hook.json',
                    'profile-trial.json','persistent-intent.json','persistent-binding.json','boot-continuation.json'))):
            raise ValueError('preview_fence_unverified')
        try:
            idle = self.rpc('com.webos.appInstallService/status', {'subscribe':True})
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            raise ValueError('preview_installer_unavailable') from error
        if (not isinstance(idle,dict) or idle.get('returnValue') is not True
                or not isinstance(idle.get('status'),dict) or idle['status'].get('apps') != []):
            raise ValueError('installer_not_idle')
        try:
            sam = self.rpc('com.webos.applicationManager/running', {})
            reply = self.rpc('com.palm.webappmanager/listRunningApps', {'includeSysApps':True})
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            raise ValueError('preview_process_unavailable') from error
        if (not isinstance(sam,dict) or sam.get('returnValue') is not True or not isinstance(sam.get('running'),list)
                or any(not isinstance(app,dict) or not isinstance(app.get('id'),str) or not app['id']
                       or app['id']==APP for app in sam['running'])):
            raise ValueError('preview_process_unverified')
        rows = reply.get('running') if isinstance(reply,dict) else None
        if (not isinstance(reply,dict) or reply.get('returnValue') is not True or set(reply) != {'returnValue','running'}
                or not isinstance(rows, list) or len(rows) > 128):
            raise ValueError('preview_process_unverified')
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get('id'), str)
                    or not re.fullmatch(r'[A-Za-z0-9._-]{1,255}',row['id']) or row['id'] == APP
                    or not isinstance(row.get('processid'), str) or not row['processid'].strip()
                    or not isinstance(row.get('webprocessid'), str)
                    or not re.fullmatch(r'[1-9][0-9]{0,9}',row['webprocessid'])):
                raise ValueError('preview_process_unverified')
        self.clean_quiescent(record, all_processes=True)
        if self.preview_state() != expected:
            raise ValueError('preview_state_changed')

    def preview_checkpoint(self, record):
        from clean_removal import boot_format
        # Old absence-only checkpoints remain observation-only forever.
        if 'preview_absence_boot' in record:
            if 'preview_removal' in record or boot_format(record['preview_absence_boot'])!='session':
                raise ValueError('preview_restart_unverified')
            return record['preview_absence_boot'], 'absent'
        if 'preview_removal' not in record:
            return None, None
        checkpoint = record['preview_removal']
        state = checkpoint['state']
        if state not in ('registered', 'residue') or boot_format(checkpoint['boot'])!='session':
            raise ValueError('preview_restart_unverified')
        receipt = record['packages'].get(APP, {})
        if receipt.get('state') == 'terminal':
            from installation import terminal_removal
            if state != 'registered' or not terminal_removal(receipt.get('terminal'), APP):
                raise ValueError('package_removal_unconfirmed')
            state = self.preview_state()
            if state == 'registered':
                raise ValueError('preview_state_changed')
        elif receipt.get('state') == 'absent' or (
                receipt.get('state') == 'removing' and self.package_registrations_gone(APP)):
            state = 'absent'
        return checkpoint['boot'], state

    def require_no_root_overlay_absent(self, present):
        # The independent No-root Overlay is owned by the No-root cleanup
        # protocol. It must not be adopted or swept by a Root-only installer.
        if APP == 'click.cytv.root.home':
            if 'click.cytv.overlay' in present:
                raise ValueError('project_apps_remain')
            self.absent('click.cytv.overlay')

    def original_root_layout(self, present, uid):
        # Only a verified original popup qualifies for a nine-package receipt.
        # Missing, partial or conflicting evidence retains the broader checks.
        overlay = 'click.cytv.root.overlay'
        if not {APP, 'click.cytv.root.ribbon.popup'} <= present or overlay in present:
            return 'expanded'
        from package_identity import identity
        try:
            self.absent(overlay)
            info = identity(APP, installed=INSTALLED, uid=uid, full=True)
        except (ValueError, KeyError, OSError, RuntimeError):
            return 'expanded'
        return 'popup' if info.get('defaultWindowType') == 'popup' else 'expanded'

    def clean_remove(self, record, save, *, resume=False):
        """Full removal using current support, old snapshots and original locks."""
        from clean_removal import locks, routes, remove_packages, restore_registrations, validate_restored_root_api, boot_format, verified_restart, cleanup_step
        import deploy, provision, startup_hook
        evidence = self.removal_evidence = {'cleanup': 'pending'}
        roots=(ROOT,UPDATER,SUPERVISOR)
        uid=self.ownership.store.uid
        with locks(roots,uid):
            cleanup=record.get('runtime_cleanup')
            if cleanup and record.get('cleanup_without_restart') is True:
                import python_binding
                retirement=cleanup.get('boot_retirement_started')
                runtime=python_binding.MANAGED_ROOT/python_binding.ARCHIVE_SHA256
                # Inspect is lock-free. The tail may have retired the marker
                # in the meantime, so repeat the handoff check under the lock.
                runtime_present=os.path.lexists(runtime)
                legacy_runtime_present='boot_retirement_started' not in cleanup and runtime_present
                if not (retirement is False and (not cleanup.get('files') or runtime_present)
                        or legacy_runtime_present):
                    raise ValueError('cleanup_tail_required')
            restarted=verified_restart(record)
            baseline=record.get('cleanup_boot_id')
            if baseline is not None and not boot_format(baseline):raise ValueError('boot_id_unavailable')
            with cleanup_step('boot-identity'):
                current_boot=None if restarted else self.boot_id()
            if not restarted:
                if baseline is None or boot_format(baseline)=='kernel':
                    record['cleanup_boot_id']=current_boot
                    record.pop('cleanup_verified_boot_id',None);save(record['stage'])
                restarted=current_boot!=record['cleanup_boot_id']
            if (restarted and 'chooser_rollback_sha256' in record and record['stage']=='restart-required'
                    and 'controls-restored' in record['done'] and 'package-removal' not in record['done']):
                # The restart was observed. A subsequent readback failure must
                # offer continuation, not another restart for the same proof.
                record.pop('result', None)
                record['reason'] = 'controls-unverified'
                save('controls-restored')
            self.clean_quiescent(record)
            with cleanup_step('private-inventory'):
                private=self.shared_cleanup('inventory',record)
            record['cleanup_staging_ids']=private.get('staging_ids',[])
            if private.get('external_update_hint'):record['previous_update_status']=private['external_update_hint']
            if APP == 'click.cytv.root.home':
                present = self.apps()
                self.require_no_root_overlay_absent(present)
                if 'original-writers-fenced' not in record['done'] and 'root_layout' not in record:
                    record['root_layout'] = self.original_root_layout(present, uid)
            if 'original-writers-fenced' not in record['done']:
                # A component that held its own lock before our first attempt
                # may have advanced since the initial snapshot. Preserve both
                # observations; only this lock-held one informs absence/drain.
                record['fenced_components']=component_journal_snapshot()
                latest=record['fenced_components']['deploy'] or {}
                from clean_removal import PRE_ACTIVATION
                record['routing_never_applied']=(latest.get('stage') in PRE_ACTIVATION and not any(
                    os.path.lexists(ROOT/name) for name in ('profile-trial.json','persistent-intent.json','persistent-binding.json','boot-continuation.json',
                        'home-backend.json','c1-gate','c1-keyfilter')))
                self.ownership.store.write('clean-removal-'+record['operation'],record)
                # Original journals remain immutable in the coordinator receipt.
                # These are recognized blocking phases for old entry points.
                for index,root in enumerate(roots):
                    if not os.path.lexists(root):continue
                    store=Store(root,uid=uid)
                    if index==0:
                        store.write('deploy',{'version':1,'app':APP,'stage':'cancellation-admitted'})
                    else:store.write('bootstrap',{'phase':'cancellation-admitted'})
                record['done'].append('original-writers-fenced');save('original-writers-fenced')
            preview_boot, preview_state = self.preview_checkpoint(record)
            if preview_boot is not None:
                if 'controls-restored' not in record['done']:
                    save('original-writers-fenced')
                with cleanup_step('runtime-restore'):
                    if (not provision.LEGACY_NODE_BETA or boot_format(preview_boot) != 'session'
                            or not os.path.lexists(ROOT) or private.get('resident_installer')
                            or private.get('external_update_hint')
                            or ('controls-restored' not in record['done'] and preview_boot != baseline)):
                        raise ValueError('preview_restart_unverified')
                    self.require_idle_preview(record, preview_state)
                    observed_boot = current_boot or self.boot_id()
                    if boot_format(observed_boot) != 'session':
                        raise ValueError('preview_restart_unverified')
                    if observed_boot == preview_boot:
                        save('restart-required')
                        return {'removed':False, 'verified_clean':False, 'restart_required':True,
                                'restart_triggers':['prior-operation-unresolved']}
            self.close_running_ribbons(self.apps())
            startup_failed=bool(record.get('cleanup_startup_unavailable')) and not restarted
            checked_routes = None
            refreshed_provision = None
            if 'controls-restored' not in record['done']:
                save('original-writers-fenced')
                with cleanup_step('routing-inverse'):
                    self.preserve_routing_inverse(record)
                if 'profileless_cleanup_eligible' not in record:
                    from clean_removal import ROUTING_EVIDENCE
                    backup=self.ownership.store.read('routing-backup-'+record['operation'])
                    # Capture before restoration can consume inverse records.
                    # Older failed removals already retained their routing backup.
                    record['profileless_cleanup_eligible']=(isinstance(backup,dict)
                        and not any(name.split('/')[0] in ROUTING_EVIDENCE for name in backup)
                        and not any(os.path.lexists(ROOT/name) for name in ROUTING_EVIDENCE)
                        and not os.path.lexists('/var/webos-profile/override/clean-your-tv-root.json')
                        and record.get('routes') is None)
                    save('original-writers-fenced')
                if os.path.lexists(ROOT):
                    # Current verified runtime reads old state as data. Guardian,
                    # key-up and emergency restoration execute before unregister.
                    with cleanup_step('runtime-restore'):
                        missing_preview = None
                        if provision.LEGACY_NODE_BETA and (self.interrupted_preview(record) or self.completed_preview(record)):
                            missing_preview = 'restarted' if preview_boot else 'checkpoint'
                        elif preview_boot:
                            raise ValueError('preview_absence_changed')
                    program=('import sys,json;sys.path.insert(0,'+repr(str(self.payload/'root-updater'))+');'
                             'from clean_removal import runtime_restore_report;'
                             'reply=runtime_restore_report('+repr(str(self.payload/'root'))+
                             (',missing_preview='+repr(missing_preview) if missing_preview else '')+');'
                             'print(json.dumps(reply),flush=True);sys.exit(0 if reply["returnValue"] is True else 1)')
                    with cleanup_step('runtime-restore'):
                        original=(record.get('fenced_components') or {}).get('deploy') or {}
                        if (original.get('stage')=='prepared' and self.routing_untouched(record)
                                and os.path.lexists(ROOT/'runtime/c1_keyfilter.py')):
                            from clean_removal import unprepared_native_payload
                            # A failed prepare can leave native runtime bytes
                            # without a descriptor. Never execute those bytes or
                            # invent backend state just to restore an unused gate.
                            unprepared_native_payload(ROOT,original,uid)
                            if APP in self.apps():raise ValueError('unprepared_native_package_present')
                            self.absent(APP)
                            if os.path.lexists(INIT/'50-clean-your-tv-root'):
                                raise ValueError('unprepared_native_startup_present')
                            for folder in ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d'):
                                directory=BUS/folder
                                if not os.path.lexists(directory):continue
                                os.close(checked_store(directory,uid)._directory())
                                if any(path.name.startswith(APP+'.') for path in directory.iterdir()):
                                    raise ValueError('unprepared_native_registration_present')
                            # A working No-root controller can coexist with this
                            # rejected Root payload. Stop it through the current
                            # trusted contract before requiring process absence.
                            if ('com.local.nativehome' in self.apps() and not (restarted
                                    and 'com.local.nativehome.service' in record.get('cleanup_startup_unavailable',[]))):
                                # Unavailable legacy startup services retain the
                                # existing verified-restart fallback below. Stop
                                # and actual process absence are still mandatory.
                                self.disable_no_root_startup('com.local.nativehome.service')
                            stopped=self.shared_cleanup('stop',record)
                            if stopped.get('controller_running'):
                                raise ValueError('live_original_worker')
                            # LS2 may retain the disabled service briefly. Wait
                            # for actual absence; never whitelist its process.
                            deadline=monotonic()+5
                            while True:
                                try:self.clean_quiescent(record,all_processes=True)
                                except ValueError as error:
                                    if error.args!=('live_original_worker',) or monotonic()>=deadline:raise
                                    sleep(.25)
                                else:break
                            restored={'returnValue':True,'result':'absent'}
                        else:
                            restored=self.cleanup_child(program)
                        if (missing_preview == 'checkpoint' and record['original'].get('request') is None
                                and restored.get('result') not in ('preview-restart-required', 'preview-no-instance')):
                            raise ValueError('preview_restart_unverified')
                        if missing_preview == 'checkpoint' and restored.get('result') in (
                                'preview-restart-required', 'preview-no-instance'):
                            state = self.preview_state()
                            if state != 'absent' and restored['result'] != 'preview-no-instance':
                                raise ValueError('preview_state_changed')
                            self.require_idle_preview(record, state)
                            if (boot_format(current_boot) != 'session' or self.boot_id() != current_boot
                                    or private.get('resident_installer') or private.get('external_update_hint')):
                                raise ValueError('preview_restart_unverified')
                            if state == 'absent':
                                record['preview_absence_boot'] = current_boot
                            else:
                                record['preview_removal'] = dict(boot=current_boot, state=state)
                            record['cleanup_boot_id'] = current_boot
                            save('restart-required')
                            return {'removed':False, 'verified_clean':False, 'restart_required':True,
                                    'restart_triggers':['prior-operation-unresolved']}
                        if preview_boot:
                            if (restored.get('result') != 'restored'
                                    or restored.get('native_restored_sha256') != sha(safe_bytes(ROOT/'home-backend.json',uid=uid))):
                                raise ValueError('preview_absence_changed')
                            self.require_idle_preview(record, preview_state)
                        if restored.get('result') not in ('restored','absent'):raise ValueError('controls_restore_unverified')
                        if restored.get('native_restored_sha256') is not None:
                            record['native_restored_sha256']=restored['native_restored_sha256']
                            save('original-writers-fenced')
                    snapshot=read_journal(ROOT/'ls2-provision-snapshot.json')
                    if snapshot is not None:
                        self.ownership.store.write('owner-backup-'+record['operation'],{'provision':snapshot})
                        with cleanup_step('provision-rollback'):
                            if self.package_registrations_gone(APP):
                                from clean_removal import verify_removed_root_provision
                                import system_permissions
                                verify_removed_root_provision(snapshot)
                                system_permissions.remove(provision.secure)
                                startup_hook.remove(provision.secure)
                            else:
                                provision.rollback(restored=restored)
                                # Only this invocation scans these restored files.
                                # A saved checkpoint cannot attest to a live hub.
                                refreshed_provision = dict(snapshot, phase='rolled-back')
                            provision.refresh()
                    else:
                        if any(os.path.lexists(ROOT/name) for name in ('recovery-provision.json','recovery-provision.pending.json')):
                            raise ValueError('provision_snapshot_required')
                        with cleanup_step('startup-hook'):
                            startup_hook.remove(provision.secure)
                # Restore supervisor lockdown before Root updater's original
                # registration. Admit only its authenticated original/installed/
                # restored-SDK chain, never foreign drift.
                if os.path.lexists(SUPERVISOR/'legacy-lockdown.json'):
                    from cleanup_system_updater import lockdown, write
                    with cleanup_step('legacy-lockdown'):
                        api=BUS/'api-permissions.d/com.cleanyourtv.root.updater.service.api.json'
                        updater_gone=not os.path.lexists(api) and self.package_registrations_gone('com.cleanyourtv.root.updater')
                        entries=lockdown(SUPERVISOR,BUS,allow_missing=updater_gone,
                            check=lambda files:validate_restored_root_api(files,BUS,UPDATER,uid))
                        if updater_gone:
                            # LG owns the removed package API. All other lockdown
                            # entries must still match their exact recorded bytes.
                            entries.pop(str(api),None)
                            for name,entry in entries.items():
                                if safe_bytes(name,uid=uid) not in (entry['original'].encode(),entry['disabled'].encode()):
                                    raise ValueError('Legacy lockdown file changed')
                        for name,entry in entries.items():write(Path(name),entry['original'].encode(),entry['mode'])
                for state,app,hookname in ((SUPERVISOR,'com.cleanyourtv.system.updater','52-clean-your-tv-system-updater'),
                                          (UPDATER,'com.cleanyourtv.root.updater','51-clean-your-tv-root-updater')):
                    if not os.path.lexists(state):continue
                    with cleanup_step('registration-restore'):
                        restore_registrations(state,app,BUS,uid,package_removed=self.package_registrations_gone(app))
                        startup_hook.remove_link(provision.secure,state,INIT/hookname,app,startup_hook.owned_legacy(app,state))
                unavailable=set(record.get('cleanup_startup_unavailable',[]))
                for app,service in (('com.local.nativehome','com.local.nativehome.service'),
                                    ('com.gathin.tvhome','com.gathin.tvhome.renewal')):
                    if app not in self.apps() or restarted and service in unavailable:continue
                    confirmed=self.disable_no_root_startup(service)
                    if not confirmed:
                        # Broken optional old services cannot gate known-owned
                        # cleanup forever. Cancel fixed jobs below, then boot first.
                        unavailable.add(service);startup_failed=True
                        if restarted:
                            current_boot=current_boot or self.boot_id()
                            record['cleanup_boot_id']=current_boot
                            record.pop('cleanup_verified_boot_id',None)
                            restarted=False
                        record['cleanup_startup_unavailable']=sorted(unavailable)
                        save('original-writers-fenced')
                # Existing precise legacy permission remover restores its own
                # original bytes. No blanket routing setter is used.
                with cleanup_step('legacy-permissions'):
                    self.cleanup('legacy_permissions')
                with cleanup_step('home-readback'):
                    checked_routes = record['routes'] = routes(self,record,retire_orphan=True)
                record['done'].append('controls-restored');save('controls-restored')
            elif preview_boot or record.get('routes') in (
                    {'mode': 'stock-profiles'}, {'mode': 'chooser-stock'}, {'mode': 'chooser-profiles'}):
                with cleanup_step('home-readback'):
                    checked_routes = routes(self, record)
                    if checked_routes != record['routes']:
                        raise ValueError('routing_evidence_changed')
            # Recheck before destructive work: a retry must not erase newly
            # appeared routing evidence and then use its absence as proof.
            if isinstance(record.get('routes'),dict) and record['routes'].get('mode')=='stock-compositor':
                if not self.compositor_stock_eligible(record) or routes(self,record)!=record['routes']:
                    raise ValueError('routing_evidence_changed')
                checked_routes = record['routes']
            if (record.get('routing_never_applied') is True
                    and record.get('profileless_cleanup_eligible') is True
                    and not self.routing_untouched(record)):
                raise ValueError('routing_evidence_changed')
            if checked_routes:
                evidence['stock'] = 'routing-verified'
            self.remove_owned_registrations()
            stopped=self.shared_cleanup('stop',record)
            if (stopped.get('controller_running') or startup_failed) and restarted:
                current_boot=current_boot or self.boot_id()
                record['cleanup_boot_id']=current_boot
                record.pop('cleanup_verified_boot_id',None)
                restarted=False
            triggers = []
            if stopped.get('controller_running'):
                triggers.append('controller-still-running')
            if startup_failed:
                triggers.append('startup-disable-unverified')
            if not restarted and private.get('resident_installer'):
                triggers.append('resident-installer-evidence')
            if not restarted and private.get('external_update_hint'):
                triggers.append('updater-transaction-unresolved')
            present = None
            chooser_removal = not provision.LEGACY_NODE_BETA and os.path.lexists(ROOT/'external-home.json')
            if chooser_removal or 'chooser_rollback_sha256' in record:
                present = self.apps()
                if APP in present:
                    with cleanup_step('provision-rollback'):
                        if not chooser_removal:
                            raise ValueError('provision_evidence_changed')
                        if self.chooser_restart_pending(record, refreshed_provision, current_boot,
                                                        other_restart=bool(triggers)):
                            triggers.append('package-removal-unverified')
            if triggers:
                save('restart-required')
                return {'removed':False, 'verified_clean':False, 'restart_required':True, 'restart_triggers':triggers}
            if provision.LEGACY_NODE_BETA:
                present = self.apps()
                if preview_boot:
                    with cleanup_step('runtime-restore'):
                        if (APP in present) != (preview_state == 'registered'):
                            raise ValueError('preview_state_changed')
                        self.require_idle_preview(record, preview_state)
                if APP in present or preview_state == 'residue':
                    with cleanup_step('provision-rollback'):
                        snapshot = self.beta_removal_snapshot(record)
                        if snapshot is None and self.interrupted_preview(record):
                            if record['original'].get('request') is None and not preview_boot:
                                raise ValueError('preview_restart_unverified')
                            # The direct embedded install stopped before LS2
                            # provisioning. Require the exact live alias probe.
                            provision.verify_embedded_activation_retired(
                                None, fenced_deploy=record['fenced_components']['deploy'])
                        elif snapshot is None:
                            provision.verify_beta_removal_registration(
                                self.rpc, fenced_deploy=(record.get('fenced_components') or {}).get('deploy'))
                        else:
                            self.verify_beta_rollback(record, snapshot)
                        if self.beta_removal_snapshot(record) != snapshot:
                            raise ValueError('provision_evidence_changed')
                        if preview_boot:
                            self.require_idle_preview(record, preview_state)
                elif record['packages'].get(APP, {}).get('state') == 'removing':
                    # SAM can drop the app after a lost terminal. Keep the
                    # original inverse until the same removal proves absence.
                    with cleanup_step('provision-rollback'):
                        self.beta_removal_snapshot(record)
                        if not self.package_registrations_gone(APP):
                            raise ValueError('package_absence_unverified')
            packages_complete = 'package-removal' in record['done']
            if not packages_complete:
                save('package-removal')
            package_error = None
            try:
                remove_packages(self, record, save, present=present, evidence=evidence, preview_state=preview_state,
                                resume=resume)
                if 'package-removal' not in record['done']:
                    self.cleanup('app_permissions')
                if not packages_complete:
                    record['done'].append('package-removal')
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                from install_driver import failure_summary
                package_error = error
                record['cleanup_error'] = 'removal-failed'
                record['last_failure'] = dict(failure_summary(error), stage='package-removal')
                record.setdefault('failure', record['last_failure'])
                if resume or preview_boot or (chooser_removal and APP in present
                                    and record['packages'].get(APP, {}).get('state') != 'absent'):
                    # Retain the rollback snapshot and manager for a safe retry.
                    raise
                # Beta needs its original LS2 files for every preview retry.
                if provision.LEGACY_NODE_BETA and record['packages'].get(APP, {}).get('state') != 'absent':
                    raise

            if preview_boot:
                self.require_idle_preview(record, 'absent')
            save('private-cleanup')
            processes_stopped = True
            try:
                self.shared_cleanup('sweep', record)
                deadline = monotonic() + 5
                while True:
                    try:
                        self.clean_quiescent(record, all_processes=True, same_boot=not restarted)
                    except ValueError as error:
                        if error.args != ('live_original_worker',):
                            raise
                        remaining = deadline - monotonic()
                        if remaining <= 0:
                            if restarted:
                                raise
                            processes_stopped = False
                            break
                        sleep(min(.25, remaining))
                    else:
                        self.retire_clean_private(record)
                        break
            except Exception as error:
                if package_error is not None:
                    raise package_error from error
                raise
            if package_error is not None:
                raise package_error
            original_request=record['original'].get('request')
            unresolved_original=isinstance(original_request,dict) and original_request.get('state')!='complete'
            if not restarted and (not processes_stopped or unresolved_original):
                if not processes_stopped:
                    triggers.append('process-idle-unverified')
                if unresolved_original:
                    triggers.append('prior-operation-unresolved')
                save('restart-required')
                return {'removed':False, 'verified_clean':False, 'restart_required':True, 'restart_triggers':triggers}
            # The independent Node tail repeats the complete current proof;
            # this flag only selects which boot precondition it must enforce.
            record['cleanup_without_restart']=not restarted
            if restarted and not verified_restart(record):record['cleanup_verified_boot_id']=current_boot
            if 'private-cleanup' not in record['done']:record['done'].append('private-cleanup')
            save('private-cleanup')
        return {'removed':True,'verified_clean':True,'applications_services_startup_removed':True,'private_cleanup_verified':True,
                'temporary_files_retained':self.has_untracked_support(record)}

    def detach_chooser_features(self, record, snapshot):
        """Retire only receipt-backed API attachments before checking live grants."""
        import provision
        names = (('firmware', 'homebrew-configuration'), ('theme-receiver', 'theme-receiver'),
                 ('wallpaper-media', 'wallpaper-media'), ('weather', 'weather'))
        backup = self.ownership.store.read('routing-backup-'+record['operation'])
        if not any(key+'-permissions.json' in backup for key, _ in names):
            return
        provision.verify_restored_files(snapshot)
        path = BUS/'manifests.d'/(APP+'.json')
        raw = provision.secure(path)
        manifest = json.loads(raw)
        version = manifest['version']
        if not isinstance(version, str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}', version):
            raise ValueError('Invalid SDK manifest version')
        baseline = dict(id=APP, version=version, serviceFiles=[str(provision.FILES['service'])],
                        apiPermissionFiles=[str(provision.FILES['api'])],
                        roleFiles=[str(provision.FILES['role']), str(BUS/'roles.d'/(APP+'.app.json'))],
                        clientPermissionFiles=[str(provision.FILES['client']), str(BUS/'client-permissions.d'/(APP+'.app.json'))])
        if manifest == baseline:
            return
        attached = []
        for key, filename in names:
            api = ROOT/'permissions'/(filename+'.api.json')
            if str(api) not in manifest['apiPermissionFiles']:
                continue
            receipt = key+'-permissions.json'
            saved = provision.secure(ROOT/receipt)
            item = json.loads(saved)
            if (saved.decode() != backup.get(receipt) or item.get('schema') != 1
                    or item.get('phase') not in ('enabled', 'enabling', 'disabling')
                    or sha(provision.secure(api)) != item.get('api_sha256')
                    or sha(item['original'].encode()) != item.get('original_sha256')
                    or json.loads(item['original']) != dict(baseline, version=item['version'])):
                raise ValueError('Feature permission evidence changed')
            attached.append(str(api))
        if not attached or manifest != dict(baseline, apiPermissionFiles=baseline['apiPermissionFiles']+attached):
            raise ValueError('Unexpected SDK manifest')
        meta = path.stat()
        if provision.secure(path) != raw:
            raise ValueError('SDK manifest changed')
        provision.write(path, provision.encoded(baseline), stat.S_IMODE(meta.st_mode), gid=meta.st_gid)
        if json.loads(provision.secure(path)) != baseline:
            raise ValueError('SDK manifest readback failed')
        provision.refresh()

    def chooser_restart_pending(self, record, refreshed, current_boot, *, other_restart):
        """On the affected hub, load the restored registration at boot before removal."""
        import provision
        from clean_removal import boot_format
        snapshot = read_journal(ROOT/'ls2-provision-snapshot.json')
        if 'chooser_rollback_sha256' in record:
            if (not isinstance(snapshot, dict) or refreshed is not None
                    or sha(provision.encoded(snapshot)) != record['chooser_rollback_sha256']
                    or provision.snapshot_capabilities(snapshot) != provision.COMPOSITOR_CAPABILITIES):
                raise ValueError('provision_evidence_changed')
            baseline = record.get('cleanup_boot_id')
            if boot_format(baseline) != 'session' or boot_format(current_boot) != 'session':
                raise ValueError('boot_id_unavailable')
            if current_boot == baseline or other_restart:
                return True
            # The new hub read the original files at startup. A full scan here
            # would undo the benefit of the restart. Still check files on both
            # sides of the live alias probe on every attempt.
            provision.verify_embedded_activation_retired(snapshot, already_refreshed=True)
            return False

        if isinstance(snapshot, dict) and provision.snapshot_capabilities(snapshot) != provision.COMPOSITOR_CAPABILITIES:
            self.detach_chooser_features(record, snapshot)
        needs_restart = (isinstance(snapshot, dict)
                         and provision.snapshot_capabilities(snapshot) == provision.COMPOSITOR_CAPABILITIES
                         and chooser_requires_restart())
        if not other_restart or needs_restart:
            provision.verify_chooser_removal_registration(self.rpc, snapshot, refreshed=refreshed)
        if not needs_restart:
            return False
        if boot_format(current_boot) != 'session':
            raise ValueError('boot_id_unavailable')
        # A restart earlier in the removal cannot cover this rollback.
        record['cleanup_boot_id'] = current_boot
        record.pop('cleanup_verified_boot_id', None)
        record['chooser_rollback_sha256'] = sha(provision.encoded(snapshot))
        return True

    def verify_beta_rollback(self, record, snapshot):
        import provision
        from clean_removal import restored_native_schema
        # The isolated coordinator only ships updater support. Select the
        # same live alias probe using the descriptor already authenticated
        # by the restore child and rechecked against the current files.
        backup = self.ownership.store.read('routing-backup-'+record['operation'])
        if restored_native_schema(record, backup) == 4:
            return provision.verify_embedded_activation_retired(snapshot)
        return provision.verify_beta_removal_registration(self.rpc, snapshot)

    def beta_removal_snapshot(self, record):
        """A retry must not select a weaker hub probe after partial cleanup."""
        store = self.ownership.store
        backup = store.read('routing-backup-'+record['operation'])
        path = ROOT/'home-backend.json'
        raw = safe_bytes(path, uid=store.uid) if os.path.lexists(path) else None
        digest = record.get('native_restored_sha256')
        if (not isinstance(backup, dict)
                or backup.get('home-backend.json') != (raw.decode() if raw is not None else None)
                or digest is not None and (raw is None or hashlib.sha256(raw).hexdigest() != digest)):
            raise ValueError('routing_evidence_changed')
        owner = _optional_record(store, 'owner-backup-'+record['operation'])
        snapshot = read_journal(ROOT/'ls2-provision-snapshot.json')
        if owner is None and snapshot is None:
            # A fenced direct deployment can predate provision.apply entirely.
            # A missing snapshot after provisioning still cannot authorize a retry.
            if raw is not None and json.loads(raw).get('schema') == 4 and not self.interrupted_preview(record):
                raise ValueError('provision_evidence_changed')
            return None
        original = owner.get('provision') if isinstance(owner, dict) else None
        # Rollback advances only the phase of the saved registration inverse.
        if not isinstance(original, dict) or snapshot != dict(original, phase='rolled-back'):
            raise ValueError('provision_evidence_changed')
        return snapshot

    def remove_owned_registrations(self):
        devices=self.rpc('com.webos.service.eim/getAllInputStatus',{}).get('devices')
        if not isinstance(devices,list):raise ValueError('input_readback_unverified')
        if any(item.get('id')=='com.gathin.tvhome' or item.get('appId')=='com.gathin.tvhome' for item in devices):
            if self.rpc('com.webos.service.eim/deleteDevice',{'appId':'com.gathin.tvhome'}).get('returnValue') is not True:
                raise ValueError('owned_input_registration_remains')
        from clean_removal import activities as read_activities
        activities=read_activities(self)
        if not isinstance(activities,list):raise ValueError('activity_readback_unverified')
        own={'com.local.nativehome.boot':'luna://com.local.nativehome.service/tick',
             'com.gathin.tvhome.renewal.hourly':'luna://com.gathin.tvhome.renewal/tick',
             'com.cleanyourtv.root.preview.service.recovery':'luna://com.cleanyourtv.root.preview.service/boot'}
        for item in activities:
            if own.get(item.get('name'))!=item.get('callback',{}).get('method') or item.get('name') not in own:continue
            identifier=item.get('activityId')
            if type(identifier) is not int or identifier<0:raise ValueError('owned_activity_unverified')
            result=self.rpc('com.palm.activitymanager/cancel',{'activityId':identifier})
            if result.get('returnValue') is not True and result.get('errorCode')!=2:raise ValueError('owned_activity_remains')

    def retire_beta_upload(self, record):
        # The public installer copy and the original private upload have
        # different lifetimes. Keep the latter until every rollback check passes.
        proof = record.get('beta_upload')
        if proof is None:
            return
        deployment = record['fenced_components']['deploy']
        package = Path(deployment['package'])
        if (record['original']['request'] is not None
                or record['original']['components']['deploy'] != deployment
                or deployment['stage'] != 'install-submitting' or deployment['app'] != APP
                or package.parent.parent != PRIVATE_TEMP or not support_stage_path(package.parent, 'c1-root')
                or not re.fullmatch(re.escape(APP)+r'_\d{1,4}\.\d{1,4}\.\d{1,4}_all\.ipk', package.name)
                or proof['sha256'] not in record['staging_hashes']
                or record['packages'][APP]['state'] != 'absent' or 'package-removal' not in record['done']):
            raise ValueError('preview_fence_unverified')
        uid = self.ownership.store.uid
        fd = checked_store(package.parent, uid)._directory()
        try:
            try:
                info = os.stat(package.name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                return  # A previous attempt unlinked this exact member.
            if (stat.S_IMODE(os.fstat(fd).st_mode) != 0o700
                    or (info.st_dev, info.st_ino) != (proof['dev'], proof['ino'])
                    or sha(safe_bytes(package, uid=uid, require_complete=True)) != proof['sha256']
                    or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
                raise ValueError('preview_fence_unverified')
            current = os.stat(package.name, dir_fd=fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino, current.st_ctime_ns) != (info.st_dev, info.st_ino, info.st_ctime_ns):
                raise ValueError('preview_fence_unverified')
            os.unlink(package.name, dir_fd=fd)
            os.fsync(fd)
        finally:
            os.close(fd)

    def retire_clean_private(self, record):
        from clean_removal import retire_tree
        uid=self.ownership.store.uid
        volatile=Path('/tmp/clean-your-tv-root-gate')
        if os.path.lexists(volatile):
            # Current native restore has already verified unmount/stop. Refuse
            # any surviving native process before retiring its private staging.
            self.clean_quiescent(record,all_processes=True)
            retire_tree(volatile,{'gate','gate.empty1','gate.empty2'},uid=uid)
        if (('preview_removal' in record or 'preview_absence_boot' in record)
                and record['original'].get('request') is None and 'beta_upload' not in record
                and os.path.lexists(ROOT/'home-backend.json')):
            if not self.interrupted_preview(record):
                raise ValueError('preview_fence_unverified')
            package = Path(record['fenced_components']['deploy']['package'])
            info = package.lstat()
            digest = json.loads(safe_bytes(ROOT/'bundle.json', uid=uid))['files'][package.name]
            record['beta_upload'] = dict(dev=info.st_dev, ino=info.st_ino, sha256=digest)
            self.ownership.store.write('clean-removal-'+record['operation'],record)
        if 'staging_hashes' not in record:
            hashes=set()
            for root,name in ((ROOT,'bundle'),(UPDATER,'bootstrap-bundle'),(SUPERVISOR,'bootstrap-bundle')):
                if not os.path.lexists(root):continue
                saved=_optional_record(checked_store(root,uid),name)
                if saved is None:continue
                manifest=saved.get('bundle',saved)
                for filename,digest in manifest.get('files',{}).items():
                    if filename.endswith('.ipk') and isinstance(digest,str) and re.fullmatch('[a-f0-9]{64}',digest):hashes.add(digest)
            record['staging_hashes']=sorted(hashes)
            self.ownership.store.write('clean-removal-'+record['operation'],record)
        hashes=set(record['staging_hashes'])|supervisor_staging_hashes(SUPERVISOR,uid)
        if hashes!=set(record['staging_hashes']):
            record['staging_hashes']=sorted(hashes)
            self.ownership.store.write('clean-removal-'+record['operation'],record)
        roots=(ROOT,UPDATER,SUPERVISOR)
        for index,root in enumerate(roots):
            if not os.path.lexists(root):continue
            keep={'deploy.json','provision.lock'} if index==0 else {'bootstrap.json','daemon.lock','worker.lock'}
            # Fixed, dedicated component stores own their contents across releases.
            # The coordinator has already fenced writers and restored controls.
            retire_tree(root, None, keep, uid)
        for stage in Path(self.ownership.store.root).iterdir():
            if not re.fullmatch(r'request-[a-f0-9]{32}',stage.name):continue
            identifier=stage.name[8:]
            submitted=_optional_record(self.ownership.store,'submission-'+identifier)
            if not isinstance(submitted,dict) or submitted.get('operation')!=identifier:
                raise ValueError('unclassified_request_staging')
            if _optional_record(self.ownership.store,'request-'+identifier) is None:
                self.ownership.store.write('request-'+identifier,dict(operation=identifier,action=submitted['action'],
                    lease=self.operation['id'],stage='clean-removal-requested',state='recovery_required',code='clean_removal_requested'))
            retire_tree(stage,{'root','root-updater','supervisor','captured-baseline','worker.log'},uid=uid)
        for entry in record.get('support_stages',[]):
            stage=Path(entry['path'])
            if stage==self.payload:continue  # Current tail must remain available until all readbacks.
            if not os.path.lexists(stage):continue
            info=stage.lstat()
            if (info.st_dev,info.st_ino)!=(entry['dev'],entry['ino']):raise ValueError('support_stage_changed')
            retire_tree(stage,{'root','root-updater'},uid=uid)
        from observed_install import STAGING_ROOT
        if os.path.lexists(STAGING_ROOT):
            os.close(checked_store(STAGING_ROOT,uid)._directory())
            for stage in STAGING_ROOT.iterdir():
                if not re.fullmatch(r'cytv-root-install-[A-Za-z0-9_-]+',stage.name):raise ValueError('unclassified_package_staging')
                os.close(checked_store(stage,uid)._directory())
                names={p.name for p in stage.iterdir()}
                if not names:continue
                if names!={'package.ipk'} or sha(safe_bytes(stage/'package.ipk',limit=32*1024*1024,uid=uid)) not in record['staging_hashes']:
                    raise ValueError('unclassified_package_staging')
                retire_tree(stage,{'package.ipk'},uid=uid)
        # Classify by known app/path ownership, never by old success. A matching
        # filename alone is not enough to delete an unknown archive.
        archives=record.get('archives')
        discovered=[]
        if archives is not None:
            for item in archives:
                index=item.get('component')
                if type(index) is not int or index not in range(len(roots)):
                    raise ValueError('unclassified_private_archive')
                component=roots[index]
                path=Path(item['path'])
                if path.parent!=component.parent or not re.fullmatch(re.escape(component.name)+r'\.archive-[a-f0-9]{32}',path.name):
                    raise ValueError('unclassified_private_archive')
        for index,root in enumerate(roots):
            for path in sorted(root.parent.iterdir()):
                if not path.name.startswith(root.name+'.archive-'):continue
                if not re.fullmatch(re.escape(root.name)+r'\.archive-[a-f0-9]{32}',path.name):
                    raise ValueError('unclassified_private_archive')
                if archives is not None:
                    if str(path) not in {item['path'] for item in archives}:raise ValueError('unclassified_private_archive')
                    continue
                store=checked_store(path,uid)
                if index==0:
                    proof=_optional_record(store,'deploy')
                    if not isinstance(proof,dict) or proof.get('app')!=APP:
                        raise ValueError('unclassified_private_archive')
                else:
                    proof=_optional_record(store,'cytv-removal')
                    if not isinstance(proof,dict) or proof.get('archive')!=str(path):
                        raise ValueError('unclassified_private_archive')
                info=path.lstat()
                discovered.append({'component':index,'path':str(path),'dev':info.st_dev,'ino':info.st_ino})
        if archives is None:
            archives=record['archives']=discovered
            self.ownership.store.write('clean-removal-'+record['operation'],record)
        for number,item in enumerate(archives):
            path=Path(item['path'])
            if not os.path.lexists(path):continue
            info=path.lstat()
            if (info.st_dev,info.st_ino)!=(item['dev'],item['ino']):raise ValueError('private_archive_changed')
            store=checked_store(path,uid)
            backup={name:value for name in ('ls2-provision-snapshot','registration','legacy-lockdown','profile-trial')
                    if (value:=_optional_record(store,name)) is not None}
            key='archive-backup-'+record['operation']+'-'+str(number)
            previous=_optional_record(self.ownership.store,key)
            if previous is None:self.ownership.store.write(key,backup)
            # After an interrupted delete, the backup remains the original.
            elif any(previous.get(k)!=v for k,v in backup.items()):raise ValueError('owner_backup_changed')
            retire_tree(path, None, uid=uid, expected_identity=(item['dev'], item['ino']))
            path.rmdir()
            parent=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:os.fsync(parent)
            finally:os.close(parent)

        self.retire_beta_upload(record)
        record.pop('beta_upload', None)  # Drop inode proof before journal compaction.

    def current_coordinator_reader(self, args):
        """Concurrent polling cannot mutate a product or resume a request."""
        if args[-1:]==[b'']:args=args[:-1]
        try:argv=[arg.decode('utf-8') for arg in args]
        except UnicodeError:return False
        if len(argv)<4 or argv[0] not in (sys.executable,os.path.realpath(sys.executable)) or argv[1]!='-B':return False
        driver=Path(argv[2]);stage=driver.parent
        if (driver.name!='install_driver.py' or not support_stage_path(stage,'coordinator')):return False
        readonly=argv[3:] in (['inspect'], ['inspect', '--for-install'])
        if (len(argv) in (6,7) and argv[3:5]==['status','--operation']
                and re.fullmatch(r'[a-f0-9]{32}',argv[5])
                and (len(argv)==6 or argv[6]=='--verify-current')):readonly=True
        return readonly and self.current_coordinator_stage(stage)

    def clean_quiescent(self, record, all_processes=False, helpers_only=False, same_boot=False, *, checked_apps=None):
        snapshot=Path(self.ownership.store.root)/('request-'+record['original']['operation'])
        from clean_removal import APPS, PREVIOUS_COMPONENTS
        apps = APPS if checked_apps is None else checked_apps
        paths=[ROOT,UPDATER,SUPERVISOR,snapshot,Path('/tmp/clean-your-tv-root-gate')]
        paths.append(Path('/var/lib/clean-your-tv-python'))
        paths.extend(INSTALLED/'usr/palm'/kind/(app+suffix) for app in apps
                     for kind,suffix in (('applications',''),('services','.renewal' if PREVIOUS_COMPONENTS.get(app, app)=='com.gathin.tvhome' else '.service')))
        paths.extend(Path(item['path']) for item in record.get('archives',[]))
        paths.extend(Path(item['path']) for item in record.get('support_stages',[]))
        paths.extend(support_stages(self.ownership.store.uid))
        if helpers_only:
            paths=[INSTALLED/'usr/palm'/kind/(app+suffix) for app in ('com.local.nativehome','com.gathin.tvhome')
                   for kind,suffix in (('applications',''),('services','.service'),('services','.renewal'))]
            if record.get('helper_lifecycle',{}).get('native_drained') is True:
                paths=[path for path in paths if 'services' not in path.parts]
        # Classifying archive contents happens later; any process using a
        # matching private archive path still prevents cleanup in the meantime.
        prefixes=tuple(str(p).encode()+b'/' for p in paths)
        requests=(str(self.ownership.store.root)+'/request-').encode()
        mutators=(b'deploy.py',b'provision.py',b'install_driver.py',b'setup-updater.py',
                  b'setup-system-updater.py',b'system_setup.py',b'run-updater.py',b'run-system-updater.py',
                  b'engine-entry.py',b'service-entry.py')
        identities=tuple((app+suffix).encode() for app in apps for suffix in ('','.service','.renewal'))
        for process in PROC.iterdir():
            if not process.name.isdigit() or int(process.name)==os.getpid():continue
            try:args=(process/'cmdline').read_bytes().split(b'\0')
            except FileNotFoundError:
                if same_boot and process.exists():raise ValueError('live_original_worker')
                continue
            if self.current_coordinator_reader(args):continue
            argv=[arg for arg in args if arg]
            executable=b''
            try:executable=os.readlink(process/'exe').encode().removesuffix(b' (deleted)');args.append(executable)
            except FileNotFoundError:pass
            # The original supervisor dispatcher stays up until the locked
            # removal phase drains it. Only exempt its exact service command
            # from writer preflight. Worker modes and final checks stay strict.
            if not (same_boot or all_processes or helpers_only):
                code=SUPERVISOR/'code'
                entry=str(code/'service-entry.py').encode()
                if argv==[b'/usr/bin/node',str(code/'python_boot.js').encode(),str(SUPERVISOR).encode(),entry,b'service'] and executable==b'/usr/bin/node':
                    continue
                if argv and argv[1:] in ([entry,b'service'],[b'-B',entry,b'service']):
                    import python_binding
                    if (argv[0]==executable and python_binding._managed(os.fsdecode(executable)) or
                            argv[0] in (executable,b'/usr/bin/python3') and
                            re.fullmatch(rb'/usr/bin/python3(?:[.]\d+)?',executable)):
                        continue
            if same_boot or all_processes:
                if any(arg in identities for arg in argv):raise ValueError('live_original_worker')
                try:args.append(os.readlink(process/'cwd').encode())
                except FileNotFoundError:pass
            if same_boot:
                if any(re.fullmatch(rb'(?:node|python[0-9.]*)',arg.rsplit(b'/',1)[-1]) for arg in (argv[:1]+[executable])):
                    script=1
                    while script<len(argv) and argv[script] in (b'-B',b'-I',b'-u'):script+=1
                    if script>=len(argv) or not re.fullmatch(rb'/.*\.(?:js|cjs|mjs|py|pyc)',argv[script]):
                        raise ValueError('live_original_worker')
                if argv and re.fullmatch(rb'(?:sh|ash|bash|dash|zsh|ksh)',argv[0].rsplit(b'/',1)[-1]):
                    if any(any(prefix[:-1] in arg for prefix in prefixes) or any(identity in arg for identity in identities) for arg in argv[1:]):
                        raise ValueError('live_original_worker')
            args=[arg.removesuffix(b' (deleted)') for arg in args]
            if any((any(arg==prefix[:-1] or arg.startswith(prefix) for prefix in prefixes)
                    or not helpers_only and arg.startswith(requests) or any(arg.startswith((str(p)+'.archive-').encode()) for p in (ROOT,UPDATER,SUPERVISOR)))
                   and (all_processes or helpers_only or arg.rsplit(b'/',1)[-1] in mutators) for arg in args):
                raise ValueError('live_original_worker')

    def has_untracked_support(self, record):
        # Shared /tmp can contain interrupted uploads from any installer run.
        tracked = {item['path'] for item in record.get('support_stages', [])}
        return any(str(path) not in tracked and path != self.payload
                   for path in support_stages(self.ownership.store.uid))

    def routing_untouched(self, record):
        """Prove absence of CYTV routing effects, independently of firmware APIs."""
        from clean_removal import PRE_ACTIVATION, ROUTING_EVIDENCE
        deploy=(record.get('fenced_components') or {}).get('deploy') or {}
        if (record.get('routing_never_applied') is not True
                or record.get('profileless_cleanup_eligible') is not True
                or deploy.get('stage') not in PRE_ACTIVATION):return False
        backup=self.ownership.store.read('routing-backup-'+record['operation'])
        return (isinstance(backup,dict)
            and not any(name.split('/')[0] in ROUTING_EVIDENCE for name in backup)
            and not any(os.path.lexists(ROOT/name) for name in ROUTING_EVIDENCE)
            and not os.path.lexists('/var/webos-profile/override/clean-your-tv-root.json'))

    def chooser_stock_proof(self, record):
        state = self.home_chooser_state()
        if state['installed'] is not True or state['launcher_active'] is not False:
            return None
        if state['external_home'] is False:
            # Final readback may run after the private tree has been retired.
            if record.get('routes') == {'mode': 'chooser-stock'} and 'private-cleanup' in record.get('done', ()):
                return {'mode': 'chooser-stock'}
            # No-root has no Root manager receipt. Require independent proof
            # that there was no Root routing to restore, including on retries.
            if self.stock_profiles_eligible(record, chooser=True):
                return {'mode': 'chooser-profiles'}
        elif (state['external_home'] is True
              and read_journal(ROOT/'external-home.json') == {'schema': 1, 'manager': 'home-chooser'}):
            return {'mode': 'chooser-stock'}
        return None

    def stock_profiles_eligible(self, record, *, chooser=False):
        """Allow stock-profile proof without live Root Edition state."""
        from clean_removal import APPS
        from installation import Busy, JOURNALS, completed_no_root_fence

        original = record['original']
        lease = original['lease']
        if (record.get('profileless_cleanup_eligible') is not True
                or any(original[key] is not None for key in ('request', 'submission', 'removal'))):
            return False
        components = dict.fromkeys(JOURNALS)
        roots = (ROOT, UPDATER, SUPERVISOR)
        updated = chooser and lease['owner'] == 'system-update'
        supervisor = updated or (chooser and lease['owner'] == 'system-bootstrap')
        if supervisor:
            # No-root may have completed a signed update or rollback since bootstrap.
            components['system-bootstrap'] = dict(phase='complete', edition='no-root', hardware_validated=False)
            stage, journal = 'complete', 'bootstrap.json'
            if updated:
                stage, journal = lease.get('stage'), 'transaction.json'
                if stage not in ('complete', 'rolled-back'):
                    return False
                components['system-update'] = dict(phase=stage, homeResumePhase=stage, edition='no-root')
                components['system-engine'] = dict(phase='complete', edition='no-root')
                snapshots = original['components'], record.get('fenced_components')
                if any(not isinstance(item, dict) for item in snapshots) or snapshots[0] != snapshots[1]:
                    return False
                for name in ('system-update', 'system-engine'):
                    tx = snapshots[0].get(name)
                    if not isinstance(tx, dict) or any(tx.get(k) != v for k, v in components[name].items()):
                        return False
                    if record.get('audit_compacted') is not True:
                        components[name] = tx
            if (type(lease.get('schema')) is not int or lease.get('terminal') is not True
                    or lease != dict(schema=1, id=record['lease'], owner=lease['owner'],
                                     journal=journal, stage=stage, terminal=True)
                    or any(os.path.lexists(root) for root in (ROOT, UPDATER))
                    or any(snapshot != components or snapshot['system-bootstrap']['hardware_validated'] is not False
                           for snapshot in (original['components'], record.get('fenced_components')))):
                return False
            if os.path.lexists(SUPERVISOR):
                store = checked_store(SUPERVISOR, self.ownership.store.uid)
                if store.read('bootstrap') != {'phase': 'cancellation-admitted'}:
                    return False
        elif lease['owner'] == 'no-root' and lease['id'] == record['lease']:
            try:
                completed_no_root_fence(self.ownership.store, lease)
            except Busy:
                return False
            fences = {
                'deploy': (ROOT, 'deploy.json', {'provision.lock'},
                           {'version': 1, 'app': APP, 'stage': 'cancellation-admitted'}),
                'root-bootstrap': (UPDATER, 'bootstrap.json', {'daemon.lock', 'worker.lock'},
                                   {'phase': 'cancellation-admitted'}),
                'system-bootstrap': (SUPERVISOR, 'bootstrap.json', {'daemon.lock', 'worker.lock'},
                                     {'phase': 'cancellation-admitted'}),
            }
            for key, (root, marker, locks, expected) in fences.items():
                components[key] = expected
                if not os.path.lexists(root):
                    continue
                store = checked_store(root, self.ownership.store.uid)
                directory = store._directory()
                try:
                    names = set(os.listdir(directory))
                    if names - (locks | {marker}) or store.read(marker) != expected:
                        return False
                    for name in names & locks:
                        store._check(os.stat(name, dir_fd=directory, follow_symlinks=False))
                finally:
                    os.close(directory)
        elif lease['owner'] != 'clean-removal' or any(os.path.lexists(root) for root in roots):
            return False
        for snapshot in (original['components'], record.get('fenced_components')):
            if (not isinstance(snapshot, dict) or snapshot.keys() != components.keys()
                    or any(value is not None and value != components[key] for key, value in snapshot.items())):
                return False
        backup = self.ownership.store.read('routing-backup-'+record['operation'])
        expected = {'system-updater/'+name+'.json' for name in (
            'legacy-lockdown', 'registration', 'startup-hook')} if supervisor else set()
        if not isinstance(backup, dict) or backup.keys() != expected or not all(isinstance(v, str) for v in backup.values()):
            return False
        if any(os.path.lexists(path) for path in (
                '/var/webos-profile/override/clean-your-tv-root.json',
                '/var/luna-service2/manifests.d/com.cleanyourtv.root.preview.recovery.json',
                *(INIT/name for name in ('50-clean-your-tv-root', '51-clean-your-tv-root-updater',
                                         '52-clean-your-tv-system-updater')))):
            return False
        root_apps = APPS[:2] if supervisor else APPS[:3]
        return not (self.apps().intersection(root_apps) or
                    any(os.path.lexists(path) for app in root_apps for path in self.package_paths(app)))

    def compositor_stock_eligible(self, record):
        from clean_removal import ROUTING_EVIDENCE, restored_native_schema
        proof = record.get('routes')
        retained_proof = isinstance(proof, dict) and proof.get('mode') == 'stock-compositor'
        if retained_proof and proof.get('settings_absent') is True and not self.stock_profiles_eligible(record):
            return False
        if not retained_proof and (self.payload is None or not (self.payload/'root/runtime/c1_keyfilter.py').is_file()):return False
        backup=self.ownership.store.read('routing-backup-'+record['operation'])
        schema=restored_native_schema(record,backup)
        if schema is not None:
            native='c1-gate' if schema==1 else 'c1-keyfilter'
            selection=ROOT/'home-backend.json'
            if os.path.lexists(selection):
                if safe_bytes(selection,uid=self.ownership.store.uid).decode()!=backup['home-backend.json']:return False
            elif os.path.lexists(ROOT/native):return False
            return (not any(os.path.lexists(ROOT/name) for name in ROUTING_EVIDENCE
                            if name not in ('home-backend.json',native))
                    and not os.path.lexists('/var/webos-profile/override/clean-your-tv-root.json'))
        return (record.get('profileless_cleanup_eligible') is True and isinstance(backup,dict)
            and not any(name.split('/')[0] in ROUTING_EVIDENCE for name in backup)
            and not any(os.path.lexists(ROOT/name) for name in ROUTING_EVIDENCE)
            and not os.path.lexists('/var/webos-profile/override/clean-your-tv-root.json'))

    def compositor_stock(self, record, *, retire_orphan=False, capture_missing_settings=False):
        proof = record.get('routes')
        if (self.payload is None or capture_missing_settings
                or isinstance(proof, dict) and proof.get('settings_absent') is True):
            mode = 'capture-stock-proof' if capture_missing_settings else 'stock-proof'
            result=subprocess.run(['/usr/bin/node',str(Path(__file__).parent/'cleanup_tail.js'),
                mode,record['operation'],'-','-1','-1','-1','-',record['removal']],
                stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
            try:
                result.check_returncode()
            except subprocess.CalledProcessError as error:
                if result.returncode == 1 and len(result.stdout) <= 4096:
                    from installation import cleanup_readback_details, home_conflict_details
                    try:
                        reply = json.loads(result.stdout)
                    except (ValueError, RecursionError):
                        reply = None
                    if (isinstance(reply, dict) and reply.get('operation') == record['operation']
                            and reply.get('removal') == record['removal']):
                        if reply.get('cleanup_error') == 'cleanup-readback-unavailable':
                            detail = cleanup_readback_details(reply.get('cleanup_readback'))
                            if detail:
                                error.cleanup_readback = detail['cleanup_readback']
                        elif reply.get('cleanup_error') == 'route-changed':
                            detail = home_conflict_details(reply.get('home_conflict_paths'))
                            if detail:
                                error.home_conflict_paths = detail['home_conflict_paths']
                raise
            return json.loads(result.stdout)['routes']
        option = ',retire_orphan=True' if retire_orphan else ''
        program=('import sys,json;sys.path.insert(0,'+repr(str(self.payload/'root-updater'))+');'
                 'from clean_removal import compositor_stock_report;'
                 'reply=compositor_stock_report('+repr(str(self.payload/'root'))+option+');'
                 'print(json.dumps(reply),flush=True);sys.exit(0 if reply["returnValue"] is True else 1)')
        return self.cleanup_child(program)['result']

    def cleanup_child(self, program):
        import deploy
        try:
            return deploy.command([sys.executable,'-I','-B','-c',program])
        except subprocess.CalledProcessError as error:
            # A failed current child can report diagnostic context, never proof.
            try:
                if error.returncode == 1 and isinstance(error.stdout,(str,bytes)) and len(error.stdout)<=8192:
                    reply=json.loads(error.stdout)
                    if isinstance(reply,dict) and reply.get('returnValue') is False:
                        from install_driver import cleanup_probe_details
                        error.cleanup_probe=cleanup_probe_details(reply.get('cleanup_probe'))
            except (ValueError,TypeError,RecursionError):pass
            raise

    def preserve_routing_inverse(self, record):
        # Exact finite data-only inverse records, captured before restore can
        # consume them. Credentials, executable trees and mutable preferences
        # are deliberately excluded from these genuine owner backups.
        key='routing-backup-'+record['operation']
        if _optional_record(self.ownership.store,key) is not None:return
        backup={}
        for name in ('profile-trial.json','persistent-intent.json','persistent-binding.json','boot-continuation.json',
                     'profile-candidate.stage','native-input.json','home-backend.json','c1-gate/active',
                     'c1-keyfilter/ownership.json','c1-keyfilter/pending.json',
                     'startup-hook.json','startup-hook.previous.json','system-permissions.json',
                     'firmware-permissions.json','theme-receiver-permissions.json','wallpaper-media-permissions.json','weather-permissions.json'):
            path=ROOT/name
            if os.path.lexists(path):backup[name]=safe_bytes(path,uid=self.ownership.store.uid).decode('utf-8')
        for prefix,root in (('root-updater',UPDATER),('system-updater',SUPERVISOR)):
            for name in ('registration.json','legacy-lockdown.json','startup-hook.json','startup-hook.previous.json'):
                path=root/name
                if os.path.lexists(path):backup[prefix+'/'+name]=safe_bytes(path,uid=self.ownership.store.uid).decode('utf-8')
        self.ownership.store.write(key,backup)

    def retire_current_support(self):
        if self.payload is None:return
        from clean_removal import retire_tree
        retire_tree(self.payload,{'root','root-updater'},uid=self.ownership.store.uid)

    def prepare_clean_install(self, record):
        """Move only verified minimal fences; their original inodes survive.

        Called after the new product lease is durable under the same mutex.
        Historical request tombstones remain at their original lookup paths.
        """
        from installation import archive_component_fences, component_locks
        with component_locks((ROOT,UPDATER,SUPERVISOR),self.ownership.store.uid):
            self.verify_clean(record)
            archive_component_fences(self.ownership.store,record,self.operation['id'],(ROOT,UPDATER,SUPERVISOR))

    def finish_clean_tail(self, record):
        """Transfer final runtime cleanup to Node with the same inherited flock."""
        saved=_optional_record(self.ownership.store,'clean-removal-'+record['operation'])
        current=self.ownership.status()
        if saved and saved.get('final_fence') is not None:
            # A completed destructive goal has no authority over later files.
            # Its supported retry is the current coordinator/Node readback.
            raise ValueError('completed_removal_readback_required')
        if (not current or current['owner']!='clean-removal'
                or current['journal']!='product-'+record['operation']+'.json'
                or current['id']!=record['lease']):
            raise ValueError('original_removal_required')
        import python_binding, fcntl
        from clean_removal import retire_tree
        runtime=python_binding.MANAGED_ROOT/python_binding.ARCHIVE_SHA256
        directory=checked_store(python_binding.MANAGED_ROOT,self.ownership.store.uid)._directory() if os.path.lexists(python_binding.MANAGED_ROOT) else None
        promotion=None
        try:
            # This is the existing Python promotion mutex, retained across every
            # cleanup/reinstall. Creating its first inode here precedes effects.
            if directory is not None:
                promotion=os.open('.install.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600,dir_fd=directory)
                self.ownership.store._check(os.fstat(promotion))
                fcntl.flock(promotion,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.clean_quiescent(record,all_processes=True)
            for name in os.listdir(directory) if directory is not None else ():
                if name in (python_binding.ARCHIVE_SHA256,'.install.lock'):continue
                if not re.fullmatch(r'\.stage-[A-Za-z0-9]{6,32}',name):raise ValueError('unclassified_runtime_staging')
                stage=python_binding.MANAGED_ROOT/name
                retire_tree(stage,{'tree','runtime.tar.gz'},uid=self.ownership.store.uid)
                stage.rmdir();os.fsync(directory)
            # Authenticate the interpreter actually in use. An unused managed
            # tree is owned data to retire, not code we are about to execute.
            if runtime in Path(sys.executable).parents or runtime.resolve() in Path(sys.executable).resolve().parents:
                python_binding._runtime(str(runtime/'bin/python3.13'))
            if 'runtime_cleanup' not in record:
                files={};digest=None
                if os.path.lexists(runtime):
                    raw,inventory=python_binding._runtime_inventory(str(runtime/'bin/python3.13'))
                    files=dict(inventory['files']);files['.cytv-runtime.json']=sha(raw);digest=sha(raw)
                record['runtime_cleanup']={'root':str(runtime),'files':files,'inventory_sha256':digest,
                                           'promotion_required':promotion is not None,'boot_retirement_started':False}
            record['runtime_cleanup']['parent_pid']=os.getpid()
            record['stage']='private-cleanup';record['state']='recovery_required'
            record['result']['private_cleanup_verified']=False
            # Never walk, rename or unlink a boot directory beneath a writable
            # nonsticky parent. Keep the interpreter and the original locks'
            # identities until the volatile entry has disappeared naturally.
            if os.path.lexists(TEMP/'clean-your-tv-root-boot') and volatile_purge_required():
                record['runtime_cleanup']['wait_for_volatile_boot']=True
                record['runtime_cleanup'].pop('parent_pid',None)
                self.ownership.store.write('clean-removal-'+record['operation'],record)
                return volatile_restart()
            self.ownership.store.write('clean-removal-'+record['operation'],record)
            source=safe_bytes(self.payload/'root-updater/cleanup_tail.js',uid=self.ownership.store.uid)
            self.cleanup_tail_started=True
            descriptors=(self.ownership.fd,promotion if promotion is not None else -1,self.ownership.store.lock_fd)
            gate_hash='-'
            result=subprocess.run(['/usr/bin/node','-e',CLEAN_TAIL_STDIN,'cytv-cleanup-tail','finish',record['operation'],'-',*map(str,descriptors),gate_hash,record['removal']],input=source,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180,pass_fds=tuple(fd for fd in descriptors if fd>=0),
                env={key:value for key,value in os.environ.items() if key not in ('NODE_OPTIONS','NODE_PATH')})
            reply=json.loads(result.stdout)
            if reply.get('operation')!=record['operation'] or reply.get('removal')!=record['removal']:raise ValueError('cleanup_tail_unconfirmed')
            if result.returncode:
                code=reply.get('cleanup_error','cleanup-guard-failed')
                if not isinstance(code,str) or not re.fullmatch('[a-z][a-z0-9-]{0,63}',code):code='cleanup-guard-failed'
                sys.stderr.write('CYTV_CLEAN_TAIL: '+code+'\n')
            return reply
        finally:
            if promotion is not None:os.close(promotion)
            if directory is not None:os.close(directory)

    def support_inventory(self, root):
        os.close(checked_store(root,self.ownership.store.uid)._directory())
        result={}
        def scan(directory,prefix=''):
            import stat
            for entry in directory.iterdir():
                name=prefix+entry.name
                info=entry.lstat()
                if stat.S_ISDIR(info.st_mode):
                    os.close(checked_store(entry,self.ownership.store.uid)._directory())
                    result[name+'/']=None
                    scan(entry,name+'/')
                else:result[name]=sha(safe_bytes(entry,uid=self.ownership.store.uid))
        scan(root)
        return result

    def current_coordinator_stage(self, path):
        """Recognize complete copies of the current host-verified support only."""
        from coordinator_inventory import BUNDLED_FILES
        source=Path(__file__).resolve().parent
        try:
            manifest=source/'bundle.json'
            manifest_digest=None
            if os.path.lexists(manifest):
                raw_manifest=safe_bytes(manifest,uid=self.ownership.store.uid)
                manifest_digest=sha(raw_manifest)
                expected=json.loads(raw_manifest)['files']
                expected={name:digest for name,digest in expected.items() if not name.endswith('.ipk')}
                for name,digest in tuple(expected.items()):
                    if sha(safe_bytes(source/name,uid=self.ownership.store.uid))!=digest:return False
                    for parent in Path(name).parents:
                        if str(parent)!='.':expected[str(parent)+'/']=None
            else:expected=self.support_inventory(source)
            if not set(BUNDLED_FILES)<=set(expected) or any(name.endswith('.ipk') or '__pycache__' in name.split('/') for name in expected):return False
            actual=self.support_inventory(path)
            if actual==expected:return True
            if manifest_digest is not None:
                expected['bundle.json']=manifest_digest
                return actual==expected
            return False
        except (OSError,ValueError,KeyError,TypeError):return False

    def _completed_stock_routes(self):
        from clean_removal import STOCK_HOME
        settings = self.rpc('com.webos.settingsservice/getSystemSettings',
                            {'category': 'general', 'keys': ['defaultApps']})
        values = settings.get('settings')
        defaults = values.get('defaultApps') if isinstance(values, dict) else None
        if (settings.get('returnValue') is not True or not isinstance(defaults, dict)
                or 'home' not in defaults or defaults['home'] not in (STOCK_HOME, None, '')):
            raise ValueError('restored_routes_changed')
        reply = self.rpc('com.webos.service.systemprofile/getProfiles',
                         {'names': ['defaultApps', 'idleApp'], 'subscribe': False})
        try:
            profiles = reply['profiles']
            if (reply.get('returnValue') is not True or profiles['defaultApps']['categories']['home'] != STOCK_HOME
                    or profiles['idleApp']['appId'] != STOCK_HOME):
                raise ValueError('restored_routes_changed')
        except (KeyError, TypeError) as error:
            raise ValueError('restored_routes_changed') from error
        if defaults['home'] == STOCK_HOME:
            return [STOCK_HOME] * 3
        state = self.home_chooser_state()
        if (profiles['idleApp'].get('support') is not True or state.get('installed') is not True
                or state.get('launcher_active') is not False or state.get('external_home') is not False):
            raise ValueError('restored_routes_changed')
        if os.path.lexists(ROOT):
            marker = checked_store(ROOT, self.ownership.store.uid).read('deploy')
            if (marker != {'version': 1, 'app': APP, 'stage': 'cancellation-admitted'}
                    or type(marker['version']) is not int):
                raise ValueError('restored_routes_changed')
        return {'mode': 'chooser-stock'}

    def verify_clean(self, record, *, check_routes=True):
        from clean_removal import verified_restart
        if record.get('cleanup_without_restart') is not True and not verified_restart(record):
            raise ValueError('restart_required')
        from clean_removal import APPS, PREVIOUS_COMPONENTS, routes, validate_package_receipts
        validate_package_receipts(record)
        # Recheck both the recorded identities and every current package.
        checked = set(APPS).union(record['packages'])
        homes = {app for app in checked if PREVIOUS_COMPONENTS.get(app, app) == 'com.gathin.tvhome'}
        roots = {app for app in checked if PREVIOUS_COMPONENTS.get(app, app) == APP}
        recovery = {app+'.service.recovery' for app in roots}
        present = self.apps()
        self.require_no_root_overlay_absent(present)
        if present.intersection(checked):raise ValueError('project_apps_remain')
        for app in checked:self.absent(app)
        if check_routes:
            from provision import completed_stock_cleanup
            previous = record
            if record.get('routes') == {'mode': 'chooser-stock'} and record.get('stage') == 'verified-clean':
                # prepare_clean_install rechecks the inspected copy under the component locks.
                # Never downgrade a triple's live checks to the ordinary Chooser path.
                saved = self.ownership.store.read('clean-removal-' + record['operation'])
                if saved != record:
                    if (not isinstance(saved, dict) or not completed_stock_cleanup(saved)
                            or dict(saved, routes=record['routes']) != record):
                        raise ValueError('restored_routes_changed')
                    previous = saved
            if (completed_stock_cleanup(previous) and not self.routing_untouched(previous)
                    and not self.compositor_stock_eligible(previous)):
                current_routes = self._completed_stock_routes()
                if previous is not record and current_routes != record['routes']:
                    raise ValueError('restored_routes_changed')
            else:
                current_routes = routes(self, record)
                if current_routes != record.get('routes') and current_routes != {'mode':'never-applied'}:
                    raise ValueError('restored_routes_changed')
        for name in ('50-clean-your-tv-root','51-clean-your-tv-root-updater','52-clean-your-tv-system-updater'):
            if os.path.lexists(INIT/name):raise ValueError('startup_remains')
        manifests = ['/var/luna-service2/manifests.d/'+app+'.recovery.json'
                     for app in roots]
        for name in manifests + ['/var/webos-profile/override/clean-your-tv-root.json']:
            if os.path.lexists(name):raise ValueError('owned_registration_remains')
        private=self.shared_cleanup('inventory',record)
        if private['present']:raise ValueError('no_root_private_cleanup_required')
        for folder in ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d','groups.d'):
            directory=BUS/folder
            if not os.path.lexists(directory):continue
            os.close(self.ownership.store._walk(str(directory)))
            if any(p.name.startswith(tuple(app+'.' for app in checked)) for p in directory.iterdir()):
                raise ValueError('owned_registration_remains')
        for index,root in enumerate((ROOT,UPDATER,SUPERVISOR)):
            if not os.path.lexists(root):continue
            allowed={'deploy.json','provision.lock'} if index==0 else {'bootstrap.json','daemon.lock','worker.lock'}
            os.close(checked_store(root,self.ownership.store.uid)._directory())
            if set(p.name for p in root.iterdir())-allowed:raise ValueError('private_members_remain')
        from clean_removal import activities as read_activities
        activities=read_activities(self)
        if (not isinstance(activities,list) or any(not isinstance(item,dict)
                or item.get('name') in recovery
                or str(item.get('callback',{}).get('method','')).startswith(tuple('luna://'+app+('.renewal/' if app in homes else '.service/') for app in checked)) for item in activities)):
            raise ValueError('owned_activity_remains')
        devices=self.rpc('com.webos.service.eim/getAllInputStatus',{}).get('devices')
        input_owners = homes | roots
        input_ids = input_owners | {'MVPD_IP-' + app for app in input_owners}
        if not isinstance(devices,list) or any(not isinstance(d, dict) or d.get('id') in input_ids
                                               or d.get('appId') in input_owners for d in devices):
            raise ValueError('owned_input_registration_remains')
        self.clean_quiescent(record, all_processes=True, checked_apps=checked,
                             same_boot=record.get('cleanup_without_restart') is True)
        if check_routes:
            # Inspection uses the current readback. Keep the durable predecessor unchanged.
            record['routes'] = current_routes
        return True

    def archive_proof(self,path):
        value=read_journal(Path(path)/'cytv-removal.json')
        return isinstance(value,dict) and value.get('phase')=='disabled' and value.get('archive')==path

    def remove(self, checkpoint, resume=False):
        import deploy,time,uuid
        from observed_install import remove
        ownership=self.ownership;lease=ownership.status()
        if lease is None or lease['owner']!='product' or lease['id']!=self.operation['id']:raise ValueError('product_lease_required')
        journal=ownership.store;name='removal-'+lease['id'];record=journal.read(name)
        if record is not None and not resume:raise ValueError('removal_already_started')
        if record is None:
            record={'schema':1,'root_updater_archive':str(UPDATER)+'.archive-'+uuid.uuid4().hex,
                    'system_updater_archive':str(SUPERVISOR)+'.archive-'+uuid.uuid4().hex,'removals':{},'done':[]}
            journal.write(name,record)
        if record.get('schema')!=1 or not isinstance(record.get('done'),list) or not isinstance(record.get('removals'),dict):raise ValueError('unknown_removal_journal')
        def save(stage):record['stage']=stage;journal.write(name,record);checkpoint(stage)
        def step(label,fn):
            if label not in record['done']:
                save(label);result=fn();record['done'].append(label);journal.write(name,record);return result
        idle=self.rpc('com.webos.appInstallService/status',{'subscribe':True})
        if idle.get('status',{}).get('apps')!=[]:raise ValueError('installer_not_idle')
        current=self.apps();legacy='com.cleanyourtv.updater';home='com.gathin.tvhome';helper='com.local.nativehome';supervisor='com.cleanyourtv.system.updater'
        if 'initial_apps' not in record:
            record['initial_apps']=sorted(current);record['system_needed']=supervisor in current or os.path.lexists(SUPERVISOR);journal.write(name,record)
        apps=set(record['initial_apps'])
        # Authenticate the retained executable closure before disabling updaters.
        # root_remove validates it again immediately before invocation.
        if APP in current:self.validate_root_driver()
        if legacy in current:
            status=self.legacy_status().get('result')
            if not isinstance(status,dict) or 'transaction' not in status:raise ValueError('legacy_updater_unknown')
            tx=status['transaction']
            if tx is not None and (not isinstance(tx,dict) or tx.get('status') not in ('complete','rolled-back')):raise ValueError('legacy_update_pending')
        self.close_running_ribbons(current)
        def system_disable():
            if not os.path.lexists(SUPERVISOR) and self.archive_proof(record['system_updater_archive']):return
            self.cleanup('system_updater','status',record['system_updater_archive'])
            if self.cleanup('system_updater','disable',record['system_updater_archive']).get('disabled') is not True:raise ValueError('supervisor_disable_unconfirmed')
        if record['system_needed']:step('supervisor-disable',system_disable)
        def root_updater_disable():
            if self.cleanup('root_updater','disable',record['root_updater_archive']).get('disabled') is not True:raise ValueError('root_updater_disable_unconfirmed')
        step('root-updater-disable',root_updater_disable)
        def root_remove():
            if APP not in apps:self.absent(APP);return
            proof=self.root_journal()
            phase=proof.get('stage') if isinstance(proof,dict) else None
            if phase=='uninstalled-state-retained':
                self.absent(APP);return
            if phase=='remove-observed':
                from installation import terminal_removal
                evidence=proof.get('evidence')
                if proof.get('app')!=APP or proof.get('version')!=1 or not terminal_removal(evidence,APP):raise ValueError('root_removal_terminal_unknown')
                deploy.verify_removed(evidence)
                deploy.write_stage('uninstalled-state-retained',evidence=evidence,**({'provisioning_not_started':True} if proof.get('provisioning_not_started') is True else {}));return
            if phase=='remove-submitting':raise ValueError('root_removal_terminal_unknown')
            self.validate_root_driver()
            result=deploy.uninstall()
            if result.get('removed')!=APP:raise ValueError('root_remove_unconfirmed')
        step('root-remove-submitting',root_remove);self.absent(APP)
        if helper in current:step('helper-disable',lambda:self.rpc(helper+'.service/disable',{}))
        def restore_home():
            if home in current:
                self.rpc('com.webos.service.eim/deleteDevice',{'appId':home})
                devices=self.rpc('com.webos.service.eim/getAllInputStatus',{}).get('devices')
                if not isinstance(devices,list) or any(d.get('id')==home or d.get('appId')==home for d in devices):raise ValueError('legacy_input_registration_remains')
            self.rpc('com.webos.applicationManager/launch',{'id':'com.webos.app.home'})
        step('restore-home',restore_home);step('legacy-permissions',lambda:self.cleanup('legacy_permissions'))
        from clean_removal import APPS
        for app in ('com.cleanyourtv.root.updater',legacy,helper,home,supervisor) + APPS[6:]:
            previous=record['removals'].get(app)
            if previous is not None:
                if previous.get('state')=='submitted':raise ValueError('package_removal_terminal_unknown')
                if previous.get('state') not in ('terminal','absent-before-submission'):raise ValueError('unknown_package_removal_receipt')
                if previous['state']=='terminal':
                    from installation import terminal_removal
                    if not terminal_removal(previous.get('evidence'),app):raise ValueError('package_removal_terminal_unknown')
                self.absent(app,previous.get('evidence'));continue
            if app in apps:
                record['removals'][app]={'state':'submitted'};save('package-remove-submitting')
                terminal=remove(app,timeout=150)
                record['removals'][app]={'state':'terminal','evidence':terminal};save('package-remove-terminal')
                self.absent(app,terminal)
            else:
                self.absent(app);record['removals'][app]={'state':'absent-before-submission'};journal.write(name,record)
        step('app-permissions',lambda:self.cleanup('app_permissions'))
        def root_archive():
            result=self.cleanup('root_updater','finalize',record['root_updater_archive'])
            if result.get('removed') is not True:raise ValueError('root_updater_cleanup_incomplete')
            record['updater_archive']=result.get('archive');journal.write(name,record)
        step('root-updater-archive',root_archive)
        def system_archive():
            if not os.path.lexists(SUPERVISOR) and self.archive_proof(record['system_updater_archive']):return
            if self.cleanup('system_updater','archive',record['system_updater_archive']).get('removed') is not True:raise ValueError('supervisor_cleanup_incomplete')
        if record['system_needed']:step('supervisor-archive',system_archive)
        save('removal-readback');self.verify_removed()
        if os.path.lexists(ROOT):
            deadline=time.monotonic()+60
            while self.cleanup('root_archive','inspect').get('busy') is not False:
                if time.monotonic()>=deadline:raise ValueError('old_root_processes_running_restart_required')
                time.sleep(1)
        save('removal-verified')
        return {'removed':True,'applications_services_startup_removed':True,'recovery_retained':str(ROOT),'updater_archive':record.get('updater_archive'),'system_updater_archive':record['system_updater_archive'] if record['system_needed'] else None}

    def verify_removed(self):
        from clean_removal import APPS as apps
        if self.apps().intersection(apps): raise ValueError('project_apps_remain')
        for app in apps: self.absent(app)
        paths=['/var/lib/webosbrew/init.d/'+n for n in ('50-clean-your-tv-root','51-clean-your-tv-root-updater','52-clean-your-tv-system-updater')]
        paths+=['/var/luna-service2/manifests.d/com.cleanyourtv.root.preview.recovery.json','/var/webos-profile/override/clean-your-tv-root.json']
        if any(os.path.lexists(p) for p in paths): raise ValueError('project_routing_remains')
        for folder in ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d'):
            if any(p.name.startswith(tuple(a+'.' for a in apps)) for p in (Path('/var/luna-service2-dev')/folder).iterdir()):
                raise ValueError('project_bus_registration_remains')
        settings=self.rpc('com.webos.settingsservice/getSystemSettings',{'category':'general','keys':['defaultApps']})
        profiles=self.rpc('com.webos.service.systemprofile/getProfiles',{'names':['defaultApps','idleApp'],'subscribe':False})['profiles']
        routes=(settings['settings']['defaultApps']['home'],profiles['defaultApps']['categories']['home'],profiles['idleApp']['appId'])
        if routes!=('com.webos.app.home',)*3: raise ValueError('lg_home_routing_unconfirmed')
