"""Choose the Root runtime before setup and preserve explicit No-root fallback."""
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

from . import state, prompts
from .errors import UserError
from .root_policy import LEGACY_VARIANT, runtime_for

NO_ROOT_TITLE = 'No-root — reduced functionality'
NO_ROOT_DETAIL = 'Home with Home Helper, without system Home routing or Root-only controls. Uses existing root SSH; Developer Mode is not installed.'
NOTICE = 'Root for Node.js 0.12.2 is not sufficiently tested on TVs. Automatic updates are unavailable. Please share voluntary feedback after testing.'
FEEDBACK = 'Please save the diagnostic report and share your result: model, firmware, remote, Home, emergency exit, sound, standby and cold boot. Mark untested checks. Nothing is sent automatically.'
NODE_BETA_PROBE = '/usr/bin/node -e \'process.exit(process.versions.node === "0.12.2" ? 0 : 1)\''
FRESH_PROBE = '''for cytv_path in /var/lib/clean-your-tv-root /var/lib/clean-your-tv-root-updater /var/lib/clean-your-tv-system-updater /var/lib/clean-your-tv-installation; do
if [ -e "$cytv_path" ] || [ -L "$cytv_path" ]; then printf CYTV_RETAINED_ROOT; exit 0; fi
done
for cytv_app in com.cleanyourtv.root.preview com.cleanyourtv.root.updater com.cleanyourtv.system.updater; do
for cytv_kind in applications packages services; do
cytv_path="/media/developer/apps/usr/palm/$cytv_kind/$cytv_app"
if [ "$cytv_kind" = services ]; then cytv_path="$cytv_path.service"; fi
if [ -e "$cytv_path" ] || [ -L "$cytv_path" ]; then printf CYTV_RETAINED_ROOT; exit 0; fi
done
done
printf CYTV_FRESH_ROOT
'''
VENDOR_PROBE = '''unset NODE_OPTIONS NODE_PATH
export NODE_PATH=/usr/palm/frameworks:/usr/lib/nodejs:/usr/lib/node_modules
if test -r /usr/palm/services/jsservicelauncher/bootstrap-node.js &&
test -r /usr/palm/services/jsservicelauncher/bootstrap.js &&
/usr/bin/node -e 'var S=require("webos-service");require("palmbus");require("pmloglib");process.exit(typeof S === "function" ? 0 : 1)' >/dev/null 2>&1;
then printf CYTV_VENDOR_READY; else printf CYTV_VENDOR_UNAVAILABLE; fi
'''


# Factory replay on both daemons omitted details.client even at completion.
# This veto applies to the measured executable, never a TV model or SDK.
APPINSTALLD_PATH = '/usr/sbin/appinstalld'
UNATTRIBUTED_INSTALLERS = frozenset((
    '72123c05e83549682c1e7b04527c7ee642eb35b88a7860bd764a8e95165c956c',
    '3103987d8598b83a2ebdd664a137c7a2294a2f4256388a718e81ff0fa262e3b5',
))
APPINSTALLD_PROBE = f'/usr/bin/sha256sum {APPINSTALLD_PATH} 2>/dev/null || :'


PRIVATE_READER_PROBE = r'''count=0
for process in /proc/[0-9]*; do
 [ "$(readlink "$process/exe" 2>/dev/null)" = /usr/sbin/appinstalld ] || continue
 grep -Eq '^Uid:[[:space:]]+0[[:space:]]+0[[:space:]]+0[[:space:]]+0$' "$process/status" || exit 0
 count=$((count+1))
done
if [ "$count" = 1 ]; then printf CYTV_PRIVATE_READER; fi'''


def require_beta_request_identity(remote, *, embedded=False):
    if embedded:
        # A fresh private IPK is readable only by the root daemon. Recheck
        # the subscription again in the actual observer before submission.
        if remote.run(PRIVATE_READER_PROBE, timeout=15).strip() == 'CYTV_PRIVATE_READER':
            idle = remote.luna('com.webos.appInstallService/status', {'subscribe': True}, timeout=10)
            if (isinstance(idle,dict) and idle.get('returnValue') is True and idle.get('subscribed') is True
                    and 'errorCode' not in idle and isinstance(idle.get('status'),dict)
                    and idle['status'].get('apps') == []):
                return
        raise UserError('Root could not confirm that the TV installer is idle and can read the package. No package was sent.',
                        reason_code='root-requirements')
    checksum = remote.run(APPINSTALLD_PROBE, timeout=15).split()
    if len(checksum) == 2 and checksum[1] == APPINSTALLD_PATH and checksum[0] in UNATTRIBUTED_INSTALLERS:
        raise UserError('This TV cannot identify which Root request finished. Setup stopped before sending the package.',
                        reason_code='root-requirements')


def require_beta_support(manifest):
    # Fresh Desktop packages deliberately omit the old package identities.
    if manifest.get('canonical_root') is True:
        from .beta_removal import available
        if available(manifest):
            # The bundled removal coordinator cannot serve other Beta actions.
            raise UserError('The TV package result could not be verified. Review recovery options before continuing.',
                            reason_code='pending-operation')
        raise UserError('This installer lacks Root Beta recovery for Node.js 0.12.2. '
                        'Keep the saved connection and follow the recovery guide.')


def select_payload(payload, manifest):
    from . import package
    outer = manifest or package.verify_payload(payload)
    require_beta_support(outer)
    if outer.get('legacy_root_beta') != 'legacy-root-beta':
        raise UserError('Root packages are missing or invalid. Use a complete installer build.')
    nested = payload/'legacy-root-beta'
    if nested.is_symlink():
        raise UserError('Root packages are missing or invalid. Use a complete installer build.')
    selected = package.verify_payload(nested)
    if (selected.get('runtime_variant') != LEGACY_VARIANT or
            any(outer['files'].get('legacy-root-beta/'+name) != digest for name,digest in selected['files'].items())):
        raise UserError('Root packages are missing or invalid. Use a complete installer build.')
    return nested, selected


def alternatives(value):
    if isinstance(value, str) and value.startswith('v') and runtime_for(value[1:]) in ('legacy', 'unsupported'):
        return ('no-root',)
    return ()


def require_fresh_root(installer):
    require_idle(installer.store, installer.profile)
    installer._read_root_handoff(fresh_only=True)
    installer._check_root_routing()


def select_for_setup(installer, ask, write, *, non_interactive):
    """Select in memory only. Persist after successful admission, before submission."""
    from .diagnostic_context import collect_node_version
    profile = installer.profile
    if profile['edition'] != 'root' or profile.get('root_variant'):
        return False
    collect_node_version(installer.remote, installer.tv_info)
    runtime = runtime_for(installer.tv_info.get('node_version'))
    if runtime == 'unknown':
        installer.checks.update('node-version', 'unknown')
        raise UserError('Root requirements failed or could not be verified: node-version. Check the diagnostic report.',
                        reason_code='root-requirements')
    if runtime != 'legacy':
        return False
    require_fresh_root(installer)
    # Embedded Home uses a private IPK receipt. When available, preflight
    # must identify the backend before deciding which proof to require.
    if not installer.manifest.get('root_backends', {}).get('c1-native-gate'):
        require_beta_request_identity(installer.remote)
    confirm_compatibility(ask, write, non_interactive=non_interactive)
    require_fresh_root(installer)
    profile['root_variant'] = LEGACY_VARIANT
    try:
        installer.use_runtime_variant()
    except Exception:
        profile.pop('root_variant')
        raise
    return True


def confirm_compatibility(ask, write, *, non_interactive):
    write(NOTICE)
    if non_interactive:
        write.command_outcome('owner-input-required', 'run-interactively')
        raise UserError('Root setup requires interactive confirmation. --yes does not authorize it.',
                        reason_code='root-requirements')
    if not prompts.confirm('Continue Root installation?', ask, write):
        raise EOFError


class SavedOperationReview(NamedTuple):
    profile: dict
    directory: Path
    evidence: dict


def _blocking_operations(store, profile, replacing=None):
    blocked = {}
    for saved in [profile, *store.profiles(require_operation_profiles=True)]:
        if saved['host'] != profile['host']:
            continue
        pending = store.pending(saved)
        if pending and not (replacing is not None and saved == profile and pending == replacing):
            blocked[store.device_path(saved)] = saved, pending
    return blocked


def require_idle(store, profile, replacing=None):
    store.reconcile_removed_profiles(profile)
    if _blocking_operations(store, profile, replacing):
        raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.',
                        reason_code='pending-operation')


def saved_operation_for_review(store, selected):
    """An address only locates candidates; the original connection owns review."""
    blocked = _blocking_operations(store, selected)
    if len(blocked) > 1:
        raise UserError('More than one saved TV connection at this address has an unfinished operation. '
                        'Choose Review recovery options for the same saved TV connection. Recovery data was kept.',
                        reason_code='pending-operation')
    if not blocked:
        return None
    directory, (candidate, pending) = next(iter(blocked.items()))
    if candidate['edition'] == selected['edition']:
        return None

    from .ssh_identity_review import original_evidence
    try:
        if directory.is_symlink() or pending['action'] == 'unknown':
            raise ValueError('Unverified recovery records')
        evidence = original_evidence(directory)
        if json.loads(evidence['operation.json']) != pending:
            raise ValueError('Recovery record changed')
        pin = hashlib.sha256(evidence['known_hosts']).hexdigest()
        original, recovered = store.connection_profile(candidate, expected_pin=pin)
        if not recovered or original != candidate or store.device_path(original) != directory:
            raise ValueError('Recovery connection changed')
    except (OSError, ValueError):
        raise UserError('The original saved TV connection and host key are required for recovery. Recovery data was kept.',
                        reason_code='ssh-identity-unverified') from None
    return SavedOperationReview(original, directory, evidence)


def offer(installer, args, ask, write, *, home_error=None):
    """Offer a compatible edition before submitting any installation."""
    require_idle(installer.store, installer.profile)
    if args.non_interactive:
        if home_error is not None:
            raise home_error
        raise UserError('Root setup requires interactive confirmation. --yes does not authorize it.', reason_code='root-requirements')
    previous = dict(installer.profile)
    no_root = state.target(previous['host'], 'no-root', previous['port'], previous.get('identity'), connection='root-ssh')
    node_error = 'Root requirements failed or could not be verified: node-version. Check the diagnostic report.'
    if home_error is None:
        value = installer.remote.run('/usr/bin/node --version', timeout=10).strip()
        options = alternatives(value)
        if not options or (installer.manifest.get('legacy_root_beta') and value == 'v0.12.2'):
            raise UserError(node_error, reason_code='root-requirements')
        installer.tv_info['node_version'] = value[1:]
        installer.tv_info['node_version_status'] = 'read'
    from .operations import Installer
    payload, manifest = installer._ordinary_payload or (installer.payload, installer.manifest)
    candidate = Installer(installer.remote, installer.store, no_root, payload, manifest,
                          progress=lambda _: None)
    try:
        candidate.check_no_root_alternative()
    except UserError as error:
        if home_error is not None:
            write(str(error))
            raise home_error from error
        raise
    except (OSError, RuntimeError, ValueError, KeyError, TypeError):
        raise (home_error or UserError(node_error, reason_code='root-requirements')) from None
    write.heading('Choose an alternative edition')
    from .i18n import translate
    if home_error is None:
        write(translate('Unsupported TV Node.js version for Root: {version}').format(version=value))
    else:
        from .failure_help import for_error
        guidance = for_error(home_error, 'inspect-installation', previous)
        write(guidance['title'])
        write(guidance['detail'])
    write.option(1, NO_ROOT_TITLE, NO_ROOT_DETAIL)
    write.option(0, 'Cancel')
    if not prompts.number(ask, write, 'Alternative edition [0]: ', 0, 1, default=0):
        raise EOFError
    require_idle(installer.store, installer.profile)
    selected = no_root
    installer.store.check_capsule_storage(selected)
    # Preserve the already authenticated exact host key and SSAP connection.
    source = installer.store.device_dir(previous)
    target = installer.store.device_dir(selected)
    for name in ('known_hosts',):
        if (target/name).exists() and (source/name).is_file() and (target/name).read_bytes() != (source/name).read_bytes():
            raise UserError('SSH host key was not verified. Connection cancelled.', reason_code='ssh-identity-unverified')
        if (source/name).is_file() and not (target/name).exists():
            state.private_write(target/name, (source/name).read_bytes())
    installer.profile.clear()
    installer.profile.update(selected)
    installer.store.save(installer.profile)
    if hasattr(installer, '_graphics_paths'):
        del installer._graphics_paths
    installer.use_runtime_variant()
    installer.checks.results.clear()
    write.selected_profile(selected)
    installer.checks.prepare(selected['edition'], 'install')
    installer.checks.update('ssh', 'pass')
    return selected
