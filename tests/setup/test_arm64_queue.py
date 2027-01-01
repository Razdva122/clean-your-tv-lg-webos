"""Simulate the GitHub queue and the binary transport without CI or a Mac."""
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import arm64_queue as queue

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'a' * 40
CREATED = '2026-12-29T16:58:52Z'
START = datetime.fromisoformat(CREATED.replace('Z', '+00:00')).timestamp()


class Actions:
    def __init__(self):
        repository = {'full_name': queue.REPO}
        self.run = dict(id=45, path='.github/workflows/cytv-arm64.yml', event='workflow_dispatch',
                        head_branch='release/next', repository=repository, head_repository=repository,
                        head_sha=SOURCE, run_attempt=1, display_title='ARM64 21-1 at ' + SOURCE,
                        status='in_progress', conclusion=None)
        self.job = dict(id=55, name='Native ARM64 (macos-15)', run_id=45, head_sha=SOURCE,
                        run_attempt=1, labels=['macos-15'], runner_id=0, runner_name='', steps=[],
                        status='queued', created_at=CREATED, started_at=CREATED, conclusion=None)
        self.elapsed = 0
        self.cancelled = []
        self.dispatches = []
        self.on_read = lambda: None
        self.on_cancel = lambda: self.finish('cancelled')
        self.worker = queue.Primary(SOURCE, '21-1', False, self)
        self.items = {'cli/cytv': b'cli', 'desktop/cytv-macos-arm64.zip': b'zip',
                      'catalog/launcher.ipk': b'launcher', 'catalog/helper.ipk': b'helper'}
        self.items['catalog/manifest.json'] = json.dumps({
            'schema': 1, 'files': {p[8:]: hashlib.sha256(b).hexdigest()
                                   for p, b in self.items.items() if p.startswith('catalog/')}}).encode()
        self.pack()

    def pack(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            for name, data in self.items.items():
                archive.writestr(name, data)
        self.data = buffer.getvalue()
        self.artifact = dict(id=87, name='arm64-21-1', expired=False, size_in_bytes=len(self.data),
                             workflow_run=dict(id=45, head_sha=SOURCE),
                             digest='sha256:' + hashlib.sha256(self.data).hexdigest())

    def finish(self, conclusion):
        self.job['completed_at'] = datetime.fromtimestamp(START + self.elapsed, timezone.utc).isoformat()
        if conclusion == 'success':
            self.job.update(runner_id=8, steps=[dict(status='completed', conclusion='success')])
        for record in (self.run, self.job):
            record.update(status='completed', conclusion=conclusion)

    def __call__(self, path, body=None, output=None):
        if path == 'actions/workflows/cytv-arm64.yml/dispatches':
            self.dispatches.append(body)
            return {'workflow_run_id': 45}
        if path == 'actions/runs/45':
            self.on_read()
            return dict(self.run)
        if path == 'actions/runs/45/attempts/1/jobs?per_page=100':
            return dict(total_count=1, jobs=[dict(self.job)])
        if path == 'actions/runs/45/cancel' and body == {}:
            self.cancelled.append(self.elapsed)
            self.on_cancel()
            return {}
        if path == 'actions/runs/45/artifacts?per_page=100':
            return dict(total_count=1, artifacts=[self.artifact])
        if path == 'actions/artifacts/87/zip':
            output.write_bytes(self.data)
            return
        raise AssertionError(path)

    def sleep(self, seconds):
        self.elapsed += seconds
        if self.elapsed > 950:
            raise AssertionError('Polling did not terminate')

    def route(self):
        return self.worker.route(lambda: START + self.elapsed, self.sleep)


class Routing(unittest.TestCase):
    def test_initial_read_waits_for_dispatch_metadata(self):
        actions = Actions()
        def publish():
            if actions.elapsed < 5:
                actions.run['display_title'] = ''
            actions.finish('success')
        actions.on_read = publish
        self.assertEqual(actions.route(), ('macos-15', 45))
        self.assertEqual(len(actions.dispatches), 1)
        self.assertEqual(actions.cancelled, [])

    def test_exactly_seven_minutes_and_only_cancel_the_unallocated_child(self):
        actions = Actions()
        actions.elapsed = 412
        self.assertEqual(actions.route(), ('macos-26', 45))
        self.assertEqual(actions.cancelled, [420])
        self.assertEqual(actions.dispatches, [dict(ref='release/next',
                         inputs=dict(source=SOURCE, parent='21-1', homebrew='false'))])

    def test_worker_must_have_finished_in_queue_after_threshold(self):
        actions = Actions()
        actions.elapsed = 419
        actions.finish('cancelled')
        with self.assertRaises(ValueError):
            actions.worker.verify(45, 'macos-26')
        actions.elapsed = 420
        actions.finish('cancelled')
        self.assertEqual(actions.worker.verify(45, 'macos-26'), 55)

    def test_a_transient_pending_state_does_not_count_as_allocation(self):
        actions = Actions()
        actions.on_read = lambda: actions.job.update(status='pending' if actions.elapsed < 10
                                                     else 'queued') if not actions.cancelled else None
        self.assertEqual(actions.route(), ('macos-26', 45))
        self.assertEqual(actions.cancelled, [420])

    def test_workflow_uses_shared_native_build_and_restricted_permissions(self):
        workflows = ROOT / '.github/workflows'
        parent = (workflows / 'cytv.yml').read_text()
        worker = (workflows / 'cytv-arm64.yml').read_text()
        action = (ROOT / '.github/actions/arm64-build/action.yml').read_text()
        gate = parent.split('  arm64-queue:\n', 1)[1].split('  arm64-delivery:\n', 1)[0]
        self.assertIn('actions: write', gate)
        self.assertEqual(parent.count('actions: write'), 1)
        self.assertIn("needs.scope.outputs.full == 'true'", gate)
        self.assertNotIn('actions: write', worker)
        self.assertIn('runs-on: macos-15', worker)
        self.assertIn("== 'macos-26' && 'macos-26' || 'ubuntu-latest'", parent)
        for workflow in (parent, worker):
            self.assertIn('uses: ./.github/actions/arm64-build', workflow)
        for command in ('python -m scripts.test_macos', 'python scripts/build-cytv.py --desktop --clean-install',
                        'lipo dist/cytv -verify_arch arm64', 'codesign --verify --deep --strict',
                        'python -m homebrew.transition.root --desktop-reference'):
            self.assertIn(command, action)

    def test_wait_for_terminal_cancellation(self):
        actions = Actions()
        actions.on_cancel = lambda: None
        actions.on_read = lambda: actions.finish('cancelled') if actions.elapsed >= 440 else None
        self.assertEqual(actions.route(), ('macos-26', 45))
        self.assertEqual(actions.elapsed, 440)
        self.assertEqual(actions.cancelled, [420])

    def test_poll_again_before_cancel_and_keep_a_late_assignment(self):
        for assignment in (dict(status='in_progress'), dict(runner_name='allocated'),
                           dict(runner_id=8), dict(steps=[dict(status='in_progress')])):
            actions = Actions()
            def update():
                if actions.elapsed == 420:
                    actions.on_read = assigned
            def assigned():
                actions.job.update(assignment)
                if actions.elapsed >= 480:
                    actions.finish('success')
            actions.on_read = update
            self.assertEqual(actions.route(), ('macos-15', 45))
            self.assertEqual(actions.cancelled, [])

    def test_external_cancel_failure_and_assignment_race_cannot_trigger_reserve(self):
        for conclusion in ('cancelled', 'failure', 'timed_out', 'skipped'):
            actions = Actions()
            actions.finish(conclusion)
            with self.assertRaises(ValueError):
                actions.route()
            self.assertEqual(actions.cancelled, [])
        actions = Actions()
        def raced():
            actions.job.update(runner_id=9)
            actions.finish('cancelled')
        actions.on_cancel = raced
        with self.assertRaises(ValueError):
            actions.route()

    def test_wrong_workflow_source_binding_attempt_or_job_never_cancelled(self):
        for field, value in [('event', 'push'), ('path', 'other'), ('head_branch', 'main'),
                             ('display_title', 'another parent'), ('id', 10), ('run_attempt', 2),
                             ('head_sha', 'b' * 40), ('head_repository', {'full_name': 'fork'})]:
            actions = Actions()
            actions.run[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                actions.route()
            self.assertEqual(actions.cancelled, [])
        for field, value in [('run_id', 10), ('run_attempt', 2), ('labels', ['self-hosted']),
                             ('name', 'Linux'), ('head_sha', 'b' * 40)]:
            actions = Actions()
            actions.job[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                actions.route()
            self.assertEqual(actions.cancelled, [])

    def test_transfer_validates_digest_identity_and_archive_boundaries(self):
        for field, value in [('expired', True), ('name', 'arm64-21-2'), ('id', 0),
                             ('digest', 'sha256:' + '0' * 64), ('size_in_bytes', 1),
                             ('workflow_run', dict(id=45, head_sha='b' * 40))]:
            actions = Actions()
            actions.finish('success')
            actions.artifact[field] = value
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                actions.worker.receive(45, Path(tmp) / 'delivery')
        for member in ('catalog/../escape', '/absolute', 'other/tool', 'cli/other',
                       'homebrew/payload.json', 'catalog/./folder', 'catalog/a\\b'):
            actions = Actions()
            actions.finish('success')
            actions.items[member] = b'extra'
            actions.pack()
            with self.subTest(member=member), tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                actions.worker.receive(45, Path(tmp) / 'delivery')

    def test_both_paths_verify_the_same_inventory_and_bind_attempts(self):
        for image in ('macos-15', 'macos-26'):
            for damage in (None, 'reference', 'missing', 'attempt', 'homebrew', 'selected'):
                actions = Actions()
                actions.elapsed = 425
                actions.finish('success' if image == 'macos-15' else 'cancelled')
                if damage == 'selected':
                    actions.items['homebrew/payload.json'] = b'{}'
                if damage == 'reference':
                    actions.items['catalog/helper.ipk'] = b'changed'
                if damage == 'missing':
                    del actions.items['cli/cytv']
                actions.pack()
                env = dict(GITHUB_REPOSITORY=queue.REPO, GITHUB_REF='refs/heads/release/next',
                           GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_SHA=SOURCE, GITHUB_RUN_ID='21',
                           GITHUB_RUN_ATTEMPT='2', ARM_OWNER='21-3' if damage == 'attempt' else '21-1',
                           ARM_IMAGE=image, ARM_CHILD='45', HOMEBREW_REQUIRED='true' if damage in ('homebrew', 'selected') else 'false')
                with self.subTest(image=image, damage=damage), tempfile.TemporaryDirectory() as tmp, \
                        patch.dict(os.environ, env), patch.object(queue, 'Primary', return_value=actions.worker), \
                        patch.object(queue.subprocess, 'check_output', return_value=SOURCE):
                    before = Path.cwd()
                    try:
                        os.chdir(tmp)
                        actions.worker.homebrew = damage in ('homebrew', 'selected')
                        if image == 'macos-26':
                            for name, data in actions.items.items():
                                path = Path('build/arm64') / name
                                path.parent.mkdir(parents=True, exist_ok=True)
                                path.write_bytes(data)
                        if damage and damage != 'selected':
                            with self.assertRaises(ValueError):
                                queue.main('deliver')
                            continue
                        queue.main('deliver')
                        record = json.loads(Path('build/arm64-receipt.json').read_text())
                        self.assertEqual(record['parent'], '21-2')
                        self.assertEqual(record['route'], '21-1')
                        self.assertEqual(record['image'], image)
                        self.assertEqual(record['files'], {p: hashlib.sha256(b).hexdigest()
                                                          for p, b in actions.items.items()})
                    finally:
                        os.chdir(before)

    def test_approval_requires_either_direct_or_routed_delivery(self):
        flow = runpy.run_path(str(ROOT / 'scripts/release-flow.py'))
        validate = flow['validate_build_jobs']
        direct = dict(name=flow['DIRECT_ARM64'], conclusion='success')
        run = dict(id=21, head_sha=SOURCE, run_attempt=2, event='workflow_dispatch')
        route = dict(name=flow['ARM64_ROUTE'], conclusion='success', status='completed',
                     run_id=21, head_sha=SOURCE, run_attempt=1, labels=['ubuntu-latest'])
        base = [dict(name=name, conclusion='success') for name in flow['BUILD_JOBS'] - {direct['name']}]
        validate(base + [direct, dict(route, conclusion='skipped')])
        for name in flow['ARM64_DELIVERIES']:
            native = dict(route, name=name, run_attempt=2,
                          labels=['macos-26'] if 'macos-26' in name else ['ubuntu-latest'])
            validate(base + [route, native], run)
            for change in (dict(labels=['macos-15']), dict(run_attempt=3), dict(head_sha='b' * 40),
                           dict(run_id=22), dict(status='queued')):
                with self.assertRaises(ValueError):
                    validate(base + [route, dict(native, **change)], run)
            for tail in ([route], [native], [route, native, native], [direct, route, native],
                         [dict(route, conclusion='failure'), native], [route, dict(native, conclusion='skipped')]):
                with self.assertRaises(ValueError):
                    validate(base + tail, run)
