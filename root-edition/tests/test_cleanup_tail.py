"""Real-file Node tail tests with TV RPC and Linux fd-path translation adapters.

The macOS adapter resolves /proc/self/fd paths to stationary fixture paths. It
tests inventories, retries and receipts, NOT Linux rename-race confinement; that
requires the unchanged source on a Linux runner. Production has no test hooks.
"""
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


SOURCE=Path(__file__).resolve().parents[1]/'cleanup_tail.js'
RUNTIME='/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea'
STATE='/var/lib/clean-your-tv-installation'
ID='a'*32
APPS=('com.cleanyourtv.root.preview','com.cleanyourtv.root.updater','com.cleanyourtv.system.updater','com.cleanyourtv.updater','com.local.nativehome','com.gathin.tvhome','com.cleanyourtv.screensaver')
def packages():
    return {app:{'state':'absent','readback':{'app':app,'absent':True}} for app in APPS}
HARNESS=r'''
var real=require('fs'),vm=require('vm'),base=process.argv[2],source=process.argv[3],paths={},calls=[],profileReads=0;
function path(p){
 if(typeof p!=='string')return p;
 if(p==='/')return base;
 var match=/^\/proc\/self\/fd\/(\d+)(.*)$/.exec(p);
 if(match)return process.env.CYTV_REAL_PROC_FD==='1'?p:paths[match[1]]+match[2];
 return /^\/(home|usr|var|media|tmp|proc|overlay)(\/|$)/.test(p)?base+p:p;
}
function device(info,p){
 if(process.env.BSP_DEVICE){
  if(p===base+'/usr/bin/com.webos.app.home'&&process.env.HOME_DEVICE)info.dev=Number(process.env.HOME_DEVICE);
  if(p===base+'/usr/palm/applications/com.webos.app.home')info.dev=1048610;
  if(p===base+'/overlay/bsppart/bsp/usr')info.dev=Number(process.env.BSP_DEVICE);
 }
 return info;
}
var fs=Object.create(real);
fs.openSync=function(p,flags,mode){
 var fd=real.openSync(path(p),flags,mode);
 // Fixture UID and device metadata must also match descriptor-relative opens.
 paths[fd]=process.env.CYTV_REAL_PROC_FD==='1'?real.readlinkSync('/proc/self/fd/'+fd):path(p);
 return fd;
};
fs.fstatSync=function(fd){var info=real.fstatSync(fd);if(process.env.TMP_OWNER && paths[fd]===base+'/tmp')info.uid=Number(process.env.TMP_OWNER);if(process.env.SYSTEM_DEVICE&&paths[fd].indexOf(base+'/usr/')===0)info.dev=45851;return device(info,paths[fd]);};
['lstatSync','readFileSync','readlinkSync','realpathSync','readdirSync','rmdirSync','unlinkSync'].forEach(function(name){fs[name]=function(p){
 if(name==='readdirSync' && process.env.SWAP_RUNTIME && process.env.CYTV_REAL_PROC_FD==='1' && /^\/proc\/self\/fd\/\d+$/.test(p)){
  var held=real.readlinkSync(p);
  if(/\/clean-your-tv-python\/[a-f0-9]{64}$/.test(held) && !real.existsSync(held+'-moved')){
   real.renameSync(held,held+'-moved');real.mkdirSync(held,448);real.writeFileSync(held+'/foreign','preserve replacement');
  }
 }
 if(name==='unlinkSync'||name==='rmdirSync'){
  var target=path(p),descriptor=/^\/proc\/self\/fd\/(\d+)(.*)$/.exec(target);
  calls.push([name,descriptor?real.readlinkSync('/proc/self/fd/'+descriptor[1])+descriptor[2]:target]);
  if(base!=='/' && process.env.REPLACE_BOOT && /\/python3\.13$/.test(target)){
   var boot=base+'/tmp/clean-your-tv-root-boot';
   if(process.env.REPLACE_BOOT==='file')real.unlinkSync(boot+'/session.json');
   else {
    if(real.existsSync(boot))real.renameSync(boot,boot+'-previous');
    if(process.env.REPLACE_BOOT!=='moved')real.mkdirSync(boot,448);
   }
   if(process.env.REPLACE_BOOT!=='moved')real.writeFileSync(boot+'/session.json','new session');
  }
  if(process.env.FAIL_MEMBER && path(p).slice(-process.env.FAIL_MEMBER.length)===process.env.FAIL_MEMBER)throw Error('injected storage interruption');
 }
 var value=real[name].apply(real,[path(p)].concat(Array.prototype.slice.call(arguments,1)));
 if(name==='lstatSync'&&process.env.SYSTEM_DEVICE&&path(p).indexOf(base+'/usr/')===0)value.dev=45851;
 if(name==='realpathSync'&&value.indexOf(base+'/usr/')===0)return value.slice(base.length);
 return name==='lstatSync'?device(value,path(p)):value;
};});
fs.renameSync=function(a,b){
 var value;try{value=JSON.parse(real.readFileSync(path(a),'utf8'));}catch(e){}
 if(value&&value.final_fence&&process.env.FAIL_FINAL_COMPLETE&&value.stage==='verified-clean')throw Error('interrupted final receipt');
 if(value&&value.stage==='final-fence-pending'&&process.env.FAIL_FINAL_OWNER)throw Error('interrupted fence publication');
 if(value&&value.stage==='verified-clean'&&value.owner==='clean-removal'&&process.env.FAIL_FINAL_VERIFIED)throw Error('interrupted verified owner');
 return real.renameSync(path(a),path(b));
};
var lock=process.env.OWNERSHIP_FD?Number(process.env.OWNERSHIP_FD):fs.openSync('/var/lib/clean-your-tv-installation/ownership.lock','r+');
var promotion=process.env.PROMOTION_FD?Number(process.env.PROMOTION_FD):fs.openSync('/var/lib/clean-your-tv-python/.install.lock','r+');
var worker=process.env.WORKER_FD?Number(process.env.WORKER_FD):fs.openSync('/var/lib/clean-your-tv-installation/worker.lock','r+');
var fake={getuid:process.getuid,pid:999999,ppid:999998,argv:['node','-',process.env.MODE||'finish','aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',process.env.TAIL_STAGE||'-',String(lock),String(promotion),String(worker),process.env.GATE_SHA||'-',process.env.REMOVAL||'dddddddddddddddddddddddddddddddd'],stdout:process.stdout,stderr:process.stderr};
function fixtureReply(command,args,options){
 if(command==='/sbin/initctl' && args.join(' ')==='status surface-manager')
  return {status:0,stdout:new Buffer('surface-manager start/running, process 4321\n')};
 if(command==='/proc/self/fd/3')return require('child_process').spawnSync(command,args,options);
 if(command==='/usr/bin/node'&&args[0]==='-e'){
  if(JSON.parse(args[2]).action!=='inventory')throw Error('Unexpected private cleanup effect');
  return {status:0,stdout:Buffer.from?Buffer.from('{"schema":1,"present":[],"blocked":[]}'):new Buffer('{"schema":1,"present":[],"blocked":[]}')};
 }
 var method=args[2],value={returnValue:true};
 if(method.indexOf('listApps')!==-1){if(process.env.PRIVATE_ERROR)throw Error(process.env.PRIVATE_ERROR);if(process.env.ALL_CATALOGS_DENIED || process.env.DEV_CATALOG_DENIED && method.indexOf('/dev/')!==-1)value.returnValue=false;if(process.env.CATALOG_MALFORMED && method.indexOf('/dev/')!==-1)delete value.returnValue;value.apps=[];}
 else if(method.indexOf('getSystemSettings')!==-1){if(process.env.NO_HOME_APIS)throw Error('Home APIs unavailable');if(process.env.SETTINGS_ERROR)value=JSON.parse(process.env.SETTINGS_ERROR);else value.settings={defaultApps:process.env.UNSET_SAM_HOME?{}:{home:process.env.SETTINGS_HOME||(process.env.FOREIGN_ROUTE?'changed':'third.party.home')}};}
 else if(method.indexOf('getProfiles')!==-1){if(process.env.FAIL_FINAL_READBACK && ++profileReads===1)throw Error('injected final readback failure');if(process.env.MISSING_PROFILES){value.returnValue=false;if(process.env.PROFILE_ERROR)value=JSON.parse(process.env.PROFILE_ERROR);}else value.profiles={defaultApps:{categories:{home:process.env.PROFILE_HOME||'third.party.home'}},idleApp:{appId:process.env.IDLE_HOME||'third.party.home',support:process.env.IDLE_SUPPORTED==='1'}};}
 else if(method.indexOf('activitymanager')!==-1){
  if(process.env.ACTIVITY_BOTH_UNAVAILABLE || process.env.ACTIVITY_LIST_UNAVAILABLE && method.indexOf('/list')!==-1)return {status:1,stdout:new Buffer('')};
  value.activities=JSON.parse(process.env.ACTIVITIES||'[]');
  if(process.env.ACTIVITY_MALFORMED && method.indexOf('/list')!==-1)value.activities={};
 }
 else if(method.indexOf('getAllInputStatus')!==-1)value.devices=JSON.parse(process.env.CYTV_FIXTURE_INPUTS||'[]');
 else if(method.indexOf('getConfigs')!==-1)value.configs={'com.webos.surfacemanager.keyFilters':JSON.parse(process.env.FILTER_CHAIN||'[{"file":"/usr/lib/qml/KeyFilters/systemUi.js","handler":"handleSystemKeys"}]')};
 else throw Error('Unexpected RPC '+method);
 return {status:0,stdout:Buffer.from?Buffer.from(JSON.stringify(value)):new Buffer(JSON.stringify(value))};
}
var cp={spawnSync:function(command,args,options){if(process.env.NO_SYNC)throw Error('sync child unsupported');return fixtureReply(command,args,options);},spawn:function(command,args,options){
 var E=require('events').EventEmitter,child=new E();child.stdout=new E();child.stderr=new E();child.stdin=new E();child.kill=function(){process.nextTick(function(){child.emit('close',null,'SIGKILL');});};
 process.nextTick(function(){try{var reply=fixtureReply(command,args,options);child.stdout.emit('data',reply.stdout);child.emit('close',reply.status,null);}catch(error){child.emit('error',error);child.emit('close',1,null);}});return child;
}};
fake.versions=process.versions;fake.env=process.env;fake.platform=process.platform;fake.nextTick=process.nextTick;
var context={require:function(name){return name==='fs'?fs:name==='child_process'?cp:require(name);},process:fake,Buffer:Buffer,console:console,setTimeout:setTimeout,clearTimeout:clearTimeout,setImmediate:setImmediate,clearImmediate:clearImmediate};context.global=context;
function finished(){real.closeSync(lock);real.writeFileSync(process.env.MUTATION_LOG||base+'/mutations.json',JSON.stringify(calls));process.exitCode=fake.exitCode||0;}
var outcome=vm.runInNewContext(real.readFileSync(source,'utf8'),context);
if(outcome&&typeof outcome.then==='function')outcome.then(finished,function(error){console.error(error);fake.exitCode=1;finished();});else finished();
'''


class CleanupTail(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve()
        self.runtime=self.base/RUNTIME.lstrip('/');self.runtime.mkdir(parents=True,mode=0o700)
        self.state=self.base/STATE.lstrip('/');self.state.mkdir(parents=True,mode=0o700)
        (self.base/'proc/sys/kernel/random').mkdir(parents=True)
        (self.base/'proc/sys/kernel/random/boot_id').write_text('22222222-2222-2222-2222-222222222222')
        (self.base/'tmp').mkdir()
        for name in ('bin/python3.13','lib/secret.py'):
            p=self.runtime/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('owned '+name)
        files={str(p.relative_to(self.runtime)):hashlib.sha256(p.read_bytes()).hexdigest() for p in self.runtime.rglob('*') if p.is_file()}
        self.record=dict(schema=1,protocol='clean-removal-v1',operation=ID,removal='d'*32,lease='b'*32,stage='private-cleanup',
            state='recovery_required',cleanup_boot_id='11111111-1111-1111-1111-111111111111:session-'+'a'*32,cleanup_verified_boot_id='11111111-1111-1111-1111-111111111111:session-'+'b'*32,routes=['third.party.home']*3,support_stages=[],packages=packages(),
            done=['original-writers-fenced','controls-restored','package-removal','private-cleanup'],
            runtime_cleanup=dict(root=RUNTIME,files=files),result=dict(removed=True,applications_services_startup_removed=True,private_cleanup_verified=False))
        self.write('clean-removal-'+ID+'.json',self.record)
        self.write('operation.json',dict(schema=1,id='b'*32,owner='clean-removal',journal='product-'+ID+'.json',terminal=False,stage='private-cleanup'))
        (self.state/'ownership.lock').touch(mode=0o600)
        (self.state/'worker.lock').touch(mode=0o600)
        (self.runtime.parent/'.install.lock').touch(mode=0o600)
        self.harness=self.base/'harness.js';self.harness.write_text(HARNESS)

    def write(self,name,value):
        path=self.state/name;path.write_text(json.dumps(value));path.chmod(0o600)

    def assert_completion_pending_after_retirement(self):
        self.assertFalse(self.runtime.exists())
        record = json.loads((self.state / ('clean-removal-' + ID + '.json')).read_text())
        self.assertEqual(record['stage'], 'private-cleanup')
        self.assertFalse(record['result']['private_cleanup_verified'])
        self.assertNotIn('final_fence', record)
        for _, path in json.loads((self.base / 'mutations.json').read_text()):
            self.assertTrue(Path(path).is_relative_to(self.runtime), path)

    def run_tail(self, *, source=SOURCE, **environment):
        node=os.environ.get('NODE8','node')
        result=subprocess.run([node,str(self.harness),str(self.base),str(source)],capture_output=True,text=True,
            env={**os.environ,**environment},timeout=15)
        self.assertTrue(result.stdout,result.stderr)
        return result,json.loads(result.stdout)

    def test_private_disk_support_and_host_tail_are_retired(self):
        parent = self.base/'var/lib/clean-your-tv-root-staging'
        parent.mkdir(mode=0o700)
        support = parent/('cytv-product-'+'e'*32); support.mkdir(mode=0o700)
        (support/'root').mkdir(mode=0o700)
        (support/'root/payload').write_bytes(b'inert support')
        info = support.stat()
        self.record['support_stages'] = [dict(path='/var/lib/clean-your-tv-root-staging/'+support.name, dev=info.st_dev, ino=info.st_ino)]
        self.write('clean-removal-'+ID+'.json',self.record)
        tail = parent/('cytv-root-tail-'+'c'*32); tail.mkdir(mode=0o700)
        (tail/'gate').write_bytes(b'current gate'); (tail/'gate').chmod(0o700)
        result,reply = self.run_tail(TAIL_STAGE='/var/lib/clean-your-tv-root-staging/'+tail.name,GATE_SHA=hashlib.sha256(b'current gate').hexdigest())
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['state'],'complete')
        self.assertFalse(support.exists())
        self.assertFalse(tail.exists())

    def test_completed_host_tail_rejects_nonprivate_disk_parent(self):
        result,_ = self.run_tail(); self.assertEqual(result.returncode,0,result.stderr)
        parent = self.base/'var/lib/clean-your-tv-root-staging'
        parent.mkdir(mode=0o755)
        tail = parent/('cytv-root-tail-'+'c'*32); tail.mkdir(mode=0o700)
        (tail/'gate').write_bytes(b'inert gate')
        result,reply = self.run_tail(TAIL_STAGE='/var/lib/clean-your-tv-root-staging/'+tail.name,GATE_SHA='f'*64)
        self.assertNotEqual(result.returncode,0)
        self.assertTrue((tail/'gate').exists())
        self.assertEqual((tail/'gate').read_bytes(),b'inert gate')

    def test_unknown_private_stage_parent_entry_prevents_retirement(self):
        parent = self.base/'var/lib/clean-your-tv-root-staging'
        parent.mkdir(mode=0o700)
        (parent/'foreign').write_bytes(b'keep')
        result,reply = self.run_tail()
        self.assertNotEqual(result.returncode,0)
        self.assertTrue(self.runtime.exists())
        self.assertEqual((parent/'foreign').read_bytes(),b'keep')

    def test_legacy_tv_cleanup_uses_async_children_and_activity_fallback(self):
        result,reply=self.run_tail(NO_SYNC='1',ACTIVITY_LIST_UNAVAILABLE='1')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')
        self.assertNotIn('cleanup_readback', reply)
        self.assertFalse(self.runtime.exists())
        result,reply=self.run_tail(NO_SYNC='1',ACTIVITY_LIST_UNAVAILABLE='1',MODE='verify')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['state'],'verified-clean')

    def test_finalizer_reads_profiles_once_after_runtime_retirement(self):
        self.harness.write_text(self.harness.read_text().replace(
            "if(process.env.FAIL_FINAL_READBACK && ++profileReads===1)",
            "if(++profileReads>1 || real.existsSync(base+'" + RUNTIME + "'))"))
        result, reply = self.run_tail()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')

    def test_retained_card_input_blocks_final_confirmation(self):
        for item in ({'appId': 'com.cleanyourtv.root.preview'}, {'id': 'MVPD_IP-com.cleanyourtv.root.preview'}):
            with self.subTest(item=item):
                result, reply = self.run_tail(CYTV_FIXTURE_INPUTS=json.dumps([item]))
                self.assertEqual(result.returncode, 1)
                self.assert_completion_pending_after_retirement()
                self.assertNotEqual(reply.get('state'), 'complete')

    def test_activity_fallback_never_accepts_missing_or_malformed_inventory(self):
        for flags in ({'ACTIVITY_BOTH_UNAVAILABLE':'1'},{'ACTIVITY_MALFORMED':'1'},
                      {'ACTIVITY_LIST_UNAVAILABLE':'1','ACTIVITIES':'[null]'},
                      {'ACTIVITY_LIST_UNAVAILABLE':'1','ACTIVITIES':'[{"callback":{"method":"luna://com.local.nativehome.service/tick"}}]'}):
            with self.subTest(flags=flags):
                result,reply=self.run_tail(**flags)
                self.assertEqual(result.returncode,1)
                self.assert_completion_pending_after_retirement()
                self.assertNotEqual(reply.get('state'),'complete')

    def test_untracked_temporary_uploads_do_not_block_final_removal_or_recheck(self):
        for kind in ('product', 'coordinator', 'system-updater', 'c1-root', 'root-tail'):
            stage = self.base / 'tmp' / ('cytv-' + kind + '-' + 'c' * 32)
            stage.mkdir()
            (stage / 'partial').write_text('keep')
        result, reply = self.run_tail()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertEqual((stage / 'partial').read_text(), 'keep')
        result, reply = self.run_tail(MODE='verify')
        self.assertEqual(result.returncode, 0, result.stderr)
        process = self.base / 'proc' / '99991'
        process.mkdir()
        script = '/tmp/' + stage.name + '/worker.js'
        (process / 'cmdline').write_bytes(b'/usr/bin/node\0' + script.encode() + b'\0')
        result, reply = self.run_tail(MODE='verify')
        self.assertEqual(reply.get('cleanup_error'), 'owned-process-still-used')
        self.assertEqual(reply['process_guard'], 'owned-path')
        self.assertFalse(reply['restart_required'])

    def test_finalizer_accepts_fallback_catalog_and_still_checks_package_paths(self):
        for app in ('com.cleanyourtv.screensaver', 'com.gathin.tvhome.ribbon'):
            with self.subTest(app=app):
                owned=self.base/'media/developer/apps/usr/palm/applications'/app
                owned.mkdir(parents=True)
                result,reply=self.run_tail(DEV_CATALOG_DENIED='1')
                self.assertEqual(reply['cleanup_error'],'package-remains')
                self.assert_completion_pending_after_retirement()
                owned.rmdir()
        result,reply=self.run_tail(DEV_CATALOG_DENIED='1')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')

    def test_verified_removal_admission_is_read_only_and_rechecks_live_state(self):
        result,reply=self.run_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        before={p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()}
        result,reply=self.run_tail(MODE='verify')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['state'],'verified-clean')
        self.assertEqual(reply['lease'],json.loads((self.state/'operation.json').read_text())['id'])
        self.assertNotEqual(reply['lease'],'b'*32)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()})
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        owned=self.base/'media/developer/apps/usr/palm/applications/com.local.nativehome'
        owned.mkdir(parents=True)
        result,reply=self.run_tail(MODE='verify')
        self.assertEqual(result.returncode,1)
        self.assertEqual(reply['cleanup_error'],'package-remains')
        result,reply=self.run_tail(MODE='finish')
        self.assertEqual(result.returncode,1)
        self.assertTrue(owned.exists())
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_legacy_completed_removal_finalizes_without_sweeping_and_then_stays_read_only(self):
        result,_=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)
        record=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
        record.pop('final_fence');record.pop('final_original_lease')
        record['packages'].pop('com.cleanyourtv.screensaver')
        self.write('clean-removal-'+ID+'.json',record)
        self.write('operation.json',dict(schema=1,id='b'*32,owner='clean-removal',journal='product-'+ID+'.json',stage='verified-clean',terminal=False))
        result,reply=self.run_tail(MODE='finalize')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotEqual(reply['lease'],'b'*32)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        before={p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()}
        result,_=self.run_tail(MODE='finalize')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()})

    def test_completed_legacy_receipt_reconciles_after_retiring_own_scratch_directories(self):
        result,_=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)
        record=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
        record.pop('final_fence');record.pop('final_original_lease')
        self.write('clean-removal-'+ID+'.json',record)
        self.write('operation.json',dict(schema=1,id='b'*32,owner='clean-removal',journal='product-'+ID+'.json',stage='verified-clean',terminal=False))
        stage='/tmp/cytv-root-tail-'+'c'*32
        directory=self.base/stage.lstrip('/');directory.mkdir(mode=0o700)
        (directory/'gate').write_bytes(b'current gate')
        (directory/'gate').chmod(0o700)
        old='/tmp/cytv-root-tail-'+'e'*32
        old_directory=self.base/old.lstrip('/');old_directory.mkdir(mode=0o700)
        (old_directory/'gate').write_bytes(b'previous installer gate')
        (old_directory/'gate').chmod(0o700)
        (old_directory/'.cytv.ABC123').write_bytes(b'interrupted atomic upload')
        (old_directory/'cache').mkdir(mode=0o700)
        (old_directory/'cache/partial').write_bytes(b'owned temporary bytes')
        result,reply=self.run_tail(MODE='finish',TAIL_STAGE=old+','+stage,GATE_SHA=hashlib.sha256(b'current gate').hexdigest())
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['state'],'complete')
        saved=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
        self.assertEqual(saved['tail_stages'],record['tail_stages'],'completed cleanup must not acquire another destructive stage')
        self.assertNotEqual(saved['final_fence'],'b'*32)
        before={p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()}
        result,reply=self.run_tail(MODE='finish')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()})

    def test_completed_readback_removes_own_scratch_tree_without_following_links(self):
        result,_=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)
        before={p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()}
        stage='/tmp/cytv-root-tail-'+'c'*32
        directory=self.base/stage.lstrip('/');directory.mkdir(mode=0o700)
        (directory/'gate').write_bytes(b'old or partial inert gate')
        cache=directory/'cache';cache.mkdir(mode=0o700)
        (cache/'partial-upload').write_bytes(b'owned temporary bytes')
        foreign=self.base/'foreign';foreign.mkdir(mode=0o700)
        (foreign/'keep').write_text('preserve')
        (directory/'outside').symlink_to(foreign,target_is_directory=True)
        result,reply=self.run_tail(MODE='finish',TAIL_STAGE=stage,GATE_SHA='f'*64)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(directory.exists())
        self.assertEqual((foreign/'keep').read_text(),'preserve')
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.state.iterdir() if p.is_file()})

    def test_completed_readback_preserves_unsafe_or_redirected_scratch_root(self):
        for kind in ('writable','redirected','hardlink'):
            with self.subTest(kind=kind):
                case=CleanupTail();case.setUp()
                try:
                    result,_=case.run_tail();self.assertEqual(result.returncode,0,result.stderr)
                    before={p.name:p.read_bytes() for p in case.state.iterdir() if p.is_file()}
                    stage='/tmp/cytv-root-tail-'+'c'*32
                    directory=case.base/stage.lstrip('/')
                    foreign=case.base/'foreign';foreign.mkdir(mode=0o700)
                    (foreign/'keep').write_text('preserve')
                    if kind=='redirected':directory.symlink_to(foreign,target_is_directory=True)
                    else:
                        directory.mkdir(mode=0o700)
                        if kind=='writable':directory.chmod(0o777)
                        else:os.link(foreign/'keep',directory/'gate')
                    result,reply=case.run_tail(MODE='finish',TAIL_STAGE=stage,GATE_SHA='f'*64)
                    self.assertEqual(result.returncode,1)
                    self.assertTrue(directory.exists())
                    self.assertEqual((foreign/'keep').read_text(),'preserve')
                    self.assertEqual(before,{p.name:p.read_bytes() for p in case.state.iterdir() if p.is_file()})
                finally:case.doCleanups()

    def test_incomplete_removal_cannot_be_admitted_or_finished_by_verification(self):
        before=(self.state/('clean-removal-'+ID+'.json')).read_bytes()
        result,reply=self.run_tail(MODE='verify')
        self.assertEqual(result.returncode,1)
        self.assertEqual(before,(self.state/('clean-removal-'+ID+'.json')).read_bytes())
        self.assertTrue((self.runtime/'bin/python3.13').exists())

    def test_final_fence_crashes_resume_same_uuid_without_repeating_cleanup(self):
        for point in ('FAIL_FINAL_OWNER','FAIL_FINAL_COMPLETE','FAIL_FINAL_VERIFIED'):
            with self.subTest(point=point):
                # A separate real-file fixture for each publication boundary.
                case=CleanupTail();case.setUp()
                try:
                    result,reply=case.run_tail(**{point:'1'})
                    self.assertEqual(result.returncode,1)
                    record=json.loads((case.state/('clean-removal-'+ID+'.json')).read_text())
                    planned=record['final_fence']
                    result,reply=case.run_tail(MODE='verify')
                    self.assertEqual(result.returncode,1,'Incomplete publication was admitted')
                    result,reply=case.run_tail()
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertEqual(json.loads((case.state/'operation.json').read_text())['id'],planned)
                    result,reply=case.run_tail()
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertEqual(json.loads((case.base/'mutations.json').read_text()),[])
                finally:case.doCleanups()

    def test_successor_allows_read_only_absence_but_fences_old_cleanup(self):
        result,_=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)
        name='no-root-'+'e'*32+'.json'
        final=json.loads((self.state/'operation.json').read_text())['id']
        self.write(name,dict(schema=1,protocol='no-root-root-handoff-v1',lease='f'*32,
            predecessor=dict(operation=ID,removal='d'*32,lease=final)))
        self.write('operation.json',dict(schema=1,id='f'*32,owner='no-root',journal=name,stage='reserved',terminal=False))
        before=(self.state/'operation.json').read_bytes()
        result,reply=self.run_tail(MODE='verify')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['state'],'verified-clean')
        result,reply=self.run_tail(MODE='finish')
        self.assertEqual(result.returncode,1)
        self.assertEqual((self.state/'operation.json').read_bytes(),before)

    @unittest.skipUnless(os.environ.get('NODE012'),'Exact Node 0.12.2 is optional on the host')
    def test_legacy_compiled_cleanup_and_admission_use_descriptor_io_on_node012(self):
        from scripts.root_node_build import compile_root_beta
        compiled=self.base/'legacy-tail.js'
        compiled.write_bytes(compile_root_beta({'cleanup_tail.js':SOURCE.read_bytes()})['cleanup_tail.js'])
        with patch.dict(os.environ, NODE8=os.environ['NODE012']):
            self.boot_directory()
            (self.base/'tmp').chmod(0o777)
            result,reply=self.run_tail(source=compiled, TMP_OWNER='0')
            self.assertEqual(reply['cleanup_error'],'unsafe-cleanup-directory')
            self.assertTrue((self.runtime/'bin/python3.13').is_file())
            (self.base/'tmp').chmod(0o755)
            result,reply=self.run_tail(source=compiled)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(reply['stage'],'verified-clean')
            result,reply=self.run_tail(source=compiled, MODE='verify')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(reply['state'],'verified-clean')

    def test_unavailable_readback_identifies_the_failing_rpc(self):
        for flags, detail in [
                ({'ALL_CATALOGS_DENIED':'1'}, {'check':'apps', 'reason':'negative-reply'}),
                ({'ACTIVITY_BOTH_UNAVAILABLE':'1'}, {'check':'activities-info', 'reason':'client-exit', 'exit_status':1}),
                ({'SETTINGS_ERROR':json.dumps({'returnValue':False,'errorCode':-42,'errorText':'Access denied PRIVATE'})},
                 {'check':'home-settings', 'reason':'permission-denied', 'error_code':-42})]:
            with self.subTest(flags=flags):
                result, reply = self.run_tail(**flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(reply['cleanup_error'], 'cleanup-readback-unavailable')
                self.assertEqual(reply.get('cleanup_readback'), detail)
                self.assertNotIn('PRIVATE', result.stdout + result.stderr)

    def test_unavailable_or_malformed_catalog_blocks_final_confirmation(self):
        for flags,reason in (({'ALL_CATALOGS_DENIED':'1'},'cleanup-readback-unavailable'),
                             ({'CATALOG_MALFORMED':'1'},'cleanup-readback-malformed')):
            result,reply=self.run_tail(**flags)
            self.assertEqual(result.returncode,1)
            self.assertEqual(reply['cleanup_error'],reason)
            self.assert_completion_pending_after_retirement()

    def test_actual_stdin_entry_reaches_selector_guard_with_readonly_global_crypto(self):
        from install_device import CLEAN_TAIL_STDIN
        # Node 20+ exposes getter-only global WebCrypto for stdin scripts. Model
        # that binding on Node 8 too; the VM harness has a separate global scope.
        source = ("'use strict';\nObject.defineProperty(global,'crypto',"
                  "{configurable:true,get:function(){return {};}});\n" + SOURCE.read_text())
        result = subprocess.run([os.environ.get('NODE8','node'), '-e', CLEAN_TAIL_STDIN, 'cytv-cleanup-tail', 'inspect', '../foreign',
                                 '-', '0', '-1', '-1', '-', 'd'*32],
                                input=source, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stderr, 'CYTV_CLEAN_TAIL: invalid-cleanup-selector\n')
        self.assertEqual(json.loads(result.stdout), {
            'operation':'../foreign', 'removal':'d'*32, 'state':'recovery_required',
            'stage':'private-cleanup', 'current':False, 'reason':'private-cleanup-incomplete','cleanup_error':'invalid-cleanup-selector'})

    def first_handoff(self, managed_executor=False, executable_symlink=False, native=False, diagnostic=False, node012=False, unsafe_boot=False):
        import fcntl
        import install_device
        import python_binding
        from updater.store import Store
        self.record.pop('runtime_cleanup')
        self.write('clean-removal-'+ID+'.json',self.record)
        files={str(p.relative_to(self.runtime)):hashlib.sha256(p.read_bytes()).hexdigest()
               for p in self.runtime.rglob('*') if p.is_file()}
        inventory={'schema':1,'archive_sha256':python_binding.ARCHIVE_SHA256,'files':files}
        (self.runtime/'.cytv-runtime.json').write_text(json.dumps(inventory))
        executable=self.runtime/'bin/python3.13';executable.chmod(0o700)
        (self.runtime/'lib/secret.py').write_text('changed owned library bytes')
        if executable_symlink:
            import sys
            executable.unlink();executable.symlink_to(sys.executable)
        payload=self.base/'payload';(payload/'root-updater').mkdir(parents=True)
        source = SOURCE.read_bytes()
        if node012:
            from scripts.root_node_build import compile_root_beta
            source = compile_root_beta({'cleanup_tail.js': source})['cleanup_tail.js']
        (payload/'root-updater/cleanup_tail.js').write_bytes(source)
        boot=self.boot_directory() if native or unsafe_boot else None
        if unsafe_boot:
            (self.base/'tmp').chmod(0o777)
        if native:
            import shutil
            shutil.rmtree(self.runtime.parent)
        store=Store(self.state,uid=os.getuid())
        ownership=os.open(self.state/'ownership.lock',os.O_RDWR)
        self.addCleanup(os.close,ownership);fcntl.flock(ownership,fcntl.LOCK_EX|fcntl.LOCK_NB)
        device=install_device.LocalDevice.__new__(install_device.LocalDevice)
        device.ownership=SimpleNamespace(store=store,fd=ownership,status=lambda:store.read('operation'))
        device.payload=payload;device.clean_quiescent=lambda *args,**kwargs:None
        run=subprocess.run;calls=[]
        def node(args,**kwargs):
            calls.append(args)
            self.assertEqual(args[0], '/usr/bin/node')
            selectors = args[-8:]
            self.assertEqual(selectors[0], 'finish')
            if native:
                self.assertEqual(kwargs['pass_fds'],(ownership,store.lock_fd))
                self.assertEqual(selectors[4],'-1')
            source=kwargs['input'].decode()
            # Fixed TV paths and RPCs use the existing real-file Node harness.
            # Python's first inventory/lock/handoff production path is unchanged.
            source=source.replace('/var/',str(self.base/'var')+'/').replace('/media/',str(self.base/'media')+'/')
            source=source.replace("fs.readdirSync('/tmp')",'fs.readdirSync('+repr(str(self.base/'tmp'))+')')
            source=source.replace("fs.readdirSync('/proc')",'fs.readdirSync('+repr(str(self.base/'proc'))+')')
            source=source.replace('/proc/sys/kernel/random/boot_id',str(self.base/'proc/sys/kernel/random/boot_id'))
            source=source.replace("'/tmp/clean-your-tv-root-boot'",repr(str(self.base/'tmp/clean-your-tv-root-boot')))
            target=self.base/'first-tail.js';target.write_text(source)
            harness = HARNESS.replace('/var/', str(self.base/'var')+'/')
            harness = harness.replace('base=process.argv[2],source=process.argv[3]',
                                      'base="/",source='+json.dumps(str(target)))
            harness = harness.replace('fake.versions=', 'fake.argv=process.argv;fake.versions=')
            env={**kwargs['env'],'OWNERSHIP_FD':selectors[3],'PROMOTION_FD':selectors[4],'WORKER_FD':selectors[5],
                 'MUTATION_LOG':str(self.base/'first-mutations.json')}
            if diagnostic:env['FOREIGN_ROUTE']='1'
            runtime = os.environ['NODE012'] if node012 else os.environ.get('NODE8', 'node')
            result=run([runtime, *args[1:]], input=harness.encode(),
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,pass_fds=kwargs['pass_fds'],timeout=15)
            self.assertEqual(result.returncode,1 if diagnostic or unsafe_boot else 0,result.stderr.decode())
            return result
        directory=python_binding._directory
        with patch.object(python_binding,'MANAGED_ROOT',self.runtime.parent), \
             patch.object(python_binding,'EXPECTED_UID',os.getuid()), \
             patch.object(python_binding,'_directory',side_effect=lambda p:directory(p) if self.base in (p,*p.parents) else None), \
             patch('install_device.subprocess.run',side_effect=node),store.lock():
            if managed_executor:
                with patch('install_device.sys.executable',str(executable)):
                    with self.assertRaisesRegex(ValueError,'digest mismatch|Unsafe Python file'):
                        device.finish_clean_tail(self.record)
                self.assertNotIn('runtime_cleanup',self.record)
                self.assertEqual(calls,[])
                self.assertTrue((self.runtime/'lib/secret.py').exists())
            else:
                if diagnostic:
                    import io
                    from contextlib import redirect_stderr
                    output=io.StringIO()
                    with redirect_stderr(output):reply=device.finish_clean_tail(self.record)
                    self.assertEqual(reply['cleanup_error'],'route-changed')
                    self.assertEqual(output.getvalue(),'CYTV_CLEAN_TAIL: route-changed\n')
                    self.assertFalse(boot.exists())
                    return
                reply=device.finish_clean_tail(self.record)
                if unsafe_boot:
                    self.assertEqual(reply['cleanup_error'],'unsafe-cleanup-directory')
                    self.assertTrue(executable.is_file())
                    self.assertTrue((boot/'session.json').is_file())
                    self.assertEqual(json.loads((self.base/'first-mutations.json').read_text()),[])
                    return
                self.assertIsNotNone(reply,'Native Python still requires the final Node absence proof')
                self.assertEqual(reply['stage'],'verified-clean',reply)
                self.assertTrue(reply['result']['verified_clean'])
                self.assertEqual(len(calls),1)
                self.assertFalse(self.runtime.exists())
                if native:
                    self.assertFalse(self.runtime.parent.exists())
                    self.assertFalse(boot.exists())
                    self.assertEqual(calls[0][-4],'-1')
                    self.assertEqual(self.record['runtime_cleanup']['files'],{})
                    self.assertIs(self.record['runtime_cleanup']['promotion_required'],False)
                    saved=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
                    self.assertEqual(saved['stage'],'verified-clean')
                    # A stale Python caller cannot rewrite the completed proof;
                    # supported retries use current coordinator/Node readback.
                    before=(self.state/('clean-removal-'+ID+'.json')).read_bytes()
                    with self.assertRaisesRegex(ValueError,'completed_removal_readback_required'):
                        device.finish_clean_tail(self.record)
                    self.assertEqual((self.state/('clean-removal-'+ID+'.json')).read_bytes(),before)
                    self.assertEqual(len(calls),1)
                    store.write('operation',dict(schema=1,id='f'*32,owner='no-root',journal='no-root-'+'e'*32+'.json',stage='reserved',terminal=False))
                    with self.assertRaisesRegex(ValueError,'completed_removal_readback_required'):
                        device.finish_clean_tail(self.record)
                    self.assertEqual((self.state/('clean-removal-'+ID+'.json')).read_bytes(),before)
                    self.assertEqual(len(calls),1)
                    self.assertFalse(self.runtime.parent.exists());self.assertFalse(boot.exists())

    def test_first_handoff_keeps_managed_python_when_boot_parent_is_unsafe(self):
        self.first_handoff(unsafe_boot=True)

    def test_python_handoff_relays_safe_tail_guard_to_existing_stderr(self):
        self.first_handoff(native=True,diagnostic=True)

    def test_native_python_first_handoff_retires_boot_directory_without_managed_runtime(self):
        self.first_handoff(native=True)

    def test_first_handoff_external_executor_retires_changed_unused_runtime(self):
        self.first_handoff()

    @unittest.skipUnless(os.environ.get('NODE012'), 'Exact Node 0.12.2 is optional on the host')
    def test_first_handoff_executes_cleanup_on_node012(self):
        self.assertEqual(subprocess.check_output([os.environ['NODE012'], '--version']).strip(), b'v0.12.2')
        self.first_handoff(node012=True)

    def test_first_handoff_damaged_managed_executor_is_refused_before_node(self):
        self.first_handoff(managed_executor=True)

    def test_first_handoff_managed_executor_symlink_is_not_an_external_executor(self):
        self.first_handoff(managed_executor=True,executable_symlink=True)

    def test_exact_runtime_retired_and_repeat_has_zero_deletions(self):
        result,reply=self.run_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean');self.assertTrue(reply['result']['private_cleanup_verified'])
        self.assertFalse(self.runtime.exists())
        self.assertFalse(json.loads((self.state/'operation.json').read_text())['terminal'])
        result,reply=self.run_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_other_valid_host_removal_intent_cannot_retire_runtime(self):
        result,reply=self.run_tail(REMOVAL='e'*32)
        self.assertNotEqual(result.returncode,0)
        self.assertTrue(self.runtime.exists())
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_package_progress_flags_never_replace_exact_removal_receipts(self):
        for invalid in ({}, {'state':'submitted'}, {'state':'absent-before-submission'},
                        {'state':'terminal','terminal':{'completed':True,'event':{'id':'foreign','details':{'state':'removed'}}}},
                        {'state':'terminal','terminal':{'completed':True,'event':{'details':{'state':'removed','errorCode':0}}}}):
            with self.subTest(invalid=invalid):
                self.record['packages']=packages();self.record['packages'][APPS[0]]=invalid
                self.write('clean-removal-'+ID+'.json',self.record)
                result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
                self.assertTrue(self.runtime.exists())
                self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        for inventory in (None, {}, {**packages(),'foreign':{'state':'submitted'}}):
            self.record['packages']=inventory;self.write('clean-removal-'+ID+'.json',self.record)
            result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
            self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_same_boot_cannot_finish_even_with_current_absence(self):
        self.record['cleanup_boot_id']=self.record['cleanup_verified_boot_id']
        self.write('clean-removal-'+ID+'.json',self.record)
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_quiescent_same_boot_removal_runs_full_final_proof(self):
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        self.write('clean-removal-'+ID+'.json',self.record)
        result,reply=self.run_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')

    def test_restart_retry_rechecks_boot_for_blocked_same_boot_tail(self):
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        self.write('clean-removal-'+ID+'.json',self.record)
        process=self.base/'proc/123';process.mkdir()
        (process/'cmdline').write_bytes(b'/usr/bin/node\0-e\0unrelated inline worker\0')
        _,blocked=self.run_tail()
        self.assertEqual(blocked['cleanup_error'],'owned-process-still-used')
        self.assertEqual(blocked['process_guard'], 'interpreter-script-unverified')
        self.assertIs(blocked['restart_required'],True)
        self.assertTrue(self.runtime.exists())
        for stage in ('private-cleanup','package-removal','restart-required'):
            with self.subTest(stage=stage):
                self.record['stage']=stage
                self.write('clean-removal-'+ID+'.json',self.record)
                _,retry=self.run_tail(MODE='inspect')
                self.assertEqual(retry['state'],'coordinator-ready')

    def test_restart_retry_keeps_tail_after_retirement_has_started(self):
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        self.record['runtime_cleanup']['boot_retirement_started']=False
        self.write('clean-removal-'+ID+'.json',self.record)
        result,_=self.run_tail(FAIL_MEMBER='secret.py')
        self.assertNotEqual(result.returncode,0)
        self.assertTrue(self.runtime.exists())
        saved=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
        self.assertIs(saved['runtime_cleanup']['boot_retirement_started'],True)
        _,retry=self.run_tail(MODE='inspect')
        self.assertEqual(retry['state'],'tail-ready')

    def test_same_boot_permission_never_substitutes_for_process_absence(self):
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        self.write('clean-removal-'+ID+'.json',self.record)
        process=self.base/'proc/123';process.mkdir()
        (process/'cmdline').write_bytes(b'/media/developer/apps/usr/palm/applications/com.local.nativehome/relay\0')
        result,reply=self.run_tail()
        self.assertNotEqual(result.returncode,0)
        self.assertTrue(self.runtime.exists())
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_same_boot_missing_cmdline_preserves_runtime(self):
        self.record['cleanup_without_restart'] = True
        self.record.pop('cleanup_verified_boot_id')
        self.write('clean-removal-'+ID+'.json', self.record)
        (self.base/'proc/123').mkdir()
        result, reply = self.run_tail()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(reply['cleanup_error'], 'owned-process-still-used')
        self.assertEqual(reply['process_guard'], 'cmdline-unavailable')
        self.assertTrue(self.runtime.exists())

    def test_same_boot_renamed_helper_cannot_retire_runtime(self):
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        self.write('clean-removal-'+ID+'.json',self.record)
        process=self.base/'proc/123';process.mkdir()
        (process/'cmdline').write_bytes(b'com.local.nativehome\0\0')
        (process/'exe').symlink_to('/usr/bin/node')
        result,reply=self.run_tail()
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(reply['process_guard'], 'app-identity')
        self.assertTrue(self.runtime.exists())

    def test_same_boot_shell_with_delayed_owned_launch_cannot_retire_runtime(self):
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        self.write('clean-removal-'+ID+'.json',self.record)
        process=self.base/'proc/123';process.mkdir()
        (process/'cmdline').write_bytes(b'/bin/sh\0-c\0sleep 1; /usr/bin/node /media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/service.js\0')
        result,reply=self.run_tail()
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(reply['process_guard'], 'shell-reference')
        self.assertTrue(self.runtime.exists())
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def boot_directory(self):
        directory=self.base/'tmp/clean-your-tv-root-boot';directory.mkdir(mode=0o700)
        for name in ('session.lock','session.json','normal.json'):
            p=directory/name;p.write_text('{}');p.chmod(0o600)
        return directory

    def test_durable_boot_fact_survives_retired_python_and_later_tmp_clear(self):
        directory=self.boot_directory()
        result,reply=self.run_tail(FAIL_FINAL_READBACK='1')
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(self.runtime.exists());self.assertFalse(directory.exists())
        saved=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
        self.assertEqual(saved['stage'],'private-cleanup')
        (self.base/'proc/sys/kernel/random/boot_id').write_text('33333333-3333-3333-3333-333333333333')
        result,reply=self.run_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean');self.assertFalse(directory.exists())

    def test_exact_root_sticky_tmp_parent_allows_boot_directory_retirement(self):
        directory=self.boot_directory();(self.base/'tmp').chmod(0o1777)
        result,reply=self.run_tail(TMP_OWNER='0')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean');self.assertFalse(directory.exists())

    def test_sticky_parent_exception_rejects_foreign_uid_and_other_writable_modes(self):
        directory=self.boot_directory()
        for owner,mode in (('123456',0o1777),('0',0o777),('0',0o1775)):
            with self.subTest(owner=owner,mode=oct(mode)):
                (self.base/'tmp').chmod(mode)
                result,reply=self.run_tail(TMP_OWNER=owner)
                self.assertNotEqual(result.returncode,0)
                self.assertTrue(directory.exists())
                self.assertTrue((self.runtime/'bin/python3.13').is_file())

    def test_boot_preflight_preserves_same_boot_retry_boundary(self):
        self.boot_directory()
        (self.base/'tmp').chmod(0o777)
        self.record['cleanup_without_restart']=True
        self.record.pop('cleanup_verified_boot_id')
        for started in (None, False, True):
            with self.subTest(started=started):
                if started is not None:
                    self.record['runtime_cleanup']['boot_retirement_started']=started
                self.write('clean-removal-'+ID+'.json',self.record)
                _,reply=self.run_tail(TMP_OWNER='0')
                self.assertEqual(reply['cleanup_error'],'unsafe-cleanup-directory')
                self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
                saved=json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())
                self.assertIs(saved['runtime_cleanup'].get('boot_retirement_started'),started)
                self.assertEqual(saved['stage'],'private-cleanup')
                _,retry=self.run_tail(MODE='inspect')
                self.assertEqual(retry['state'],'tail-ready' if started else 'coordinator-ready')

    def test_volatile_session_waits_for_natural_purge_and_keeps_all_guards(self):
        boot = self.boot_directory()
        (self.base/'tmp').chmod(0o777)
        self.record['cleanup_without_restart'] = True
        self.record.pop('cleanup_verified_boot_id')
        self.record['runtime_cleanup'].update(boot_retirement_started=False, wait_for_volatile_boot=True)
        self.write('clean-removal-'+ID+'.json', self.record)
        _, reply = self.run_tail(MODE='inspect', TMP_OWNER='0')
        self.assertEqual(reply['state'], 'restart-required')
        self.assertTrue((self.runtime/'bin/python3.13').is_file())
        self.assertTrue(boot.exists())
        import shutil
        shutil.rmtree(boot)
        _, reply = self.run_tail(MODE='inspect', TMP_OWNER='0')
        self.assertEqual(reply['state'], 'tail-ready')
        result, reply = self.run_tail(TMP_OWNER='0')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_changed_reconnect_gate_cannot_cost_python_or_boot_session(self):
        boot=self.boot_directory()
        gate=self.base/'tmp'/('cytv-root-tail-'+'e'*32)
        gate.mkdir(mode=0o700)
        info=gate.stat()
        self.record['tail_stages']=[dict(path='/tmp/'+gate.name,dev=info.st_dev,ino=info.st_ino+1)]
        self.write('clean-removal-'+ID+'.json',self.record)
        _,reply=self.run_tail()
        self.assertEqual(reply['cleanup_error'],'cleanup-root-changed')
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        self.assertTrue((self.runtime/'bin/python3.13').is_file())
        self.assertTrue((boot/'session.json').is_file())

    def test_replaced_boot_session_after_preflight_is_never_retired(self):
        for change in ('created','replaced','file','moved'):
            with self.subTest(change=change):
                case=CleanupTail()
                case.setUp()
                self.addCleanup(case.doCleanups)
                if change!='created':
                    case.boot_directory()
                result,reply=case.run_tail(REPLACE_BOOT=change)
                self.assertNotEqual(result.returncode,0)
                if change=='moved':
                    self.assertEqual(reply['cleanup_error'],'cleanup-root-changed')
                    self.assertTrue((case.base/'tmp/clean-your-tv-root-boot-previous/session.json').is_file())
                else:
                    self.assertEqual((case.base/'tmp/clean-your-tv-root-boot/session.json').read_text(),'new session')
                case.assert_completion_pending_after_retirement()

    def test_boot_session_link_is_not_a_runtime_inventory_link(self):
        boot=self.boot_directory()
        (boot/'session.json').unlink()
        (boot/'session.json').symlink_to(self.runtime/'bin/python3.13')
        _,reply=self.run_tail()
        self.assertEqual(reply['cleanup_error'],'unsafe-cleanup-member')
        self.assertTrue((boot/'session.json').is_symlink())
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_interrupted_boot_retirement_resumes_without_python(self):
        boot=self.boot_directory()
        result,_=self.run_tail(FAIL_MEMBER='session.json')
        self.assertNotEqual(result.returncode,0)
        self.assertFalse(self.runtime.exists())
        self.assertTrue((boot/'session.json').is_file())
        _,retry=self.run_tail(MODE='inspect')
        self.assertEqual(retry['state'],'tail-ready')
        _,reply=self.run_tail()
        self.assertEqual(reply['stage'],'verified-clean')
        self.assertFalse(boot.exists())

    def test_other_sticky_parent_does_not_gain_tmp_exception(self):
        self.runtime.parent.chmod(0o1777)
        result,reply=self.run_tail()
        self.assertNotEqual(result.returncode,0)
        self.assertTrue((self.runtime/'bin/python3.13').is_file())
        self.assertEqual(reply.get('cleanup_error'),'unsafe-cleanup-member')

    def test_sticky_private_boot_leaf_does_not_gain_parent_exception(self):
        directory=self.boot_directory();directory.chmod(0o1777)
        result,reply=self.run_tail(TMP_OWNER='0')
        self.assertNotEqual(result.returncode,0)
        self.assertTrue((directory/'session.json').exists())

    def test_unknown_boot_directory_member_is_preserved(self):
        directory=self.boot_directory();(directory/'foreign').write_text('preserve')
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertTrue((self.runtime/'bin/python3.13').is_file())
        self.assertEqual(sorted(p.name for p in directory.iterdir()),['foreign','normal.json','session.json','session.lock'])

    def test_unsafe_boot_directory_and_hardlink_are_preserved(self):
        directory=self.boot_directory();foreign=self.base/'foreign-boot';foreign.write_text('preserve')
        os.link(foreign,directory/'extra-link')
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertEqual(foreign.read_text(),'preserve');self.assertTrue((directory/'session.json').exists())
        (directory/'extra-link').unlink();(directory/'session.json').unlink();os.link(foreign,directory/'session.json')
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertEqual(foreign.read_text(),'preserve');self.assertTrue((directory/'session.lock').exists())

    def test_boot_directory_symlink_never_follows_foreign_target(self):
        foreign=self.base/'foreign-boot';foreign.mkdir(mode=0o700)
        (foreign/'session.json').write_text('preserve')
        (self.base/'tmp/clean-your-tv-root-boot').symlink_to(foreign,target_is_directory=True)
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertEqual((foreign/'session.json').read_text(),'preserve')

    def test_missing_mixed_or_malformed_boot_fact_cannot_retire_runtime(self):
        baseline=self.record['cleanup_boot_id']
        for value in (None,baseline,'22222222-2222-2222-2222-222222222222',baseline+'extra',baseline+'\n'):
            self.record['cleanup_verified_boot_id']=value;self.write('clean-removal-'+ID+'.json',self.record)
            result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
            self.assertTrue(self.runtime.exists())
            self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_legacy_distinct_raw_boot_fact_remains_valid(self):
        self.record['cleanup_boot_id']='11111111-1111-1111-1111-111111111111'
        self.record['cleanup_verified_boot_id']='22222222-2222-2222-2222-222222222222'
        self.write('clean-removal-'+ID+'.json',self.record)
        result,reply=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)

    def test_resumed_cleanup_retires_unlisted_python_bytecode_cache(self):
        cache = self.runtime / 'lib/__pycache__'
        cache.mkdir(mode=0o700)
        (cache / 'secret.cpython-313.pyc').write_bytes(b'cache; never execute')
        (cache / 'secret.cpython-313.opt-1.pyc').write_bytes(b'optimized cache')
        result, reply = self.run_tail()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_resumed_cleanup_preserves_unknown_cache_members(self):
        cache = self.runtime / 'lib/__pycache__'
        cache.mkdir(mode=0o700)
        source = self.runtime / 'lib/secret.py'
        valid = cache / 'secret.cpython-313.pyc'
        valid.write_bytes(b'generated cache')
        unknown = cache / 'other.cpython-313.pyc'
        unknown.write_bytes(b'foreign file')
        result, reply = self.run_tail()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(reply['cleanup_error'], 'unknown-runtime-member')
        self.assertTrue(source.exists())
        self.assertTrue(valid.exists())
        self.assertTrue(unknown.exists())
        self.assertEqual(json.loads((self.base / 'mutations.json').read_text()), [])

    def test_changed_owned_runtime_bytes_are_removed_without_execution(self):
        (self.runtime/'lib/secret.py').write_text('changed old bytes; never execute')
        result,reply=self.run_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(self.runtime.exists())

    def test_shared_inventory_preserves_foreign_public_stage_at_final_tail(self):
        from cytv.no_root_cleanup import PRIVATE_CLEANUP_PROGRAM
        from cytv.package import ipk
        foreign=self.base/'media/developer/temp'/('cytv-'+'f'*32);foreign.mkdir(parents=True)
        package=foreign/'helper.ipk';package.write_bytes(ipk('org.foreign.app','1.0.0',{},architecture='arm'))
        shared=PRIVATE_CLEANUP_PROGRAM.replace('/media/developer',str(self.base/'media/developer')).replace('/var/luna-service2-dev',str(self.base/'var/luna-service2-dev'))
        shared=shared.replace('/var/lib',str(self.base/'var/lib')).replace('/var/webos-profile',str(self.base/'var/webos-profile')).replace('/proc/sys/kernel/random/boot_id',str(self.base/'proc/sys/kernel/random/boot_id'))
        source=self.base/'current-tail.js'
        injected,count=re.subn(r'\bvar\s+privateCleanupSource\s*=\s*null\s*;',lambda _: 'var privateCleanupSource='+json.dumps(shared)+';',SOURCE.read_text())
        self.assertEqual(count,1,'Expected one private cleanup source declaration')
        source.write_text(injected)
        harness=self.harness.read_text()
        # Only the shared current Node program executes normally; TV RPC stays simulated.
        marker='spawn:function(command,args,options){'
        self.assertIn(marker,harness)
        harness=harness.replace(marker,marker+'if(command==="/usr/bin/node")return require("child_process").spawn(process.execPath,args,options);',1)
        self.harness.write_text(harness)
        result=subprocess.run([os.environ.get('NODE8','node'),str(self.harness),str(self.base),str(source)],capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(package.exists());self.assertFalse(self.runtime.exists())

    def test_interruption_preserves_pending_and_resume_deletes_remaining_only(self):
        result,reply=self.run_tail(FAIL_MEMBER='secret.py')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(reply['reason'],'private-cleanup-incomplete')
        self.assertFalse((self.runtime/'bin/python3.13').exists())
        self.assertEqual(json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())['stage'],'private-cleanup')
        result,reply=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)
        calls=json.loads((self.base/'mutations.json').read_text())
        self.assertEqual([p for kind,p in calls if kind=='unlinkSync'],[str(self.runtime/'lib/secret.py')])

    def test_owned_runtime_symlink_is_unlinked_without_following_foreign_target(self):
        foreign=self.base/'foreign';foreign.write_text('keep foreign bytes')
        target=self.runtime/'lib/secret.py';target.unlink();target.symlink_to(foreign)
        result,reply=self.run_tail();self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(foreign.read_text(),'keep foreign bytes')
        self.assertFalse(self.runtime.exists())

    def test_foreign_similar_service_activities_do_not_block_tail(self):
        activities=[{'name':'com.cleanyourtv.recoveryprobe.boot','activityId':42,'callback':{'method':'luna://com.cleanyourtv.recoveryprobe.service/boot'}},
                    {'name':'foreign','activityId':43,'callback':{'method':'luna://com.cleanyourtv.root.preview.service.foreign/boot'}}]
        result,reply=self.run_tail(ACTIVITIES=json.dumps(activities))
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')

    def test_each_known_service_activity_and_reserved_recovery_name_block_tail(self):
        methods=['luna://'+app+('.renewal/' if app=='com.gathin.tvhome' else '.service/')+'unexpected' for app in APPS]
        activities=[{'name':'unexpected','activityId':7,'callback':{'method':method}} for method in methods]
        activities.append({'name':'com.cleanyourtv.root.preview.service.recovery','activityId':8,'callback':{'method':'luna://foreign.service/boot'}})
        for activity in activities:
            with self.subTest(activity=activity):
                result,reply=self.run_tail(ACTIVITIES=json.dumps([activity]))
                self.assertNotEqual(result.returncode,0)
                self.assert_completion_pending_after_retirement()

    def test_failure_exposes_only_known_guard_code(self):
        result,reply=self.run_tail(FOREIGN_ROUTE='1')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(reply.get('cleanup_error'),'route-changed')
        self.assertEqual(result.stderr,'CYTV_CLEAN_TAIL: route-changed\n')
        for private in ('sensitivecredential','ENOENT: private path /private/secret-key'):
            result,reply=self.run_tail(PRIVATE_ERROR=private)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(reply.get('cleanup_error'),'cleanup-readback-unavailable')
            self.assertEqual(reply.get('cleanup_readback'), {'check':'apps', 'reason':'client-start-failed'})
            self.assertNotIn(private,result.stdout+result.stderr)
            self.assertEqual(result.stderr,'CYTV_CLEAN_TAIL: cleanup-readback-unavailable\n')

    def test_changed_foreign_route_blocks_final_confirmation(self):
        result,reply=self.run_tail(FOREIGN_ROUTE='1')
        self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()

    def test_inspect_needs_no_runtime_or_mutation(self):
        result,reply=self.run_tail(MODE='inspect')
        self.assertEqual(reply['state'],'tail-ready')
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_inspect_reports_malformed_receipt_without_exposing_contents(self):
        receipt = self.state / ('clean-removal-' + ID + '.json')
        receipt.write_text('not JSON: PRIVATE')
        result, reply = self.run_tail(MODE='inspect')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(reply['cleanup_error'], 'malformed-cleanup-record')
        self.assertNotIn('PRIVATE', result.stdout + result.stderr)
        self.assertEqual(json.loads((self.base / 'mutations.json').read_text()), [])
        self.assertEqual(receipt.read_text(), 'not JSON: PRIVATE')

    def test_inspect_reports_unreadable_receipt(self):
        if os.geteuid() == 0:
            self.skipTest('Root can open a mode 000 file')
        receipt = self.state / ('clean-removal-' + ID + '.json')
        receipt.chmod(0)
        result, reply = self.run_tail(MODE='inspect')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(reply['cleanup_error'], 'cleanup-read-permission-denied')
        self.assertEqual(json.loads((self.base / 'mutations.json').read_text()), [])

    def test_inspect_reports_a_symlink_at_the_receipt_path(self):
        receipt = self.state / ('clean-removal-' + ID + '.json')
        receipt.unlink()
        receipt.symlink_to('PRIVATE')
        result, reply = self.run_tail(MODE='inspect')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(reply['cleanup_error'], 'unsafe-cleanup-path')
        self.assertNotIn('PRIVATE', result.stdout + result.stderr)
        self.assertEqual(json.loads((self.base / 'mutations.json').read_text()), [])
        self.assertTrue(receipt.is_symlink())

    def test_corrupt_schema_or_lease_never_retires_runtime(self):
        lease=json.loads((self.state/'operation.json').read_text())
        for change in ({'schema':None},{'id':'different'},{'owner':'product'},{'terminal':True},{'stage':'complete'},{'unknown':'value'}):
            with self.subTest(change=change):
                self.write('operation.json',{**lease,**change})
                result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
                self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        self.write('operation.json',lease)
        original=dict(self.record)
        for removal in (None,ID+'x',123):
            self.write('clean-removal-'+ID+'.json',{**original,'removal':removal})
            result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
            self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        self.record.pop('schema');self.write('clean-removal-'+ID+'.json',self.record)
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_verified_explicit_lg_rechecks_empty_chooser_without_rewriting_receipt(self):
        stock = 'com.webos.app.home'
        self.record.update(routes=[stock]*3, profileless_cleanup_eligible=True)
        name = 'clean-removal-'+ID+'.json'
        self.write(name, self.record)
        chooser = self.base/'media/developer/apps/usr/palm/applications/org.webosbrew.homechooser'
        chooser.mkdir(parents=True)
        mount = self.base/'proc/self/mountinfo'
        mount.parent.mkdir()
        mount.write_text('2 1 179:27 / /usr ro - squashfs /dev/mmcblk0p27 ro\n')
        def settings(home):
            return json.dumps({'returnValue': True, 'settings': {'defaultApps': {'home': home}}})
        profiles = dict(PROFILE_HOME=stock, IDLE_HOME=stock, IDLE_SUPPORTED='1')
        env = dict(profiles, SETTINGS_ERROR=settings(None))
        # Never change the destination while private cleanup is still running.
        self.assertNotEqual(self.run_tail(**env)[0].returncode, 0)
        result, reply = self.run_tail(SETTINGS_HOME=stock, **profiles)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        receipt = self.state/name
        before = receipt.read_bytes()
        for home in (None, ''):
            result, reply = self.run_tail(MODE='verify', SETTINGS_ERROR=settings(home), **profiles)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(reply['state'], 'verified-clean')
            self.assertEqual(receipt.read_bytes(), before)
            self.assertEqual(json.loads((self.base/'mutations.json').read_text()), [])
        for change in (dict(IDLE_SUPPORTED='0'), dict(PROFILE_HOME='other'), dict(IDLE_HOME='other'),
                       dict(SETTINGS_ERROR='', UNSET_SAM_HOME='1'), dict(SETTINGS_ERROR=settings('other'))):
            with self.subTest(change=change):
                self.assertNotEqual(self.run_tail(MODE='verify', **dict(env, **change))[0].returncode, 0)
        for change in (dict(profileless_cleanup_eligible=False), dict(routes=[stock, 'other', stock])):
            self.write(name, dict(json.loads(before), **change))
            self.assertNotEqual(self.run_tail(MODE='verify', **env)[0].returncode, 0)
        receipt.write_bytes(before)
        chooser.rmdir()
        self.assertNotEqual(self.run_tail(MODE='verify', **env)[0].returncode, 0)
        chooser.mkdir()
        original = mount.read_text()
        mount.write_text(original.replace(' /usr ', ' /usr/bin/com.webos.app.home '))
        self.assertNotEqual(self.run_tail(MODE='verify', **env)[0].returncode, 0)
        mount.write_text(original)
        choice = self.base/'var/lib/webosbrew/homechooser/home'
        deploy = self.base/'var/lib/clean-your-tv-root/deploy.json'
        for path in (choice, deploy.parent/'external-home.json', self.base/'var/webos-profile/override/clean-your-tv-root.json'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
            self.assertNotEqual(self.run_tail(MODE='verify', **env)[0].returncode, 0)
            path.unlink()
        # Match Python inspection when a retained Root directory has no marker.
        lock = deploy.parent/'provision.lock'
        lock.touch(mode=0o600)
        self.assertNotEqual(self.run_tail(MODE='verify', **env)[0].returncode, 0)
        lock.unlink()
        for stage in ('installed-recovery-only', 'cancellation-admitted'):
            deploy.write_text(json.dumps({'version': 1, 'app': APPS[0], 'stage': stage}))
            deploy.chmod(0o600)
            result, _ = self.run_tail(MODE='verify', **env)
            self.assertEqual(result.returncode == 0, stage == 'cancellation-admitted', result.stderr)
        self.assertEqual(receipt.read_bytes(), before)

    def test_chooser_null_tail_rechecks_stock_and_launcher(self):
        self.record.update(routes={'mode': 'chooser-stock'}, profileless_cleanup_eligible=True)
        self.check_chooser_tail()

    def test_chooser_profiles_tail_requires_both_stock_and_inactive_chooser(self):
        _, name, binding = self.no_root_successor_records()
        self.write(name, binding)
        self.write('routing-backup-'+ID+'.json', {})
        self.record.update(stage='private-cleanup', routes={'mode': 'chooser-profiles'},
                           profileless_cleanup_eligible=True)
        self.check_chooser_tail()

    def test_completed_no_root_bootstrap_empty_chooser(self):
        from installation import JOURNALS
        components = dict.fromkeys(JOURNALS)
        components['system-bootstrap'] = dict(phase='complete', edition='no-root', hardware_validated=False)
        lease = dict(schema=1, id=self.record['lease'], owner='system-bootstrap',
                     journal='bootstrap.json', stage='complete', terminal=True)
        self.record.update(stage='private-cleanup', routes={'mode': 'chooser-profiles'},
                           profileless_cleanup_eligible=True, fenced_components=components,
                           original=dict(lease=lease, request=None, submission=None, removal=None, components=components))
        backup = {'system-updater/'+name+'.json':'{}' for name in ('legacy-lockdown','registration','startup-hook')}
        self.write('routing-backup-'+ID+'.json', backup)
        self.check_chooser_tail('', backup)

    def no_root_ota_chooser(self, phase):
        from installation import JOURNALS
        components = dict.fromkeys(JOURNALS)
        components['system-bootstrap'] = dict(phase='complete', edition='no-root', hardware_validated=False)
        components['system-engine'] = dict(phase='complete', edition='no-root')
        components['system-update'] = dict(phase=phase, edition='no-root', homeResumePhase=phase)
        lease = dict(schema=1, id=self.record['lease'], owner='system-update',
                     journal='transaction.json', stage=phase, terminal=True)
        self.record.update(routes={'mode': 'chooser-profiles'}, profileless_cleanup_eligible=True,
                           fenced_components=dict(components),
                           original=dict(lease=lease, request=None, submission=None, removal=None, components=components))
        backup = {'system-updater/'+name+'.json':'{}' for name in ('legacy-lockdown','registration','startup-hook')}
        self.write('routing-backup-'+ID+'.json', backup)
        return backup

    def test_completed_no_root_ota_null_chooser(self):
        self.check_chooser_tail(None, self.no_root_ota_chooser('complete'))

    def test_rolled_back_no_root_ota_empty_chooser(self):
        self.check_chooser_tail('', self.no_root_ota_chooser('rolled-back'))

    def test_no_root_ota_chooser_requires_exact_owner_and_both_snapshots(self):
        self.no_root_ota_chooser('rolled-back')
        (self.base/'media/developer/apps/usr/palm/applications/org.webosbrew.homechooser').mkdir(parents=True)
        mount = self.base/'proc/self/mountinfo'
        mount.parent.mkdir()
        mount.write_text('2 1 179:27 / /usr ro - squashfs /dev/mmcblk0p27 ro\n')
        stock = 'com.webos.app.home'
        env = dict(SETTINGS_ERROR=json.dumps({'returnValue': True, 'settings': {'defaultApps': {'home': None}}}),
                   PROFILE_HOME=stock, IDLE_HOME=stock)
        original = self.record['original']
        update = original['components']['system-update']
        invalid = [
            (original['lease'], change) for change in (
                {'terminal': False}, {'owner': 'system-engine'}, {'stage': 'complete'},
                {'journal': 'bootstrap.json'}, {'id': 'e'*32}, {'extra': True})
        ]
        for snapshot in (original['components'], self.record['fenced_components']):
            invalid.extend((snapshot, change) for change in (
                {'system-engine': None}, {'system-engine': {'phase': 'complete'}},
                {'system-engine': {'phase': 'aborted', 'edition': 'no-root'}},
                {'system-engine': {'phase': 'complete', 'edition': 'root'}},
                {'system-engine': {'phase': 'complete', 'edition': 'no-root', 'extra': True}},
                {'system-bootstrap': None}, {'system-update': None},
                {'system-update': dict(update, edition='root')},
                {'system-update': dict(update, homeResumePhase='complete')},
                {'system-update': dict(update, extra=True)},
                {'root-update': {'phase': 'complete'}}, {'extra': None}))
        for mapping, change in invalid:
            with self.subTest(change=change, fenced=mapping is self.record['fenced_components']):
                with patch.dict(mapping, change):
                    self.write('clean-removal-'+ID+'.json', self.record)
                    result, _ = self.run_tail(**env)
                    self.assertNotEqual(result.returncode, 0)
                    self.assert_completion_pending_after_retirement()

    def check_chooser_tail(self, home=None, backup=None):
        self.write('clean-removal-'+ID+'.json', self.record)
        (self.base/'media/developer/apps/usr/palm/applications/org.webosbrew.homechooser').mkdir(parents=True)
        mount = self.base/'proc/self/mountinfo'
        mount.parent.mkdir()
        mount.write_text('2 1 179:27 / /usr ro - squashfs /dev/mmcblk0p27 ro\n')
        stock = 'com.webos.app.home'
        env = dict(SETTINGS_ERROR=json.dumps({'returnValue': True, 'settings': {'defaultApps': {'home': home}}}),
                   PROFILE_HOME=stock, IDLE_HOME=stock)
        choice = self.base/'var/lib/webosbrew/homechooser/home'
        choice.parent.mkdir(parents=True)
        choice.touch()
        self.assertNotEqual(self.run_tail(**env)[0].returncode, 0)
        choice.unlink()
        original = mount.read_text()
        mount.write_text(original.replace(' /usr ', ' /usr/bin/com.webos.app.home '))
        self.assertNotEqual(self.run_tail(**env)[0].returncode, 0)
        mount.write_text(original)
        if self.record['routes']['mode'] == 'chooser-profiles':
            self.write('routing-backup-'+ID+'.json', {'unexpected': 'evidence'})
            self.assertNotEqual(self.run_tail(**env)[0].returncode, 0)
            self.write('routing-backup-'+ID+'.json', backup or {})
        for change in (dict(IDLE_HOME='other'), dict(PROFILE_HOME='other'), dict(SETTINGS_ERROR='')):
            self.assertNotEqual(self.run_tail(**dict(env, **change))[0].returncode, 0)
        result, reply = self.run_tail(**env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')

    def test_stock_profile_tail_rechecks_unset_sam_home(self):
        self.record.update(routes={'mode': 'stock-profiles'}, profileless_cleanup_eligible=True,
            original={'lease': {'owner': 'clean-removal'}, 'request': None, 'submission': None, 'removal': None,
                      'components': dict.fromkeys(('deploy', 'root-bootstrap', 'root-update', 'system-bootstrap', 'system-update'))},
            fenced_components=dict.fromkeys(('deploy', 'root-bootstrap', 'root-update', 'system-bootstrap', 'system-update')))
        self.write('routing-backup-'+ID+'.json', {})
        self.write('clean-removal-'+ID+'.json', self.record)

        stock = 'com.webos.app.home'
        result, _ = self.run_tail(UNSET_SAM_HOME='1', PROFILE_HOME=stock)
        self.assertNotEqual(result.returncode, 0)
        self.assert_completion_pending_after_retirement()

        missing = json.dumps({'returnValue': False, 'category': 'general', 'method': 'getSystemSettings',
                              'errorText': 'There is no matched result from DB'})
        result, reply = self.run_tail(SETTINGS_ERROR=missing, PROFILE_HOME=stock, IDLE_HOME=stock)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')

    def test_stock_settings_tail_finishes_without_systemprofile(self):
        self.record['profileless_cleanup_eligible']=True
        self.record['routes']={'mode':'stock-settings','home':'com.webos.app.home'}
        self.write('clean-removal-'+ID+'.json',self.record)
        missing=json.dumps({'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: com.webos.service.systemprofile.'})
        result,reply=self.run_tail(MISSING_PROFILES='1',PROFILE_ERROR=missing,SETTINGS_HOME='com.webos.app.home')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_no_root_compositor_proof_requires_absent_settings_and_stock_route(self):
        _, _, vendor = self.compositor_record()
        journals = dict.fromkeys(('deploy', 'root-bootstrap', 'root-update', 'system-bootstrap',
                                 'system-engine', 'system-update'))
        self.record.update(stage='original-writers-fenced', routes=None,
            original={'lease': {'owner': 'clean-removal'}, 'request': None, 'submission': None,
                      'removal': None, 'components': journals}, fenced_components=journals)
        self.write('clean-removal-'+ID+'.json', self.record)
        settings_error = {'returnValue': False, 'errorText': 'There is no matched result from DB'}
        profiles_error = {'returnValue': False, 'errorCode': -1,
                          'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
        environment = dict(NO_SYNC='1', SYSTEM_DEVICE='1', SETTINGS_ERROR=json.dumps(settings_error),
                           MISSING_PROFILES='1', PROFILE_ERROR=json.dumps(profiles_error))
        foreign_filter = {'file': '/foreign.js', 'handler': 'foreign'}
        stock_filter = {'file': '/usr/lib/qml/KeyFilters/systemUi.js', 'handler': 'handleSystemKeys'}
        for changes in ({'SETTINGS_ERROR': '', 'SETTINGS_HOME': 'com.webos.app.home'},
                        {'SETTINGS_ERROR': json.dumps(dict(settings_error, errorCode=-1))},
                        {'SETTINGS_ERROR': json.dumps(dict(settings_error, errorText='Permission denied'))},
                        {'FILTER_CHAIN': json.dumps([stock_filter, foreign_filter])},
                        {'MISSING_PROFILES': ''}):
            with self.subTest(changes=changes):
                result, _ = self.run_tail(MODE='capture-stock-proof', **(environment | changes))
                self.assertNotEqual(result.returncode, 0)
        result, reply = self.run_tail(MODE='capture-stock-proof', **environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(reply['routes']['settings_absent'])
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()), [])
        self.record.update(stage='private-cleanup', routes=reply['routes'])
        self.write('clean-removal-'+ID+'.json', self.record)
        vendor_bytes = vendor.read_bytes()
        vendor.write_text('function invalid() {}')
        result, _ = self.run_tail(MODE='stock-proof', **environment)
        self.assertNotEqual(result.returncode, 0)
        vendor.write_bytes(vendor_bytes)
        result, reply = self.run_tail(**environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')

    def no_root_successor_records(self):
        journals = dict.fromkeys(('deploy', 'root-bootstrap', 'root-update', 'system-bootstrap',
                                 'system-engine', 'system-update'))
        journals['deploy'] = {'version': 1, 'app': 'com.cleanyourtv.root.preview',
                              'stage': 'cancellation-admitted'}
        root = self.base/'var/lib/clean-your-tv-root'
        root.mkdir(mode=0o700)
        marker = root/'deploy.json'
        marker.write_text(json.dumps(journals['deploy']))
        marker.chmod(0o600)
        (root/'provision.lock').touch(mode=0o600)
        successor, predecessor, lease = '1'*32, '2'*32, self.record['lease']
        first_lease, fence, removal = '3'*32, '4'*32, '5'*32
        original_lease = dict(schema=1, id=lease, owner='no-root', journal='no-root-'+successor+'.json',
                              stage='reserved', terminal=False)
        self.record.update(stage='original-writers-fenced', routes=None,
            original={'lease': original_lease, 'request': None, 'submission': None,
                      'removal': None, 'components': journals}, fenced_components=journals)
        self.write('clean-removal-'+ID+'.json', self.record)
        self.write('clean-removal-'+predecessor+'.json', dict(schema=1, protocol='clean-removal-v1',
            operation=predecessor, removal=removal, lease=first_lease, final_original_lease=first_lease,
            final_fence=fence, stage='verified-clean', state='complete', current=True,
            result={'verified_clean': True, 'private_cleanup_verified': True}))
        binding = dict(schema=1, protocol='no-root-root-handoff-v1', operation=successor, lease=lease,
            plan_sha256='a'*64, source_sha256='b'*64, effects_started=True, completed=True,
            predecessor={'operation': predecessor, 'removal': removal, 'lease': fence})
        return root, original_lease['journal'], binding

    def prepare_no_root_successor_cleanup(self):
        self.compositor_record()
        root, name, binding = self.no_root_successor_records()
        settings_error = {'returnValue': False, 'errorText': 'There is no matched result from DB'}
        profiles_error = {'returnValue': False, 'errorCode': -1,
                          'errorText': 'Service does not exist: com.webos.service.systemprofile.'}
        env = dict(NO_SYNC='1', SYSTEM_DEVICE='1', SETTINGS_ERROR=json.dumps(settings_error),
                   MISSING_PROFILES='1', PROFILE_ERROR=json.dumps(profiles_error))
        self.write(name, {**binding, 'completed': False})
        result, _ = self.run_tail(MODE='capture-stock-proof', **env)
        self.assertNotEqual(result.returncode, 0)
        self.write(name, binding)
        foreign = root/'foreign-state'
        foreign.touch()
        result, _ = self.run_tail(MODE='capture-stock-proof', **env)
        self.assertNotEqual(result.returncode, 0)
        foreign.unlink()
        result, reply = self.run_tail(MODE='capture-stock-proof', **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()), [])
        self.record.update(stage='private-cleanup', routes=reply['routes'])
        self.write('clean-removal-'+ID+'.json', self.record)
        return env

    def test_stock_compositor_accepts_only_verified_no_root_successor(self):
        env = self.prepare_no_root_successor_cleanup()
        result, reply = self.run_tail(**env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        result, reply = self.run_tail(MODE='verify', **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['state'], 'verified-clean')

    def test_verified_no_root_removal_allows_only_explicit_lg_home_after_missing_setting(self):
        env = self.prepare_no_root_successor_cleanup()
        stock = dict(env, SETTINGS_ERROR='', SETTINGS_HOME='com.webos.app.home')
        # A change during cleanup must not help complete or capture the original proof.
        result, reply = self.run_tail(MODE='stock-proof', **stock)
        self.assertEqual(reply.get('cleanup_error'), 'route-changed')
        result, reply = self.run_tail(**env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        receipt = self.state/('clean-removal-'+ID+'.json')
        original = receipt.read_bytes()
        for defaults in ({}, {'home': None}, {'home': 'third.party.home'}, {'home': 'com.webos.app.home '},
                         {'home': 'com.webos.app.home', 'other': 'another.app'}):
            with self.subTest(defaults=defaults):
                settings = json.dumps({'returnValue': True, 'settings': {'defaultApps': defaults}})
                result, reply = self.run_tail(MODE='stock-proof', **dict(stock, SETTINGS_ERROR=settings))
                self.assertEqual(reply.get('cleanup_error'), 'route-changed')
        result, reply = self.run_tail(MODE='stock-proof', **stock)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['routes'], self.record['routes'])
        self.assertEqual(receipt.read_bytes(), original)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()), [])
        result, reply = self.run_tail(MODE='stock-proof', FILTER_CHAIN='[]', **stock)
        self.assertEqual(reply.get('cleanup_error'), 'route-changed')
        result, reply = self.run_tail(MODE='stock-proof', **dict(stock, MISSING_PROFILES=''))
        self.assertEqual(reply.get('cleanup_error'), 'route-changed')
        choice = self.base/'var/lib/webosbrew/homechooser/home'
        choice.parent.mkdir(parents=True)
        choice.write_text('third.party.home')
        result, reply = self.run_tail(MODE='stock-proof', **stock)
        self.assertEqual(reply.get('cleanup_error'), 'route-changed')
        self.assertEqual(choice.read_text(), 'third.party.home')
        self.assertEqual(receipt.read_bytes(), original)

    def compositor_record(self):
        self.record['profileless_cleanup_eligible']=True
        home=self.base/'usr/bin/com.webos.app.home';home.parent.mkdir(parents=True)
        home.write_bytes(b'\x7fELF\x01\x01\x01'+b'\0'*11+b'\x28\0'+b'\0'*32);home.chmod(0o700)
        appinfo=self.base/'usr/palm/applications/com.webos.app.home/appinfo.json'
        appinfo.parent.mkdir(parents=True);appinfo.write_text(json.dumps({'id':'com.webos.app.home','type':'native','main':'/usr/bin/com.webos.app.home'}))
        vendor=self.base/'usr/lib/qml/KeyFilters/systemUi.js';vendor.parent.mkdir(parents=True)
        vendor.write_text('function handleSystemKeys() { return Qt.Key_Super_L; }')
        (self.base/'proc/self').mkdir();(self.base/'proc/self/mountinfo').write_text('2 1 179:27 / /usr ro,relatime - squashfs /dev/mmcblk0p27 ro\n')
        self.record['routes']={'mode':'stock-compositor','target':{'dev':45851,'ino':home.stat().st_ino,'size':home.stat().st_size},'target_sha256':hashlib.sha256(home.read_bytes()).hexdigest()}
        self.write('routing-backup-'+ID+'.json',{})
        self.write('clean-removal-'+ID+'.json',self.record)
        return home,appinfo,vendor

    def compositor_tail(self,**env):
        return self.run_tail(NO_SYNC='1',SYSTEM_DEVICE='1',NO_HOME_APIS='1',MISSING_PROFILES='1',
            PROFILE_ERROR=json.dumps({'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: com.webos.service.systemprofile.'}),**env)

    def restored_native_record(self, schema=1):
        self.compositor_record()
        raw='{"schema":'+str(schema)+',"backend":"c1-native-gate","experimental":true}'
        self.record['profileless_cleanup_eligible']=False
        self.record['native_restored_sha256']=hashlib.sha256(raw.encode()).hexdigest()
        self.native_backup={'home-backend.json':raw}
        self.native_backup.update({'c1-gate/active':'original inverse'} if schema==1 else
            {'c1-keyfilter/ownership.json':'original ownership','c1-keyfilter/pending.json':'original inverse'})
        self.write('routing-backup-'+ID+'.json',self.native_backup)
        self.write('clean-removal-'+ID+'.json',self.record)

    def check_restored_native_tail(self, schema):
        self.restored_native_record(schema=schema)
        result,reply=self.compositor_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')
        self.assertFalse(self.runtime.exists())
        self.assertEqual(json.loads((self.state/('routing-backup-'+ID+'.json')).read_text()),self.native_backup)

    def test_restored_native_tail_keeps_inverse_without_home_settings(self):
        self.check_restored_native_tail(1)

    def test_restored_schema2_tail_keeps_inverse_without_home_settings(self):
        self.check_restored_native_tail(2)

    def test_restored_schema3_tail_keeps_inverse_without_home_settings(self):
        self.check_restored_native_tail(3)

    def test_restored_schema4_tail_requires_current_stock_qml_and_bound_compositor(self):
        self.restored_native_record(schema=4)
        path=self.base/'usr/bin'
        home=path/'surface-manager-starfish'
        (path/'com.webos.app.home').rename(home)
        (self.base/'usr/palm/applications/com.webos.app.home/appinfo.json').unlink()
        home.write_bytes(home.read_bytes()+b'LSM_MAIN_QML\0qrc:///main.qml\0')
        proof=self.record['routes']
        proof['embedded_qml']=True
        proof['target']['size']=home.stat().st_size
        proof['target_sha256']=hashlib.sha256(home.read_bytes()).hexdigest()
        raw=json.dumps(dict(schema=4,backend='c1-native-gate',experimental=True,
            routing='compositor-keyfilter-v1',admission=dict(target=proof['target'],target_sha256=proof['target_sha256'])))
        self.record['native_restored_sha256']=hashlib.sha256(raw.encode()).hexdigest()
        self.native_backup['home-backend.json']=raw
        self.write('routing-backup-'+ID+'.json',self.native_backup)
        self.write('clean-removal-'+ID+'.json',self.record)
        proc=self.base/'proc/4321'
        proc.mkdir()
        (proc/'exe').symlink_to('/usr/bin/surface-manager-starfish')
        (proc/'stat').write_text('4321 (surface-manager) S '+'0 '*18+'1234 0')
        (proc/'cmdline').write_bytes(b'/usr/bin/surface-manager-starfish\0')
        for value in (b'LSM_MAIN_QML=file:///other.qml\0',b'LSM_MAIN_QML=\0LSM_MAIN_QML=\0'):
            (proc/'environ').write_bytes(value)
            result,_=self.compositor_tail(MODE='stock-proof')
            self.assertNotEqual(result.returncode,0)
        (proc/'environ').write_bytes(b'LSM_MAIN_QML=qrc:///main.qml\0')
        result,reply=self.compositor_tail(FILTER_CHAIN='[]')
        self.assertEqual(result.returncode,0,(result.stderr,reply))
        self.assertEqual(reply['stage'],'verified-clean')

    def test_restored_schema5_tail_uses_stock_ribbon_without_native_home(self):
        self.restored_native_record(schema=5)
        path = self.base/'usr/bin'
        (path/'com.webos.app.home').rename(path/'surface-manager-starfish')
        (self.base/'usr/palm/applications/com.webos.app.home/appinfo.json').unlink()
        vendor = self.base/'usr/lib/qml/KeyFilters/systemUi.js'
        digest = hashlib.sha256(vendor.read_bytes()).hexdigest()
        # Substitute only the immutable fixture byte pins. The production tail
        # still inspects real files, the recovered inverse and the current chain.
        source = self.base/'w18-tail.js'
        source.write_text(SOURCE.read_text()
            .replace('5b1ff581d4d3ed82630b8eed784739fbc23bbc68eaf71e219fcdd4b49e0e0d07',
                     self.record['routes']['target_sha256'])
            .replace('a28d9fee1256258b56727dd3827c3925c07badbb51349a8c1a8189fdfbbb1279', digest))
        stock = vendor.read_bytes()
        vendor.write_bytes(stock + b'\n')
        result, _ = self.compositor_tail(source=source, MODE='stock-proof')
        self.assertNotEqual(result.returncode, 0)
        vendor.write_bytes(stock)
        result, reply = self.compositor_tail(source=source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')

    def test_native_restoration_cannot_be_reinterpreted_as_never_applied(self):
        self.restored_native_record()
        self.record.update(profileless_cleanup_eligible=True,routing_never_applied=True,
            fenced_components={'deploy':{'stage':'install-observed'}},routes={'mode':'never-applied'})
        self.write('clean-removal-'+ID+'.json',self.record)
        result,_=self.compositor_tail()
        self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()

    def test_restored_native_tail_refuses_unbound_inverse_or_live_routing(self):
        self.restored_native_record()
        for damage in ('missing-proof','wrong-hash','profile-backup','opposite-backend','live-native','live-profile'):
            with self.subTest(damage=damage):
                record=dict(self.record);backup=dict(self.native_backup);marker=None
                if damage=='missing-proof':record.pop('native_restored_sha256')
                if damage=='wrong-hash':record['native_restored_sha256']='f'*64
                if damage=='profile-backup':backup['persistent-intent.json']='{}'
                if damage=='opposite-backend':backup['c1-keyfilter/pending.json']='{}'
                if damage.startswith('live-'):
                    marker=self.base/'var/lib/clean-your-tv-root'/('home-backend.json' if damage=='live-native' else 'persistent-intent.json')
                    marker.parent.mkdir(exist_ok=True);marker.write_text('{}')
                self.write('clean-removal-'+ID+'.json',record)
                self.write('routing-backup-'+ID+'.json',backup)
                result,_=self.compositor_tail()
                self.assertNotEqual(result.returncode,0)
                self.assert_completion_pending_after_retirement()
                if marker:marker.unlink()

    def bsp_mounts(self):
        self.restored_native_record()
        (self.base/'overlay/bsppart/bsp/usr').mkdir(parents=True)
        root = '1 0 179:27 / / ro - squashfs /dev/root ro\n'
        bsp = '3 1 179:29 / /overlay/bsppart ro - squashfs /dev/mmcblk0p29 ro\n'
        overlay = '2 1 0:290 / /usr rw - overlay overlay ro,lowerdir=/overlay/bsppart/bsp/usr:/usr\n'
        return self.base/'proc/self/mountinfo', root, bsp, overlay

    def test_restored_native_bsp_overlay_finishes_cleanup(self):
        mount, root, bsp, overlay = self.bsp_mounts()
        mount.write_text(root + overlay + bsp)
        result, reply = self.compositor_tail(BSP_DEVICE=str(179*256+29))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertFalse(self.runtime.exists())
        self.assertEqual(json.loads((self.state/('routing-backup-'+ID+'.json')).read_text()), self.native_backup)

    def test_anonymous_lower_home_finishes_bsp_cleanup_without_shadow(self):
        mount, root, bsp, overlay = self.bsp_mounts()
        mount.write_text(root + overlay + bsp)
        self.record['routes']['target']['dev'] = 45
        self.write('clean-removal-'+ID+'.json', self.record)
        result, reply = self.compositor_tail(BSP_DEVICE=str(179*256+29), HOME_DEVICE='45')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_anonymous_lower_home_finishes_with_existing_bsp_bin(self):
        mount, root, bsp, overlay = self.bsp_mounts()
        (self.base/'overlay/bsppart/bsp/usr/bin').mkdir()
        mount.write_text(root + overlay + bsp)
        self.record['routes']['target']['dev'] = 45
        self.write('clean-removal-'+ID+'.json', self.record)
        result, reply = self.compositor_tail(BSP_DEVICE=str(179*256+29), HOME_DEVICE='45')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_anonymous_lower_home_refuses_shadow_symlink_and_nested_mount(self):
        mount, root, bsp, overlay = self.bsp_mounts()
        lower_bin = self.base/'overlay/bsppart/bsp/usr/bin'
        for damage in ('shadow', 'symlink', 'bin-mount', 'home-mount', 'overlay-device', 'foreign-device'):
            with self.subTest(damage=damage):
                if damage == 'shadow':
                    lower_bin.mkdir()
                    (lower_bin/'com.webos.app.home').write_bytes(b'foreign')
                elif damage == 'symlink':
                    lower_bin.symlink_to(self.base/'usr/bin', target_is_directory=True)
                extra = ''
                if damage in ('bin-mount', 'home-mount'):
                    target = '/overlay/bsppart/bsp/usr/bin'
                    if damage == 'home-mount':
                        target += '/com.webos.app.home'
                    extra = f'4 3 0:2 / {target} ro - tmpfs tmpfs ro\n'
                mount.write_text(root + overlay + bsp + extra)
                device = '1048610' if damage == 'overlay-device' else str(179*256+30) if damage == 'foreign-device' else '45'
                self.record['routes']['target']['dev'] = int(device)
                self.write('clean-removal-'+ID+'.json', self.record)
                result, _ = self.compositor_tail(BSP_DEVICE=str(179*256+29), HOME_DEVICE=device)
                self.assertNotEqual(result.returncode, 0)
                self.assert_completion_pending_after_retirement()
                if damage == 'shadow':
                    (lower_bin/'com.webos.app.home').unlink()
                    lower_bin.rmdir()
                elif damage == 'symlink':
                    lower_bin.unlink()

    def test_failed_native_handoff_without_deploy_journal_finalizes_on_bsp(self):
        self.compositor_record()
        (self.base/'overlay/bsppart/bsp/usr').mkdir(parents=True)
        (self.base/'proc/self/mountinfo').write_text(
            '1 0 179:27 / / ro - squashfs /dev/root ro\n'
            '3 1 179:29 / /overlay/bsppart ro - squashfs /dev/mmcblk0p29 ro\n'
            '2 1 0:290 / /usr rw - overlay overlay ro,lowerdir=/overlay/bsppart/bsp/usr:/usr\n')
        self.record['original'] = {
            'operation': ID,
            'request': {'stage': 'root-deploy', 'state': 'recovery_required',
                        'home_changed': False, 'clean_predecessor': 'c' * 32},
            'components': {'deploy': None},
        }
        self.write('clean-removal-'+ID+'.json', self.record)
        result, reply = self.compositor_tail(BSP_DEVICE=str(179*256+29))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertFalse(self.runtime.exists())
        result, reply = self.compositor_tail(MODE='stock-proof', BSP_DEVICE=str(179*256+29))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['routes'], self.record['routes'])

    def test_native_bsp_overlay_rejects_unverified_layout_at_final_confirmation(self):
        mount, root, bsp, overlay = self.bsp_mounts()
        device = str(179*256+29)
        cases = (
            (root + overlay, device),
            (root + overlay + bsp, str(179*256+30)),
            (root + overlay + bsp.replace('ro - squashfs', 'rw - squashfs'), device),
            (root + overlay.replace(':/usr', ':/usr,upperdir=/foreign'), device),
            (root + overlay.replace(':/usr', ':/usr,datadir+=/foreign'), device),
            (root + overlay + bsp + '4 3 0:2 / /overlay/bsppart/bsp ro - tmpfs tmpfs ro\n', device),
            (root + overlay + bsp + '4 2 0:2 / /usr/bin ro - tmpfs tmpfs ro\n', device),
            (root + overlay + bsp + overlay.replace('2 1 ', '5 1 '), device),
        )
        for layout, bsp_device in cases:
            with self.subTest(layout=layout, device=bsp_device):
                mount.write_text(layout)
                result, _ = self.compositor_tail(BSP_DEVICE=bsp_device)
                self.assertNotEqual(result.returncode, 0)
                self.assert_completion_pending_after_retirement()

    def test_current_stock_compositor_tail_finishes_without_home_settings(self):
        self.compositor_record()
        result,reply=self.compositor_tail()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_compositor_tail_preserves_unrelated_filter_entries(self):
        self.compositor_record()
        foreign = self.base/'var/lib/glasshouse/remotekeys-filter.js'
        foreign.parent.mkdir()
        foreign.write_text('third-party filter')
        chain = [
            {'file':'/var/lib/glasshouse/remotekeys-filter.js','handler':'handleGlasshouseKeys'},
            {'file':'/usr/lib/qml/KeyFilters/systemUi.js','handler':'handleSystemKeys'},
            {'file':'/media/developer/another-launcher/filter.js','handler':'handleSystemKeys','extra':{'enabled':True}},
        ]
        for stale in (
            {'file':'/var/lib/clean-your-tv-root/runtime/c1-home-filter.js','handler':'cytvC1HomeKey'},
            {'file':'/var/lib/other/../clean-your-tv-root/private.js','handler':'other'},
            {'file':'/foreign.js','handler':'cytvC1HomeKey'},
            {'file':'/media/developer/apps/usr/palm/services/com.cleanyourtv.root.preview.service/filter.js','handler':'foreign'},
            chain[1],
        ):
            with self.subTest(stale=stale):
                result, _ = self.compositor_tail(FILTER_CHAIN=json.dumps(chain + [stale]))
                self.assertNotEqual(result.returncode, 0)
                self.assert_completion_pending_after_retirement()
        result, reply = self.compositor_tail(FILTER_CHAIN=json.dumps(chain))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(reply['stage'], 'verified-clean')
        self.assertEqual(foreign.read_text(), 'third-party filter')

    def test_stock_proof_reports_all_present_home_paths_including_broken_link(self):
        self.compositor_record()
        paths = ['/media/developer/cleanyourtv', '/var/lib/luma-home', '/var/lib/webosbrew/homechooser']
        for name in paths:
            path = self.base / name.lstrip('/')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to('private-missing-target')
        result, reply = self.compositor_tail(MODE='stock-proof')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(reply['cleanup_error'], 'route-changed')
        self.assertEqual(reply.get('home_conflict_paths'), paths)
        self.assertNotIn('private-missing-target', result.stdout)
        self.assertEqual(json.loads((self.base / 'mutations.json').read_text()), [])

    def test_stock_compositor_read_only_recheck_refuses_new_foreign_home_state(self):
        self.compositor_record()
        result,reply=self.compositor_tail(MODE='stock-proof')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['routes'],self.record['routes'])
        self.assertTrue(self.runtime.exists())
        for name,raw in (('var/lib/luma-home',None),('home/root/.config/lginputhook/keybinds.json','{"773":{}}')):
            with self.subTest(path=name):
                path=self.base/name;path.parent.mkdir(parents=True,exist_ok=True)
                if raw is None:path.mkdir()
                else:path.write_text(raw)
                result,_=self.compositor_tail(MODE='stock-proof')
                self.assertNotEqual(result.returncode,0)
                self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
                if path.is_dir():path.rmdir()
                else:path.unlink()

    def test_stock_compositor_tail_refuses_changed_identity_chain_mount_or_evidence(self):
        home,appinfo,vendor=self.compositor_record()
        mount=self.base/'proc/self/mountinfo';stock=mount.read_text()
        for change in ('binary','manifest','vendor','mount','stack','backup','live','chain'):
            with self.subTest(change=change):
                original=home.read_bytes(),appinfo.read_bytes(),vendor.read_bytes()
                if change=='binary':home.write_bytes(original[0]+b'changed')
                if change=='manifest':appinfo.write_text('{}')
                if change=='vendor':vendor.write_text('unknown vendor contract')
                if change=='mount':mount.write_text(stock.replace('squashfs','tmpfs'))
                if change=='stack':mount.write_text(stock+'3 2 179:27 /bin /usr/bin ro - squashfs /dev/mmcblk0p27 ro\n')
                if change=='backup':self.write('routing-backup-'+ID+'.json',{'profile-trial.json':'{}'})
                marker=self.base/'var/lib/clean-your-tv-root/persistent-intent.json'
                if change=='live':marker.parent.mkdir(exist_ok=True);marker.write_text('{}')
                result,_=self.compositor_tail(**({'FILTER_CHAIN':'[{"file":"/foreign/home.js","handler":"home"}]'} if change=='chain' else {}))
                self.assertNotEqual(result.returncode,0)
                self.assert_completion_pending_after_retirement()
                home.write_bytes(original[0]);appinfo.write_bytes(original[1]);vendor.write_bytes(original[2]);mount.write_text(stock)
                self.write('routing-backup-'+ID+'.json',{})
                if marker.exists():marker.unlink();marker.parent.rmdir()

    def test_stock_settings_tail_requires_exact_missing_service_and_stock_readback(self):
        self.record['profileless_cleanup_eligible']=True
        self.record['routes']={'mode':'stock-settings','home':'com.webos.app.home'}
        self.write('clean-removal-'+ID+'.json',self.record)
        for reply in ({'returnValue':False,'errorCode':-1,'errorText':'Permission denied'},
                      {'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: another.service.'},
                      {'returnValue':False,'errorCode':True,'errorText':'Service does not exist: com.webos.service.systemprofile.'},
                      {'returnValue':False}, {'errorCode':-1}, [],
                      {'returnValue':True}, {'returnValue':True,'profiles':None},
                      {'returnValue':True,'profiles':{}}):
            with self.subTest(reply=reply):
                result,_=self.run_tail(MISSING_PROFILES='1',PROFILE_ERROR=json.dumps(reply),SETTINGS_HOME='com.webos.app.home')
                self.assertNotEqual(result.returncode,0)
                self.assert_completion_pending_after_retirement()
        missing=json.dumps({'returnValue':False,'errorCode':-1,'errorText':'Service does not exist: com.webos.service.systemprofile.'})
        result,_=self.run_tail(MISSING_PROFILES='1',PROFILE_ERROR=missing,SETTINGS_HOME='third.party.home')
        self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()
        # A service appearing later cannot silently change the selected contract.
        result,_=self.run_tail(SETTINGS_HOME='com.webos.app.home')
        self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()
        self.record.pop('profileless_cleanup_eligible')
        self.write('clean-removal-'+ID+'.json',self.record)
        result,_=self.run_tail(MISSING_PROFILES='1',PROFILE_ERROR=missing,SETTINGS_HOME='com.webos.app.home')
        self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()

    def untouched_record(self):
        self.record.update(routing_never_applied=True,profileless_cleanup_eligible=True,
            fenced_components={'deploy':{'stage':'install-observed'}},routes={'mode':'never-applied'})
        self.write('routing-backup-'+ID+'.json',{})
        self.write('clean-removal-'+ID+'.json',self.record)

    def test_untouched_home_tail_finishes_without_home_apis(self):
        self.untouched_record()
        result,reply=self.run_tail(NO_HOME_APIS='1',MISSING_PROFILES='1')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')
        self.assertFalse(self.runtime.exists())

    def test_untouched_home_tail_refuses_missing_or_contradictory_proof(self):
        for evidence in ('backup','missing-backup','phase','eligibility','live'):
            with self.subTest(evidence=evidence):
                self.untouched_record()
                marker=None
                if evidence=='backup':self.write('routing-backup-'+ID+'.json',{'profile-trial.json':'{}'})
                if evidence=='missing-backup':(self.state/('routing-backup-'+ID+'.json')).unlink()
                if evidence=='phase':self.record['fenced_components']['deploy']['stage']='installed-recovery-only'
                if evidence=='eligibility':self.record['profileless_cleanup_eligible']=False
                if evidence=='live':
                    marker=self.base/'var/lib/clean-your-tv-root/persistent-intent.json'
                    marker.parent.mkdir(exist_ok=True);marker.write_text('{}')
                self.write('clean-removal-'+ID+'.json',self.record)
                result,reply=self.run_tail(NO_HOME_APIS='1')
                self.assertNotEqual(result.returncode,0)
                self.assert_completion_pending_after_retirement()
                if marker:marker.unlink();marker.parent.rmdir()

    def test_only_recorded_never_applied_routing_allows_missing_profile_interface(self):
        result,reply=self.run_tail(MISSING_PROFILES='1');self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()
        self.record['routing_never_applied']=True
        self.record['routes']={'mode':'never-applied','home':'third.party.home'}
        self.write('clean-removal-'+ID+'.json',self.record)
        result,reply=self.run_tail(MISSING_PROFILES='1');self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(reply['stage'],'verified-clean')

    def test_absent_package_with_live_helper_or_owned_private_file_is_not_clean(self):
        process=self.base/'proc/123';process.mkdir()
        (process/'cmdline').write_bytes(b'/media/developer/apps/usr/palm/applications/com.local.nativehome/relay\0')
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])

    def test_exact_service_directory_and_home_renewal_are_live_writers(self):
        process=self.base/'proc/456';process.mkdir()
        for service in ('com.local.nativehome.service','com.gathin.tvhome.renewal'):
            with self.subTest(service=service):
                (process/'cmdline').write_bytes(('/usr/bin/node\0/usr/palm/services/jsservicelauncher/bootstrap-node.js\0/media/developer/apps/usr/palm/services/'+service+'\0').encode())
                result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
                self.assertEqual(json.loads((self.base/'mutations.json').read_text()),[])
        (process/'cmdline').unlink();process.rmdir()
        state=self.base/'var/lib/clean-your-tv-root';state.mkdir()
        (state/'ssap.json').write_text('private')
        result,reply=self.run_tail();self.assertNotEqual(result.returncode,0)
        self.assert_completion_pending_after_retirement()

    @unittest.skipUnless(os.environ.get('CYTV_REAL_PROC_FD')=='1','requires real Linux /proc directory descriptors')
    def test_directory_replacement_cannot_redirect_pinned_deletions(self):
        result,reply=self.run_tail(SWAP_RUNTIME='1')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual((self.runtime/'foreign').read_text(),'preserve replacement')
        self.assertEqual(json.loads((self.state/('clean-removal-'+ID+'.json')).read_text())['stage'],'private-cleanup')
