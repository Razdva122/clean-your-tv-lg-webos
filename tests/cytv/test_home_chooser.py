"""Home Chooser mode (#997): installer observation, recording and activation bypass."""
from pathlib import Path
from types import SimpleNamespace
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

    def test_interactive_wait_until_home_chooser_is_installed(self):
        installer = self.installer('CYTV_HOME_CHOOSER 0 0 0', 'CYTV_HOME_CHOOSER 1 1 0', 'CYTV_HOME_CHOOSER 1 0 0')
        reasons = []

        def wait(missing=False):
            reasons.append(missing)
            return True
        home_chooser.require_lg_home(installer, required=True, wait=wait)
        self.assertEqual(reasons, [True, False])

    def test_declined_install_first_stops_with_hint(self):
        with self.assertRaises(UserError) as caught:
            home_chooser.require_lg_home(self.installer('CYTV_HOME_CHOOSER 0 0 0'), required=True,
                                         wait=lambda missing=False: False)
        self.assertEqual(caught.exception.reason_code, 'home-chooser-missing')

    def test_missing_home_chooser_is_required_for_the_mode(self):
        with self.assertRaises(UserError) as caught:
            home_chooser.require_lg_home(self.installer('CYTV_HOME_CHOOSER 0 0 0'), required=True)
        self.assertEqual(caught.exception.reason_code, 'home-chooser-missing')
        self.assertIn('Homebrew Channel', str(caught.exception))


class OfferTests(unittest.TestCase):
    def test_offer_is_always_shown_and_defaults_to_no_without_home_chooser(self):
        for reply in ('CYTV_HOME_CHOOSER 0 0 0', 'garbage', OSError('ssh')):
            with self.subTest(reply=reply):
                write = Console()
                installer = SimpleNamespace(remote=ProbeRemote(reply))
                self.assertIsNone(home_chooser.offer(installer, lambda prompt: '', write))
                self.assertIn(home_chooser.OFFER, write.text())
                self.assertEqual(home_chooser.offer(installer, lambda prompt: 'y', Console()), 'home-chooser')

    def test_offer_defaults_to_home_chooser_when_installed_and_can_be_declined(self):
        installer = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 1 0'))
        self.assertEqual(home_chooser.offer(installer, lambda prompt: '', Console()), 'home-chooser')
        self.assertIsNone(home_chooser.offer(installer, lambda prompt: 'n', Console()))

    def test_waiter_asks_to_install_home_chooser_first(self):
        write = Console()
        wait = home_chooser.waiter(lambda prompt: '', write)
        self.assertTrue(wait(missing=True))
        self.assertIn(home_chooser.INSTALL_FIRST, write.text())
        self.assertTrue(wait())
        self.assertIn(home_chooser.WAIT, write.text())


class RemovalTests(unittest.TestCase):
    def test_no_hint_without_active_launcher_or_on_probe_failure(self):
        for reply in ('CYTV_HOME_CHOOSER 0 0 0', 'CYTV_HOME_CHOOSER 1 0 0', OSError('ssh')):
            with self.subTest(reply=reply):
                write = Console()
                home_chooser.before_removal(SimpleNamespace(remote=ProbeRemote(reply)),
                                            Mock(side_effect=AssertionError('no prompt')), write)
                self.assertEqual(write, [])

    def test_hint_rechecks_until_lg_home_and_never_blocks(self):
        installer = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 1 1', 'CYTV_HOME_CHOOSER 1 0 0'))
        write = Console()
        home_chooser.before_removal(installer, lambda prompt: '', write)
        self.assertIn(home_chooser.REMOVE_FIRST, write.text())
        self.assertEqual(len(installer.remote.calls), 2)
        declined = SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 1 0'))
        home_chooser.before_removal(declined, lambda prompt: 'n', Console())
        self.assertEqual(len(declined.remote.calls), 1)

    def test_non_interactive_removal_only_shows_hint(self):
        write = Console()
        home_chooser.before_removal(SimpleNamespace(remote=ProbeRemote('CYTV_HOME_CHOOSER 1 1 0')),
                                    Mock(side_effect=AssertionError('no prompt')), write, interactive=False)
        self.assertIn(home_chooser.REMOVE_FIRST, write.text())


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
    def outcome(self):
        outcome = SetupOutcome(Mock(), {})
        outcome.begin()
        outcome.external_home()
        return outcome

    def test_non_interactive_review_points_to_home_chooser_without_prompt(self):
        outcome = self.outcome()
        write = Console()
        outcome.review_home(Mock(side_effect=AssertionError('no prompt')), write, non_interactive=True)
        self.assertEqual(write, [EXTERNAL_HOME_NEXT])
        self.assertEqual(outcome.values['home_button'], 'not-tested')
        outcome.begin()
        self.assertFalse(outcome.external)

    def test_physical_home_press_is_checked_after_selecting_cytv_in_home_chooser(self):
        from cytv.outcomes import EXTERNAL_HOME_DETAILS, EXTERNAL_HOME_SELECT
        for answer, result, status in (('1', 'confirmed-by-user', 'pass'), ('2', 'not-working', 'fail'),
                                       ('3', 'not-working', 'fail'), ('4', 'not-tested', 'unknown')):
            with self.subTest(answer=answer):
                outcome = self.outcome()
                write = Console()
                write.option = lambda index, label: write.append(label)
                outcome.review_home(lambda prompt: answer, write)
                self.assertIn(EXTERNAL_HOME_SELECT, write.text())
                self.assertEqual(outcome.values['home_button'], result)
                args = outcome.checks.update.call_args.args
                self.assertEqual(args[:2], ('home-button', status))
                if answer == '2':
                    self.assertEqual(args[2], EXTERNAL_HOME_DETAILS['lg-home'])
                if answer == '4':
                    self.assertEqual(args[2], EXTERNAL_HOME_NEXT)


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
        result = installer.record_home_manager()
        self.assertEqual(result['external_home'], 'home-chooser')
        self.assertIsNone(self.store.pending(self.profile))
        installer.outcome.external_home.assert_called_once()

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
