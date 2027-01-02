"""One read-only Desktop Root sample. Sent over pinned SSH on stdin."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time


def events(stream, transaction, start, now):
    readers = {}
    result = []
    stream.seek(start)
    for line in stream:
        try:
            row = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(row, dict) or row.get('transaction') != transaction or (
                row.get('mode') != 'profile-rescan' or row.get('phase') != 'rescan'):
            continue
        pid, at, reason = row.get('pid'), row.get('uptime'), row.get('reason')
        if type(pid) is not int or type(at) not in (int, float) or not 0 <= at <= now:
            continue
        if row.get('event') == 'input-observer-wait' and reason in ('keys_held', 'input_unavailable'):
            readers[pid] = len(readers) + 1
        elif not (row.get('event') == 'input-observer-progress' and pid in readers
                  and reason in ('check_sent', 'ping_sent', 'wait_sent')):
            continue
        channel = row.get('channel')
        result.append([readers[pid], round(at, 3), reason,
                       channel if channel in ('magic', 'ir', 'both') else None])
    return result[-24:]


def sample(previous):
    state = Path('/var/lib/clean-your-tv-root')
    sys.path.insert(0, str(state/'runtime'))
    import device_adapter as d
    import intent_runtime as runtime
    import persistent_health as health
    from boot_gate import ROOT

    d.trusted_dir(state)
    d.trusted_dir(ROOT)
    session = runtime._read_session(ROOT/'session.json')
    kernel = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    if not session or session['kernel'] != kernel:
        raise ValueError('session unavailable')
    boot = kernel + ':session-' + session['token']
    # Use only the observed session even if startup is incomplete. The normal
    # boot_identity helper can create a session and lock when they are absent.
    runtime.boot_identity = lambda: boot
    identity = hashlib.sha256(boot.encode()).hexdigest()
    if previous and identity == previous[0]:
        return {'same': True}

    journal = d.safe_json(state/'profile-trial.json')
    transaction = journal['transaction']
    intent = health.context(transaction, check_home=False)
    guardian = d.active_guardian(journal)
    try:
        health.require_guardian(transaction)
        pulse = True
    except (OSError, ValueError):
        pulse = False
    try:
        lease = health.require_fresh(transaction, allow_wait=True)['state']
    except (OSError, ValueError):
        lease = 'unverified'
    fd = os.open(state/'emergency.log', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1:
            raise ValueError('unsafe log')
        now = time.monotonic()
        cursor = [identity, info.st_ino, info.st_size]
        if not previous:
            if not (guardian and pulse and lease == 'active' and intent['enabled']
                    and intent['phase'] == 'active'):
                raise ValueError('active baseline required')
            return {'cursor': cursor}
        start = previous[2]
        gap = previous[1] != info.st_ino or not 0 <= info.st_size - start <= 262144
        trace = [] if gap else events(stream, transaction, start, now)
    if d.safe_json(state/'profile-trial.json')['transaction'] != transaction:
        raise ValueError('attempt changed')
    return dict(session=identity, attempt=hashlib.sha256(transaction.encode()).hexdigest(),
                uptime=round(now, 3), guardian=guardian, pulse=pulse, lease=lease,
                enabled=intent['enabled'], phase=intent['phase'], gap=gap, events=trace)


if __name__ == '__main__':
    print(json.dumps(sample(json.loads(sys.argv[1]))))
