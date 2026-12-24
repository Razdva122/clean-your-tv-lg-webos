from pathlib import Path
import importlib.util
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


flow = module('flow_reuse', 'scripts/release-flow.py')
release = module('assembly_reuse', 'scripts/assemble-release.py')


class CandidateReuse(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'CI test')
        self.git('config', 'user.email', 'ci@example.invalid')
        (self.root / 'product').write_text('base')
        (self.root / 'release-plan.json').write_text('{}')
        versions = {'release': '1.0.4', 'home': '1.3.8', 'helper': '0.6.18',
                    'cytv': '0.2.16', 'root': '0.1.12', 'updater': '0.1.6',
                    'android': '0.1.7', 'android_version_code': 8}
        (self.root / 'release-versions.json').write_text(json.dumps(versions))
        base = self.commit('base')
        self.git('update-ref', 'refs/remotes/origin/main', base)
        self.git('checkout', '-b', 'release/next')
        (self.root / 'product').write_text('candidate')
        self.source = self.commit('built source')
        self.run = {'id': 42, 'run_attempt': 1, 'status': 'completed', 'conclusion': 'success',
                    'head_sha': self.source, 'head_branch': 'release/next', 'event': 'workflow_dispatch',
                    'path': '.github/workflows/cytv.yml', 'html_url': 'https://example.invalid/build/42',
                    'head_repository': {'full_name': flow.REPO}}
        self.plan = {'schema': 1, 'version': '1.0.4', 'changes': [], 'excluded': [],
                     'acceptance': 'Current acceptance', 'acceptance_build': '42:1',
                     'build': {'run_id': 42, 'attempt': 1, 'source': self.source}}
        self.write_plan()
        self.head = self.commit('acceptance record')
        self.jobs = [{'name': name, 'conclusion': 'success'} for name in flow.BUILD_JOBS]

    def prepare_candidate_record(self):
        self.record_pr = {'number': 7, 'state': 'open', 'base': {'ref': 'main'},
                          'head': {'sha': self.head, 'ref': 'release/next', 'repo': {'full_name': flow.REPO}},
                          'body': 'Original human text\n\n' + flow.replace_record('', 'old record')}
        self.record_writes = []

    def record_api(self, path, *, method='GET', data=None):
        if path == 'commits/release%2Fnext':
            return {'sha': self.head}
        if path.startswith('pulls?'):
            return [self.record_pr.copy()]
        if path == 'pulls/7' and method == 'GET':
            return self.record_pr.copy()
        if path == 'pulls/7' and method == 'PATCH':
            self.record_writes.append(data)
            self.record_pr.update(data)
            return self.record_pr.copy()
        raise AssertionError((path, method))

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True, stderr=subprocess.DEVNULL).strip()

    def write_plan(self):
        (self.root / 'release-plan.json').write_text(json.dumps(self.plan))

    def commit(self, message):
        self.git('add', '.')
        self.git('commit', '-m', message)
        return self.git('rev-parse', 'HEAD')

    def api(self, path, **kwargs):
        if path == 'actions/runs/42':
            return self.run
        if path.startswith('actions/runs/42/jobs?'):
            return self.jobs if kwargs.get('pages') else {'jobs': self.jobs}
        raise AssertionError(path)

    def resolve(self):
        self.assertTrue(hasattr(flow, 'resolve_candidate_build'), 'Shared non-polling resolver is required')
        return flow.resolve_candidate_build(self.head, self.root, provider=self.api)

    def test_pin_reuses_trusted_pre_acceptance_build(self):
        self.assertEqual(self.resolve(), self.run)

    def test_wrong_source_fork_workflow_and_incomplete_jobs_are_rejected(self):
        original = self.run.copy()
        for change in ({'head_sha': 'b' * 40}, {'event': 'pull_request'}, {'path': '.github/workflows/evil.yml'},
                       {'head_repository': {'full_name': 'someone/fork'}}, {'conclusion': 'failure'}):
            self.run = {**original, **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.resolve()
        self.run = original
        self.jobs.pop()
        with self.assertRaises(ValueError):
            self.resolve()

    def test_source_change_invalidates_pin_before_reuse(self):
        (self.root / 'product').write_text('new code')
        self.head = self.commit('code after acceptance')
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.resolve()

    def test_running_build_is_pending_without_sleep(self):
        self.assertTrue(hasattr(flow, 'PendingBuild'), 'Pending builds must not be failed or polled')
        self.run['status'] = 'in_progress'
        self.run['conclusion'] = None
        with self.assertRaises(flow.PendingBuild):
            self.resolve()

    def test_publication_accepts_pin_but_still_requires_exact_merge_tree(self):
        self.git('checkout', 'main')
        self.git('merge', '--no-ff', 'release/next', '-m', 'release')
        merged = self.git('rev-parse', 'HEAD')
        release.validate_build_run(self.run, merged, root=self.root)
        (self.root / 'README.md').write_text('unreviewed merge change')
        self.git('add', '.')
        self.git('commit', '--amend', '--no-edit')
        with self.assertRaisesRegex(ValueError, 'tree'):
            release.validate_build_run(self.run, self.git('rev-parse', 'HEAD'), root=self.root)

    def test_policy_completion_refreshes_pending_and_success_without_polling(self):
        pr = {'number': 7, 'state': 'open', 'base': {'ref': 'main'}, 'head': {'sha': self.head}}
        states = []
        def provider(path, **kwargs):
            if path.startswith('pulls?'):
                return [pr]
            if path == 'pulls/7':
                return pr
            if path.startswith('statuses/'):
                states.append(kwargs['data']['state'])
                return {}
            raise AssertionError(path)
        with patch.object(flow, 'api', side_effect=provider), patch.object(flow, 'git'), patch.dict(flow.os.environ, GITHUB_RUN_ID='99'):
            with patch.object(flow, 'check_pr', side_effect=flow.PendingBuild('running')):
                flow.refresh_policy({'workflow_run': self.run})
            self.assertEqual(states, ['pending', 'pending'])
            with patch.object(flow, 'check_pr'):
                flow.refresh_policy({'workflow_run': self.run})
            self.assertEqual(states[-2:], ['pending', 'success'])
            with patch.object(flow, 'check_pr', side_effect=ValueError('invalid inventory')):
                flow.refresh_policy({'pull_request': pr})
            self.assertEqual(states[-2:], ['pending', 'failure'])
            with patch.object(flow, 'check_pr', side_effect=RuntimeError('infrastructure failure')), self.assertRaises(RuntimeError):
                flow.refresh_policy({'pull_request': pr})
            self.assertEqual(states[-1], 'pending')
            prior = states.copy()
            flow.refresh_policy({'workflow_run': {**self.run, 'head_repository': {'full_name': 'someone/fork'}}})
            self.assertEqual(states, prior)


    def test_closed_pr_refresh_does_not_overwrite_shared_sha_gate(self):
        # Commit contexts are shared with any open PR at this same SHA.
        pr = {'number': 7, 'state': 'closed', 'base': {'ref': 'main'}, 'head': {'sha': self.head}}
        with patch.object(flow, 'api', return_value=pr) as api, \
             patch.object(flow, 'git') as git, patch.object(flow, 'check_pr') as check:
            flow.refresh_policy({'pull_request': pr})
        self.assertEqual(api.call_count, 1)
        git.assert_not_called()
        check.assert_not_called()

    def test_signal_resolves_current_pr_from_server_without_fork_associations(self):
        head = {'sha': self.head, 'ref': 'feature', 'repo': {'id': 42}}
        pr = {'number': 7, 'state': 'open', 'base': {'ref': 'release/next'}, 'head': head}
        decoy = dict(pr, number=8, head=dict(head, repo={'id': 99}))
        signal = {'path': '.github/workflows/pr-policy-signal.yml', 'event': 'pull_request',
                  'head_sha': self.head, 'head_branch': 'feature', 'head_repository': {'id': 42},
                  'pull_requests': []}
        writes = []
        def provider(path, **kwargs):
            if path.startswith('pulls?'):
                self.assertTrue(kwargs['pages'])
                return [pr, decoy]
            if path == 'pulls/7':
                return pr
            if path.startswith('statuses/'):
                writes.append(kwargs['data'])
                return {}
            raise AssertionError(path)
        with patch.object(flow, 'api', side_effect=provider), patch.object(flow, 'git'), \
                patch.dict(flow.os.environ, GITHUB_RUN_ID='99'):
            flow.refresh_policy({'workflow_run': signal})
            self.assertEqual([(row['context'], row['state']) for row in writes],
                             [('Integration policy', 'pending'), ('Integration policy', 'success')])
            writes.clear()
            flow.refresh_policy({'workflow_run': dict(signal, head_sha='b' * 40)})
            flow.refresh_policy({'workflow_run': dict(signal, event='push')})
            self.assertEqual(writes, [])

    def test_manual_policy_dispatch_and_pr_edits_do_not_publish_stale_success(self):
        pr = {'number': 7, 'state': 'open', 'title': 'change', 'body': '',
              'base': {'ref': 'release/next'}, 'head': {'sha': self.head}}
        event = {'ref': 'refs/heads/main', 'inputs': {'pr_number': '7'}}
        for updated in (dict(pr, body='edited'), dict(pr, base=dict(pr['base'], sha='b' * 40))):
            with self.subTest(updated=updated), \
                    patch.object(flow, 'api', side_effect=[pr, {}, updated]) as api, \
                    patch.object(flow, 'git'), patch.dict(flow.os.environ, GITHUB_RUN_ID='99'):
                flow.refresh_policy(event)
                self.assertEqual([call.kwargs['data']['state'] for call in api.call_args_list
                                  if call.args[0].startswith('statuses/')], ['pending'])
        with patch.object(flow, 'api') as api:
            with self.assertRaises(ValueError):
                flow.refresh_policy(dict(event, ref='refs/heads/feature'))
            api.assert_not_called()

    def test_unsupported_target_cannot_overwrite_release_status_for_shared_sha(self):
        head = {'sha': self.head, 'ref': 'release/next', 'repo': {'id': 42}}
        candidate = {'number': 7, 'state': 'open', 'base': {'ref': 'main'}, 'head': head}
        other = dict(candidate, number=8, base={'ref': 'other'})
        signal = {'path': '.github/workflows/pr-policy-signal.yml', 'event': 'pull_request',
                  'head_sha': self.head, 'head_branch': 'release/next', 'head_repository': {'id': 42}}
        writes = []
        def provider(path, **kwargs):
            if path.startswith('pulls?'):
                return [candidate, other]
            if path.startswith('statuses/'):
                writes.append(kwargs['data'])
                return {}
            return {'pulls/7': candidate, 'pulls/8': other}[path]
        def check(event):
            if event['pull_request']['number'] == 8:
                raise ValueError('unsupported target')
        with patch.object(flow, 'api', side_effect=provider), patch.object(flow, 'git'), \
                patch.object(flow, 'check_pr', side_effect=check), patch.dict(flow.os.environ, GITHUB_RUN_ID='99'):
            flow.refresh_policy({'workflow_run': signal})
        self.assertEqual([(row['context'], row['state']) for row in writes], [
            ('Release policy', 'pending'), ('Release policy', 'success'),
            ('PR routing policy', 'pending'), ('PR routing policy', 'failure')])

    def test_policy_workflows_separate_signal_and_trusted_dispatch(self):
        policy = (ROOT / '.github/workflows/release-policy.yml').read_text()
        signal = (ROOT / '.github/workflows/pr-policy-signal.yml').read_text()
        self.assertNotIn('pull_request_target', policy)
        self.assertIn('workflow_dispatch:', policy)
        self.assertIn('ref: main', policy)
        self.assertIn('pull_request:', signal)
        self.assertIn('permissions: {}', signal)
        self.assertNotIn('checkout', signal)
        self.assertNotIn('secrets.', signal)

    def test_jobs_api_pagination_extracts_jobs_from_object_pages(self):
        raw = json.dumps([{'total_count': 2, 'jobs': [{'name': 'first'}]},
                          {'total_count': 2, 'jobs': [{'name': 'second'}]}]).encode()
        with patch.object(flow.subprocess, 'check_output', return_value=raw):
            self.assertEqual(flow.api('actions/runs/42/jobs', pages=True), [{'name': 'first'}, {'name': 'second'}])
        with patch.object(release.subprocess, 'check_output', return_value=raw):
            self.assertEqual(release.github('actions/runs/42/jobs', pages=True), [{'name': 'first'}, {'name': 'second'}])


    def test_repin_resets_old_acceptance_and_requires_new_binding(self):
        self.plan.update(acceptance='Passed on old bytes', acceptance_build='42:1')
        self.write_plan()
        self.commit('old acceptance')
        self.run['run_attempt'] = 2
        with patch.object(flow, 'api', side_effect=self.api):
            flow.pin_build(42, self.root)
        plan = json.loads((self.root / 'release-plan.json').read_text())
        self.assertEqual(plan['acceptance'], '')
        self.assertNotIn('acceptance_build', plan)

    def test_rerun_after_acceptance_invalidates_selected_attempt(self):
        self.run['run_attempt'] = 2
        with self.assertRaisesRegex(ValueError, 'attempt'):
            self.resolve()


    def test_pin_command_records_only_a_complete_compatible_build(self):
        self.assertTrue(hasattr(flow, 'pin_build'), 'Validated build pin command is required')
        with patch.object(flow, 'api', side_effect=self.api):
            flow.pin_build(42, self.root)
        self.assertEqual(json.loads((self.root / 'release-plan.json').read_text())['build'], self.plan['build'])
        (self.root / 'product').write_text('new code')
        self.commit('unbuilt code')
        with patch.object(flow, 'api', side_effect=self.api), self.assertRaisesRegex(ValueError, 'inputs'):
            flow.pin_build(42, self.root)


    def test_pr_record_replaces_only_generated_block(self):
        self.assertTrue(hasattr(flow, 'replace_record'), 'Idempotent candidate record rendering is required')
        original = 'Human acceptance: observed controls.\n\n' + flow.replace_record('', 'old') + '\nHuman limitation: cold boot untested.\n'
        updated = flow.replace_record(original, 'new')
        self.assertIn('Human acceptance: observed controls.', updated)
        self.assertIn('Human limitation: cold boot untested.', updated)
        self.assertNotIn('\nold\n', updated)
        self.assertEqual(flow.replace_record(updated, 'new'), updated)

    def test_appending_first_record_preserves_human_trailing_whitespace(self):
        original = 'Human notes\n\n  '
        self.assertTrue(flow.replace_record(original, 'record').startswith(original + '\n\n'))

    def test_refresh_updates_only_generated_record_including_current_pin(self):
        self.prepare_candidate_record()
        before = 'Human edit after candidate lookup.\n\n'
        after = '\n\nHuman constraints.  \n'

        def github(path, **kwargs):
            response = self.record_api(path, **kwargs)
            if path.startswith('pulls?'):
                self.record_pr['body'] = before + flow.replace_record('', 'old record').rstrip() + after
            return response

        self.plan['acceptance'] = 'Uncommitted acceptance'
        self.write_plan()
        with patch.object(flow, 'api', side_effect=github):
            flow.maintain_candidate(self.root, automatic=True)
        self.assertEqual(len(self.record_writes), 1)
        self.assertEqual(set(self.record_writes[0]), {'body'})
        body = self.record_writes[0]['body']
        self.assertEqual(body.split(flow.RECORD_START)[0], before)
        self.assertEqual(body.split(flow.RECORD_END)[1], after)
        self.assertNotIn('old record', body)
        self.assertIn('Selected build: [42]', body)
        self.assertIn('attempt 1', body)
        self.assertIn('Recorded acceptance: Current acceptance', body)

        with patch.object(flow, 'api', side_effect=self.record_api):
            flow.sync_record(self.root)
        self.assertEqual(len(self.record_writes), 1)

    def test_refresh_fails_current_stale_pin_without_writes(self):
        self.prepare_candidate_record()
        (self.root / 'product').write_text('guarded input changed after pin')
        self.head = self.commit('guarded change')
        self.record_pr['head']['sha'] = self.head
        with patch.object(flow, 'api', side_effect=self.record_api), \
             self.assertRaisesRegex(ValueError, 'Candidate build inputs changed; rebuild required: product'):
            flow.maintain_candidate(self.root, automatic=True)
        self.assertEqual(self.record_writes, [])

    def test_refresh_becomes_noop_if_branch_advances_before_pr_write(self):
        self.prepare_candidate_record()

        def github(path, **kwargs):
            response = self.record_api(path, **kwargs)
            if path.startswith('pulls?'):
                self.head = 'f' * 40
                self.record_pr['head']['sha'] = self.head
            return response

        with patch.object(flow, 'api', side_effect=github):
            flow.maintain_candidate(self.root, automatic=True)
        self.assertEqual(self.record_writes, [])

    def test_superseded_refresh_does_not_fail_on_an_obsolete_guarded_pin(self):
        self.prepare_candidate_record()
        (self.root / 'product').write_text('guarded input changed after pin')
        self.head = self.commit('guarded change')
        self.record_pr['head']['sha'] = self.head

        def github(path, **kwargs):
            response = self.record_api(path, **kwargs)
            if path.startswith('pulls?'):
                self.head = 'f' * 40
            return response

        with patch.object(flow, 'api', side_effect=github):
            flow.maintain_candidate(self.root, automatic=True)
        self.assertEqual(self.record_writes, [])


if __name__ == '__main__':
    unittest.main()
