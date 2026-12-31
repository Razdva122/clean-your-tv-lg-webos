"""Current recovery readbacks for display and export. Never admission evidence."""
from .diagnostic_context import WORKER_EXCEPTIONS, choice, mapping, status_summary, updater_failure_summary
from .recovery_ui import REMOVAL_BLOCKERS, REMOVAL_STAGES, removal_milestones
from .recovery_state import root_install_checkpoint

LABELS = {'home':'Home destination', 'packages':'Package evidence', 'remaining':'Unfinished step',
          'check':'Required check', 'next_step':'Next step'}

# Stages describe the original request, never whether it succeeded.
STEPS = {
    'coordinator-submitted':'Final installation check',
    'root-deploy':'Install', 'root-updater':'Root Updater setup',
    'supervisor':'System Updater setup', 'readback':'Final installation check',
    'stop-helper':'Stopping the old Home Helper…', 'enable':'Set up Home control',
    'launch':'Open Clean Your TV on the TV to continue setup?', 'setup':'Finish Root setup?', 'verify':'Final installation check',
}
TERMINAL = 'The terminal result of the original package request is missing.'
UNVERIFIED_ROOT_SUBMISSION = 'Recovery cannot verify the earlier package operation on this TV.'
CHECKS = {
    'original-terminal-unknown':TERMINAL, 'package-terminal-unverified':TERMINAL,
    'root-update-install-outcome-unknown':TERMINAL,
    'root-update-rollback-outcome-unknown':'The terminal result of the rollback installation is missing.',
    'restart-required':'The TV still needs a full restart',
    'restart-unverified':'The TV restart could not be verified. Save the diagnostic report and keep recovery data.',
    'original-readback-unverified':'The current package or configuration readback is missing.',
    'current-package-files-unverified':'Installed applications could not be verified.',
    'original-reservation-unverified':REMOVAL_BLOCKERS['ownership-conflict'],
    'foreign-operation':REMOVAL_BLOCKERS['ownership-conflict'],
    'original-configuration-unknown':'The original TV configuration step could not be verified.',
    'original-staging-unverified':'The staged packages for the original installation could not be verified.',
    'stock-routing-unverified':'TV controls could not be verified.',
    'native-deployment-failed':'The TV package result could not be verified.',
    'root-deployment-missing':'Root setup is unfinished, but its deployment record is missing on the TV.',
    'updater-baseline-unverified':'Root updater recovery verification failed.',
    'updater-transaction-unverified':'The updater transaction could not be verified.',
    'intent-guardian-unverified':'The Home control process and its settings could not be verified.',
    'operation-live':'Waiting for the original TV operation…',
    'original-vendor-failure':'The TV package operation failed. No automatic retry was attempted.',
}
ACTIONS = {
    'continue-setup':'Review recovery options', 'finish-home-off':'Finish setup with LG Home and Home control off', 'continue-no-root':'Continue the original No-root operation?',
    'continue-product':'Continue the original Root operation?', 'reconcile':'Finish the verified recovery record?',
}


def display_rows(facts):
    from .i18n import translate
    return [translate(label) + ' · ' + translate(facts[key]) for key, label in LABELS.items()] if facts else []


def home_destination(edition, device):
    if edition == 'root':
        from .operations import Installer
        runtime = mapping(device.get('result', device))
        try:
            if Installer.root_active(runtime):
                return 'Routing to Clean Your TV Home was verified.'
            if Installer.root_setup_inactive(runtime):
                return 'Routing to LG Home was verified.'
        except (AttributeError, TypeError):
            pass  # An incomplete optional status cannot identify the destination.
    return 'Home routing is unknown.'


def _updater_failure(product):
    if (product.get('stage') != 'root-updater' or product.get('state') != 'recovery_required'
            or product.get('home_changed') is not False or product.get('can_resume') is True):
        return None
    # A global bootstrap phase alone cannot identify the failed check.
    trace = updater_failure_summary(product.get('updater_failure'))
    if 'boundary' in trace and 'check' in trace:
        return '{boundary}, {check}'.format(**trace)
    return choice(mapping(product.get('failure')).get('exception_type'), WORKER_EXCEPTIONS, None)


def summary(profile, pending, observation, tv_info, assessment, *, reason=None, failed=False,
            update=False, removal=None, public_status=None, cleanup_readback=None):
    """Only TV observations supply results. A checkpoint alone cannot verify them."""
    observation = mapping(observation)
    active = observation.get('active_operation')
    if pending is None and assessment['reason'] == 'root-submission-unverified':
        return dict(home='Home routing is unknown.', packages='Package state is unknown.',
                    remaining='Install', check=UNVERIFIED_ROOT_SUBMISSION, next_step='Save diagnostic report…')
    if not pending and not active and not (update and failed) and not removal:
        return None
    if 'pending' in observation and observation['pending'] != pending:
        # A later checkpoint superseded the snapshot. Keep the saved work, but
        # only a matching new observation can supply current device facts.
        from .recovery_state import assess
        observation, public_status, active = {}, {}, None
        assessment = assess(profile, pending)
    pending, tv_info = mapping(pending), mapping(tv_info)
    device = mapping(observation.get('device'))
    product = mapping(device.get('product'))
    operation = pending.get('product_operation') if pending else active
    if not operation or product.get('operation') != operation:
        product = {}
    home = home_destination(profile['edition'], device)
    outcome = {}
    if pending.get('action') in ('install', 'activate-root') and not removal:
        from .outcomes import summary as setup_outcome
        outcome = setup_outcome(tv_info.get('setup_outcome'))
        # This is explicitly the owner's observation during this attempt.
        if outcome.get('home_destination') == 'lg-home':
            home = 'LG Home opened'
        elif outcome.get('home_destination') == 'cytv-home':
            home = 'Clean Your TV Home opened'
    packages = 'Package state is unknown.'
    catalog = (public_status if public_status is not None else status_summary(observation)).get('components')
    if (outcome.get('packages') == 'verified' or assessment['reason'] == 'packages-verified' or
            assessment['state'] == 'product-ready' and observation.get('no_root_configuration_remaining') is True):
        packages = 'Installed packages are verified.'
    elif catalog:
        packages = 'Listed in the TV catalog: ' + ', '.join(f'{name} {version}' for name, version in sorted(catalog.items()))

    action = choice(pending.get('action'), ('install', 'activate-root', 'uninstall', 'enable-system-updates',
                                            'setup-root-updater'), None)
    remaining = {'install':'Install', 'activate-root':'Set up Home control', 'uninstall':'Uninstall Clean Your TV',
                 'enable-system-updates':'System Updater setup', 'setup-root-updater':'Root Updater setup'}.get(action, 'Unknown')
    checkpoint = root_install_checkpoint(profile, pending)
    stage = choice(product.get('stage'), STEPS, None)
    if checkpoint and not stage:
        remaining = 'Uploading Root and recovery runtime…' if checkpoint == 'coordinator-upload' else 'Unknown'
    else:
        remaining = STEPS.get(stage or choice(pending.get('stage'), STEPS, None), remaining)
    if update and not pending:
        remaining = 'Recover interrupted Root update'

    removal = mapping(removal)
    if removal:
        # Keep a saved terminal stage historical. Only the diagnostic's already
        # verified current completion may remove the remaining check.
        plan = {'disposition':'clean-removal', 'removal_evidence':tv_info.get('removal_evidence')}
        stock, removed, cleanup = removal_milestones(plan)
        if stock != 'Stock controls are unknown.':
            # A foreground surface or launch acknowledgement is not a Home route.
            home = stock if mapping(plan['removal_evidence']).get('stock') == 'routing-verified' else home + ' ' + stock
        if removed != 'Package absence is unknown.' or not catalog:
            packages = removed
        if removal.get('state') == 'verified-clean':
            return dict(home=home, packages='Clean Your TV packages are absent.', remaining='Finished',
                        check='Final cleanup is verified.', next_step='Finished')
        remaining = REMOVAL_STAGES.get(choice(removal.get('stage'), REMOVAL_STAGES), cleanup)
        if removal.get('stage') == 'restart-required' and reason != 'restart-required':
            remaining = 'Check the TV state before deciding whether a restart is needed.'

    setup = mapping(tv_info.get('root_setup_recovery'))
    reasons = (reason, assessment['reason'], removal.get('failure_phase'), removal.get('reason'),
               product.get('setup_reason'), product.get('resume_reason'), setup.get('reason'))
    check = None
    for code in reasons:
        if code == 'restart-required' and removal and reason != 'restart-required':
            # Saved reboot instructions are historical until this run checks the TV.
            check = 'Check the TV state before deciding whether a restart is needed.'
            break
        if choice(code, CHECKS, None):
            check = CHECKS[code]
            break
        if removal and code != 'restart-required' and choice(code, REMOVAL_BLOCKERS, None) and REMOVAL_BLOCKERS[code]:
            check = REMOVAL_BLOCKERS[code]
            break
    if profile['edition'] == 'root' and not removal and not update and (detail := _updater_failure(product)):
        message = 'Root Updater setup failed ({detail}).'.format(detail=detail)
        if assessment['reason'] == 'foreign-operation':
            check = CHECKS['foreign-operation'] + ' ' + message
        elif check in (None, TERMINAL):
            check = message
    # The standard export already validates the check/cause pair and removes
    # raw TV replies. Present its exact failure even when a generic guard failed.
    if cleanup_readback:
        check = 'TV readback: {check} ({reason})'.format(check=cleanup_readback['check'],
                                                         reason=cleanup_readback['reason'])
    if check is None and checkpoint:
        if checkpoint == 'coordinator-upload' and reason == 'operation-timeout':
            check = 'TV operation timed out.'
        elif checkpoint == 'coordinator-upload' and not product:
            check = 'TV upload could not be verified.'
        else:
            check = 'Root operation was not confirmed.'
    if check is None and (pending.get('stage') == 'coordinator-submitted'
                          or assessment['reason'] == 'terminal-evidence-missing'):
        check = TERMINAL
    if check is None:
        check = 'The current TV state must be checked against the saved operation.'
    next_step = 'Save diagnostic report…' if observation or update else 'Check TV status'
    if update and not pending and reason == 'restart-required':
        next_step = 'Restart the TV completely, then run the same recovery again.'
    elif not failed:
        for action in assessment['actions']:
            if action in ACTIONS:
                check = 'The installer checks the original operation again after confirmation.'
                next_step = ACTIONS[action]
                break
    return dict(home=home, packages=packages, remaining=remaining, check=check, next_step=next_step)
