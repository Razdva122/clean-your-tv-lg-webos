#!/usr/bin/env python3
"""Check preliminary QA reachability. This never approves final artifacts."""
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
INPUTS = runpy.run_path(str(ROOT / 'scripts/release-inputs.py'))
CASE = re.compile('[A-Z][A-Z0-9_-]{1,39}')
EXTERNAL = re.compile('@[a-z][a-z0-9-]{0,47}')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, 'Duplicate ledger field')
        result[key] = value
    return result


def parse(text):
    blocks = re.findall(r'^```cytv-qa\n(.*?)^```[ \t]*$', text, re.M | re.S)
    require(len(blocks) == 1, 'Expected one cytv-qa block')
    data = json.loads(blocks[0], object_pairs_hook=unique)
    require(isinstance(data, dict) and set(data) == {'source', 'plan', 'results'}, 'Invalid QA fields')
    require(isinstance(data['plan'], dict) and data['plan'], 'Missing original QA plan')
    require(isinstance(data['results'], dict), 'Missing QA inventory')
    return data


def reconcile(data, previous):
    plan, results = data['plan'], data['results']
    for case, definition in previous.items():
        require(plan.get(case) == definition, f'{case}: original case removed or rewritten')
    dependencies = set()
    for case, entry in plan.items():
        require(CASE.fullmatch(case) and isinstance(entry, list) and len(entry) == 2
                and isinstance(entry[0], str) and entry[0].strip() and isinstance(entry[1], list),
                'Invalid case or prerequisite list')
        for dep in entry[1]:
            require(isinstance(dep, str) and (dep in plan or EXTERNAL.fullmatch(dep)),
                    f'{case}: unknown prerequisite')
            if dep.startswith('@'):
                dependencies.add(dep)
    require(results.keys() <= plan.keys() | dependencies, 'Unplanned QA result')
    for key, record in results.items():
        require(isinstance(record, list) and len(record) in (2, 3)
                and all(isinstance(part, str) and part.strip() for part in record),
                f'{key}: expected status and evidence')
        status = record[0]
        if key in dependencies:
            require(status in ('available', 'unavailable'), f'{key}: invalid availability')
        else:
            require(status in ('passed', 'reused', 'failed', 'blocked', 'deferred', 'untested'),
                    f'{key}: invalid result')
        require(len(record) == (3 if status == 'deferred' else 2),
                f'{key}: deferral needs a separate maintainer decision reference')
    require(dependencies <= results.keys(), 'Missing availability for a prerequisite')

    active, resolved, waiting = set(), {}, {}

    def visit(case):
        if case in resolved:
            return resolved[case]
        require(case not in active, f'{case}: cyclic dependencies')
        active.add(case)
        missing = []
        for dep in plan[case][1]:
            ready = results[dep][0] == 'available' if dep in dependencies else visit(dep) in ('passed', 'reused')
            if not ready:
                missing.append(dep)
        active.remove(case)
        status = results.get(case, ['untested'])[0]
        if status == 'deferred':
            outcome = status
        elif status == 'failed':
            outcome = 'failed'
        elif missing:
            outcome = 'blocked' if status == 'blocked' else 'unresolved'
        elif status == 'blocked':
            outcome = 'reopened'
        else:
            outcome = status
        resolved[case] = outcome
        waiting[case] = missing
        return outcome

    for case in plan:
        visit(case)
    return dict(total=len(plan), cases=resolved, waiting={k: v for k, v in waiting.items() if v},
                required=[k for k, v in resolved.items() if v not in ('passed', 'reused', 'blocked', 'deferred')],
                final_acceptance=False)


def check(root=ROOT):
    def git(*args):
        return INPUTS['git'](*args, root=root).decode().strip()

    require(git('rev-parse', '--is-shallow-repository') == 'false', 'Full history required')
    head = git('rev-parse', 'HEAD')
    version = json.loads(git('show', head + ':release-plan.json'), object_pairs_hook=unique).get('version')
    require(isinstance(version, str) and re.fullmatch(r'\d+\.\d+\.\d+', version), 'Invalid release version')
    path = f'docs/history/qa-{version}.md'
    require(git('ls-tree', head, '--', path).startswith('100644 blob '), 'Missing committed ' + path)
    data = parse(git('show', head + ':' + path))
    # Take the union across the release branch. Later edits cannot silently
    # shorten the original inventory or drop a subsequently selected case.
    original = {}
    for revision in git('log', '--first-parent', '--reverse', '--format=%H', head, '--', path).splitlines():
        if git('ls-tree', revision, '--', path):
            earlier = parse(git('show', revision + ':' + path))
            for case, entry in earlier['plan'].items():
                original.setdefault(case, entry)
    report = reconcile(data, original)
    try:
        INPUTS['verify_inputs'](data['source'], head, root=root)
    except ValueError as error:
        raise ValueError('Review case availability against current product inputs') from error
    return dict(report, ledger=path, head=head)


def main():
    # Keep the independent offline replay visible even when the ledger is incomplete.
    replay = subprocess.run(['node', 'scripts/check-root-back.cjs'], cwd=ROOT,
                            env=dict(os.environ, PYTHON=sys.executable), timeout=45)
    try:
        report = check()
    except (ValueError, TypeError, subprocess.CalledProcessError) as error:
        print('RC QA inventory rejected:', error, file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    if report['required']:
        print('Resolve before full RC:', ', '.join(report['required']), file=sys.stderr)
        return 1
    return int(replay.returncode != 0)


if __name__ == '__main__':
    sys.exit(main())
