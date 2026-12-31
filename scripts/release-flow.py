#!/usr/bin/env python3
"""Release branch policy, immutable shipping inventory and retryable notices."""
import argparse
import base64
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import runpy

ROOT = Path(__file__).resolve().parents[1]
REPO = os.environ.get('GITHUB_REPOSITORY', 'Razdva122/clean-your-tv-lg-webos')
BRANCH = 'release/next'
PLAN = 'release-plan.json'
INPUTS = runpy.run_path(str(Path(__file__).with_name('release-inputs.py')))
BUILD_JOBS = {
    'homebrew-catalogs',
    'android',
    'validation / tests (ubuntu-latest)',
    'validation / tests (macos-latest)',
    'validation / optional-python',
    'validation / browser',
    'validation / full-release',
    'build (windows-latest, cytv-windows-x64, dist/cytv.exe)',
    'build (ubuntu-22.04, cytv-linux-x64, dist/cytv)',
    'build (macos-15, cytv-macos-arm64, dist/cytv)',
    'build (macos-15-intel, cytv-macos-x64, dist/cytv)',
}


def parse_version(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}', value):
        raise ValueError('Expected a final X.Y.Z version')
    return tuple(map(int, value.split('.')))


def number(value):
    if type(value) is not int or value <= 0:
        raise ValueError('PR/issue numbers must be positive integers')
    return value


def validate_shape(plan):
    if type(plan.get('schema')) is not int or plan['schema'] != 1 or not isinstance(plan.get('changes'), list) or not isinstance(plan.get('excluded'), list):
        raise ValueError('Invalid release inventory schema')
    if plan.get('version') is not None:
        parse_version(plan['version'])
    INPUTS['build_pin'](plan)
    seen = set()
    for key, text in [('changes', 'summary'), ('excluded', 'reason')]:
        for entry in plan[key]:
            pr = number(entry['pr'])
            if pr in seen or not isinstance(entry.get(text), str) or not entry[text].strip():
                raise ValueError('Duplicate PR or missing release inventory description')
            seen.add(pr)
            if key == 'changes':
                issues = entry.get('issues')
                if not isinstance(issues, list) or len(set(map(number, issues))) != len(issues):
                    raise ValueError('Invalid or duplicate issues')
    return seen


def validate_plan(plan, *, branch, same_repo, final, version: str,
                  previous_version, merged_prs, commits, notes):
    listed = validate_shape(plan)
    if final:
        if branch != BRANCH or not same_repo:
            raise ValueError('main accepts only same-repository release/next PRs')
        if plan.get('version') != version or parse_version(version) <= parse_version(previous_version):
            raise ValueError('Finalize the release version and bump release-versions.json')
        if not isinstance(plan.get('acceptance'), str) or not plan['acceptance'].strip() or not notes.strip():
            raise ValueError('Release notes and hardware acceptance evidence are required')
        pin = INPUTS['build_pin'](plan)
        if pin and plan.get('acceptance_build') != str(pin['run_id']) + ':' + str(pin['attempt']):
            raise ValueError('Hardware acceptance must name the selected build run:attempt')
    expected = {p['number'] for p in merged_prs if p.get('merged_at') and p['merge_commit_sha'] in commits}
    if listed != expected:
        raise ValueError(f'Release inventory mismatch: missing={sorted(expected-listed)}, unexpected={sorted(listed-expected)}')


def api(path, *, method='GET', data=None, pages=False):
    args = ['gh', 'api', '--method', method, 'repos/' + REPO + ('/' + path if path else '')]
    if pages:
        args += ['--paginate', '--slurp']
    if data is not None:
        args += ['--input', '-']
    result = json.loads(subprocess.check_output(args, input=json.dumps(data).encode() if data is not None else None))
    return [item for page in result for item in (page['jobs'] if isinstance(page, dict) else page)] if pages else result


def git(*args, root=ROOT):
    return subprocess.check_output(['git', *args], cwd=root, text=True).strip()


def read_at(commit, path, root=ROOT):
    if not re.fullmatch('[a-f0-9]{40}', commit):
        raise ValueError('Invalid source SHA')
    return git('show', commit + ':' + path, root=root)


def merged_scope(base, head, root=ROOT):
    commits = set(git('rev-list', base + '..' + head, root=root).splitlines())
    prs = api('pulls?state=closed&base=release%2Fnext&per_page=100', pages=True)
    return commits, prs


def related_issues(body):
    body = re.sub(r'<!--.*?-->', '', body or '', flags=re.S)
    return {int(n) for line in body.splitlines()
            if re.match(r'^Related issues:\s*', line, re.I)
            if not re.fullmatch(r'Related issues:\s*none\s*(?:\([^()]*\))?\s*\.?\s*', line, re.I)
            for n in re.findall(r'(?<![\w/])#([1-9]\d*)\b', line)}


def linked_issues(pr):
    owner, repo = REPO.split('/')
    result = related_issues(api('pulls/' + str(pr)).get('body'))
    cursor = None
    while True:
        query = 'query($owner:String!, $repo:String!, $number:Int!, $cursor:String) {\n          repository(owner:$owner, name:$repo) { pullRequest(number:$number) {\n            closingIssuesReferences(first:100, after:$cursor) {\n              nodes { number repository { nameWithOwner } }\n              pageInfo { hasNextPage endCursor }\n            }\n          } }\n        }'
        args = ['gh', 'api', 'graphql', '-f', 'query=' + query, '-f', 'owner=' + owner,
                '-f', 'repo=' + repo, '-F', 'number=' + str(pr)]
        if cursor:
            args += ['-f', 'cursor=' + cursor]
        response = json.loads(subprocess.check_output(args))
        if response.get('errors'):
            raise ValueError('Cannot resolve linked issues')
        connection = response['data']['repository']['pullRequest']['closingIssuesReferences']
        for issue in connection['nodes']:
            if issue['repository']['nameWithOwner'] != REPO:
                raise ValueError('Cross-repository issue links require explicit separate release tracking')
            result.add(issue['number'])
        if not connection['pageInfo']['hasNextPage']:
            return result
        cursor = connection['pageInfo']['endCursor']


def validate_issues(plan, check_links=False):
    if check_links:
        for change in plan['changes']:
            missing = linked_issues(change['pr']) - set(change['issues'])
            if missing:
                raise ValueError(f"PR #{change['pr']} is missing linked issues in release-plan.json: {sorted(missing)}")
    for issue in sorted({n for change in plan['changes'] for n in change['issues']}):
        if 'pull_request' in api('issues/' + str(issue)):
            raise ValueError(f'#{issue} is a PR; put it in changes, not issues')


COMPONENTS_DOC = 'docs/COMPONENTS.md'


def validate_readme(readme, versions, components):
    """Check visible stable metadata without rejecting historical evidence."""
    release = versions['release']
    expected = {
        'downloads': f'Current stable release: **[v{release}](https://github.com/{REPO}/releases/tag/v{release})** — [release notes](docs/RELEASE-{release}.md).',
        'components': '\n'.join([
            '| Component | Stable version |', '| --- | --- |',
            *[f'| {label} | {versions[key]} |' for label, key in (
                ('cytv installer', 'cytv'), ('Home', 'home'), ('Home Helper', 'helper'),
                ('Root edition', 'root'), ('Both edition Updaters', 'updater'))],
            f"| Android installer / versionCode | {versions['android']} / {versions['android_version_code']} |",
        ]),
    }
    sections = [('downloads', readme, 'README.md'), ('components', components, COMPONENTS_DOC)]
    # During migration the previous main policy still requires a mirror in README.
    if 'release:components' in readme:
        sections.append(('components', readme, 'README.md'))
    for name, document, path in sections:
        value = expected[name]
        start, end = f'<!-- release:{name} -->', f'<!-- /release:{name} -->'
        if document.count(start) != 1 or document.count(end) != 1:
            raise ValueError(f'{path} requires exactly one release:{name} section')
        actual = document.split(start, 1)[1].split(end, 1)[0].strip()
        if actual != value:
            raise ValueError(f'{path} release:{name} does not match release-versions.json; update visible versions and release links')


def validate_candidate(pr, root=ROOT, check_links=False):
    base, head = pr['base']['sha'], pr['head']['sha']
    plan = json.loads(read_at(head, PLAN, root))
    versions = json.loads(read_at(head, 'release-versions.json', root))
    old = json.loads(read_at(base, 'release-versions.json', root))
    commits, prs = merged_scope(base, head, root)
    validate_plan(plan, branch=pr['head']['ref'], same_repo=pr['head']['repo']['full_name'] == REPO,
                  final=True, version=versions['release'], previous_version=old['release'],
                  merged_prs=prs, commits=commits,
                  notes=read_at(head, 'docs/RELEASE-' + versions['release'] + '.md', root))
    validate_readme(read_at(head, 'README.md', root), versions, read_at(head, COMPONENTS_DOC, root))
    validate_issues(plan, check_links=check_links)
    return plan


DIRECT_ARM64 = 'build (macos-15, cytv-macos-arm64, dist/cytv)'
ARM64_ROUTE = 'Route frozen ARM64'
ARM64_DELIVERIES = {'Verified ARM64 (macos-15)', 'Verified ARM64 (macos-26)'}


def validate_build_jobs(jobs, run=None):
    # A routed build needs both the trusted dispatch and the verified parent
    # delivery. A skipped route is normal during bootstrap. No mixed sources.
    required = BUILD_JOBS
    native = [j for j in jobs if j['name'] == DIRECT_ARM64 or j['name'] in ARM64_DELIVERIES]
    routes = [j for j in jobs if j['name'] == ARM64_ROUTE and j['conclusion'] != 'skipped']
    if len(native) != 1:
        raise ValueError('Missing successful candidate jobs: expected exactly one ARM64 delivery')
    if native[0]['name'] in ARM64_DELIVERIES:
        if len(routes) != 1 or routes[0]['conclusion'] != 'success':
            raise ValueError('Missing successful candidate jobs: ARM64 route')
        route, delivery = routes[0], native[0]
        # Failed-job retries may carry the original successful route forward.
        # Both jobs must still belong to this exact parent and frozen commit.
        expected = ['macos-26'] if delivery['name'] == 'Verified ARM64 (macos-26)' else ['ubuntu-latest']
        if (not run or run.get('event') != 'workflow_dispatch'
                or route.get('labels') != ['ubuntu-latest'] or delivery.get('labels') != expected
                or any(job.get('status') != 'completed' or job.get('run_id') != run['id']
                       or job.get('head_sha') != run['head_sha'] or type(job.get('run_attempt')) is not int
                       for job in (route, delivery))
                or not 1 <= route['run_attempt'] <= delivery['run_attempt'] <= run['run_attempt']):
            raise ValueError('ARM64 delivery does not match the candidate run')
        required = (BUILD_JOBS - {DIRECT_ARM64}) | {ARM64_ROUTE, delivery['name']}
    elif routes:
        raise ValueError('Ambiguous direct and routed ARM64 jobs')
    successful = {j['name'] for j in jobs if j['conclusion'] == 'success'}
    if not required <= successful:
        raise ValueError('Missing successful candidate jobs: ' + ', '.join(sorted(required - successful)))


class PendingBuild(ValueError):
    """No terminal build yet; the completion event will refresh the gate."""


def resolve_candidate_build(head, root=ROOT, provider=None):
    provider = provider or api
    pin = INPUTS['pin_at'](head, root)
    source = pin['source'] if pin else head
    INPUTS['verify_inputs'](source, head, root)
    if pin:
        run = provider('actions/runs/' + str(pin['run_id']))
    else:
        runs = provider('actions/workflows/cytv.yml/runs?branch=release%2Fnext&head_sha=' + source + '&per_page=100')['workflow_runs']
        runs = [r for r in runs if r['event'] in ('push', 'workflow_dispatch') and r['head_sha'] == source
                and r['head_repository']['full_name'] == REPO]
        if not runs:
            raise PendingBuild('Candidate build has not started; completion will refresh this gate')
        run = max(runs, key=lambda r: r['id'])
    if (run['head_sha'] != source or run['head_branch'] != BRANCH
            or run['event'] not in ('push', 'workflow_dispatch')
            or run['path'] != '.github/workflows/cytv.yml'
            or run['head_repository']['full_name'] != REPO):
        raise ValueError('Candidate requires a trusted build at the selected source')
    if pin and run.get('run_attempt') != pin['attempt']:
        raise ValueError('Selected build attempt changed; select and accept the new artifacts')
    if run['status'] != 'completed':
        raise PendingBuild('Candidate build is running; completion will refresh this gate')
    if run['conclusion'] != 'success':
        raise ValueError('Candidate build failed; rerun failed jobs in run ' + str(run['id']))
    jobs = provider('actions/runs/' + str(run['id']) + '/jobs?filter=latest&per_page=100', pages=True)
    validate_build_jobs(jobs, run)
    approval = git('ls-tree', head, 'homebrew/release.json', root=root)
    if approval:
        approval = json.loads(read_at(head, 'homebrew/release.json', root))
        versions = json.loads(read_at(head, 'release-versions.json', root))
        if approval.get('release') == 'v' + versions['release']:
            if not any(j['name'] == 'homebrew' and j['conclusion'] == 'success' for j in jobs):
                raise ValueError('Selected Homebrew promotion requires a successful candidate job')
    return run


def pin_build(run_id, root=ROOT):
    run = api('actions/runs/' + str(number(run_id)))
    head = git('rev-parse', 'HEAD', root=root)
    path = root / PLAN
    plan = json.loads(path.read_text())
    pin = {'run_id': run_id, 'attempt': run['run_attempt'], 'source': run['head_sha']}
    INPUTS['build_pin']({'build': pin})
    INPUTS['verify_inputs'](pin['source'], head, root)
    if (run['head_branch'] != BRANCH or run['event'] not in ('push', 'workflow_dispatch')
            or run['path'] != '.github/workflows/cytv.yml'
            or run['head_repository']['full_name'] != REPO
            or run['status'] != 'completed' or run['conclusion'] != 'success'):
        raise ValueError('Pin only a completed successful trusted candidate build')
    validate_build_jobs(api('actions/runs/' + str(run_id) + '/jobs?filter=latest&per_page=100', pages=True), run)
    if plan.get('build') != pin:
        plan['acceptance'] = ''
        plan.pop('acceptance_build', None)
        plan.pop('clean_pair_acceptance', None)
        plan.pop('homebrew_acceptance', None)
    plan['build'] = pin
    path.write_text(json.dumps(plan, indent=2) + '\n')
    print('Pinned verified candidate build ' + str(run_id) + '; commit the plan with acceptance evidence')


def check_pr(event):
    pr = event['pull_request']
    if pr['base']['ref'] == BRANCH:
        print('Feature PR targets release/next; no release version is required')
        return
    if pr['base']['ref'] != 'main':
        raise ValueError('PRs must target release/next; only release PRs target main')
    validate_candidate(pr, check_links=True)
    resolve_candidate_build(pr['head']['sha'])
    print('Final release candidate and complete trusted build/tests verified')


def policy_targets(event):
    if 'inputs' in event:
        pr_number = event['inputs'].get('pr_number')
        if event.get('ref') != 'refs/heads/main' or not re.fullmatch(r'[1-9][0-9]{0,9}', str(pr_number)):
            raise ValueError('Dispatch policy from main with a positive PR number')
        return [int(pr_number)], None
    if 'workflow_run' not in event:
        return [number(event['pull_request']['number'])], None
    run = event['workflow_run']
    if run.get('path') == '.github/workflows/pr-policy-signal.yml' and run.get('event') == 'pull_request':
        repository = run.get('head_repository') or {}
        identity = (repository.get('id'), run.get('head_branch'), run.get('head_sha'))
        if (type(identity[0]) is not int or identity[0] <= 0
                or not isinstance(identity[1], str) or not identity[1]
                or not isinstance(identity[2], str) or not re.fullmatch('[a-f0-9]{40}', identity[2])):
            return [], None
        # The workflow_run PR association may be empty for forks. Resolve the
        # current PR from GitHub metadata without reading artifacts from the run.
        targets = api('pulls?state=open&per_page=100', pages=True)
        return [number(pr['number']) for pr in targets if policy_head(pr) == identity], identity
    if (run.get('path') == '.github/workflows/cytv.yml' and run.get('head_branch') == BRANCH
            and (run.get('head_repository') or {}).get('full_name') == REPO
            and run.get('event') in ('push', 'workflow_dispatch')):
        owner = REPO.split('/')[0]
        targets = api(f'pulls?state=open&base=main&head={owner}:release%2Fnext&per_page=100')
        return [number(pr['number']) for pr in targets], None
    return [], None


def policy_head(pr):
    head = pr['head']
    return (head.get('repo') or {}).get('id'), head.get('ref'), head['sha']


def policy_revision(pr):
    base = pr['base']
    return pr['state'], base['ref'], base.get('sha'), policy_head(pr), pr.get('title'), pr.get('body')


def refresh_policy(event):
    """Trusted main code only: fetch candidate objects as data, then post its status."""
    targets, signal_head = policy_targets(event)
    for pr_number in targets:
        pr = api('pulls/' + str(pr_number))
        if pr['state'] != 'open' or (signal_head is not None and policy_head(pr) != signal_head):
            continue
        revision = policy_revision(pr)
        head = pr['head']['sha']
        contexts = {BRANCH: 'Integration policy', 'main': 'Release policy'}
        context = contexts.get(pr['base']['ref'], 'PR routing policy')
        url = os.environ.get('GITHUB_SERVER_URL', 'https://github.com') + '/' + REPO + '/actions/runs/' + os.environ['GITHUB_RUN_ID']
        api('statuses/' + head, method='POST', data={'context': context, 'state': 'pending',
            'description': 'Validating current candidate and build provenance', 'target_url': url})
        try:
            git('fetch', '--no-tags', 'origin', 'refs/pull/' + str(pr_number) + '/head')
            check_pr({'pull_request': pr})
            state, description = 'success', 'Release routing and required validation verified'
        except PendingBuild as error:
            state, description = 'pending', str(error)
        except (ValueError, subprocess.CalledProcessError) as error:
            state, description = 'failure', str(error)
        print(context + ': ' + state + ': ' + description)
        if policy_revision(api('pulls/' + str(pr_number))) != revision:
            continue  # The head or policy-relevant PR metadata changed during validation.
        api('statuses/' + head, method='POST', data={'context': context, 'state': state,
            'description': description[:140], 'target_url': url})


def collect(root=ROOT):
    head = git('rev-parse', 'HEAD', root=root)
    base = git('rev-parse', 'origin/main', root=root)
    commits, prs = merged_scope(base, head, root)
    path = root / PLAN
    plan = json.loads(path.read_text())
    validate_shape(plan)
    old = {c['pr']: c for c in plan['changes']}
    included = sorted((p for p in prs if p.get('merged_at') and p['merge_commit_sha'] in commits),
                      key=lambda p: p['number'])
    expected = {p['number'] for p in included}
    plan['excluded'] = [p for p in plan['excluded'] if p['pr'] in expected]
    excluded = {p['pr'] for p in plan['excluded']}
    plan['changes'] = [
        {'pr': p['number'], 'issues': sorted(linked_issues(p['number']) |
                                            set(old.get(p['number'], {}).get('issues', []))),
         'summary': old.get(p['number'], {}).get('summary', p['title'])}
        for p in included if p['number'] not in excluded]
    path.write_text(json.dumps(plan, indent=2) + '\n')
    print('Collected release scope without selecting or changing the version')


RECORD_START = '<!-- release-record:start -->'
RECORD_END = '<!-- release-record:end -->'


def replace_record(body, record):
    if RECORD_START in record or RECORD_END in record:
        raise ValueError('Generated record contains reserved markers')
    block = RECORD_START + '\n' + record.rstrip() + '\n' + RECORD_END
    if RECORD_START not in body and RECORD_END not in body:
        separator = ''
        if body and not body.endswith('\n\n'):
            separator = '\n' if body.endswith('\n') else '\n\n'
        return body + separator + block + '\n'
    if body.count(RECORD_START) != 1 or body.count(RECORD_END) != 1:
        raise ValueError('Ambiguous generated release record markers')
    before, rest = body.split(RECORD_START, 1)
    _, after = rest.split(RECORD_END, 1)
    return before + block + after


def candidate_record(head, root=ROOT):
    plan = json.loads(read_at(head, PLAN, root))
    validate_shape(plan)
    current = json.loads(read_at(head, 'release-versions.json', root))
    previous = json.loads(git('show', 'origin/main:release-versions.json', root=root))
    pin = INPUTS['build_pin'](plan)
    if pin:
        INPUTS['verify_inputs'](pin['source'], head, root)
    return plan.get('version'), render_record(plan, current, previous)


def render_record(plan, current, previous):
    lines = ['## Generated release record', '', '### Scope', '']
    lines += [f"- #{c['pr']}: {c['summary']}" + ('; issues ' + ', '.join('#' + str(n) for n in c['issues']) if c['issues'] else '') for c in plan['changes']] or ['No collected implementation PRs.']
    lines += [f"- Excluded #{c['pr']}: {c['reason']}" for c in plan['excluded']]
    lines += ['', '### Versions', '', '| Component | Main baseline | Committed |', '| --- | --- | --- |']
    for key in ('release', 'home', 'helper', 'cytv', 'android', 'root', 'updater'):
        old, new = str(previous[key]), str(current[key])
        if key == 'android':
            old += ' / ' + str(previous['android_version_code'])
            new += ' / ' + str(current['android_version_code'])
        lines.append(f'| {key} | {old} | {new} |')
    pin = INPUTS['build_pin'](plan)
    lines += ['', '### Build and acceptance', '']
    if pin:
        lines.append(f"Selected build: [{pin['run_id']}](https://github.com/{REPO}/actions/runs/{pin['run_id']}); attempt {pin['attempt']}; source `{pin['source']}`. This link alone does not certify successful validation or physical acceptance.")
    else:
        lines.append('No build pinned. Exact-head candidate validation is required.')
    lines += ['', 'Recorded acceptance: ' + (plan.get('acceptance') or 'Pending; no physical result claimed.'), '',
              'Keep proposed bumps, packaging reasons, documentation review and physical limitations in the human-maintained sections.']
    return '\n'.join(lines)


def open_candidate():
    owner = REPO.split('/')[0]
    prs = api(f'pulls?state=open&base=main&head={owner}:release%2Fnext&per_page=100')
    if not isinstance(prs, list):
        raise ValueError('Invalid open release candidate response from GitHub')
    if len(prs) > 1:
        raise ValueError('Found multiple open release candidates; expected exactly one')
    return prs[0] if prs else None


def candidate_head_is_current(head, *, automatic):
    live_head = api('commits/release%2Fnext')['sha']
    if not re.fullmatch('[a-f0-9]{40}', live_head):
        raise ValueError('Invalid live release/next SHA from GitHub')
    if live_head == head:
        return True
    if automatic:
        print(f'Skipped superseded candidate refresh: checkout {head}; live release/next {live_head}')
        return False
    raise ValueError('Candidate advanced; refresh from the current release/next source')


def maintain_candidate(root=ROOT, *, automatic=False, create=True):
    head = git('rev-parse', 'HEAD', root=root)
    if not candidate_head_is_current(head, automatic=automatic):
        return
    candidate = open_candidate()
    if candidate is None:
        if not create:
            raise ValueError('Expected exactly one open release candidate')
        if not has_next_cycle_changes(head):
            return

    try:
        version, record = candidate_record(head, root)
    except ValueError:
        # A push during validation can make this checkout's error obsolete.
        if automatic and not candidate_head_is_current(head, automatic=True):
            return
        raise
    if candidate is None:
        published = api('releases/latest')['tag_name']
        if candidate_head_is_current(head, automatic=automatic):
            create_candidate(head, published, version, record)
        return

    if not candidate_head_is_current(head, automatic=automatic):
        return
    path = 'pulls/' + str(number(candidate['number']))
    # Fetch the human text last, after validating and rendering the committed record.
    pr = api(path)
    if pr['head']['sha'] != head:
        if not candidate_head_is_current(head, automatic=automatic):
            return
        raise ValueError('Candidate PR head does not match the current release/next source')
    if (pr['state'] != 'open' or pr['base']['ref'] != 'main'
            or pr['head']['ref'] != BRANCH or pr['head']['repo']['full_name'] != REPO):
        raise ValueError('Candidate PR no longer targets main from the repository release/next branch')
    body = replace_record(pr.get('body') or '', record)
    if body == pr.get('body'):
        print('Generated candidate record already current')
        return
    api(path, method='PATCH', data={'body': body})
    print('Updated generated candidate record; human sections preserved')


def sync_record(root=ROOT):
    maintain_candidate(root, create=False)


def acceptance_report(root=ROOT):
    head = git('rev-parse', 'HEAD', root=root)
    base = git('merge-base', 'origin/main', head, root=root)
    paths = git('diff', '--name-only', '--no-renames', base, head, root=root).splitlines()
    selected = INPUTS['acceptance_scope'](paths)
    print('Physical retest scope: ' + (', '.join(sorted(selected)) or 'No product changes'))
    print('Record artifact SHA-256, build run, model/firmware, preconditions, observed result and untested paths per scenario.')
    print('Carry prior results only for identical scenario artifacts and preconditions; this report is not acceptance.')
    for path in paths:
        if not INPUTS['metadata_path'](path):
            print('  ' + path)


def remote_json(path, ref):
    return json.loads(base64.b64decode(api('contents/' + path + '?ref=' + ref)['content']))


def has_next_cycle_changes(head):
    if api('compare/main...' + head)['ahead_by']:
        return True
    print('No next-cycle changes; no candidate PR needed yet')
    return False


def create_candidate(head, published, version, record):
    title = 'v' + version if version else 'Next release candidate'
    if version:
        summary = f'Frozen candidate for {title}. See the generated record for the selected build and acceptance.'
    else:
        summary = f'Unfrozen draft after {published}. Final target: TBD.'
    template = (ROOT / '.github/PULL_REQUEST_TEMPLATE/release.md').read_text(encoding='utf-8')
    start = template.index('## Release timings\n')
    timings = template[start:template.index('\n## ', start)].rstrip()
    body = ['## Release candidate', '',
            summary,
            f'Base: `main`. Head: `release/next`. Initial source: `{head}`.', '',
            '## Packaging decisions', '',
            'Record proposed bumps, unchanged component reasons, pinned baselines and rebuild requirements here.', '',
            '## Documentation', '',
            'Record affected guides, verification and remaining limitations here.', '',
            '## Physical acceptance and limitations', '',
            'Record scenario artifacts, device/state preconditions,',
            'observed results, rollback and untested paths here.', '',
            timings, '',
            '## Release gates', '',
            '- [ ] Collect implementation PRs/issues in the committed plan.',
            '- [ ] Finalize versions/manifests and release notes.',
            '- [ ] Pin a complete trusted build and bind acceptance to its run:attempt.',
            '- [ ] Complete affected documentation and physical acceptance.',
            '- [ ] Verify final Release policy and package/feed delivery.']
    body = replace_record('\n'.join(body) + '\n', record)
    pr = api('pulls', method='POST', data={'title': title,
             'head': BRANCH, 'base': 'main', 'draft': True, 'body': body})
    print('Created release candidate: ' + pr['html_url'])
    return pr


def ensure_candidate():
    existing = open_candidate()
    if existing is not None:
        print('Release candidate already exists: ' + existing['html_url'])
        return existing
    head = api('commits/release%2Fnext')['sha']
    if not has_next_cycle_changes(head):
        return None
    plan = remote_json(PLAN, head)
    validate_shape(plan)
    versions = remote_json('release-versions.json', head)
    published = api('releases/latest')['tag_name']
    previous = remote_json('release-versions.json', published)
    return create_candidate(head, published, plan.get('version'), render_record(plan, versions, previous))


def published_schema(tag):
    # Metadata selects the identities only. The verifier downloads and checks
    # the complete publication independently, including this same build record.
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(['gh', 'release', 'download', tag, '--repo', REPO,
                        '--pattern', 'BUILD-INFO.json', '--dir', folder], check=True)
        build = json.loads((Path(folder) / 'BUILD-INFO.json').read_bytes())
    schema = build.get('product_schema', 1)
    if build.get('tag') != tag or type(schema) is not int or schema not in (1, 2):
        raise ValueError('Unexpected published build tag or product schema')
    return schema


def verify_published_feed(tag):
    tools = nullcontext(ROOT)
    if published_schema(tag) == 2:
        sys.path.insert(0, str(ROOT))
        try:
            from homebrew.transition.archives import trusted_tools
        finally:
            sys.path.pop(0)
        tools = trusted_tools()
    with tools as checkout:
        subprocess.run(['node', str(checkout / 'scripts/publish-release.cjs'), tag, '--check-only'],
                       cwd=checkout, check=True)


def start_cycle(tag):
    if not re.fullmatch(r'v\d{1,4}\.\d{1,4}\.\d{1,4}', tag):
        raise ValueError('Invalid release tag')
    release = api('releases/tags/' + tag)
    main = api('commits/main')
    if (release['draft'] or release['prerelease'] or release['tag_name'] != tag or
            api('commits/' + tag)['sha'] != main['sha']):
        raise ValueError('Start the next cycle only after publication of the current main commit')
    verify_published_feed(tag)
    head = api('commits/release%2Fnext')['sha']
    comparison = api('compare/' + main['sha'] + '...' + head)
    if comparison['ahead_by']:
        plan = remote_json(PLAN, head)
        if plan.get('version') is not None:
            raise ValueError('release/next already has newer work; refusing to reset its plan')
        return ensure_candidate()
    plan = {'schema': 1, 'version': None, 'changes': [], 'excluded': [], 'acceptance': ''}
    tree = api('git/trees', method='POST', data={'base_tree': main['commit']['tree']['sha'],
               'tree': [{'path': PLAN, 'mode': '100644', 'type': 'blob',
                         'content': json.dumps(plan, indent=2) + '\n'}]})
    commit = api('git/commits', method='POST', data={
        'message': 'Start next release cycle after verified ' + tag + ' publication',
        'tree': tree['sha'], 'parents': [main['sha']]})
    # A non-fast-forward update fails if another writer has added work meanwhile.
    api('git/refs/heads/' + BRANCH, method='PATCH', data={'sha': commit['sha'], 'force': False})
    return ensure_candidate()


def inventory_at(commit, root=ROOT):
    associated = api('commits/' + commit + '/pulls?per_page=100', pages=True)
    prs = [p for p in associated if p.get('merged_at') and p['merge_commit_sha'] == commit and
           p['base']['ref'] == 'main' and p['head']['ref'] == BRANCH and p['head']['repo']['full_name'] == REPO]
    if len(prs) != 1:
        raise ValueError('Release source must be the exact merge of one release/next PR into main')
    pr = prs[0]
    # GitHub's live base SHA can advance; the merge's first parent is immutable.
    pr['base']['sha'] = git('rev-parse', commit + '^1', root=root)
    plan = validate_candidate(pr, root)
    if json.loads(read_at(commit, PLAN, root)) != plan:
        raise ValueError('Merged release plan differs from the approved candidate')
    return {'schema': 1, 'tag': 'v' + plan['version'], 'source_commit': commit,
            'release_pr': pr['number'], 'changes': plan['changes'], 'excluded': plan['excluded']}


def notification_bodies(inventory, url):
    tag = inventory['tag']
    if not re.fullmatch(r'v\d{1,4}\.\d{1,4}\.\d{1,4}', tag):
        raise ValueError('Invalid notice tag')
    grouped = {}
    for change in inventory['changes']:
        for target in {change['pr'], *change['issues'], inventory['release_pr']}:
            grouped.setdefault(number(target), []).append(change)
    grouped.setdefault(number(inventory['release_pr']), [])
    result = {}
    for target, changes in grouped.items():
        lines = [f'Released in [{tag}]({url}).', '', 'Changes delivered here:']
        lines += [f"- {c['summary']} (PR #{c['pr']})" for c in changes]
        if not changes:
            lines.append('- Release preparation and publication.')
        result[target] = '\n'.join(lines) + f'\n\n<!-- shipped:{tag} -->'
    return result


def existing_notice(comments, tag):
    return next((c for c in comments if c['user']['login'] == 'github-actions[bot]' and
                 c['user']['type'] == 'Bot' and f'<!-- shipped:{tag} -->' in c['body']), None)


def validate_publication(release, inventory, build, commit):
    if (release['draft'] or release['prerelease'] or inventory.get('schema') != 1 or
        release['tag_name'] != inventory['tag'] or build['tag'] != inventory['tag'] or
        inventory['source_commit'] != commit or build['source_commit'] != commit):
        raise ValueError('Notifications require a published stable release at the exact inventory/build/tag commit')


def notify(tag):
    if not re.fullmatch(r'v\d{1,4}\.\d{1,4}\.\d{1,4}', tag):
        raise ValueError('Invalid release tag')
    release = api('releases/tags/' + tag)
    commit = api('commits/' + tag)['sha']
    # Verification is repeated on retries as well as on the publication path.
    verify_published_feed(tag)
    if not any(a['name'] == 'RELEASE-INVENTORY.json' for a in release['assets']):
        tree = api('git/trees/' + commit)['tree']
        if any(item['path'] == PLAN for item in tree):
            raise ValueError('Release inventory is missing from a release using the new flow')
        print('Legacy release predates release inventory; no shipping notices to send')
        return
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(['gh', 'release', 'download', tag, '--repo', REPO,
                        '--pattern', 'RELEASE-INVENTORY.json', '--pattern', 'BUILD-INFO.json',
                        '--pattern', 'SHA256SUMS', '--dir', folder], check=True)
        directory = Path(folder)
        raw = (directory / 'RELEASE-INVENTORY.json').read_bytes()
        sums = dict(line.split(None, 1)[::-1] for line in (directory / 'SHA256SUMS').read_text().splitlines())
        if sums.get('RELEASE-INVENTORY.json') != hashlib.sha256(raw).hexdigest():
            raise ValueError('Release inventory checksum mismatch')
        inventory = json.loads(raw)
        validate_publication(release, inventory, json.loads((directory / 'BUILD-INFO.json').read_text()), commit)
        if inventory != inventory_at(commit):
            raise ValueError('Published inventory differs from the committed release scope')
    deliver_notices(inventory, release['html_url'])


def deliver_notices(inventory, url):
    tag = inventory['tag']
    failed = []
    for target, body in notification_bodies(inventory, url).items():
        try:
            comments = api(f'issues/{target}/comments?per_page=100', pages=True)
            previous = existing_notice(comments, tag)
            if previous is None:
                api(f'issues/{target}/comments', method='POST', data={'body': body})
            elif previous['body'] != body:
                api('issues/comments/' + str(previous['id']), method='PATCH', data={'body': body})
            print(f'Notified #{target}')
        except subprocess.CalledProcessError:
            failed.append(target)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
            summary.write(f'Published release {tag}. Notice failures: {failed or "none"}.\n')
    if failed:
        raise ValueError('Retry missing release notices for: ' + ', '.join(map(str, failed)))


def protect():
    # No mandatory second maintainer: this repository can be maintained solo.
    policy = {'required_status_checks': {'strict': True, 'checks': [
        {'context': name, 'app_id': 15368} for name in
        ['Release policy', 'tests (ubuntu-latest)', 'tests (macos-latest)']]},
        'enforce_admins': True, 'required_pull_request_reviews': {
            'required_approving_review_count': 0, 'dismiss_stale_reviews': True,
            'require_code_owner_reviews': False}, 'restrictions': None,
        'allow_force_pushes': False, 'allow_deletions': False,
        'required_conversation_resolution': True}
    # Preserve candidate ancestry across releases. GitHub merge methods are repo-wide.
    api('', method='PATCH', data={'allow_merge_commit': True, 'allow_squash_merge': False,
                                 'allow_rebase_merge': False, 'delete_branch_on_merge': False})
    settings = api('')
    if not settings['allow_merge_commit'] or settings['allow_squash_merge'] or settings['allow_rebase_merge'] or settings['delete_branch_on_merge']:
        raise ValueError('Release flow requires merge commits; repository settings were not applied')
    api('branches/main/protection', method='PUT', data=policy)
    actual = api('branches/main/protection')
    expected = {c['context'] for c in policy['required_status_checks']['checks']}
    if (not actual['enforce_admins']['enabled'] or not actual['required_status_checks']['strict'] or
        {c['context'] for c in actual['required_status_checks']['checks']} != expected or
        actual['allow_force_pushes']['enabled'] or actual['allow_deletions']['enabled'] or
        not actual['required_conversation_resolution']['enabled'] or
        actual.get('required_pull_request_reviews') is None or
        any(c.get('app_id') != 15368 for c in actual['required_status_checks']['checks'])):
        raise ValueError('main protection read-back does not match the requested policy')
    print('Verified main protection: PR + release policy + Linux/macOS tests; admins included')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check', 'collect', 'inventory', 'notify', 'protect',
                                           'ensure-candidate', 'maintain-candidate', 'start-cycle', 'refresh-policy',
                                           'sync-record', 'acceptance-report', 'pin-build'])
    parser.add_argument('--tag')
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--source-root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.command == 'check':
        check_pr(json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text()))
    elif args.command == 'refresh-policy':
        refresh_policy(json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text()))
    elif args.command == 'pin-build':
        if args.run_id is None:
            parser.error('pin-build requires --run-id')
        pin_build(args.run_id, args.source_root)
    elif args.command == 'sync-record':
        sync_record(args.source_root)
    elif args.command == 'maintain-candidate':
        maintain_candidate(args.source_root, automatic=os.environ.get('GITHUB_EVENT_NAME') == 'push')
    elif args.command == 'acceptance-report':
        acceptance_report(args.source_root)
    elif args.command == 'collect':
        collect(args.source_root)
    elif args.command == 'ensure-candidate':
        ensure_candidate()
    elif args.command == 'start-cycle':
        if not args.tag:
            parser.error('start-cycle requires --tag')
        start_cycle(args.tag)
    elif args.command == 'inventory':
        if args.output is None:
            parser.error('inventory requires --output')
        commit = git('rev-parse', 'HEAD', root=args.source_root)
        inventory = inventory_at(commit, args.source_root)
        args.output.write_text(json.dumps(inventory, indent=2) + '\n')
        folder = args.output.parent
        (folder / 'SHA256SUMS').write_text(''.join(
            hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
            for p in sorted(folder.iterdir()) if p.is_file() and p.name != 'SHA256SUMS'))
    elif args.command == 'notify':
        if not args.tag:
            parser.error('notify requires --tag')
        notify(args.tag)
    else:
        protect()


if __name__ == '__main__':
    main()
