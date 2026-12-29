"""Private guarded startup wrappers. Legacy receipts authorize migration/removal only."""
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

HOOK = Path('/var/lib/webosbrew/init.d/50-clean-your-tv-root')
STATE = Path('/var/lib/clean-your-tv-root')
INSTALLED = Path('/media/developer/apps')
EXPECTED_UID = 0
OWNERS = {'com.cleanyourtv.root.preview':'/var/lib/clean-your-tv-root',
          'com.cleanyourtv.root.updater':'/var/lib/clean-your-tv-root-updater',
          'com.cleanyourtv.system.updater':'/var/lib/clean-your-tv-system-updater'}
CONTENT = b'#!/bin/sh\nexec /usr/bin/python3 /var/lib/clean-your-tv-root/runtime/boot_gate.py mark\n'


def managed_content():
    return ('#!/bin/sh\nexec /bin/sh '+str(STATE/'service/boot-recover.sh')+' mark\n').encode()


def previous_managed_content():
    return ('#!/bin/sh\nexec '+str(STATE/'python-launcher')+' /var/lib/clean-your-tv-root/runtime/boot_gate.py mark\n').encode()


def packaged_content(owner):
    state=OWNERS[owner]
    app='/media/developer/apps/usr/palm/applications/'+owner
    prefix='#!/bin/sh\nset -eu\nunset NODE_OPTIONS NODE_PATH\n[ "$#" -eq 0 ] || exit 2\n[ -f '+app+'/appinfo.json ] || exit 0\n'
    if owner=='com.cleanyourtv.root.preview':
        return (prefix+'[ -f '+state+'/service/boot-recover.sh ] || exit 0\nexec /bin/sh '+state+'/service/boot-recover.sh mark\n').encode()
    runner='run-system-updater.py' if owner=='com.cleanyourtv.system.updater' else 'run-updater.py'
    return (prefix+'[ -f '+state+'/code/python_boot.js ] || exit 0\n[ -f '+state+'/code/'+runner+' ] || exit 0\n/usr/bin/node '+state+'/code/python_boot.js '+state+' '+state+'/code/'+runner+' worker </dev/null >/dev/null 2>&1 &\n').encode()


def trusted_directory(path):
    for parent in (path,*path.parents):
        info=parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=EXPECTED_UID or info.st_mode&0o022:
            raise ValueError('Unsafe startup hook directory')


def regular(path, secure):
    trusted_directory(path.parent)
    info=path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid!=EXPECTED_UID
            or info.st_nlink!=1 or info.st_mode&0o022):raise ValueError('Unsafe startup hook file')
    return secure(path)


def target_path(owner):
    if owner not in OWNERS:raise ValueError('Foreign startup owner')
    return INSTALLED/'usr/palm/applications'/owner/'startup.sh'


def target_receipt(secure,hook,owner,missing=False):
    # Saved exact v2 shape authorizes unlink/migration without trusting its target.
    return dict(version=2,path=str(hook),target=str(target_path(owner)),owner_app=owner,
                target_sha256=hashlib.sha256(packaged_content(owner)).hexdigest())


def private_content(owner):
    if owner not in OWNERS:raise ValueError('Foreign startup owner')
    state=OWNERS[owner];code=state if owner=='com.cleanyourtv.root.preview' else state+'/code'
    return ('#!/bin/sh\nunset NODE_OPTIONS NODE_PATH PYTHONHOME PYTHONPATH\n'
            'exec /usr/bin/node '+code+'/python_boot.js '+state+' '+code+'/startup_guard.py '+owner+'\n').encode()


def private_receipt(hook,owner):
    return dict(version=3,path=str(hook),owner_app=owner,sha256=hashlib.sha256(private_content(owner)).hexdigest())


def guarded_content(owner):
    # Keep HBC's init loop free while the private guard checks the installed package.
    return private_content(owner).replace(b'exec /usr/bin/node ', b'/usr/bin/node ').rstrip() + b' </dev/null >/dev/null 2>&1 &\n'


def guarded_receipt(state, hook, owner):
    return dict(version=4, path=str(hook), owner_app=owner, target=str(state/'startup-private.sh'),
                target_sha256=hashlib.sha256(guarded_content(owner)).hexdigest())


def check_guard(secure, target, owner):
    if (regular(target, secure) != guarded_content(owner)
            or stat.S_IMODE(target.lstat().st_mode) != 0o700):
        raise ValueError('Private startup guard drift')


def legacy_receipt(saved,hook,legacy):
    if (not isinstance(saved,dict) or set(saved)!={'version','path','content'}
            or type(saved.get('version')) is not int or saved['version']!=1
            or saved.get('path')!=str(hook) or saved.get('content') not in [b.decode() for b in legacy]):
        raise ValueError('Unexpected startup hook receipt')
    return saved['content'].encode()


def verify_link(hook,saved):
    info=hook.lstat()
    if (not stat.S_ISLNK(info.st_mode) or info.st_uid!=EXPECTED_UID
            or os.readlink(hook)!=saved['target']):raise ValueError('Startup hook drift')


def owned_legacy(owner,state):
    if owner=='com.cleanyourtv.root.preview':return (CONTENT,managed_content(),previous_managed_content())
    if owner not in OWNERS:raise ValueError('Foreign startup owner')
    code=Path(state)/'code';runner='run-system-updater.py' if owner=='com.cleanyourtv.system.updater' else 'run-updater.py'
    tail=' '+str(code/runner)+' worker </dev/null >/dev/null 2>&1 &\n'
    return (('#!/bin/sh\n/usr/bin/python3'+tail).encode(),
            ('#!/bin/sh\nunset NODE_OPTIONS NODE_PATH\n/usr/bin/node '+str(code/'python_boot.js')+' '+str(state)+tail).encode())


def verify_previous(saved,hook,owner,legacy):
    if not isinstance(saved,dict) or type(saved.get('version')) is not int:raise ValueError('Unexpected previous startup receipt')
    if saved['version']==1:legacy_receipt(saved,hook,legacy)
    elif saved['version']==3:
        if saved!=private_receipt(hook,owner):raise ValueError('Unexpected private startup receipt')
    elif saved!=target_receipt(None,hook,owner):raise ValueError('Unexpected previous startup receipt')


def verify_existing(secure,state,hook,owner,legacy,saved):
    if not isinstance(saved,dict) or type(saved.get('version')) is not int:raise ValueError('Unexpected startup hook receipt')
    if saved['version']==1:
        content=legacy_receipt(saved,hook,legacy)
        if os.path.lexists(hook) and (regular(hook,secure)!=content or stat.S_IMODE(hook.lstat().st_mode)!=0o700):raise ValueError('Startup hook drift')
        return
    if saved['version'] == 4:
        if saved != guarded_receipt(state, hook, owner):
            raise ValueError('Unexpected private startup link')
        target = Path(saved['target'])
        if os.path.lexists(target):
            check_guard(secure, target, owner)
        if not os.path.lexists(hook):
            return
        if hook.is_symlink() and os.readlink(hook) == str(target):
            verify_link(hook, saved)
            return
    else:
        verify_previous(saved,hook,owner,legacy)
        if not os.path.lexists(hook):
            return
        if saved['version']==2 and hook.is_symlink():
            verify_link(hook,saved)
            return
        if (saved['version']==3 and not hook.is_symlink() and regular(hook,secure)==private_content(owner)
                and stat.S_IMODE(hook.lstat().st_mode)==0o700):
            return
    # A new receipt is durable before hook replacement. Exact prior proof survives.
    previous=json.loads(regular(state/'startup-hook.previous.json',secure))
    verify_previous(previous,hook,owner,legacy)
    if previous['version'] >= saved['version']:
        raise ValueError('Unexpected previous startup receipt')
    verify_existing(secure,state,hook,owner,legacy,previous)


def sync_directory(path):
    directory=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory)
    finally:os.close(directory)


def publish_guard(target, owner):
    fd,name=tempfile.mkstemp(dir=target.parent,prefix='.cytv-guard-')
    try:
        with os.fdopen(fd,'wb') as output:
            os.fchmod(output.fileno(),0o700)
            output.write(guarded_content(owner))
            output.flush()
            os.fsync(output.fileno())
        os.replace(name,target)
        sync_directory(target.parent)
    finally:
        if os.path.lexists(name):os.unlink(name)


def install_link(secure,write,state,hook,owner,legacy=(),sha256=None):
    state,hook=Path(state),Path(hook)
    legacy=legacy or owned_legacy(owner,state)
    trusted_directory(hook.parent)
    receipt=state/'startup-hook.json'
    saved=json.loads(regular(receipt,secure)) if os.path.lexists(receipt) else None
    if os.path.lexists(state/'startup-hook.previous.json'):
        if saved is None:raise ValueError('Previous startup receipt without ownership')
        verify_previous(json.loads(regular(state/'startup-hook.previous.json',secure)),hook,owner,legacy)
    if saved is not None:verify_existing(secure,state,hook,owner,legacy,saved)
    elif os.path.lexists(hook):raise ValueError('Startup hook name collision')
    trusted_directory(state)
    value=guarded_receipt(state,hook,owner)
    target=Path(value['target'])
    if os.path.lexists(target):
        if saved!=value:raise ValueError('Private startup guard collision')
        if hook.is_symlink() and os.readlink(hook)==str(target):return
    if sha256 is None:
        from package_identity import identity
        info=identity(owner,purpose='admission',installed=INSTALLED,uid=EXPECTED_UID)
    else:
        from package_data import read_verified
        info=json.loads(read_verified(target_path(owner).parent/'appinfo.json',sha256=sha256,installed=INSTALLED,uid=EXPECTED_UID))
    if not isinstance(info,dict) or info.get('id')!=owner:raise ValueError('Startup owner identity changed')
    if saved and saved != value:
        previous=state/'startup-hook.previous.json'
        proof=saved
        if os.path.lexists(hook) and os.path.lexists(previous):
            # A v2/v3 migration can itself be pending over an older hook.
            if (saved['version']==2 and not hook.is_symlink() or
                    saved['version']==3 and (hook.is_symlink() or regular(hook,secure)!=private_content(owner))):
                proof=json.loads(regular(previous,secure))
        write(previous,json.dumps(proof))
    write(receipt,json.dumps(value))
    if not os.path.lexists(target):
        publish_guard(target,owner)
    check_guard(secure,target,owner)
    # A temporary directory keeps the link name private until atomic replacement.
    with tempfile.TemporaryDirectory(dir=hook.parent,prefix='.cytv-startup-') as tmp:
        link=Path(tmp)/'link'
        link.symlink_to(target)
        os.replace(link,hook)
        sync_directory(hook.parent)


def remove_link(secure,state,hook,owner,legacy=()):
    state,hook=Path(state),Path(hook)
    legacy=legacy or owned_legacy(owner,state)
    receipt=state/'startup-hook.json'
    if not os.path.lexists(receipt):return
    trusted_directory(hook.parent)
    saved=json.loads(regular(receipt,secure))
    verify_existing(secure,state,hook,owner,legacy,saved)
    if os.path.lexists(hook):
        hook.unlink()
        sync_directory(hook.parent)
    if saved['version']==4:
        target=Path(saved['target'])
        if os.path.lexists(target):
            target.unlink()
            sync_directory(state)
    # Both receipts survive interrupted/repeated removal.


def install(secure,write):
    from package_identity import bootstrap_inventory
    files=bootstrap_inventory(STATE,uid=EXPECTED_UID)
    install_link(secure,write,STATE,HOOK,'com.cleanyourtv.root.preview',
                 (CONTENT,managed_content(),previous_managed_content()),
                 sha256=files['usr/palm/applications/com.cleanyourtv.root.preview/appinfo.json'])


def remove(secure):
    remove_link(secure,STATE,HOOK,'com.cleanyourtv.root.preview',
                (CONTENT,managed_content(),previous_managed_content()))


def retire_setup_links(states, secure):
    """Validate both v4 receipts before unlinking. Keep the supervisor last for retries."""
    links = ((HOOK, 'com.cleanyourtv.root.preview'),
             (HOOK.with_name('52-clean-your-tv-system-updater'), 'com.cleanyourtv.system.updater'))
    trusted_directory(HOOK.parent)
    for hook, owner in links:
        state = states[owner]
        saved = json.loads(regular(state / 'startup-hook.json', secure))
        if saved != guarded_receipt(state, hook, owner):
            raise ValueError('Expected private startup link')
        if os.path.lexists(hook):
            verify_link(hook, saved)
        target = Path(saved['target'])
        if os.path.lexists(target):
            check_guard(secure, target, owner)
    for hook, owner in links:
        remove_link(secure, states[owner], hook, owner)
