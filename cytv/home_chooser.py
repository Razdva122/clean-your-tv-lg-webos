"""Home Chooser mode for Root installation (#997).

Home Chooser (org.webosbrew.homechooser) can select Root Home as the TV
launcher. In this mode Root installs as usual, but Change Home is never turned
on. Admission is unchanged. Read-only observations check eligibility before
installation and the selected app before the physical Home test. The installer
never changes or removes Home Chooser.
"""
import re

from .errors import UserError

MANAGER = 'home-chooser'
STANDARD = 'cytv'  # CYTV Home Replace chosen in the Home button step
APP = 'org.webosbrew.homechooser'
STATE_DIR = '/var/lib/webosbrew/homechooser'
CHOICE = STATE_DIR + '/home'
ROOT_APP = 'com.cleanyourtv.root.preview'

# Home Chooser stores the app ID, not its display title. Return only a boolean,
# never another launcher's ID. Do not follow a link or block on a special file.
SELECTION_SCRIPT = f"""import os, stat
match = False
try:
    fd = os.open("{CHOICE}", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    if stat.S_ISREG(os.fstat(fd).st_mode):
        app = b"{ROOT_APP}"
        choice = os.read(fd, 4097)
        match = len(choice) <= 4096 and choice.strip(b" \\t\\r\\n") == app
    os.close(fd)
except OSError:
    pass
print("CYTV_SELECTED", int(match))
"""
GATE_TARGET = '/usr/bin/com.webos.app.home'
INSTALLED = '/media/developer/apps/usr/palm/applications/' + APP
UNREADABLE = 'unreadable'  # A recorded mode that could not be read; never saved.
# Mirror runtime/cli.external_home_read without importing the old installation.
# Only a missing directory or file is evidence of absence. Never export its contents.
RECORD_SCRIPT = """import json, os, stat
EXPECTED_UID = 0

def read_mode():
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        directory = os.open("/var/lib/clean-your-tv-root", flags | os.O_DIRECTORY)
    except FileNotFoundError:
        return "absent"
    try:
        parent = os.fstat(directory)
        if parent.st_uid != EXPECTED_UID or parent.st_mode & 0o022:
            return "invalid"
        try:
            fd = os.open("external-home.json", flags, dir_fd=directory)
        except FileNotFoundError:
            return "absent"
    finally:
        os.close(directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != EXPECTED_UID
                or info.st_mode & 0o022 or info.st_nlink != 1 or info.st_size > 65536):
            return "invalid"
        raw = stream.read(65537)
    if len(raw) > 65536:
        return "invalid"
    def unique_fields(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError("duplicate field")
        return value
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
    if value == {"schema": 1, "manager": "home-chooser"} and type(value["schema"]) is int:
        return "home-chooser"
    return "invalid"

try:
    mode = read_mode()
except (OSError, ValueError, RecursionError):
    mode = "invalid"
print("CYTV_HOME", mode)
"""

# The choice file and the bind mount exist only while a launcher is selected.
# With "LG Home" selected, Home Chooser removes both and restores the stock
# key filter list.
def probe_command(marker):
    return ('a=0; c=0; g=0; '
            '[ -d ' + INSTALLED + ' ] && a=1; '
            '{ [ -e ' + marker + ' ] || [ -L ' + marker + ' ]; } && c=1; '
            "grep -qs ' " + GATE_TARGET + " ' /proc/self/mountinfo; "
            'case $? in 0) g=1;; 1) ;; *) exit 1;; esac; '
            "printf 'CYTV_HOME_CHOOSER %s %s %s' \"$a\" \"$c\" \"$g\"")


PROBE = probe_command(CHOICE)
# On webOS 6-9 the choice can disappear before the watcher finishes restoring
# KeyFilters. The Root device guard also rejects a remaining state directory.
RELEASE_PROBE = probe_command(STATE_DIR)

LAUNCHER_ACTIVE = ('Home Chooser is using another launcher. Select LG Home in Home Chooser first, '
                   'then check again. Installation has not started.')
NOT_INSTALLED = ('Home Chooser Home Replace needs Home Chooser, which is not installed. Install it from '
                 'Homebrew Channel and open it once. Installation has not started.')
UNVERIFIED = 'Home Chooser state could not be verified. Installation has not started.'
HELPER_RUNNING = ('Root is installed, but Home Helper has not stopped. Press Home three times within two seconds '
                  '(older Helper: hold Home for two seconds), release all buttons, then run the installer again '
                  'to continue. Change Home stays off.')
WAIT = 'Open Home Chooser on the TV and select LG Home. Then continue to check again.'
REMOVE_FIRST = ('If Home Chooser manages the Home button, first select LG Home in Home Chooser '
                'before removing Clean Your TV.')
# The Home button step, shown only while Home Chooser is installed.
HEADING = 'How should the Home button work?'
CYTV_TITLE = 'CYTV Home Replace'
CYTV_DETAIL = 'Clean Your TV controls the Home button itself with Change Home.'
CHOOSER_TITLE = 'Home Chooser Home Replace'
CHOOSER_DETAIL = 'Clean Your TV runs as a launcher through Home Chooser.'
PROMPT = 'Home button [1]: '
KEEP_PROMPT = 'Home button [2]: '


def observe(remote, *, releasing=False):
    """Read-only: is Home Chooser installed, and is one of its launchers active?"""
    try:
        reply = remote.run(RELEASE_PROBE if releasing else PROBE, timeout=10)
    except Exception as error:
        raise UserError(UNVERIFIED, reason_code='root-requirements') from error
    match = re.fullmatch(r'CYTV_HOME_CHOOSER ([01]) ([01]) ([01])', reply.strip() if isinstance(reply, str) else '')
    if match is None:
        raise UserError(UNVERIFIED, reason_code='root-requirements')
    installed, choice, gate = (value == '1' for value in match.groups())
    return {'installed': installed, 'launcher_active': choice or gate}


def selected(installer):
    """Only an exact positive readback permits the optional physical test.

    Some TVs have no /usr/bin/python3, so use the interpreter chosen for setup.
    """
    try:
        command = installer._python_command([installer._python(), '-I', '-B', '-c', SELECTION_SCRIPT])
        reply = installer.remote.run(command, timeout=5)
    except Exception:
        # Installation is complete. A failed optional check must not undo it.
        return False
    return isinstance(reply, str) and reply.strip() == 'CYTV_SELECTED 1'


def recorded(installer):
    """Read-only: the mode recorded by the installation that is being replaced.

    None without a record; UNREADABLE when it is damaged or cannot be read.
    """
    try:
        command = installer._python_command([installer._python(), '-I', '-B', '-c', RECORD_SCRIPT])
        reply = installer.remote.run(command, timeout=10).strip()
        if reply == 'CYTV_HOME absent':
            return None
        if reply == 'CYTV_HOME home-chooser':
            return MANAGER
    except Exception:
        pass
    return UNREADABLE


def offer(installer, ask, write, *, current=None, keep=False):
    """Interactive fresh Root install: a separate Home button step.

    Shown only while Home Chooser is installed. Without it, or when the
    read-only probe cannot tell, the standard Root setup continues unchanged.

    A reinstallation passes the recorded mode as `current`: it becomes the
    default, and `keep` retains it without a question. If that mode or the state
    of Home Chooser cannot be read, the owner always chooses.
    """
    from . import prompts
    from .terminal import console
    try:
        state = observe(installer.remote)
    except UserError:
        if current is None:
            return None
        current = UNREADABLE
    else:
        if not state['installed']:
            if current is None or (current == STANDARD and not state['launcher_active']):
                return None
            current = UNREADABLE
        elif current == STANDARD and state['launcher_active']:
            current = UNREADABLE
        if keep and current in (MANAGER, STANDARD):
            return current
    write = console(write)
    write.heading(HEADING)
    write.option(1, CYTV_TITLE, CYTV_DETAIL)
    write.option(2, CHOOSER_TITLE, CHOOSER_DETAIL)
    prompt, default = (KEEP_PROMPT, 2) if current == MANAGER else (PROMPT, 1)
    if current == UNREADABLE:
        prompt, default = HEADING, None
    choice = MANAGER if prompts.number(ask, write, prompt, 1, 2, default=default) == 2 else STANDARD
    write(CHOOSER_TITLE if choice == MANAGER else CYTV_TITLE)
    return choice


def show_choice(choice, write):
    """Repeat the Home button choice before the owner confirms the installation."""
    if choice == MANAGER:
        write(CHOOSER_DETAIL)
    elif choice == STANDARD:
        write(CYTV_DETAIL)


def waiter(ask, write):
    """Interactive recheck until LG Home is selected in Home Chooser."""
    from . import prompts
    from .terminal import console
    write = console(write)

    def wait():
        write.heading('Select LG Home in Home Chooser')
        write(WAIT)
        return prompts.confirm('Check Home Chooser again?', ask, write, default=True)
    return wait


def require_lg_home(installer, *, required=False, wait=None, releasing=False):
    """Stop until no Home Chooser launcher is active.

    With `required`, a missing Home Chooser is an unmet prerequisite: never a
    silent fallback to Change Home. `wait` is an interactive callback that
    returns True to check again.
    """
    while True:
        state = observe(installer.remote, releasing=releasing)
        if required and not state['installed']:
            if releasing:
                raise UserError(UNVERIFIED, reason_code='root-requirements')
            raise UserError(NOT_INSTALLED, reason_code='home-chooser-missing')
        if not state['launcher_active']:
            return state
        if wait is None or not wait():
            raise UserError(LAUNCHER_ACTIVE, reason_code='home-chooser-launcher-active')


def wait_for_filter_release(installer, info, error, wait):
    """Offer a read-only retry only for a complete set of live Chooser targets."""
    probe = info.get('root_keyfilters_probe', {})
    entries = probe.get('entries', [])
    if (probe.get('state') != 'incompatible' or probe.get('predicate') != 'path-outside-contract'
            or not any(row['source'] == 'home-chooser-directory' for row in entries)):
        return False
    # A directory match never authorizes the generic Home takeover. Preserve the
    # original refusal if another integration or an unverified target is present.
    if not all(row['source'] == 'home-chooser-directory' and row['file_state'] == 'present'
               for row in entries):
        raise error
    require_lg_home(installer, required=True, wait=wait, releasing=True)
    return True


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
    return {'installed': ROOT_APP, 'home_changed': False,
            'launch_requested': False, 'external_home': MANAGER}
