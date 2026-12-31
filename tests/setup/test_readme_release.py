"""Prevent stale stable-download and component metadata at the release gate."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('readme_release_flow', ROOT / 'scripts/release-flow.py')
FLOW = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FLOW)
VERSIONS = dict(release='2.0.0', cytv='1.0.0', home='1.1.0', helper='0.6.19',
                root='0.8.0', updater='0.4.0', android='0.6.0', android_version_code=20)
README = '''<!-- release:downloads -->
Current stable release: **[v2.0.0](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/tag/v2.0.0)** — [release notes](docs/RELEASE-2.0.0.md).
<!-- /release:downloads -->
'''
COMPONENTS = '''<!-- release:components -->
| Component | Stable version |
| --- | --- |
| cytv installer | 1.0.0 |
| Home | 1.1.0 |
| Home Helper | 0.6.19 |
| Root edition | 0.8.0 |
| Both edition Updaters | 0.4.0 |
| Android installer / versionCode | 0.6.0 / 20 |
<!-- /release:components -->
Historical evidence: [v1.3.0](docs/RELEASE-1.3.0.md).
'''


class ReadmeRelease(unittest.TestCase):
    def test_stale_download_notes_components_and_missing_sections_fail(self):
        self.assertTrue(hasattr(FLOW, 'validate_readme'), 'Release gate must validate README metadata')
        FLOW.validate_readme(README, VERSIONS, COMPONENTS)
        FLOW.validate_readme(README + COMPONENTS, VERSIONS, COMPONENTS)
        with self.assertRaisesRegex(ValueError, 'README.md'):
            FLOW.validate_readme(README + COMPONENTS.replace('1.1.0', '1.0.0'), VERSIONS, COMPONENTS)
        for before, after in [('v2.0.0', 'v1.3.0'), ('RELEASE-2.0.0.md', 'RELEASE-1.3.0.md'),
                              ('| 1.1.0 |', '| 1.0.0 |'), ('0.6.0 / 20', '0.6.0-preview / 19'),
                              ('<!-- release:downloads -->', ''),
                              ('<!-- /release:components -->', ''),
                              ('| Home Helper | 0.6.19 |', '')]:
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, 'README.md|COMPONENTS.md'):
                FLOW.validate_readme(README.replace(before, after), VERSIONS, COMPONENTS.replace(before, after))
        with self.assertRaisesRegex(ValueError, 'README'):
            FLOW.validate_readme(README + README, VERSIONS, COMPONENTS)

    def test_final_candidate_rejects_stale_readme_before_build_gate(self):
        from unittest.mock import patch
        plan = dict(schema=1, version='2.0.0', changes=[], excluded=[], acceptance='C3 checked')
        files = {'release-plan.json': json.dumps(plan), 'release-versions.json': json.dumps(VERSIONS),
                 'docs/COMPONENTS.md': COMPONENTS, 'docs/RELEASE-2.0.0.md': 'Release notes', 'README.md': README.replace('v2.0.0', 'v1.3.0')}
        pr = {'base': {'sha': 'a' * 40}, 'head': {'sha': 'b' * 40, 'ref': 'release/next',
                                                     'repo': {'full_name': FLOW.REPO}}}
        def read(commit, path, root):
            if commit == 'a' * 40:
                return json.dumps({**VERSIONS, 'release': '1.9.0'})
            return files[path]
        with patch.object(FLOW, 'read_at', side_effect=read), \
             patch.object(FLOW, 'merged_scope', return_value=(set(), [])):
            with self.assertRaisesRegex(ValueError, 'README'):
                FLOW.validate_candidate(pr)
            files['README.md'] = README
            self.assertEqual(FLOW.validate_candidate(pr), plan)

    def test_repository_readme_matches_committed_versions(self):
        self.assertTrue(hasattr(FLOW, 'validate_readme'), 'Release gate must validate README metadata')
        FLOW.validate_readme((ROOT / 'README.md').read_text(),
                             json.loads((ROOT / 'release-versions.json').read_text()),
                             (ROOT / 'docs/COMPONENTS.md').read_text())

    def test_candidate_preflight_reads_frozen_data_with_policy_from_main(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True).strip()

            def commit(message):
                git('add', '.')
                git('-c', 'commit.gpgsign=false', 'commit', '-m', message)
                return git('rev-parse', 'HEAD')

            def preflight(candidate):
                return subprocess.run(
                    [sys.executable, '-I', str(ROOT / 'scripts/check-candidate-readme.py'), candidate],
                    cwd=root, capture_output=True, text=True,
                )

            git('init', '-q', '-b', 'main')
            git('config', 'user.name', 'CI test')
            git('config', 'user.email', 'ci@example.invalid')
            (root / 'scripts').mkdir()
            policy_files = ('scripts/release-flow.py', 'scripts/release-inputs.py')
            for path in policy_files:
                (root / path).write_bytes((ROOT / path).read_bytes())
            main_ref = 'refs/remotes/origin/main'
            git('update-ref', main_ref, commit('main policy'))
            git('switch', '-q', '-c', 'release/next')
            for path in policy_files:
                (root / path).write_text('raise RuntimeError("loaded candidate policy")\n')
            readme = root / 'README.md'
            versions = root / 'release-versions.json'
            readme.write_text(README)
            components = root / 'docs/COMPONENTS.md'
            components.parent.mkdir()
            components.write_text(COMPONENTS.replace('Stable version', 'Version'))
            versions.write_text(json.dumps(VERSIONS))
            stale = commit('candidate README disagrees with main')
            components.write_text(COMPONENTS)
            valid = commit('candidate README matches main')
            readme.write_text('Uncommitted README')
            versions.write_text('{}')

            rejected = preflight(stale)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('docs/COMPONENTS.md release:components does not match', rejected.stderr)
            accepted = preflight(valid)
            self.assertEqual(accepted.returncode, 0, accepted.stderr)

            git('update-ref', '-d', main_ref)
            missing_main = preflight(valid)
            self.assertNotEqual(missing_main.returncode, 0)
            self.assertIn(main_ref, missing_main.stderr)

            git('update-ref', main_ref, valid)
            for path in policy_files:
                (root / path).unlink()
            git('update-ref', main_ref, commit('main lacks the validator'))
            missing_validator = preflight(valid)
            self.assertNotEqual(missing_validator.returncode, 0)
            self.assertIn('scripts/release-flow.py', missing_validator.stderr)
