"""Original-ID removal support in the fresh installer. Never select for install."""
import hashlib
import json

from . import package, prompts, state
from .errors import UserError
from .root_policy import LEGACY_VARIANT

OLD_ROOT = 'com.cleanyourtv.root.preview'
PREFIX = 'beta-removal/'


def available(manifest):
    return (manifest.get('canonical_root') is True and type(manifest.get('beta_removal')) is int
            and manifest['beta_removal'] == 1)


def verify(read, manifest, version=None):
    """Bind the two original-ID bundles to the enclosing installer inventory."""
    def member(name):
        raw = read(PREFIX + name)
        if hashlib.sha256(raw).hexdigest() != files.get(name):
            raise ValueError('Invalid recovery member')
        return raw

    files = {name[len(PREFIX):]: digest for name, digest in manifest['files'].items()
             if name.startswith(PREFIX)}
    if not available(manifest):
        raise ValueError('Missing recovery inventory')
    if any(not name.startswith(('root-c1/', 'root-updater/')) for name in files):
        raise ValueError('Unexpected recovery component')
    for folder, required in (
            ('root-c1/', {'release.json', 'runtime/c1-keyfilter-guard', 'runtime/embedded_home.py'}),
            ('root-updater/', {'install_driver.py', 'install_device.py', 'cleanup_tail.js', 'provision.py'})):
        bundle = json.loads(member(folder + 'bundle.json'))
        inventory = {name[len(folder):]: digest for name, digest in files.items()
                     if name.startswith(folder) and name != folder + 'bundle.json'}
        if version is not None:
            required.add(bundle.get('package') if folder == 'root-c1/' else 'root-updater.ipk')
        if bundle['files'] != inventory or not required <= inventory.keys():
            raise ValueError('Invalid recovery bundle')
    release = json.loads(member('root-c1/release.json'))
    if (release.get('application_id') != OLD_ROOT or release.get('runtime_variant') != LEGACY_VARIANT
            or release.get('home_backend') != 'c1-native-gate' or release.get('experimental') is not True
            or version is not None and release.get('version') != version
            or b'LEGACY_NODE_BETA = True' not in member('root-updater/provision.py').splitlines()):
        raise ValueError('Invalid recovery identity')
    if version is not None:
        for folder, ipk, app in (('root-c1/', OLD_ROOT + '_' + version + '_all.ipk', OLD_ROOT),
                                 ('root-updater/', 'root-updater.ipk', 'com.cleanyourtv.root.updater')):
            contents = package.data_files(member(folder + ipk))
            info = json.loads(contents['usr/palm/applications/' + app + '/appinfo.json'])
            if info['id'] != app or (app == OLD_ROOT and info['version'] != version):
                raise ValueError('Unexpected recovery IPK')
    return files


def check(payload, manifest):
    return verify(lambda name: package._payload_file(payload, name).read_bytes(), manifest)


def continuation(review, selected):
    from .recovery import confirmed_uninstall
    if (not review or selected.get('connection') != 'root-ssh'
            or review.profile.get('root_variant') != LEGACY_VARIANT
            or selected['port'] != review.profile['port']):
        return False
    pending = json.loads(review.evidence['operation.json'])
    return pending.get('beta_switch') is True and confirmed_uninstall(pending) is not None


def prepare(remote, store, profile, payload, manifest, write, ask, command, interactive):
    """Return a removal adapter only for the matching legacy connection and journal."""
    from . import diagnostic_context, root_passive, unified_no_root
    from .operations import Installer
    from .recovery import confirmed_uninstall

    if not available(manifest):
        return None
    switching = (command == 'install' and profile.get('connection') == 'root-ssh'
                 and not store.pending(profile))
    explicit = profile.get('root_variant') == LEGACY_VARIANT and command in ('uninstall', 'recover')
    if not (switching or explicit):
        return None
    original = store.saved_profile(state.target(profile['host'], 'root', profile['port']))
    if not original or original.get('root_variant') != LEGACY_VARIANT:
        return None
    pending = store.pending(original)
    if pending and not confirmed_uninstall(pending):
        return None
    info = {}
    diagnostic_context.collect_node_version(remote, info)
    if info.get('node_version') != '0.12.2':
        return None
    if not pending:
        observed = root_passive.collect_beta(remote, original_ids=True)
        if (observed.get('deployment_stage') != 'install-submitting'
                or observed.get('deploy_lease') != 'open'):
            return None

    def validate():
        pin = store.device_path(profile) / 'known_hosts'
        if pin.is_symlink() or not pin.is_file():
            raise UserError(unified_no_root.CONFLICT, reason_code='ssh-identity-unverified')
        saved, _ = store.connection_profile(original, expected_pin=hashlib.sha256(pin.read_bytes()).hexdigest(),
                                            create=False)
        if (saved != original or store.pending(original) != pending
                or any(row['id'] in unified_no_root.CONFLICTS and row['id'] != OLD_ROOT
                       for row in adapter.installed_apps())):
            raise UserError(unified_no_root.CONFLICT, reason_code='existing-installation')

    class Removal(Installer):
        def use_runtime_variant(self):
            self.removal_gate = (self.payload, self.manifest)
            self.manifest = dict(runtime_variant=LEGACY_VARIANT, beta_removal_only=True,
                                 files=check(self.payload, self.manifest))
            self.payload = self.payload / 'beta-removal'

    adapter = Removal(remote, store, original, payload, manifest, write, tv_info=info)
    validate()
    if not pending and command != 'uninstall':
        write('LG Home will be restored. Clean Your TV, its updaters, Home Helper and saved preferences will be removed.')
        if not interactive or not prompts.confirm('Remove remaining Clean Your TV packages?', ask, write):
            raise UserError(unified_no_root.CONFLICT, reason_code='existing-installation')
        validate()
    if switching and not pending:
        store.request_clean_removal(original)
        store.checkpoint(original, beta_switch=True)
    return adapter
