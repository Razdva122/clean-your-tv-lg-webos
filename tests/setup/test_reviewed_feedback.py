"""Exercise the reviewed feedback gate against real Git objects without GitHub writes."""
import json
import os
import plistlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
GATE = runpy.run_path(str(ROOT / 'scripts/reviewed-feedback.py'))
OWNER, REPO, REF = (GATE[key] for key in ('OWNER', 'REPO', 'REF'))


class Feedback(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', *args], stderr=subprocess.PIPE).decode().strip()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'user.name', 'Fixture')
        Path('scripts').mkdir()
        Path('scripts/ci-scope.py').write_bytes((ROOT / 'scripts/ci-scope.py').read_bytes())
        Path('scripts/ci-test-membership.txt').write_bytes((ROOT / 'scripts/ci-test-membership.txt').read_bytes())
        Path('release-plan.json').write_text('{"version": null}')
        Path('release-versions.json').write_text('{"release": "1.34.0"}')
        self.git('add', '.')
        self.git('commit', '-qm', 'source')
        self.git('update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.path = Path('.github/feedback/1.34.1200.json')
        self.path.parent.mkdir(parents=True)

    def request(self, extra=False, **fields):
        source = self.git('rev-parse', 'HEAD')
        record = dict({'source': source, 'platform': 'macos-arm64'}, **fields)
        self.path.write_text(json.dumps(record) + '\n')
        if extra:
            Path('product').write_text('unreviewed')
        self.git('add', '.')
        tree = self.git('write-tree')
        head = self.git('commit-tree', tree, '-p', source, '-m', 'request')
        merge = self.git('commit-tree', tree, '-p', source, '-p', head, '-m', 'merge')
        self.git('restore', '--staged', '.')
        self.env = dict(GITHUB_EVENT_NAME='push', GITHUB_RUN_ATTEMPT='1', GITHUB_REF=REF,
                        GITHUB_ACTOR_ID=str(OWNER), GITHUB_REPOSITORY=REPO, GITHUB_SHA=merge)
        self.event = dict(before=source, after=merge, ref=REF, sender={'id': OWNER},
                          repository=dict(full_name=REPO, owner={'id': OWNER}),
                          created=False, deleted=False, forced=False)
        repo = dict(full_name=REPO)
        self.pr = dict(number=42, merged=True, merge_commit_sha=merge, merged_by={'id': OWNER},
                       head=dict(sha=head, repo=repo), base=dict(ref='release/next', repo=repo))

    def verify(self, read=None):
        def lookup(path):
            if path == 'commits/' + self.event['after'] + '/pulls':
                return [self.pr]
            self.assertEqual(path, 'pulls/42')
            return self.pr
        return GATE['verify'](self.env, self.event, read or lookup)

    def test_exact_parent_and_original_attempt_only(self):
        self.request()
        self.assertEqual(self.verify(), (self.event['before'], '1.34.1200'))
        for name, value in [('GITHUB_RUN_ATTEMPT', '2'), ('GITHUB_REF', 'refs/heads/main'),
                            ('GITHUB_ACTOR_ID', '1'), ('GITHUB_EVENT_NAME', 'workflow_dispatch'),
                            ('GITHUB_SHA', 'f' * 40), ('GITHUB_REPOSITORY', 'other/fork')]:
            previous = self.env[name]
            self.env[name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify()
            self.env[name] = previous
        self.event['sender']['id'] = 1
        with self.assertRaises(ValueError):
            self.verify()
        self.event['sender']['id'] = OWNER
        self.event['forced'] = True
        with self.assertRaises(ValueError):
            self.verify()

    def test_reject_other_sources_platforms_inputs_and_product_changes(self):
        for fields in [dict(source='f' * 40), dict(platform='windows'), dict(full_candidate=True),
                       dict(ref='main'), dict(extra=True)]:
            self.request(**fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.verify()

    def test_reject_missing_permission_missing_pr_or_wrong_merger(self):
        self.request()
        def denied(path):
            raise PermissionError('403')
        with self.assertRaises(PermissionError):
            self.verify(denied)
        with self.assertRaises(ValueError):
            self.verify(lambda path: [])
        self.pr['merged_by']['id'] = 1
        with self.assertRaises(ValueError):
            self.verify()

    def test_deleted_version_cannot_be_replayed(self):
        self.request()
        self.git('checkout', '--detach', '-f', self.event['after'])
        self.git('rm', str(self.path))
        self.git('commit', '-qm', 'remove request')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.request()
        with self.assertRaises(ValueError):
            self.verify()

    @unittest.skipIf(os.name == 'nt', 'GitHub request job runs on Ubuntu')
    def test_action_entrypoint_with_fixture_api(self):
        self.request()
        Path('event.json').write_text(json.dumps(self.event))
        Path('pr.json').write_text(json.dumps(self.pr))
        Path('gh').write_text(
            '#!/bin/sh\nset -eu\n'
            'case "$2" in\n'
            '  */commits/*/pulls) echo "["; cat pr.json; echo "]" ;;\n'
            '  */pulls/42) cat pr.json ;;\n'
            '  *) exit 1 ;;\nesac\n')
        Path('gh').chmod(0o755)
        env = dict(os.environ, **self.env, GITHUB_EVENT_PATH='event.json', GITHUB_OUTPUT='out',
                   PATH=str(Path.cwd()) + os.pathsep + os.environ['PATH'])
        command = [sys.executable, '-I', str(ROOT / 'scripts/reviewed-feedback.py')]
        subprocess.run(command, env=env, check=True)
        self.assertEqual(Path('out').read_text(), f"source={self.event['before']}\nversion=1.34.1200\n")
        Path('out').unlink()
        Path('gh').write_text('#!/bin/sh\nexit 1\n')
        self.assertNotEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)
        self.assertFalse(Path('out').exists())

    def test_feedback_identity_survives_plist_round_trip(self):
        mac = runpy.run_path(str(ROOT / 'scripts/feedback-macos.py'))
        bundle = Path('cytv.app')
        (bundle / 'Contents').mkdir(parents=True)
        path = bundle / 'Contents/Info.plist'
        builds = set()
        for version in ('1.34.1142', '1.34.1144'):
            path.write_bytes(plistlib.dumps(dict(CFBundleShortVersionString='0.28.0',
                                                CFBundleVersion='0.28.0', Other='untouched')))
            fields = mac['identity'](version, 'a' * 40)
            component = mac['stamp'](bundle, fields)
            self.assertEqual(component, '0.28.0')
            mac['check'](bundle, fields, component)
            info = plistlib.loads(path.read_bytes())
            self.assertEqual(info['Other'], 'untouched')
            self.assertEqual(info['CFBundleShortVersionString'], version)
            builds.add(info['CFBundleVersion'])
            with self.assertRaises(ValueError):
                mac['check'](bundle, mac['identity'](version, 'b' * 40), component)
            with self.assertRaises(ValueError):
                mac['stamp'](bundle, fields)
        self.assertEqual(builds, {'134.11.42', '134.11.44'})
        for version in ('01.34.1142', '1.34.12345', '1.123.1'):
            with self.assertRaises(ValueError):
                mac['identity'](version, 'a' * 40)

    @unittest.skipUnless(sys.platform == 'darwin', 'Requires Apple lipo and clang')
    def test_native_lipo_accepts_arm64_and_rejects_intel_only(self):
        verify = runpy.run_path(str(ROOT / 'scripts/feedback-macos.py'))['verify_arm64']
        for arch in ('arm64', 'x86_64'):
            obj = Path.cwd() / (arch + ' fixture.o')
            subprocess.run(['xcrun', 'clang', '-arch', arch, '-x', 'c', '-c', '-', '-o', obj],
                           input=b'int fixture;', check=True)
            if arch == 'arm64':
                verify(obj)
            else:
                with self.assertRaises(subprocess.CalledProcessError):
                    verify(obj)

    def test_feedback_zip_is_verified_after_repack(self):
        mac = runpy.run_path(str(ROOT / 'scripts/feedback-macos.py'))
        Path('dist').mkdir()
        archive = Path('dist/cytv-macos-arm64.zip')
        name = 'cytv.app/Contents/Info.plist'
        original = plistlib.dumps(dict(CFBundleShortVersionString='0.28.0', CFBundleVersion='0.28.0'))
        with zipfile.ZipFile(archive, 'w') as output:
            output.writestr(name, original)
        calls = []

        def simulate(command, **options):
            self.assertTrue(options['check'])
            if command[0] == 'lipo':
                executable = command[1]
                self.assertEqual(executable.parts[-5:], ('verified', 'cytv.app', 'Contents', 'MacOS', 'cytv'))
                self.assertEqual(command[2:], ['-verify_arch', 'arm64'])
            calls.append('lipo' if command[0] == 'lipo' else command[1])
            if command[:2] == ['ditto', '-x']:
                with zipfile.ZipFile(command[-2]) as source:
                    source.extract(name, command[-1])
            if command[:2] == ['ditto', '-c']:
                with zipfile.ZipFile(command[-1], 'w') as output:
                    output.write(command[-2].parent / name, name)

        with patch.object(subprocess, 'run', side_effect=simulate):
            mac['package']('1.34.1142', 'a' * 40)
        with zipfile.ZipFile(archive) as result:
            info = plistlib.loads(result.read(name))
        self.assertEqual(info['CFBundleShortVersionString'], '1.34.1142')
        self.assertEqual(info['CYTVFeedbackSource'], 'a' * 40)
        self.assertEqual(calls, ['-x', '--force', '-c', '-x', '--verify', 'lipo',
                                 '--check-payload', '--check-runtime', '--smoke-test'])

    def test_workflow_uses_draft_validation_and_fresh_desktop_checks(self):
        workflow = (ROOT / '.github/workflows/reviewed-feedback.yml').read_text()
        normal = (ROOT / '.github/workflows/cytv.yml').read_text()
        for step in ('npm ci --ignore-scripts --no-audit --no-fund',
                     'python -m pip install -r cytv/build-requirements.txt',
                     'python scripts/test-shard.py -s tests/cytv -v',
                     'python scripts/build-cytv.py --desktop'):
            self.assertIn(step, normal)
            self.assertIn(step, workflow)
        for required in ('branches: [release/next]', 'uses: ./.github/workflows/tests.yml',
                         'full_suite: false', 'python -I scripts/feedback-macos.py', "needs.validation.result == 'success'",
                         'ref: ${{ needs.request.outputs.source }}', 'test "$GITHUB_RUN_ATTEMPT" = 1'):
            self.assertIn(required, workflow)
        for forbidden in (': write', 'secrets.', 'workflow_dispatch', 'full_candidate', 'continue-on-error'):
            self.assertNotIn(forbidden, workflow)
