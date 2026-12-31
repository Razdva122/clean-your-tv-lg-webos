"""Focused preliminary acceptance gate, with no candidate dispatch or TV."""
from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
QA = runpy.run_path(str(ROOT / 'scripts/check-rc-qa.py'))


def fixture():
    return dict(source='a'*40, plan={
        'R02': ['Desktop installation', ['@slot']],
        'R03': ['First Back after standby', ['R02']],
        'R05': ['First Back after power cycle', ['R02', '@power']],
        'H03': ['Standalone installation', []],
    }, results={
        '@slot': ['unavailable', 'Waiting for safe removal'],
        '@power': ['unavailable', 'AC cycle unavailable'],
        'R02': ['blocked', 'Slot occupied'],
        'R03': ['blocked', 'Desktop installation unavailable'],
        'R05': ['blocked', 'Desktop and AC unavailable'],
        'H03': ['passed', 'Standalone observation'],
    })


class Preflight(unittest.TestCase):
    def test_completed_dependency_reopens_only_reachable_cases(self):
        data = fixture()
        def report():
            return QA['reconcile'](data, {})
        self.assertEqual(report()['required'], [])
        data['results']['@slot'] = ['available', 'Removal verified']
        self.assertEqual(report()['required'], ['R02'])
        data['results']['R02'] = ['passed', 'Preliminary installation']
        self.assertEqual(report()['required'], ['R03'])
        self.assertEqual(report()['cases']['R03'], 'reopened')
        self.assertEqual(report()['waiting'], {'R05': ['@power']})
        data['results']['R03'] = ['failed', 'Loading cover persisted']
        self.assertEqual(report()['required'], ['R03'])
        data['results']['R03'] = ['passed', 'Updated preflight']
        data['results']['@power'] = ['available', 'AC supported']
        self.assertEqual(report()['required'], ['R05'])
        data['results']['R05'] = ['deferred', 'Hardware maintenance', 'Explicit maintainer decision']
        self.assertEqual(report()['required'], [])
        self.assertFalse(report()['final_acceptance'])

    def test_independent_case_cannot_disappear_behind_a_failure(self):
        data = fixture()
        data['results']['R02'] = ['failed', 'Setup failed']
        del data['results']['H03']
        self.assertEqual(QA['reconcile'](data, {})['required'], ['R02', 'H03'])
        data['results']['H03'] = ['blocked', 'Other case failed']
        self.assertIn('H03', QA['reconcile'](data, {})['required'])

    def test_malformed_dependencies_evidence_and_deferrals(self):
        for change in (
            lambda d: d['results'].pop('@slot'),
            lambda d: d['plan']['R02'][1].append('R03'),
            lambda d: d['plan']['R02'][1].append('X99'),
            lambda d: d['results'].update(H03=['reused', ' ']),
            lambda d: d['results'].update(H03=['deferred', 'No decision']),
            lambda d: d['results'].update(H03=['unknown', 'Unknown']),
        ):
            data = fixture()
            change(data)
            with self.assertRaises(ValueError):
                QA['reconcile'](data, {})
        with self.assertRaises(ValueError):
            QA['parse']('```cytv-qa\n{"plan":{}, "plan":{"A01":1}, "results":{}, "source":"x"}\n```')

    def test_committed_plan_cannot_shrink_or_outlive_candidate_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True).strip()
            def commit():
                git('add', '.')
                git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '--no-gpg-sign', '-qm', 'fixture')
                return git('rev-parse', 'HEAD')
            git('init', '-q')
            (root/'release-plan.json').write_text('{"version":"2.0.0"}')
            data = fixture()
            data['source'] = commit()
            with self.assertRaisesRegex(ValueError, 'Missing committed'):
                QA['check'](root)
            ledger = root/'docs/history/qa-2.0.0.md'
            ledger.parent.mkdir(parents=True)
            def save():
                ledger.write_text('```cytv-qa\n' + json.dumps(data) + '\n```\n')
                commit()
            save()
            self.assertEqual(QA['check'](root)['total'], 4)
            (root/'product.js').write_text('changed')
            commit()
            with self.assertRaisesRegex(ValueError, 'Review case availability'):
                QA['check'](root)
            del data['plan']['H03'], data['results']['H03']
            save()
            with self.assertRaisesRegex(ValueError, 'H03'):
                QA['check'](root)

    def test_gate_requires_both_replay_and_inventory(self):
        main = QA['main']
        for replay, required, expected in [(0, [], 0), (1, [], 1), (0, ['R03'], 1)]:
            with patch.dict(main.__globals__, check=lambda: dict(required=required)), \
                    patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], replay)), \
                    redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
                self.assertEqual(main(), expected)
        workflow = (ROOT/'.github/workflows/cytv.yml').read_text()
        scope = workflow.split('  scope:\n', 1)[1].split('  validation:\n', 1)[0]
        self.assertIn("if: inputs.full_candidate && github.ref == 'refs/heads/release/next'\n"
                      '        run: python scripts/check-rc-qa.py', scope)
        self.assertNotIn('continue-on-error', scope)
