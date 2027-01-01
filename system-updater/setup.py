#!/usr/bin/env python3
"""Explicit computer bootstrap; never repairs or replaces an existing supervisor."""
import argparse
LEGACY_NODE_BETA = False
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import subprocess
import sys
import tarfile
import tempfile
import uuid

SERVICE='com.cleanyourtv.system.updater.service'
APP='com.cleanyourtv.system.updater'
STATE=Path('/var/lib/clean-your-tv-system-updater')
INSTALLED=Path('/media/developer/apps')
BASE=Path('/var/luna-service2-dev')
HOOK=Path('/var/lib/webosbrew/init.d/52-clean-your-tv-system-updater')
ROOT_UPDATER_TRANSACTION=Path('/var/lib/clean-your-tv-root-updater/transaction.json')
APPS={'overlay':'click.cytv.overlay','home':'com.gathin.tvhome','helper':'com.local.nativehome','updater':'com.cleanyourtv.updater','root':'com.cleanyourtv.root.preview','root-updater':'com.cleanyourtv.root.updater'}
ENGINE_CODE = {
    'service-entry.py', 'permissions.json', 'engine-entry.py',
    'system_updater/activation.py', 'system_updater/bootstrap.py',
    'system_updater/bootstrap_migration.py', 'system_updater/supervisor_io.py',
    'system_updater/bootstrap-trust.js', 'system_updater/bootstrap-public.pem',
    'system_updater/engine-policy.js',
}
LEGACY_CODE={'startup_hook.py','package_data.py','package_identity.py','startup_guard.py','installation.py','python_boot.js','python_binding.py','infrastructure-paths.json','system_updater/__init__.py','system_updater/support/__init__.py','system_updater/core.py','system_updater/device.py','system_updater/cli.py','system_updater/policy.js','system_updater/release-public.pem','system_updater/ca-bundle.crt','system_updater/ca-LICENSE.txt','system_updater/support/store.py','system_updater/support/package.py','system_updater/support/profile.py','system_updater/support/luna.py','observed_install.py','installer_status.py','service.js','run-system-updater.py','services.json','package.json'}
CODE = LEGACY_CODE | ENGINE_CODE

def require_normal_root(root=Path('/var/lib/clean-your-tv-root')):
    if any(os.path.lexists(Path(root)/name) for name in ('home-backend.json','c1-gate','c1-keyfilter','runtime/c1_gate.py','runtime/c1_keyfilter.py','runtime/c1-home-gate','runtime/c1-keyfilter-guard')):
        raise ValueError('Experimental C1 routing is excluded from normal System Updater setup')


def digest(raw):return hashlib.sha256(raw).hexdigest()

def safe(path,uid=None):
    path=Path(path)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('Indirect file')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>96*1024*1024 or (uid is not None and (info.st_uid!=uid or info.st_mode&0o022)):raise ValueError('Unsafe file')
        raw=stream.read(info.st_size+1)
        if len(raw)!=info.st_size:raise ValueError('File changed during read')
        return raw

def entries(raw):
    result={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as archive:
        total=0
        for member in archive:
            name=member.name;p=PurePosixPath(name)
            if member.isdir():continue
            if not member.isfile() or p.is_absolute() or str(p)!=name or '..' in p.parts or '\\' in name or '\x00' in name or name in result or member.size>32*1024*1024:raise ValueError('Unsafe archive')
            total+=member.size
            if total>96*1024*1024 or len(result)>4096:raise ValueError('Oversized archive')
            result[name]=archive.extractfile(member).read()
    return result

def package_files(raw):
    if raw[:8]!=b'!<arch>\n':raise ValueError('Invalid IPK')
    offset=8;parts={}
    while offset<len(raw):
        header=raw[offset:offset+60]
        if len(header)!=60 or header[58:]!=b'`\n':raise ValueError('Invalid IPK')
        size=int(header[48:58]);name=header[:16].decode().strip().rstrip('/')
        if size<0 or name in parts or offset+60+size>len(raw):raise ValueError('Invalid IPK')
        parts[name]=raw[offset+60:offset+60+size];offset+=60+size+size%2
    if set(parts)!={'debian-binary','control.tar.gz','data.tar.gz'} or parts['debian-binary']!=b'2.0\n':raise ValueError('Invalid IPK inventory')
    return entries(parts['data.tar.gz'])

TILE = 'io.github.razdva122.cytvinstaller'
TILE_CODE = {'system_updater/product-generation.json', 'root-provision.py'}
LOCAL_CODE = {'local-data.js', 'local-catalog.js'}


def bundle_code(manifest):
    schema = manifest.get('product_schema', 1)
    if type(schema) is not int or schema not in (1, 2):
        raise ValueError('Unknown supervisor product generation')
    if schema == 2:
        local = LOCAL_CODE if 'local-data.js' in manifest.get('files', {}) else set()
        return CODE | TILE_CODE | local
    return CODE


def verify_bundle(bundle, *, historical_manifest=None):
    bundle = Path(bundle)
    if historical_manifest is None:
        manifest = json.loads(safe(bundle/'bundle.json'))
    else:
        manifest = json.loads(historical_manifest)
    files = manifest.get('files')
    extras = {'setup-system-updater.py', 'system-updater.ipk'}
    inventories = [bundle_code(manifest) | extras]
    if historical_manifest is not None and 'engine_version' not in manifest:
        inventories.append(LEGACY_CODE | extras)
    if (manifest.get('schema') != 1 or manifest.get('supervisor') != 1
            or not isinstance(files, dict) or set(files) not in inventories):
        raise ValueError('Unexpected supervisor bundle inventory')
    if manifest.get('product_schema') == 2 and safe(bundle/'system_updater/product-generation.json') != b'2\n':raise ValueError('Incorrect signed feed generation')
    for name, sha in files.items():
        if digest(safe(bundle/name)) != sha:
            raise ValueError('Supervisor bundle hash mismatch')
    return manifest

def infrastructure_name(name):
    if not isinstance(name,str):raise ValueError('Invalid infrastructure inventory')
    path=PurePosixPath(name)
    if path.is_absolute() or str(path)!=name or '..' in path.parts or '\\' in name or '\x00' in name or len(path.parts)<2 or path.parts[0] not in ('runtime','updater','service','support'):raise ValueError('Invalid infrastructure inventory')
    if path.parts[0]=='support' and name not in ('support/python_binding.py','support/python_boot.js','support/package_data.py','support/package_identity.py','support/updater/store.py','support/updater/package.py','support/startup_guard.py'):raise ValueError('Invalid infrastructure support path')
    return name

def infrastructure_paths(bundle):
    names=json.loads(safe(Path(bundle)/'infrastructure-paths.json'))
    if not isinstance(names,list) or not names or len(set(map(infrastructure_name,names)))!=len(names):raise ValueError('Invalid pinned infrastructure inventory')
    return names

def infrastructure_destination(name,runtime=Path('/var/lib/clean-your-tv-root/runtime'),updater=Path('/var/lib/clean-your-tv-root-updater/code'),service=Path('/var/lib/clean-your-tv-root/service')):
    kind,relative=infrastructure_name(name).split('/',1)
    path=Path({'runtime':runtime,'updater':updater,'service':service,'support':Path(runtime).parent}[kind])/relative
    if any(parent.is_symlink() for parent in path.parents):raise ValueError('Indirect infrastructure path')
    return path

def capture_infrastructure(names,runtime=Path('/var/lib/clean-your-tv-root/runtime'),updater=Path('/var/lib/clean-your-tv-root-updater/code'),service=Path('/var/lib/clean-your-tv-root/service')):
    files={};absent=[]
    for name in names:
        path=infrastructure_destination(name,runtime,updater,service)
        try:path.lstat()
        except FileNotFoundError:absent.append(name);continue
        files[name]=safe(path,os.geteuid())
    return files,sorted(absent)

def verify_infrastructure_inventory(item,files,pinned=None):
    absent=item.get('absent',[])
    if item.get('kind')!='infrastructure' or item.get('files')!={n:digest(b) for n,b in files.items()} or not files or not isinstance(absent,list) or any(not isinstance(n,str) for n in absent) or len(set(absent))!=len(absent) or set(absent)&set(files):raise ValueError('Invalid infrastructure inventory')
    names=set(files)|set(absent)
    for name in names:infrastructure_name(name)
    if pinned is not None and names!=set(pinned):raise ValueError('Baseline infrastructure inventory differs from pinned bootstrap inventory')
    return names

def infrastructure_readback(item,raw):
    for name,data in entries(raw).items():
        if safe(infrastructure_destination(name),os.geteuid())!=data:raise ValueError('Installed infrastructure baseline mismatch')
    for name in item.get('absent',[]):
        try:infrastructure_destination(name).lstat()
        except FileNotFoundError:continue
        raise ValueError('Absent infrastructure baseline changed')


def verify_baseline(baseline,bundle=None):
    baseline=Path(baseline);manifest=json.loads(safe(baseline/'baseline.json'))
    edition=manifest.get('edition');expected={'root','root-updater'} if edition=='root' else {'home','helper','updater'}
    if edition=='root':expected.add('root-infrastructure')
    schema = manifest.get('schema')
    if schema == 2:
        expected.discard('root-updater' if edition=='root' else 'updater')
    split = edition == 'no-root' and schema == 2 and manifest.get('supervisor') == 4
    if split:
        expected.add('overlay')
    if bundle is not None:
        bundle_schema = json.loads(safe(Path(bundle)/'bundle.json')).get('product_schema', 1)
        if schema != bundle_schema:raise ValueError('Baseline product generation mismatch')
    if type(schema) is not int or schema not in (1,2) or manifest.get('supervisor')!=(4 if split else 1) or edition not in ('root','no-root') or not re.fullmatch(r'v\d{1,4}\.\d{1,4}\.\d{1,4}',manifest.get('release','')) or {c['name'] for c in manifest['components']}!=expected or len(manifest['components'])!=len(expected):raise ValueError('Invalid baseline')
    graphics = None
    for item in manifest['components']:
        sha=item.get('sha256','')
        if not re.fullmatch('[a-f0-9]{64}',sha) or item.get('local') is not True:raise ValueError('Invalid baseline descriptor')
        raw=safe(baseline/'cache'/sha)
        if len(raw)!=item['size'] or digest(raw)!=sha:raise ValueError('Baseline hash mismatch')
        if item['name']=='root-infrastructure':
            files=entries(raw)
            verify_infrastructure_inventory(item,files,infrastructure_paths(bundle) if bundle is not None else None)
        else:
            app=APPS[item['name']];files=package_files(raw)
            info=json.loads(files['usr/palm/applications/'+app+'/appinfo.json'])
            if item['name'] in ('root','home','helper','overlay'):
                require_generation(info,schema)
                if edition == 'no-root' and ('cytvTripleOTA' in info) != split:
                    raise ValueError('Mixed baseline topology')
                if split:
                    check_split_package(files, info)
                    if item['name'] in ('overlay','home'):
                        signature = (info['version'], info.get('resolution'))
                        if graphics is not None and graphics != signature:
                            raise ValueError('Mismatched baseline Overlay')
                        graphics = signature
            if item.get('kind')!='ipk' or item.get('application')!=app or info.get('id')!=app or info.get('version')!=item['version']:raise ValueError('Baseline package identity mismatch')
    return manifest

def tgz(files,executable=None):
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode='w',format=tarfile.USTAR_FORMAT) as archive:
        channel='usr/palm/services/com.gathin.tvhome.renewal/state/home-control/.keep'
        if channel in files:
            for name in ('usr/palm/services/com.gathin.tvhome.renewal/state',
                         'usr/palm/services/com.gathin.tvhome.renewal/state/home-control'):
                item=tarfile.TarInfo(name);item.type=tarfile.DIRTYPE;item.mtime=1704067200
                item.uid,item.gid,item.mode=5999,5000,0o2770
                item.uname,item.gname='prisoner','jailer';archive.addfile(item)
        for name,raw in sorted(files.items()):
            item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o644;item.mtime=1704067200
            # Helper native binaries must remain runnable after rollback.
            if (name in executable if executable is not None else name.rsplit('/',1)[-1] in ('detach','relay','resume','boot-recover.sh')):item.mode=0o755
            archive.addfile(item,io.BytesIO(raw))
    return gzip.compress(buffer.getvalue(),mtime=0)

def check_split_package(files, info):
    app = info['id']
    expected = {APPS['home']: [APPS['home'] + '.renewal'], APPS['overlay']: [], APPS['helper']: [APPS['helper'] + '.service']}
    pkg = json.loads(files['usr/palm/packages/' + app + '/packageinfo.json'])
    if (pkg.get('services') != expected[app] or pkg.get('app') != app or pkg.get('id') != app
            or pkg.get('version') != info['version'] or (app == APPS['overlay']
                and any(k.startswith('usr/palm/services/') for k in files))):
        raise ValueError('Unexpected split service owner')


def require_generation(info, schema):
    app = info.get('id')
    if 'cytvSplitOverlay' in info or 'cytvTripleOTA' in info or app == APPS['overlay']:
        overlay = app == APPS['overlay']
        if (schema != 2 or APPS['home'] != 'click.cytv.home' or app not in (APPS['home'], APPS['helper'], APPS['overlay'])
                or any(type(info.get(k)) is not int or info[k] != 1 for k in ('cytvSplitOverlay', 'cytvTripleOTA'))
                or 'cytvPairOTA' in info or 'cytvProductGeneration' in info
                or info.get('visible', True) is not (not overlay)
                or (('cytvTwoPackage' in info) if overlay else info.get('cytvTwoPackage') is not True)
                or (app != APPS['helper'] and (info.get('resolution') not in ('1920x1080','1280x720')
                    or info.get('defaultWindowType') != ('overlay' if overlay else 'card')
                    or info.get('transparent') is not overlay))):
            raise ValueError('Use a complete public Home, Overlay and Helper installation')
        return
    if APPS['home'] == 'click.cytv.home' and info.get('id') in (APPS['home'], APPS['helper']):
        if (schema != 2 or info.get('cytvTwoPackage') is not True
                or type(info.get('cytvPairOTA')) is not int or info['cytvPairOTA'] != 1
                or 'cytvProductGeneration' in info or info.get('visible', True) is not True):
            raise ValueError('Install the matching OTA-capable Home and Helper first')
        return
    value = info.get('cytvProductGeneration', 1)
    if type(value) is not int or value != schema or schema == 2 and info.get('visible') is not False:
        raise ValueError('Install the matching Home with the installer before enabling updates')


def require_transition_home(installed,edition,schema=1,root=Path('/var/lib/clean-your-tv-root')):
    original = None
    app=APPS['root' if edition=='root' else 'home']
    if edition=='root' and schema==2:
        from package_identity import single_tile_original
        from package_data import read_verified
        original, _, inventory = single_tile_original(root, uid=os.geteuid())
        name = 'usr/palm/applications/'+app+'/appinfo.json'
        info = json.loads(read_verified(Path(installed)/name,sha256=inventory[name],limit=65536,installed=installed,uid=os.geteuid()))
    elif edition=='root':
        from package_identity import identity
        info=identity(app,installed=installed,uid=os.geteuid())
    else:info=json.loads(safe(Path(installed)/'usr/palm/applications'/app/'appinfo.json'))
    require_generation(info,schema)
    if edition=='no-root' and schema==2 and app != 'click.cytv.home':
        marker = b'window.CYTVNoRootConnection = "root-ssh";\n'
        if not safe(Path(installed)/'usr/palm/applications'/app/'apps.js').endswith(marker):
            raise ValueError('Use the No-root installation set up with the root SSH connection')
    if info.get('id')!=app or type(info.get('systemUpdateProtocol')) is not int or info['systemUpdateProtocol']!=1:raise ValueError('Install the transition Home from computer before enabling System Updates')
    return original

def snapshot(bundle,edition,output,installed=INSTALLED,runtime=Path('/var/lib/clean-your-tv-root/runtime'),updater=Path('/var/lib/clean-your-tv-root-updater/code'),service=Path('/var/lib/clean-your-tv-root/service')):
    require_normal_root()
    if Path(runtime).parent != Path('/var/lib/clean-your-tv-root'):require_normal_root(Path(runtime).parent)
    schema = verify_bundle(bundle).get('product_schema', 1)
    if schema == 2:
        names = ('root',) if edition == 'root' else ('home', 'helper')
    else:
        names = ('root','root-updater') if edition=='root' else ('home','helper','updater')
    split = False
    if edition == 'no-root' and schema == 2 and APPS['home'] == 'click.cytv.home':
        installed_apps = Path(installed)/'usr/palm/applications'
        home_info = json.loads(safe(installed_apps/APPS['home']/'appinfo.json'))
        split = 'cytvTripleOTA' in home_info
        if split:
            names = ('overlay', 'home', 'helper')
        elif any(os.path.lexists(Path(installed)/'usr/palm'/folder/APPS['overlay'])
                 for folder in ('applications','packages')):
            raise ValueError('Unexpected Overlay alongside pair')
    if edition not in ('root','no-root'):raise ValueError('Invalid edition')
    rooted={};desired={}
    if edition=='root':
        import package_identity
        from package_data import read_verified
        if schema == 2:
            descriptor, original, rooted['root'] = package_identity.single_tile_original(Path(runtime).parent, uid=os.geteuid())
        else:
            states={**package_identity.STATES,package_identity.ROOT:Path(runtime).parent,package_identity.UPDATER:Path(updater).parent}
            for name in names:
                app=APPS[name]
                rooted[name]=package_identity.inventory(app,states=states,uid=os.geteuid())
            # Root archive modes are original pinned metadata; Updater keeps its
            # original archive executable inventory through System publication.
            root_store=package_identity.store(Path(updater).parent,os.geteuid())
            descriptor=root_store.read('current')
            original=safe(Path(updater).parent/'cache'/(descriptor['sha256']+'.ipk'),os.geteuid())
            if len(original)!=descriptor['size'] or digest(original)!=descriptor['sha256'] or {n:digest(b) for n,b in package_files(original).items()}!=rooted['root']:raise ValueError('Root original cache/identity conflict')
        # Read modes only after the original private package has been checked.
        try:from updater.package import members
        except ModuleNotFoundError:from system_updater.support.package import members
        parts=members(original)
        with tarfile.open(fileobj=io.BytesIO(parts['data.tar.gz']),mode='r:gz') as archive:
            desired['root']={m.name for m in archive if m.isfile() and m.mode&0o111}
        if schema == 1:
            receipt=root_store.read('installed-package')
            if not isinstance(receipt,dict) or receipt.get('files')!=rooted['root-updater'] or not isinstance(receipt.get('executable'),list):raise ValueError('Root Updater original mode inventory unavailable')
            desired['root-updater']=set(receipt['executable'])
    else:require_transition_home(installed,edition,schema)
    output=Path(output);output.mkdir(mode=0o700);(output/'cache').mkdir(mode=0o700)
    components=[]
    for name in names:
        app=APPS[name];appinfo='usr/palm/applications/'+app+'/appinfo.json';packageinfo='usr/palm/packages/'+app+'/packageinfo.json'
        if edition=='root':
            files={n:read_verified(Path(installed)/n,sha256=h,limit=32*1024*1024,installed=installed,uid=os.geteuid()) for n,h in rooted[name].items()}
            info=json.loads(files[appinfo]);metadata=json.loads(files[packageinfo]);executable=desired[name]
            if name == 'root':require_generation(info,schema)
            if name=='root' and info.get('systemUpdateProtocol')!=1:raise ValueError('Transition Root required')
        else:
            info=json.loads(safe(Path(installed)/appinfo));metadata=json.loads(safe(Path(installed)/packageinfo));files={};executable=set()
        if edition == 'no-root' and schema == 2:
            require_generation(info, schema)
        if info.get('id')!=app or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',info.get('version','')):raise ValueError('Installed package identity invalid')
        services=metadata.get('services',[])
        allowed={'overlay':[],'home':['com.gathin.tvhome.renewal'],'helper':['com.local.nativehome.service'],'updater':['com.cleanyourtv.updater.service'],'root':['com.cleanyourtv.root.preview.service'],'root-updater':['com.cleanyourtv.root.updater.service']}
        if metadata.get('id')!=app or metadata.get('version')!=info['version'] or services!=allowed[name]:raise ValueError('Installed package services invalid')
        if edition!='root':
            prefixes=['usr/palm/applications/'+app,'usr/palm/packages/'+app]+['usr/palm/services/'+s for s in services]
            for prefix in prefixes:
                folder=Path(installed)/prefix
                for path in sorted(folder.rglob('*')):
                    rel=path.relative_to(folder)
                    channel=(name=='home' and prefix=='usr/palm/services/com.gathin.tvhome.renewal'
                             and rel.as_posix()=='state/home-control/.keep')
                    if 'state' in rel.parts and not channel:continue
                    if path.is_symlink():raise ValueError('Indirect installed package')
                    if path.is_file():
                        relative_name=prefix+'/'+rel.as_posix();files[relative_name]=safe(path)
                        if channel and files[relative_name]!=b'':raise ValueError('Nonempty Home channel sentinel')
                        if path.stat().st_mode&0o111:executable.add(relative_name)
        if schema == 2 and name == 'root':
            # Preserve the personalized, authenticated archive including its modes.
            raw = original
        else:
            control=('Package: '+app+'\nVersion: '+info['version']+'\nArchitecture: '+('arm' if name=='helper' else 'all')+'\nMaintainer: Clean Your TV\nDescription: Captured installed baseline\n').encode()
            raw=bytearray(b'!<arch>\n')
            for part,data in {'debian-binary':b'2.0\n','control.tar.gz':tgz({'control':control}),'data.tar.gz':tgz(files,executable)}.items():
                raw.extend(f'{part + "/":<16}{0:<12}{0:<6}{0:<6}{"100644":<8}{len(data):<10}`\n'.encode());raw.extend(data)
                if len(data)%2:raw.extend(b'\n')
            raw = bytes(raw)
        sha=digest(raw);(output/'cache'/sha).write_bytes(raw)
        components.append({'name':name,'kind':'ipk','application':app,'version':info['version'],'sha256':sha,'size':len(raw),'local':True})
    if edition=='root':
        files,absent=capture_infrastructure(infrastructure_paths(bundle),runtime,updater,service)
        raw=tgz(files);sha=digest(raw);(output/'cache'/sha).write_bytes(raw)
        components.append({'name':'root-infrastructure','kind':'infrastructure','version':components[0]['version'],'sha256':sha,'size':len(raw),'local':True,'files':{n:digest(b) for n,b in files.items()},'absent':absent})
    manifest={'schema':schema,'supervisor':4 if split else 1,'edition':edition,'release':'v0.0.0','notes':'Exact installed baseline captured during explicit computer setup.','components':components}
    (output/'baseline.json').write_text(json.dumps(manifest)+'\n')
    verify_baseline(output,bundle)
    return output


def permission_plan(*, single_tile=False, local_data=False):
    group=SERVICE+'.ui';launcher=SERVICE+'.launcher'
    clients={}
    homes = ('com.gathin.tvhome','com.cleanyourtv.root.preview')
    apps = homes if single_tile else homes + ('com.cleanyourtv.updater','com.cleanyourtv.root.updater')
    for app in apps:
        for pattern in (app,app+'-*'):clients[pattern]=[group]+([launcher] if app in ('com.gathin.tvhome','com.cleanyourtv.root.preview') else [])
    api={group:[SERVICE+'/'+m for m in ('check','status','rollback','reconcile')],launcher:[SERVICE+'/'+m for m in ('install','repair','restoreProfile','healthy')]}
    if single_tile:
        recovery=SERVICE+'.recovery'
        api[recovery]=[SERVICE+'/'+m for m in ('status','rollback','reconcile')]
        for pattern in (TILE,TILE+'-*'):clients[pattern]=[recovery]
    if single_tile and local_data:
        group = SERVICE + '.local-data'
        api[group] = [SERVICE + '/' + name for name in ('localApps','localInputs','localForeground','localWindows','localPower')]
        for pattern in (APPS['helper'], APPS['helper']+'-*'):
            clients[pattern] = [group]
    return {'role.json':{'appId':SERVICE,'type':'regular','allowedNames':[SERVICE],'permissions':[{'service':SERVICE,'inbound':list(clients),'outbound':[]}]},
            'client.json':clients,'api.json':api}

def atomic(path,raw,mode=0o600):
    path=Path(path);raw=raw.encode() if isinstance(raw,str) else raw
    for parent in path.parents:
        info=parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0,os.geteuid()) or (info.st_mode&0o022 and not info.st_mode&stat.S_ISVTX):raise ValueError('Unsafe destination parent')
    if os.path.lexists(path):safe(path,os.geteuid())
    tmp=path.with_name(path.name+'.system-new')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    try:
        with os.fdopen(fd,'wb') as stream:os.fchmod(stream.fileno(),mode);stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path);fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:
        if tmp.exists():tmp.unlink()

def require_legacy_idle(paths=None):
    paths=paths or [ROOT_UPDATER_TRANSACTION,INSTALLED/'usr/palm/services/com.cleanyourtv.updater.service/state/transaction.json']
    for path in paths:
        if os.path.lexists(path):
            value=json.loads(safe(path))
            if not isinstance(value,dict) or value.get('phase',value.get('status')) not in ('complete','healthy','rolled-back','aborted'):raise ValueError('Unfinished legacy update requires recovery before supervisor setup')
            if path==ROOT_UPDATER_TRANSACTION and value.get('homeResumePhase')!=value.get('phase'):raise ValueError('Pending legacy Root Home recovery must finish before supervisor setup')


def legacy_lockdown_targets(bases,root_updater):
    return {str(Path(base)/folder/name) for base in bases for folder,name in (('api-permissions.d','com.cleanyourtv.updater.permissions.json'),('','com.cleanyourtv.updater.permissions.receipt.json'))}|{str(Path(bases[0])/'api-permissions.d/com.cleanyourtv.root.updater.service.api.json'),str(Path(root_updater)/'registration.json')}

def apply_legacy_lockdown(state,bases=None,root_updater=Path('/var/lib/clean-your-tv-root-updater')):
    bases=[Path(p) for p in (bases or [BASE,Path('/var/luna-service2')])];root_updater=Path(root_updater);state=Path(state)
    receipt=state/'legacy-lockdown.json';allowed=legacy_lockdown_targets(bases,root_updater)
    forbidden={'com.cleanyourtv.updater.service/'+m for m in ('install','rollback','reconcile')}|{'com.cleanyourtv.root.updater.service/'+m for m in ('install','rollback','reconcile','ready','confirm')}|{'org.webosbrew.hbchannel.service/install'}
    def disabled(raw):
        value=json.loads(raw)
        if not isinstance(value,dict) or any(not isinstance(k,str) or not isinstance(v,list) or any(not isinstance(uri,str) for uri in v) for k,v in value.items()):raise ValueError('Invalid legacy API permissions')
        for methods in value.values():
            if any(uri.endswith('/*') and any(target.startswith(uri[:-1]) for target in forbidden) for uri in methods):raise ValueError('Unknown wildcard legacy mutating grant')
        return (json.dumps({k:[uri for uri in v if uri not in forbidden] for k,v in value.items()},sort_keys=True,separators=(',',':'))+'\n').encode()
    if os.path.lexists(receipt):value=json.loads(safe(receipt,os.geteuid()))
    else:
        files={}
        def add(path,raw,new):files[str(path)]={'original':raw.decode(),'disabled':new.decode(),'mode':stat.S_IMODE(path.stat().st_mode)}
        for base in bases:
            api=base/'api-permissions.d/com.cleanyourtv.updater.permissions.json';ownership=base/'com.cleanyourtv.updater.permissions.receipt.json'
            if not os.path.lexists(api) and not os.path.lexists(ownership):continue
            original=safe(api,os.geteuid());proof_raw=safe(ownership,os.geteuid());proof=json.loads(proof_raw)
            expected={str(base/folder/'com.cleanyourtv.updater.permissions.json') for folder in ('api-permissions.d','client-permissions.d','manifests.d')}
            if proof.get('schema')!=1 or not isinstance(proof.get('files'),list) or len(proof['files'])!=3 or {e.get('path') for e in proof['files']}!=expected:raise ValueError('Unknown legacy permission ownership')
            for entry in proof['files']:
                raw=safe(Path(entry['path']),os.geteuid())
                if raw.decode()!=entry.get('content') or digest(raw)!=entry.get('sha256'):raise ValueError('Legacy permission changed')
            new=disabled(original);add(api,original,new)
            for entry in proof['files']:
                if entry['path']==str(api):entry.update(content=new.decode(),sha256=digest(new))
            add(ownership,proof_raw,(json.dumps(proof,sort_keys=True,separators=(',',':'))+'\n').encode())
        api=bases[0]/'api-permissions.d/com.cleanyourtv.root.updater.service.api.json';registration=root_updater/'registration.json'
        if os.path.lexists(api) or os.path.lexists(registration):
            original=safe(api,os.geteuid());proof_raw=safe(registration,os.geteuid());proof=json.loads(proof_raw)
            if not isinstance(proof.get('files'),dict) or str(api) not in proof['files'] or proof['files'][str(api)].get('installed')!=original.decode():raise ValueError('Root updater permission ownership changed')
            new=disabled(original);add(api,original,new);proof['files'][str(api)]['installed']=new.decode()
            add(registration,proof_raw,(json.dumps(proof,sort_keys=True,separators=(',',':'))+'\n').encode())
        value={'schema':1,'files':files};atomic(receipt,json.dumps(value,sort_keys=True))
    if value.get('schema')!=1 or not isinstance(value.get('files'),dict) or set(value['files'])-allowed:raise ValueError('Unknown legacy lockdown receipt')
    for name,record in value['files'].items():
        if set(record)!={'original','disabled','mode'} or not isinstance(record['original'],str) or not isinstance(record['disabled'],str) or type(record['mode']) is not int or not 0<=record['mode']<=0o777 or record['mode']&0o022 or safe(Path(name),os.geteuid()) not in (record['original'].encode(),record['disabled'].encode()):raise ValueError('Legacy lockdown permission changed')
    for name,record in value['files'].items():
        if safe(Path(name),os.geteuid())!=record['disabled'].encode():atomic(Path(name),record['disabled'],record['mode'])
    return value


def installed_data(path,expected,installed,edition):
    if edition!='root':return safe(path)
    from package_data import read_verified
    return read_verified(path,sha256=digest(expected),limit=32*1024*1024,installed=installed,uid=os.geteuid())


def require_unprovisioned(state, *, cancelled_fence=False):
    state = Path(state)
    if not os.path.lexists(state):
        return
    if cancelled_fence:
        info = state.lstat()
        if (stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and not info.st_mode & 0o022
                and {path.name for path in state.iterdir()} <= {'bootstrap.json', 'daemon.lock', 'worker.lock'}
                and json.loads(safe(state/'bootstrap.json', os.geteuid())) == {'phase':'cancellation-admitted'}):
            return
    raise FileExistsError('Supervisor setup exists; inspect retained state from computer before changing it')


def preflight(bundle,baseline,state=STATE,installed=INSTALLED,base=BASE,hook=HOOK,*,cancelled_fence=False):
    require_normal_root()
    require_unprovisioned(state, cancelled_fence=cancelled_fence)
    require_legacy_idle()
    bundle=Path(bundle);baseline=Path(baseline);manifest=verify_bundle(bundle);current=verify_baseline(baseline,bundle)
    original = require_transition_home(installed,current['edition'],current['schema'])
    if current['edition'] == 'root' and current['schema'] == 2:
        component = next(c for c in current['components'] if c['name']=='root')
        if any(original[key] != component.get(key) for key in ('version','size','sha256')):
            raise ValueError('System baseline differs from original personalized Root package')
    if os.path.lexists(hook):raise FileExistsError('Supervisor boot hook exists')
    # Prove baseline payloads match installed files before creating any durable state.
    for item in current['components']:
        raw=safe(baseline/'cache'/item['sha256'])
        if item['kind']=='ipk':
            for name,data in package_files(raw).items():
                if installed_data(Path(installed)/name,data,installed,current['edition'])!=data:raise ValueError('Installed baseline payload mismatch: '+name)
        else:infrastructure_readback(item,raw)
    return manifest,current


def provision(bundle,baseline,state=STATE,installed=INSTALLED,base=BASE,hook=HOOK,install=None,refresh=None,*,request=None):
    require_normal_root()
    manifest,current=preflight(bundle,baseline,state,installed,base,hook)
    state=Path(state);bundle=Path(bundle);baseline=Path(baseline)
    recovery_pin = None
    if current['edition'] == 'root' and current['schema'] == 2:
        root = Path('/var/lib/clean-your-tv-root')
        raw = safe(root/'recovery-provision.json',os.geteuid())
        proof = json.loads(raw)
        if proof.get('mode') != 'recovery-only' or not isinstance(proof.get('files'),dict) or not proof['files']:
            raise ValueError('Missing verified Root recovery inventory')
        for name, expected in proof['files'].items():
            path = Path(name)
            if not path.is_relative_to(root) or '..' in path.parts or digest(safe(path,os.geteuid())) != expected:
                raise ValueError('Root recovery inventory differs from installed files')
        recovery_pin = {'schema':1,'sha256':digest(raw)}
    state.mkdir(mode=0o700);code=state/'code';code.mkdir(mode=0o700);(state/'cache').mkdir(mode=0o700)
    def record(name,value):atomic(state/(name+'.json'),json.dumps(value,sort_keys=True))
    own=safe(bundle/'system-updater.ipk')
    origin={'schema':1,'bundle':manifest,'package':{'sha256':manifest['files']['system-updater.ipk'],'size':len(own)}}
    if request is not None:origin['request']=request
    record('bootstrap-bundle',origin)
    # Retain the independently verified original before submission/source loss.
    # It gains installed authority only after exact terminal and full readback.
    atomic(state/'cache'/(digest(own)+'.ipk'),own)
    sys.path.insert(0,str(bundle))
    from python_binding import install_launcher
    install_launcher(state, atomic)
    record('bootstrap',{'phase':'prepared','edition':current['edition']})
    for name in bundle_code(manifest):
        path=code/name;path.parent.mkdir(parents=True,mode=0o700,exist_ok=True);atomic(path,safe(bundle/name))
    record('infrastructure',{'schema':1,'code':{name:manifest['files'][name] for name in sorted(bundle_code(manifest))}})
    for item in current['components']:atomic(state/'cache'/item['sha256'],safe(baseline/'cache'/item['sha256']))
    if recovery_pin:record('root-recovery-integrity', recovery_pin)
    record('baseline',current);record('current-'+current['edition'],current)
    if install is None:
        sys.path.insert(0,str(code));from observed_install import install
    require_legacy_idle()
    record('bootstrap',{'phase':'installing-supervisor'})
    terminal=install(APP,str(bundle/'system-updater.ipk'),timeout=180,on_ready=lambda:record('bootstrap',{'phase':'submitting-supervisor'}),on_accepted=lambda evidence:record('bootstrap',{'phase':'accepted-supervisor','evidence':evidence}))
    if terminal is not None:record('installed-terminal',terminal)
    return finish_registration(bundle,baseline,state,installed,base,hook,refresh)


def restart_registered_launcher(edition,rpc=None,*,single_tile=False):
    """Close the stale LS2 client and let normal Home routing reopen Root."""
    if edition not in ('root','no-root'):raise ValueError('Unknown launcher edition')
    if rpc is None:
        from system_updater.support.luna import call
        rpc=call
    app=APPS['root' if edition=='root' else 'home']
    if edition=='root' or single_tile:
        # A fresh TV-side install has never opened Root Home. Some SAMs reject
        # closing a stopped app without identifying it in the error response.
        try:inventory=rpc('luna://com.webos.applicationManager/running',{})
        except (RuntimeError,TimeoutError,ValueError):inventory=None
        running=inventory.get('running') if isinstance(inventory,dict) and inventory.get('returnValue') is True else None
        if (isinstance(running,list)
                and all(isinstance(row,dict) and isinstance(row.get('id'),str) and row['id'] for row in running)
                and all(row['id']!=app for row in running)):
            return
    reopen = edition=='no-root'
    if reopen and single_tile:
        # Registration must not move a stopped Helper or another app into Home.
        # Drop a background client's old grant; it reconnects on its next launch.
        try:foreground=rpc('luna://com.webos.applicationManager/getForegroundAppInfo',{})
        except (RuntimeError,TimeoutError,ValueError):foreground=None
        reopen=isinstance(foreground,dict) and foreground.get('returnValue') is True and foreground.get('appId')==app
    methods=('closeByAppId','launch') if reopen else ('closeByAppId',)
    for method in methods:
        try:reply=rpc('luna://com.webos.applicationManager/'+method,{'id':app})
        except RuntimeError as error:
            if method=='closeByAppId' and getattr(error,'stopped_launcher',None)==app:continue
            raise
        if not isinstance(reply,dict) or reply.get('returnValue') is not True:
            raise ValueError('Launcher '+method+' rejected after supervisor registration')


def finish_registration(bundle,baseline,state=STATE,installed=INSTALLED,base=BASE,hook=HOOK,refresh=None):
    require_normal_root()
    bundle=Path(bundle);baseline=Path(baseline);state=Path(state);code=state/'code'
    verify_bundle(bundle);current=verify_baseline(baseline,bundle)
    def record(name,value):atomic(state/(name+'.json'),json.dumps(value,sort_keys=True))
    from installation import terminal_install
    terminal=json.loads(safe(state/'installed-terminal.json',os.geteuid()))
    if not terminal_install(terminal,APP):raise ValueError('Exact supervisor terminal required')
    own=safe(bundle/'system-updater.ipk');files=package_files(own)
    binding=json.loads(safe(state/'bootstrap-bundle.json',os.geteuid()))
    pin={'sha256':digest(own),'size':len(own)}
    if binding.get('package')!=pin or binding.get('bundle')!=verify_bundle(bundle):raise ValueError('Original supervisor pin changed')
    if safe(state/'cache'/(pin['sha256']+'.ipk'),os.geteuid())!=own:raise ValueError('Original supervisor cache changed')
    from package_data import read_verified
    for name,data in files.items():
        read_verified(Path(installed)/name,sha256=digest(data),limit=32*1024*1024,installed=installed,uid=os.geteuid())
    version=json.loads(files['usr/palm/applications/'+APP+'/appinfo.json'])['version']
    record('installed-package',{'schema':1,'package':dict(pin,version=version,local=True),'files':{n:digest(b) for n,b in files.items()}})
    record('bootstrap',{'phase':'provisioning'})
    paths={'service':Path(base)/'services.d'/(SERVICE+'.service'),'role':Path(base)/'roles.d'/(SERVICE+'.service.json'),'client':Path(base)/'client-permissions.d'/(SERVICE+'.service.json'),'api':Path(base)/'api-permissions.d'/(SERVICE+'.api.json')}
    saved=json.loads(safe(state/'registration.json',os.geteuid())) if os.path.lexists(state/'registration.json') else None
    if saved is not None:
        if not isinstance(saved,dict) or set(saved.get('files',{}))!=set(map(str,paths.values())):raise ValueError('Unknown supervisor registration inventory')
        original={key:saved['files'][str(path)]['original'].encode() for key,path in paths.items()}
    else:original={key:safe(path,os.geteuid()) for key,path in paths.items()}
    expected='Exec=/usr/bin/run-js-service -n '+str(Path(installed)/'usr/palm/services'/SERVICE)
    if original['service'].decode().splitlines().count(expected)!=1 or json.loads(original['role']).get('appId')!=SERVICE:raise ValueError('Unexpected supervisor registration')
    runner=state/'run-service'
    atomic(runner,'#!/bin/sh\nset -eu\n[ "$#" -eq 0 ] || exit 2\nunset NODE_OPTIONS NODE_PATH\nexec /usr/bin/node '+str(code/'python_boot.js')+' '+str(state)+' '+str(code/'service-entry.py')+' service\n',0o700)
    local = 'local-data.js' in binding['bundle']['files'] and current['edition']=='no-root' and 'request' in binding
    plan=permission_plan(single_tile=current['schema']==2, local_data=local);role=json.loads(original['role']);role.update(plan['role.json'])
    updated={'service':original['service'].decode().replace(expected,'Exec='+str(runner)).encode(),'role':json.dumps(role).encode(),'client':json.dumps(plan['client.json']).encode(),'api':json.dumps(plan['api.json']).encode()}
    expected={'files':{str(paths[k]):{'original':original[k].decode(),'installed':v.decode()} for k,v in updated.items()}}
    if saved is not None and saved!=expected:raise ValueError('Supervisor registration receipt mismatch')
    for key,path in paths.items():
        if safe(path,os.geteuid()) not in (original[key],updated[key]):raise ValueError('Supervisor registration changed')
    record('registration',expected)
    for key,path in paths.items():atomic(path,updated[key],stat.S_IMODE(path.stat().st_mode))
    apply_legacy_lockdown(state)
    import startup_hook
    startup_hook.install_link(safe,atomic,state,Path(hook),APP,sha256=digest(files['usr/palm/applications/'+APP+'/appinfo.json']))
    if refresh is None:
        executable=next((p for p in (Path('/usr/bin/ls-control'),Path('/usr/sbin/ls-control')) if p.is_file()),None)
        if executable is None:raise ValueError('ls-control unavailable')
        subprocess.run([str(executable),'scan-services'],check=True,timeout=15,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        restart_registered_launcher(current['edition'],single_tile=current['schema']==2)
    else:refresh()
    require_legacy_idle()
    for item in current['components']:
        if item['kind']=='ipk':
            for name,data in package_files(safe(baseline/'cache'/item['sha256'])).items():
                if installed_data(Path(installed)/name,data,installed,current['edition'])!=data:raise ValueError('Installed baseline changed during bootstrap')
        else:infrastructure_readback(item,safe(baseline/'cache'/item['sha256']))
    record('bootstrap',{'phase':'complete','edition':current['edition'],'hardware_validated':False})
    return {'installed':True,'edition':current['edition'],'hardware_validated':False}

def resume(bundle,state=STATE,installed=INSTALLED,base=BASE,hook=HOOK,refresh=None,*,request=None):
    """Bounded explicit bootstrap continuation, using original cached baseline."""
    require_normal_root()
    from installation import terminal_install
    from python_binding import verify_binding
    state=Path(state);bundle=Path(bundle);manifest=verify_bundle(bundle)
    expected={'schema':1,'bundle':manifest,'package':{'sha256':manifest['files']['system-updater.ipk'],'size':len(safe(bundle/'system-updater.ipk'))}}
    try:binding=json.loads(safe(state/'bootstrap-bundle.json',os.geteuid()))
    except FileNotFoundError:binding=None
    if request is not None:expected['request']=request
    if binding!=expected:
        raise ValueError('Matching original bootstrap bundle and request proof required; retain state for recovery')
    verify_binding(state)
    receipt=json.loads(safe(state/'infrastructure.json',os.geteuid()))
    expected={name:manifest['files'][name] for name in sorted(bundle_code(manifest))}
    if receipt!={'schema':1,'code':expected}:raise ValueError('Unknown supervisor bootstrap infrastructure')
    for name,digest_value in expected.items():
        if digest(safe(state/'code'/name,os.geteuid()))!=digest_value:raise ValueError('Supervisor bootstrap code changed')
    current=verify_baseline(state,bundle)
    require_legacy_idle()
    phase=json.loads(safe(state/'bootstrap.json',os.geteuid())).get('phase')
    terminal=json.loads(safe(state/'installed-terminal.json',os.geteuid())) if os.path.lexists(state/'installed-terminal.json') else None
    def record(name,value):atomic(state/(name+'.json'),json.dumps(value,sort_keys=True))
    if not terminal_install(terminal,APP):
        if phase not in ('prepared','installing-supervisor'):raise ValueError('Supervisor submission outcome unknown')
        if any(os.path.lexists(Path(installed)/'usr/palm'/folder/name) for folder,name in (('applications',APP),('packages',APP),('services',SERVICE))) or os.path.lexists(hook):raise ValueError('Supervisor artifacts without terminal proof')
        from observed_install import install
        terminal=install(APP,str(bundle/'system-updater.ipk'),timeout=180,on_ready=lambda:record('bootstrap',{'phase':'submitting-supervisor'}),on_accepted=lambda evidence:record('bootstrap',{'phase':'accepted-supervisor','evidence':evidence}))
        record('installed-terminal',terminal)
        if not terminal_install(terminal,APP):raise ValueError('Exact supervisor terminal required')
    own=safe(bundle/'system-updater.ipk');cache=state/'cache'/(digest(own)+'.ipk')
    if not os.path.lexists(cache):atomic(cache,own)  # Explicit original-pin continuation, never SDK adoption.
    return finish_registration(bundle,state,state,installed,base,hook,refresh)


def execute(bundle,baseline,alias,identity=None,run=subprocess.run,edition=None,python='/usr/bin/python3',resume=False):
    if python not in ('/usr/bin/python3','/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea/bin/python3.13'):raise ValueError('Unapproved Python executable')
    manifest=verify_bundle(bundle)
    baseline_manifest=verify_baseline(baseline,bundle) if baseline is not None else None
    if baseline is None and edition not in ('root','no-root'):raise ValueError('Edition required')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',alias):raise ValueError('Use an explicit OpenSSH host alias')
    options=['-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=10']
    if identity is not None:options+=['-i',str(Path(identity).expanduser().resolve())]
    remote='/tmp/cytv-system-updater-'+uuid.uuid4().hex
    run(['ssh',*options,alias,'umask 077; test "$(id -u)" = 0 && mkdir '+shlex.quote(remote)],check=True,stdin=subprocess.DEVNULL)
    with tempfile.TemporaryDirectory(prefix='system-transfer-') as temporary:
        staging=Path(temporary).resolve();source=staging/'bundle';source.mkdir()
        for name in (*manifest['files'],'bundle.json'):
            target=source/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(safe(Path(bundle)/name))
        sources=[str(source)]
        if baseline_manifest is not None:
            target=staging/'baseline';target.mkdir();(target/'cache').mkdir()
            (target/'baseline.json').write_bytes(safe(Path(baseline)/'baseline.json'))
            for item in baseline_manifest['components']:(target/'cache'/item['sha256']).write_bytes(safe(Path(baseline)/'cache'/item['sha256']))
            sources.append(str(target))
        run(['scp','-O',*options,'-r',*sources,alias+':'+remote+'/'],check=True,stdin=subprocess.DEVNULL)
    remote_bundle=remote+'/bundle'
    argv=['env','-u','PYTHONHOME','-u','PYTHONPATH','PYTHONDONTWRITEBYTECODE=1','PYTHONNOUSERSITE=1',python,remote_bundle+'/setup-system-updater.py','--device','--apply','--bundle',remote_bundle]
    if resume:argv.append('--resume')
    if baseline is not None:argv+=['--baseline',remote+'/baseline']
    else:argv+=['--edition',edition]
    return run(['ssh',*options,alias,shlex.join(argv)],check=True,stdin=subprocess.DEVNULL)

def standalone_removal(store, lease):
    """Homebrew installs the pair without creating a Desktop No-root journal."""
    from installation import Busy, _optional_record
    match = re.fullmatch(r'product-([a-f0-9]{32})\.json', lease['journal'])
    if (not match or lease['owner'] != 'clean-removal' or lease['terminal']
            or lease['stage'] != 'verified-clean'):
        raise Busy()
    record = _optional_record(store, 'clean-removal-' + match[1])
    if (not isinstance(record, dict) or type(record.get('schema')) is not int or record['schema'] != 1
            or record.get('protocol') != 'clean-removal-v1' or record.get('operation') != match[1]
            or any(not isinstance(record.get(k), str) or not re.fullmatch('[a-f0-9]{32}', record[k])
                   for k in ('lease', 'removal'))
            or record.get('final_fence') != lease['id'] or record['lease'] == lease['id']
            or record.get('final_original_lease') != record['lease']
            or record.get('stage') != 'verified-clean' or record.get('state') != 'complete'
            or record.get('current') is not True or not isinstance(record.get('result'), dict)
            or any(record['result'].get(k) is not True for k in
                   ('removed', 'applications_services_startup_removed', 'private_cleanup_verified', 'verified_clean'))):
        raise Busy()
    return record


def bootstrap_operation(edition, resume, check, ownership=None, read=None, *, handoff_check=None, pair_setup=False):
    from installation import (JOURNALS, Ownership, archive_component_fences,
                              completed_no_root_fence, component_locks, device_operation)
    options={}
    if ownership is not None:options['ownership']=ownership
    if read is not None:options['read']=read
    if resume or (edition!='no-root' and not callable(edition)):
        return device_operation('system-bootstrap',recovery=resume,check=check,**options)
    ownership=ownership if ownership is not None else Ownership()
    journal=JOURNALS['system-bootstrap'][0]
    current=ownership.status()
    reserved=bool(current and not current['terminal'] and
                  (current['owner'],current['journal'],current['stage'])==('system-bootstrap',journal.name,'reserved')
                  and (edition() if callable(edition) else edition)=='no-root')
    checked = False

    def require_absence(apps):
        for app in apps:
            for folder in ('applications','packages','services'):
                name=app+'.service' if folder=='services' else app
                if os.path.lexists(INSTALLED/'usr/palm'/folder/name):
                    raise ValueError('Root or supervisor package remains')
            for folder in ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d'):
                directory=BASE/folder
                if directory.is_dir() and any(path.name.startswith(app+'.') for path in directory.iterdir()):
                    raise ValueError('Root or supervisor registration remains')

    def handoff(lease):
        nonlocal checked
        standalone = pair_setup and lease['owner'] == 'clean-removal'
        if not standalone and lease['owner'] != 'no-root':
            return False
        if (edition() if callable(edition) else edition) != 'no-root':
            return False
        record = (standalone_removal if standalone else completed_no_root_fence)(ownership.store, lease)
        roots=tuple(JOURNALS[name][0].parent for name in ('deploy','root-bootstrap','system-bootstrap'))
        require_normal_root()
        require_absence((APPS['root'],APPS['root-updater'],APP))
        for path in (HOOK,HOOK.with_name('50-clean-your-tv-root'),HOOK.with_name('51-clean-your-tv-root-updater'),
                     Path('/var/webos-profile/override/clean-your-tv-root.json')):
            if os.path.lexists(path):raise ValueError('Root or supervisor startup state remains')
        # Snapshot and validate the No-root baseline before moving any fences.
        with component_locks(roots,ownership.store.uid):
            (handoff_check or check)()
            checked = True
            from installation import _optional_record
            plan = _optional_record(ownership.store, 'component-fences-plan-'+record['operation'])
            successor = lease['id']
            if isinstance(plan, dict) and plan.get('successor') != successor:
                if standalone:
                    raise ValueError('component_fence_conflict')
                # An earlier bootstrap may have archived every fence and failed
                # before reserving System ownership. Reuse only that exact
                # fully archived plan and authenticate its completed No-root leg.
                if any(os.path.lexists(root) for root in roots):
                    raise ValueError('component_fence_conflict')
                earlier = plan.get('successor')
                if not isinstance(earlier, str) or not re.fullmatch('[a-f0-9]{32}', earlier):
                    raise ValueError('component_fence_conflict')
                from itertools import islice
                names = list(islice(Path(ownership.store.root).glob('no-root-*.json'), 4097))
                matches = []
                if len(names) > 4096:
                    raise ValueError('component_fence_conflict')
                for path in names:
                    binding = _optional_record(ownership.store, path.name)
                    if isinstance(binding, dict) and binding.get('lease') == earlier:
                        matches.append(path.name)
                if len(matches) != 1:
                    raise ValueError('component_fence_conflict')
                prior = dict(lease, id=earlier, journal=matches[0])
                if completed_no_root_fence(ownership.store, prior) != record:
                    raise ValueError('component_fence_conflict')
                successor = earlier
            archive_component_fences(ownership.store,record,successor,roots,require_cancelled=True)
        return True

    def eligible():
        if reserved:
            # A reservation can survive a crash before provision creates its
            # state. Continue only if there is no evidence of package effects.
            if ownership.status()!=current or os.path.lexists(journal.parent) or os.path.lexists(HOOK):
                raise ValueError('Reserved supervisor bootstrap requires recovery')
            require_absence((APP,))
        if not checked:
            check()
    options['ownership']=ownership
    return device_operation('system-bootstrap',recovery=reserved,check=eligible,
                            handoff=None if reserved else handoff,**options)



def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--bundle',type=Path,required=True);parser.add_argument('--baseline',type=Path);parser.add_argument('--edition',choices=('root','no-root'));parser.add_argument('--ssh');parser.add_argument('--identity',type=Path);parser.add_argument('--apply',action='store_true');parser.add_argument('--device',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--python',default='/usr/bin/python3',choices=('/usr/bin/python3','/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea/bin/python3.13'))
    parser.add_argument('--resume',action='store_true',help='Explicit bounded continuation of retained bootstrap; never replay unknown submissions')
    parser.add_argument('--setup-id',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.setup_id is not None and (not re.fullmatch('[a-f0-9]{32}',args.setup_id) or not args.device or args.edition!='no-root'
                                      or args.baseline is not None or verify_bundle(args.bundle).get('product_schema')!=2):
        parser.error('Invalid single-tile host setup request')
    if args.device:
        if not args.apply or os.geteuid()!=0 or not Path('/usr/bin/luna-send').is_file() or sys.version_info<(3,9):raise PermissionError('Explicit root webOS Python 3.9+ setup required')
        policy = 'process.versions.node === "0.12.2"' if LEGACY_NODE_BETA else 'Number(process.versions.node.split(".")[0])>=8'
        subprocess.run(['/usr/bin/node','-e','process.exit(('+policy+')?0:1)'],check=True)
        sys.path.insert(0,str(args.bundle))
        from installation import Ownership, read_journal, JOURNALS
        with tempfile.TemporaryDirectory(prefix='system-baseline-') as tmp:
            selected=[args.baseline]
            def eligible(cancelled_fence=False):
                require_normal_root()
                if args.resume:
                    current=Ownership().status()
                    if not current or current['terminal'] or (current['owner'],current['journal'])!=('system-bootstrap','bootstrap.json') or read_journal(JOURNALS['system-bootstrap'][0]) is None:
                        raise ValueError('No matching pending supervisor bootstrap; inspect retained state')
                    return
                if selected[0] is None:
                    if not args.edition:parser.error('--edition is required without --baseline')
                    # Snapshot is private staging only, under the global mutex.
                    require_unprovisioned(STATE, cancelled_fence=cancelled_fence)
                    selected[0]=snapshot(args.bundle,args.edition,Path(tmp)/'baseline')
                preflight(args.bundle,selected[0],cancelled_fence=cancelled_fence)
            edition=(lambda: verify_baseline(args.baseline,args.bundle)['edition']) if args.baseline else args.edition
            with bootstrap_operation(edition,args.resume,eligible,handoff_check=lambda:eligible(cancelled_fence=True),
                                     pair_setup=args.setup_id is not None) as lease:
                request={'id':args.setup_id,'lease':lease['id']} if args.setup_id else None
                result=resume(args.bundle,request=request) if args.resume else provision(args.bundle,selected[0],request=request)
                if request:result['setup_id']=request['id']
                print(json.dumps(result))
        return
    verify_bundle(args.bundle);baseline=verify_baseline(args.baseline,args.bundle) if args.baseline else {'edition':args.edition}
    if not baseline['edition']:parser.error('--edition is required without --baseline')
    print(json.dumps({'operation':'one-time-system-updater-setup','edition':baseline['edition'],'permissions':permission_plan(single_tile=verify_bundle(args.bundle).get('product_schema')==2),'hardware_validated':False},indent=2))
    if args.apply:
        if not args.ssh:parser.error('--apply requires --ssh')
        execute(args.bundle,args.baseline,args.ssh,args.identity,edition=baseline['edition'],python=args.python,resume=args.resume)

if __name__=='__main__':main()
