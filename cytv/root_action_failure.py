"""Fixed advice from fresh activation observations, never recovery authority."""
from .errors import TVCommandError


ACTIVATION_DETAILS = {
    'transaction-mismatch': 'The Home input monitor belongs to a different startup attempt.',
    'binding-restored': 'Home routing for this startup attempt has already been restored.',
    'generation-mismatch': 'Home control changed after this startup attempt began.',
    'token-mismatch': 'The Home input monitor no longer matches the saved startup attempt.',
    'boot-mismatch': 'The TV restarted after this startup attempt was created.',
    'phase-inactive': 'Home control is no longer active for this startup attempt.',
    'failsafe-present': 'The TV safety stop is active, so Home control was refused.',
}
ACTIVATION_CODES = tuple('root-activation-' + reason for reason in ACTIVATION_DETAILS)


# Keep the host projection independent of the installed TV code.
ENABLE_REASONS = (
    'candidate-readback-mismatch', 'default-apps-mismatch', 'home-not-effective',
    'stock-baseline-unverified', 'previous-not-restored', 'candidate-conflict', 'home-unavailable',
    'home-category-missing', 'registration-mismatch', 'guardian-not-ready', 'guardian-expired',
    'observer-exited', 'observer-not-ready', 'input-heartbeat-invalid', 'input-heartbeat-timeout',
    'guard-deadline', 'rollback-deadline', 'authority-revoked', 'binding-inactive',
    'intent-not-disabled', 'stale-operation', 'update-pending', 'helper-active',
    'provision-required', 'provision-incomplete', 'home-read-invalid', 'luna-invalid',
    'luna-oversized', 'product-pending', 'external-home', 'transaction-mismatch', 'binding-restored',
    'generation-mismatch', 'token-mismatch', 'boot-mismatch', 'phase-inactive', 'failsafe-present',
    'luna-rejected', 'timeout', 'runtime-error', 'driver-error', 'child-no-diagnostic',
)
ENABLE_FILES = (
    'deploy.py', 'cli.py', 'device_adapter.py', 'intent_runtime.py', 'provision.py',
    'helper_bridge.py', 'persistent_health.py', 'persistent_recovery.py', 'persistent_lifecycle.py',
    'persistent_store.py', 'persistent_lease.py', 'bounded_profile_trial.py', 'profile_plan.py',
    'profile_recovery.py', 'staged_publication.py', 'emergency_trial.py', 'update_guard.py',
    'transport.py', 'python_binding.py', 'c1_gate.py', 'c1_keyfilter.py',
)
ENABLE_TYPES = (
    'ValueError', 'RuntimeError', 'KeyError', 'TypeError', 'OSError', 'FileNotFoundError',
    'PermissionError', 'BlockingIOError', 'FileExistsError', 'TimeoutError', 'TimeoutExpired',
    'CalledProcessError', 'HealthContextError', 'ProductPending', 'ExternalHomeLocked', 'unknown',
)


DEADLINE_FRAMES = ('wait', 'late-ping')


def enable_failure_details(value):
    """Project only fixed categories and one project callsite."""
    if (not isinstance(value, dict) or value.get('reason') not in ENABLE_REASONS
            or value.get('exception_type') not in ENABLE_TYPES):
        return {}
    result = {'reason': value['reason'], 'exception_type': value['exception_type']}
    line = value.get('line')
    if value.get('file') in ENABLE_FILES and type(line) is int and 1 <= line <= 10000:
        result.update(file=value['file'], line=line)
    number = value.get('errno')
    if type(number) is int and 0 <= number <= 4095:
        result['errno'] = number
    return result


def apply_activation_reason(error, tv_info):
    """Enrich the same command error; history and connection/storage errors win."""
    if not isinstance(error, TVCommandError) or error.reason_code != 'user-error':
        return
    if not isinstance(tv_info, dict):
        return
    snapshot = tv_info.get('root_diagnostics')
    log = snapshot.get('health_log') if isinstance(snapshot, dict) else None
    if not isinstance(log, dict) or log.get('status') != 'read' or log.get('scope') != 'since-enable':
        return
    reason = log.get('health_refusal')
    if isinstance(reason, str) and reason in ACTIVATION_DETAILS:
        error.reason_code = 'root-activation-' + reason
