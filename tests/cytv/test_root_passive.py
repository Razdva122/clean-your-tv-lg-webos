"""Passive original-operation selection with actual files and read-only Node APIs."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from cytv import root_passive


def private_receipt(package):
    app = 'com.cleanyourtv.root.preview'
    private = '/var/lib/clean-your-tv-installer/cytv-root-install-'+'a'*64+'/package.ipk'
    events = [dict(id=app, statusValue=code, details=dict(ipkFile=private,
              packageId='' if code==35 else app, state='installed' if code==30 else 'ipk parsing'))
              for code in (35, 37, 30)]
    proof = dict(protocol='private-ipk-v1', ack=dict(returnValue=True, subscribed=True),
                 request=events, monitor=events)
    return dict(package=package, completed=True, event=events[2], acceptance=events[1],
                submission=proof, disconnected=False)


@unittest.skipIf(os.name == 'nt', 'TV file modes are POSIX')
class PassiveBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.identifier='a'*32
        self.base='/var/lib/clean-your-tv-installation'
        self.worker=self.base+'/request-'+self.identifier
        self.manifests={}
        for component in ('root','root-updater'):
            raw=json.dumps({'files':{'install_driver.py':hashlib.sha256(b'NEVER EXECUTE').hexdigest()}}).encode()
            self.write(self.worker+'/'+component+'/bundle.json',raw)
            self.manifests[component]=hashlib.sha256(raw).hexdigest()
        self.write(self.worker+'/root-updater/install_driver.py',b'NEVER EXECUTE')
        candidate=hashlib.sha256(json.dumps(self.manifests,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        self.request={'operation':self.identifier,'action':'install','state':'recovery_required','stage':'root-deploy','candidate_sha256':candidate}
        self.submission={**self.request,'stage':'submitted','worker_sha256':self.manifests['root-updater']}
        self.records()
        self.write(self.worker+'/worker.log',b'PRIVATE PASSWORD ADDRESS\nsubprocess.CalledProcessError: secret\n')

    def write(self,path,data):
        p=self.root/path.lstrip('/');p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data);p.chmod(0o600);return p

    def records(self):
        for kind,value in (('request',self.request),('submission',self.submission)):
            self.write(self.base+'/'+kind+'-'+self.identifier+'.json',json.dumps(value).encode())

    def collect(self,foreign=False,pending=None, *, source=None, activity=None):
        harness=r'''
var fs=require('fs'),vm=require('vm'),path=require('path'),c=require('constants');
var fixture=JSON.parse(process.argv[1]),code=JSON.parse(process.argv[2]),foreign=process.argv[3]==='true';
function local(p){if(typeof p!=='string'||p[0]!=='/'||p.indexOf('..')>=0)throw Error('unexpected-path');return path.join(fixture,p);}
function stat(s){s.uid=foreign&&s.isFile()?123:0;return s;}
var ro={lstatSync:function(p){return stat(fs.lstatSync(local(p)));},
 readdirSync:function(p){return fs.readdirSync(local(p));},
 openSync:function(p,flags){if((flags&3)!==0||!(flags&c.O_NOFOLLOW))throw Error('not-read-only');return fs.openSync(local(p),flags);},
 fstatSync:function(fd){return stat(fs.fstatSync(fd));},readSync:fs.readSync.bind(fs),closeSync:fs.closeSync.bind(fs)};
var activity=JSON.parse(process.argv[4]),calls=0,clock;
function spawn(file,args){
 var E=require('events').EventEmitter,child=new E();
 calls++;
 require('assert').deepEqual([file,args],['/usr/bin/luna-send',['-n','1','luna://com.palm.activitymanager/list',
  '{"details":true,"subscribers":true,"current":false,"internal":false}']]);
 child.stdin=new E();child.stdout=new E();child.stderr=new E();child.kill=function(){};
 child.on('newListener',function(event){
  if(event!=='close')return;
  process.nextTick(function(){
   var mode=activity.mode;
   if(mode==='timeout')clock();
   if(mode==='lease-change'||mode==='terminal-change'){
    var read=ro.readSync,marker=mode==='lease-change'?'"owner": "product"':'"completed": true';
    ro.readSync=function(fd,b){var n=read.apply(null,arguments);if(b.toString().indexOf(marker)>=0)b[0]=32;return n;};
   }
   var raw=JSON.stringify({returnValue:mode!=='denied',activities:activity.items});
   child.stdout.emit('data',mode==='oversized'?new Buffer(2097153):new Buffer(mode==='invalid'?'PRIVATE':raw));
   child.emit('close',mode==='failed'?1:0,null);
  });
 });
 return child;
}
var output=[];
var context={Buffer:Buffer,console:{log:function(s){output.push(s);}},process:{getuid:function(){return 0;}},
 require:function(n){if(activity&&n==='child_process')return {spawn:spawn};if(n==='fs')return ro;if(n==='constants'||n==='crypto')return require(n);throw Error('unexpected-module');}};
if(activity){context.setTimeout=function(f){clock=f;};context.clearTimeout=function(){};}
vm.runInNewContext(code,context);
function finish(){
 if(activity&&calls!==activity.calls)throw Error('unexpected command count');
 process.stdout.write(JSON.stringify(output));
}
if(activity)process.on('exit',finish);else finish();
'''
        before={str(p):(p.read_bytes(),p.stat().st_mode) for p in self.root.rglob('*') if p.is_file() and not p.is_symlink()}
        run=subprocess.run([os.environ.get('ROOT_DIAGNOSTIC_NODE','node'),'-e',harness,json.dumps(str(self.root)),
                            json.dumps(source or root_passive.program(self.identifier,pending)),str(foreign).lower(),json.dumps(activity)],capture_output=True,text=True,check=True)
        output=json.loads(run.stdout);self.assertEqual(len(output),1)
        for secret in ('PRIVATE','PASSWORD','ADDRESS',self.identifier,self.worker):self.assertNotIn(secret,run.stdout)
        after={str(p):(p.read_bytes(),p.stat().st_mode) for p in self.root.rglob('*') if p.is_file() and not p.is_symlink()}
        self.assertEqual(before,after)
        return output[0] if activity else json.loads(output[0])

    def test_saved_removal_is_bound_read_only_and_distinct_from_package_state(self):
        stage='/tmp/cytv-product-'+'d'*32
        pending=dict(action='uninstall', recovery_protocol='clean-removal-v1',
                     removal_target_operation=self.identifier, removal_target_lease='b'*32,
                     removal_target_intent='c'*32, product_payload=stage, support_upload=stage,
                     cleanup_stages=[stage])
        lease=dict(schema=1, id='b'*32, owner='clean-removal', terminal=False,
                   journal='product-'+self.identifier+'.json', stage='controls-restored')
        record=dict(schema=1, protocol='clean-removal-v1', operation=self.identifier,
                    lease='b'*32, removal='c'*32, state='recovery_required',
                    stage=lease['stage'], done=[lease['stage']], packages={}, support_stages=[],
                    original={'request':{'path':'PRIVATE','settings':'PASSWORD'}})
        def save():
            for name,value in [('operation',lease),('clean-removal-'+self.identifier,record)]:
                self.write(self.base+'/'+name+'.json',json.dumps(value,sort_keys=True,separators=(',',':')).encode())
        def read(**changes):
            return self.collect(source=root_passive.removal_program(dict(pending,**changes)))
        save()
        self.assertEqual(read(),dict(status='matched',stage='controls-restored',preview_record='none',
                                     support_record='not-recorded',lock_files='missing'))
        for key in ('operation','intent','lease'):
            self.assertEqual(read(**{'removal_target_'+key:'e'*32}),{'status':'inconsistent'})
        self.assertIsNone(root_passive.removal_program(dict(pending,removal_target_operation='../PRIVATE')))
        self.assertEqual(read(support_upload='/PRIVATE')['support_record'],'unknown')
        lease['stage']='package-removal'
        save()
        self.assertEqual(read(),{'status':'inconsistent'})
        record['stage']=lease['stage']
        record['support_stages']=[{'path':stage,'dev':1,'ino':42}]
        for name in ('worker.lock','ownership.lock'):
            lock=self.write(self.base+'/'+name,b'')
        for mark in ('removing','terminal','absent'):
            record['packages']['com.cleanyourtv.root.preview']={'state':mark}
            save()
            self.assertEqual(read(),dict(status='matched',stage='package-removal',preview_record=mark,
                                         support_record='recorded',lock_files='regular'))
        lock.chmod(0o622)
        self.assertEqual(read()['lock_files'],'unsafe')
        program=root_passive.removal_program(pending)
        self.assertEqual(self.collect(foreign=True,source=program),{'status':'unsafe'})
        # A concurrent writer changes the receipt between the two reads.
        for change in ('saved','owner'):
            changed=program.replace('var files=locks();', 'var files=locks();'+change+'.bytes[0]=0;')
            self.assertEqual(self.collect(source=changed),{'status':'inconsistent'})
        self.write(self.base+'/clean-removal-'+self.identifier+'.json',b'{')
        self.assertEqual(read(),{'status':'unsafe'})

    def test_beta_provision_checkpoints_survive_status_export_without_granting_resume(self):
        from cytv.diagnostic_context import tv_summary
        root = '/var/lib/clean-your-tv-root/'
        record = dict(version=1, app='com.cleanyourtv.root.preview')
        reason = dict(phase='register', reason='negative-reply', luna_reason='service-missing')
        self.write(root+'recovery-failure.json', json.dumps(dict(
            reason, schema=1, detail='PRIVATE', attempt=self.identifier)).encode())
        for step in ('apply', 'refresh', 'finalize'):
            for boundary in ('starting', 'complete'):
                stage = 'provision-' + step + '-' + boundary
                with self.subTest(stage=stage):
                    self.write(root+'deploy.json', json.dumps(dict(record, stage=stage)).encode())
                    raw = self.collect(source=root_passive.beta_program())
                    summary = root_passive.beta_summary(raw)
                    self.assertEqual(summary.get('deployment_stage'), stage)
                    self.assertEqual(tv_summary({'root_beta_state': summary})['root_beta_state'], summary)
                    self.assertNotIn('request_binding', summary)
                    expected = reason if stage == 'provision-finalize-starting' else None
                    self.assertEqual(raw.get('unbound_finalize_failure'), expected)
                    self.assertEqual(summary.get('unbound_finalize_failure'), expected)
                    injected = dict(raw, unbound_finalize_failure=dict(reason, detail='PRIVATE'))
                    self.assertEqual(root_passive.beta_summary(injected), summary)

    def test_beta_optional_failure_cannot_override_checkpoint_or_promote_unsafe_evidence(self):
        root = '/var/lib/clean-your-tv-root/'
        stage = 'provision-finalize-starting'
        record = dict(version=1, app='com.cleanyourtv.root.preview', stage=stage)
        self.write(root+'deploy.json', json.dumps(record).encode())
        program = root_passive.beta_program()
        def check(source=program):
            result = self.collect(source=source)
            self.assertEqual(result.get('deployment_stage'), stage)
            self.assertNotIn('unbound_finalize_failure', result)
        check()
        reason = dict(schema=1, phase='status', reason='timeout')
        for value in (b'{', b' '*4097, json.dumps(dict(reason, schema=2)).encode(),
                      json.dumps(dict(reason, reason='PRIVATE')).encode()):
            self.write(root+'recovery-failure.json', value)
            check()
        path = self.write(root+'recovery-failure.json', json.dumps(reason).encode())
        path.chmod(0o644)
        check()
        path.chmod(0o600)
        check(program.replace('var again=optional(path,4096);', 'raw.bytes[0]=0;var again=optional(path,4096);'))
        changed = program.replace('Object.keys(sampled).forEach', "sampled[root+'/deploy.json'].hash='';Object.keys(sampled).forEach")
        self.assertEqual(self.collect(source=changed), {'status': 'inconsistent'})
        path.rename(path.with_suffix('.saved'))
        path.symlink_to(path.with_suffix('.saved'))
        check()

    def direct_install(self):
        app = 'com.cleanyourtv.root.preview'
        root = '/var/lib/clean-your-tv-root/'
        relative = 'usr/palm/applications/'+app+'/appinfo.json'
        manifest = json.dumps(dict(id=app, version='0.30.0')).encode()
        package = app+'_0.30.0_all.ipk'
        stage = '/var/lib/clean-your-tv-root-staging/cytv-c1-root-'+self.identifier
        pending = dict(action='install', stage='setup', home_backend='c1-native-gate',
                       native_payload=stage, requires_updater=False, migrate=False)
        release = dict(version='0.30.0', files={relative:hashlib.sha256(manifest).hexdigest()})
        for name, value in [('release',release), ('bundle',dict(package=package))]:
            data = json.dumps(value).encode()
            self.write(root+name+'.json', data)
            pending[name+'_sha'] = hashlib.sha256(data).hexdigest()
        deploy = dict(version=1, app=app, stage='install-submitting', package=stage+'/'+package)
        self.write(root+'deploy.json', json.dumps(deploy).encode())
        self.write(self.base+'/operation.json', json.dumps(dict(schema=1, owner='deploy', journal='deploy.json',
                   id='b'*32, terminal=False, stage='reserved')).encode())
        return pending, deploy, release, self.write('/media/developer/apps/'+relative, manifest)

    def test_direct_manifest_is_checked_against_the_saved_release_independently_of_completion(self):
        pending, deploy, _, path = self.direct_install()
        def check(expected):
            facts = root_passive.beta_summary(self.collect(source=root_passive.beta_program(pending)))
            self.assertEqual(facts['deployment_stage'], 'install-submitting')
            self.assertEqual(facts['deploy_lease'], 'open')
            self.assertEqual(facts['manifests'], 'matched')
            self.assertEqual(facts['current_app_manifest'], expected)
            for key in ('acceptance','terminal','request_binding'):
                self.assertEqual(facts[key], 'missing')
        path.chmod(0o666)
        check('unavailable')
        path.chmod(0o644)
        check('present')
        path.write_bytes(json.dumps(dict(id=deploy['app'], version='0.29.0')).encode())
        check('other')
        path.write_bytes(b'{')
        check('unavailable')
        path.unlink()
        check('missing')

    def test_direct_native_request_proof_requires_both_events_and_original_upload(self):
        pending, deploy, release, _ = self.direct_install()
        app = deploy['app']
        root = '/var/lib/clean-your-tv-root/'
        def save(path, value):
            self.write(path, json.dumps(value).encode())
        def check():
            raw = self.collect(source=root_passive.beta_program(pending))
            return root_passive.beta_summary(raw)
        details = dict(client='com.webos.lunasend-123', packageId=app,
                       ipkFile='/var/lib/clean-your-tv-installer/cytv-root-install-1234abcd/package.ipk')
        event = dict(id=app, statusValue=37, details=details)
        terminal = dict(completed=True, event=dict(event, statusValue=30),
                        acceptance=event, package=deploy['package'])
        save(root+'deploy.json', dict(version=1, app=app, stage='installed-recovery-only'))
        lease = dict(schema=1, owner='deploy', journal='deploy.json', terminal=True,
                     stage='installed-recovery-only', id='b'*32)
        save(self.base+'/operation.json', lease)
        path = root+'install-terminal.json'
        save(path, terminal)
        self.assertEqual(check()['request_binding'], 'matched')
        other = dict(pending, native_payload='/tmp/cytv-c1-root-' + self.identifier)
        self.assertEqual(self.collect(source=root_passive.beta_program(other))['request_binding'], 'unverified')
        self.assertFalse(root_passive.direct_native(dict(other, native_payload='/tmp/../../foreign')))
        for change in (dict(client=None), dict(client='com.webos.lunasend-12'),
                       dict(ipkFile=details['ipkFile'].replace('abcd','abce')),
                       dict(packageId='foreign'), dict(errorCode=0)):
            save(path, dict(terminal, event=dict(terminal['event'], details=dict(details, **change))))
            self.assertEqual(check()['request_binding'], 'unverified')
        for extra in (dict(package='/tmp/foreign'), dict(submission={}), dict(submission=None)):
            with self.subTest(extra=extra):
                save(path, dict(terminal, **extra))
                facts = check()
                self.assertEqual(facts['request_binding'], 'unverified')
                self.assertEqual(facts['terminal'], 'unverified')
        save(path, terminal)
        for change in (dict(app='foreign'), dict(version=2)):
            with self.subTest(change=change):
                save(root+'deploy.json', dict(deploy, stage='install-accepted', evidence=event, **change))
                self.assertEqual(check()['acceptance'], 'unverified')
        save(root+'deploy.json', dict(version=1, app=app, stage='installed-recovery-only'))
        # A new private receipt must survive loss of the host reply. A pair
        # copied from the old public upload still cannot become a receipt.
        pair = private_receipt(deploy['package'])
        proof = pair['submission']
        events = proof['request']
        save(path, pair)
        self.assertEqual(check()['request_binding'], 'unverified')
        raw=json.dumps(dict(release,embedded_install_receipt='private-ipk-v1')).encode()
        self.write(root+'release.json',raw)
        pending['release_sha']=hashlib.sha256(raw).hexdigest()
        self.assertEqual(check()['request_binding'], 'matched')
        for change in (dict(ack={}), dict(monitor=events[:-1]), dict(request=events[::-1]), dict(extra=True)):
            save(path,dict(pair,submission=dict(proof,**change)))
            self.assertEqual(check()['request_binding'], 'unverified')
        save(path, terminal)
        self.write(root+'bundle.json', b'{}')
        self.assertEqual(check()['request_binding'], 'unverified')
        self.write(path, b'{')
        self.assertEqual(check()['status'], 'unavailable')

    @unittest.skipUnless(os.environ.get('NODE012'), 'Exact NODE012 not supplied')
    def test_legacy_node_reads_retained_records_without_executing_them(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {'ROOT_DIAGNOSTIC_NODE':os.environ['NODE012']}):
            self.assertEqual(self.collect()['status'], 'read')
            self.assertEqual(self.collect(foreign=True)['status'], 'unsafe')

    def test_reads_only_exact_original_operation_and_never_executes_worker(self):
        got=self.collect();self.assertEqual(got['status'],'read')
        self.assertEqual(got['operation'],'consistent-not-admission')
        self.assertEqual(got['python'],'system-default-unverified')
        self.write(self.base+'/request-'+'b'*32+'.json',b'foreign malformed request')
        self.assertEqual(self.collect(),got)

    def test_clean_desktop_distinguishes_previous_native_package_without_admission(self):
        from unittest.mock import Mock, patch
        from homebrew.transition.identity import bind_current
        from cytv.package_identity import ROOT_HOME
        pending = dict(action='install', stage='setup', home_backend='c1-native-gate',
                       product_operation=self.identifier)
        lease = dict(schema=1, id='b'*32, owner='product', journal='product-'+self.identifier+'.json',
                     stage='complete', terminal=True)
        self.write(self.base+'/operation.json', json.dumps(lease).encode())
        self.request.update(lease=lease['id'], home_changed=False, clean_predecessor='c'*32,
                            state='complete', stage='complete', code='verified')
        with patch.object(root_passive, 'PROGRAM', bind_current(root_passive.PROGRAM.encode()).decode()):
            for app, changed, expected in (
                ('com.cleanyourtv.root.preview', False, 'native-previous'),
                (ROOT_HOME, False, 'native-complete'),
                ('com.cleanyourtv.root.preview.extra', False, 'inconsistent'),
                ('com.cleanyourtv.root.preview', True, 'inconsistent'),
            ):
                with self.subTest(app=app, changed=changed):
                    self.request.update(result=dict(returnValue=True, installed=app, home_changed=changed))
                    self.records()
                    remote = Mock()
                    remote.run.return_value = json.dumps(self.collect(pending=pending))
                    self.assertEqual(root_passive.collect(remote, self.identifier, pending),
                                     dict(schema=1, status=expected))

    def test_native_completed_after_cleanup_only_offers_verified_inspection(self):
        pending = dict(action='install', stage='setup', home_backend='c1-native-gate',
                       product_operation=self.identifier)
        lease = dict(schema=1, id='b'*32, owner='product', journal='product-'+self.identifier+'.json',
                     stage='complete', terminal=True)
        self.request.update(lease=lease['id'], home_changed=False, clean_predecessor='c'*32,
                            state='complete', stage='complete', code='verified',
                            result=dict(returnValue=True, installed='com.cleanyourtv.root.preview', home_changed=False))
        for request, owner in [({}, {}), ({'home_changed':True}, {}), ({'result':{}}, {}),
                               ({'clean_predecessor':self.identifier}, {}), ({'lease':'d'*32}, {}),
                               ({}, {'terminal':False}), ({}, {'stage':'root-deploy'})]:
            with self.subTest(request=request, owner=owner):
                self.write(self.base+'/operation.json', json.dumps({**lease, **owner}).encode())
                self.write(self.base+'/request-'+self.identifier+'.json', json.dumps({**self.request, **request}).encode())
                result = self.collect(pending=pending)
                self.assertEqual(result.get('status') == 'native-complete', not (request or owner))
                self.assertNotIn('can_resume', result)

    def test_product_manifest_uses_the_original_release_when_the_host_saved_its_digest(self):
        app = 'com.cleanyourtv.root.preview'
        relative = 'usr/palm/applications/'+app+'/appinfo.json'
        manifest = json.dumps(dict(id=app, version='0.30.0')).encode()
        release = json.dumps(dict(files={relative:hashlib.sha256(manifest).hexdigest()})).encode()
        pending = dict(action='install', stage='setup', home_backend='c1-native-gate',
                       product_operation=self.identifier, product_payload='/tmp/cytv-product-'+'d'*32,
                       release_sha=hashlib.sha256(release).hexdigest())
        lease = dict(schema=1, id='b'*32, owner='product', journal='product-'+self.identifier+'.json',
                     stage='root-deploy', terminal=False)
        self.request.update(lease=lease['id'], home_changed=False)
        self.records()
        self.write(self.base+'/operation.json', json.dumps(lease).encode())
        saved = self.write('/var/lib/clean-your-tv-root/release.json', release)
        current = self.write('/media/developer/apps/'+relative, manifest)
        def check(**expected):
            result = self.collect(pending=pending)
            self.assertEqual(result['status'], 'read')
            self.assertEqual(result['package_evidence'], expected)
        check(current_app_manifest='present')
        current.chmod(0o666)
        check(manifest_read='unsafe')
        current.chmod(0o644)
        current.write_bytes(json.dumps(dict(id=app, version='0.29.0')).encode())
        check(manifest_read='inconsistent')
        current.write_bytes(manifest)
        saved.write_bytes(b'{}')
        check(manifest_read='inconsistent')
        saved.unlink()
        check(manifest_read='unavailable')

    def test_native_pending_reads_checked_request_without_detached_worker(self):
        import shutil
        shutil.rmtree(self.root/self.worker.lstrip('/'))
        (self.root/(self.base+'/submission-'+self.identifier+'.json').lstrip('/')).unlink()
        pending = {'action':'install','stage':'setup','home_backend':'c1-native-gate',
                   'product_operation':self.identifier}
        lease = {'schema':1,'id':'b'*32,'owner':'product','journal':'product-'+self.identifier+'.json',
                 'stage':'root-deploy','terminal':False}
        self.request.update(lease=lease['id'], home_changed=False, failure={
            'exception_type':'CalledProcessError','exit_status':1,'message':'PRIVATE',
            'root_driver':{'exception_type':'ValueError','home_conflict_paths':['/var/lib/luma-home'],
                           'frames':[{'file':'c1_keyfilter.py','line':17},
                                                                   {'file':'PRIVATE','line':5}]}})
        self.write(self.base+'/request-'+self.identifier+'.json',json.dumps(self.request).encode())
        self.write(self.base+'/operation.json',json.dumps(lease).encode())
        self.assertEqual(self.collect(pending=pending),{
            'schema':1,'status':'read','operation':'consistent-not-admission','worker':'not-applicable',
            'stage':'root-deploy','failure':{'exception_type':'CalledProcessError','exit_status':1,
            'root_driver':{'exception_type':'ValueError','home_conflict_paths':['/var/lib/luma-home'],
                           'frames':[{'file':'c1_keyfilter.py','line':17}]}}})
        child = self.request['failure']['root_driver']
        child.update(exception_type='InstallReplyRejected', luna_error_code=-102, errorText='PRIVATE')
        self.write(self.base+'/request-'+self.identifier+'.json',json.dumps(self.request).encode())
        failure = self.collect(pending=pending)['failure']['root_driver']
        self.assertEqual((failure['exception_type'],failure['luna_error_code']),('InstallReplyRejected',-102))
        child.update(exception_type='CalledProcessError', exit_status=1, activity_create='accepted')
        self.records()
        self.assertEqual(self.collect(foreign=True,pending=pending)['status'],'unsafe')
        lease['id']='c'*32
        self.write(self.base+'/operation.json',json.dumps(lease).encode())
        self.assertEqual(self.collect(pending=pending)['status'],'inconsistent')

    def test_interrupted_beta_startup_task_is_explicit_and_observation_only(self):
        from unittest.mock import Mock, patch
        from cytv import cli, i18n, state, root_activity

        self.addCleanup(i18n.set_language, i18n.language_choice())
        root = '/var/lib/clean-your-tv-root/'
        app = 'com.cleanyourtv.root.preview'
        spec_bytes = (Path(__file__).parents[2] / 'root-edition/service/activity.json').read_bytes()
        spec = json.loads(spec_bytes)
        digest = hashlib.sha256(spec_bytes).hexdigest()
        path = root+'service/activity.json'
        self.write(path, spec_bytes)
        def record(name, value):
            raw = json.dumps(value).encode()
            self.write(root+name+'.json', raw)
            return hashlib.sha256(raw).hexdigest()
        release = record('release', dict(runtime_variant='node012-beta', embedded_install_receipt='private-ipk-v1',
                         files={'usr/palm/services/'+app+'.service/activity.json':digest}))
        package = app+'_0.30.0_all.ipk'
        bundle = record('bundle', {'package':package, 'files':{'release.json':release}})
        upload = '/tmp/cytv-product-'+'d'*32
        terminal = private_receipt(upload+'/root/'+package)
        record('install-terminal', terminal)
        record('deploy', dict(version=1, app=app, stage='provision-finalize-starting'))
        record('recovery-provision.pending', dict(version=1, mode='recovery-only', files={path:digest}))
        receipt = dict(creator='com.palm.lunasend', activity=spec)
        record('activity-registration', receipt)
        lease = dict(schema=1, id='b'*32, owner='product', journal='product-'+self.identifier+'.json',
                     stage='root-deploy', terminal=False)
        self.write(self.base+'/operation.json', json.dumps(lease).encode())
        self.request.update(lease=lease['id'], home_changed=False, clean_predecessor='c'*32,
                            code='installation_requires_recovery')
        self.records()
        store = state.Store(self.root / 'host')
        profile = state.target('192.0.2.1', 'root', root_variant='node012-beta')
        store.save(profile)
        known = store.device_dir(profile)/'known_hosts'
        known.write_bytes(b'fixture pin')
        store.begin(profile, 'install', stage='setup', home_backend='c1-native-gate', requires_updater=False,
                    migrate=False, product_operation=self.identifier, product_payload=upload,
                    release_sha=release, bundle_sha=bundle)
        pending = store.pending(profile)
        row = dict(spec, creator={'serviceId':receipt['creator']}, activityId=4)
        palm = json.loads(json.dumps(row).replace('luna://','palm://'))
        other = dict(name='PRIVATE', activityId=12)
        remote = Mock()
        def check(items, expected, mode='ok', calls=1):
            def run(command, *, data, timeout):
                self.assertEqual(command, 'env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node')
                return self.collect(source=data.decode(), activity=dict(items=items, mode=mode, calls=calls))
            remote.run.side_effect = run
            lines = []
            with patch('cytv.package.verify_payload', side_effect=[
                    {'legacy_root_beta':'legacy-root-beta','files':{}},
                    {'runtime_variant':'node012-beta','files':{}}]):
                result = cli.main(['status','--read-only','--check-root-activity','--edition','root',
                                   '--data-dir',str(store.root)],
                                  connect=lambda *args: remote,write=lines.append)
            self.assertEqual(result, 0, lines)
            self.assertEqual(json.loads(next(line for line in lines if line.startswith('{'))),
                             {'startup_activity':expected})
            self.assertEqual(store.pending(profile), pending)
            self.assertEqual(known.read_bytes(), b'fixture pin')
        check([other,palm], 'matched')
        check([row], 'matched')
        for phase in ('waiting', 'running'):
            check([dict(palm, state=phase)], 'matched')
        for phase in ('complete', 'cancelling', 'stopping'):
            with self.subTest(phase=phase):
                check([dict(palm, state=phase)], 'unavailable')
        check([other], 'absent')
        check([dict(row, creator={'serviceId':'PRIVATE'})], 'mismatch')
        check([dict(row, callback=dict(spec['callback'],params={}))], 'mismatch')
        check([dict(row, type=dict(spec['type'],persist=1))], 'mismatch')
        check([dict(row, type=dict(spec['type'],bus='public'))], 'mismatch')
        for items in ([],[row,row],[row,None],[dict(row,activityId=True)],[{'name':'other'}],
                      [row,dict(row,activityId=15)]):
            check(items, 'unavailable')
        for mode in ('denied','timeout','oversized','failed','invalid','lease-change','terminal-change'):
            check([row], 'unavailable',mode)
        for change in (dict(package='/tmp/cytv-product-'+'e'*32+'/root/'+package),
                       dict(completed=False), dict(submission={})):
            with self.subTest(change=change):
                record('install-terminal', dict(terminal, **change))
                check([row], 'unavailable', calls=0)
        (self.root/(root+'install-terminal.json').lstrip('/')).unlink()
        check([other], 'unavailable', calls=0)
        record('install-terminal', terminal)
        self.request['lease']='e'*32
        self.records()
        check([row], 'unavailable', calls=0)
        self.request['lease']=lease['id']
        self.records()
        record('activity-registration',dict(receipt,creator='other'))
        check([row], 'unavailable', calls=0)
        record('activity-registration',receipt)
        record('bundle',{})
        check([row], 'unavailable', calls=0)
        remote.run.side_effect = None
        for invalid in ('matched PRIVATE', 'matched'*8, None, b'absent'):
            remote.run.return_value = invalid
            self.assertEqual(root_activity.observe(remote, profile, pending), 'unavailable')
        remote.reset_mock()
        for invalid in [dict(product_operation='bad'),dict(migrate=True),dict(release_sha=None)]:
            self.assertEqual(root_activity.observe(remote, profile, dict(pending,**invalid)), 'unavailable')
        remote.run.assert_not_called()

        def concurrent_host_change(*args, **kwargs):
            store.checkpoint(profile, product_operation='f'*32)
            return 'matched'
        remote.run.side_effect = concurrent_host_change
        lines = []
        with patch('cytv.package.verify_payload', side_effect=[
                {'legacy_root_beta':'legacy-root-beta','files':{}},
                {'runtime_variant':'node012-beta','files':{}}]):
            code = cli.main(['status','--read-only','--check-root-activity','--edition','root',
                             '--root-variant','node012-beta','--data-dir',str(store.root)],
                            connect=lambda *args: remote,write=lines.append)
        self.assertEqual(code, 0, lines)
        remote.run.assert_called_once()
        self.assertEqual(json.loads(next(line for line in lines if line.startswith('{'))),
                         {'startup_activity':'unavailable'})

    def test_beta_status_cli_retains_timeout_and_only_reports_bound_events(self):
        from unittest.mock import Mock, patch
        from cytv import cli, i18n, state

        self.addCleanup(i18n.set_language, i18n.language_choice())
        store = state.Store(self.root / 'host')
        profile = state.target('192.0.2.1', 'root', root_variant='node012-beta')
        store.save(profile)
        (store.device_dir(profile) / 'known_hosts').write_bytes(b'fixture pin')
        stage = '/tmp/cytv-product-' + 'c' * 32
        store.begin(profile, 'install', stage='setup', home_backend='c1-native-gate',
                    product_operation=self.identifier, product_payload=stage)
        lease = dict(schema=1, id='b' * 32, owner='product', journal='product-'+self.identifier+'.json',
                     stage='root-deploy', terminal=False)
        self.request.update(lease=lease['id'], home_changed=False, failure={
            'exception_type':'CalledProcessError', 'root_driver':{'exception_type':'RuntimeError',
            'frames':[{'file':'observed_install.py', 'line':97}]}})
        self.records()
        self.write(self.base+'/operation.json', json.dumps(lease).encode())
        app = 'com.cleanyourtv.root.preview'
        package = stage+'/root/'+app+'_1.2.3_all.ipk'
        submitted = '/var/lib/clean-your-tv-installer/cytv-root-install-a1b2c3d4/package.ipk'
        event = dict(id=app, statusValue=37, details=dict(client='com.webos.lunasend-12',
                     packageId=app, ipkFile=submitted))
        root = '/var/lib/clean-your-tv-root/'
        def write_record(path, value):
            self.write(path, json.dumps(value).encode())
        def check(expected, passive_status='read', checkpoint=None, create=None):
            snapshot = lambda: {p:p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
            before = snapshot()
            remote = Mock()
            def run(command, *, timeout, data=None):
                if data is None:
                    self.assertIn('/usr/bin/node --version', command)
                    return 'CYTV_NODE_VERSION v0.12.2'
                self.assertEqual(command, 'env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node')
                return json.dumps(self.collect(source=data.decode()))
            remote.run.side_effect = run
            lines = []
            with patch('cytv.package.verify_payload', side_effect=[
                    {'legacy_root_beta':'legacy-root-beta','files':{}},
                    {'runtime_variant':'node012-beta','files':{}}]):
                option = '--read-only' if checkpoint else '--result-json'
                code = cli.main(['status', option, '--data-dir', str(store.root)],
                                connect=lambda *args: remote, write=lines.append)
            self.assertEqual(code, 0, lines)
            if checkpoint:
                value = json.loads(next(line for line in lines if line.startswith('{')))
                beta = value['tv']['root_beta_state']
                self.assertEqual(beta['deployment_stage'], checkpoint)
                self.assertEqual(beta['unbound_finalize_failure'], {'phase':'status', 'reason':'timeout'})
                product = value['status']['product']
                self.assertEqual(product['stage'], 'root-deploy')
                self.assertEqual(product['failure']['root_driver'].get('activity_create'), create)
                self.assertNotIn('activityId', str(lines))
                self.assertFalse(product.get('can_resume'))
                self.assertNotIn('PRIVATE', str(lines))
                self.assertEqual(snapshot(), before)
                remote.upload.assert_not_called()
                return
            value, = map(json.loads, lines)
            self.assertEqual(value['outcome'], {'state':'waiting-for-evidence','action':'check'})
            product = value['device']['product']
            self.assertFalse(product['can_resume'])
            self.assertEqual(product['passive']['status'], passive_status)
            if passive_status == 'read':
                self.assertEqual(product['failure']['root_driver']['frames'][0]['line'], 97)
            else:
                self.assertNotIn('activity_create', str(lines))
            self.assertEqual(product['passive'].get('package_evidence', {}), expected)
            self.assertEqual(snapshot(), before)
            remote.upload.assert_not_called()
        check({})
        write_record('/media/developer/apps/usr/palm/applications/'+app+'/appinfo.json', {'id':app})
        facts = {'current_app_manifest':'present'}
        check(facts)
        write_record(root+'deploy.json', dict(version=1, app=app, stage='install-accepted',
                     package=package, evidence=event))
        facts['acceptance'] = 'observed'
        check(facts)
        terminal = dict(event, statusValue=30, details=dict(event['details'], ipkFile='/foreign.ipk'))
        write_record(root+'install-terminal.json', dict(completed=True, event=terminal))
        check(facts)
        del terminal['details']['client']
        terminal['details']['ipkFile'] = submitted
        write_record(root+'install-terminal.json', dict(completed=True, event=terminal))
        check(facts)
        write_record(root+'install-terminal.json', dict(completed=True, event=dict(event, statusValue=30)))
        check(dict(facts, terminal='observed'))
        for change in (dict(package='/tmp/foreign', acceptance=event),
                       dict(acceptance=dict(event, id='other'), package=package),
                       dict(submission={}), dict(package=package), dict(acceptance=event)):
            with self.subTest(change=change):
                write_record(root+'install-terminal.json', dict(completed=True, event=dict(event, statusValue=30),
                                                               **change))
                check(facts)
        write_record(root+'install-terminal.json', dict(completed=True, event=dict(event, statusValue=30),
                                                       acceptance=event, package=package))
        check(dict(facts, terminal='observed'))
        manifest_path = self.root / 'media/developer/apps/usr/palm/applications' / app / 'appinfo.json'
        deploy_path = self.root / (root+'deploy.json').lstrip('/')
        with self.subTest(source='manifest'):
            manifest_path.chmod(0o666)
            check(dict(acceptance='observed', terminal='observed', manifest_read='unsafe'))
            manifest_path.chmod(0o600)
        with self.subTest(source='acceptance'):
            deploy_path.chmod(0o644)
            check(dict(current_app_manifest='present', acceptance_read='unsafe'))
            deploy_path.chmod(0o600)
        terminal_path = self.root / (root+'install-terminal.json').lstrip('/')
        with self.subTest(source='terminal'):
            terminal_path.chmod(0o644)
            check(dict(facts, terminal_read='unsafe'))
            terminal_path.chmod(0o600)
        for field, foreign in (('client', 'com.webos.lunasend-99'),
                               ('ipkFile', submitted.replace('a1b2c3d4', 'b2c3d4e5'))):
            other = dict(event, statusValue=30, details=dict(event['details'], **{field:foreign}))
            write_record(root+'install-terminal.json', dict(completed=True, event=other))
            check(facts)
        write_record(root+'install-terminal.json', dict(completed=True, event=dict(event, statusValue=30)))
        write_record(root+'deploy.json', dict(version=1, app=app, stage='install-accepted',
                     package=package.replace('c'*32, 'f'*32), evidence=event))
        check({'current_app_manifest':'present'})
        write_record(root+'deploy.json', dict(version=1, app=app, stage='install-observed'))
        check({'current_app_manifest':'present'})
        checkpoint = 'provision-finalize-starting'
        write_record(root+'deploy.json', dict(version=1, app=app, stage=checkpoint))
        write_record(root+'recovery-failure.json', dict(schema=1, phase='status', reason='timeout', text='PRIVATE'))
        check({}, checkpoint=checkpoint)
        # The legacy unbound file cannot override a later request or supply a missing reply.
        write_record(root+'recovery-failure.json', dict(schema=1, phase='status', reason='timeout',
                                                       activity_create='accepted', attempt='PRIVATE'))
        child = self.request['failure']['root_driver']
        child.update(exception_type='CalledProcessError', exit_status=1, activityId='PRIVATE')
        self.records()
        check({}, checkpoint=checkpoint)
        for reply in ('no-reply', 'negative-reply', 'access-denied', 'PRIVATE', 'accepted'):
            child['activity_create'] = reply
            self.records()
            check({}, checkpoint=checkpoint, create=None if reply=='PRIVATE' else reply)
        self.request['operation'] = 'd' * 32
        self.records()
        check({}, 'inconsistent')
        del self.request['operation']
        self.records()
        check({}, 'inconsistent')

    def test_product_response_binding_survives_until_report_export(self):
        from unittest.mock import Mock
        from cytv import diagnostics, operations, state
        store = state.Store(self.root / 'host')
        profile = state.target('192.0.2.1', 'root')
        store.begin(profile, 'install', stage='setup', home_backend='c1-native-gate',
                    product_operation=self.identifier)
        remote = Mock()
        reply = dict(operation=self.identifier, state='recovery_required', stage='root-deploy',
                     code='installation_requires_recovery', home_changed=False,
                     failure={'exception_type':'CalledProcessError', 'root_driver':{
                         'exception_type':'CalledProcessError', 'exit_status':1, 'frames':[],
                         'activity_create':'accepted', 'activityId':'PRIVATE', 'errorText':'PRIVATE'}})
        remote.run.return_value = json.dumps(reply)
        installer = operations.Installer(remote, store, profile, self.root, {})
        installer._select_python = lambda **kwargs: '/fixture/python'
        installer.product_action('native-install', self.identifier, payload='/fixture')
        status = installer.tv_info['status']
        for identifier, reason in ((self.identifier, 'observation-unverified'),
                                   ('b'*32, 'foreign-operation'), (None, 'observation-unverified')):
            if identifier != self.identifier:
                status['device']['product']['operation'] = identifier
            report = json.loads(diagnostics.create_report(store, 'install', profile, 'install',
                                                          status=status).read_text())
            self.assertEqual(report['recovery']['category'], 'interrupted-install')
            self.assertEqual(report['recovery']['reason'], reason)
            self.assertEqual(report['recovery']['state'], 'blocked')
            driver = report['status']['product']['failure']['root_driver']
            self.assertEqual(driver.get('activity_create'), 'accepted' if identifier == self.identifier else None)
            self.assertNotIn('PRIVATE', json.dumps(report))
            self.assertNotIn(self.identifier, json.dumps(report))

    def test_complete_first_worker_line_is_classified_but_tail_fragments_are_not(self):
        self.write(self.worker+'/worker.log',b'RuntimeError: PRIVATE PASSWORD\n')
        self.assertEqual(self.collect()['worker'],'exception-recorded')
        self.write(self.worker+'/worker.log',b'x'*9000+b'RuntimeError: PRIVATE PASSWORD\n')
        self.assertEqual(self.collect()['worker'],'unclassified')

    def failed_updater(self):
        lease = {'schema': 1, 'id': 'b' * 32, 'owner': 'product', 'journal': 'product-' + self.identifier + '.json',
                 'stage': 'root-updater', 'terminal': False}
        self.request.update(stage='root-updater', lease=lease['id'], home_changed=False,
                            failure={'exception_type': 'ValueError'})
        self.records()
        self.write(self.base + '/operation.json', json.dumps(lease).encode())
        return lease

    def test_migrated_updater_failure_checks_original_manifest(self):
        self.failed_updater()
        package = 'com.cleanyourtv.root.preview_0.28.2_all.ipk'
        files = {name: 'b'*64 for name in (package, 'release.json', 'SHA256SUMS', 'deploy.py')}
        original = json.dumps(dict(package=package, files=files), indent=2).encode()
        retained = self.write('/var/lib/clean-your-tv-root/bundle.json', original)
        self.manifests['root'] = hashlib.sha256(original).hexdigest()
        candidate = hashlib.sha256(json.dumps(self.manifests, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        self.request.update(candidate_sha256=candidate)
        self.submission.update(candidate_sha256=candidate, options=dict(migrate=True, prepare_supervisor=False),
                               staging={'root/bundle.json': self.manifests['root']})
        self.records()
        files.update({name: 'c'*64 for name in (package, 'release.json', 'SHA256SUMS')})
        def snapshot():
            self.write(self.worker+'/root/bundle.json', json.dumps(dict(package=package, files=files)).encode())
            return self.collect()
        self.assertEqual(snapshot().get('failure'), {'exception_type': 'ValueError'})
        self.submission['options']['migrate'] = False
        self.records()
        self.assertEqual(snapshot()['status'], 'inconsistent')
        self.submission['options']['migrate'] = True
        self.records()
        files['deploy.py'] = 'c'*64
        self.assertEqual(snapshot()['status'], 'inconsistent')
        files['deploy.py'] = 'b'*64
        retained.write_bytes(original+b' ')
        self.assertEqual(snapshot()['status'], 'inconsistent')

    def test_updater_acceptance_and_terminal_are_separate(self):
        self.failed_updater()
        base = '/var/lib/clean-your-tv-root-updater/'
        app = 'com.cleanyourtv.root.updater'
        details = dict(client='com.webos.lunasend-42', packageId=app,
                       ipkFile='/var/lib/clean-your-tv-installer/cytv-root-install-a1234567/package.ipk')
        first = dict(id=app, statusValue=37, details=details)
        self.write(base+'bootstrap.json', json.dumps(dict(phase='accepted-updater', evidence=first)).encode())
        def receipt():
            return self.collect()['updater_failure'].get('journal_terminal')
        self.assertEqual(receipt(), 'missing')
        event = dict(first, statusValue=30)
        for changes in ({'client':'com.webos.lunasend-43'}, {'ipkFile':details['ipkFile'].replace('a123','b123')},
                        {'errorCode':1}, {}):
            proof = dict(completed=True, event=dict(event, details=dict(details, **changes)))
            path = self.write(base+'installed-terminal.json', json.dumps(proof).encode())
            self.assertEqual(receipt(), 'inconsistent' if changes else 'matches-acceptance')
        from unittest.mock import Mock
        from cytv.diagnostic_context import product_summary
        reader = Mock()
        reader.run.return_value = json.dumps(self.collect())
        product = product_summary(root_passive.collect(reader, self.identifier))
        self.assertEqual(product['updater_failure'], dict(journal='accepted-updater',
                                                          journal_terminal='matches-acceptance'))
        self.assertNotIn(details['client'], json.dumps(product))
        self.assertNotIn(details['ipkFile'], json.dumps(product))
        path.chmod(0o644)
        self.assertEqual(receipt(), 'unavailable')

    def test_check_tv_status_reports_original_updater_failure_without_replaying(self):
        from unittest.mock import Mock
        from cytv import diagnostics, operations, state

        lease = self.failed_updater()
        log = (f'Traceback (most recent call last):\n'
               f'  File "{self.worker}/root-updater/updater/bootstrap.py", line 121, in preflight\n'
               '    PRIVATE source line\n'
               'ValueError: Verify LG Home routing before one-time updater setup\n'
               f'{json.dumps(self.request)}\n')
        worker_log = self.write(self.worker + '/worker.log', log.encode())

        remote = Mock()
        remote.run.side_effect = lambda command, *, data=None, timeout: (
            json.dumps(self.collect(source=data.decode())) if data else 'v20.12.2\n')
        store = state.Store(self.root / 'local-diagnostics')
        profile = state.target('fixture.invalid', 'root')
        store.begin(profile, 'install', stage='coordinator-submitted', product_operation=self.identifier,
                    recovery_protocol='root-final-readback-v1')
        pending = store.pending(profile)
        installer = operations.Installer(remote, store, profile, self.root, {})
        result = installer.status(read_only=True)
        report_path = diagnostics.create_report(store, 'status', profile, 'status', tv_info=installer.tv_info, status=result)
        report = json.loads(report_path.read_text())
        product = report['status']['product']
        self.assertEqual(product['stage'], 'root-updater')
        self.assertEqual(product['updater_failure'], {'journal': 'missing', 'boundary': 'preflight',
                                                      'check': 'stock-home-routing'})
        self.assertEqual(product.get('failure'), {'exception_type': 'ValueError'})
        self.assertIn('stock-home-routing', report['recovery_evidence']['check'])
        self.assertIn('preflight', report['recovery_evidence']['check'])
        self.assertNotIn('terminal result', report['recovery_evidence']['check'])
        self.assertFalse(product['can_resume'])
        self.assertFalse(result['can_resume_root_setup'])
        self.assertEqual(store.pending(profile), pending)
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertNotIn(self.identifier, json.dumps(report))
        remote.upload.assert_not_called()

        # The public Status report has no local receipt but the read-only
        # product inspection can identify the currently fenced device request.
        store.finish(profile)
        installer.native_root_present = Mock(return_value=False)
        active = dict(operation=self.identifier, state='recovery_required', stage='root-updater',
                      action='install', home_changed=False, can_resume=False)
        installer.product_action = Mock(return_value={'active_operation': active})
        installer.collect_root_diagnostics = Mock()
        result = installer.status()
        report_path = diagnostics.create_report(store, 'status', profile, 'status', tv_info=installer.tv_info, status=result)
        report = json.loads(report_path.read_text())
        self.assertEqual(report['status']['product']['updater_failure'], product['updater_failure'])
        self.assertEqual(report['recovery']['reason'], 'foreign-operation')
        self.assertIn('reservation', report['recovery_evidence']['check'])
        self.assertIn('stock-home-routing', report['recovery_evidence']['check'])
        self.assertEqual(report['recovery']['actions'], ['check', 'retain-evidence'])
        self.assertFalse(result['can_resume_root_setup'])
        self.assertIsNone(store.pending(profile))
        self.assertNotIn(self.identifier, json.dumps(report))
        self.assertNotIn('PRIVATE', json.dumps(report))
        installer.product_action.assert_called_once_with('inspect')
        remote.upload.assert_not_called()

        worker_log.write_bytes(b'ValueError: Verify LG Home routing before one-time updater setup\n')
        self.write('/var/lib/clean-your-tv-root-updater/bootstrap.json',
                   b'{"phase":"accepted-updater","evidence":"PRIVATE"}')
        partial = self.collect()
        self.assertEqual(partial['updater_failure'], {'journal': 'accepted-updater'})
        self.assertEqual(partial['failure'], {'exception_type': 'ValueError'})
        self.write(self.base + '/operation.json', json.dumps({**lease, 'id': 'c' * 32}).encode())
        self.assertEqual(self.collect()['status'], 'inconsistent')

    def test_uuid_candidate_submission_and_snapshot_mismatch_refuse(self):
        for record,key,value in ((self.request,'operation','b'*32),(self.request,'candidate_sha256','b'*64),
                                 (self.submission,'worker_sha256','b'*64),(self.submission,'action','remove')):
            old=record[key];record[key]=value;self.records()
            self.assertEqual(self.collect()['status'],'inconsistent')
            record[key]=old;self.records()

    def test_blocked_request_or_absent_worker_does_not_guess_another_path(self):
        self.request['stage']='blocked';self.records()
        self.assertEqual(self.collect()['status'],'unavailable')
        self.request['stage']='root-deploy';self.records()
        (self.root/(self.worker+'/worker.log').lstrip('/')).unlink()
        self.assertEqual(self.collect()['status'],'missing')

    def test_unsafe_file_ownership_links_modes_and_oversize_refuse(self):
        path=self.root/(self.base+'/request-'+self.identifier+'.json').lstrip('/')
        original=path.read_bytes()
        for kind in ('symlink','hardlink','foreign','mode','oversize','truncated'):
            with self.subTest(kind=kind):
                extra=path.with_suffix('.private')
                if kind=='symlink':path.rename(extra);path.symlink_to(extra)
                if kind=='hardlink':os.link(path,extra)
                if kind=='mode':path.chmod(0o666)
                if kind=='oversize':path.write_bytes(b'x'*65537)
                if kind=='truncated':path.write_bytes(b'{')
                self.assertEqual(self.collect(foreign=kind=='foreign')['status'],'unsafe')
                if path.is_symlink():path.unlink()
                if extra.exists():extra.unlink()
                self.write(str(path.relative_to(self.root)),original)

    def test_private_binding_is_read_as_pinned_data_never_run(self):
        pin='4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea'
        runtime='/var/lib/clean-your-tv-python/'+pin
        executable=runtime+'/bin/python3.13'
        binary=self.write(executable,b'PRIVATE executable must not run');binary.chmod(0o700)
        inventory=json.dumps({'schema':1,'archive_sha256':pin,'files':{'bin/python3.13':hashlib.sha256(binary.read_bytes()).hexdigest()}}).encode()
        self.write(runtime+'/.cytv-runtime.json',inventory).chmod(0o644)
        state='/var/lib/clean-your-tv-root'
        self.write(state+'/python-runtime.json',json.dumps({'schema':1,'archive_sha256':pin,'executable':executable,'inventory_sha256':hashlib.sha256(inventory).hexdigest()}).encode())
        launcher=self.write(state+'/python-launcher',('#!/bin/sh\nunset PYTHONHOME PYTHONPATH\nexport PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\nexec '+executable+' "$@"\n').encode());launcher.chmod(0o700)
        self.assertEqual(self.collect()['python'],'private-bytes-match-unexecuted')
        binary.write_bytes(b'changed')
        self.assertEqual(self.collect()['status'],'inconsistent')
        launcher.write_bytes(b'exec /tmp/foreign');launcher.chmod(0o700)
        self.assertEqual(self.collect()['status'],'inconsistent')

    def test_updater_binding_is_not_misreported_as_system_default(self):
        self.write('/var/lib/clean-your-tv-root-updater/python-launcher',b'foreign launcher must not run')
        self.assertEqual(self.collect()['status'],'inconsistent')

    def test_installed_python_inventory_is_classified_read_only_in_the_standard_report(self):
        from unittest.mock import Mock
        from cytv import diagnostics, state
        from cytv.python_runtime import RUNTIME_ROOT, SHA256

        remote = Mock()
        remote.run.side_effect = lambda command, *, data, timeout: json.dumps(self.collect(source=data.decode()))
        store = state.Store(self.root/'local-diagnostics')
        profile = state.target('fixture.invalid', 'root')

        def observed():
            tv_info = {}
            diagnostics.observe_root_python_inventory(remote, profile, tv_info)
            path = diagnostics.create_report(store, 'doctor', profile, 'doctor-complete', tv_info=tv_info)
            report = path.read_text()
            self.assertNotIn('PRIVATE', report)
            self.assertNotIn(RUNTIME_ROOT, report)
            return json.loads(report)['tv']['root_python_inventory']

        self.assertEqual(observed(), {'status': 'absent'})
        runtime = RUNTIME_ROOT + '/' + SHA256
        files = {'bin/python3.13': b'PRIVATE executable must not run', 'lib/PRIVATE.py': b'PRIVATE source'}
        for name, raw in files.items():
            self.write(runtime + '/' + name, raw)
        (self.root/(runtime + '/bin/python3.13').lstrip('/')).chmod(0o700)
        inventory = self.write(runtime + '/.cytv-runtime.json', json.dumps({
            'schema': 1, 'archive_sha256': SHA256,
            'files': {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()},
        }).encode())
        self.assertEqual(observed(), {'status': 'matching', 'matching_files': 2,
                                      'generated_entries': 0, 'unexpected_entries': 0})
        self.write(runtime + '/lib/__pycache__/PRIVATE.cpython-313.opt-1.pyc', b'PRIVATE cache')
        self.assertEqual(observed(), {'status': 'generated', 'matching_files': 2,
                                      'generated_entries': 2, 'unexpected_entries': 0})
        self.write(runtime + '/lib/__pycache__/UNEXPECTED.cpython-313.pyc', b'PRIVATE cache')
        self.write(runtime + '/bin/python3.13', b'PRIVATE changed executable')
        self.assertEqual(observed(), {'status': 'unexpected', 'matching_files': 1,
                                      'generated_entries': 2, 'unexpected_entries': 2})
        inventory.write_bytes(b'{PRIVATE invalid inventory')
        self.assertEqual(observed(), {'status': 'unreadable'})
        inventory.unlink()
        self.assertEqual(observed(), {'status': 'unreadable'})
        remote.run.side_effect = OSError('PRIVATE connection error')
        self.assertEqual(observed(), {'status': 'unknown'})
        remote.upload.assert_not_called()

    def test_remote_output_cannot_export_arbitrary_text(self):
        from unittest.mock import Mock
        safe = {'schema': 1, 'status': 'read', 'operation': 'consistent-not-admission',
                'worker': 'unclassified', 'python': 'system-default-unverified'}
        for value in ({'schema':1,'status':'PRIVATE PASSWORD'}, {**safe, 'extra': 'PRIVATE'},
                      {**safe, 'stage': 'root-updater', 'updater_failure': {'journal': 'missing'},
                       'failure': {'exception_type':'ValueError', 'message':'PRIVATE'}},
                      {**safe, 'stage': 'root-updater', 'updater_failure': {'journal': 'missing', 'check': 'PRIVATE'}}):
            remote=Mock();remote.run.return_value=json.dumps(value)
            self.assertEqual(root_passive.collect(remote,self.identifier),{'schema':1,'status':'unsafe'})

    def test_host_rejects_invalid_uuid_before_any_remote_command(self):
        from unittest.mock import Mock
        remote=Mock()
        with self.assertRaises(ValueError):root_passive.collect(remote,'../../foreign')
        remote.run.assert_not_called()


class HostPassiveSelectionTests(unittest.TestCase):
    def test_original_profile_is_required_and_success_retains_pending_and_trust(self):
        import contextlib
        import importlib.util
        import io
        import sys
        from unittest.mock import Mock,patch
        from cytv import state
        source=Path(__file__).resolve().parents[2]/'scripts/root-passive-inspection.py'
        spec=importlib.util.spec_from_file_location('root_passive_inspection',source)
        tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)
        with tempfile.TemporaryDirectory() as tmp:
            store=state.Store(tmp);profile=state.target('fixture.invalid','root');store.save(profile)
            store.begin(profile,'install',stage='coordinator-submitted',product_operation='a'*32)
            known=store.device_dir(profile)/'known_hosts';known.write_bytes(b'ORIGINAL PIN')
            original=store.pending(profile)
            remote=Mock();remote.run.return_value='{"schema":1,"status":"missing"}'
            output=io.StringIO()
            with patch.object(sys,'argv',['passive','--operation','a'*32]),patch.object(tool.state,'Store',return_value=store), \
                 patch('cytv.transport.SSH.connect',return_value=remote) as connect,contextlib.redirect_stdout(output):
                tool.main()
            self.assertEqual(json.loads(output.getvalue()),{'schema':1,'status':'missing'})
            self.assertFalse(connect.call_args.kwargs['persist']);remote.close.assert_called_once()
            self.assertEqual(store.pending(profile),original);self.assertEqual(known.read_bytes(),b'ORIGINAL PIN')
            remote.run.assert_called_once()
            self.assertEqual(remote.run.call_args.args[0],'env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node')
            with patch.object(sys,'argv',['passive','--operation','b'*32]),patch.object(tool.state,'Store',return_value=store), \
                 patch('cytv.transport.SSH.connect') as connect,self.assertRaisesRegex(ValueError,'exactly_one_matching'):
                tool.main()
            connect.assert_not_called()

    def test_archive_paths_must_come_from_the_matching_original_receipt(self):
        pending={'action':'install','product_operation':'a'*32,'archive':'/var/lib/clean-your-tv-root.archive-'+'b'*32}
        self.assertIn(pending['archive'],root_passive.program('a'*32,pending))
        for change in ({'product_operation':'b'*32},{'archive':'/tmp/latest'},{'archive':'/var/lib/clean-your-tv-root.archive-'+'../'*8}):
            with self.assertRaises(ValueError):root_passive.program('a'*32,{**pending,**change})
