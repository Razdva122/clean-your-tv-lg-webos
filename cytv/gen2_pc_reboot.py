"""Observe the requested TV restart even when snapshot boot reuses a kernel UUID."""
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

from .errors import UserError, connection_interrupted


UUID = re.compile(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}')
OPERATION = re.compile(r'[a-f0-9]{32}')
# The sole write is mkdir of a per-operation empty directory on volatile storage.
# Even on firmware with a non-sticky /tmp, disappearance alone has no authority.
PROBE = r"""
var fs = require('fs');
var parent = fs.lstatSync('/tmp');
var mounts = fs.readFileSync('/proc/mounts', 'utf8').split('\n');
if (process.getuid() !== 0 || !parent.isDirectory() || parent.uid !== 0 ||
    !mounts.some(function (line) { return /^\S+ \/tmp (tmpfs|ramfs) /.test(line); }))
  throw Error('Unexpected volatile directory');
var path = '/tmp/cytv-gen2-restart-' + operation;
if (create) {
  try { fs.mkdirSync(path, 448); }
  catch (error) { if (error.code !== 'EEXIST') throw error; }
}
var stat;
try { stat = fs.lstatSync(path); }
catch (error) { if (error.code !== 'ENOENT') throw error; }
if (stat && (!stat.isDirectory() || stat.uid !== 0 || (stat.mode & 4095) !== 448))
  throw Error('Unexpected restart marker');
var kernel = fs.readFileSync('/proc/sys/kernel/random/boot_id', 'utf8').trim();
var uptime = Number(fs.readFileSync('/proc/uptime', 'utf8').split(' ')[0]);
console.log(JSON.stringify({kernel:kernel, uptime:uptime, dev:stat ? stat.dev : null,
                            ino:stat ? stat.ino : null}));
"""


def _refuse():
    raise UserError('The TV restart could not be verified. Keep the saved migration and reconnect to the same TV.',
                    reason_code='restart-unverified')


def _clock_session():
    try:
        if sys.platform == 'darwin':
            if sys.version_info < (3, 10):
                return None  # Cross-process monotonic time on macOS requires Python 3.10.
            value = subprocess.check_output(['/usr/sbin/sysctl', '-n', 'kern.bootsessionuuid'],
                                            text=True, timeout=2, stderr=subprocess.DEVNULL)
        elif sys.platform.startswith('linux'):
            try:
                offsets = Path('/proc/self/timens_offsets').read_text()
            except FileNotFoundError:
                pass
            else:
                if not re.search(r'^monotonic[ \t]+0[ \t]+0[ \t]*$', offsets, re.MULTILINE):
                    return None
            value = Path('/proc/sys/kernel/random/boot_id').read_text()
        elif sys.platform == 'win32':
            import ctypes
            from uuid import UUID as BootIdentifier

            # SystemBootEnvironmentInformation starts with a Windows GUID.
            info = ctypes.create_string_buffer(32)
            query = ctypes.WinDLL('ntdll.dll').NtQuerySystemInformation
            if query(90, info, ctypes.sizeof(info), None) != 0 or not any(info.raw[:16]):
                return None
            value = str(BootIdentifier(bytes_le=info.raw[:16]))
        else:
            return None
        value = value.strip().lower()
        return value if UUID.fullmatch(value) else None
    except (AttributeError, OSError, subprocess.SubprocessError):
        return None


def _number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def valid(proof, operation):
    return (isinstance(proof, dict)
            and set(proof) == {'operation', 'kernel', 'uptime', 'dev', 'ino', 'host_session', 'observed'}
            and isinstance(operation, str) and OPERATION.fullmatch(operation) is not None
            and proof['operation'] == operation
            and isinstance(proof['kernel'], str) and UUID.fullmatch(proof['kernel']) is not None
            and _number(proof['uptime']) and _number(proof['observed'])
            and all(type(proof[k]) is int and 0 <= proof[k] <= 2**53 - 1 for k in ('dev', 'ino'))
            and (proof['host_session'] is None or isinstance(proof['host_session'], str)
                 and UUID.fullmatch(proof['host_session']) is not None))


def _probe(installer, operation, create):
    if not isinstance(operation, str) or not OPERATION.fullmatch(operation):
        _refuse()
    preamble = 'var operation = %s, create = %s;\n' % (json.dumps(operation), json.dumps(create))
    value = json.loads(installer.remote.run('/usr/bin/node', data=(preamble + PROBE).encode(), timeout=8))
    if (not isinstance(value, dict) or set(value) != {'kernel', 'uptime', 'dev', 'ino'}
            or not isinstance(value['kernel'], str) or not UUID.fullmatch(value['kernel'])
            or not _number(value['uptime'])
            or not (value['dev'] is None and value['ino'] is None
                    or all(type(value[k]) is int and 0 <= value[k] <= 2**53 - 1 for k in ('dev', 'ino')))):
        _refuse()
    return value


def preflight(installer):
    # Exercise the same mount, kernel and uptime probes before removing Home.
    _probe(installer, '0' * 32, False)


def capture(installer, operation):
    proof = _probe(installer, operation, True)
    # Take this timestamp after the SSH reply, so later elapsed time is a lower bound.
    proof.update(operation=operation, host_session=_clock_session(), observed=time.monotonic())
    if not valid(proof, operation):
        _refuse()
    return proof


def changed(installer, proof):
    if not isinstance(proof, dict) or not valid(proof, proof.get('operation')):
        _refuse()
    now = time.monotonic()
    current = _probe(installer, proof['operation'], False)
    if current['ino'] is not None:
        if (current['dev'], current['ino']) != (proof['dev'], proof['ino']):
            _refuse()
        return False
    if current['kernel'] != proof['kernel'] or current['uptime'] < proof['uptime']:
        return True
    # The PC may reconnect long after boot. A matching PC boot session lets us
    # establish a reset even when current TV uptime exceeds the old sample.
    if proof['host_session'] and _clock_session() == proof['host_session']:
        elapsed = max(0, now - proof['observed'])
        # Allow sampling granularity and oscillator drift during an extended absence.
        return current['uptime'] < proof['uptime'] + elapsed * 0.999 - 2
    return False


def restart(installer, reconnect, proof):
    """Submit at most once. The caller persists the restart intent before this call."""
    if not callable(reconnect) or not isinstance(proof, dict) or not valid(proof, proof.get('operation')):
        _refuse()
    try:
        installer.remote.run('/sbin/reboot', timeout=10)
    except Exception as error:
        if not connection_interrupted(error) and getattr(error, 'reason_code', None) not in (
                'ssh-exit-status-missing', 'operation-timeout'):
            raise
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        time.sleep(2)
        try:
            installer.remote = reconnect()
            if changed(installer, proof):
                return
        except Exception as error:
            if not connection_interrupted(error):
                raise
    _refuse()
