"""Fresh desktop delivery of the Homebrew pair. The TV owns its pairing."""
import hashlib
import json

from . import graphics, no_root_observer, package, package_identity as ids, prompts, storage
from .errors import UserError
from .operations import HOME, HELPER, SYSTEM_UPDATER_APP, UPDATER_APP
from .single_tile_maintenance import digests

# Distinct plan order keeps all historical observer programs byte-identical.
FILES = ['launcher.ipk', 'helper.ipk']
PAIR = (ids.HOME, ids.HELPER)
CONFLICTS = (*PAIR, HOME, HELPER, 'io.github.razdva122.cytvhome',
             'io.github.razdva122.cytvhelper', 'io.github.razdva122.cytvdesktopsetup',
             package.TILE_APP, package.ROOT_APP, package.RIBBON_APP, package.SCREENSAVER_APP,
             'com.cleanyourtv.updater', SYSTEM_UPDATER_APP, UPDATER_APP)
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


def require_clean(installer):
    if (installer.profile['edition'] != 'no-root' or installer.store.pending(installer.profile)
            or any(a['id'] in CONFLICTS for a in installer.installed_apps())):
        raise UserError(CONFLICT, reason_code='existing-installation')
    for app in CONFLICTS:
        installer.verify_absent(app)
    installer._check_root_routing()
    if installer.profile.get('connection') == 'root-ssh':
        return installer._read_root_handoff(fresh_only=False)


def install(installer, ask, write, yes):
    initial = require_clean(installer)
    installer.preflight(install=True, defer_helper=True)
    resolution = graphics.probe(installer.remote, installer.tv_info)
    if not resolution:
        raise UserError('TV graphics capability could not be verified. Installation has not started.')
    resolution = graphics.popup_resolution(resolution, installer.profile, installer.remote, installer.tv_info)
    installer.tv_info['graphics_resolution'] = resolution
    try:
        bundles, versions, expected = packages(installer, resolution)
    except (OSError, KeyError, TypeError, ValueError):
        raise UserError('Use a complete installer build.') from None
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
