"""Allow one reviewed, request-only merge to build its first parent."""
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

REPO = 'Razdva122/clean-your-tv-lg-webos'
OWNER = 30699586
REF = 'refs/heads/release/next'


def require(ok):
    if not ok:
        raise ValueError('Invalid or unauthorized feedback request')


def git(*args):
    return subprocess.check_output(['git', *args])


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', 'repos/' + REPO + '/' + path]))


def verify(env, event, read=api):
    source, merge = event['before'], event['after']
    require(env['GITHUB_EVENT_NAME'] == 'push' and env['GITHUB_RUN_ATTEMPT'] == '1'
            and env['GITHUB_REF'] == event['ref'] == REF
            and env['GITHUB_REPOSITORY'] == event['repository']['full_name'] == REPO
            and event['repository']['owner']['id'] == event['sender']['id'] == OWNER
            and env['GITHUB_ACTOR_ID'] == str(OWNER)
            and all(event[key] is False for key in ('created', 'deleted', 'forced'))
            and all(re.fullmatch('[0-9a-f]{40}', sha) for sha in (source, merge))
            and env['GITHUB_SHA'] == merge and git('rev-parse', 'HEAD').decode().strip() == source)
    parents = git('show', '-s', '--format=%P', merge).decode().split()
    require(len(parents) == 2 and parents[0] == source)
    head = parents[1]
    require(git('show', '-s', '--format=%P', head).decode().strip() == source
            and git('rev-parse', head + '^{tree}') == git('rev-parse', merge + '^{tree}'))
    change = git('diff', '--no-renames', '--name-status', '-z', source, merge)
    match = re.fullmatch(rb'A\x00(\.github/feedback/([1-9][0-9]?\.[0-9]{1,2}\.[0-9]{1,4})\.json)\x00', change)
    require(match)
    path, version = (part.decode() for part in match.groups())
    require(version == '.'.join(str(int(n)) for n in version.split('.'))
            and git('ls-tree', merge, '--', path).startswith(b'100644 blob ')
            and not git('log', '-1', '--format=%H', source, '--', path))
    # One canonical record. No extra inputs, duplicate keys, refs or shell text.
    expected = json.dumps({'source': source, 'platform': 'macos-arm64'}) + '\n'
    require(git('show', merge + ':' + path) == expected.encode())
    plan = json.loads(git('show', source + ':release-plan.json'))
    stable = json.loads(git('show', 'origin/main:release-versions.json'))['release']
    prepared = runpy.run_path('scripts/ci-scope.py')['prepared_version']
    require(plan['version'] is None and not plan.get('acceptance')
            and prepared(dict(plan, version=version), version, stable))

    numbers = [p['number'] for p in read('commits/' + merge + '/pulls')
               if p['merge_commit_sha'] == merge and p['base']['ref'] == 'release/next']
    require(len(numbers) == 1 and type(numbers[0]) is int)
    pr = read('pulls/' + str(numbers[0]))
    require(pr['merged'] is True and pr['merge_commit_sha'] == merge
            and pr['merged_by']['id'] == OWNER and pr['head']['sha'] == head
            and pr['head']['repo']['full_name'] == pr['base']['repo']['full_name'] == REPO
            and pr['base']['ref'] == 'release/next')
    return source, version


if __name__ == '__main__':
    sha, label = verify(os.environ, json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes()))
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        output.write(f'source={sha}\nversion={label}\n')
