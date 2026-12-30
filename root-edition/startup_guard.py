"""Private boot entry: shared package identity is DATA, never executable input."""
import os
import stat
from pathlib import Path
import subprocess
import sys
import package_identity as packages
from package_identity import identity, worker_allowed, TransitionUnknown, system_recovery_allowed, verify_standalone_boot

OWNERS={'com.cleanyourtv.root.preview':Path('/var/lib/clean-your-tv-root'),
        'com.cleanyourtv.root.updater':Path('/var/lib/clean-your-tv-root-updater'),
        'com.cleanyourtv.system.updater':Path('/var/lib/clean-your-tv-system-updater')}
INSTALLED=Path('/media/developer/apps')
INSTALLATION=Path('/var/lib/clean-your-tv-installation')


def present(owner):
    try:
        identity(owner,purpose='admission',installed=INSTALLED,full=True)
    except (OSError,ValueError,TypeError,KeyError):
        if owner!='com.cleanyourtv.root.preview':return False
        try:verify_standalone_boot(OWNERS, INSTALLATION, INSTALLED, uid=os.geteuid())
        except (OSError,ValueError,TypeError,KeyError,ImportError):return False
    return True


def registered_apps():
    from system_updater.support.luna import call
    try:
        reply = call('luna://com.webos.applicationManager/dev/listApps', {}, timeout=3)
    except (RuntimeError, TimeoutError):
        reply = call('luna://com.webos.applicationManager/listApps', {}, timeout=3)
    apps = reply.get('apps')
    if not isinstance(apps, list) or not all(isinstance(app, dict) and
            isinstance(app.get('id'), str) and app['id'] for app in apps):
        raise ValueError('Incomplete application list')
    return {app['id'] for app in apps}


def single_tile_root():
    if packages.ROOT not in OWNERS or not os.path.lexists(
            OWNERS[packages.ROOT] / packages.SINGLE_TILE_ORIGINAL):
        return False
    baseline = packages.store(OWNERS[packages.SYSTEM], os.geteuid()).read('baseline')
    return isinstance(baseline, dict) and baseline.get('schema') == 2 and baseline.get('edition') == 'root'


def home_directories_gone():
    for folder, name in (('applications', packages.ROOT), ('packages', packages.ROOT),
                         ('services', packages.ROOT + '.service')):
        parent = INSTALLED / 'usr/palm' / folder
        if not stat.S_ISDIR(parent.lstat().st_mode):
            return False
        try:
            (parent / name).lstat()
            return False
        except FileNotFoundError:
            pass
    return True


def root_worker_needed():
    """Only the supervisor has the bounded bus reader. Keep pending recovery available."""
    from installation import Busy, Ownership, pending_journals
    from startup_hook import retire_root_links
    ownership = Ownership(packages.store(INSTALLATION, os.geteuid()))
    try:
        with ownership._lock(create=False):
            lease = ownership.status()
            if not lease:
                return False
            if not lease['terminal']:
                return lease['owner'] in ('system-update', 'system-engine')
            try:
                pending_journals(None)
            except Busy:
                # A writer may have recorded its last phase before resuming Home.
                return True
        if not home_directories_gone():
            return False
        apps = registered_apps()
        if packages.ROOT in apps or packages.SYSTEM not in apps:
            return False
        # Never hold the installer mutex across a bus request.
        with ownership._lock(create=False):
            if ownership.status() != lease:
                return False
            pending_journals(None)
            if home_directories_gone() and single_tile_root():
                retire_root_links(OWNERS, lambda path: packages.safe_bytes(
                    path, limit=65536, uid=os.geteuid()))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, ImportError):
        pass  # No positive removal evidence. Retry next boot without starting an idle worker.
    return False


def start(owner):
    if owner not in OWNERS:raise ValueError('Foreign startup owner')
    try:
        if not worker_allowed(owner):return False
    except (OSError,ValueError,TypeError,KeyError):return False
    if not present(owner):
        if owner=='com.cleanyourtv.root.preview':return False
        try:identity(owner,purpose='worker',installed=INSTALLED,full=True)
        except TransitionUnknown:pass
        except (OSError,ValueError,TypeError,KeyError):
            if owner!='com.cleanyourtv.system.updater':return False
            try:
                if not system_recovery_allowed(OWNERS[owner]):return False
            except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError):return False
    elif owner == packages.SYSTEM:
        # Only a normally admitted supervisor may retire orphaned hooks.
        # The visible Setup client is optional and has no startup authority.
        try:
            home = INSTALLED / 'usr/palm/applications' / packages.ROOT / 'appinfo.json'
            if not home.is_file() and single_tile_root() and not root_worker_needed():
                return False
        except (OSError, ValueError, TypeError, KeyError):
            return False
    state=OWNERS[owner]
    if owner=='com.cleanyourtv.root.preview':
        subprocess.run(['/bin/sh',str(state/'service/boot-recover.sh'),'mark'],check=True)
    else:
        code=state/'code'
        runner='run-system-updater.py' if owner=='com.cleanyourtv.system.updater' else 'run-updater.py'
        subprocess.Popen(['/usr/bin/node',str(code/'python_boot.js'),str(state),str(code/runner),'worker'],
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                         start_new_session=True,close_fds=True)
    return True


if __name__=='__main__':
    if os.geteuid()!=0 or len(sys.argv)!=2:raise SystemExit('Root owner boot required')
    start(sys.argv[1])
