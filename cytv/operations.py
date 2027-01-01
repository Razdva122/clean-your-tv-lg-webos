"""Edition-specific operations; SSH is the only device mutation boundary."""
import json
import hashlib
import re
from pathlib import Path, PurePosixPath
import shlex
import shutil
import tempfile
import time
from time import sleep
import uuid

from .root_policy import LEGACY_VARIANT, may_check_updates, runtime_for
from . import root_staging
from . import package, i18n, diagnostics, graphics, storage
from .errors import UserError, TVRejected, ExistingRoot, TVCommandError, ROOT_CLEANUP_ACCESS_REQUIRED, root_recovery_details
from .recovery_state import ROOT_SUBMISSION_STAGES

HOME = 'com.gathin.tvhome'
HELPER = 'com.local.nativehome'
BASE = '/media/developer/apps/usr/palm'
HELPER_STATE = BASE + '/applications/' + HELPER + '/state'
ROOT_STATE = '/var/lib/clean-your-tv-root'
UPDATER_STATE = '/var/lib/clean-your-tv-root-updater'
UPDATER_APP = 'com.cleanyourtv.root.updater'
SYSTEM_UPDATER_APP = 'com.cleanyourtv.system.updater'
SYSTEM_UPDATER_STATE = '/var/lib/clean-your-tv-system-updater'

PREVIOUS_ROOT_RECOVERY = ('Previous Root installation needs recovery. Run cytv status or cytv restore. '
                          'Reinstallation has not started; recovery data was left unchanged.')

# Trusted host code: the target copy cannot bootstrap verification of itself.
# Keep this pre-execution validator aligned with root-edition/python_boot.js.
_RETAINED_PYTHON_CHECK = r'''
function pythonCommand(state){
 var fs=require('fs'),path=require('path'),crypto=require('crypto'),launcher=state+'/python-launcher',receipt=state+'/python-runtime.json';
 function present(name){try{fs.lstatSync(name);return true;}catch(e){if(e.code==='ENOENT')return false;throw e;}}
 function owned(name,file){
  var item=fs.lstatSync(name);
  if(item.uid!==0||(item.mode&18)||item.isSymbolicLink()||(file?(!item.isFile()||item.nlink!==1):!item.isDirectory()))throw Error('unsafe-python-binding');
  for(var parent=path.dirname(name);;parent=path.dirname(parent)){
   item=fs.lstatSync(parent);if(!item.isDirectory()||item.isSymbolicLink()||item.uid!==0||(item.mode&18))throw Error('unsafe-python-binding');
   if(parent===path.dirname(parent))break;
  }
  return fs.lstatSync(name);
 }
 if(!present(launcher)&&!present(receipt))return '/usr/bin/python3';
 var pin='4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea',executable='/var/lib/clean-your-tv-python/'+pin+'/bin/python3.13';
 if((owned(launcher,true).mode&511)!==448||owned(receipt,true).size>65536)throw Error('unsafe-python-binding');
 var binding=JSON.parse(fs.readFileSync(receipt,'utf8'));
 if(Object.keys(binding).sort().join(',')!=='archive_sha256,executable,inventory_sha256,schema'||binding.schema!==1||binding.executable!==executable||binding.archive_sha256!==pin||!/^[a-f0-9]{64}$/.test(binding.inventory_sha256))throw Error('invalid-python-binding');
 if(fs.readFileSync(launcher,'utf8')!=='#!/bin/sh\nunset PYTHONHOME PYTHONPATH\nexport PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\nexec '+executable+' "$@"\n')throw Error('invalid-python-launcher');
 var inventoryPath=path.dirname(path.dirname(executable))+'/.cytv-runtime.json';
 if(owned(inventoryPath,true).size>4*1024*1024||owned(executable,true).size>256*1024*1024)throw Error('oversized-python-runtime');
 var raw=fs.readFileSync(inventoryPath),inventory=JSON.parse(raw);
 if(crypto.createHash('sha256').update(raw).digest('hex')!==binding.inventory_sha256||inventory.schema!==1||inventory.archive_sha256!==pin||!inventory.files||crypto.createHash('sha256').update(fs.readFileSync(executable)).digest('hex')!==inventory.files['bin/python3.13'])throw Error('changed-python-runtime');
 if (process.argv[2] === 'restore') {
  // Check the entire tree before unlinking any unlisted cache. This runs in
  // trusted host-supplied Node code, before the affected Python can import it.
  var slot=path.dirname(inventoryPath), seen=0, caches=[];
  function listed(name){return Object.prototype.hasOwnProperty.call(inventory.files,name);}
  function inspect(directory){
   fs.readdirSync(directory).forEach(function(name){
    var file=path.join(directory,name),item=fs.lstatSync(file);
    if(item.isDirectory()){
     owned(file,false);
     inspect(file);
     return;
    }
    if(file===inventoryPath)return;
    item=owned(file,true);
    var relative=path.relative(slot,file);
    if(listed(relative)){
     if(item.size>256*1024*1024||crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')!==inventory.files[relative])throw Error('changed-python-runtime');
     seen++;
     return;
    }
    var cache=/^(.+)\.cpython-313(?:\.opt-[12])?\.pyc$/.exec(name);
    if(path.basename(directory)!=='__pycache__'||!cache||cache[0]!==name||
       !listed(path.relative(slot,path.join(path.dirname(directory),cache[1]+'.py'))))throw Error('unexpected-python-runtime-file');
    caches.push(file);
   });
  }
  inspect(slot);
  if(seen!==Object.keys(inventory.files).length)throw Error('missing-python-runtime-file');
  caches.forEach(function(file){
   try { owned(file,true); fs.unlinkSync(file); }
   catch(e){if(e.code!=='ENOENT')throw e;}
  });
 }
 return launcher;
}

try { pythonCommand(process.argv[1]); } catch (_) { process.exit(1); }
'''


def root_updater_paths():
    return [UPDATER_STATE, '/var/lib/webosbrew/init.d/51-clean-your-tv-root-updater',
             *[BASE + '/' + kind + '/' + UPDATER_APP + suffix
               for kind, suffix in (('applications', ''), ('packages', ''), ('services', '.service'))],
             *['/var/luna-service2-dev/' + kind + '/' + UPDATER_APP + '.service' + suffix
               for kind, suffix in (('services.d', '.service'), ('roles.d', '.service.json'),
                                ('client-permissions.d', '.service.json'), ('api-permissions.d', '.api.json'))]]


def require_removal_idle(remote, profile, pending, *, report_busy=False, optional_monitor=False):
    if pending and pending.get('recovery_protocol') == 'no-root-original-stream-v1':
        raise UserError('The original No-root operation cannot safely continue. Recovery data was kept.', reason_code='pending-operation')
    # A fresh uninstall reserves its journal before restore(), and only changes
    # to "removing" before any package request. Resume that pre-submission state
    # like a fresh uninstall: dev/remove has its own terminal reply stream.
    # Never apply this to an inherited install or an uncertain package outcome.
    from .recovery_state import unsubmitted_removal
    if unsubmitted_removal(profile, pending):
        return
    try:
        idle = remote.luna('com.webos.appInstallService/status', {'subscribe': True}, timeout=10)
    except TVRejected as error:
        if profile.get('edition') == 'no-root' and error.luna.get('operation') == 'package-status':
            from .failure_help import GUIDES
            # Keep the typed/numeric evidence, but do not suggest repeating
            # Doctor as a way around an unavailable recovery capability.
            error.args = ('\n'.join(GUIDES['recovery-status-rejected'][:3]),)
        raise
    except UserError as error:
        # An unanswered optional status call cannot prove that work is idle.
        if optional_monitor and (error.reason_code == 'operation-timeout' or (
                error.reason_code == 'user-error'
                and str(error) == 'TV command ended without a confirmed result. Run cytv status.')):
            return False
        raise
    status = idle.get('status') if isinstance(idle, dict) and idle.get('returnValue') is True else None
    apps = status.get('apps') if isinstance(status, dict) else None
    if report_busy and isinstance(apps, list) and apps:
        raise UserError('The TV is busy. Wait a moment and try again.', reason_code='original-writer-active')
    if optional_monitor:
        return apps == []
    if apps != []:
        raise UserError('TV installer is not confirmed idle. Keep the receipt and run cytv status before removal.', reason_code='pending-operation')


def removal_connection_lost(error, *, reinstall):
    from .errors import connection_interrupted
    # Only a saved Root reinstall can reconcile a missing SSH command result.
    return connection_interrupted(error) or (
        reinstall and isinstance(error, TVCommandError) and error.exit_status == -1)


def require_root_reinstall_cleanup(result):
    if result.get('restart_required') is True:
        from .recovery import _RemovalRestartRequired
        raise _RemovalRestartRequired('Removal is still in progress. Recovery data and the remaining cleanup step were kept.',
                                      reason_code='pending-operation')
    if result.get('removed') is not True or result.get('verified_clean') is not True:
        raise UserError('Removal is not finished. Continue removal in this installer before installing again.',
                        reason_code='pending-operation')


def prepare_root_delivery(installer, budget, reinstall, *, native=False):
    """Both Root backends must admit the replacement before retiring the old install."""
    if reinstall:
        # Never count space that cleanup might reclaim or cache a staging decision
        # across cleanup. Fresh preflight may itself provision a private runtime.
        budget.verify(installer.remote, installer.progress)
        installer.prepare_root_reinstall()
        installer.preflight(install=True, home_interfaces=True, after_verified_removal=True)
        if (native and getattr(installer, '_native_clean_install', False) is not True
                or not native and installer.tv_info.get('home_backend') == 'c1-native-gate'):
            raise UserError('The previous cleanup could not be verified. Installation has not started.',
                            reason_code='clean-handoff-refused')
    budget.select_staging(installer.remote, installer.progress)
    return installer.store.root_reinstall_lineage(installer.profile, installer.root_reinstall_payload)


def _root_upload_limits(size):
    """Budget for 16 KiB/s and the two acknowledgements, with a hard file limit."""
    ack_timeout = 90
    seconds = size / (16 * 1024) + 2 * ack_timeout
    return dict(timeout=min(3600, max(600, seconds)), ack_timeout=ack_timeout)


def _unbound_beta_submission(remote, tv_info):
    """Read the TV journal without importing retained code or staging a coordinator."""
    from .root_passive import collect_beta
    observation = collect_beta(remote)
    stage = observation.get('deployment_stage')
    if stage in ROOT_SUBMISSION_STAGES:
        tv_info['root_beta_state'] = observation
        return stage


class Installer:
    home_manager = None  # Home Chooser mode (#997); see __init__
    home_chooser_wait = None
    confirm_restore_pairing = None

    def __init__(self, remote, store, profile, payload, manifest, progress=print, tv_info=None, checks=None, *, homebrew_entry=False):
        self.remote, self.store, self.profile = remote, store, profile
        self.payload, self.manifest, self.progress = Path(payload), manifest, progress
        self.home_window = 'popup'
        self.homebrew_entry = homebrew_entry
        self.helper_retry = lambda: False
        self.storage_preflight_review = None
        self.before_no_root_staging = None
        self.confirm_lightweight = None
        self.lightweight_blocker = None
        self.reconnect = None
        self.root_reinstall_payload = None
        self.root_reinstall_home = None  # Home button choice saved with the removal receipt (#997)
        # Home Chooser mode (#997): None, or 'home-chooser' to install Root
        # without ever turning on Change Home. home_chooser_wait is an optional
        # interactive callback that returns True to check Home Chooser again.
        self.home_manager = None
        self.home_chooser_wait = None
        self.tv_info = tv_info if tv_info is not None else {}
        from .checks import CheckList
        self.checks = checks if checks is not None else CheckList()
        from .outcomes import SetupOutcome
        self.outcome = SetupOutcome(self.checks, self.tv_info)
        self._ordinary_payload = None
        self._product_digests = {}
        self._product_candidates = {}
        self.use_runtime_variant()

    def use_runtime_variant(self):
        ordinary = self._ordinary_payload
        if self.profile.get('root_variant') == LEGACY_VARIANT:
            from .root_runtime import select_payload
            if ordinary is None:
                ordinary = self.payload, self.manifest
                self.payload, self.manifest = select_payload(*ordinary)
                self._ordinary_payload = ordinary
            self.tv_info['root_variant'] = LEGACY_VARIANT
            self.checks.root_variant = LEGACY_VARIANT
        elif ordinary is not None:
            self.payload, self.manifest = ordinary
            self._ordinary_payload = None
            self.tv_info.pop('root_variant', None)
            self.checks.root_variant = None

    @staticmethod
    def _python_command(args):
        if args[0].startswith('/var/lib/clean-your-tv-python/'):
            args = ['env', '-u', 'PYTHONHOME', '-u', 'PYTHONPATH', 'PYTHONDONTWRITEBYTECODE=1', 'PYTHONNOUSERSITE=1', *args]
        return shlex.join(args)

    def _select_python(self, provision=False, *, repair_cache=False):
        from .python_runtime import select_python
        from .state import default_dir
        cache = (self.store.root if self.store is not None else default_dir()) / 'python-cache'
        options = {'repair_cache': True} if repair_cache else {}
        return select_python(self.remote, cache, self.progress, provision=provision, **options)

    def _python(self, state=None, *, repair_cache=False):
        if getattr(self, '_selected_python', None) and not repair_cache:
            return self._selected_python
        managed = '/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea/bin/python3.13'
        states = list(dict.fromkeys([state or ROOT_STATE, ROOT_STATE, UPDATER_STATE, SYSTEM_UPDATER_STATE]))
        if self.store is not None:
            pending = self.store.pending(self.profile) or {}
            for key, base in (('archive', ROOT_STATE), ('updater_archive', UPDATER_STATE), ('system_updater_archive', SYSTEM_UPDATER_STATE)):
                archived = pending.get(key)
                if isinstance(archived, str) and re.fullmatch(re.escape(base)+r'\.archive-[0-9a-f]{32}', archived):
                    states.append(archived)
        for location in states:
            # Check ownership and literal bytes before executing any retained launcher.
            # The selected literal remains usable after its state is archived by removal.
            helper = location + ('/python_binding.py' if location == ROOT_STATE or location.startswith(ROOT_STATE+'.archive-') else '/code/python_binding.py')
            script = r'''cytv_state=STATE
cytv_launcher="$cytv_state/python-launcher"
cytv_receipt="$cytv_state/python-runtime.json"
if [ ! -e "$cytv_launcher" ] && [ ! -L "$cytv_launcher" ] && [ ! -e "$cytv_receipt" ] && [ ! -L "$cytv_receipt" ]; then exit 0; fi
cytv_owned() {
    cytv_path="$1"
    while :; do
        [ ! -L "$cytv_path" ] && [ "$(stat -c %u "$cytv_path")" = 0 ] || return 1
        cytv_mode=$(stat -c %a "$cytv_path") || return 1
        [ "$((0$cytv_mode & 022))" -eq 0 ] || return 1
        [ "$cytv_path" != / ] || break
        cytv_path=$(dirname "$cytv_path")
    done
}
if ! cytv_owned "$cytv_launcher" || ! cytv_owned "$cytv_receipt" || ! cytv_owned MANAGED ||
   [ ! -f "$cytv_launcher" ] || [ ! -f "$cytv_receipt" ] || [ "$(stat -c %a "$cytv_launcher")" != 700 ] ||
   [ "$(stat -c %h "$cytv_launcher")" != 1 ] || [ "$(stat -c %h "$cytv_receipt")" != 1 ] ||
   ! printf '%s\n' '#!/bin/sh' 'unset PYTHONHOME PYTHONPATH' 'export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1' 'exec MANAGED "$@"' | cmp -s - "$cytv_launcher"; then printf CYTV_PYTHON_INVALID; exit 0; fi
if ! cytv_owned HELPER || [ ! -f HELPER ] || [ "$(stat -c %h HELPER)" != 1 ]; then printf CYTV_PYTHON_INVALID; exit 0; fi
unset NODE_OPTIONS NODE_PATH
if ! /usr/bin/node -e NODE_CHECK "$cytv_state" CACHE_ACTION >/dev/null 2>&1; then printf CYTV_PYTHON_INVALID; exit 0; fi
if ! env -u PYTHONHOME -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 MANAGED -c 'import runpy,sys; runpy.run_path(sys.argv[1])["verify_binding"](sys.argv[2]); print("CYTV_PYTHON_BOUND")' HELPER "$cytv_state"; then printf CYTV_PYTHON_INVALID; fi
'''.replace('STATE', shlex.quote(location)).replace('MANAGED', managed).replace('HELPER', shlex.quote(helper)).replace('CACHE_ACTION', 'restore' if repair_cache else 'check').replace('NODE_CHECK', shlex.quote(_RETAINED_PYTHON_CHECK))
            reply = (self.remote.run(script, timeout=180) if repair_cache else self.remote.run(script)).strip()
            if reply == 'CYTV_PYTHON_BOUND':
                self._selected_python = managed
                return managed
            if reply:
                raise UserError('Retained Python binding could not be verified. Keep recovery state and run cytv status.')
        self._selected_python = '/usr/bin/python3'
        return self._selected_python

    def recover_root_update(self, *, rollback=False):
        if self.profile['edition'] != 'root' or not self.remote.root:
            raise UserError('Root update recovery requires an existing Root connection.')
        if self.store.pending(self.profile):
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.',
                            reason_code='pending-operation')
        from .errors import ROOT_UPDATE_RECOVERY_REASONS, connection_interrupted
        from .root_update_recovery import run

        reason = 'user-error'
        try:
            reply = run(self, self._python_command([self._python(UPDATER_STATE), '-I', '-B', '-']), rollback=rollback)
        except TVCommandError as error:
            reason = error.diagnostic_reason if error.reason_code == 'user-error' else error.reason_code
            reply = None
        except Exception as error:
            if connection_interrupted(error):
                reason = 'connection-interrupted'
            reply = None
        if reply == {'returnValue': False, 'reason': 'restart-required'}:
            raise UserError('Restart the TV completely, then run the same recovery again.',
                            reason_code='restart-required')
        if reply == {'returnValue': False, 'reason': 'restart-unverified'}:
            raise UserError('The TV restart could not be verified. Save the diagnostic report and keep recovery data.',
                            reason_code='restart-unverified')
        for code in ROOT_UPDATE_RECOVERY_REASONS:
            if reply == {'returnValue': False, 'reason': code}:
                reason = code
                break
        if (not isinstance(reply, dict) or reply.get('returnValue') is not True
                or reply.get('phase') not in ('complete', 'rolled-back')):
            raise UserError('Root update recovery could not continue. Keep recovery data and save a diagnostic report.',
                            reason_code=reason) from None
        return reply

    def recover_root_rollback(self):
        if self.profile['edition'] != 'root' or not self.remote.root:
            raise UserError('Rollback readiness recovery requires an existing Root connection.')
        if self.store.pending(self.profile):
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.', reason_code='pending-operation')
        from .root_rollback_recovery import program
        try:
            # Allow time for package and registration checks around the 120-second window.
            reply = json.loads(self.remote.run(
                self._python_command([self._python(UPDATER_STATE), '-I', '-B', '-']),
                data=program().encode(), timeout=360))
            result = reply.get('result')
            if (reply.get('returnValue') is not True or not isinstance(result, dict)
                    or result.get('phase') != 'rolled-back' or result.get('homeResumePhase') != 'rolled-back'):
                raise ValueError('Rollback readiness is not complete')
            return result
        except Exception:
            raise UserError('Rollback readiness recovery was not confirmed. Keep recovery state and retry the same command.') from None

    def recover_system_rollback(self, new_attempt=False):
        if self.profile['edition'] != 'root' or not self.remote.root:
            raise UserError('Rollback readiness recovery requires an existing Root connection.')
        if self.store.pending(self.profile):
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.', reason_code='pending-operation')
        from .system_rollback_recovery import program
        try:
            reply = json.loads(self.remote.run(
                self._python_command([self._python(SYSTEM_UPDATER_STATE), '-I', '-B', '-']),
                data=(program(new_attempt=True) if new_attempt else program()).encode(), timeout=200))
            result = reply.get('result') if isinstance(reply, dict) else None
            if reply.get('returnValue') is not True or not isinstance(result, dict) or result.get('phase') != 'rolled-back' or result.get('homeResumePhase') != 'rolled-back':
                raise ValueError('Rollback readiness is not complete')
            return result
        except Exception:
            raise UserError('Rollback readiness recovery was not confirmed. Keep recovery state and retry the same command.') from None

    def replace_system_updater(self):
        if self.profile['edition']!='root' or not self.remote.root:
            raise UserError('System Updater replacement requires an existing Root connection.')
        pending=self.store.pending(self.profile)
        if pending:
            raise UserError('Previous operation is unresolved. Run cytv status; retain recovery state before retrying.')
        from .system_updater_replace import REPLACEMENT_TARGET, program
        failure='System updater setup was not confirmed. Keep recovery state and run cytv status.'
        try:
            source=program(self.payload.resolve()/'system-updater')
            python=self._python(ROOT_STATE)
            reply=json.loads(self.remote.run(self._python_command([python,'-I','-B','-']),data=source.encode(),timeout=600))
        except Exception:
            raise UserError(failure) from None
        if reply=={'reason':'stock-home-required'}:
            raise UserError('Choose Return to LG Home in the installer before replacing System Updater, then retry.',
                            reason_code='controls-unverified')
        version=reply.get('version') if isinstance(reply,dict) else None
        if version != REPLACEMENT_TARGET or reply.get('installed') is not True or not all(reply.get(k) is True for k in ('root_unchanged','home_unchanged','profile_storage_untouched')):
            raise UserError(failure)
        return reply

    def configure_firmware_access(self, enabled=True, repair=False):
        if self.profile['edition']!='root' or not self.remote.root:
            raise UserError('Homebrew API access requires an existing Root installation.')
        if self.store.pending(self.profile):
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.', reason_code='pending-operation')
        from .firmware_access import program
        try:
            source=program(self.payload/'root',enabled,repair=True) if repair else program(self.payload/'root',enabled)
            reply=json.loads(self.remote.run(self._python_command([self._python(ROOT_STATE),'-I','-B','-']),data=source.encode(),timeout=60))
            if not isinstance(reply,dict) or reply.get('returnValue') is not True or reply.get('permissions_installed') is not enabled:raise ValueError('Unconfirmed firmware permission action')
            return reply
        except Exception:
            raise UserError('Homebrew API access repair was not confirmed. Keep recovery state and retry the same command.') from None

    def enable_system_updates(self):
        """Provision the independent supervisor without replacing the active edition."""
        if self.profile.get('root_variant') == LEGACY_VARIANT:
            raise UserError('Signed Root updates are unavailable on this TV. Keep the saved connection for recovery.')
        pair_ota = (self.profile['edition'] == 'no-root' and self.manifest.get('canonical_root') is True
                    and self.manifest.get('unified_no_root') is True)
        rooted_tile = (self.profile['edition']=='no-root' and self.profile.get('connection')=='root-ssh'
                       and bool(pair_ota or self.manifest.get('single_tile') or getattr(self, 'homebrew_entry', False)))
        pending = self.store.pending(self.profile)
        resume = bool(rooted_tile and pending and pending.get('action')=='enable-system-updates'
                      and pending.get('stage')=='setup' and pending.get('bootstrap_digest'))
        resume_upload = bool(rooted_tile and (pair_ota or getattr(self, 'homebrew_entry', False)) and pending
                            and pending.get('action') == 'enable-system-updates' and pending.get('stage') == 'upload'
                            and pending.get('bootstrap_digest'))
        if pending and not (resume or resume_upload):
            raise UserError('Previous operation is unresolved. Run cytv status; retain recovery state before retrying.')
        if (not pending and self.profile['edition'] == 'no-root'
                and self.manifest.get('unified_no_root') is True):
            from .unified_no_root import require_managed_updates, require_pair_updates
            if pair_ota:
                require_pair_updates(self)
            else:
                require_managed_updates(self)
        # Canonicalize the packaged root (macOS /var and PyInstaller app aliases),
        # while keeping links inside the bundle subject to the integrity check.
        folder = 'pair-system-updater' if pair_ota else 'system-updater'
        bundle = getattr(self, '_system_bundle', self.payload / folder).resolve()
        try:
            metadata = json.loads((bundle / 'bundle.json').read_text())
            files = metadata['files']
            if (metadata.get('schema') != 1 or metadata.get('supervisor') != 1
                    or not isinstance(files, dict)
                    or not {'setup-system-updater.py', 'system-updater.ipk'} <= files.keys()):
                raise ValueError('Invalid bootstrap inventory')
            if rooted_tile and metadata.get('product_schema')!=2:
                raise ValueError('Single-tile System bundle required')
            bundle_digest=hashlib.sha256(json.dumps(metadata,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            if (resume or resume_upload) and pending['bootstrap_digest']!=bundle_digest:
                raise ValueError('Original System bundle required')
            for name, digest in files.items():
                path = bundle / package.safe_name(name)
                if (any(p.is_symlink() for p in (path, *path.parents))
                        or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
                    raise ValueError('Bootstrap integrity mismatch')
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise UserError('System updater bundle integrity could not be verified. Use a complete installer build.') from error
        prepare_updater = (self.profile['edition'] == 'no-root' and self.profile.get('connection') == 'root-ssh'
                           and metadata.get('product_schema', 1) == 1
                           and not any(app['id'] == 'com.cleanyourtv.updater' for app in self.installed_apps()))
        if prepare_updater and 'updater.ipk' not in self.manifest.get('files', {}):
            raise UserError('No-root Updater is missing. Use the computer installer for updates.')
        if self.profile['edition'] == 'root' and self.native_root_present():
            raise UserError('Signed Root updates are unavailable on this TV. Keep the saved connection for recovery.')
        probe = ('if test "$(id -u)" = 0 && test -x /usr/bin/luna-send && '
                 '/usr/bin/node -e \'process.exit(Number(process.versions.node.split(".")[0]) >= 8 ? 0 : 1)\'; '
                 'then printf CYTV_SYSTEM_ROOT_READY; fi')
        if self.remote.run(probe).strip() != 'CYTV_SYSTEM_ROOT_READY':
            raise UserError('On-TV system updates require root SSH access and Node.js 8+. Unrooted TVs use the computer installer.')
        python = self._python(SYSTEM_UPDATER_STATE)
        from .python_runtime import SYSTEM_PROBE
        check = self._python_command([python, '-I', '-B', '-c', SYSTEM_PROBE])
        if self.remote.run('if ' + check + ' >/dev/null 2>&1; then printf CYTV_PYTHON_READY; fi').strip() != 'CYTV_PYTHON_READY':
            self._selected_python = self._select_python(provision=True)
        if prepare_updater:
            from .system_bootstrap import install_snapshot_updater
            install_snapshot_updater(self)
        stage=None
        if resume or resume_upload and 'support_upload' in pending:
            from .system_bootstrap import retained_stage
            options = {'allow_partial': True} if resume_upload else {}
            stage=retained_stage(self,pending.get('support_upload'),bundle,files,**options)
        if stage is None or resume_upload:
            storage.install(self.remote, {name:(bundle/name).read_bytes() for name in (*files,'bundle.json')}, self.progress, root=True)
            if not (resume or resume_upload):
                self.store.begin(self.profile, 'enable-system-updates', stage='upload',
                                 **({'bootstrap_digest':bundle_digest} if rooted_tile else {}))
            if stage is None:
                stage = root_staging.create(self.remote, 'system-updater', required=sum((bundle/name).stat().st_size for name in (*files, 'bundle.json')))
                if not resume:self.store.checkpoint(self.profile, support_upload=stage)
            root_staging.create_parents(self.remote, stage, files)
            for name in [*files, 'bundle.json']:
                self.remote.upload(stage + '/' + package.safe_name(name), (bundle / name).read_bytes(), mode=0o600)
            digests = {**files, 'bundle.json': hashlib.sha256((bundle / 'bundle.json').read_bytes()).hexdigest()}
            self.store.checkpoint(self.profile, stage='setup', support_upload=stage,
                                  **root_staging.retirement_receipt(stage, digests))
        setup_args=[]
        if rooted_tile:
            setup_id=self.store.pending(self.profile)['diagnostic_id']
            if not isinstance(setup_id,str) or not re.fullmatch('[a-f0-9]{32}',setup_id):
                raise UserError('The original update setup receipt could not be verified.',reason_code='pending-operation')
            setup_args=['--setup-id', setup_id]
        if resume:setup_args.append('--resume')
        self.progress('Preparing updates for every TV component…')
        reply = json.loads(self.remote.run(self._python_command([
            self._python(), '-B', stage + '/setup-system-updater.py', '--bundle', stage,
            '--edition', self.profile['edition'], '--device', '--apply', *setup_args]), timeout=360))
        if not isinstance(reply, dict) or reply.get('installed') is not True or rooted_tile and (reply.get('edition')!='no-root' or reply.get('setup_id')!=setup_id):
            raise UserError('System updater setup was not confirmed. Keep recovery state and run cytv status.')
        root_staging.retire(self.remote, stage, {name:(bundle/name).read_bytes() for name in (*files,'bundle.json')})
        if rooted_tile:
            self.store.clear_update_setup(self.profile)
        self.store.finish(self.profile)
        return reply

    def coordinator_code(self, recovery=False):
        """Stage trusted host code for read-only handoff/status, never retained code."""
        cache='_recovery_code' if recovery else '_coordinator_code'
        existing=getattr(self,cache,None)
        if existing: return existing
        bundle=self.payload/'root-updater'
        manifest=json.loads((bundle/'bundle.json').read_text())
        files=manifest.get('files')
        if not isinstance(files,dict) or 'install_driver.py' not in files:
            raise UserError('Root Updater bundle is missing or invalid. Use a complete installer build.')
        for name,digest in files.items():
            path=bundle/package.safe_name(name)
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise UserError('Root Updater bundle is missing or invalid. Use a complete installer build.')
        selected = [name for name in (*files, 'bundle.json') if recovery or not name.endswith('.ipk')]
        stage=root_staging.create(self.remote, 'coordinator', support_only=True,
                                  required=sum((bundle/name).stat().st_size for name in selected))
        if stage.startswith(root_staging.ROOT+'/'):
            self._product_digests[stage] = {name:files[name] for name in selected if name!='bundle.json'}
            self._product_digests[stage]['bundle.json'] = hashlib.sha256((bundle/'bundle.json').read_bytes()).hexdigest()
        root_staging.create_parents(self.remote, stage, selected)
        for name in selected:
            target=stage+'/'+package.safe_name(name)
            self.remote.upload(target,(bundle/name).read_bytes(),mode=0o600)
        setattr(self,cache,stage)
        return stage

    def retire_coordinator(self, recovery=False):
        cache='_recovery_code' if recovery else '_coordinator_code'
        stage=getattr(self,cache,None)
        if stage and stage.startswith(root_staging.ROOT+'/'):
            setattr(self,cache,None)
            root_staging.retire(self.remote,stage,digests=self._product_digests.pop(stage))

    def product_action(self, action, operation=None, payload=None, migrate=False, verify_current=False, resume=False, trusted_recovery=False, retire_stages=(), helper_fence=None, removal_intent=None, removal_lease=None, for_install=False, resume_removal=False):
        if action not in ('inspect','install','native-install','status','remove','clean-remove','clean-status','clean-target'): raise ValueError('Unsupported product action')
        if action!='inspect' and (not isinstance(operation,str) or not re.fullmatch('[a-f0-9]{32}',operation)):
            raise ValueError('Invalid product operation')
        # Keep execution-boundary evidence without exporting commands, paths or
        # stderr. A status failure is not the retained deployment failure.
        boundary='coordinator-stage'
        try:
            driver=(payload+'/root-updater' if payload else self.coordinator_code())+'/install_driver.py'
            boundary='python-select'
            if action in ('clean-remove','clean-target','native-install'):
                # Fresh support imports and a host-verified interpreter; no
                # retained launcher/binding module executes during full cleanup.
                python=self._select_python(provision=True, repair_cache=True)
                self._selected_python=python
                entry='import runpy,sys;sys.path.insert(0,sys.argv.pop(1));sys.argv.pop(0);runpy.run_path(sys.argv[0],run_name="__main__")'
                args=[python,'-I','-B','-c',entry,driver.rsplit('/',1)[0],driver,action]
            else:args=[action] if trusted_recovery or resume else [self._python(),'-B',driver,action]
            if operation: args+=['--operation',operation]
            if payload:
                args+=['--payload',payload]
                candidate=getattr(self,'_product_candidates',{}).get(payload)
                if candidate: args+=['--candidate',candidate]
            if (action == 'install' and not resume and payload and self.home_manager == 'home-chooser'
                    and self.manifest.get('root_chooser') is True):
                args.append('--home-chooser')
            if migrate: args.append('--migrate-packaged-home')
            if verify_current:args.append('--verify-current')
            if for_install:args.append('--for-install')
            if removal_intent is not None:
                if action!='clean-remove' or not re.fullmatch('[a-f0-9]{32}',removal_intent):raise ValueError('Invalid removal intent')
                args+=['--removal-intent',removal_intent]
            if helper_fence is not None:
                if action!='clean-remove':raise ValueError('Helper fence requires clean removal')
                args+=['--helper-fence',json.dumps(helper_fence,sort_keys=True,separators=(',',':'))]
            if removal_lease is not None:
                if action!='clean-remove' or (removal_lease!='-' and not re.fullmatch('[a-f0-9]{32}',removal_lease)):
                    raise ValueError('Invalid current removal lease')
                args+=['--removal-lease',removal_lease]
            if resume_removal:
                if action != 'clean-remove' or not removal_intent or not removal_lease:
                    raise ValueError('Original removal required')
                args.append('--resume-removal')
            for retired in retire_stages:
                if action!='clean-remove' or not isinstance(retired,str) or not root_staging.product_path(retired):
                    raise ValueError('Invalid cleanup support stage')
                args+=['--retire-stage',retired]
            if resume:
                if action != 'install' or payload is not None:
                    raise ValueError('Original installation continuation required')
                args += ['--resume', '--final-readback-only']
            boundary='driver'
            if trusted_recovery or resume:
                from .root_install_recovery import run
                raw=run(self,driver.rsplit('/',1)[0],'install_driver.py',args,timeout=90)
            else:raw=self.remote.run(self._python_command(args),timeout=1080 if action in ('clean-remove','native-install') else 90)
            if not payload:
                self.retire_coordinator()
            reply=json.loads(raw)
        except TVCommandError as error:
            error.root_action=action
            error.root_boundary=getattr(error,'root_boundary',boundary)
            raise
        if (not isinstance(reply,dict) or reply.get('operation')!=operation
                or reply.get('state') not in ('pending','complete','recovery_required','unknown','fresh','installed','unsupported','conflict','migration_required')):
            raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.', reason_code='root-operation-unconfirmed')
        status = self.tv_info.setdefault('status', {})
        product = diagnostics.context.product_summary(reply)
        updater_refusal = (action in ('install', 'status') and reply.get('action') == 'install'
                           and reply.get('stage') == 'root-updater' and reply.get('home_changed') is False
                           and reply.get('can_resume') is not True)
        if reply['state'] == 'recovery_required' and (action == 'native-install' or updater_refusal):
            # Keep the validated binding in memory until the report projection.
            product['operation'] = operation
        status.setdefault('device', {})['product'] = product
        return reply

    def await_product(self, action, operation, payload, migrate=False):
        reply=self.product_action(action,operation,payload,migrate=migrate)
        deadline=time.monotonic()+1080
        while reply['state']=='pending' and time.monotonic()<deadline:
            time.sleep(1)
            reply=self.product_action('status',operation)
        if reply['state']!='complete':
            if reply.get('code') == 'installer-runtime-mismatch':
                from .root_runtime_contract import MISMATCH
                raise UserError(MISMATCH, reason_code='installer-runtime-mismatch')
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.', reason_code='pending-operation')
        return reply['result']

    def upload_product(self, root_bundle, clean_removal=False):
        bundles = (('root', root_bundle), ('root-updater', self.payload / 'root-updater'))
        files = {}
        candidate = {}
        for component, bundle in bundles:
            manifest_path = bundle / 'bundle.json'
            raw = manifest_path.read_bytes()
            candidate[component] = hashlib.sha256(raw).hexdigest()
            for name, digest in json.loads(raw)['files'].items():
                path = bundle / package.safe_name(name)
                if path.is_symlink() or not path.is_file():
                    raise UserError('Root Updater bundle is missing or invalid. Use a complete installer build.')
                with path.open('rb') as stream:
                    if package.stream_sha256(stream) != digest:
                        raise UserError('Root Updater bundle is missing or invalid. Use a complete installer build.')
                files[component + '/' + name] = (path, digest, path.stat().st_size)
            files[component + '/bundle.json'] = (manifest_path, candidate[component], len(raw))
        required = sum(size for _, _, size in files.values())
        stage = root_staging.create(self.remote, 'product', required=required, clean_removal=clean_removal)
        digests = {name: digest for name, (_, digest, _) in files.items()}
        pending = self.store.pending(self.profile)
        standard_install = (not clean_removal and self.profile['edition'] == 'root'
                            and self.profile.get('root_variant') != LEGACY_VARIANT
                            and pending and pending.get('action') == 'install'
                            and pending.get('stage') == 'coordinator-upload'
                            and pending.get('recovery_protocol') == 'root-final-readback-v1')
        if pending:
            self.store.checkpoint(self.profile, support_upload=stage,
                                  **root_staging.retirement_receipt(stage, digests))
        if clean_removal:
            pending=self.store.pending(self.profile)
            if not pending or pending.get('recovery_protocol')!='clean-removal-v1':raise ValueError('Clean removal intent required')
            stages=list(pending.get('cleanup_stages',[]))
            if any(not isinstance(path,str) or not root_staging.product_path(path) for path in stages):
                raise ValueError('Invalid cleanup support stage')
            self.store.checkpoint(self.profile,cleanup_stages=stages+[stage])
        root_staging.create_parents(self.remote, stage, files)
        for name, (path, digest, size) in files.items():
            limits = _root_upload_limits(size) if standard_install else {}
            self.remote.upload_file(stage + '/' + name, path, mode=0o600, expected_digest=digest, **limits)
        self._product_digests[stage] = digests
        candidate_bytes = json.dumps(candidate, sort_keys=True, separators=(',', ':')).encode()
        self._product_candidates[stage] = hashlib.sha256(candidate_bytes).hexdigest()
        return stage

    def root_installation(self, *, for_install=False):
        """Shared descriptor/profile inspection is independent of installer origin."""
        reply=self.product_action('inspect', for_install=True) if for_install else self.product_action('inspect')
        if reply.get('reason')=='restart-required':
            raise UserError('Previous Root was removed. Restart the TV with its remote, wait for LG Home, then run cytv again. Old Root processes must stop before reinstallation. Recovery data was kept.',reason_code='restart-required')
        if reply.get('reason')=='project-apps-remain':
            raise UserError('Clean Your TV apps are present after the previous full removal. To switch to Root, first run Uninstall Clean Your TV with the saved Root connection. This removes No-root Home and Helper too; back up preferences, wait for verified removal, then install Root.',reason_code='project-apps-remain')
        result=reply.get('installation')
        if (self.manifest.get('canonical_root') is True and isinstance(result, dict)
                and 'clean_removal_verified' in result
                and (reply.get('stage') != 'inspect' or reply.get('code') != 'inspected'
                     or reply.get('state') != 'fresh' or reply.get('active_operation') is not None)):
            raise UserError(PREVIOUS_ROOT_RECOVERY, reason_code='clean-handoff-refused')
        if not isinstance(result,dict):
            raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.', reason_code='root-operation-unconfirmed')
        return result

    def native_root_present(self):
        script = "if " + ' || '.join('[ -e '+ROOT_STATE+'/'+name+' ] || [ -L '+ROOT_STATE+'/'+name+' ]'
            for name in ('home-backend.json','c1-gate','c1-keyfilter','runtime/c1-home-gate','runtime/c1-keyfilter-guard','runtime/c1_gate.py','runtime/c1_keyfilter.py'))
        return self.remote.run(script+'; then printf CYTV_C1_GATE; fi').strip() == 'CYTV_C1_GATE'

    def collect_root_diagnostics(self, cursor=None, *, deadline_attempt=None, launch_token=None):
        try:
            from .root_activation_diagnostics import collect
            python = getattr(self, '_selected_python', None) or '/usr/bin/python3'
            if deadline_attempt:
                value = collect(self.remote, python, cursor, deadline_attempt=deadline_attempt)
            else:
                value = collect(self.remote, python, cursor)
            summary = diagnostics.context.root_diagnostics_summary(value)
            if launch_token is not None:
                # Restore can itself record a stop. Only retain an independent
                # stop from this launch and preserve the original enable evidence.
                identity = value.get('cursor', {}).get('compositor')
                observed = summary.get('compositor', {})
                if (isinstance(identity, list) and len(identity) == 2 and identity[0] == launch_token
                        and observed.get('original_stop') not in (None, 'explicit_off', 'boot_recovery')):
                    self.tv_info.setdefault('root_diagnostics', {})['compositor'] = observed
                return None
            self.tv_info['root_diagnostics'] = summary
            return value.get('cursor')
        except Exception:
            # Optional evidence must not change recovery or hide the primary error.
            if launch_token is not None:
                return None
            self.tv_info['root_diagnostics']={'health_log':{'status':'unavailable'},
                                              'compositor':{'status':'unavailable'}}
            return None

    def observe_failed_root_home_button(self):
        if (self.profile['edition'] != 'root' or self.tv_info.get('home_backend_schema') not in (3, 4, 5)
                or self.outcome.values['home_button'] != 'not-working'):
            return
        # The original snapshot predates the physical press. Even if status
        # fails, retain a stop only from the activation verified above.
        token = getattr(self, '_verified_home_token', None)
        if token:
            self.collect_root_diagnostics(launch_token=token)
        field = 'root_home_button_readback'
        self.tv_info[field] = {'status': 'unavailable'}
        try:
            result = self.root_action('status', timeout=12)['result']
            effective, intent = result['effective'], result['intent']
            if (result.get('backend') != 'c1-native-gate'
                    or effective.get('routing') != 'compositor-keyfilter-v1'
                    or effective.get('returnValue') is not True):
                return
            self.tv_info[field] = diagnostics.context.root_home_button_readback({
                **effective, 'status': 'read', 'intent_enabled': intent.get('enabled'),
            })
        except Exception:
            # This observation is optional and does not reopen the completed install.
            pass

    def root_action(self, action, bundle=None, migrate=False, experimental=False, *,
                    timeout=None, read_only=False, retry_token=None):
        if action == 'status':
            # A failed new read must not advertise an earlier runtime observation.
            status = self.tv_info.setdefault('status', {})
            observed = status.setdefault('device', {})
            if 'observation_phase' in status:
                # The next runtime read supersedes pre-enable evidence even on failure.
                status['observation_phase'] = 'after-enable-unconfirmed'
            runtime_fields = ('native_root', 'guardian_active', 'journal_exists',
                              'recovery_integrity_verified', 'home_enabled')
            for key in ('result', *runtime_fields):
                observed.pop(key, None)
        driver = (bundle or ROOT_STATE) + '/deploy.py'
        args = [self._python(ROOT_STATE), driver, action]
        if retry_token is not None:
            from .root_activation import RETRY_ENABLE
            if action != 'enable' or not re.fullmatch('[a-f0-9]{32}', retry_token):
                raise ValueError('Invalid retained activation retry')
            args = [args[0], '-I', '-B', '-c', RETRY_ENABLE, retry_token]
        if bundle:
            args += ['--bundle', bundle]
        if migrate:
            args.append('--migrate-packaged-home')
        if experimental:
            if action != 'install': raise ValueError('Experimental admission applies only to a fresh install')
            args.append('--experimental-c1-gate')
        attempt = uuid.uuid4().hex if action == 'install' else None
        command = self._python_command(args)
        if read_only:
            command = 'PYTHONDONTWRITEBYTECODE=1 ' + command
        if attempt: command = 'env CYTV_ROOT_INSTALL_ATTEMPT='+attempt+' '+command
        enable_attempt = None
        if action == 'enable' and retry_token is None:
            enable_attempt = uuid.uuid4().hex
            command = 'env CYTV_ROOT_ENABLE_ATTEMPT=' + enable_attempt + ' ' + command
        if action == 'enable' and isinstance(self.tv_info.get('status'), dict):
            self.tv_info['status']['observation_phase']='before-enable'
        cursor = self.collect_root_diagnostics() if action == 'enable' else None
        try:
            if timeout is None:
                timeout = 1080 if action == 'uninstall' else 720 if action == 'restore' or experimental else 180
            raw = self.remote.run(command, timeout=timeout)
        except TVCommandError as error:
            enable = vars(error).pop('_root_enable_failure', None)
            if enable_attempt and enable and enable[0] == enable_attempt:
                error.root_enable_failure = enable[1]
            if action == 'enable':
                from .root_action_failure import DEADLINE_FRAMES, apply_activation_reason
                if (enable_attempt and enable and enable[0] == enable_attempt
                        and enable[1].get('reason') == 'observer-not-ready'):
                    after = self.collect_root_diagnostics(cursor, deadline_attempt=enable_attempt)
                    frame = after.get('deadline_frame') if isinstance(after, dict) else None
                    error.root_enable_failure['deadline_frame'] = diagnostics.context.choice(frame, DEADLINE_FRAMES)
                else:
                    self.collect_root_diagnostics(cursor)
                apply_activation_reason(error, self.tv_info)
            error.root_action = action
            error.root_boundary = 'driver'
            detail=getattr(error,'_root_driver_failure',{})
            if action=='install' and isinstance(detail,dict) and detail.get('attempt')==attempt:
                from .errors import root_driver_details
                error.root_driver=root_driver_details(detail)
            if hasattr(error,'_root_driver_failure'):del error._root_driver_failure
            if action == 'restore' and self.profile.get('root_variant') == 'node012-beta':
                try:
                    if self.store.pending(self.profile) is None:
                        stage = _unbound_beta_submission(self.remote, self.tv_info)
                        if stage:
                            self.tv_info.setdefault('status', {}).update(
                                deployment_stage=stage, can_resume_root_setup=False)
                except Exception:
                    pass  # An optional observation must not replace the restore error.
            if action == 'install':
                # Read data only; never rerun the retained driver or installation.
                code = """import os,stat,json
p='/var/lib/clean-your-tv-root/recovery-failure.json'
f=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(f,'rb') as stream:
 s=os.fstat(stream.fileno())
 if not stat.S_ISREG(s.st_mode) or s.st_uid!=0 or s.st_nlink!=1 or s.st_mode & 0o077 or s.st_size>4096: raise ValueError('Unsafe recovery diagnostic')
 print(json.dumps(json.loads(stream.read(4097))))
"""
                try:
                    value = json.loads(self.remote.run(self._python_command([args[0], '-c', code]), timeout=15))
                    if isinstance(value, dict) and value.get('attempt') == attempt:
                        error.root_recovery = root_recovery_details(value)
                except Exception:
                    pass  # Preserve the original failure, even when diagnostics are unavailable.
            raise
        if action == 'enable': self.collect_root_diagnostics(cursor)
        reply = json.loads(raw)
        if retry_token is not None and reply == {'returnValue': False, 'retained_retry_refused': True}:
            from .root_activation import RetryRefused
            raise RetryRefused('Recovery evidence changed. Check recovery again; recovery data was kept.',
                               reason_code='pending-operation')
        if action == 'status' and isinstance(reply, dict):
            # Retain only bounded data, even in the in-memory diagnostic context.
            snapshot = diagnostics.context.status_summary({'device': reply})
            observed.update(snapshot)
            if ('observation_phase' in status and reply.get('returnValue') is True
                    and isinstance(reply.get('result'), dict)
                    and any(key in snapshot for key in runtime_fields)):
                status['observation_phase'] = 'after-enable-attempt'
        if not isinstance(reply, dict) or reply.get('returnValue') is not True:
            raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.', reason_code='root-operation-unconfirmed')
        return reply

    def preflight(self, install=False, home_interfaces=False, stop_running_helper=False, *, fresh_only=False,
                  diagnose=False, defer_helper=False, after_verified_removal=False):
        from .root_capabilities import CALLS, clear_home_observations, verify
        self._desktop_root_admitted = None
        self.tv_info.pop('root_mrcu_probe', None)
        self.tv_info.pop('root_input_readiness', None)
        self.tv_info.pop('root_input_sysfs', None)
        clear_home_observations(self.tv_info)
        for name in CALLS:
            if name in self.checks.results:
                self.checks.update(name, 'pending', '')
        diagnostics.context.collect_node_version(self.remote, self.tv_info)
        if self.profile['edition'] == 'root':
            from .checks import LABELS, PYTHON_REQUIREMENTS
            from .python_runtime import INSTALL_ERROR, SYSTEM_PROBE
            probes = ('test "$(id -u)" = 0', 'test -x /usr/bin/python3',
                      'test -x /usr/bin/luna-send', 'test -d /media/developer/apps',
                      'test -d /var/luna-service2-dev',
                      '/usr/bin/python3 -c "import json"', '/usr/bin/python3 -c "import fcntl"',
                      self._python_command(['/usr/bin/python3', '-I', '-B', '-c', SYSTEM_PROBE]),
                      '/usr/bin/node -e \'process.exit(Number(process.versions.node.split(".")[0]) >= 8 ? 0 : 1)\'')
            check_beta_backend = False
            # Doctor may examine a fresh TV without changing its saved profile or selecting a package.
            observing_legacy = (diagnose and not install and not self.profile.get('root_variant')
                                and runtime_for(self.tv_info.get('node_version')) == 'legacy')
            if observing_legacy:
                self.checks.root_variant = LEGACY_VARIANT
            if self.profile.get('root_variant') == LEGACY_VARIANT or observing_legacy:
                from .root_runtime import NODE_BETA_PROBE, VENDOR_PROBE, require_beta_request_identity
                check_beta_backend = install and home_interfaces and self.manifest.get('runtime_variant') == LEGACY_VARIANT
                if install and not check_beta_backend:
                    require_beta_request_identity(self.remote)
                probes = (*probes[:-1], NODE_BETA_PROBE)
                if self.remote.run(VENDOR_PROBE, timeout=10).strip() != 'CYTV_VENDOR_READY':
                    raise UserError('Root vendor modules could not be loaded. Installation has not started. Save the diagnostic report.', reason_code='root-requirements')
            checks = dict.fromkeys(diagnostics.ROOT_REQUIREMENTS, 'unknown')
            self.tv_info['root_requirements'] = checks
            self.checks.update('python-runtime', 'running')
            python = self._python()
            def check(name, probe):
                # Keep independent import diagnostics when an earlier import failed;
                # otherwise exercise every module/process/filesystem feature used on TV.
                if name == 'python-version' and any(checks[n] != 'pass' for n in ('python-json', 'python-fcntl')):
                    probe = '/usr/bin/python3 -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)"'
                probe = probe.replace('test -x /usr/bin/python3', 'test -x '+shlex.quote(python))
                command = ('if ( ' + probe.replace('/usr/bin/python3', ('env -u PYTHONHOME -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 ' if python.startswith('/var/lib/clean-your-tv-python/') else '') + shlex.quote(python)) + ' ) >/dev/null 2>&1; then printf CYTV_ROOT_READY; '
                           'else printf CYTV_ROOT_MISSING; fi')
                def run():
                    reply = self.remote.run(command).strip()
                    return {'CYTV_ROOT_READY': True, 'CYTV_ROOT_MISSING': False}.get(reply)
                result = self.checks.probe(name, run)
                checks[name] = {True: 'pass', False: 'fail'}.get(result, 'unknown')
            def python_status():
                statuses = {checks[name] for name in PYTHON_REQUIREMENTS}
                return 'fail' if 'fail' in statuses else 'unknown' if 'unknown' in statuses else 'pass'

            for name, probe in zip(diagnostics.ROOT_REQUIREMENTS, probes):
                check(name, probe)
            if diagnose and not install:
                from . import doctor_mrcu
                self.tv_info['root_mrcu_probe'] = {'state': 'unavailable'}
                if all(checks[name] == 'pass' for name in ('root-user', 'python3', 'python-fcntl')):
                    command = self._python_command([python, '-I', '-B', '-'])
                    self.tv_info['root_mrcu_probe'] = doctor_mrcu.observe(self.remote, command)
                    self.tv_info['root_input_readiness'] = doctor_mrcu.readiness(self.remote, command)
                readiness = self.tv_info.get('root_input_readiness')
                if (home_interfaces and checks['root-user'] == 'pass'
                        and str(self.tv_info.get('sdkVersion')).startswith('6.')
                        and (not readiness or readiness.get('state') == 'unavailable')):
                    self.tv_info['root_input_sysfs'] = doctor_mrcu.sysfs_capabilities(self.remote)
            python_result = python_status()
            other_requirements_pass = all(result == 'pass' for name, result in checks.items()
                                          if name not in PYTHON_REQUIREMENTS)
            if python_result == 'pass' or not install or not other_requirements_pass:
                self.checks.update('python-runtime', python_result)
            observe_blocked_home = False
            if home_interfaces:
                backend = self.manifest.get('root_backends', {}).get('c1-native-gate')
                if other_requirements_pass and install and self.home_manager is not None:
                    # Home Chooser mode: existing admission still follows, but only
                    # while LG Home is selected in Home Chooser.
                    from . import home_chooser
                    home_chooser.require_lg_home(self, required=True, wait=self.home_chooser_wait)
                if other_requirements_pass:
                    if not install and self.native_root_present():
                        device = self.root_action('status').get('result', {})
                        if (diagnose and str(self.tv_info.get('sdkVersion')).startswith('6.')
                                and device.get('backend') == 'c1-native-gate'):
                            from .doctor_webos6 import observe
                            self.tv_info['root_webos6_home'] = observe(self.remote, device=device)
                        status = self.tv_info.setdefault('status', {})
                        status.setdefault('device', {})['native_root'] = diagnostics.context.native_root_summary(device)
                        # Diagnostics also accept verified Home Chooser ownership (#997);
                        # operations that need LG Home keep requiring the stock proof.
                        if device.get('backend') != 'c1-native-gate' or not (
                                self.root_active(device) or self.root_setup_inactive(device)
                                or self.root_external_home_owned(device)):
                            raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.', reason_code='root-operation-unconfirmed')
                        self.tv_info['home_backend'] = 'c1-native-gate'
                        for name in CALLS:
                            checks.pop(name, None)
                            self.checks.update(name, 'unknown')
                    else:
                        verify(self.remote, self.checks, self.tv_info,
                               allow_compositor=backend is not None and backend.get('admission_schema') == 3,
                               diagnose=diagnose, check_chooser=install and not diagnose and not self.profile.get('root_variant'))
                else:
                    checks.update(dict.fromkeys(CALLS, 'unknown'))
                    observe_blocked_home = (diagnose and backend is not None and checks['root-user'] == 'pass'
                                            and checks['luna-send'] == 'pass')
            if check_beta_backend:
                require_beta_request_identity(self.remote, embedded=self.tv_info.get('home_backend_schema') == 4
                                              and self.tv_info.get('home_backend') == 'c1-native-gate')
            if (install and python_result != 'pass'
                    and all(result == 'pass' for name, result in checks.items() if name not in PYTHON_REQUIREMENTS)):
                try:
                    python = self._select_python(provision=True, repair_cache=True)
                    for name, probe in zip(diagnostics.ROOT_REQUIREMENTS, probes):
                        if name in PYTHON_REQUIREMENTS:
                            check(name, probe)
                except UserError:
                    self.checks.update('python-runtime', 'fail')
                    raise
                python_result = python_status()
                if python_result != 'pass':
                    self.checks.update('python-runtime', python_result)
                    raise UserError(INSTALL_ERROR)
                self._selected_python = python
            self.checks.update('python-runtime', python_result)
            failed = [name for name, result in checks.items() if result != 'pass' and name not in PYTHON_REQUIREMENTS]
            if python_result != 'pass':
                failed.append(i18n.translate(LABELS['python-runtime']))
            if failed:
                if observe_blocked_home:
                    try:
                        if not self.native_root_present():
                            verify(self.remote, self.checks, self.tv_info,
                                   allow_compositor=backend.get('admission_schema') == 3,
                                   diagnose=True, absent_profile_only=True)
                    except Exception:
                        pass  # Optional observations must preserve the original requirements failure.
                    finally:
                        self.tv_info.pop('home_backend', None)
                        self.tv_info.pop('home_backend_schema', None)
                raise UserError('Root requirements failed or could not be verified: {requirements}. Check the diagnostic report.'.format(
                    requirements=', '.join(failed)), reason_code='root-requirements')
            if install:
                canonical = self.manifest.get('canonical_root') is True
                if canonical:
                    from .unified_no_root import desktop_root_retained
                    existing = desktop_root_retained(self)
                else:
                    paths = [ROOT_STATE, BASE + '/applications/' + package.ROOT_APP,
                             BASE + '/services/' + package.ROOT_APP + '.service', BASE + '/packages/' + package.ROOT_APP,
                             '/var/lib/clean-your-tv-installation/operation.json']
                    condition = ' || '.join('[ -e ' + p + ' ] || [ -L ' + p + ' ]' for p in paths)
                    existing=self.remote.run('if ' + condition + '; then printf CYTV_EXISTING_ROOT; fi').strip()
                maintain=False
                self._native_clean_install=False
                if existing:
                    try:
                        native=self.tv_info.get('home_backend')=='c1-native-gate'
                        installation=self.root_installation(for_install=True) if native else self.root_installation()
                        maintain=(installation.get('clean_removal_verified') is True and
                                  installation.get('can_install') is True)
                        if canonical and (not maintain or installation.get('state') != 'fresh'
                                or installation.get('reason') != 'verified_clean_removal'
                                or installation.get('can_maintain') is not False):
                            raise UserError(PREVIOUS_ROOT_RECOVERY, reason_code='clean-handoff-refused')
                        self._native_clean_install=maintain and native
                    except UserError as error:
                        if canonical or after_verified_removal or error.reason_code in ('restart-required', 'project-apps-remain'):
                            raise
                    except (OSError, ValueError, RuntimeError):
                        if canonical or after_verified_removal:
                            raise
                if self.tv_info.get('chooser_null') and not (maintain and installation.get('chooser_stock_verified') is True):
                    from .root_capabilities import RootCapabilityError
                    checks['home-settings'] = 'fail'
                    self.checks.update('home-settings', 'fail')
                    raise RootCapabilityError()
                if canonical:
                    self._desktop_root_admitted = (maintain, self.tv_info.get('home_backend'))
                if existing and not maintain:
                    raise ExistingRoot('Root is already installed or recovery state remains. Connect interactively to review reinstallation; existing state was left unchanged.')
        else:
            if install and self.profile.get('connection') == 'root-ssh':
                self._root_handoff = self._read_root_handoff(fresh_only=fresh_only)
            self.checks.update('architecture', 'running')
            arch = self.remote.run('uname -m').strip()
            self.tv_info.update(kernel_arch=arch if arch in diagnostics.KERNEL_ARCHES else 'unknown',
                                userland_abi='unknown', arm32_supported=False)
            # uname describes the kernel, which may be aarch64 while the
            # running TV shell (and supported native apps) still uses ARM32.
            words = self.remote.run('LC_ALL=C od -An -v -t u1 -N 20 /bin/sh').split()
            try:
                header = bytes(int(word) for word in words) if len(words) == 20 else b''
            except ValueError:
                header = b''
            abi = 'unknown'
            if len(header) == 20 and header[:4] == b'\x7fELF' and header[5:7] == b'\x01\x01' and header[4] in (1, 2):
                machine = int.from_bytes(header[18:20], 'little')
                abi = {(1, 40): 'arm32', (2, 183): 'arm64'}.get((header[4], machine), 'other')
            supported = abi == 'arm32' and arch in ('armv7l', 'armv7', 'armv8l', 'aarch64', 'arm64')
            self.tv_info.update(userland_abi=abi, arm32_supported=supported)
            self.checks.update('architecture', 'pass' if supported else 'fail',
                               '' if supported else 'The bundled Home Helper requires ARM32. A compatible TV runtime could not be confirmed.')
            if not supported:
                raise UserError('The bundled Home Helper requires ARM32. A compatible TV runtime could not be confirmed.')
            if install:
                self.checks.update('helper-node', 'running')
                node = self.remote.run('if /usr/bin/node -e \'var v=process.versions.node.split(".").map(Number);process.exit(v[0]>0||v[1]>10||(v[1]===10&&v[2]>=15)?0:1)\'; then printf CYTV_NODE_READY; fi')
                self.checks.update('helper-node', 'pass' if node.strip() == 'CYTV_NODE_READY' else 'fail',
                                   '' if node.strip() == 'CYTV_NODE_READY' else 'Home Helper requires TV Node.js 0.10.15 or newer. Installation has not started.')
                if node.strip() != 'CYTV_NODE_READY':
                    raise UserError('Home Helper requires TV Node.js 0.10.15 or newer. Installation has not started.')
            self._check_root_routing()
            if not install or defer_helper:
                return
            self.prepare_install_helper(stop_running_helper, recheck_routing=False)

    def _read_root_handoff(self, *, fresh_only):
        from .root_runtime import FRESH_PROBE
        state = self.remote.run(FRESH_PROBE, timeout=10).strip()
        if state == 'CYTV_FRESH_ROOT':
            return None
        if fresh_only:
            error = UserError(PREVIOUS_ROOT_RECOVERY)
            error.root_alternative_retained = state == 'CYTV_RETAINED_ROOT'
            raise error
        from .root_no_root_handoff import probe
        try:
            return probe(self)
        except (OSError, ValueError, RuntimeError):
            raise UserError(PREVIOUS_ROOT_RECOVERY) from None

    def _check_root_routing(self):
        self.checks.update('root-conflict', 'running')
        root_state = self.remote.run(
            'if [ -e /var/webos-profile/override/clean-your-tv-root.json ] || '
            '[ -L /var/webos-profile/override/clean-your-tv-root.json ] || '
            '[ -e /var/lib/clean-your-tv-root/home-backend.json ] || '
            '[ -L /var/lib/clean-your-tv-root/home-backend.json ] || '
            '[ -e /var/lib/clean-your-tv-root/c1-gate ] || '
            '[ -L /var/lib/clean-your-tv-root/c1-gate ] || '
            '[ -e /var/lib/clean-your-tv-root/runtime/c1-home-gate ] || '
            '[ -L /var/lib/clean-your-tv-root/runtime/c1-home-gate ]; then printf CYTV_ROOT_STATE; fi')
        self.checks.update('root-conflict', 'fail' if root_state.strip() else 'pass',
                           'Root Home routing is present. Restore it with cytv --edition root restore first.' if root_state.strip() else '')
        if root_state.strip():
            raise UserError('Root Home routing is present. Restore it with cytv --edition root restore first.')

    def prepare_install_helper(self, stop_running_helper, *, recheck_routing=True):
        if recheck_routing:
            if self.profile.get('connection') == 'root-ssh':
                self.checks.update('root-conflict', 'running')
                # Storage and staging are bound to the original clean-removal handoff.
                selected = getattr(self, '_root_handoff', None)
                if self._read_root_handoff(fresh_only=selected is None) != selected:
                    raise UserError(PREVIOUS_ROOT_RECOVERY)
            self._check_root_routing()
        self.checks.update('helper-idle', 'running')
        helper = self.helper_state()
        if helper == 'running' and stop_running_helper:
            helper = self.stop_helper_for_install()
        self.tv_info['helper_state'] = helper
        self.checks.update('helper-idle', 'unknown' if helper == 'uncertain' else 'fail' if helper == 'running' else 'pass')
        if helper == 'running':
            raise UserError('Home Helper is running. Installation has not started; installed versions are unchanged. Press Home three times within two seconds (older Helper: hold Home for two seconds) to stop it, then rerun installation.', reason_code='helper-running')
        if helper == 'uncertain':
            raise UserError('Home Helper state could not be verified. Installation has not started; installed versions are unchanged. Run Check TV status and save a diagnostic report before retrying. Do not delete Helper state files.', reason_code='helper-state-unverified')
        if helper == 'stale':
            self.progress('A stale Helper PID file was found; no Helper process is running. Continuing installation without deleting state files.')

    def stop_helper_for_install(self):
        from .helper_stop import INSTALL_PROGRAM
        from .no_root_observer import helper_start_allowed, valid_generation
        self._install_stop_generation = None
        try:
            token = self.remote.run('/usr/bin/node', data=INSTALL_PROGRAM.encode(), timeout=15).strip()
            if valid_generation(token) and token.startswith('S'):
                self._install_stop_generation = token
        except (OSError, RuntimeError):
            # Older state may not support the checked pause. Keep its existing
            # Stop path, with no automatic restart authority after that path.
            try:
                if helper_start_allowed(self):
                    self.stop_helper()
            except (OSError, RuntimeError):
                pass
        for attempt in range(5):
            helper = self.helper_state(timeout=5)
            if helper in ('stopped', 'stale') or attempt == 4:
                return helper
            time.sleep(1)

    def helper_state(self, timeout=None):
        # Read only: a stale PID is harmless once no controller/worker is found.
        # A symlink, unreadable process or failed probe must never permit replacement.
        script = r'''
cytv_state=CYTV_HELPER_IDLE
if [ ! -d /proc/ ] || [ ! -r /proc/ ] || [ ! -x /proc/ ]; then printf CYTV_HELPER_UNCERTAIN; exit 0; fi
for cytv_tool in cat tr grep; do command -v "$cytv_tool" >/dev/null 2>&1 || { printf CYTV_HELPER_UNCERTAIN; exit 0; }; done
if [ -L "HELPER_STATE/controller.pid" ]; then printf CYTV_HELPER_UNCERTAIN; exit 0; fi
if [ -e "HELPER_STATE/controller.pid" ]; then
    cytv_pid=$(cat "HELPER_STATE/controller.pid" 2>/dev/null) || { printf CYTV_HELPER_UNCERTAIN; exit 0; }
    case "$cytv_pid" in ''|0*|*[!0-9]*) printf CYTV_HELPER_UNCERTAIN; exit 0;; esac
    if [ -d "/proc/$cytv_pid" ] && [ ! -r "/proc/$cytv_pid/cmdline" ]; then
        printf CYTV_HELPER_UNCERTAIN; exit 0
    fi
    cytv_state=CYTV_HELPER_STALE
fi
for cytv_file in /proc/[0-9]*/cmdline; do
    [ -e "$cytv_file" ] || continue
    if [ ! -r "$cytv_file" ]; then cytv_state=CYTV_HELPER_UNCERTAIN; continue; fi
    cytv_args=$(tr '\000' '\n' < "$cytv_file" 2>/dev/null) || { cytv_state=CYTV_HELPER_UNCERTAIN; continue; }
    if [ "$cytv_file" = "/proc/${cytv_pid:-}/cmdline" ] && [ -z "$cytv_args" ]; then cytv_state=CYTV_HELPER_UNCERTAIN; fi
    # Older BusyBox grep ignores -x with -F, matching this SSH script itself.
    # Use anchored basic expressions and escape the literal path dots instead.
    if printf '%s\n' "$cytv_args" | grep -e '^com[.]local[.]nativehome$' -e '^HELPER_ROOT/native[.]js$' -e '^HELPER_ROOT/relay$' >/dev/null 2>&1; then
        printf CYTV_HELPER_ACTIVE; exit 0
    else
        cytv_match=$?
        if [ "$cytv_match" != 1 ]; then cytv_state=CYTV_HELPER_UNCERTAIN; fi
    fi
done
printf '%s' "$cytv_state"
'''.replace('HELPER_STATE', HELPER_STATE).replace('HELPER_ROOT', (BASE + '/applications/' + HELPER).replace('.', '[.]'))
        result = self.remote.run(script, **({'timeout': timeout} if timeout is not None else {})).strip()
        return {'CYTV_HELPER_IDLE': 'stopped', 'CYTV_HELPER_STALE': 'stale',
                'CYTV_HELPER_ACTIVE': 'running'}.get(result, 'uncertain')

    def select_graphics(self):
        """Resolve only new installs; retained recovery keeps its original bytes."""
        if hasattr(self, '_graphics_paths'):
            return
        selected = graphics.probe(self.remote, self.tv_info)
        if selected is None:
            raise UserError('TV graphics capability could not be verified. Installation has not started.', reason_code='graphics-unverified')
        selected = graphics.popup_resolution(selected, self.profile, self.remote, self.tv_info)
        variants = {'1920x1080': {'launcher': 'launcher.ipk', 'root': 'root'},
                    '1280x720': {'launcher': 'launcher-720p.ipk', 'root': 'root-720p'}}
        try:
            if self.manifest.get('graphics') != variants:
                raise ValueError('Missing graphics variants')
            paths = variants[selected]
            def verified(name):
                path = self.payload / package.safe_name(name)
                # PyInstaller may alias the payload root in macOS bundles;
                # only links within that root are untrusted package members.
                if path.is_symlink() or any((self.payload / parent).is_symlink() for parent in PurePosixPath(name).parents if str(parent) != '.'):
                    raise ValueError('Indirect graphics payload')
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != self.manifest['files'][name]:
                    raise ValueError('Graphics payload mismatch')
                return raw
            if self.profile['edition'] == 'root':
                directory = paths['root']
                bundle = json.loads(verified(directory + '/bundle.json'))
                for name, digest in bundle['files'].items():
                    if hashlib.sha256(verified(directory + '/' + package.safe_name(name))).hexdigest() != digest:
                        raise ValueError('Graphics bundle mismatch')
                raw = verified(directory + '/' + package.safe_name(bundle['package']))
                release = json.loads(verified(directory + '/release.json'))
                variant = self.profile.get('root_variant')
                if release.get('runtime_variant') != variant or self.manifest.get('runtime_variant') != variant:
                    raise ValueError('Root runtime mismatch')
                app, version = package.ROOT_APP, release['version']
            else:
                raw = verified(paths['launcher'])
                app, version = HOME, self.manifest['home_version']
            info = json.loads(package.data_files(raw)['usr/palm/applications/' + app + '/appinfo.json'])
            if info.get('id') != app or info.get('version') != version or info.get('resolution') != selected:
                raise ValueError('Graphics application mismatch')
        except (OSError, ValueError, KeyError, TypeError):
            raise UserError('Embedded graphics packages are missing or invalid. Use a complete installer build. Installation has not started.') from None
        self._graphics_paths = paths
        self.tv_info['graphics_resolution'] = selected

    def check_no_root_alternative(self, *, allow_clean_root_handoff=False):
        """Verify No-root eligibility and check final bytes again at install."""
        if self.manifest.get('canonical_root'):
            # Changing edition here would bypass the fresh standalone dispatcher.
            raise UserError('Use the installer for the installed Clean Your TV version.')
        if allow_clean_root_handoff and not getattr(self, 'homebrew_entry', False):
            raise ValueError('Verified clean handoff requires the Homebrew setup route')
        self.preflight(install=True, fresh_only=not allow_clean_root_handoff)
        self.select_graphics()
        bundles = {}
        for slot, name in (('helper.ipk', self.manifest['helper']),
                           ('launcher.ipk', self._graphics_paths['launcher'])):
            path = self.payload / package.safe_name(name)
            if path.is_symlink():
                raise ValueError('Indirect embedded package')
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != self.manifest['files'][name]:
                raise ValueError('Embedded payload integrity mismatch')
            bundles[slot] = data
        tile = package.tile_payload(self.payload, self.manifest, 'no-root')
        if tile:
            bundles[package.TILE_FILES['no-root']] = tile[0]
        companion = package.screensaver_payload(self.payload, self.manifest)
        if companion:
            bundles[package.SCREENSAVER_IPK] = companion[0]
        ribbon = package.ribbon_payload(self.payload, self.manifest, self.tv_info['graphics_resolution'])
        if ribbon:
            bundles[package.RIBBON_IPK] = ribbon[0]
        ramfs = storage.install(self.remote, bundles, self.progress, no_root_root_ssh=True)
        from .no_root_observer import inspect_root_ssh_storage
        inspect_root_ssh_storage(self, bundles, ramfs)

    def no_root_bundles(self, inventory, companion):
        """Assemble personalized package bytes locally for setup or preview."""
        launcher, _ = package.personalize(
            (self.payload / self._graphics_paths['launcher']).read_bytes(), HOME, inventory,
            no_root_connection=self.profile.get('connection') or 'developer-mode',
            home_window=self.home_window,
        )
        helper = (self.payload / self.manifest['helper']).read_bytes()
        bundles = {'helper.ipk': helper, 'launcher.ipk': launcher}
        versions = {HOME: self.manifest['home_version'], HELPER: self.manifest['helper_version']}
        tile = package.tile_payload(self.payload, self.manifest, 'no-root')
        if tile or getattr(self, 'homebrew_entry', False):
            self.require_fresh_single_tile()
        if tile:
            bundles[package.TILE_FILES['no-root']], versions[package.TILE_APP] = tile
        if companion:
            archive, version = companion
            bundles[package.SCREENSAVER_IPK] = archive
            versions[package.SCREENSAVER_APP] = version
        ribbon = package.ribbon_payload(self.payload, self.manifest, self.tv_info['graphics_resolution'])
        if ribbon:
            archive, version = ribbon
            bundles[package.RIBBON_IPK], _ = package.personalize(archive, package.RIBBON_APP, inventory)
            versions[package.RIBBON_APP] = version
        return bundles, versions, tile

    def _no_root_packages(self, bundles):
        """Select once, before computing receipt hashes or stopping Helper."""
        root_ssh = self.profile.get('connection') == 'root-ssh'
        handoff = bool(getattr(self, '_root_handoff', None))
        if (root_ssh or handoff or self.manifest.get('lightweight_media') != 1
                or package.SCREENSAVER_IPK not in bundles):
            return bundles, storage.install(self.remote, bundles, self.progress,
                                            root=root_ssh and handoff, no_root_root_ssh=root_ssh and not handoff)
        try:
            return bundles, storage.install(self.remote, bundles, self.progress)
        except storage.TVStorageShortfall as full:
            from .lightweight import compact, installation_blocker
            if self.confirm_lightweight is None:
                full.media_blocker = self.lightweight_blocker
                raise
            full.media_blocker_detail = installation_blocker(self)
            if full.media_blocker_detail:
                full.media_blocker = 'installation-state'
                raise
            self.progress('Checking space for No-root with 1080p videos and still images instead of 4K videos.')
            selected = compact(bundles)

            def check_compact(progress):
                try:
                    return storage.install(self.remote, selected, progress)
                except storage.TVStorageShortfall as small:
                    small.media_blocker = 'compact-shortfall'
                    raise

            check_compact(self.progress)
            self.progress('An interruption may require a separate uninstall. Only verified packages from this setup can be removed.')
            if self.confirm_lightweight() is not True:
                raise EOFError
            # Recheck after the user has reviewed the offer.
            full.media_blocker_detail = installation_blocker(self)
            if full.media_blocker_detail:
                full.media_blocker = 'installation-state'
                raise
            return selected, check_compact(lambda _: None)

    def install(self, inventory, ssap_key=None, migrate=False, reinstall=None, *, local_data=False):
        if local_data and (not self.homebrew_entry or self.profile.get('connection') != 'root-ssh'
                           or self.profile['edition'] != 'no-root' or ssap_key is not None
                           or self.before_no_root_staging is None):
            raise ValueError('Local data requires a reviewed Homebrew No-root installation.')
        # All local validation precedes the durable mutation receipt.
        pending = self.store.pending(self.profile)
        replace_activation = (reinstall == 'installed' and self.profile['edition'] == 'root'
                              and pending and pending.get('action') == 'activate-root'
                              and pending.get('home_backend') != 'c1-native-gate')
        if pending and not replace_activation:
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.', reason_code='pending-operation')
        if self.home_manager is not None and (self.home_manager != 'home-chooser' or self.profile['edition'] != 'root'):
            raise UserError('Home Chooser mode applies only to Root installation.')
        if self.manifest.get('single_tile') and self.profile['edition'] == 'root':
            self.require_fresh_single_tile()
        if reinstall and migrate:
            raise UserError('Reinstallation does not support --migrate-home. Omit it to read a fresh TV inventory before replacing Root.')
        if not migrate:
            package.inventory_script(inventory)
        if reinstall not in (None, 'installed', 'removed') or (reinstall and self.profile['edition'] != 'root'):
            raise UserError('Invalid reinstallation request.')
        companion = (package.screensaver_payload(self.payload, self.manifest)
                     if self.profile['edition'] == 'no-root' else None)
        self.outcome.begin()
        self.select_graphics()
        if self.profile['edition']=='root':
            self.preflight(install=not reinstall, home_interfaces=True,
                           after_verified_removal=not reinstall and self.root_reinstall_payload is not None)
        elif self.before_no_root_staging is None:
            self.preflight(install=True, defer_helper=True)
        if self.profile['edition'] == 'root':
            return self.install_root(inventory, migrate, reinstall)
        if not local_data and not ssap_key:
            raise ValueError('Remote-control pairing is required for No-root.')
        bundles, versions, tile = self.no_root_bundles(inventory, companion)
        original = bundles
        bundles, ramfs = self._no_root_packages(original)
        # Pairing, inventory and storage review can outlive the version review.
        self._check_ribbon_reinstall()
        expected = {}
        for data in bundles.values():
            for name, content in package.data_files(data).items():
                if '/state/' not in name:
                    expected[BASE.removesuffix('/usr/palm') + '/' + name] = hashlib.sha256(content).hexdigest()
        # The same atomic configuration slot and readback apply to both transports.
        key_data = json.dumps({'provider': 'local-v1'} if local_data else {'key': ssap_key}).encode()
        ids = [app['id'] for app in inventory['apps'] if app['id'] not in (HOME, HELPER, 'com.webos.app.home', package.ROOT_APP, package.SCREENSAVER_APP, package.RIBBON_APP, package.TILE_APP)]
        apps_data = json.dumps(ids).encode()
        expected[HELPER_STATE + '/ssap-key.json'] = hashlib.sha256(key_data).hexdigest()
        expected[HELPER_STATE + '/apps.json'] = hashlib.sha256(apps_data).hexdigest()
        root_ssh = self.profile.get('connection') == 'root-ssh'
        from . import no_root_observer
        pending = no_root_observer.begin(self, 'install', bundles, versions, expected,
            {'ssap-key.json': key_data, 'apps.json': apps_data}, setup_activation=True, ramfs=ramfs)
        if bundles is not original:
            # Only this uninterrupted call may submit new lightweight slots.
            result = no_root_observer.continue_operation(self, pending, initial=True)
        else:
            result = self.continue_no_root(pending)
        if tile and root_ssh:
            if result.get('installed') != 'no-root' or self.store.pending(self.profile):
                raise UserError('Verify the original No-root installation before setting up updates.',
                                reason_code='pending-operation')
            try:
                self.enable_system_updates()
            except (RuntimeError, OSError, ValueError) as error:
                message = 'Clean Your TV is installed. On-TV update setup needs attention.'
                if isinstance(error, UserError):
                    message += '\n' + str(error)
                raise UserError(message + '\nUse the saved root SSH connection, check status, then choose Enable updates '
                                'for all TV components to continue the original setup.',
                                reason_code='system-updates-incomplete') from error
            result['system_updates'] = True
        return result

    def single_tile_source(self):
        """Classify only unambiguous No-root installations under this connection."""
        if self.profile['edition'] == 'root':
            raise UserError('This installer supports single-tile setup for No-root only.',
                            reason_code='unsupported-operation')
        if self.store is not None and self.store.pending(self.profile):
            raise UserError('Previous operation is unresolved. Run cytv status or cytv restore; do not retry installation.',
                            reason_code='pending-operation')
        apps = {row['id']: row.get('version') for row in self.installed_apps()}
        other_owners = (package.ROOT_APP, 'com.cleanyourtv.root.updater', 'com.cleanyourtv.system.updater', package.TILE_APP)
        if getattr(self, 'homebrew_entry', False):
            from .single_tile_setup import installed_role
            if (package.TILE_APP not in apps or installed_role(self, require_tile_protocol=True) != 'homebrew'):
                raise UserError('The full Clean Your TV entry could not be verified.', reason_code='existing-installation')
            other_owners = (*other_owners[:-1], package.SCREENSAVER_APP)
        legacy = {app: apps[app] for app in (HOME, HELPER, 'com.cleanyourtv.updater') if app in apps}
        if {HOME, HELPER} <= legacy.keys():
            from .single_tile_maintenance import admission
            existing = admission(self, apps)
            if existing:
                return existing
        if package.RIBBON_APP in apps and HOME not in apps:
            raise UserError('Check the existing Clean Your TV installation before continuing.', reason_code='existing-installation')
        if any(app in apps for app in other_owners) or (legacy and not {HOME, HELPER} <= legacy.keys()):
            raise UserError('Check the existing Clean Your TV installation before continuing.',
                            reason_code='existing-installation')
        for app in (*other_owners, HOME, HELPER, 'com.cleanyourtv.updater'):
            if app not in legacy:
                self.verify_absent(app)
        return legacy

    def require_fresh_single_tile(self):
        if self.single_tile_source():
            raise UserError('Check the existing Clean Your TV installation before continuing.',
                            reason_code='existing-installation')

    def continue_no_root(self, expected_pending):
        from .no_root_observer import continue_operation
        return continue_operation(self, expected_pending)

    def has_root_updater(self):
        condition=' || '.join('[ -e '+p+' ] || [ -L '+p+' ]' for p in root_updater_paths())
        return bool(self.remote.run('if '+condition+'; then printf CYTV_EXISTING_UPDATER; fi').strip())

    def home_manager_receipt(self):
        """Persist Home Chooser mode in the host receipt so a resumed setup honors it."""
        return {'home_manager': self.home_manager} if self.home_manager is not None else {}

    def record_home_manager(self):
        """Finish a verified Root setup in Home Chooser mode; Change Home stays off."""
        from . import home_chooser
        pending = self.store.pending(self.profile) or {}
        if pending.get('home_manager') != home_chooser.MANAGER:
            raise UserError('Home Chooser mode is not part of this setup. Recovery data was kept.',
                            reason_code='pending-operation')
        # A No-root Home Helper from a migrated or resumed setup must not keep the
        # Home button. Stop it and verify it idle before the handoff; this never
        # turns on Change Home. Without a Helper this is a read-only check.
        self.stop_root_helper_for_activation(failure=home_chooser.HELPER_RUNNING)
        result = home_chooser.record(self)
        self.outcome.external_home(lambda: home_chooser.selected(self))
        self.store.finish(self.profile)
        return result

    def install_root(self, inventory, migrate, reinstall=None):
        if self.manifest.get('canonical_root'):
            from .unified_no_root import require_fresh_desktop_root
            if migrate or reinstall:
                raise UserError('Use the installer for the installed Clean Your TV version.')
            require_fresh_desktop_root(self)
        if self.tv_info.get('home_backend') == 'c1-native-gate':
            from .root_gate import install
            return install(self, inventory, migrate, reinstall)
        updater = self.payload / 'root-updater'
        try:
            updater_manifest = json.loads((updater / 'bundle.json').read_text())
            names = updater_manifest['files']
            if updater_manifest.get('schema') != 1 or not isinstance(names, dict) or not {'setup-updater.py', 'root-updater.ipk'} <= names.keys():
                raise ValueError('Invalid Root Updater bundle')
            for name, digest in names.items():
                path = updater / package.safe_name(name)
                if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                    raise ValueError('Root Updater bundle integrity mismatch')
        except (OSError, KeyError, TypeError, ValueError) as error:
            raise UserError('Root Updater bundle is missing or invalid. Use a complete installer build.') from error
        with tempfile.TemporaryDirectory(prefix='cytv-root-') as tmp:
            bundle = Path(tmp).resolve() / 'root'
            folder = self._graphics_paths['root']
            if self.home_manager == 'home-chooser' and self.manifest.get('root_chooser') is True:
                folder = folder.replace('root', 'root-chooser')
            shutil.copytree(self.payload / folder, bundle)
            if not migrate:
                package.personalize_root(bundle, inventory)
            manifest = json.loads((bundle / 'bundle.json').read_text())
            for name, digest in manifest['files'].items():
                if hashlib.sha256((bundle / package.safe_name(name)).read_bytes()).hexdigest() != digest:
                    raise ValueError('Prepared Root bundle integrity mismatch')
            package.verify_root_rollback_format((bundle / package.safe_name(manifest['package'])).read_bytes())
            release_sha = hashlib.sha256((bundle / 'release.json').read_bytes()).hexdigest()
            bundle_sha = hashlib.sha256((bundle / 'bundle.json').read_bytes()).hexdigest()
            budget = storage.install_budget({str(path.relative_to(bundle)): path.read_bytes()
                            for path in bundle.rglob('*') if path.is_file()} |
                            {'updater/' + str(path.relative_to(updater)): path.read_bytes()
                             for path in updater.rglob('*') if path.is_file()} |
                            ({package.SCREENSAVER_IPK: (self.payload / package.SCREENSAVER_IPK).read_bytes()}
                             if (self.payload / package.SCREENSAVER_IPK).is_file() else {}),
                            root=True)
            continuation = prepare_root_delivery(self, budget, reinstall)
            operation=uuid.uuid4().hex
            self.store.begin(self.profile,'install',release_sha=release_sha,bundle_sha=bundle_sha,migrate=migrate,
                             requires_updater=True,product_operation=operation,stage='coordinator-upload',
                             recovery_protocol='root-final-readback-v1', **continuation, **self.home_manager_receipt())
            self.progress('Uploading Root and recovery runtime…')
            try:
                stage=self.upload_product(bundle)
            except UserError as error:
                if error.reason_code == 'operation-timeout' and self.profile.get('root_variant') != LEGACY_VARIANT:
                    error.root_boundary = getattr(error, 'upload_boundary', 'upload-staging')
                raise
            self.store.checkpoint(self.profile,stage='coordinator-submitted',product_payload=stage)
            result=self.await_product('install',operation,stage,migrate=migrate)
            if result.get('installed')!=package.ROOT_APP or result.get('home_changed') is not False:
                raise UserError('Root installation readback is unexpected. Keep recovery state and run cytv status.')
            if self.root_action('status').get('result',{}).get('recovery',{}).get('integrity_verified') is not True:
                raise UserError('Root is installed, but recovery could not be verified. Run cytv status; activation has not started.')
            baseline_sha=result.get('baseline_sha')
            if not isinstance(baseline_sha,str) or not re.fullmatch('[a-f0-9]{64}',baseline_sha):
                raise UserError('Root updater recovery verification failed. Keep recovery state and run cytv status.')
            self.store.checkpoint(self.profile,stage='verify',baseline_sha=baseline_sha)
            self.verify_root_updater(baseline_sha)
            root_staging.retire(self.remote, stage, digests=self._product_digests[stage])
            self.outcome.packages_verified()
            updates_ready = may_check_updates(self.profile.get('root_variant'),
                                              self.tv_info.get('home_backend', 'system-profile'),
                                              self.tv_info.get('home_backend_schema'))
            if self.home_manager is not None:
                return dict(result, **self.record_home_manager(), updates_ready=updates_ready)
            # This receipt proves recovery infrastructure readiness, not OTA eligibility.
            self.store.checkpoint(self.profile, action='activate-root', stage='stop-helper', updates_ready=True)
            self.activate_root()
            return dict(result, home_changed=True, launch_requested=True, updates_ready=updates_ready)

    def _root_setup_check(self, name, state):
        detail = self.tv_info.get('root_setup_recovery')
        if detail is not None:
            detail['checks'][name] = state
            if state == 'pending': detail['reason'] = 'pending'
            elif state == 'unverified': detail['reason'] = name+'-unverified'

    def verify_root_updater(self, baseline_sha):
        script = """
import errno, hashlib, sys
from pathlib import Path
step = 'updater'
try:
    sys.path.insert(0, '/var/lib/clean-your-tv-root-updater/code')
    from updater.device import Device, STATE
    from updater.store import Store
    from updater.package import safe_bytes, inspect_package
    store = Store(STATE)
    Device(store).integrity()
    if store.read('bootstrap').get('phase') != 'complete': raise ValueError('Incomplete updater setup')
    step = 'rollback-baseline'
    current = store.read('current')
    if current.get('sha256') != sys.argv[1]: raise ValueError('Rollback baseline mismatch')
    raw = safe_bytes(STATE / 'cache' / (sys.argv[1] + '.ipk'), uid=0)
    if hashlib.sha256(raw).hexdigest() != sys.argv[1]: raise ValueError('Rollback cache mismatch')
    inspect_package(raw, current)
except Exception as error:
    # Preserve transport storage-full detection for real filesystem exhaustion.
    if isinstance(error, OSError) and error.errno in (errno.ENOSPC, errno.EDQUOT): raise
    # A fixed failed-boundary marker is evidence only; success still needs every check.
    print('CYTV_UPDATER_UNVERIFIED '+step)
else:
    print('CYTV_UPDATER_VERIFIED')
"""
        command = self._python_command([self._python(), '-c', script, baseline_sha])
        self._root_setup_check('updater', 'pending')
        self._root_setup_check('rollback-baseline', 'pending')
        raw = self.remote.run(command, timeout=60).strip()
        if raw != 'CYTV_UPDATER_VERIFIED':
            if raw == 'CYTV_UPDATER_UNVERIFIED updater':
                self._root_setup_check('rollback-baseline', 'not-run')
                self._root_setup_check('updater', 'unverified')
            elif raw == 'CYTV_UPDATER_UNVERIFIED rollback-baseline':
                self._root_setup_check('updater', 'verified')
                self._root_setup_check('rollback-baseline', 'unverified')
            else:
                self._root_setup_check('updater', 'unverified')
            raise UserError('Root updater recovery verification failed. Keep recovery state and run cytv status.')
        self._root_setup_check('updater', 'verified')
        self._root_setup_check('rollback-baseline', 'verified')
        self._root_setup_check('updater-transaction', 'pending')
        reply = self.remote.luna(UPDATER_APP + '.service/status', {}, app_id=package.ROOT_APP, timeout=110)
        transaction=reply.get('result')
        healthy=(transaction is None or (isinstance(transaction,dict) and transaction.get('schema')==1 and isinstance(transaction.get('id'),str) and re.fullmatch('[a-f0-9]{32}',transaction['id']) and transaction.get('phase') in ('complete','rolled-back','aborted') and transaction.get('homeResumePhase')==transaction.get('phase')))
        if reply.get('returnValue') is not True or 'result' not in reply or not healthy:
            self._root_setup_check('updater-transaction', 'unverified')
            raise UserError('Root updater service is not ready. Keep recovery state and run cytv status.')
        self._root_setup_check('updater-transaction', 'verified')

    @staticmethod
    def root_active(result):
        if result.get('backend') == 'c1-native-gate':
            from .root_gate import native_proof
            effective = result.get('effective', {})
            intent = result.get('intent') or {}
            return (result.get('recovery', {}).get('integrity_verified') is True
                    and intent.get('enabled') is True and intent.get('phase') == 'active'
                    and effective.get('backend') == 'c1-native-gate' and effective.get('profiles') is None
                    and native_proof(result) is not None
                    and effective.get('state') == 'armed'
                    and (effective.get('mounted') is True or effective.get('routing') == 'compositor-keyfilter-v1')
                    and effective.get('healthy') is True and effective.get('stock_verified') is False
                    and effective.get('stopped') is False
                    and isinstance(effective.get('token'), str) and effective['token'] == intent.get('token')
                    and re.fullmatch('[a-f0-9]{32}', effective['token']) is not None
                    and type(effective.get('guardian_pid')) is int and effective['guardian_pid'] > 1)
        return result.get('guardian_active') is True and Installer._root_profile_routing_verified(result)

    @staticmethod
    def _root_profile_routing_verified(result):
        use_mapping = diagnostics.context.mapping
        intent = use_mapping(result.get('intent'))
        recovery = use_mapping(result.get('recovery'))
        effective = use_mapping(result.get('effective'))
        profiles = use_mapping(effective.get('profiles'))
        idle = use_mapping(profiles.get('idleApp'))
        defaults = use_mapping(profiles.get('defaultApps'))
        # The rollback journal keeps both owned destinations after switching
        # back to CARD. It does not record which theme is currently selected.
        home = effective.get('sam_home')
        owned = (home == package.ROOT_APP or
                 (package.ROOT_APP == 'click.cytv.root.home' and home == 'click.cytv.root.overlay'
                  and use_mapping(result.get('journal')).get('split_route') == home))
        return (recovery.get('integrity_verified') is True
                and intent.get('enabled') is True and intent.get('phase') == 'active'
                and owned
                and idle.get('appId') == package.ROOT_APP
                and use_mapping(defaults.get('categories')).get('home') == package.ROOT_APP)

    def _root_activation_verified(self, activation):
        use_mapping = diagnostics.context.mapping
        result = use_mapping(self.root_action('status').get('result'))
        if self.root_active(result):
            return True
        journal = use_mapping(result.get('journal'))
        transaction = journal.get('transaction')
        activated = use_mapping(activation)
        if (result.get('backend') == 'c1-native-gate' or result.get('guardian_active') is not False
                or not self._root_profile_routing_verified(result) or journal.get('state') != 'pending'
                or not isinstance(transaction, str) or not transaction
                or transaction != activated.get('transaction') or result['intent'] != activated.get('intent')):
            return False
        # Input may be rescanning even when the current route and recovery are valid.
        # Require a fresh strict observation of the same activation before finishing.
        time.sleep(0.25)
        retry = use_mapping(self.root_action('status', timeout=10).get('result'))
        return (retry.get('backend') == result.get('backend')
                and retry.get('journal') == journal and retry.get('intent') == activated['intent']
                and self.root_active(retry))

    def stop_root_helper_for_activation(self, failure=None):
        self.progress('Stopping the old Home Helper…')
        while True:
            try:
                self.stop_helper()
                check = "import sys; sys.path.insert(0, '/var/lib/clean-your-tv-root/runtime'); from helper_bridge import require_idle; require_idle(); print('CYTV_HELPER_IDLE')"
                if self.remote.run(self._python_command([self._python(), '-c', check])).strip() != 'CYTV_HELPER_IDLE':
                    raise RuntimeError('Helper idle state is unconfirmed')
                break
            except RuntimeError:
                if not self.helper_retry():
                    raise UserError(failure or 'Root is installed, but Home Helper has not stopped. Press Home three times within two seconds (older Helper: hold Home for two seconds), release all buttons, then use Home settings > Turn on Home control. Run cytv status or cytv restore before reinstalling.') from None

    def recover_failed_activation(self, *, verified_support=False, expected_token=None, stock_only=False,
                                  routing_only=False):
        """Compensate our activation through the ownership-checked restore path.

        Keep the original stage/error, including when the compensation fails.
        Never repeat enable/launch or acknowledge the installation as complete.
        """
        diagnostic_key = 'root_activation_restore_failure'
        self.tv_info.pop(diagnostic_key, None)
        pending = self.store.pending(self.profile)
        if (self.profile['edition'] != 'root' or not pending or 'previous' in pending
                or pending.get('action') not in ('install', 'activate-root')
                or pending.get('stage') not in ('enable', 'launch', 'launch-submitting')):
            return False
        self.store.checkpoint(self.profile, activation_restore_pending=True, activation_restore='unverified')
        self.progress('Restoring LG Home…')
        from .errors import connection_interrupted
        restored_token = None
        for attempt in range(2):
            step = 'final-status' if restored_token is not None else 'initial-status'
            try:
                current = self.root_action('status').get('result', {})
                effective = current.get('effective', {})
                if current.get('recovery', {}).get('integrity_verified') is not True:
                    self.tv_info[diagnostic_key] = {'step': step, 'reason': 'integrity-unverified'}
                    return False
                if verified_support and current.get('backend') != 'c1-native-gate':
                    raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.',
                                    reason_code='root-operation-unconfirmed')
                if routing_only and (effective.get('routing') != 'compositor-keyfilter-v1'
                                     or expected_token is not None and effective.get('token') != expected_token):
                    raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.',
                                    reason_code='root-operation-unconfirmed')
                if restored_token is not None:
                    if (not self.root_setup_inactive(current)
                            or current.get('effective', {}).get('token') != restored_token):
                        self.tv_info[diagnostic_key] = {'step': 'final-status', 'reason': 'stock-home-unverified'}
                        return False
                elif not self.root_setup_inactive(current):
                    step = 'restore'
                    if stock_only or (expected_token is not None and effective.get('token') != expected_token):
                        self.tv_info[diagnostic_key] = {'step': step, 'reason': 'operation-unconfirmed'}
                        return False
                    if (verified_support and current.get('backend') == 'c1-native-gate'
                            and effective.get('routing') == 'compositor-keyfilter-v1'):
                        from .root_install_recovery import restore_activation
                        if routing_only:
                            from .root_activation import retained_filter_token
                            if retained_filter_token(current) != effective.get('token') or not effective.get('token'):
                                raise UserError('Root operation was not confirmed. Run cytv status; retain recovery state.',
                                                reason_code='root-operation-unconfirmed')
                        restored_token = effective.get('token')
                        if routing_only:
                            restore_activation(self, restored_token, routing_only=True)
                        else:
                            restore_activation(self, restored_token)
                    else:
                        self.root_action('restore')
                    step = 'final-status'
                    after = self.root_action('status').get('result', {})
                    if (not self.root_setup_inactive(after)
                            or restored_token is not None and after.get('effective', {}).get('token') != restored_token):
                        integrity = diagnostics.context.mapping(diagnostics.context.mapping(after).get('recovery'))
                        reason = ('stock-home-unverified' if integrity.get('integrity_verified') is True
                                  else 'integrity-unverified')
                        self.tv_info[diagnostic_key] = {'step': step, 'reason': reason}
                        return False
                step = 'finalize'
                self.store.checkpoint(self.profile, activation_restore_pending=False, activation_restore='verified')
                self.progress('LG Home is restored.')
                return True
            except Exception as error:
                interrupted = connection_interrupted(error)
                detail = {'step': step, 'reason': 'observation-failed'}
                if isinstance(error, TVCommandError):
                    detail.update(reason=error.diagnostic_reason, exit_status=error.exit_status)
                    if step == 'restore':
                        from .errors import root_restore_failure_details
                        detail.update(root_restore_failure_details(getattr(error, 'root_restore_failure', None)))
                elif interrupted:
                    detail['reason'] = 'connection-interrupted'
                elif isinstance(error, (json.JSONDecodeError, UnicodeError)):
                    detail['reason'] = 'invalid-response'
                elif isinstance(error, UserError) and error.reason_code == 'root-operation-unconfirmed':
                    detail['reason'] = 'operation-unconfirmed'
                reconnect = getattr(self, 'reconnect', None)
                if attempt or not reconnect or not interrupted:
                    self.tv_info[diagnostic_key] = detail
                    return False
                try:
                    self.remote = reconnect()
                except Exception:
                    detail['reconnect_failed'] = True
                    self.tv_info[diagnostic_key] = detail
                    return False
        return False

    def activate_root(self, *, resume_from=None):
        pending=self.store.pending(self.profile) or {}
        if resume_from is not None and pending != resume_from:
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        if pending.get('home_backend') == 'c1-native-gate':
            from .root_activation import activate
            return activate(self)
        if pending.get('product_operation'):
            current=self.product_action('status',pending['product_operation'],verify_current=True)
            if current.get('current') is not True:
                raise UserError('Root setup could not be verified for continuation. Recovery data was kept.')
        from .root_runtime_contract import verify
        verify(self)
        self.progress('Checking Root recovery…')
        if self.root_action('status').get('result', {}).get('recovery', {}).get('integrity_verified') is not True:
            raise UserError('Root is installed, but recovery could not be verified. Run cytv status; activation has not started.')
        if resume_from is not None:
            if self.store.pending(self.profile) != resume_from:
                raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
            from .state import private_write
            receipt = self.store.recovery(self.profile, 'resume-root-activation')
            private_write(receipt, json.dumps({'action': 'resume-root-activation', 'previous': resume_from}).encode())
            self.store.checkpoint(self.profile, stage='stop-helper', updates_ready=True)
        self.stop_root_helper_for_activation()
        self.store.checkpoint(self.profile, stage='enable')
        self.progress('Turning on Root Home control…')
        try:
            activation = self.root_action('enable').get('result')
            self.store.checkpoint(self.profile, stage='launch')
            self.progress('Opening Clean Your TV Home…')
            self.outcome.launch_submitted()
            self.remote.luna('com.webos.applicationManager/launch', {'id': package.ROOT_APP})
            self.outcome.launch_accepted()
            self.store.checkpoint(self.profile, launch_requested=True)
            self.outcome.startup_checking()
            if not self._root_activation_verified(activation):
                raise UserError('Root activation or recovery readback was not confirmed. Run cytv status or cytv restore. Recovery data was kept.')
            self.outcome.startup_observed('root-state-verified')
        except (OSError, RuntimeError, ValueError) as error:
            self.outcome.startup_observed('unverified')
            try:
                self.recover_failed_activation()
            except Exception:
                pass  # A failed recovery checkpoint must not replace the first error.
            if isinstance(error, UserError):
                raise  # Preserve sanitized SSH/Luna evidence and the pending stage.
            raise UserError('Root is installed, but activation or opening Home could not be confirmed. Run cytv status to inspect it, or cytv restore to return to LG Home. Recovery data was kept; do not reinstall blindly.') from None
        self.store.finish(self.profile)

    def stop_helper(self):
        """Stop Helper and return whether the same inventory contained Home."""
        apps = {app['id'] for app in self.installed_apps()}
        if HELPER in apps:
            try:
                self.remote.luna('com.local.nativehome.service/disable', {})
            except TVRejected as error:
                if (self.profile['edition'] != 'no-root' or error.luna['operation'] != 'helper-disable'
                        or error.luna['error_code'] != -1):
                    raise
                from .helper_stop import PROGRAM
                if self.remote.run('/usr/bin/node', data=PROGRAM.encode(), timeout=15).strip() != 'CYTV_HELPER_STOP_REQUESTED':
                    raise UserError('Home Helper stop could not be verified. Keep recovery state and run cytv status.')
                for attempt in range(16):
                    if self.helper_state() in ('stopped', 'stale'):
                        return HOME in apps
                    if attempt < 15:
                        time.sleep(1)
                raise UserError('Home Helper stop could not be verified. Keep recovery state and run cytv status.')
        from .helper_stop import PROGRAM
        # Keep Node refusals (1) distinct from a PID timeout (124) in SSH diagnostics.
        self.remote.run(
            'if [ -f ' + HELPER_STATE + '/controller.pid ]; then '
            '/usr/bin/node || exit 1; '
            'n=0; while [ -e ' + HELPER_STATE + '/controller.pid ]; do '
            'n=$((n+1)); [ "$n" -le 15 ] || exit 124; sleep 1; done; '
            'else cat >/dev/null; fi',
            data=PROGRAM.encode(), timeout=25)
        return HOME in apps

    def root_inventory(self, fallback):
        """Use the existing fixed Root catalog reader; Root needs no SSAP key."""
        import base64
        if self.profile['edition']!='root':raise ValueError('Root inventory requires Root')
        observed=self.tv_info['root_inventory']={'applications':'unknown','inputs':'unknown'}
        self.tv_info.pop('root_inventory_failures',None)
        try:
            from .root_catalog import capture
            replies,failures=capture(self.remote)
            if failures:self.tv_info['root_inventory_failures']=failures
            module=self.coordinator_code()+'/app-inventory.js'
            # Reuse the shipped validation/icon reader with captured SSH replies.
            # Supplying its I/O provider avoids even loading Node child_process.
            captured=json.dumps({'replies':replies,'failures':failures},separators=(',',':'))
            program=('var reader=require('+json.dumps(module)+');'
                     'var captured=JSON.parse('+json.dumps(captured)+'),failures=captured.failures;'
                     'function reply(file,args,options,done){'
                     'var index=args[2]==="luna://com.webos.applicationManager/listApps"?0:'
                     'args[2]==="luna://com.webos.service.eim/getAllInputStatus"?1:-1;'
                     'if(file!=="/usr/bin/luna-send"||index<0)throw Error("Invalid catalog read");'
                     'done(null,JSON.stringify(captured.replies[index]));}'
                     'function unavailable(kind){return function(error){'
                     'failures[kind]=error&&error.inventory||{reason:"unknown"};return null;};}'
                     'Promise.all([captured.replies[0]===null?Promise.resolve(null):reader(reply).catch(unavailable("applications")),'
                     'captured.replies[1]===null?Promise.resolve(null):reader.inputs(reply).catch(unavailable("inputs"))])'
                     '.then(function(value){value.push(failures);process.stdout.write(JSON.stringify(value));},function(){process.exit(1);});').encode()
            value=json.loads(self.remote.run('/usr/bin/node',data=program,timeout=30))
            self.retire_coordinator()
            if not isinstance(value,list) or len(value)!=3 or not isinstance(value[2],dict):raise ValueError('Invalid Root inventory')
            failures=diagnostics.context.inventory_failures(value[2])
            if failures:self.tv_info['root_inventory_failures']=failures
            observed['applications']='unavailable' if value[0] is None else 'unknown'
            observed['inputs']=('unavailable' if value[1] is None else 'read'
                if isinstance(value[1],dict) and value[1].get('returnValue') is True
                and isinstance(value[1].get('devices'),list) and len(value[1]['devices'])<=100 else 'invalid')
            if not isinstance(value[0],list) or len(value[0])>200:
                if value[0] is not None:observed['applications']='invalid'
                raise ValueError('Invalid Root inventory')
            if observed['inputs']=='invalid':raise ValueError('Invalid Root inputs')
            observed['applications']='invalid'
            def text(value):
                return isinstance(value,str) and bool(value) and '\0' not in value and len(value.encode('utf-8'))<=256
            apps=[];seen=set()
            for app in value[0]:
                if not isinstance(app,dict):raise ValueError('Invalid Root application')
                if app.get('hidden'):continue
                if not text(app.get('id')) or not text(app.get('title')):raise ValueError('Invalid Root application')
                if app['id'] in seen:continue
                seen.add(app['id'])
                icon=app.get('icon') or 'data:image/png;base64,'+base64.b64encode(fallback).decode('ascii')
                if not isinstance(icon,str) or len(icon)>45000 or not icon.startswith(('data:image/png;base64,','data:image/jpeg;base64,','data:image/webp;base64,')):raise ValueError('Invalid Root icon')
                item={key:app[key] for key in ('id','title')};item['icon']=icon
                if isinstance(app.get('iconColor'),str) and re.fullmatch('#[a-fA-F0-9]{6}',app['iconColor']):item['iconColor']=app['iconColor']
                apps.append(item)
            inputs=[];seen=set()
            for device in value[1]['devices'] if value[1] is not None else []:
                if not isinstance(device,dict) or not text(device.get('appId')) or device['appId'] in seen:continue
                label=next((device[k] for k in ('label','deviceName','spdProductDescription','id','appId') if text(device.get(k))),device['appId'])
                seen.add(device['appId']);inputs.append({'appId':device['appId'],'label':label})
            result={'apps':apps,'inputs':inputs};package.inventory_script(result)
            observed['applications']='read'
            if observed['inputs']=='unavailable':
                self.progress('Warning: TV inputs could not be read. Continuing with applications only.')
            return result
        except (ConnectionError,TimeoutError,EOFError) as error:
            raise UserError('Connection to the TV was interrupted. Check the connection and try again.',reason_code='connection-interrupted') from error
        except (OSError,ValueError,TypeError,KeyError,TVCommandError) as error:
            raise UserError('Could not read installed applications.',reason_code='inventory-unavailable') from error

    def installed_apps(self, timeout=30):
        reply = self.remote.luna('com.webos.applicationManager/dev/listApps', {}, timeout=timeout)
        apps = reply.get('apps')
        if not isinstance(apps, list) or any(
                not isinstance(app, dict) or not isinstance(app.get('id'), str) or not app['id'].strip()
                for app in apps):
            raise UserError('Could not read installed applications.', reason_code='inventory-unavailable')
        return apps

    def may_omit_no_root_inputs(self):
        from .no_root_cleanup import APPS

        if getattr(self, '_root_handoff', None):
            return False
        return all(isinstance(app, dict) and isinstance(app.get('id'), str) and app['id']
                   and app['id'] not in APPS for app in self.installed_apps())

    def _check_ribbon_reinstall(self, observed=None):
        # On this firmware replacing Home unlinks Ribbon's opkg control and
        # file list. appinstalld then omits --force-reinstall for Ribbon,
        # while opkg still has that version in its status database.
        if (self.profile['edition'] != 'no-root' or 'ribbon' not in self.manifest
                or self.tv_info.get('firmwareVersion') != '05.40.97'
                or self.tv_info.get('sdkVersion') != '4.10.0'):
            return
        if observed is None:
            observed = self._read_version_catalog()
        if (any(app['id'] == HOME for app in observed)
                and any(app['id'] == package.RIBBON_APP and app.get('version') == self.manifest['home_version']
                        for app in observed)):
            raise UserError('Reinstalling Home on this TV can prevent Ribbon from installing. No packages were sent. '
                            'Keep your current setup or use an installer with a newer version of Home.',
                            reason_code='no-root-ribbon-reinstall')

    def _read_version_catalog(self):
        observed = self.installed_apps()
        self.tv_info['components'] = diagnostics.context.status_summary({'device': {'apps': observed}}).get('components', {})
        return observed

    def version_summary(self):
        observed = self._read_version_catalog()
        self._check_ribbon_reinstall(observed)
        apps = {app['id']: app for app in observed}
        if (self.profile['edition'] == 'no-root' and not self.profile.get('connection')
                and HOME in apps and 'ribbon' in self.manifest):
            # SAM can omit custom manifest fields. Do not infer opt-in from
            # older versions that used a card by default.
            from .single_tile_setup import read_app_file
            try:
                current = json.loads(read_app_file(self, HOME, 'appinfo.json'))
                if (isinstance(current, dict) and current.get('id') == HOME
                        and current.get('version') == apps[HOME].get('version')
                        and current.get('cytvHomeWindow') == 'fullscreen'
                        and current.get('defaultWindowType') == 'card' and current.get('transparent') is False):
                    self.home_window = 'fullscreen'
            except (OSError, ValueError, RuntimeError):
                # Old and partially removed installs may have only a SAM entry.
                pass
        if self.manifest.get('single_tile'):
            targets = [(package.TILE_APP, 'Clean Your TV', self.manifest['single_tile']['version'])]
        elif self.profile['edition'] == 'root':
            if self.tv_info.get('home_backend') == 'c1-native-gate':
                variant = self.manifest['root_backends']['c1-native-gate']['graphics'][self.tv_info['graphics_resolution']]
                root = json.loads((self.payload / package.safe_name(variant) / 'release.json').read_text())['version']
                targets = [(package.ROOT_APP, 'Root (experimental)', root)]
            else:
                directory = getattr(self, '_graphics_paths', {}).get('root', 'root')
                root = json.loads((self.payload / package.safe_name(directory) / 'release.json').read_text())['version']
                files = package.data_files((self.payload / 'root-updater/root-updater.ipk').read_bytes())
                updater = json.loads(files['usr/palm/applications/' + UPDATER_APP + '/appinfo.json'])['version']
                targets = [(package.ROOT_APP, 'Root', root), (UPDATER_APP, 'Root Updater', updater)]
        else:
            targets = [(HOME, 'Home', self.manifest['home_version']),
                       (HELPER, 'Home Helper', self.manifest['helper_version'])]
        rows = []
        for app, name, target in targets:
            current = apps.get(app, {}).get('version')
            action = 'Version change'
            if app not in apps:
                action = 'Install'
            elif current == target:
                action = 'Reinstall'
            elif (isinstance(current, str) and re.fullmatch(r'\d+\.\d+\.\d+', current)
                  and re.fullmatch(r'\d+\.\d+\.\d+', target)):
                action = 'Update' if tuple(map(int, current.split('.'))) < tuple(map(int, target.split('.'))) else 'Downgrade'
            current = current or i18n.translate('Unknown version' if app in apps else 'Not installed')
            rows.append(f'{i18n.translate(name)}: {current} → {target} ({i18n.translate(action)})')
        return rows

    def verify_installed(self):
        # Called only after both live install streams confirmed completion.
        # SAM's catalog can lag that reply; retry reads, never package requests.
        deadline = time.monotonic() + 10
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            observed = self.installed_apps(timeout=remaining)
            self.tv_info['components'] = diagnostics.context.status_summary({'device': {'apps': observed}}).get('components', {})
            apps = {app['id']: app for app in observed}
            if time.monotonic() >= deadline:
                break
            if all(apps.get(app, {}).get('version') == self.manifest[key]
                   for app, key in ((HOME, 'home_version'), (HELPER, 'helper_version'))):
                return
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(1, remaining))
        raise UserError('Installed version did not match the package. Run cytv status; do not retry blindly.', reason_code='version-mismatch')

    def status(self, *, read_only=False):
        self.tv_info.pop('root_launcher_lifetime', None)
        diagnostics.context.collect_node_version(self.remote, self.tv_info)
        pending=self.store.pending(self.profile)
        from .root_passive import collect_beta, direct_native
        native = self.profile['edition'] == 'root' and direct_native(pending)
        if self.profile.get('root_variant') == LEGACY_VARIANT or native:
            observation = collect_beta(self.remote, pending) if native else collect_beta(self.remote)
            self.tv_info['root_beta_state'] = observation
            stage = observation.get('deployment_stage', 'unknown')
            if ((native and read_only) or
                    (pending is None and stage in (*ROOT_SUBMISSION_STAGES, 'provision-finalize-starting'))):
                # The passive reader never imports code from an unfinished deployment.
                result = {'device': {'deployment_stage': stage}, 'pending': pending, 'reconciled': None,
                          'reconciliation': None, 'can_resume_root_setup': False, 'deployment_stage': stage}
                self.tv_info['status'] = result
                return result
        if pending and pending.get('recovery_protocol')=='clean-removal-v1':
            result = self.observe_recovery()
            if read_only and self.profile.get('root_variant') == LEGACY_VARIANT:
                from .root_passive import collect_removal
                snapshot = collect_removal(self.remote, pending)
                if self.store.pending(self.profile) == pending:
                    result['saved_tv_removal'] = snapshot
            return result
        try:
            result=self._status(reconcile=False, passive=True) if read_only else self._status()
        except Exception:
            if self.profile['edition']=='root':
                self.collect_root_diagnostics()
            raise
        self.tv_info['status']=result
        self._collect_observed_root_diagnostics(result)
        if (self.profile['edition'] == 'root' and not pending
                and not result.get('pending') and result.get('device')):
            from .root_activation_diagnostics import launcher_lifetime
            self.tv_info['root_launcher_lifetime'] = launcher_lifetime(self.remote)
        return result

    def _collect_observed_root_diagnostics(self, result):
        if (self.profile['edition']=='root' and result.get('device')
                and 'passive' not in result['device'].get('product', {})):
            self.collect_root_diagnostics()

    def observe_clean_removal(self, pending):
        """Check the given removal receipt and its TV monitor without writing the receipt."""
        from .recovery_state import assess, removal_summary

        result={'device':{},'pending':pending,'assessment':assess(self.profile,pending),
                'removal':removal_summary(pending),'can_resume_root_setup':False}
        self.tv_info['status']=result
        if self.profile['edition']=='root':
            self.collect_root_diagnostics()
        elif self.profile.get('connection') != 'root-ssh':
            from .no_root_cleanup import inspect_binding, inspect_catalog_conflicts, inspect_package_removal
            binding = inspect_binding(self, pending=pending)
            result['removal_binding'] = binding
            if binding.get('reservation') in ('matched', 'absent', 'interrupted'):
                monitor = inspect_package_removal(self, pending)
                if monitor is not None:
                    result['package_removal_monitor'] = monitor
                else:
                    conflicts = inspect_catalog_conflicts(self, pending)
                    if conflicts is not None:
                        result['removal']['catalog_conflicts'] = conflicts
            result['assessment'] = assess(self.profile, pending, result)
            result['removal']['reason'] = result['assessment']['reason']
            if result.get('package_removal_monitor') == 'busy':
                result['removal']['stage'] = 'package-removal'
        return result

    def observe_recovery(self):
        """Read current proofs without clearing or archiving the host receipt.

        Root checks can stage verified support code, as explained by the UI;
        they never submit packages or activate Home here.
        """
        from .recovery_state import assess
        self.tv_info.pop('root_setup_recovery', None)
        pending = self.store.pending(self.profile)
        if pending and pending.get('recovery_protocol')=='clean-removal-v1':
            return self.observe_clean_removal(pending)
        if pending is None and self.profile.get('root_variant') == 'node012-beta':
            stage = _unbound_beta_submission(self.remote, self.tv_info)
            if stage:
                result = {'device': {'deployment_stage': stage}, 'pending': None,
                          'can_resume_root_setup': False, 'deployment_stage': stage}
                result['assessment'] = assess(self.profile, pending, result)
                self.tv_info['status'] = result
                return result
        initial = assess(self.profile, pending)
        result = ({'device': {}, 'pending': pending, 'can_resume_root_setup': False}
                  if initial['reason'] in ('unsupported-receipt', 'inherited-operation')
                  else self._status(reconcile=False, trusted_recovery=pending is not None and
                                    pending.get('recovery_protocol') == 'root-final-readback-v1'))
        from .root_passive import collect_beta, direct_native
        from .root_activation import failed_home_token
        if self.profile['edition'] == 'root' and failed_home_token(pending, result):
            result['native_home_off_verified'] = (
                self.root_setup_inactive(result['device']['result'])
                and self.root_files_match(pending) and self.store.pending(self.profile) == pending)
        if self.profile['edition'] == 'root' and direct_native(pending):
            proof = collect_beta(self.remote, pending)
            self.tv_info['root_beta_state'] = proof
            result['native_home_off_verified'] = (
                result.get('deployment_stage') == 'installed-recovery-only'
                and result.get('can_resume_root_setup') is True
                and proof.get('request_binding') == 'matched'
                and proof.get('current_app_manifest') == 'present'
                and self.store.pending(self.profile) == pending)
        result['assessment'] = assess(self.profile, self.store.pending(self.profile), result)
        self.tv_info['status'] = result
        setup = self.tv_info.get('root_setup_recovery', {})
        if (result['assessment']['reason'] != 'foreign-operation'
                and setup.get('reason') not in ('receipt-unverified', 'restoration-pending')):
            self._collect_observed_root_diagnostics(result)
        return result

    def inspect_root_product(self, expected_pending):
        """Explicit trusted support-code inspection of one original installation."""
        pending=self.store.pending(self.profile)
        if (pending != expected_pending or not pending or 'previous' in pending
                or self.profile['edition']!='root' or pending.get('action')!='install'
                or not re.fullmatch('[a-f0-9]{32}',pending.get('product_operation',''))):
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        result=self._status(reconcile=False, trusted_recovery=True)
        if self.store.pending(self.profile)!=pending:
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        from .recovery_state import assess
        result['assessment']=assess(self.profile,pending,result)
        self.tv_info['status']=result
        return result

    def _save_product_baseline(self, pending, observation):
        event=observation.get('device',{}).get('product',{})
        proof=event.get('result',{})
        if (self.store.pending(self.profile)!=pending or event.get('operation')!=pending.get('product_operation')
                or event.get('state')!='complete' or event.get('current') is not True
                or observation.get('can_resume_root_setup') is not True
                or not re.fullmatch('[a-f0-9]{64}',proof.get('baseline_sha',''))):
            raise UserError('Root setup could not be verified for continuation. Recovery data was kept.')
        from .state import private_write
        history=self.store.recovery(self.profile,'continue-root-product')
        private_write(history,json.dumps({'action':'continue-root-product','previous':pending}).encode())
        self.store.checkpoint(self.profile,stage='verify',baseline_sha=proof['baseline_sha'],requires_updater=True)

    def continue_root_product(self, expected_pending):
        result=self.inspect_root_product(expected_pending)
        event=result['device']['product']
        if event.get('can_resume') is not True or event.get('resume_reason')!='original_final_readback_verified':
            raise UserError('Root continuation could not be verified. Recovery data was kept.', reason_code='pending-operation')
        operation=expected_pending['product_operation']
        reply=self.product_action('install',operation,resume=True)
        deadline=time.monotonic()+120
        while reply['state']=='pending' and time.monotonic()<deadline:
            time.sleep(1)
            reply=self.product_action('status',operation,verify_current=True,trusted_recovery=True)
        result=self.inspect_root_product(expected_pending)
        self._save_product_baseline(expected_pending,result)
        return result

    def inspect_root_cancellation(self, expected_pending):
        from .root_install_recovery import invoke
        if (self.profile['edition']!='root' or not isinstance(expected_pending,dict)
                or expected_pending.get('action')!='install'
                or self.store.pending(self.profile)!=expected_pending or 'previous' in expected_pending):
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        proof=invoke(self,'inspect',expected_pending)
        if self.store.pending(self.profile)!=expected_pending:
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        from .recovery_state import assess
        status=self.tv_info.setdefault('status',{})
        status['cancellation']=proof
        status['assessment']=assess(self.profile,expected_pending,status)
        return proof

    def cancel_root_product(self, expected_pending, expected_proof):
        from .root_install_recovery import invoke
        proof=self.inspect_root_cancellation(expected_pending)
        if (proof!=expected_proof or proof.get('state') not in
                ('admissible','admitted','remove-observed','cancellation-terminal-pending','cancelled-and-removed')):
            raise UserError('Root cancellation could not be verified. Recovery data was kept.', reason_code='pending-operation')
        if proof['state']!='cancelled-and-removed':
            invoke(self,'remove',expected_pending,proof)
        disposition=self.inspect_root_cancellation(expected_pending)
        if (disposition.get('state')!='cancelled-and-removed' or disposition.get('lease_terminal') is not True
                or disposition.get('proof_sha256')!=proof.get('proof_sha256')
                or disposition.get('candidate_sha256')!=proof.get('candidate_sha256')
                or disposition.get('home_changed') is not False):
            raise UserError('Root cancellation could not be verified. Recovery data was kept.', reason_code='pending-operation')
        from .state import private_write
        history=self.store.recovery(self.profile,'cancelled-root-install')
        private_write(history,json.dumps({'action':'cancelled-root-install','stage':'verified',
                                        'previous':expected_pending,'disposition':disposition}).encode())
        self.store.finish(self.profile)
        return disposition

    def reconcile_recovery(self, expected_pending):
        """Explicit local completion; fresh backend evidence remains authority."""
        previous = self.store.pending(self.profile)
        if not previous or previous != expected_pending:
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        result = self.observe_recovery()
        reason = result.get('reconciliation')
        if (reason not in ('product-removal-verified', 'root-activation-verified')
                or self.store.pending(self.profile) != previous):
            raise UserError('Recovery could not be verified. Recovery data was kept.', reason_code='pending-operation')
        from .state import private_write
        receipt = self.store.recovery(self.profile, 'reconcile-recovery')
        private_write(receipt, json.dumps({'action': 'reconcile-recovery', 'stage': 'verified',
            'reason': reason, 'previous': previous}).encode())
        self.store.finish(self.profile)
        return {'reconciled': reason}

    def _status(self, reconcile=True, trusted_recovery=False, *, passive=False):
        self.tv_info.pop('root_setup_recovery', None)
        pending = self.store.pending(self.profile)
        restoring = bool(pending and pending.get('activation_restore_pending') is True)
        reconcile = reconcile and not restoring
        if pending and pending.get('recovery_protocol') == 'no-root-original-stream-v1':
            from .no_root_observer import observe
            result = observe(self, pending, read_only=True) if passive else observe(self, pending)
            if self.profile['edition'] == 'no-root':
                diagnostics.context.collect_contract_events(self.remote, self.tv_info)
            return result
        if self.profile['edition'] == 'no-root':
            diagnostics.context.collect_contract_events(self.remote, self.tv_info)
        from .root_passive import collect, is_native_pending
        native_pending = self.profile['edition']=='root' and is_native_pending(pending)
        if native_pending or (self.profile['edition']=='root' and pending and pending.get('action')=='install'
                and pending.get('stage')=='coordinator-submitted' and not trusted_recovery) or (
                passive and self.profile['edition'] == 'root' and pending and pending.get('product_operation')):
            # A failed submission/status (including SSH 127) does not authorize
            # staging a replacement driver or executing retained binding code.
            # The passive reader understands installation journals only. Other
            # saved goals may be reported without running a coordinator on TV.
            observed = (collect(self.remote, pending['product_operation'], pending)
                        if pending['action'] == 'install' else {'schema': 1, 'status': 'unavailable'})
            event=dict(operation=pending['product_operation'],action=pending['action'],state='recovery_required',
                       stage='blocked',code='operation_requires_recovery',can_resume=False,
                       resume_reason='recovery_evidence_required',passive=observed)
            if native_pending and observed.get('status') == 'native-complete':
                event.update(state='complete', stage='complete', code='verified', home_changed=False)
            if native_pending and observed.get('status')=='read':
                event.update(stage=observed['stage'],code='installation_requires_recovery',home_changed=False)
                if 'failure' in observed:event['failure']=observed['failure']
            if observed.get('stage') == 'root-updater':
                event.update(stage='root-updater', code='installation_requires_recovery', home_changed=False,
                             updater_failure=observed['updater_failure'])
                if 'failure' in observed:
                    event['failure'] = observed['failure']
            return dict(device={'product':event},pending=pending,reconciled=None,can_resume_root_setup=False)
        if not passive and not pending and self.profile['edition']=='root' and not self.native_root_present():
            try:
                inspected=self.product_action('inspect')
                active=inspected.get('active_operation')
                if isinstance(active,dict):
                    if (active.get('action') == 'install' and active.get('state') == 'recovery_required'
                            and active.get('stage') == 'root-updater' and active.get('home_changed') is False):
                        # Read the active device operation for diagnosis even
                        # when the original host receipt is unavailable.
                        try:
                            observed = collect(self.remote, active.get('operation'))
                        except (OSError, RuntimeError, ValueError):
                            observed = {}
                        if observed.get('stage') == 'root-updater':
                            active = dict(active, updater_failure=observed['updater_failure'])
                    return {'device':{'product':active},'pending':None,'reconciled':None,'can_resume_root_setup':False,'active_operation':active.get('operation')}
            except (OSError,RuntimeError,ValueError,KeyError):pass
        if pending and pending.get('product_operation') and pending.get('action') in ('install','uninstall'):
            event, reconciliation, can_resume = self._observe_product_status(pending, trusted_recovery)
            reconciled = self._finish_status_transition(reconciliation) if reconcile else None
            return {'device':{'product':event},'pending':self.store.pending(self.profile),'reconciled':reconciled,
                    'reconciliation':reconciliation, 'can_resume_root_setup':can_resume and not restoring}
        if pending and pending.get('action') == 'enable-system-updates':
            action = 'status'
            stage = pending.get('support_upload')
            if (self.profile['edition'] == 'no-root' and self.profile.get('connection') == 'root-ssh'
                    and pending.get('stage') == 'setup' and isinstance(stage, str)):
                if 'bootstrap_digest' not in pending and re.fullmatch(r'/tmp/cytv-system-updater-[0-9a-f]{32}', stage):
                    action = 'status-no-root'
                elif ('bootstrap_digest' in pending and 'native_payload' not in pending
                      and re.fullmatch(r'(?:/tmp|'+re.escape(root_staging.ROOT)+r')/cytv-system-updater-[0-9a-f]{32}', stage)
                      and isinstance(pending.get('bootstrap_digest'), str)
                      and re.fullmatch('[0-9a-f]{64}', pending['bootstrap_digest'])
                      and isinstance(pending.get('diagnostic_id'), str)
                      and re.fullmatch('[0-9a-f]{32}', pending['diagnostic_id'])):
                    action = 'status-pair-setup'
            report = self.system_updater_cleanup(action)
            completion = self._system_updater_completion(report) if reconcile else None
            if (completion=='system-updater-bootstrap-verified' and pending.get('bootstrap_digest')
                    and (report.get('edition')!='no-root' or report.get('product_schema')!=2
                         or report.get('ownership_verified') is not True or report.get('bootstrap_digest')!=pending['bootstrap_digest']
                         or report.get('setup_id')!=pending.get('diagnostic_id'))):
                completion=None
            if (completion == 'system-updater-not-started' and 'bootstrap_digest' in pending
                    and pending.get('stage') == 'setup'):
                # Only the original setup receipt can retire its authenticated upload.
                # A failed read or retirement leaves the same receipt available for retry.
                if (action != 'status-pair-setup' or report != {'present': False}
                        or self.store.pending(self.profile) != pending):
                    completion = None
                elif stage.startswith(root_staging.ROOT + '/'):
                    digests = pending.get('staging_digests')
                    if (not isinstance(digests, dict)
                            or not {'bundle.json', 'system-updater.ipk', 'setup-system-updater.py'} <= digests.keys()
                            or any(not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value)
                                   for value in digests.values())):
                        raise UserError('Root staging retirement could not be verified. Recovery data was kept.', reason_code='pending-operation')
                    root_staging.retire_completed(self, pending)
            if completion == 'system-updater-bootstrap-verified':
                root_staging.retire_completed(self, pending)
                if pending.get('bootstrap_digest'):
                    self.store.clear_update_setup(self.profile)
            reconciled = self._finish_status_transition(completion)
            return {'device': {'system_updater': report}, 'pending': self.store.pending(self.profile),
                    'reconciled': reconciled, 'can_resume_root_setup': False}
        if self.profile['edition'] == 'root':
            return self._root_deployment_status(pending, reconcile, restoring, passive)
        device = {'apps': [{k: app.get(k) for k in ('id', 'version')} for app in self.installed_apps()
                           if app.get('id') in (HOME, HELPER)], 'helper_state': self.helper_state()}
        if pending is None and not any(app['id'] == HOME for app in device['apps']):
            eim = self.read_eim(timeout=5)
            device['home_input'] = {True: 'orphaned', False: 'absent'}.get(eim, 'unknown')
            # Registration and the remembered source can diverge after Dev Mode cleanup.
            device.update(self._last_input_targets())
        # App inventory and files describe a snapshot, not the outcome of an
        # interrupted installer transaction. No supported terminal readback
        # is established for these legacy receipts; retain them unchanged.
        return {'device': device, 'pending': self.store.pending(self.profile), 'reconciled': None,
                'can_resume_root_setup': False, 'reconciliation': None}

    def _finish_status_transition(self, completion):
        if completion is not None:
            self.store.finish(self.profile)
        return completion

    def _observe_product_status(self, pending, trusted_recovery):
        event = self.product_action('status', pending['product_operation'], verify_current=True,
                                    **({'trusted_recovery': True} if trusted_recovery else {}))
        if event['state'] != 'complete' or event.get('current') is not True:
            return event, None, False
        if pending['action'] == 'uninstall':
            return event, 'product-removal-verified', False

        event = dict(event)
        reason = 'current-package-files-unverified'
        try:
            proof = event['result']
            if (proof.get('installed') != package.ROOT_APP or proof.get('home_changed') is not False
                    or proof.get('verified') is not True or not re.fullmatch('[a-f0-9]{64}', proof.get('baseline_sha', ''))):
                raise ValueError('current_product_proof_required')
            device = self.root_action('status').get('result', {})
            reason = 'stock-routing-unverified'
            if self.root_setup_inactive(device):
                reason = 'updater-baseline-unverified'
                self.verify_root_updater(event['result']['baseline_sha'])
                return event, None, True
            effective = device.get('effective', {})
            profiles = effective.get('profiles', {}) if effective.get('sam_home') == 'com.webos.app.home' else {}
            if (profiles.get('defaultApps', {}).get('categories', {}).get('home') == 'com.webos.app.home'
                    and profiles.get('idleApp', {}).get('appId') == 'com.webos.app.home'):
                reason = 'intent-guardian-unverified'
        except (RuntimeError, ValueError, KeyError, TypeError):
            pass
        event['setup_reason'] = reason
        return event, None, False

    @staticmethod
    def _system_updater_completion(report):
        if report.get('present') is False:
            # The root helper also proves no owned bootstrap process can
            # still create state or submit an installer operation.
            return 'system-updater-not-started'
        if report.get('present') is True and report.get('bootstrap_complete') is True and report.get('disabled') is False:
            return 'system-updater-bootstrap-verified'
        return None

    def _root_deployment_status(self, pending, reconcile, restoring, passive):
        raw = self.remote.run('if [ -f ' + ROOT_STATE + '/deploy.json ]; then cat ' + ROOT_STATE + '/deploy.json; '
                              'elif [ -e ' + ROOT_STATE + ' ] || [ -L ' + ROOT_STATE + ' ]; then printf \'{"stage":"incomplete-state"}\'; '
                              'else printf \'{"stage":"absent"}\'; fi')
        stage = json.loads(raw).get('stage')
        if stage == 'cancellation-admitted' and not passive:
            installation = self.root_installation()
            if installation.get('clean_removal_verified') is True and installation.get('can_install') is True:
                return {'device': {'installation': installation}, 'deployment_stage': 'verified-clean',
                        'pending': self.store.pending(self.profile), 'reconciled': None,
                        'can_resume_root_setup': False, 'reconciliation': None}

        reconciled = None
        if reconcile and pending and pending['action'] == 'archive-root-state':
            readback = self.root_archive('reconcile', pending.get('archive'), pending.get('identity'))
            if readback.get('state') in ('archived', 'not-archived'):
                # Archive has its own proof. Complete it before further deployment reads.
                reconciled = self._finish_status_transition('root-archive-' + readback['state'])
                pending = None

        result = {'deployment_stage': stage}
        reconciliation = None
        can_resume = False
        permissions = {}
        if stage == 'installed-recovery-only':
            result = self.root_action('status', **({'read_only': True} if passive else {}))
            reconciliation, completion, can_resume = self._installed_root_status(
                pending, result.get('result', {}), reconcile, restoring, permissions)
            reconciled = completion or reconciled
        else:
            completion = self._root_absence_completion(stage, pending, reconcile)
            reconciled = self._finish_status_transition(completion) or reconciled
        return {'device': result, 'pending': self.store.pending(self.profile), 'reconciled': reconciled,
                'can_resume_root_setup': can_resume, 'reconciliation': reconciliation,
                'deployment_stage': stage, **permissions}

    def _installed_root_status(self, pending, device, reconcile, restoring, permissions):
        reconciliation = None
        reconciled = None
        # Explicit recovery needs the original package proof. Ordinary status
        # also supports legacy activation receipts without those hashes.
        if (pending and not restoring and pending['action'] == 'activate-root'
                and self.root_active(device) and (reconcile or self.root_files_match(pending))
                and (pending.get('home_backend') != 'c1-native-gate' or
                     device.get('backend') == 'c1-native-gate'
                     and device.get('effective', {}).get('token') == pending.get('home_token'))):
            reconciliation = 'root-activation-verified'
            if reconcile:
                completion = (reconciliation if pending.get('launch_requested') is True
                              else reconciliation + '; screen launch unconfirmed, press Home to open it')
                reconciled = self._finish_status_transition(completion)
        can_resume = self.can_resume_root_setup(pending, device, permissions=permissions)
        if reconcile and self.recover_unstarted_root_updater(pending, device):
            reconciled = 'updater-not-started; recovery verified; reinstallation available'
        elif (reconcile and pending and pending['action'] == 'install' and not pending.get('requires_updater')
              and pending.get('home_backend') != 'c1-native-gate'
              and device.get('recovery', {}).get('integrity_verified') is True
              and self.root_files_match(pending)):
            reconciled = self._finish_status_transition('root-installation-verified')
        return reconciliation, reconciled, can_resume

    def _root_absence_completion(self, stage, pending, reconcile):
        if stage == 'uninstalled-state-retained':
            self.verify_absent(package.ROOT_APP)
            if reconcile and pending and pending['action'] == 'uninstall' and not pending.get('full_project'):
                return 'root-removal-verified; TV evidence retained'
        elif (reconcile and stage == 'absent' and pending and pending['action'] == 'install'
              and (pending.get('home_backend') != 'c1-native-gate' or pending.get('stage') == 'upload')):
            self.verify_absent(package.ROOT_APP)
            return 'no-root-installation-submitted'
        return None

    @staticmethod
    def root_setup_inactive(device):
        try:
            effective = device.get('effective', {})
            if device.get('backend') == 'c1-native-gate':
                from .root_gate import stock_proof
                return (device.get('recovery', {}).get('integrity_verified') is True
                        and stock_proof(device)
                        and effective.get('backend') == 'c1-native-gate' and effective.get('profiles') is None
                        and effective.get('stock_verified') is True and effective.get('mounted') is False
                        and effective.get('healthy') is False and effective.get('guardian_pid') == 0
                        and (device.get('intent') or {}).get('enabled') is False)
            profiles = effective.get('profiles', {})
            never_activated = (device.get('journal_exists') is False
                               and 'guardian_active' not in device
                               and 'intent' in device and device['intent'] is None)
            disabled = (device.get('guardian_active') is False
                        and isinstance(device.get('intent'), dict)
                        and device['intent'].get('enabled') is False)
            if (device.get('recovery', {}).get('integrity_verified') is not True
                    or not (never_activated or disabled)
                    or effective.get('sam_home') != 'com.webos.app.home'
                    or profiles.get('defaultApps', {}).get('categories', {}).get('home') != 'com.webos.app.home'
                    or profiles.get('idleApp', {}).get('appId') != 'com.webos.app.home'):
                return False
            return True
        except (AttributeError, TypeError):
            return False

    @staticmethod
    def root_external_home_owned(device):
        """Diagnostic only (#997): Home Chooser owns Home on C1 and Clean Your TV routes nothing.

        The runtime reports this with the Home Chooser record, its verified gate
        and none of Clean Your TV's own mount, filter, guardian or enabled intent.
        It is not stock proof: anything that needs LG Home still requires
        root_setup_inactive().
        """
        try:
            from .root_gate import native_proof
            effective = device.get('effective', {})
            intent = device.get('intent') or {}
            return (device.get('backend') == 'c1-native-gate'
                    and device.get('external_home') == 'home-chooser'
                    and device.get('external_home_active') is True
                    and device.get('recovery', {}).get('integrity_verified') is True
                    and native_proof(device) is not None
                    and effective.get('backend') == 'c1-native-gate' and effective.get('profiles') is None
                    and effective.get('stock_verified') is False and effective.get('mounted') is False
                    and effective.get('healthy') is False and effective.get('guardian_pid') == 0
                    and effective.get('filter_installed', False) is False
                    and effective.get('routing_active', False) is False
                    and intent.get('enabled') is False and intent.get('phase') == 'disabled')
        except (AttributeError, TypeError):
            return False

    def can_resume_root_setup(self, pending, device, *, permissions=None):
        if pending and pending.get('activation_restore_pending') is True:
            if self.profile['edition'] == 'root' and pending.get('action') == 'activate-root':
                self.tv_info['root_setup_recovery'] = {'reason': 'restoration-pending',
                    'checks': dict.fromkeys(diagnostics.context.ROOT_SETUP_CHECKS, 'not-run')}
            return False
        if (self.profile['edition'] == 'root' and pending
                and pending.get('action') == 'activate-root'
                and pending.get('home_backend') != 'c1-native-gate'):
            return self.can_resume_root_activation(pending, device, permissions=permissions)
        if (self.profile['edition'] == 'root' and pending
                and pending.get('home_backend') == 'c1-native-gate'):
            return (pending.get('action') == 'install' and pending.get('stage') in ('setup', 'verify')
                    and device.get('backend') == 'c1-native-gate'
                    and self.root_setup_inactive(device) and self.root_files_match(pending))
        if (self.profile['edition'] != 'root' or not pending
                or pending.get('action') != 'setup-root-updater'
                or pending.get('stage') != 'verify' or pending.get('requires_updater') is not True
                or not isinstance(pending.get('baseline_sha'), str)
                or len(pending['baseline_sha']) != 64
                or any(c not in '0123456789abcdef' for c in pending['baseline_sha'])
                or not self.root_setup_inactive(device)):
            return False
        try:
            if not self.root_files_match(pending):
                return False
            self.verify_root_updater(pending['baseline_sha'])
            return True
        except (RuntimeError, ValueError, TypeError, KeyError):
            return False

    def can_resume_root_activation(self, pending, device, *, permissions=None):
        # Advice only: retain original short-circuit order and all admission predicates.
        detail = {'reason': 'not-run',
                  'checks': dict.fromkeys(diagnostics.context.ROOT_SETUP_CHECKS, 'not-run')}
        self.tv_info['root_setup_recovery'] = detail
        def check(name, verified):
            self._root_setup_check(name, 'verified' if verified else 'unverified')
            return verified
        if not check('receipt', not (pending.get('stage') not in ('stop-helper', 'enable', 'launch')
                or pending.get('requires_updater') is not True or pending.get('updates_ready') is not True
                or not isinstance(pending.get('baseline_sha'), str)
                or re.fullmatch('[a-f0-9]{64}', pending['baseline_sha']) is None)):
            return False
        if not check('stock-home', self.root_setup_inactive(device)):
            return False
        if not check('restored-journal', not (not isinstance(device.get('journal'), dict)
                or device['journal'].get('state') != 'restored'
                or (device.get('intent') or {}).get('phase') != 'disabled')):
            return False
        current = 'files'
        try:
            self._root_setup_check(current, 'pending')
            if not check(current, self.root_files_match(pending)): return False
            current = 'product'
            if pending.get('product_operation'):
                self._root_setup_check(current, 'pending')
                event = self.product_action('status', pending['product_operation'], verify_current=True)
                proof = event.get('result', {})
                if not check(current, not (event.get('state') != 'complete' or event.get('current') is not True
                        or proof.get('verified') is not True or proof.get('home_changed') is not False
                        or proof.get('baseline_sha') != pending['baseline_sha'])):
                    return False
            else:
                self._root_setup_check(current, 'not-required')
            current = 'updater'
            self._root_setup_check(current, 'pending')
            self.verify_root_updater(pending['baseline_sha'])
            # Successful return covers every verifier substep.
            for name in ('updater', 'rollback-baseline', 'updater-transaction'):
                self._root_setup_check(name, 'verified')
            current = 'binding'
            self._root_setup_check(current, 'pending')
            from .root_activation_recovery import BLOCKED, HOME_OFF_ONLY, PROBE, STEPS
            detail['binding_step'] = 'unavailable'
            reply = self.remote.run(self._python_command([self._python(), '-c', PROBE])).strip()
            if reply == HOME_OFF_ONLY and pending['stage'] == 'enable' and pending.get('product_operation'):
                check(current, True)
                detail.update(reason='home-off-only', binding_step='retired-unpublished')
                if permissions is not None:
                    permissions['can_finish_home_off'] = True
                return False
            if not check(current, reply == 'CYTV_ACTIVATION_RECOVERABLE'):
                if reply.startswith(BLOCKED) and reply[len(BLOCKED):] in STEPS:
                    detail['binding_step'] = reply[len(BLOCKED):]
                return False
            detail.pop('binding_step')
            detail['reason'] = 'verified'
            return True
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError):
            if detail['reason'] == 'pending':
                # No classified reply: later remote substeps remain pending, not assumed absent.
                pending_checks = [name for name, state in detail['checks'].items() if state == 'pending']
                self._root_setup_check(pending_checks[0] if pending_checks else current, 'unverified')
            return False

    def finish_root_setup_disabled(self, expected_pending=None, *, failed_token=None):
        """Archive verified setup without activating Home or resubmitting packages."""
        previous=self.store.pending(self.profile)
        if expected_pending is not None and previous != expected_pending:
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        product=bool(previous and previous.get('action')=='install' and previous.get('product_operation'))
        result=self.inspect_root_product(previous) if product else self.observe_recovery()
        from .root_passive import direct_native
        from .root_activation import failed_home_token
        failed = (failed_token is not None and failed_home_token(previous, result) == failed_token
                  and result.get('native_home_off_verified') is True)
        native = direct_native(previous) and result.get('native_home_off_verified') is True
        if (self.profile['edition'] != 'root' or not previous
                or self.store.pending(self.profile) != previous
                or (failed_token is not None and not failed)
                or (previous.get('action') != 'activate-root' and not product and not native)
                or (previous.get('home_backend') == 'c1-native-gate' and not (native or failed))
                or (not failed and result.get('can_resume_root_setup') is not True
                    and result.get('can_finish_home_off') is not True)):
            raise UserError('Root setup could not be verified for continuation. Recovery data was kept.')
        from .state import private_write
        if previous.get('action') == 'install' and previous.get('staging_digests'):
            root_staging.retire_completed(self, previous)
        receipt=self.store.recovery(self.profile,'finish-root-setup-disabled')
        record = {'action': 'finish-root-setup-disabled', 'stage': 'verified',
                  'home_changed': False, 'previous': previous}
        if failed:
            record['original_stop'] = 'home_failed'
        elif native:
            record['native_request_verified'] = True
        else:
            record['baseline_sha'] = result['device']['product']['result']['baseline_sha'] if product else previous['baseline_sha']
        private_write(receipt, json.dumps(record).encode())
        if native:
            from .root_gate import record_native_installation
            record_native_installation(self)
        self.store.finish(self.profile)
        self.outcome.packages_verified()
        ready = not (native or failed) and may_check_updates(self.profile.get('root_variant'), 'system-profile')
        return {'home_changed': False, 'updates_ready': ready, 'home_control': 'disabled'}

    def retained_activation_token(self, pending, observation, *, routing_restore=False):
        from .root_activation import retained_filter_token, retained_retry_receipt, retained_retry_token
        if (self.profile['edition'] != 'root' or not retained_retry_receipt(pending)
                or observation.get('deployment_stage') != 'installed-recovery-only'):
            return None
        device = observation.get('device', {}).get('result', {})
        token = (retained_filter_token(device) if routing_restore else
                 retained_retry_token(device) if self.root_setup_inactive(device) else None)
        if token and self.root_files_match(pending) and self.store.pending(self.profile) == pending:
            return token
        return None

    def restore_retained_activation_routing(self, pending, token):
        from .errors import connection_interrupted, root_restore_failure_details
        from .root_install_recovery import restore_activation

        key = 'root_activation_restore_failure'
        self.tv_info.pop(key, None)
        step = 'initial-status'
        try:
            if not token or self.retained_activation_token(pending, self.observe_recovery(), routing_restore=True) != token:
                raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.',
                                reason_code='pending-operation')
            step = 'restore'
            restore_activation(self, token, routing_only=True)
            step = 'final-status'
            if self.retained_activation_token(pending, self.observe_recovery()) == token:
                return True
            self.tv_info[key] = {'step': step, 'reason': 'stock-home-unverified'}
            return False
        except Exception as error:
            detail = {'step': step, 'reason': 'observation-failed'}
            if isinstance(error, TVCommandError):
                detail.update(reason=error.diagnostic_reason, exit_status=error.exit_status)
            elif connection_interrupted(error):
                detail['reason'] = 'connection-interrupted'
            elif isinstance(error, (json.JSONDecodeError, UnicodeError)):
                detail['reason'] = 'invalid-response'
            elif isinstance(error, UserError):
                detail['reason'] = 'operation-unconfirmed'
            detail.update(root_restore_failure_details(getattr(error, 'root_restore_failure', None)))
            self.tv_info[key] = detail
            raise

    def resume_retained_activation(self, expected_pending, token):
        from .root_activation import activate, retained_retry_receipt
        from .state import private_write
        if (not token or self.store.pending(self.profile) != expected_pending
                or not retained_retry_receipt(expected_pending)
                or self.retained_activation_token(expected_pending, self.observe_recovery()) != token):
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.',
                            reason_code='pending-operation')
        receipt = self.store.recovery(self.profile, 'resume-root-activation')
        private_write(receipt, json.dumps({'action': 'resume-root-activation', 'previous': expected_pending}).encode())
        self.outcome.begin()
        self.outcome.packages_verified()
        return activate(self, retry_token=token)

    def resume_root_setup(self, expected_pending=None):
        # Revalidate after the user's confirmation; never resubmit package setup.
        previous = self.store.pending(self.profile)
        if expected_pending is not None and previous != expected_pending:
            raise UserError('Recovery evidence changed. Check recovery again; recovery data was kept.', reason_code='pending-operation')
        self.outcome.begin()
        observation=(self.inspect_root_product(previous) if previous and previous.get('action')=='install'
                     and previous.get('product_operation') else self.observe_recovery())
        if (observation.get('can_resume_root_setup') is not True
                or self.store.pending(self.profile) != previous):
            raise UserError('Root setup could not be verified for continuation. Recovery data was kept.')
        if previous.get('action')=='install' and previous.get('product_operation'):
            self._save_product_baseline(previous,observation)
            previous = self.store.pending(self.profile)
        if previous.get('action') == 'install' and previous.get('staging_digests'):
            root_staging.retire_completed(self, previous)
        self.outcome.packages_verified()
        if (previous or {}).get('home_manager') is not None:
            # Home Chooser mode never resumes into Change Home activation.
            if previous.get('action') != 'install':
                raise UserError('Root setup could not be verified for continuation. Recovery data was kept.')
            backend = previous.get('home_backend')
            ready = may_check_updates(self.profile.get('root_variant'), backend or 'system-profile',
                                      previous.get('home_backend_schema'))
            return dict(self.record_home_manager(), updates_ready=ready,
                        **({'backend': backend} if backend else {}))
        if (previous or {}).get('home_backend') == 'c1-native-gate':
            self.store.checkpoint(self.profile, action='activate-root', stage='stop-helper', updates_ready=False)
            launched = self.activate_root()
            return {'installed':package.ROOT_APP,'home_changed':True,'launch_requested':launched,
                    'updates_ready':False,'backend':'c1-native-gate'}
        if previous and previous.get('action') == 'activate-root':
            self.activate_root(resume_from=previous)
        else:
            self.store.checkpoint(self.profile, action='activate-root', stage='stop-helper', updates_ready=True)
            self.activate_root()
        return {'installed': package.ROOT_APP, 'home_changed': True, 'launch_requested': True,
                'updates_ready': may_check_updates(self.profile.get('root_variant'), 'system-profile')}

    def recover_unstarted_root_updater(self, pending, device):
        """Resolve only a proven pre-bootstrap failure; never change TV state."""
        if (self.profile['edition'] != 'root' or not pending
                or pending.get('action') != 'setup-root-updater' or pending.get('stage') != 'setup'
                or pending.get('requires_updater') is not True):
            return False
        try:
            if not self.root_setup_inactive(device):
                return False
            # A disconnected SSH session may leave bootstrap validating its bundle.
            # Check this before paths: bootstrap creates state before any mutation.
            script = """from pathlib import Path
import os
for proc in Path('/proc').iterdir():
    if not proc.name.isdigit() or int(proc.name) == os.getpid(): continue
    try: args = (proc/'cmdline').read_bytes().split(b'\\0')
    except FileNotFoundError: continue
    if any(arg.rsplit(b'/',1)[-1] == b'setup-updater.py' for arg in args):
        raise RuntimeError('Updater bootstrap is still running')
print('CYTV_BOOTSTRAP_IDLE')
"""
            if self.remote.run(self._python_command([self._python(), '-c', script])).strip() != 'CYTV_BOOTSTRAP_IDLE':
                return False
            condition = ' || '.join('[ -e ' + shlex.quote(p) + ' ] || [ -L ' + shlex.quote(p) + ' ]' for p in root_updater_paths())
            if self.remote.run('if ' + condition + '; then printf CYTV_EXISTING_UPDATER; else printf CYTV_UPDATER_ABSENT; fi').strip() != 'CYTV_UPDATER_ABSENT':
                return False
            idle = self.remote.luna('com.webos.appInstallService/status', {'subscribe': True})
            if idle.get('returnValue') is not True or idle.get('status', {}).get('apps') != []:
                return False
            if not self.root_files_match(pending):
                return False
        except (RuntimeError, ValueError, TypeError, KeyError, AttributeError):
            return False
        # Archive the incomplete operation before unlocking an explicit reinstall.
        from .state import private_write
        receipt = self.store.recovery(self.profile, 'updater-not-started')
        private_write(receipt, json.dumps({'action': 'updater-not-started', 'stage': 'verified', 'previous': pending}).encode())
        self.store.finish(self.profile)
        return True

    def prepare_root_reinstall(self):
        if self.profile['edition'] != 'root':
            raise UserError('Reinstallation requires Root access.')
        if self.profile.get('root_variant') == LEGACY_VARIANT:
            from .root_runtime import require_beta_request_identity
            require_beta_request_identity(self.remote, embedded=self.tv_info.get('home_backend_schema') == 4
                                          and self.tv_info.get('home_backend') == 'c1-native-gate'
                                          and self.manifest.get('runtime_variant') == LEGACY_VARIANT)
        self.progress('Restoring LG Home and removing the previous Clean Your TV installation…')
        if self.root_reinstall_payload:
            pending = self.store.request_clean_removal(self.profile, root_reinstall_payload=self.root_reinstall_payload,
                                                       root_reinstall_home=self.root_reinstall_home)
            result = self.continue_clean_removal(pending)
            require_root_reinstall_cleanup(result)
        else:
            result = self.uninstall_project()
        if (result.get('removed') is not True or result.get('verified_clean') is not True
                or result.get('restart_required') is True or self.store.pending(self.profile)):
            raise UserError('Removal is not finished. Continue removal in this installer before installing again.',
                            reason_code='pending-operation')
        # Full cleanup retires staged support and may remove private Python.
        # Fresh preflight must select/stage them again, never execute cached paths.
        for name in ('_coordinator_code', '_recovery_code', '_selected_python'):
            self.__dict__.pop(name, None)
        self.progress('Previous installation removed. Installing the packages and runtime in this installer…')

    def root_archive(self, action, destination=None, identity=None):
        from .root_archive import SCRIPT
        args = [self._python(), '-c', SCRIPT, action]
        if destination is not None:
            args += [destination, json.dumps(identity)]
        reply = json.loads(self.remote.run(self._python_command(args)))
        if not isinstance(reply, dict):
            raise UserError('Recovery archive could not be verified. Keep recovery state and run cytv status.')
        return reply

    def app_paths_absent(self, app):
        from . import package_identity as ids
        service = app + ('.renewal' if app in (HOME, ids.HOME, 'io.github.razdva122.cytvhome') else '.service')
        paths = [BASE + '/applications/' + app, BASE + '/services/' + service, BASE + '/packages/' + app]
        condition = ' || '.join('[ -e ' + shlex.quote(p) + ' ] || [ -L ' + shlex.quote(p) + ' ]' for p in paths)
        reply = self.remote.run('if ' + condition + '; then printf CYTV_REMAINS; else printf CYTV_ABSENT; fi')
        return reply.strip() == 'CYTV_ABSENT'

    def verify_absent(self, app):
        if not self.app_paths_absent(app):
            raise UserError('Application, service or package files remain on the TV. Keep recovery evidence; removal is not complete.')

    def _last_input_targets(self):
        """Classify both sources from one public EIM snapshot before CLI or report output."""
        try:
            reply = self.remote.luna('com.webos.service.eim/getLastInput', {}, timeout=3)
        except (OSError, RuntimeError, ValueError):
            reply = None
        if not isinstance(reply, dict) or reply.get('returnValue') is not True:
            reply = {}

        def target(value):
            if not isinstance(value, str) or not re.fullmatch(r'[a-zA-Z0-9_.-]{1,128}', value):
                return 'unknown'
            return {HOME: 'cytv-home', 'com.webos.app.home': 'lg-home'}.get(value, 'other')

        source = reply.get('lastSourceId')
        kind = 'unknown'
        if isinstance(source, str) and re.fullmatch(r'[A-Z0-9_]{1,64}', source):
            kind = 'mvpd' if 'MVPD' in source else 'other'
        return {'eim_last_input_type': kind,
                'eim_last_input': target(reply.get('lastSourceAppId')),
                'eim_physical_last_input': target(reply.get('physicalLastSourceAppId'))}

    def read_eim(self, *, timeout=30):
        from .no_root_cleanup import home_input_state
        try:
            reply = self.remote.luna('com.webos.service.eim/getAllInputStatus', {}, timeout=timeout)
        except (OSError, RuntimeError, ValueError):
            return 'unknown'
        return home_input_state(reply)

    def _delete_home_input(self, live_eim, observed_path):
        from .no_root_cleanup import home_input_cleared
        from .state import private_write
        if live_eim is True:
            private_write(observed_path, b'true')
        try:
            reply = self.remote.luna('com.webos.service.eim/deleteDevice', {'appId': HOME})
        except (OSError, RuntimeError, ValueError):
            reply = None
        remaining = self.read_eim(timeout=5)
        if remaining is True and live_eim is not True:
            private_write(observed_path, b'true')
        return home_input_cleared(remaining, observed=live_eim is True,
                                  acknowledged=isinstance(reply, dict) and reply.get('returnValue') is True)

    def save_eim(self, value):
        from .state import private_write
        if self.store.pending(self.profile):
            self.store.checkpoint(self.profile, eim_registered=value)
        private_write(self.store.device_dir(self.profile) / 'installation.json', json.dumps({'eim_registered': value}).encode())

    def root_files_match(self, pending):
        if not pending.get('release_sha') or not pending.get('bundle_sha'):
            return False
        script = '''import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,'/var/lib/clean-your-tv-root')
import deploy
state=Path('/var/lib/clean-your-tv-root')
for name,digest in [('release.json',sys.argv[1]),('bundle.json',sys.argv[2])]:
    if hashlib.sha256(deploy.checked_file(state,name)).hexdigest()!=digest: raise ValueError('Different release')
release=json.loads(deploy.checked_file(state,'release.json'))
files=dict(release['files'])
if sys.argv[3]=='migrate':
    private=json.loads(deploy.checked_file(state,'personalization.json'))
    for name,digest in private['files'].items():
        files['usr/palm/applications/com.cleanyourtv.root.preview/'+name]=digest
for name,digest in files.items():
    if hashlib.sha256(deploy.checked_file(deploy.INSTALLED,name)).hexdigest()!=digest: raise ValueError('Changed payload')
print('CYTV_ROOT_FILES_OK')
'''
        try:
            args = [self._python(), '-c', script, pending['release_sha'], pending['bundle_sha'], 'migrate' if pending.get('migrate') else 'fresh']
            return self.remote.run(self._python_command(args)).strip() == 'CYTV_ROOT_FILES_OK'
        except RuntimeError:
            return False

    def check_unowned_root_home_restore(self):
        from .root_capabilities import (
            ForeignHomeHandoffRequired, clear_home_observations, native_home_script_error,
            probe_native_home,
        )
        from .root_restore_footprint import ROOT_RESTORE_FOOTPRINT, local_recovery_retained

        clear_home_observations(self.tv_info)
        if self.store.pending(self.profile) or local_recovery_retained(self.store.device_dir(self.profile)):
            return
        footprint = self.remote.run(ROOT_RESTORE_FOOTPRINT, timeout=5)
        if footprint != 'CYTV_ROOT_FOOTPRINT_ABSENT':
            return
        # The header probe uses a dedicated exit status when Home is unavailable.
        failure = probe_native_home(self.remote, self.tv_info, strict=True, allow_unavailable=True)
        if failure == 'native-home-script':
            error = native_home_script_error(self.tv_info)
            if isinstance(error, ForeignHomeHandoffRequired):
                raise error

    def restore(self):
        from .state import private_write
        if self.profile['edition'] == 'root':
            self.check_unowned_root_home_restore()
        receipt = self.store.recovery(self.profile, 'restore')
        result = self.restore_device()
        private_write(receipt, b'{"action":"restore","stage":"complete"}')
        pending = self.store.pending(self.profile)
        if pending and pending['action'] in ('trial', 'activate-root'):
            self.store.finish(self.profile)
        return result

    def restore_device(self):
        if self.profile['edition'] == 'root':
            # Qualify the interpreter before inspection can import any cache.
            self._python(ROOT_STATE, repair_cache=True)
            try:
                installation=self.root_installation()
                if installation.get('clean_removal_verified') is True and installation.get('can_install') is True:
                    return {'restored':True,'already_removed':True}
            except UserError as error:
                if error.reason_code in ('restart-required','project-apps-remain'):raise
            except (OSError,ValueError,RuntimeError):
                pass
            return self.root_action('restore')
        home_installed = self.stop_helper()
        receipt = self.store.device_dir(self.profile) / 'installation.json'
        installation = json.loads(receipt.read_text()) if receipt.exists() else {}
        pending = self.store.pending(self.profile) or {}
        eim = pending.get('eim_registered', installation.get('eim_registered', 'unknown'))
        # A previous Restore saw this shortcut but never verified its absence.
        # This marker can require readback, never authorize a blind delete.
        from .no_root_cleanup import RESTORE_INPUT_OBSERVED, restore_stock_home
        observed_path = receipt.with_name(RESTORE_INPUT_OBSERVED)
        observed = observed_path.exists()
        live_eim = self.read_eim(timeout=5)
        if live_eim == 'unknown' and (observed or eim is False):
            live_eim = self.read_eim(timeout=5)
        input_restored = True
        if live_eim == 'unknown' and observed:
            input_restored = False
        elif observed or live_eim is True or eim is not False:
            input_restored = live_eim is False or self._delete_home_input(live_eim, observed_path)
            if input_restored:
                self.save_eim(False)
                if observed or live_eim is True:
                    observed_path.unlink(missing_ok=True)
        stock_evidence = restore_stock_home(self, confirm_pairing=self.confirm_restore_pairing)
        # A removed shortcut does not prove that webOS forgot the missing app.
        sources = self._last_input_targets() if home_installed is False else {}
        if sources:
            self.tv_info['status'] = sources
            if 'cytv-home' in sources.values():
                from .errors import STALE_HOME_SOURCE
                raise UserError(STALE_HOME_SOURCE, reason_code='stale-home-source')
        if not input_restored:
            raise UserError('LG Home launch was requested, but input restoration removal is unconfirmed. Keep recovery state and run cytv doctor before uninstalling.')
        getattr(self, 'tv_info', {})['removal_evidence'] = {**stock_evidence, 'cleanup':'pending'}
        return {'restored': True, 'pending': self.store.pending(self.profile), **sources}

    def system_updater_cleanup(self, action, archive=None):
        from .system_updater_remove import COMMAND, SCRIPT
        args = [self._python(), '-c', COMMAND, action]
        if archive is not None:
            args.append(archive)
        reply = json.loads(self.remote.run(self._python_command(args), data=SCRIPT.encode(), timeout=60))
        if not isinstance(reply, dict):
            raise UserError('Updater permissions removal could not be verified.')
        return reply

    def cleanup_legacy_permissions(self):
        from .legacy_permissions_remove import SCRIPT
        if self.remote.run(self._python_command([self._python(), '-c', SCRIPT]), timeout=30).strip() != 'CYTV_LEGACY_PERMISSIONS_REMOVED':
            raise UserError('Updater permissions removal could not be verified.')

    def verify_project_startup_removed(self):
        script = """import os
from pathlib import Path
apps=('com.cleanyourtv.root.preview','com.cleanyourtv.root.updater','com.cleanyourtv.updater','com.gathin.tvhome','com.local.nativehome','com.cleanyourtv.system.updater')
paths=['/var/lib/webosbrew/init.d/50-clean-your-tv-root','/var/lib/webosbrew/init.d/51-clean-your-tv-root-updater',
       '/var/lib/webosbrew/init.d/52-clean-your-tv-system-updater',
       '/var/luna-service2/manifests.d/com.cleanyourtv.root.preview.recovery.json',
       '/var/webos-profile/override/clean-your-tv-root.json']
if any(os.path.lexists(p) for p in paths): raise ValueError('Project startup or routing remains')
for folder in ('services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d'):
    for p in (Path('/var/luna-service2-dev')/folder).iterdir():
        if any(p.name.startswith(app+'.') for app in apps): raise ValueError('Project bus registration remains')
print('CYTV_PROJECT_REMOVED')
"""
        if self.remote.run(self._python_command([self._python(), '-c', script])).strip() != 'CYTV_PROJECT_REMOVED':
            raise UserError('Project startup or service registrations remain. Removal is not complete.')

    def verify_project_removed(self):
        self.verify_project_startup_removed()
        settings = self.remote.luna('com.webos.settingsservice/getSystemSettings', {'category': 'general', 'keys': ['defaultApps']})
        reply = self.remote.luna('com.webos.service.systemprofile/getProfiles', {'names': ['defaultApps', 'idleApp'], 'subscribe': False})
        try:
            profiles = reply['profiles']
            routes = (settings['settings']['defaultApps']['home'], profiles['defaultApps']['categories']['home'], profiles['idleApp']['appId'])
            if settings.get('returnValue') is not True or reply.get('returnValue') is not True or any(route != 'com.webos.app.home' for route in routes):
                raise ValueError('LG Home routing differs')
        except (KeyError, TypeError, ValueError):
            raise UserError('LG Home routing could not be verified. Keep recovery data.') from None

    def uninstall_project(self):
        from .lightweight import possible_hd_install, removal_scope
        original = self.store.pending(self.profile)
        if possible_hd_install(original or {}):
            slots = removal_scope(self, original)
            pending = self.store.request_clean_removal(self.profile, hd_slots=slots)
        else:
            pending = self.store.request_clean_removal(self.profile)
        return self.continue_clean_removal(pending)

    def _reconnect_for_reinstall(self, pending, reinstall):
        """Wait for the original TV and its package service without submitting work."""
        def check_binding():
            saved, _ = self.store.connection_profile(self.profile, expected_pin=reinstall.pin, create=False)
            if (saved != self.profile or self.store.pending(self.profile) != pending
                    or self.store.root_reinstall(self.profile) != reinstall):
                raise UserError('Removal evidence changed. Recovery data was kept.', reason_code='pending-operation')

        deadline = time.monotonic() + 120
        connected = False
        delay = 2
        while True:
            check_binding()
            try:
                if not connected:
                    self.remote = self.reconnect()
                    check_binding()
                    connected = True
                    self.progress('Checking the previous removal on the TV…')
                require_removal_idle(self.remote, self.profile, pending, report_busy=True)
            except Exception as error:
                if removal_connection_lost(error, reinstall=True):
                    connected = False
                elif getattr(error, 'reason_code', None) != 'original-writer-active':
                    raise
                if time.monotonic() + delay >= deadline:
                    raise
                sleep(delay)
                delay = min(10, 2 * delay)
            else:
                check_binding()
                return

    def continue_clean_removal(self, expected_pending):
        from .failure_help import CONNECTION_FAILURES, removal_failure, transient_connection_failure
        from .recovery_state import REMOVAL_FAILURE_PHASES, REMOVAL_REASONS
        # Root's verified full-project absence also completes blocked No-root
        # goals for this host. Never use an old receipt or cross-host proof.
        related = []
        if self.profile['edition'] == 'root':
            for profile in self.store.profiles():
                pending = self.store.pending(profile)
                if (profile['host'] == self.profile['host'] and profile['edition'] == 'no-root' and pending
                        and pending.get('recovery_protocol') == 'clean-removal-v1'
                        and pending.get('removal_reason') == 'root-access-required'):
                    related.append((profile, pending))
        reconnect = getattr(self, 'reconnect', None)
        reinstall = (self.store.root_reinstall(self.profile)
                     if self.profile['edition'] == 'root' and (expected_pending or {}).get('root_reinstall_payload') else None)
        resume_removal = False
        lost = False
        for attempt in range(3):
            getattr(self, 'tv_info', {}).pop('removal_evidence', None)
            reconnecting = lost and reinstall is not None
            try:
                if reconnecting:
                    self._reconnect_for_reinstall(expected_pending, reinstall)
                    reconnecting = False
                elif lost:
                    self.remote = reconnect()
                result = self._continue_clean_removal(expected_pending, resume_removal=resume_removal)
                if result.get('removed') is True and result.get('verified_clean') is True and result.get('restart_required') is not True:
                    for profile, pending in related:
                        if self.store.pending(profile) == pending:
                            self.store.checkpoint(profile, stage='verified-clean', removal_reason='removal-verified',
                                result={'removed':True, 'verified_clean':True},
                                root_removal_operation=expected_pending['removal_operation'])
                            self.store.finish_clean_removal(profile)
                    self.store.reconcile_removed_profiles(self.profile)
                return result
            except Exception as error:
                lost = removal_connection_lost(error, reinstall=reinstall is not None)
                # Keep the existing reconnect behavior independent of the saved diagnosis.
                reason = getattr(error, 'reason_code', None)
                pending = self.store.pending(self.profile)
                if reinstall and (not pending or self.store.root_reinstall(self.profile) != reinstall
                                  or pending.get('product_operation') != expected_pending.get('product_operation')):
                    raise UserError('Removal evidence changed. Recovery data was kept.', reason_code='pending-operation') from None
                if reconnecting and pending != expected_pending:
                    raise
                if pending:
                    failure = removal_failure(error, 'uninstall', self.profile, pending)
                    checkpoint = {}
                    if transient_connection_failure(failure):
                        checkpoint['removal_reason'] = 'connection-interrupted'
                    elif lost or failure['code'] in CONNECTION_FAILURES:
                        checkpoint['removal_reason'] = 'connection-unverified'
                    elif reason in REMOVAL_REASONS and (self.profile['edition'] == 'no-root' or reason in
                            ('root-access-required', 'root-worker-busy', 'removal-failed')):
                        checkpoint['removal_reason'] = reason
                    phase_reason = failure['code'] if failure['code'] in REMOVAL_FAILURE_PHASES.values() and not lost else None
                    if phase_reason or pending.get('removal_failure_phase'):
                        checkpoint['removal_failure_phase'] = phase_reason
                    if checkpoint:
                        self.store.checkpoint(self.profile, **checkpoint)
                if reconnecting or not reconnect or attempt == 2 or not (lost or reason == 'root-worker-busy'):
                    if self.profile['edition']=='root' and not lost and not reconnecting:
                        self.collect_root_diagnostics()
                    raise
                try:
                    diagnostics.create_report(self.store, 'uninstall', self.profile, 'uninstall', error,
                                              getattr(self, 'tv_info', {}))
                except (OSError, ValueError, TypeError):
                    pass
                expected_pending = self.store.pending(self.profile)
                if lost and reinstall and 'removal_target_operation' in expected_pending:
                    resume_removal = True
                self.progress('Connecting to the TV…' if lost else 'Another Clean Your TV operation is still running. Wait for it to finish, then choose Try again.')
                sleep(attempt + 1)

    def _continue_clean_removal(self, expected_pending, *, resume_removal=False):
        """Explicit adapter dispatch; advisory summaries are never credentials."""
        pending=self.store.pending(self.profile)
        # A retired installer's removal receipt must never become an ordinary uninstall.
        if (pending != expected_pending or not pending or pending.get('recovery_protocol') != 'clean-removal-v1'
                or 'gen2_original_lease' in pending):
            raise UserError('Removal evidence changed. Recovery data was kept.',reason_code='pending-operation')
        if self.profile['edition']=='no-root':
            from .root_no_root_handoff import cleanup_target, cleanup_stamp
            if 'root_cleanup_lease' not in pending:
                from .no_root_cleanup import continue_removal
                try:return continue_removal(self,pending)
                except UserError as error:
                    if error.reason_code!='root-access-required' or self.profile.get('connection')!='root-ssh':raise
                    try:stamp=cleanup_target(self)
                    except (OSError,ValueError,RuntimeError):raise error from None
                    self.store.checkpoint(self.profile,root_cleanup_lease=stamp['lease'],
                        root_cleanup_operation=stamp['operation'],root_cleanup_node=stamp['node'])
                    pending=self.store.pending(self.profile)
            cleanup_stamp(dict(lease=pending['root_cleanup_lease'],operation=pending.get('root_cleanup_operation'),
                               node=pending.get('root_cleanup_node')))
        return self._continue_root_clean_removal(pending, resume_removal=resume_removal)

    def _continue_root_clean_removal(self, pending, *, resume_removal=False):
        tv_info = getattr(self, 'tv_info', {})
        tv_info.pop('removal_evidence', None)
        if self.manifest.get('runtime_variant') != LEGACY_VARIANT:
            if self.profile['edition'] == 'root':
                # The current runtime selects cleanup support even for an ordinary Root profile.
                diagnostics.context.collect_node_version(self.remote, tv_info)
                cleanup_node = tv_info.get('node_version')
            else:
                cleanup_node = pending.get('root_cleanup_node')
            if cleanup_node == '0.12.2':
                from .root_runtime import select_payload
                original = self.payload, self.manifest
                self.payload, self.manifest = select_payload(*original)
                try:
                    return self._continue_root_clean_removal(pending, resume_removal=resume_removal)
                finally:
                    self.payload, self.manifest = original
        operation=pending['product_operation']
        self.progress('Removing Clean Your TV; earlier installation results will be kept.')
        from .root_clean_tail import resume as resume_tail
        reply=resume_tail(self,pending)
        recheck_boot=reply is not None and reply.get('recheck_boot') is True
        if reply is None or recheck_boot:
            root_bundle=self.payload/'root'
            previous=pending
            native_pending=False
            while isinstance(previous,dict):
                native_pending=native_pending or previous.get('home_backend')=='c1-native-gate'
                previous=previous.get('previous')
            # A host hint selects current support only. The TV still fences and
            # proves cleanup; absent device journals never clear this pending.
            # The original Beta descriptor is retired before final readback.
            # A retry must keep using the same removal coordinator.
            if self.manifest.get('beta_removal_only') is True or self.native_root_present() or native_pending:
                root_bundle=self.payload/'root-c1'
                if not root_bundle.is_dir():
                    raise UserError('Native C1 recovery could not be verified. Removal has not started.')
            stage=self.upload_product(root_bundle,clean_removal=True)
            retire_stages=list(pending.get('cleanup_stages',[]))
            old=pending
            while isinstance(old,dict):
                for field in ('product_payload', 'support_upload'):
                    retained=old.get(field)
                    if root_staging.product_path(retained) and retained not in retire_stages:
                        retire_stages.append(retained)
                old=old.get('previous')
            self.store.checkpoint(self.profile,product_payload=stage)
            if resume_removal:
                # Never adopt a different TV operation just because SSH came back.
                selected = pending.get('removal_target_operation')
                lease = pending.get('removal_target_lease')
                goal = pending.get('removal_target_intent')
            else:
                target=self.product_action('clean-target',operation,stage)
                selected=target.get('target_operation');lease=target.get('target_lease')
                goal=target.get('target_removal') or pending['removal_operation']
            if recheck_boot and (selected!=pending.get('removal_target_operation',pending['product_operation'])
                    or goal!=pending.get('removal_target_intent',pending['removal_operation'])):
                raise UserError('Removal evidence changed. Recovery data was kept.',reason_code='pending-operation')
            if pending.get('root_cleanup_lease') and (
                    lease!=pending['root_cleanup_lease']
                    or selected!=pending.get('removal_target_operation',pending['product_operation'])
                    or goal!=pending.get('removal_target_intent',pending['removal_operation'])):
                raise UserError('Removal evidence changed. Recovery data was kept.',reason_code='pending-operation')
            if (not isinstance(selected,str) or not re.fullmatch('[a-f0-9]{32}',selected)
                    or not isinstance(goal,str) or not re.fullmatch('[a-f0-9]{32}',goal)
                    or lease is not None and (not isinstance(lease,str) or not re.fullmatch('[a-f0-9]{32}',lease))):
                raise UserError('Removal evidence changed. Recovery data was kept.')
            self.store.checkpoint(self.profile,removal_target_operation=selected,removal_target_lease=lease,removal_target_intent=goal)
            reply=self.product_action('clean-remove',selected,stage,retire_stages=tuple(dict.fromkeys(retire_stages)),
                                      removal_intent=goal,removal_lease=lease or '-',resume_removal=resume_removal)
        evidence = reply.get('removal_evidence')
        if type(evidence) is dict:
            tv_info['removal_evidence'] = evidence
        from .recovery_state import REMOVAL_STAGES, REMOVAL_REASONS
        phase=reply.get('stage')
        if phase in REMOVAL_STAGES:
            self.store.checkpoint(self.profile,stage=phase,removal_reason=reply.get('reason') if reply.get('reason') in REMOVAL_REASONS else 'ownership-conflict')
        if (reply.get('cleanup_error') == 'owned-process-still-used'
                and reply.get('restart_required') is True):
            self.store.checkpoint(self.profile,stage='restart-required',removal_reason='restart-required',
                                  cleanup_restart_triggers=['owned-process-still-used'])
            return {'removed':False,'verified_clean':False,'restart_required':True}
        failure=reply.get('cleanup_error')
        messages={
            'root-worker-busy':'Another Clean Your TV operation is still running. Wait for it to finish, then choose Try again.',
            'root-access-required':ROOT_CLEANUP_ACCESS_REQUIRED,
            'removal-failed':'The TV package result could not be verified. Review recovery options before continuing.',
            'cleanup-check-failed':'Final cleanup could not be verified. Review recovery options before continuing.'}
        def incomplete(code):
            from .recovery_state import root_removal_failure_phase
            from .recovery_ui import REMOVAL_BLOCKERS
            phase_reason = root_removal_failure_phase(reply) if code in ('cleanup-check-failed', 'removal-failed') else None
            message = REMOVAL_BLOCKERS[phase_reason] if phase_reason and code == 'cleanup-check-failed' else messages[code]
            error = UserError(message, reason_code=code)
            # Only this refusal (a retained first failure may describe a different attempt).
            from .errors import cleanup_readback_details, home_conflict_details
            if failure == 'cleanup-readback-unavailable':
                detail = cleanup_readback_details(reply.get('cleanup_readback'))
                if detail:
                    error.cleanup_readback = detail['cleanup_readback']
            if failure == 'route-changed':
                paths = reply.get('home_conflict_paths')
            elif failure == 'cleanup-check-failed':
                last = diagnostics.context.worker_summary(reply.get('last_failure'))
                if 'cleanup_readback' in last:
                    error.cleanup_readback = last['cleanup_readback']
                paths = last.get('home_conflict_paths') or last.get('cleanup_probe', {}).get('home_conflict_paths')
            else:
                paths = None
            if paths:
                error.home_conflict_paths = home_conflict_details(paths).get('home_conflict_paths')
            error.removal_failure_phase = phase_reason
            return error

        if failure in messages:
            self.store.checkpoint(self.profile,removal_reason=failure)
            raise incomplete(failure)
        result=reply.get('result',{})
        if result.get('restart_required') is True:
            from .recovery_state import restart_triggers
            triggers = restart_triggers(result.get('restart_triggers'))
            self.store.checkpoint(self.profile,stage='restart-required',removal_reason='restart-required',
                                  cleanup_boot_id=reply.get('cleanup_boot_id'), cleanup_restart_triggers=triggers)
            return dict(result,removed=False,verified_clean=False,restart_required=True,restart_triggers=triggers)
        if (reply.get('state')!='complete' or phase!='verified-clean'
                or result.get('removed') is not True or result.get('private_cleanup_verified') is not True
                or reply.get('current') is not True):
            raise incomplete('cleanup-check-failed')
        result=dict(result,verified_clean=True)
        self.store.checkpoint(self.profile,stage='verified-clean',removal_reason='removal-verified',result=result)
        self.store.finish_clean_removal(self.profile)
        self._coordinator_code=self._recovery_code=self._selected_python=None
        return dict(result,verified_clean=True)

    def uninstall(self, full_project=False):
        if full_project:
            return self.uninstall_project()
        pending = self.store.pending(self.profile)
        if self.profile['edition']=='no-root' and (not pending or pending.get('recovery_protocol')=='no-root-original-stream-v1'):
            from . import no_root_observer
            if pending and pending.get('action')!='uninstall':
                no_root_observer.refuse()
            if not pending:
                pending=no_root_observer.begin(self,'remove',{}, {}, {}, {})
            return self.continue_no_root(pending)
        if pending:
            # Repeated remove requests are just as uncertain as repeated installs.
            resuming_remove = pending['action'] == 'uninstall' and self.profile['edition'] == 'no-root'
            if pending['action'] != 'install' and not resuming_remove:
                raise UserError('Previous operation is unresolved. Run cytv status and retain recovery evidence before removal.')
            require_removal_idle(self.remote, self.profile, pending)
            if not resuming_remove:
                self.store.checkpoint(self.profile, previous=pending, action='uninstall', stage='pending')
        else:
            self.store.begin(self.profile, 'uninstall')
        if self.profile['edition'] == 'root':
            result = self.root_action('uninstall')
            if result.get('removed') != package.ROOT_APP or result.get('state_retained') != ROOT_STATE:
                raise UserError('Root removal readback was unexpected. Keep recovery state and run cytv status before reinstalling.')
        else:
            self.restore()
            self.store.checkpoint(self.profile, stage='removing')
            apps = {app['id'] for app in self.installed_apps()}
            removals = dict(self.store.pending(self.profile).get('removals', {}))
            for app in (HELPER, HOME):
                previous = removals.get(app)
                if previous == 'submitted' and app in apps:
                    raise UserError('Previous package removal outcome is unknown. It was not resubmitted; run cytv status and retain evidence.')
                if previous in ('done', 'terminal') and app in apps:
                    raise UserError('A removed package is present again. Keep recovery evidence; it was not removed again.')
                if app in apps:
                    removals[app] = 'submitted'
                    self.store.checkpoint(self.profile, removals=removals)
                    self.remote.luna('com.webos.appInstallService/dev/remove', {'id': app, 'subscribe': True}, terminal='removed', timeout=150)
                    removals[app] = 'terminal'
                    self.store.checkpoint(self.profile, removals=removals)
                if removals.get(app) == 'terminal':
                    # Only a terminal removal receipt permits empty package metadata cleanup.
                    directory = BASE + '/packages/' + app
                    self.remote.run('if [ -d ' + directory + ' ] && [ ! -L ' + directory + ' ]; then rmdir ' + directory + ' 2>/dev/null || true; fi')
                self.verify_absent(app)
                removals[app] = 'done'
                self.store.checkpoint(self.profile, removals=removals)
            if any(app['id'] in (HOME, HELPER) for app in self.installed_apps()):
                raise UserError('Removal could not be verified. Keep the operation journal.')
            self.verify_absent(HOME)
            self.verify_absent(HELPER)
            result = {'removed': True}
        self.store.finish(self.profile)
        return result
