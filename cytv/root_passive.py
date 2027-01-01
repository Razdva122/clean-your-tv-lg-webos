"""Passive Root diagnostics. No retained code, staging or continuation."""
import json
import re


READERS = r'''
(function () {
 'use strict';
 var fs=require('fs'),c=require('constants'),crypto=require('crypto');
 function fail(status){var e=Error();e.category=status;throw e;}
 function directory(p){
  var s=fs.lstatSync(p);
  if(!s.isDirectory()||s.uid!==0||(s.mode&18))fail('unsafe');
  return s;
 }
 function read(p,limit,tail,mask){
  for(var parent=p.slice(0,p.lastIndexOf('/'));parent;parent=parent.slice(0,parent.lastIndexOf('/')))directory(parent);
  directory('/');
  var fd=fs.openSync(p,c.O_RDONLY|c.O_NOFOLLOW|c.O_NONBLOCK);
  try{
   var s=fs.fstatSync(fd);
   if(!s.isFile()||s.uid!==0||s.nlink!==1||(s.mode&(mask===undefined?63:mask))||s.size>limit)fail('unsafe');
   // Every allocated byte is read before parsing or hashing, including on legacy Node.
   var size=tail?Math.min(tail,s.size):s.size,b=new Buffer(size),offset=0;
   while(offset<size){
    var n=fs.readSync(fd,b,offset,size-offset,s.size-size+offset);
    if(n<=0)fail('unsafe');offset+=n;
   }
   var after=fs.fstatSync(fd),current=fs.lstatSync(p);
   if(!current.isFile()||current.dev!==s.dev||current.ino!==s.ino||current.nlink!==s.nlink||
      current.uid!==s.uid||current.mode!==s.mode||current.size!==s.size||
      after.size!==s.size||after.mode!==s.mode||after.nlink!==s.nlink||
      after.mtime.getTime()!==s.mtime.getTime()||after.ctime.getTime()!==s.ctime.getTime())fail('unsafe');
   return {bytes:b,mode:s.mode,start:s.size-size};
  }finally{fs.closeSync(fd);}
 }
 function optional(p,limit,mask){try{return read(p,limit,0,mask);}catch(e){if(e.code==='ENOENT')return null;throw e;}}
 function parse(raw){try{return JSON.parse(raw.bytes.toString('utf8'));}catch(_){fail('unsafe');}}
 function sha(raw){return crypto.createHash('sha256').update(raw).digest('hex');}
 function digest(s){return typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);}
 function rootPackage(name){
  return typeof name==='string'&&/^com\.cleanyourtv\.root\.preview_[0-9]+\.[0-9]+\.[0-9]+_all\.ipk$/.test(name);
 }
'''

CLIENT_RECEIPT = r'''
  function matches(app,event,status){
   var d=event&&event.details;
   return d&&typeof d==='object'&&event.id===app&&event.statusValue===status&&event.returnValue!==false&&
    !('errorCode' in event)&&!('errorCode' in d)&&d.packageId===app&&
    typeof d.client==='string'&&/^com\.webos\.lunasend-[0-9]+$/.test(d.client)&&
    typeof d.ipkFile==='string'&&
    /^\/var\/lib\/clean-your-tv-installer\/cytv-root-install-[a-z0-9_]{8}\/package\.ipk$/.test(d.ipkFile);
  }
  function clientTerminal(app,terminal,source,first){
   // Older journals keep acceptance only in deploy.json. Newer terminals
   // retain both fields together and must agree with the checkpoint.
   return terminal&&terminal.completed===true&&!('submission' in terminal)&&
    ((!('package' in terminal)&&!('acceptance' in terminal))||
     (terminal.package===source&&JSON.stringify(terminal.acceptance)===JSON.stringify(first)))&&
    matches(app,terminal.event,30)&&terminal.event.details.client===first.details.client&&
    terminal.event.details.ipkFile===first.details.ipkFile;
  }
'''

PROGRAM = READERS + CLIENT_RECEIPT + r'''
 var identifier=OPERATION,base='/var/lib/clean-your-tv-installation';
 var out={schema:1},pin='4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea';
 function pythonState(state){
  var runtime='/var/lib/clean-your-tv-python/'+pin;
  var launcher=optional(state+'/python-launcher',4096,18),receipt=optional(state+'/python-runtime.json',65536);
  if(!launcher&&!receipt)return null;
  if(!launcher||!receipt)fail('inconsistent');
  var binding=parse(receipt),executable=runtime+'/bin/python3.13';
  if(Object.keys(binding).sort().join(',')!=='archive_sha256,executable,inventory_sha256,schema'||
     binding.schema!==1||binding.archive_sha256!==pin||binding.executable!==executable||!digest(binding.inventory_sha256))fail('inconsistent');
  var expected='#!/bin/sh\nunset PYTHONHOME PYTHONPATH\nexport PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\nexec '+executable+' "$@"\n';
  if((launcher.mode&511)!==448||launcher.bytes.toString('utf8')!==expected)fail('inconsistent');
  var inventoryRaw=read(runtime+'/.cytv-runtime.json',4*1024*1024,0,18),inventory=parse(inventoryRaw);
  if(sha(inventoryRaw.bytes)!==binding.inventory_sha256||inventory.schema!==1||inventory.archive_sha256!==pin||
     !inventory.files||!digest(inventory.files['bin/python3.13']))fail('inconsistent');
  var binary=read(executable,256*1024*1024,0,18);
  if(!(binary.mode&73)||sha(binary.bytes)!==inventory.files['bin/python3.13'])fail('inconsistent');
  return 'private-bytes-match-unexecuted';
 }
 function python(){
  var states=STATES;
  for(var i=0;i<states.length;i++){
   var selected=pythonState(states[i]);if(selected)return selected;
  }
  return 'system-default-unverified';
 }
 var leasePath=base+'/operation.json';
 function originalLease(request,terminal){
  var leaseRaw=read(leasePath,65536),lease=parse(leaseRaw);
  if(request.operation!==identifier||request.action!=='install'||(typeof request.lease!=='string'||!/^[a-f0-9]{32}$/.test(request.lease))||
     lease.schema!==1||lease.id!==request.lease||lease.owner!=='product'||
     lease.journal!=='product-'+identifier+'.json'||lease.stage!==request.stage||lease.terminal!==(terminal===true))fail('inconsistent');
  return leaseRaw;
 }
 function packageEvidence(){
  var app='com.cleanyourtv.root.preview',stage=PRODUCT_STAGE,root='/var/lib/clean-your-tv-root/';
  var facts={},samples=[];
  function reason(error){
   if(error.category==='inconsistent'||error.category==='unsafe')return error.category;
   return 'unavailable';
  }
  function record(key,path,mask,limit){
   var sample={key:key,path:path,mask:mask,limit:limit||65536};
   samples.push(sample);
   try{
    var raw=optional(path,sample.limit,mask);
    sample.digest=raw&&sha(raw.bytes);
    sample.value=raw&&parse(raw);
   }catch(error){facts[key]=reason(error);}
   return sample;
  }
  function verify(sample){
   if(facts[sample.key])return;
   try{
    var raw=optional(sample.path,sample.limit,sample.mask);
    if((raw&&sha(raw.bytes))!==sample.digest)fail('inconsistent');
   }catch(error){facts[sample.key]=reason(error);}
  }
  function sourceMatches(path){
   var prefix=stage+'/root/';
   return typeof path==='string'&&path.indexOf(prefix)===0&&rootPackage(path.slice(prefix.length));
  }
  var acceptance,completion;
  if(stage){
   acceptance=record('acceptance_read',root+'deploy.json',63);
   completion=record('terminal_read',root+'install-terminal.json',63);
  }
  var relative='usr/palm/applications/'+app+'/appinfo.json',pin=PRODUCT_RELEASE;
  var manifest=record('manifest_read','/media/developer/apps/'+relative,18);
  var release=pin!==null&&manifest.value&&record('manifest_read',root+'release.json',63,1048576);
  samples.forEach(verify);
  if(stage){
   var deploy=!facts.acceptance_read&&acceptance.value,terminal=!facts.terminal_read&&completion.value;
   // The acceptance checkpoint binds the original upload to the per-submission
   // copy and client. A global terminal alone has no original operation ID.
   if(deploy&&deploy.version===1&&deploy.app===app&&deploy.stage==='install-accepted'&&
      sourceMatches(deploy.package)&&matches(app,deploy.evidence,37)){
    facts.acceptance='observed';
    if(clientTerminal(app,terminal,deploy.package,deploy.evidence))facts.terminal='observed';
   }
  }
  if(!facts.manifest_read&&manifest.value&&manifest.value.id===app){
   // Older host records without a release pin can report ID visibility only.
   if(release&&(!pin||!release.value))facts.manifest_read='unavailable';
   else if(release&&(release.digest!==pin||!release.value.files||release.value.files[relative]!==manifest.digest))
    facts.manifest_read='inconsistent';
   else facts.current_app_manifest='present';
  }
  return facts;
 }
 function nativeRequest(requestPath, requestRaw, request){
  // A native submission after clean removal is synchronous. Its terminal
  // record can outlive the host's setup step. This only selects inspection.
  if(request.state==='complete'){
   var done=originalLease(request,true),r=request.result;
   if(request.stage!=='complete'||request.code!=='verified'||request.home_changed!==false||
      typeof request.clean_predecessor!=='string'||!/^[a-f0-9]{32}$/.test(request.clean_predecessor)||
      request.clean_predecessor===identifier||!r||r.returnValue!==true||r.home_changed!==false||
      Object.keys(r).length!==3||
      !read(requestPath,65536).bytes.equals(requestRaw.bytes)||!read(leasePath,65536).bytes.equals(done.bytes))
     fail('inconsistent');
   if(r.installed==='com.cleanyourtv.root.preview')return {schema:1,status:'native-complete'};
   // A previous package is a hint to switch installers, never admission.
   if(r.installed===PREVIOUS_ROOT_APP)return {schema:1,status:'native-previous'};
   fail('inconsistent');
  }
  var leaseRaw=originalLease(request);
  if(request.state!=='recovery_required'||request.stage!=='root-deploy'||request.home_changed!==false)fail('unavailable');
  var failure=request.failure||{},detail={};
  var kinds=['CalledProcessError','TimeoutExpired','ValueError','RuntimeError','OSError','PermissionError',
             'FileNotFoundError','TypeError','KeyError','TimeoutError'];
  if(kinds.indexOf(failure.exception_type)!==-1)detail.exception_type=failure.exception_type;
  function integer(value,min,max){return typeof value==='number'&&value%1===0&&value>=min&&value<=max;}
  if(integer(failure.exit_status,-255,255))detail.exit_status=failure.exit_status;
  if(integer(failure.errno,0,4095))detail.errno=failure.errno;
  var child=failure.root_driver;
  if(child&&kinds.concat(['FileExistsError','InstallReplyRejected','unknown']).indexOf(child.exception_type)!==-1&&
     Array.isArray(child.frames)&&child.frames.length<=8){
   var files=['deploy.py','installation.py','c1_gate.py','c1_keyfilter.py','package_data.py','python_binding.py',
              'observed_install.py','provision.py','store.py','transport.py','emergency_reader.py'];
   detail.root_driver={exception_type:child.exception_type,frames:child.frames.filter(function(f){
    return f&&files.indexOf(f.file)!==-1&&integer(f.line,1,10000);
   }).map(function(f){return {file:f.file,line:f.line};})};
   var paths=child.home_conflict_paths,known=HOME_CONFLICT_PATHS;
   if(Array.isArray(paths)&&paths.length>0&&paths.length<=known.length&&paths.every(function(p){return known.indexOf(p)!==-1;}))
    detail.root_driver.home_conflict_paths=known.filter(function(p){return paths.indexOf(p)!==-1;});
   if(integer(child.errno,0,4095))detail.root_driver.errno=child.errno;
   if(integer(child.exit_status,-255,255))detail.root_driver.exit_status=child.exit_status;
   if(child.exception_type==='CalledProcessError'&&child.exit_status===1&&
      ['negative-reply','access-denied','no-reply','accepted'].indexOf(child.activity_create)!==-1)
    detail.root_driver.activity_create=child.activity_create;
   if(child.exception_type==='InstallReplyRejected'&&integer(child.luna_error_code,-2147483648,2147483647))
    detail.root_driver.luna_error_code=child.luna_error_code;
  }
  var result={schema:1,status:'read',operation:'consistent-not-admission',worker:'not-applicable',stage:'root-deploy',failure:detail};
  // Failure of an optional read must not erase the verified request failure.
  try{
   var facts=packageEvidence();
   if(Object.keys(facts).length)result.package_evidence=facts;
  }catch(_){/* No package claim from an unsafe or changing snapshot. */}
  if(!read(requestPath,65536).bytes.equals(requestRaw.bytes)||!read(leasePath,65536).bytes.equals(leaseRaw.bytes))fail('inconsistent');
  return result;
 }
 function migratedRootHash(current,submission){
  // deploy retains the original manifest before _capture_migrated_baseline
  // rewrites the IPK, release and checksums in the worker's rollback copy.
  var raw=read('/var/lib/clean-your-tv-root/bundle.json',1048576),original=parse(raw),hash=sha(raw.bytes);
  if(submission.staging['root/bundle.json']!==hash||
     Object.keys(original).sort().join(',')!=='files,package'||Object.keys(current).sort().join(',')!=='files,package'||
     !rootPackage(original.package)||original.package!==current.package||
     !original.files||typeof original.files!=='object'||
     JSON.stringify(Object.keys(original.files).sort())!==JSON.stringify(Object.keys(current.files).sort()))fail('inconsistent');
  var mutable=[original.package,'release.json','SHA256SUMS'];
  mutable.forEach(function(name){if(!digest(original.files[name]))fail('inconsistent');});
  Object.keys(original.files).forEach(function(name){
   if(!digest(original.files[name])||!digest(current.files[name])||
      (mutable.indexOf(name)===-1&&original.files[name]!==current.files[name]))fail('inconsistent');
  });
  return hash;
 }
 function updaterJournalTerminal(raw,first){
  var base='/var/lib/clean-your-tv-root-updater/',path=base+'installed-terminal.json';
  var saved=optional(path,65536),terminal=saved&&parse(saved);
  var again=optional(path,65536);
  if(!read(base+'bootstrap.json',65536).bytes.equals(raw.bytes)||
     (saved?(!again||!again.bytes.equals(saved.bytes)):again))return 'unavailable';
  if(!saved)return 'missing';
  return terminal&&typeof terminal==='object'&&!('package' in terminal)&&!('acceptance' in terminal)&&
   clientTerminal('com.cleanyourtv.root.updater',terminal,null,first)
   ?'matches-acceptance':'inconsistent';
 }
 function updaterFailure(worker,lines){
  var result={journal:'unavailable'};
  // This is the current global journal. It does not prove which attempt wrote it.
  try{
   var raw=optional('/var/lib/clean-your-tv-root-updater/bootstrap.json',65536);
   var journal=raw&&parse(raw),phase=journal&&journal.phase,known=['prepared','installing-updater','submitting-updater',
                                        'accepted-updater','provisioning','complete'];
   if(!raw)result.journal='missing';
   else if(known.indexOf(phase)!==-1)result.journal=phase;
   if(phase==='accepted-updater'&&matches('com.cleanyourtv.root.updater',journal.evidence,37)){
    result.journal_terminal='unavailable';
    result.journal_terminal=updaterJournalTerminal(raw,journal.evidence);
   }
  }catch(e){}
  var prefix='  File "'+worker+'/root-updater/updater/bootstrap.py", line ';
  var checks={
   'ValueError: Verify LG Home routing before one-time updater setup':'stock-home-routing',
   'ValueError: Recovery not provisioned':'recovery-infrastructure',
   'ValueError: Recovery integrity failed':'recovery-infrastructure',
   'ValueError: Package DATA digest mismatch':'baseline-package-bytes',
   'ValueError: Unsafe package directory':'package-path-metadata',
   'ValueError: Unsafe package file':'package-path-metadata',
   'ValueError: Exact updater terminal required':'install-terminal',
   'ValueError: Unexpected updater service registration':'service-registration'
  };
  var trace=lines.lastIndexOf('Traceback (most recent call last):');
  if(trace===-1)return result;
  for(var i=trace+1;i<lines.length;i++){
   var line=lines[i];
   if(line.indexOf(prefix)===0){
    var match=/^\d+, in (preflight|apply|finish_registration)$/.exec(line.slice(prefix.length));
    if(match)result.boundary=match[1];
   }
   // The worker writes a JSON reply after its exception. End at the first
   // unindented line of this traceback and never copy that line into a report.
   if(line&&!/^\s/.test(line)){
    if(result.boundary&&Object.prototype.hasOwnProperty.call(checks,line))result.check=checks[line];
    break;
   }
  }
  return result;
 }
 try{
  if(process.getuid()!==0)fail('unsafe');
  var requestPath=base+'/request-'+identifier+'.json',submissionPath=base+'/submission-'+identifier+'.json';
  var requestRaw=read(requestPath,65536),request=parse(requestRaw);
  if(NATIVE_REQUEST){console.log(JSON.stringify(nativeRequest(requestPath,requestRaw,request)));return;}
  var submissionRaw=read(submissionPath,1024*1024),submission=parse(submissionRaw);
  if(request.operation!==identifier||submission.operation!==identifier||request.action!=='install'||submission.action!=='install'||
     !digest(submission.candidate_sha256)||!digest(submission.worker_sha256)||
     (request.candidate_sha256!==undefined&&request.candidate_sha256!==submission.candidate_sha256))fail('inconsistent');
  var failedUpdater=request.stage==='root-updater'&&request.home_changed===false;
  if((request.stage!=='root-deploy'&&!failedUpdater)||request.state!=='recovery_required'||submission.stage!=='submitted')fail('unavailable');
  if(failedUpdater&&request.candidate_sha256!==submission.candidate_sha256)fail('inconsistent');
  var leaseRaw=failedUpdater?originalLease(request):null;
  var worker=base+'/request-'+identifier,hashes={},updater;
  ['root','root-updater'].forEach(function(component){
   var raw=read(worker+'/'+component+'/bundle.json',1024*1024);
   hashes[component]=sha(raw.bytes);
   var manifest=parse(raw);
   if(!manifest.files||typeof manifest.files!=='object')fail('inconsistent');
   if(component==='root-updater')updater=manifest;
   else if(failedUpdater&&submission.options&&submission.options.migrate===true&&
           submission.options.prepare_supervisor===false&&submission.staging&&
           hashes.root!==submission.staging['root/bundle.json'])hashes.root=migratedRootHash(manifest,submission);
  });
  if(hashes['root-updater']!==submission.worker_sha256||sha(JSON.stringify(hashes))!==submission.candidate_sha256||
     !digest(updater.files['install_driver.py'])||
     sha(read(worker+'/root-updater/install_driver.py',1024*1024).bytes)!==updater.files['install_driver.py'])fail('inconsistent');
  var log=read(worker+'/worker.log',16*1024*1024,8192),text=log.bytes.toString('utf8');
  out.worker='unclassified';
  // The tail can start inside a line: classify only complete terminated lines.
  var lines=text.split('\n');if(log.start>0)lines.shift();lines.pop();
  lines.forEach(function(line){
   if(/^(?:(?:subprocess|builtins)[.])?(ValueError|RuntimeError|CalledProcessError|OSError|PermissionError|FileNotFoundError|TypeError|KeyError):/.test(line))out.worker='exception-recorded';
  });
  if(failedUpdater){
   out.stage='root-updater';out.updater_failure=updaterFailure(worker,lines);
   // The request retains the original exception even if the log tail has no complete traceback.
   if(request.failure&&WORKER_EXCEPTIONS.indexOf(request.failure.exception_type)!==-1)
    out.failure={exception_type:request.failure.exception_type};
  }
  out.python=python();
  // Detect record replacement during the other reads; this is still no lock or
  // proof of quiescence, code execution, full inventory or cancellation safety.
  if(!read(requestPath,65536).bytes.equals(requestRaw.bytes)||!read(submissionPath,1024*1024).bytes.equals(submissionRaw.bytes)||
     (leaseRaw&&!read(leasePath,65536).bytes.equals(leaseRaw.bytes)))fail('inconsistent');
  out.operation='consistent-not-admission';out.status='read';
 }catch(e){out={schema:1,status:e.category|| (e.code==='ENOENT'?'missing':'unsafe')};}
 console.log(JSON.stringify(out));
}());
'''


RUNTIME_INVENTORY_PROGRAM = READERS + r'''
 // Compare against the installed manifest as data. No binding or admission proof.
 var slot=RUNTIME_SLOT, pin=RUNTIME_PIN, manifest=slot+'/.cytv-runtime.json';
 var out={status:'unreadable'};
 function has(items, key){return Object.prototype.hasOwnProperty.call(items,key);}
 try{
  if(process.getuid()!==0)fail('unsafe');
  try{
   directory('/');
   var parent='';
   slot.slice(1).split('/').forEach(function(part){parent+='/'+part;directory(parent);});
  }catch(e){if(e.code==='ENOENT')fail('absent');throw e;}
  if(!fs.lstatSync(manifest).isFile())fail('unsafe');
  var raw=read(manifest,4*1024*1024,0,18), inventory=parse(raw), files=inventory.files;
  if(inventory.schema!==1||inventory.archive_sha256!==pin||!files||typeof files!=='object'||
     Array.isArray(files)||!has(files,'bin/python3.13'))fail('unsafe');
  var names=Object.keys(files), expectedDirectories=Object.create(null), caches=Object.create(null);
  var cacheDirectories=Object.create(null), seen=Object.create(null);
  if(names.length>RUNTIME_FILE_LIMIT)fail('unsafe');
  names.forEach(function(name){
   var parts=name.split('/');
   if(name==='.cytv-runtime.json'||name.length>512||/[^A-Za-z0-9_+.,@=/-]/.test(name)||
      parts.some(function(part){return !part||part==='.'||part==='..';})||!digest(files[name]))fail('unsafe');
   var leaf=parts.pop(), parent=parts.length?parts.join('/')+'/':'';
   for(var i=1;i<=parts.length;i++){
    var dir=parts.slice(0,i).join('/');
    if(has(files,dir))fail('unsafe');
    expectedDirectories[dir]=true;
   }
   if(leaf.slice(-3)==='.py'){
    var cacheDir=parent+'__pycache__', stem=cacheDir+'/'+leaf.slice(0,-3)+'.cpython-313';
    cacheDirectories[cacheDir]=true;
    ['', '.opt-1', '.opt-2'].forEach(function(suffix){caches[stem+suffix+'.pyc']=true;});
   }
  });
  var matching=0, generated=0, unexpected=0, entries=0, bytes=0;
  var scan=function(path,prefix){
   var before=directory(path), children=fs.readdirSync(path);
   entries+=children.length;
   if(entries>6*RUNTIME_FILE_LIMIT)fail('unsafe');
   children.forEach(function(leaf){
    var full=path+'/'+leaf, name=prefix+leaf;
    if(full===manifest)return;
    var info=fs.lstatSync(full), owned=info.uid===0&&!(info.mode&18);
    if(has(files,name)){
     seen[name]=true;
     if(owned&&info.isFile()&&info.nlink===1&&(name!=='bin/python3.13'||(info.mode&73))){
      bytes+=info.size;
      if(bytes>RUNTIME_BYTE_LIMIT)fail('unsafe');
      if(sha(read(full,info.size,0,18).bytes)===files[name]){matching++;return;}
     }
     unexpected++;
    }else if(owned&&info.isDirectory()&&(expectedDirectories[name]||cacheDirectories[name])){
     if(!expectedDirectories[name])generated++;
     scan(full,name+'/');
    }else if(owned&&info.isFile()&&info.nlink===1&&caches[name]){
     generated++;
    }else{
     unexpected++;
    }
   });
   var after=directory(path);
   if(after.dev!==before.dev||after.ino!==before.ino||after.mtime.getTime()!==before.mtime.getTime()||
      after.ctime.getTime()!==before.ctime.getTime())fail('unsafe');
  };
  scan(slot,'');
  unexpected+=names.length-Object.keys(seen).length;
  if(sha(read(manifest,4*1024*1024,0,18).bytes)!==sha(raw.bytes))fail('unsafe');
  out={status:unexpected?'unexpected':generated?'generated':'matching',
       matching_files:matching,generated_entries:generated,unexpected_entries:unexpected};
 }catch(e){if(e.category==='absent')out={status:'absent'};}
 console.log(JSON.stringify(out));
}());
'''


def collect_runtime_inventory(remote):
    from .diagnostic_context import root_python_inventory_summary
    from .python_runtime import RUNTIME_ROOT, SHA256, MAX_FILES, MAX_UNPACKED

    program = (RUNTIME_INVENTORY_PROGRAM
               .replace('RUNTIME_SLOT', json.dumps(RUNTIME_ROOT + '/' + SHA256))
               .replace('RUNTIME_PIN', json.dumps(SHA256))
               .replace('RUNTIME_FILE_LIMIT', str(MAX_FILES))
               .replace('RUNTIME_BYTE_LIMIT', str(MAX_UNPACKED)))
    try:
        raw = remote.run('env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node',
                         data=program.encode(), timeout=15)
        if type(raw) is str and len(raw) <= 256:
            return root_python_inventory_summary(json.loads(raw))
    except Exception:
        pass  # The report must keep the original operation result.
    return {'status': 'unknown'}


PRIVATE_RECEIPT = r'''
 function privateReceipt(app,terminal){
  var proof=terminal&&terminal.submission,ack=proof&&proof.ack;
  if(!proof||terminal.completed!==true||terminal.disconnected!==false||
     proof.protocol!=='private-ipk-v1'||Object.keys(proof).length!==4||
     !ack||ack.returnValue!==true||ack.subscribed!==true||Object.keys(ack).length!==2||
     !Array.isArray(proof.request)||!Array.isArray(proof.monitor)||proof.monitor.length!==3||
     JSON.stringify(proof.request)!==JSON.stringify(proof.monitor)||
     JSON.stringify(terminal.acceptance)!==JSON.stringify(proof.monitor[1])||
     JSON.stringify(terminal.event)!==JSON.stringify(proof.monitor[2]))return false;
  var path=terminal.event&&terminal.event.details&&terminal.event.details.ipkFile;
  return typeof path==='string'&&
   /^\/var\/lib\/clean-your-tv-installer\/cytv-root-install-[0-9a-f]{64}\/package\.ipk$/.test(path)&&
   proof.monitor.every(function(event,index){
    var d=event&&event.details;
    return d&&typeof d==='object'&&event.id===app&&event.statusValue===[35,37,30][index]&&
     (!('returnValue' in event)||event.returnValue===true)&&!('errorCode' in event)&&!('errorCode' in d)&&
     !('client' in d)&&d.ipkFile===path&&d.packageId===(index===0?'':app)&&
     d.state===(index===2?'installed':'ipk parsing');
   });
 }
'''


BETA_PROGRAM = READERS + CLIENT_RECEIPT + PRIVATE_RECEIPT + r'''
 var root='/var/lib/clean-your-tv-root', runner=root+'/run-recovery-service';
 var original='#!/bin/sh\nset -eu\n[ "$#" -eq 0 ] || exit 2\ncd '+root+'/service\n'+
  'export NODE_PATH=/usr/palm/frameworks:/usr/lib/nodejs:/usr/lib/node_modules\n'+
  'exec /usr/bin/node /usr/palm/services/jsservicelauncher/bootstrap-node.js -- '+
  root+'/bootstrap.pid /var/palm/ls2-dev '+root+'/service\n';
 var patched=original.replace('bootstrap-node.js -- ','bootstrap-node.js --disable-activity-creation -- ');
 var originalHash=sha(original), patchedHash=sha(patched), sampled={};
 function classify(hash){
  return hash===originalHash?'original':hash===patchedHash?'patched':'other';
 }
 function sample(path,limit){
  var raw=optional(path,limit,18);
  sampled[path]={limit:limit,hash:raw?sha(raw.bytes):null};
  return raw;
 }
 function proof(name){
  var raw=sample(root+'/'+name,1024*1024);
  if(!raw)return 'missing';
  var value=parse(raw);
  return value&&value.version===1&&value.mode==='recovery-only'&&value.files?
   classify(value.files[runner]):'other';
 }
 // This optional file can outlive an attempt. Never use it for request binding.
 function lastFinalizeFailure(){
  var path=root+'/recovery-failure.json', detail={};
  var fields={
   phase:['manifest','stock-home','status','register','startup-hook','publish'],
   reason:['failed','negative-reply','invalid-reply','oversized-reply','oversized-client-output',
           'client-exited','client-start-failed','timeout'],
   luna_reason:['permission-denied','service-missing','method-missing'],
   startup_state:['starting','exited','stale','unavailable'],
   startup_milestone:['status-registered','status-requested','status-response-returned']
  };
  try{
   var raw=optional(path,4096);
   if(!raw)return;
   var value=parse(raw);
   if(!value||value.schema!==1)return;
   Object.keys(fields).forEach(function(k){
    if(fields[k].indexOf(value[k])!==-1)detail[k]=value[k];
   });
   if(!detail.phase||!detail.reason)return;
   var again=optional(path,4096);
   if(again&&sha(again.bytes)===sha(raw.bytes))out.unbound_finalize_failure=detail;
  }catch(e){} // An unreadable optional record must not hide the deployment checkpoint.
 }
 function nativeEvidence(expected,stage,lease){
  var app='com.cleanyourtv.root.preview';
  var release=sample(root+'/release.json',1048576),bundle=sample(root+'/bundle.json',1048576);
  var pinned=release&&bundle&&sha(release.bytes)===expected.release&&sha(bundle.bytes)===expected.bundle;
  var metadata=pinned&&parse(release);
  out.manifests=pinned?'matched':!release||!bundle?'missing':'different';
  // A separately mounted developer volume can be untrusted. Do not lose
  // the private journals or relax the path checks in that case.
  try{
   var relative='usr/palm/applications/'+app+'/appinfo.json';
   var manifest=sample('/media/developer/apps/'+relative,65536);
   var pin=metadata&&metadata.files&&metadata.files[relative];
   out.current_app_manifest=!manifest?'missing':!digest(pin)?'unavailable':
    parse(manifest).id===app&&sha(manifest.bytes)===pin?'present':'other';
  }catch(e){out.current_app_manifest='unavailable';}
  var terminalRaw=sample(root+'/install-terminal.json',65536);
  var terminal=terminalRaw&&parse(terminalRaw), name=bundle&&parse(bundle).package;
  var accepted=stage&&stage.stage==='install-accepted'?stage:terminal;
  var first=accepted&&(accepted===stage?stage.evidence:terminal.acceptance);
  var source=pinned&&rootPackage(name)&&accepted&&accepted.package===expected.path+'/'+name&&
   (accepted!==stage||stage.version===1&&stage.app===app);
  // A declared private submission cannot fall back to a public client pair.
  var pair=source&&accepted===terminal&&metadata.embedded_install_receipt==='private-ipk-v1'&&privateReceipt(app,terminal);
  var client=source&&!('submission' in accepted)&&matches(app,first,37);
  var observed=pair||client&&clientTerminal(app,terminal,accepted.package,first);
  out.acceptance=!first?'missing':(pair||client)?'matched':'unverified';
  out.terminal=!terminalRaw?'missing':observed?'observed':'unverified';
  out.request_binding=!terminalRaw?'missing':
   out.acceptance==='matched'&&out.terminal==='observed'&&accepted===terminal&&
   stage&&stage.version===1&&out.deployment_stage==='installed-recovery-only'&&
   out.deploy_lease==='terminal'&&lease.stage===stage.stage&&typeof lease.id==='string'&&/^[a-f0-9]{32}$/.test(lease.id)?
   'matched':'unverified';
 }
 function receipt(name){return sample(root+'/'+name,65536)?'present':'missing';}
 var out={status:'unavailable'};
 try{
  if(process.getuid()!==0)fail('unsafe');
  var deployed=sample(root+'/deploy.json',65536);
  var stage=deployed?parse(deployed):null;
  var launch=sample(runner,4096);
  var leaseRaw=sample('/var/lib/clean-your-tv-installation/operation.json',65536);
  var lease=leaseRaw?parse(leaseRaw):null;
  var migrationRaw=sample(root+'/beta-startup-migration.json',1024*1024);
  var migration=migrationRaw?parse(migrationRaw):null;
  var startupRaw=sample(root+'/recovery-service.json',65536);
  var startup=startupRaw?parse(startupRaw):null;
  out={
   status:'read',
   startup_migration:!migrationRaw?'missing':migration&&migration.schema===1?migration.phase:'unknown',
   deployment_stage:stage&&stage.app==='com.cleanyourtv.root.preview'?
    stage.stage:'unknown',
   runner:launch?classify(sha(launch.bytes)):'missing',
   pending_proof:proof('recovery-provision.pending.json'),
   ready_proof:proof('recovery-provision.json'),
   activity_receipt:receipt('activity-registration.json'),
   startup_hook_receipt:receipt('startup-hook.json'),
   deploy_lease:!leaseRaw?'missing':lease&&lease.schema===1&&lease.owner==='deploy'&&
    lease.journal==='deploy.json'&&typeof lease.terminal==='boolean'?
    (lease.terminal?'terminal':'open'):'other',
   last_startup:!startupRaw?'missing':startup&&startup.schema===1?startup.phase:'unknown'
  };
  if(stage&&stage.version===1&&out.deployment_stage==='provision-finalize-starting')lastFinalizeFailure();
  var expected=NATIVE_EXPECTED;
  if(expected)nativeEvidence(expected,stage,lease);
  if(startup&&startup.phase==='exited')out.last_exit_status=startup.exit_status;
  Object.keys(sampled).forEach(function(path){
   var sample=sampled[path], current=optional(path,sample.limit,18);
   if((current?sha(current.bytes):null)!==sample.hash)fail('inconsistent');
  });
 }catch(e){out={status:e.category==='inconsistent'?'inconsistent':'unavailable'};}
 console.log(JSON.stringify(out));
}());
'''


def beta_summary(value):
    if not isinstance(value, dict):
        return {'status': 'unavailable'}
    result = {'status': value['status'] if value.get('status') in (
        'read', 'inconsistent', 'unavailable') else 'unavailable'}
    if result['status'] != 'read':
        return result
    file_states = ('original', 'patched', 'other', 'missing')
    for key, allowed in (
            ('startup_migration', ('prepared', 'writing', 'published', 'complete', 'rolled-back', 'missing', 'unknown')),
            ('deployment_stage', ('install-submitting', 'install-accepted', 'install-observed', 'payload-verified',
                                  'provision-apply-starting', 'provision-apply-complete',
                                  'provision-refresh-starting', 'provision-refresh-complete',
                                  'provision-finalize-starting', 'provision-finalize-complete',
                                  'installed-recovery-only', 'unknown')),
            ('manifests', ('matched', 'missing', 'different')),
            ('current_app_manifest', ('present', 'missing', 'other', 'unavailable')),
            ('acceptance', ('missing', 'matched', 'unverified')),
            ('terminal', ('missing', 'observed', 'unverified')),
            ('request_binding', ('missing', 'matched', 'unverified')),
            ('runner', file_states), ('pending_proof', file_states), ('ready_proof', file_states),
            ('activity_receipt', ('present', 'missing')), ('startup_hook_receipt', ('present', 'missing')),
            ('deploy_lease', ('terminal', 'open', 'missing', 'other')),
            ('last_startup', ('starting', 'exited', 'missing', 'unknown'))):
        if value.get(key) in allowed:
            result[key] = value[key]
    if result.get('deployment_stage') == 'provision-finalize-starting':
        from .errors import root_recovery_details
        detail = root_recovery_details(value.get('unbound_finalize_failure'))
        if detail:
            fields = ('phase', 'reason', 'luna_reason', 'startup_state', 'startup_milestone')
            result['unbound_finalize_failure'] = {k: detail[k] for k in fields if k in detail}
    code = value.get('last_exit_status')
    if result.get('last_startup') == 'exited' and type(code) is int and 0 <= code <= 255:
        result['last_exit_status'] = code
    return result


def direct_native(pending):
    from .root_staging import ROOT
    return (type(pending) is dict and pending.get('action') == 'install'
            and pending.get('home_backend') == 'c1-native-gate'
            and pending.get('stage') in ('setup', 'verify')
            and pending.get('requires_updater') is False and pending.get('migrate') is False
            and not any(k in pending for k in ('product_operation', 'previous', 'recovery_protocol',
                                               'activation_restore_pending'))
            and isinstance(pending.get('native_payload'), str)
            and re.fullmatch(r'(?:/tmp|' + re.escape(ROOT) + r')/cytv-c1-root-[a-f0-9]{32}', pending['native_payload']) is not None
            and all(isinstance(pending.get(k), str) and re.fullmatch('[a-f0-9]{64}', pending[k])
                    for k in ('release_sha', 'bundle_sha')))


def beta_program(pending=None):
    expected = None
    if direct_native(pending):
        expected = dict(path=pending['native_payload'], release=pending['release_sha'], bundle=pending['bundle_sha'])
    return BETA_PROGRAM.replace('NATIVE_EXPECTED', json.dumps(expected))


def collect_beta(remote, pending=None, *, original_ids=False):
    try:
        source = beta_program(pending)
        if original_ids:
            from .beta_removal import OLD_ROOT
            from .package import ROOT_APP
            source = source.replace(ROOT_APP, OLD_ROOT)
        raw = remote.run('env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node',
                         data=source.encode(), timeout=15)
        if len(raw) <= 4096:
            return beta_summary(json.loads(raw))
    except (OSError, RuntimeError, ValueError, TypeError):
        pass
    return {'status': 'unavailable'}


def program(operation, pending=None):
    from .diagnostic_context import WORKER_EXCEPTIONS
    from .errors import HOME_CONFLICT_PATHS
    if not isinstance(operation,str) or not re.fullmatch('[a-f0-9]{32}',operation):
        raise ValueError('original_operation_required')
    states=['/var/lib/clean-your-tv-root','/var/lib/clean-your-tv-root-updater','/var/lib/clean-your-tv-system-updater']
    if pending is not None:
        if pending.get('action')!='install' or pending.get('product_operation')!=operation:
            raise ValueError('matching_original_host_pending_required')
        for key,base in zip(('archive','updater_archive','system_updater_archive'),states[:]):
            archived=pending.get(key)
            if archived is not None:
                if not isinstance(archived,str) or not re.fullmatch(re.escape(base)+r'\.archive-[a-f0-9]{32}',archived):
                    raise ValueError('original_archive_path_required')
                states.append(archived)
    from .root_staging import product_path
    from .package_identity import CURRENT_COMPONENTS, ROOT_HOME
    previous_root = next(old for old, current in CURRENT_COMPONENTS.items() if current == ROOT_HOME)
    stage = (pending or {}).get('product_payload')
    pin = None
    if pending and 'release_sha' in pending:
        value = pending['release_sha']
        pin = value if isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) else ''
    return (PROGRAM.replace('PRODUCT_STAGE', json.dumps(stage if product_path(stage) else None)).replace('OPERATION',json.dumps(operation)).replace('STATES',json.dumps(states))
            .replace('PREVIOUS_ROOT_APP', json.dumps(previous_root))
            .replace('PRODUCT_RELEASE', json.dumps(pin))
            .replace('HOME_CONFLICT_PATHS', json.dumps(HOME_CONFLICT_PATHS))
            .replace('WORKER_EXCEPTIONS', json.dumps(WORKER_EXCEPTIONS))
            .replace('NATIVE_REQUEST',json.dumps(is_native_pending(pending))))


def is_native_pending(pending):
    return (bool(pending) and pending.get('action')=='install' and pending.get('stage')=='setup'
            and pending.get('home_backend')=='c1-native-gate'
            and isinstance(pending.get('product_operation'),str)
            and re.fullmatch('[a-f0-9]{32}',pending['product_operation']) is not None)


def package_evidence(value):
    if not isinstance(value, dict):
        return {}
    facts = {key: value[key] for key in ('acceptance_read', 'terminal_read', 'manifest_read')
             if value.get(key) in ('unsafe', 'unavailable', 'inconsistent')}
    if 'manifest_read' not in facts and value.get('current_app_manifest') == 'present':
        facts['current_app_manifest'] = 'present'
    if 'acceptance_read' not in facts and value.get('acceptance') == 'observed':
        facts['acceptance'] = 'observed'
        if 'terminal_read' not in facts and value.get('terminal') == 'observed':
            facts['terminal'] = 'observed'
    return facts


def collect(remote, operation, pending=None):
    code=program(operation,pending)
    raw=remote.run('env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node',data=code.encode(),timeout=30)
    # Fixed outputs only, even if the remote shell returns unexpected bytes.
    try:
        value=json.loads(raw)
        if value in [dict(schema=1,status=s) for s in ('missing','unsafe','inconsistent','unavailable')]:return value
        if is_native_pending(pending):
            if value in ({'schema':1, 'status':'native-complete'}, {'schema':1, 'status':'native-previous'}):
                return value
            if (isinstance(value,dict) and value.get('schema')==1 and value.get('status')=='read'
                    and value.get('operation')=='consistent-not-admission' and value.get('worker')=='not-applicable'
                    and value.get('stage')=='root-deploy'):
                from .diagnostic_context import worker_summary
                result=dict(schema=1,status='read',operation='consistent-not-admission',
                            worker='not-applicable',stage='root-deploy')
                if facts := package_evidence(value.get('package_evidence')):
                    result['package_evidence'] = facts
                if value.get('failure'):result['failure']=worker_summary(value['failure'], native_install=True)
                return result
            return dict(schema=1,status='unsafe')
        fields = {'schema','status','operation','worker','python'}
        if (isinstance(value,dict) and fields <= set(value)
                and value['schema']==1 and value['status']=='read' and value['operation']=='consistent-not-admission'
                and value['worker'] in ('unclassified','exception-recorded')
                and value['python'] in ('system-default-unverified','private-bytes-match-unexecuted')):
            if set(value) == fields:
                return value
            if value.get('stage') == 'root-updater':
                from .diagnostic_context import WORKER_EXCEPTIONS, updater_failure_summary
                if 'failure' in value:
                    failure = value['failure']
                    if (not isinstance(failure, dict) or set(failure) != {'exception_type'}
                            or failure['exception_type'] not in WORKER_EXCEPTIONS):
                        return dict(schema=1,status='unsafe')
                    fields.add('failure')
                if (set(value) == fields | {'stage', 'updater_failure'} and
                        value['updater_failure'] == updater_failure_summary(value['updater_failure'])):
                    return value
    except (TypeError,ValueError):pass
    return dict(schema=1,status='unsafe')


def inspect_saved(store, profile, operation, secret, after_observe=None):
    """Read original records, then optionally enter a separately confirmed review."""
    from .transport import SSH
    program(operation)
    with store.lock(profile):
        matches = [p for p in store.profiles() if p['edition'] == 'root'
                   and (store.pending(p) or {}).get('action') == 'install'
                   and (store.pending(p) or {}).get('product_operation') == operation]
        if len(matches) != 1 or matches[0] != profile or profile['edition'] != 'root':
            raise ValueError('original_saved_root_profile_required')
        pending = store.pending(profile)
        if not pending or pending.get('stage') != 'coordinator-submitted':
            raise ValueError('original_submitted_install_required')
        program(operation, pending)  # Validate the exact local operation before SSH.
        directory = store.device_dir(profile)
        paths = [directory / name for name in ('profile.json', 'known_hosts', 'operation.json')]
        before = [path.read_bytes() for path in paths]
        try:
            remote = SSH.connect(profile, directory, secret, lambda *_: False, persist=False)
        except Exception as error:
            error.observation_phase = 'ssh-connect'
            raise
        try:
            result = collect(remote, operation, pending)
            if store.pending(profile) != pending or [path.read_bytes() for path in paths] != before:
                raise ValueError('original_host_records_changed')
            if after_observe is not None:
                # The passive contract ends here. The shared interactive review
                # requires separate confirmation before trusted support staging.
                return after_observe(remote,result)
            return result
        finally:
            remote.close()


# This is a snapshot of saved progress, never permission to resume or remove.
# In particular, "removing" is written BEFORE the package request.
REMOVAL_PROGRAM = READERS + r'''
 var base='/var/lib/clean-your-tv-installation/',expected=EXPECTED_BINDING;
 function check(condition){if(!condition)fail('inconsistent');}
 function record(path,limit){
  var raw=read(path,limit),value=parse(raw);
  // Only accept the compact Store encoding. Ambiguous JSON is not evidence.
  if(!value||typeof value!=='object'||Array.isArray(value)||
     !new Buffer(JSON.stringify(value),'utf8').equals(raw.bytes))fail('unsafe');
  return {bytes:raw.bytes,value:value};
 }
 // Inspect metadata only. Never open, acquire or create the worker locks.
 function locks(){
  try{
   var paths=['worker.lock','ownership.lock'];
   for(var i=0;i<paths.length;i++){
    var s=fs.lstatSync(base+paths[i]);
    if(!s.isFile()||s.uid!==0||s.nlink!==1||(s.mode&18)||s.size>4194304)return 'unsafe';
   }
   return 'regular';
  }catch(e){return e.code==='ENOENT'?'missing':'unknown';}
 }
 function snapshot(){
  if(process.getuid()!==0||typeof c.O_NOFOLLOW!=='number'||typeof c.O_NONBLOCK!=='number')fail('unsafe');
  var ownerPath=base+'operation.json',path=base+'clean-removal-'+expected.operation+'.json';
  var owner=record(ownerPath,4096),lease=owner.value;
  check(lease.schema===1&&lease.owner==='clean-removal'&&lease.terminal===false&&
        lease.id===expected.lease&&lease.journal==='product-'+expected.operation+'.json');
  var saved=record(path,4194304),r=saved.value;
  check(r.schema===1&&r.protocol==='clean-removal-v1'&&r.operation===expected.operation&&
        r.lease===expected.lease&&r.removal===expected.intent&&r.state==='recovery_required'&&
        r.stage===lease.stage&&r.final_fence===undefined&&Array.isArray(r.done));
  check(EXPECTED_STAGES.indexOf(r.stage)>=0&&r.packages&&typeof r.packages==='object'&&!Array.isArray(r.packages));
  var preview=r.packages['com.cleanyourtv.root.preview'];
  check(preview===undefined||preview&&['removing','terminal','absent'].indexOf(preview.state)>=0);
  var support='unknown';
  if(expected.upload&&Array.isArray(r.support_stages)){
   var matches=0;
   r.support_stages.forEach(function(entry){
    check(entry&&typeof entry.path==='string');
    if(entry.path===expected.upload)matches++;
   });
   check(matches<=1);
   support=matches?'recorded':'not-recorded';
  }
  var files=locks();
  check(read(path,4194304).bytes.equals(saved.bytes)&&read(ownerPath,4096).bytes.equals(owner.bytes));
  return {status:'matched',stage:r.stage,preview_record:preview?preview.state:'none',support_record:support,lock_files:files};
 }
 try{console.log(JSON.stringify(snapshot()));}
 catch(e){console.log(JSON.stringify({status:e.code==='ENOENT'?'missing':e.category||'unavailable'}));}
}());
'''

REMOVAL_PROGRESS = ('original-writers-fenced', 'controls-restored', 'package-removal',
                    'private-cleanup', 'restart-required')


def removal_program(pending):
    from .root_staging import product_path
    if (not isinstance(pending, dict) or pending.get('action') != 'uninstall'
            or pending.get('recovery_protocol') != 'clean-removal-v1'):
        return None
    binding = {key: pending.get('removal_target_' + key) for key in ('operation', 'intent', 'lease')}
    if not all(isinstance(v, str) and re.fullmatch('[a-f0-9]{32}', v) for v in binding.values()):
        return None
    upload = pending.get('product_payload')
    stages = pending.get('cleanup_stages')
    if (product_path(upload) and upload == pending.get('support_upload')
            and isinstance(stages, list) and stages and stages[-1] == upload):
        binding['upload'] = upload
    return (REMOVAL_PROGRAM.replace('EXPECTED_BINDING', json.dumps(binding))
            .replace('EXPECTED_STAGES', json.dumps(REMOVAL_PROGRESS)))


def removal_snapshot(value):
    """Keep saved observations separate from live package and Home evidence."""
    if isinstance(value, dict):
        if value.get('status') in ('unsafe', 'missing', 'inconsistent'):
            return {'status': value['status']}
        if (value.get('status') == 'matched' and value.get('stage') in REMOVAL_PROGRESS
                and value.get('preview_record') in ('none', 'removing', 'terminal', 'absent')
                and value.get('support_record') in ('unknown', 'recorded', 'not-recorded')
                and value.get('lock_files') in ('unknown', 'missing', 'unsafe', 'regular')):
            return {key: value[key] for key in ('status', 'stage', 'preview_record', 'support_record', 'lock_files')}
    return {'status': 'unavailable'}


def collect_removal(remote, pending):
    source = removal_program(pending)
    if source is not None:
        try:
            raw = remote.run('env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node',
                             data=source.encode(), timeout=15)
            if isinstance(raw, (bytes, str)) and len(raw) <= 512:
                return removal_snapshot(json.loads(raw))
        except (OSError, RuntimeError, TypeError, ValueError, RecursionError):
            pass
    return {'status': 'unavailable'}
