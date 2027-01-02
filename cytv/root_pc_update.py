"""Start a signed Root update from the desktop using the installed supervisor."""
import hashlib
import json
import re
import shlex
import time

from . import package, previous_root, root_profile_inspector, system_updater_remove
from .errors import UserError
from .operations import BASE, SYSTEM_UPDATER_STATE, UPDATER_APP

_VERSION = r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}'
_TERMINAL = {'complete', 'rolled-back', 'aborted'}
_PHASES = _TERMINAL | {'preparing', 'downloading', 'backed-up', 'suspending', 'installing',
                       'verifying', 'rolling-back', 'verifying-rollback', 'recovery-required'}
_ATTENTION = 'Previous operation is unresolved. Run cytv status; retain recovery state before retrying.'
_CONTROL = (system_updater_remove.SCRIPT + r"""
if os.geteuid() != 0:
    raise PermissionError('Explicit Root connection required')
method = sys.argv[1]
expected_app = sys.argv[2]
if method not in ('status', 'check', 'install', 'wake'):
    raise ValueError('Invalid computer update action')
proof = bootstrap(STATE)
if proof['edition'] != 'root' or proof.get('product_schema', 1) != 1:
    raise ValueError('Incompatible supervisor')
baseline = json.loads(read(STATE / 'baseline.json'))
expected_updater = sys.argv[3]
if {c['name']: c.get('application') for c in baseline['components'] if c['name'] != 'root-infrastructure'} != {
        'root': expected_app, 'root-updater': expected_updater}:
    raise ValueError('Different Root update channel')
code = STATE / 'code'
receipt = json.loads(read(STATE / 'infrastructure.json'))
anchor = json.loads(read(STATE / 'bootstrap-bundle.json'))
manifest = anchor.get('bundle', {})
if (anchor.get('schema') != 1 or manifest.get('schema') != 1 or manifest.get('supervisor') != 1
        or manifest.get('product_schema', 1) != 1
        or not {'python_boot.js', 'run-system-updater.py', 'system_updater/bootstrap.py'} <= set(receipt['code'])
        or set(manifest.get('files', {})) != set(receipt['code']) | {'setup-system-updater.py', 'system-updater.ipk'}
        or any(manifest['files'][name] != digest for name, digest in receipt['code'].items())):
    raise ValueError('Supervisor entry is not bound to the original bootstrap')
raw = sys.stdin.buffer.read(4 * 1024 * 1024 + 1)
if len(raw) > 4 * 1024 * 1024:
    raise ValueError('Request too large')
env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') and k not in ('NODE_OPTIONS', 'NODE_PATH')}
env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
entry = ['/usr/bin/node', str(code / 'python_boot.js'), str(STATE), str(code / 'run-system-updater.py')]

def call(action, data):
    result = subprocess.run(entry + [action], input=data, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, env=env, cwd=code, timeout=100, check=False)
    if result.returncode or len(result.stdout) > 2 * 1024 * 1024:
        raise ValueError('Root update action unavailable')
    return result.stdout

if method == 'wake':
    expected = json.loads(raw)
    if set(expected) != {'transaction'} or not re.fullmatch('[a-f0-9]{32}', expected['transaction']):
        raise ValueError('Invalid original transaction')
    status = json.loads(call('status', b'{}'))
    state = status.get('result') or {}
    if status.get('returnValue') is not True or (state.get('edition'), state.get('id')) != ('root', expected['transaction']):
        raise ValueError('Original Root transaction changed')
    phase = state.get('phase')
    unfinished_home = not state.get('engineUpdate') and state.get('homeResumePhase') != phase
    if phase != 'recovery-required' and (phase not in ('complete', 'rolled-back', 'aborted') or unfinished_home):
        # Wake the ordinary owner-checked worker. Never reserve or submit from here.
        subprocess.Popen(entry + ['worker'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env=env, cwd=code, start_new_session=True, close_fds=True)
    print(json.dumps({'returnValue': True, 'result': state}))
else:
    sys.stdout.buffer.write(call(method, raw))
""").encode()
_RECEIVER = (
    'import hashlib,sys; '
    f'source=sys.stdin.buffer.read({len(_CONTROL)}); '
    f'exec(compile(source,"<cytv-root-update>","exec"), {{"__name__":"cytv_root_update"}}) '
    f'if hashlib.sha256(source).hexdigest()=={hashlib.sha256(_CONTROL).hexdigest()!r} else sys.exit(1)'
)
_ROOT_PROFILE = r'''function(context) {
  'use strict';
  if (location.href !== context.origin || window !== window.top)
    throw Error('Root Home origin changed');
  if (window.RootLauncherRendered !== true || window.ROOT_VERSION !== context.version) return null;
  if (!window.RootProfile || typeof window.RootProfile.capture !== 'function')
    throw Error('Root Home profile is unavailable');
  return window.RootProfile.capture({system: true});
}'''


def _app(installer):
    return previous_root.HOME if getattr(installer, '_previous_root_update', False) is True else package.ROOT_APP


def _installed_root(installer):
    app = _app(installer)
    reply = installer.remote.luna('com.webos.applicationManager/getAppInfo', {'id': app}, timeout=5)
    info = reply.get('appInfo', {})
    folder = BASE + '/applications/' + app
    if (reply.get('returnValue') is not True or info.get('id') != app or info.get('main') != 'index.html'
            or info.get('folderPath') not in (folder, folder + '/') or info.get('type') != 'web'
            or type(info.get('cytvProductGeneration', 1)) is not int or info.get('cytvProductGeneration', 1) != 1
            or type(info.get('systemUpdateProtocol')) is not int or info['systemUpdateProtocol'] != 1
            or not isinstance(info.get('version'), str) or not re.fullmatch(_VERSION, info['version'])):
        raise UserError('No verified Root update is available.')
    return info['version']


def _supervisor_present(installer):
    state = shlex.quote(SYSTEM_UPDATER_STATE)
    entry = state + '/code/run-system-updater.py'
    answer = installer.remote.run(f'if test -L {state}; then printf invalid; '
                                  f'elif ! test -e {state}; then printf absent; '
                                  f'elif test -f {entry} && ! test -L {entry}; then printf present; '
                                  'else printf invalid; fi', timeout=5).strip()
    if answer not in ('present', 'absent'):
        raise UserError(_ATTENTION, reason_code='pending-operation')
    return answer == 'present'


def _request_bytes(data):
    try:
        request = json.dumps(data or {}, ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, TypeError, RecursionError):
        raise UserError('The installer could not verify the current Root Home profile.') from None
    if len(request) > 4 * 1024 * 1024:
        raise UserError('The Root profile is too large to update safely.')
    return request


def _status_call(installer, method, data=None):
    request = _request_bytes(data)
    python = installer._python(SYSTEM_UPDATER_STATE)
    app = _app(installer)
    updater = previous_root.UPDATER if app == previous_root.HOME else UPDATER_APP
    command = installer._python_command([python, '-I', '-B', '-c', _RECEIVER, method, app, updater])
    try:
        reply = json.loads(installer.remote.run(command, data=_CONTROL + request, timeout=115))
        if reply.get('returnValue') is True and (reply['result'] is None or isinstance(reply['result'], dict)):
            return reply['result']
    except (OSError, RuntimeError, EOFError, ValueError, KeyError, TypeError, AttributeError):
        pass
    raise UserError(_ATTENTION, reason_code='pending-operation')


def _capture(installer, expected):
    app = _app(installer)
    if _installed_root(installer) != expected:
        raise UserError('No verified Root update is available.')
    from paramiko import SSHException
    reply = installer.remote.luna('com.webos.applicationManager/launch', {'id': app}, timeout=5)
    if reply.get('returnValue') is True:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                profile = root_profile_inspector._call_home_function(installer, app, _ROOT_PROFILE, [{'version': expected}])
                if profile is not None:
                    if (isinstance(profile, dict) and set(profile) == {'schema', 'inventory', 'config', 'settings'}
                            and type(profile['schema']) is int and profile['schema'] == 1
                            and all(isinstance(profile[key], dict) for key in ('inventory', 'config', 'settings'))):
                        return profile
                    break
            except (root_profile_inspector._PageChanging, root_profile_inspector._PageMissing, OSError, SSHException):
                pass
            except (RuntimeError, EOFError, ValueError, KeyError, TypeError):
                break
            time.sleep(.35)
    raise UserError('The installer could not verify the current Root Home profile.')


def _transaction(state):
    if (not isinstance(state, dict) or state.get('edition') != 'root'
            or not isinstance(state.get('id'), str) or not re.fullmatch('[a-f0-9]{32}', state['id'])
            or not isinstance(state.get('release'), str) or not re.fullmatch('v' + _VERSION, state['release'])
            or not isinstance(state.get('phase'), str) or state['phase'] not in _PHASES):
        raise UserError(_ATTENTION, reason_code='pending-operation')
    return state


def _unfinished_home(state):
    return (state['phase'] in _TERMINAL and not state.get('engineUpdate')
            and state.get('homeResumePhase') != state['phase'])


def _observe(installer, state, *, already_woken=False):
    state = _transaction(state)
    identity = state['id'], state['release']
    deadline = time.monotonic() + 360
    while time.monotonic() < deadline:
        if state['phase'] in _TERMINAL:
            # A product terminal may precede the worker's Home routing readback.
            if state.get('engineUpdate'):
                return state
            if state.get('homeResumePhase') == state['phase']:
                resume = state.get('homeResume')
                if not isinstance(resume, dict) or resume.get('status') not in ('restored', 'skipped', 'cancelled', 'unchanged'):
                    raise UserError(_ATTENTION, reason_code='pending-operation')
                return state
        if state['phase'] == 'recovery-required':
            raise UserError(_ATTENTION, reason_code='pending-operation')
        if _unfinished_home(state) and not already_woken:
            _status_call(installer, 'wake', {'transaction': state['id']})
            already_woken = True
        time.sleep(2)
        state = _transaction(_status_call(installer, 'status'))
        if (state['id'], state['release']) != identity:
            raise UserError(_ATTENTION, reason_code='pending-operation')
    raise UserError(_ATTENTION, reason_code='pending-operation')


def update(installer, approve, *, previous=False, cancel_request=None):
    if not previous:
        return _update(installer, approve)
    pending = installer.store.pending(installer.profile)
    previous_root.verify(installer, pending)
    installer._previous_root_update = True
    try:
        return _update(installer, approve, pending, cancel_request)
    finally:
        del installer._previous_root_update


def _update(installer, approve, pending=None, cancel_request=None):
    profile = installer.profile
    if profile.get('edition') != 'root':
        raise UserError('Use the saved connection for this Clean Your TV installation.')
    if installer.store.pending(profile) != pending:
        raise UserError(_ATTENTION, reason_code='pending-operation')
    if profile.get('root_variant') or installer.native_root_present():
        raise UserError('Signed Root updates are unavailable on this TV. Keep the saved connection for recovery.')
    if not _supervisor_present(installer):
        raise UserError('Prepare System Updater from this computer first.')
    state = _status_call(installer, 'status')
    if state is not None:
        state = _transaction(state)
        if state['phase'] not in _TERMINAL or _unfinished_home(state):
            if pending is not None:
                raise UserError(_ATTENTION, reason_code='pending-operation')
            wake = state['phase'] != 'recovery-required'
            if wake:
                _status_call(installer, 'wake', {'transaction': state['id']})
            state = _observe(installer, state, already_woken=wake)
            if not state.get('engineUpdate') or state['phase'] != 'complete':
                return state
            # A pre-existing engine-only repair completed, not a Root product update.
    source = _installed_root(installer)
    try:
        offer = _status_call(installer, 'check', {'edition': 'root'})
    except UserError:
        raise UserError('No verified Root update is available.') from None
    if not offer or offer.get('edition') != 'root' or offer.get('canInstall') is not True:
        if offer and offer.get('edition') == 'root' and offer.get('reason') == 'current':
            return {'phase': 'current'}
        raise UserError('No verified Root update is available.')
    release = offer.get('release', '')
    components = offer.get('components')
    root = ([row for row in components if isinstance(row, dict) and row.get('name') == 'root']
            if isinstance(components, list) else [])
    if (not isinstance(release, str) or not re.fullmatch('v' + _VERSION, release)
            or len(root) != 1 or root[0].get('installed') != source
            or not isinstance(root[0].get('version'), str) or not re.fullmatch(_VERSION, root[0]['version'])
            or tuple(map(int, root[0]['version'].split('.'))) <= tuple(map(int, source.split('.')))):
        raise UserError('No verified Root update is available.')
    if pending is not None and (cancel_request is None or not cancel_request()):
        return {'phase': 'cancelled'}
    if not approve(release):
        return {'phase': 'cancelled'}
    saved = _capture(installer, source)
    data = {'edition': 'root', 'release': release, 'profile': saved}
    if pending is not None:
        # Never cancel a request if the snapshot cannot cross the transport.
        _request_bytes(data)
        previous_root.retire_request(installer, pending)
    elif getattr(installer, '_previous_root_update', False) is True:
        previous_root.verify(installer, None)
    # The supervisor owns the only install receipt. Its lease and signed offer
    # recheck refuse a duplicate reservation across computers or reconnects.
    try:
        submitted = _status_call(installer, 'install', data)
    except UserError:
        submitted = _status_call(installer, 'status')
        if (not submitted or submitted.get('release') != release
                or state and submitted.get('id') == state['id']):
            raise
        submitted = _transaction(submitted)
        if submitted['phase'] not in _TERMINAL | {'recovery-required'}:
            submitted = _status_call(installer, 'wake', {'transaction': submitted['id']})
    submitted = _transaction(submitted)
    if submitted['release'] != release:
        raise UserError(_ATTENTION, reason_code='pending-operation')
    result = _observe(installer, submitted)
    if result['phase'] == 'complete' and _installed_root(installer) != root[0]['version']:
        raise UserError(_ATTENTION, reason_code='pending-operation')
    return result
