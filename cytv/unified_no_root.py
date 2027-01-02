"""Desktop delivery and repair of the Homebrew components. The TV owns its pairing."""
import hashlib
import json

from . import graphics, no_root_observer, package, package_identity as ids, prompts, storage
from .errors import UserError
from .single_tile_maintenance import digests

# Distinct plan order keeps all historical observer programs byte-identical.
FILES = ['launcher.ipk', 'helper.ipk']
PAIR = (ids.HOME, ids.HELPER)
TRIPLE = (ids.HOME, ids.HOME_OVERLAY, ids.HELPER)
TRIPLE_FILES = ['launcher.ipk', 'overlay.ipk', 'helper.ipk']
SPLIT_NAMES = (*ids.GRAPHICS.values(), *ids.OVERLAY_GRAPHICS.values(), 'helper.ipk')
# Keep prior IDs outside the desktop build's current-ID substitutions.
_PREVIOUS_NAMES = {
    ids.ROOT_HOME: 'root', ids.ROOT_UPDATER: 'root_updater', ids.SYSTEM_UPDATER: 'system_updater',
    ids.ROOT_RIBBON: 'root_ribbon', ids.SCREENSAVER: 'screensaver', ids.HOME_RIBBON: 'ribbon',
    ids.HOME: 'home', ids.HELPER: 'helper',
}
HISTORICAL_NAMES = {
    **{old: _PREVIOUS_NAMES[current] for old, current in ids.CURRENT_COMPONENTS.items()},
    'com.cleanyourtv.updater': 'home_updater',
    'io.github.razdva122.cytvhome': 'legacy_home',
    'io.github.razdva122.cytvhelper': 'legacy_helper',
    'io.github.razdva122.cytvdesktopsetup': 'legacy_setup',
    'io.github.razdva122.cytvinstaller': 'legacy_installer',
}
HISTORICAL = tuple(HISTORICAL_NAMES)
CONFLICTS = (*PAIR, *ids.ROOT_CONFLICTS, *HISTORICAL, ids.NO_ROOT_SETUP)
CONFLICT = 'Check the existing Clean Your TV installation before continuing.'


def split_manifest(hashes):
    if set(hashes) != set(SPLIT_NAMES):
        raise ValueError('Incomplete unified package set')
    return dict(schema=2, files=hashes, graphics=ids.GRAPHICS, overlay_graphics=ids.OVERLAY_GRAPHICS,
                home=ids.HOME, overlay=ids.HOME_OVERLAY, helper=ids.HELPER,
                home_version=ids.HOME_VERSION, helper_version=ids.HELPER_VERSION)


def split_component(app, info):
    if (info.get('id') != app or 'cytvPairOTA' in info or 'cytvProductGeneration' in info
            or any(type(info.get(k)) is not int or info[k] != 1
                   for k in ('cytvSplitOverlay', 'cytvTripleOTA'))):
        return False
    if app == ids.HOME_OVERLAY:
        return ('cytvTwoPackage' not in info and info.get('visible') is False
                and info.get('defaultWindowType') == 'overlay' and info.get('transparent') is True)
    return (info.get('cytvTwoPackage') is True and info.get('visible', True) is True
            and (app == ids.HELPER or app == ids.HOME and info.get('defaultWindowType') == 'card'
                 and info.get('transparent') is False))


def verify_split_package(name, raw):
    """Same closure for producer, independent build check and installer."""
    by_name = {v: (ids.HOME, ids.HOME_SERVICE, k) for k, v in ids.GRAPHICS.items()}
    by_name.update({v: (ids.HOME_OVERLAY, None, k) for k, v in ids.OVERLAY_GRAPHICS.items()})
    by_name['helper.ipk'] = ids.HELPER, ids.HELPER_SERVICE, None
    app, service, resolution = by_name[name]
    version = ids.HELPER_VERSION if app == ids.HELPER else ids.HOME_VERSION
    base = 'usr/palm/applications/' + app + '/'
    meta_name = 'usr/palm/packages/' + app + '/packageinfo.json'
    files = package.data_files(raw)
    info = json.loads(files[base + 'appinfo.json'])
    meta = json.loads(files[meta_name])
    prefixes = [base]
    if service:
        folder = 'usr/palm/services/' + service + '/'
        prefixes.append(folder)
        registration = json.loads(files[folder + 'services.json'])
        node = json.loads(files[folder + 'package.json'])
        if (registration.get('id') != service or node.get('name') != service
                or node.get('version') != version or folder + node['main'] not in files):
            raise ValueError('Invalid unified service')
    if (not split_component(app, info) or info.get('version') != version
            or meta != dict(id=app, app=app, version=version, services=[service] if service else [])
            or resolution and (info.get('resolution') != resolution
                or files.get(base + 'apps.js') != b'window.TV_APPS = {apps:[],inputs:[]};\n'
                or base + ('split-card.js' if service else 'split-overlay.js') not in files)
            or any((path != meta_name and not path.startswith(tuple(prefixes)))
                   or '/state/' in path and (data or not path.endswith('/.keep'))
                   for path, data in files.items())):
        raise ValueError('Unexpected unified package contents')
    return app, version


def split_packages(read, resolution, manifest):
    if manifest != split_manifest(manifest['files']):
        raise ValueError('Invalid unified manifest')
    bundles, versions, expected = {}, {}, {}
    for name, source in zip(TRIPLE_FILES, (ids.GRAPHICS[resolution], ids.OVERLAY_GRAPHICS[resolution], 'helper.ipk')):
        raw = read(source)
        if hashlib.sha256(raw).hexdigest() != manifest['files'][source]:
            raise ValueError('Embedded payload integrity mismatch')
        app, version = verify_split_package(source, raw)
        bundles[name] = raw
        versions[app] = version
        expected.update({path: sha for path, sha in digests(raw).items() if '/state/' not in path})
    return bundles, versions, expected


def packages(installer, resolution):
    root = installer.payload / 'unified-no-root'
    def read(name):
        data = package._payload_file(root, name).read_bytes()
        if hashlib.sha256(data).hexdigest() != installer.manifest['files']['unified-no-root/'+name]:
            raise ValueError('Embedded payload integrity mismatch')
        return data

    if root.is_symlink() or installer.manifest.get('unified_no_root') is not True:
        raise ValueError('Embedded payload integrity mismatch')
    manifest = json.loads(read('manifest.json'))
    if type(manifest.get('schema')) is not int:
        raise ValueError('Invalid unified manifest')
    if manifest['schema'] == 2:
        return split_packages(read, resolution, manifest)
    versions = {ids.HOME: ids.HOME_VERSION, ids.HELPER: ids.HELPER_VERSION}
    if (manifest.get('schema') != 1 or manifest.get('graphics') != ids.GRAPHICS or
            (manifest.get('home'), manifest.get('helper')) != PAIR or
            (manifest.get('home_version'), manifest.get('helper_version')) != tuple(versions.values())):
        raise ValueError('Embedded payload integrity mismatch')
    bundles, expected = {}, {}
    for name, app, service in zip(FILES, PAIR, (ids.HOME_SERVICE, ids.HELPER_SERVICE)):
        source = ids.GRAPHICS[resolution] if app == ids.HOME else name
        raw = read(source)
        files = package.data_files(raw)
        info = json.loads(files['usr/palm/applications/'+app+'/appinfo.json'])
        meta = json.loads(files['usr/palm/packages/'+app+'/packageinfo.json'])
        if (hashlib.sha256(raw).hexdigest() != manifest['files'][source] or
                any(item['id'] != app or item['version'] != versions[app] for item in (info, meta)) or
                info.get('cytvTwoPackage') is not True or meta['services'] != [service] or
                app == ids.HOME and info['resolution'] != resolution):
            raise ValueError('Embedded payload integrity mismatch')
        bundles[name] = raw
        expected.update({path: sha for path, sha in digests(raw).items() if '/state/' not in path})
    return bundles, versions, expected


def require_current_owner(installer, command):
    # Existing operations and removal receipts belong to the earlier build.
    # This applies only to the separate, freshly bound Desktop executable.
    if command in ('doctor', 'status', 'home-diagnostics'):
        return
    if command in ('migrate-root-startup', 'replace-system-updater'):
        raise UserError('Use the installer for the installed Clean Your TV version.')
    from .diagnostic_context import version
    apps = installer.installed_apps()
    previous = {HISTORICAL_NAMES[app['id']]: version(app.get('version')) or 'unknown'
                for app in apps if app['id'] in HISTORICAL_NAMES}
    if previous:
        installer.tv_info['previous_components'] = previous
        if command == 'enable-system-updates' and installer.profile.get('edition') == 'no-root':
            from .previous_no_root import admit
            if admit(installer, apps):
                return True
        if installer.profile.get('edition') == 'root' and not installer.profile.get('root_variant'):
            from .previous_root import own_set
            ready = own_set(apps)
            if ready or own_set(apps, setup=True):
                if command == ('update-root' if ready else 'enable-system-updates'):
                    return True
                from .i18n import translate as tr
                action = 'Update Root from this computer' if ready else 'Enable updates for all TV components (root required)'
                if command in ('install', 'recover', 'update-root', 'enable-system-updates'):
                    hint = tr('To update this earlier Root installation without reinstalling, use the saved Root connection.')
                    raise UserError(hint + '\n' + ' → '.join(map(tr, ('Maintenance', 'Advanced', action))),
                                    reason_code='previous-generation-conflict')
        raise UserError('The TV has components from an earlier generation of Clean Your TV. This installer cannot safely change them yet. Save the diagnostic report before retrying.',
                        reason_code='previous-generation-conflict')


def check_desktop_root_slots(installer):
    """Check vacancies before preflight selects a working Python for driver inspection."""
    if (installer.profile['edition'] != 'root' or installer.store.pending(installer.profile)
            or installer.manifest.get('canonical_root') is not True or installer.profile.get('root_variant')
            or any(app['id'] in CONFLICTS for app in installer.installed_apps())):
        raise UserError(CONFLICT, reason_code='existing-installation')
    for app in CONFLICTS:
        installer.verify_absent(app)
    from .root_runtime import require_idle
    require_idle(installer.store, installer.profile)
    installer._check_root_routing()
    return desktop_root_retained(installer)


def desktop_root_retained(installer):
    from .root_runtime import FRESH_PROBE
    state = installer.remote.run(FRESH_PROBE, timeout=10).strip()
    if state not in ('CYTV_FRESH_ROOT', 'CYTV_RETAINED_ROOT'):
        raise UserError(CONFLICT, reason_code='clean-handoff-refused')
    retained = state == 'CYTV_RETAINED_ROOT'
    if getattr(installer, '_desktop_root_observed', retained) is not retained:
        raise UserError(CONFLICT, reason_code='clean-handoff-refused')
    installer._desktop_root_observed = retained
    return retained


def require_fresh_desktop_root(installer):
    # The actual submission repeats verify_clean under the ownership lock.
    # Never switch between fresh and retained delivery after preflight.
    retained = check_desktop_root_slots(installer)
    if (getattr(installer, '_desktop_root_admitted', None) != (retained, installer.tv_info.get('home_backend'))
            or (retained and installer.tv_info.get('home_backend') == 'c1-native-gate'
                and getattr(installer, '_native_clean_install', False) is not True)):
        raise UserError(CONFLICT, reason_code='clean-handoff-refused')


def require_pair_updates(installer):
    from .single_tile_setup import app_metadata
    if installer.profile.get('connection') != 'root-ssh':
        raise UserError('On-TV system updates require root SSH access and Node.js 8+. Unrooted TVs use the computer installer.')
    installed = {app['id'] for app in installer.installed_apps()}
    if not installed.issuperset(PAIR) or installed.intersection((*HISTORICAL, *ids.ROOT_CONFLICTS)) - {ids.HOME_OVERLAY}:
        raise UserError(CONFLICT, reason_code='existing-installation')
    if ids.HOME_OVERLAY in installed:
        infos = {}
        for app in TRIPLE:
            info = app_metadata(installer, app)
            if not split_component(app, info) or not info.get('version'):
                raise UserError(CONFLICT, reason_code='existing-installation')
            infos[app] = info
        home, overlay = infos[ids.HOME], infos[ids.HOME_OVERLAY]
        if (home.get('resolution') not in ids.GRAPHICS or home['resolution'] != overlay.get('resolution')
                or home['version'] != overlay['version']):
            raise UserError(CONFLICT, reason_code='existing-installation')
        return
    for app in PAIR:
        info = app_metadata(installer, app)
        if (info.get('id') != app or info.get('cytvTwoPackage') is not True
                or type(info.get('cytvPairOTA')) is not int or info['cytvPairOTA'] != 1
                or any(k in info for k in ('cytvProductGeneration', 'cytvSplitOverlay', 'cytvTripleOTA'))
                or info.get('visible', True) is not True):
            raise UserError('Use the installer for the installed Clean Your TV version.')


def require_managed_updates(installer):
    # A unified installer can still service an older, managed installation.
    # Gate on actual installed IDs before uploading or provisioning anything.
    if any(app['id'] in TRIPLE for app in installer.installed_apps()):
        raise UserError('Use the installer for the installed Clean Your TV version.')


def _verified_empty_pair(installer, *, pending=None, app=None):
    """Only the current developer profile's completed removal can admit empty slots."""
    from . import no_root_cleanup as cleanup
    if installer.profile.get('connection') is not None or cleanup.APPS[:2] != (ids.HELPER, ids.HOME):
        return False
    if pending is not None:
        if (app not in PAIR or pending.get('maintenance') != TRIPLE_FILES
                or pending.get('action') != 'install' or not pending.get('diagnostic_id')
                or installer.store.pending(installer.profile) != pending):
            return False
    receipt = installer.store.completed_removal(installer.profile, install_id=pending['diagnostic_id'] if pending else None)
    if not receipt or 'hd_slots' in receipt or not isinstance(receipt.get('removals'), dict):
        return False
    result = receipt['result']
    flags = cleanup.RETAINED_DIR_FLAGS
    if not any(result.get(key) is True for key in flags):
        return False
    return cleanup.verify_retained_pair(installer, (app,) if pending else PAIR, receipt['removals'], result,
                                        pending=pending, removal=receipt['removal_operation'])


def verify_install_slot(installer, pending, app):
    if any(row['id'] == app for row in installer.installed_apps()):
        raise UserError(CONFLICT, reason_code='existing-installation')
    if not _verified_empty_pair(installer, pending=pending, app=app):
        installer.verify_absent(app)


def require_clean(installer):
    """Allow only an empty installation or an exact missing-panel repair."""
    if installer.profile['edition'] != 'no-root' or installer.store.pending(installer.profile):
        raise UserError(CONFLICT, reason_code='existing-installation')
    apps = installer.installed_apps()
    present = [a['id'] for a in apps if a['id'] in CONFLICTS]
    repair = sorted(present) == sorted(PAIR)
    if present and not repair:
        from .diagnostic_context import install_conflicts
        conflicts = install_conflicts(apps)
        if conflicts:
            installer.tv_info['conflicting_components'] = conflicts
        raise UserError('The TV already has Clean Your TV components. Run Check TV status with the saved connection before installing again.',
                        reason_code='existing-installation')
    for app in CONFLICTS:
        if app not in PAIR:
            installer.verify_absent(app)
    if not repair and not _verified_empty_pair(installer):
        for app in PAIR:
            installer.verify_absent(app)
    installer._check_root_routing()
    handoff = installer._read_root_handoff(fresh_only=False) if installer.profile.get('connection') == 'root-ssh' else None
    return repair, handoff


def verify_repair_source(installer, expected):
    """Match immutable files. Never read or replace the profile, key or Stop state."""
    from .single_tile_setup import app_metadata
    for app in PAIR:
        if not split_component(app, app_metadata(installer, app)):
            raise UserError(CONFLICT, reason_code='existing-installation')
        no_root_observer.files_match(installer, {path: digest for path, digest in expected.items()
            if any('/' + component + '/' in path for component in (app, app + '.renewal', app + '.service'))})


def selected_packages(installer):
    """Select the same verified packages for read-only estimates and fresh installs."""
    resolution = graphics.probe(installer.remote, installer.tv_info)
    if not resolution:
        raise UserError('TV graphics capability could not be verified. Installation has not started.',
                        reason_code='graphics-unverified')
    resolution = graphics.compositor_resolution(resolution, installer.profile, installer.remote, installer.tv_info)
    installer.tv_info['graphics_resolution'] = resolution
    try:
        return packages(installer, resolution)
    except (OSError, KeyError, TypeError, ValueError):
        raise UserError('Use a complete installer build.', reason_code='invalid-pair-payload') from None


def install(installer, ask, write, yes):
    # Select a repair only when both current owners exist and the panel
    # is absent. A legacy pair must use supervised migration, never overwrite.
    repair, initial = require_clean(installer)
    installer.preflight(install=True, defer_helper=True)
    bundles, versions, expected = selected_packages(installer)
    if repair:
        if tuple(versions) != TRIPLE:
            raise UserError(CONFLICT, reason_code='existing-installation')
        verify_repair_source(installer, expected)
        bundles = {'overlay.ipk': bundles['overlay.ipk']}
        versions = {ids.HOME_OVERLAY: versions[ids.HOME_OVERLAY]}
    write.heading('Versions on the TV → versions in this installer')
    for app, version in versions.items():
        write(app + ' ' + version)
    if not repair:
        write('Pairing is a separate step: when the TV asks, approve CYTV with your remote.')
    if not yes and not prompts.confirm('Install these versions?', ask, write, default=True):
        return False
    root = installer.profile.get('connection') == 'root-ssh'
    ramfs = storage.install(installer.remote, bundles, installer.progress, no_root_root_ssh=root)
    if (repair, initial) != require_clean(installer) or initial != getattr(installer, '_root_handoff', None):
        raise UserError('The Clean Your TV installation changed.', reason_code='pending-operation')
    if repair:
        verify_repair_source(installer, expected)
    installer.outcome.begin()
    pending = no_root_observer.begin(installer, 'install', bundles, versions, expected, {},
                                      maintenance=list(bundles), ramfs=ramfs)
    result = installer.continue_no_root(pending)
    if result.get('maintained') != 'no-root' or installer.store.pending(installer.profile):
        raise UserError('The TV package result could not be verified.', reason_code='pending-operation')
    if repair:
        installer.tv_info['overlay_repaired'] = True
    return True
