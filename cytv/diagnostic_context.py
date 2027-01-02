"""Small, revalidated diagnostic projections. Never recovery authority."""
from contextlib import contextmanager
import json
import os
import re
import stat

from . import package_identity as ids
from .state import private_write, sync_directory
from .errors import LUNA_STATES, PACKAGE_FAILURE_REASONS, ROOT_UPDATE_RECOVERY_REASONS
from .root_action_failure import ACTIVATION_CODES
from .recovery_state import REMOVAL_COMPONENTS, RETAINED_DIR_FLAGS, ROOT_SUBMISSION_STAGES

KERNEL_ARCHES = ('armv7l', 'armv7', 'armv8l', 'aarch64', 'arm64', 'x86_64', 'i686', 'unknown')
ROOT_REQUIREMENTS = ('root-user', 'python3', 'luna-send', 'apps-directory',
                     'luna-services-directory', 'python-json', 'python-fcntl', 'python-version', 'node-version')

ROOT_ACTIONS = ('inspect', 'install', 'status', 'remove', 'enable', 'restore', 'uninstall', 'clean-remove', 'clean-status')
ROOT_UPLOAD_BOUNDARIES = ('upload-staging', 'upload-open', 'upload-stalled', 'upload-deadline', 'upload-receipt')
ROOT_COMMAND_DETAILS = (
    ('root_action', ROOT_ACTIONS),
    ('root_boundary', ('coordinator-stage', 'python-select', 'driver', *ROOT_UPLOAD_BOUNDARIES)),
    ('root_interpreter', ('system-python', 'private-python')),
)

# Fixed refusal codes emitted by cleanup_tail.js, plus coordinator categories.
CLEANUP_ERRORS = (
    'boot-session-remains', 'cleanup-member-changed', 'cleanup-readback-malformed',
    'cleanup-readback-unavailable', 'cleanup-root-changed', 'different-removal-intent',
    'incomplete-removal-receipts', 'invalid-cleanup-selector', 'invalid-runtime-inventory',
    'invalid-support-stage', 'invalid-tail-stage', 'invalid-tail-stages',
    'no-root-private-cleanup-required', 'no-root-private-readback-unavailable',
    'original-lock-changed', 'original-lock-required', 'original-promotion-lock-missing',
    'original-removal-required', 'oversized-cleanup-record', 'owned-activity-remains',
    'owned-input-remains', 'owned-private-registration-remains', 'owned-process-still-used',
    'owned-registration-remains', 'owned-route-remains', 'package-absence-unverified',
    'package-remains', 'private-member-remains', 'restart-required', 'route-changed',
    'runtime-cleanup-proof-required', 'runtime-member-changed', 'startup-remains',
    'unexpected-promotion-lock', 'unknown-ownership-receipt', 'unknown-runtime-directory',
    'unknown-runtime-member', 'unknown-support-directory', 'unknown-support-member',
    'unknown-tail-stage', 'unsafe-cleanup-directory', 'unsafe-cleanup-member',
    'cleanup-guard-failed', 'root-access-required', 'root-worker-busy',
    'removal-failed', 'cleanup-check-failed',
)


REASONS = ('unknown', 'user-error', 'wam-codecache-unsupported', 'ssh-command-failed', 'ssh-exit-status-missing',
           'ssh-unreachable', 'ssh-access-denied', 'ssh-refused', 'ssh-timeout',
           'ssh-authentication', 'ssh-identity-changed', 'ssh-trust-record', 'ssh-identity-unverified', 'ssh-key-file', 'host-runtime',
           'helper-running', 'helper-state-unverified', 'root-requirements', 'no-root-ribbon-reinstall',
           'pending-operation', 'root-operation-unconfirmed', 'project-apps-remain', 'version-mismatch',
           'existing-installation', 'previous-generation-conflict', 'inventory-unavailable', 'graphics-unverified', 'root-home-interfaces', 'native-home-script', 'foreign-home-handoff-required',
           'root-worker-busy', 'root-access-required', 'removal-failed',
           'cleanup-check-failed', 'cleanup-scratch-unverified', 'controls-unverified', 'ownership-conflict', 'connection-interrupted',
           'operation-timeout', 'tv-storage-full', 'tv-storage-ramfs', 'tv-storage-unavailable', 'storage-preflight-failed',
           'computer-storage-full', 'computer-storage-unavailable')
REASONS += tuple(f'migration-{component}-{cause}' for component in ('home', 'helper', 'overlay')
                 for cause in ('rejected', 'invalid', 'timeout', 'unconfirmed', 'incomplete', 'location', 'manifest'))
REASONS += ACTIVATION_CODES + ROOT_UPDATE_RECOVERY_REASONS
REASONS += ('stale-home-source', 'restart-unverified', 'installer-runtime-mismatch', 'clean-handoff-refused', 'foreign-home-restore-failed',
            'pairing-rejected', 'pairing-connection-refused', 'tv-not-ready',
            'home-chooser-launcher-active', 'home-chooser-missing', 'system-updates-incomplete')
ACTIONS = ('recover', 'install', 'uninstall', 'restore', 'status', 'doctor', 'home-diagnostics',
           'enable-system-updates', 'enable-firmware-access', 'disable-firmware-access',
           'recover-system-rollback', 'recover-root-rollback', 'recover-root-update', 'repair-root-recovery', 'replace-system-updater', 'update-root', 'migrate-root-beta', 'migrate-root-startup', 'clean-wam-cache', 'debloat')
PENDING_ACTIONS = (*ACTIONS, 'activate-root', 'setup-root-updater', 'archive-root-state')
PHASES = ('launch-helper', 'verify-home-button', 'select-tv', 'inspect-tv', 'select-edition', 'prepare-payload', 'ssh-connect',
          'inspect-installation', 'pair-tv', 'read-inventory', 'install-packages',
          'install-helper', 'install-home', 'configure-helper', 'configure-home', 'install-root',
          'install-root-updater', 'verify-root-updater', 'verify-root-recovery',
          'stop-old-helper', 'activate-root', 'launch-root', 'remove-existing-root',
          'archive-root-state', 'review-saved-operation', 'ssh-command', 'home-diagnostics-complete', 'doctor-complete', 'partial-tv-observation', 'install-complete', 'preflight',
          'prepare-python-runtime', *ACTIONS)
STATES = ('pending', 'complete', 'recovery_required', 'unknown', 'fresh', 'installed',
          'unsupported', 'conflict', 'migration_required')
STAGES = ('unknown', 'blocked', 'reserved', 'root-deploy', 'root-updater', 'supervisor',
          'readback', 'complete', 'absent', 'incomplete-state', 'installed-recovery-only',
          'uninstalled-state-retained', 'pending', 'coordinator-upload', 'coordinator-submitted')
STAGES += ('requested','original-writers-fenced','controls-restored','package-removal','private-cleanup','restart-required','verified-clean')
STAGES += ('provision-finalize-starting',)
CODES = ('unknown_operation', 'operation_pending', 'verified', 'installation_requires_recovery',
         'operation_requires_recovery', 'recovery_evidence_required', 'continuation_requires_recovery',
         'historical_completion_is_not_current', 'installer-runtime-mismatch', 'clean-handoff-refused')
COMPONENTS = {'com.gathin.tvhome': 'home', 'com.local.nativehome': 'helper',
              'com.gathin.tvhome.ribbon': 'ribbon', 'click.cytv.overlay': 'overlay',
              'com.cleanyourtv.root.preview': 'root', 'com.cleanyourtv.root.updater': 'root_updater',
              'com.cleanyourtv.system.updater': 'system_updater'}
# Current package IDs only. Desktop checks previous generations before install.
INSTALL_ROLES = {
    ids.HOME: 'home', ids.HELPER: 'helper', ids.HOME_OVERLAY: 'overlay',
    ids.HOME_RIBBON: 'ribbon', ids.NO_ROOT_SETUP: 'setup', ids.SCREENSAVER: 'screensaver',
    ids.ROOT_HOME: 'root', ids.ROOT_OVERLAY: 'root_overlay', ids.ROOT_RIBBON: 'root_ribbon',
    ids.ROOT_UPDATER: 'root_updater', ids.SYSTEM_UPDATER: 'system_updater',
    ids.ROOT_INSTALLER: 'root_installer',
}
HELPER_STATES = ('running', 'stopped', 'stale', 'uncertain', 'unknown')
RECOVERY_REASONS = ('original_final_readback_verified','recovery_evidence_required',
                    'original-request-unverified','original-snapshot-unverified','worker-not-quiescent',
                    'package-terminal-unverified','current-package-files-unverified','updater-baseline-unverified',
                    'stock-routing-unverified','intent-guardian-unverified','recovery-code-incompatible',
                    'recovery-evidence-unverified')


ROOT_SETUP_CHECKS = ('receipt', 'stock-home', 'restored-journal', 'files', 'product',
                     'updater', 'rollback-baseline', 'updater-transaction', 'binding')
ROOT_SETUP_REASONS = ('home-off-only', 'not-run', 'pending', 'verified', 'restoration-pending',
                      *(name+'-unverified' for name in ROOT_SETUP_CHECKS))


def root_setup_summary(value):
    value = mapping(value)
    checks = mapping(value.get('checks'))
    from .root_activation_recovery import STEPS
    binding = {}
    if 'binding_step' in value:
        binding['binding_step'] = choice(value['binding_step'], (*STEPS, 'unavailable', 'retired-unpublished'))
    return {**binding, 'reason': choice(value.get('reason'), ROOT_SETUP_REASONS),
            'checks': {name: choice(checks.get(name),
                ('not-run', 'pending', 'verified', 'unverified', 'not-required'))
                for name in ROOT_SETUP_CHECKS}}


def choice(value, allowed, default='unknown'):
    return value if type(value) is str and value in allowed else default


def mapping(value):
    return value if type(value) is dict else {}


def version(value):
    return value if type(value) is str and re.fullmatch(r'\d{1,5}(?:\.\d{1,5}){1,2}(?:-\d{1,6})?', value) else None


def install_version(value):
    part = r'(?:0|[1-9][0-9]{0,4})'
    return value if type(value) is str and re.fullmatch(rf'{part}\.{part}\.{part}', value) else 'unknown'


def install_conflicts(apps):
    result = {}
    for app in apps:
        role = INSTALL_ROLES.get(app['id'])
        if role:
            result[role] = 'unknown' if role in result else install_version(app.get('version'))
    return result


def metadata(value):
    value = mapping(value)
    result = {}
    model = value.get('modelName')
    if type(model) is str and re.fullmatch(r'(?=.*\d)(?=.*[A-Z])[A-Z0-9][A-Z0-9._-]{1,47}', model):
        result['modelName'] = model
    for key in ('sdkVersion', 'firmwareVersion'):
        if version(value.get(key)):
            result[key] = value[key]
    return result


def root_diagnostics_summary(value):
    value=mapping(value);result={}
    if version(value.get('runtime_release')):result['runtime_release']=value['runtime_release']
    result['components']={key:item for key,item in mapping(value.get('components')).items()
                          if key in ('root','root_updater','system_updater') and version(item)}
    result['component_reads']={key:choice(item,('read','missing','unsafe','unavailable'))
        for key,item in mapping(value.get('component_reads')).items() if key in ('root','root_updater','system_updater')}
    log=mapping(value.get('health_log'))
    result['health_log']={'status':choice(log.get('status'),('read','missing','unsafe','unavailable'))}
    if 'scope' in log:
        result['health_log']['scope']=choice(log['scope'],('historical-tail','since-enable'))
    if 'health_refusal' in log:
        result['health_log']['health_refusal']=choice(log['health_refusal'],('generic','transaction-mismatch',
            'binding-restored','generation-mismatch','token-mismatch','boot-mismatch','phase-inactive','failsafe-present'))
    if type(log.get('supervisor_error')) is bool:result['health_log']['supervisor_error']=log['supervisor_error']
    decision=mapping(log.get('bound_exit_decision'))
    if log.get('status')=='read' and decision:
        from .root_activation_diagnostics import (
            BOUND_EXIT_FLAGS, BOUND_EXIT_NULLABLE_FLAGS, BOUND_EXIT_PHASES, BOUND_EXIT_REASONS)
        # Older reports only captured supervisor decisions and omitted the reason.
        reason=decision.get('reason', 'supervisor_error')
        phase=decision.get('phase')
        if (reason in BOUND_EXIT_REASONS and phase in BOUND_EXIT_PHASES
                and (reason != 'supervisor_error' or log.get('supervisor_error') is True)
                and all(type(decision.get(k)) is bool for k in BOUND_EXIT_FLAGS)
                and all(k in decision and (decision[k] is None or type(decision[k]) is bool)
                        for k in BOUND_EXIT_NULLABLE_FLAGS)):
            result['health_log']['bound_exit_decision'] = {
                'phase':phase, **{k:decision[k] for k in (*BOUND_EXIT_FLAGS, *BOUND_EXIT_NULLABLE_FLAGS)}}
            if 'reason' in decision:
                result['health_log']['bound_exit_decision']['reason'] = reason
    compositor=mapping(value.get('compositor'))
    if compositor:
        from .root_activation_diagnostics import (
            ACTIVATION_TIMEOUT_PHASES, COMPOSITOR_STOPS, HOME_FAILURE_REASONS, INPUT_TIMEOUT_PHASES,
            CONTROLLER_EXIT_PHASES, INPUT_FAULTS, OBSERVER_STOPS)
        observed={'status':choice(compositor.get('status'),
            ('read','missing','unsafe','unavailable','stale','inconsistent'))}
        if observed['status']=='read':
            original_stop=compositor.get('original_stop')
            stop=choice(original_stop, COMPOSITOR_STOPS, None)
            if original_stop in (None, 'explicit_off') and compositor.get('controller_startup')=='watch-unacknowledged':
                observed['controller_startup']='watch-unacknowledged'
            if stop is not None or 'controller_startup' in observed:
                observed['scope']=choice(compositor.get('scope'), ('retained','since-enable'))
            if stop is not None:
                observed['original_stop']=stop
                if stop == 'explicit_off' and compositor.get('restore_origin') == 'boot':
                    observed['restore_origin']='boot'
                if stop == 'home_failed':
                    detail = choice(compositor.get('home_failure_reason'), HOME_FAILURE_REASONS, None)
                    if detail is not None:
                        observed['home_failure_reason'] = detail
                if (stop in ('controller_lost', 'controller_expired')
                        and compositor.get('controller_timeout_phase') == 'configd-read'):
                    observed['controller_timeout_phase']='configd-read'
                if stop in OBSERVER_STOPS:
                    fault = choice(compositor.get('last_input_fault'), INPUT_FAULTS, None)
                    if fault is not None:
                        observed['last_input_fault'] = fault
                    if compositor.get('guardian_pipe_closed') is True:
                        observed['guardian_pipe_closed'] = True
                if stop in ('controller_lost', 'controller_expired'):
                    phase = choice(compositor.get('controller_exit_phase'), CONTROLLER_EXIT_PHASES, None)
                    if phase is not None:
                        observed['controller_exit_phase'] = phase
                if compositor.get('guardian_release')=='ui_release_failed':
                    observed['guardian_release']='ui_release_failed'
                phase=compositor.get('input_timeout_phase')
                activation_phase=compositor.get('activation_timeout_phase')
                if stop=='input_expired':
                    if activation_phase in ACTIVATION_TIMEOUT_PHASES and phase is None:
                        observed['activation_timeout_phase']=activation_phase
                    elif phase in INPUT_TIMEOUT_PHASES and activation_phase is None:
                        observed['input_timeout_phase']=phase
            elif 'controller_startup' not in observed:
                observed['status']='unknown'
        result['compositor']=observed
    return result


def inventory_failures(value):
    result={}
    reasons=('root-required','client-start-failed','client-error','timeout','oversized-reply',
             'negative-reply','permission-denied','service-missing','method-missing','malformed-reply')
    for key,detail in mapping(value).items():
        if key not in ('applications','inputs'):continue
        detail=mapping(detail)
        item={'reason':choice(detail.get('reason'),reasons)}
        code=detail.get('error_code')
        if type(code) is int and -(2**31)<=code<2**31:item['error_code']=code
        result[key]=item
    return result


def root_python_inventory_summary(value):
    from .python_runtime import MAX_FILES

    value = mapping(value)
    observed = choice(value.get('status'), ('absent', 'unreadable', 'matching', 'generated', 'unexpected'))
    if observed in ('matching', 'generated', 'unexpected'):
        counts = {key: value.get(key) for key in ('matching_files', 'generated_entries', 'unexpected_entries')}
        if (not all(type(count) is int and 0 <= count <= 7 * MAX_FILES for count in counts.values())
                or counts['matching_files'] > MAX_FILES
                or counts['matching_files'] + counts['unexpected_entries'] == 0):
            return {'status': 'unknown'}
        expected = ('unexpected' if counts['unexpected_entries'] else
                    'generated' if counts['generated_entries'] else 'matching')
        if observed != expected:
            return {'status': 'unknown'}
        return {'status': observed, **counts}
    return {'status': observed}


def root_home_button_readback(value):
    from .root_activation_diagnostics import COMPOSITOR_STOPS
    value = mapping(value)
    if value.get('status') != 'read' or type(value.get('routing_active')) is not bool:
        return {'status': 'unavailable'}
    flags = ('healthy', 'stopped', 'stock_verified', 'routing_active', 'filter_installed', 'intent_enabled')
    return {'status': 'read', **{key: value[key] for key in flags if type(value.get(key)) is bool},
            'reason': choice(value.get('reason'), ('none', *COMPOSITOR_STOPS))}


def keyfilter_details(entries):
    from .root_capabilities import KEYFILTER_FILE_STATES, KEYFILTER_SOURCES
    if not isinstance(entries, list) or not 1 <= len(entries) <= 128:
        return {}
    rows = []
    for entry in entries:
        row = mapping(entry)
        if row.get('source') not in KEYFILTER_SOURCES or row.get('file_state') not in KEYFILTER_FILE_STATES:
            return {}
        rows.append({'source': row['source'], 'file_state': row['file_state']})
    return {'entries': rows, 'nonstandard_count': len(rows),
            'stale_count': sum(row['file_state'] == 'missing' for row in rows)}


def tv_summary(value):
    value = mapping(value)
    result = metadata(value)
    if 'previous_components' in value:
        from .unified_no_root import HISTORICAL_NAMES
        result['previous_components'] = {
            key: version(item) or 'unknown' for key, item in mapping(value['previous_components']).items()
            if key in HISTORICAL_NAMES.values()}
    if 'graphics_probe' in value:
        from .graphics import PROBE_OUTCOMES
        result['graphics_probe'] = choice(value['graphics_probe'], PROBE_OUTCOMES)
    if 'power_off' in value:
        from .power_off import summary
        result['power_off'] = summary(value['power_off'])
    if 'root_mrcu_probe' in value:
        from .doctor_mrcu import summary
        result['root_mrcu_probe'] = summary(value['root_mrcu_probe'])
    if 'root_input_readiness' in value:
        from .doctor_mrcu import readiness_summary
        result['root_input_readiness'] = readiness_summary(value['root_input_readiness'])
    if 'root_input_sysfs' in value:
        from .doctor_mrcu import sysfs_summary
        result['root_input_sysfs'] = sysfs_summary(value['root_input_sysfs'])
    if 'root_webos6_home' in value:
        from .doctor_webos6 import summary
        result['root_webos6_home'] = summary(value['root_webos6_home'])
    if 'root_beta_state' in value:
        from .root_passive import beta_summary
        result['root_beta_state'] = beta_summary(value['root_beta_state'])
    if 'icon_inventory' in value:
        icons = mapping(value['icon_inventory'])
        result['icon_inventory'] = {'schema': 1, 'status': choice(icons.get('status'),
            ('reading', 'complete', 'unavailable'), 'unavailable')}
        for key in ('apps', 'embedded', 'fallback', 'missing_uri', 'rejected_uri', 'fetch_failed', 'invalid_image',
                    'skipped_apps'):
            count = icons.get(key)
            if type(count) is int and 0 <= count <= 1800:
                result['icon_inventory'][key] = count
    if 'root_activation_restore_failure' in value:
        failure = mapping(value['root_activation_restore_failure'])
        detail = {
            'step': choice(failure.get('step'), ('initial-status', 'restore', 'final-status', 'finalize')),
            'reason': choice(failure.get('reason'), ('integrity-unverified', 'stock-home-unverified',
                'ssh-command-failed', 'ssh-exit-status-missing', 'connection-interrupted', 'invalid-response',
                'operation-unconfirmed', 'observation-failed')),
        }
        code = failure.get('exit_status')
        if detail['reason'] == 'ssh-command-failed' and type(code) is int:
            if code == -1:
                detail['reason'] = 'ssh-exit-status-missing'
            elif 0 <= code <= 255:
                detail['exit_status'] = code
        if detail['step'] == 'restore':
            from .errors import root_restore_failure_details
            detail.update(root_restore_failure_details(failure))
        if detail['reason'] == 'connection-interrupted' and failure.get('reconnect_failed') is True:
            detail['reconnect_failed'] = True
        result['root_activation_restore_failure'] = detail
    if 'root_setup_recovery' in value:
        result['root_setup_recovery'] = root_setup_summary(value['root_setup_recovery'])
    if 'root_inventory' in value:
        inventory=mapping(value['root_inventory'])
        result['root_inventory']={key:choice(inventory.get(key),('read','unavailable','invalid'))
                                  for key in ('applications','inputs')}
    if 'root_inventory_failures' in value:
        result['root_inventory_failures']=inventory_failures(value['root_inventory_failures'])
    if 'root_python_inventory' in value:
        result['root_python_inventory'] = root_python_inventory_summary(value['root_python_inventory'])
    if version(value.get('node_version')):
        result['node_version'] = value['node_version']
    if 'node_version_status' in value:
        result['node_version_status'] = choice(value['node_version_status'],
            ('read', 'missing', 'launch-error', 'invalid-output', 'unavailable'), 'unavailable')
    if 'root_diagnostics' in value:
        result['root_diagnostics'] = root_diagnostics_summary(value['root_diagnostics'])
    if 'helper_startup' in value:
        from .helper_startup import summary
        result['helper_startup'] = summary(value['helper_startup'])
    if 'setup_outcome' in value:
        from .outcomes import summary
        result['setup_outcome'] = summary(value['setup_outcome'])
    if 'root_launcher_lifetime' in value:
        observed = mapping(value['root_launcher_lifetime'])
        result['root_launcher_lifetime'] = {
            'sam_running': choice(observed.get('sam_running'),
                                  ('running', 'not-running', 'unavailable', 'invalid-reply')),
            'compositor_foreground': choice(observed.get('compositor_foreground'),
                                            ('root', 'other', 'empty', 'unavailable', 'invalid-reply')),
        }
    if 'root_home_button_readback' in value:
        result['root_home_button_readback'] = root_home_button_readback(value['root_home_button_readback'])
    if 'installation_settings' in value:
        settings = mapping(value['installation_settings'])
        result['installation_settings'] = {
            key: choice(settings[key], ('requested-in-home', 'saved', 'saved-restart-required', 'unconfirmed'))
            for key in ('theme', 'weather', 'renewal', 'block_updates', 'tv_name', 'launchpoint_title', 'usage_sort') if key in settings}
    for key, allowed in (('helper_state', HELPER_STATES), ('kernel_arch', KERNEL_ARCHES),
                         ('userland_abi', ('arm32', 'arm64', 'other', 'unknown')),
                         ('compositor_output', ('1280x720', '1920x1080', 'unavailable')),
                         ('graphics_resolution', ('1280x720', '1920x1080'))):
        if key in value:
            result[key] = choice(value[key], allowed)
    if type(value.get('arm32_supported')) is bool:
        result['arm32_supported'] = value['arm32_supported']
    if value.get('home_backend') in ('system-profile', 'c1-native-gate'):
        result['home_backend'] = value['home_backend']
    if type(value.get('home_backend_schema')) is int and value['home_backend_schema'] in (2,3,4,5):
        result['home_backend_schema'] = value['home_backend_schema']
    from .root_capabilities import (COMPOSITOR_FAILURES, C1_PROBE_STATES, KEYFILTER_PREDICATES,
                                    KEYFILTER_PROBE_STATES, NATIVE_HOME_PREDICATES)
    for field, allowed in (
        ('root_compositor_failure', COMPOSITOR_FAILURES),
        ('root_c1_probe', C1_PROBE_STATES),
        ('root_native_home_probe', NATIVE_HOME_PREDICATES),
    ):
        observation = choice(value.get(field), allowed, None)
        if observation is not None:
            result[field] = observation
    if result.get('root_compositor_failure') == 'c1-probe-failed':
        observation = choice(value.get('root_compositor_observation'), COMPOSITOR_FAILURES, None)
        if observation is not None:
            result['root_compositor_observation'] = observation
    if 'root_c3_setup' in value:
        result['root_c3_setup'] = choice(value['root_c3_setup'],
                                         ('support', 'operation', 'package', 'recovery', 'home', 'readback', 'verified'))
    if 'root_c3_home' in value:
        from .root_capabilities import C3_SETTINGS
        route = mapping(value['root_c3_home'])
        result['root_c3_home'] = {
            'bulk': choice(route.get('bulk'), C3_SETTINGS),
            'single': choice(route.get('single'), C3_SETTINGS),
            'destination': choice(route.get('destination'), ('lg', 'factory-handler', 'unverified')),
        }
    if 'root_keyfilters_probe' in value:
        probe = mapping(value['root_keyfilters_probe'])
        probe_state = choice(probe.get('state'), KEYFILTER_PROBE_STATES, None)
        if probe_state is not None:
            result['root_keyfilters_probe'] = {'state': probe_state}
            predicate = choice(probe.get('predicate'), KEYFILTER_PREDICATES, None)
            if probe_state == 'incompatible' and predicate is not None:
                result['root_keyfilters_probe']['predicate'] = predicate
                if predicate == 'path-outside-contract':
                    result['root_keyfilters_probe'].update(keyfilter_details(probe.get('entries')))
            code = probe.get('error_code')
            if probe_state == 'rejected' and type(code) is int and -(2**31) <= code < 2**31:
                result['root_keyfilters_probe']['error_code'] = code
    if 'root_ribbon_probe' in value:
        from .root_capabilities import RIBBON_PROBE_STATES
        result['root_ribbon_probe'] = choice(value['root_ribbon_probe'], RIBBON_PROBE_STATES)
    native_probe = value.get('root_native_home_probe')
    if native_probe in (None, 'home-script') and 'root_native_home_mount' in value:
        from .root_capabilities import NATIVE_HOME_MOUNT_STATES
        mount = choice(value['root_native_home_mount'], NATIVE_HOME_MOUNT_STATES, None)
        if mount is not None:
            result['root_native_home_mount'] = mount
    native_home_mode = value.get('root_native_home_mode')
    if (native_probe in (None, 'mode-invalid') and isinstance(native_home_mode, str)
            and re.fullmatch(r'[0-7]{4}', native_home_mode)):
        result['root_native_home_mode'] = native_home_mode
    if 'root_requirements' in value:
        checks = mapping(value['root_requirements'])
        from .root_capabilities import CALLS
        result['root_requirements'] = {key: choice(checks[key], ('pass', 'fail', 'unknown'))
                                       for key in (*ROOT_REQUIREMENTS,*CALLS) if key in checks}
    if 'root_capabilities' in value:
        from .root_capabilities import CALLS, REASONS
        result['root_capabilities'] = {key: choice(mapping(value['root_capabilities']).get(key), REASONS) for key in CALLS}
    if 'root_capability_codes' in value:
        from .root_capabilities import CALLS
        codes = mapping(value['root_capability_codes'])
        result['root_capability_codes'] = {key: codes[key] for key in CALLS
            if type(codes.get(key)) is int and -(2**31)<=codes[key]<2**31}
    if 'conflicting_components' in value:
        result['conflicting_components'] = {
            key: install_version(item) for key, item in mapping(value['conflicting_components']).items()
            if key in INSTALL_ROLES.values()}
    if 'components' in value:
        result['components'] = {key: item for key, item in mapping(value['components']).items()
                                 if key in COMPONENTS.values() and version(item)}
    return result


def collect_node_version(remote, info):
    """Read evidence before admission; never substitute it for runtime probes."""
    info.pop('node_version', None)
    info['node_version_status'] = 'unavailable'
    try:
        reply = remote.run('''if [ ! -e /usr/bin/node ] && [ ! -L /usr/bin/node ]; then
printf CYTV_NODE_MISSING
elif cytv_node_version=$(/usr/bin/node --version 2>/dev/null); then
printf 'CYTV_NODE_VERSION %s' "$cytv_node_version"
else
printf CYTV_NODE_LAUNCH_ERROR
fi''', timeout=10).strip()
    except Exception:
        return
    if reply == 'CYTV_NODE_MISSING':
        info['node_version_status'] = 'missing'
    elif reply == 'CYTV_NODE_LAUNCH_ERROR':
        info['node_version_status'] = 'launch-error'
    else:
        match = re.fullmatch(r'CYTV_NODE_VERSION v([0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5})', reply) if type(reply) is str else None
        info['node_version_status'] = 'read' if match else 'invalid-output'
        if match:
            info['node_version'] = match[1]


def collect_metadata(remote, info):
    # Existing read-only system-property endpoint; failure never blocks setup.
    from .graphics import URI
    try:
        reply = remote.luna(URI, {'keys': ['modelName', 'firmwareVersion', 'sdkVersion']}, timeout=5)
        if mapping(reply).get('returnValue') is True:
            info.update(metadata(reply))
    except Exception:
        pass


def checks_summary(value):
    from .checks import LABELS, STATUS
    # Export the individual Python probes. The aggregate is for the installer UI.
    return {key: choice(mapping(item).get('status'), STATUS) for key, item in mapping(value).items()
            if key in LABELS and key != 'python-runtime'}


WORKER_EXCEPTIONS = ('CalledProcessError', 'TimeoutExpired', 'ValueError', 'RuntimeError', 'OSError',
                     'PermissionError', 'FileNotFoundError', 'TypeError', 'KeyError', 'TimeoutError', 'AttributeError')


def worker_summary(value, *, native_install=False):
    value = mapping(value)
    result = {'exception_type': choice(value.get('exception_type'), WORKER_EXCEPTIONS)}
    for key, low, high in (('exit_status', -255, 255), ('errno', 0, 4095)):
        item = value.get(key)
        if type(item) is int and low <= item <= high:
            result[key] = item
    from .errors import root_driver_details
    from .errors import cleanup_readback_details, home_conflict_details
    result.update(cleanup_readback_details(value.get('cleanup_readback')))
    result.update(home_conflict_details(value.get('home_conflict_paths')))
    preview=choice(value.get('preview_check'), ('preview_state_changed','preview_fence_unverified',
                  'preview_registration_unverified','preview_process_unverified','preview_restart_unverified',
                  'installer_not_idle','preview_inventory_unavailable','preview_process_unavailable',
                  'preview_installer_unavailable'), None)
    if preview is not None:result['preview_check']=preview
    raw_probe=mapping(value.get('cleanup_probe'))
    probe=root_driver_details(raw_probe)
    if probe and value.get('cleanup_step')=='runtime-restore':
        reason=choice(raw_probe.get('native_reason'),('effect_busy','ui_release_failed'),None)
        if reason is not None:probe['native_reason']=reason
        if reason=='ui_release_failed':
            close = raw_probe.get('close_result')
            if isinstance(close,str) and re.fullmatch(r'command-failed|invalid-reply|legacy-not-running-no-code|legacy-no-app-description|rejected(?:--?[0-9]{1,4})?',close):
                probe['close_result']=close
            check=choice(raw_probe.get('restore_check'),('native-stop-unverified','stock-foreground-unavailable',
                'stock-foreground-unverified','stock-surface-unavailable','stock-surface-unverified',
                'stock-routing-unverified'),None)
            if check is not None:probe['restore_check']=check
            surface = raw_probe.get('surface_result')
            if type(surface) is str and (
                    check == 'stock-surface-unavailable' and surface == 'unreadable'
                    or check == 'stock-surface-unverified' and surface in (
                        'cytv-visible', 'home-unconfirmed', 'other-visible', 'unknown', 'unreadable')):
                probe['surface_result'] = surface
    if probe:result['cleanup_probe']=probe
    inspect_check=choice(value.get('inspect_check'), ('restart_required', 'support_stage_remains', 'live_original_worker',
                  'project_apps_remain', 'restored_routes_changed', 'startup_remains',
                  'owned_registration_remains', 'no_root_private_cleanup_required',
                  'private_members_remain', 'owned_activity_remains', 'owned_input_registration_remains',
                  'route-changed', 'original-removal-required', 'different-removal-intent',
                  'unsafe-cleanup-directory', 'unsafe-cleanup-member', 'cleanup-guard-failed'), None)
    if inspect_check is not None:result['inspect_check']=inspect_check
    if 'stage' in value:result['stage']=choice(value['stage'],STAGES)
    if value.get('package_rejected') is True:
        result['package_rejected']=True
    if 'cleanup_step' in value:
        result['cleanup_step']=choice(value['cleanup_step'],('routing-inverse','runtime-restore',
            'provision-rollback','startup-hook','legacy-lockdown','registration-restore','legacy-permissions','home-readback','boot-identity','private-inventory'))
    detail=mapping(value.get('luna'))
    if detail:
        result['luna']={'call':choice(detail.get('call'),('apps-dev','apps','home-settings','home-profiles',
            'helper-disable','home-disable','activities-list','activity-cancel','inputs-list','input-delete','other'),'other'),
            'reason':choice(detail.get('reason'),('negative-reply','permission-denied','service-missing','method-missing',
                'timeout','oversized-reply','malformed-reply','client-start-failed'))}
        code=detail.get('error_code')
        if type(code) is int and -(2**31)<=code<2**31:result['luna']['error_code']=code
    from .errors import root_driver_details
    driver=root_driver_details(value.get('root_driver'))
    if driver:
        outcome = mapping(value.get('root_driver')).get('activity_create')
        if (native_install and driver['exception_type'] == 'CalledProcessError' and driver.get('exit_status') == 1
                and outcome in ('negative-reply', 'access-denied', 'no-reply', 'accepted')):
            driver['activity_create'] = outcome
        result['root_driver'] = driver
    return result


def updater_failure_summary(value):
    failure = mapping(value)
    result = {'journal': choice(failure.get('journal'), (
        'missing', 'unavailable', 'prepared', 'installing-updater', 'submitting-updater',
        'accepted-updater', 'provisioning', 'complete'), 'unavailable')}
    if result['journal'] == 'accepted-updater':
        terminal = choice(failure.get('journal_terminal'), ('missing', 'unavailable', 'inconsistent', 'matches-acceptance'), None)
        if terminal:
            result['journal_terminal'] = terminal
    for field, allowed in (
            ('boundary', ('preflight', 'apply', 'finish_registration')),
            ('check', ('stock-home-routing', 'recovery-infrastructure', 'baseline-package-bytes',
                       'package-path-metadata', 'install-terminal', 'service-registration'))):
        item = choice(failure.get(field), allowed, None)
        if item is not None:
            result[field] = item
    return result


def product_summary(value):
    value = mapping(value)
    result = {key: choice(value[key], allowed) for key, allowed in
              (('state', STATES), ('stage', STAGES), ('code', CODES)) if key in value}
    for key in ('failure','last_failure'):
        if key in value:
            native = (key == 'failure' and value.get('stage') == 'root-deploy'
                      and value.get('state') == 'recovery_required' and value.get('home_changed') is False)
            result[key] = worker_summary(value[key], native_install=native)
    if 'cleanup_error' in value:
        result['cleanup_error'] = choice(value['cleanup_error'], CLEANUP_ERRORS)
        if result['cleanup_error'] == 'owned-process-still-used':
            from .errors import process_guard_details
            result.update(process_guard_details(value.get('process_guard')))
        if result['cleanup_error'] == 'cleanup-readback-unavailable':
            from .errors import cleanup_readback_details
            result.update(cleanup_readback_details(value.get('cleanup_readback')))
    if 'removal_reason' in value:
        from .recovery_state import REMOVAL_REASONS
        result['removal_reason'] = choice(value['removal_reason'], REMOVAL_REASONS)
    if 'installation' in value:
        installation = mapping(value['installation'])
        result['installation'] = {
            'state': choice(installation.get('state'), STATES),
            'reason': choice(installation.get('reason'), (
                'invalid_snapshot', 'unsupported_device', 'retained_operation',
                'verified_components', 'supported_migration', 'component_mismatch',
                'no_installation', 'verified_clean_removal')),
            **{key: installation[key] for key in
               ('can_install', 'can_maintain', 'clean_removal_verified')
               if type(installation.get(key)) is bool},
        }
    if value.get('protocol')=='clean-removal-v1':
        from .recovery_state import REMOVAL_REASONS
        result['removal_reason']=choice(value.get('reason'),REMOVAL_REASONS)
    if 'resume_reason' in value:
        result['resume_reason']=choice(value['resume_reason'],RECOVERY_REASONS)
    if 'setup_reason' in value:
        result['setup_reason']=choice(value['setup_reason'],RECOVERY_REASONS)
    if 'updater_failure' in value:
        result['updater_failure'] = updater_failure_summary(value['updater_failure'])
    if 'passive' in value:
        passive=mapping(value['passive'])
        result['passive']={'schema':1,**{key:choice(passive[key],allowed) for key,allowed in (
            ('status',('read','missing','unsafe','inconsistent','unavailable','native-previous')),
            ('operation',('consistent-not-admission',)),('worker',('unclassified','exception-recorded','not-applicable')),
            ('python',('system-default-unverified','private-bytes-match-unexecuted'))) if key in passive}}
        from .root_passive import package_evidence
        if facts := package_evidence(passive.get('package_evidence')):
            result['passive']['package_evidence'] = facts
    for key in ('home_changed', 'current', 'can_resume', 'verified'):
        if type(value.get(key)) is bool:
            result[key] = value[key]
    return result


def removal_binding_summary(value):
    from .errors import LOCAL_RECOVERY_REASONS
    value = mapping(value)
    return {
        'capsule': choice(value.get('capsule'), ('verified', 'no-original-install', 'unverified', *LOCAL_RECOVERY_REASONS)),
        'reservation': choice(value.get('reservation'), ('matched', 'absent', 'conflict', 'unverified', 'interrupted')),
    }


def native_root_summary(value):
    from .root_activation_diagnostics import COMPOSITOR_STOPS
    value = mapping(value)
    effective = mapping(value.get('effective', value))
    result = {
        'backend': choice(value.get('backend'), ('c1-native-gate',)),
        'effective_backend': choice(effective.get('effective_backend', effective.get('backend')),
                                    ('c1-native-gate',)),
        'routing': choice(effective.get('routing'), ('compositor-keyfilter-v1',)),
        'state': choice(effective.get('state'), ('stock', 'stopped', 'armed', 'blocked', 'reconnecting')),
        'reason': choice(effective.get('reason'), ('none', *COMPOSITOR_STOPS)),
    }
    for key in ('returnValue', 'stock_verified', 'mounted', 'healthy', 'stopped',
                'filter_installed', 'routing_active', 'guardian_recorded', 'profiles_absent'):
        if type(effective.get(key)) is bool:
            result[key] = effective[key]
    if type(effective.get('guardian_pid')) is int and effective['guardian_pid'] >= 0:
        result['guardian_recorded'] = effective['guardian_pid'] > 1
    if 'profiles' in effective:
        result['profiles_absent'] = effective['profiles'] is None
    return result


def status_summary(value):
    value = mapping(value)
    device = mapping(value.get('device', value))
    result = {}
    if 'removal' in value:
        from .recovery_state import REMOVAL_STAGES, REMOVAL_REASONS
        removal=mapping(value['removal'])
        result['removal']={'state':choice(removal.get('state'),('cleanup-in-progress','verified-clean')),
                           'stage':choice(removal.get('stage'),REMOVAL_STAGES),
                           'reason':choice(removal.get('reason'),REMOVAL_REASONS),
                           'original_outcome':choice(removal.get('original_outcome'),('unknown','complete','recovery_required'))}
        from .recovery_state import catalog_summary, restart_evidence
        if evidence := restart_evidence(removal.get('restart_evidence')):
            result['removal']['restart_evidence'] = evidence
        result['removal'].update(catalog_summary(removal))
    if 'saved_tv_removal' in value:
        from .root_passive import removal_snapshot
        result['saved_tv_removal'] = removal_snapshot(value['saved_tv_removal'])
    if 'removal_binding' in value:
        result['removal_binding'] = removal_binding_summary(value['removal_binding'])
    if 'observer' in device:
        observer=mapping(device['observer'])
        slots=observer.get('slots') if type(observer.get('slots')) is list else []
        result['observer']={'reservation':choice(observer.get('reservation'),('active','prepared','busy','closed','unknown')),
            'configuration':{step:choice(state,('prepared','unknown','complete')) for step,state in mapping(observer.get('configuration')).items()
                             if step in ('files','eim','launch','restore')},
            'slots':[{'submission':choice(mapping(slot).get('submission'),('prepared','claimed-possibly-submitted','sealed')),
                      'terminal':choice(mapping(slot).get('terminal'),('none','success','failure')),
                      'readback':choice(mapping(slot).get('readback'),('not-checked','matches')),
                      'reason':choice(mapping(slot).get('reason'),('malformed-reply','malformed-utf8','oversized-stream',
                          'oversized-reply','too-many-replies','oversized-stderr','observation-timeout','sender-unavailable',
                          'sender-stdin-lost','stream-ended','terminal-persistence-unverified'))} for slot in slots[:5]]}
    if 'cancellation' in value:
        cancellation=mapping(value['cancellation'])
        result['cancellation']={'state':choice(cancellation.get('state'),('blocked','admissible','admitted',
            'remove-observed','cancellation-terminal-pending','cancelled-and-removed')),
            'reason':choice(cancellation.get('reason'),RECOVERY_REASONS)}
    if 'assessment' in value:
        from .recovery_state import assessment_summary
        result['assessment'] = assessment_summary(value['assessment'])
    components = {key: item for key, item in mapping(value.get('components')).items()
                  if key in COMPONENTS.values() and version(item)}
    if 'components' in value:
        result['components'] = components
    apps = device.get('apps')
    if type(apps) is list:
        for app in apps[:4096]:
            app = mapping(app)
            name = COMPONENTS.get(app.get('id')) if type(app.get('id')) is str else None
            if name and version(app.get('version')):
                components[name] = app['version']
        result['components'] = components
    if 'observation_phase' in value:
        result['observation_phase'] = choice(value['observation_phase'], (
            'before-enable', 'after-enable-attempt', 'after-enable-unconfirmed'))
    if 'helper_state' in device:
        result['helper_state'] = choice(device['helper_state'], HELPER_STATES)
    if 'home_input' in device:
        result['home_input'] = choice(device['home_input'], ('orphaned', 'absent', 'unknown'))
    if 'eim_last_input_type' in device:
        result['eim_last_input_type'] = choice(device['eim_last_input_type'], ('mvpd', 'other', 'unknown'))
    for key in ('eim_last_input', 'eim_physical_last_input'):
        if key in device:
            result[key] = choice(device[key], ('cytv-home', 'lg-home', 'other', 'unknown'))
    if 'product' in device:
        result['product'] = product_summary(device['product'])
    if 'deployment_stage' in value or 'deployment_stage' in device:
        result['deployment_stage'] = choice(value.get('deployment_stage', device.get('deployment_stage')),
                                            (*STAGES, *ROOT_SUBMISSION_STAGES))
    if type(value.get('can_resume_root_setup')) is bool:
        result['can_resume_root_setup'] = value['can_resume_root_setup']
    updater = mapping(device.get('system_updater'))
    if updater:
        result['system_updater'] = {key: updater[key] for key in ('present', 'bootstrap_complete', 'disabled') if type(updater.get(key)) is bool}
    runtime = mapping(device.get('result', device))
    for key in ('removed','verified_clean','private_cleanup_verified','legacy_registrations_unverified',
                *RETAINED_DIR_FLAGS):
        if type(value.get(key)) is bool:result[key]=value[key]
    for key in ('guardian_active', 'journal_exists', 'recovery_integrity_verified', 'home_enabled'):
        if type(runtime.get(key)) is bool:
            result[key] = runtime[key]
    if ('native_root' in device or runtime.get('backend') == 'c1-native-gate'
            or mapping(runtime.get('effective')).get('backend') == 'c1-native-gate'):
        result['native_root'] = native_root_summary(device.get('native_root', runtime))
    recovery = mapping(runtime.get('recovery'))
    if type(recovery.get('integrity_verified')) is bool:
        result['recovery_integrity_verified'] = recovery['integrity_verified']
    intent = mapping(runtime.get('intent'))
    if type(intent.get('enabled')) is bool:
        result['home_enabled'] = intent['enabled']
    return result


def storage_shortfalls(value):
    locations = ('/tmp', '/var/lib', '/media/developer/apps', '/media/developer', 'Temporary RAM')
    if not isinstance(value, list) or len(value) > len(locations):
        return {}
    rows = []
    for row in value:
        row = mapping(row)
        location = row.get('location')
        required, available = row.get('required_bytes'), row.get('available_bytes')
        if (location in locations and type(required) is int and type(available) is int
                and 0 <= available < required < 2**63):
            rows.append(dict(location=location, required_bytes=required, available_bytes=available,
                             shortfall_bytes=required - available))
    return {'storage_shortfalls': rows} if rows else {}


def failure_summary(value):
    """Revalidate persisted evidence too; no free-text fields cross this boundary."""
    value = mapping(value)
    result = {'action': choice(value.get('action'), ACTIONS),
              'phase': choice(value.get('phase'), PHASES),
              'reason_code': choice(value.get('reason_code'), REASONS)}
    error_types = ('RootCapabilityError', 'UserError', 'TVStorageShortfall', 'LocalRecoveryError', 'TVCommandError', 'TVRejected', 'LunaReplyUnconfirmed',
                   'PythonCacheError',
                   'PythonPreflightError', 'DeveloperKeyError', 'TVConnectionError',
                   'AuthenticationException', 'BadHostKeyException', 'NoValidConnectionsError',
                   'OSError', 'RuntimeError', 'ValueError', 'TimeoutError', 'Exception')
    result['error_type'] = choice(value.get('error_type'), error_types, 'Exception')
    if result['error_type'] == 'TVStorageShortfall' and result['reason_code'] == 'tv-storage-full':
        from .storage import media_evidence
        result.update(storage_shortfalls(value.get('storage_shortfalls')))
        result.update(media_evidence(value.get('media_blocker'), value.get('media_blocker_detail')))
    if 'guidance' in value:
        from .failure_help import report_summary
        result['guidance'] = report_summary(value['guidance'])
    from .errors import cleanup_inspect_failure_details, cleanup_readback_details, home_conflict_details
    from .errors import process_guard_details
    result.update(process_guard_details(value.get('process_guard')))
    result.update(cleanup_inspect_failure_details(value.get('cleanup_inspect_failure')))
    result.update(cleanup_readback_details(value.get('cleanup_readback')))
    result.update(home_conflict_details(value.get('home_conflict_paths')))
    command = mapping(value.get('ssh_command'))
    if type(command.get('exit_status')) is int:
        if command['exit_status'] == -1 and result['reason_code'] == 'ssh-command-failed':
            result['reason_code'] = 'ssh-exit-status-missing'
        elif 0 <= command['exit_status'] <= 255:
            result['ssh_command'] = {'exit_status': command['exit_status']}
    for key, allowed in ROOT_COMMAND_DETAILS:
        if key in command and type(command[key]) is str and command[key] in allowed:
            result.setdefault('ssh_command', {})[key] = command[key]
    ssh = result.get('ssh_command', {})
    if (ssh.get('root_action'), ssh.get('root_boundary'), ssh.get('exit_status')) == ('enable', 'driver', 1):
        from .root_action_failure import DEADLINE_FRAMES, enable_failure_details
        original = command.get('enable_failure')
        detail = enable_failure_details(original)
        if detail:
            if detail['reason'] == 'observer-not-ready' and 'deadline_frame' in original:
                detail['deadline_frame'] = choice(original['deadline_frame'], DEADLINE_FRAMES)
            ssh['enable_failure'] = detail
    if 'tv' in value:
        result['tv'] = tv_summary(value['tv'])
    if version(value.get('cytv_version')):
        result['cytv_version'] = value['cytv_version']
    timestamp = value.get('timestamp_utc')
    if type(timestamp) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?\+00:00', timestamp):
        result['timestamp_utc'] = timestamp
    luna = mapping(value.get('luna'))
    if luna:
        clean = {'operation': choice(luna.get('operation'), ('package-install', 'package-remove', 'package-status',
                  'helper-disable', 'eim-delete-device', 'application-launch', 'luna-call'), 'luna-call'),
                 'state': choice(luna.get('state'), LUNA_STATES)}
        if 'reason' in luna:
            clean['reason'] = choice(luna.get('reason'), PACKAGE_FAILURE_REASONS)
        if clean['operation'] == 'package-install' and 'component' in luna:
            clean['component'] = choice(luna['component'], (*REMOVAL_COMPONENTS.values(), 'tile'))
        for key in ('error_code', 'details_error_code', 'status_value'):
            item = luna.get(key)
            clean[key] = item if type(item) is int and -(2**31) <= item < 2**31 else None
        clean['return_value'] = luna.get('return_value') if type(luna.get('return_value')) is bool else None
        result['luna'] = clean
    from .errors import PythonCacheError, PythonPreflightError, DeveloperKeyError, TVConnectionError
    if 'python_cache' in value:
        result['python_cache'] = {'reason': PythonCacheError(mapping(value['python_cache']).get('reason')).reason}
    if 'python_runtime' in value:
        data = mapping(value['python_runtime'])
        safe = PythonPreflightError(data.get('reason'), data.get('available_kib'), data.get('required_kib'), data.get('wam_session_kib'))
        result['python_runtime'] = {'reason': safe.reason}
        result['python_runtime'].update({key: getattr(safe, key) for key in ('available_kib', 'required_kib', 'wam_session_kib') if getattr(safe, key) is not None})
    connection = mapping(value.get('connection'))
    if connection.get('protocol') == 'developer-key':
        result['connection'] = {'protocol': 'developer-key', 'reason_code': DeveloperKeyError('', connection.get('reason_code')).reason_code}
    elif connection.get('protocol') == 'ssh':
        from .failure_help import NETWORK_CAUSES
        causes = connection.get('causes')
        result['connection'] = {'protocol': 'ssh', 'causes': sorted({item for item in causes
            if type(item) is str and item in NETWORK_CAUSES}) if type(causes) is list else []}
    elif connection.get('protocol') == 'ssap':
        code = connection.get('close_code')
        safe = TVConnectionError('', close_code=code if type(code) is int else None, reason_code=connection.get('reason_code'))
        result['connection'] = {'protocol': 'ssap', 'reason_code': safe.reason_code, 'close_code': safe.close_code}
    from .errors import root_recovery_details
    recovery = root_recovery_details(value.get('root_recovery'))
    if recovery:
        result['root_recovery'] = recovery
    from .errors import root_driver_details
    driver=root_driver_details(value.get('root_driver'))
    if driver:result['root_driver']=driver
    from .errors import root_beta_repair_details
    for key in ('root_beta_repair_failure', 'root_retained_repair_failure'):
        detail = root_beta_repair_details(value.get(key))
        if detail:
            result[key] = detail
    if 'no_root_cleanup' in value:
        from .errors import no_root_cleanup_details
        result['no_root_cleanup'] = no_root_cleanup_details(value['no_root_cleanup'])
    if 'no_root_observer' in value:
        from .errors import no_root_observer_details
        result['no_root_observer'] = no_root_observer_details(value['no_root_observer'])
    if 'removal_binding' in value:
        result['removal_binding'] = removal_binding_summary(value['removal_binding'])
    if 'local_recovery' in value:
        from .errors import local_recovery_details
        result['local_recovery'] = local_recovery_details(value['local_recovery'])
    if 'checks' in value:
        # Stored projections are id -> status, not UI events.
        result['checks'] = checks_summary({key: {'status': item} for key, item in mapping(value['checks']).items()})
    if 'last_passed_check' in value:
        result['last_passed_check'] = last_passed_check(value)
    if 'status' in value:
        result['status'] = status_summary(value['status'])
    from .contract_events import export_events
    if 'contract_events' in value:
        result['contract_events'] = export_events(value['contract_events'])
    return result


HOMEBREW_REPORT_REASONS = (*CODES, 'unconfirmed', 'homebrew_exec_denied',
    'homebrew_root_required', 'homebrew_timeout', 'homebrew_unreachable', 'homebrew_invalid_reply',
    'installer_unavailable', 'status_unavailable', 'runtime_unconfirmed', 'private_runtime_required',
    'legacy_node_on_computer', 'root_setup_on_computer', 'no_root_setup_on_computer',
    'home_interfaces_unconfirmed', 'existing_installation', 'invalid_snapshot', 'component_mismatch',
    'supported_migration', 'retained_operation', 'unsupported_device', 'worker_snapshot_unavailable',
    'worker_submission_unknown', 'clean_removal_requested', 'tile_home_unavailable',
    'tile_edition_unconfirmed', 'update_service_unavailable')
HOMEBREW_REPORT_PHASES = (*STAGES, 'homebrew-access', 'setup', 'activate', 'recovery', 'inspect',
    'preparing', 'snapshot', 'submitting', 'submitted', 'restore', 'resume-submitted', 'clean-removal-requested',
    'package-remove-submitting', 'root-remove-submitting', 'supervisor-disable', 'supervisor-archive')
HOMEBREW_REPORT_PHASES += ('root-user', 'node-version', 'installer-payload', 'python-runtime',
    'installer-staging', 'product-state', 'home-compatibility', 'install-request', 'install-root',
    'install-updates', 'install-readback', 'activate-home')


def _issue_report_version(value):
    if value.get('frontend') == 'homebrew':
        installer = mapping(mapping(value.get('homebrew')).get('versions')).get('installer')
        if version(installer):
            return installer
    return version(value.get('cytv_version'))


def _issue_pending_detail(value):
    from .errors import local_recovery_details, no_root_observer_details

    observer = no_root_observer_details(value.get('no_root_observer'))
    if observer and 'unknown' not in (observer['command'], observer['failure']):
        detail = observer['failure']
        category = observer.get('observer_reason', 'unknown')
        if category != 'unknown':
            detail += ', ' + category
        return f"No-root observer {observer['command']} ({detail})"

    local_reason = local_recovery_details(value.get('local_recovery'))['reason']
    if local_reason != 'unknown':
        return f'Local recovery ({local_reason})'
    return None


def _issue_observation(value):
    from .failure_help import report_summary

    value = mapping(value)
    is_homebrew = value.get('schema') == 1 and value.get('frontend') == 'homebrew'
    reasons = (*REASONS, *HOMEBREW_REPORT_REASONS) if is_homebrew else REASONS
    phases = (*PHASES, *HOMEBREW_REPORT_PHASES) if is_homebrew else PHASES
    reason = choice(value.get('reason_code'), reasons)
    if reason in ('unknown', 'user-error'):
        package_reason = choice(mapping(value.get('luna')).get('reason'), PACKAGE_FAILURE_REASONS)
        guidance = report_summary(value.get('guidance'))['code']
        if package_reason != 'unknown':
            reason = package_reason
        else:
            reason = 'unknown' if guidance in ('pending-operation', 'no-root-recovery') else guidance
    if (reason == 'unknown' and value.get('error_type', '') is None and
            (value.get('action'), value.get('phase')) in
            (('doctor', 'doctor-complete'), ('install', 'install-complete'))):
        reason = ('home-button-check-failed' if value['action'] == 'install'
                  and mapping(value.get('checks')).get('home-button') == 'fail' else 'none')
    exit_status = mapping(value.get('ssh_command')).get('exit_status')
    if reason == 'ssh-command-failed' and type(exit_status) is int and exit_status == -1:
        reason = 'ssh-exit-status-missing'
    detail = _issue_pending_detail(value) if reason == 'pending-operation' else None
    if reason == 'root-requirements':
        from .checks import PYTHON_REQUIREMENTS
        if any(mapping(value.get('checks')).get(name) == 'fail' for name in PYTHON_REQUIREMENTS):
            detail = 'TV Python runtime check failed'
    return {'action': choice(value.get('action'), PENDING_ACTIONS),
            'phase': choice(value.get('phase'), phases),
            'reason': reason,
            'detail': detail}


def _issue_verified_outcome(value, current, last_check):
    status = mapping(value.get('status'))
    if status.get('verified_clean') is True and status.get('removed') is True:
        return 'Clean Your TV removal verified'
    if (current['action'] == 'install' and current['phase'] == 'install-complete'
            and current['reason'] in ('none', 'home-button-check-failed')):
        return 'Installation completed'
    if mapping(value.get('activation_recovery')).get('lg_home') == 'verified':
        return 'LG Home restoration verified'
    for assessment in (mapping(status.get('assessment')), mapping(value.get('recovery'))):
        state, reason = assessment.get('state'), assessment.get('reason')
        if state == 'terminal-verified' and reason == 'removal-verified':
            return 'Clean Your TV removal verified'
        if state == 'terminal-verified' and reason == 'activation-verified':
            return 'Root activation verified'
        if state == 'product-ready' and reason == 'final-readback-verified':
            return 'Installation readback verified'
        if state == 'setup-ready' and reason == 'packages-verified':
            return 'Installed packages verified'
    if current['action'] == 'doctor' and current['phase'] == 'doctor-complete' and current['reason'] == 'none':
        return 'Doctor completed'
    if last_check == 'ssh':
        return 'SSH connection and sign-in verified'
    if last_check != 'unknown':
        return last_check + ' check passed'
    return None


def last_passed_check(value):
    from .checks import LABELS
    checks = mapping(value.get('checks'))
    passed = [name for name in LABELS if name != 'python-runtime' and checks.get(name) == 'pass']
    if 'last_passed_check' in value:
        return choice(value['last_passed_check'], passed)
    # Older reports have statuses in display order. Only one pass is unambiguous.
    return passed[0] if len(passed) == 1 else 'unknown'


def issue_summary(value):
    """Describe the selected report. Retained failures explain its history only."""
    from .checks import LABELS
    value = mapping(value)
    current = _issue_observation(value)
    if (value.get('frontend') == 'desktop' and current['phase'] == 'select-tv'
            and current['reason'] == 'unknown' and value.get('error_type') == 'LocalRecoveryError'
            and mapping(value.get('local_recovery')).get('reason') == 'profile-access'):
        current['reason'] = 'profile-access'
    pending = mapping(value.get('pending'))
    # A successful Status exchange can still leave the saved request unverified.
    # Keep the initiating failure in history, including any earlier upload timeout.
    product = mapping(mapping(value.get('status')).get('product'))
    if (current['action'] == 'status' and current['reason'] == 'unknown' and value.get('error_type') is None
            and value.get('edition') == 'root' and value.get('root_variant') != 'node012-beta'
            and pending.get('action') == 'install' and pending.get('stage') == 'coordinator-submitted'
            and mapping(value.get('recovery')).get('reason') == 'observation-unverified'
            and product.get('stage') == 'blocked' and product.get('can_resume') is False
            and mapping(product.get('passive')).get('status') in ('missing', 'unsafe', 'inconsistent', 'unavailable')):
        current['reason'] = 'root-operation-unconfirmed'
    first = mapping(value.get('first_failure'))
    previous = mapping(value.get('previous_attempt_failure'))
    goal = current['action']
    if goal in ('doctor', 'recover', 'status'):
        if pending:
            goal = choice(pending.get('action'), PENDING_ACTIONS)
        elif mapping(value.get('removal')):
            goal = 'uninstall'
        elif first:
            goal = _issue_observation(first)['action']
        elif goal == 'doctor' and previous.get('action') == 'install':
            goal = 'install'

    intermediate = value.get('intermediate_failures')
    history = []
    for failure in [first, *(intermediate[:16] if type(intermediate) is list else []), previous]:
        if not mapping(failure):
            continue
        observed = _issue_observation(failure)
        if observed == current and failure.get('timestamp_utc') == value.get('timestamp_utc'):
            continue
        if observed not in history:
            history.append(observed)
    checks = mapping(value.get('checks'))
    last_check = last_passed_check(value)
    return {
        **current, 'goal': goal,
        'edition': choice(value.get('edition'), ('no-root', 'root')),
        'version': _issue_report_version(value),
        'outcome': _issue_verified_outcome(value, current, last_check) or 'unknown',
        'last_passed_check': last_check,
        'failed_checks': [name for name in LABELS if checks.get(name) == 'fail'],
        'home_check_failed': current['reason'] == 'home-button-check-failed',
        'history': history,
    }


def read_record(path):
    if path.is_symlink():
        raise ValueError('Indirect diagnostic record')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 65536:
            raise ValueError('Invalid diagnostic record')
        if os.name != 'nt' and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
            raise ValueError('Untrusted diagnostic record')
        value = json.loads(stream.read(65537))
        if type(value) is not dict:
            raise ValueError('Invalid diagnostic record')
        return value


@contextmanager
def operation_context(store, profile):
    """Snapshot while the normal TV lock is held, before another session can start."""
    store.diagnostic_created = None
    store.diagnostic_removal = None
    from .contract_events import Recorder, current_recorder, merge_events
    recorder = Recorder()
    token = current_recorder.set(recorder)
    try:
        yield
    except BaseException as error:
        store.contract_events = merge_events(getattr(error, 'contract_events', []), recorder.snapshot()['events'])
        raise
    else:
        store.contract_events = merge_events(recorder.snapshot()['events'])
    finally:
        current_recorder.reset(token)
        try:
            store.diagnostic_pending = store.pending(profile)
        except (OSError, ValueError):
            store.diagnostic_pending = {'action': 'unknown', 'stage': 'unknown'}


def _write_first_failure(path, report):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    with os.fdopen(fd, 'wb') as stream:
        stream.write(json.dumps(failure_summary(report)).encode())
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def record_first_failure(store, profile, pending, report):
    """Retain an observed failure before independent work can also fail."""
    identifier = pending.get('diagnostic_id')
    if type(identifier) is str and re.fullmatch(r'[a-f0-9]{32}', identifier):
        try:
            directory = store.device_dir(profile) / 'diagnostic-failures'
            if not directory.is_symlink():
                directory.mkdir(mode=0o700, exist_ok=True)
                _write_first_failure(directory / (identifier + '.json'), report)
        except (OSError, ValueError, TypeError):
            pass  # Diagnostics cannot stop an independent removal request.


def history(report, store, profile, error, pending, *, create=True):
    result = {'first_failure': None, 'failure_history': 'not-recorded'}
    if not profile:
        return result
    try:
        directory = store.device_path(profile) / 'diagnostic-failures'
        if directory.is_symlink():
            raise ValueError('Indirect diagnostic directory')
        identifier = mapping(pending).get('diagnostic_id')
        if type(identifier) is str and re.fullmatch(r'[a-f0-9]{32}', identifier):
            path = directory / (identifier + '.json')
            if (create and error is not None and getattr(store, 'diagnostic_created', None) == identifier
                    and report['action'] == getattr(store, 'diagnostic_action', None)):
                directory.mkdir(parents=True, mode=0o700, exist_ok=True)
                _write_first_failure(path, report)
            if path.exists() or path.is_symlink():
                result['first_failure'] = failure_summary(read_record(path))
                result['failure_history'] = 'recorded'
            if mapping(pending).get('recovery_protocol')=='clean-removal-v1' and ('previous' in pending or 'original_receipt' in pending):
                # A prior failure in this cleanup is separate from the
                # original install's cause and from the current report.
                cleanup_failure = result['first_failure']
                current = failure_summary(report) if error is not None else {}
                identity = ('action', 'phase', 'reason_code', 'error_type', 'luna')
                if cleanup_failure and any(cleanup_failure.get(key) != current.get(key) for key in identity):
                    result['intermediate_failures'] = [cleanup_failure]
                result.update(first_failure=None,failure_history='not-recorded')
                def previous(value):
                    original=value.get('previous')
                    if original is None and 'original_receipt' in value:
                        removal=value.get('removal_operation')
                        expected='removal-original-'+removal+'.json' if type(removal) is str and re.fullmatch('[a-f0-9]{32}',removal) else None
                        if value.get('recovery_protocol')!='clean-removal-v1' or not expected or value['original_receipt']!=expected:
                            raise ValueError('Invalid original receipt')
                        original=read_record(store.device_path(profile)/expected)
                    return original
                original=previous(pending)
                records={}
                for _ in range(16):
                    if type(original) is not dict:break
                    # Only this oldest visited operation can supply its cause.
                    # Missing older history must never inherit a wrapper error.
                    result.update(first_failure=None,failure_history='not-recorded')
                    prior=original.get('diagnostic_id')
                    if type(prior) is str and re.fullmatch('[a-f0-9]{32}',prior):
                        if prior not in records:
                            saved=directory/(prior+'.json')
                            records[prior]=failure_summary(read_record(saved)) if saved.exists() or saved.is_symlink() else None
                        if records[prior] is not None:
                            result['first_failure']=records[prior]
                            result['failure_history']='recorded'
                    original=previous(original)
                if type(original) is dict:
                    result.update(first_failure=None,failure_history='unavailable')
                elif records and type(prior) is str:
                    records.pop(prior,None)  # The original is not an intermediate failure.
                intermediate=[value for value in records.values() if value is not None]
                if intermediate:result.setdefault('intermediate_failures', []).extend(intermediate)
        elif not pending:
            path = directory / 'previous-attempt.json'
            if create and error is not None and report['action'] == 'install':
                private_write(path, json.dumps(failure_summary(report)).encode())
            if path.exists() or path.is_symlink():
                result['previous_attempt_failure'] = failure_summary(read_record(path))
    except (OSError, ValueError, TypeError):
        result['failure_history'] = 'unavailable'
    return result


def clear_previous_attempt(store, profile):
    try:
        directory = store.device_dir(profile) / 'diagnostic-failures'
        if not directory.is_symlink():
            (directory / 'previous-attempt.json').unlink(missing_ok=True)
    except OSError:
        pass  # Diagnostic bookkeeping must not change an operation's outcome.


def collect_contract_events(remote, info):
    """Existing authorized SSH read probe; never starts Helper or exports loglines."""
    info.update(contract_events=[], contract_telemetry='unavailable')
    try:
        from .tv_sources import node_adapter
        from .contract_events import export_events
        import shlex
        source = node_adapter('state-permissions',
            "process.stdout.write(JSON.stringify(contract.readLogEvents('/media/developer/apps/usr/palm/applications/com.local.nativehome/state')));")
        # Same Node selection used by the existing trusted storage/read adapters.
        command = "unset NODE_OPTIONS NODE_PATH && /usr/bin/node -e " + shlex.quote(source)
        raw = remote.run(command, timeout=10)
        if type(raw) is not str or len(raw.encode()) > 16480: return
        value = json.loads(raw)
        if (type(value) is dict and set(value) == {'schema','telemetry','events'}
                and type(value['schema']) is int and value['schema'] == 1
                and value['telemetry'] in ('read','legacy','unavailable')):
            clean = export_events(value['events'], strict=True)
            if type(value['events']) is list and len(clean) == len(value['events']):
                info.update(contract_events=clean, contract_telemetry=value['telemetry'])
    except Exception:
        pass
