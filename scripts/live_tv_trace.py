"""Private, offline join of network HOME samples and installer Live TV records."""
import json

TUNER = 'com.webos.app.livetv'
APPS = {TUNER: 'tuner', 'com.webos.app.home': 'lg', 'com.webos.app.cpcover': 'cpcover',
        'click.cytv.home': 'home', 'click.cytv.overlay': 'ribbon', '': 'blank'}
KINDS = {'_WEBOS_WINDOW_TYPE_CARD': 'card', '_WEBOS_WINDOW_TYPE_OVERLAY': 'overlay'}
TRIGGERS = ('home', 'foreground', 'launch-request', 'launch-result', 'launch-timeout',
            'presentation-context', 'presentation-progress', 'presentation-outcome', 'home-window',
            'relay-exit')
STATES = {
    'contextState': ('requested', 'superseded', 'replied', 'unavailable', 'write-failed'),
    'windowState': ('unavailable', 'not-listed', 'hidden', 'overlay', 'card', 'listed'),
    'windowStage': ('received', 'status', 'context', 'unobserved'),
    'outcome': ('full', 'overlay', 'timeout', 'busy', 'superseded', 'invalid', 'late',
                'received', 'ready', 'blur', 'hidden', 'pagehide', 'back', 'frame',
                'startup-timeout', 'activation-error', 'no-signal'),
}


def role(app):
    return APPS.get(app, 'other') if isinstance(app, str) else 'unknown'


def sample(current, visible):
    return {'foreground': role(current),
            'layers': sorted(role(x['appId']) + '/' + KINDS.get(x['windowType'], 'other')
                             for x in visible)}


def verdict(samples, surface):
    times = [0, *(row['ms'] for row in samples), 12000]
    # Allow one missed polling interval. Never infer a miss across a longer hole.
    if (len(samples) != len(set(times[1:-1])) or
            any(not 0 <= b - a <= 500 for a, b in zip(times, times[1:]))):
        return 'blocked', 'incomplete-layer-window'
    first = None
    for row in samples:
        layers = row['layers']
        if surface == 'card':
            matched = layers == ['home/card'] and row['foreground'] == 'home'
        else:
            matched = layers == ['ribbon/overlay', 'tuner/card']
        if matched and first is None:
            first = row['ms']
        elif not matched and first is not None:
            return 'fail', 'destination-unstable'
    if first is None:
        return 'fail', 'destination-not-observed'
    if samples[-1]['ms'] - first < 1000:
        return 'blocked', 'stability-unconfirmed'
    return 'pass', 'stable-destination'


def helper_event(record, ms):
    event = {'ms': ms, 'trigger': record['trigger'], 'foreground': role(record.get('foreground'))}
    for key in ('homeSequence', 'launchSequence'):
        value = record.get(key)
        if type(value) is int and 0 <= value <= 10**15:
            event[key] = value
    for key in ('watchedExit', 'openingKept', 'returnValue', 'generationMatched',
                'rendererReady', 'visible', 'focused'):
        if type(record.get(key)) is bool:
            event[key] = record[key]
    for key, choices in STATES.items():
        if record.get(key) in choices:
            event[key] = record[key]
    return event


def correlate(trace, report, offset):
    """Both clocks use epoch milliseconds. Offset is TV minus host."""
    start = trace['home_epoch_ms']
    if (type(start) is not int or trace['home_sent'] is not True or
            trace['start_confirmed'] is not True or trace['path'] != 'network HOME' or
            trace['surface'] not in ('card', 'overlay')):
        raise ValueError
    timeline = []
    # Rebuild even our own saved output. Never echo arbitrary report fields.
    roles = (*APPS.values(), 'other', 'unknown')
    allowed = {app + '/' + kind for app in roles for kind in ('card', 'overlay', 'other')}
    for row in trace['samples']:
        if (type(row['ms']) is not int or not 0 <= row['ms'] <= 12000 or
                row['foreground'] not in roles or not isinstance(row['layers'], list) or
                not row['layers'] or any(layer not in allowed for layer in row['layers'])):
            raise ValueError
        timeline.append({key: row[key] for key in ('ms', 'foreground', 'layers')})
    status, reason = verdict(timeline, trace['surface'])
    if trace.get('status') == 'blocked':
        status, reason = 'blocked', 'incomplete-layer-window'
    result = {'surface': trace['surface'], 'timeline': timeline,
              'layers_status': status, 'layers_reason': reason,
              'helper': 'unavailable', 'relay_home': 'unknown', 'status': 'blocked'}
    capture = report.get('helper_diagnostics')
    if not isinstance(capture, dict) or capture.get('scenario') != 'live-tv':
        return result
    records = capture.get('records')
    if not isinstance(records, list) or not records:
        return result
    if any(not isinstance(r, dict) or not isinstance(r.get('trigger'), str) for r in records):
        return result
    times = [r['time'] - start - offset for r in records if type(r.get('time')) is int]
    if len(times) != len(records) or times != sorted(times) or times[-1] < 0 or times[0] > 12000:
        return result
    # Helper emits a heartbeat about once a second. A restart can reset both
    # counters even if the recording session survives.
    complete = (times[0] <= 0 and times[-1] >= 12000 and
                not any(0 < ms <= 12000 and r.get('trigger') in ('started', 'resumed', 'stopped')
                        for ms, r in zip(times, records)) and
                all(b - a <= 2500 for a, b in zip(times, times[1:]) if b > 0 and a < 12000))
    homes = 0
    for ms, record in zip(times, records):
        if 0 <= ms <= 12000 and record.get('trigger') in TRIGGERS:
            timeline.append(helper_event(record, ms))
            homes += record['trigger'] == 'home'
    timeline.sort(key=lambda event: event['ms'])
    result['helper'] = 'covered' if complete else 'partial'
    result['relay_home'] = ('multiple' if homes > 1 else 'observed' if homes else
                            'not-observed' if complete else 'unknown')
    if complete and homes <= 1:
        result['status'] = result['layers_status']
    return result


def read_correlation(paths, offset):
    try:
        trace = json.loads(paths[0].read_text())
        try:
            report = json.loads(paths[1].read_text())
        except (OSError, ValueError, RecursionError):
            report = {}
        return correlate(trace, report if isinstance(report, dict) else {}, offset)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return {'status': 'blocked', 'reason': 'invalid-correlation-input'}
