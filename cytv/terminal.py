"""Small terminal layout with a readable plain-text fallback."""
import json
import os
import shutil
import sys
import textwrap
import webbrowser
from .i18n import translate as tr


def supports_ansi(stream=None):
    stream = sys.stdout if stream is None else stream
    if stream is None or not stream.isatty() or os.environ.get('TERM') == 'dumb':
        return False
    if os.name == 'nt':
        # Enable ANSI in classic Windows consoles as well as Windows Terminal.
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = ctypes.c_void_p
        kernel.GetConsoleMode.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong))
        kernel.SetConsoleMode.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
        handle, mode = kernel.GetStdHandle(-12 if stream is sys.stderr else -11), ctypes.c_ulong()
        if not kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel.SetConsoleMode(handle, mode.value | 4))
    return True


class Console:
    frontend = 'console'
    def __init__(self, write=print, width=None, interactive=None, color=None):
        self.raw = write
        self.width = max(24, min(76, width or shutil.get_terminal_size((80, 24)).columns))
        self.interactive = write is print and supports_ansi() if interactive is None else interactive
        self.color = self.interactive and 'NO_COLOR' not in os.environ if color is None else color

    def __call__(self, message=''):
        self.text(message)

    def text(self, message, bold=False):
        for line in tr(message).split('\n'):
            if not line:
                self.raw('')
                continue
            indent = '  ' + line[:len(line) - len(line.lstrip())]
            rendered = textwrap.fill(line.strip(), width=self.width, initial_indent=indent,
                                     subsequent_indent=indent, break_long_words=False, break_on_hyphens=False)
            self.raw(self.bold(rendered) if bold else rendered)

    def bold(self, text):
        return '\x1b[1m' + text + '\x1b[0m' if self.color else text

    def error(self, message, heading=False):
        if heading:
            self.raw('')
        for line in tr(message).split('\n'):
            rendered = textwrap.fill(line, width=self.width, initial_indent='  ', subsequent_indent='  ',
                                     break_long_words=False, break_on_hyphens=False)
            self.raw('\x1b[31m' + rendered + '\x1b[0m' if self.color else rendered)

    def heading(self, title):
        self.raw('')
        self.raw('  ' + self.bold(tr(title)))

    def step(self, number, title, clear=True):
        if self.interactive and clear:
            # Scroll the previous page into history before clearing the viewport.
            self.raw('\n' * max(1, shutil.get_terminal_size((80, 24)).lines))
            self.raw('\x1b[2J\x1b[H')
        self.raw('  ' + self.bold('Clean Your TV / LG webOS'))
        self.heading(f'CYTV  /  STEP {number} / 6')
        self.raw('  ' + self.bold(tr(title)))
        rule = '-' * (self.width - 4)
        self.raw('  ' + ('\x1b[38;2;255;76;32m' + rule + '\x1b[0m' if self.color else rule))
        self.raw('')

    def option(self, key, label, detail=''):
        self.raw('')
        self.text('[' + str(key) + '] ' + tr(label), bold=True)
        if detail:
            self('    ' + detail)

    def prompt(self, text):
        return '\n  ' + self.bold('> ' + tr(text))

    def reader(self, ask):
        return lambda prompt: ask(self.prompt(prompt))

    def report(self, path):
        self.heading('Diagnostic report')
        self.raw('  ' + str(path.resolve()))

    def issue(self, draft, *, ask=None):
        from .diagnostics import issue_url
        from .prompts import confirm

        url = issue_url(draft['title'])
        self.heading('Issue draft')
        self.raw(draft['title'])
        self.raw('')
        self.raw(draft['body'])
        self('')
        self('Copy the draft into the issue form. Only you can submit it.')
        self.raw(url)
        if ask is None:
            return
        if not self.interactive and not (self.raw is print and sys.stdin and sys.stdin.isatty()
                                         and sys.stdout and sys.stdout.isatty()):
            return
        try:
            if not confirm('Open issue form?', ask, self):
                return
        except (EOFError, KeyboardInterrupt, StopIteration):
            return
        try:
            if webbrowser.open(url):
                return
        except (OSError, webbrowser.Error):
            pass
        self.error('Could not open the browser. Open the displayed link manually.')

    def doctor_result(self, value):
        self.raw(json.dumps(value, indent=2))

    def status_result(self, value):
        self.raw(json.dumps(value, indent=2))

    def command_outcome(self, state, action):
        pass

    def check(self, event):
        from .checks import STATUS
        message = '[' + tr(STATUS[event['status']]) + '] ' + tr(event['label'])
        if event['status'] in ('fail', 'unknown'):
            self.error(message)
        else:
            self.text(message)
        if event['detail'] and event['status'] in ('fail', 'unknown'):
            self.text(event['detail'])

    def failure_help(self, value):
        self.heading(value['title'])
        self(value['detail'])
        self(value['next_step'])

    def recovery(self, profile):
        self('Review recovery options')

    def selected_profile(self, profile):
        pass

    def recovery_evidence(self, facts):
        from .recovery_evidence import display_rows
        if not facts or getattr(self, '_last_recovery_evidence', None) == facts:
            return
        self._last_recovery_evidence = facts
        for row in display_rows(facts):
            self.text(row)

    def recovery_plan(self, value):
        self.heading(value['summary'])
        self(value['next_step'])
        if self.frontend == 'console' and value.get('disposition') == 'clean-removal':
            from .recovery_ui import observed_stock_surface
            if surface := observed_stock_surface(value.get('removal_evidence')):
                self(surface)


class ResultConsole(Console):
    """Return one machine-readable result without terminal progress text."""

    def __init__(self, write):
        super().__init__(lambda _: None, interactive=False)
        self.output = write.raw if isinstance(write, Console) else write
        self.result = {}
        self.outcome = None
        self.report_path = None

    def status_result(self, value):
        self.result = value

    doctor_result = status_result

    def report(self, path):
        self.report_path = str(path.resolve())

    def command_outcome(self, state, action):
        self.outcome = {'state': state, 'action': action}

    def recovery_plan(self, value):
        from .recovery_ui import command_outcome
        if outcome := command_outcome(value):
            self.command_outcome(*outcome)

    def finish(self, exit_code):
        fallback = {0: 'checked', 130: 'cancelled'}.get(exit_code, 'failed')
        value = dict(self.result, exit_code=exit_code,
                     outcome=self.outcome or {'state': fallback, 'action': 'none'})
        if self.report_path is not None:
            value['report_path'] = self.report_path
        self.output(json.dumps(value))
        return exit_code


def console(write):
    return write if isinstance(write, Console) else Console(write)
