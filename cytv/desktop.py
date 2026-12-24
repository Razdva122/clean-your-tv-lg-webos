"""Semantic desktop bridge; TV work never runs on the UI thread."""
import queue
import re
from dataclasses import dataclass, field

from .prompts import EXPLICIT_TV_CHOICE, RETRY_STORAGE_CHECK, RETRY_STORAGE_PROMPT, SSH_COMMAND_PROMPT
from .terminal import Console


@dataclass(repr=False)
class Prompt:
    label: str
    options: list = field(default_factory=list)
    secret: bool = False

    @property
    def credential_type(self):
        return getattr(self.label, 'credential_type', {
            'SSH key passphrase: ': 'key', 'Root SSH password (hidden): ': 'root',
            'Developer Mode passphrase: ': 'developer',
        }.get(self.label))

    @property
    def kind(self):
        if self.secret:
            return 'secret'
        if re.search(r'\[[Yy]/[Nn]\]', self.label):
            return 'confirm'
        if self.options:
            return 'choice'
        if 'Private key file' in self.label:
            return 'file'
        if 'Press Enter' in self.label:
            return 'ready'
        return 'text'

    @property
    def default(self):
        if self.kind == 'confirm':
            return 'y' if '[Y/n]' in self.label else 'n'
        match = re.search(r'\[(\d+)\]', self.label)
        return match.group(1) if match else ''

    @property
    def title(self):
        return re.sub(r'\s*\[[^]]+\]', '', self.label).strip().rstrip(':')


class DesktopConsole(Console):
    frontend = 'desktop'

    def __init__(self, emit):
        self.emit = emit
        self.options = []
        self.color = self.interactive = False
        self.raw = lambda text: emit('text', str(text).strip())

    def text(self, message, bold=False):
        message = str(message).strip()
        # These are keyboard instructions for the terminal, represented by controls here.
        if (not message or ' = ' in message or message.startswith(('q / Ctrl+C', 'Typing is hidden:', 'TV > Edition'))):
            return
        self.emit('text', message)

    def heading(self, title):
        self.emit('heading', title)

    def error(self, message, heading=False):
        # The window offers the failed attempt's report directly; CLI commands
        # remain useful only in the terminal adapter.
        message = {
            'Helper did not start diagnostics. Update to a release containing diagnostics and start Helper in Home settings, then try again.':
                'Home Helper did not confirm the start of recording. The cause is unknown.',
            'TV rejected the operation. Run cytv doctor; no automatic retry was attempted.':
                'The TV rejected this step. No automatic retry was attempted.',
            'TV package operation failed. Run cytv status before retrying.':
                'The TV package operation failed. No automatic retry was attempted.',
            'TV command failed. Run cytv doctor; retain the operation journal.':
                'TV command failed. Save the diagnostic report and keep recovery data.',
            'Operation could not be confirmed. Check TV connectivity and run cytv status or cytv doctor. Retain local and TV recovery state; do not retry blindly.':
                'Operation could not be confirmed. Save the diagnostic report and keep recovery data; do not retry blindly.',
        }.get(message, message)
        self.emit('error-heading' if heading else 'error', message)

    def step(self, number, title, clear=True):
        self.options = []
        self.emit('step', (number, title, clear))

    def option(self, key, label, detail=''):
        self.options.append((str(key), label, detail))

    def prompt(self, text):
        return text

    def reader(self, ask):
        return ask

    def report(self, path):
        self.emit('report', str(path.resolve()))

    def doctor_result(self, value):
        self.emit('doctor-result', value)

    def check(self, event):
        self.emit('check', event)

    def failure_help(self, value):
        super().failure_help(value)
        self.emit('failure-help', dict(value))

    def recovery_evidence(self, facts):
        self.emit('recovery-evidence', facts)

    def recovery_plan(self, value):
        super().recovery_plan(value)
        event = dict(value)
        if value.get('disposition') == 'clean-removal':
            from .recovery_ui import projected_removal_action
            event['removal_action'] = projected_removal_action(value)
        self.emit('recovery-plan', event)

    def recovery(self, profile):
        super().recovery(profile)
        self.emit('recovery', dict(profile))

    def selected_profile(self, profile):
        self.emit('selected-profile', {key:profile[key] for key in
                  ('host','edition','port','connection','root_variant') if key in profile})

    def icon_downloads(self, skip):
        self.emit('icon-downloads', skip)

    def ssh_command_result(self, result):
        self.emit('ssh-command-result', result)

    def root_reinstall(self):
        self.emit('root-reinstall', None)

    def installation_settings(self, value):
        settings = {key: value[key] for key in ('renewal', 'block_updates') if type(value.get(key)) is bool}
        if isinstance(value.get('tv_name'), str):
            settings['tv_name'] = value['tv_name']
        self.emit('installation-settings', settings)

    def debloat_guide(self, key, status):
        self.emit('debloat-guide', (key, status))

    def debloat_results(self, results):
        self.emit('debloat-results', dict(results))


class Channel:
    def __init__(self, emit):
        self.emit = emit
        self.console = DesktopConsole(emit)
        self.answers = queue.Queue()
        self.console.wait_for_chooser = self.wait_for_chooser

    def wait_for_chooser(self, selected):
        # Poll on the installer worker. Let the UI resolve the same prompt for
        # Later and auto-advance, so a late reply cannot answer the Home test.
        from .outcomes import EXTERNAL_HOME_SELECT
        while True:
            prompt = Prompt(EXTERNAL_HOME_SELECT)
            self.emit('prompt', prompt)
            for _ in range(60):
                try:
                    answer = self.answers.get(timeout=2)
                    break
                except queue.Empty:
                    if selected():
                        self.emit('chooser-selected', prompt)
                        answer = self.answers.get()
                        break
            else:
                self.emit('chooser-paused', prompt)
                answer = self.answers.get()
            if answer != 'retry':
                return answer == 'selected'

    def answer(self, value):
        self.answers.put(value)

    def ask(self, label, secret=False):
        options, self.console.options = self.console.options, []
        self.emit('prompt', Prompt(label, [] if secret else options, secret))
        value = self.answers.get()
        if value is None:
            raise EOFError
        return value

    def secret(self, label):
        return self.ask(label, secret=True)
