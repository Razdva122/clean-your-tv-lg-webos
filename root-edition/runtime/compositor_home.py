"""Schema2 C1 and schema3 capability-admitted experimental compositor routing.

The native guardian owns stop/input/control/broker leases. This interpreter owns
only the configd inverse transaction and conservative lifecycle return hints.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import struct
import sys
import time
import uuid
try: from . import c1_gate as legacy
except ImportError: import c1_gate as legacy

STATE = legacy.STATE
APP = legacy.APP
BACKEND = legacy.BACKEND
ROUTING = 'compositor-keyfilter-v1'
KEY = 'com.webos.surfacemanager.keyFilters'
FACTORY_FILTERS = Path('/etc/configd/layers/base/com.webos.surfacemanager.json')
CONFIGD_FACTORY_DB = Path('/var/preferences/configd_factory_db.json')
STOCK = 'com.webos.app.home'
LIVE_TV = 'com.webos.app.livetv'
# Identical stock short-Home handler in LG W20P and W20H firmware 04.64.00.
WEBOS5_RIBBON_SYSTEM_UI_SHA256 = 'c61f1a202c8237eeb9ad51fa49b26f23d21d39af9aa5639a69e5a1c504585e67'
# Direct Home-key dispatch replayed on LG W21 firmware (#687, #954, #440).
W21_SYSTEM_UI_SHA256 = frozenset({
    'abbe33ff0b1bc44126f7115cdb51cb7bd5c5d51066504f61a15a19913010e3db',
    '3e6a31ecb65cac7a55adb38ae5c6ceed96675a13d2ae18212a825ccebc0d5743',
    'c2f58455b1f5255171ede3fe0d27b372f41aa3fef45829376ecc16910f1067df',  # LM21U 03.34.90
})
# W23O build 2604 sends homeKey directly to LG Home (issue 133).
C3_SYSTEM_UI_SHA256 = 'dcd028507bfe9c81061aa70141c34a6ade08bac68fe9cc0dbb6771db7cf5e4b3'
C3_NATIVE_HOME_SHA256 = 'faf9a0fa17c9daab3c7cb353b360ca057b71918a10d9d95b6719574fa361a160'
C3_FILTERS_SHA256 = 'ef2b65c31a67b6d50c66b066ffa3285d00875574a0b35d7785ec964cc5f375a8'
CARD = '_WEBOS_WINDOW_TYPE_CARD'
HOME = '_WEBOS_WINDOW_TYPE_HOME'
SCREENSAVER = ('com.webos.app.screensaver', '_WEBOS_WINDOW_TYPE_SCREENSAVER')
STOCK_APPINFO = Path('/usr/palm/applications/com.webos.app.home/appinfo.json')
MOUNTINFO = Path('/proc/self/mountinfo')
INPUT_BINDINGS = Path('/home/root/.config/lginputhook/keybinds.json')
OTHER_HOME_STATE = tuple(Path(p) for p in ('/media/developer/cleanyourtv',
    '/var/lib/luma-home', '/var/lib/webosbrew/homechooser'))
secure = legacy.secure
atomic = legacy.atomic
boot_identity = legacy.boot_identity
verify_ready = legacy.verify_ready


def luna(uri,payload,timeout=5,allow_failure=False,*,named=False,cleanup_timeout=1):
    # The controller runs as a standalone private runtime script, independently
    # of the provisioning process's package search path and working directory.
    try: from .transport import call
    except ImportError: from transport import call
    return call(uri,payload,timeout=timeout,allow_failure=allow_failure,
                named=named,cleanup_timeout=cleanup_timeout)


def admission_valid(value):
    """A recorded observation, not a compatibility claim or model allowlist."""
    if not isinstance(value,dict) or set(value)!={'model','firmware','webos','target_sha256','target'}:
        return False
    target=value['target']
    return (isinstance(value['model'],str) and re.fullmatch(r'[A-Za-z0-9._-]{1,128}',value['model']) is not None
        and isinstance(value['firmware'],str) and legacy.VERSION.fullmatch(value['firmware']) is not None
        and isinstance(value['webos'],str) and legacy.VERSION.fullmatch(value['webos']) is not None
        and isinstance(value['target_sha256'],str) and legacy.DIGEST.fullmatch(value['target_sha256']) is not None
        and isinstance(target,dict) and set(target)=={'dev','ino','size','mtime_ns'}
        and all(type(v) is int and 0<=v<2**63 for v in target.values()) and target['ino']>0 and target['size']>=52)


def selection(root=STATE, uid=0):
    path = Path(root)/'home-backend.json'
    if not os.path.lexists(path):
        if os.path.lexists(Path(root)/'c1-keyfilter'):
            raise ValueError('Missing compositor selection; retain recovery evidence')
        return None
    value = json.loads(secure(path, uid, 8192))
    if (not isinstance(value, dict) or set(value) != {'schema','backend','experimental','routing','native_sha256','admission'}
            or type(value['schema']) is not int or value['schema'] not in (2,3,4,5)
            or value['backend'] != BACKEND or value['routing'] != ROUTING or value['experimental'] is not True
            or not isinstance(value['native_sha256'],str) or not legacy.DIGEST.fullmatch(value['native_sha256'])
            or not (legacy.admission_valid(value['admission']) if value['schema']==2 else admission_valid(value['admission']))):
        raise ValueError('Invalid compositor selection; retain recovery evidence')
    return value


def embedded_module():
    try:
        from . import embedded_home
    except ImportError:
        import embedded_home
    return embedded_home


def embedded_adapter(root=STATE, uid=0):
    selected = selection(root, uid)
    return embedded_module() if selected and selected['schema'] == 4 else None


def shutdown_probe():
    # Identify the running manager. Installed tools alone can be leftovers
    # from another init system and cannot establish a shutdown contract.
    init = Path('/proc/1/exe').resolve(strict=True)
    adapter = {
        'systemd': ('systemd-is-system-running-v1', '/bin/systemctl'),
        'init.upstart': ('upstart-shutdown-jobs-v1', '/sbin/initctl'),
    }.get(init.name)
    if adapter is None:
        return None
    probe, command = adapter
    command = Path(command)
    info = command.lstat()
    if command.parent.lstat().st_uid != 0 or info.st_uid != 0:
        return None
    if probe == 'upstart-shutdown-jobs-v1':
        # Match the native adapter's fallback and its non-symlink initctl.
        try:
            Path('/bin/systemctl').lstat()
        except FileNotFoundError:
            pass
        else:
            return None
        if not stat.S_ISREG(info.st_mode):
            return None
        legacy.trusted_directory(command.parent)
        for job in ('shutdown', 'reboot'):
            secure(Path('/etc/init') / (job + '.conf'))
    for path in (init, command.resolve(strict=True)):
        legacy.trusted_directory(path.parent)
        info = path.stat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_mode & 0o022 or not info.st_mode & 0o111):
            return None
    return probe


def reboot_resume_supported(descriptor, root=STATE, uid=0):
    """Read-only prerequisites. Actual continuation still requires a normal boot mark."""
    if not isinstance(descriptor, dict) or descriptor.get('schema') != 3:
        return False
    try:
        probe = shutdown_probe()
        if probe is None:
            return False
        # Check the boot identity source without creating a volatile session.
        boot_identity()
        proof = native(['--capabilities'], root, uid, timeout=1)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False
    return (isinstance(proof, dict)
            and set(proof) == {'returnValue', 'backend', 'routing', 'protocol',
                               'resumable_guard', 'boot_retirement', 'shutdown_probes'}
            and proof['returnValue'] is True and proof['backend'] == BACKEND and proof['routing'] == ROUTING
            and type(proof['protocol']) is int and proof['protocol'] == 1
            and proof['resumable_guard'] is True and proof['boot_retirement'] is True
            and isinstance(proof['shutdown_probes'], list)
            and all(isinstance(name, str) for name in proof['shutdown_probes'])
            and probe in proof['shutdown_probes'])


def c3_home(admission):
    return (isinstance(admission, dict) and
            (admission.get('model'), admission.get('firmware'), admission.get('webos')) ==
            ('OLED55C37LA', '23.20.54', '9.2.1'))


def factory_home_handler(chain, uid):
    # Compare every entry, including order and vendor metadata. Only the
    # independently verified direct-launch script may replace a Settings value.
    factory = json.loads(secure(FACTORY_FILTERS, uid, 65536))
    if not isinstance(factory, dict):
        return None
    def encoded(entries):
        return json.dumps(stock_chain(entries), sort_keys=True, separators=(',', ':'), allow_nan=False)
    if encoded(factory.get('keyFilters')) != encoded(chain):
        return None
    path = next(e['file'] for e in chain if e['file'].endswith('/systemUi.js')
                and e['handler'] == 'handleSystemKeys')
    return hashlib.sha256(vendor_script(path)).hexdigest()


def c3_factory_route(admission, chain, uid):
    return (c3_home(admission) and admission['target']['size'] == 54780
            and isinstance(chain, list) and len(chain) == 18
            and factory_home_handler(chain, uid) == C3_SYSTEM_UI_SHA256)


def webos6_home(admission):
    return isinstance(admission, dict) and admission.get('webos', '').startswith('6.')


def stock_home_setting_check(selector, *, strict=False, distinguish_absent=False):
    reply = luna('luna://com.webos.settingsservice/getSystemSettings',
                 {'category': 'general', **selector}, allow_failure=True)
    # LG uses a negative reply for an undefined DB key. An ACL failure,
    # a conflicting value or a partially successful reply cannot stand in for it.
    if (distinguish_absent and reply.get('returnValue') is False
            and reply.get('errorText') == 'There is no matched result from DB'
            and reply.get('errorCode') is None
            and reply.keys() <= {'returnValue', 'errorText', 'errorCode', 'category', 'method', 'subscribed'}
            and reply.get('method', 'getSystemSettings') == 'getSystemSettings'
            and reply.get('category', 'general') == 'general' and reply.get('subscribed', False) is False):
        return 'setting-not-found'
    if reply.get('returnValue') is not True or (strict or distinguish_absent) and any(
            key in reply for key in ('errorCode', 'errorText', 'errorMessage')):
        return 'settings-rejected'
    settings = reply.get('settings')
    defaults = settings.get('defaultApps') if isinstance(settings, dict) else None
    if strict and not isinstance(defaults, dict):
        return 'invalid-home'
    if isinstance(defaults, str):
        try:
            defaults = json.loads(defaults)
        except (ValueError, RecursionError):
            return 'invalid-home'
    home = defaults.get('home') if isinstance(defaults, dict) else None
    if home in (STOCK, 'com.webos.app.fullhome'):
        return None
    if strict and 'home' in defaults and home in (None, ''):
        return 'invalid-home'
    if defaults is None or isinstance(defaults, dict) and home in (None, ''):
        return 'home-missing'
    return 'home-overridden' if isinstance(home, str) else 'invalid-home'


def stock_home_route(recovery_admission, chain, uid):
    """Return 'settings' for explicit LG, otherwise the verified factory script hash."""
    # The factory webOS 5.6.2 SAM uses the singular key selector for defaultApps.
    # Try it when the bulk query omits the value.
    c3 = c3_home(recovery_admission)
    w21 = webos6_home(recovery_admission)
    check = stock_home_setting_check({'keys': ['defaultApps']}, strict=c3, distinguish_absent=w21)
    if w21 and check == 'setting-not-found':
        single = stock_home_setting_check({'key': 'defaultApps'}, distinguish_absent=True)
        if single == 'setting-not-found':
            handler = factory_home_handler(chain, uid)
            if handler in W21_SYSTEM_UI_SHA256:
                return handler
            check = 'home-missing'
        else:
            check = single or 'settings-rejected'
    elif check == 'home-missing':
        check = stock_home_setting_check({'key': 'defaultApps'}, strict=c3, distinguish_absent=w21)
        if check == 'setting-not-found':
            check = 'home-missing'
        if check == 'home-missing' and c3 and c3_factory_route(recovery_admission, chain, uid):
            return C3_SYSTEM_UI_SHA256
    if check is None:
        return 'settings'
    error = ValueError('Explicit LG Home destination not verified')
    error.destination_check = check
    raise error


def require_stock_home_destination(*, recovery_admission=None, chain=None, uid=0):
    return stock_home_route(recovery_admission, chain, uid) == 'settings'


def check_c3_recovery(admission, uid=0, *, expected=None):
    if c3_home(admission):
        chain = stock_chain(read_chain())
        if expected is not None and chain != expected:
            raise ValueError('LG Home chain changed before verification')
        explicit = require_stock_home_destination(recovery_admission=admission, chain=chain, uid=uid)
        if read_chain() != chain:
            raise ValueError('LG Home destination changed during verification')
        return explicit


def c3_resume_route(admission, chain, uid):
    if check_c3_recovery(admission, uid, expected=chain):
        return 'settings'
    # Recovery accepts the device's own base. Automatic reactivation additionally
    # pins the exact native executable and all ordered W23O build 2604 entries.
    encoded = json.dumps(chain, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    if (c3_home(admission) and admission['target_sha256'] == C3_NATIVE_HOME_SHA256
            and hashlib.sha256(encoded).hexdigest() == C3_FILTERS_SHA256):
        return 'factory'
    return None


def verified_resume_route(admission, chain, uid):
    if c3_home(admission):
        return c3_resume_route(admission, chain, uid)
    route = stock_home_route(admission, chain, uid)
    if read_chain() != chain:
        raise ValueError('LG Home chain changed during verification')
    if route == 'settings':
        return 'settings'
    # Pin this TV's admitted native Home and ordered factory chain at Enable.
    evidence = json.dumps([admission['target_sha256'], chain, route], sort_keys=True,
                          separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(evidence).hexdigest()


def resume_receipt(admission, token, session, route):
    # Keep intent.json readable by older recovery runtimes. This receipt is inert
    # without the matching active, enabled intent and its one-use boot session.
    family = 'C3' if c3_home(admission) else 'W21'
    return f'CYTV-{family}-HOME-1\n{token}\n{session}\n{route}\n'.encode('ascii')


def boot_session():
    from intent_runtime import boot_identity as startup_identity
    return startup_identity()


def validate_chain(value):
    if not isinstance(value,list) or len(value)>128:
        raise ValueError('Unknown configd filter chain')
    # Preserve arbitrary bounded JSON fields on foreign entries. Do not coerce
    # strings, missing chains, duplicate ownership, or malformed objects.
    if len(json.dumps(value, allow_nan=False).encode())>16384:
        raise ValueError('Oversized configd filter chain')
    for entry in value:
        if (not isinstance(entry,dict) or not isinstance(entry.get('file'),str)
                or not entry['file'].startswith('/') or len(entry['file'])>1024
                or not isinstance(entry.get('handler'),str)
                or not re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]{0,127}',entry['handler'])):
            raise ValueError('Malformed configd filter entry')
    return value


def read_chain(*, allow_missing=False, timeout=5, cleanup_timeout=1):
    reply=luna('luna://com.webos.service.config/getConfigs', {'configNames':[KEY]},
               timeout=timeout, cleanup_timeout=cleanup_timeout)
    if not isinstance(reply,dict) or reply.get('returnValue') is not True or not isinstance(reply.get('configs'),dict):
        raise ValueError('Cannot read configd filter chain')
    chain = reply['configs'].get(KEY)
    return None if allow_missing and chain is None else validate_chain(chain)


def write_chain(value,volatile=False):
    payload={'configs':{KEY:validate_chain(value)}}
    if volatile: payload['volatile']=True
    reply=luna('luna://com.webos.service.config/setConfigs', payload)
    if not isinstance(reply,dict) or reply.get('returnValue') is not True:
        raise ValueError('Configd did not acknowledge filter write')


def factory_override(uid):
    try:
        database = json.loads(secure(CONFIGD_FACTORY_DB, uid, 1024 * 1024))
    except FileNotFoundError:
        return False, None
    config = database.get('com.webos.service.config', {})
    defined = config.get('usrDefined', [])
    if not isinstance(defined, list) or any(not isinstance(key, str) for key in defined):
        raise ValueError('Invalid configd user overrides')
    namespace = database.get('com.webos.surfacemanager', {})
    return KEY in defined, namespace.get('keyFilters')


def reset_factory_override(expected, uid):
    """Resume a recorded reset without treating a missing live key as stock."""
    factory = json.loads(secure(FACTORY_FILTERS, uid, 65536))
    if stock_chain(factory['keyFilters']) != expected:
        raise ValueError('Configd factory chain changed; retain recovery evidence')
    defined, stored = factory_override(uid)
    if (defined, stored) == (True, expected):
        if read_chain() != expected or factory_override(uid) != (True, expected):
            raise ValueError('Concurrent configd edit; retain recovery evidence')
        luna('luna://com.webos.service.config/setConfigs', {'configs': {KEY: None}})
        defined, stored = factory_override(uid)
    if stored is not None and (not defined or stored != expected):
        raise ValueError('Concurrent configd edit; retain recovery evidence')
    # configd may expose no list while effective layers are being rebuilt.
    live = read_chain(allow_missing=True)
    if live is not None and live != expected:
        raise ValueError('Concurrent configd edit; retain recovery evidence')
    if defined or live is None:
        luna('luna://com.webos.service.config/reconfigure', {}, timeout=25)
    if read_chain() != expected or factory_override(uid) != (False, None):
        raise ValueError('Configd factory override reset unverified; retain recovery evidence')


def begin_factory_override_reset(expected, pending, entry, uid):
    try:
        factory = json.loads(secure(FACTORY_FILTERS, uid, 65536))
        if stock_chain(factory['keyFilters']) != expected or factory_override(uid) != (True, expected):
            return False
    except (OSError, ValueError, KeyError, AttributeError, TypeError, RecursionError):
        return False
    # Equal before/after identifies the reset phase after the normal inverse.
    atomic(pending, dict(schema=1,before=expected,after=expected,entry=entry),uid)
    reset_factory_override(expected, uid)
    return True


VENDOR_FILTER = re.compile(r'/usr/lib/(?:qt5/)?qml/KeyFilters/[A-Za-z0-9_-]+\.js')
PRIVATE_FILTER = re.compile(r'/var/lib/clean-your-tv-(?:root(?:-updater)?|system-updater|python)(?:/|$)')
PACKAGE_FILTER = re.compile(r'/media/developer/apps/usr/palm/(applications|services)/([^/]+)(?:/|$)')


def stock_chain(chain):
    chain=validate_chain(chain)
    if (not chain or sum(e['file'].endswith('/systemUi.js') and e['handler']=='handleSystemKeys' for e in chain)!=1
            or any(not VENDOR_FILTER.fullmatch(e['file']) for e in chain)):
        raise ValueError('Stock Qt Home filter chain not verified')
    return chain


def removal_vendor_chain(chain, removed_apps):
    """Prove LG's part of the chain while keeping third-party entries opaque."""
    chain = validate_chain(chain)
    removed_services = {
        app + ('.renewal' if app == 'com.gathin.tvhome' else '.service')
        for app in removed_apps
    }
    for entry in chain:
        path = '/' + os.path.normpath(entry['file']).lstrip('/')
        package = PACKAGE_FILTER.match(path)
        if (entry['handler'] == 'cytvC1HomeKey' or PRIVATE_FILTER.match(path)
                or package and package[2] in (
                    removed_apps if package[1] == 'applications' else removed_services
                )):
            raise ValueError('CYTV filter remains during removal')
    return stock_chain([entry for entry in chain if VENDOR_FILTER.fullmatch(entry['file'])])


def vendor_script(path):
    # LG commonly aliases /usr/lib/qt5 to /usr/lib. Resolve that alias, then
    # apply the existing ownership/no-symlink checks to the actual vendor tree.
    canonical=Path(path).resolve(strict=True)
    if (canonical.name!=Path(path).name or not re.fullmatch(
            r'/usr/lib/(?:qt5/)?qml/KeyFilters/[A-Za-z0-9_-]+\.js',str(canonical))):
        raise ValueError('Key filter resolves outside the vendor tree')
    return secure(canonical,limit=256*1024)


def stock_bsp_overlay(mounts, overlay, critical):
    """Verify the two immutable backing images of the LG BSP overlay."""
    fields, _, _, _, options = overlay
    bsp = Path('/overlay/bsppart/bsp/usr')
    bsp_home = bsp / 'bin' / Path(critical[0]).name
    lower = 'lowerdir=' + str(bsp) + ':/usr'
    # LG can report the mount as rw while the overlay superblock is read-only.
    if (fields[3] != '/' or not re.fullmatch(r'0:[0-9]+', fields[2])
            or 'ro' not in options or 'rw' in options
            or [option for option in options
                if option.startswith(('lowerdir', 'datadir', 'upperdir', 'workdir'))] != [lower]):
        return False
    images = {}
    for entry, target, filesystem, _, flags in mounts:
        if not (target == '/' or str(bsp_home) == target or str(bsp_home).startswith(target + '/')):
            continue
        if (target not in ('/', '/overlay/bsppart') or target in images
                or entry[3] != '/' or filesystem != 'squashfs'
                or not re.fullmatch(r'179:[0-9]+', entry[2])
                or int(entry[2].split(':')[1]) >= 256
                or any('ro' not in access or 'rw' in access
                       for access in (entry[5].split(','), flags))):
            return False
        images[target] = tuple(map(int, entry[2].split(':')))
    if len(images) != 2 or images['/'] == images['/overlay/bsppart']:
        return False

    legacy.trusted_directory(bsp)
    overlay_device = tuple(map(int, fields[2].split(':')))
    expected_devices = (images['/'], *(overlay_device for _ in critical[1:]), images['/overlay/bsppart'])
    for index, (path, expected) in enumerate(zip((*critical, bsp), expected_devices)):
        device = os.stat(path, follow_symlinks=False).st_dev
        observed = (os.major(device), os.minor(device))
        if observed == expected:
            continue
        # Overlayfs can assign a lower file its own anonymous device. Both
        # backing images are immutable and the BSP must not shadow this file.
        if (index != 0 or str(path) not in ('/usr/bin/com.webos.app.home', '/usr/bin/surface-manager-starfish')
                or observed[0] != 0 or observed == overlay_device):
            return False
        try:
            directory = bsp_home.parent.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(directory.st_mode):
            return False
        legacy.trusted_directory(bsp_home.parent)
        try:
            bsp_home.lstat()
        except FileNotFoundError:
            continue
        return False
    return True


def require_generic_environment(chain=None, *, removed_apps=None, embedded_target=None):
    """Read-only admission. Never repair a foreign route, input or vendor file."""
    missing=luna('luna://com.webos.service.systemprofile/getProfiles',
                 {'names':['defaultApps','idleApp'],'subscribe':False},allow_failure=True)
    if (not isinstance(missing,dict) or missing.get('returnValue') is not False
            or type(missing.get('errorCode')) is not int or missing['errorCode']!=-1
            or missing.get('errorText')!='Service does not exist: com.webos.service.systemprofile.'):
        raise ValueError('System Profile absence was not confirmed')
    conflicts = [str(path) for path in OTHER_HOME_STATE if os.path.lexists(path)]
    if conflicts:
        error = ValueError('Another Home integration is present; preserve its state')
        error.home_conflict_paths = conflicts
        raise error
    if os.path.lexists(INPUT_BINDINGS):
        bindings=json.loads(secure(INPUT_BINDINGS,limit=65536))
        if not isinstance(bindings,dict) or '773' in bindings:
            raise ValueError('Foreign Home input binding; no takeover attempted')
    critical=(str(embedded_target),) if embedded_target is not None else (str(legacy.TARGET),str(STOCK_APPINFO.parent))
    mountinfo=MOUNTINFO.read_text()
    if len(mountinfo)>1024*1024: raise ValueError('Oversized mount table')
    mounts=[]
    for line in mountinfo.splitlines():
        fields=line.split()
        if len(fields)<10 or ' - ' not in line: raise ValueError('Unknown mount topology')
        separator=fields.index('-')
        if separator<6 or len(fields)!=separator+4: raise ValueError('Unknown mount topology')
        target=re.sub(r'\\([0-7]{3})',lambda m:chr(int(m[1],8)),fields[4])
        filesystem,source,options=fields[separator+1:]
        mounts.append((fields,target,filesystem,source,options.split(',')))
    system_image=False
    for mount in mounts:
        fields,target,filesystem,source,options=mount
        if target!='/' and any(p==target or p.startswith(target+'/') for p in critical):
            if (target=='/usr' and not system_image and filesystem=='overlay'
                    and stock_bsp_overlay(mounts,mount,critical)):
                system_image=True
                continue
            # webOS can mount its whole immutable /usr image separately. This
            # is not a bind/overlay takeover of Home. Admit only an internal
            # MMC squashfs root, with both Home paths on that exact device;
            # additional covering mounts (including stacked /usr) still refuse.
            if (target=='/usr' and not system_image and fields[3]=='/'
                    and re.fullmatch(r'179:[0-9]+',fields[2])
                    and int(fields[2].split(':')[1])<256
                    and filesystem=='squashfs'
                    and re.fullmatch(r'/dev/mmcblk[0-9]+p[0-9]+',source)
                    and all('ro' in access and 'rw' not in access
                            for access in (fields[5].split(','),options))):
                device=tuple(map(int,fields[2].split(':')))
                if all((os.major(s.st_dev),os.minor(s.st_dev))==device
                       for s in (os.stat(p,follow_symlinks=False) for p in critical)):
                    system_image=True
                    continue
            raise ValueError('Native Home is covered by a mount; no takeover attempted')
    if embedded_target is None:
        app=json.loads(secure(STOCK_APPINFO,limit=65536))
        if (not isinstance(app,dict) or app.get('id')!=STOCK or app.get('type')!='native'
                or app.get('main') not in (str(legacy.TARGET),'file://'+str(legacy.TARGET))):
            raise ValueError('Stock native Home manifest not verified')
        chain = read_chain() if chain is None else chain
        chain = stock_chain(chain) if removed_apps is None else removal_vendor_chain(chain, removed_apps)
        for entry in chain:
            script=vendor_script(entry['file'])
            if entry['file'].endswith('/systemUi.js') and (
                    b'Qt.Key_Super_L' not in script or not re.search(rb'function\s+handleSystemKeys\s*\(',script)):
                raise ValueError('Unknown Qt Home filter contract')
    try: from .emergency_reader import open_remote, require_emergency_keys, close_remote
    except ImportError: from emergency_reader import open_remote, require_emergency_keys, close_remote
    fd=open_remote()
    try:
        require_emergency_keys(fd)
    finally:
        close_remote(fd)


def filter_entry(root=STATE, *, ribbon=False):
    asset = embedded_module().RIBBON_ASSET if ribbon else 'c1-home-filter.js'
    return {'file':str(Path(root)/'runtime'/asset),'handler':'cytvC1HomeKey'}


def reconcile(chain, root, enabled, *, ribbon=False):
    chain=validate_chain(chain)
    own=filter_entry(root, ribbon=ribbon)
    related=[entry for entry in chain if entry['file']==own['file'] or entry['handler']==own['handler']]
    if related and related != [own]:
        raise ValueError('Modified or duplicate owned filter; retain evidence')
    rest=[entry for entry in chain if entry != own]
    return [own]+rest if enabled else rest


def ribbon_filter_attached(chain, root):
    adapter = embedded_module()
    stock = reconcile(chain, root, False, ribbon=True)
    if chain == stock:
        return False
    index = adapter.ribbon_admission_index(stock)
    return (chain[index] == filter_entry(root, ribbon=True)
            and adapter.broker_attached(adapter.RIBBON_ADAPTER))


def filter_present(root, uid=0, *, timeout=5, cleanup_timeout=1):
    adapter = embedded_adapter(root, uid)
    if adapter:
        return adapter.attached(root)
    chain=read_chain(timeout=timeout, cleanup_timeout=cleanup_timeout)
    if selection(root, uid)['schema'] == 5:
        return ribbon_filter_attached(chain, root)
    return reconcile(chain,root,False)!=chain


def controller_filter_present(root, uid, token):
    # Keep the original one-second share of the two-second controller lease.
    # A fast first cleanup leaves more time for a contended configd retry.
    deadline = time.monotonic() + 1
    try:
        return filter_present(root, uid, timeout=.15)
    except TimeoutError:
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise
            # Reserve at most the first attempt's termination grace for
            # the retry. A stalled luna-send is killed after that grace.
            cleanup = min(.15, remaining / 2)
            return filter_present(root, uid, timeout=remaining - cleanup, cleanup_timeout=cleanup)
        except TimeoutError:
            try:
                print(json.dumps({'event':'controller-configd-timeout', 'token':token}), flush=True)
            except OSError:
                pass
            raise


def change_chain(root, enabled, uid=0, *, resume_route=None):
    adapter = embedded_adapter(root, uid)
    if adapter:
        return adapter.install(root, uid) if enabled else adapter.remove(root)
    descriptor = selection(root,uid)
    schema = descriptor['schema']
    generic = schema in (3, 4, 5)
    ribbon = schema == 5
    directory=private_directory(root,uid)
    pending=directory/'pending.json'
    receipt=directory/'ownership.json'
    own=filter_entry(root, ribbon=ribbon)
    reset = None
    if os.path.lexists(pending):
        saved=json.loads(secure(pending,uid,65536))
        if (not isinstance(saved,dict) or set(saved)!={'schema','before','after','entry'}
                or type(saved['schema']) is not int or saved['schema']!=1 or saved['entry']!=own):
            raise ValueError('Unknown pending filter transaction; retain evidence')
        reconcile(saved['before'],root,False,ribbon=ribbon)
        reconcile(saved['after'],root,False,ribbon=ribbon)
        if not generic and saved['before'] == saved['after']:
            if enabled:
                raise ValueError('Restore interrupted configd reset before enabling')
            reset = saved['after']

    if reset is None:
        before=read_chain()
        if resume_route is not None and verified_resume_route(descriptor['admission'], before, uid) != resume_route:
            raise ValueError('Home changed during activation')
        after=reconcile(before,root,enabled,ribbon=ribbon)
        if enabled:
            if ribbon:
                index = embedded_module().verify_ribbon_chain(before)
                after = [*before[:index], own, *before[index:]]
            elif generic:
                stock_chain(before)
            else:
                # On C1, replace third-party compositor hooks with the stock LG
                # chain plus CYTV. Off removes CYTV from that current chain.
                after=[own, *removal_vendor_chain(after[1:], (APP,))]
            if before==after:
                return

    ownership = None
    if reset is not None or own in before or (not generic and not enabled and os.path.lexists(receipt)):
        try: ownership=json.loads(secure(receipt,uid,4096))
        except FileNotFoundError:
            if reset is None or factory_override(uid) != (False, None) or read_chain() != reset:
                raise ValueError('Unknown owned filter; retain evidence')
        else:
            if (not isinstance(ownership,dict) or set(ownership)!={'schema','entry','token'}
                    or type(ownership['schema']) is not int or ownership['schema']!=1 or ownership['entry']!=own
                    or not isinstance(ownership['token'],str) or not legacy.TOKEN.fullmatch(ownership['token'])):
                raise ValueError('Invalid filter ownership; retain evidence')

    if reset is not None:
        if ownership:
            reset_factory_override(reset, uid)
            receipt.unlink()
        pending.unlink()
        return

    if before==after:
        if ownership and not generic and begin_factory_override_reset(after, pending, own, uid):
            receipt.unlink()
        if os.path.lexists(pending):
            if read_chain()!=before: raise ValueError('Concurrent filter recovery edit')
            pending.unlink()
        return

    if enabled:
        intent=read_intent(root,uid)
        atomic(receipt,dict(schema=1,entry=own,token=intent['token']),uid)
    # Durable inverse precedes every possible configd effect. Never restore an
    # old entire chain: the next operation reconciles the current foreign edits.
    atomic(pending, dict(schema=1,before=before,after=after,entry=own),uid)
    if read_chain()!=before:
        raise ValueError('Concurrent configd edit; retain pending evidence')
    # Do not silently reinterpret retained schema2 persistent transactions.
    if generic:
        write_chain(after,volatile=True)
    else:
        write_chain(after)
    if read_chain()!=after:
        raise ValueError('Configd readback mismatch; retain pending evidence')
    if not generic and not enabled and begin_factory_override_reset(after, pending, own, uid):
        receipt.unlink()
    pending.unlink()


def probe(*, removed_apps=None, retire_orphan=False):
    if os.geteuid()!=0 or sys.platform!='linux':
        raise ValueError('Compositor admission requires an existing root TV session')
    # Keep schema2 admission isolated from schema1 checkpoint prerequisites.
    try:
        before=legacy.TARGET.stat()
        data=legacy.native_home()
    except FileNotFoundError:
        return embedded_module().probe(require_stock=removed_apps is not None)
    info=luna('luna://com.webos.service.tv.systemproperty/getSystemInfo',
              {'keys':['modelName','firmwareVersion','sdkVersion']})
    value={key:info.get(field) for key,field in (('model','modelName'),('firmware','firmwareVersion'),('webos','sdkVersion'))} if isinstance(info,dict) else {}
    candidate=dict(value,target_sha256='0'*64,target=dict(dev=0,ino=1,size=len(data),mtime_ns=0))
    if (not isinstance(info,dict) or info.get('returnValue') is not True or struct.calcsize('P')!=4
            or len(data)<52 or data[:7]!=b'\x7fELF\x01\x01\x01' or data[18:20]!=b'\x28\0'
            or not admission_valid(candidate)):
        raise ValueError('Experimental compositor requires verified Qt Home capabilities and ARM32 native Home')
    if removed_apps is not None:
        chain = read_chain()
        remaining = reconcile(chain, STATE, False) if retire_orphan else chain
        require_generic_environment(remaining, removed_apps=removed_apps)
    else:
        require_generic_environment()
    after=legacy.TARGET.stat()
    identity=lambda st: dict(dev=st.st_dev,ino=st.st_ino,size=st.st_size,mtime_ns=st.st_mtime_ns)
    if identity(before)!=identity(after) or not before.st_mode & 0o111:
        raise ValueError('Native Home changed during compositor admission')
    observed = read_chain()
    if removed_apps is not None:
        if observed != chain:
            raise ValueError('Concurrent configd edit during Home filter readback')
        if chain != remaining:
            # Schema 2 could leave a persistent configd entry after its state
            # directory disappeared. The fenced remover authorizes this inverse.
            write_chain(remaining)
            if read_chain() != remaining:
                raise ValueError('Configd readback mismatch during orphan filter recovery')
    return dict(value,target_sha256=hashlib.sha256(data).hexdigest(),target=identity(after))


def private_directory(root, uid=0):
    directory=Path(root)/'c1-keyfilter'
    legacy.trusted_directory(directory,uid)
    info=directory.lstat()
    if info.st_uid!=uid or stat.S_IMODE(info.st_mode)!=0o700:
        raise ValueError('Unsafe compositor state directory')
    return directory


def write_config(root, admission, token, uid=0, *, embedded=False):
    target=admission['target']
    selected = selection(root, uid) if os.path.lexists(Path(root)/'home-backend.json') else None
    prefix = 'CYTV-QML-KEYFILTER-1' if embedded or selected and selected['schema'] in (4,5) else 'CYTV-C1-KEYFILTER-1'
    data=(prefix+'\ntoken '+token+'\nboot '+boot_identity()+'\n'+
          ''.join(key+' '+str(target[key])+'\n' for key in ('dev','ino','size','mtime_ns'))).encode()
    atomic(private_directory(root,uid)/'config',data,uid,raw=True)


def write_intent(root, enabled, token, phase, uid=0, *, session=None):
    value=dict(schema=1,enabled=enabled,token=token,phase=phase,boot=boot_identity())
    if session is not None:
        if not valid_resume_session(value, session):
            raise ValueError('Invalid compositor boot session')
        value['session'] = session
    atomic(private_directory(root,uid)/'intent.json',value,uid)
    return value


def valid_resume_session(intent, session):
    return (intent['enabled'] and intent['phase'] == 'active'
            and isinstance(session, str)
            and re.fullmatch(re.escape(intent['boot']) + r':session-[0-9a-f]{32}', session) is not None)


def read_intent(root=STATE, uid=0):
    value=json.loads(secure(private_directory(root,uid)/'intent.json',uid,4096))
    if (not isinstance(value,dict) or set(value)-{'session'}!={'schema','enabled','token','phase','boot'}
            or type(value['schema']) is not int or value['schema']!=1 or type(value['enabled']) is not bool
            or value['phase'] not in ('disabled','starting','active','trial','recovering')
            or not isinstance(value['token'],str) or not legacy.TOKEN.fullmatch(value['token'])
            or not isinstance(value['boot'],str) or str(uuid.UUID(value['boot']))!=value['boot']
            or ('session' in value and not valid_resume_session(value, value['session']))):
        raise ValueError('Invalid compositor intent')
    return value


def prepare(root, native_sha256, admission, uid=0):
    root=Path(root)
    if (not isinstance(native_sha256,str) or not legacy.DIGEST.fullmatch(native_sha256)
            or not admission_valid(admission)):
        raise ValueError('Invalid compositor admission')
    legacy.trusted_directory(root,uid)
    if any(os.path.lexists(root/name) for name in ('home-backend.json','c1-gate','c1-keyfilter')):
        raise ValueError('Backend already prepared; retain evidence')
    embedded_home = embedded_module()
    embedded = os.path.lexists(embedded_home.COMPOSITOR) and embedded_home.matches(admission)
    ribbon = embedded and admission['target_sha256'] == embedded_home.W18H_COMPOSITOR_SHA256
    if embedded:
        guard = secure(root/'runtime/c1-keyfilter-guard', uid, 4*1024*1024)
        if (hashlib.sha256(guard).hexdigest() != native_sha256
                or b'CYTV-QML-KEYFILTER-1' not in guard):
            raise ValueError('Embedded Home guardian capability unavailable')
        assets = (embedded_home.RIBBON_ASSET,) if ribbon else embedded_home.ASSETS
        for name in assets:
            secure(root/'runtime'/name, uid, 256*1024)
    (root/'c1-keyfilter').mkdir(mode=0o700)
    token=uuid.uuid4().hex
    write_config(root,admission,token,uid,embedded=embedded)
    write_intent(root,False,token,'disabled',uid)
    value=dict(schema=5 if ribbon else 4 if embedded else 3,backend=BACKEND,experimental=True,routing=ROUTING,
               native_sha256=native_sha256,admission=admission)
    atomic(root/'home-backend.json',value,uid)
    return value


def binary(root=STATE, uid=0, *, capabilities=False, features=None):
    saved=selection(root,uid)
    if saved is None: raise ValueError('Compositor backend not selected')
    private_directory(root,uid)
    path=Path(root)/'runtime/c1-keyfilter-guard'
    raw=secure(path,uid,4*1024*1024)
    if hashlib.sha256(raw).hexdigest()!=saved['native_sha256'] or not path.stat().st_mode & 0o111:
        raise ValueError('Verified compositor guardian unavailable')
    if features is not None:
        features['wait_input'] = b'--guard-wait-input\0' in raw
        features['boot_wait'] = b'--guard-boot-wait-input\0' in raw
    # Old binaries can take the state lock on unknown commands. A command
    # literal in the verified bytes permits the query, but grants no capability.
    if capabilities and b'--capabilities\0' not in raw:
        raise ValueError('Guardian capability query unavailable')
    return path


class HomeReconnecting(ValueError):
    """The guardian refused a Home launch while retaining supervision."""
    def __init__(self, guardian_pid):
        super().__init__('Home launch refused during reconnection')
        self.guardian_pid = guardian_pid


def native(args, root=STATE, uid=0, timeout=12, *, allow_ui_failure=False, boot_restore=False):
    helper = binary(root, uid, capabilities=True) if args == ['--capabilities'] else binary(root, uid)
    env={'PATH':'/usr/bin:/bin','LANG':'C'}
    if len(args)==2 and args[0]=='--home':
        # Only the physical Home broker may choose a standalone Overlay.
        env['CYTV_LIFECYCLE_CARD']='1'
    if boot_restore:
        env['CYTV_BOOT_RESTORE']='1'
        try:
            intent = read_intent(root, uid)
            if intent['enabled'] and intent['phase'] == 'active':
                env['CYTV_BOOT_ACTIVE_TOKEN'] = intent['token']
        except (OSError, ValueError, RuntimeError):
            pass  # Missing attribution must never prevent stock recovery.
    reply=subprocess.run([str(helper),*args],stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=timeout,check=False)
    if len(reply.stdout)>16384:
        raise ValueError('Native compositor recovery failed; retain evidence')
    if reply.returncode:
        error = ValueError('Native compositor recovery failed; retain evidence')
        home = reply.returncode == 1 and len(args) == 2 and args[0] == '--home'
        if not home and args not in (['--restore'], ['--restore-routing'], ['--status']):
            raise error
        try:
            value = json.loads(reply.stdout)
        except (ValueError, RecursionError):
            raise error from None
        if (not isinstance(value, dict) or value.get('returnValue') is not False
                or value.get('backend') != BACKEND or value.get('routing') != ROUTING):
            raise error
        reason = value.get('reason')
        if home:
            if (reason != 'home_refused' or value.get('state') != 'reconnecting'
                    or value.get('token') != args[1]):
                raise error
            # Validate the remaining fields as a suspended status. This is
            # still a refused launch, including for the boot startup caller.
            validate_native(dict(value, returnValue=True, reason='none'))
            raise HomeReconnecting(value['guardian_pid'])
        error.native_reason = reason
        if args != ['--restore'] or not allow_ui_failure or reply.returncode != 1:
            raise error
        # Older guardians omit this diagnostic. Only recognize the optional
        # extension on a refused UI release, without relaxing the proof schema.
        close_result = None
        if reason == 'ui_release_failed' and 'close_result' in value:
            close_result = value.pop('close_result')
            if not isinstance(close_result, str) or not re.fullmatch(
                    r'command-failed|invalid-reply|legacy-not-running-no-code|legacy-no-app-description|rejected(?:--?[0-9]{1,4})?', close_result):
                raise error
        try:
            validate_native(dict(value, returnValue=True))
        except ValueError as invalid:
            invalid.native_reason = reason
            raise
        if reason == 'effect_busy':
            error = ValueError('Native compositor effect lock unavailable; retain evidence')
            error.native_reason = reason
            raise error
        if reason != 'ui_release_failed':
            raise error
        if not stopped_stock(value):
            error = ValueError('Native stop retirement unverified; retain evidence')
            error.native_reason = reason
            error.restore_check = 'native-stop-unverified'
            raise error
        if close_result is not None:
            value['close_result'] = close_result
        return value
    value=json.loads(reply.stdout)
    if args==['--capabilities']:
        return value  # Only reboot_resume_supported interprets this read-only reply.
    if args==['--selfcheck']:
        expected=dict(returnValue=True,backend=BACKEND,routing=ROUTING,selfcheck=True)
        if not isinstance(value,dict) or value!=expected or value.get('selfcheck') is not True or value.get('returnValue') is not True:
            raise ValueError('Incomplete native compositor selfcheck')
        return value
    return validate_native(value)


def validate_native(value):
    if (not isinstance(value,dict) or set(value)!={'returnValue','backend','routing','state','mounted','healthy','stock_verified','stopped','token','guardian_pid','reason','profiles'}
            or value.get('returnValue') is not True
            or value.get('backend')!=BACKEND or value.get('routing')!=ROUTING or value.get('profiles',{}) is not None
            or value.get('state') not in ('stock','armed','stopped','blocked','reconnecting')
            or any(type(value.get(k)) is not bool for k in ('mounted','healthy','stock_verified','stopped'))
            or value['mounted'] or not isinstance(value.get('token'),str) or not legacy.TOKEN.fullmatch(value['token'])
            or type(value.get('guardian_pid')) is not int or value['guardian_pid']<0
            or not isinstance(value.get('reason'),str) or not re.fullmatch(r'[a-z0-9_-]{0,80}',value['reason'])
            or value['healthy'] and (value['state']!='armed' or value['stopped'] or value['guardian_pid']<=1 or value['stock_verified'])
            or value['stock_verified'] and (value['guardian_pid'] or value['healthy'])
            or value['state']=='armed' and not value['healthy']
            or value['state']=='reconnecting' and (value['stopped'] or value['stock_verified']
                                                   or value['guardian_pid']<=1 or value['reason']!='none')):
        raise ValueError('Incomplete or inconsistent compositor guardian proof')
    return value


def recovery_status():
    # finalize asks the service for status before publishing the recovery
    # manifest. A status read must never authorize enable or hide route drift.
    try:
        return verify_ready()
    except (OSError,ValueError,RuntimeError,ImportError):
        return {'integrity_verified':False}


def status(root=STATE, uid=0):
    selected = selection(root, uid)
    if selected is None: raise ValueError('Compositor backend not selected')
    value=dict(validate_native(native(['--status'],root,uid)))
    adapter = embedded_adapter(root, uid)
    if adapter:
        installed = adapter.current(root)[1] == adapter.wrapper_url(root)
        value['filter_installed'] = installed
        value['routing_active'] = value['healthy'] and not value['stopped'] and installed
        intent = read_intent(root, uid)
        owned = installed and intent['token'] == value['token'] and intent['boot'] == boot_identity()
        reconnecting = owned and intent['phase'] == 'active' and value['state'] == 'reconnecting'
        view = dict(intent, enabled=bool(owned and intent['enabled'] and (value['routing_active'] or reconnecting)))
        if reconnecting: view['phase'] = 'input-reconnecting'
        return dict(backend=BACKEND, routing=ROUTING, experimental=True,
                    effective=value, intent=view,
                    recovery=recovery_status(), candidate=APP,
                    update_home_resume_available=False, persistent_enable_available=False)
    ribbon = selected['schema'] == 5
    chain=read_chain()
    clean=reconcile(chain,root,False,ribbon=ribbon)==chain
    installed = (ribbon_filter_attached(chain, root) if ribbon
                 else bool(chain and chain[0] == filter_entry(root)))
    value['stock_verified']=value['stock_verified'] and clean
    value['healthy']=value['healthy'] and installed
    value['filter_installed']=not clean
    value['routing_active']=value['healthy'] and not value['stopped']
    intent=read_intent(root,uid)
    if intent['phase'] == 'recovering' and selected['schema'] == 3 and c3_home(selected['admission']):
        # A stopped guard cannot finish an interrupted destination readback.
        value['stock_verified'] = False
    active=value['healthy'] and not value['stopped'] and intent['token']==value['token'] and intent['phase'] in ('active','trial')
    reconnecting = (value['state']=='reconnecting' and installed
                    and intent['phase']=='active' and intent['enabled'] and value['token']==intent['token'])
    phase=(intent['phase'] if active else 'input-reconnecting' if reconnecting
           else 'disabled' if value['stock_verified'] else 'recovering')
    recovery=recovery_status()
    return dict(backend=BACKEND,routing=ROUTING,experimental=True,effective=value,
        intent=dict(intent,phase=phase,enabled=bool((active or reconnecting) and intent['enabled'])),recovery=recovery,
        candidate=APP,update_home_resume_available=False,persistent_enable_available=recovery.get('integrity_verified') is True)


@contextmanager
def operation(root=STATE,uid=0, *, name='operation.lock'):
    import fcntl
    path=private_directory(root,uid)/name
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or info.st_nlink!=1 or info.st_mode & 0o077:
            raise ValueError('Unsafe compositor operation lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally: os.close(fd)



class ReturnPolicy:
    """A return hint is cancellable and never itself permission to launch."""
    def __init__(self,token):
        self.token=token; self.content=None; self.pending=None; self.generation=0

    def event(self,value,now):
        self.generation+=1
        pending = self.pending
        self.pending = None
        if not isinstance(value, dict):
            return
        event, app = value.get('event'), value.get('appId')
        valid_app = isinstance(app, str) and re.fullmatch(r'[A-Za-z0-9._-]{1,255}', app)
        if event == 'foreground':
            previous = self.content
            self.content = None
            if not valid_app:
                return
            window = value.get('windowType')
            if app == STOCK and window in (CARD, HOME):
                self.pending = pending or (previous or STOCK, now + 1.0)
            elif app not in (APP, STOCK) and window == CARD:
                self.content = app
        elif valid_app and event in ('stop', 'close') and value.get('windowType', CARD) == CARD:
            # SAM can omit the type on termination. Use the preceding CARD
            # observation, and keep the original deadline across stop/close.
            if pending and pending[0] == app and app != STOCK:
                self.pending = pending
            elif event == 'stop' and app == self.content:
                self.pending = (app, now + 1.0)
                self.content = None

    def due(self,now):
        return self.pending is not None and now >= self.pending[1]


def can_return(surfaces,power,proof,token,foreground=None):
    try: validate_native(proof)
    except ValueError: return False
    # tvpower can still report Active while preparing for standby or wake.
    if (not proof['healthy'] or proof['stopped'] or proof['token']!=token
            or not isinstance(power,dict) or power.get('returnValue') is not True or power.get('state')!='Active'
            or power.get('onOff', 'on') != 'on' or power.get('processing')
            or not isinstance(surfaces,dict) or surfaces.get('returnValue') is not True): return False
    if (not isinstance(foreground,dict) or foreground.get('returnValue') is not True
            or not isinstance(foreground.get('appId'),str) or foreground['appId'] not in ('',STOCK)):
        return False
    rows=surfaces.get('foregroundAppInfo')
    if not isinstance(rows,list) or len(rows)>128: return False
    if not rows:
        return isinstance(foreground,dict) and foreground.get('returnValue') is True and foreground.get('appId')==''
    return stock_surfaces(rows)


def stock_surfaces(rows, *, allow_screensaver=False, background=None):
    for row in rows:
        # The single-display broker may omit displayId and visible.
        if (not isinstance(row,dict) or type(row.get('displayId',0)) is not int or row.get('displayId',0)!=0
                or type(row.get('visible',True)) is not bool or row.get('pip',False) is not False
                or row.get('multiview',False) is not False or row.get('viewType','normal')!='normal'):
            return False
        app, window = row.get('appId'), row.get('windowType')
        if allow_screensaver and (app, window) == SCREENSAVER:
            continue
        if background is not None and (app, window) == (background, CARD):
            continue
        if app != STOCK or window not in (CARD, HOME):
            return False
    return True


def removal_surface_rows(reply):
    rows = reply.get('foregroundAppInfo') if isinstance(reply, dict) else None
    if not isinstance(rows, list) or reply.get('returnValue') is not True:
        raise ValueError('LG compositor foreground unavailable; retain evidence')
    return rows


def removal_surface_result(rows, background):
    # Only summarize a refused readback. Never supply removal proof.
    if not isinstance(rows, list) or len(rows) > 128:
        return 'unreadable'
    seen = set()
    visible = {}
    for row in rows:
        if not isinstance(row, dict):
            return 'unreadable'
        app, window = row.get('appId'), row.get('windowType')
        if (not isinstance(app, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,254}', app)
                or not isinstance(window, str) or not window
                or type(row.get('displayId', 0)) is not int or type(row.get('visible', True)) is not bool):
            return 'unreadable'
        if (app in seen or row.get('displayId', 0) != 0 or row.get('pip', False) is not False
                or row.get('multiview', False) is not False or row.get('viewType', 'normal') != 'normal'
                or window not in (CARD, HOME, '_WEBOS_WINDOW_TYPE_OVERLAY', SCREENSAVER[1])
                or (window == SCREENSAVER[1]) != (app == SCREENSAVER[0])
                or (window == HOME and app != STOCK)
                or (app == STOCK and window not in (CARD, HOME))):
            return 'unknown'
        seen.add(app)
        if row.get('visible', True):
            visible[app] = window
    if background is not None:
        # SAM can keep reporting the content card beneath a Root overlay.
        if len(rows) == 2 and visible == {background: CARD, APP: '_WEBOS_WINDOW_TYPE_OVERLAY'}:
            return 'cytv-visible'
        if visible.keys() - {STOCK, APP, background}:
            return 'unknown'
    if APP in visible:
        return 'cytv-visible' if visible.keys() <= {APP, STOCK} else 'unknown'
    if STOCK not in visible:
        return 'home-unconfirmed'
    if background is None and len(visible) == 2:
        return 'other-visible'
    return 'unknown'


def process_start(pid):
    # /proc stat comm may contain spaces and parentheses.
    raw=Path('/proc')/str(pid)/'stat'
    fields=raw.read_text().rsplit(')',1)[1].split()
    return int(fields[19])


def stop_controller(root,uid, *, allow_reused_pid=False):
    path=private_directory(root,uid)/'controller.json'
    try: value=json.loads(secure(path,uid,4096))
    except FileNotFoundError: return
    generic=selection(root,uid)['schema'] in (3,4,5)
    fields={'pid','start','token','boot'} if generic else {'pid','start','token'}
    if (not isinstance(value,dict) or set(value)!=fields
            or type(value['pid']) is not int or value['pid']<=1 or type(value['start']) is not int
            or not isinstance(value['token'],str) or not legacy.TOKEN.fullmatch(value['token'])):
        raise ValueError('Unknown lifecycle controller identity; retain evidence')
    if generic:
        if not isinstance(value['boot'],str) or str(uuid.UUID(value['boot']))!=value['boot']:
            raise ValueError('Unknown lifecycle controller boot; retain evidence')
        if value['boot']!=boot_identity():
            # Native routing has already stopped. A controller from a previous
            # boot cannot own any current PID; never wait for or signal it.
            path.unlink()
            return
    pid=value['pid']
    try:
        if process_start(pid)!=value['start']:
            if allow_reused_pid:
                path.unlink()
                return
            raise ValueError('Lifecycle controller PID changed; retain evidence')
        # The native stop latch makes the controller exit on its next bounded
        # status read. Never signal a PID across a check/kill race on old kernels
        # without pidfd; uncertainty keeps the inert filter and recovery record.
        end=time.monotonic()+3
        while time.monotonic()<end:
            try:
                if process_start(pid)!=value['start']: break
                # A zombie no longer executes a launch and may await its parent.
                state=(Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[0]
                if state=='Z': break
            except FileNotFoundError: break
            time.sleep(.05)
        else: raise ValueError('Lifecycle controller did not retire')
    except ProcessLookupError: pass
    except FileNotFoundError: pass
    path.unlink()


def stopped_stock(proof):
    return (proof['state'] == 'stopped' and proof['stopped'] and proof['stock_verified']
            and not proof['healthy'] and proof['guardian_pid'] == 0)


def check_setup_stop(root, uid, expected=None):
    """Under both setup and routing locks, finish only a never-armed C3 readback."""
    selected = selection(root, uid)
    if not selected or selected['schema'] != 3 or not c3_home(selected['admission']):
        raise ValueError('Original C3 Home selection required')
    directory = private_directory(root, uid)
    intent = read_intent(root, uid)
    token = intent['token']
    if (intent['enabled'] or intent['phase'] not in ('disabled', 'recovering')
            or 'session' in intent or expected is not None and token != expected):
        raise ValueError('Original inactive setup required')

    def stopped():
        if any(os.path.lexists(directory/name) for name in
               ('pending.json', 'ownership.json', 'controller.json', 'active')):
            raise ValueError('Previous Home attempt requires recovery')
        off = (token + ' explicit_off\n').encode()
        if any(secure(directory/name, uid, 160) != off for name in ('stopped', 'outcome')):
            raise ValueError('Home stop changed')
        proof = validate_native(native(['--status'], root, uid))
        if not stopped_stock(proof) or proof['reason'] != 'explicit_off' or proof['token'] != token:
            raise ValueError('Stock Home identity unverified')

    stopped()
    if probe() != selected['admission']:
        raise ValueError('C3 Home admission changed')
    chain = read_chain()
    if reconcile(chain, root, False) != chain:
        raise ValueError('Home filter still present')
    check_c3_recovery(selected['admission'], uid)
    stopped()
    if (chain != read_chain() or selection(root, uid) != selected or read_intent(root, uid) != intent):
        raise ValueError('C3 Home changed during setup check')
    # No filter or Settings write, no new Home token and no clearing a latch.
    # A passive check never finishes the interrupted record.
    if expected is not None and intent['phase'] == 'recovering':
        write_intent(root, False, token, 'disabled', uid)
    return token


def uses_webos5_ribbon_handler(chain):
    for entry in stock_chain(chain):
        if entry['file'].endswith('/systemUi.js') and entry['handler'] == 'handleSystemKeys':
            return hashlib.sha256(vendor_script(entry['file'])).hexdigest() == WEBOS5_RIBBON_SYSTEM_UI_SHA256
    return False


def verify_webos5_ribbon_route(chain):
    if not uses_webos5_ribbon_handler(chain):
        raise ValueError('Stock LG Home ribbon handler unverified; retain evidence')
    reply = luna('luna://com.webos.settingsservice/getSystemSettings',
                 {'category': 'general', 'keys': ['defaultApps']})
    settings = reply.get('settings') if isinstance(reply, dict) else None
    defaults = settings.get('defaultApps') if isinstance(settings, dict) else None
    if isinstance(defaults, str):
        defaults = json.loads(defaults)
    if (not isinstance(reply, dict) or reply.get('returnValue') is not True
            or not isinstance(defaults, dict) or defaults.get('home') != STOCK):
        raise ValueError('Stock LG Home ribbon destination unverified; retain evidence')


def wait_for_webos5_ribbon(background):
    deadline = time.monotonic() + 1.5
    uri = 'luna://com.webos.surfacemanager/getForegroundAppInfo'
    reply = None
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return reply
        reply = luna(uri, {}, timeout=min(.5, remaining / 2))
        rows = reply.get('foregroundAppInfo') if isinstance(reply, dict) else None
        if (not isinstance(rows, list) or len(rows) > 128
                or not stock_surfaces(rows, background=background)
                or any(row['appId'] == STOCK and row['windowType'] == HOME
                       and row.get('visible', True) is True for row in rows)):
            return reply
        time.sleep(min(.1, max(0, deadline - time.monotonic())))


def restore_for_removal(root, uid, *, missing_preview=None):
    with operation(root, uid):
        return restore_locked(root, uid, for_removal=True, missing_preview=missing_preview)


def has_resume_session(root, uid):
    try:
        return 'session' in read_intent(root, uid)
    except (OSError, ValueError):
        return False


def can_restore_routing_only(root, uid):
    if has_resume_session(root, uid):
        return True
    try:
        require_stock_home_destination()
        return True
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False


def restore_locked(root,uid, *, for_removal=False, explicit_restore=False, routing_only=False, missing_preview=None, boot_restore=False):
    adapter = embedded_adapter(root, uid)
    selected = selection(root, uid)
    embedded_ribbon = selected is not None and selected['schema'] == 5
    verify_destination = routing_only or (
        explicit_restore and not for_removal and has_resume_session(root, uid)
        and reboot_resume_supported(selection(root, uid), root, uid))
    ui_failure = None
    surface_read = False
    origin = {'boot_restore':True} if boot_restore else {}
    try:
        if verify_destination:
            native(['--restore-routing'],root,uid,**origin)
        elif for_removal or explicit_restore or adapter or embedded_ribbon:
            restored = native(['--restore'], root, uid, allow_ui_failure=True,**origin)
            if restored['returnValue'] is False:
                ui_failure = restored
        else:
            native(['--restore'],root,uid,**origin)
    except Exception as error:
        if not for_removal and not getattr(error, 'restore_check', None):
            error.restore_check = 'native-restore-unverified'
        raise
    check = 'native-stop-unverified'
    try:
        after=validate_native(native(['--status'],root,uid))
        if ui_failure is not None and (not stopped_stock(after) or after['token'] != ui_failure['token']):
            raise ValueError('Native stop retirement unverified; retain evidence')
        generic = selected['schema'] in (3,4,5)
        if after['healthy'] or not after['stopped'] or after['guardian_pid']:
            raise ValueError('Native stop retirement unverified; retain evidence')
        if not generic and not after['stock_verified']:
            if not for_removal:
                check = 'stock-home-unverified'
            raise ValueError('Native stop retirement unverified; retain evidence')
        if not for_removal:
            check = 'intent-write-failed'
        write_intent(root,False,after['token'],'recovering',uid)
        if not for_removal:
            check = 'controller-stop-unverified'
        # Some TVs reuse the kernel boot ID after reboot, and a schema 2 record
        # has no boot field. A different process start time proves the recorded
        # controller is gone, even on those TVs. Boot recovery and explicit Off
        # meet the same reused PID as removal, so none of them may stay blocked.
        stop_controller(root, uid, allow_reused_pid=stopped_stock(after))
        check = 'stock-routing-unverified'
        change_chain(root,False,uid)
        if not after['stock_verified']:
            if not for_removal:
                check = 'stock-home-unverified'
            raise ValueError('Home identity changed; owned filter removed, recovery evidence retained')
        c3 = selected['schema'] == 3 and c3_home(selected.get('admission'))
        if adapter or embedded_ribbon:
            # Embedded LG Home has no standalone SAM app or configd chain.
            # The launch transaction already restores the stock entry point;
            # confirm it again with the retired guardian before reporting Off.
            if embedded_ribbon:
                embedded_module().verify_ribbon_chain(read_chain())
            elif adapter.current(root)[1] != adapter.STOCK_QML:
                raise ValueError('Stock embedded compositor routing unverified; retain evidence')
            current = validate_native(native(['--status'], root, uid))
            if not stopped_stock(current) or current['token'] != after['token']:
                raise ValueError('Stock embedded guardian retirement unverified; retain evidence')
            if ui_failure is not None:
                check = 'stock-surface-unverified'
                # No instance is not proof of package absence. Only the
                # coordinator can drain queued launches across a new session.
                if (not for_removal or not adapter or missing_preview not in ('checkpoint', 'restarted')
                        or ui_failure.get('close_result') not in ('legacy-no-app-description', 'legacy-not-running-no-code')
                        or not adapter.matches(selected['admission'])):
                    raise ValueError('Stock embedded routing restored; Root window cleanup unverified; retain evidence')
                if missing_preview == 'checkpoint':
                    return ('preview-no-instance' if ui_failure['close_result']=='legacy-not-running-no-code'
                            else 'preview-restart-required')
        elif verify_destination and not c3:
            stock = stock_chain(read_chain())
            if routing_only:
                check = 'stock-destination-readback-unverified'
            admission = selected.get('admission') if selected['schema'] == 3 else None
            if webos6_home(admission):
                if not require_stock_home_destination(recovery_admission=admission, chain=stock, uid=uid):
                    if probe() != admission or read_chain() != stock:
                        raise ValueError('Native Home changed during recovery')
            else:
                require_stock_home_destination()
            if routing_only:
                check = 'native-stop-unverified'
            current = validate_native(native(['--status'], root, uid))
            if not stopped_stock(current) or current['token'] != after['token']:
                raise ValueError('Stock LG Home routing unverified; retain evidence')
        elif ui_failure is not None:
            check = 'stock-foreground-unavailable'
            ribbon_launch_chain = None
            foreground_uri = 'luna://com.webos.applicationManager/getForegroundAppInfo'
            webos5_removal = for_removal and generic and selected['admission']['webos'].startswith('5.')
            try:
                foreground = luna(foreground_uri, {})
                if not isinstance(foreground, dict) or foreground.get('returnValue') is not True:
                    raise ValueError('LG application manager foreground unavailable; retain evidence')
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                if not webos5_removal:
                    raise
                foreground = None
            # A successful SAM read can still lack a foreground ID. Retry only
            # the initial observation, never a conflicting app or the final proof.
            if webos5_removal and (foreground is None or foreground.get('appId', '') == ''):
                # The verified factory handler passes homeKey to present the
                # ribbon. A bare launch from the native release can miss it.
                ribbon_launch_chain = read_chain()
                verify_webos5_ribbon_route(ribbon_launch_chain)
                current = validate_native(native(['--status'], root, uid))
                if (not stopped_stock(current) or current['token'] != after['token']
                        or read_chain() != ribbon_launch_chain):
                    raise ValueError('Stock LG Home routing unverified; retain evidence')
                launch = luna('luna://com.webos.service.applicationmanager/launch',
                              {'id': STOCK, 'params': {'launchType': 'homeKey'}}, timeout=2)
                if not isinstance(launch, dict) or launch.get('returnValue') is not True:
                    raise ValueError('Stock LG Home ribbon launch unavailable; retain evidence')
                # A successful launch does not prove a visible stock window.
                foreground_uri = 'luna://com.webos.service.applicationmanager/getForegroundAppInfo'
                foreground = luna(foreground_uri, {})
                if not isinstance(foreground, dict) or foreground.get('returnValue') is not True:
                    raise ValueError('LG application manager foreground unavailable; retain evidence')
            check = 'stock-foreground-unverified'
            app = foreground.get('appId')
            # On webOS 5 SAM can report the Live TV card under the stock Home ribbon.
            ribbon = webos5_removal and app == LIVE_TV
            # webOS 6 keeps the content card in SAM while stock Home is an
            # independent HOME surface above it (#440).
            webos6_removal = for_removal and generic and selected['admission']['webos'].startswith('6.')
            overlay = (webos6_removal
                       and isinstance(app, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,254}', app)
                       and app != STOCK and not app.startswith('com.cleanyourtv.')
                       and app not in ('com.local.nativehome', 'com.gathin.tvhome', SCREENSAVER[0], LIVE_TV))
            if app != STOCK and not (ribbon or overlay):
                raise ValueError('Stock LG Home foreground unverified; retain evidence')
            # SAM can report LG Home underneath an application overlay. The LG
            # screensaver can also cover its stock card after idle (#615).
            check = 'stock-surface-unavailable'
            background = app if ribbon or overlay else None
            surface_read = True
            surface_uri = 'luna://com.webos.surfacemanager/getForegroundAppInfo'
            surfaces = (wait_for_webos5_ribbon(background) if ribbon_launch_chain is not None
                        else luna(surface_uri, {}))
            rows = removal_surface_rows(surfaces)
            # The guardian requested LG Home, but SAM can lead the compositor.
            # Only wait on an empty display or the one matching content card.
            surface_retry = webos6_removal and (not rows or (
                overlay and len(rows) == 1 and stock_surfaces(rows, background=background)
                and rows[0]['appId'] == background and rows[0].get('visible', True)))
            if surface_retry:
                time.sleep(.25)
                rows = removal_surface_rows(luna(surface_uri, {}, timeout=.75))
            check = 'stock-surface-unverified'
            require_home_window = ribbon or overlay or ribbon_launch_chain is not None
            if (not 1 <= len(rows) <= 128
                    or not stock_surfaces(rows, allow_screensaver=not require_home_window, background=background)
                    or not any(row['appId'] == STOCK and row.get('visible', True) is True
                               and (not require_home_window or row['windowType'] == HOME) for row in rows)
                    or overlay and (len(rows) != 2 or sum(row['appId'] == app for row in rows) != 1)):
                raise ValueError('Stock LG Home surface unverified; retain evidence')
            check = 'stock-routing-unverified'
            chain = read_chain()
            if ribbon or ribbon_launch_chain is not None:
                verify_webos5_ribbon_route(chain)
            if ribbon_launch_chain is not None and chain != ribbon_launch_chain:
                raise ValueError('Stock LG Home routing changed during ribbon recovery')
            if overlay:
                stock_chain(chain)
            if ribbon_launch_chain is not None or overlay or surface_retry:
                check = 'stock-foreground-unavailable'
                foreground = luna(foreground_uri, {})
                if not isinstance(foreground, dict) or foreground.get('returnValue') is not True:
                    raise ValueError('LG application manager foreground unavailable; retain evidence')
                check = 'stock-foreground-unverified'
                if foreground.get('appId') != app:
                    if ribbon_launch_chain is not None:
                        raise ValueError('Stock LG Home foreground changed during ribbon recovery')
                    raise ValueError('Foreground changed during stock Home verification')
                check = 'stock-routing-unverified'
            current = native(['--status'], root, uid)
            if (not stopped_stock(current) or current['token'] != after['token']
                    or reconcile(chain, root, False) != chain
                    or (ribbon or overlay or surface_retry or ribbon_launch_chain is not None) and read_chain() != chain):
                raise ValueError('Stock LG Home routing unverified; retain evidence')
        if c3:
            # Only after retirement, including the independent UI check above.
            check = 'stock-destination-readback-unverified'
            if probe() != selected['admission']:
                raise ValueError('Native Home changed during recovery')
            check_c3_recovery(selected['admission'], uid)
            check = 'native-stop-unverified'
            current = validate_native(native(['--status'], root, uid))
            if not stopped_stock(current) or current['token'] != after['token']:
                raise ValueError('Stock LG Home routing unverified; retain evidence')
    except Exception as error:
        if ui_failure is not None:
            error.native_reason = ui_failure['reason']
            error.close_result = ui_failure.get('close_result')
        if ui_failure is not None or not for_removal or check == 'stock-destination-readback-unverified':
            error.restore_check = check
            if surface_read and webos6_removal:
                if check == 'stock-surface-unavailable':
                    error.surface_result = 'unreadable'
                elif check == 'stock-surface-unverified':
                    error.surface_result = removal_surface_result(rows, background)
        raise
    try:
        write_intent(root,False,after['token'],'disabled',uid)
    except Exception as error:
        if not for_removal:
            error.restore_check = 'intent-write-failed'
        raise
    return 'restored'


def read_handshake(fd,expected,children,seconds=8):
    end=time.monotonic()+seconds; response=b''
    while time.monotonic()<end:
        if any(child.poll() is not None for child in children): break
        if select.select([fd],[],[],min(.1,max(0,end-time.monotonic())))[0]:
            chunk=os.read(fd,256)
            if not chunk: break
            response+=chunk
            if len(response)>128 or b'\n' in response: break
    if response!=expected or any(child.poll() is not None for child in children):
        raise ValueError('Independent compositor protection startup unverified')


def start_controller(root,uid,token,control_fd,log):
    from python_binding import command
    ready_read,ready_write=os.pipe()
    child=None
    try:
        child=subprocess.Popen([command(root),str(Path(root)/'runtime/c1_keyfilter.py'),
            '--watch',token,str(control_fd),str(ready_write)],pass_fds=(control_fd,ready_write),
            stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True,close_fds=True)
        os.close(ready_write); ready_write=None
        record=dict(pid=child.pid,start=process_start(child.pid),token=token)
        if selection(root,uid)['schema'] in (3,4,5): record['boot']=boot_identity()
        atomic(private_directory(root,uid)/'controller.json',record,uid)
        try:
            read_handshake(ready_read,('WATCH '+token+'\n').encode(),[child])
        except (OSError, ValueError):
            # The guardian has not started. Keep one attempt-bound observation
            # in the same private log while preserving the original failure.
            record = {'event':'controller-watch-unacknowledged', 'token':token}
            try:
                os.write(log, (json.dumps(record) + '\n').encode('ascii'))
            except OSError:
                pass
            raise
        return child
    except BaseException:
        if child is not None and child.poll() is None:
            child.terminate()
            try: child.wait(timeout=2)
            except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=1)
        raise
    finally:
        os.close(ready_read)
        if ready_write is not None: os.close(ready_write)


def rotate_boot_config(root, uid, admission, prior_token, token):
    # Use the native guardian's state lock. A direct Restore may latch Off
    # independently of the Python operation lock.
    with operation(root, uid, name='lock'):
        directory = private_directory(root, uid)
        config = secure(directory/'config', uid, 512)
        if not config.startswith(b'CYTV-C1-KEYFILTER-1\ntoken ' + prior_token.encode('ascii') + b'\n'):
            raise ValueError('Preceding compositor token changed')
        try:
            stop = secure(directory/'stopped', uid, 160)
        except FileNotFoundError:
            pass
        else:
            match = re.fullmatch(rb'([0-9a-f]{32}) ([a-z_]{1,63})\n', stop)
            if match is None or (match[1] == prior_token.encode('ascii') and match[2] != b'normal_shutdown'):
                raise ValueError('Preceding compositor stop requires explicit Enable')
        write_config(root, admission, token, uid)


def enable_locked(root,uid,seconds, *, session=None, resume_token=None, prior_session=None):
    descriptor=selection(root,uid)
    if descriptor is None: raise ValueError('Compositor backend not selected')
    if verify_ready().get('integrity_verified') is not True:
        raise ValueError('Verified recovery manifest required')
    current=validate_native(native(['--status'],root,uid))
    if current['healthy'] or current['guardian_pid'] or not current['stock_verified']:
        raise ValueError('Restore previous compositor attempt before enabling')
    # Existing own entries, including interrupted attempts, require explicit Off.
    adapter = embedded_adapter(root, uid)
    ribbon = descriptor['schema'] == 5
    before = [] if adapter else read_chain()
    if (not adapter and reconcile(before,root,False,ribbon=ribbon)!=before) or os.path.lexists(Path(root)/'c1-keyfilter/pending.json'):
        raise ValueError('Restore interrupted filter transaction before enabling')
    probe_options = {'removed_apps': (APP,)} if descriptor.get('schema') == 2 else {}
    if probe(**probe_options)!=descriptor['admission']:
        raise ValueError('C1 admission changed')
    resumable = reboot_resume_supported(descriptor, root, uid)
    if session is not None and not resumable:
        raise ValueError('Compositor boot resume capability changed')
    admission = descriptor['admission']
    route = None
    if descriptor['schema'] == 3 and c3_home(admission):
        route = c3_resume_route(admission, before, uid)
        if route is None:
            if resume_token is not None:
                raise ValueError('C3 factory Home unverified')
            session = None
    elif resumable:
        try:
            if webos6_home(admission) and descriptor['schema'] == 3:
                route = verified_resume_route(admission, before, uid)
            else:
                require_stock_home_destination()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            if resume_token is not None or uses_webos5_ribbon_handler(before):
                raise
            # Existing generic same-session activation still has guard leases
            # and emergency Stop. It has no authority to arm on another boot.
            session = None
    if route is not None:
        receipt_path = private_directory(root, uid)/('c3-home-resume' if c3_home(admission) else 'w21-home-resume')
        if resume_token is not None:
            receipt = secure(receipt_path, uid, 256)
            if receipt != resume_receipt(admission, resume_token, prior_session, route):
                raise ValueError('Home destination proof changed')
    from helper_bridge import require_idle
    require_idle()
    guard_features = {}
    helper=binary(root,uid,features=guard_features)
    # Verify the filter is protected before configd is allowed to read it.
    secure(filter_entry(root, ribbon=ribbon)['file'],uid,65536)
    if resume_token is not None:
        from boot_gate import observation
        if observation() != (True, False) or boot_session() != session:
            raise ValueError('Normal compositor startup proof changed')
    token=uuid.uuid4().hex
    if resume_token is not None:
        rotate_boot_config(root, uid, descriptor['admission'], resume_token, token)
    else:
        write_config(root,descriptor['admission'],token,uid)
    write_intent(root,seconds==0,token,'starting',uid)
    fds=[]; children=[]
    try:
        if route is not None:
            change_chain(root, True, uid, resume_route=route)
        else:
            change_chain(root,True,uid)
        if ribbon:
            deadline = time.monotonic() + 5
            while not filter_present(root, uid, timeout=.5):
                if time.monotonic() >= deadline:
                    raise ValueError('Embedded ribbon filter attachment unverified')
                time.sleep(.1)
        input_read,input_write=os.pipe(); fds.extend([input_read,input_write])
        control_read,control_write=os.pipe(); fds.extend([control_read,control_write])
        ready_read,ready_write=os.pipe(); fds.extend([ready_read,ready_write])
        log=os.open(private_directory(root,uid)/'native.log',os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
        fds.append(log)
        info=os.fstat(log)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or info.st_nlink!=1 or info.st_mode & 0o077:
            raise ValueError('Unsafe compositor recovery log')
        controller=start_controller(root,uid,token,control_write,log); children.append(controller)
        os.close(control_write); fds.remove(control_write)
        from python_binding import command
        wait_input = not seconds and guard_features.get('wait_input', False)
        boot_wait = wait_input and resume_token is not None and guard_features.get('boot_wait', False)
        recover_input = not seconds and adapter is None
        observer_args = [command(root), str(Path(root)/'runtime/emergency_reader.py'), str(input_write)]
        if boot_wait:
            observer_args.append('--boot-wait-input')
        elif wait_input:
            observer_args.append('--wait-input')
        elif recover_input:
            observer_args.append('--recover-input')
        elif adapter is None:
            observer_args.append('--reconnect-on-disconnect')
        observer=subprocess.Popen(observer_args,
            pass_fds=(input_write,),stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True,close_fds=True,
            env=dict(os.environ, CYTV_INPUT_TRANSACTION=token))
        children.append(observer)
        os.close(input_write); fds.remove(input_write)
        if recover_input and resume_token is None:
            # Give a cold observer time to reach its pipe. The guardian still
            # reads READY and owns the deadline for all subsequent heartbeats.
            select.select([input_read], [], [], 4)
        guard_mode = '--guard-resumable' if session is not None else '--guard'
        if boot_wait: guard_mode = '--guard-boot-wait-input'
        elif wait_input: guard_mode += '-wait-input'
        elif recover_input: guard_mode += '-reconnect'
        guard=subprocess.Popen([str(helper),guard_mode,token,str(input_read),str(control_read),str(ready_write),str(seconds)],
            pass_fds=(input_read,control_read,ready_write),stdin=subprocess.DEVNULL,stdout=log,stderr=log,
            env={'PATH':'/usr/bin:/bin','LANG':'C'},start_new_session=True,close_fds=True)
        children.append(guard)
        for fd in (input_read,control_read,ready_write): os.close(fd); fds.remove(fd)
        acknowledgement = 'SUPERVISED' if boot_wait else 'ARMED'
        read_handshake(ready_read,(acknowledgement+' '+token+'\n').encode(),children)
        after=validate_native(native(['--status'],root,uid))
        if after['token']!=token or not (after['healthy'] or wait_input and after['state']=='reconnecting'):
            raise ValueError('Guardian stopped during activation')
        if route is not None and session is not None:
            atomic(receipt_path, resume_receipt(admission, token, session, route), uid, raw=True)
        write_intent(root,seconds==0,token,'trial' if seconds else 'active',uid,session=session)
        result=status(root,uid)
        if not (result['effective']['healthy'] or wait_input and result['intent']['phase']=='input-reconnecting'):
            raise ValueError('Compositor lease not active')
        return result
    except BaseException:
        try:
            if resume_token is None:
                if session is not None:
                    restore_locked(root, uid, routing_only=True)
                else:
                    restore_locked(root, uid, explicit_restore=True)
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
                    try: child.wait(timeout=2)
                    except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=1)
        raise
    finally:
        for fd in fds: os.close(fd)


def resume_after_boot(root, uid, intent, session):
    # Consume the previous session's authorization before any new filter write.
    # An interruption must not allow the boot callback to submit Enable again.
    write_intent(root, False, intent['token'], 'recovering', uid)
    chain = read_chain()
    if reconcile(chain, root, False) != chain:
        raise ValueError('Previous compositor filter is still present')
    stock_chain(chain)
    retired = validate_native(native(['--retire-boot', intent['token']], root, uid))
    eligible = (retired['state'], retired['stopped'], retired['reason']) in (
        ('stock', False, 'boot_retired'), ('stopped', True, 'normal_shutdown'))
    if (not eligible or not retired['stock_verified'] or retired['token'] != intent['token']
            or retired['guardian_pid']):
        raise ValueError('Previous compositor guardian retirement unverified')
    stop_controller(root, uid, allow_reused_pid=True)
    return enable_locked(root, uid, 0, session=session, resume_token=intent['token'],
                         prior_session=intent['session'])


def boot_resume_observation(root, uid):
    from boot_gate import wait
    try:
        intent = read_intent(root, uid)
        previous = intent.get('session')
        if previous is not None:
            session = boot_session()
            if session != previous:
                # Off can acquire the operation lock while startup is still pending.
                return intent, session, wait()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        pass
    return None, None, False


def boot_input_ready(root, uid, intent):
    # lginput2 can still be starting at core-boot-done. Wait outside the
    # operation lock, before consuming the old session. Admission opens and
    # verifies the input again under lock. Never retry an ambiguous device.
    from emergency_reader import DISCONNECTED, InputUnavailable, close_remote, open_remote
    deadline = time.monotonic() + 8
    try:
        while read_intent(root, uid) == intent:
            try:
                remote = open_remote()
            except (InputUnavailable, OSError) as exc:
                # An enumerated event node can disappear during the key query.
                if isinstance(exc, OSError) and exc.errno not in DISCONNECTED:
                    return False
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                time.sleep(min(.25, remaining))
            else:
                close_remote(remote)
                return True
    except (OSError, ValueError):
        return False
    return False


def execute(mode,transaction=None,root=STATE,uid=0):
    if mode=='status': return status(root,uid)
    selected = selection(root, uid) if mode in ('boot', 'enable') else None
    resumable = mode in ('boot', 'enable') and reboot_resume_supported(selected, root, uid)
    previous, session, normal = (boot_resume_observation(root, uid)
                                 if mode == 'boot' and resumable else (None, None, False))
    if normal and selected['schema'] == 3:
        admission = selected['admission']
        if c3_home(admission) or legacy.admission_valid(admission):
            normal = boot_input_ready(root, uid, previous)
    resumed = None
    with operation(root,uid):
        if mode=='boot' and not os.path.lexists(Path(root)/'c1-keyfilter/pending.json'):
            try:
                intent = read_intent(root, uid)
                # ActivityManager can deliver recovery while Home is already
                # armed. Keep only a verified activation from this boot.
                if (intent['enabled'] and intent['phase'] == 'active'
                        and intent['boot'] == boot_identity() and intent != previous):
                    current = status(root, uid)
                    if (current['intent'] in (intent, dict(intent, phase='input-reconnecting'))
                            and current['recovery'].get('integrity_verified') is True):
                        return current
                if resumable and normal and intent == previous:
                    from boot_gate import observation
                    if observation() == (True, False) and boot_session() == session:
                        resumed = resume_after_boot(root, uid, intent, session)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                pass  # Unverified activation still needs stock Home recovery.
        if resumed is None and mode in ('restore','boot'):
            if mode == 'boot':
                # C1 boot recovery returns the Home key to LG without taking over the current input.
                if selected and selected['schema'] == 2:
                    return restore_locked(root, uid, routing_only=True, boot_restore=True)
                if resumable and (previous is not None or can_restore_routing_only(root, uid)):
                    return restore_locked(root, uid, routing_only=True, boot_restore=True)
                return restore_locked(root, uid, boot_restore=True)
            return restore_locked(root, uid, explicit_restore=True)
        if mode in ('enable','trial','intent-trial','emergency-trial'):
            if mode == 'enable' and resumable:
                return enable_locked(root, uid, 0, session=boot_session())
            return enable_locked(root,uid,0 if mode=='enable' else 60)
    if resumed is not None:
        # Startup policy owns its own operation lock and validates the new
        # session again before a UI effect. Its failure cannot undo activation.
        try:
            startup_after_boot(resumed, root=root, uid=uid)
        except Exception:
            pass
        return resumed
    raise ValueError('Unsupported compositor lifecycle operation')


def startup_load_policy(root, uid):
    from intent_runtime import startup_load
    return startup_load(lambda: json.loads(secure(Path(root)/'startup-policy.json', uid, 4096)))


def startup_is_active(value):
    intent, proof = value['intent'], value['effective']
    return (intent['enabled'] is True and intent['phase'] == 'active'
            and proof['healthy'] is True and proof['stopped'] is False
            and proof['token'] == intent['token']
            and value['recovery'].get('integrity_verified') is True)


def startup_status(root=STATE, uid=0):
    return dict(sources=startup_load_policy(root, uid), active=startup_is_active(status(root, uid)))


def startup_configure(sources, root=STATE, uid=0):
    from intent_runtime import startup_validate
    sources = startup_validate(sources)
    with operation(root, uid):
        startup_load_policy(root, uid)  # An unreadable old policy remains recovery evidence.
        current = status(root, uid)
        if not startup_is_active(current):
            raise ValueError('Change Home is off or recovery is unverified')
        atomic(Path(root)/'startup-policy.json', dict(version=2, sources=sources), uid)
        return dict(sources=sources, active=True)


def startup_entry(args, root=STATE, uid=0):
    if args == ['status']:
        return startup_status(root, uid)
    if args == ['configure']:
        raw = sys.stdin.buffer.read(2049)
        if len(raw) > 2048:
            raise ValueError('Oversized startup sources')
        return startup_configure(json.loads(raw), root, uid)
    raise ValueError('Unknown startup operation')


def startup_require_session(value, expected):
    from boot_gate import observation
    intent = value['intent']
    if (not startup_is_active(value) or intent != expected
            or intent['boot'] != boot_identity()
            or not valid_resume_session(intent, intent.get('session'))
            or intent['session'] != boot_session()
            or observation() != (True, False)):
        raise ValueError('Inactive native startup session')


def startup_source(reply, deadline):
    from intent_runtime import startup_CHANNEL, startup_YOUTUBE
    if not isinstance(reply, dict) or reply.get('returnValue') is not True:
        return None
    rows = reply.get('foregroundAppInfo')
    if not isinstance(rows, list) or len(rows) != 1:
        return None
    row = rows[0]
    if (not isinstance(row, dict) or row.get('windowType') != CARD
            or type(row.get('displayId', 0)) is not int or row.get('displayId', 0) != 0
            or row.get('visible', True) is not True or row.get('pip', False) is not False
            or row.get('multiview', False) is not False or row.get('viewType', 'normal') != 'normal'):
        return None
    app = row.get('appId')
    if app == LIVE_TV:
        return 'tv'
    if app == startup_YOUTUBE:
        return 'youtube'
    if app == startup_CHANNEL:
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Native startup deadline')
        metadata = luna('luna://com.webos.applicationManager/getAppInfo', {'id':app},
                             timeout=min(.5, remaining))
        if not isinstance(metadata, dict) or metadata.get('returnValue') is not True:
            return None
        info = metadata.get('appInfo')
        store = '/media/cryptofs/apps/usr/palm/applications/'+app
        expected = dict(id=app, type='web', vendor='LifeStream ltd.', folderPath=store,
                        activeFolderPath=store)
        if (isinstance(info, dict) and all(info.get(k) == v for k, v in expected.items())
                and info.get('CPApp') is True and info.get('internalInstallationOnly') is True):
            return 'tv'
    # HDMI, unknown apps, LG Home and current Root are never startup permission.
    return None


def startup_receipt(root, uid):
    path = private_directory(root, uid)/'startup-attempt.json'
    try:
        value = json.loads(secure(path, uid, 4096))
    except FileNotFoundError:
        return path, None
    if (not isinstance(value, dict) or set(value) != {'schema','boot','session','token'}
            or type(value['schema']) is not int or value['schema'] != 1
            or not isinstance(value['boot'], str)
            or re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', value['boot']) is None
            or not isinstance(value['token'], str) or not legacy.TOKEN.fullmatch(value['token'])
            or not valid_resume_session(dict(enabled=True,phase='active',boot=value['boot']), value['session'])):
        raise ValueError('Invalid startup launch receipt; retain evidence')
    return path, value


def startup_after_boot(result, root=STATE, uid=0):
    """Call outside the operation lock only after authenticated boot resumption.

    The session is consumed before the native launch barrier. A lost launch
    acknowledgement must never become a second attempt that steals foreground.
    """
    try:
        with operation(root, uid):
            expected = result['intent']
            startup_require_session(result, expected)
            startup_require_session(status(root, uid), expected)
            path, prior = startup_receipt(root, uid)
            attempt = dict(schema=1, boot=expected['boot'], session=expected['session'], token=expected['token'])
            if prior is not None and prior['session'] == attempt['session']:
                return 'already-attempted'
            sources = startup_load_policy(root, uid)
            deadline = time.monotonic()+1.5
            reply = luna('luna://com.webos.surfacemanager/getForegroundAppInfo', {}, timeout=.5)
            selected = startup_source(reply, deadline)
            if time.monotonic() >= deadline or not sources.get(selected, False):
                return 'preserved'
            # Recheck both lifecycle and presentation at the submission boundary.
            startup_require_session(status(root, uid), expected)
            fresh = luna('luna://com.webos.surfacemanager/getForegroundAppInfo', {}, timeout=.5)
            if fresh != reply or time.monotonic() >= deadline:
                return 'preserved'
            startup_require_session(status(root, uid), expected)
            if time.monotonic() >= deadline:
                return 'preserved'
            atomic(path, attempt, uid)
            launch_return(root, uid, expected['token'])
            return 'launched'
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError):
        return 'unavailable'


def return_ready(root,uid,token,changed):
    schema = selection(root,uid)['schema']
    if schema in (4, 5): return False
    # Retained C1 controllers share the same two-second guardian lease.
    # A slow wake readback may drop a return hint, never spend that lease.
    deadline = time.monotonic() + .4

    def timeout(limit, *, cleanup=False):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Optional Home readback budget exhausted')
        # Luna may spend the same timeout again terminating its child.
        return min(limit, remaining / 2 if cleanup else remaining)
    # Every RPC can deliver a lifecycle change concurrently. Discard the entire
    # delayed hint after any such message, including unknown/partial messages.
    intent=read_intent(root,uid)
    if intent['token']!=token or intent['phase'] not in ('active','trial'): return False
    try:
        power=luna('luna://com.webos.service.tvpower/power/getPowerState',{},timeout=timeout(.3, cleanup=True))
        if changed(): return False
        surfaces=luna('luna://com.webos.surfacemanager/getForegroundAppInfo',{},timeout=timeout(.3, cleanup=True))
        if changed(): return False
        foreground=luna('luna://com.webos.applicationManager/getForegroundAppInfo',{},timeout=timeout(.3, cleanup=True))
        if changed(): return False
        proof=validate_native(native(['--status'],root,uid,timeout=timeout(.3)))
        if changed(): return False
        if schema==3 and (not filter_present(root,uid,timeout=timeout(.25, cleanup=True)) or changed()):
            return False
    except (TimeoutError, subprocess.TimeoutExpired):
        # This hint may be skipped while the lifecycle controller stays armed.
        return False
    intent=read_intent(root,uid)
    return (intent['token']==token and intent['phase'] in ('active','trial')
            and can_return(surfaces,power,proof,token,foreground))


def launch_return(root,uid,token):
    # Native statelock serializes this fixed Root launch against stop/restore.
    # A stale controller cannot issue a free-standing LS2 launch after Off.
    proof=validate_native(native(['--home',token],root,uid,timeout=2.5))
    if not proof['healthy'] or proof['stopped'] or proof['token']!=token:
        raise ValueError('Lifecycle launch barrier lost the active token')
    return proof


def watch(token,control,ready,root=STATE,uid=0):
    """Persistent LS2 controller; loss of subscription retires CONTROL lease."""
    if not legacy.TOKEN.fullmatch(token): raise ValueError('Invalid controller token')
    embedded = selection(root,uid)['schema'] in (4, 5)
    # Embedded Home has no lifecycle-return feature. Its controller needs only
    # the same guardian/intent/attachment health loop, without a SAM event API.
    child = None if embedded else subprocess.Popen(
        ['/usr/bin/luna-send','-i','luna://com.webos.applicationManager/getAppLifeEvents',
         '{"subscribe":true}'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    os.set_blocking(control,False)
    policy=ReturnPolicy(token); buffer=b''; initialized=False; armed=False; started=time.monotonic()
    phase = 'subscription'
    def send(data):
        if os.write(control,data)!=len(data): raise ValueError('Partial controller health write')

    def controller_proof():
        nonlocal phase
        phase = 'intent'
        intent=read_intent(root,uid)
        if intent['token']!=token or intent['phase'] not in ('starting','active','trial'):
            raise ValueError('Lifecycle intent inactive')
        phase = 'native-status'
        try:
            proof=validate_native(native(['--status'],root,uid,timeout=.3))
        except subprocess.TimeoutExpired:
            phase = 'native-status-timeout'
            raise
        live=proof['token']==token and proof['healthy'] and not proof['stopped']
        phase = 'filter-read'
        schema = selection(root,uid)['schema']
        if (schema == 3 and not controller_filter_present(root,uid,token)
                or schema in (4, 5) and not filter_present(root,uid,timeout=.5)):
            phase = 'filter-missing'
            raise ValueError('Volatile compositor filter lost; explicit Enable required')
        return intent, proof, live

    def supervised_return(intent, proof):
        nonlocal phase
        # --home can wait for effect.lock and SAM beyond the two-second
        # CONTROL lease. Keep the controller responsible for every pulse.
        # Only the existing native barrier may dispatch the single launch.
        from concurrent.futures import ThreadPoolExecutor, wait
        worker = ThreadPoolExecutor(max_workers=1)
        try:
            deadline = time.monotonic() + 2.5
            launch = worker.submit(launch_return, root, uid, token)
            while not wait([launch], timeout=.25).done:
                current, status, live = controller_proof()
                phase = 'home-return'
                if (time.monotonic() >= deadline or current != intent
                        or status['guardian_pid'] != proof['guardian_pid']
                        or not (live or status['token'] == token and status['state'] == 'reconnecting')
                        or child.poll() is not None):
                    raise ValueError('Lifecycle supervision lost during Home launch')
                send(b'PING\n')
            launch.result()
        finally:
            # On failed supervision send LOST immediately. The native command
            # retains its own timeout and stop barrier.
            worker.shutdown(wait=False)

    try:
        if embedded:
            send(b'READY\n')
            message = ('WATCH '+token+'\n').encode()
            if os.write(ready,message) != len(message):
                raise ValueError('Controller readiness write failed')
            os.close(ready); ready=None; initialized=True
        while child is None or child.poll() is None:
            phase = 'subscription'
            now=time.monotonic()
            if not initialized and now-started>5: raise ValueError('Lifecycle subscription timeout')
            if child is None:
                time.sleep(.1)
            if child is not None and select.select([child.stdout],[],[],.1)[0]:
                data=os.read(child.stdout.fileno(),8192)
                if not data: raise ValueError('Lifecycle subscription ended')
                buffer+=data
                if len(buffer)>65536: raise ValueError('Oversized lifecycle subscription')
                while b'\n' in buffer:
                    line,buffer=buffer.split(b'\n',1)
                    if not line.strip(): continue
                    value=json.loads(line)
                    if not isinstance(value,dict) or value.get('returnValue') is not True:
                        raise ValueError('Lifecycle subscription failed')
                    if not initialized:
                        if value.get('subscribed') is not True: raise ValueError('Lifecycle subscription not acknowledged')
                        send(b'READY\n')
                        if os.write(ready,('WATCH '+token+'\n').encode())!=len('WATCH '+token+'\n'):
                            raise ValueError('Controller readiness write failed')
                        os.close(ready); ready=None; initialized=True
                    if 'event' in value: policy.event(value,time.monotonic())
            if not initialized: continue
            intent, proof, live = controller_proof()
            if live: armed=True
            recovering = proof['token']==token and proof['state']=='reconnecting'
            if not live and not recovering and (armed or time.monotonic()-started>8):
                phase = 'inactive'
                raise ValueError('Controller token inactive')
            phase = 'heartbeat'
            send(b'PING\n')
            if recovering:
                policy.pending=None
            if not embedded and live and policy.due(time.monotonic()):
                policy.pending=None
                generation=policy.generation
                changed=lambda: generation!=policy.generation or bool(buffer.strip()) or bool(select.select([child.stdout],[],[],0)[0])
                phase = 'home-return'
                if return_ready(root,uid,token,changed):
                    send(b'PING\n')
                    try:
                        supervised_return(intent, proof)
                    except HomeReconnecting as wait:
                        # Input or broker loss can race the optional launch.
                        # Drop the hint. The next loop still requires fresh
                        # independent proofs before sending another pulse.
                        if (intent['phase'] != 'active' or not intent['enabled']
                                or wait.guardian_pid != proof['guardian_pid']):
                            raise
        phase = 'subscription'  # The lifecycle child exited.
    finally:
        try: send(b'LOST\n')
        except OSError: pass
        os.close(control)
        try:
            print(json.dumps({'event':'controller-exit', 'token':token, 'phase':phase}), flush=True)
        except OSError:
            pass
        if ready is not None: os.close(ready)
        if child is not None:
            if child.poll() is None: child.terminate()
            try: child.communicate(timeout=1)
            except subprocess.TimeoutExpired: child.kill(); child.communicate()


if __name__=='__main__':
    if os.geteuid()!=0 or len(sys.argv)!=5 or sys.argv[1]!='--watch':
        raise SystemExit('Root and private controller channels required')
    watch(sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
