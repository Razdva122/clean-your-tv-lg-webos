"""Read the existing Root Home contract before preparing new runtime/packages."""
import json
import re
import shlex

from .errors import UserError, TVCommandError, TVRejected

CALLS = {
    'home-settings': ('com.webos.settingsservice/getSystemSettings', {'category':'general','keys':['defaultApps']}),
    'home-profiles': ('com.webos.service.systemprofile/getProfiles', {'names':['defaultApps','idleApp'],'subscribe':False}),
}
REASONS = ('readable', 'rejected', 'invalid-reply', 'unconfirmed', 'not-checked',
           'service-absent', 'setting-not-found')
C3_SYSTEM_UI_SHA256 = 'dcd028507bfe9c81061aa70141c34a6ade08bac68fe9cc0dbb6771db7cf5e4b3'
C3_SETTINGS = ('absent', 'lg', 'other', 'invalid-reply', 'unconfirmed', 'not-checked')
COMPOSITOR_FAILURES = (
    'c1-probe-failed', 'system-info-request-failed', 'system-info-invalid',
    'keyfilters-request-failed', 'keyfilters-not-configured', 'keyfilters-incompatible', 'keyfilters-service-absent',
    'native-home-request-failed',
    'native-home-unavailable', 'native-home-incompatible', 'native-home-script',
)
KEYFILTER_PROBE_STATES = ('timeout', 'rejected', 'unconfirmed', 'invalid-reply', 'not-configured',
                          'incompatible', 'readable', 'service-absent')
KEYFILTER_PREDICATES = (
    'configs-not-object', 'entries-not-list', 'entry-count-invalid', 'entry-not-object',
    'file-invalid', 'path-outside-contract', 'handler-invalid',
    'system-filter-missing', 'system-filter-duplicate',
)
NATIVE_HOME_PREDICATES = (
    'readable', 'request-failed', 'unavailable', 'invalid-output', 'metadata-invalid',
    'size-out-of-range', 'vendor-filesystem-unverified', 'mode-invalid',
    'shell-header-invalid', 'home-script', 'home-header-invalid',
)
C1_PROBE_STATES = ('admitted', 'request-failed', 'identity-rejected', 'identity-outside-contract',
                   'native-home-rejected')
RIBBON_PROBE_STATES = ('readable', 'rejected', 'timeout', 'invalid-reply', 'unconfirmed')
LEGACY_RIBBON = 'This TV uses the LG Home ribbon and has no System Profile or KeyFilters support.'
NATIVE_HOME_UNAVAILABLE_MESSAGE = 'Root cannot control Home on this TV.'
UNSUPPORTED_EXPERIMENTAL_HOME = ('legacy-ribbon', 'native-home-unavailable',
                                 'keyfilters-not-configured', 'keyfilters-service-absent')


def keyfilter_probe(info, state, code=None, *, predicate=None):
    if info is None:
        return
    result = info['root_keyfilters_probe'] = {'state': state}
    if predicate is not None:
        result['predicate'] = predicate
    if type(code) is int and -(2**31) <= code < 2**31:
        result['error_code'] = code


class RootCapabilityError(UserError):
    def __init__(self, message='Required Root Home interfaces could not be verified. Setup stopped; keep recovery data and save the report.',
                 *, experimental_failure=None):
        super().__init__(message, reason_code='root-home-interfaces')
        self.experimental_failure = experimental_failure


class ExistingHomeFilterError(RootCapabilityError):
    """A reinstallation hint only. The filter remains a failed admission check."""
    def __init__(self):
        super().__init__('Installation stopped before package submission.', experimental_failure='keyfilters-incompatible')


class NativeHomeScriptError(RootCapabilityError):
    reason = 'native-home-script'
    detail = 'The Home executable path currently points to a script.'

    def __init__(self):
        super().__init__(self.detail)
        self.reason_code = self.reason


class ForeignHomeHandoffRequired(NativeHomeScriptError):
    reason = 'foreign-home-handoff-required'
    detail = 'Another Home integration covers LG Home. This installer cannot restore it safely.'


class NoRootAlternativeError(RootCapabilityError):
    """Root Home is unavailable and setup can offer No-root."""


class LegacyRibbonError(NoRootAlternativeError):
    def __init__(self):
        super().__init__(LEGACY_RIBBON, experimental_failure='legacy-ribbon')


def ribbon_probe(remote):
    try:
        reply = remote.luna('com.webos.surfacemanager.home/getCurrentHomeUIState', {},
                            timeout=5, allow_missing_return=True)
    except TVRejected:
        return 'rejected'
    except TimeoutError:
        return 'timeout'
    except Exception:
        return 'unconfirmed'
    if not isinstance(reply, dict):
        return 'invalid-reply'
    if reply.get('returnValue') is False or any(key in reply for key in ('errorCode', 'errorText', 'errorMessage')):
        return 'rejected'
    if reply.get('returnValue', True) is not True:
        return 'invalid-reply'
    entries = reply.get('homeUIState')
    if not isinstance(entries, list):
        return 'invalid-reply'
    home = [item for item in entries if isinstance(item, dict) and item.get('uiType') == 'home']
    return 'readable' if len(home) == 1 and type(home[0].get('visibility')) is bool else 'invalid-reply'



def valid(name, reply):
    try:
        if not isinstance(reply, dict) or reply.get('returnValue') is not True:
            return False
        if name == 'home-settings':
            defaults = reply['settings']['defaultApps']
            return isinstance(defaults,dict) and ('home' not in defaults or route(defaults['home']))
        profiles = reply['profiles']
        return (type(profiles['idleApp']['support']) is bool and
                route(profiles['defaultApps']['categories']['home']) and route(profiles['idleApp']['appId']))
    except (KeyError, TypeError):
        return False


def route(value):
    return isinstance(value,str) and bool(value) and value.strip()==value


# Reading the existing userland shell and Home ELF also works before the TV has
# a usable Python runtime. No input from the TV is interpolated into this command.
NATIVE_HOME_UNAVAILABLE = 42
NATIVE_HEADERS = f"""set -e
export LC_ALL=C
home=/usr/bin/com.webos.app.home
test ! -L /usr && test ! -L /usr/bin && test ! -L "$home" && test -f "$home" && test -x "$home" || exit {NATIVE_HOME_UNAVAILABLE}
stat -c '%u %h %a %s' "$home"
od -An -v -tu1 -N52 /bin/sh
printf '\nCYTV_HOME_ELF\n'
od -An -v -tu1 -N52 "$home"
printf '\nCYTV_HOME_FS\n'
stat -f -c '%t' "$home" 2>/dev/null || printf 'unknown\n'
"""

NATIVE_HOME_MOUNT_STATES = (
    'absent', 'file-mount', 'stacked-file-mounts', 'file-and-parent-mounts',
    'parent-overlay', 'parent-mount', 'multiple-parent-mounts', 'unknown',
)
UNSUPPORTED_HOME_MOUNTS = {
    'stacked-file-mounts', 'file-and-parent-mounts', 'parent-overlay',
    'parent-mount', 'multiple-parent-mounts',
}


def native_home_script_error(info):
    if info.get('root_native_home_mount') in UNSUPPORTED_HOME_MOUNTS:
        return ForeignHomeHandoffRequired()
    return NativeHomeScriptError()


NATIVE_HOME_MOUNT_AWK = """'
    {
        if (NR > 8192) { invalid = 1; exit }
        for (sep = 7; sep <= NF && $sep != "-"; sep++) {}
        if (sep + 3 != NF || $1 !~ /^[0-9]+$/ || $2 !~ /^[0-9]+$/ || substr($5, 1, 1) != "/") {
            invalid = 1
            exit
        }
        if ($5 == "/usr/bin/com.webos.app.home") files++
        if ($5 == "/usr" || $5 == "/usr/bin") {
            parents++
            if ($(sep + 1) == "overlay") overlay = 1
        }
    }
    END {
        if (invalid || !NR) print "unknown"
        else if (files > 1) print "stacked-file-mounts"
        else if (files && parents) print "file-and-parent-mounts"
        else if (files) print "file-mount"
        else if (parents > 1) print "multiple-parent-mounts"
        else if (overlay) print "parent-overlay"
        else if (parents) print "parent-mount"
        else print "absent"
    }'"""
NATIVE_HOME_MOUNT_PROBE = 'LC_ALL=C awk ' + NATIVE_HOME_MOUNT_AWK + ' /proc/self/mountinfo'


# Read-only admission of a compositor entry-file adapter. Runtime attachment and
# rollback are rechecked by the device backend before it may acquire Home.
EMBEDDED_HEADERS = NATIVE_HEADERS.replace(
    'home=/usr/bin/com.webos.app.home',
    'home=/usr/bin/surface-manager-starfish'
) + r"""
test ! -e /usr/bin/com.webos.app.home && test ! -L /usr/bin/com.webos.app.home
case "$(readlink /proc/1/exe)" in */init.upstart) ;; *) exit 1 ;; esac
test -f /etc/init/surface-manager.conf
test ! -L /etc/init/surface-manager.conf
test -x /sbin/initctl && test ! -L /sbin/initctl
grep -q 'LSM_MAIN_QML' /usr/bin/surface-manager-starfish
grep -q 'qrc:///main.qml' /usr/bin/surface-manager-starfish
grep -q 'exec.* /usr/bin/surface-manager-starfish' /etc/init/surface-manager.conf
! grep -q 'LSM_MAIN_QML' /etc/init/surface-manager.conf
/sbin/initctl help | grep -q 'start'
printf '\nCYTV_EMBEDDED_READY\n'
"""


def embedded_compositor(remote):
    try:
        response = remote.run(EMBEDDED_HEADERS, timeout=8)
    except Exception:
        return False
    if not isinstance(response, str) or not response.endswith("\nCYTV_EMBEDDED_READY\n"):
        return False
    return native_headers_valid(response.removesuffix("\nCYTV_EMBEDDED_READY\n"))


W18H_COMPOSITOR_SHA256 = '5b1ff581d4d3ed82630b8eed784739fbc23bbc68eaf71e219fcdd4b49e0e0d07'
W18H_COMPOSITOR = '/usr/bin/surface-manager-starfish'


def embedded_keyfilter(remote):
    # This firmware's volatile loader and embedded ribbon were exercised
    # offline. The device independently validates the rest of that closure.
    try:
        fingerprint = remote.run(
            'test ! -e /usr/bin/com.webos.app.home && test ! -L /usr/bin/com.webos.app.home'
            f' && test ! -L {W18H_COMPOSITOR} && sha256sum {W18H_COMPOSITOR}', timeout=5)
    except Exception:
        return False
    return isinstance(fingerprint, str) and fingerprint.split() == [W18H_COMPOSITOR_SHA256, W18H_COMPOSITOR]


def arm32_elf(dump):
    fields = dump.split()
    if len(fields) != 52 or any(not re.fullmatch(r'[0-9]{1,3}', value) or int(value) > 255 for value in fields):
        return False
    header = bytes(int(value) for value in fields)
    return (header[:7] == b'\x7fELF\x01\x01\x01' and header[16:18] in (b'\x02\0', b'\x03\0')
            and header[18:24] == b'\x28\0\x01\0\0\0' and header[40:44] == b'\x34\0\x20\0'
            and int.from_bytes(header[28:32], 'little') >= 52 and header[44:46] != b'\0\0')


def clear_home_observations(info):
    for name in ('root_capabilities', 'root_capability_codes', 'root_compositor_failure',
                 'root_compositor_observation', 'root_c1_probe', 'root_keyfilters_probe',
                 'root_ribbon_probe', 'root_native_home_probe', 'root_native_home_mode',
                 'root_native_home_mount', 'root_c3_home', 'root_webos6_home', 'chooser_null', 'home_backend', 'home_backend_schema'):
        info.pop(name, None)


def clear_native_probe(info):
    for name in ('root_native_home_probe', 'root_native_home_mode', 'root_native_home_mount'):
        info.pop(name, None)


def native_headers_valid(result, info=None):
    return native_header_failure(result, info) is None


def native_header_failure(result, info=None):
    if info is not None:
        clear_native_probe(info)
    predicate = native_header_predicate(result, info)
    if info is not None:
        info['root_native_home_probe'] = predicate
    if predicate == 'readable':
        return None
    return 'native-home-script' if predicate == 'home-script' else 'native-home-incompatible'


def native_header_predicate(result, info):
    if not isinstance(result, str) or len(result) > 2048:
        return 'invalid-output'
    metadata, _, headers = result.partition('\n')
    meta = re.fullmatch(r'(0|[1-9][0-9]{0,9}) 1 ([0-7]{3,4}) ([0-9]{1,10})', metadata)
    if not meta or int(meta[1]) >= 2**32 - 1:
        return 'metadata-invalid'
    if not 52 <= int(meta[3]) <= 16*1024*1024:
        return 'size-out-of-range'
    mode = int(meta[2], 8)
    shell, separator, home = headers.partition('CYTV_HOME_ELF')
    home, filesystem_marker, filesystem = home.partition('CYTV_HOME_FS')
    # SquashFS identifies non-root stock Home without relying on a particular UID.
    if meta[1] != '0' and (not filesystem_marker or filesystem.strip() != '73717368'):
        return 'vendor-filesystem-unverified'
    if not mode & 0o111 or mode & 0o7022:
        if info is not None:
            info['root_native_home_mode'] = format(mode, '04o')
        return 'mode-invalid'
    if not separator or not arm32_elf(shell):
        return 'shell-header-invalid'
    if home.split()[:2] == ['35', '33']:
        return 'home-script'
    return 'readable' if arm32_elf(home) else 'home-header-invalid'


def probe_native_home(remote, info=None, *, read_headers=None, strict=False, inspect_mount=True,
                      allow_unavailable=False):
    if info is not None:
        clear_native_probe(info)
    try:
        headers = read_headers() if read_headers else remote.run(NATIVE_HEADERS, timeout=5)
    except Exception as error:
        unavailable = isinstance(error, TVCommandError) and error.exit_status == NATIVE_HOME_UNAVAILABLE
        if info is not None:
            info['root_native_home_probe'] = 'unavailable' if unavailable else 'request-failed'
        if strict and not (allow_unavailable and unavailable):
            raise
        return 'native-home-unavailable' if unavailable else 'native-home-request-failed'
    failure = native_header_failure(headers, info)
    if failure == 'native-home-script' and info is not None and inspect_mount:
        try:
            response = remote.run(NATIVE_HOME_MOUNT_PROBE, timeout=5)
            mount = response.strip() if isinstance(response, str) else 'unknown'
        except Exception:
            if strict:
                raise
            mount = 'unknown'
        info['root_native_home_mount'] = mount if mount in NATIVE_HOME_MOUNT_STATES else 'unknown'
    return failure


VENDOR_FILTER = re.compile(r'/usr/lib/(?:qt5/)?qml/KeyFilters/[A-Za-z0-9_-]+\.js')
KEYFILTER_SOURCES = ('luma', 'cytv', 'home-chooser-directory', 'unknown')
KEYFILTER_FILE_STATES = ('present', 'missing', 'not-file', 'unknown')
KEYFILTER_STAT = """
var fs = require('fs');
var input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', function (chunk) { input += chunk; });
process.stdin.on('end', function () {
  process.stdout.write(JSON.stringify(JSON.parse(input).map(fileState)));
});
function fileState(path) {
  try {
    return fs.statSync(path).isFile() ? 'present' : 'not-file';
  } catch (error) {
    return error.code === 'ENOENT' || error.code === 'ENOTDIR' ? 'missing' : 'unknown';
  }
}
"""


HOME_FILTER = {'file': '/var/lib/clean-your-tv-root/runtime/c1-home-filter.js', 'handler': 'cytvC1HomeKey'}


def keyfilter_source(path, handler):
    if path == '/var/lib/luma-home/home-filter.js' and handler == 'lumaHomeKey':
        return 'luma'
    if handler == HOME_FILTER['handler'] and path in (
            HOME_FILTER['file'],
            '/var/lib/clean-your-tv-root/runtime/c1-ribbon-filter.js'):
        return 'cytv'
    if path.startswith('/var/lib/webosbrew/homechooser/'):
        return 'home-chooser-directory'
    return 'unknown'


def keyfilter_entries(remote, entries):
    """Check all non-vendor registrations in one read-only call, preserving order."""
    rows = []
    paths = []
    checked = []
    for entry in entries:
        path = entry.get('file') if isinstance(entry, dict) else None
        if not isinstance(path, str) or VENDOR_FILTER.fullmatch(path):
            continue
        row = {'source': 'unknown', 'file_state': 'unknown'}
        rows.append(row)
        if (len(path) > 1024 or not path.startswith('/') or '\0' in path
                or any(part in ('', '.', '..') for part in path[1:].split('/'))
                or re.search(r'[\ud800-\udfff]', path)):
            continue
        row['source'] = keyfilter_source(path, entry.get('handler'))
        paths.append(path)
        checked.append(row)
    if paths:
        command = 'unset NODE_OPTIONS NODE_PATH && /usr/bin/node -e ' + shlex.quote(KEYFILTER_STAT)
        try:
            states = json.loads(remote.run(command, data=json.dumps(paths).encode(), timeout=5))
        except Exception:
            return rows
        if isinstance(states, list) and len(states) == len(checked):
            for row, state in zip(checked, states):
                if state in KEYFILTER_FILE_STATES:
                    row['file_state'] = state
    return rows


def keyfilters_structure_failure(configs, key):
    if not isinstance(configs, dict):
        return 'configs-not-object'
    entries = configs.get(key)
    if not isinstance(entries, list):
        return 'entries-not-list'
    if not 1 <= len(entries) <= 128:
        return 'entry-count-invalid'
    for entry in entries:
        if not isinstance(entry, dict):
            return 'entry-not-object'
        file, handler = entry.get('file'), entry.get('handler')
        if not isinstance(file, str):
            return 'file-invalid'
        if not VENDOR_FILTER.fullmatch(file):
            return 'path-outside-contract'
        if not isinstance(handler, str) or not re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]{0,127}', handler):
            return 'handler-invalid'
    system_filters = sum(e['file'].endswith('/systemUi.js') and e['handler'] == 'handleSystemKeys' for e in entries)
    if system_filters != 1:
        return 'system-filter-duplicate' if system_filters else 'system-filter-missing'
    return None


def c3_setting(remote, selector):
    try:
        reply = remote.luna(CALLS['home-settings'][0], {'category':'general', **selector}, timeout=5)
    except Exception:
        return 'unconfirmed'
    if not valid('home-settings', reply) or any(k in reply for k in ('errorCode', 'errorText', 'errorMessage')):
        return 'invalid-reply'
    defaults = reply['settings']['defaultApps']
    if 'home' not in defaults:
        return 'absent'
    return 'lg' if defaults['home'] in ('com.webos.app.home', 'com.webos.app.fullhome') else 'other'


def c3_recovery_observation(remote, entries):
    """Preflight only. The TV independently verifies protected files before reserving setup."""
    bulk = c3_setting(remote, {'keys':['defaultApps']})
    result = {'bulk':bulk, 'single':'not-checked', 'destination':'unverified'}
    current = bulk
    if bulk == 'absent':
        current = result['single'] = c3_setting(remote, {'key':'defaultApps'})
    if current == 'lg':
        result['destination'] = 'lg'
    elif current == 'absent' and len(entries) == 18:
        try:
            raw = remote.run('head -c 65537 /etc/configd/layers/base/com.webos.surfacemanager.json', timeout=5)
            if len(raw.encode()) > 65536 or json.loads(raw).get('keyFilters') != entries:
                return result
            script = next(e['file'] for e in entries if e['file'].endswith('/systemUi.js')
                          and e['handler'] == 'handleSystemKeys')
            if script not in ('/usr/lib/qml/KeyFilters/systemUi.js', '/usr/lib/qt5/qml/KeyFilters/systemUi.js'):
                return result
            observed = remote.run('sha256sum ' + shlex.quote(script), timeout=5)
            if observed.split() == [C3_SYSTEM_UI_SHA256, script]:
                result['destination'] = 'factory-handler'
        except Exception:
            pass  # Diagnostics must not export raw settings, scripts or transport errors.
    return result


def compositor_failure(remote, info=None, *, read_headers=None, diagnose=False):
    """Return a diagnostic code for a failed host check, or None on success.

    Model and SDK are observations, not admission lists. Native Home and the
    vendor JS chain are required; the device rechecks their actual contract.
    """
    if info is not None:
        info.pop('root_keyfilters_probe', None)
        clear_native_probe(info)
    try:
        reply = remote.luna('com.webos.service.tv.systemproperty/getSystemInfo',
                            {'keys':['modelName','firmwareVersion','sdkVersion']}, timeout=5)
    except Exception:
        return 'system-info-request-failed'
    if isinstance(reply, dict) and reply.get('returnValue') is False:
        return 'system-info-request-failed'
    if (not isinstance(reply,dict) or reply.get('returnValue') is not True
            or not all(isinstance(reply.get(k),str) for k in ('modelName','firmwareVersion','sdkVersion'))
            or not re.fullmatch(r'[A-Za-z0-9._-]{1,128}', str(reply.get('modelName','')))
            or not re.fullmatch(r'\d{1,3}\.\d{1,3}\.\d{1,3}(?:-[A-Za-z0-9.]+)?',str(reply.get('firmwareVersion','')))
            or not re.fullmatch(r'\d{1,3}\.\d{1,3}\.\d{1,3}(?:-[A-Za-z0-9.]+)?',str(reply.get('sdkVersion','')))):
        return 'system-info-invalid'
    key = 'com.webos.surfacemanager.keyFilters'
    uri = 'com.webos.service.config/getConfigs'
    try:
        chain = remote.luna(uri, {'configNames':[key]}, timeout=5)
        if isinstance(chain, dict) and chain.get('returnValue') is False:
            raise TVRejected('', chain, uri)
    except TVRejected as error:
        if error.config_service_missing:
            keyfilter_probe(info, 'service-absent', error.luna.get('error_code'))
            return 'keyfilters-service-absent'
        keyfilter_probe(info, 'rejected', error.luna.get('error_code'))
        return 'keyfilters-request-failed'
    except TimeoutError:
        keyfilter_probe(info, 'timeout')
        return 'keyfilters-request-failed'
    except Exception:
        keyfilter_probe(info, 'unconfirmed')
        return 'keyfilters-request-failed'
    if not isinstance(chain, dict) or chain.get('returnValue') is not True:
        keyfilter_probe(info, 'invalid-reply')
        return 'keyfilters-request-failed'
    configs = chain.get('configs')
    entries = configs.get(key) if isinstance(configs, dict) else None
    if isinstance(configs, dict) and (key not in configs or entries == []):
        keyfilter_probe(info, 'not-configured')
        return 'keyfilters-not-configured'
    predicate = keyfilters_structure_failure(configs, key)
    if predicate is not None:
        keyfilter_probe(info, 'incompatible', predicate=predicate)
        if info is not None and predicate == 'path-outside-contract':
            probe = info['root_keyfilters_probe']
            probe['entries'] = keyfilter_entries(remote, entries)
            # Only the exact prepended entry with a present file and an otherwise
            # valid stock chain merits a restore hint. Never strip it for admission.
            if (entries[0] == HOME_FILTER and probe['entries'] == [{'source': 'cytv', 'file_state': 'present'}]
                    and keyfilters_structure_failure({key: entries[1:]}, key) is None
                    and all(entry['handler'] != HOME_FILTER['handler'] for entry in entries[1:])):
                probe['existing_home_filter'] = True
        return 'keyfilters-incompatible'
    keyfilter_probe(info, 'readable')
    failure = probe_native_home(remote, info, read_headers=read_headers)
    if diagnose and failure is None and info is not None and reply['sdkVersion'].startswith('6.'):
        from .doctor_webos6 import observe
        info['root_webos6_home'] = observe(remote, entries=entries)
    if (failure is None and info is not None
            and (reply['modelName'], reply['firmwareVersion'], reply['sdkVersion']) ==
            ('OLED55C37LA', '23.20.54', '9.2.1')):
        # Resuming a saved reinstall skips the optional metadata read. Keep the
        # exact identity checked here for setup_status after package delivery.
        info.update(modelName=reply['modelName'], firmwareVersion=reply['firmwareVersion'],
                    sdkVersion=reply['sdkVersion'])
        info['root_c3_home'] = c3_recovery_observation(remote, entries)
    return failure


def chooser_null(remote, reply, profiles):
    # This is only an installation prerequisite. The coordinator must still
    # verify the original Chooser removal before handing off the product lease.
    from .home_chooser import observe
    stock = 'com.webos.app.home'
    errors = ('errorCode', 'errorText', 'errorMessage')
    try:
        defaults = reply['settings']['defaultApps']
        if (reply['returnValue'] is not True or not isinstance(defaults, dict) or defaults['home'] not in (None, '')
                or any(k in reply or k in profiles for k in errors)
                or profiles['profiles']['defaultApps']['categories']['home'] != stock
                or profiles['profiles']['idleApp']['support'] is not True
                or profiles['profiles']['idleApp']['appId'] != stock):
            return False
        single = remote.luna(CALLS['home-settings'][0], {'category': 'general', 'key': 'defaultApps'}, timeout=5)
        return (single['returnValue'] is True and not any(k in single for k in errors)
                and single['settings']['defaultApps'] == defaults
                and observe(remote) == {'installed': True, 'launcher_active': False})
    except (KeyError, TypeError, OSError, RuntimeError):
        return False


def verify(remote, checklist, info, allow_compositor=False, *, diagnose=False, absent_profile_only=False,
           check_chooser=False):
    clear_home_observations(info)
    for name in CALLS:
        if name in checklist.results:
            checklist.update(name, 'pending', '')
    admission_error = None
    reasons = info['root_capabilities'] = dict.fromkeys(CALLS, 'not-checked')
    requirements = info.setdefault('root_requirements', {})
    codes = info['root_capability_codes'] = {}
    profiles = None
    for name in (('home-profiles','home-settings') if allow_compositor or check_chooser else CALLS):
        uri, payload = CALLS[name]
        rejection = None
        checklist.update(name, 'running')
        code = None
        try:
            reply = remote.luna(uri, payload, timeout=5)
            code = reply.get('errorCode') if isinstance(reply,dict) else None
            if isinstance(reply, dict) and reply.get('returnValue') is False:
                rejection = TVRejected('', reply, uri)
            reason = 'readable' if valid(name, reply) else 'invalid-reply'
            if name == 'home-profiles' and reason == 'readable':
                profiles = reply
            elif (name == 'home-settings' and reason == 'invalid-reply' and check_chooser
                  and profiles is not None and chooser_null(remote, reply, profiles)):
                info['chooser_null'] = True
                reason = 'readable'
        except TVRejected as error:
            rejection = error
            code = error.luna.get('error_code')
        except Exception:
            reason = 'unconfirmed'
        if rejection is not None:
            if name == 'home-profiles' and rejection.systemprofile_missing:
                reason = 'service-absent'
            elif name == 'home-settings' and rejection.system_setting_not_found:
                reason = 'setting-not-found'
            else:
                reason = 'rejected'
        if type(code) is int and -(2**31)<=code<2**31:
            codes[name] = code
        if allow_compositor and reason == 'service-absent':
            schema = 3
            header_reads = []

            def read_headers():
                if not header_reads:
                    try:
                        header_reads.append(remote.run(NATIVE_HEADERS, timeout=5))
                    except Exception as caught:
                        header_reads.append(caught)
                if isinstance(header_reads[0], Exception):
                    raise header_reads[0]
                return header_reads[0]

            read = read_headers if diagnose else None
            failure = compositor_failure(remote, info, read_headers=read, diagnose=diagnose)
            supported = failure is None
            if (diagnose and not supported and
                    ('root_native_home_probe' not in info or
                     (info['root_native_home_probe'] == 'home-script' and 'root_native_home_mount' not in info))):
                probe_native_home(remote, info, read_headers=read)
            embedded_candidate = failure in (
                'native-home-unavailable', 'keyfilters-not-configured',
                'keyfilters-service-absent', 'keyfilters-request-failed')
            if (not supported and allow_compositor and embedded_candidate
                    and embedded_compositor(remote)):
                supported = True
                schema = 4
            if not supported and allow_compositor and failure == 'native-home-unavailable' and embedded_keyfilter(remote):
                supported = True
                schema = 5
            reasons[name] = reason
            if supported:
                observation = info.get('root_c3_home')
                checklist.update(name,'unknown','System Profile is absent. Experimental compositor Home prerequisites passed; physical controls are unverified.')
                if observation:
                    bulk = observation['bulk']
                    reasons['home-settings'] = 'readable' if bulk in ('lg','other','absent') else bulk
                    verified = observation['destination'] in ('lg', 'factory-handler')
                    checklist.update('home-settings', 'pass' if verified else 'fail', '' if verified else
                                     'The required Home interface could not be read safely. No repair or routing change was attempted by this check.')
                    if not verified and not diagnose:
                        requirements['home-settings'] = 'fail'
                        raise RootCapabilityError()
                else:
                    checklist.update('home-settings','unknown','Profile settings are not required by compositor Home.')
                info.pop('root_native_home_mode', None)
                for key in CALLS:
                    requirements.pop(key, None)
                info['home_backend'] = 'c1-native-gate'
                info['home_backend_schema'] = schema
                return info['home_backend']
            if failure is not None:
                info['root_compositor_failure'] = failure
            # A rejected KeyFilters query alone cannot establish incompatibility.
            # When System Profile is absent, an independent native read can.
            keyfilters_rejected = (failure == 'keyfilters-request-failed' and
                                   info.get('root_keyfilters_probe', {}).get('state') == 'rejected')
            if not diagnose and keyfilters_rejected:
                probe_native_home(remote, info, inspect_mount=False)
            native_unavailable = failure == 'native-home-unavailable' or (
                keyfilters_rejected and info.get('root_native_home_probe') == 'unavailable')
            if failure == 'native-home-script':
                admission_error = native_home_script_error(info)
                detail = str(admission_error)
            elif (not diagnose and failure == 'keyfilters-incompatible'
                  and info.get('root_keyfilters_probe', {}).get('existing_home_filter')):
                admission_error = ExistingHomeFilterError()
                detail = str(admission_error)
            elif native_unavailable:
                detail = NATIVE_HOME_UNAVAILABLE_MESSAGE
                admission_error = NoRootAlternativeError(detail, experimental_failure='native-home-unavailable')
            else:
                if failure in ('keyfilters-not-configured', 'keyfilters-service-absent'):
                    info['root_ribbon_probe'] = ribbon_probe(remote)
                if info.get('root_ribbon_probe') == 'readable':
                    detail = LEGACY_RIBBON
                    admission_error = LegacyRibbonError()
                else:
                    detail = 'System Profile is absent and a supported experimental Home backend was not verified.'
                    admission_error = RootCapabilityError(experimental_failure=failure)
            status = ('fail' if failure == 'native-home-script' or
                      admission_error.experimental_failure in UNSUPPORTED_EXPERIMENTAL_HOME else 'unknown')
            requirements[name] = status
            checklist.update(name, status, detail)
            if not diagnose:
                raise admission_error
            continue
        reasons[name] = reason
        status = 'pass' if reason=='readable' else 'unknown' if reason=='unconfirmed' else 'fail'
        requirements[name] = status
        checklist.update(name,status, '' if status=='pass' else
                         'The required Home interface could not be read safely. No repair or routing change was attempted by this check.')
        if absent_profile_only and name == 'home-profiles':
            return None
    if admission_error is not None:
        raise admission_error
    if any(reason!='readable' for reason in reasons.values()):
        raise RootCapabilityError()
    info['home_backend'] = 'system-profile'
    return info['home_backend']
