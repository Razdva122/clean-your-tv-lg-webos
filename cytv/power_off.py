"""Read-only, allowlisted power evidence for installer reports."""
from .diagnostic_context import choice, mapping

STATES = ('Active', 'Active Standby', 'Power Off', 'Power On', 'Screen Saver', 'Suspend', 'Reboot')
REASONS = ('remoteKey', 'rebootByFault', 'rebootToSuspend')
EVENTS = ('state-transition', 'power-off-reason', 'reboot-marker')
PROCESSING = ('Request Power Off', 'Request Active Standby', 'Prepare Active Standby', 'Screen Saver')
EVENT_LIMIT = 8

# Filter the system log on the TV. Neither log lines nor boot identifiers cross
# SSH. Read only a bounded suffix of an existing log, never a stream or command
# constructed from firmware replies.
HISTORY_COMMAND = r'''
export LC_ALL=C
kernel=$(tr -d '-' 2>/dev/null </proc/sys/kernel/random/boot_id)
journalctl -q -b -1 -n 1 --no-pager -o json 2>/dev/null |
    awk -v kernel="$kernel" '
    match($0, /[{,][[:space:]]*"_BOOT_ID"[[:space:]]*:[[:space:]]*"[a-f0-9]+"/) {
        prior = substr($0, RSTART, RLENGTH)
        sub(/^.*:[[:space:]]*"/, "", prior)
        sub(/"$/, "", prior)
        if (length(kernel) == 32 && kernel ~ /^[a-f0-9]+$/ &&
            length(prior) == 32 && prior ~ /^[a-f0-9]+$/ && prior != kernel)
            print "boot\tdifferent-previous-boot"
    }'
if [ -f /var/log/messages ] && log=$(tail -c 262144 /var/log/messages 2>/dev/null); then
    printf 'history\tread\n'
    printf '%s\n' "$log" | awk '
    function field(key, values,    pattern, value) {
        pattern = "(^|[[:space:]{,])\"?" key "\"?[[:space:]]*[:=][[:space:]]*\"?"
        if (!match(message, pattern)) return ""
        value = substr(message, RSTART + RLENGTH)
        if (!match(value, "^(" values ")([\"[:space:],;}]|$)")) return ""
        return substr(value, RSTART, RLENGTH - (substr(value, RLENGTH, 1) ~ /[\"[:space:],;}]/))
    }
    {
        if (!match($0, /(^|[[:space:]])tvpowerd(\[[0-9]+\])?:/)) next
        message = substr($0, RSTART + RLENGTH)
        reason = field("PowerOffReason", "remoteKey|rebootByFault|rebootToSuspend")
        if (message ~ /(^|[^[:alnum:]_])NL_POWER_STATE([^[:alnum:]_]|$)/) {
            states = "Active Standby|Power Off|Power On|Screen Saver|Suspend|Reboot|Active"
            printf "event\tstate-transition\t%s\t%s\t%s\n", field("old", states), field("new", states), reason
        } else if (message ~ /(^|[^[:alnum:]_])PowerOffReason([^[:alnum:]_]|$)/) {
            printf "event\tpower-off-reason\t\t\t%s\n", reason
        } else if (match(message, /(^|[^[:alnum:]_.-])(rebootByFault|rebootToSuspend)([^[:alnum:]_.-]|$)/)) {
            marker = substr(message, RSTART, RLENGTH)
            gsub(/^[^[:alnum:]]+|[^[:alnum:]]+$/, "", marker)
            printf "event\treboot-marker\t\t\t%s\n", marker
        }
    }' | tail -n 8
fi
'''.strip()


def summary(value):
    """Apply the same allowlist to live and retained report context."""
    value = mapping(value)
    current = mapping(value.get('current'))
    result = {
        'history': choice(value.get('history'), ('read', 'unavailable'), 'unavailable'),
        'boot_identity': choice(value.get('boot_identity'), ('different-previous-boot',), 'unknown'),
        'current': {'status': choice(current.get('status'), ('read', 'invalid'), 'unavailable')},
        'events': [],
    }
    if result['current']['status'] == 'read':
        for key, allowed in (('state', STATES), ('on_off', ('on', 'off')), ('processing', PROCESSING)):
            if (accepted := choice(current.get(key), allowed, None)) is not None:
                result['current'][key] = accepted
        if type(current.get('processing')) is bool:
            result['current']['processing'] = current['processing']
    events = value.get('events')
    if result['history'] == 'read' and type(events) is list:
        for record in events[-EVENT_LIMIT:]:
            record = mapping(record)
            if (event := choice(record.get('event'), EVENTS, None)) is None:
                continue
            safe = {'event': event}
            for key, allowed in (('previous_state', STATES), ('state', STATES), ('reason', REASONS)):
                if (accepted := choice(record.get(key), allowed, None)) is not None:
                    safe[key] = accepted
            result['events'].append(safe)
    return result


def parse_history(raw):
    value = {'history': 'unavailable', 'boot_identity': 'unknown', 'events': []}
    if not isinstance(raw, str) or len(raw) > 2048:
        return value
    for line in raw.splitlines():
        fields = line.split('\t')
        if fields == ['history', 'read']:
            value['history'] = 'read'
        elif fields == ['boot', 'different-previous-boot']:
            value['boot_identity'] = fields[1]
        elif len(fields) == 5 and fields[0] == 'event':
            value['events'].append(dict(zip(('event', 'previous_state', 'state', 'reason'), fields[1:])))
    clean = summary(value)
    del clean['current']
    return clean


def collect(remote):
    try:
        observation = parse_history(remote.run(HISTORY_COMMAND, timeout=5))
    except Exception:
        observation = parse_history(None)
    try:
        reply = mapping(remote.luna('com.webos.service.tvpower/power/getPowerState', {}, timeout=3))
        if reply.get('returnValue') is True:
            status = 'read' if reply.get('state') in STATES else 'invalid'
            observation['current'] = {'status': status, 'state': reply.get('state'),
                                      'on_off': reply.get('onOff'), 'processing': reply.get('processing')}
    except Exception:
        pass
    return summary(observation)
