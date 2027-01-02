"""Update an original desktop Root installation in its own signed channel."""
import hashlib
import json
import re

from . import package_identity as ids, state
from .errors import UserError

OLD = {current: old for old, current in ids.CURRENT_COMPONENTS.items()}
HOME = OLD[ids.ROOT_HOME]
UPDATER = OLD[ids.ROOT_UPDATER]
REQUIRED = {HOME, UPDATER, OLD[ids.SYSTEM_UPDATER]}
OPTIONAL = {OLD[ids.ROOT_RIBBON], OLD[ids.SCREENSAVER]}
CANCEL = 'Cancel the unstarted removal request and keep your settings for this update?'
BLOCKED = 'Previous operation is unresolved. Run cytv status; retain recovery state before retrying.'


def own_set(apps, *, setup=False):
    from .unified_no_root import CONFLICTS
    selected = [row['id'] for row in apps if row['id'] in CONFLICTS or
                row['id'].startswith(('com.cleanyourtv.', 'click.cytv.', 'io.github.razdva122.cytv'))]
    if any('version' in row and (not isinstance(row['version'], str)
            or not re.fullmatch(r'[0-9]{1,5}(?:\.[0-9]{1,5}){1,2}', row['version']))
            for row in apps if row['id'] in REQUIRED):
        return False
    required = REQUIRED - {OLD[ids.SYSTEM_UPDATER]} if setup else REQUIRED
    return len(set(selected)) == len(selected) and required <= set(selected) <= required | OPTIONAL


def unstarted(value):
    if not isinstance(value, dict):
        return False
    operation = value.get('removal_operation')
    diagnostic = value.get('diagnostic_id')
    if not all(type(item) is str and re.fullmatch('[a-f0-9]{32}', item)
               for item in (operation, diagnostic)):
        return False
    expected = dict(action='uninstall', full_project=True, recovery_protocol='clean-removal-v1',
                    removal_operation=operation, product_operation=operation, diagnostic_id=diagnostic,
                    stage='requested', removal_reason='removal-requested')
    if 'connection_pending' in value:
        expected['connection_pending'] = False
    return (value == expected and value.get('full_project') is True
            and value.get('connection_pending', False) is False)


def verify(installer, pending, *, setup=False):
    from .operations import require_removal_idle
    from .root_runtime import require_idle
    profile, store = installer.profile, installer.store
    if (profile.get('edition') != 'root' or profile.get('root_variant')
            or store.saved_profile(profile) != profile or store.pending(profile) != pending
            or pending is not None and not unstarted(pending)
            or not own_set(installer.installed_apps(), setup=setup)):
        raise UserError(BLOCKED, reason_code='pending-operation')
    require_idle(store, profile, replacing=pending)
    require_removal_idle(installer.remote, profile, None)
    if store.pending(profile) != pending:
        raise UserError(BLOCKED, reason_code='pending-operation')


def retire_request(installer, pending, *, setup=False):
    """Preserve the exact request. No removal or completion receipt is synthesized."""
    verify(installer, pending, setup=setup)
    directory = installer.store.device_path(installer.profile)
    source = directory / 'operation.json'
    target = directory / ('cancelled-request-' + pending['removal_operation'] + '.json')
    if target.exists() or target.is_symlink() or source.is_symlink():
        raise UserError(BLOCKED, reason_code='pending-operation')
    source.rename(target)
    state.sync_directory(directory)


def original_bundle(installer):
    from . import package
    folder = 'original-updater/'

    def read(name):
        key = folder + package.safe_name(name)
        raw = package._payload_file(installer.payload, key).read_bytes()
        if hashlib.sha256(raw).hexdigest() != installer.manifest['files'][key]:
            raise ValueError('Incorrect supervisor bundle')
        return raw
    try:
        bundle = json.loads(read('bundle.json'))
        if (type(bundle) is not dict or bundle.get('schema') != 1 or bundle.get('supervisor') != 1
                or not isinstance(bundle.get('files'), dict)
                or not {'setup-system-updater.py', 'system-updater.ipk', 'system_updater/bootstrap.py'}
                <= bundle['files'].keys() or (installer.payload / 'original-updater').is_symlink()):
            raise ValueError('Missing supervisor bundle')
        for name, digest in bundle['files'].items():
            if hashlib.sha256(read(name)).hexdigest() != digest:
                raise ValueError('Supervisor bundle differs from the installer')
        raw = read('system-updater.ipk')
        app = OLD[ids.SYSTEM_UPDATER]
        info = json.loads(package.data_files(raw)['usr/palm/applications/' + app + '/appinfo.json'])
        if (info['id'] != app or bundle.get('product_schema', 1) != 1
                or 'system_updater/product-generation.json' in bundle['files']):
            raise ValueError('Wrong supervisor generation')
    except (OSError, KeyError, TypeError, ValueError):
        raise UserError('System updater bundle integrity could not be verified. Use a complete installer build.') from None
    return installer.payload / 'original-updater'


def setup(installer, cancel_request):
    from .root_pc_update import _supervisor_present
    pending = installer.store.pending(installer.profile)
    verify(installer, pending, setup=True)
    if installer.native_root_present():
        raise UserError('Signed Root updates are unavailable on this TV. Keep the saved connection for recovery.')
    if _supervisor_present(installer):
        raise UserError(BLOCKED, reason_code='pending-operation')
    bundle = original_bundle(installer)
    if pending is not None:
        if not cancel_request():
            return None
        retire_request(installer, pending, setup=True)
    installer._system_bundle = bundle
    try:
        return installer.enable_system_updates()
    finally:
        del installer._system_bundle
