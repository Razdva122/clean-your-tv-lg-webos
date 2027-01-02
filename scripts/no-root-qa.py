#!/usr/bin/env python3
"""Select focused No-root checks. Default to an offline plan, never grant release acceptance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
INPUTS = runpy.run_path(str(ROOT / 'scripts/release-inputs.py'))
ALL = INPUTS['ALL_SCENARIOS']


def source_scope(base, head):
    if not base:
        return set(ALL)
    before, after = INPUTS['snapshot'](base), INPUTS['snapshot'](head)
    changed = [p for p in before.keys() | after.keys() if before.get(p) != after.get(p)]
    return INPUTS['acceptance_scope'](changed)


def fingerprints(catalog):
    result = {'engine': catalog['engine']['sha256']}
    for variant in ('no-root', 'no-root-720p'):
        items = catalog['releases'][variant]['components']
        if len(items) != 2 or {item['name'] for item in items} != {'home', 'helper'}:
            raise ValueError('Invalid pair')
        for item in items:
            result[variant + '/' + item['name']] = item['sha256']
    if not all(isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) for value in result.values()):
        raise ValueError('Invalid package digest')
    return result


def compare(current, previous):
    if current.keys() != previous.keys():
        raise ValueError('Different package inventory')
    selected = set()
    for name in current:
        if current[name] == previous[name]:
            continue
        selected.add('update-recovery')
        if name.endswith('/home'):
            selected.update(('ui-controls', 'controls'))
        elif name.endswith('/helper'):
            selected.update(('controls', 'startup'))
        elif name != 'engine':
            raise ValueError('Unknown component')
    return selected


def artifact_scope(args, head, report):
    qa = runpy.run_path(str(ROOT / 'scripts/pair-candidate-qa.py'))
    with qa['trusted_tools']() as tree:
        proof, catalog, pin = qa['verify_artifact'](args.artifact, tree)
        INPUTS['verify_inputs'](pin['source'], head)
        report['build'] = {name: pin[name] for name in ('source', 'run_id', 'attempt')}
        report['catalog_sha256'] = hashlib.sha256(proof).hexdigest()
        report['packages'] = fingerprints(catalog)
        if not args.prior_catalog:
            return set(ALL)
        prior = qa['read'](args.prior_catalog, qa['ENVELOPE'], 524288)
        old = fingerprints(qa['verify_catalog'](tree, prior))
        report['prior_catalog_sha256'] = hashlib.sha256(prior).hexdigest()
        report['changed_packages'] = sorted(k for k, v in report['packages'].items() if v != old[k])
        selected = compare(report['packages'], old)
        if proof != prior:
            selected.add('update-recovery')
        return selected


def commands(selected, network_home=None, device_replay=False):
    if 'ui-controls' in selected:
        yield 'window', ['node', '--test', 'root-edition/ribbon/split-card.test.cjs', 'root-edition/ribbon/split-overlay.test.cjs']
        yield 'viewport', ['node', 'tests/home-viewport.cjs']
    if selected & {'controls', 'startup'}:
        yield 'input-and-startup', ['bash', 'scripts/test.sh', 'remote']
    if 'update-recovery' in selected:
        yield 'pair-and-rollback', ['bash', 'scripts/check-pair-workspace.sh']
    elif 'controls' in selected and not device_replay:
        yield 'clean-pair-input', [sys.executable, 'scripts/no-root-replay.py']
    # These are explicit independent cases. A source comparison must never
    # silently discard a requested device observation.
    if device_replay:
        yield 'synthetic-arm', [sys.executable, 'scripts/no-root-replay.py', '--device-replay']
    if network_home:
        target = {'stock': ['--stock'], 'card': ['--expect-card', 'click.cytv.home'],
                  'overlay': ['--expect-overlay', 'click.cytv.overlay']}[network_home]
        yield 'network-home', [sys.executable, 'scripts/tv-qa.py', 'home', *target]


def execute(plan):
    results = {}
    for case, command in plan:
        try:
            network = case == 'network-home'
            result = subprocess.run(command, cwd=ROOT, env=dict(os.environ, PYTHON=sys.executable),
                                    timeout=300, stdout=subprocess.PIPE if network else sys.stderr)
            if network:
                observation = json.loads(result.stdout)
                target = 'com.webos.app.home' if '--stock' in command else 'requested destination'
                if result.returncode == 0:
                    first, stable = observation['first_expected_foreground_ms'], observation['stable_foreground_ms']
                    if not (observation['status'] == 'pass' and observation['path'] == 'network HOME'
                            and observation['start'] == 'com.webos.app.mediadiscovery'
                            and ('--expect-overlay' not in command or observation.get('surface') == 'overlay')
                            and ('--expect-card' not in command or observation.get('surface') == 'card')
                            and observation['start_confirmed'] is True and observation['home_sent'] is True
                            and observation['actual'] == observation['expected'] == target
                            and type(first) is int and type(stable) is int and 0 <= first <= stable - 1000
                            and 'cleanup' not in observation):
                        raise ValueError('Incomplete network readback')
                outcome = 'passed' if not result.returncode else 'blocked' if observation['status'] == 'blocked' else 'failed'
                results[case] = dict(outcome=outcome, readback=observation)
            else:
                results[case] = dict(outcome='failed' if result.returncode else 'passed')
        except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
            results[case] = dict(outcome='blocked')
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--since', help='Full source SHA of the preceding verified ledger entry')
    parser.add_argument('--artifact', type=Path, help='Pinned signed QA directory (reads GitHub)')
    parser.add_argument('--prior-catalog', type=Path, help='Directory with the previous signed bootstrap catalog')
    parser.add_argument('--run', action='store_true', help='Run selected checks locally')
    parser.add_argument('--network-home', choices=('stock', 'card', 'overlay'), help='Also send one paired network HOME')
    parser.add_argument('--device-replay', action='store_true', help='Also run simulated input via Developer Mode')
    args = parser.parse_args(argv)
    if args.prior_catalog and not (args.since and args.artifact):
        parser.error('Comparison needs --artifact and --since')
    if (args.network_home or args.device_replay) and not args.run:
        parser.error('Device checks require --run')
    git = INPUTS['git']
    if git('status', '--porcelain'):
        parser.error('Use a clean checkout')
    head = git('rev-parse', 'HEAD').decode().strip()
    report = dict(head=head, baseline=args.since, release_acceptance=False)
    try:
        selected = source_scope(args.since, head)
        if args.artifact:
            selected.update(artifact_scope(args, head, report))
    except Exception:
        parser.error('Cannot verify source or signed QA inputs. No checks started.')
    plan = list(commands(selected, args.network_home, args.device_replay))
    report.update(scope=sorted(selected), checks=[case for case, _ in plan],
                  network_target=args.network_home, physical_input='unverified')
    if args.run:
        report['results'] = execute(plan)
    print(json.dumps(report, indent=2))
    return int(any(item['outcome'] != 'passed' for item in report.get('results', {}).values()))


if __name__ == '__main__':
    sys.exit(main())
