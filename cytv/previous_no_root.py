"""One-time System preparation for an existing managed desktop No-root trio."""
import hashlib
import re

from . import package_identity as ids
from .errors import UserError
from .previous_root import OLD, original_bundle

HOME = OLD[ids.HOME]
REQUIRED = {HOME, OLD[ids.HELPER], 'com.cleanyourtv.updater'}
OPTIONAL = {OLD[ids.HOME_RIBBON], OLD[ids.SCREENSAVER]}


def admit(installer, apps):
    """Select an original family only. The installed transport needs its own proof."""
    from .unified_no_root import CONFLICTS
    profile = installer.profile
    if (profile.get('edition') != 'no-root' or profile.get('connection') != 'root-ssh'
            or installer.manifest.get('canonical_root') is not True
            or installer.manifest.get('unified_no_root') is not True
            or installer.manifest.get('single_tile') or installer.homebrew_entry):
        return False
    components = [row for row in apps if row['id'] in CONFLICTS or row['id'].startswith(
        ('click.cytv.', 'io.github.razdva122.cytv', 'com.cleanyourtv.', 'com.gathin.tvhome.', 'com.local.nativehome.'))]
    names = {row['id'] for row in components}
    return (len(names) == len(components) and REQUIRED <= names <= REQUIRED | OPTIONAL
            and all(isinstance(row.get('version'), str)
                    and re.fullmatch(r'[0-9]{1,4}(?:\.[0-9]{1,4}){2}', row['version']) for row in components))


def verify(installer):
    from .no_root_cleanup import _exact_developer_app
    from .operations import require_removal_idle
    from .root_pc_update import _supervisor_present
    from .root_runtime import require_idle
    from .single_tile_setup import read_app_file
    from .unified_no_root import CONFLICT

    def require(condition):
        if not condition:
            raise UserError(CONFLICT, reason_code='previous-generation-conflict')

    profile, store = installer.profile, installer.store
    apps = installer.installed_apps()
    require(admit(installer, apps) and not store.pending(profile))
    known = store.device_path(profile) / 'known_hosts'
    require(not known.is_symlink() and known.is_file() and 0 < known.stat().st_size <= 1024 * 1024)
    pin = hashlib.sha256(known.read_bytes()).hexdigest()
    require(store.connection_profile(profile, expected_pin=pin, create=False) == (profile, True))
    require_idle(store, profile)
    require_removal_idle(installer.remote, profile, None)
    installer._check_root_routing()
    installer._read_root_handoff(fresh_only=True)
    require(not _supervisor_present(installer))
    for app in sorted(REQUIRED):
        require(_exact_developer_app(installer, app))
    require(read_app_file(installer, HOME, 'apps.js') == 'root-ssh')
    bundle = original_bundle(installer)
    current = installer.installed_apps()
    require(admit(installer, current) and not store.pending(profile))
    for row in apps:
        if row['id'] in REQUIRED | OPTIONAL:
            require(any(a['id'] == row['id'] and a['version'] == row['version'] for a in current))
    require(store.connection_profile(profile, expected_pin=pin, create=False) == (profile, True))
    return bundle
