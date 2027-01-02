#!/usr/bin/python3
"""Root activation, status, restore, boot recovery and diagnostic trials."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import tempfile
import time
import uuid
import device_adapter as d
from transport import call as luna, root_restore_failure_details


def gate_backend():
    """Normal bundles do not ship the experimental adapter."""
    evidence = any(os.path.lexists(d.STATE / name) for name in
                   ('home-backend.json', 'c1-gate', 'c1-keyfilter', 'runtime/c1-home-gate', 'runtime/c1-keyfilter-guard', 'runtime/c1_gate.py', 'runtime/c1_keyfilter.py'))
    if not evidence and not (Path(__file__).parent / 'c1_gate.py').is_file():
        return None
    import c1_gate
    selected = c1_gate.selection(d.STATE, d.EXPECTED_UID)
    if evidence and selected is None:
        raise ValueError('Experimental Home recovery evidence requires its valid backend descriptor')
    return c1_gate if selected is not None else None



def repair_sdk_permissions(installed='/media/developer/apps',states=None,uid=0,version=None):
    """Explicit, lock-held hardening; private writer bytes select every own leaf."""
    import hashlib,os,stat
    from pathlib import Path
    from package_identity import ROOT,inventory,identity
    from package_data import read_verified
    installed=Path(installed)
    expected=inventory(ROOT,states=states,uid=uid)
    info=identity(ROOT,states=states,installed=installed,uid=uid,full=True)
    if info['version']!=version:raise ValueError('Repair version differs from protected manifest')
    files={installed/name:digest for name,digest in expected.items()}
    roots={installed/'usr/palm'/kind/(ROOT+suffix) for kind,suffix in (('applications',''),('services','.service'),('packages',''))}
    directories=set()
    for path in files:
        for parent in path.parents:
            if any(parent==root or root in parent.parents for root in roots):directories.add(parent)
    # Only directories required by the authenticated package may be hardened.
    children={path:{other.name for other in set(files)|directories if other.parent==path} for path in directories}
    fds={};owned={};repaired=0
    def binding(s):return s.st_dev,s.st_ino
    def valid(s,isdir):
        if (not (stat.S_ISDIR(s.st_mode) if isdir else stat.S_ISREG(s.st_mode)) or s.st_uid!=uid
                or s.st_mode&0o7000 or not isdir and s.st_nlink!=1):raise ValueError('Unsafe own package repair path')
    def directory(path):
        if path in fds:return fds[path]
        if path.parent==path:fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        else:fd=os.open(path.name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory(path.parent))
        fds[path]=fd
        if path in directories:valid(os.fstat(fd),True);owned[path]=(fd,True)
        return fd
    def verify():
        for path,fd in fds.items():
            if binding(path.lstat())!=binding(os.fstat(fd)):raise ValueError('Package repair path replaced')
        for path,(fd,isdir) in owned.items():
            valid(os.fstat(fd),isdir)
            if isdir:
                if set(os.listdir(fd))!=children[path]:raise ValueError('Unknown own package entries')
            else:
                os.lseek(fd,0,os.SEEK_SET);digest=hashlib.sha256();size=0
                while True:
                    raw=os.read(fd,65536)
                    if not raw:break
                    size+=len(raw)
                    if size>32*1024*1024:raise ValueError('Oversized repair file')
                    digest.update(raw)
                if digest.hexdigest()!=files[path]:raise ValueError('Own package bytes changed')
    try:
        for path in sorted(directories,key=lambda p:len(p.parts)):directory(path)
        for path,digest in files.items():
            read_verified(path,sha256=digest,installed=installed,uid=uid,limit=32*1024*1024)
            fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory(path.parent));fds[path]=fd;owned[path]=(fd,False)
        verify()  # No chmod before the entire package and directory inventory pass.
        for path,(fd,isdir) in sorted(owned.items(),key=lambda item:(not item[1][1],len(item[0].parts))):
            if any(binding(p.lstat())!=binding(os.fstat(f)) for p,f in fds.items()):raise ValueError('Package repair path replaced')
            current=os.fstat(fd);valid(current,isdir);mode=stat.S_IMODE(current.st_mode)
            if mode&0o022:os.fchmod(fd,mode&~0o022);os.fsync(fd);repaired+=1
        verify()
        if inventory(ROOT,states=states,uid=uid)!=expected:raise ValueError('Private package publication changed')
        return {'repaired':repaired,'version':info['version']}
    finally:
        for fd in reversed(list(fds.values())):os.close(fd)


def firmware_access(root='/var/lib/clean-your-tv-root', base='/var/luna-service2-dev', installed='/media/developer/apps/usr/palm', installation='/var/lib/clean-your-tv-installation', enable=True, lock_product=True, refresh=None, uid=0, automatic=False, repair=None, feature='firmware'):
    """Attach fixed feature APIs; retain legacy ACLs and updater contracts."""
    import contextlib, fcntl, hashlib, json, os, re, stat, subprocess, tempfile
    from pathlib import Path
    root,base,installed,installation=map(Path,(root,base,installed,installation))
    app='com.cleanyourtv.root.preview';service=app+'.service';group=service+'.control'
    # Keep historical receiver receipts byte-compatible. Media is a separate
    # attachment, admitted only by the independently protected private worker.
    features={
        'firmware':('homebrew-configuration','firmware-permissions',['org.webosbrew.hbchannel.service/getConfiguration','org.webosbrew.hbchannel.service/setConfiguration']),
        'theme-receiver':('theme-receiver','theme-receiver-permissions',[service+'/'+name for name in ('themeReceiverStart','themeReceiverStatus','themeReceiverRead','themeReceiverStop')]),
        'wallpaper-media':('wallpaper-media','wallpaper-media-permissions',[service+'/'+name for name in ('wallpaperCacheStart','wallpaperCacheWrite','wallpaperCacheCommit','wallpaperCacheKeepAlive','wallpaperCacheStop')]),
        'weather':('weather','weather-permissions',[service+'/weatherForecast',service+'/weatherForecastCancel'])}
    if feature not in features or repair is not None and feature!='firmware':raise ValueError('Invalid permission feature')
    filename,receipt_name,methods=features[feature]
    api=root/'permissions'/(filename+'.api.json');receipt=root/(receipt_name+'.json')
    manifest=base/'manifests.d'/(app+'.json')
    def digest(raw):return hashlib.sha256(raw).hexdigest()
    def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    content=encoded({group:methods})
    sdk_containers={Path(p) for p in ('/media/developer','/media/developer/apps','/media/developer/apps/usr','/media/developer/apps/usr/palm','/media/developer/apps/usr/palm/applications')}
    def directories(path,sdk=False):
        for parent in (path,*path.parents):
            info=parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0,uid) or (info.st_mode&0o022 and not (sdk and parent in sdk_containers)):raise ValueError('Unsafe firmware permission directory')
    def secure(path,sdk=False):
        directories(path.parent,sdk)
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or info.st_nlink!=1 or info.st_mode&0o022 or info.st_size>4194304:raise ValueError('Unsafe firmware permission evidence')
            return stream.read(4194305)
    def read(path):return json.loads(secure(path))
    def atomic(path,data,mode=0o600,owner=None):
        fd,name=tempfile.mkstemp(prefix='.firmware-',dir=path.parent)
        try:
            with os.fdopen(fd,'wb') as stream:
                if owner is not None:os.fchown(stream.fileno(),*owner)
                os.fchmod(stream.fileno(),mode);stream.write(data);stream.flush();os.fsync(stream.fileno())
            os.replace(name,path);sync(path.parent)
        finally:
            if os.path.lexists(name):os.unlink(name)
    def sync(path):
        fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    def lock(path):
        fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or info.st_nlink!=1 or info.st_mode&0o077:os.close(fd);raise ValueError('Unsafe firmware permission lock')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BaseException:os.close(fd);raise
        return fd
    if type(enable) is not bool or repair is not None and (not enable or automatic or not callable(repair)):raise ValueError('Invalid firmware permission action')
    for path in (root,base,installation):directories(path)
    directories(installed,sdk=True)
    with contextlib.ExitStack() as locks:
        if lock_product:
            fd=lock(installation/'ownership.lock');locks.callback(os.close,fd)
            lease=read(installation/'operation.json') if os.path.lexists(installation/'operation.json') else None
            if lease is not None and (not isinstance(lease,dict) or set(lease)!={'schema','id','owner','journal','stage','terminal'} or type(lease['schema']) is not int or lease['schema']!=1 or lease['terminal'] is not True or not isinstance(lease['id'],str) or not re.fullmatch('[a-f0-9]{32}',lease['id']) or any(not isinstance(lease[k],str) or not re.fullmatch('[a-zA-Z0-9_.-]{1,128}',lease[k]) for k in ('owner','journal','stage'))):raise ValueError('Installation or recovery is pending')
        fd=lock(root/'firmware-permissions.lock');locks.callback(os.close,fd)
        journals=[(root/'deploy.json','stage',{'installed-recovery-only'}),(root/'profile-trial.json','state',{'restored'})]
        for folder in ('clean-your-tv-root-updater','clean-your-tv-system-updater'):
            state=root.parent/folder
            journals.extend(((state/'bootstrap.json','phase',{'complete'}),(state/'transaction.json','phase',{'complete','rolled-back','aborted'})))
            if os.path.lexists(state/'cytv-removal.json'):raise ValueError('Removal is pending')
        if lock_product:
            for path,field,finished in journals:
                if not os.path.lexists(path):continue
                value=read(path)
                if not isinstance(value,dict) or value.get(field) not in finished:raise ValueError('Component recovery is pending')
                if path.name=='transaction.json' and value.get('homeResumePhase')!=value.get('phase'):raise ValueError('Home restoration is pending')
            if any(os.path.lexists(root/name) for name in ('update-block.json','cytv-removal.json')):raise ValueError('Root recovery is pending')
        proof=read(root/'recovery-provision.json')
        if not isinstance(proof,dict) or proof.get('version')!=1 or proof.get('mode')!='recovery-only' or not isinstance(proof.get('files'),dict) or not proof['files']:raise ValueError('Missing Root recovery proof')
        for name,expected in proof['files'].items():
            path=Path(name)
            if not path.is_absolute() or '..' in path.parts or root not in path.parents or not isinstance(expected,str) or not re.fullmatch('[a-f0-9]{64}',expected) or digest(secure(path))!=expected:raise ValueError('Root recovery code changed')
        if enable and feature=='weather' and os.path.lexists(root/'update-block.json'):
            raise ValueError('Weather permission setup waits for update completion')
        if enable and feature in ('wallpaper-media','weather'):
            package=root/'service/package.json'
            if not {str(package),str(root/'service/service.js')}.issubset(proof['files']):raise ValueError('Protected wallpaper worker required')
            capability=read(package)
            protocol='weatherForecastProtocol' if feature=='weather' else 'wallpaperMediaProtocol'
            if capability.get('name')!=service or type(capability.get(protocol)) is not int or capability[protocol]!=1:raise ValueError('Protected wallpaper media capability required')
        snapshot=read(root/'ls2-provision-snapshot.json')
        paths={key:base/folder/(service+suffix) for key,folder,suffix in (('service','services.d','.service'),('role','roles.d','.service.json'),('client','client-permissions.d','.service.json'),('api','api-permissions.d','.api.json'))}
        if not isinstance(snapshot,dict) or snapshot.get('version')!=1 or snapshot.get('service')!=service or snapshot.get('phase') is not None or set(snapshot.get('files',{}))!={str(p) for p in paths.values()}:raise ValueError('Root provisioning is not active')
        for path in paths.values():
            entry=snapshot['files'][str(path)];meta=path.stat()
            if (not isinstance(entry,dict) or not isinstance(entry.get('original'),str) or digest(entry['original'].encode())!=entry.get('original_sha256') or digest(secure(path))!=entry.get('installed_sha256') or (meta.st_uid,meta.st_gid,stat.S_IMODE(meta.st_mode))!=(entry.get('uid'),entry.get('gid'),entry.get('mode'))):raise ValueError('Root registration drift')
        clients=read(paths['client']);original_clients=json.loads(snapshot['files'][str(paths['client'])]['original'])
        if not isinstance(clients,dict) or not isinstance(original_clients,dict) or {name for name,groups in clients.items() if isinstance(groups,list) and group in groups}!={app,app+'-*'} or any(isinstance(groups,list) and group in groups for groups in original_clients.values()):raise ValueError('Root Home group ownership changed')
        raw=secure(manifest);value=json.loads(raw);meta=manifest.stat()
        # Own-service receiver grants and revocation use protected LS2 identity;
        # firmware grants still require the independently checked SDK identity.
        info=json.loads(secure(installed/'applications'/app/'appinfo.json',sdk=True)) if enable and repair is None and feature=='firmware' else value
        version=info.get('version') if isinstance(info,dict) else None
        if not isinstance(info,dict) or info.get('id')!=app or not isinstance(version,str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',version):raise ValueError('Root Home identity changed')
        normal={'version':version,'id':app,'serviceFiles':[str(paths['service'])],'apiPermissionFiles':[str(paths['api'])],
            'roleFiles':[str(paths['role']),str(base/'roles.d'/(app+'.app.json'))],
            'clientPermissionFiles':[str(paths['client']),str(base/'client-permissions.d'/(app+'.app.json'))]}
        baseline=normal
        fields={'schema','phase','api_sha256','original','original_sha256','version'}
        def valid_receipt(saved,expected):
            if (not isinstance(saved,dict) or set(saved)!=fields or type(saved['schema']) is not int or saved['schema']!=1 or saved['phase'] not in ('enabling','enabled','disabling','disabled') or saved['api_sha256']!=digest(expected) or not isinstance(saved['original'],str) or digest(saved['original'].encode())!=saved['original_sha256']):raise ValueError('Firmware permission receipt changed')
            prior=json.loads(saved['original'])
            if not isinstance(prior,dict) or prior.get('version')!=saved['version'] or dict(prior,version=version)!=baseline:raise ValueError('Firmware manifest provenance changed')
        # One writer coordinates both attachments. A sibling grant is retained
        # only with exact private bytes and its own resumable receipt.
        for other_feature,other in features.items():
            if other_feature==feature:continue
            other_api=root/'permissions'/(other[0]+'.api.json')
            if str(other_api) in value.get('apiPermissionFiles',[]):
                other_content=encoded({group:other[2]})
                other_saved=read(root/(other[1]+'.json'));valid_receipt(other_saved,other_content)
                if other_saved['phase']=='disabled' or secure(other_api)!=other_content:raise ValueError('Sibling permission drift')
                normal=dict(normal,apiPermissionFiles=normal['apiPermissionFiles']+[str(other_api)])
        granted=dict(normal,apiPermissionFiles=[str(paths['api'])]+[str(root/'permissions'/(spec[0]+'.api.json')) for spec in features.values() if spec[0]==filename or str(root/'permissions'/(spec[0]+'.api.json')) in normal['apiPermissionFiles']])
        if value not in (normal,granted):raise ValueError('Unknown SDK manifest')
        saved=read(receipt) if os.path.lexists(receipt) else None
        if saved is not None:
            valid_receipt(saved,content)
            if (saved['phase']=='disabling' and enable) or (saved['phase']=='enabling' and not enable):raise ValueError('Resume the same firmware permission action')
        elif value==granted or os.path.lexists(api):raise ValueError('Firmware permission collision')
        if os.path.lexists(api) and secure(api)!=content:raise ValueError('Firmware API drift')
        if automatic and saved is not None and saved['phase']=='disabled':return {'returnValue':True,'permissions_installed':False}
        if repair is not None:
            repair(version)  # All protected registration/provenance checks precede SDK mutation.
            checked=json.loads(secure(installed/'applications'/app/'appinfo.json',sdk=True))
            if not isinstance(checked,dict) or checked.get('id')!=app or checked.get('version')!=version:raise ValueError('Repaired SDK identity changed')
        if enable and saved is not None and saved['phase']=='enabled' and value==granted and os.path.lexists(api):return {'returnValue':True,'permissions_installed':True,'effective_verified':False,'reopen_home':True}
        if not enable and saved is None:return {'returnValue':True,'permissions_installed':False}
        if enable:
            if saved is None or value==normal and saved['version']!=version:
                original=raw if value==baseline else encoded(baseline)
                saved={'schema':1,'phase':'enabling','api_sha256':digest(content),'original':original.decode(),'original_sha256':digest(original),'version':version}
            else:saved=dict(saved,phase='enabling')
            atomic(receipt,encoded(saved))
            if not os.path.lexists(api.parent):api.parent.mkdir(mode=0o700);sync(api.parent.parent)
            directories(api.parent)
            if not os.path.lexists(api):atomic(api,content)
            if value!=granted:atomic(manifest,encoded(granted),stat.S_IMODE(meta.st_mode),(meta.st_uid,meta.st_gid))
        else:
            saved=dict(saved,phase='disabling');atomic(receipt,encoded(saved))
            original=saved['original'].encode() if saved['version']==version and normal==baseline else encoded(normal)
            if value!=normal:atomic(manifest,original,stat.S_IMODE(meta.st_mode),(meta.st_uid,meta.st_gid))
        if refresh is None:
            ctl=next((p for p in ('/usr/bin/ls-control','/usr/sbin/ls-control') if Path(p).is_file()),None)
            if not ctl:raise ValueError('LS2 scanner unavailable')
            subprocess.run([ctl,'scan-services'],check=True,timeout=15,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        else:refresh()
        expected=granted if enable else normal
        if read(manifest)!=expected:raise ValueError('Firmware manifest readback failed')
        if enable:
            if secure(api)!=content:raise ValueError('Firmware API readback failed')
            atomic(receipt,encoded(dict(saved,phase='enabled')))
        else:
            if os.path.lexists(api):api.unlink();sync(api.parent)
            atomic(receipt,encoded(dict(saved,phase='disabled')))
            if feature=='weather':
                # No weather permission preference persists across a downgrade.
                # Older retained workers must see their exact pre-grant baseline.
                receipt.unlink();sync(receipt.parent)
        return {'returnValue':True,'permissions_installed':enable,'effective_verified':False,'reopen_home':True}


def reconcile_firmware_access():
    ready=True
    for feature in ('firmware','theme-receiver'):
        try:
            firmware_access(lock_product=False,automatic=True,feature=feature)
        except Exception:
            # Access maintenance must never prevent Home, emergency or rollback recovery.
            ready=False
    return ready


# Home Chooser mode (#997). Home Chooser (org.webosbrew.homechooser) can select
# Root Home as the TV launcher. In that mode Clean Your TV never installs its own
# Home routing: no guardian, broker lease or key filter. The record is created
# once, after a verified installation, while Change Home is off, and is removed
# with the Root state directory. It stays inside cli.py so retained runtime
# inventories of earlier versions remain unchanged.
# Bound only by the split builder. Neither a launch parameter nor a preference
# can opt an existing installation into EIM registration.
SPLIT_CARD_INPUT = False
EXTERNAL_HOME = 'external-home.json'
EXTERNAL_HOME_MANAGERS = {'home-chooser': 'org.webosbrew.homechooser'}
# Every mode that can start, confirm or trial Clean Your TV Home routing.
EXTERNAL_HOME_LOCKED = ('enable', 'setup-enable', 'intent-trial', 'confirm', 'trial', 'emergency-trial')
STOCK_HOME = 'com.webos.app.home'
# On webOS 6-9 Home Chooser bind-mounts its own gate here while a launcher is selected.
EXTERNAL_HOME_GATE = '/usr/bin/com.webos.app.home'
# The bind source is Home Chooser's staged copy on the runtime directory's
# filesystem: <runtime>/home-gate itself, or the file inside that directory
# (seen with 0.3.0). Home Chooser matches its mounts by root name and device too.
EXTERNAL_HOME_RUNTIME = '/tmp/homechooser-runtime'
EXTERNAL_HOME_GATE_ROOTS = ('/homechooser-runtime/home-gate',
                            '/homechooser-runtime/home-gate/homechooser-home-gate')
MOUNTINFO = '/proc/self/mountinfo'


class ExternalHomeLocked(ValueError):
    """Change Home cannot be turned on while an external manager owns Home."""


def external_home_read(root=None):
    """Return the manager, or None when Clean Your TV may control Home.

    A damaged or unexpected record raises ValueError; callers that enable
    routing treat that as locked (fail closed).
    """
    root = Path(d.STATE if root is None else root)
    path = root/EXTERNAL_HOME
    if not os.path.lexists(path):
        return None
    d.trusted_dir(root)
    value = d.safe_json(path)
    if (not isinstance(value, dict) or set(value) != {'schema', 'manager'}
            or type(value['schema']) is not int or value['schema'] != 1
            or value['manager'] not in EXTERNAL_HOME_MANAGERS):
        raise ValueError('Invalid external Home record')
    return value['manager']


CHOOSER_APP = Path('/media/developer/apps/usr/palm/applications/org.webosbrew.homechooser')


def chooser_present():
    # Keep the computer installer's explicit manager choice (#1067). Earlier TV
    # installs retain their original activation token until the owner restores.
    if not any(os.path.lexists(path) for path in (
            d.STATE/'homebrew-setup.json', d.STATE/EXTERNAL_HOME,
            d.STATE.parent/'clean-your-tv-installation/homebrew-activation-token.json')):
        return False
    # Only ENOENT proves absence. This observation can inhibit activation, never grant it.
    for path in (CHOOSER_APP, Path('/var/lib/webosbrew/homechooser/home')):
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return True
        return True
    return external_home_gate_verified()


def external_home_refuse(mode, root=None):
    """Defense in depth: no routing mode starts while the record exists."""
    if mode not in EXTERNAL_HOME_LOCKED:
        return
    try:
        manager = external_home_read(root)
    except (OSError, ValueError) as error:
        raise ExternalHomeLocked('External Home record is unreadable; Change Home stays off') from error
    if manager is not None or chooser_present():
        raise ExternalHomeLocked('Home button is managed by Home Chooser')


def external_home_annotate(status, root=None):
    """Add the read-only external_home field to a status reply.

    A later Home Chooser install locks routing without forging a setup record.
    """
    if not isinstance(status, dict):
        return status
    try:
        manager = external_home_read(root)
    except (OSError, ValueError):
        manager = 'invalid'
    if manager is None:
        if not chooser_present():
            return status
        return dict(status, home_chooser_detected=True, persistent_enable_available=False)
    if manager in EXTERNAL_HOME_MANAGERS:
        status = external_home_project(status)
        if SPLIT_CARD_INPUT and status.get('intent') is None and chooser_present():
            receipt = d._native_read()
            status = dict(status, card_startup=bool(receipt and receipt['phase'] != 'disabled'))
    return dict(status, external_home=manager, persistent_enable_available=False)


def external_home_gate_verified(path=None, runtime=None):
    """Read-only: Home Chooser's own gate, and nothing else, is mounted over stock Home.

    Every mount at the stock Home path must have Home Chooser's staged gate as its
    bind root on the device of Home Chooser's root-owned runtime directory. An
    unrelated mount at the same path is not Home Chooser ownership.
    """
    try:
        info = os.lstat(EXTERNAL_HOME_RUNTIME if runtime is None else runtime)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != d.EXPECTED_UID:
            return False
        device = '%d:%d' % (os.major(info.st_dev), os.minor(info.st_dev))
        found = False
        with open(MOUNTINFO if path is None else path) as stream:
            for line in stream:
                fields = line.split()
                if len(fields) > 4 and fields[4] == EXTERNAL_HOME_GATE:
                    if fields[2] != device or not fields[3].endswith(EXTERNAL_HOME_GATE_ROOTS):
                        return False
                    found = True
        return found
    except (OSError, ValueError):
        return False


def external_home_project(status):
    """C1: the external manager's own gate over stock Home is expected ownership.

    With a launcher selected in Home Chooser, the native stock identity check
    fails and the backend derives `recovering`. That is not a Clean Your TV
    recovery failure while none of its routing is active: no own mount, no
    healthy filter, no guardian and no enabled intent. A leftover Clean Your TV
    filter (`filter_installed`) also needs recovery, even after its guardian
    exited. Any of those, or a mount that is not Home Chooser's own gate, keeps
    the original recovery reporting.
    """
    intent, effective = status.get('intent'), status.get('effective')
    if (status.get('backend') == 'c1-native-gate' and isinstance(intent, dict)
            and intent.get('phase') == 'recovering' and intent.get('enabled') is False
            and isinstance(effective, dict) and effective.get('mounted') is False
            and effective.get('healthy') is False and effective.get('guardian_pid') == 0
            and effective.get('filter_installed', False) is False
            and effective.get('routing_active', False) is False
            and effective.get('stock_verified') is False and external_home_gate_verified()):
        return dict(status, intent=dict(intent, phase='disabled'), external_home_active=True)
    return status


def external_home_routing_off(status):
    """Clean Your TV routes nothing, stock Home is effective and recovery is intact.

    Mirrors the host's root_setup_inactive(): a never-activated installation or
    an explicit Off. A pending bounded trial journal or a live guardian is not
    off, even while the intent is None.
    """
    try:
        if not isinstance(status, dict) or status['recovery'].get('integrity_verified') is not True:
            return False
        intent, effective = status.get('intent'), status['effective']
        if status.get('backend') == 'c1-native-gate':
            return (effective.get('backend') == 'c1-native-gate' and effective.get('profiles') is None
                    and effective.get('stock_verified') is True and effective.get('mounted') is False
                    and effective.get('healthy') is False and effective.get('guardian_pid') == 0
                    and isinstance(intent, dict) and intent.get('phase') == 'disabled'
                    and intent.get('enabled') is False)
        never_activated = (status.get('journal_exists') is False and 'guardian_active' not in status
                           and 'intent' in status and intent is None)
        disabled = (status.get('guardian_active') is False and isinstance(intent, dict)
                    and intent.get('enabled') is False and intent.get('phase', 'disabled') == 'disabled')
        profiles = effective.get('profiles') or {}
        return ((never_activated or disabled) and effective.get('sam_home') == STOCK_HOME
                and profiles.get('defaultApps', {}).get('categories', {}).get('home') == STOCK_HOME
                and profiles.get('idleApp', {}).get('appId') == STOCK_HOME)
    except (AttributeError, KeyError, TypeError):
        return False


def external_home_setup_lease(root, operation, manager):
    """Only the unfinished install that requested this mode, at its final readback.

    The install driver passes its operation ID. The held product lease must be
    that operation's journal, and the operation's request record must carry the
    same lease and the saved Home Chooser selection. A different request at the
    same stage, or one without an operation ID, is refused.
    """
    from update_guard import read
    refused = ValueError('Product setup or removal is running; Home Chooser mode was not recorded')
    if not isinstance(operation, str) or not re.fullmatch('[a-f0-9]{32}', operation):
        raise refused
    state = Path(root).parent/'clean-your-tv-installation'
    value = read(state/'operation.json', d.EXPECTED_UID)
    if (not isinstance(value, dict) or value.get('owner') != 'product' or value.get('terminal') is not False
            or value.get('stage') != 'readback' or value.get('journal') != 'product-' + operation + '.json'):
        raise refused
    record = read(state/('request-' + operation + '.json'), d.EXPECTED_UID, limit=1 << 16)
    if (not isinstance(record, dict) or record.get('operation') != operation or record.get('action') != 'install'
            or record.get('state') != 'pending' or record.get('stage') != 'readback'
            or record.get('lease') != value.get('id') or record.get('home_manager') != manager):
        raise refused
    return value


def manual_card_input(action):
    """Explicit startup choice, independent of Home routing or an OTA lease."""
    from update_guard import control
    if os.geteuid() != 0 or not SPLIT_CARD_INPUT or action not in ('card-on', 'card-off') or gate_backend() is not None:
        raise ValueError('Startup selection requires split Root')
    with control(d.STATE, d.EXPECTED_UID):
        if external_home_read() != 'home-chooser' or not CHOOSER_APP.is_dir() or CHOOSER_APP.is_symlink():
            raise ValueError('Home Chooser setup required')
        return split_card_input(None, 'home-chooser', manual=action)


def split_card_input(operation, manager, *, manual=None):
    """Prepare a fresh CARD input inside the verified installer readback.

    Home Chooser continues to own the Home button. No guardian or persistent
    routing intent is started. Explicit restore and removal already unwind a
    native-input receipt without a routing journal via intent_runtime.restore.
    """
    from helper_bridge import require_idle
    from package_identity import identity
    from persistent_recovery import Coordinator
    from persistent_store import Store

    # Serialise with the same explicit Off/recovery path that removes the
    # input. A previous explicit withdrawal must win over a late setup retry.
    with Coordinator(Store(d.STATE)).locked(None):
        status = execute('status')
        if (d.CANDIDATE != 'click.cytv.root.home' or status.get('candidate') != d.CANDIDATE
                or not external_home_routing_off(status) or status.get('intent') is not None
                or status.get('journal_exists') is not False
                or any(os.path.lexists(path) for path in (
                    d.TARGET, d.FAILSAFE, d.STATE/'persistent-binding.json',
                    d.STATE/'boot-continuation.json', d.STATE/'profile-candidate.stage'))):
            raise ValueError('Split startup requires fresh, inactive Root routing')
        app = identity(d.CANDIDATE, installed=d.APPLICATIONS.parents[2], uid=d.EXPECTED_UID)
        if (app.get('id') != d.CANDIDATE or app.get('defaultWindowType') != 'card'
                or app.get('supportGIP') is not True or app.get('appCategory') != ['home']
                or not (app.get('cytvProductGeneration') == 2 or
                        'cytvProductGeneration' not in app and app.get('cytvSplitDesktop') is True
                        and app.get('visible') is True and app.get('requiredPermissions') ==
                        ['org.webosbrew.homechooser.applications'])
                or app.get('transparent') is not False):
            raise ValueError('Verified Root CARD required for startup input')
        receipt = d._native_read()
        if manual == 'card-off':
            return dict(native_input=d.native_input_disable())
        if receipt is not None and receipt['phase'] != ('disabled' if manual else 'active'):
            raise ValueError('Previous startup input operation requires recovery')
        if require_idle().get('blocked') or os.path.lexists(d.FAILSAFE):
            raise ValueError('Startup input blocked by recovery')
        if manual == 'card-on':
            if (external_home_read() != manager or not CHOOSER_APP.is_dir() or CHOOSER_APP.is_symlink()
                    or os.path.lexists('/var/lib/webosbrew/homechooser/home')):
                raise ValueError('Home Chooser ownership changed')
            result = {}
        else:
            external_home_setup_lease(d.STATE, operation, manager)
            result = external_home_record(manager, status)
        # Registration has its own durable inverse before the first EIM write.
        # A lost reply is recovered through explicit restore, never by replaying
        # an uncertain addDevice or replacing a newer selected HDMI input.
        result['native_input'] = d.native_input_enable(check_selection=True)
        return result


def external_home_boot():
    """Stop TV-installed profile routing when Chooser appears. On C1 preserve
    only a proven external gate without an interrupted activation (#997).
    Returning None continues ordinary boot recovery.
    """
    present = chooser_present()
    # Standard backend: revoke our own pending resume before it can reclaim Home.
    # Do not write a selection or change Home Chooser's files.
    if present and gate_backend() is None:
        # A fresh external installation has no routing to restore. Do not send
        # a stock-Home command on every boot over the owner's selected launcher.
        if not any(os.path.lexists(d.STATE/name) for name in
                   ('persistent-intent.json', 'profile-trial.json', 'boot-continuation.json')):
            return 'external-home'
        return _restore_home(cancel_resume=True)
    try:
        if not present and external_home_read() not in EXTERNAL_HOME_MANAGERS:
            return None
        if gate_backend() is None or os.path.lexists(d.STATE/'c1-keyfilter/pending.json'):
            return None
        status = execute('status')
    except Exception:
        return None
    return status if isinstance(status, dict) and status.get('external_home_active') is True else None


def external_home_record(manager, status, root=None):
    """Create the record once. The caller holds update_guard.control."""
    if manager not in EXTERNAL_HOME_MANAGERS:
        raise ValueError('Unknown external Home manager')
    root = Path(d.STATE if root is None else root)
    d.trusted_dir(root)
    if external_home_read(root) == manager:
        return {'external_home': manager, 'changed': False}
    if not external_home_routing_off(status):
        raise ValueError('Turn off Change Home before selecting Home Chooser')
    fd, name = tempfile.mkstemp(dir=root, prefix='.external-home-')
    try:
        with os.fdopen(fd, 'w') as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump({'schema': 1, 'manager': manager}, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, root/EXTERNAL_HOME)
        d.sync(root)
    finally:
        if os.path.lexists(name):
            os.unlink(name)
    info = (root/EXTERNAL_HOME).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or external_home_read(root) != manager:
        raise ValueError('External Home record readback failed')
    return {'external_home': manager, 'changed': True}


def _restore_home(cancel_resume):
    if cancel_resume:
        # An absent setup approval is the common case for existing installations.
        state = d.STATE.parent/'clean-your-tv-installation'
        if os.path.lexists(state/'homebrew-activation-token.json'):
            try:
                from installation import _fence_store, cancel_setup_activation
                cancel_setup_activation(_fence_store(state, d.EXPECTED_UID))
            except (ImportError, OSError, ValueError):
                pass  # Damaged product evidence must never suppress LG Home restoration.
    gate = gate_backend()
    if gate is not None:
        return gate.execute('restore', root=d.STATE, uid=d.EXPECTED_UID)
    try:
        inhibit(d.STATE)
    except Exception: pass  # Optional audio state must never block Home recovery.
    from intent_runtime import restore
    try:
        if cancel_resume:
            from update_guard import cancel
            cancel(d.STATE,d.EXPECTED_UID)
    finally:
        # Damaged updater evidence must never prevent explicit Home recovery.
        # A boot callback during an update must preserve the recorded disabled
        # generation. Explicit Off still invalidates pending Home rearming.
        result = restore(cancel_rearm=cancel_resume)
        result = d.main('recover') if result is None else result
    return result


def setup_enable(identifier):
    """One approved fresh installation; caller already holds both public activation guards."""
    from installation import (Ownership, setup_activation_binding, setup_activation_lock, setup_profile_active)
    from intent_runtime import coordinator, enable
    from helper_bridge import STATE as helper_state
    if gate_backend() is not None:
        raise ValueError('Fresh profile backend required')
    owner = Ownership()
    store = owner.store
    binding = setup_activation_binding(store, identifier)
    name = 'activation-' + identifier
    attempt = store.read(name) or {}
    if (attempt.get('state') != 'ready' or attempt.get('operation') != identifier
            or attempt.get('lease') != binding['lease'] or attempt.get('worker') != os.getppid()):
        raise ValueError('Original activation attempt required')
    if (os.path.lexists(d.FAILSAFE) or os.path.lexists(d.STATE/'profile-trial.json')
            or os.path.lexists(helper_state/'blocked')):
        raise ValueError('Fresh unblocked Home required')

    @contextmanager
    def claim():
        # Revocation and the first durable Home intent are ordered by the same
        # short lock. Slow TV calls and independent emergency recovery stay outside it.
        with setup_activation_lock(store):
            if (setup_activation_binding(store, identifier) != binding or store.read(name) != attempt
                    or os.path.lexists(d.FAILSAFE) or os.path.lexists(helper_state/'blocked')):
                raise ValueError('Setup activation is no longer available')
            attempt['state'] = 'claimed'
            store.write(name, attempt)
            yield

    try:
        enable(setup_operation=identifier, admission=claim)
        if setup_activation_binding(store, identifier) != binding:
            raise ValueError('Setup activation changed')
        if not setup_profile_active(execute('status'), identifier):
            raise ValueError('Setup Home routing unverified')
        lifecycle = coordinator()
        intent = lifecycle.store.read()
        if (intent.get('token') != identifier or intent.get('phase') != 'active'
                or not intent.get('enabled') or setup_activation_binding(store, identifier) != binding):
            raise ValueError('Setup Home activation was stopped')
        # The physical escape must remain able to take the lifecycle lock while SAM replies.
        luna('luna://com.webos.applicationManager/launch',
             {'id': d.CANDIDATE, 'params': {'cytvPostInstall': identifier}})
        attempt['launch_requested'] = True
        store.write(name, attempt)
        if (setup_activation_binding(store, identifier) != binding
                or not setup_profile_active(execute('status'), identifier)):
            raise ValueError('Setup Home routing changed')
        attempt['state'] = 'active'
        store.write(name, attempt)
        return {'activation': 'active', 'launch_requested': True}
    except Exception:
        if attempt.get('state') == 'claimed':
            try:
                lifecycle = coordinator()
                intent = lifecycle.store.read() if lifecycle is not None else {}
                if intent.get('token') == identifier:
                    # Recheck this exact generation while taking the lifecycle lock.
                    lifecycle.exit(expected=intent, reason='fault')
                    if attempt.get('launch_requested') and not intent.get('enabled'):
                        luna('luna://com.webos.applicationManager/closeByAppId', {'id': d.CANDIDATE})
            finally:
                attempt['state'] = 'unverified'
                store.write(name, attempt)
        raise


def confirm_ribbon_retirement():
    """Wait for the owning service to recheck the presentation after identity verification."""
    expected = b'close\n'
    fd = sys.stdin.fileno()
    print('ready', flush=True)
    deadline = time.monotonic() + 3
    data = b''
    while data != expected:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            return False
        chunk = os.read(fd, len(expected) + 1 - len(data))
        if not chunk:
            return False
        data += chunk
        if not expected.startswith(data):
            return False
    return time.monotonic() < deadline


def _boot_during_update(*, product_locked=False):
    """A repeated boot notification must not race the updater's Home snapshot."""
    from update_guard import read, identity, reservation
    from persistent_health import authorized
    import boot_gate
    try:
        root, uid = d.STATE, d.EXPECTED_UID
        operation = read(root.parent/'clean-your-tv-installation'/'operation.json', uid)
        identity(operation['id'])
        # Supervisor registration can replay the continuous boot activity.
        # It holds ownership.lock throughout and does not replace Root. A
        # stranded bootstrap receipt alone must never inhibit recovery.
        registering = (product_locked and operation['owner'] == 'system-bootstrap'
                       and operation['journal'] == 'bootstrap.json' and operation['stage'] == 'reserved')
        updating = (operation['owner'] in ('system-engine','system-update')
                    and operation['journal'] == 'transaction.json'
                    and (operation['stage'] in ('reserved','preparing','staging','activating','ready','migrating',
                                                'handoff','downloading','backed-up','suspending','rolling-back')
                         or re.fullmatch('reserving-[a-f0-9]{64}', operation['stage'])))
        if (set(operation) == {'schema','id','owner','journal','stage','terminal'}
                and type(operation['schema']) is int and operation['schema'] == 1
                and operation['terminal'] is False and (registering or updating)
                and gate_backend() is None and external_home_read() is None
                and boot_gate.load() is None):
            # The product lease ID and the update transaction ID are distinct.
            if os.path.lexists(root/'update-block.json'):
                if registering: raise ValueError('Unexpected update reservation during registration')
                tx = read(root.parent/'clean-your-tv-system-updater'/'transaction.json', uid, 4194304)
                if tx['edition'] != 'root' or tx['phase'] not in ('suspending','rolling-back'):
                    raise ValueError('Not suspending Root')
                reservation(tx['id'], root, uid)
            journal = d.safe_json(root/'profile-trial.json')
            if (authorized(journal['transaction'])
                    and d.active_guardian(journal, allow_wait=True)):
                return 'guarded-intent-trial'
    except (OSError, ValueError, RuntimeError, TypeError, KeyError):
        pass  # Missing or ambiguous evidence must still recover stock routing.
    return _restore_home(cancel_resume=False)


def main(mode, transaction=None, operation=None):
    if os.geteuid() != 0:
        raise PermissionError('Root required')
    if operation is not None and mode != 'external-home':
        raise ValueError('Only Home Chooser recording takes an operation')
    if mode == 'split-route':
        from update_guard import control
        from intent_runtime import publish_split
        if transaction not in ('ribbon','card') or SPLIT_CARD_INPUT:
            raise ValueError('Invalid native Home selection')
        with control(d.STATE, d.EXPECTED_UID):
            if external_home_read() is not None or chooser_present():
                raise ValueError('External Home owner')
            return publish_split(transaction == 'ribbon', keyfilter=gate_backend() is not None)
    if mode == 'ribbon-retire':
        if transaction is not None:
            raise ValueError('Ribbon retirement takes no arguments')
        return d.close_root_ribbon(confirm=confirm_ribbon_retirement)
    if mode == 'retire-domain-blocking' and transaction is None:
        # The component uninstaller already owns the product operation.
        return domain_blocking('off', d.STATE, required=True)
    if mode == 'domain-blocking':
        from update_guard import control
        if transaction not in ('status','on','off'):
            raise ValueError('Invalid domain blocking action')
        if transaction == 'status':
            return domain_blocking('status', d.STATE)
        with control(d.STATE, d.EXPECTED_UID):
            if transaction == 'on' and os.path.lexists(d.FAILSAFE):
                raise ValueError('Failsafe is active')
            return domain_blocking(transaction, d.STATE)
    if mode == 'external-home':
        from update_guard import control, locked, ProductPending
        if transaction not in EXTERNAL_HOME_MANAGERS:
            raise ValueError('Unknown external Home manager')
        try:
            with control(d.STATE,d.EXPECTED_UID):
                if operation is not None:
                    raise ValueError('Product setup is not running; Home Chooser mode was not recorded')
                return external_home_record(transaction, execute('status'))
        except ProductPending:
            # The install driver records the mode inside its own product lease,
            # at the final readback before completion, bound to its operation (#997).
            external_home_setup_lease(d.STATE, operation, transaction)
            with locked(d.STATE,d.EXPECTED_UID):
                if os.path.lexists(d.STATE/'update-block.json'):
                    raise RuntimeError('Software update pending; use Root Updater Recovery before enabling Root')
                if SPLIT_CARD_INPUT:
                    return split_card_input(operation, transaction)
                return external_home_record(transaction, execute('status'))
    if mode in ('enable','setup-enable','intent-trial','confirm','trial','emergency-trial','boot'):
        from update_guard import control, ProductPending, ProductLocked
        # Automatic recovery restores safely without cancelling the updater
        # ticket; only explicit Off or emergency escape revokes Home resume.
        if mode == 'boot' and os.path.lexists(d.STATE/'update-block.json'):
            return _boot_during_update()
        try:
            with control(d.STATE,d.EXPECTED_UID):
                # Home Chooser mode: Change Home can never be switched on.
                external_home_refuse(mode)
                if mode == 'setup-enable': return setup_enable(transaction)
                if mode == 'boot': startup_deadline = time.monotonic() + 35
                owned = external_home_boot() if mode == 'boot' else None
                result = execute(mode,transaction) if owned is None else owned
                if mode == 'boot' and os.path.lexists(d.STATE/'domain-blocking.hosts'):
                    try:
                        import boot_gate
                        # Compositor recovery without a prior resume session and
                        # Home Chooser can both finish before the startup marker.
                        # Share the startup budget with any wait in the backend.
                        remaining = max(0, startup_deadline - time.monotonic())
                        if boot_gate.wait(boot_gate.observation, timeout=remaining):
                            domain_blocking('boot', d.STATE)
                    except (OSError, ValueError, subprocess.SubprocessError):
                        pass  # Optional resolver changes never block Home recovery.
                return result
        except ProductPending as pending:
            if mode == 'boot': return _boot_during_update(product_locked=isinstance(pending, ProductLocked))
            raise
    return execute(mode,transaction)


def execute(mode, transaction=None):
    if mode == 'screensaver':
        from intent_runtime import screensaver_entry
        value = None
        if transaction == 'configure':
            raw = sys.stdin.buffer.read(4097)
            if len(raw) > 4096:
                raise ValueError('Oversized screensaver configuration')
            value = json.loads(raw)
        return screensaver_entry(transaction, value)
    if mode == 'provision-wallpaper-access':
        ready=True
        for feature in ('theme-receiver','wallpaper-media','weather'):
            try:
                result=firmware_access(lock_product=False,automatic=True,feature=feature)
                ready=ready and result.get('permissions_installed') is True
            except Exception:ready=False
        return {'returnValue':True,'permissions_installed':ready}
    gate = gate_backend()
    popup_rollback = mode == 'suspend-popup-rollback'
    if popup_rollback:
        if gate is not None or not SPLIT_CARD_INPUT:
            raise ValueError('Expected split rollback source')
        mode = 'suspend-update'
    if mode in ('suspend-update','finish-update','abort-update'):
        if gate is not None:
            result = gate.execute(mode, transaction, d.STATE, d.EXPECTED_UID)
        else:
            from update_guard import suspend, finish, abort
            operation = {'suspend-update':suspend,'finish-update':finish,'abort-update':abort}[mode]
            if mode == 'suspend-update' and SPLIT_CARD_INPUT:
                status = execute('status')
                if (external_home_read() != 'home-chooser' or not external_home_routing_off(status)
                        or status.get('intent') is not None or status.get('journal_exists') is not False):
                    raise ValueError('Select LG Home in Home Chooser before updating')
                receipt = d._native_read()
                if receipt and receipt['phase'] not in ('active', 'disabled'):
                    raise ValueError('Startup input recovery required before updating')
                result = operation(transaction,d.STATE,d.EXPECTED_UID,preserve_card_input=not popup_rollback)
            else:
                result = operation(transaction,d.STATE,d.EXPECTED_UID)
        if mode == 'suspend-update':
            domain_blocking('off', d.STATE, required=True)
            # Retained updaters call this current, verified runtime before
            # replacing Home/infrastructure, including rollback to old workers.
            if any(os.path.lexists(d.STATE/name) for name in ('weather-permissions.json','permissions/weather.api.json')):
                firmware_access(lock_product=False,enable=False,feature='weather')
        else:
            if gate is None and mode == 'finish-update':reconcile_firmware_access()
            try:firmware_access(lock_product=False,automatic=True,feature='weather')
            except Exception:pass  # Optional permission failure cannot block routing recovery.
        return result
    if mode == 'status':
        return external_home_annotate(_status(gate))
    if gate is not None:
        return gate.execute(mode, transaction, d.STATE, d.EXPECTED_UID)
    if mode == 'provision-firmware-access':
        return firmware_access(lock_product=False,automatic=True)
    if mode == 'confirm':
        from intent_runtime import confirm
        return confirm(transaction)
    if mode == 'enable':
        from intent_runtime import enable
        return enable()
    if mode == 'intent-trial':
        from intent_runtime import start
        return start()
    if mode == 'emergency-trial':
        from emergency_trial import start
        return start()
    if mode == 'trial':
        from bounded_profile_trial import begin, spawn
        return begin(spawn)
    if mode == 'restore':
        return _restore_home(cancel_resume=True)
    if mode == 'boot':
        from intent_runtime import boot
        result = boot()
        result = d.main('boot') if result is None else result
        reconcile_firmware_access()
        # A feature-owned worker survives UI/JS service lifetimes. Never disturb Home recovery.
        if os.path.lexists(d.STATE/'audio-recovery/policy.json'):
            try:
                audio_main('boot')
            except Exception: pass
        return result
    raise ValueError('Expected status, trial, emergency-trial, restore, boot, enable, confirm, suspend-update, finish-update or abort-update')


def _status(gate):
    if gate is not None:
        return gate.execute('status', None, d.STATE, d.EXPECTED_UID)
    from provision import verify
    result = d.main('status')
    try:
        result['recovery'] = verify()
    except (OSError, ValueError, TypeError) as exc:
        result['recovery'] = {'integrity_verified':False,'error':str(exc)}
    result['update_home_resume_available'] = True
    result['candidate'] = d.CANDIDATE
    result['persistent_enable_available'] = result['recovery'].get('integrity_verified',False)
    from intent_runtime import coordinator
    c = coordinator()
    result['intent'] = c.store.read() if c is not None else None
    return result


# Optional audio recovery uses the same pinned CLI destination as Home recovery.
SOUND = 'luna://com.webos.service.audio/'
SETTINGS = 'luna://com.webos.settingsservice/'
POWER = 'luna://com.webos.service.tvpower/power/getPowerState'
UNSET = object()
COMMANDS = ('status', 'enable', 'disable', 'restart-earc', 'restore-hdmi', 'restore-setting', 'boot', 'worker')


OBSERVER_DIR = Path('/tmp/clean-your-tv-root-audio')


class Store:
    def __init__(self, root=d.STATE):
        d.trusted_dir(Path(root))
        self.root = Path(root)/'audio-recovery'
        self.root.mkdir(mode=0o700, exist_ok=True)
        d.trusted_dir(self.root)

    def directory(self, name, create=False):
        if name != 'observer': return self.root
        # The heartbeat is a short lease, never durable intent or a recovery receipt.
        if create: OBSERVER_DIR.mkdir(mode=0o700, exist_ok=True)
        d.trusted_dir(OBSERVER_DIR)
        if stat.S_IMODE(OBSERVER_DIR.lstat().st_mode) != 0o700:
            raise ValueError('Unsafe audio observer directory')
        return OBSERVER_DIR

    def read(self, name):
        try: return d.safe_json(self.directory(name)/(name+'.json'))
        except FileNotFoundError: return None

    def save(self, name, value):
        directory = self.directory(name, create=True)
        fd, temporary = tempfile.mkstemp(dir=directory, prefix='.audio-')
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump(value, stream)
                if name != 'observer':
                    stream.flush()
                    os.fsync(stream.fileno())
            os.replace(temporary, directory/(name+'.json'))
            if name != 'observer': d.sync(directory)
        finally:
            if os.path.lexists(temporary): os.unlink(temporary)

    def remove(self, name):
        if self.read(name) is not None:
            directory = self.directory(name)
            (directory/(name+'.json')).unlink()
            if name != 'observer': d.sync(directory)

    @contextmanager
    def lock(self, name):
        fd = os.open(self.root/(name+'.lock'), os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != d.EXPECTED_UID
                    or info.st_nlink != 1 or info.st_mode & 0o022):
                raise ValueError('Unsafe audio lock')
            fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
            yield
        finally: os.close(fd)

    def stop_token(self):
        value = self.read('stop')
        if value is None: return None
        if (not isinstance(value, dict) or set(value) != {'schema','token'} or value['schema'] != 1
                or not isinstance(value['token'],str) or not re.fullmatch('[0-9a-f]{32}',value['token'])):
            raise ValueError('Invalid audio stop latch')
        return value['token']

    def policy(self):
        value = self.read('policy')
        if value is None: return dict(schema=1, enabled=False, generation=0, acknowledgedStop=None)
        if (not isinstance(value, dict) or set(value) != {'schema','enabled','generation','acknowledgedStop'}
                or type(value['schema']) is not int or value['schema'] != 1
                or type(value['enabled']) is not bool or type(value['generation']) is not int
                or not 0 <= value['generation'] < 2**53
                or value['acknowledgedStop'] is not None and (not isinstance(value['acknowledgedStop'],str)
                    or not re.fullmatch('[0-9a-f]{32}',value['acknowledgedStop']))):
            raise ValueError('Invalid audio policy')
        if self.stop_token() != value['acknowledgedStop']: value = dict(value, enabled=False)
        return value

    def stop(self):
        self.save('stop', dict(schema=1, token=uuid.uuid4().hex))

    def configure(self, enabled, observed_stop=UNSET, expected=None):
        if type(enabled) is not bool: raise ValueError('Boolean required')
        # Acknowledge only evidence observed when this explicit request began.
        # A newer emergency token always wins, without unlink/check races.
        acknowledged = self.stop_token() if observed_stop is UNSET else observed_stop
        with self.lock('policy'):
            old = self.policy()
            if expected is not None and old != expected: return None
            value = dict(schema=1, enabled=enabled, generation=old['generation']+1,
                         acknowledgedStop=acknowledged if enabled else old['acknowledgedStop'])
            self.save('policy', value)
            return self.policy()

    def pending(self):
        value = self.read('pending')
        if value is not None and value != dict(schema=1, original='on'):
            raise ValueError('Invalid audio restoration receipt')
        return value


class WakeWindow:
    """Initial/reconnected Active snapshots never imply a standby transition."""
    def __init__(self, clock=time.monotonic, boot=False):
        self.clock, self.boot = clock, boot
        self.previous, self.started = None, None

    def event(self, state):
        if state == 'Active':
            if self.previous in ('Active Standby', 'Suspend', 'Standby') or self.previous is None and self.boot:
                self.started = self.clock()
        else: self.started = None
        self.previous = state
        self.boot = False

    def due(self):
        if self.started is None: return False
        elapsed = self.clock()-self.started
        if elapsed < 10: return False
        self.started = None
        return elapsed <= 30


def blocked():
    return (os.path.lexists(d.FAILSAFE) or os.path.lexists(d.STATE/'update-block.json')
            or not d.home_present(purpose='live'))


class Engine:
    def __init__(self, store, call=luna, sleep=time.sleep, clock=time.monotonic, blocked=blocked):
        self.store, self.call, self.sleep, self.clock, self.blocked = store, call, sleep, clock, blocked

    def sound(self):
        output = self.call(SOUND+'getSoundOutput', {})
        settings = self.call(SETTINGS+'getSystemSettings', {'category':'sound','keys':['soundOutput','eArcSupport']})
        if output.get('returnValue') is not True or settings.get('returnValue') is not True:
            raise ValueError('Audio read unavailable')
        configured = output.get('settingsSoundOutputs')
        # No guessed default, and no arbitrary selection from multiple routes.
        configured = configured[0] if isinstance(configured, list) and len(configured) == 1 else None
        persisted = settings.get('settings', {}).get('soundOutput')
        if 'settingsSoundOutputs' not in output: configured = persisted
        elif persisted is not None and persisted != configured: configured = None
        return dict(current=output.get('soundOutput'), configured=configured,
                    earc=settings.get('settings', {}).get('eArcSupport'))

    def active(self):
        reply = self.call(POWER, {})
        return reply.get('returnValue') is True and reply.get('state') == 'Active'

    def automatic_supported(self):
        try:
            reply = self.call(POWER, {'subscribe':True})
            return reply.get('returnValue') is True and reply.get('subscribed') is True and isinstance(reply.get('state'), str)
        except (OSError, ValueError, RuntimeError, TimeoutError): return False

    def write(self, setting):
        result = self.call(SETTINGS+'setSystemSettings', {'category':'sound','settings':{'eArcSupport':setting}})
        if result.get('returnValue') is not True: raise ValueError('Audio write rejected')

    def result(self, result):
        self.store.save('last', dict(result=result, uptime=self.clock()))
        return result

    def perform(self, operation, generation=None):
        if operation not in ('restart-earc','restore-hdmi','restore-setting'):
            raise ValueError('Unsupported audio operation')
        try:
            with self.store.lock('operation'):
                policy = self.store.policy()
                if self.blocked() or generation is not None and (not policy['enabled'] or generation != policy['generation']):
                    return self.result('canceled')
                pending = self.store.pending()
                if pending and operation != 'restore-setting': return self.result('needs-restore')
                if not self.active(): return self.result('unsupported')
                before = self.sound()
                if operation == 'restore-setting':
                    if not pending or before['earc'] not in ('on','off'): return self.result('unsupported')
                    with self.store.lock('policy'):
                        if self.blocked() or self.store.policy() != policy: return self.result('canceled')
                        if before['earc'] != 'on': self.write('on')
                    if self.sound()['earc'] != 'on': return self.result('needs-restore')
                    self.store.remove('pending')
                    return self.result('settings-restored')
                if operation == 'restore-hdmi':
                    if before['configured'] != 'external_arc' or before['current'] != 'tv_speaker':
                        return self.result('unsupported')
                    with self.store.lock('policy'):
                        if self.blocked() or self.store.policy() != policy: return self.result('canceled')
                        reply = self.call(SOUND+'setSoundOutput', {'soundOutput':'external_arc'})
                    if reply.get('returnValue') is not True or self.sound()['current'] != 'external_arc':
                        return self.result('unconfirmed')
                    return self.result('route-restored')
                if before != dict(current='external_arc',configured='external_arc',earc='on'):
                    return self.result('unsupported')
                # The operation lock owns the receipt. Disable can still win
                # while it is syncing. Only serialize the final check and first
                # effect with policy changes, never block Home emergency Stop.
                if self.blocked() or self.store.policy() != policy:
                    return self.result('canceled')
                self.store.save('pending', dict(schema=1, original='on'))
                submitted = uncertain = False
                try:
                    with self.store.lock('policy'):
                        if self.blocked() or self.store.policy() != policy:
                            return self.result('canceled')
                        submitted = True
                        try: self.write('off')
                        except Exception: uncertain = True
                finally:
                    if not submitted: self.store.remove('pending')
                if not uncertain:
                    if self.sound() != dict(current='external_arc',configured='external_arc',earc='off'):
                        return self.result('needs-restore')
                    self.sleep(2)
                # Cleanup does not depend on enabled/Active: disable or standby must not strand our write.
                current = self.sound()
                if current['current'] != 'external_arc' or current['configured'] != 'external_arc' or current['earc'] not in ('on','off'):
                    return self.result('needs-restore')
                if current['earc'] == 'off': self.write('on')
                if self.sound()['earc'] != 'on' or uncertain:
                    return self.result('needs-restore')
                self.store.remove('pending')
                return self.result('settings-restored')
        except BlockingIOError: return 'busy'
        except (OSError, ValueError, RuntimeError, TimeoutError):
            return self.result('needs-restore' if self.store.pending() else 'unavailable')

    def status(self):
        value = self.sound()
        pending = self.store.pending() is not None
        active = self.active() and not self.blocked()
        supported = self.automatic_supported()
        return dict(returnValue=True, enabled=self.store.policy()['enabled'],
                    observer=observer_live(self.store), autoSupported=supported,
                    canRestart=active and not pending and value == dict(current='external_arc',configured='external_arc',earc='on'),
                    canRestoreRoute=active and not pending and value['configured'] == 'external_arc' and value['current'] == 'tv_speaker',
                    needsRestore=pending, canRestoreSetting=active and pending and value['earc'] in ('on','off'),
                    mode='earc' if value['current'] == 'external_arc' and value['earc'] == 'on' else 'other',
                    last=self.store.read('last'))


def inhibit(root=d.STATE):
    # Old runtimes/never-enabled installations need no new state during emergency restore.
    if os.path.lexists(Path(root)/'audio-recovery'):
        Store(root).stop()


def process_live(store, name, maximum_age):
    try:
        ready = store.read(name)
        if not ready or set(ready) != {'pid','start','boot','uptime','generation','kind'}: return False
        from intent_runtime import boot_identity
        policy = store.policy()
        pid = ready['pid']
        if (not policy['enabled'] or type(pid) is not int or pid <= 0
                or ready['generation'] != policy['generation'] or ready['kind'] not in ('boot','watch')): return False
        command = (d.PROC/str(pid)/'cmdline').read_bytes().split(b'\0')
        return (ready['boot'] == boot_identity() and 0 <= time.monotonic()-ready['uptime'] < maximum_age
                and (d.PROC/str(pid)).stat().st_uid == d.EXPECTED_UID
                and command == [sys.executable.encode(), str(Path(__file__).resolve()).encode(), b'audio', b'worker',
                                str(policy['generation']).encode(), ready['kind'].encode(), b'']
                and d.process_start(pid) == ready['start'])
    except (OSError, ValueError, KeyError, TypeError): return False


def observer_live(store):
    return process_live(store, 'observer', 10)


def pending_live(store):
    return process_live(store, 'launch', 45)


def launch(store, boot=False):
    from intent_runtime import boot_identity
    with store.lock('launch'):
        if observer_live(store) or pending_live(store): return
        policy = store.policy()
        if not policy['enabled'] or store.pending(): return
        identity = boot_identity()
        consumed = store.read('cold-boot')
        cold = boot and consumed != {'boot':identity} and time.monotonic() < 120
        # Enabling manually consumes this boot too: a later boot callback is not a new power-on.
        store.save('cold-boot', dict(boot=identity))
        kind = 'boot' if cold else 'watch'
        child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), 'audio', 'worker', str(policy['generation']), kind],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 close_fds=True, start_new_session=True)
        store.save('launch', dict(pid=child.pid, start=d.process_start(child.pid), boot=identity,
                                 uptime=time.monotonic(), generation=policy['generation'], kind=kind))


def worker(store, generation=None, boot=False):
    from update_guard import control
    from intent_runtime import boot_identity
    with store.lock('worker'):
        policy = store.policy()
        if generation is not None and generation != policy['generation']: return
        if boot:
            from boot_gate import wait
            if not wait():
                store.configure(False, expected=policy); return
        policy = store.policy()
        if (not policy['enabled'] or store.pending()
                or generation is not None and generation != policy['generation']): return
        engine = Engine(store)
        for reconnect in range(3):
            window = WakeWindow(clock=time.monotonic, boot=boot and reconnect == 0)
            child = subprocess.Popen(['/usr/bin/luna-send','-i',POWER,'{"subscribe":true}'],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            data = ''; primed = False; opened = time.monotonic(); last_ready = 0
            try:
                while True:
                    if store.policy() != policy: return
                    if blocked():
                        store.configure(False, expected=policy); return
                    now = time.monotonic()
                    if not primed and now-opened > 5: break
                    if select.select([child.stdout],[],[],.25)[0]:
                        chunk = os.read(child.stdout.fileno(),4096)
                        if not chunk: break
                        data += chunk.decode('utf8')
                        if len(data) > 65536: break
                        while data.strip():
                            data = data.lstrip()
                            try: message, end = json.JSONDecoder().raw_decode(data)
                            except ValueError: break
                            data = data[end:]
                            if (not isinstance(message, dict) or message.get('returnValue') is not True
                                    or not isinstance(message.get('state'), str)
                                    or not primed and message.get('subscribed') is not True):
                                store.configure(False, expected=policy); return
                            window.event(message['state']); primed = True
                    if primed and now-last_ready >= 2:
                        store.save('observer', dict(pid=os.getpid(), start=d.process_start(os.getpid()),
                                   boot=boot_identity(), uptime=now, generation=policy['generation'], kind='boot' if boot else 'watch'))
                        last_ready = now
                    if window.due():
                        try:
                            with control(d.STATE,d.EXPECTED_UID):
                                engine.perform('restart-earc', generation=policy['generation'])
                        except (OSError, ValueError, RuntimeError):
                            engine.result('canceled')
            finally:
                try: store.remove('observer')
                finally:
                    if child.poll() is None: child.terminate()
                    try: child.communicate(timeout=1)
                    except subprocess.TimeoutExpired: child.kill(); child.communicate()
            # Reconnect snapshots are never wake events; bounded retries only.
            time.sleep(1)
        store.configure(False, expected=policy)


def audio_main(command, generation=None, boot=False):
    if os.geteuid() != 0: raise PermissionError('Root required')
    if command not in COMMANDS: raise ValueError('Unknown audio command')
    store = Store()
    engine = Engine(store)
    if command == 'worker':
        worker(store, generation, boot); return dict(returnValue=True)
    if command == 'boot':
        launch(store, boot=True); return dict(returnValue=True)
    if command == 'status': return engine.status()
    if command == 'disable':
        with store.lock('policy'):
            store.stop()
        return engine.status()
    # Snapshot before permission/readiness calls: newer emergency or disable wins.
    initial_policy, initial_stop = store.policy(), store.stop_token()
    from update_guard import control
    with control(d.STATE,d.EXPECTED_UID):
        if command == 'enable':
            if (blocked() or store.pending() or not engine.automatic_supported() or not engine.active()
                    or engine.sound() != dict(current='external_arc',configured='external_arc',earc='on')):
                return dict(returnValue=False, errorCode='unavailable')
            if blocked() or store.stop_token() != initial_stop:
                return dict(returnValue=False, errorCode='canceled')
            attempt = store.configure(True, observed_stop=initial_stop, expected=initial_policy)
            if attempt is None or not attempt['enabled']:
                return dict(returnValue=False, errorCode='canceled')
            try:
                launch(store)
                for _ in range(20):
                    if observer_live(store): return engine.status()
                    time.sleep(.1)
            except (OSError, ValueError, RuntimeError): pass
            store.configure(False, expected=attempt)
            return dict(returnValue=False, errorCode='unavailable')
        result = engine.perform(command)
        return dict(returnValue=result in ('settings-restored','route-restored'), result=result)



def audio_entry(args):
    try:
        if len(args) == 3 and args[0] == 'worker' and args[1].isdigit() and args[2] in ('boot','watch'):
            return audio_main('worker', int(args[1]), args[2] == 'boot')
        return audio_main(args[0] if len(args) == 1 and args[0] != 'worker' else '')
    except Exception:
        return dict(returnValue=False, errorCode='unavailable')


# Keep the optional resolver control in the existing signed runtime inventory.
BLOCKED_HOSTS = (
    'ad.lgappstv.com', 'ad.lgsmartad.com', 'info.lgsmartad.net', 'lgads.tv',
    'tracking.lgtvsdp.com', 'aic.api.adts.lgtvcommon.com',
    'prov-lg.alphonso.tv', 'eulacheck.alphonso.tv',
    'us.ad.lgsmartad.com', 'gb.ad.lgsmartad.com',
    'de.ad.lgsmartad.com', 'pt.ad.lgsmartad.com', 'fi.info.lgsmartad.com',
    'eu-acr34.alphonso.tv', 'eu-acr86.alphonso.tv',
    'tkacr37.alphonso.tv', 'tkacr41.alphonso.tv',
)


class DomainBlocker:
    marker = b'\n# Clean Your TV domain blocking v1\n'
    checksum = b'# CYTV SHA256 '
    limit = 1024 * 1024

    def __init__(self, root, hosts=Path('/etc/hosts'), mountinfo=Path('/proc/self/mountinfo')):
        self.root = root
        self.table = root/'domain-blocking.hosts'
        self.hosts = hosts
        self.mountinfo = mountinfo

    @staticmethod
    def digest(data):
        import hashlib
        return hashlib.sha256(data).hexdigest().encode('ascii')

    def read(self, path):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != d.EXPECTED_UID or
                    info.st_nlink != 1 or info.st_mode & 0o022 or info.st_size > self.limit):
                raise ValueError('Unsafe hosts file')
            data = stream.read(self.limit + 1)
            if len(data) > self.limit or b'\0' in data:
                raise ValueError('Invalid hosts file')
            return data

    def generate(self, original):
        if self.marker in original:
            raise ValueError('An existing CYTV table is visible')
        names = {name.encode('ascii') for name in BLOCKED_HOSTS}
        for line in original.splitlines():
            fields = line.partition(b'#')[0].lower().split()
            if (fields and fields[0] not in (b'0.0.0.0', b'::', b'127.0.0.1', b'::1')
                    and any(name.rstrip(b'.') in names for name in fields[1:])):
                raise ValueError('Existing hosts mapping conflicts with blocklist')
        rows = b''.join(address + b' ' + name.encode('ascii') + b'\n'
                        for name in BLOCKED_HOSTS for address in (b'0.0.0.0', b'::'))
        data = original + self.marker + rows
        value = data + self.checksum + self.digest(data) + b'\n'
        if len(value) > self.limit:
            raise ValueError('Hosts file too large')
        return value

    def save(self, data):
        fd, temp = tempfile.mkstemp(dir=self.root, prefix='.domain-blocking-')
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fchmod(stream.fileno(), 0o444)  # Resolver clients can read the mounted file.
                os.fsync(stream.fileno())
            os.replace(temp, self.table)
            d.sync(self.root)
        finally:
            if os.path.lexists(temp):
                os.unlink(temp)

    def inspect(self):
        # Multiple layers or a mount over our source cannot establish exclusive ownership.
        # Production paths contain no spaces or mountinfo escape sequences.
        mounts = []
        for row in self.mountinfo.read_text().splitlines():
            fields = row.split()
            if len(fields) < 10 or '-' not in fields[6:]:
                raise ValueError('Malformed mount table')
            if fields[4] == str(self.table):
                return 'external', None
            if fields[4] == str(self.hosts):
                mounts.append(fields)
        saved = None
        if os.path.lexists(self.table):
            saved = self.read(self.table)
            data, marker, check = saved.rpartition(self.checksum)
            if not marker or self.marker not in data or check != self.digest(data) + b'\n':
                raise ValueError('Generated hosts file changed')
        if not mounts:
            return ('pending' if saved is not None else 'off'), saved
        if len(mounts) != 1 or saved is None:
            return 'external', saved
        if not self.table.samefile(self.hosts):
            return 'displaced', saved
        fields = mounts[0]
        private = not any(item.startswith(('shared:', 'master:', 'propagate_from:'))
                          for item in fields[6:fields.index('-')])
        return ('on' if private and 'ro' in fields[5].split(',') else 'partial'), saved

    @staticmethod
    def mount(*args):
        subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=True, timeout=5,
                       env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL':'C'})

    def apply(self, action):
        if action not in ('status', 'on', 'off', 'boot'):
            raise ValueError('Invalid blocking action')
        d.trusted_dir(self.root)
        d.trusted_dir(self.hosts.parent)
        state, saved = self.inspect()
        if action == 'status' or state == 'external':
            return state
        if state == 'displaced' and action != 'off':
            return state
        if action == 'off':
            if state in ('on', 'partial'):
                self.mount('umount', str(self.hosts))
                if self.inspect()[0] != 'pending':
                    raise ValueError('Hosts mount removal unverified')
            if saved is not None:
                self.table.unlink()
                d.sync(self.root)
            return 'external' if state == 'displaced' else 'off'
        if state == 'on' or action == 'boot' and saved is None:
            return state
        if state != 'partial':
            original = self.read(self.hosts)
            if not self.hosts.stat().st_mode & stat.S_IROTH:
                raise ValueError('A system-readable hosts file is required')
            table = self.generate(original)
            if saved != table:
                self.save(table)
            if self.inspect()[0] != 'pending' or self.read(self.hosts) != original:
                raise ValueError('Hosts configuration changed')
            self.mount('mount', '--bind', str(self.table), str(self.hosts))
        for options in (('--make-private',), ('-o', 'remount,bind,ro')):
            state = self.inspect()[0]
            if state == 'on':
                break
            if state != 'partial':
                raise ValueError('Hosts mount owner changed')
            self.mount('mount', *options, str(self.hosts))
        if self.inspect()[0] != 'on':
            raise ValueError('Read-only hosts mount unverified')
        return 'on'


def domain_blocking(action, root, *, required=False):
    # Boot and uninstall of an installation that never opted in are no-ops.
    if action in ('off', 'boot') and not os.path.lexists(root/'domain-blocking.hosts'):
        return 'off'
    if not os.path.samefile('/proc/self/ns/mnt', '/proc/1/ns/mnt'):
        raise ValueError('System mount namespace unavailable')
    state = DomainBlocker(root).apply(action)
    if required and os.path.lexists(root/'domain-blocking.hosts'):
        raise ValueError('Another hosts mount is present; restart before removing domain blocking')
    return state


def runtime_failure(mode, error):
    if mode == 'enable':
        from transport import enable_failure
        return {'returnValue': False, 'root_enable_failure': enable_failure(error)}
    if mode == 'ribbon-retire':
        return {'returnValue': False, 'error': 'Ribbon retirement unavailable'}
    reply = {'returnValue': False, 'error': str(error)}
    if mode == 'restore':
        detail = root_restore_failure_details({
            'restore_check': getattr(error, 'restore_check', None),
            'native_reason': getattr(error, 'native_reason', None),
        })
        if detail:
            reply['root_restore_failure'] = detail
    return reply


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'audio':
        print(json.dumps(audio_entry(sys.argv[2:])), flush=True)
    elif len(sys.argv) > 1 and sys.argv[1] == 'startup':
        try:
            if len(sys.argv) == 3 and sys.argv[2] in ('card-on', 'card-off'):
                result = manual_card_input(sys.argv[2])
            elif gate_backend() is not None:
                from c1_keyfilter import startup_entry
                result = startup_entry(sys.argv[2:], d.STATE, d.EXPECTED_UID)
            else:
                from intent_runtime import startup_entry as entry
                result = entry(sys.argv[2:])
            print(json.dumps({'returnValue':True,'result':result}),flush=True)
        except Exception:
            print(json.dumps({'returnValue':False,'error':'Startup choices unavailable'}),flush=True)
            sys.exit(1)
    else:
        recording = len(sys.argv) == 4 and sys.argv[1] == 'external-home'
        mode = sys.argv[1] if len(sys.argv) in (2,3) or recording else ''
        try:
            result = main(mode, sys.argv[2] if len(sys.argv) >= 3 else None,
                          sys.argv[3] if recording else None)
            print(json.dumps({'returnValue':True,'result':result}), flush=True)
            if isinstance(result, str) and result in ('recovering', 'conflict'):
                sys.exit(2)
        except Exception as exc:
            print(json.dumps(runtime_failure(mode, exc)), flush=True)
            sys.exit(1)
