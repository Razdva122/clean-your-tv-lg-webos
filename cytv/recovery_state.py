"""Recovery journal classification. Exported summaries are advice, never authority."""

ROOT_SUBMISSION_STAGES = ('install-submitting', 'install-accepted')
STATES = ('idle', 'pre-submission', 'waiting', 'setup-ready', 'product-ready', 'cancellation-ready', 'terminal-verified', 'blocked')
REASONS = ('no-pending-operation', 'removal-not-submitted', 'terminal-evidence-missing',
           'root-submission-unverified', 'native-deployment-failed',
           'inherited-operation', 'unsupported-receipt', 'foreign-operation', 'operation-live',
           'packages-verified', 'observation-unverified', 'root-deployment-missing', 'removal-verified', 'activation-verified', 'final-readback-verified', 'cancellation-verified',
           'original-work-remaining', 'original-vendor-failure', 'original-terminal-unknown', 'original-readback-unverified',
           'original-reservation-unverified', 'original-configuration-unknown', 'original-staging-unverified')
ACTIONS = ('check', 'inspect-support', 'continue-product', 'continue-no-root', 'cancel-install', 'continue-setup', 'finish-home-off', 'reconcile', 'retain-evidence', 'continue-removal', 'connect-root')
REMOVAL_STAGES = ('requested', 'original-writers-fenced', 'controls-restored', 'package-removal', 'private-cleanup', 'restart-required', 'verified-clean')
REMOVAL_REASONS = ('removal-requested', 'original-writer-active', 'ownership-conflict', 'controls-unverified',
                   'removal-terminal-unknown', 'private-cleanup-incomplete', 'removal-verified',
                   'removal-recheck-required', 'restart-required', 'restart-unverified',
                   'root-worker-busy','root-access-required','removal-failed','cleanup-check-failed',
                   'connection-interrupted','connection-unverified')
RESTART_TRIGGERS = ('controller-still-running', 'protected-package-access', 'startup-disable-unverified',
                    'resident-installer-evidence', 'updater-transaction-unresolved', 'owned-process-still-used',
                    'prior-operation-unresolved', 'process-idle-unverified', 'volatile-cleanup-pending',
                    'invalid-helper-stop-record', 'catalog-helper-stop-unverified', 'package-removal-unverified',
                    'original-configuration-unverified', 'original-package-unverified', 'homebrew-request-unverified')
STATES += ('cleanup-in-progress', 'verified-clean')
REASONS += REMOVAL_REASONS


REMOVAL_FAILURE_PHASES = {
    'original-writers-fenced': 'controls-unverified',
    'package-removal': 'removal-terminal-unknown',
    'private-cleanup': 'private-cleanup-incomplete',
}


def root_removal_failure_phase(reply):
    """Locate an incomplete current Root attempt using bounded worker evidence."""
    if reply.get('state') != 'recovery_required':
        return None
    from .diagnostic_context import worker_summary
    # Tail and observation-only replies can include a previous worker failure.
    failure = reply.get('cleanup_error')
    latest = worker_summary(reply.get('last_failure')) if failure in ('cleanup-check-failed', 'removal-failed') else {}
    if failure == 'removal-failed':
        return None if latest.get('package_rejected') is True else 'removal-terminal-unknown'
    if latest.get('cleanup_step') not in (None, 'unknown'):
        # The worker's allowlisted cleanup steps restore or check stock controls.
        return 'controls-unverified'
    phase = REMOVAL_FAILURE_PHASES.get(latest.get('stage'))
    if phase:
        return phase
    reason = reply.get('reason')
    if reason in REMOVAL_FAILURE_PHASES.values():
        return reason
    stage = reply.get('stage')
    return REMOVAL_FAILURE_PHASES.get(stage) if type(stage) is str else None


def restart_triggers(value):
    if type(value) is not list:
        return []
    known = {item for item in value if type(item) is str}
    return [item for item in RESTART_TRIGGERS if item in known]


REMOVAL_COMPONENTS = {'com.local.nativehome': 'helper', 'com.gathin.tvhome': 'home',
                      'com.cleanyourtv.updater': 'updater', 'com.cleanyourtv.screensaver': 'screensaver',
                      'com.gathin.tvhome.ribbon': 'ribbon'}
if 'com.gathin.tvhome' == 'click.cytv.home':
    REMOVAL_COMPONENTS['click.cytv.overlay'] = 'overlay'
RETAINED_DIR_FLAGS = ('empty_helper_dirs_retained', 'empty_service_dirs_retained', 'empty_package_dirs_retained')
REMOVAL_PROCESS_MATCHES = (*REMOVAL_COMPONENTS.values(), 'helper-service',
                           'renewal-service', 'updater-service', 'project-path', 'shell-command',
                           'installer', 'homebrew')


def catalog_summary(value):
    matches = value.get('catalog_conflicts')
    if type(matches) is not list:
        return {}
    return {'catalog_conflicts': [name for name in REMOVAL_COMPONENTS.values() if name in matches]}


def restart_evidence(value):
    """Bounded diagnostic observations, never authority to continue removal."""
    value = value if type(value) is dict else {}
    result = {key: value[key] for key in (
        'proof_present', 'boot_probe_returned', 'restart_observed', 'kernel_changed', 'reused_proof', 'uptime_reset',
        'idle', 'proc_enumerated', 'project_running', 'installer_running', 'homebrew_observed',
        'active_project_running', 'package_runtime_running', 'helper_controller_running',
        'helper_relay_running', 'helper_service_host_running', 'home_service_host_running', 'home_app_running', 'project_path_reference_running',
        'process_cmdline_unreadable', 'process_links_unreadable', 'opaque_interpreter', 'process_limit_exceeded',
        'terminal_cleanup', 'all_targets_terminal', 'project_catalog_absent', 'previous_present',
        'resident_history', 'cancellation_present', 'configuration_pending', 'package_pending',
        'older_pending', 'allow_opaque', *RETAINED_DIR_FLAGS)
        if type(value.get(key)) is bool}
    for key, allowed in (
            ('failed_install_component', (*REMOVAL_COMPONENTS.values(), 'tile')),
            ('proof_kind', ('none', 'volatile-marker', 'kernel-only', 'kernel-uptime', 'unknown')),
            ('phase', ('boot-probe', 'writers', 'before-stop', 'before-packages', 'after-packages', 'final-readback', 'finish-readback')),
            ('decision', ('observing', 'restart-requested', 'awaiting-restart', 'observation-blocked',
                          'process-blocked', 'continuing', 'completed'))):
        if type(value.get(key)) is str and value[key] in allowed:
            result[key] = value[key]
    result.update(catalog_summary(value))
    matches = value.get('process_matches')
    if type(matches) is list:
        observed = {match for match in matches if type(match) is str}
        result['process_matches'] = [match for match in REMOVAL_PROCESS_MATCHES if match in observed]
    return result


def removal_summary(pending):
    """Fixed safe projection; neither old success nor this advice grants effects."""
    pending = pending if type(pending) is dict else {}
    stage = pending.get('stage')
    stage = stage if stage in REMOVAL_STAGES else 'requested'
    reason = pending.get('removal_reason')
    previous = pending.get('previous', {})
    outcome = previous.get('state') if type(previous) is dict else None
    if stage == 'verified-clean' and reason == 'removal-verified':
        reason = 'removal-recheck-required'
    result = {'state':'cleanup-in-progress',
            'stage':stage, 'reason':reason if reason in REMOVAL_REASONS else 'removal-requested',
            'original_outcome':outcome if outcome in ('complete', 'recovery_required') else 'unknown'}
    phase_reason = pending.get('removal_failure_phase')
    if (reason not in ('restart-required', 'removal-verified', 'removal-recheck-required')
            and stage not in ('restart-required', 'verified-clean')
            and phase_reason in REMOVAL_FAILURE_PHASES.values()):
        result['failure_phase'] = phase_reason
    proof = pending.get('result')
    if stage == 'verified-clean' and type(proof) is dict:
        for key in RETAINED_DIR_FLAGS:
            if proof.get(key) is True:
                result[key] = True
    if stage == 'restart-required' and (triggers := restart_triggers(pending.get('cleanup_restart_triggers'))):
        result['restart_triggers'] = triggers
    if evidence := restart_evidence(pending.get('cleanup_restart_evidence')):
        result['restart_evidence'] = evidence
    return result


def assessment_summary(value):
    """Validate persisted/exported advice; this is not an admission credential."""
    value = value if type(value) is dict else {}
    return {'state': value.get('state') if value.get('state') in STATES else 'blocked',
            'reason': value.get('reason') if value.get('reason') in REASONS else 'observation-unverified',
            'actions': [item for item in value.get('actions', []) if type(item) is str and item in ACTIONS]
                       if type(value.get('actions')) is list else ['retain-evidence']}


def assess(profile, pending, observation=None):
    """Pure advice from a full receipt and raw observation, never mutation authority.

    Backend proof methods must re-read evidence after confirmation. Diagnostic
    projections intentionally omit the raw device/operation binding this reads.
    New operation protocols may add branches here; unknown protocols stay blocked.
    """
    profile = profile if type(profile) is dict else {}
    observation = observation if type(observation) is dict else {}
    device = observation.get('device')
    device = device if type(device) is dict else {}
    product = device.get('product')
    product = product if type(product) is dict else {}
    def result(state, reason, *actions):
        return {'state': state, 'reason': reason, 'actions': list(actions)}
    if type(pending) is dict and pending.get('recovery_protocol') == 'clean-removal-v1':
        removal = removal_summary(pending)
        binding = observation.get('removal_binding')
        reason = removal['reason']
        if type(binding) is dict:
            if binding.get('reservation') in ('conflict', 'unverified'):
                if reason == 'root-access-required' and profile.get('edition') == 'no-root':
                    return result(removal['state'], reason, 'connect-root', 'retain-evidence')
                return result(removal['state'], 'ownership-conflict', 'check', 'retain-evidence')
            if binding.get('reservation') in ('matched', 'absent', 'interrupted') and reason == 'ownership-conflict':
                reason = 'removal-recheck-required'
        if observation.get('package_removal_monitor') == 'busy':
            return result('waiting', 'original-writer-active', 'check', 'retain-evidence')
        return result(removal['state'], reason, 'continue-removal', 'retain-evidence')
    if observation.get('active_operation') is not None:
        return result('blocked', 'foreign-operation', 'check', 'retain-evidence')
    if pending is None:
        # A TV checkpoint can outlive the local receipt. It cannot establish
        # whether a package was submitted or authorize a new operation.
        if (profile.get('edition') == 'root' and profile.get('root_variant') == 'node012-beta'
                and observation.get('pending') is None
                and observation.get('deployment_stage', device.get('deployment_stage')) in ROOT_SUBMISSION_STAGES):
            return result('blocked', 'root-submission-unverified', 'check', 'retain-evidence')
        return result('idle', 'no-pending-operation')
    if type(pending) is not dict or pending.get('action') not in (
            'install', 'uninstall', 'activate-root', 'setup-root-updater', 'enable-system-updates', 'archive-root-state'):
        return result('blocked', 'unsupported-receipt', 'retain-evidence')
    if 'previous' in pending:
        return result('blocked', 'inherited-operation', 'retain-evidence')
    if pending.get('recovery_protocol')=='no-root-original-stream-v1':
        observer=device.get('observer',{})
        if not isinstance(observer,dict) or observer.get('operation')!=pending.get('observer_operation'):
            return result('blocked','observation-unverified','check','retain-evidence')
        if observation.get('no_root_ready') is True:
            return result('product-ready','original-work-remaining','continue-no-root','retain-evidence')
        reason=observation.get('no_root_reason')
        return result('blocked',reason if reason in REASONS else 'observation-unverified','check','retain-evidence')
    if pending.get('product_operation') and product:
        if not product.get('operation'):
            return result('blocked', 'observation-unverified', 'check', 'retain-evidence')
        if product['operation'] != pending['product_operation']:
            return result('blocked', 'foreign-operation', 'check', 'retain-evidence')
        if product.get('state') == 'pending':
            return result('waiting', 'operation-live', 'check', 'retain-evidence')
    cancellation=observation.get('cancellation')
    if (profile.get('edition')=='root' and pending.get('action')=='install' and pending.get('product_operation')
            and type(cancellation) is dict and cancellation.get('operation')==pending['product_operation']
            and cancellation.get('home_changed') is False
            and cancellation.get('state') in ('admissible','admitted','remove-observed','cancellation-terminal-pending','cancelled-and-removed')):
        return result('cancellation-ready','cancellation-verified','cancel-install','retain-evidence')
    # Inline native installs have no detached worker snapshot. The passive
    # reader checks the failed request against its nonterminal product lease.
    # Offer a separate removal goal only, never replay the package request.
    from .root_passive import is_native_pending
    passive = product.get('passive')
    if (profile.get('edition') == 'root' and is_native_pending(pending)
            and 'recovery_protocol' not in pending and pending.get('activation_restore_pending') is not True
            and observation.get('pending') == pending and observation.get('can_resume_root_setup') is False
            and product.get('state') == 'recovery_required' and product.get('stage') == 'root-deploy'
            and product.get('home_changed') is False and product.get('can_resume') is False
            and isinstance(passive, dict) and passive.get('status') == 'read'
            and passive.get('operation') == 'consistent-not-admission' and passive.get('worker') == 'not-applicable'):
        return result('blocked', 'native-deployment-failed', 'continue-removal', 'retain-evidence')
    # A native driver may fail before its deployment journal exists. Absence
    # does not prove quiescence, stock Home or that submission had no effects.
    if (profile.get('edition') == 'root' and pending.get('action') == 'install'
            and pending.get('home_backend') == 'c1-native-gate'
            and pending.get('stage') in ('setup', 'verify')
            and not pending.get('product_operation')
            and pending.get('activation_restore_pending') is not True
            and device.get('deployment_stage') == 'absent'
            and observation.get('can_resume_root_setup') is False):
        return result('blocked', 'root-deployment-missing', 'continue-removal', 'retain-evidence')
    if profile.get('edition') == 'root' and device:
        if product.get('can_resume') is True and product.get('resume_reason')=='original_final_readback_verified':
            return result('product-ready','final-readback-verified','continue-product','retain-evidence')
        if (pending.get('action')=='install' and pending.get('stage')=='coordinator-submitted'
                and 'passive' in product):
            return result('blocked','observation-unverified','inspect-support','retain-evidence')
        if observation.get('reconciliation') in ('product-removal-verified', 'root-activation-verified'):
            reason = 'removal-verified' if pending['action'] == 'uninstall' else 'activation-verified'
            return result('terminal-verified', reason, 'reconcile', 'retain-evidence')
        if (observation.get('can_finish_home_off') is True and pending['action']=='activate-root'
                and pending.get('stage')=='enable' and pending.get('home_backend')!='c1-native-gate'):
            return result('setup-ready', 'packages-verified', 'finish-home-off', 'retain-evidence')
        if observation.get('native_home_off_verified') is True:
            from .root_activation import failed_home_token
            if failed_home_token(pending, observation):
                return result('setup-ready', 'packages-verified', 'finish-home-off', 'retain-evidence')
        if observation.get('can_resume_root_setup') is True:
            if (pending['action'] == 'uninstall' or
                    (pending['action'] == 'install' and pending.get('product_operation') and
                     (product.get('operation') != pending['product_operation']
                      or product.get('state') != 'complete' or product.get('current') is not True))):
                return result('blocked', 'observation-unverified', 'check', 'retain-evidence')
            actions = _verified_setup_actions(pending)
            if observation.get('native_home_off_verified') is True:
                from .root_passive import direct_native
                if direct_native(pending):
                    actions.append('finish-home-off')
            return result('setup-ready', 'packages-verified', *actions, 'retain-evidence')
    if unsubmitted_removal(profile, pending):
        return result('pre-submission', 'removal-not-submitted', 'check', 'retain-evidence')
    return result('blocked', 'terminal-evidence-missing' if profile.get('edition') == 'no-root'
                  else 'observation-unverified', 'check', 'retain-evidence')


def _verified_setup_actions(pending):
    actions = ['continue-setup']
    if pending['action'] in ('install', 'activate-root') and pending.get('home_backend') != 'c1-native-gate':
        actions.append('finish-home-off')
    return actions


def setup_actions(profile, pending, observation=None):
    """Project setup advice only after all assessment priorities have applied."""
    return [action for action in assess(profile, pending, observation)['actions']
            if action in ('continue-setup', 'finish-home-off')]


def observation_diagnostics(observation):
    """Pure fixed facts about malformed optional inputs; never raw values or I/O."""
    from .contract_events import describe
    if observation is None:
        return []
    facts = []
    def check(field, value, expected_type, rule):
        if type(value) is not expected_type:
            facts.append({'schema':1, 'component':'recovery', 'operation':'recover',
                          'phase':'assessment', 'field':field, 'expected':rule,
                          'actual':describe(value), 'decision':'retain'})
    check('observation', observation, dict, 'observation-object')
    if type(observation) is dict:
        if 'device' in observation:
            device = observation['device']
            check('device', device, dict, 'device-object')
            if type(device) is dict:
                for key in ('product', 'observer'):
                    if key in device:
                        check('device.' + key, device[key], dict, 'proof-object')
                product = device.get('product')
                if (type(product) is dict and observation.get('can_resume_root_setup') is True
                        and (product.get('state') != 'complete' or product.get('current') is not True)):
                    facts.append({'schema':1, 'component':'recovery', 'operation':'recover',
                                  'phase':'assessment', 'field':'device.product',
                                  'expected':'setup-product-current-complete',
                                  'actual':dict(describe(product), category='mismatch'), 'decision':'retain'})
        for key in ('can_resume_root_setup', 'no_root_ready'):
            if key in observation:
                check(key, observation[key], bool, 'readiness-boolean')
    return facts


def unsubmitted_removal(profile, pending):
    return (profile.get('edition') == 'no-root' and isinstance(pending, dict)
            and pending.get('action') == 'uninstall' and pending.get('stage') == 'pending'
            and set(pending) <= {'action', 'stage', 'diagnostic_id', 'eim_registered', 'removals'}
            and pending.get('removals', {}) == {})


def root_install_checkpoint(profile, pending):
    """Local progress only. The submitted checkpoint precedes the call to the TV."""
    if (profile.get('edition') == 'root' and profile.get('root_variant') != 'node012-beta'
            and isinstance(pending, dict) and pending.get('action') == 'install' and 'previous' not in pending
            and pending.get('recovery_protocol') == 'root-final-readback-v1'
            and pending.get('stage') in ('coordinator-upload', 'coordinator-submitted')):
        return pending['stage']
    return None


def summary(profile, pending):
    category = 'unknown-journal'
    removals = pending.get('removals', {}) if isinstance(pending, dict) else {}
    known = REMOVAL_COMPONENTS
    valid_removals = (type(removals) is dict and all(
        key in known and value in ('submitted', 'terminal', 'done') for key, value in removals.items()))
    if not pending:
        category = 'none'
    elif root_install_checkpoint(profile, pending):
        category = 'interrupted-install'
    elif (profile.get('edition') == 'root' and isinstance(pending, dict)
          and pending.get('action') == 'activate-root'
          and pending.get('stage') in ('stop-helper', 'enable', 'launch')):
        category = 'root-activation-pending'
    elif (profile.get('edition') == 'root' and isinstance(pending, dict)
          and pending.get('action') == 'install' and pending.get('stage') == 'setup'
          and pending.get('home_backend') == 'c1-native-gate'):
        category = 'interrupted-install'
    elif profile.get('edition') != 'no-root':
        category = 'other-edition'
    elif isinstance(pending, dict):
        if not valid_removals:
            pass
        elif 'previous' in pending:
            category = 'inherited-operation'
        elif pending.get('recovery_protocol')=='no-root-original-stream-v1':
            category = 'no-root-original-stream'
        elif unsubmitted_removal(profile, pending):
            category = 'removal-not-submitted'
        elif pending.get('action') == 'install' and pending.get('stage') == 'pending':
            category = 'interrupted-install'
        elif (pending.get('action') == 'uninstall' and pending.get('stage') == 'removing'
              and set(pending) <= {'action', 'stage', 'diagnostic_id', 'eim_registered', 'removals'}):
            category = 'removal-started'
    return {'category': category,
            'next_action': ('none' if category == 'none' else 'review-recovery'
                            if category in ('removal-not-submitted', 'root-activation-pending','no-root-original-stream') else 'retain-evidence'),
            'removals': {known[key]: value for key, value in removals.items()
                         if key in known and value in ('submitted', 'terminal', 'done')}
                        if type(removals) is dict else {}}


def report_summary(profile, pending, observation):
    """Combine the local journal with the current TV observation for export."""
    details = summary(profile, pending)
    assessment = assess(profile, pending, observation)
    if assessment['reason'] == 'root-submission-unverified':
        details.update(category='interrupted-install', next_action='retain-evidence')
    return {**details, **assessment}
