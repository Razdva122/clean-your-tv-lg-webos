"""Bounded webOS Luna transport. No settings writes except the fixed Home pair."""
import json, os, select, subprocess, time
try:
 from .profile_plan import CANDIDATE, STOCK
except ImportError:
 from profile_plan import CANDIDATE, STOCK

ENABLE_MESSAGES = {
    'Candidate readback mismatch': 'candidate-readback-mismatch',
    'Default apps readback mismatch': 'default-apps-mismatch',
    'Candidate Home is not effective': 'home-not-effective',
    'This trial requires the verified stock routing baseline': 'stock-baseline-unverified',
    'Previous transaction not restored': 'previous-not-restored',
    'Candidate or staging file already exists': 'candidate-conflict',
    'Root Home package is unavailable': 'home-unavailable',
    'Candidate must be registered in the home category': 'home-category-missing',
    'Unexpected candidate registration': 'registration-mismatch',
    'Guardian did not acknowledge readiness': 'guardian-not-ready',
    'Independent guardian is not ready': 'guardian-not-ready',
    'Independent guardian heartbeat expired': 'guardian-expired',
    'Emergency observer failed before activation': 'observer-exited',
    'Emergency observer not ready; Home was not activated': 'observer-not-ready',
    'Input heartbeat is stale or invalid': 'input-heartbeat-invalid',
    'Input heartbeat validation exceeded watchdog deadline': 'input-heartbeat-timeout',
    'Insufficient guarded time': 'guard-deadline',
    'Too close to rollback deadline; start a new trial': 'rollback-deadline',
    'Persistent authority revoked': 'authority-revoked',
    'Inactive transaction binding': 'binding-inactive',
    'Recover and disable before enabling': 'intent-not-disabled',
    'Stale operation': 'stale-operation',
    'Software update pending; use Root Updater Recovery before enabling Root': 'update-pending',
    'no-root-helper-active': 'helper-active',
    'Recovery provisioning required': 'provision-required',
    'Incomplete recovery manifest': 'provision-incomplete',
    'Invalid Home read': 'home-read-invalid',
    'Invalid Luna reply': 'luna-invalid',
    'Oversized reply': 'luna-oversized',
}
ENABLE_REASONS = tuple(ENABLE_MESSAGES.values()) + (
    'product-pending', 'external-home', 'transaction-mismatch', 'binding-restored',
    'generation-mismatch', 'token-mismatch', 'boot-mismatch', 'phase-inactive', 'failsafe-present',
    'luna-rejected', 'timeout', 'runtime-error', 'driver-error', 'child-no-diagnostic',
)
ENABLE_FILES = (
    'deploy.py', 'cli.py', 'device_adapter.py', 'intent_runtime.py', 'provision.py',
    'helper_bridge.py', 'persistent_health.py', 'persistent_recovery.py', 'persistent_lifecycle.py',
    'persistent_store.py', 'persistent_lease.py', 'bounded_profile_trial.py', 'profile_plan.py',
    'profile_recovery.py', 'staged_publication.py', 'emergency_trial.py', 'update_guard.py',
    'transport.py', 'python_binding.py', 'c1_gate.py', 'c1_keyfilter.py',
)
ENABLE_TYPES = (
    'ValueError', 'RuntimeError', 'KeyError', 'TypeError', 'OSError', 'FileNotFoundError',
    'PermissionError', 'BlockingIOError', 'FileExistsError', 'TimeoutError', 'TimeoutExpired',
    'CalledProcessError', 'HealthContextError', 'ProductPending', 'ExternalHomeLocked', 'unknown',
)


def enable_failure_details(value):
    """Project only fixed categories and one project callsite."""
    if (not isinstance(value, dict) or value.get('reason') not in ENABLE_REASONS
            or value.get('exception_type') not in ENABLE_TYPES):
        return {}
    result = {'reason': value['reason'], 'exception_type': value['exception_type']}
    line = value.get('line')
    if value.get('file') in ENABLE_FILES and type(line) is int and 1 <= line <= 10000:
        result.update(file=value['file'], line=line)
    number = value.get('errno')
    if type(number) is int and 0 <= number <= 4095:
        result['errno'] = number
    return result


def enable_failure(error, fallback='runtime-error'):
    """Only the fixed part of a refusal may leave the runtime."""
    name = type(error).__name__
    message = str(error).partition(':')[0]
    reason = ENABLE_MESSAGES.get(message, fallback)
    if name == 'HealthContextError' and getattr(error, 'reason', None) in (
            'transaction-mismatch', 'binding-restored', 'generation-mismatch', 'token-mismatch',
            'boot-mismatch', 'phase-inactive', 'failsafe-present'):
        reason = error.reason
    elif name == 'ProductPending':
        reason = 'product-pending'
    elif name == 'ExternalHomeLocked':
        reason = 'external-home'
    elif isinstance(error, (TimeoutError, subprocess.TimeoutExpired)):
        reason = 'timeout'
    detail = dict(reason=reason, exception_type=name if name in ENABLE_TYPES else 'unknown',
                  errno=getattr(error, 'errno', None))
    frame = error.__traceback__
    while frame is not None:
        source = os.path.basename(frame.tb_frame.f_code.co_filename)
        if source in ENABLE_FILES:
            detail.update(file=source, line=frame.tb_lineno)
            if source == 'transport.py' and frame.tb_frame.f_code.co_name == 'call' and name == 'RuntimeError':
                detail['reason'] = 'luna-rejected'
        frame = frame.tb_next
    return enable_failure_details(detail)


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


def adapter_sender(uri):
 if uri == 'luna://com.webos.cleanyourtv.root.lease/c1AdapterStatus':
  # Standalone runtime. Use only a fixed name from the installed LS2 plan.
  try:
   with open('/var/lib/clean-your-tv-root/ls2-provision-snapshot.json','rb') as stream:
    capabilities=json.loads(stream.read(1048576)).get('capabilities',[])
   if capabilities and capabilities[-1]=='palm-lunasend-v1':
    return 'com.palm.lunasend'
  except FileNotFoundError:pass
 return 'com.webos.lunasend-cytv-adapter-'+str(os.getpid())


def call(uri,payload,timeout=5,allow_failure=False,*,named=False,cleanup_timeout=1):
 # Keep stdin open until a reply. Closing it makes this TV's luna-send exit early.
 command=['/usr/bin/luna-send']
 if named:
  command += ['-m',adapter_sender(uri)]
 p=subprocess.Popen(command+['-n','1',uri,json.dumps(payload)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  end=time.monotonic()+timeout; data=b''
  while time.monotonic()<end:
   if not select.select([p.stdout],[],[],max(0,end-time.monotonic()))[0]:break
   chunk=os.read(p.stdout.fileno(),4096)
   if not chunk:break
   data+=chunk
   if len(data)>65536:raise ValueError('Oversized reply')
   try:value=json.loads(data)
   except ValueError:continue
   if not isinstance(value,dict):raise ValueError('Invalid Luna reply')
   if value.get('returnValue') is not True and not (allow_failure and value.get('returnValue') is False):raise RuntimeError(str(value))
   return value
  raise TimeoutError(uri)
 finally:
  if p.poll() is None:p.terminate()
  try:p.communicate(timeout=min(1,timeout,cleanup_timeout))
  except subprocess.TimeoutExpired:p.kill();p.communicate()

def read_defaults(**options):
 r=call('luna://com.webos.settingsservice/getSystemSettings',{'category':'general','keys':['defaultApps']},**options)
 d=r['settings']['defaultApps']
 if not isinstance(d,dict) or ('home' in d and (not isinstance(d['home'],str) or not d['home'])):raise ValueError('Invalid Home read')
 return d

def read(**options):
 return read_defaults(**options).get('home')

def switch_split(expected, target, **options):
 # Only the native CARD and its verified Overlay can exchange the Home key.
 pair = {CANDIDATE, 'click.cytv.root.overlay'}
 if CANDIDATE != 'click.cytv.root.home' or {expected, target} != pair:
  raise ValueError('Invalid native route')
 defaults=read_defaults(**options)
 if defaults.get('home') != expected: raise ValueError('Home changed during theme switch')
 defaults=dict(defaults, home=target)
 call('luna://com.webos.settingsservice/setSystemSettings',
      {'category':'general','settings':{'defaultApps':defaults}},**options)
 if read_defaults(**options)!=defaults: raise RuntimeError('Default apps readback mismatch')


def write(target):
 if target not in (CANDIDATE,STOCK):raise ValueError('Invalid target')
 # Preserve a freshly read Settings map rather than relying on SAM's cached map.
 # This readback verifies stored values, not consumer-cache application.
 defaults=dict(read_defaults(),home=target)
 result=call('luna://com.webos.settingsservice/setSystemSettings',
             {'category':'general','settings':{'defaultApps':defaults}})
 if read_defaults()!=defaults:raise RuntimeError('Default apps readback mismatch')
 return result

