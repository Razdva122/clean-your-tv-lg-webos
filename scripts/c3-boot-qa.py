#!/usr/bin/env python3
"""Arm before a supervised AC cycle. No SSAP connection or remote input."""
import argparse
from contextlib import closing
from importlib import import_module
import json
import logging
from pathlib import Path
import re
import shlex
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
PROBE = (HERE/'c3_boot_sample.py').read_bytes()
# System Python installations have neither private binding file. Never
# silently switch interpreters when either half of a binding is present.
COMMAND = ('cd /var/lib/clean-your-tv-root || exit 1; '
           'if test -e python-launcher || test -L python-launcher || '
           'test -e python-runtime.json || test -L python-runtime.json; then '
           'test -f python-launcher && test ! -L python-launcher && '
           'test -f python-runtime.json && test ! -L python-runtime.json || exit 1; '
           'set -- "$PWD/python-launcher"; else set -- /usr/bin/python3; fi; '
           'exec "$1" -I -B - ')


def check(ok):
    if not ok:
        raise ValueError('invalid observation')


def digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)


def redacted(row):
    # Rebuild an allowlisted result. Never forward remote text or identifiers.
    check(digest(row['session']) and digest(row['attempt']))
    check(row['lease'] in ('active', 'waiting-input', 'unverified'))
    check(row['phase'] in ('starting', 'trial', 'active'))
    check(all(type(row[k]) is bool for k in ('enabled', 'guardian', 'pulse', 'gap')))
    check(type(row['uptime']) in (float, int) and 0 <= row['uptime'] < 1e9)
    check(isinstance(row['events'], list) and len(row['events']) <= 24)
    for event in row['events']:
        check(isinstance(event, list) and len(event) == 4)
        reader, at, reason, channel = event
        check(type(reader) is int and 0 < reader < 10000 and type(at) in (float, int)
              and 0 <= at <= row['uptime'])
        check(reason in ('keys_held', 'input_unavailable', 'check_sent', 'ping_sent', 'wait_sent'))
        check(channel in ('magic', 'ir', 'both', None))
    return {k: row[k] for k in ('uptime', 'enabled', 'phase', 'guardian', 'pulse', 'lease', 'gap', 'events')}


def read(remote, cursor):
    command = COMMAND + shlex.quote(json.dumps(cursor))
    return json.loads(remote.run(command, data=PROBE, timeout=8))


def watch(connect, emit, timeout=600, duration=120):
    with closing(connect()) as remote:
        cursor = read(remote, None)['cursor']
    check(len(cursor) == 3 and digest(cursor[0]) and all(type(n) is int and n >= 0 for n in cursor[1:]))
    emit({'status': 'armed'})
    deadline = time.monotonic() + timeout
    session = attempt = None
    remote = None
    count = 0
    interrupted = False
    try:
        while time.monotonic() < deadline:
            try:
                if remote is None:
                    remote = connect()
                row = read(remote, cursor)
            except Exception:
                if session and not interrupted:
                    emit({'status': 'sample-unavailable'})
                    interrupted = True
                if remote is not None:
                    remote.close()
                    remote = None
                time.sleep(2)
                continue
            if row == {'same': True}:
                time.sleep(2)
                continue
            interrupted = False
            result = redacted(row)
            check(row['session'] != cursor[0])
            if session is None:
                session = row['session']
                deadline = time.monotonic() + duration
            check(session == row['session'])
            if attempt != row['attempt']:
                attempt = row['attempt']
                count += 1
            emit(dict(result, attempt=count))
            time.sleep(1)
    finally:
        if remote is not None:
            remote.close()
    if session is None:
        return 'no-new-session-sampled'
    return 'observation-interrupted' if interrupted else 'window-ended'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--arm', required=True, action='store_true',
                        help='Start one bounded observation on the saved C3 Root profile')
    parser.parse_args()
    logging.disable(logging.CRITICAL)
    from cytv.state import Store
    from cytv.transport import SSH
    qa = import_module('tv-qa')
    host, _, _ = qa.saved_profile(qa.PROFILE.expanduser())
    store = Store()

    def refuse(_):
        raise ValueError('noninteractive authentication required')

    def emit(row):
        print(json.dumps(row), flush=True)

    with store.lock({'host': host}):
        profiles = [p for p in store.profiles(require_operation_profiles=True) if p['host'] == host]
        check(not any(store.pending(p) for p in profiles))
        profile, = [p for p in profiles if p['edition'] == 'root']

        def connect():
            return SSH.connect(profile, store.device_dir(profile), refuse, lambda *_: False, persist=False)

        status = watch(connect, emit)
        emit({'status': status})
        return 0 if status == 'window-ended' else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        sys.exit('Observation blocked. Check the saved profile, SSH pin and active Desktop Root baseline.')
