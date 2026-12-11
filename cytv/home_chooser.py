"""Home Chooser mode for Root installation (#997).

Home Chooser (org.webosbrew.homechooser) can select Root Home as the TV
launcher. In this mode Root installs as usual, but Change Home is never turned
on. Admission is unchanged; this module only adds one read-only observation and
records the mode on the TV after a verified installation. It never changes or
removes Home Chooser.
"""
import re

from .errors import UserError

MANAGER = 'home-chooser'
APP = 'org.webosbrew.homechooser'
CHOICE = '/var/lib/webosbrew/homechooser/home'
GATE_TARGET = '/usr/bin/com.webos.app.home'
INSTALLED = '/media/developer/apps/usr/palm/applications/' + APP

# The choice file and the bind mount exist only while a launcher is selected.
# With "LG Home" selected, Home Chooser removes both and restores the stock
# key filter list.
PROBE = ('a=0; c=0; g=0; '
         '[ -d ' + INSTALLED + ' ] && a=1; '
         '{ [ -e ' + CHOICE + ' ] || [ -L ' + CHOICE + ' ]; } && c=1; '
         "grep -qs ' " + GATE_TARGET + " ' /proc/self/mountinfo && g=1; "
         "printf 'CYTV_HOME_CHOOSER %s %s %s' \"$a\" \"$c\" \"$g\"")

LAUNCHER_ACTIVE = ('Home Chooser is using another launcher. Select LG Home in Home Chooser first, '
                   'then check again. Installation has not started.')
NOT_INSTALLED = ('Home Chooser is not installed. Install it from Homebrew Channel and open it once first, '
                 'or choose the normal Root setup. Installation has not started.')
UNVERIFIED = 'Home Chooser state could not be verified. Installation has not started.'
WAIT = 'Open Home Chooser on the TV and select LG Home. Then continue to check again.'
# Home Chooser finishes its root setup (service elevation) when opened once.
INSTALL_FIRST = ('Install Home Chooser from Homebrew Channel and open it once to finish its setup. '
                 'Then check again.')
REMOVE_FIRST = ('Home Chooser is using another launcher. Select LG Home in Home Chooser before removing '
                'Clean Your TV, then check again.')
REMOVE_ANYWAY = 'Choose No to remove Clean Your TV anyway.'
OFFER = ('Clean Your TV can control the Home button itself (Change Home), or the Homebrew app '
         'Home Chooser can manage it. With Home Chooser, Clean Your TV never turns on Change Home. '
         'Home Chooser must be installed from Homebrew Channel and opened once before installation continues.')


def observe(remote):
    """Read-only: is Home Chooser installed, and is one of its launchers active?"""
    try:
        reply = remote.run(PROBE, timeout=10)
    except Exception as error:
        raise UserError(UNVERIFIED, reason_code='root-requirements') from error
    match = re.fullmatch(r'CYTV_HOME_CHOOSER ([01]) ([01]) ([01])', reply.strip() if isinstance(reply, str) else '')
    if match is None:
        raise UserError(UNVERIFIED, reason_code='root-requirements')
    installed, choice, gate = (value == '1' for value in match.groups())
    return {'installed': installed, 'launcher_active': choice or gate}


def offer(installer, ask, write):
    """Interactive fresh Root install: always offer the mode.

    Home Chooser need not be installed yet; admission then asks to install it
    first. The read-only probe only chooses the default answer and never blocks
    the ordinary setup.
    """
    from . import prompts
    from .terminal import console
    try:
        installed = observe(installer.remote)['installed']
    except UserError:
        installed = False
    write = console(write)
    write.heading('Home button: Change Home or Home Chooser')
    write(OFFER)
    return MANAGER if prompts.confirm('Let Home Chooser manage the Home button?', ask, write,
                                      default=installed) else None


def waiter(ask, write):
    """Interactive recheck until Home Chooser is installed and LG Home is selected."""
    from . import prompts
    from .terminal import console
    write = console(write)

    def wait(missing=False):
        write.heading('Install Home Chooser first' if missing else 'Select LG Home in Home Chooser')
        write(INSTALL_FIRST if missing else WAIT)
        return prompts.confirm('Check Home Chooser again?', ask, write, default=True)
    return wait


def require_lg_home(installer, *, required=False, wait=None):
    """Stop until Home Chooser is installed (when required) and no launcher is active.

    `wait` is an interactive callback that returns True to check again.
    """
    while True:
        state = observe(installer.remote)
        if required and not state['installed']:
            if wait is None or not wait(missing=True):
                raise UserError(NOT_INSTALLED, reason_code='home-chooser-missing')
            continue
        if not state['launcher_active']:
            return state
        if wait is None or not wait():
            raise UserError(LAUNCHER_ACTIVE, reason_code='home-chooser-launcher-active')


def before_removal(installer, ask, write, *, interactive=True):
    """Removal stays unchanged (#997); only remind the owner to select LG Home in Home Chooser first.

    Read-only. A failed probe or a declined recheck never blocks removal.
    """
    from . import prompts
    from .terminal import console
    write = console(write)
    while True:
        try:
            state = observe(installer.remote)
        except UserError:
            return
        if not state['installed'] or not state['launcher_active']:
            return
        write.heading('First select LG Home in Home Chooser')
        write(REMOVE_FIRST)
        if not interactive:
            return
        write(REMOVE_ANYWAY)
        if not prompts.confirm('Check Home Chooser again before removal?', ask, write, default=True):
            return


def record(installer):
    """Record Home Chooser mode on the TV and read it back. Change Home stays off."""
    installer.progress('Recording that Home Chooser manages the Home button…')
    reply = installer.root_action('external-home')
    result = reply.get('result') if isinstance(reply, dict) else None
    if not isinstance(result, dict) or result.get('external_home') != MANAGER:
        raise UserError('Home Chooser mode could not be recorded. Run cytv status; Change Home was not turned on.',
                        reason_code='root-operation-unconfirmed')
    status = installer.root_action('status').get('result', {})
    intent = status.get('intent') if isinstance(status, dict) else None
    if (not isinstance(status, dict) or status.get('external_home') != MANAGER
            or (intent is not None and (not isinstance(intent, dict) or intent.get('phase') != 'disabled'
                                        or intent.get('enabled') is not False))):
        raise UserError('Home Chooser mode readback was not confirmed. Run cytv status; Change Home was not turned on.',
                        reason_code='root-operation-unconfirmed')
    return {'installed': 'com.cleanyourtv.root.preview', 'home_changed': False,
            'launch_requested': False, 'external_home': MANAGER}
