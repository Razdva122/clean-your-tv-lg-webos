"""Offline widget checks; never connect to a TV."""
import os
import runpy
import sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path
try:
    from PySide6.QtWidgets import QApplication, QPushButton, QLineEdit, QComboBox, QRadioButton, QDialog, QLabel, QScrollArea, QCheckBox
    from cytv.gui import Wizard, configure_appearance
    from cytv.desktop import Prompt
    HAS_QT = True
except ImportError:
    HAS_QT = False


@unittest.skipUnless(HAS_QT, 'Desktop build dependencies are optional for CLI tests')
class GuiTests(unittest.TestCase):
    def test_install_review_only_offers_fullscreen_when_enabled_and_submits_selection(self):
        for current, expected in (('popup', 'fullscreen'), ('fullscreen', 'popup'), (None, 'y')):
            w = Wizard()
            self.addCleanup(w.close)
            options = [(current, 'Full-screen Home', '')] if current else []
            w.show_prompt(Prompt('Install these versions? [Y/n]: ', options))
            toggle = w.form.findChild(QCheckBox, 'fullscreenHome')
            if current:
                self.assertEqual(toggle.isChecked(), current == 'fullscreen')
                toggle.click()
            else:
                self.assertIsNone(toggle)
            with patch.object(w, 'submit') as submit:
                next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
                submit.assert_called_once_with(expected)

    def test_home_recording_timeout_does_not_prescribe_update_or_restart(self):
        import json
        from unittest.mock import Mock
        from cytv import cli, i18n
        from cytv.desktop import DesktopConsole
        for language, observation in (
            ('ru', dict(state='failed', controller_running=False, relay_exit_code=27)),
            ('en', dict(state='ready', controller_running=True)),
            ('en', dict(state='stopped', controller_running=False)),
            ('en', dict(state='unavailable')),
            ('en', dict(state='unavailable', controller_running=False)),
            ('en', dict(state='ready', controller_running=False)),
            ('en', dict(state='failed', controller_running=True, relay_exit_code=27)),
            ('en', dict(state='failed', relay_exit_code=27)),
        ):
            with self.subTest(observation=observation), tempfile.TemporaryDirectory() as tmp:
                i18n.set_language(language)
                window = Wizard()
                self.addCleanup(window.close)
                window.command = 'home-diagnostics'
                window.operation_title = 'Home button diagnostics'
                remote = Mock()
                remote.run.side_effect = lambda command, **kw: json.dumps(observation) if 'node -e' in command else ''
                with patch('cytv.diagnostics.time') as clock:
                    clock.monotonic.side_effect = range(0, 150, 6)
                    result = cli.main(['home-diagnostics', '--host', '192.0.2.55', '--edition', 'no-root',
                                       '--home-scenario', 'usual-home', '--data-dir', tmp, '--language', language],
                                      ask=lambda _: 'y', write=DesktopConsole(window.receive), connect=lambda *a: remote)
                self.assertEqual(result, 2)
                window.receive('done', result)
                recording = json.loads(window.report.read_text())['helper_diagnostics']
                self.assertEqual(recording['failure_stage'], 'start-unacknowledged')
                self.assertEqual(recording['startup'], observation)
                self.assertEqual(window.title.text(), i18n.translate('Let’s resolve this'))
                self.assertEqual(remote.run.call_count, 2)
                self.assertEqual([json.loads(c.args[1])['cmd'] for c in remote.upload.call_args_list],
                                 ['diagnostics-start', 'diagnostics-stop'])
                self.assertIn('SSH', window.subtitle.text())
                self.assertNotIn('unknown', window.subtitle.text())
                self.assertIsNotNone(window.form.findChild(QPushButton, 'resultReport'))
                for panel in (window.content, window.details):
                    text = panel.toPlainText()
                    self.assertNotIn('Update to a release', text)
                    self.assertNotIn('start Helper in Home settings', text)
                    self.assertNotIn('try again', text)
                    self.assertNotIn('Обновитесь', text)
                    self.assertNotIn('запустите Helper', text)
                    self.assertNotIn('повторите попытку', text)
                    self.assertIn('не подтвердил начало записи' if language == 'ru' else 'did not confirm', text)
                if language == 'ru':
                    self.assertIn('На момент проверки Home Helper не работал', window.subtitle.text())
                else:
                    self.assertIn('Recording start unconfirmed', window.subtitle.text())
                    self.assertEqual('not running' in window.subtitle.text(), observation['state'] == 'stopped')

    def test_save_report_after_continuing_verified_root_removal(self):
        import json
        from cytv.operations import Installer
        from tests.cytv.clean_removal_fixture import prepare
        from tests.cytv.test_desktop_recovery import DesktopRecoveryTests

        fixture = DesktopRecoveryTests()
        fixture.app = self.app
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.store.finish(fixture.profile)
        prepare(fixture)
        fixture.store.request_clean_removal(fixture.profile)
        window = fixture.window()
        window.start('recover', fixture.profile)
        fixture.pump(lambda: window.pending is not None)
        self.assertIn('Check recovery options?', window.pending.label)
        window.submit('y')
        fixture.pump(lambda: window.pending is not None and 'Continue removing' in window.pending.label)

        continue_removal = Installer.continue_clean_removal
        def complete(installer, pending):
            result = continue_removal(installer, pending)
            return dict(result, device={'product': {'stage': 'requested'}, 'raw': 'PRIVATE_DEVICE_DETAIL'})

        with patch.object(Installer, 'continue_clean_removal', complete):
            window.submit('y')
            fixture.pump(lambda: not window.running)
        self.assertEqual(window.title.text(), 'Clean Your TV removal is verified.')
        self.assertEqual(fixture.device_removals, ['d' * 32])

        destination = fixture.root / 'exported.json'
        save = fixture.button(window, 'Save diagnostic report…')
        self.assertIsNotNone(save)
        with patch('cytv.gui.QFileDialog.getSaveFileName', return_value=(str(destination), 'JSON')):
            save.click()
        exported = destination.read_text(encoding='utf-8')
        report = json.loads(exported)
        self.assertEqual(report['removal']['state'], 'verified-clean')
        self.assertEqual(report['recovery']['state'], 'idle')
        self.assertNotIn('product', report['status'])
        self.assertNotIn('PRIVATE_DEVICE_DETAIL', exported)

    def test_home_chooser_prompt_advances_once_and_ignores_stale_selection(self):
        from cytv.desktop import Channel
        from cytv.outcomes import EXTERNAL_HOME_SELECT
        w = Wizard()
        self.addCleanup(w.close)
        w.channel = Channel(w.receive)
        def buttons():
            return {b.text(): b for b in w.form.findChildren(QPushButton)}
        prompt = Prompt(EXTERNAL_HOME_SELECT)
        w.receive('prompt', prompt)
        self.assertIn('Clean Your TV Home', w.content.toPlainText())
        buttons()['Later'].click()
        self.assertEqual(w.channel.answers.get_nowait(), 'later')
        next_prompt = Prompt(EXTERNAL_HOME_SELECT)
        w.receive('prompt', next_prompt)
        w.receive('chooser-selected', prompt)
        self.assertTrue(w.channel.answers.empty())
        w.receive('chooser-paused', next_prompt)
        buttons()['Check Home Chooser again?'].click()
        self.assertEqual(w.channel.answers.get_nowait(), 'retry')
        current = Prompt(EXTERNAL_HOME_SELECT)
        w.receive('prompt', current)
        w.receive('chooser-selected', current)
        self.assertEqual(w.channel.answers.get_nowait(), 'selected')
        self.assertIsNone(w.pending)

    def test_extended_search_discloses_network_contact_before_confirmation(self):
        w = Wizard()
        self.addCleanup(w.close)
        def buttons():
            return {b.text(): b for b in w.form.findChildren(QPushButton)}
        with patch.object(w, 'submit') as submit:
            for prompt in (Prompt('TV IP address: '),
                           Prompt('TV number [1]: ', [('0', 'Enter an IP address manually', '')])):
                w.show_prompt(prompt)
                buttons()['Extended search'].click()
                submit.assert_called_with('/extended')
            w.show_prompt(Prompt('Extended search', [('1', '10.0.1.0/24', '10.0.1.2')]))
            self.assertTrue(any('contacts other devices' in label.text() for label in w.form.findChildren(QLabel)))
            self.assertFalse(buttons()['Search this network'].isEnabled())
            w.form.findChild(QComboBox).setCurrentIndex(0)
            buttons()['Search this network'].click()
            submit.assert_called_with('1')
            buttons()['Back'].click()
            submit.assert_called_with('0')
            for prompt in (Prompt('TV number [1]: ', [('0', 'Add another TV', '')]),
                           Prompt('Enter an IP address manually')):
                w.show_prompt(prompt)
                self.assertNotIn('Extended search', buttons())

    def test_incomplete_frozen_distribution_keeps_maintenance_on_the_welcome_screen(self):
        shown = []
        with patch.object(sys, 'frozen', True, create=True), \
             patch.object(sys, '_MEIPASS', self.directory.name, create=True), \
             patch.object(sys, 'argv', ['cytv-desktop']), \
             patch('cytv.gui.QApplication', return_value=self.app), \
             patch.object(self.app, 'exec', return_value=0), \
             patch.object(Wizard, 'show', lambda window: shown.append(window)), self.assertRaises(SystemExit) as exit:
            runpy.run_module('cytv.desktop_entry', run_name='__main__')
        self.assertEqual(exit.exception.code, 0)
        window, = shown
        self.addCleanup(window.close)
        self.assertIn('Use a complete installer build.', window.content.toPlainText())
        self.assertNotIn('Turn on your LG webOS TV', window.content.toPlainText())
        self.assertFalse(window.findChild(QPushButton, 'setupTV').isEnabled())
        self.assertTrue(window.maintenance_toggle.isEnabled())
        self.assertTrue(window.diagnostics_toggle.isEnabled())

    def test_issue_draft_can_be_cancelled_or_edited_before_opening_the_form(self):
        from urllib.parse import parse_qs, urlparse
        from PySide6.QtWidgets import QPlainTextEdit

        calls = []
        w = Wizard(run=lambda *args, **kwargs: calls.append(args))
        self.addCleanup(w.close)
        report = Path(self.directory.name) / 'diagnostic.json'
        report.write_text('{"action":"install","edition":"no-root","phase":"install-packages"}',
                          encoding='utf-8')
        previous_report = report.read_bytes()
        w.receive('report', report)
        w.receive('done', 2)
        self.assertIn('install / install-packages', w.subtitle.text())
        issue = next(button for button in w.form.findChildren(QPushButton)
                     if button.text() == 'Open an issue')

        def preview():
            issue.click()
            return next(dialog for dialog in w.findChildren(QDialog) if dialog.isVisible())

        with patch('cytv.gui.QDesktopServices.openUrl', return_value=False) as browser:
            dialog = preview()
            next(button for button in dialog.findChildren(QPushButton)
                 if button.text() == 'Cancel').click()
            browser.assert_not_called()

            dialog = preview()
            title = next(entry for entry in dialog.findChildren(QLineEdit) if not entry.isReadOnly())
            editor = dialog.findChild(QPlainTextEdit)
            self.assertIn('No-root install', title.text())
            self.assertIn('Observed phase: install-packages', editor.toPlainText())
            title.setText('[cytv] Установка / 電視 & Home')
            editor.appendPlainText('My own observation')
            buttons = {button.text(): button for button in dialog.findChildren(QPushButton)}
            buttons['Copy draft'].click()
            self.assertEqual(QApplication.clipboard().text(), editor.toPlainText())
            browser.assert_not_called()

            exported = report.with_name('exported.json')
            with patch('cytv.gui.QFileDialog.getSaveFileName', return_value=(str(exported), 'JSON')):
                buttons['Save diagnostic report…'].click()
            self.assertEqual(exported.read_bytes(), previous_report)

            buttons['Open issue form'].click()
            browser.assert_called_once()
            link = browser.call_args.args[0].toString()
            parsed = urlparse(link)
            self.assertEqual((parsed.netloc, parsed.path),
                             ('github.com', '/Razdva122/clean-your-tv-lg-webos/issues/new'))
            self.assertEqual(parse_qs(parsed.query),
                             {'template': ['cytv.yml'], 'title': [title.text()]})
            fallback = next(entry for entry in dialog.findChildren(QLineEdit) if entry.isReadOnly())
            self.assertTrue(fallback.isVisible())
            self.assertEqual(parse_qs(urlparse(fallback.text()).query), parse_qs(parsed.query))
            self.assertTrue(dialog.isVisible())
            self.assertTrue(any('Copy draft' in label.text() and label.isVisible()
                                for label in dialog.findChildren(QLabel)))
            fallback.selectAll()
            fallback.copy()
            self.assertEqual(QApplication.clipboard().text(), fallback.text())
            buttons['Copy draft'].click()
            self.assertEqual(QApplication.clipboard().text(), editor.toPlainText())
            browser.assert_called_once()
        self.assertEqual(report.read_bytes(), previous_report)
        self.assertEqual(calls, [])

    def test_issue_draft_points_to_the_github_fields_in_every_language(self):
        from cytv import i18n
        w = Wizard()
        self.addCleanup(w.close)
        w.report = Path(self.directory.name) / 'diagnostic.json'
        w.report.write_text('{"action":"install","phase":"ssh-connect"}', encoding='utf-8')
        for language in set(i18n.LANGUAGES) - {'auto'}:
            with self.subTest(language=language):
                i18n.set_language(language)
                w.show_issue_draft()
                dialog = next(d for d in w.findChildren(QDialog) if d.isVisible())
                hints = [label.text() for label in dialog.findChildren(QLabel) if label.isVisible()]
                dialog.reject()
                self.assertTrue(any('What were you trying to do?' in text and 'What is visible now?' in text
                                    for text in hints), hints)
                self.assertTrue(any('JSON' in text and 'Saved diagnostic report' in text for text in hints), hints)

    def test_issue_draft_handles_a_missing_diagnostic(self):
        from PySide6.QtWidgets import QPlainTextEdit
        w = Wizard()
        self.addCleanup(w.close)
        report = Path(self.directory.name) / 'diagnostic.json'
        report.write_text('{}', encoding='utf-8')
        w.receive('report', report)
        w.receive('done', 2)
        report.unlink()
        with patch('cytv.gui.QDesktopServices.openUrl') as browser:
            next(button for button in w.form.findChildren(QPushButton)
                 if button.text() == 'Open an issue').click()
            dialog = next(dialog for dialog in w.findChildren(QDialog) if dialog.isVisible())
            self.assertIn('Reason: unknown', dialog.findChild(QPlainTextEdit).toPlainText())
            self.assertTrue(any('Include the visible error' in label.text()
                                for label in dialog.findChildren(QLabel)))
            self.assertFalse(any('Saved diagnostic report' in label.text()
                                 for label in dialog.findChildren(QLabel)))
            browser.assert_not_called()

    def test_successful_doctor_continues_setup_with_the_checked_connection(self):
        for profile in (
                {'host':'192.0.2.10','port':2222,'edition':'root','root_variant':'node012-beta'},
                {'host':'192.0.2.20','port':22,'edition':'no-root','connection':'root-ssh'}):
            with self.subTest(profile=profile):
                calls = []
                w = Wizard(run=lambda args, **kw: calls.append(args) or 0)
                self.addCleanup(w.close)
                w.command = 'doctor'
                w.receive('selected-profile', profile)
                w.receive('text', 'Connecting to the TV…')
                w.receive('doctor-result', {'device':{}, 'deployment_stage':'absent', 'pending':None})
                w.receive('done', 0)
                self.assertEqual(calls, [], 'A check must not start setup automatically')
                self.assertEqual(w.title.text(), 'Connected to your TV')
                self.assertNotIn('deployment_stage', w.content.toPlainText())
                self.assertIn('deployment_stage', w.details.toPlainText())
                self.assertTrue(w.details.isHidden())
                buttons = {b.text():b for b in w.form.findChildren(QPushButton)}
                self.assertTrue(buttons['Continue setup'].isDefault())
                self.assertFalse(buttons['Back to start'].isDefault())
                buttons['Continue setup'].click()
                self.pump(lambda: not w.running)
                args = calls[0]
                self.assertEqual(args[0], 'install')
                for field, value in profile.items():
                    self.assertEqual(args[args.index('--'+field.replace('_','-'))+1], str(value))
                self.assertNotIn('--yes', args)
                self.assertNotIn('--report', args)
                self.assertIsNone(w.doctor_result)

    def test_doctor_explains_previous_root_installation_without_claiming_acceptance(self):
        w = Wizard(); self.addCleanup(w.close)
        w.command = 'doctor'
        w.receive('selected-profile', {'host':'192.0.2.10','port':22,'edition':'root'})
        w.receive('doctor-result', {'deployment_stage':'installed-recovery-only',
            'device':{'result':{'intent':{'enabled':False},'recovery':{'integrity_verified':True}}},
            'pending':None,'can_resume_root_setup':False})
        w.receive('done', 0)
        self.assertIn('previous Clean Your TV installation', w.content.toPlainText())
        self.assertIn('Home control is off', w.content.toPlainText())
        self.assertIn('ask before making changes', w.content.toPlainText())
        self.assertNotIn('integrity_verified', w.content.toPlainText())
        w.details_toggle.click()
        self.assertFalse(w.details.isHidden())
        self.assertIn('integrity_verified', w.details.toPlainText())
        w.home()
        self.assertIsNone(w.doctor_result)

    def test_doctor_keeps_recovery_ahead_of_setup_and_never_offers_setup_on_failure(self):
        for result, code in (({'pending':{'action':'install'}}, 0),
                             ({'active_operation':'a'*32}, 0), ({}, 1), ({}, 130)):
            with self.subTest(result=result, code=code):
                w = Wizard(); self.addCleanup(w.close)
                w.command = 'doctor'
                w.receive('selected-profile', {'host':'192.0.2.10','port':22,'edition':'root'})
                w.receive('doctor-result', result)
                w.receive('done', code)
                buttons = {b.text():b for b in w.form.findChildren(QPushButton)}
                self.assertNotIn('Continue setup', buttons)
                if code == 0:
                    self.assertIn('Review recovery options', buttons)
                    self.assertTrue(buttons['Review recovery options'].isDefault())

    def test_recovery_review_replaces_the_previous_restart_banner(self):
        from cytv.recovery import REVIEW, KEPT
        from cytv.desktop import Channel
        w = Wizard(); self.addCleanup(w.close)
        w.command = 'recover'
        w.running = True
        w.channel = Channel(lambda *_: None)
        w.receive('recovery-plan', {'state':'waiting', 'disposition':'clean-removal',
            'summary':'Restart the TV to finish removal', 'reason':'restart-required',
            'removal':{'stage':'restart-required'}, 'actions':['continue-removal']})
        w.receive('text', 'Restart the TV completely, then choose Try again to finish removal.')
        w.receive('recovery-plan', {'state':'review','summary':REVIEW,'next_step':KEPT})
        w.receive('text', KEPT)
        w.show_prompt(Prompt('Check recovery options? [y/N]: '))
        self.assertNotIn('Restart the TV', w.subtitle.text())
        self.assertNotIn('Restart the TV', w.content.toPlainText())
        self.assertIn('Restart the TV', w.details.toPlainText())
        self.assertEqual(w.subtitle.text(), KEPT)
        w.running = False

    def test_unknown_package_result_rechecks_status_on_the_saved_connection(self):
        profile = {'host':'192.0.2.10', 'port':9922, 'edition':'no-root'}
        for command, code, reason in (
                ('recover', 0, 'original-terminal-unknown'), ('status', 2, 'connection-interrupted')):
            with self.subTest(command=command):
                calls = []
                w = Wizard(run=lambda args, **kw: calls.append(args) or 0)
                self.addCleanup(w.close)
                w.command = command
                w.receive('recovery', profile)
                w.receive('recovery-plan', {'state':'blocked', 'disposition':'no-root-package-check',
                    'reason':reason, 'summary':'The TV package result could not be verified.',
                    'next_step':'Keep recovery data.', 'actions':['check', 'retain-evidence']})
                w.receive('report', __file__)
                w.receive('done', code)
                buttons = {b.text(): b for b in w.form.findChildren(QPushButton)}
                self.assertIn('Check TV status', buttons)
                self.assertTrue(buttons['Check TV status'].isDefault())
                self.assertFalse(buttons['Save diagnostic report…'].isDefault())
                self.assertFalse(buttons['Back to start'].isDefault())
                self.assertIn('package result', w.title.text())
                buttons['Check TV status'].click()
                self.pump(lambda: not w.running)
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0][0], 'status')
                for field, value in profile.items():
                    self.assertEqual(calls[0][calls[0].index('--'+field)+1], str(value))

    def test_active_operation_only_offers_status_for_the_original_connection(self):
        profile = {'host':'192.0.2.10', 'port':9922, 'edition':'no-root'}
        calls = []
        w = Wizard(run=lambda args, **kw: calls.append(args) or 0)
        self.addCleanup(w.close)
        w.command = 'uninstall'
        w.receive('recovery', profile)
        w.receive('recovery-plan', {'state':'waiting', 'disposition':'operation-active',
            'summary':'Another operation is active for this TV', 'next_step':'Check TV status', 'actions':['check']})
        w.receive('done', 2)

        buttons = {button.text(): button for button in w.form.findChildren(QPushButton)}
        self.assertSetEqual(set(buttons), {'Check TV status', 'Back to start'})
        self.assertEqual(w.title.text(), 'Another operation is active for this TV')
        buttons['Check TV status'].click()
        self.pump(lambda: not w.running)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], 'status')
        for field, value in profile.items():
            self.assertEqual(calls[0][calls[0].index('--'+field)+1], str(value))

    def test_successful_doctor_russian_actions_fit_minimum_window(self):
        from cytv import i18n
        w = Wizard(); self.addCleanup(w.close)
        i18n.set_language('ru'); self.addCleanup(i18n.set_language, 'en')
        w.home(); w.resize(900, 680); w.show(); w.preview.hide()
        w.command = 'doctor'
        w.receive('selected-profile', {'host':'192.0.2.10','port':22,'edition':'root'})
        w.receive('doctor-result', {'deployment_stage':'installed-recovery-only',
            'device':{'result':{'intent':{'enabled':False}}}, 'pending':None})
        report = Path(self.directory.name) / 'doctor.json'; report.write_text('{}')
        w.receive('report', report)
        w.receive('done', 0)
        self.app.processEvents()
        self.assertIn('управление Home выключено', w.content.toPlainText())
        self.assertNotIn('home_enabled', w.content.toPlainText())
        for button in (w.details_toggle, w.cancel, *w.form.findChildren(QPushButton)):
            self.assertTrue(w.rect().contains(button.mapTo(w, button.rect().bottomRight())), button.text())
            self.assertGreaterEqual(button.width(), button.minimumSizeHint().width(), button.text())
        actions = {button.text(): button for button in w.form.findChildren(QPushButton)}
        proceed = actions['Продолжить настройку']
        self.assertTrue(proceed.isDefault())
        self.assertEqual(actions['Сохранить диагностический отчёт…'].width(), proceed.width())

    def test_translated_recovery_result_actions_fit_and_follow_keyboard(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QSignalSpy, QTest
        from cytv import i18n
        from cytv.errors import LocalRecoveryError
        from cytv.failure_help import for_error
        from cytv.recovery import SEPARATE

        no_root = {'host': '192.0.2.10', 'port': 9922, 'edition': 'no-root'}
        root = {'host': '192.0.2.10', 'port': 22, 'edition': 'root'}
        removal = {'disposition': 'clean-removal', 'summary': 'Removal is still in progress.'}
        restart = dict(removal, state='waiting', reason='restart-required')
        complete = dict(removal, state='complete', removed=True, verified_clean=True,
                        summary='Clean Your TV removal is verified.',
                        next_step=SEPARATE)
        storage_error = LocalRecoveryError('directory-access', storage_full=True, write_precheck=True)
        reset_error = type('BadHostKeyException', (Exception,), {})()
        report_action = 'Save diagnostic report…'
        cases = (
            ('install', [('selected-profile', no_root), ('failure-help',
                for_error(storage_error, 'prepare-payload', no_root))], 2, 'Try again', None),
            ('uninstall', [('recovery', no_root), ('recovery-plan', restart)], 2, 'Try again', None),
            ('uninstall', [('root-reinstall', True), ('selected-profile', root),
                ('recovery', root), ('recovery-plan', restart)], 2, 'Continue Root reinstallation', None),
            ('install', [('selected-profile', no_root), ('failure-help',
                for_error(reset_error, 'ssh-connect', no_root, has_reset_source=lambda: True))],
                2, report_action, 'Reconnect after factory reset'),
            ('uninstall', [('recovery', no_root), ('recovery-plan', complete)],
                0, 'Back to start', 'Set up my TV'),
        )
        report = Path(self.directory.name) / 'result.json'
        report.write_text('{}', encoding='utf-8')
        for language in i18n.LANGUAGES:
            if language == 'auto':
                continue
            for command, events, result, primary, secondary in cases:
                with self.subTest(language=language, action=primary, command=command):
                    with patch('cytv.i18n.system_languages', return_value=[language]):
                        w = Wizard()
                    try:
                        w.resize(w.minimumSize())
                        w.show()
                        w.activateWindow()
                        self.app.processEvents()
                        w.preview.hide()
                        w.command = command
                        w.button('Continue', lambda: None).setFocus()
                        for event, payload in events:
                            w.receive(event, payload)
                        w.receive('text', 'Read the result below before continuing.')
                        w.receive('report', report)
                        with (patch.object(w, 'saved_root_reinstall', return_value=True),
                              patch.object(w, 'start'), patch.object(w, 'home'), patch.object(w, 'save_report')):
                            w.receive('done', result)
                            self.app.processEvents()

                            self.assertEqual(w.size(), w.minimumSize())
                            buttons = w.form.findChildren(QPushButton)
                            actions = {b.text(): b for b in buttons}
                            default = actions[i18n.translate(primary)]
                            export = actions[i18n.translate(report_action)]
                            self.assertEqual([b for b in buttons if b.isDefault()], [default])
                            self.assertIs(self.app.focusWidget(), default)
                            primary_clicks = QSignalSpy(default.clicked)
                            QTest.keyClick(default, Qt.Key.Key_Return)
                            self.assertEqual(primary_clicks.count(), 1)

                            reached = set()
                            while (focused := self.app.focusWidget()) not in reached:
                                self.assertIsNotNone(focused)
                                reached.add(focused)
                                QTest.keyClick(focused, Qt.Key.Key_Tab)
                            for button in buttons:
                                self.assertIn(button, reached)
                                self.assertTrue(w.rect().contains(button.mapTo(w, button.rect().bottomRight())),
                                                button.text())
                                self.assertGreaterEqual(button.width(), button.minimumSizeHint().width(), button.text())
                            if secondary:
                                action = actions[i18n.translate(secondary)]
                                action.setFocus()
                                secondary_clicks = QSignalSpy(action.clicked)
                                QTest.keyClick(action, Qt.Key.Key_Return)
                                self.assertEqual(secondary_clicks.count(), 0)
                            export.setFocus()
                            export_clicks = QSignalSpy(export.clicked)
                            QTest.keyClick(export, Qt.Key.Key_Space)
                            self.assertEqual(export_clicks.count(), 1)
                    finally:
                        w.close()

    def test_debloat_restoration_defaults_to_skip_without_cancelling_removal(self):
        from cytv import debloat, i18n
        from cytv.desktop import Channel

        i18n.set_language('en')
        wizard = Wizard()
        self.addCleanup(wizard.close)
        wizard.command = 'uninstall'
        wizard.operation_title = 'Uninstall Clean Your TV'
        wizard.channel = Channel(wizard.receive)
        wizard.channel.console.step(1, 'Debloat restoration preview')
        wizard.channel.console('Sponsored tiles — Off → On')
        wizard.show_prompt(Prompt(debloat.RESTORE_PROMPT + ' [y/N]: '))
        self.assertIn('Sponsored tiles — Off → On', wizard.content.toPlainText())
        buttons = {button.text(): button for button in wizard.form.findChildren(QPushButton)}
        self.assertTrue(buttons[debloat.SKIP_RESTORE].isDefault())
        buttons[debloat.SKIP_RESTORE].click()
        self.assertEqual(wizard.channel.answers.get_nowait(), 'n')

    def test_skip_icons_does_not_close_wizard(self):
        import threading
        w = Wizard()
        self.addCleanup(w.close)
        event = threading.Event()
        self.assertTrue(w.skip_icons.isHidden())
        w.receive('icon-downloads', event)
        self.assertFalse(w.skip_icons.isHidden())
        w.skip_icons.click()
        self.assertTrue(event.is_set())
        self.assertTrue(w.skip_icons.isHidden())
        w.receive('icon-downloads', None)
        self.assertIsNone(w.icon_stop)

    def test_final_customization_prefills_existing_name_validates_and_submits(self):
        import json
        from cytv import i18n
        from cytv.desktop import Channel
        from cytv.install_settings import PROMPT
        w=Wizard();self.addCleanup(w.close)
        i18n.set_language('en')
        w.channel=Channel(lambda *_:None)
        w.selected_profile = {'edition': 'root'}
        from types import SimpleNamespace
        from unittest.mock import Mock
        from cytv import install_settings, package
        point = {'id': package.ROOT_APP, 'launchPointId': package.ROOT_APP + '_default', 'title': 'Existing'}
        remote = Mock()
        remote.luna.side_effect = [{}, {'returnValue': True, 'launchPoints': [point]}]
        current = install_settings.read_current(SimpleNamespace(remote=remote, profile=w.selected_profile))
        Channel(w.receive).console.installation_settings(current)
        w.show_prompt(Prompt(PROMPT))
        entry=w.form.findChild(QLineEdit,'tvName')
        self.assertEqual(entry.placeholderText(),'Existing')
        self.assertEqual(entry.text(), '')
        submit=next(button for button in w.form.findChildren(QPushButton) if button.text()=='Continue')
        submit.click()
        self.assertNotIn('tv_name', json.loads(w.channel.answers.get_nowait()))
        w.show_prompt(Prompt(PROMPT))
        entry = w.form.findChild(QLineEdit, 'tvName')
        submit = next(button for button in w.form.findChildren(QPushButton) if button.text() == 'Continue')
        entry.setText('x'*49);submit.click()
        self.assertTrue(w.channel.answers.empty())
        self.assertTrue(w.form.findChild(QLabel,'tvNameError').text())
        entry.setText('Aashiyaan');submit.click()
        self.assertEqual(json.loads(w.channel.answers.get_nowait())['tv_name'],'Aashiyaan')

    def test_debloat_group_selection_and_results(self):
        import json
        from PySide6.QtGui import QColor, QPalette
        from cytv import debloat, i18n
        from cytv.desktop import Channel
        from cytv.gui_style import ToggleSwitch
        w = Wizard()
        self.addCleanup(w.close)
        i18n.set_language('en')
        palette = w.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor('white'))
        w.setPalette(palette)
        w.channel = Channel(lambda *_: None)
        w.receive('step', (5, debloat.TITLE, True))
        w.show_prompt(Prompt(debloat.SELECT))
        w.resize(900, 680)
        w.show()
        self.app.processEvents()
        self.assertTrue(w.reading.isHidden())
        for name in w.step_names:
            self.assertGreaterEqual(name.height(), name.heightForWidth(name.width()), name.text())
        scroll = w.form.findChild(QScrollArea, 'debloatSelection')
        self.assertLessEqual(scroll.widget().width(), scroll.viewport().width())
        self.assertLess(scroll.viewport().grab().toImage().pixelColor(1, 1).lightness(), 100)
        toggles = w.form.findChildren(ToggleSwitch)
        self.assertIsNone(w.form.findChild(ToggleSwitch, 'debloat-preloadNetflix'))
        self.assertEqual({toggle.objectName() for toggle in toggles if not toggle.isChecked()},
                         {'debloatGroup-livePlus', 'debloat-dbgLogUpload', 'debloat-faultLogUpload'})
        w.form.findChild(ToggleSwitch, 'debloat-dbgLogUpload').click()
        self.assertTrue(w.form.findChild(ToggleSwitch, 'debloat-promotionStreamer').isChecked())
        section = w.form.findChild(ToggleSwitch, 'debloatGroup-homePromotion')
        section.click()
        field = w.form.findChild(ToggleSwitch, 'debloat-contentRecommendation')
        self.assertFalse(field.isChecked())
        section.click()
        self.assertTrue(field.isChecked())
        field.click()
        self.assertEqual(section.accessibleDescription(), 'Some selected')
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
        self.assertEqual(json.loads(w.channel.answers.get_nowait()),
                         [key for key in debloat.SETTINGS if key not in ('contentRecommendation', 'faultLogUpload')])
        w.receive('debloat-results', {'homePromotion': 'unverified', 'contentRecommendation': 'write-rejected', 'aiNudge': 'firmware-blocked'})
        w.show_prompt(Prompt(debloat.REVIEW))
        self.assertFalse(w.reading.isHidden())
        from PySide6.QtCore import QUrl
        guide = debloat.privacy_guide('aiNudge', 'firmware-blocked')
        self.assertEqual(w.content.toPlainText().count('Open privacy guide'), 2)
        self.assertIn('href="' + guide + '"', w.content.toHtml())
        with patch('cytv.gui.QDesktopServices.openUrl', return_value=True) as opened:
            w.content.anchorClicked.emit(QUrl(guide))
            w.content.anchorClicked.emit(QUrl('https://example.invalid/other'))
            opened.assert_called_once_with(QUrl(guide))
        w.receive('debloat-guide', ('lmt', 'restore-rejected'))
        restore_guide = debloat.privacy_guide('lmt', 'restore-rejected')
        self.assertIn('href="' + restore_guide + '"', w.details.toHtml())
        with patch('cytv.gui.QDesktopServices.openUrl', return_value=True) as opened:
            w.details.anchorClicked.emit(QUrl(restore_guide))
            opened.assert_called_once_with(QUrl(restore_guide))
        self.assertIn('Home Settings → Content Recommendation', w.content.toPlainText())
        self.assertNotIn('Home Settings → Home Promotion', w.content.toPlainText())
        self.assertIn('The result could not be verified.', w.content.toPlainText())
        self.assertIn('This TV firmware blocks changing this setting in No-root.', w.content.toPlainText())
        self.app.processEvents()
        icon = w.content.document().find('✓')
        label = w.content.document().find('Turn off sponsored tiles')
        icon.setPosition(icon.selectionStart())
        label.setPosition(label.selectionStart())
        self.assertLess(w.content.cursorRect(label).left() - w.content.cursorRect(icon).left(), 56)
        next(b for b in w.form.findChildren(QPushButton) if b.text() == debloat.CONTINUE).click()
        self.assertEqual(w.channel.answers.get_nowait(), '1')

    def test_setup_explanations_do_not_overlap_at_minimum_window_size(self):
        from cytv import i18n, install_settings as settings
        w = Wizard()
        self.addCleanup(w.close)
        i18n.set_language('ru')
        self.addCleanup(i18n.set_language, 'en')
        w.resize(900, 680)
        w.selected_profile = {'edition': 'root'}
        w.show_prompt(Prompt(settings.PROMPT))
        w.show()
        self.app.processEvents()
        scroll = w.form.findChild(QScrollArea, 'installationSettings')
        self.assertIsNotNone(scroll)
        self.assertLessEqual(scroll.widget().width(), scroll.viewport().width())
        items = [scroll.widget().layout().itemAt(i).widget() for i in range(scroll.widget().layout().count())
                 if scroll.widget().layout().itemAt(i).widget() is not None]
        for first, second in zip(items, items[1:]):
            self.assertLess(first.geometry().bottom(), second.geometry().top())

    def test_setup_usage_switch_fits_next_to_its_title(self):
        from cytv import i18n, install_settings as settings
        from cytv.gui_style import ToggleSwitch
        self.addCleanup(i18n.set_language, 'en')
        for edition in ('root', 'no-root'):
            with self.subTest(edition=edition):
                w = Wizard()
                self.addCleanup(w.close)
                i18n.set_language('ru')
                w.resize(900, 680)
                w.selected_profile = {'edition': edition}
                w.show_prompt(Prompt(settings.PROMPT))
                w.show()
                self.app.processEvents()
                scroll = w.form.findChild(QScrollArea, 'installationSettings')
                usage = w.form.findChild(ToggleSwitch, 'usage_sort')
                self.assertIsNotNone(usage)
                self.assertLessEqual(scroll.widget().width(), scroll.viewport().width())
                title = usage.parentWidget().layout().itemAt(0).widget()
                self.assertLess(title.geometry().right(), usage.geometry().left())

    def test_setup_form_filters_mode_and_disables_weather_for_ribbon(self):
        import json
        from cytv.gui_style import ThemeCard, ToggleSwitch
        from cytv.desktop import Channel
        from cytv import install_settings as settings
        for profile, specific, absent in [
            ({'edition': 'root'}, 'block_updates', 'renewal'),
            ({'edition': 'no-root'}, 'renewal', 'block_updates'),
            ({'edition': 'no-root', 'connection': 'root-ssh'}, None, 'renewal')
        ]:
            w = Wizard()
            self.addCleanup(w.close)
            w.channel = Channel(lambda *_: None)
            w.selected_profile = profile
            w.receive('installation-settings', {specific: False} if specific else {})
            w.show_prompt(Prompt(settings.PROMPT))
            cards = w.form.findChildren(ThemeCard)
            self.assertEqual([card.key for card in cards], ['classic', 'liquid-glass', 'ribbon'])
            self.assertTrue(all(not card.preview.isNull() for card in cards))
            weather = w.form.findChild(ToggleSwitch, 'weather')
            weather.setChecked(True)
            cards[2].click()
            self.assertFalse(weather.isEnabled())
            self.assertFalse(weather.isChecked())
            self.assertIsNone(w.form.findChild(ToggleSwitch, absent))
            if specific:
                toggle = w.form.findChild(ToggleSwitch, specific)
                self.assertFalse(toggle.isTristate())
                toggle.click()
            next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
            answer = json.loads(w.channel.answers.get_nowait())
            self.assertEqual(answer['theme'], 'ribbon')
            self.assertFalse(answer['weather'])
            if specific:
                self.assertTrue(answer[specific])

    def test_setup_usage_sort_can_be_preserved_enabled_or_disabled(self):
        import json
        from PySide6.QtCore import Qt
        from cytv.gui_style import ToggleSwitch
        from cytv.desktop import Channel
        from cytv import install_settings as settings
        for edition in ('root', 'no-root'):
            for presses, choice in enumerate((None, True, False, None)):
                with self.subTest(edition=edition, presses=presses):
                    w = Wizard()
                    self.addCleanup(w.close)
                    w.channel = Channel(lambda *_: None)
                    w.selected_profile = {'edition': edition}
                    w.show_prompt(Prompt(settings.PROMPT))
                    usage = w.form.findChild(ToggleSwitch, 'usage_sort')
                    self.assertIsNotNone(usage)
                    self.assertEqual(usage.checkState(), Qt.CheckState.PartiallyChecked)
                    self.assertEqual(usage.accessibleDescription(), 'Keep current settings')
                    for _ in range(presses):
                        usage.click()
                    expected_description = {None: 'Keep current settings', True: 'On', False: 'Off'}
                    self.assertEqual(usage.accessibleDescription(), expected_description[choice])
                    next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
                    value = json.loads(w.channel.answers.get_nowait())
                    if choice is None:
                        self.assertNotIn('usage_sort', value)
                    else:
                        self.assertIs(value['usage_sort'], choice)

    def test_setup_switch_preserves_current_value_and_allows_explicit_off(self):
        import json
        from cytv.gui_style import ToggleSwitch
        from cytv.desktop import Channel
        from cytv import install_settings as settings
        for change in (False, True):
            w = Wizard()
            self.addCleanup(w.close)
            w.channel = Channel(lambda *_:None)
            w.selected_profile = {'edition':'root'}
            w.receive('installation-settings', {'block_updates':True})
            w.show_prompt(Prompt(settings.PROMPT))
            toggle = w.form.findChild(ToggleSwitch, 'block_updates')
            self.assertTrue(toggle.isChecked())
            if change: toggle.click()
            next(b for b in w.form.findChildren(QPushButton) if b.text()=='Continue').click()
            value = json.loads(w.channel.answers.get_nowait())
            if change: self.assertIs(value['block_updates'],False)
            else: self.assertNotIn('block_updates',value)
            self.assertNotIn('usage_sort', value)

    def test_theme_cards_and_switch_work_from_keyboard(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        from cytv.gui_style import ThemeCard, ToggleSwitch
        from cytv import install_settings as settings
        w=Wizard();self.addCleanup(w.close)
        w.selected_profile={'edition':'no-root','connection':'root-ssh'}
        w.show_prompt(Prompt(settings.PROMPT));w.show();self.app.processEvents()
        cards=w.form.findChildren(ThemeCard)
        cards[0].setFocus()
        QTest.keyClick(cards[0],Qt.Key.Key_Right)
        self.assertTrue(cards[1].isChecked())
        switch=w.form.findChild(ToggleSwitch,'weather')
        switch.setFocus();QTest.keyClick(switch,Qt.Key.Key_Space)
        self.assertTrue(switch.isChecked())

    def test_unreadable_mode_state_cannot_be_submitted_as_off(self):
        import json
        from cytv.gui_style import ToggleSwitch
        from cytv.desktop import Channel
        from cytv import install_settings as settings
        w=Wizard();self.addCleanup(w.close)
        w.channel=Channel(lambda *_:None);w.selected_profile={'edition':'root'}
        w.show_prompt(Prompt(settings.PROMPT))
        self.assertFalse(w.form.findChild(ToggleSwitch,'block_updates').isEnabled())
        next(b for b in w.form.findChildren(QPushButton) if b.text()=='Continue').click()
        self.assertNotIn('block_updates',json.loads(w.channel.answers.get_nowait()))

    def test_default_wizard_runs_update_gate_before_payload_or_tv_changes(self):
        from cytv import installer_update as update
        w=Wizard()
        self.addCleanup(w.close)
        with patch('cytv.cli.choose_profile',return_value=({'host':'192.0.2.1','edition':'root','port':22}, False)), patch.object(update,'latest',return_value='0.15.0'), patch('cytv.package.verify_payload') as payload, patch('cytv.gui.QDesktopServices.openUrl',return_value=True):
            w.start('install')
            deadline=time.monotonic()+3
            while not w.pending and time.monotonic()<deadline:
                self.app.processEvents()
                time.sleep(.01)
            self.assertIsNotNone(w.pending)
            self.assertEqual(w.pending.label,update.PROMPT)
            next(b for b in w.form.findChildren(QPushButton) if b.text()==update.DOWNLOAD).click()
            w.worker.join(timeout=3)
            self.assertFalse(w.worker.is_alive())
            self.app.processEvents()
            payload.assert_not_called()
            self.assertIn('Installation has not started.',w.content.toPlainText())

    def test_installer_update_has_two_direct_actions_and_no_implicit_install(self):
        from cytv.desktop import Channel
        from cytv import installer_update as update
        for action, answer in [('Open GitHub and download the latest version', '1'), ('No, install this version', '2')]:
            w=Wizard()
            self.addCleanup(w.close)
            w.channel=Channel(lambda *_:None)
            with patch('cytv.gui.QDesktopServices.openUrl',return_value=True) as browser:
                w.show_prompt(Prompt(update.PROMPT,[('1',update.DOWNLOAD,''),('2',update.CONTINUE,'')]))
                self.assertFalse(w.form.findChildren(QComboBox))
                buttons=w.form.findChildren(QPushButton)
                self.assertFalse(any(b.isDefault() for b in buttons if b.text()==update.CONTINUE))
                next(b for b in buttons if b.text()==action).click()
                self.assertEqual(w.channel.answers.get_nowait(),answer)
                self.assertEqual(browser.called,answer=='1')

    def test_runtime_alternatives_are_visible_direct_actions_with_separate_cancel(self):
        from cytv import i18n
        from cytv.desktop import Channel
        from cytv.root_runtime import NO_ROOT_TITLE, NO_ROOT_DETAIL
        for language in ('en', 'ru', 'de'):
            for choice, action in (('1', 'Install No-root'), ('0', 'Cancel')):
                with self.subTest(language=language, choice=choice):
                    w=Wizard()
                    self.addCleanup(w.close)
                    i18n.set_language(language)
                    w.channel=Channel(lambda *_:None)
                    w.show_prompt(Prompt('Alternative edition [0]: ',[
                        ('1',NO_ROOT_TITLE,NO_ROOT_DETAIL),('0','Cancel','')]))
                    self.assertFalse(w.form.findChildren(QComboBox),'Alternatives must be visible without opening a list')
                    buttons=w.form.findChildren(QPushButton)
                    self.assertFalse(any(button.text()==i18n.translate('Continue') for button in buttons))
                    selected=next(button for button in buttons if button.text()==i18n.translate(action))
                    cancel=next(button for button in buttons if button.text()==i18n.translate('Cancel'))
                    self.assertTrue(cancel.isDefault())
                    self.assertTrue(all(not button.isDefault() for button in buttons if button!=cancel))
                    self.assertTrue(any(label.wordWrap() and label.text()==i18n.translate(NO_ROOT_DETAIL)
                                        for label in w.form.findChildren(QLabel)))
                    selected.click()
                    self.assertEqual(w.channel.answers.get_nowait(),choice)

    def test_runtime_alternative_without_beta_does_not_offer_beta_action(self):
        w=Wizard()
        self.addCleanup(w.close)
        w.show_prompt(Prompt('Alternative edition [0]: ',[
            ('1','Install No-root using existing root SSH','Uses Home and Home Helper. Developer Mode is not installed.'),
            ('0','Cancel','')]))
        self.assertFalse(w.form.findChildren(QComboBox))
        self.assertEqual(len(w.form.findChildren(QPushButton)),2)

    def test_lightweight_confirmation_defaults_to_cancel(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from cytv.desktop import Channel
        from cytv.prompts import HD_PROMPT
        for action, answer in [('enter', 'n'), ('cancel', 'n'), ('accept', 'y')]:
            w = Wizard()
            self.addCleanup(w.close)
            w.channel = Channel(lambda *_: None)
            w.show()
            self.app.processEvents()
            w.show_prompt(Prompt(HD_PROMPT + ' [y/N]: '))
            self.app.processEvents()
            self.assertEqual(w.form.findChild(QLabel, 'promptTitle').text(), HD_PROMPT)
            yes, no = w.form.findChildren(QPushButton)
            self.assertTrue(no.isDefault())
            self.assertTrue(no.hasFocus())
            if action == 'enter':
                QTest.keyClick(no, Qt.Key.Key_Return)
            else:
                (no if action == 'cancel' else yes).click()
            self.assertEqual(w.channel.answers.get_nowait(), answer)
            w.close()

    def test_compatibility_confirmation_names_the_action_and_cancel(self):
        from cytv.desktop import Channel
        for choice, action in (('y','Continue Root installation'),('n','Cancel')):
            w=Wizard()
            self.addCleanup(w.close)
            w.channel=Channel(lambda *_:None)
            w.show_prompt(Prompt('Continue Root installation? [y/N]: '))
            button=next(button for button in w.form.findChildren(QPushButton) if button.text()==action)
            button.click()
            self.assertEqual(w.channel.answers.get_nowait(),choice)

    def test_runtime_choices_keep_full_descriptions_visible_in_all_languages(self):
        from cytv import i18n
        from cytv.root_runtime import NO_ROOT_TITLE, NO_ROOT_DETAIL
        for language in set(i18n.LANGUAGES)-{'auto'}:
            with self.subTest(language=language):
                w=Wizard()
                self.addCleanup(w.close)
                i18n.set_language(language)
                w.preview.hide()
                w.resize(900,680)
                w.show_prompt(Prompt('Alternative edition [0]: ',[
                    ('1',NO_ROOT_TITLE,NO_ROOT_DETAIL),('0','Cancel','')]))
                w.show()
                for _ in range(3): self.app.processEvents()
                scroll=w.form.findChild(QScrollArea,'runtimeChoices')
                descriptions=[label for label in w.form.findChildren(QLabel) if label.objectName() in ('choiceDetail','promptTitle') and label.isVisible()]
                self.assertEqual(len(descriptions),2)
                for label in descriptions:
                    self.assertGreaterEqual(label.height(),label.heightForWidth(label.width()))
                    self.assertTrue(label.parentWidget().rect().contains(label.geometry()))
                    scroll.ensureWidgetVisible(label)
                    self.app.processEvents()
                    self.assertTrue(scroll.viewport().rect().contains(label.mapTo(scroll.viewport(),label.rect().bottomRight())))
                    for sibling in label.parentWidget().findChildren(QPushButton):
                        self.assertFalse(label.geometry().intersects(sibling.geometry()),'Choice text must not hide behind its action')
                for button in w.form.findChildren(QPushButton):
                    if button.parentWidget()!=w.form:
                        scroll.ensureWidgetVisible(button)
                        self.app.processEvents()
                    self.assertTrue(w.rect().contains(button.mapTo(w,button.rect().bottomRight())))
                w.close()

    def test_edition_switch_replaces_failed_root_checks_with_new_checks(self):
        w=Wizard()
        self.addCleanup(w.close)
        w.receive('check',{'id':'node-version','label':'TV Node.js 8+','status':'fail','detail':''})
        w.receive('selected-profile',{'host':'192.0.2.10','port':22,'edition':'no-root','connection':'root-ssh'})
        w.receive('check',{'id':'helper-node','label':'TV Node.js 0.10.15+','status':'pass','detail':''})
        self.assertNotIn('node-version',w.check_results)
        self.assertEqual(w.check_results['helper-node']['status'],'pass')
        self.assertNotIn('TV Node.js 8+',w.check_panel.toPlainText())

    def test_check_results_survive_error_steps_and_reset_at_home(self):
        w = Wizard()
        self.addCleanup(w.close)
        self.assertTrue(hasattr(w, 'check_panel'), 'Checks need a persistent visible panel')
        for name, status in [('ssh', 'pass'), ('python3', 'fail'), ('TV Node.js 8+', 'fail'), ('pairing', 'pending')]:
            w.receive('check', {'id': name, 'label': name, 'status': status, 'detail': '<private>'})
        w.receive('step', (4, 'Installing', True))
        w.receive('done', 2)
        self.assertFalse(w.check_panel.isHidden())
        text = w.check_panel.toPlainText()
        self.assertIn('Passed', text)
        self.assertIn('Failed', text)
        self.assertIn('Not checked', text)
        self.assertIn('Node.js 8+', w.subtitle.text(), 'Failed requirement must be visible without scrolling')
        self.assertIn('&lt;private&gt;', w.check_panel.toHtml())
        w.home()
        self.assertTrue(w.check_panel.isHidden())
        self.assertEqual(w.check_panel.toPlainText(), '')

    def test_check_progress_uses_latest_status_and_keeps_unknown_separate(self):
        w = Wizard()
        self.addCleanup(w.close)
        w.running = True
        self.addCleanup(setattr, w, 'running', False)
        w.receive('step', (3, 'Prepare the TV connection', True))
        self.assertIn('Current step', w.step_numbers[2].accessibleName())
        self.assertIn('Finished', w.step_numbers[1].accessibleName())
        self.assertIn('Not started', w.step_numbers[3].accessibleName())
        self.assertEqual(w.progress.accessibleName(), 'Prepare the TV connection')

        def check(name, status):
            w.receive('check', dict(id=name, label=name, status=status, detail=''))

        check('SSH', 'running')
        self.assertFalse(w.progress_message.isHidden())
        self.assertIn('SSH', w.progress_message.text())
        self.assertEqual(w.progress.accessibleDescription(), w.progress_message.text())
        check('SSH', 'pass')
        self.assertTrue(w.progress_message.isHidden())
        check('Runtime', 'unknown')
        check('Pairing', 'fail')
        check('Inventory', 'pending')
        for label in ('Passed 1', 'Could not verify 1', 'Failed 1', 'Not checked 1'):
            self.assertIn(label, w.check_panel.toPlainText())
            self.assertIn(label, w.check_panel.accessibleDescription())
        self.assertNotIn('Checking…', w.check_panel.toPlainText())
        w.receive('done', 1)
        self.assertIn('Failed · Pairing', w.subtitle.text())
        self.assertIn('Could not verify · Runtime', w.subtitle.text())
        self.assertIn('Failed', w.step_numbers[2].accessibleName())
        w.home()
        self.assertTrue(w.progress_message.isHidden())
        self.assertNotIn('SSH', w.progress.accessibleDescription())

    def test_details_search_navigates_literal_unicode_matches_without_changing_report(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = Wizard()
        self.addCleanup(w.close)
        w.resize(900, 680)
        w.show()
        w.activateWindow()
        w.preview.hide()
        w.content.clear()
        w.receive('text', '📺 <ssh> Москва [TV].')
        for index in range(60):
            w.receive('text', f'Log entry {index}')
        w.receive('text', 'Москва TV! is not a literal match')
        w.receive('text', '⚙ МОСКВА [tv].')
        report = Path(self.directory.name) / 'report.json'
        original = b'{"action":"doctor","checks":{}}'
        report.write_bytes(original)
        w.receive('report', report)
        w.receive('done', 1)
        self.app.processEvents()
        focused = self.app.focusWidget()
        w.details_toggle.setChecked(True)
        self.app.processEvents()
        self.assertIs(focused, self.app.focusWidget())
        w.details_toggle.setChecked(False)
        QTest.keyClick(w, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        search = w.details_search
        self.assertTrue(search.field.hasFocus())
        self.assertTrue(w.details.isVisible())
        markup = w.details.toHtml()

        def match(expected, counter):
            self.app.processEvents()
            self.assertEqual(search.count.text(), counter)
            selection, = w.details.extraSelections()
            self.assertEqual(selection.cursor.selectedText(), expected)
            position = w.details.viewport().mapTo(w.reading.viewport(), w.details.cursorRect(selection.cursor).center())
            self.assertTrue(w.reading.viewport().rect().contains(position), position)

        search.field.setText('москва [tv].')
        match('Москва [TV].', '1 / 2')
        QTest.keyClick(search.field, Qt.Key.Key_Return)
        match('МОСКВА [tv].', '2 / 2')
        search.next.click()
        match('Москва [TV].', '1 / 2')
        QTest.keyClick(search.field, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        match('МОСКВА [tv].', '2 / 2')
        search.previous.click()
        match('Москва [TV].', '1 / 2')
        search.field.setText('Details')
        self.assertEqual(search.count.text(), 'No matches')
        self.assertFalse(search.next.isEnabled())
        self.assertFalse(search.previous.isEnabled())
        self.assertEqual(w.details.extraSelections(), [])
        QTest.keyClick(search.field, Qt.Key.Key_Escape)
        self.assertEqual(search.field.text(), '')
        self.assertEqual(search.count.text(), '')
        search.field.setText('<SSH>')
        match('<ssh>', '1 / 1')
        self.assertEqual(w.details.toHtml(), markup)
        saved = report.with_name('export.json')
        with patch('cytv.gui.QFileDialog.getSaveFileName', return_value=(str(saved), 'JSON')):
            w.save_report()
        self.assertEqual(saved.read_bytes(), original)
        self.assertEqual(report.read_bytes(), original)
        w.details_toggle.click()
        self.assertEqual(search.field.text(), '')
        self.assertEqual(w.details.extraSelections(), [])
        self.assertTrue(search.isHidden())

    def test_details_search_follows_new_matches_and_never_takes_password_focus(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w = Wizard()
        self.addCleanup(w.close)
        w.show()
        w.activateWindow()
        w.preview.hide()
        self.app.processEvents()
        w.receive('text', 'Earlier operation')
        w.details_toggle.click()
        search = w.details_search
        search.field.setText('retry')
        self.assertEqual(search.count.text(), 'No matches')
        w.receive('text', 'Retry now or retry later')
        self.app.processEvents()
        search.next.click()
        w.receive('text', 'Retry after restart')
        self.app.processEvents()
        self.assertEqual(search.count.text(), '2 / 3')
        w.receive('done', 0)
        self.app.processEvents()
        self.assertTrue(search.field.hasFocus())
        QTest.keyClick(search.field, Qt.Key.Key_Return)
        self.assertEqual(search.count.text(), '3 / 3')
        search.clear.click()
        self.assertTrue(search.field.hasFocus())
        self.assertEqual(w.details.extraSelections(), [])
        search.field.setText('retry')
        w.show_prompt(Prompt('Developer Mode passphrase: ', secret=True))
        self.app.processEvents()
        secret = w.form.findChild(QLineEdit)
        self.assertTrue(secret.hasFocus())
        QTest.keyClick(secret, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(secret.hasFocus())
        w.details_toggle.setChecked(True)
        self.assertTrue(w.details.isVisible())
        self.assertTrue(search.isHidden())
        QTest.keyClicks(secret, 'secret')
        self.assertEqual(secret.text(), 'secret')
        self.assertEqual(search.field.text(), '')
        self.assertNotIn('secret', w.details.toPlainText())

    def test_failure_advice_and_details_controls_fit_translated_small_window(self):
        from cytv import i18n
        from cytv.failure_help import GUIDES
        code = 'foreign-home-handoff-required'
        title, detail, next_step, edit = GUIDES[code]
        for language in set(i18n.LANGUAGES) - {'auto'}:
            with self.subTest(language=language), patch('cytv.i18n.system_languages', return_value=[language]):
                w = Wizard()
                try:
                    w.resize(900, 680)
                    w.show()
                    w.preview.hide()
                    w.receive('text', detail)
                    w.receive('failure-help', dict(code=code, title=title, detail=detail,
                                                   next_step=next_step, can_edit_connection=edit))
                    w.receive('done', 1)
                    self.assertIn(code, w.badge.text())
                    self.assertIn(i18n.translate('Next step'), w.subtitle.text())
                    self.assertTrue(w.subtitle.property('advice'))
                    w.details_toggle.click()
                    search = w.details_search
                    search.field.setText('xyz0123')
                    self.app.processEvents()
                    self.assertEqual(w.width(), 900)
                    self.assertEqual(w.height(), 680)
                    self.assertGreater(w.reading.height(), 24)
                    self.assertEqual(search.field.accessibleName(), i18n.translate('Find in details'))
                    self.assertEqual(search.count.text(), i18n.translate('No matches'))
                    for button in (search.previous, search.next, search.clear):
                        self.assertTrue(search.rect().contains(button.geometry()))
                        self.assertTrue(button.accessibleName())
                    w.home()
                    self.assertFalse(w.subtitle.property('advice'))
                    self.assertNotIn(code, w.badge.text())
                    self.assertEqual(search.field.text(), '')
                finally:
                    w.close()

    def test_error_text_is_red_and_escaped_without_coloring_progress(self):
        w = Wizard()
        self.addCleanup(w.close)
        w.content.clear()
        w.receive('text', 'Normal progress')
        w.receive('error-heading', 'Could not complete this step')
        w.receive('error', 'Failure <details>')
        markup = w.content.toHtml().lower()
        self.assertIn('#ff6b6b', markup)
        self.assertIn('failure &lt;details&gt;', markup)
        self.assertIn('Normal progress', w.content.toPlainText())
        w.receive('done', 2)
        self.assertEqual(w.title.property('state'), 'error')
        w.home()
        self.assertEqual(w.title.property('state'), '')

    def test_short_cleanup_result_shows_error_in_one_scrolling_area(self):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtTest import QTest

        w = Wizard()
        self.addCleanup(w.close)
        w.resize(900, 680)
        w.show()
        w.preview.hide()
        w.content.clear()
        w.command = 'uninstall'
        w.receive('recovery', {'host': '192.0.2.10', 'edition': 'no-root', 'port': 9922})
        w.receive('recovery-plan', {'state': 'blocked', 'disposition': 'clean-removal',
                                    'summary': 'Removal is still in progress.', 'actions': ['continue-removal'],
                                    'removal': {'stage': 'private-cleanup', 'reason': 'private-cleanup-incomplete'}})
        w.receive('check', {'id': 'ssh', 'label': 'SSH connection and sign-in', 'status': 'pass', 'detail': ''})
        for index in range(16):
            w.receive('text', f'Cleanup progress {index}')
        w.receive('error-heading', 'Could not complete this step')
        error = 'Some Clean Your TV files or settings remain. Choose Try again.'
        w.receive('error', error)
        report = Path(self.directory.name) / 'diagnostic.json'
        report.touch()
        w.receive('report', str(report))
        w.receive('text', 'Review the report.')
        w.receive('done', 2)
        self.app.processEvents()

        actions = {button.text(): button for button in w.form.findChildren(QPushButton)}
        self.assertEqual(actions['Save diagnostic report…'].y(), actions['Back to start'].y())
        heading = w.content.cursorRect(w.content.document().find('Could not complete this step'))
        message = w.content.cursorRect(w.content.document().find(error))
        self.assertTrue(w.content.viewport().rect().contains(heading.united(message)))
        reading = w.findChild(QScrollArea, 'wizardReading')
        self.assertIsNotNone(reading)
        for panel in (w.content, w.check_panel, w.details):
            self.assertTrue(reading.isAncestorOf(panel))
            self.assertFalse(panel.verticalScrollBar().isVisible())
        visible_error = w.content.viewport().mapTo(reading.viewport(), message.bottomLeft())
        self.assertTrue(reading.viewport().rect().contains(visible_error),
                        (visible_error, reading.viewport().rect(), message,
                         reading.verticalScrollBar().value(), w.content.toPlainText()))
        w.details_toggle.click()
        self.app.processEvents()
        self.assertGreater(reading.verticalScrollBar().maximum(), 0)
        self.assertGreater(reading.verticalScrollBar().value(), 0)
        self.assertFalse(w.details.isHidden())
        self.assertIn('Cleanup progress 0', w.details.toPlainText())
        self.assertEqual(w.details.verticalScrollBar().maximum(), 0)
        reading.verticalScrollBar().setValue(0)
        viewport = w.content.viewport()
        point = message.center()
        wheel = QWheelEvent(QPointF(point), QPointF(viewport.mapToGlobal(point)), QPoint(), QPoint(0, -120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        self.app.sendEvent(viewport, wheel)
        self.assertGreater(reading.verticalScrollBar().value(), 0)
        for panel in (w.content, w.check_panel, w.details):
            with self.subTest(panel=panel.accessibleName()):
                panel.setFocus()
                reading.verticalScrollBar().setValue(0)
                QTest.keyClick(panel, Qt.Key.Key_PageDown)
                self.assertGreater(reading.verticalScrollBar().value(), 0)
        for button in (w.cancel, w.details_toggle, *w.form.findChildren(QPushButton)):
            self.assertFalse(reading.isAncestorOf(button))
            position = button.mapTo(w, button.rect().bottomRight())
            self.assertTrue(w.rect().contains(position), button.text())
        w.details_toggle.click()
        self.app.processEvents()
        self.assertEqual(reading.verticalScrollBar().value(), 0)

    def test_live_progress_stays_visible_above_tall_checks(self):
        w = Wizard()
        self.addCleanup(w.close)
        w.resize(900, 680)
        w.show()
        w.preview.hide()
        w.content.clear()
        w.running = True
        self.addCleanup(setattr, w, 'running', False)
        for index in range(20):
            w.receive('check', {'id': str(index), 'label': f'TV check {index}',
                                'status': 'pass', 'detail': 'Completed'})
        self.app.processEvents()
        self.assertGreater(w.check_panel.height(), w.reading.viewport().height())
        self.assertEqual(w.reading.verticalScrollBar().value(), 0)

        for index in range(20):
            w.receive('text', f'Cleanup progress {index}')
            self.app.processEvents()
        w.receive('text', 'Checking the current cleanup state.')
        self.app.processEvents()
        cursor = w.content.document().find('Checking the current cleanup state.')
        position = w.content.viewport().mapTo(w.reading.viewport(), w.content.cursorRect(cursor).center())
        self.assertTrue(w.reading.viewport().rect().contains(position), position)
        w.reading.verticalScrollBar().setValue(0)
        w.receive('text', 'Cleanup is still running.')
        self.app.processEvents()
        self.assertEqual(w.reading.verticalScrollBar().value(), 0)

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        configure_appearance(cls.app, Path(__file__).resolve().parents[2] / 'launcher/fonts')

    def setUp(self):
        from cytv import i18n
        self.addCleanup(i18n.set_language, 'en')
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        prefs = patch('cytv.state.default_dir', return_value=Path(self.directory.name))
        prefs.start()
        self.addCleanup(prefs.stop)
        languages = patch('cytv.i18n.system_languages', return_value=['en'])
        languages.start()
        self.addCleanup(languages.stop)

    def test_diagnostics_runs_explicit_multiline_command_on_selected_ssh_and_copies_output(self):
        from PySide6.QtWidgets import QPlainTextEdit
        from unittest.mock import Mock
        from cytv import cli, state
        from cytv.transport import CommandResult

        for edition, connection, username in (('root', None, 'root'),
                                              ('no-root', None, 'prisoner'),
                                              ('no-root', 'root-ssh', 'root')):
            with self.subTest(edition=edition, connection=connection):
                profile = state.target('192.0.2.10', edition, connection=connection)
                store = state.Store(Path(self.directory.name) / username / edition)
                store.save(profile)
                remote = Mock()
                remote.run_command.return_value = CommandResult('  <out>\n', 'error\n', 42, False)
                connect = Mock(return_value=remote)
                w = Wizard(run=lambda args, **kwargs: cli.main(
                    [*args, '--data-dir', str(store.root)], connect=connect, **kwargs))
                self.addCleanup(w.close)
                self.addCleanup(lambda window=w: window.submit(None) if window.running and window.pending else None)
                w.resize(900, 680)
                w.show()
                w.diagnostics_toggle.click()
                next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Run SSH command').click()
                self.pump(lambda: w.findChild(QPlainTextEdit, 'sshCommandInput') is not None)
                editor = w.findChild(QPlainTextEdit, 'sshCommandInput')
                self.assertIn(f'{username}@192.0.2.10:{profile["port"]}', w.subtitle.text())
                run = next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Run')
                self.assertFalse(run.isEnabled())
                self.app.processEvents()
                self.assertTrue(editor.isVisible())
                self.assertTrue(w.form.rect().contains(run.geometry()))
                command = "printf '<out>'\nprintf 'error' >&2\nexit 42"
                editor.setPlainText(command)
                remote.run_command.assert_not_called()
                run.click()
                self.pump(lambda: not w.running)
                connect.assert_called_once()
                self.assertEqual(connect.call_args.args[0], profile)
                remote.run_command.assert_called_once_with(command)
                remote.close.assert_called_once_with()
                output = w.findChild(QPlainTextEdit, 'sshCommandOutput')
                self.assertTrue(output.isReadOnly())
                next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Copy output').click()
                copied = self.app.clipboard().text()
                self.assertEqual(copied, output.toPlainText())
                self.assertIn('stdout\n  <out>', copied)
                self.assertIn('stderr\nerror', copied)
                self.assertIn('Exit code: 42', copied)
                w.close()

    def test_maintenance_is_disclosed_and_resets_on_home(self):
        w = Wizard()
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        setup = next(button for button in w.form.findChildren(QPushButton) if button.isDefault())
        wallpaper = w.wallpapers_button
        maintenance = w.maintenance_toggle
        position = lambda button: button.mapTo(w.form, button.rect().topLeft())
        self.assertLess(position(setup).y() + setup.height(), position(wallpaper).y())
        self.assertEqual(position(wallpaper).y(), position(maintenance).y())
        self.assertGreater(setup.width(), wallpaper.width())
        self.assertGreaterEqual(maintenance.height(), 44)
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        w.resize(900, 680)
        maintenance.click()
        self.app.processEvents()
        self.assertFalse(setup.isVisible())
        self.assertTrue(w.steps.isHidden())
        self.assertEqual(w.title.text(), 'Maintenance')
        self.assertTrue(w.content.isHidden())
        self.assertTrue(w.preview.isHidden())
        buttons = {b.text(): b for b in w.form.findChildren(QPushButton) if b.isVisible()}
        self.assertEqual(set(buttons), {
            'Check TV status', 'Return to LG Home', 'Uninstall Clean Your TV',
            'Advanced', 'Check storage only', 'Back to start'})
        self.assertTrue(buttons['Check TV status'].hasFocus())
        for label in ('Check TV status', 'Return to LG Home', 'Uninstall Clean Your TV'):
            button = buttons[label]
            self.assertTrue(button.accessibleDescription())
            self.assertTrue(any(hint.text() == button.accessibleDescription() and hint.isVisible()
                                for hint in w.form.findChildren(QLabel)))
        self.assertFalse(w.form.findChild(QComboBox).isVisible())
        buttons['Advanced'].setFocus()
        QTest.keyClick(buttons['Advanced'], Qt.Key.Key_Space)
        advanced = w.form.findChild(QComboBox)
        self.assertTrue(advanced.isVisible())
        for command in ('status', 'restore', 'uninstall', 'migrate-gen2'):
            self.assertEqual(advanced.findData(command), -1)
        advanced.setCurrentIndex(advanced.findData('recover-system-rollback'))
        self.app.processEvents()
        for control in (*w.form.findChildren(QComboBox), *w.form.findChildren(QPushButton),
                        *w.form.findChildren(QCheckBox)):
            if control.isVisible():
                self.assertTrue(w.rect().contains(control.mapTo(w, control.rect().bottomRight())))
        self.assertEqual((w.width(), w.height()), (900, 680))
        buttons['Back to start'].click()
        self.app.processEvents()
        self.assertFalse(w.preview.isHidden())
        self.assertFalse(w.content.isHidden())
        self.assertTrue(w.form.findChild(QPushButton, 'setupTV').isVisible())
        w.close()

    def test_multiple_tv_prompt_names_discovered_or_saved_tvs_without_preselecting(self):
        from cytv.desktop import EXPLICIT_TV_CHOICE
        w = Wizard()
        self.addCleanup(w.close)
        for manual, placeholder in (('Enter an IP address manually', 'Found TVs — choose yours'),
                                    ('Add another TV', 'Choose a saved TV')):
            w.show_prompt(Prompt(EXPLICIT_TV_CHOICE, [
                ('1', 'TV A', ''), ('2', 'TV B', ''), ('0', manual, '')]))
            combo = w.form.findChild(QComboBox)
            self.assertEqual(combo.placeholderText(), placeholder)
            self.assertEqual(combo.currentIndex(), -1)
            proceed = next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue')
            self.assertFalse(proceed.isEnabled())
            combo.setCurrentIndex(1)
            self.assertTrue(proceed.isEnabled())

    def test_select_popup_has_no_light_bands(self):
        from cytv.gui_style import Select, STYLE
        select = Select()
        self.addCleanup(select.close)
        select.setStyleSheet(STYLE)
        select.addItems(['Automatic', 'English', 'Русский'])
        select.show()
        for _ in range(2):
            select.showPopup()
            self.app.processEvents()
            image = select.view().window().grab().toImage()
            for y in (2, image.height() - 3):
                self.assertLess(image.pixelColor(image.width() // 2, y).lightness(), 80)
            select.hidePopup()

    def test_maintenance_buttons_dispatch_selected_command_and_keep_action_visible(self):
        for command, title in [
                ('recover', 'Review recovery options'),
                ('status', 'Check TV status'),
                ('doctor', 'Check connection and create a diagnostic report'),
                ('restore', 'Return to LG Home'),
                ('uninstall', 'Uninstall Clean Your TV'),
                ('home-diagnostics', 'Home button diagnostics'),
                ('enable-system-updates', 'Enable updates for all TV components (root required)'),
                ('update-root', 'Update Root from this computer'),
                ('recover-root-update', 'Recover interrupted Root update'),
                ('clean-wam-cache', 'Clear WAM caches (root required)')]:
            with self.subTest(command=command):
                calls = []
                def runner(argv, **kwargs):
                    calls.append(argv)
                    kwargs['write'].step(2, 'Choose how you normally connect to this TV.')
                    kwargs['ask']('TV IP address: ')
                    return 0
                w = Wizard(run=runner)
                self.addCleanup(w.close)
                w.maintenance_toggle.click()
                buttons = {b.text(): b for b in w.form.findChildren(QPushButton)}
                if command in ('status', 'restore', 'uninstall'):
                    buttons[title].click()
                else:
                    buttons['Advanced'].click()
                    actions = w.form.findChild(QComboBox)
                    index = actions.findData(command)
                    self.assertGreaterEqual(index, 0)
                    actions.setCurrentIndex(index)
                    buttons['Run selected maintenance action'].click()
                self.pump(lambda: w.pending is not None)
                self.assertFalse(w.content.isHidden(), 'Operation instructions must be visible after expanded maintenance')
                self.assertEqual(calls[0][0], command)
                self.assertEqual('--report' in calls[0], command == 'doctor')
                actual_title, actual_badge = w.title.text(), w.badge.text()
                w.submit(None)
                self.pump(lambda: not w.running)
                self.assertEqual(actual_title, title)
                self.assertEqual(actual_badge, 'Maintenance action')
                self.assertTrue(w.steps.isHidden())
                w.close()

    def test_rollback_maintenance_retains_default_no_and_pending_guards(self):
        from unittest.mock import Mock
        from cytv import cli, state

        store = state.Store(self.directory.name)
        profile = state.target('192.0.2.10', 'root')
        store.save(profile)
        for command, option, method in (
                ('recover-root-rollback', False, 'recover_root_rollback'),
                ('recover-system-rollback', False, 'recover_system_rollback'),
                ('recover-system-rollback', True, 'recover_system_rollback')):
            for outcome in ('declined', 'confirmed', 'pending'):
                with self.subTest(command=command, new_attempt=option, outcome=outcome), \
                        patch('cytv.cli.Installer') as installer:
                    connect = Mock()
                    args = []

                    def runner(argv, **kwargs):
                        args.extend(argv)
                        return cli.main(argv, connect=connect, **kwargs)

                    w = Wizard(run=runner)
                    self.addCleanup(w.close)
                    w.maintenance_toggle.click()
                    next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Advanced').click()
                    choices = w.form.findChild(QComboBox)
                    self.assertGreaterEqual(choices.findData(command), 0)
                    choices.setCurrentIndex(choices.findData(command))
                    rearm = w.form.findChild(QCheckBox)
                    self.assertEqual(rearm.isHidden(), command != 'recover-system-rollback')
                    self.assertFalse(rearm.isChecked())
                    if option:
                        rearm.click()
                    if outcome == 'pending':
                        store.begin(profile, 'install')
                        self.addCleanup(store.device_dir(profile).joinpath('operation.json').unlink, missing_ok=True)
                    next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Run selected maintenance action').click()
                    if outcome != 'pending':
                        self.pump(lambda: w.pending is not None)
                        self.assertEqual((w.pending.kind, w.pending.default), ('confirm', 'n'))
                        self.assertFalse(connect.called)
                        w.submit('y' if outcome == 'confirmed' else 'n')
                    self.pump(lambda: not w.running)
                    self.assertEqual('--new-recovery-attempt' in args, option)
                    self.assertNotIn('--yes', args)
                    recover = getattr(installer.return_value, method)
                    if outcome == 'confirmed':
                        recover.assert_called_once_with(**({'new_attempt': True} if option else {}))
                        connect.assert_called_once()
                    else:
                        recover.assert_not_called()
                        connect.assert_not_called()
                    installer.return_value.install.assert_not_called()
                    w.close()
                    if outcome == 'pending':
                        store.device_dir(profile).joinpath('operation.json').unlink()

    def test_debloat_maintenance_selects_and_reviews_one_restoration(self):
        import json
        from unittest.mock import Mock
        from cytv import cli, debloat, state

        store = state.Store(self.directory.name)
        profile = state.target('192.0.2.10', 'root')
        store.save(profile)
        entry = {'original': 'on', 'target': 'off'}
        record = store.device_dir(profile) / 'debloat.json'
        record.write_text(json.dumps({'schema': 1, 'settings': {'sportsAlarm': entry, 'livePlus': entry}}))
        remote = Mock(root=True)
        remote.luna.side_effect = [{'returnValue': False}, *[
            {'returnValue': True, 'settings': {'sportsAlarm': value}} for value in ('off', 'off')],
            {'returnValue': True}, {'returnValue': True, 'settings': {'sportsAlarm': 'on'}}]
        w = Wizard(run=lambda argv, **kwargs: cli.main(argv, connect=lambda *_: remote, **kwargs))
        self.addCleanup(w.close)
        w.start('debloat', profile)
        self.pump(lambda: w.pending is not None)
        self.assertEqual(w.pending.title, debloat.SELECT_RESTORE)
        combo = w.form.findChild(QComboBox)
        index = combo.findText('Sports notifications')
        self.assertGreaterEqual(index, 0)
        combo.setCurrentIndex(index)
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
        self.pump(lambda: w.pending is not None)
        self.assertEqual(w.pending.title, debloat.CONFIRM_ONE)
        self.assertIn('Sports notifications — Off → On', w.content.toPlainText())
        next(b for b in w.form.findChildren(QPushButton) if b.text() == debloat.RESTORE_LABEL).click()
        self.pump(lambda: w.pending is not None)
        self.assertEqual(w.pending.label, debloat.REVIEW)
        self.assertIn('Restored and verified', w.content.toPlainText())
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
        self.pump(lambda: not w.running)
        self.assertEqual(json.loads(record.read_text())['settings'], {'livePlus': entry})
        self.assertEqual(json.loads(w.report.read_text())['debloat'], {'sportsAlarm': 'restored'})

    def test_debloat_shows_verified_domain_blocking_result(self):
        from unittest.mock import Mock
        from cytv import cli, debloat, state

        store = state.Store(self.directory.name)
        profile = state.target('192.0.2.10', 'root')
        store.save(profile)
        remote = Mock(root=True)
        remote.luna.side_effect = [{'returnValue':False}] + [
            {'root':True, 'returnValue':True, 'result':{'returnValue':True, 'result':value}}
            for value in ('off', 'on', 'on')]
        w = Wizard(run=lambda argv, **kwargs: cli.main(argv, connect=lambda *_:remote, **kwargs))
        self.addCleanup(w.close)
        w.start('debloat', profile)
        self.pump(lambda: w.pending is not None)
        self.assertEqual(w.pending.title, debloat.BLOCKING_TITLE)
        combo = w.form.findChild(QComboBox)
        self.assertIn('Off', combo.currentText())
        combo.setCurrentIndex(combo.findText('On'))
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
        self.pump(lambda: not w.running)
        self.assertIn(debloat.BLOCKING_TITLE + ' — On', w.content.toPlainText())

    def test_debloat_maintenance_uses_setup_selection_and_saves_report(self):
        from unittest.mock import Mock
        from cytv import cli, debloat, state
        from cytv.gui_style import ToggleSwitch

        store = state.Store(self.directory.name)
        profile = state.target('192.0.2.10', 'root')
        store.save(profile)
        remote = Mock(root=True)
        remote.luna.side_effect = [
            {'returnValue': False},
            {'returnValue': False},  # Legacy service has no domain-blocking control.
            {'returnValue': True, 'settings': {'homePromotion': 'on'}},
            {'returnValue': True},
            {'returnValue': True, 'settings': {'homePromotion': 'off'}},
        ]
        w = Wizard(run=lambda argv, **kwargs: cli.main(argv, connect=lambda *_: remote, **kwargs))
        self.addCleanup(w.close)
        with patch('cytv.cli.Installer') as installer, patch('cytv.cli.package.verify_payload') as payload:
            w.maintenance_toggle.click()
            next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Advanced').click()
            choices = w.form.findChild(QComboBox)
            self.assertGreaterEqual(choices.findData('debloat'), 0)
            choices.setCurrentIndex(choices.findData('debloat'))
            next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Run selected maintenance action').click()
            self.pump(lambda: w.pending is not None)
            self.assertEqual(w.pending.label, debloat.SELECT)
            self.assertTrue(w.steps.isHidden())
            toggles = w.form.findChildren(ToggleSwitch)
            self.assertTrue(toggles)
            self.assertTrue(all(not toggle.isChecked() for toggle in toggles))
            apply = next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Apply selected settings')
            self.assertFalse(apply.isEnabled())
            group = w.form.findChild(ToggleSwitch, 'debloatGroup-homePromotion')
            group.click()
            self.assertTrue(apply.isEnabled())
            group.click()
            self.assertFalse(apply.isEnabled())
            w.form.findChild(ToggleSwitch, 'debloat-homePromotion').click()
            apply.click()
            self.pump(lambda: w.pending is not None)
            self.assertEqual(w.pending.label, debloat.REVIEW)
            self.assertIn('Successfully applied and verified', w.content.toPlainText())
            next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
            self.pump(lambda: not w.running)
            self.assertIsNotNone(w.report)
            self.assertTrue(any(b.text() == 'Save diagnostic report…' for b in w.form.findChildren(QPushButton)))
            installer.assert_not_called()
            payload.assert_not_called()
            remote.upload.assert_not_called()

    def test_failed_home_interface_is_visible_before_passed_prerequisites(self):
        w=Wizard();self.addCleanup(w.close)
        for key,label,status in [('ssh','SSH connection and sign-in','pass'),('home-profiles','Root Home profile interface','fail')]:
            w.receive('check',{'id':key,'label':label,'status':status,'detail':''})
        text=w.check_panel.toPlainText()
        self.assertLess(text.index('Root Home profile interface'),text.index('SSH connection and sign-in'))

    def test_failure_help_preserves_missing_report_warning_and_does_not_retry(self):
        calls=[]
        w=Wizard(run=lambda *a,**k:calls.append(a));self.addCleanup(w.close)
        help={'code':'ssh-unreachable','title':'Check the TV connection','detail':'SSH was not verified.',
              'next_step':'Review the selected TV address and SSH port.','pending':False,'can_edit_connection':True}
        w.receive('failure-help',help);w.receive('done',1)
        self.assertEqual(w.title.text(),'Check the TV connection')
        self.assertIn('could not be created',w.subtitle.text())
        self.assertEqual(calls,[])
        w.home();self.assertIsNone(w.failure_help)

    def test_root_home_result_shows_capability_and_package_stage(self):
        from cytv.failure_help import for_error
        from cytv.root_capabilities import RootCapabilityError
        from cytv.state import target

        profile = target('test-tv', 'root')
        w = Wizard()
        self.addCleanup(w.close)
        w.command = 'install'
        w.receive('selected-profile', profile)
        error = RootCapabilityError(experimental_failure='keyfilters-request-failed')
        w.receive('failure-help', for_error(error, 'inspect-installation', profile))
        w.receive('done', 2)
        self.assertIn('could not verify KeyFilters', w.subtitle.text())
        self.assertIn('Installation stopped before package submission.', w.subtitle.text())
        self.assertIn('cytv doctor', w.subtitle.text())
        self.assertNotIn('Try again', {button.text() for button in w.findChildren(QPushButton)})

    def test_local_precheck_results_offer_an_explicit_setup_retry(self):
        import errno
        from cytv.failure_help import for_error
        from cytv.state import Store, target

        profile = target('test-tv', 'no-root')
        for number, title, next_step in (
                (errno.EROFS, 'The installer could not write to this computer', 'write access'),
                (errno.ENOSPC, 'Not enough space on this computer', 'Free space')):
            with self.subTest(errno=number):
                w = Wizard()
                self.addCleanup(w.close)
                w.command = 'install'
                w.receive('selected-profile', profile)
                with patch('cytv.state.tempfile.TemporaryFile', side_effect=OSError(number, 'PRIVATE-DATA')):
                    with self.assertRaises(RuntimeError) as caught:
                        Store(self.directory.name).check_capsule_storage(profile)
                with patch.object(w, 'start') as start:
                    help = for_error(caught.exception, 'install-packages', profile)
                    if help:
                        w.receive('failure-help', help)
                    w.receive('done', 2)
                    self.assertEqual(w.title.text(), title)
                    self.assertIn(next_step, w.subtitle.text())
                    start.assert_not_called()
                    next(button for button in w.form.findChildren(QPushButton)
                         if button.text() == 'Try again').click()
                    start.assert_called_once_with('install', profile)

    def test_pairing_connection_refusal_offers_retry_on_the_same_profile(self):
        from cytv.errors import TVConnectionError
        from cytv.failure_help import for_error
        from cytv.state import target

        profile = target('test-tv', 'no-root')
        for pending in (None, {'action': 'install'}):
            with self.subTest(pending=pending):
                w = Wizard()
                self.addCleanup(w.close)
                w.command = 'install'
                w.receive('selected-profile', profile)
                error = TVConnectionError('Refused', reason_code='pairing-connection-refused')
                with patch.object(w, 'start') as start:
                    w.receive('failure-help', for_error(error, 'pair-tv', profile, pending))
                    w.receive('done', 2)
                    self.assertEqual(w.title.text(), 'TV remote-control connection refused')
                    self.assertIn('TCP port 3001', w.subtitle.text())
                    self.assertIn('No TV packages were changed', w.subtitle.text())
                    start.assert_not_called()
                    buttons = {button.text(): button for button in w.form.findChildren(QPushButton)}
                    if pending:
                        self.assertNotIn('Try again', buttons)
                    else:
                        buttons['Try again'].click()
                        start.assert_called_once_with('install', profile)

    def test_foreign_home_restore_help_hands_control_to_existing_integration(self):
        from cytv.failure_help import for_error
        from cytv.root_capabilities import ForeignHomeHandoffRequired

        calls = []
        w = Wizard(run=lambda *a, **k: calls.append(a))
        self.addCleanup(w.close)
        w.command = 'restore'
        profile = {'host': '192.0.2.10', 'port': 22, 'edition': 'root'}
        w.receive('selected-profile', profile)
        w.receive('failure-help', for_error(ForeignHomeHandoffRequired(), 'restore', profile))
        w.receive('done', 2)
        self.assertEqual(w.title.text(), 'Return to LG Home with the existing integration')
        self.assertIn('own supported procedure', w.subtitle.text())
        self.assertIn('Diagnostics → Check connection and create a diagnostic report', w.subtitle.text())
        self.assertNotIn('Check connection again', [b.text() for b in w.form.findChildren(QPushButton)])
        self.assertEqual(calls, [])

    def test_partial_saved_list_requires_explicit_labeled_connection_selection(self):
        from cytv import cli, state
        directory = self.directory.name
        store = state.Store(directory)
        blocked = state.target('tv.example', 'root', 2222)
        developer = state.target('tv.example', 'no-root', 9922)
        root_ssh = state.target('tv.example', 'no-root', 9922, connection='root-ssh')
        for profile in (blocked, developer, root_ssh):
            store.save(profile)
        denied = store.device_dir(blocked) / 'profile.json'
        read_text = Path.read_text
        connected = []

        def read(path, *args, **kwargs):
            if path == denied:
                raise PermissionError('PRIVATE fixture location')
            return read_text(path, *args, **kwargs)

        def connect(profile, *args, **kwargs):
            connected.append(profile)
            raise RuntimeError('fixture stopped before device I/O')

        def run(args, **kwargs):
            return cli.main(args + ['--data-dir', directory], connect=connect, **kwargs)

        w = Wizard(run=run)
        self.addCleanup(w.close)
        with patch.object(Path, 'read_text', read):
            w.start('status')
            self.pump(lambda: w.pending is not None)
            try:
                combo, = w.form.findChildren(QComboBox)
                continue_button = next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue')
                self.assertFalse(continue_button.isEnabled())
                self.assertIsNone(combo.currentData())
                rows = {combo.itemText(i): i for i in range(combo.count())}
                self.assertEqual(set(rows), {'tv.example:9922 — No-root (Developer Mode)',
                                             'tv.example:9922 — No-root (Root SSH)'})
                combo.setCurrentIndex(rows['tv.example:9922 — No-root (Root SSH)'])
                self.assertTrue(continue_button.isEnabled())
                continue_button.click()
                self.pump(lambda: not w.running)
                self.assertEqual(connected, [root_ssh])
            finally:
                if w.running:
                    w.channel.answer(None)
                    self.pump(lambda: not w.running)

    def test_install_shows_profile_access_in_result_and_issue_preview(self):
        from unittest.mock import Mock
        from PySide6.QtWidgets import QPlainTextEdit
        from cytv import cli, state
        from cytv.errors import LocalRecoveryError

        io = Mock(side_effect=AssertionError('unexpected device I/O'))

        def run(args, **kwargs):
            return cli.main(args + ['--data-dir', self.directory.name],
                            connect=io, inspect=io, search=io, **kwargs)

        w = Wizard(run=run)
        self.addCleanup(w.close)
        error = LocalRecoveryError('profile-access', 'profile')
        with patch.object(state.Store, 'profiles', side_effect=error):
            w.start('install')
            self.pump(lambda: not w.running)
        io.assert_not_called()
        self.assertIn('install / select-tv', w.subtitle.text())
        self.assertIn('Reason: profile-access', w.subtitle.text())
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Open an issue').click()
        dialog = next(d for d in w.findChildren(QDialog) if d.isVisible())
        self.assertIn('Reason: profile-access', dialog.findChild(QPlainTextEdit).toPlainText())

    def test_desktop_exports_local_access_failure_without_claiming_recovery_idle(self):
        import json
        from unittest.mock import Mock
        from cytv import cli, state
        directory = self.directory.name
        store = state.Store(directory)
        profile = state.target('private.example', 'root', 2222, identity=Path(directory) / 'private-key')
        store.save(profile)
        store.begin(profile, 'activate-root', stage='enable')
        private = store.device_dir(profile)
        (private / 'known_hosts').write_bytes(b'original pin')
        before = {path: path.read_bytes() for path in private.iterdir()}
        read_text = Path.read_text
        io = Mock(side_effect=AssertionError('unexpected device I/O'))

        def read(path, *args, **kwargs):
            if path == private / 'profile.json':
                raise PermissionError('PRIVATE fixture location')
            return read_text(path, *args, **kwargs)

        def run(args, **kwargs):
            return cli.main(args + ['--data-dir', directory], connect=io, inspect=io, search=io, **kwargs)

        w = Wizard(run=run)
        self.addCleanup(w.close)
        with patch.object(Path, 'read_text', read):
            w.start('status')
            self.pump(lambda: not w.running)
            saved = Path(directory) / 'export.json'
            with patch('cytv.gui.QFileDialog.getSaveFileName', return_value=(str(saved), 'JSON')):
                next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Save diagnostic report…').click()
        self.assertEqual(saved.read_bytes(), w.report.read_bytes())
        report = json.loads(saved.read_text())
        self.assertEqual(report['frontend'], 'desktop')
        self.assertEqual(report['phase'], 'select-tv')
        self.assertEqual(report['local_recovery'], {'reason': 'profile-access', 'location': 'profile'})
        self.assertIsNone(report['pending'])
        self.assertNotIn('recovery', report)
        self.assertEqual(report['tv'], {})
        self.assertEqual(report['checks'], {})
        self.assertNotIn('PRIVATE', saved.read_text())
        self.assertNotIn('private.example', saved.read_text())
        self.assertNotIn('private-key', saved.read_text())
        self.assertNotIn(directory, saved.read_text())
        io.assert_not_called()
        self.assertEqual({path: path.read_bytes() for path in private.iterdir()}, before)

    def test_network_failure_actions_recheck_without_install_and_preserve_recovery(self):
        import errno
        from cytv.failure_help import for_error
        profile = {'host': '192.0.2.10', 'port': 22, 'edition': 'root'}
        calls = []
        w = Wizard(run=lambda args, **kw: calls.append(args) or 0)
        self.addCleanup(w.close)
        w.show()
        w.command = 'install'
        w.receive('selected-profile', profile)
        w.receive('check', {'id': 'ssh', 'label': 'SSH connection and sign-in', 'status': 'fail', 'detail': ''})
        w.receive('failure-help', for_error(PermissionError(errno.EACCES, 'PRIVATE'), 'ssh-connect', profile))
        with patch('cytv.gui.sys.platform', 'darwin'):
            w.receive('done', 1)
        self.app.processEvents()
        self.assertIn('blocked', w.subtitle.text())
        self.assertIn('Local Network', w.content.toPlainText())
        self.assertIn('older', w.content.toPlainText())
        self.assertTrue(w.check_panel.isHidden())
        buttons = {b.text(): b for b in w.form.findChildren(QPushButton)}
        self.assertTrue(buttons['Check connection again'].isDefault())
        with patch('cytv.gui.subprocess.Popen') as launch:
            buttons['Open System Settings'].click()
            launch.assert_called_once_with(['open', '-b', 'com.apple.systempreferences'])
        buttons['Check connection again'].click()
        self.pump(lambda: not w.running)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], 'doctor')
        self.assertIn('--report', calls[0])
        self.assertEqual(calls[0][calls[0].index('--host') + 1], '192.0.2.10')
        w.home()
        self.assertIsNone(w.selected_profile)
        w.receive('selected-profile', profile)
        w.receive('failure-help', for_error(PermissionError(errno.EACCES, 'PRIVATE'), 'ssh-connect', profile,
                                          {'action': 'install', 'stage': 'coordinator-submitted'}))
        w.receive('done', 1)
        labels = [b.text() for b in w.form.findChildren(QPushButton)]
        self.assertNotIn('Check connection again', labels)
        self.assertNotIn('Change connection', labels)

    def test_changed_no_root_host_key_offers_explicit_new_install_flow(self):
        from paramiko import RSAKey
        from cytv.cli import explain_failure
        from cytv.desktop import Channel
        from cytv.state import Store, target

        error = type('BadHostKeyException', (Exception,), {})()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        store = Store(directory.name)
        profile = target('192.0.2.10', 'no-root', 9923)
        calls = []
        window = Wizard(run=lambda args, **kwargs: calls.append(args) or 0)
        self.addCleanup(window.close)
        console = Channel(window.receive).console

        key = RSAKey.generate(2048)
        root_ssh = target(profile['host'], 'no-root', profile['port'], connection='root-ssh')
        for saved in (profile, root_ssh):
            store.save(saved)
            (store.device_path(saved) / 'known_hosts').write_text(
                f"[{saved['host']}]:{saved['port']} {key.get_name()} {key.get_base64()}\n")

        def actions(selected):
            window.receive('selected-profile', selected)
            explain_failure(console, store, selected, 'ssh-connect', error)
            window.receive('done', 1)
            return {button.text(): button for button in window.form.findChildren(QPushButton)}

        action = 'Reconnect after factory reset'
        self.assertNotIn(action, actions(target('192.0.2.11', 'no-root', profile['port'])))
        store.begin(profile, 'install', stage='coordinator-submitted')
        self.assertNotIn(action, actions(profile))
        store.finish(profile)
        store.begin(profile, 'uninstall', stage='restart-required')
        self.assertNotIn(action, actions(root_ssh))
        actions(profile)[action].click()
        self.pump(lambda: not window.running)
        self.assertEqual(calls[0][:-2], ['install', '--reconnect-after-reset', '--host', '192.0.2.10',
                                        '--edition', 'no-root', '--port', '9923', '--no-discovery'])

    def test_macos_timeout_keeps_network_checklist_with_optional_permission_advice(self):
        from cytv.failure_help import for_error
        w = Wizard(); self.addCleanup(w.close)
        w.receive('selected-profile', {'host': '192.0.2.10', 'port': 22, 'edition': 'root'})
        w.receive('failure-help', for_error(TimeoutError(), 'ssh-connect', {'edition': 'root'}))
        with patch('cytv.gui.sys.platform', 'darwin'):
            w.receive('done', 1)
        text = w.content.toPlainText()
        self.assertIn('Keep the TV on', text)
        self.assertIn('SSH port', text)
        self.assertIn('VPN', text)
        self.assertIn('System Settings', text)

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS permission layout uses native macOS font metrics')
    def test_russian_macos_permission_help_and_actions_fit_small_window(self):
        import errno
        from cytv import i18n
        from cytv.failure_help import for_error
        w = Wizard(); self.addCleanup(w.close)
        i18n.set_language('ru')
        w.home(); w.resize(900, 680); w.show(); w.preview.hide()
        w.receive('selected-profile', {'host': '192.0.2.10', 'port': 22, 'edition': 'root'})
        w.receive('text', 'Connecting to the TV…')
        w.receive('check', {'id': 'ssh', 'label': 'SSH connection and sign-in', 'status': 'fail', 'detail': ''})
        report = Path(self.directory.name) / 'report.json'; report.write_text('{}')
        w.receive('report', report)
        w.receive('failure-help', for_error(PermissionError(errno.EACCES, 'PRIVATE'), 'ssh-connect', {'edition': 'root'}))
        with patch('cytv.gui.sys.platform', 'darwin'), patch('cytv.gui.sys.executable', '/Applications/cytv 8.app/Contents/MacOS/cytv'):
            w.receive('done', 1)
        self.app.processEvents()
        self.assertIn('cytv 8.app', w.content.toPlainText())
        self.assertEqual(w.content.verticalScrollBar().maximum(), 0)
        for button in w.form.findChildren(QPushButton):
            self.assertTrue(w.rect().contains(button.mapTo(w, button.rect().bottomRight())))
            self.assertGreaterEqual(button.height(), 44)
            self.assertGreaterEqual(button.width(), button.minimumSizeHint().width(), button.text())

    def test_edited_connection_is_validated_and_checked_without_installation(self):
        calls = []
        w = Wizard(run=lambda args, **kw: calls.append(args) or 0)
        self.addCleanup(w.close)
        w.edit_connection({'host': '192.0.2.10', 'port': 22, 'edition': 'root', 'root_variant': 'node012-beta'})
        entries = w.form.findChildren(QLineEdit)
        check = next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Check connection again')
        entries[0].setText('https://invalid')
        check.click()
        self.assertIn('Invalid TV address', w.subtitle.text())
        self.assertEqual(calls, [])
        entries[0].setText('192.0.2.20')
        entries[1].setText('2222')
        check.click()
        self.pump(lambda: not w.running)
        args = calls[0]
        self.assertEqual(args[0], 'doctor')
        self.assertEqual(args[args.index('--host') + 1], '192.0.2.20')
        self.assertEqual(args[args.index('--port') + 1], '2222')
        self.assertEqual(args[args.index('--root-variant') + 1], 'node012-beta')
        w.edit_connection({'host': '192.0.2.10', 'port': 22, 'edition': 'root', 'root_variant': 'node012-beta'})
        edition = next(c for c in w.form.findChildren(QComboBox) if c is not w.language)
        edition.setCurrentIndex(1)
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Check connection again').click()
        self.pump(lambda: not w.running)
        self.assertNotIn('--root-variant', calls[1])
        self.assertEqual(calls[1][calls[1].index('--edition') + 1], 'no-root')

    def test_setup_result_shows_package_readback_with_untested_home(self):
        from cytv.checks import CheckList
        from cytv.outcomes import SetupOutcome, UNTESTED
        from cytv.terminal import Console
        w = Wizard(); self.addCleanup(w.close)
        checks = CheckList(lambda event: w.receive('check', event))
        outcome = SetupOutcome(checks, {})
        outcome.begin()
        checks.update('ssh', 'pass')
        outcome.packages_verified()
        outcome.startup_observed('process-observed')
        w.receive('done', 0)
        self.assertEqual(w.title.text(), 'Review TV checks')
        result = w.check_panel.toPlainText()
        self.assertLess(result.index('Installed packages'), result.index('SSH connection and sign-in'))
        self.assertIn('Home button — your observation', result)
        self.assertIn(UNTESTED, result)
        self.assertEqual(w.check_results['packages']['status'], 'pass')
        self.assertEqual(w.check_results['home-button']['status'], 'pending')

        outcome.review_home(lambda _: '1', Console(lambda _: None))
        w.receive('done', 0)
        self.assertEqual(w.title.text(), 'Installation complete')

    def test_github_link_only_after_install_and_startup_even_when_home_is_skipped(self):
        from PySide6.QtCore import Qt, QUrl
        from PySide6.QtTest import QTest
        from cytv.checks import CheckList
        from cytv.installer_update import REPOSITORY
        from cytv.outcomes import SetupOutcome
        from cytv.terminal import Console

        w = Wizard()
        self.addCleanup(w.close)
        w.resize(900, 680)
        w.show()
        w.preview.hide()
        outcome = SetupOutcome(CheckList(lambda event: w.receive('check', event)), {})
        outcome.begin()
        outcome.packages_verified()
        outcome.launch_accepted()

        def result(code=0):
            w.receive('done', code)
            self.app.processEvents()
            return w.form.findChild(QLabel, 'githubStar')

        with patch('cytv.gui.QDesktopServices.openUrl', return_value=False) as open_url:
            self.assertIsNone(result())
            outcome.startup_observed('process-observed')
            outcome.review_home(lambda _: '4', Console(lambda _: None))
            self.assertIsNone(result(1))
            self.assertIsNone(result(130))
            w.command = 'recover'
            self.assertIsNone(result())
            w.command = 'install'
            link = result()
            self.assertIn('GitHub', link.accessibleName())
            self.assertEqual(w.title.text(), 'Review TV checks')
            self.assertTrue(next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Back to start').isDefault())
            open_url.assert_not_called()
            QTest.mouseClick(link, Qt.MouseButton.LeftButton, pos=link.rect().center())
            open_url.assert_called_once_with(QUrl(REPOSITORY))
            self.assertIn(REPOSITORY, link.text())
            w.home()
            self.assertIsNone(w.form.findChild(QLabel, 'githubStar'))

    def test_completed_home_chooser_install_replaces_instructions_with_results(self):
        from cytv.checks import CheckList
        from cytv.outcomes import HOME_PRESS, HOME_START, SetupOutcome

        note = 'Root is installed. Home Chooser manages the Home button; Change Home stays off.'

        def runner(argv, ask, secret, write):
            outcome = SetupOutcome(CheckList(write.check), {})
            outcome.begin()
            outcome.packages_verified()
            outcome.external_home(lambda: True)
            write('Optional appearance settings could not be confirmed.')
            outcome.review_home(ask, write)
            write.heading('Review TV checks')
            write(note)
            return 0

        w = Wizard(run=runner)
        self.addCleanup(w.close)
        w.start('install')
        self.pump(lambda: w.pending is not None)
        self.assertIn(HOME_PRESS, w.content.toPlainText())
        choices = w.form.findChild(QComboBox)
        choices.setCurrentIndex(choices.findText('Clean Your TV Home opened'))
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Continue').click()
        self.pump(lambda: not w.running)
        self.assertEqual(w.title.text(), 'Installation complete')
        self.assertEqual(w.badge.text(), w.title.text())
        self.assertIsNotNone(w.form.findChild(QLabel, 'githubStar'))
        self.assertNotIn(HOME_START, w.content.toPlainText())
        self.assertNotIn(HOME_PRESS, w.content.toPlainText())
        self.assertIn(HOME_PRESS, w.details.toPlainText())
        self.assertIn('Optional appearance settings could not be confirmed.', w.content.toPlainText())
        self.assertEqual(w.content.toPlainText().count('Review TV checks'), 1)
        self.assertIn(note, w.content.toPlainText())
        self.assertFalse(w.check_panel.isHidden())
        for label in ('Installed packages', 'Startup readback', 'Home button — your observation'):
            self.assertIn(label, w.check_panel.toPlainText())

    def test_setup_result_keeps_accepted_launch_separate_from_home(self):
        from cytv.checks import CheckList
        from cytv.outcomes import SetupOutcome
        w = Wizard(); self.addCleanup(w.close)
        outcome = SetupOutcome(CheckList(lambda event: w.receive('check', event)), {})
        outcome.begin()
        outcome.packages_verified()
        outcome.launch_accepted()
        w.receive('done', 0)
        self.assertEqual(w.title.text(), 'Review TV checks')
        result = w.check_panel.toPlainText()
        self.assertIn('Launch request accepted. Runtime startup has not been verified.', result)
        self.assertEqual(w.check_results['startup']['status'], 'pending')
        self.assertEqual(w.check_results['home-button']['status'], 'pending')

    def test_setup_result_offers_routing_check_after_verified_packages_and_failed_home(self):
        from cytv.checks import CheckList
        from cytv.outcomes import SetupOutcome
        from cytv.terminal import Console
        report = Path(self.directory.name) / 'report.json'
        report.write_text('{}')
        for profile, label, command in (
                ({'host': '192.0.2.10', 'port': 2222, 'edition': 'no-root', 'connection': 'root-ssh'},
                 'Home button diagnostics', 'home-diagnostics'),
                ({'host': '192.0.2.20', 'port': 2200, 'edition': 'root', 'root_variant': 'node012-beta'},
                 'Check TV status', 'status')):
            with self.subTest(edition=profile['edition']):
                calls = []
                w = Wizard(run=lambda args, **kw: calls.append(args) or 0)
                self.addCleanup(w.close)
                if profile['edition'] == 'root':
                    w.command = 'recover'
                    w.receive('recovery-plan', {'state': 'complete', 'summary': 'Review TV checks',
                                                'next_step': 'Save diagnostic report…'})
                w.receive('selected-profile', profile)
                outcome = SetupOutcome(CheckList(lambda event: w.receive('check', event)), {})
                outcome.begin()
                outcome.packages_verified()
                outcome.startup_observed('process-observed' if command == 'home-diagnostics' else 'root-state-verified')
                outcome.review_home(lambda _: '2', Console(lambda _: None))
                w.receive('report', report)
                w.receive('done', 0)
                self.assertEqual(w.title.text(), 'Review TV checks')
                self.assertEqual(w.check_results['packages']['status'], 'pass')
                self.assertEqual(w.check_results['home-button']['status'], 'fail')
                buttons = {button.text(): button for button in w.form.findChildren(QPushButton)}
                self.assertIn('Save diagnostic report…', buttons)
                self.assertNotIn('Try again', buttons)
                self.assertNotIn('Continue setup', buttons)
                self.assertEqual(calls, [])
                buttons[label].click()
                if command == 'home-diagnostics':
                    self.assertFalse(w.running)
                    self.assertEqual(calls, [])
                    self.assertEqual(w.title.text(), 'Home button diagnostics')
                    self.assertEqual(w.report, report)
                else:
                    self.pump(lambda: not w.running)
                    self.assertEqual(len(calls), 1)
                    args = calls[0]
                    self.assertEqual(args[0], command)
                    self.assertIn('--no-discovery', args)
                    for field, value in profile.items():
                        self.assertEqual(args[args.index('--' + field.replace('_', '-')) + 1], str(value))

    def test_steps_follow_events_without_marking_failed_install_complete(self):
        w = Wizard()
        w.receive('step', (3, 'Prepare the TV connection', True))
        self.assertEqual([row.property('state') for row in w.step_rows],
                         ['complete', 'complete', 'current', 'upcoming', 'upcoming', 'upcoming'])
        w.receive('done', 1)
        self.assertEqual(w.step_rows[2].property('state'), 'error')
        self.assertEqual(w.step_rows[3].property('state'), 'upcoming')
        w.home()
        self.assertTrue(all(row.property('state') == 'upcoming' for row in w.step_rows))
        w.close()

    def test_edition_cards_keep_default_and_submit_selected_machine_key(self):
        w = Wizard()
        from cytv.desktop import Channel
        w.channel = Channel(lambda *args: None)
        w.show_prompt(Prompt('Edition [2]: ', [('1', 'No-root', 'For a TV without root. Uses LG Developer Mode.'),
                                               ('2', 'Root', 'For an already rooted TV with existing SSH access.')]))
        cards = w.form.findChildren(QRadioButton)
        self.assertEqual(len(cards), 2)
        self.assertTrue(cards[1].isChecked())
        cards[0].click()
        next(b for b in w.form.findChildren(QPushButton) if b.isDefault()).click()
        self.assertEqual(w.channel.answers.get_nowait(), '1')
        w.close()

    def test_language_selection_rerenders_and_persists_all_locales(self):
        from cytv import i18n
        w = Wizard()
        for code in i18n.LANGUAGES:
            w.language.setCurrentIndex(list(i18n.LANGUAGES).index(code))
            self.assertEqual(i18n.language_choice(), code)
            self.assertEqual(i18n.configure(), i18n.resolve_language(code))
            if code not in ('en', 'auto'):
                self.assertNotEqual(w.title.text(), 'Make your TV feel like yours')
        w.close()

    def test_chinese_fonts_follow_startup_and_language_changes(self):
        from PySide6.QtGui import QTextLayout
        from cytv import i18n
        from cytv.gui_style import STYLE
        i18n.configure('zh-Hant')
        w = Wizard()
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()

        def rendered_family():
            layout = QTextLayout('中文', w.title.font())
            layout.beginLayout()
            layout.createLine()
            layout.endLayout()
            return {run.rawFont().familyName() for run in layout.glyphRuns()}

        self.assertEqual(rendered_family(), {'Noto Sans TC'})
        for code, family in [('zh-Hans', 'Noto Sans SC'), ('zh-Hant', 'Noto Sans TC')]:
            w.language.setCurrentIndex(list(i18n.LANGUAGES).index(code))
            self.app.processEvents()
            self.assertEqual(rendered_family(), {family})
        w.language.setCurrentIndex(list(i18n.LANGUAGES).index('en'))
        self.assertEqual(w.styleSheet(), STYLE)
        w.close()
        i18n.configure('auto')
        with patch('cytv.i18n.system_languages', return_value=['zh-TW']):
            w = Wizard()
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        self.assertEqual(rendered_family(), {'Noto Sans TC'})

    def test_translated_secret_and_confirmation_keep_semantics(self):
        from cytv import i18n
        w = Wizard()
        w.language.setCurrentIndex(list(i18n.LANGUAGES).index('ru'))
        w.show_prompt(Prompt('Connect and remember this TV? [Y/n]: '))
        self.assertTrue(any(b.isDefault() and 'Подключиться' in b.text() for b in w.form.findChildren(QPushButton)))
        w.show_prompt(Prompt('SSH key passphrase: ', secret=True))
        self.assertEqual(w.form.findChild(QLineEdit).echoMode(), QLineEdit.EchoMode.Password)
        w.close()

    def test_secret_prompt_separates_current_guidance_from_collapsed_history(self):
        w = Wizard()
        self.addCleanup(w.close)
        w.show()
        w.receive('text', 'Earlier setup instruction')
        w.show_prompt(Prompt('Developer Mode passphrase: ', secret=True))
        self.app.processEvents()
        self.assertNotIn('Earlier setup instruction', w.content.toPlainText())
        self.assertIn('six characters', w.content.toPlainText())
        self.assertIn('Key Server', w.content.toPlainText())
        self.assertIn('Earlier setup instruction', w.details.toPlainText())
        self.assertTrue(w.details.isHidden())
        w.details_toggle.click()
        self.assertFalse(w.details.isHidden())
        self.assertEqual(w.form.findChild(QLineEdit).echoMode(), QLineEdit.EchoMode.Password)

    def test_preparation_pages_do_not_answer_connection_confirmation(self):
        from cytv.desktop import Channel
        w = Wizard()
        self.addCleanup(w.close)
        w.channel = Channel(lambda *args: None)
        w.receive('step', (3, 'Prepare the TV connection', True))
        for heading, text in [('1. Developer Mode', 'Install the app'),
                              ('2. Dev Mode Status', 'Restart the TV'),
                              ('3. Key Server', 'Leave the app open')]:
            w.receive('heading', heading)
            w.receive('text', text)
        w.receive('step', (4, 'Review and install', False))
        w.receive('text', 'TV: 192.0.2.10')
        prompt = Prompt('Connect to check installed versions? [Y/n]: ')
        w.show_prompt(prompt)
        self.assertIn('Install the app', w.content.toPlainText())
        self.assertNotIn('Restart the TV', w.content.toPlainText())
        self.assertTrue(w.channel.answers.empty())
        def click_default():
            next(b for b in w.form.findChildren(QPushButton) if b.isDefault()).click()
        click_default()
        self.assertIn('Restart the TV', w.content.toPlainText())
        next(b for b in w.form.findChildren(QPushButton) if b.text() == 'Back').click()
        self.assertIn('Install the app', w.content.toPlainText())
        for _ in range(3):
            click_default()
        self.assertIn('TV: 192.0.2.10', w.content.toPlainText())
        self.assertTrue(w.channel.answers.empty())
        self.assertEqual(w.pending, prompt)
        click_default()
        self.assertEqual(w.channel.answers.get_nowait(), 'y')

    def test_example_viewer_keeps_dark_theme_and_does_not_answer_password_prompt(self):
        from cytv.desktop import Channel
        w = Wizard()
        self.addCleanup(w.close)
        w.channel = Channel(lambda *args: None)
        prompt = Prompt('Developer Mode passphrase: ', secret=True)
        w.show_prompt(prompt)
        w.show_reference('key-server')
        self.app.processEvents()
        viewer = w.findChild(QDialog)
        self.assertTrue(viewer.isVisible())
        self.assertTrue(viewer.isModal())
        self.assertLess(viewer.grab().toImage().pixelColor(2, 2).lightness(), 80)
        viewer.reject()
        self.assertEqual(w.pending, prompt)
        self.assertTrue(w.channel.answers.empty())

    def test_failed_language_save_keeps_visible_and_active_selection(self):
        from cytv import i18n
        w = Wizard()
        old_index = w.language.currentIndex()
        old_title = w.title.text()
        with patch('cytv.state.private_write', side_effect=OSError('read only')), patch.object(w, 'error_dialog'):
            w.language.setCurrentIndex(list(i18n.LANGUAGES).index('ru'))
        self.assertEqual(w.language.currentIndex(), old_index)
        self.assertEqual(i18n.language_choice(), 'auto')
        self.assertEqual(i18n.resolved_language(), 'en')
        self.assertEqual(w.title.text(), old_title)
        w.close()

    def pump(self, predicate):
        deadline = time.monotonic() + 3
        while not predicate() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.005)
        self.assertTrue(predicate())

    def test_worker_prompt_and_completion(self):
        answers = []
        def runner(argv, ask, secret, write):
            write.step(2, 'Choose your edition')
            write.option(1, 'No-root')
            write.option(2, 'Root')
            answers.append(ask('Edition [2]: '))
            answers.append(secret('Password: '))
            write.heading('Root is ready')
            return 0
        w = Wizard(run=runner)
        w.start('install')
        self.pump(lambda: w.pending is not None)
        cards = w.form.findChildren(QRadioButton)
        self.assertTrue(cards[1].isChecked())
        next(b for b in w.form.findChildren(QPushButton) if b.isDefault()).click()
        self.pump(lambda: w.pending is not None)
        self.assertEqual(w.form.findChild(QLineEdit).echoMode(), QLineEdit.EchoMode.Password)
        w.submit('private-password')
        self.pump(lambda: not w.running)
        self.assertEqual(answers, ['2', 'private-password'])
        self.assertNotIn('private-password', w.content.toPlainText())
        self.assertIn('Root is ready', w.content.toPlainText())
        w.close()

    def test_close_cancels_prompt_without_killing_worker(self):
        def runner(argv, ask, secret, write):
            try:
                ask('TV IP address: ')
            except EOFError:
                write('Cancelled. No TV changes were made.')
                return 130
        w = Wizard(run=runner)
        w.start('install')
        self.pump(lambda: w.pending is not None)
        w.close()
        self.pump(lambda: not w.running)
        self.assertEqual(w.title.text(), 'Cancelled')
        w.close()

    def test_real_cli_cancel_never_connects(self):
        from cytv.cli import main
        with tempfile.TemporaryDirectory() as directory:
            def runner(argv, **kwargs):
                return main(argv + ['--data-dir', directory], search=lambda: [], **kwargs)
            w = Wizard(run=runner)
            w.start('install')
            self.pump(lambda: w.pending is not None)
            w.submit(None)
            self.pump(lambda: not w.running)
            self.assertEqual(w.title.text(), 'Cancelled')
            w.close()

    def test_destructive_confirm_focuses_no(self):
        w = Wizard()
        w.show_prompt(Prompt('Continue [y/N]: '))
        buttons = w.form.findChildren(QPushButton)
        defaults = [b.text() for b in buttons if b.isDefault()]
        self.assertEqual(defaults, ['No, go back / cancel this operation'])
        w.close()
