"""Issue-ready diagnostics built from allowlisted metadata, never raw logs."""
from datetime import datetime, timezone
import errno
import json
from pathlib import Path
import platform
import traceback
import time
import re
import uuid
from urllib.parse import urlencode

from . import __version__, debloat, diagnostic_context as context
from .storage import TVStorageShortfall, media_evidence, media_messages
from .state import private_write
from .terminal import console
from .errors import TVConnectionError, DeveloperKeyError, UserError, TVCommandError, TVRejected, PythonPreflightError, PythonCacheError, connection_interrupted, root_recovery_details

ISSUE_URL = 'https://github.com/Razdva122/clean-your-tv-lg-webos/issues/new?template=cytv.yml'
KERNEL_ARCHES = context.KERNEL_ARCHES
ROOT_REQUIREMENTS = context.ROOT_REQUIREMENTS


def create_report(store, action, profile, phase, error=None, tv_info=None, *, checks=None, status=None, present_recovery=None):
    pending = store.diagnostic_pending if hasattr(store, 'diagnostic_pending') else store.pending(profile) if profile else None
    from .checks import CheckList
    checklist = checks if isinstance(checks, CheckList) else None
    report = {
        'schema': 1, 'cytv_version': __version__,
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'desktop': {'os': platform.system(), 'architecture': platform.machine(), 'python': platform.python_version()},
        'frontend': context.choice(context.mapping(tv_info).get('frontend'),('console','desktop','android')),
        'action': action, 'edition': profile.get('edition') if profile else None,
        'phase': phase,
        'error_type': type(error).__name__ if error else None,
        'pending': {'action': context.choice(pending.get('action'), context.PENDING_ACTIONS),
                    'stage': context.choice(pending.get('stage'), (*context.STAGES, 'enable', 'setup', 'verify', 'upload', 'removing', 'stop-helper'))} if pending else None,
        'trace': [{'file': Path(frame.filename).name, 'function': frame.name, 'line': frame.lineno}
                  for frame in traceback.extract_tb(error.__traceback__)[-12:]] if error else [],
        'tv': context.tv_summary(tv_info),
        'checks': context.checks_summary(checklist.results if checklist else checks),
        'privacy': 'No addresses, SSH identities, exception text, credentials, app inventory, environment or raw TV logs are collected.',
    }
    if isinstance(error, TVStorageShortfall):
        report.update(context.storage_shortfalls(error.measurements))
        report.update(media_evidence(error.media_blocker, error.media_blocker_detail))
    if checklist:
        report['last_passed_check'] = next((name for name in reversed(checklist.passed_checks)
                                            if report['checks'].get(name) == 'pass'), 'unknown')
    if action in ('install', 'debloat'):
        events = context.mapping(context.mapping(tv_info).get('debloat'))
        results = {key: context.choice(events.get(key), debloat.DIAGNOSTIC_RESULTS, None)
                   for key in debloat.SETTINGS}
        results = {key: outcome for key, outcome in results.items() if outcome is not None}
        if results:
            report['debloat'] = results
    if profile:
        if profile.get('root_variant') == 'node012-beta':
            report['root_variant'] = 'node012-beta'
        if profile.get('connection') == 'root-ssh':
            report['connection_mode'] = 'root-ssh'
    from .recovery_state import report_summary
    if pending and pending.get('activation_restore') in ('verified', 'unverified'):
        report['activation_recovery'] = {'lg_home':pending['activation_restore'],
                                         'retry_required':pending.get('activation_restore_pending') is True}
    partial = context.mapping(tv_info).get('partial_profile_observation') is True
    removal = None
    if profile and not partial:
        report['recovery'] = report_summary(profile, pending, status)
        removal = pending or (getattr(store, 'diagnostic_removal', None)
                              if action in ('uninstall', 'recover') else None)
    if removal and removal.get('recovery_protocol')=='clean-removal-v1':
        from .recovery_state import removal_summary
        report['removal']=removal_summary(removal)
        # Only this successful observation may promote the saved summary. Retained
        # receipts alone still require readback and never authorize more effects.
        current = context.mapping(status)
        if (pending is None and error is None and action in ('uninstall', 'recover')
                and removal.get('stage') == 'verified-clean'
                and removal.get('removal_reason') == 'removal-verified'
                and all(current.get(key) is True for key in
                        ('removed', 'verified_clean', 'private_cleanup_verified'))
                and current.get('restart_required') is not True):
            report['removal'].update(state='verified-clean', reason='removal-verified')
    from .failure_help import for_error, report_summary, network_failure_causes
    help = for_error(error, phase, profile, pending)
    if help:
        report['guidance'] = report_summary(help)
    reason = getattr(error, 'reason_code', 'unknown')
    if isinstance(error, TVCommandError):
        reason = error.diagnostic_reason
    elif type(error).__name__ in ('NoValidConnectionsError', 'AuthenticationException', 'BadHostKeyException', 'ImportError'):
        reason = {'NoValidConnectionsError': 'ssh-unreachable', 'AuthenticationException': 'ssh-authentication',
                  'BadHostKeyException': 'ssh-identity-changed', 'ImportError': 'host-runtime'}[type(error).__name__]
    if phase == 'ssh-connect' and help and help['code'] in ('ssh-unreachable', 'ssh-access-denied', 'ssh-refused', 'ssh-timeout'):
        reason = help['code']
        report['connection'] = {'protocol': 'ssh', 'causes': network_failure_causes(error)}
    report['reason_code'] = context.choice(reason, context.REASONS)
    if status is not None:
        report['status'] = context.status_summary(status)
        # A saved report may be generated after the host has changed operations.
        product = report['status'].get('product', {})
        driver = product.get('failure', {}).get('root_driver', {})
        if 'activity_create' in driver:
            from .root_passive import is_native_pending
            observed = context.mapping(context.mapping(status).get('device')).get('product')
            if (not is_native_pending(context.mapping(pending))
                    or context.mapping(observed).get('operation') != pending['product_operation']):
                driver.pop('activity_create')
    if isinstance(error, TVConnectionError):
        report['connection'] = {'protocol': 'ssap', 'close_code': error.close_code, 'reason_code': error.reason_code}
    if isinstance(error, DeveloperKeyError):
        report['connection'] = {'protocol': 'developer-key', 'reason_code': error.reason_code}
    if (action == 'install' and phase == 'install-root' and report['edition'] == 'root'
            and report['reason_code'] == 'operation-timeout'
            and getattr(error, 'root_boundary', None) in context.ROOT_UPLOAD_BOUNDARIES):
        report['ssh_command'] = {'root_action': 'install', 'root_boundary': error.root_boundary}
    if isinstance(error, TVCommandError):
        report['ssh_command'] = {}
        if error.exit_status != -1:
            report['ssh_command']['exit_status'] = error.exit_status
        for key, allowed in context.ROOT_COMMAND_DETAILS:
            value = getattr(error, key, None)
            if isinstance(value, str) and value in allowed:
                report['ssh_command'][key] = value
        if (error.exit_status == -1 and report['pending']
                and report['pending']['action'] == 'uninstall'
                and report['ssh_command'].get('root_action') == 'clean-remove'
                and report['ssh_command'].get('root_boundary') == 'driver'):
            report['pending'].update(stage_source='installer-checkpoint', current_tv_stage='unknown')
        if getattr(error, 'root_enable_failure', None):
            report['ssh_command']['enable_failure'] = error.root_enable_failure
        recovery = root_recovery_details(getattr(error, 'root_recovery', None))
        if recovery: report['root_recovery'] = recovery
        from .errors import root_driver_details
        driver=root_driver_details(getattr(error,'root_driver',None))
        if driver:report['root_driver']=driver
    from .errors import root_beta_repair_details
    for key in ('root_beta_repair_failure', 'root_retained_repair_failure'):
        detail = root_beta_repair_details(getattr(error, key, None))
        if detail:
            report[key] = detail
    if action == phase == 'home-diagnostics':
        stage = context.choice(getattr(error, 'home_diagnostic_stage', None),
                               ('start-upload', 'log-read', 'start-unacknowledged'), None)
        if stage:
            from .home_scenarios import SCENARIOS
            report['helper_diagnostics'] = {'failure_stage': stage}
            scenario = context.choice(getattr(error, 'home_diagnostic_scenario', None), SCENARIOS, None)
            if scenario:
                report['helper_diagnostics']['scenario'] = scenario
            if hasattr(error, 'home_startup_observation'):
                from .helper_startup import summary
                report['helper_diagnostics']['startup'] = summary(error.home_startup_observation)
            if stage == 'start-upload':
                report['helper_diagnostics']['state_directory'] = context.choice(
                    getattr(error, 'home_diagnostic_directory', None),
                    ('unavailable', 'access-denied', 'access-available'))
    from .errors import cleanup_inspect_failure_details, cleanup_readback_details, home_conflict_details
    from .errors import process_guard_details
    report.update(process_guard_details(getattr(error, 'process_guard', None)))
    report.update(cleanup_inspect_failure_details(getattr(error, 'cleanup_inspect_failure', None)))
    report.update(cleanup_readback_details(getattr(error, 'cleanup_readback', None)))
    report.update(home_conflict_details(getattr(error, 'home_conflict_paths', None)))
    if hasattr(error, 'no_root_cleanup'):
        from .errors import no_root_cleanup_details
        report['no_root_cleanup'] = no_root_cleanup_details(error.no_root_cleanup)
    if hasattr(error, 'no_root_observer'):
        report['no_root_observer'] = getattr(error, 'no_root_observer')
    if hasattr(error, 'removal_binding'):
        report['removal_binding'] = context.removal_binding_summary(error.removal_binding)
    if hasattr(error, 'local_recovery'):
        from .errors import local_recovery_details
        report['local_recovery'] = local_recovery_details(error.local_recovery)
    if isinstance(error, TVRejected):
        report['luna'] = error.luna
    if isinstance(error, PythonCacheError):
        report['python_cache'] = {'reason': PythonCacheError(error.reason).reason}
    if isinstance(error, PythonPreflightError):
        safe = PythonPreflightError(error.reason, error.available_kib, error.required_kib, error.wam_session_kib)
        report['python_runtime'] = {'reason': safe.reason}
        report['python_runtime'].update({key: getattr(safe, key) for key in
            ('available_kib', 'required_kib', 'wam_session_kib') if getattr(safe, key) is not None})
    if error is not None:
        safe_error = context.failure_summary(report)
        for key in ('luna', 'connection', 'ssh_command', 'python_cache', 'python_runtime', 'root_recovery', 'root_driver', 'no_root_observer', 'no_root_cleanup', 'local_recovery', 'removal_binding'):
            if key in report:
                report[key] = safe_error.get(key, {})
    from .contract_events import merge_events
    from .recovery_state import observation_diagnostics
    report['contract_events'] = merge_events(getattr(error, 'contract_events', []),
        getattr(store, 'contract_events', []), context.mapping(tv_info).get('contract_events', []),
        observation_diagnostics(status))
    report['contract_telemetry'] = context.choice(context.mapping(tv_info).get('contract_telemetry'),
        ('read', 'legacy', 'unavailable'), 'unavailable')
    report.update(context.history(report, store, profile, error, removal or pending, create=not partial))
    if error is not None and action in ('recover', 'status', 'doctor'):
        report['observation_failure'] = context.failure_summary(report)
    # One report-wide first-cause + recent window, including retained and optional
    # observation records. History on disk retains its full original projection.
    containers = [context.mapping(report.get('first_failure')),
                  context.mapping(report.get('previous_attempt_failure')),
                  *report.get('intermediate_failures', []), report,
                  context.mapping(report.get('observation_failure'))]
    # Reconcile counts only inside the current operation above. Retained records
    # own their count/timestamps; equal violation identity is not equal evidence
    # from another operation. Exact copies still occupy one exported location.
    from .contract_events import export_events
    selected = []
    for item in containers:
        for event in export_events(item.get('contract_events', [])):
            if event not in selected:
                selected.append(event)
                while (len(selected) > 32 or
                       len(json.dumps(selected, separators=(',', ':')).encode()) > 16200):
                    del selected[1]
    for item in containers:
        if 'contract_events' not in item: continue
        own = []
        for event in item['contract_events']:
            if event in selected:
                own.append(event)
                selected.remove(event)
        item['contract_events'] = own
    from . import recovery_evidence
    facts = None
    if profile and not partial:
        facts = recovery_evidence.summary(profile, pending, status, tv_info, report['recovery'],
            reason=report['reason_code'], failed=error is not None, update=action == 'recover-root-update',
            removal=report.get('removal'), public_status=report.get('status'),
            cleanup_readback=report.get('cleanup_readback'))
    if facts:
        report['recovery_evidence'] = facts
    if present_recovery is not None:
        present_recovery(facts)
    path = store.root / 'reports' / ('diagnostic-' + uuid.uuid4().hex[:12] + '.json')
    private_write(path, json.dumps(report, indent=2).encode())
    return path


def _helper_issue_lines(capture):
    """Summarize only the selected recording. No app IDs or raw log values."""
    from .home_scenarios import AUDIO, BACK_SCREENS, SCENARIOS
    from .outcomes import HOME_RESULTS
    capture = context.mapping(capture)
    scenario = context.choice(capture.get('scenario'), SCENARIOS, None)
    if not scenario:
        return []
    lines = ['Helper scenario: ' + scenario]
    if type(capture.get('complete')) is bool:
        lines.append('Recording: ' + ('complete' if capture['complete'] else 'incomplete'))
    if scenario == 'back-exit':
        lines.append('Screen after Back: ' + context.choice(capture.get('screen_after_back'), BACK_SCREENS))
    else:
        lines.append('Home destination: ' + context.choice(capture.get('home_destination'), HOME_RESULTS))
        if scenario == 'background-audio':
            lines.append('Audio under Home: ' + context.choice(capture.get('full_screen_audio'), AUDIO))
    records = capture.get('records')
    if isinstance(records, list) and records:
        counts = dict.fromkeys(('home', 'launch-request', 'launch-result', 'launch-timeout', 'ir-home-unconfirmed'), 0)
        for record in records:
            trigger = context.choice(context.mapping(record).get('trigger'), counts, None)
            if trigger:
                counts[trigger] += 1
        lines.append('Recorded events: ' + ', '.join(f'{name}={count}' for name, count in counts.items()))
    return lines


def _shell_issue_probe(report, summary):
    """A failed check alone can also mean the SSH command was interrupted."""
    checks = context.mapping(report.get('checks'))
    tv = context.mapping(report.get('tv'))
    abi = context.choice(tv.get('userland_abi'), ('arm64', 'other', 'unknown'), None)
    if (summary['edition'] == 'no-root' and summary['reason'] == 'unknown'
            and (summary['action'], summary['phase']) in (('install', 'inspect-installation'), ('doctor', 'preflight'))
            and report.get('error_type') == 'UserError' and report.get('reason_code') == 'user-error'
            and checks.get('ssh') == 'pass' and checks.get('architecture') == 'fail'
            and tv.get('arm32_supported') is False and abi is not None):
        kernel = context.choice(tv.get('kernel_arch'), KERNEL_ARCHES)
        return kernel, abi


def issue_draft(report):
    """Return a title and editable plain text from a local diagnostic export."""
    from .checks import LABELS
    summary = context.issue_summary(report)
    edition = {'no-root': 'No-root', 'root': 'Root'}.get(summary['edition'], 'unknown')
    action, phase, reason = (summary[key] for key in ('action', 'phase', 'reason'))
    shell_probe = _shell_issue_probe(context.mapping(report), summary)
    if shell_probe:
        kernel, abi = shell_probe
        reason = 'shell-abi-unconfirmed' if abi == 'unknown' else 'shell-elf-not-arm32'
    subject = action.replace('-', ' ') if action != 'unknown' else 'Installer'
    if edition != 'unknown':
        subject = edition + ' ' + subject
    detail = phase if phase not in (action, 'unknown') else reason
    if detail != 'unknown':
        subject += ': ' + detail.replace('-', ' ').replace('_', ' ').lower()
        if reason not in (detail, 'unknown', 'none', 'home-button-check-failed'):
            subject += ' (' + reason.replace('-', ' ').replace('_', ' ').lower() + ')'
    if reason == 'root-requirements' and summary['detail']:
        subject += ' — ' + summary['detail']

    lines = [
        'Goal: ' + summary['goal'],
        'Observed operation: ' + action,
        'Edition: ' + edition,
        'Installer version: ' + (summary['version'] or 'unknown'),
        'Observed phase: ' + phase,
        'Reason: ' + reason,
        'Last passed check: ' + summary['last_passed_check'],
        'Last verified outcome: ' + summary['outcome'],
    ]
    if action == 'home-diagnostics' and summary['edition'] == 'no-root':
        lines.extend(_helper_issue_lines(report.get('helper_diagnostics')))
    if action in ('uninstall', 'status', 'recover') and summary['edition'] == 'root':
        product = context.mapping(context.mapping(report.get('status')).get('product'))
        for key in ('failure', 'last_failure'):
            failure = context.worker_summary(product.get(key))
            close = failure.get('cleanup_probe', {}).get('close_result')
            if close:
                lines.append(f'Recorded Root window close ({key}): {close}')
    if reason == 'tv-storage-full' and report.get('error_type') == 'TVStorageShortfall':
        from .storage import mib
        lines.extend(media_messages(report.get('media_blocker'), report.get('media_blocker_detail')))
        for row in context.storage_shortfalls(report.get('storage_shortfalls')).get('storage_shortfalls', []):
            lines.append(f"Storage shortfall ({row['location']}): {mib(row['shortfall_bytes'])} MiB")
    if summary['failed_checks']:
        lines.append('Failed checks: ' + ', '.join(LABELS[name] for name in summary['failed_checks']))
    if shell_probe:
        lines.extend(['Kernel architecture: ' + kernel, '/bin/sh ABI: ' + abi])
    if summary['detail']:
        lines.append('Failure detail: ' + summary['detail'])
    if summary['home_check_failed']:
        subject += ' (home button check failed)'
        lines.append('Home button check: failed')
    for item in summary['history']:
        observation = item['action'] + ' at ' + item['phase']
        if item['reason'] != 'unknown':
            observation += ' (' + item['reason'] + ')'
        if item['detail']:
            observation += '. ' + item['detail']
        lines.append('Earlier failure: ' + observation)
    return {'title': '[cytv] ' + subject, 'body': '\n'.join(lines)}


def result_observation(report):
    from .checks import LABELS
    from .i18n import translate as tr
    summary = context.issue_summary(report)
    check = LABELS.get(summary['last_passed_check'], 'Unknown')
    if summary['last_passed_check'] == 'node-version' and context.mapping(report).get('root_variant') == 'node012-beta':
        check = 'TV Node.js 0.12.2'
    reason = summary['reason']
    # Describe what the current recording observed. A saved relay exit may be older.
    recording = context.mapping(context.mapping(report).get('helper_diagnostics'))
    if (summary['action'] == summary['phase'] == 'home-diagnostics'
            and recording.get('failure_stage') == 'start-unacknowledged' and reason == 'unknown'):
        reason = tr('Recording start unconfirmed')
        startup = context.mapping(recording.get('startup'))
        if startup.get('state') in ('failed', 'stopped') and startup.get('controller_running') is False:
            reason = tr('Recording start unconfirmed. Home Helper was not running when checked')
    if reason == 'root-requirements' and summary['detail']:
        reason += ' (' + tr(summary['detail']) + ')'
    return tr('Current operation: {action} / {phase}. Reason: {reason}. Last passed check: {check}.').format(
        action=summary['action'], phase=summary['phase'], reason=reason, check=tr(check))


def load_report(path):
    if path is not None:
        try:
            return context.mapping(json.loads(path.read_text(encoding='utf-8')))
        except (OSError, ValueError, RecursionError):
            pass
    return {}


def load_issue_draft(path, action):
    return issue_draft(load_report(path) or {'action': action})


def issue_url(title):
    return ISSUE_URL + '&' + urlencode({'title': title})


def observe_power_off(remote, profile, tv_info):
    if profile and (profile.get('edition') == 'root' or profile.get('connection') == 'root-ssh'):
        from .power_off import collect
        tv_info['power_off'] = collect(remote)


def observe_root_python_inventory(remote, profile, tv_info):
    if profile and profile.get('edition') == 'root':
        from .root_passive import collect_runtime_inventory
        tv_info['root_python_inventory'] = collect_runtime_inventory(remote)


def save_result(write, store, action, profile, phase, tv_info=None, *, checks=None, status=None):
    """A failed optional export must not turn successful device work into failure."""
    write = console(write)
    try:
        path = create_report(store, action, profile, phase, tv_info=tv_info, checks=checks, status=status,
                             present_recovery=write.recovery_evidence)
        write.report(path)
        return path
    except (OSError, ValueError, TypeError):
        write.error('Could not save a diagnostic file. Include cytv ' + __version__ + ', your desktop OS, edition and failed step: ' + phase + '.')
        return None


def suggest_issue(write, store, action, profile, phase, error, tv_info=None, *, checks=None, status=None, ask=None):
    write = console(write)
    console_issue = write.frontend == 'console'
    if not console_issue:
        write.heading('Need help? Open an issue')
        write(ISSUE_URL)
    path = None
    try:
        path = create_report(store, action, profile, phase, error, tv_info, checks=checks, status=status,
                             present_recovery=write.recovery_evidence)
        write.heading('Attach this diagnostic report')
        write.report(path)
    except (OSError, ValueError):
        write.error('Could not save a diagnostic file. Include cytv ' + __version__ + ', your desktop OS, edition and failed step: ' + phase + '.')
        if console_issue:
            write('Include the visible error when opening an issue.')
    write('')
    write('Include your steps, expected/actual result and TV model/firmware.')
    if console_issue:
        write.issue(load_issue_draft(path, action), ask=ask)


def _observe_home_diagnostic_directory(remote, directory):
    """Check directory access after a failed upload without writing a test file."""
    try:
        return remote.run(
            f'if [ ! -d "{directory}" ]; then printf unavailable; '
            f'elif [ ! -w "{directory}" ] || [ ! -x "{directory}" ]; then printf access-denied; '
            'else printf access-available; fi', timeout=5).strip()
    except Exception:
        return None  # Keep the original upload failure if this probe also fails.


def collect_home_report(remote, store, profile, write, *, reconnect=None, ask=None, scenario='usual-home',
                        tv_info=None, checks=None):
    """One bounded observation window, exported without raw logs or credentials."""
    from . import home_scenarios
    action = home_scenarios.SCENARIOS[scenario].action

    if profile['edition'] != 'no-root':
        raise UserError('Home Helper diagnostics is available for No-root installations.')
    session = uuid.uuid4().hex
    directory = '/media/developer/apps/usr/palm/applications/com.local.nativehome/state'
    def command(name):
        request = {'cmd': name, 'nonce': session}
        if name == 'diagnostics-start':
            request['durationMs'] = 180000
        raw = json.dumps(request)
        if profile.get('connection') == 'root-ssh':
            from .tv_sources import node_adapter
            # Root SSH uploads use the SSH group. Publish in the checked
            # Helper state group so the controller can read the request.
            script = node_adapter('state-permissions',
                f"contract.atomicRecord({json.dumps(directory)}, 'control', {json.dumps(raw)});"
                "process.stdout.write('CYTV_DIAGNOSTIC_REQUEST_WRITTEN');")
            result = remote.run('/usr/bin/node', data=script.encode(), timeout=15)
            if result.strip() != 'CYTV_DIAGNOSTIC_REQUEST_WRITTEN':
                raise UserError('TV upload could not be verified. Existing destination was not confirmed.')
        else:
            remote.upload(directory + '/control.json', raw.encode(), mode=0o640)
    log = directory + '/controller.log'
    read_log = (
        f'if [ -f {log}.previous ]; then tail -c 131072 {log}.previous || exit; fi; '
        f'tail -c 131072 {log}'
    )
    records = {}
    triggers = {'started', 'resumed', 'power', 'sample', 'home', 'launch-request', 'launch-result',
                'launch-timeout', 'foreground', 'startup-foreground', 'foreground-windows',
                'ir-home-unconfirmed', 'presentation-context', 'home-pause',
                'home-window', 'presentation-dismissed', 'presentation-outcome', 'presentation-progress', 'overlay-handoff', 'relay-exit',
                'monitor', 'monitor-reset', 'expired', 'stopped'}
    monitors = {'starting', 'reset', 'screen-watch-connected', 'screen-watch-unavailable',
                'screen-watch-error', 'screen-watch-disconnected'}
    started = complete = announced = False
    beginning = time.monotonic()
    wait_until = 190
    read_count = reconnect_count = 0
    failure_stage = 'start-upload'
    try:
        command('diagnostics-start')
        while True:
            failure_stage = 'log-read'
            try:
                if remote is None:
                    reconnect_count += 1
                    remote = reconnect()
                raw = remote.run(read_log)
                read_count += 1
            except Exception as error:
                if reconnect is None or not (connection_interrupted(error)
                        or isinstance(error, EOFError)
                        or getattr(error, 'errno', None) in (errno.ENETDOWN, errno.ENETUNREACH)
                        or getattr(error, 'reason_code', None) in ('ssh-exit-status-missing', 'operation-timeout')):
                    raise
                # Helper records to disk while SSH is unavailable. Reuse the
                # original nonce and never start a second recording.
                remote = None
                if time.monotonic() - beginning < wait_until - 2:
                    time.sleep(2)
                    if time.monotonic() - beginning < wait_until:
                        continue
                if not started:
                    raise
                write('TV connection was interrupted. Saving an incomplete Home button diagnostic report.')
                break
            failure_stage = None
            for line in raw.splitlines():
                if line in records:
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(item, dict) or item.get('event') != 'home-diagnostic' or item.get('session') != session or not isinstance(item.get('trigger'), str) or item['trigger'] not in triggers:
                    continue
                clean = {'trigger': item['trigger']}
                for name in ('time', 'homeSequence', 'sinceHomeMs', 'foregroundAgeMs', 'launchSequence', 'durationMs', 'controllerPid'):
                    value = item.get(name)
                    if value is None or type(value) is int and 0 <= value <= 10**15:
                        clean[name] = value
                for name in ('ready', 'enabled', 'launching', 'visitingLG', 'returnValue'):
                    if type(item.get(name)) is bool:
                        clean[name] = item[name]
                for name in ('foreground', 'id'):
                    value = item.get(name)
                    if value is None or isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{0,256}', value):
                        clean[name] = value
                if isinstance(item.get('monitor'), str) and item['monitor'] in monitors:
                    clean['monitor'] = item['monitor']
                if item.get('monitorReason') in (None, 'state-permissions', 'missing-pairing-key', 'pairing-required'):
                    clean['monitorReason'] = item.get('monitorReason')
                if item.get('powerState') in ('Active', 'Suspend', 'Active Standby', 'Standby', 'Power Off',
                        'Request Power Off', 'Prepare Power Off', 'Request Suspend',
                        'Request Active Standby', 'Prepare Active Standby'):
                    clean['powerState'] = item['powerState']
                clean['foregroundSource'] = 'subscription-cache'
                if clean['trigger'] == 'foreground':
                    for name in ('openingKept', 'watchedExit'):
                        if type(item.get(name)) is bool:
                            clean[name] = item[name]
                if clean['trigger'] == 'relay-exit':
                    code = item.get('relayCode')
                    if type(code) is int and 0 <= code <= 255:
                        clean['relayCode'] = code
                        if code == 27 and item.get('release') in ('triple-home', 'sync-dropped'):
                            clean['release'] = item['release']
                    if type(item.get('retry')) is bool:
                        clean['retry'] = item['retry']
                if clean['trigger'] == 'overlay-handoff':
                    clean.pop('foreground', None)
                    clean.pop('id', None)
                    if item.get('handoffState') in (
                            'subscribing', 'unavailable', 'rejected', 'layout-unconfirmed', 'retired',
                            'read-timeout', 'read-failed', 'read-invalid', 'read-replaced', 'read-mismatch',
                            'missing-generation', 'missing-generation-card-changed',
                            'wrong-generation', 'baseline', 'unchanged',
                            'pair-changed', 'unsupported-player', 'published', 'write-failed'):
                        clean['handoffState'] = item['handoffState']
                if clean['trigger'] == 'presentation-progress':
                    if item.get('launchEntry') in ('initial', 'launch', 'relaunch'):
                        clean['launchEntry'] = item['launchEntry']
                    if item.get('windowStage') in ('received', 'status', 'context', 'unobserved'):
                        clean['windowStage'] = item['windowStage']
                    if type(item.get('rendererReady')) is bool:
                        clean['rendererReady'] = item['rendererReady']
                    if type(item.get('contextTimeouts')) is int and 0 <= item['contextTimeouts'] <= 2:
                        clean['contextTimeouts'] = item['contextTimeouts']
                    if item.get('cancelledBy') in ('blur', 'hidden', 'pagehide'):
                        clean['cancelledBy'] = item['cancelledBy']
                if clean['trigger'] == 'presentation-outcome' and item.get('outcome') in (
                        'full', 'overlay', 'timeout', 'busy', 'superseded', 'invalid', 'late',
                        'received', 'ready', 'blur', 'hidden', 'pagehide', 'back', 'frame', 'startup-timeout',
                        'activation-error', 'no-signal'):
                    clean['outcome'] = item['outcome']
                    for name, choices in (('host', ('overlay', 'card')), ('entry', ('initial', 'launch', 'relaunch')),
                                          ('mode', ('full', 'overlay'))):
                        if item.get(name) in choices:
                            clean[name] = item[name]
                    for name in ('visible', 'focused'):
                        if type(item.get(name)) is bool:
                            clean[name] = item[name]
                    elapsed = item.get('elapsedMs')
                    if type(elapsed) is int and 0 <= elapsed <= 60000:
                        clean['elapsedMs'] = elapsed
                        if type(item.get('readyMs')) is int and 0 <= item['readyMs'] <= elapsed:
                            clean['readyMs'] = item['readyMs']
                if clean['trigger'] == 'home-window' and item.get('windowState') in (
                        'unavailable', 'not-listed', 'hidden', 'overlay', 'card', 'listed'):
                    clean['windowState'] = item['windowState']
                if clean['trigger'] == 'home-pause' and item.get('pauseState') in (
                        'sent', 'send-failed', 'no-opening', 'no-session', 'ineligible',
                        'source-changed', 'guard-skipped', 'refused', 'acknowledged', 'unknown-reply'):
                    clean['pauseState'] = item['pauseState']
                if clean['trigger'] == 'presentation-context' and item.get('contextState') in (
                        'requested', 'superseded', 'replied', 'unavailable', 'write-failed'):
                    clean['contextState'] = item['contextState']
                    if type(item.get('generationMatched')) is bool:
                        clean['generationMatched'] = item['generationMatched']
                if clean['trigger'] == 'ir-home-unconfirmed':
                    accepted = item.get('acceptedLaunches')
                    if type(accepted) is int and 1 <= accepted <= 3:
                        clean['acceptedLaunches'] = accepted
                    context_requested = item.get('presentationContextRequested')
                    if type(context_requested) is bool:
                        clean['presentationContextRequested'] = context_requested
                    if item.get('surface') in ('unknown', 'lg-home', 'transition', 'other'):
                        clean['surface'] = item['surface']
                if clean['trigger'] == 'foreground-windows':
                    windows = item.get('windows')
                    if type(clean.get('time')) is not int or not isinstance(windows, list):
                        continue
                    clean['windows'] = []
                    for window in windows[:16]:
                        if not isinstance(window, dict):
                            continue
                        app_id, window_type = window.get('appId'), window.get('windowType')
                        if (isinstance(app_id, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,256}', app_id)
                                and isinstance(window_type, str) and re.fullmatch(r'[a-zA-Z0-9_]{1,64}', window_type)):
                            clean['windows'].append({'appId': app_id, 'windowType': window_type})
                records[line] = clean
                started = started or clean['trigger'] in ('started', 'resumed')
                complete = complete or clean['trigger'] == 'expired'
            elapsed = time.monotonic() - beginning
            if not started and elapsed >= 5:
                failure_stage = 'start-unacknowledged'
                raise UserError('Helper did not start diagnostics. Update to a release containing diagnostics and start Helper in Home settings, then try again.')
            if complete or elapsed >= wait_until:
                break
            if started and not announced:
                announced = True
                console(write).heading(action + '\n' + 'Leave the remote untouched while the report is collected.')
            time.sleep(2)
    except Exception as error:
        if failure_stage:
            error.home_diagnostic_stage = failure_stage
            error.home_diagnostic_scenario = scenario
        if failure_stage == 'start-unacknowledged' and remote is not None:
            try:
                from .helper_startup import observe_remote
                error.home_startup_observation = observe_remote(remote)
            except Exception:
                error.home_startup_observation = {'state': 'unavailable'}
        if failure_stage == 'start-upload' and isinstance(error, TVCommandError):
            error.home_diagnostic_directory = _observe_home_diagnostic_directory(remote, directory)
        raise
    finally:
        if remote is not None:
            try:
                command('diagnostics-stop')
            except Exception:
                pass  # Helper expires the bounded request even if SSH remains unavailable.
    elapsed_ms = int((time.monotonic() - beginning) * 1000)
    # SSH can remain healthy while Helper stops producing records. Read once
    # before the owner can restart it. A saved exit may predate this session.
    after_recording = None
    if not complete and remote is not None:
        from .helper_startup import observe_remote
        try:
            after_recording = observe_remote(remote)
        except Exception:
            after_recording = {'state': 'unavailable'}
    observations = home_scenarios.observed(ask if announced else None, write, scenario)
    timeline = list(records.values())
    # Only an actual start identifies the initial screen. A resumed capture can
    # begin in a different app. The last cached foreground may also be unknown.
    initial = next((event.get('foreground') for event in timeline if event['trigger'] == 'started'), None)
    # Keep the starting app untouched until recording and owner observations finish.
    info = dict(tv_info or {})
    if remote is not None:
        context.collect_metadata(remote, info)
    path = create_report(store, 'home-diagnostics', profile, 'home-diagnostics-complete', tv_info=info, checks=checks)
    report = json.loads(path.read_text())
    report['helper_diagnostics'] = {'schema': 1, 'scenario': scenario, 'complete': complete,
                                    'initial_cached_foreground': initial,
                                    'last_cached_foreground': timeline[-1].get('foreground') if timeline else None,
                                    'records': timeline, **observations}
    if after_recording is not None:
        report['helper_diagnostics']['after_recording'] = after_recording
    report['helper_diagnostics']['connection'] = {
        'successful_reads': read_count, 'reconnect_attempts': reconnect_count,
        'elapsed_ms': elapsed_ms
    }
    if failure_stage:
        report['helper_diagnostics']['failure_stage'] = failure_stage
    report['privacy'] = 'Contains observed application IDs, routing state and timing. No addresses, keys, app inventory or raw TV logs are collected.'
    private_write(path, json.dumps(report, indent=2).encode())
    return path
