"""Read-only webOS 6 Root Doctor observations. Never used for Home admission."""
import json
import re

from .diagnostic_context import choice, mapping
from .errors import TVRejected
from .root_capabilities import CALLS, HOME_FILTER, keyfilters_structure_failure

KEY = 'com.webos.surfacemanager.keyFilters'
W21_HANDLERS = (
    'abbe33ff0b1bc44126f7115cdb51cb7bd5c5d51066504f61a15a19913010e3db',
    '3e6a31ecb65cac7a55adb38ae5c6ceed96675a13d2ae18212a825ccebc0d5743',
    'c2f58455b1f5255171ede3fe0d27b372f41aa3fef45829376ecc16910f1067df',  # LM21U 03.34.90
)
SCRIPTS = ('/usr/lib/qml/KeyFilters/systemUi.js', '/usr/lib/qt5/qml/KeyFilters/systemUi.js')
FACTORY = '''
file=/etc/configd/layers/base/com.webos.surfacemanager.json
test -f "$file" && test ! -L "$file" && head -c 65537 "$file"
'''
# Check only file presence. Calling the TV's boot identity helper could create
# a session, so never import the retained runtime or read any receipt contents.
BOOT_FILES = '''
for path in /tmp/clean-your-tv-root-boot/normal.json /var/luna/preferences/webosbrew_failsafe /var/lib/clean-your-tv-root/c1-keyfilter/w21-home-resume; do
    if test -L "$path"; then echo unavailable
    elif test -f "$path"; then echo present
    elif test -e "$path"; then echo unavailable
    else echo absent
    fi
done
'''
SETTINGS = ('db-miss', 'rejected', 'invalid', 'missing', 'lg', 'other')


def summary(value):
    value = mapping(value)
    fields = {'bulk': SETTINGS, 'single': SETTINGS, 'chain': ('factory', 'cytv-over-factory', 'different'),
              'handler': ('known-w21', 'other')}
    for key in ('marker', 'failsafe', 'receipt', 'session'):
        if key in value:
            fields[key] = ('present', 'absent')
    return {key: choice(value.get(key), allowed, 'unavailable') for key, allowed in fields.items()}


def setting(remote, selector):
    uri = CALLS['home-settings'][0]
    try:
        reply = remote.luna(uri, {'category': 'general', **selector}, timeout=5)
        if mapping(reply).get('returnValue') is False:
            raise TVRejected('', reply, uri)
        if (mapping(reply).get('returnValue') is not True
                or any(k in reply for k in ('errorCode', 'errorText', 'errorMessage'))):
            return 'invalid'
        if not isinstance(reply.get('settings'), dict):
            return 'invalid'
        defaults = reply['settings'].get('defaultApps')
        if isinstance(defaults, str):
            try:
                defaults = json.loads(defaults)
            except ValueError:
                return 'invalid'
        if defaults is None:
            return 'missing'
        if not isinstance(defaults, dict):
            return 'invalid'
        home = defaults.get('home')
        if home in (None, ''):
            return 'missing'
        if home in ('com.webos.app.home', 'com.webos.app.fullhome'):
            return 'lg'
        return 'other' if isinstance(home, str) else 'invalid'
    except TVRejected as error:
        return 'db-miss' if error.webos6_db_miss else 'rejected'
    except Exception:
        return 'unavailable'


def encoded_chain(entries):
    if keyfilters_structure_failure({KEY: entries}, KEY):
        raise ValueError('Unrecognized filter list')
    if len(json.dumps(entries, allow_nan=False)) > 16384:
        raise ValueError('Oversized filter list')
    return json.dumps(entries, sort_keys=True, separators=(',', ':'), allow_nan=False)


def compare_factory(remote, entries, result):
    raw = remote.run(FACTORY, timeout=5)
    if len(raw.encode()) > 65536:
        return
    base = json.loads(raw)['keyFilters']
    factory = encoded_chain(base)
    # An active CYTV prefix is distinct from an exact stock match. No entry
    # is ever removed from the TV or from the list used for admission.
    if isinstance(entries, list):
        prefixed = entries[:1] == [HOME_FILTER]
        current = entries[1:] if prefixed else entries
        result['chain'] = 'different'
        if encoded_chain(current) == factory:
            result['chain'] = 'cytv-over-factory' if prefixed else 'factory'
    path = next(e['file'] for e in base if e['file'].endswith('/systemUi.js')
                and e['handler'] == 'handleSystemKeys')
    if path not in SCRIPTS:
        return
    # Only a fixed vendor filename can be sent to the shell.
    command = ('file=' + path + '\n'
               'test -f "$file" && test ! -L "$file" && '
               'test "$(stat -c %s "$file")" -le 262144 && sha256sum "$file"')
    digest, filename = remote.run(command, timeout=5).split()
    if filename == path and re.fullmatch('[a-f0-9]{64}', digest):
        result['handler'] = 'known-w21' if digest in W21_HANDLERS else 'other'


def observe(remote, *, entries=None, device=None):
    """Reuse fresh preflight's chain. Installed Root normally skips those reads."""
    result = {'bulk': setting(remote, {'keys': ['defaultApps']}),
              'single': setting(remote, {'key': 'defaultApps'})}
    if device is not None:
        result.update(marker='unavailable', failsafe='unavailable', receipt='unavailable', session='unavailable')
        intent = mapping(device.get('intent'))
        if type(intent.get('enabled')) is bool and 'session' not in intent:
            result['session'] = 'absent'
        elif (intent.get('enabled') is True and intent.get('phase') == 'active'
              and isinstance(intent.get('boot'), str) and isinstance(intent.get('session'), str)
              and re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', intent['boot'])
              and re.fullmatch(intent['boot'] + r':session-[a-f0-9]{32}', intent['session'])):
            result['session'] = 'present'
        try:
            result['marker'], result['failsafe'], result['receipt'] = remote.run(BOOT_FILES, timeout=5).split()
        except Exception:
            pass
        try:
            reply = remote.luna('com.webos.service.config/getConfigs', {'configNames': [KEY]}, timeout=5)
            if reply.get('returnValue') is True:
                entries = reply['configs'][KEY]
        except Exception:
            pass
    try:
        compare_factory(remote, entries, result)
    except Exception:
        pass  # Keep independent observations and the original Doctor result.
    return summary(result)
