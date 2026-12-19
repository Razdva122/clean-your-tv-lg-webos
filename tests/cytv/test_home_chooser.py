"""Home Chooser mode (#997): installer observation, recording and activation bypass."""
from pathlib import Path
from types import SimpleNamespace
import os
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

from cytv import home_chooser, i18n, state
from cytv.errors import UserError
from cytv.outcomes import EXTERNAL_HOME_NEXT, SetupOutcome


class ProbeRemote:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def run(self, command, timeout=30):
        self.calls.append(command)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, BaseException):
            raise reply
        return reply


def selection_installer(remote, python='/usr/bin/python3'):
    """The real command construction with the interpreter already chosen for setup."""
    from cytv.operations import Installer
    installer = Installer.__new__(Installer)
    installer.remote, installer._selected_python = remote, python
    return installer


def setUpModule():
    # Other suites may leave a translated language active; these assert English text.
    language = i18n.language_choice()
    i18n.set_language('en')
    unittest.addModuleCleanup(i18n.set_language, language)


class Console(list):
    frontend = 'console'

    def text(self):
        return ' '.join(' '.join(self).split())

    def __call__(self, text=''):
        self.append(text)

    def heading(self, text):
        self.append(text)

    def error(self, text):
        self.append(text)


class ObservationTests(unittest.TestCase):
    def test_probe_is_read_only_and_names_the_documented_paths(self):
        remote = ProbeRemote('CYTV_HOME_CHOOSER 1 0 0')
        self.assertEqual(home_chooser.observe(remote), {'installed': True, 'launcher_active': False})
        command = remote.calls[0]
        for path in (home_chooser.CHOICE, home_chooser.GATE_TARGET, home_chooser.INSTALLED, '/proc/self/mountinfo'):
            self.assertIn(path, command)
        for verb in ('rm ', 'mv ', 'umount', 'luna-send', '>', 'mount '):
            self.assertNotIn(verb, command.replace('mountinfo', ''))

    @unittest.skipUnless(os.name == 'posix', 'runs the TV shell probe')
    def test_selection_checks_only_the_exact_launcher_and_never_returns_other_app_ids(self):
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            choice = Path(tmp) / 'home'
            replies = []
            def run(command, timeout):
                replies.append(subprocess.check_output(
                    ['sh', '-c', command.replace(home_chooser.CHOICE, str(choice))], text=True))
                return replies[-1]
            installer = selection_installer(SimpleNamespace(run=run), sys.executable)
            def check(expected):
                replies.clear()
                self.assertIs(home_chooser.selected(installer), expected)
                self.assertEqual([reply.strip() for reply in replies], ['CYTV_SELECTED ' + str(int(expected))])
            check(False)
            for value, expected in [('other.home', False), ('com.cleanyourtv.root.preview.extra', False),
                                    ('com.cleanyourtv.root.preview', True), ('com.cleanyourtv.root.preview\n', True),
                                    ('com.cleanyourtv.root.preview\nother', False),
                                    ('com.cleanyourtv.root.preview' + ' ' * 4096, False),
                                    ('\tcom.cleanyourtv.root.preview\r\n', True)]:
                choice.write_text(value)
                check(expected)
                self.assertEqual(choice.read_bytes(), value.encode())
            choice.rename(Path(tmp) / 'target')
            choice.symlink_to('target')
            check(False)

    @unittest.skipUnless(os.name == 'posix', 'runs the TV shell probe')
    def test_filter_release_requires_absent_state_and_gate_and_readable_mounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker, mounts = root/'state', root/'mountinfo'
            command = (home_chooser.RELEASE_PROBE.replace(home_chooser.INSTALLED, str(root))
                       .replace(home_chooser.STATE_DIR, str(marker)).replace('/proc/self/mountinfo', str(mounts)))

            def probe():
                return subprocess.check_output(['sh', '-c', command], text=True)

            with self.assertRaises(subprocess.CalledProcessError):
                probe()
            mounts.write_text('1 0 0:1 / / ro - squashfs root ro\n')
            marker.mkdir()
            self.assertEqual(probe(), 'CYTV_HOME_CHOOSER 1 1 0')
            marker.rmdir()
            marker.symlink_to(root/'absent')
            self.assertEqual(probe(), 'CYTV_HOME_CHOOSER 1 1 0')
            marker.unlink()
            self.assertEqual(probe(), 'CYTV_HOME_CHOOSER 1 0 0')
            mounts.write_text('2 1 0:2 /gate /usr/bin/com.webos.app.home rw - tmpfs tmpfs rw\n')
            self.assertEqual(probe(), 'CYTV_HOME_CHOOSER 1 0 1')

    def test_choice_file_or_gate_mount_means_launcher_active(self):
        for reply in ('CYTV_HOME_CHOOSER 1 1 0', 'CYTV_HOME_CHOOSER 1 0 1', 'CYTV_HOME_CHOOSER 1 1 1\n'):
            with self.subTest(reply=reply):
                self.assertTrue(home_chooser.observe(ProbeRemote(reply))['launcher_active'])

    def test_unexpected_probe_reply_is_unverified(self):
        for reply in ('', 'CYTV_HOME_CHOOSER 1 0', 'CYTV_HOME_CHOOSER 2 0 0', None, OSError('ssh')):
            with self.subTest(reply=reply), self.assertRaises(UserError):
                home_chooser.observe(ProbeRemote(reply))


class AdmissionTests(unittest.TestCase):
    def installer(self, *replies):
        return SimpleNamespace(remote=ProbeRemote(*replies))

    def test_lg_home_selected_passes(self):
        state = home_chooser.require_lg_home(self.installer('CYTV_HOME_CHOOSER 1 0 0'), required=True)
        self.assertEqual(state, {'installed': True, 'launcher_active': False})

    def test_active_launcher_stops_without_interaction(self):
        with self.assertRaises(UserError) as caught:
            home_chooser.require_lg_home(self.installer('CYTV_HOME_CHOOSER 1 1 1'), required=True)
        self.assertEqual(caught.exception.reason_code, 'home-chooser-launcher-active')
        self.assertIn('Select LG Home in Home Chooser first', str(caught.exception))

    def test_interactive_wait_rechecks_until_lg_home_is_selected(self):
        installer = self.installer('CYTV_HOME_CHOOSER 1 1 1', 'CYTV_HOME_CHOOSER 1 0 1', 'CYTV_HOME_CHOOSER 1 0 0')
        wait = Mock(return_value=True)
        home_chooser.require_lg_home(installer, required=True, wait=wait)
        self.assertEqual(wait.call_count, 2)
        self.assertEqual(len(installer.remote.calls), 3)

    def test_declined_recheck_stops(self):
        with self.assertRaises(UserError) as caught:
            home_chooser.require_lg_home(self.installer('CYTV_HOME_CHOOSER 1 1 0'), wait=Mock(return_value=False))
        self.assertEqual(caught.exception.reason_code, 'home-chooser-launcher-active')

    def test_missing_home_chooser_is_an_unmet_prerequisite_without_fallback(self):
        # Also interactively: no waiting, no silent fallback to Change Home.
        for wait in (None, Mock(return_value=True)):
            with self.subTest(wait=wait), self.assertRaises(UserError) as caught:
                home_chooser.require_lg_home(self.installer('CYTV_HOME_CHOOSER 0 0 0'), required=True, wait=wait)
            self.assertEqual(caught.exception.reason_code, 'home-chooser-missing')
            self.assertIn('Homebrew Channel', str(caught.exception))
            if wait is not None:
                wait.assert_not_called()


class OfferTests(unittest.TestCase):
    def console(self):
        write = Console()
        write.option = lambda index, label, detail='': write.extend([label, detail])
        return write

    def test_without_home_chooser_there_is_no_step(self):
        for reply in ('CYTV_HOME_CHOOSER 0 0 0', 'garbage', OSError('ssh')):
            with self.subTest(reply=reply):
                write = self.console()
                installer = SimpleNamespace(remote=ProbeRemote(reply))
                ask = Mock(side_effect=AssertionError('no prompt'))
                self.assertIsNone(home_chooser.offer(installer, ask, write))
                self.assertEqual(write, [])

    def test_installed_home_chooser_gets_a_separate_step_defaulting_to_cytv(self):
        installer = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 1 0'))
        write = self.console()
        self.assertEqual(home_chooser.offer(installer, lambda prompt: '', write), home_chooser.STANDARD)
        text = write.text()
        for item in (home_chooser.HEADING, '[1] ' + home_chooser.CYTV_TITLE, '[2] ' + home_chooser.CHOOSER_TITLE):
            self.assertIn(item, text)
        self.assertEqual(home_chooser.offer(installer, lambda prompt: '1', self.console()), home_chooser.STANDARD)
        self.assertEqual(home_chooser.offer(installer, lambda prompt: '2', self.console()), 'home-chooser')

    def test_recorded_mode_becomes_the_default_for_a_reinstallation(self):
        installer = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 0 0'))
        prompts = []
        ask = lambda prompt: prompts.append(prompt) or ''
        manager = home_chooser.MANAGER
        self.assertEqual(home_chooser.offer(installer, ask, self.console(), current=manager), manager)
        from cytv.desktop import Prompt
        self.assertEqual((Prompt(prompts[0]).default, Prompt(prompts[0]).title), ('2', 'Home button'))
        self.assertEqual(home_chooser.offer(installer, lambda prompt: '1', self.console(), current=manager),
                         home_chooser.STANDARD)
        self.assertEqual(home_chooser.offer(installer, self.fail, self.console(), current=manager, keep=True), manager)

    def test_the_owner_chooses_when_the_mode_or_home_chooser_is_unreadable(self):
        manager, unreadable = home_chooser.MANAGER, home_chooser.UNREADABLE
        standard = home_chooser.STANDARD
        for reply, current in [('CYTV_HOME_CHOOSER 1 0 0', unreadable), (OSError('ssh'), manager),
                               (OSError('ssh'), standard), ('CYTV_HOME_CHOOSER 0 0 0', manager),
                               ('CYTV_HOME_CHOOSER 0 1 0', standard), ('CYTV_HOME_CHOOSER 1 1 0', standard)]:
            for keep in (False, True):
                with self.subTest(reply=reply, current=current, keep=keep):
                    installer = SimpleNamespace(remote=ProbeRemote(reply))
                    for answer, expected in [('1', standard), ('2', manager)]:
                        replies = iter(['', answer])
                        self.assertEqual(home_chooser.offer(installer, lambda _: next(replies), self.console(),
                                                            current=current, keep=keep), expected)
                        self.assertIsNone(next(replies, None))

    def test_absent_chooser_and_standard_record_need_no_choice(self):
        installer = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 0 0 0'))
        for keep in (False, True):
            self.assertIsNone(home_chooser.offer(installer, self.fail, self.console(),
                                                current=home_chooser.STANDARD, keep=keep))

    def test_only_explicit_absence_skips_the_reinstall_question(self):
        for reply in ('', 'unexpected', 'CYTV_HOME absent\nextra', OSError('ssh'), UserError('denied')):
            with self.subTest(reply=reply):
                installer = selection_installer(ProbeRemote(reply))
                self.assertEqual(home_chooser.recorded(installer), home_chooser.UNREADABLE)

    @unittest.skipUnless(os.name == 'posix', 'runs the TV record reader')
    def test_record_probe_distinguishes_absence_from_damaged_or_unsafe_files(self):
        import shlex
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'state'
            path = root/'external-home.json'
            def run(command, timeout):
                args = [arg.replace('/var/lib/clean-your-tv-root', str(root))
                        .replace('EXPECTED_UID = 0', f'EXPECTED_UID = {os.getuid()}')
                        for arg in shlex.split(command)]
                return subprocess.check_output(args, text=True, timeout=timeout)
            installer = selection_installer(SimpleNamespace(run=run), sys.executable)
            def check(expected):
                self.assertEqual(home_chooser.recorded(installer), expected)
            check(None)
            root.mkdir(mode=0o700)
            check(None)
            valid = '{"schema":1,"manager":"home-chooser"}'
            for value in ('', '{', '[]', valid.replace('1', 'true'), valid.replace('1', '1.0'),
                          '{"schema":1,"manager":"other","manager":"home-chooser"}',
                          valid.replace('home-chooser', 'other'), valid[:-1] + ',"extra":1}', valid + ' '*65536):
                with self.subTest(sample=value[:64]):
                    path.write_text(value)
                    check(home_chooser.UNREADABLE)
            path.write_text(valid)
            path.chmod(0o600)
            check(home_chooser.MANAGER)
            path.chmod(0o622)
            check(home_chooser.UNREADABLE)
            path.chmod(0o600)
            root.chmod(0o722)
            check(home_chooser.UNREADABLE)
            root.chmod(0o700)
            other = root/'copy'
            os.link(path, other)
            check(home_chooser.UNREADABLE)
            path.unlink()
            path.symlink_to(other)
            check(home_chooser.UNREADABLE)
            path.unlink()
            path.mkdir()
            check(home_chooser.UNREADABLE)

    def test_option_details_stay_short(self):
        # The desktop list is as wide as its longest entry.
        # Change Home stays off in Home Chooser mode, so that option does not name it.
        self.assertNotIn('Change Home', home_chooser.CHOOSER_DETAIL)
        self.addCleanup(i18n.set_language, 'en')
        for title, detail in ((home_chooser.CYTV_TITLE, home_chooser.CYTV_DETAIL),
                              (home_chooser.CHOOSER_TITLE, home_chooser.CHOOSER_DETAIL)):
            for language in i18n.LANGUAGES:
                if language == 'auto':
                    continue
                with self.subTest(language=language, title=title):
                    i18n.set_language(language)
                    text = i18n.translate(title) + ' — ' + i18n.translate(detail)
                    self.assertLessEqual(len(text), 100, text)

    def test_home_button_step_is_translated(self):
        from cytv.desktop import Prompt
        self.addCleanup(i18n.set_language, 'en')
        # The desktop window shows the prompt without its default choice.
        title = Prompt(home_chooser.PROMPT).title
        self.assertEqual(title, 'Home button')
        for language in i18n.LANGUAGES:
            if language in ('auto', 'en'):
                continue
            with self.subTest(language=language):
                i18n.set_language(language)
                self.assertNotEqual(i18n.translate(title), title)

    def test_selected_option_is_repeated_under_the_question(self):
        installer = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 0 0'))
        for reply, title in (('', home_chooser.CYTV_TITLE), ('1', home_chooser.CYTV_TITLE),
                             ('2', home_chooser.CHOOSER_TITLE)):
            with self.subTest(reply=reply):
                write = self.console()
                home_chooser.offer(installer, lambda prompt: reply, write)
                self.assertEqual(write[-1].strip(), title)

    def test_waiter_asks_to_select_lg_home(self):
        write = Console()
        wait = home_chooser.waiter(lambda prompt: '', write)
        self.assertTrue(wait())
        self.assertIn(home_chooser.WAIT, write.text())


class RecordTests(unittest.TestCase):
    def installer(self, status):
        actions = []

        def action(name, **kwargs):
            actions.append(name)
            if name == 'external-home':
                return {'returnValue': True, 'result': {'external_home': 'home-chooser', 'changed': True}}
            if name == 'status':
                return {'returnValue': True, 'result': status}
            raise AssertionError(name)
        return SimpleNamespace(root_action=action, progress=Mock()), actions

    def test_record_reads_back_mode_and_off_state(self):
        installer, actions = self.installer({'external_home': 'home-chooser',
                                             'intent': {'phase': 'disabled', 'enabled': False}})
        result = home_chooser.record(installer)
        self.assertEqual(actions, ['external-home', 'status'])
        self.assertEqual(result['external_home'], 'home-chooser')
        self.assertIs(result['home_changed'], False)
        self.assertIs(result['launch_requested'], False)

    def test_record_rejects_missing_mode_or_active_routing(self):
        for status in ({'intent': {'phase': 'disabled', 'enabled': False}},
                       {'external_home': 'home-chooser', 'intent': {'phase': 'active', 'enabled': True}},
                       {'external_home': 'invalid', 'intent': None}):
            with self.subTest(status=status), self.assertRaises(UserError):
                home_chooser.record(self.installer(status)[0])


class OutcomeTests(unittest.TestCase):
    def outcome(self, selected=lambda: True):
        outcome = SetupOutcome(Mock(), {})
        outcome.begin()
        outcome.external_home(selected)
        return outcome

    def test_non_interactive_review_points_to_home_chooser_without_prompt(self):
        outcome = self.outcome()
        write = Console()
        outcome.review_home(Mock(side_effect=AssertionError('no prompt')), write, non_interactive=True)
        self.assertEqual(write, [EXTERNAL_HOME_NEXT])
        self.assertEqual(outcome.values['home_button'], 'not-tested')
        outcome.begin()
        self.assertFalse(outcome.external)

    def test_later_or_cancel_keeps_verified_packages_without_a_home_result(self):
        for answer in ('n', EOFError(), KeyboardInterrupt()):
            with self.subTest(answer=answer):
                outcome = self.outcome(lambda: False)
                outcome.packages_verified()
                write = Console()
                ask = Mock(side_effect=[answer])
                outcome.review_home(ask, write)
                self.assertEqual(ask.call_count, 1)
                self.assertNotIn('physical TV remote', write.text())
                self.assertEqual(outcome.values['home_button'], 'not-tested')
                self.assertEqual(outcome.values['packages'], 'verified')

    def test_recheck_advances_only_on_positive_selection_and_still_requires_a_press(self):
        remote = ProbeRemote(OSError('offline'), 'unexpected', 'CYTV_SELECTED 0', 'CYTV_SELECTED 1')
        outcome = self.outcome(lambda: home_chooser.selected(selection_installer(remote)))
        ask = Mock(side_effect=['y', 'y', 'y', '1'])
        write = Console()
        write.option = lambda index, label: write.append(label)
        outcome.review_home(ask, write)
        self.assertEqual(len(remote.calls), 4)
        self.assertIn('Clean Your TV Home', write.text())
        self.assertEqual(outcome.values['home_button'], 'confirmed-by-user')

    def test_physical_home_press_is_checked_after_selecting_cytv_in_home_chooser(self):
        from cytv.outcomes import EXTERNAL_HOME_DETAILS, EXTERNAL_HOME_SELECT
        for answer, result, status in (('1', 'confirmed-by-user', 'pass'), ('2', 'not-working', 'fail'),
                                       ('3', 'not-working', 'fail'), ('4', 'not-tested', 'unknown')):
            with self.subTest(answer=answer):
                outcome = self.outcome()
                write = Console()
                write.option = lambda index, label: write.append(label)
                outcome.review_home(lambda prompt: answer, write)
                self.assertNotIn(EXTERNAL_HOME_SELECT, write.text())
                self.assertEqual(outcome.values['home_button'], result)
                args = outcome.checks.update.call_args.args
                self.assertEqual(args[:2], ('home-button', status))
                if answer == '2':
                    self.assertEqual(args[2], EXTERNAL_HOME_DETAILS['lg-home'])
                if answer == '4':
                    self.assertIn('has not been checked', args[2])


class InstallerReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = state.Store(Path(self.tmp.name) / 'host')
        self.profile = state.target('fixture.local', 'root')

    def installer(self):
        from cytv.operations import Installer
        installer = Installer.__new__(Installer)
        installer.store, installer.profile = self.store, self.profile
        installer.outcome = Mock()
        return installer

    def test_record_requires_the_original_receipt_to_name_home_chooser(self):
        installer = self.installer()
        self.store.begin(self.profile, 'install', stage='verify')
        with self.assertRaises(UserError):
            installer.record_home_manager()
        self.assertIsNotNone(self.store.pending(self.profile))

    def test_record_finishes_the_receipt_without_activation(self):
        installer = self.installer()
        installer.home_manager = 'home-chooser'
        self.store.begin(self.profile, 'install', stage='verify', **installer.home_manager_receipt())
        installer.activate_root = Mock(side_effect=AssertionError('never activates'))
        installer.root_action = RecordTests().installer({'external_home': 'home-chooser', 'intent': None})[0].root_action
        installer.progress = Mock()
        order = []
        installer.stop_root_helper_for_activation = Mock(side_effect=lambda **kwargs: order.append('helper'))
        installer.outcome.external_home.side_effect = lambda selected: order.append('recorded')
        result = installer.record_home_manager()
        self.assertEqual(result['external_home'], 'home-chooser')
        self.assertIsNone(self.store.pending(self.profile))
        installer.outcome.external_home.assert_called_once()
        # An existing Home Helper is stopped and verified idle before the handoff.
        self.assertEqual(order, ['helper', 'recorded'])
        installer.stop_root_helper_for_activation.assert_called_once_with(failure=home_chooser.HELPER_RUNNING)

    def test_selection_uses_the_private_python_on_a_tv_without_system_python(self):
        # OLED48A19LA has no /usr/bin/python3: the fixed path never saw the selection.
        private = '/var/lib/clean-your-tv-python/fixture/bin/python3.13'
        calls = []

        def run(command, timeout=30):
            calls.append(command)
            if '/usr/bin/python3' in command or private not in command:
                raise OSError('sh: /usr/bin/python3: not found')
            return 'CYTV_SELECTED 1\n'

        installer = self.installer()
        installer.outcome = SetupOutcome(Mock(), {})
        installer.outcome.begin()
        installer.home_manager = 'home-chooser'
        installer.remote, installer._selected_python = SimpleNamespace(run=run), private
        self.store.begin(self.profile, 'install', stage='verify', **installer.home_manager_receipt())
        installer.root_action = RecordTests().installer({'external_home': 'home-chooser', 'intent': None})[0].root_action
        installer.progress = Mock()
        installer.stop_root_helper_for_activation = Mock()
        installer.record_home_manager()
        self.assertEqual(calls, [])
        no_prompt = Mock(side_effect=AssertionError('selection already detected'))
        self.assertTrue(installer.outcome.wait_for_selection(no_prompt, Console()))
        self.assertEqual(len(calls), 1)
        self.assertIn('PYTHONNOUSERSITE=1', calls[0])

    def test_running_helper_keeps_the_receipt_and_never_records(self):
        installer = self.installer()
        installer.home_manager = 'home-chooser'
        self.store.begin(self.profile, 'install', stage='verify', **installer.home_manager_receipt())
        installer.root_action = Mock(side_effect=AssertionError('never records'))
        installer.stop_root_helper_for_activation = Mock(side_effect=UserError(home_chooser.HELPER_RUNNING))
        with self.assertRaisesRegex(UserError, 'Change Home stays off'):
            installer.record_home_manager()
        self.assertEqual(self.store.pending(self.profile)['home_manager'], 'home-chooser')

    def test_helper_stop_never_enables_routing(self):
        from cytv.operations import Installer
        installer = self.installer()
        installer.progress = Mock()
        installer.stop_helper = Mock()
        installer.helper_retry = Mock(return_value=False)
        installer._python = Mock(return_value='/usr/bin/python3')
        installer._python_command = lambda command: ' '.join(command)
        installer.remote = Mock()
        installer.remote.run.return_value = 'busy'
        with self.assertRaisesRegex(UserError, 'Change Home stays off'):
            Installer.stop_root_helper_for_activation(installer, failure=home_chooser.HELPER_RUNNING)
        installer.remote.luna.assert_not_called()
        self.assertNotIn('enable', installer.remote.run.call_args.args[0])

    def test_mode_is_root_only(self):
        from cytv.operations import Installer
        self.assertIsNone(Installer.home_manager)
        installer = self.installer()
        installer.home_manager = 'home-chooser'
        installer.profile = state.target('fixture.local', 'no-root')
        with self.assertRaisesRegex(UserError, 'Root installation'):
            installer.install({'apps': [], 'inputs': []})


if __name__ == '__main__':
    unittest.main()
