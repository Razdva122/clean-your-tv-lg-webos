"""Passive Root Doctor observation of the compositor emergency input channel."""

# Shared read-only ioctl helper. Neither probe consumes events.
_QUERY = """
import errno
import fcntl
import os
import stat

def query(fd, number, size):
    buffer = bytearray(size)
    fcntl.ioctl(fd, 0x80000000 | (size << 16) | (ord('E') << 8) | number, buffer, True)
    return buffer
"""

PROBE = _QUERY + """
def unregistered_character_node(path):
    if not os.path.isdir('/sys/dev/char'):
        return False
    info = os.lstat(path)
    if not stat.S_ISCHR(info.st_mode):
        return False
    device = '/sys/dev/char/%d:%d' % (os.major(info.st_rdev), os.minor(info.st_rdev))
    try:
        os.lstat(device)
    except FileNotFoundError:
        return True
    return False

def observe():
    match = None
    try:
        for entry in os.listdir('/dev/input'):
            if not entry.startswith('event'):
                continue
            path = '/dev/input/' + entry
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError as error:
                if error.errno == errno.ENXIO and unregistered_character_node(path):
                    continue
                raise
            try:
                if not stat.S_ISCHR(os.fstat(fd).st_mode):
                    return 'unavailable'
                name = query(fd, 6, 256).split(bytes(1), 1)[0]
                if name == b'LGE M-RCU - Builtin [0]':
                    if match is not None:
                        return 'ambiguous'
                    match, fd = fd, None
            finally:
                if fd is not None:
                    os.close(fd)
        if match is None:
            return 'missing'
        keys = query(match, 0x21, 128)
        home, back = (int(bool(keys[key // 8] & (1 << (key % 8)))) for key in (773, 412))
        return 'unique %d %d' % (home, back)
    except OSError:
        return 'unavailable'
    finally:
        if match is not None:
            os.close(match)

print(observe())
"""

# Sample the same two channels as the profile reader. Never export button
# identities, device names, event streams or raw bitmaps.
READINESS = _QUERY + """
import time
names = (b'LGE M-RCU - Builtin [0]', b'LGE RCU')

def sample():
    states = {}
    for entry in os.listdir('/dev/input'):
        if not entry.startswith('event'):
            continue
        try:
            fd = os.open('/dev/input/' + entry, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as exc:
            if exc.errno in (errno.ENODEV, errno.ENXIO, errno.ENOENT):
                continue
            raise
        try:
            if not stat.S_ISCHR(os.fstat(fd).st_mode):
                raise ValueError()
            name = bytes(query(fd, 6, 256)).split(bytes(1), 1)[0]
            if name not in names:
                continue
            if name in states:
                states[name] = 'ambiguous'
                continue
            keys = query(fd, 0x21, 128)
            if not all(keys[k // 8] & (1 << (k % 8)) for k in (773, 412)):
                states[name] = 'unsupported'
                continue
            flags = int.from_bytes(query(fd, 0x18, 256), 'little')
            states[name] = ('released' if not flags else
                            'cursor-only' if name == names[0] and flags == 1 << 1198 else 'held')
        finally:
            os.close(fd)
    return [states.get(name, 'missing') for name in names]

try:
    first = sample()
    time.sleep(1)
    print(*[a if a == b else 'changed' for a, b in zip(first, sample())])
except (OSError, ValueError):
    print('unavailable')
"""


def readiness_summary(value):
    allowed = ('released', 'held', 'missing', 'unsupported', 'ambiguous', 'changed')
    if (isinstance(value, dict) and value.get('magic') in (*allowed, 'cursor-only')
            and value.get('ir') in allowed):
        return {key: value[key] for key in ('magic', 'ir')}
    return {'state': 'unavailable'}


def readiness(remote, command):
    try:
        magic, ir = remote.run(command, data=READINESS.encode(), timeout=6).split()
        return readiness_summary({'magic': magic, 'ir': ir})
    except Exception:
        return {'state': 'unavailable'}


def observe(remote, command):
    try:
        reply = remote.run(command, data=PROBE.encode(), timeout=5).strip()
    except Exception:
        return {'state': 'unavailable'}
    if reply in ('missing', 'ambiguous'):
        return {'state': reply}
    if reply in ('unique 0 0', 'unique 0 1', 'unique 1 0', 'unique 1 1'):
        _, home, back = reply.split()
        return {'state': 'unique', 'home': home == '1', 'back': back == '1'}
    return {'state': 'unavailable'}


def summary(value):
    if isinstance(value, dict):
        state = value.get('state')
        if state in ('missing', 'ambiguous'):
            return {'state': state}
        if state == 'unique' and all(type(value.get(key)) is bool for key in ('home', 'back')):
            return {key: value[key] for key in ('state', 'home', 'back')}
    return {'state': 'unavailable'}


# Without a working TV Python, read only the kernel's advertised key codes.
# The modalias uses comma-terminated hexadecimal codes (773 = 305, 412 = 19C).
# Keep names, identifiers and all other keys on the TV. Never open event nodes.
SYSFS = r'''
export LC_ALL=C
capabilities() {
    IFS= read -r alias < "$1/modalias" || { echo unavailable; return; }
    printf '%s\n' "$alias" | awk '
    /^input:b[0-9A-F]+v[0-9A-F]+p[0-9A-F]+e[0-9A-F]+-e([0-9A-F]+,)*k([0-9A-F]+,)*r/ {
        split($0, parts, /-e|k|r/)
        if (("," parts[2]) !~ /,1,/) {print "unavailable"; exit}
        home = ("," parts[3]) ~ /,305,/
        back = ("," parts[3]) ~ /,19C,/
        print home ? (back ? "home-back" : "home-only") : (back ? "back-only" : "neither")
        exit
    }
    {print "unavailable"}'
}
magic=missing
ir=missing
for device in /sys/class/input/event[0-9]*/device; do
    IFS= read -r name < "$device/name" || exit 1
    case "$name" in
        'LGE M-RCU - Builtin [0]')
            if [ "$magic" = missing ]; then magic=$(capabilities "$device"); else magic=ambiguous; fi ;;
        'LGE RCU')
            if [ "$ir" = missing ]; then ir=$(capabilities "$device"); else ir=ambiguous; fi ;;
    esac
done
printf '%s %s\n' "$magic" "$ir"
'''


def sysfs_summary(value):
    from .diagnostic_context import choice, mapping
    allowed = ('missing', 'ambiguous', 'home-back', 'home-only', 'back-only', 'neither')
    return {key: choice(mapping(value).get(key), allowed, 'unavailable') for key in ('magic', 'ir')}


def sysfs_capabilities(remote):
    try:
        magic, ir = remote.run(SYSFS, timeout=5).split()
        return sysfs_summary({'magic': magic, 'ir': ir})
    except Exception:
        return sysfs_summary({})
