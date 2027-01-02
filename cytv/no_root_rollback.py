"""Compensation for an explicitly rejected, observed Developer Mode migration.

Forward requests are Overlay, Home, Helper. A failed slot must still match its
original state. Helper is therefore never reinstalled during compensation.
The observer's two reverse slots have their own exclusive claims and terminals.
"""
import base64
import gzip
import hashlib
import io
import time

from . import no_root_observer as observer, package, package_identity as ids
from .errors import UserError

NOTICE = ('If a package is rejected, the installer will try to restore your original Home and Helper. '
          'Keep the TV powered on.')
RESTORING = 'The TV rejected a package. Restoring your original installation…'
RESTORED = 'The upgrade failed. Your original Home and Helper were restored. Helper remains stopped.'
QUESTION = 'Continue restoring your original Home and Helper?'
BLOCKED = ('Automatic restoration could not be verified. Keep Helper stopped and use Recovery '
           'on this computer. Do not remove the apps.')


def require(ok):
    if not ok:
        raise UserError(BLOCKED, reason_code='pending-operation')


def same_tar(left, right):
    # zlib builds can emit different compressed bytes on different platforms.
    # Require identical complete tar streams including modes, order and padding.
    with gzip.GzipFile(fileobj=io.BytesIO(left)) as actual, gzip.GzipFile(fileobj=io.BytesIO(right)) as expected:
        while chunk := expected.read(65536):
            if actual.read(len(chunk)) != chunk:
                return False
        return not actual.read(1)


def archive(migration):
    """Only submit a canonical public Home. Never execute supplied IPK scripts."""
    home = migration['prior'][ids.HOME]
    raw = base64.b64decode(home['archive'], validate=True)
    files = package.data_files(raw)
    from .single_tile_maintenance import digests
    require(home['files'] == {p:h for p,h in digests(raw).items() if '/state/' not in p})
    # Rebuild with known permissions, no pre/post-install hooks and deterministic
    # paths. Admit only original public packages (including older directory layout).
    parts = package.read_ar(raw)
    require(package.ar(parts)==raw and list(parts)==['debian-binary','control.tar.gz','data.tar.gz']
            and parts['debian-binary']==b'2.0\n')
    for shared in (True, False):
        safe = package.ipk(ids.HOME, home['version'], files, shared_directories=shared)
        if raw == safe:
            return raw
        expected = package.read_ar(safe)
        if all(same_tar(parts[name],expected[name]) for name in ('control.tar.gz','data.tar.gz')):
            return raw
    require(False)


def descriptor(migration):
    return {'version':migration['prior'][ids.HOME]['version'],
            'sha256':hashlib.sha256(base64.b64decode(migration['prior'][ids.HOME]['archive'], validate=True)).hexdigest()}


# Extend only new migration observers. Their original three-slot plan stays
# unchanged, with the old Home digest committed alongside it. The two fixed
# reverse requests reuse the same detached worker, storage and active lock.
REVERSE = r"""
var oldHome=plan.rollback;
if(!oldHome||!/^[a-f0-9]{64}$/.test(oldHome.sha256)||typeof oldHome.version!=='string'||
   plan.action!=='install'||plan.connection!==undefined)fail('invalid-plan');
packages.push('prior-home.ipk');
var requests=plan.slots.concat([
 {app:apps[1],method:'com.webos.appInstallService/dev/install',artifact_sha256:oldHome.sha256,
  request:canonical({id:apps[1],subscribe:true,ipkUrl:stage+'/'+packages[3]})},
 {app:apps[0],method:'com.webos.appInstallService/dev/remove',
  request:canonical({id:apps[0],subscribe:true})}
]);
function rejection(){
 var failed=-1;
 for(var j=0;j<3;j++){
  var s=slotStatus(j), r=s.reply||{}, d=r.details||{};
  if(s.reason)fail('terminal-unverified');
  if(failed>=0){
   if(s.submission!=='prepared')fail('predecessor-unverified');
  }else if(s.terminal==='failure'){
   // The observer records malformed and contradictory replies as failures
   // too. Only an unambiguous rejection authorizes a reverse request.
   if(['installing','installed','removing','removed','success'].indexOf(d.state)>=0||
      [r.errorCode,d.errorCode].some(function(code){
       return code!==undefined&&(typeof code!=='number'||code===0);
      })||(r.returnValue!==false&&r.errorCode===undefined&&d.errorCode===undefined&&
      ['failed','error','install failed'].indexOf(d.state)<0))fail('terminal-unverified');
   failed=j;stabilize(j);
  }else{
   if(!accepted(j))fail('predecessor-unverified');
   stabilize(j);
  }
 }
 if(failed<0)fail('terminal-unverified');
 return failed;
}
function reversePredecessor(i){
 var first=5-rejection();
 if(i<first)fail('predecessor-unverified');
 for(var k=3;k<first;k++)if(slotStatus(k).submission!=='prepared')fail('predecessor-unverified');
 for(k=first;k<i;k++){if(!accepted(k))fail('predecessor-unverified');stabilize(k);}
}
function complete(){
 if(plan.slots.some(function(_,i){return slotStatus(i).terminal==='failure';})){
  reversePredecessor(5);
 }else{
  for(var i=0;i<3;i++){if(!accepted(i))fail('unresolved-slot');stabilize(i);}
  if(slotStatus(3).submission!=='prepared'||slotStatus(4).submission!=='prepared')fail('unresolved-slot');
 }
}
"""


def source(program):
    # The migration observer is constructed from the existing trusted adapter,
    # never from bytes on the TV. Refuse changes to its expected insertion points.
    replacements = (
        ('function binding(){', REVERSE + 'function binding(){', 1),
        ('digest=plan.slots[index].artifact_sha256', 'digest=requests[index].artifact_sha256', 1),
        ("plan.action==='install'?'installed':'removed'", "i===4?'removed':'installed'", 2),
        ('function predecessor(i){', 'function predecessor(i){if(i>=3)return reversePredecessor(i);', 1),
        ('slots:plan.slots.map(', 'reverse:[slotStatus(3),slotStatus(4)],slots:plan.slots.map(', 1),
        ('input.slot>=plan.slots.length', 'input.slot>=requests.length', 1),
        ("var slot=plan.slots[i];\n if(plan.action==='install')", "var slot=requests[i];\n if(i!==4)", 1),
        ("plan.slots.forEach(function(s,i){if(!accepted(i))fail('unresolved-slot');stabilize(i);});",
         'complete();', 3),
        ('plan.slots.forEach(function(s,i){if(!exists(claimName(i)))',
         'requests.slice(0,4).forEach(function(s,i){if(!exists(claimName(i)))', 1),
        ('plan.slots.forEach(function(s){var name=JSON.parse(s.request).ipkUrl;',
         'requests.slice(0,4).forEach(function(s){var name=JSON.parse(s.request).ipkUrl;', 1),
    )
    for before, after, count in replacements:
        if program.count(before) != count:
            raise ValueError('Unexpected migration observer')
        program = program.replace(before, after)
    return program


def rejected(result):
    """Return original failed index, or None. Unknown or reordered work blocks."""
    slots, reverse = result['slots'], result.get('reverse')
    require(isinstance(reverse,list) and len(reverse)==2 and len(slots)==3)
    failed = None
    for i,slot in enumerate(slots):
        if slot['terminal'] != 'failure':
            continue
        reply = slot.get('reply') or {}
        require(isinstance(reply, dict))
        detail = reply.get('details', {})
        require(isinstance(detail, dict))
        state = detail.get('state')
        codes = [item['errorCode'] for item in (reply, detail) if 'errorCode' in item]
        require(failed is None and state not in ('installing','installed','removing','removed','success')
                and all(type(code) is int and code != 0 for code in codes)
                and (reply.get('returnValue') is False or codes or state in ('failed','error','install failed')))
        failed = i
    if failed is None:
        require(all(s['submission']=='prepared' and not s.get('reason') for s in reverse))
        return None
    require(result.get('reservation') in ('active','closed'))
    for i,s in enumerate(slots):
        require(not s.get('reason'))
        if i<=failed:
            require(s['submission']=='claimed-possibly-submitted')
            if i<failed:
                require(s['terminal']=='success' and s['readback']=='matches')
        else:
            require(s['submission']=='prepared' and s['terminal']=='none')
    pending = False
    for i,s in enumerate(reverse):
        require(not s.get('reason'))
        if s['submission']=='prepared':
            require(s['terminal']=='none' and s['readback']=='not-checked')
            if i >= 2-failed:
                pending=True
        else:
            require(i>=2-failed and not pending and s['submission']=='claimed-possibly-submitted'
                    and s['terminal']=='success')
            pending = s['readback']!='matches'
    require(not pending or result.get('reservation')=='active')
    return failed


def verify_state(installer, value, failed, reverse):
    from . import no_root_migration as migration
    from .single_tile_setup import app_metadata
    plan, saved = value['plan'], value['migration']
    migration.stopped(installer)
    old_home = failed < 2 or reverse[0]['terminal']=='success'
    overlay = failed > 0 and reverse[1]['terminal']!='success'
    expected = migration.TRIPLE if overlay else migration.PAIR
    catalog = installer.installed_apps()
    require(sorted(a['id'] for a in catalog if a['id'] in migration.CONFLICTS)
            == sorted(expected))
    migration.verify_original(installer, saved['prior'], migration.PAIR if old_home else (ids.HELPER,), catalog=catalog)
    if not overlay:
        installer.verify_absent(ids.HOME_OVERLAY)
    for index, app in enumerate((ids.HOME_OVERLAY, ids.HOME)):
        if (index == 0 and overlay) or (index == 1 and not old_home):
            require(app_metadata(installer, app, migration_catalog=catalog)['version'] == plan['slots'][index]['version'])
            observer.readback(installer,value,index)
            paths = [p for p in value['expected'] if '/'+app+'/' in p or '/'+app+'.renewal/' in p]
            migration.verify_tree(installer, app, paths)
    migration.stopped(installer)


def restore_profile(installer,value,changed):
    from . import no_root_migration as migration
    saved, plan = value['migration'], value['plan']
    version = saved['prior'][ids.HOME]['version']
    pending = installer.store.pending(installer.profile)
    require(pending and pending.get('observer_operation')==plan['operation'])
    if changed and not pending.get('rollback_profile_claimed'):
        migration.home(installer,True)
        try:
            installer.store.checkpoint(installer.profile,rollback_profile_claimed=True)
            migration.profile_api(installer,'restore',version,saved['snapshot'],original=True)
        finally:
            migration.home(installer,False)
    migration.home(installer,True)
    try:
        require(migration.profile_api(installer,'verify',version,original=True)==saved['snapshot'])
    finally:
        migration.home(installer,False)


def run(installer,value,pending):
    from . import no_root_migration as migration
    plan, saved = value['plan'], value['migration']
    try:
        require(installer.store.pending(installer.profile)==pending and 'rollback' in plan
                and not pending.get('migration_profile_claimed') and plan['rollback']==descriptor(saved))
        archive(saved)
        result = observer.snapshot(installer,value)
        failed = rejected(result)
        require(failed is not None)
        installer.progress(RESTORING)
        state = (plan['operation'],saved['mutable'],observer.private_root(plan))
        if not result.get('closed'):
            observer.invoke(installer.remote,plan,'attach')
            if 'rollback_failure' in pending:
                require(pending['rollback_failure']==failed)
            else:
                installer.store.checkpoint(installer.profile,rollback_failure=failed)
            for i in range(2-failed,2):
                result = observer.snapshot(installer,value)
                require(rejected(result)==failed)
                slot = result['reverse'][i]
                if slot['submission']=='prepared':
                    if i==0:
                        observer.stage_remaining(installer,value)
                    verify_state(installer,value,failed,result['reverse'])
                    migration.mutable(installer,'ensure',*state)
                    migration.stopped(installer)
                    observer.invoke(installer.remote,plan,'start',i+3)
                    deadline=time.monotonic()+155
                    while True:
                        result = observer.snapshot(installer,value)
                        slot = result['reverse'][i]
                        if slot.get('reason') or slot['terminal']!='none':
                            break
                        require(time.monotonic()<deadline)
                        time.sleep(.2)
                require(rejected(result)==failed and slot['terminal']=='success')
                verify_state(installer,value,failed,result['reverse'])
                if slot['readback']!='matches':
                    observer.invoke(installer.remote,plan,'readback',i+3)
            result=observer.snapshot(installer,value)
            require(rejected(result)==failed and all(s['readback']=='matches' for s in result['reverse'][2-failed:]))
            verify_state(installer,value,failed,result['reverse'])
            migration.mutable(installer,'restore',*state)
            restore_profile(installer,value,changed=failed==2)
            verify_state(installer,value,failed,result['reverse'])
            migration.mutable(installer,'retire',*state)
            observer.invoke(installer.remote,plan,'configured')
        else:
            require(pending.get('rollback_failure')==failed)
            verify_state(installer,value,failed,result['reverse'])
            require(migration.mutable(installer,'inspect')==saved['mutable'])
        observer.close_operation(installer,plan,pending,rolled_back=True)
        return {'rolled_back':'no-root','launch_requested':False,'hardware_verified':False}
    except (RuntimeError, ValueError, OSError, TypeError, KeyError):
        raise UserError(BLOCKED,reason_code='pending-operation') from None
