"""Route one frozen ARM64 build. Only the queue job has Actions write access."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile

REPO = 'Razdva122/clean-your-tv-lg-webos'
BRANCH = 'release/next'
WORKFLOW = 'cytv-arm64.yml'
PRIMARY = 'macos-15'
RESERVE = 'macos-26'
QUEUE_LIMIT = 7 * 60
MAX_TRANSFER = 2 * 1024**3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def positive(value):
    return type(value) is int and value > 0


def api(path, body=None, *, output=None):
    command = ['gh', 'api', '-H', 'X-GitHub-Api-Version: 2026-03-10', f'repos/{REPO}/{path}']
    data = None
    if body is not None:
        command.extend(['--method', 'POST', '--input', '-'])
        data = json.dumps(body).encode()
    # Do not repeat a dispatch or cancellation if its response is lost.
    for attempt in range(3):
        try:
            if output is not None:
                with output.open('wb') as stream:
                    subprocess.run(command, check=True, stdout=stream, timeout=300)
                return
            raw = subprocess.check_output(command, input=data, timeout=30)
            return json.loads(raw) if raw else {}
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if body is not None or attempt == 2:
                raise
            time.sleep(3)


class Primary:
    def __init__(self, source, parent, homebrew, request=api):
        require(re.fullmatch('[a-f0-9]{40}', source) and re.fullmatch('[1-9][0-9]*-[1-9][0-9]*', parent),
                'Invalid frozen identity')
        self.source, self.parent, self.homebrew, self.request = source, parent, homebrew, request

    def snapshot(self, child):
        run = self.request(f'actions/runs/{child}')
        require(run['id'] == child and run['path'] == '.github/workflows/' + WORKFLOW
                and run['event'] == 'workflow_dispatch' and run['head_branch'] == BRANCH
                and run['repository']['full_name'] == run['head_repository']['full_name'] == REPO
                and run['head_sha'] == self.source and run['run_attempt'] == 1
                and run['display_title'] == f'ARM64 {self.parent} at {self.source}',
                'Unexpected ARM64 worker run, source or attempt')
        page = self.request(f'actions/runs/{child}/attempts/1/jobs?per_page=100')
        require(page['total_count'] == len(page['jobs']) <= 1, 'Ambiguous ARM64 worker jobs')
        if not page['jobs']:
            require(run['status'] != 'completed', 'Missing ARM64 worker job')
            return run, None
        job = page['jobs'][0]
        require(positive(job['id']) and job['name'] == 'Native ARM64 (macos-15)'
                and job['run_id'] == child and job['run_attempt'] == 1
                and job['head_sha'] == self.source and job['labels'] == [PRIMARY],
                'Unexpected native worker identity')
        return run, job

    @staticmethod
    def unassigned(job):
        # Even unallocated cancelled jobs can have started_at == created_at.
        return (job['runner_id'] in (None, 0) and job['runner_name'] in (None, '')
                and not job['steps'])

    @classmethod
    def cancelled_in_queue(cls, job):
        if not cls.unassigned(job) or job['conclusion'] != 'cancelled':
            return False
        start = datetime.fromisoformat(job['created_at'].replace('Z', '+00:00'))
        end = datetime.fromisoformat(job['completed_at'].replace('Z', '+00:00'))
        return (end - start).total_seconds() >= QUEUE_LIMIT

    def route(self, clock=time.time, sleep=time.sleep):
        response = self.request(f'actions/workflows/{WORKFLOW}/dispatches', {
            'ref': BRANCH, 'inputs': {'source': self.source, 'parent': self.parent,
                                     'homebrew': str(self.homebrew).lower()}})
        child = response['workflow_run_id']
        require(positive(child), 'Dispatch did not return an exact run ID')
        print(f'Primary https://github.com/{REPO}/actions/runs/{child}', flush=True)
        # Allow the new run's metadata to settle before the first strict read.
        # The queue deadline still comes from the job's creation timestamp.
        sleep(5)
        job_id = None
        allocated = cancelling = False
        while True:
            run, job = self.snapshot(child)
            if job:
                require(job_id in (None, job['id']), 'Native job changed')
                job_id = job['id']
                if run['status'] == 'completed':
                    if run['conclusion'] == job['conclusion'] == 'success' and job['status'] == 'completed':
                        return PRIMARY, child
                    require(cancelling and run['conclusion'] == job['conclusion'] == 'cancelled'
                            and job['status'] == 'completed' and self.cancelled_in_queue(job),
                            'Primary failed, was externally cancelled or acquired a runner during cancellation')
                    return RESERVE, child
                if job['status'] in ('in_progress', 'completed') or not self.unassigned(job):
                    allocated = True
                if (not allocated and not cancelling and job['status'] == 'queued'
                        and run['status'] in ('queued', 'in_progress')):
                    created = datetime.fromisoformat(job['created_at'].replace('Z', '+00:00')).timestamp()
                    remaining = created + QUEUE_LIMIT - clock()
                    if remaining <= 0:
                        # Re-read immediately before cancelling only this single-job run.
                        fresh, current = self.snapshot(child)
                        if (current and current['id'] == job_id and fresh['status'] in ('queued', 'in_progress')
                                and current['status'] == 'queued' and self.unassigned(current)):
                            self.request(f'actions/runs/{child}/cancel', {})
                            cancelling = True
                        else:
                            allocated = True
                    else:
                        sleep(min(15, remaining))
                        continue
            sleep(5 if cancelling else 15)

    def verify(self, child, image):
        run, job = self.snapshot(child)
        expected = 'success' if image == PRIMARY else 'cancelled'
        require(job and run['status'] == job['status'] == 'completed'
                and run['conclusion'] == job['conclusion'] == expected, 'Worker no longer matches route')
        if image == RESERVE:
            require(self.cancelled_in_queue(job), 'Missing seven-minute unassigned cancellation')
        else:
            require(job['steps'] and not self.unassigned(job), 'Missing native execution evidence')
        return job['id']

    def receive(self, child, destination):
        job_id = self.verify(child, PRIMARY)
        page = self.request(f'actions/runs/{child}/artifacts?per_page=100')
        require(page['total_count'] == len(page['artifacts']) == 1, 'Expected one native transfer')
        artifact = page['artifacts'][0]
        require(artifact['name'] == 'arm64-' + self.parent and positive(artifact['id'])
                and artifact['expired'] is False and artifact['workflow_run']['id'] == child
                and artifact['workflow_run']['head_sha'] == self.source
                and positive(artifact['size_in_bytes']) and artifact['size_in_bytes'] <= MAX_TRANSFER
                and re.fullmatch('sha256:[0-9a-f]{64}', artifact['digest']), 'Invalid transfer metadata')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'transfer.zip'
            self.request(f"actions/artifacts/{artifact['id']}/zip", output=path)
            require(path.stat().st_size == artifact['size_in_bytes']
                    and 'sha256:' + digest(path) == artifact['digest'], 'Transfer digest or size mismatch')
            require(self.verify(child, PRIMARY) == job_id, 'Worker changed while fetching artifacts')
            unpack(path, destination, self.homebrew)
        return {'id': artifact['id'], 'digest': artifact['digest']}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def unpack(path, destination, homebrew):
    destination.mkdir(parents=True, exist_ok=False)
    seen = set()
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        require(len(members) <= 10000 and sum(item.file_size for item in members) <= MAX_TRANSFER,
                'Excessive ARM64 transfer')
        for item in members:
            name = item.filename
            parts = name.split('/')
            require(name == item.orig_filename and name not in seen and '\\' not in name
                    and not {'', '.', '..'}.intersection(parts)
                    and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                    and (name in ('cli/cytv', 'desktop/cytv-macos-arm64.zip')
                         or len(parts) > 1 and (parts[0] == 'catalog' or homebrew and parts[0] == 'homebrew')),
                    'Unexpected ARM64 transfer member')
            seen.add(name)
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output)


def main(mode):
    env = os.environ
    require(env['GITHUB_REPOSITORY'] == REPO and env['GITHUB_REF'] == 'refs/heads/' + BRANCH
            and env['GITHUB_EVENT_NAME'] == 'workflow_dispatch', 'Frozen release dispatch required')
    source = env['GITHUB_SHA']
    require(subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == source, 'Wrong checkout')
    require(env['HOMEBREW_REQUIRED'] in ('true', 'false'), 'Missing reference selection')
    parent = env['GITHUB_RUN_ID'] + '-' + env['GITHUB_RUN_ATTEMPT']
    owner = parent if mode == 'route' else env['ARM_OWNER']
    worker = Primary(source, owner, env['HOMEBREW_REQUIRED'] == 'true')
    if mode == 'route':
        image, child = worker.route()
        with open(env['GITHUB_OUTPUT'], 'a') as output:
            output.write(f'image={image}\nchild={child}\nowner={parent}\n')
        with open(env['GITHUB_STEP_SUMMARY'], 'a') as summary:
            summary.write(f'[Primary worker](https://github.com/{REPO}/actions/runs/{child}) → {image}\n')
        return
    image, child = env['ARM_IMAGE'], int(env['ARM_CHILD'])
    require(mode == 'deliver' and image in (PRIMARY, RESERVE) and positive(child)
            and owner.split('-')[0] == env['GITHUB_RUN_ID']
            and int(owner.split('-')[1]) <= int(env['GITHUB_RUN_ATTEMPT']), 'Invalid routing result')
    root = Path('build/arm64')
    receipt = dict(source=source, parent=parent, route=owner, image=image, primary=child, primary_attempt=1)
    if image == PRIMARY:
        receipt['transfer'] = worker.receive(child, root)
    receipt['primary_job'] = worker.verify(child, image)
    files = {}
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'Linked delivery entry')
        if path.is_file():
            files[path.relative_to(root).as_posix()] = digest(path)
    required = {'cli/cytv', 'desktop/cytv-macos-arm64.zip', 'catalog/manifest.json',
                'catalog/launcher.ipk', 'catalog/helper.ipk'}
    if worker.homebrew:
        required.add('homebrew/payload.json')
    require(required <= files.keys() and all((root / p).stat().st_size for p in required),
            'Incomplete native package set')
    catalog = json.loads((root / 'catalog/manifest.json').read_text())
    require(catalog == {'schema': 1, 'files': {p[8:]: h for p, h in files.items()
                                              if p.startswith('catalog/') and p != 'catalog/manifest.json'}},
            'Independent catalog inventory mismatch')
    Path('build/arm64-receipt.json').write_text(json.dumps(dict(receipt, files=files), indent=2) + '\n')


if __name__ == '__main__':
    main(sys.argv[1])
