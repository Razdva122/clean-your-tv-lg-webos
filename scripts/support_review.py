"""Group GitHub issue exports offline. Run python -m scripts.support_review --help."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

from cytv import diagnostic_context as context
from cytv.failure_help import GUIDES
from cytv.home_scenarios import SCENARIOS

REASONS = set((*context.REASONS, *context.HOMEBREW_REPORT_REASONS,
               *context.PACKAGE_FAILURE_REASONS, *GUIDES, 'home-button-check-failed',
               'shell-abi-unconfirmed', 'shell-elf-not-arm32')) - {'unknown', 'user-error'}
FIELDS = {'Edition', 'Installer version', 'Reason', 'Observed phase', 'Observed operation',
          'Previous attempt phase', 'Later observation', 'Helper scenario'}
TOPICS = (
    ('cleanup', r'\b(uninstall|removal|cleanup|remove existing)\b'),
    ('recovery', r'\b(recovery|pending operation|coordinator-submitted)\b'),
    ('connection', r'\b(ssh|connection|pairing)\b'),
    ('Home', r'\b(home|helper|back|standby|focus)\b'),
    ('installation', r'\b(install|installation|deploy|activation|update|устанавливается)\b'),
)
MANUAL = ('manual', '-', 'review', None)


def classify(title, body):
    """Return only fixed labels and validated versions, never arbitrary issue text."""
    fields = {}
    for line in body.splitlines():
        key, sep, value = line.strip().partition(':')
        if sep and key in FIELDS:
            value = value.strip()
            if fields.setdefault(key, value) != value:
                return MANUAL
    if not fields.keys() - {'Edition', 'Installer version'}:
        title = title.lower()
        edition = ('No-root' if re.search(r'\bno[- ]root\b', title)
                   else 'Root' if re.search(r'\broot\b', title) else '-')
        for topic, pattern in TOPICS:
            if re.search(pattern, title):
                return 'title', edition, topic, None
        return MANUAL

    edition = fields.get('Edition')
    if edition not in ('Root', 'No-root'):
        return MANUAL
    version = context.version(fields.get('Installer version'))
    reason = fields.get('Reason')
    phase = fields.get('Observed phase')
    if 'Later observation' in fields:
        # Legacy drafts give the version of the earlier attempt only.
        later = re.match(r'[\w-]+ at [\w-]+ \(([\w-]+)\)', fields['Later observation'])
        if not later or later[1] not in REASONS:
            return MANUAL
        return 'reason', edition, later[1], None
    if 'Previous attempt phase' in fields:
        return MANUAL
    scenario = fields.get('Helper scenario')
    if edition == 'No-root' and fields.get('Observed operation') == 'home-diagnostics' and scenario in SCENARIOS:
        return 'draft', edition, 'helper/' + scenario, version
    if reason in REASONS:
        return 'reason', edition, reason, version
    if reason in ('unknown', 'user-error') and phase in context.PHASES:
        return 'phase', edition, phase, version
    return MANUAL


def review(rows, minutes=None):
    if not isinstance(rows, list):
        raise ValueError('Expected an issue list')
    if minutes is None:
        minutes = {}
    if not isinstance(minutes, dict) or any(
            not re.fullmatch(r'[1-9][0-9]*', key) or type(value) is not int or value < 0
            for key, value in minutes.items()):
        raise ValueError('Expected active minutes by issue number')
    seen = {}
    groups = defaultdict(list)
    for row in rows:
        if (not isinstance(row, dict) or type(row.get('number')) is not int or row['number'] <= 0
                or row.get('state') not in ('OPEN', 'CLOSED')
                or not all(isinstance(row.get(k), str) for k in ('title', 'body'))):
            raise ValueError('Invalid issue row')
        number = row['number']
        if number in seen:
            if seen[number] != row:
                raise ValueError('Conflicting issue snapshots')
            continue
        seen[number] = row
        source, edition, symptom, version = classify(row['title'], row['body'])
        groups[source, edition, symptom].append((number, row['state'], version))

    lines = ['| Evidence | Edition | Topic | Issues | Open | Active min (coverage) | Versions | References |',
             '| --- | --- | --- | ---: | ---: | --- | --- | --- |']
    def priority(key):
        measured = sum(minutes.get(str(n), 0) for n, _, _ in groups[key])
        return -measured, -len(groups[key]), key

    for key in sorted(groups, key=priority):
        entries = sorted(groups[key])
        count = len(entries)
        opened = sum(state == 'OPEN' for _, state, _ in entries)
        known = [minutes[str(n)] for n, _, _ in entries if str(n) in minutes]
        duration = f'{sum(known)} ({len(known)}/{count})' if known else 'unknown'
        versions = ', '.join(sorted({v or 'unknown' for _, _, v in entries}))
        refs = ', '.join(f'#{n}' for n, _, _ in entries)
        lines.append('| ' + ' | '.join((*key, str(count), str(opened), duration, versions, refs)) + ' |')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description='Read gh issue list --json number,title,body,state from stdin.')
    parser.add_argument('--minutes', type=Path, help='Local JSON object mapping issue numbers to active minutes')
    args = parser.parse_args()
    try:
        minutes = json.loads(args.minutes.read_text(encoding='utf-8')) if args.minutes else {}
        if not isinstance(minutes, dict):
            raise ValueError('Expected minutes by issue number')
        print(review(json.load(sys.stdin), minutes))
    except (OSError, ValueError):
        parser.error('Check the issue export and optional minutes file for invalid or conflicting data.')


if __name__ == '__main__':
    main()
