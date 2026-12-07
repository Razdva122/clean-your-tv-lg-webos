"""Bounded webOS Luna transport. No settings writes except the fixed Home pair."""
import json, os, select, subprocess, time
try:
 from .profile_plan import CANDIDATE, STOCK
except ImportError:
 from profile_plan import CANDIDATE, STOCK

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


def call(uri,payload,timeout=5,allow_failure=False,*,named=False):
 # Keep stdin open until a reply. Closing it makes this TV's luna-send exit early.
 command=['/usr/bin/luna-send']
 if named:
  command += ['-m','com.webos.lunasend-cytv-adapter-'+str(os.getpid())]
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
  try:p.communicate(timeout=min(1,timeout))
  except subprocess.TimeoutExpired:p.kill();p.communicate()

def read_defaults():
 r=call('luna://com.webos.settingsservice/getSystemSettings',{'category':'general','keys':['defaultApps']})
 d=r['settings']['defaultApps']
 if not isinstance(d,dict) or ('home' in d and (not isinstance(d['home'],str) or not d['home'])):raise ValueError('Invalid Home read')
 return d

def read():
 return read_defaults().get('home')

def write(target):
 if target not in (CANDIDATE,STOCK):raise ValueError('Invalid target')
 # Preserve a freshly read Settings map rather than relying on SAM's cached map.
 # This readback verifies stored values, not consumer-cache application.
 defaults=dict(read_defaults(),home=target)
 result=call('luna://com.webos.settingsservice/setSystemSettings',
             {'category':'general','settings':{'defaultApps':defaults}})
 if read_defaults()!=defaults:raise RuntimeError('Default apps readback mismatch')
 return result

