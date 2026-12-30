"""Contract checks for the two release shortcuts that precede receipt creation."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ParallelRelease(unittest.TestCase):
    def test_workspace_rehearsal_matches_qa_binding_and_precedes_matrix(self):
        workflow = (ROOT / '.github/workflows/publish-release.yml').read_text()
        bind = workflow.split('      - name: Bind clean package identities', 1)[1].split('      - name:', 1)[0]
        self.assertIn('working-directory: qa-tools', bind)
        rehearsal = (ROOT / 'scripts/check-pair-workspace.sh').read_text()
        command = ' -m homebrew.transition.qa "$GITHUB_WORKSPACE/pair-tools" "$GITHUB_SHA"'
        self.assertIn(command, bind)
        self.assertIn(command, rehearsal)
        candidate = (ROOT / '.github/workflows/cytv.yml').read_text()
        scope = candidate.split('  validation:\n', 1)[0]
        step = scope.split('      - name: Rehearse clean QA checkout', 1)[1].split('      - name:', 1)[0]
        self.assertIn("if: steps.scope.outputs.full == 'true'", step)
        self.assertIn('bash scripts/check-pair-workspace.sh', step)
        self.assertIn('scripts/no-root-replay.py', rehearsal)
        self.assertNotIn('--device-replay', rehearsal)
        self.assertIn('test_system_updates.SystemBootstrapTests', rehearsal)
        self.assertLess(rehearsal.index('bind_sources(Path.cwd())'),
                        rehearsal.index('tests/system_updates/release_transitions.py'))

    def test_runtime_preserves_selection_and_waits_for_both_results(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / 'checkout'
            root.mkdir()
            (root / 'node_modules').mkdir()
            (root / 'scripts').mkdir()
            runner = root / 'scripts/test.sh'
            runner.write_text('''#!/bin/bash
set -eu
test -d node_modules
echo "$* $PWD" > "$MEETING/$3"
if [[ "$PAIR" == yes ]]; then
  for i in {1..100}; do
    if [[ -f "$MEETING/installer" && -f "$MEETING/setup" ]]; then break; fi
    sleep .05
  done
  test -f "$MEETING/installer" && test -f "$MEETING/setup" || exit 3
fi
test "$3" != "$FAIL"
''')
            runner.chmod(0o755)
            subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
            subprocess.run(['git', 'add', 'scripts'], cwd=root, check=True)
            subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            'commit', '--no-gpg-sign', '-qm', 'fixture'], cwd=root, check=True)
            for units, failure in [('installer', ''), ('setup', ''), ('setup installer tv-runtime', ''),
                                   ('installer setup', 'installer'), ('setup installer', 'setup')]:
                with self.subTest(units=units, failure=failure), tempfile.TemporaryDirectory() as meeting:
                    pair = ' ' in units
                    result = subprocess.run(
                        ['bash', str(ROOT / 'scripts/test-parallel.sh'), 'runtime', '3/4', *units.split()],
                        cwd=root, env={**os.environ, 'MEETING': meeting, 'FAIL': failure,
                                       'PAIR': 'yes' if pair else 'no'}, capture_output=True, text=True)
                    self.assertEqual(result.returncode, int(bool(failure)), result.stderr)
                    calls = {path.name: path.read_text().strip() for path in Path(meeting).iterdir()}
                    self.assertEqual(set(calls), set(units.split()) & {'setup', 'installer'})
                    if 'setup' in calls:
                        others = ' '.join(unit for unit in units.split() if unit != 'installer')
                        self.assertEqual(calls['setup'], f'--shard 3/4 {others} {root.resolve()}')
                    if 'installer' in calls:
                        self.assertTrue(calls['installer'].startswith('--shard 3/4 installer '))
                        if pair:
                            worker = Path(calls['installer'].split(' ', 3)[3])
                            self.assertEqual(worker.parent, root.parent)
                            self.assertFalse(worker.exists())
                    worktrees = subprocess.check_output(['git', 'worktree', 'list', '--porcelain'], cwd=root, text=True)
                    self.assertEqual(worktrees.count('worktree '), 1)
