"""Bounded inspection of our reproducible IPK format, never extract or execute it."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile

APP = 'com.cleanyourtv.root.preview'
PREFIX = 'usr/palm/applications/' + APP + '/'
SERVICE = 'usr/palm/services/' + APP + '.service/'
INFO = 'usr/palm/packages/' + APP + '/packageinfo.json'
SCREENSAVER = 'com.cleanyourtv.screensaver'
RIBBON = 'com.cleanyourtv.root.ribbon.popup'
OVERLAY = 'click.cytv.root.overlay'
COMPANIONS = {SCREENSAVER: 'screensaver', RIBBON: 'ribbon'}
if APP == 'click.cytv.root.home':
    COMPANIONS[OVERLAY] = 'overlay'
NO_ROOT_RIBBON = 'com.gathin.tvhome.ribbon'
NO_ROOT_COMPANIONS = (SCREENSAVER, NO_ROOT_RIBBON)
COMPANION_NAMES = {**COMPANIONS, NO_ROOT_RIBBON: 'noroot-ribbon'}
SCREENSAVER_PREFIX = 'usr/palm/applications/' + SCREENSAVER + '/'
SCREENSAVER_INFO = 'usr/palm/packages/' + SCREENSAVER + '/packageinfo.json'
SCREENSAVER_RECIPE = PREFIX + 'screensaver-companion/manifest.json'
SCREENSAVER_FILES = frozenset((
    'appinfo.json', 'index.html', 'renderer.js', 'settings.js', 'style.css',
    'icon.png', 'compat-polyfills.js', 'compat-LICENSE.txt',
) + tuple('backgrounds/' + scene + suffix for scene in ('alpine', 'ribbon') for suffix in (
    '-photo.jpg', '-video.mp4', '-video-1080p.mp4', '-CREDITS.txt', '-LICENSE.txt',
)))


def members(raw):
    if raw[:8] != b'!<arch>\n': raise ValueError('Invalid IPK')
    result = {}; offset = 8
    while offset < len(raw):
        header = raw[offset:offset+60]
        if len(header) != 60 or header[58:] != b'`\n': raise ValueError('Invalid ar header')
        name = header[:16].decode('ascii').strip().rstrip('/')
        try: size = int(header[48:58])
        except ValueError: raise ValueError('Invalid ar size')
        if size < 0 or name in result or offset+60+size > len(raw): raise ValueError('Invalid ar member')
        result[name] = raw[offset+60:offset+60+size]; offset += 60+size+size%2
    if offset != len(raw) or set(result) != {'debian-binary','control.tar.gz','data.tar.gz'} or result['debian-binary'] != b'2.0\n':
        raise ValueError('Unexpected IPK inventory')
    return result


def archive(raw):
    result = {}; total = 0; seen=set(); directories=set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as stream:
        for member in stream:
            name = member.name; path = PurePosixPath(name)
            if (path.is_absolute() or str(path) != name or '..' in path.parts
                    or '\\' in name or '\x00' in name or name in seen or member.size > 32*1024*1024):
                raise ValueError('Unsafe IPK payload')
            seen.add(name)
            if member.isdir():
                if (member.size or member.mode!=0o755 or member.uid!=0 or member.gid!=0
                        or (len(path.parts)<4 or path.parts[:3] not in (('usr','palm','applications'),('usr','palm','services'),('usr','palm','packages')))):raise ValueError('Unsafe IPK directory')
                directories.add(name);continue
            if not member.isfile():raise ValueError('Unsafe IPK payload')
            total += member.size
            if total > 64*1024*1024 or len(result) >= 4096: raise ValueError('IPK payload too large')
            result[name] = stream.extractfile(member).read(member.size+1)
            if len(result[name]) != member.size: raise ValueError('Truncated payload')
    if directories-{str(p) for name in result for p in PurePosixPath(name).parents}:raise ValueError('Foreign IPK directory')
    return result


def _verified_package_files(raw, manifest):
    if len(raw) != manifest['size'] or hashlib.sha256(raw).hexdigest() != manifest['sha256']:
        raise ValueError('Package hash mismatch')
    parts = members(raw); files = archive(parts['data.tar.gz']); control = archive(parts['control.tar.gz'])
    lines = control.get('control', b'').decode('utf8').splitlines()
    if lines.count('Package: '+APP) != 1 or lines.count('Version: '+manifest['version']) != 1:
        raise ValueError('Package control identity mismatch')
    if any(not (name.startswith(PREFIX) or name.startswith(SERVICE) or name == INFO) for name in files):
        raise ValueError('Foreign package payload')
    app = json.loads(files.get(PREFIX+'appinfo.json', b'{}')); info = json.loads(files.get(INFO, b'{}'))
    if (app.get('id') != APP or app.get('version') != manifest['version'] or app.get('type') != 'web'
            or app.get('main') != 'index.html' or PREFIX+'index.html' not in files
            or info.get('id') != APP or info.get('app') != APP or info.get('version') != manifest['version']
            or info.get('services') not in ([], [APP+'.service'])):
        raise ValueError('Root application identity mismatch')
    if 'url' in manifest:
        expected='1280x720' if manifest['url'].endswith('_720p_all.ipk') else '1920x1080'
        if app.get('resolution','1920x1080')!=expected:raise ValueError('Root package graphics variant mismatch')
    return files


def inspect_package(raw, manifest):
    files = _verified_package_files(raw, manifest)
    for app_id in COMPANIONS:
        companion_files(files, app_id=app_id)
    return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}


def desktop_card(info):
    return ('cytvProductGeneration' not in info and info.get('cytvSplitDesktop') is True
            and info.get('visible') is True
            and ((info.get('cytvNativeOverlay') is True and not info.get('requiredPermissions')
                  and {'application.query', 'application.launcher'} <= set(info.get('requiredACG', [])))
                 or ('cytvNativeOverlay' not in info and
                     info.get('requiredPermissions') == ['org.webosbrew.homechooser.applications'])))


def companion_files(files, prefix=PREFIX, app_id=SCREENSAVER):
    """Project the fixed service-free companion from verified Root or Home DATA."""
    # Generic package admission temporarily changes PREFIX for other components;
    # that must not change the independently fixed companion parent allowlist.
    if prefix not in ('usr/palm/applications/com.cleanyourtv.root.preview/', 'usr/palm/applications/com.gathin.tvhome/'):
        raise ValueError('Foreign companion parent')
    if app_id == OVERLAY and (OVERLAY not in COMPANIONS or prefix != 'usr/palm/applications/click.cytv.root.home/'):
        raise ValueError('Overlay requires current Root Home')
    if app_id == RIBBON and prefix != 'usr/palm/applications/com.cleanyourtv.root.preview/':
        raise ValueError('Ribbon requires Root Home')
    if app_id == NO_ROOT_RIBBON and prefix != 'usr/palm/applications/com.gathin.tvhome/':
        raise ValueError('No-root Ribbon requires No-root Home')
    slug = 'ribbon' if app_id == NO_ROOT_RIBBON else COMPANIONS[app_id]
    recipe = files.get(prefix + slug + '-companion/manifest.json')
    if app_id == OVERLAY:
        split = ('split-card.js', 'split-routing.js', 'overlay-companion/manifest.json')
        if any(prefix + item in files for item in split):
            if (not all(prefix + item in files for item in split)
                    or prefix + 'ribbon-companion/manifest.json' in files
                    or prefix + 'root-window.js' in files):
                raise ValueError('Incomplete or conflicting Root Overlay recipe')
    if recipe is None:
        if app_id == NO_ROOT_RIBBON and any(prefix + name in files for name in ('no-root-entry.js', 'ribbon-card.js')):
            raise ValueError('Routed No-root Home is missing its Ribbon recipe')
        return None
    spec = json.loads(recipe)
    # Only the Developer Mode HD recipe omits the two UHD videos. Never
    # accept an incomplete original recipe or a reduced Root companion.
    if (not isinstance(spec, dict) or set(spec) != {'schema', 'version', 'files'}
            or type(spec['schema']) is not int or not isinstance(spec['files'], dict)):
        raise ValueError('Invalid Root screensaver recipe')
    expected = SCREENSAVER_FILES
    if spec['schema'] == 2:
        if (app_id != SCREENSAVER or prefix != 'usr/palm/applications/com.gathin.tvhome/'
                or not files.get(prefix + 'index.html', b'').startswith(b'<!DOCTYPE html><html data-cytv-video="1080p"')
                or spec['files'].get('index.html') != prefix + 'screensaver-companion/files/index.html'
                or not files.get(spec['files']['index.html'], b'').startswith(b'<!DOCTYPE html><html data-cytv-video="1080p"')):
            raise ValueError('Invalid No-root HD screensaver recipe')
        expected = expected - {'backgrounds/alpine-video.mp4', 'backgrounds/ribbon-video.mp4'}
    elif spec['schema'] != 1:
        raise ValueError('Unsupported companion recipe')
    if app_id == SCREENSAVER and set(spec['files']) != expected:
        raise ValueError('Invalid screensaver resource set')
    version = spec['version']
    import re
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}', version):
        raise ValueError('Invalid Root screensaver version')
    app_prefix = 'usr/palm/applications/' + app_id + '/'
    package_info = 'usr/palm/packages/' + app_id + '/packageinfo.json'
    resources = dict(spec['files'])
    if app_id in (RIBBON, NO_ROOT_RIBBON):
        if not {'index.html', 'appinfo.json', 'ribbon-popup.js', 'apps.js', 'config.js'} <= resources.keys():
            raise ValueError('Incomplete Ribbon companion')
    if app_id == OVERLAY:
        required = {'index.html', 'appinfo.json', 'apps.js', 'config.js', 'app-library.js',
                    'home-root-icon.png', 'home-root-largeIcon.png', 'split-overlay.css',
                    'split-overlay.js', 'compat-polyfills.js', 'compat-LICENSE.txt'}
        if set(resources) != required or any(resources[name] != prefix + name
                                             for name in ('apps.js', 'config.js', 'app-library.js')):
            raise ValueError('Invalid Root Overlay resource set')
    if app_id in (RIBBON, OVERLAY):
        # Desktop personalization may add icons after the generic recipe was built.
        for source in files:
            if source.startswith(prefix + 'icons/'):
                resources[source[len(prefix):]] = source
    result = {}
    for name, source in resources.items():
        path = PurePosixPath(name)
        if (not path.parts or path.is_absolute() or str(path) != name or '..' in path.parts
                or '\\' in name or '\x00' in name or not isinstance(source, str)
                or not source.startswith(prefix) or source not in files):
            raise ValueError('Invalid companion resource outside authenticated application')
        result[app_prefix + name] = files[source]
    info = json.loads(result[app_prefix + 'appinfo.json'])
    permissions = ['application.launcher', 'network.query'] if app_id in (RIBBON, NO_ROOT_RIBBON) else []
    window = 'popup'
    if app_id == OVERLAY:
        window = 'overlay'
        permissions = ['application.launcher']
        parent = json.loads(files[prefix + 'appinfo.json'])
        if (not isinstance(info, dict) or parent.get('id') != 'click.cytv.root.home'
                or not (parent.get('cytvProductGeneration') == 2 and 'cytvSplitDesktop' not in parent
                        and 'cytvNativeOverlay' not in parent and parent.get('visible') is False or desktop_card(parent))
                or parent.get('defaultWindowType') != 'card'
                or parent.get('version') != version or parent.get('transparent') is not False
                or parent.get('appCategory') != ['home'] or info.get('appCategory') != ['home']
                or parent.get('resolution') not in ('1280x720', '1920x1080')
                or info.get('resolution') != parent['resolution'] or info.get('requiredPermissions')
                or any(info.get(key) is not True for key in ('transparent', 'handlesRelaunch', 'keepAlive'))):
            raise ValueError('Overlay does not match Root CARD')
        if parent.get('cytvNativeOverlay') is True:
            service = json.loads(files.get(SERVICE + 'package.json', b'{}'))
            if (service.get('name') != APP + '.service' or service.get('version') != version
                    or service.get('nativeSplitOverlay') is not True
                    or prefix + 'chooser-catalog.js' in files):
                raise ValueError('Native Overlay service does not match Root CARD')
    if (not isinstance(info, dict) or info.get('id') != app_id
            or info.get('version') != version or info.get('type') != 'web'
            or info.get('main') != 'index.html' or info.get('defaultWindowType') != window
            or info.get('visible') is not False or info.get('requiredACG', []) != permissions or info.get('privilegedJail')):
        raise ValueError('Unexpected companion app identity')
    metadata = {'id': app_id, 'version': version, 'app': app_id, 'services': []}
    if app_id == NO_ROOT_RIBBON:
        parent = json.loads(files[prefix+'appinfo.json'])
        if (not resources.get('no-root-entry.js') or parent.get('version') != version
                or parent.get('resolution') not in ('1280x720', '1920x1080')
                or info.get('resolution') != parent['resolution']
                or any(info.get(key) is not True for key in ('transparent', 'handlesRelaunch', 'keepAlive'))):
            raise ValueError('No-root Ribbon does not match its Home package')
        result[package_info] = (json.dumps(metadata, indent=2) + '\n').encode()
    else:
        result[package_info] = json.dumps(metadata).encode()
    return version, result


def companion_archive(version, files, app_id=SCREENSAVER):
    """Package verified static bytes under the fixed ordinary app identity."""
    def tgz(content):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w', format=tarfile.USTAR_FORMAT) as stream:
            parents = {str(p) for name in content for p in PurePosixPath(name).parents
                       if len(p.parts) >= 4}
            for name in sorted(parents):
                member = tarfile.TarInfo(name)
                member.type, member.mode, member.mtime = tarfile.DIRTYPE, 0o755, 1704067200
                stream.addfile(member)
            for name, data in sorted(content.items()):
                member = tarfile.TarInfo(name)
                member.mode, member.mtime, member.size = 0o644, 1704067200, len(data)
                stream.addfile(member, io.BytesIO(data))
        packed = io.BytesIO()
        with gzip.GzipFile(filename='', fileobj=packed, mode='wb', compresslevel=1, mtime=0) as output:
            output.write(buffer.getvalue())
        return packed.getvalue()

    control = f'Package: {app_id}\nVersion: {version}\nArchitecture: all\nMaintainer: Clean Your TV\nDescription: Clean Your TV {COMPANION_NAMES[app_id].title()}\n'
    result = bytearray(b'!<arch>\n')
    for name, raw in (('debian-binary', b'2.0\n'), ('control.tar.gz', tgz({'control': control.encode()})),
                      ('data.tar.gz', tgz(files))):
        result.extend(f'{name + "/":<16}{0:<12}{0:<6}{0:<6}{"100644":<8}{len(raw):<10}`\n'.encode())
        result.extend(raw)
        if len(raw) % 2:
            result.extend(b'\n')
    return bytes(result)


def root_companion(raw, descriptor):
    return companion_files(_verified_package_files(raw, descriptor))


def root_companions(raw, descriptor, *, profile_files=None):
    files = _verified_package_files(raw, descriptor)
    # Fresh migration installs from the reviewed bundle before the installer
    # captures the same Home data in its personalized rollback baseline.
    for name, data in (profile_files or {}).items():
        if name not in ('apps.js', 'config.js') and not re.fullmatch(r'icons/[^/\\\x00]+\.(?:png|jpe?g|webp)', name, re.I):
            raise ValueError('Unexpected migrated Home resource')
        files[PREFIX + name] = data
    return {app_id: companion_files(files, app_id=app_id) for app_id in COMPANIONS}


def installed_companion(installed, selected, uid=0, app_id=SCREENSAVER):
    if selected is None:
        paths = (
            'usr/palm/applications/' + app_id,
            'usr/palm/packages/' + app_id,
            'usr/palm/services/' + app_id + '.service',
        )
        return not any(os.path.lexists(Path(installed) / name) for name in paths)
    try:
        verify_payload(installed, {name: hashlib.sha256(raw).hexdigest()
                                   for name, raw in selected[1].items()}, uid=uid)
    except FileNotFoundError:
        return False
    except ValueError as error:
        if str(error) == 'Package DATA digest mismatch' or str(error).startswith('Installed payload mismatch: '):
            return False
        raise
    return True


COMPANION_JOURNAL_PREFIXES = tuple(
    name + suffix for name in COMPANION_NAMES.values() for suffix in ('-update', '-rollback'))


def companion_journal_name(tx, rollback, app_id=SCREENSAVER):
    return COMPANION_NAMES[app_id] + ('-rollback-' if rollback else '-update-') + tx['id']


def validate_companion_journal(value, app_id=SCREENSAVER):
    from installation import terminal_install, terminal_removal

    if not isinstance(value, dict) or set(value) != {'identity', 'terminal'}:
        raise ValueError('invalid Screensaver journal')
    identity = value['identity']
    if (not isinstance(identity, dict) or set(identity) != {'action', 'version', 'sha256'}
            or identity['action'] not in ('install', 'remove')
            or not isinstance(identity['version'], str)
            or not re.fullmatch(r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}', identity['version'])
            or not isinstance(identity['sha256'], str)
            or not re.fullmatch('[a-f0-9]{64}', identity['sha256'])):
        raise ValueError('invalid Screensaver identity')
    terminal = terminal_install if identity['action'] == 'install' else terminal_removal
    if not terminal(value['terminal'], app_id):
        raise ValueError('unfinished Screensaver operation')


def companion_outcome_pending(store, tx):
    return any(
        value is not None and (not isinstance(value, dict) or value.get('terminal') is None)
        for app_id in (NO_ROOT_COMPANIONS if tx.get('edition') == 'no-root' else COMPANIONS)
        for value in (store.read(companion_journal_name(tx, rollback, app_id)) for rollback in (False, True))
    )


def sync_companion(installed, selected, prior, journal, work, *, app_id=SCREENSAVER, uid=0, install=None, remove=None):
    """Advance a fixed companion once under the caller's product/worker lock."""
    if selected is None and prior is None:
        return
    from observed_install import install as observed_install, remove as observed_remove
    from installation import terminal_install, terminal_removal
    from tempfile import TemporaryDirectory

    install = install or observed_install
    remove = remove or observed_remove
    action = 'install' if selected else 'remove'
    version = selected[0] if selected else prior[0]
    content = (selected or prior)[1]
    # Bind receipts to exact payload bytes, not just an app id or version.
    hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in content.items()}
    identity = {'action': action, 'version': version,
                'sha256': hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()}

    state = journal()
    if state is not None:
        if not isinstance(state, dict) or set(state) != {'identity', 'terminal'} or state['identity'] != identity:
            raise ValueError(f'{COMPANION_NAMES[app_id]} package operation changed')
        proof = state['terminal']
        predicate = terminal_install if selected else terminal_removal
        if not predicate(proof, app_id):
            raise ValueError(f'{COMPANION_NAMES[app_id]} package outcome unconfirmed; recovery required')
        if installed_companion(installed, selected, uid, app_id):
            return
        if not selected:
            package = Path(installed) / 'usr/palm/packages' / app_id
            if package.is_dir() and not any(path.is_symlink() for path in (package, *package.parents)):
                package.rmdir()
            if installed_companion(installed, selected, uid, app_id):
                return
        raise ValueError(f'{COMPANION_NAMES[app_id]} package readback did not match recorded result')

    if installed_companion(installed, selected, uid, app_id):
        return
    if not (installed_companion(installed, None, uid, app_id)
            or (prior is not None and installed_companion(installed, prior, uid, app_id))):
        edition = 'No-root' if app_id == NO_ROOT_RIBBON else 'Root'
        raise ValueError(f'Installed {COMPANION_NAMES[app_id]} does not match the verified {edition} baseline')
    if selected:
        with TemporaryDirectory(prefix='screensaver-', dir=work) as directory:
            path = Path(directory) / 'screensaver.ipk'
            with path.open('xb') as output:
                output.write(companion_archive(*selected, app_id=app_id))
                output.flush()
                os.fsync(output.fileno())
            proof = install(app_id, str(path), timeout=150,
                            on_ready=lambda: journal({'identity': identity, 'terminal': None}))
    else:
        journal({'identity': identity, 'terminal': None})
        proof = remove(app_id, timeout=150)
    predicate = terminal_install if selected else terminal_removal
    if not predicate(proof, app_id):
        raise ValueError(f'{COMPANION_NAMES[app_id]} package outcome unconfirmed; recovery required')
    journal({'identity': identity, 'terminal': proof})
    # Re-enter solely for terminal readback, never for another package request.
    sync_companion(installed, selected, prior, journal, work, app_id=app_id, uid=uid, install=install, remove=remove)


def sync_root_companions(installed, targets, previous, store, work, tx, rollback):
    # In either direction, wait for the incoming window's terminal receipt
    # and file readback before removing the previous launcher companion.
    for app_id, selected in sorted(targets.items(), key=lambda item: item[1] is None):
        name = companion_journal_name(tx, rollback, app_id)
        def journal(value=None):
            if value is None:
                return store.read(name)
            store.write(name, value)
        sync_companion(installed, selected, previous[app_id], journal, work,
                       uid=store.uid, app_id=app_id)


def safe_bytes(path, limit=32*1024*1024, uid=None, *, require_complete=False):
    path = Path(path)
    if any(p.is_symlink() for p in (path, *path.parents)): raise ValueError('Indirect file path')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > limit or (uid is not None and (st.st_uid != uid or st.st_mode & 0o022)):
            raise ValueError('Unsafe file')
        raw = f.read(limit+1)
        if len(raw) > limit: raise ValueError('File too large')
        if require_complete:
            final = os.fstat(f.fileno())
            if (not raw or len(raw) != st.st_size or final.st_size != st.st_size
                    or final.st_ctime_ns != st.st_ctime_ns):
                raise ValueError('Incomplete or changed file')
        return raw


def verify_payload(root, hashes, uid=0):
    for name, digest in hashes.items():
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or str(path) != name: raise ValueError('Unsafe payload name')
        from package_data import OWNERS, read_verified
        owner=path.parts[3] if len(path.parts)>=5 and path.parts[:2]==('usr','palm') else None
        if owner in OWNERS or owner in {o+'.service' for o in OWNERS}:
            raw=read_verified(Path(root)/name,sha256=digest,limit=32*1024*1024,uid=uid,installed=root)
        else:raw=safe_bytes(Path(root)/name)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Installed payload mismatch: '+name)
