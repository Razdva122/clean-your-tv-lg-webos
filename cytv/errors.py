import errno
import re


TV_NOT_READY = 'TV is asleep or still starting. Turn it on with the remote and wait for the Home screen.'
TV_STORAGE_FULL = 'The TV reported insufficient storage space. Free space on the affected TV partition; deleting apps may free a different partition.'
TV_STORAGE_RAMFS = 'The TV uses ramfs for /tmp, so available temporary storage could not be measured.'
COMPUTER_STORAGE_FULL = 'Not enough space on this computer. Free space on the system or temporary drive.'
ROOT_CLEANUP_ACCESS_REQUIRED = 'Some project files require Root access to finish removal.'

ROOT_UPDATE_RECOVERY_REASONS = (
    'root-update-install-outcome-unknown',
    'root-update-rollback-outcome-unknown',
)


def is_storage_full(error):
    return isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT)


def reports_storage_full(data):
    # Recognize fixed OS diagnostics only; never display remote paths or prose.
    return b'No space left on device' in data or b'Disk quota exceeded' in data


STALE_HOME_SOURCE = 'The TV still lists the removed Clean Your TV app as a source.'


class UserError(RuntimeError):
    """An installer-owned message which contains no remote data or credentials."""
    def __init__(self, message, *, reason_code='user-error'):
        super().__init__(message)
        self.reason_code = reason_code


LOCAL_RECOVERY_REASONS = ('directory-owner', 'directory-permissions', 'directory-type',
                          'directory-access', 'storage-unavailable', 'operation-invalid', 'operation-access', 'profile-access', 'profile-invalid',
                          'capsule-missing', 'capsule-permissions', 'capsule-unsafe',
                          'capsule-changed', 'capsule-invalid', 'capsule-access', 'source-incompatible')


def local_recovery_details(value):
    value = value if type(value) is dict else {}
    result = {key: value.get(key) if type(value.get(key)) is str and value[key] in allowed else 'unknown'
              for key, allowed in (('reason', LOCAL_RECOVERY_REASONS),
                                   ('location', ('profile', 'ancestor', 'capsule', 'operation')))}
    mode = value.get('mode')
    if type(mode) is str and re.fullmatch('[0-7]{4}', mode):
        result['mode'] = mode
    if type(value.get('owner')) is str and value['owner'] in ('root', 'current-user', 'other'):
        result['owner'] = value['owner']
    return result


SAVED_PROFILE_ACCESS = 'Some saved TV connections could not be read. Close other installer windows and check file permissions for your account, then try again.'


class LocalRecoveryError(UserError):
    """Fixed local failure categories; no paths, account names or raw exceptions."""
    def __init__(self, reason, location='capsule', *, mode=None, owner=None, storage_full=False, write_precheck=False):
        self.local_recovery = local_recovery_details(dict(reason=reason, location=location, mode=mode, owner=owner))
        self.write_precheck = write_precheck
        reason = self.local_recovery['reason']
        if reason == 'profile-access':
            super().__init__(SAVED_PROFILE_ACCESS)
            return
        if reason == 'profile-invalid':
            super().__init__('A saved TV connection is invalid. Keep the saved connection and recovery data.')
            return
        message = ('Local recovery storage could not be verified.' if reason.startswith('directory-') or reason in ('storage-unavailable', 'operation-access') else
                   'The original private recovery file is missing.' if reason == 'capsule-missing' else
                   'The saved recovery operation is incompatible with this installer.' if reason == 'source-incompatible' else
                   'The original private recovery file could not be verified.')
        super().__init__((COMPUTER_STORAGE_FULL if storage_full else message) + ' Recovery data was kept.',
                         reason_code=('computer-storage-full' if storage_full else
                                      'computer-storage-unavailable' if write_precheck else 'pending-operation'))


def connection_interrupted(error):
    """Transient transport loss only; credentials and host trust never retry."""
    return (getattr(error, 'reason_code', None) == 'connection-interrupted'
            or isinstance(error, (ConnectionError, TimeoutError))
            or type(error).__name__ in ('SSHException', 'NoValidConnectionsError'))



class PythonCacheError(UserError):
    """Allowlisted host acquisition failure; never carry remote exception text."""
    DOWNLOAD_ERROR = 'The private Python download could not be verified. Check the connection or prepare the Python cache again.'
    CACHE_ERROR = 'The private Python cache is unsafe or damaged. Remove its pinned archive and prepare the cache again.'
    CACHE_ACCESS_ERROR = ('The private Python cache could not be read or saved. '
                          'Check write access to the application data folder and try again.')

    def __init__(self, reason='unknown'):
        self.reason = reason if reason in ('network', 'tls', 'http', 'response-policy',
            'size', 'sha256', 'deadline', 'cache-access', 'cache-replace', 'cache-invalid') else 'unknown'
        messages = {
            'cache-invalid': self.CACHE_ERROR,
            'cache-access': self.CACHE_ACCESS_ERROR,
            'cache-replace': self.CACHE_ACCESS_ERROR,
        }
        super().__init__(messages.get(self.reason, self.DOWNLOAD_ERROR))


class PythonPreflightError(UserError):
    """Fixed reason plus bounded counters; never retain remote error text."""
    def __init__(self, reason='unknown', available_kib=None, required_kib=None, wam_session_kib=None):
        self.reason = reason if reason in ('abi', 'ownership', 'space', 'space-query', 'tools') else 'unknown'
        for key, value in (('available_kib', available_kib), ('required_kib', required_kib), ('wam_session_kib', wam_session_kib)):
            setattr(self, key, value if type(value) is int and 0 <= value <= 2**53 - 1 else None)
        messages = {
            'abi': 'Private Python requires compatible ARM32 soft-float EABI5 userspace. The TV ABI check failed.',
            'ownership': 'Private Python needs real root-owned runtime directories without group or other write access. The directory safety check failed.',
            'space-query': 'Could not read available space in /var/lib. No private Python was installed.',
            'tools': 'Private Python could not verify root access or safe system tools. No runtime was installed.',
            'unknown': 'Private Python compatibility could not be verified. No runtime was installed.',
        }
        if self.reason == 'space' and self.available_kib is not None and self.required_kib is not None:
            message = 'Not enough space for private Python: {available} MiB free in /var/lib; {required} MiB required.'.format(
                available=format((self.available_kib * 10 // 1024) / 10, '.1f').removesuffix('.0'),
                required=format(((self.required_kib * 10 + 1023) // 1024) / 10, '.1f').removesuffix('.0'))
            message += '\nStorage shortfall: {shortfall} MiB.'.format(
                shortfall=format(((max(0, self.required_kib-self.available_kib)*10+1023)//1024)/10, '.1f'))
            if self.wam_session_kib:
                message += '\nWAM Session Storage uses {size} MiB and may contribute to low space. Review the recovery guide before clearing app state.'.format(
                    size=format(self.wam_session_kib / 1024, '.1f').removesuffix('.0'))
            message += '\nYou can cancel and free space yourself. Use the manual cleanup guide and recheck /var/lib; removing apps may free a different partition.'
            message += '\nClose TV apps first. This deletes app session state and may sign you out or lose unsaved work.'
            message += '\nhttps://github.com/Razdva122/clean-your-tv-lg-webos/blob/release/next/docs/WAM-CLEANUP.md'
        else:
            message = messages.get(self.reason, messages['unknown'])
        super().__init__(message)


LUNA_STATES = ('installing', 'installed', 'removing', 'removed', 'success', 'failed', 'error',
               'install failed', 'remove failed')
# Fixed LG OSE installer categories, not arbitrary details.reason text or a retail contract.
PACKAGE_FAILURE_REASONS = ('FAILED_INTERNAL_ERROR', 'FAILED_CREATE_TMP',
                          'FAILED_NOT_ENOUGH_TEMP_SPACE', 'FAILED_NOT_ENOUGH_INSTALL_SPACE',
                          'FAILED_PACKAGEFILE_NOT_FOUND', 'FAILED_PACKAGEFILE_CORRUPT',
                          'FAILED_VERIFY', 'FAILED_IPKG_INSTALL', 'FAILED_INSTALL')


class TVRejected(UserError):
    """A definite negative TV reply, distinct from an unknown connection outcome."""
    def __init__(self, message, reply=None, uri=None):
        super().__init__(message)
        reply = reply if isinstance(reply, dict) else {}
        closing_ribbon = (uri in ('com.webos.applicationManager/closeByAppId',
                                  'com.webos.applicationManager/dev/closeByAppId')
                          and reply.get('returnValue') is False and type(reply.get('errorCode')) is int)
        self.ribbon_not_running = (closing_ribbon and reply['errorCode'] == 40
                                   and reply.get('errorText') == 'com.gathin.tvhome.ribbon is not running')
        self.overlay_not_running = (closing_ribbon and reply['errorCode'] == 40
                                    and reply.get('errorText') == 'click.cytv.overlay is not running')
        self.close_method_missing = (closing_ribbon and reply['errorCode'] == -1
                                     and reply.get('errorText') in ('Unknown method closeByAppId',
                                                                   'Unknown method "closeByAppId" for category "/"'))
        self.wam_codecache_unsupported = (
            uri == 'com.webos.service.webappmanager/clearBrowsingData'
            and reply.get('returnValue') is False
            and type(reply.get('errorCode')) is int and reply['errorCode'] == 3002
            and reply.get('errorText') == 'Unknown data: codecache')
        self.systemprofile_missing = (
            uri == 'com.webos.service.systemprofile/getProfiles'
            and reply.get('returnValue') is False
            and type(reply.get('errorCode')) is int and reply['errorCode'] == -1
            and reply.get('errorText') == 'Service does not exist: com.webos.service.systemprofile.')
        self.system_setting_not_found = (
            uri == 'com.webos.settingsservice/getSystemSettings'
            and reply.get('returnValue') is False
            and reply.get('errorCode', False) is None
            and reply.get('errorText') == 'There is no matched result from DB')
        # Doctor needs the exact W21 shape before the transport drops the reply.
        # Keep the existing System Profile admission classification independent.
        self.webos6_db_miss = (
            uri == 'com.webos.settingsservice/getSystemSettings'
            and reply.get('returnValue') is False and reply.get('errorCode') is None
            and reply.get('errorText') == 'There is no matched result from DB'
            and reply.keys() <= {'returnValue', 'errorText', 'errorCode', 'category', 'method', 'subscribed'}
            and reply.get('method', 'getSystemSettings') == 'getSystemSettings'
            and reply.get('category', 'general') == 'general' and reply.get('subscribed', False) is False)
        self.config_service_missing = (
            uri == 'com.webos.service.config/getConfigs'
            and reply.get('returnValue') is False
            and type(reply.get('errorCode')) is int and reply['errorCode'] == -1
            and reply.get('errorText') == 'Service does not exist: com.webos.service.config.')
        self.package_status_denied = (
            uri == 'com.webos.appInstallService/status'
            and reply.get('returnValue') is False
            and type(reply.get('errorCode')) is int and reply['errorCode'] == -1
            and 'status' not in reply and 'statusValue' not in reply
            and reply.get('details', {}) == {})
        details = reply.get('details', {})
        well_formed_details = isinstance(details, dict)
        self.malformed_reply = (not well_formed_details and reply.get('returnValue') is not False
                                and 'errorCode' not in reply)
        details = details if well_formed_details else {}
        def number(value):
            if isinstance(value, str) and re.fullmatch(r'-?[0-9]{1,10}', value):
                value = int(value)
            return value if type(value) is int and -(2**31) <= value < 2**31 else None
        status = details.get('state')
        status = status.lower() if isinstance(status, str) else 'unknown'
        self.luna = {
            'operation': {'com.webos.appInstallService/dev/install':'package-install',
                          'com.webos.appInstallService/dev/remove':'package-remove',
                          'com.webos.appInstallService/status':'package-status',
                          'com.local.nativehome.service/disable':'helper-disable',
                          'com.webos.service.eim/deleteDevice':'eim-delete-device',
                          'com.webos.applicationManager/launch':'application-launch'}.get(uri, 'luna-call'),
            'error_code': number(reply.get('errorCode')),
            'details_error_code': number(details.get('errorCode')),
            'status_value': number(reply.get('statusValue')),
            'state': status if status in LUNA_STATES else 'unknown',
            'return_value': reply.get('returnValue') if type(reply.get('returnValue')) is bool else None,
        }
        self._removal_rejection_ids = None
        if self.luna['operation'] == 'package-remove' and well_formed_details and (
                self.luna['return_value'] is False or self.luna['error_code'] is not None
                or self.luna['details_error_code'] is not None
                or self.luna['state'] in ('failed', 'error', 'remove failed')):
            ids = tuple(item['id'] for item in (reply, details) if 'id' in item)
            if all(isinstance(app, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,128}', app) for app in ids):
                self._removal_rejection_ids = ids
        if 'reason' in details:
            reason = details['reason']
            self.luna['reason'] = reason if isinstance(reason, str) and reason in PACKAGE_FAILURE_REASONS else 'unknown'

        if (self.luna['operation'] == 'package-install' and self.luna.get('reason') in
                ('FAILED_NOT_ENOUGH_TEMP_SPACE', 'FAILED_NOT_ENOUGH_INSTALL_SPACE')):
            self.reason_code = 'tv-storage-full'
            self.args = (TV_STORAGE_FULL,)

    def definite_package_removal_rejection(self, app):
        ids = self._removal_rejection_ids
        return ids is not None and all(target == app for target in ids)


class ExistingRoot(UserError):
    """A previous Root deployment needs an explicit reinstall decision."""


class TVCommandError(UserError):
    """A failed or unconfirmed SSH command, never remote output."""
    def __init__(self, exit_status, *, storage_full=False):
        if exit_status == -1:
            message = ('SSH closed without an exit status. The TV command outcome is unknown. '
                       'Save the diagnostic report and keep recovery data.')
            reason = 'ssh-exit-status-missing'
        elif storage_full:
            message = TV_STORAGE_FULL
            reason = 'tv-storage-full'
        else:
            message = 'TV command failed. Save the diagnostic report and keep recovery data.'
            reason = 'user-error'
        super().__init__(message, reason_code=reason)
        self.exit_status = exit_status if type(exit_status) is int and -1 <= exit_status <= 255 else None

    @property
    def diagnostic_reason(self):
        return 'ssh-exit-status-missing' if self.exit_status == -1 else 'ssh-command-failed'


class DeveloperKeyError(UserError):
    """A Key Server failure with a fixed reason code, never key material."""
    def __init__(self, message, reason_code):
        super().__init__(message)
        self.reason_code = reason_code if reason_code in (
            'key-server-unavailable', 'response-redirect', 'response-size',
            'response-format', 'key-unlock') else 'unknown'


class TVConnectionError(UserError):
    """An SSAP failure with allowlisted protocol metadata, never remote text."""
    def __init__(self, message, close_code=None, reason_code='connection-closed'):
        super().__init__(message)
        self.close_code = close_code if isinstance(close_code, int) and 1000 <= close_code <= 4999 else None
        self.reason_code = reason_code if reason_code in (
            'tv-not-ready', 'connection-closed', 'pairing-timeout', 'pairing-rejected',
            'pairing-connection-refused') else 'connection-closed'


class TVNotReady(TVConnectionError):
    def __init__(self):
        super().__init__(TV_NOT_READY,
                         close_code=1008, reason_code='tv-not-ready')


def root_restore_failure_details(value):
    """Keep fixed restore diagnostics, never arguments or native reply text."""
    if not isinstance(value, dict):
        return {}
    result = {}
    check = value.get('restore_check')
    if check in ('native-restore-unverified', 'native-stop-unverified', 'stock-home-unverified',
                 'controller-stop-unverified', 'stock-routing-unverified', 'intent-write-failed',
                 'stock-foreground-unavailable', 'stock-foreground-unverified',
                 'stock-surface-unavailable', 'stock-surface-unverified',
                 'python-select', 'python-binding', 'support-start', 'support-no-diagnostic',
                 'updater-bundle-unverified', 'root-bundle-unverified', 'backend-unverified',
                 'routing-lock-unavailable', 'native-status-unverified', 'retained-attempt-unverified',
                 'filter-ownership-unverified', 'filter-chain-unverified',
                 'stock-destination-unverified', 'stock-destination-readback-unverified'):
        result['restore_check'] = check
    destination = value.get('destination_check')
    if (check in ('stock-destination-unverified', 'stock-destination-readback-unverified')
            and destination in ('settings-rejected', 'home-missing', 'home-overridden', 'invalid-home')):
        result['destination_check'] = destination
    reason = value.get('native_reason')
    if reason in ('state_untrusted', 'config_invalid', 'restore_blocked', 'retirement_failed',
                  'recovery_busy', 'effect_busy', 'ui_release_failed', 'explicit_off'):
        result['native_reason'] = reason
    return result


HOME_CONFLICT_PATHS = ('/media/developer/cleanyourtv', '/var/lib/luma-home', '/var/lib/webosbrew/homechooser')


def cleanup_inspect_failure_details(value):
    """Export fixed journal inspection refusals without the remote output."""
    if value in ('invalid-cleanup-selector', 'unsafe-cleanup-directory', 'unsafe-cleanup-member',
                 'oversized-cleanup-record', 'cleanup-member-changed', 'different-removal-intent',
                 'malformed-cleanup-record', 'cleanup-read-permission-denied', 'unsafe-cleanup-path',
                 'cleanup-guard-failed'):
        return {'cleanup_inspect_failure': value}
    return {}


def process_guard_details(value):
    if value in ('cmdline-unavailable', 'app-identity', 'interpreter-script-unverified',
                 'shell-reference', 'owned-path'):
        return {'process_guard': value}
    return {}


def cleanup_readback_details(value):
    """Allow only fixed cleanup checks, causes and their bounded numeric codes."""
    if not isinstance(value, dict):
        return {}
    check, reason = value.get('check'), value.get('reason')
    if check not in ('apps-dev', 'apps', 'home-settings', 'home-profiles', 'key-filters',
                     'activities-list', 'activities-info', 'inputs-list', 'installer-remove'):
        return {}
    rejected = ('negative-reply', 'permission-denied', 'service-missing', 'method-missing')
    home_reasons = {'home-settings': ('invalid-reply', 'destination-unverified', 'stock-proof-ineligible'),
                    'home-profiles': ('invalid-reply', 'destination-unverified')}
    if reason not in (*rejected, 'timeout', 'client-start-failed', 'client-stdin-error', 'client-exit', 'client-signal',
                      *home_reasons.get(check, ())):
        return {}
    detail = {'check': check, 'reason': reason}
    status = value.get('exit_status')
    if reason == 'client-exit' and type(status) is int and 1 <= status <= 255:
        detail['exit_status'] = status
    code = value.get('error_code')
    if reason in rejected and type(code) is int and -(2**31) <= code < 2**31:
        detail['error_code'] = code
    return {'cleanup_readback': detail}


def home_conflict_details(paths):
    """Export only the three fixed marker names, never their contents or link targets."""
    known = HOME_CONFLICT_PATHS
    if not isinstance(paths, list) or not 0 < len(paths) <= len(known):
        return {}
    if any(path not in known for path in paths):
        return {}
    return {'home_conflict_paths': [path for path in known if path in paths]}


def root_driver_details(value, *, keep_attempt=False):
    """Fixed driver callsites only; no remote prose, paths or attempt in reports."""
    if not isinstance(value,dict) or type(value.get('schema',1)) is not int or value.get('schema',1)!=1:return {}
    names=('ValueError','RuntimeError','OSError','PermissionError','FileNotFoundError',
           'FileExistsError','CalledProcessError','TimeoutExpired','TimeoutError','TypeError','KeyError','InstallReplyRejected','unknown')
    if value.get('exception_type') not in names:return {}
    result={'exception_type':value['exception_type']}
    files=('deploy.py','installation.py','c1_gate.py','c1_keyfilter.py','package_data.py',
           'python_binding.py','observed_install.py','provision.py','store.py','transport.py','emergency_reader.py')
    frames=value.get('frames',[])
    if not isinstance(frames,list) or len(frames)>8:return {}
    result['frames']=[{'file':frame['file'],'line':frame['line']} for frame in frames
        if isinstance(frame,dict) and frame.get('file') in files
        and type(frame.get('line')) is int and 1<=frame['line']<=10000]
    for key,low,high in (('errno',0,4095),('exit_status',-255,255)):
        number=value.get(key)
        if type(number) is int and low<=number<=high:result[key]=number
    code=value.get('luna_error_code')
    if result['exception_type']=='InstallReplyRejected' and type(code) is int and -(2**31)<=code<2**31:
        result['luna_error_code']=code
    result.update(home_conflict_details(value.get('home_conflict_paths')))
    if keep_attempt:
        attempt=value.get('attempt')
        if not isinstance(attempt,str) or not re.fullmatch('[a-f0-9]{32}',attempt):return {}
        result.update(schema=1,attempt=attempt)
    return result


def root_recovery_details(value):
    """Bounded categories only: device diagnostics are untrusted input."""
    if not isinstance(value, dict) or type(value.get('schema', 1)) is not int or value.get('schema', 1) != 1:
        return {}
    enums = {
        'phase': ('manifest','stock-home','status','register','startup-hook','publish'),
        'reason': ('failed','negative-reply','invalid-reply','oversized-reply','oversized-client-output','client-exited','client-start-failed','timeout'),
        'luna_reason': ('permission-denied','service-missing','method-missing'),
        'startup_state': ('starting','exited','stale','unavailable'),
        'startup_milestone': ('status-registered','status-requested','status-response-returned'),
        'exception_name': ('Error','TypeError','SyntaxError','ReferenceError','RangeError'),
        'exception_code': ('MODULE_NOT_FOUND','ERR_DLOPEN_FAILED','EACCES','EPERM','ENOENT'),
    }
    if value.get('phase') not in enums['phase'] or value.get('reason') not in enums['reason']:
        return {}
    result = {key: value[key] for key, allowed in enums.items() if value.get(key) in allowed}
    for key, low, high in (('luna_error_code', -(2**31), 2**31-1),
                           ('client_exit_status', 0, 255), ('startup_exit_status', 0, 255)):
        number = value.get(key)
        if type(number) is int and low <= number <= high: result[key] = number
    return result


def root_beta_repair_details(value):
    stages = ('python-select', 'python-binding', 'support-start', 'device', 'deploy-lease',
              'provision-lock', 'retained-release', 'deployment-stage', 'original-timeout',
              'routing-selection', 'installed-package', 'ls2-registration', 'runner',
              'pending-proof', 'stock-home', 'write-runner', 'write-pending-proof',
              'manifest', 'status', 'register', 'startup-hook', 'publish', 'final-status',
              'write-deployment-stage', 'close-deploy-lease')
    if not isinstance(value, dict) or value.get('stage') not in stages:
        return {}
    detail = root_recovery_details({**value, 'phase': 'status'})
    detail.pop('phase', None)
    return {'stage': value['stage'], **detail}


# Fixed runtime categories shared by the trusted launcher and report revalidation.
OBSERVER_EXCEPTION_NAMES = ('Error', 'TypeError', 'SyntaxError', 'ReferenceError', 'RangeError')
OBSERVER_EXCEPTION_CODES = ('MODULE_NOT_FOUND', 'ERR_DLOPEN_FAILED', 'EACCES', 'EPERM',
                            'ENOENT', 'ENOSPC', 'EDQUOT', 'EINVAL', 'ENOTSUP', 'EOPNOTSUPP',
                            'EEXIST', 'ENOTDIR', 'EISDIR', 'ELOOP', 'EROFS', 'EMFILE', 'ENFILE', 'EIO')
OBSERVER_FILESYSTEM_OPERATIONS = ('lstat', 'stat', 'open', 'read', 'write', 'mkdir', 'rmdir',
                                 'link', 'unlink', 'rename', 'scandir', 'readdir', 'fsync',
                                 'fchmod', 'fchown', 'fstat', 'close')
OBSERVER_STORAGE_AREAS = ('private-storage', 'public-staging', 'storage-parent')
OBSERVER_REASONS = (
    'changed-artifact', 'changed-directory', 'changed-file',
    'changed-plan-source', 'changed-public-stage', 'changed-reservation',
    'changed-source', 'changed-upload', 'changed-upload-directory',
    'claimed-artifact-missing', 'configuration-unverified', 'conflicting-terminal',
    'foreign-configuration-result', 'foreign-evidence', 'foreign-reservation',
    'foreign-slot', 'invalid-claim', 'invalid-closure',
    'invalid-configuration-claim', 'invalid-configuration-result', 'invalid-configuration-step',
    'invalid-configuration-upload', 'invalid-plan', 'invalid-readback',
    'invalid-seal', 'invalid-slot', 'invalid-terminal',
    'invalid-terminal-reply', 'invalid-upload', 'missing-public-stage',
    'nonprivate-directory', 'operation-closed', 'operation-not-closed',
    'predecessor-unverified', 'private-public-parent', 'short-read',
    'short-write', 'terminal-unverified', 'unexpected-reservation',
    'unresolved-slot', 'unsafe-config-file', 'unsafe-directory',
    'unsafe-file', 'unsafe-state-owner', 'unsafe-state-parent',
    'unsupported-command', 'unsupported-storage', 'upload-too-large',
    'writable-directory',
)


CLEANUP_BOOT_ACTIONS = ('boot-create', 'boot-probe', 'boot-retire', 'boot-release')


def no_root_cleanup_details(value):
    """Revalidate fixed No-root cleanup categories from live and saved reports."""
    if type(value) is not dict:return {}
    action = value.get('action')
    if action in ('inventory', 'idle', 'stop', 'sweep'):
        areas = ('app', 'service', 'package', 'helper-state', 'ls2-registration', 'ls2-registry',
                 'installer-private', 'root-location')
        blocked = value.get('blocked_areas')
        result = {'action': action, 'blocked_areas': [area for area in areas if area in blocked]
                  if type(blocked) is list else []}
        apps = value.get('blocked_apps')
        if action == 'sweep' and 'app' in result['blocked_areas'] and type(apps) is list:
            components = [component for component in ('helper', 'home', 'updater', 'screensaver', 'ribbon') if component in apps]
            if components:
                result['blocked_apps'] = components
        packages = value.get('packages')
        if action == 'sweep' and 'package' in result['blocked_areas'] and type(packages) is list:
            fields = {'operation': ('open', 'lstat', 'stat', 'chdir', 'scandir', 'readdir', 'unlink', 'rmdir', 'fsync'),
                      'code': ('EACCES', 'EPERM'), 'residue': ('empty', 'metadata', 'other')}
            rows = []
            for row in packages[:5]:
                if type(row) is not dict or row.get('component') not in ('helper', 'home', 'updater', 'screensaver', 'ribbon'):
                    continue
                rows.append({'component': row['component'], **{
                    key: row[key] if row.get(key) in allowed else 'unknown' for key, allowed in fields.items()}})
            if rows:
                result['packages'] = rows
        if value.get('reason') == 'unsafe-path':
            result['reason'] = 'unsafe-path'
        return result
    allowed = {
        'action': CLEANUP_BOOT_ACTIONS,
        'step': ('runtime', 'boot-root', 'boot-proof', 'boot-read', *CLEANUP_BOOT_ACTIONS),
        'failure': ('runtime-error', 'command-failed', 'transport-error'),
        'exception_name': OBSERVER_EXCEPTION_NAMES,
        'exception_code': OBSERVER_EXCEPTION_CODES,
        'filesystem_operation': OBSERVER_FILESYSTEM_OPERATIONS,
        'reason': ('unsafe-path', 'invalid-boot-identity', 'invalid-cleanup-action', 'invalid-staging-scope', 'kernel-boot-unchanged'),
        'directory_owner': ('root', 'current-user', 'other'),
        'directory_type': ('directory', 'symlink', 'other'),
    }
    result = {key:value[key] if type(value.get(key)) is str and value[key] in choices else 'unknown'
              for key,choices in allowed.items()}
    mode=value.get('directory_mode')
    result['directory_mode']=mode if type(mode) is str and re.fullmatch('[0-7]{4}',mode) else 'unknown'
    return result


def no_root_observer_details(value):
    """Revalidate host observer context; never accept remote text or identifiers."""
    if type(value) is not dict:
        return {}
    allowed = {
        'command': ('storage-select', 'storage-inspect', 'storage-check', 'prepare', 'status', 'attach', 'upload-artifact', 'upload-configuration',
                    'artifacts', 'config-claim', 'config-result', 'start', 'worker', 'seal',
                    'readback', 'configured', 'release', 'retire'),
        'failure': ('command-failed', 'connection-interrupted', 'timeout', 'transport-error',
                    'invalid-json', 'invalid-reply', 'foreign-operation', 'invalid-status', 'observer-error'),
    }
    if value.get('failure') == 'observer-error':
        allowed.update(exception_name=OBSERVER_EXCEPTION_NAMES, exception_code=OBSERVER_EXCEPTION_CODES,
                       observer_reason=OBSERVER_REASONS)
        # Optional for older error envelopes and retained diagnostic records.
        for key, choices in (('filesystem_operation', OBSERVER_FILESYSTEM_OPERATIONS),
                             ('storage_area', OBSERVER_STORAGE_AREAS)):
            if key in value:
                allowed[key] = choices
    return {key: value[key] if type(value.get(key)) is str and value[key] in choices else 'unknown'
            for key, choices in allowed.items()}
