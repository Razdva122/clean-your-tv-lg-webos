"""Fresh desktop delivery of the Homebrew pair. The TV owns its pairing."""
import hashlib
import json

from . import graphics, no_root_observer, package, package_identity as ids, prompts, storage
from .errors import UserError
from .single_tile_maintenance import digests

# Distinct plan order keeps all historical observer programs byte-identical.
FILES = ['launcher.ipk', 'helper.ipk']
PAIR = (ids.HOME, ids.HELPER)
HISTORICAL = (*ids.CURRENT_COMPONENTS, 'com.cleanyourtv.updater',
              'io.github.razdva122.cytvhome', 'io.github.razdva122.cytvhelper',
              'io.github.razdva122.cytvdesktopsetup', 'io.github.razdva122.cytvinstaller')
CONFLICTS = (*PAIR, *ids.ROOT_CONFLICTS, *HISTORICAL, ids.NO_ROOT_SETUP)
CONFLICT = 'Check the existing Clean Your TV installation before continuing.'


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
    if (command in ('migrate-root-startup', 'replace-system-updater')
            or any(app['id'] in HISTORICAL for app in installer.installed_apps())):
        raise UserError('Use the installer for the installed Clean Your TV version.')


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
    if not installed.issuperset(PAIR) or installed.intersection((*HISTORICAL, *ids.ROOT_CONFLICTS)):
        raise UserError(CONFLICT, reason_code='existing-installation')
    for app in PAIR:
        info = app_metadata(installer, app)
        if (info.get('id') != app or info.get('cytvTwoPackage') is not True
                or type(info.get('cytvPairOTA')) is not int or info['cytvPairOTA'] != 1
                or 'cytvProductGeneration' in info or info.get('visible', True) is not True):
            raise UserError('Use the installer for the installed Clean Your TV version.')


def require_managed_updates(installer):
    # A unified installer can still service an older, managed installation.
    # Gate on actual installed IDs before uploading or provisioning anything.
    if any(app['id'] in PAIR for app in installer.installed_apps()):
        raise UserError('Use the installer for the installed Clean Your TV version.')


def _verified_empty_pair(installer):
    """Only the current developer profile's completed removal can admit empty slots."""
    from . import no_root_cleanup as cleanup
    if installer.profile.get('connection') is not None or cleanup.APPS[:2] != (ids.HELPER, ids.HOME):
        return False
    receipt = installer.store.completed_removal(installer.profile)
    if not receipt or 'hd_slots' in receipt or not isinstance(receipt.get('removals'), dict):
        return False
    result = receipt['result']
    flags = cleanup.RETAINED_DIR_FLAGS
    if not any(result.get(key) is True for key in flags):
        return False
    return cleanup.verify_retained_pair(installer, PAIR, receipt['removals'], result)


def require_clean(installer):
    if installer.profile['edition'] != 'no-root' or installer.store.pending(installer.profile):
        raise UserError(CONFLICT, reason_code='existing-installation')
    if any(a['id'] in CONFLICTS for a in installer.installed_apps()):
        raise UserError('The TV already has Clean Your TV components. Run Check TV status with the saved connection before installing again.',
                        reason_code='existing-installation')
    for app in CONFLICTS:
        if app not in PAIR:
            installer.verify_absent(app)
    if not _verified_empty_pair(installer):
        for app in PAIR:
            installer.verify_absent(app)
    installer._check_root_routing()
    if installer.profile.get('connection') == 'root-ssh':
        return installer._read_root_handoff(fresh_only=False)


def selected_packages(installer):
    """Select the same verified pair for read-only estimates and fresh installs."""
    resolution = graphics.probe(installer.remote, installer.tv_info)
    if not resolution:
        raise UserError('TV graphics capability could not be verified. Installation has not started.',
                        reason_code='graphics-unverified')
    resolution = graphics.popup_resolution(resolution, installer.profile, installer.remote, installer.tv_info)
    installer.tv_info['graphics_resolution'] = resolution
    try:
        return packages(installer, resolution)
    except (OSError, KeyError, TypeError, ValueError):
        raise UserError('Use a complete installer build.', reason_code='invalid-pair-payload') from None


def install(installer, ask, write, yes):
    initial = require_clean(installer)
    installer.preflight(install=True, defer_helper=True)
    bundles, versions, expected = selected_packages(installer)
    write.heading('Versions on the TV → versions in this installer')
    for app, version in versions.items():
        write(app + ' ' + version)
    write('Pairing is a separate step: when the TV asks, approve CYTV with your remote.')
    if not yes and not prompts.confirm('Install these versions?', ask, write, default=True):
        return False
    root = installer.profile.get('connection') == 'root-ssh'
    ramfs = storage.install(installer.remote, bundles, installer.progress, no_root_root_ssh=root)
    if initial != require_clean(installer) or initial != getattr(installer, '_root_handoff', None):
        raise UserError('The Clean Your TV installation changed.', reason_code='pending-operation')
    installer.outcome.begin()
    pending = no_root_observer.begin(installer, 'install', bundles, versions, expected, {},
                                      maintenance=FILES, ramfs=ramfs)
    result = installer.continue_no_root(pending)
    if result.get('maintained') != 'no-root' or installer.store.pending(installer.profile):
        raise UserError('The TV package result could not be verified.', reason_code='pending-operation')
    return True
