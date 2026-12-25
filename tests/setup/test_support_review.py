"""Weekly support triage uses the same bounded vocabulary as editable drafts."""
import unittest

from cytv.diagnostics import issue_draft
from scripts.support_review import review


def issue(number, version='0.28.0', **fields):
    draft = issue_draft(dict(action='install', edition='root', phase='install-root',
                             cytv_version=version, reason_code='tv-storage-full'))
    return {**draft, 'number': number, 'state': 'OPEN', **fields}


class SupportReviewTests(unittest.TestCase):
    def test_repeated_drafts_and_rows_count_once_across_versions(self):
        first = issue(1)
        first['body'] += '\n' + first['body']
        report = review([issue(2, '0.27.0', state='CLOSED'), first, first], {'1': 18})
        self.assertIn('Root | tv-storage-full | 2 | 1 | 18 (1/2) | 0.27.0, 0.28.0 | #1, #2', report)
        self.assertEqual(report, review([first, issue(2, '0.27.0', state='CLOSED')], {'1': 18}))

    def test_current_helper_scenario_ignores_earlier_failure(self):
        draft = issue_draft(dict(action='home-diagnostics', edition='no-root',
                                 helper_diagnostics={'scenario': 'back-exit'},
                                 first_failure={'action': 'install', 'reason_code': 'ssh-timeout'}))
        report = review([issue(1, **draft)])
        self.assertIn('No-root | helper/back-exit', report)
        self.assertNotIn('ssh-timeout', report)

    def test_shell_probe_draft_reasons_remain_distinct(self):
        for reason in ('shell-abi-unconfirmed', 'shell-elf-not-arm32'):
            with self.subTest(reason=reason):
                row = issue(1, body='Edition: No-root\nObserved phase: inspect-installation\nReason: ' + reason)
                self.assertIn('reason | No-root | ' + reason, review([row]))

    def test_legacy_observation_does_not_inherit_older_version(self):
        body = ('Edition: Root\nInstaller version: 0.25.0\nPrevious attempt phase: ssh-connect\n'
                'Reason: ssh-authentication\nLater observation: doctor at doctor (root-requirements)')
        report = review([issue(3, body=body)])
        self.assertIn('Root | root-requirements', report)
        self.assertNotIn('0.25.0', report)
        self.assertNotIn('ssh-authentication', report)

    def test_later_and_current_reason_group_without_borrowing_a_version(self):
        older = 'Edition: Root\nInstaller version: 0.24.0\nLater observation: recover at recover (tv-storage-full)'
        report = review([issue(1, body=older), issue(2), issue(3, title='Root Home', body='')], {'3': 40})
        self.assertIn('0.28.0, unknown | #1, #2', report)
        self.assertLess(report.index('#3'), report.index('#1'))

    def test_conflicts_and_untrusted_text_never_escape(self):
        body = issue(1)['body'] + '\nReason: ssh-refused\napp.id.private'
        report = review([issue(1, body=body), issue(2, body='Edition: Root\nReason: secret')])
        self.assertIn('manual', report)
        for word in ('secret', 'app.id.private', 'ssh-refused', 'tv-storage-full'):
            self.assertNotIn(word, report)

    def test_title_only_has_separate_evidence_and_no_assumed_minutes(self):
        report = review([issue(3, title='No-root Home on private TV', body=''), issue(4)], {'4': 0})
        self.assertIn('title | No-root | Home | 1 | 1 | unknown', report)
        self.assertIn('0 (1/1)', report)
        self.assertNotIn('private', report)

    def test_malformed_input_and_conflicting_snapshots_fail(self):
        for rows, minutes in [({}, {}), ([issue(True)], {}), ([issue(1), issue(1, '1.2.3')], {}),
                              ([issue(1)], {'1': -1}), ([issue(1)], {'1': True})]:
            with self.subTest(minutes=minutes), self.assertRaises(ValueError):
                review(rows, minutes)
