"""Explicit project removal with an ordinary reconnect/full-restart continuation.

Old installation receipts describe history. They are not permission to retain
the user's project keys or files after the user has requested their removal.
"""
import hashlib
import json
import re
from contextlib import ExitStack
from time import monotonic, sleep

from .errors import (TVRejected, UserError, TVCommandError, TV_STORAGE_FULL, CLEANUP_BOOT_ACTIONS,
                     OBSERVER_EXCEPTION_NAMES, OBSERVER_EXCEPTION_CODES,
                     OBSERVER_FILESYSTEM_OPERATIONS, ROOT_CLEANUP_ACCESS_REQUIRED, connection_interrupted, no_root_cleanup_details)
from .transport import LunaReplyUnconfirmed
from .package import RIBBON_APP, SCREENSAVER_APP, TILE_APP
from .package_identity import HOME_OVERLAY, ROOT_OVERLAY
from .recovery_state import REMOVAL_COMPONENTS, RETAINED_DIR_FLAGS

from .tv_sources import node_loader, trusted_source

# The isolated current build binds the Home ID. A legacy tool may detect
# the split, but cannot take ownership of its separate package.
PANELS = (RIBBON_APP, HOME_OVERLAY) if 'com.gathin.tvhome' == 'click.cytv.home' else (RIBBON_APP,)
APPS = ('com.local.nativehome', 'com.gathin.tvhome', 'com.cleanyourtv.updater', SCREENSAVER_APP, *PANELS)
RESTORE_INPUT_OBSERVED = 'restore-input-observed.json'
STARTUP_SERVICES = ('com.local.nativehome.service', 'com.gathin.tvhome.renewal')
RESTART_MESSAGE = 'Restart the TV completely, then choose Try again to finish removal.'

# Shared with Root's current trusted cleanup bundle. No retained TV source is
# executed, no arbitrary paths are accepted, and Root owner backups are untouched.
PRIVATE_CLEANUP_PROGRAM = r'''
var cleanupStep='runtime',cleanupDirectory;
(function(){
'use strict';
var fs=require('fs'),path=require('path'),c=require('constants'),zlib=require('zlib');
var bootProof=(function(){var module={exports:{}},exports=module.exports;
/* CYTV_BOOT_PROOF_CONTRACT */
return module.exports;}());
var input=JSON.parse(process.argv[process.argv.length-1]),uid=process.getuid();
if(['inventory','idle','sweep','stop','history','binding','root-package','boot-create','boot-probe','boot-retire','boot-release'].indexOf(input.action)<0)throw Error('invalid-cleanup-action');
var base='/media/developer/apps/usr/palm',publicRoot='/media/developer/temp';
if(input.connection==='root-ssh'){
 if(uid!==0)throw Error('root-access-required');
 publicRoot='/var/lib/clean-your-tv-installer';
}
var apps=['com.local.nativehome','com.gathin.tvhome','com.cleanyourtv.updater','com.cleanyourtv.screensaver','com.gathin.tvhome.ribbon'];
if(apps[1]==='click.cytv.home')apps.push('click.cytv.overlay');
var services=['com.local.nativehome.service','com.gathin.tvhome.renewal','com.cleanyourtv.updater.service'];
var reply={schema:1,present:[],blocked:[],root_present:[],startup_services:[],external_update_hint:null,resident_installer:false,staging_ids:input.staging_ids||[]};
if(!Array.isArray(reply.staging_ids)||reply.staging_ids.length>128||reply.staging_ids.some(function(id){return typeof id!=='string'||!/^[a-f0-9]{32}$/.test(id);}))throw Error('invalid-staging-scope');
function exists(p){try{return fs.lstatSync(p);}catch(e){if(e.code==='ENOENT')return null;throw e;}}
// Inspect fixed names without listing or following a symlinked ancestor.
function exact(p,dir){
 var parent=path.dirname(p);
 if(parent!==p&&!exact(parent,true))return null;
 var s=exists(p);if(s&&(s.isSymbolicLink()||(dir?!s.isDirectory():!s.isFile())))fail();
 return s;
}
function same(a,b){return a.dev===b.dev&&a.ino===b.ino;}
function fail(){throw Error('unsafe-path');}
var packageContainers=['/media/developer/apps','/media/developer/apps/usr',base,
 base+'/applications',base+'/packages',base+'/services'];
function ancestry(p){
 var chain=[];
 for(;;){
  var s=fs.lstatSync(p),container=packageContainers.indexOf(p)>=0;
  var legacy=p===publicRoot||p==='/media/developer'||
   apps.some(function(app){return p===base+'/applications/'+app;})||
   services.some(function(service){return p===base+'/services/'+service;});
  // Shared SDK containers can have different owners across firmware. Private
  // state and staging paths still use the existing ownership and mode checks.
  var shared=(container&&!(s.mode&3584))||(legacy&&s.uid===0&&(s.mode&4095)===511);
  if(!s.isDirectory()||s.isSymbolicLink()||(container&&(s.mode&3584))||
    (!shared&&[0,uid,5999].indexOf(s.uid)<0)||((s.mode&2)&&!shared&&!(s.uid===0&&(s.mode&512))))fail();
  chain.push({name:path.basename(p)||'/',stat:s});
  var parent=path.dirname(p);if(parent===p)return chain.reverse();p=parent;
 }
}
function at(p,expected,fn){
 var before=fs.lstatSync(p),fd=fs.openSync(p,c.O_RDONLY|c.O_DIRECTORY|c.O_NOFOLLOW),prior=process.cwd(),priorStat=fs.statSync('.');
 try{if(!before.isDirectory()||!same(before,fs.fstatSync(fd))||!same(before,expected))fail();process.chdir(p);if(!same(before,fs.statSync('.')))fail();return fn(fd);}
 finally{fs.closeSync(fd);process.chdir(prior);if(!same(priorStat,fs.statSync('.')))fail();}
}
function remove(p,expected,emptyOnly){
 // Scoped cancellation leaves package files and registrations to the vendor.
 // Only the original staging directory can be swept by this operation.
 if(input.hd_stage&&input.action==='sweep'&&path.dirname(p)!==publicRoot+'/cytv-'+input.hd_stage)fail();
 var chain=ancestry(path.dirname(p)),leaf=path.basename(p);
 var count=0;
 function walk(name,pin,depth){if(depth>32)fail();at(name,pin,function(fd){fs.readdirSync('.').forEach(function(child){
  if(++count>65536)fail();var item=fs.lstatSync(child);
  if(item.isDirectory()){walk(child,item,depth+1);if(!same(item,fs.lstatSync(child)))fail();fs.rmdirSync(child);}
  else{if(!item.isFile()&&!item.isSymbolicLink())fail();if(!same(item,fs.lstatSync(child)))fail();fs.unlinkSync(child);}
 });fs.fsyncSync(fd);});}
 // Enter each verified parent relative to the previous one. Opening the
 // full path again would let an intermediate symlink bypass the leaf pin.
 function enter(i){
  var parent=chain[i];
  at(parent.name,parent.stat,function(fd){
   if(i+1<chain.length){enter(i+1);return;}
   var s=fs.lstatSync(leaf);if(!same(s,expected))fail();
   if(s.isDirectory()){
    if(!emptyOnly)walk(leaf,s,0);if(!same(s,fs.lstatSync(leaf)))fail();fs.rmdirSync(leaf);
   }else{
    if(!s.isFile()&&!s.isSymbolicLink())fail();fs.unlinkSync(leaf);
   }
   fs.fsyncSync(fd);
  });
 }
 enter(0);
}
function blocked(scope,error){reply.blocked.push({scope:scope,reason:error.code==='EACCES'||error.code==='EPERM'?'permission-denied':'unsafe-path'});}
function visit(p,scope){try{var s=exists(p);if(!s)return;if(input.action==='sweep'||input.action==='root-package')remove(p,s);if(exists(p))reply.present.push(scope);}catch(e){blocked(scope,e);}}
// Catalog paths are never passed to local deletion. Only an exact project
// slot with matching package metadata is eligible for a privileged sweep.
function verifyResidue(directory,stat,app,service,area){
 ancestry(path.dirname(directory));
 function trusted(s){return s.uid===0||(s.uid===5999&&s.gid===5000);}
 if(!trusted(stat))fail();
 var file={app:'appinfo.json',package:'packageinfo.json',service:'services.json'}[area];
 at(directory,stat,function(){
  var metadata=fs.lstatSync(file);
  if(!metadata.isFile()||metadata.nlink!==1||metadata.size>65536||
     !trusted(metadata)||(metadata.mode&18))fail();
  var fd=fs.openSync(file,c.O_RDONLY|c.O_NOFOLLOW|c.O_NONBLOCK);
  try{
   if(!same(metadata,fs.fstatSync(fd)))fail();
   var bytes=new Buffer(metadata.size),offset=0;
   while(offset<bytes.length){
    var count=fs.readSync(fd,bytes,offset,bytes.length-offset,offset);
    if(!count)fail();offset+=count;
   }
   if(!same(metadata,fs.lstatSync(file))||fs.fstatSync(fd).size!==metadata.size)fail();
   var info=JSON.parse(bytes.toString('utf8'));
   if(!info||info.id!==(area==='service'?service:app))fail();
   if(area==='package'&&(info.app!==app||!Array.isArray(info.services)||
      info.services.length!==(service?1:0)||(service&&info.services[0]!==service)))fail();
  }finally{fs.closeSync(fd);}
 });
}
function rootResidue(directory,app,service,area){
 var scope=app+' '+area;
 try{
  var stat=exact(directory,true);if(!stat)return;
  if(input.action==='sweep'){
   verifyResidue(directory,stat,app,service,area);
   remove(directory,stat);
  }
  if(exact(directory,true))reply.present.push(scope);
 }catch(e){blocked(scope,e);}
}
function developerBlocked(scope,error){blocked(scope,error);reply.blocked[reply.blocked.length-1].developer_path=true;}
function retainEmptyDirectories(p,expected,flag){
 try{
  ancestry(path.dirname(p));
  var snapshot=[],index=0;
  var unchanged=function(a,b){
   return same(a,b)&&a.mode===b.mode&&a.uid===b.uid&&a.gid===b.gid&&
    a.mtime.getTime()===b.mtime.getTime()&&a.ctime.getTime()===b.ctime.getTime();
  };
  var visitDirectory=function(name,stat,depth,verify){
   if(depth>32||index>=4096||!stat.isDirectory()||stat.dev!==expected.dev||
      [0,uid,5999].indexOf(stat.uid)<0)fail();
   if(verify){
    if(!snapshot[index]||!unchanged(snapshot[index],stat))fail();
   }else snapshot.push(stat);
   index++;
   at(name,stat,function(fd){
    var children=fs.readdirSync('.');
    if(flag==='empty_package_dirs_retained'&&children.length)fail();
    children.sort().forEach(function(child){
     visitDirectory(child,fs.lstatSync(child),depth+1,verify);
    });
    if(!unchanged(stat,fs.fstatSync(fd)))fail();
   });
   if(!unchanged(stat,fs.lstatSync(name)))fail();
  };
  if(!unchanged(expected,exact(p,true)))return false;
  // Reopen the same directory tree to catch replacements and late entries.
  visitDirectory(p,expected,0,false);
  index=0;
  visitDirectory(p,exact(p,true),0,true);
  if(index!==snapshot.length)return false;
  reply[flag]=true;
  return true;
 }catch(e){return false;}
}
function packageBlock(p,stat,error){
 var row=reply.blocked[reply.blocked.length-1];
 row.operation=error.syscall;
 row.code=error.code;
 row.residue='unknown';
 try{
  if(!stat||!same(stat,exact(p,true)))return;
  at(p,stat,function(){
   var names=fs.readdirSync('.');
   row.residue=!names.length?'empty':names.length===1&&names[0]==='packageinfo.json'&&
    fs.lstatSync(names[0]).isFile()?'metadata':'other';
  });
 }catch(ignore){}
}
function developerVisit(p,scope,app){
 var s;
 var emptyService=scope===app+' service'&&Array.isArray(input.allow_empty_services)&&input.allow_empty_services.indexOf(app)>=0;
 var packageSlot=scope===app+' package';
 var emptyPackage=packageSlot&&Array.isArray(input.allow_empty_packages)&&input.allow_empty_packages.indexOf(app)>=0;
 var allowEmpty=emptyPackage?'empty_package_dirs_retained':emptyService?'empty_service_dirs_retained':
  input.allow_empty_helper===true&&scope===apps[0]+' app'?'empty_helper_dirs_retained':null;
 try{
  s=exact(p,!!app);if(!s)return true;
  if(app&&input.action==='inventory'){
   ancestry(path.dirname(p)); // Keep the existing foreign-ancestor checks.
   if([0,uid,5999,501,1001].indexOf(s.uid)<0)fail();
   if(reply.footprints.indexOf(app)<0)reply.footprints.push(app);
   var parent=fs.lstatSync(path.dirname(p)),groups=process.getgroups();
   var permits=function(stat,bits){
    var shift=stat.uid===uid?6:groups.indexOf(stat.gid)>=0?3:0;
    return ((stat.mode>>shift)&bits)===bits;
   };
   if((!permits(s,7)||!permits(parent,3))&&reply.protected_targets.indexOf(app)<0)
    reply.protected_targets.push(app);
  }
  if(input.action==='sweep'){
   try{remove(p,s);}
   catch(e){
    if(allowEmpty&&(e.code==='EACCES'||e.code==='EPERM')){
     var current=exact(p,true);
     if(current&&same(s,current)&&retainEmptyDirectories(p,current,allowEmpty))return false;
    }
    throw e;
   }
  }else if(allowEmpty&&input.action==='inventory'&&retainEmptyDirectories(p,s,allowEmpty))return false;
  if(!exact(p,!!app))return true;
  reply.present.push(scope);
 }catch(e){
  if(!app&&!s&&(e.code==='EACCES'||e.code==='EPERM'))reply.legacy_registrations_unverified=true;
  else{
   developerBlocked(scope,e);
   if(packageSlot&&input.action==='sweep')packageBlock(p,s,e);
  }
 }
}
function rootHint(p,scope){try{if(exists(p))reply.root_present.push(scope);}catch(e){if(e.code==='EACCES')reply.root_present.push(scope);else blocked(scope,e);}}
// Every boot identity/proof rule lives in the shared host-bundled contract.
if(input.action.indexOf('boot-')===0){
 var bootReply=bootProof.run(input,function(step,directory){cleanupStep=step;if(directory)cleanupDirectory=directory;});
 Object.keys(bootReply).forEach(function(key){reply[key]=bootReply[key];});
 process.stdout.write(JSON.stringify(reply));return;
}
if(input.action==='root-package'){
 var strips=['com.cleanyourtv.root.ribbon.popup'];
 if('com.cleanyourtv.root.preview'==='click.cytv.root.home')strips.push('click.cytv.root.overlay');
 if(uid!==0||apps.concat(['com.cleanyourtv.root.preview','com.cleanyourtv.root.updater','com.cleanyourtv.system.updater'],strips).indexOf(input.app)<0)throw Error('invalid-root-package');
 var service=apps.indexOf(input.app)>=0?services[apps.indexOf(input.app)]:strips.indexOf(input.app)<0&&input.app+'.service';
 if(input.checked_preview===true){
  if(input.app!=='com.cleanyourtv.root.preview')fail();
  // Before provisioning there may be no package receipt. Validate every
  // remaining slot before the first deletion. Never recurse into an empty
  // slot which gained children after inspection.
  var slots=[];
  try{
   [['applications',input.app,'app'],['services',service,'service'],['packages',input.app,'package']].forEach(function(item){
    var p=base+'/'+item[0]+'/'+item[1],s=exact(p,true);
    if(!s)return;
    ancestry(path.dirname(p));
    var empty=at(p,s,function(){return fs.readdirSync('.').length===0;});
    if(!empty)verifyResidue(p,s,input.app,service,item[2]);
    slots.push({path:p,stat:s,empty:empty});
   });
   slots.forEach(function(slot){remove(slot.path,slot.stat,slot.empty);});
  }catch(e){blocked('preview',e);}
  process.stdout.write(JSON.stringify(reply));return;
 }
 visit(base+'/applications/'+input.app,input.app+' app');if(service)visit(base+'/services/'+service,input.app+' service');visit(base+'/packages/'+input.app,input.app+' package');
 process.stdout.write(JSON.stringify(reply));return;
}
// Root preflight can provision the shared Python cache before installing anything.
// Leave it in place and use actual Root component and ownership state as the fence.
['clean-your-tv-root','clean-your-tv-installation','clean-your-tv-root-updater','clean-your-tv-system-updater'].forEach(function(name){rootHint('/var/lib/'+name,name);});
rootHint('/var/webos-profile/override/clean-your-tv-root.json','root-profile');
services.slice(0,2).forEach(function(service){
 if(input.guard_owner){
  try{if(exact(base+'/services/'+service+'/service.js',false))reply.startup_services.push(service);}
  catch(e){developerBlocked('startup-service '+service,e);}
  return;
 }
 try{var dir=base+'/services/'+service,s=exists(dir);if(s&&s.isDirectory()){ancestry(path.dirname(dir));at(dir,s,function(){var source=exists('service.js');if(source&&source.isFile())reply.startup_services.push(service);});}}catch(e){blocked('startup-service '+service,e);}});
try{
 var journal=base+'/services/'+services[2]+'/state/transaction.json',transactionStat=exists(journal);
 if(transactionStat){ancestry(path.dirname(journal));if(!transactionStat.isFile()||transactionStat.nlink!==1||transactionStat.size>5242880)fail();
  var transactionFd=fs.openSync(journal,c.O_RDONLY|c.O_NOFOLLOW|c.O_NONBLOCK),bytes=new Buffer(transactionStat.size),offset=0;
  try{if(!same(transactionStat,fs.fstatSync(transactionFd)))fail();while(offset<bytes.length){var count=fs.readSync(transactionFd,bytes,offset,bytes.length-offset,offset);if(count<=0)fail();offset+=count;}if(!same(transactionStat,fs.lstatSync(journal)))fail();}
  finally{fs.closeSync(transactionFd);}
  // This is a historical hint, not proof that an external job is still active.
  // It moves the ordinary restart earlier, never blocks post-boot own cleanup.
  try{var transaction=JSON.parse(bytes.toString());if(transaction.schema===1&&['installing','rolling-back','recovery-required'].indexOf(transaction.status)>=0)reply.external_update_hint=transaction.status;}catch(ignored){}
 }
}catch(ignored){}
var installerRoots=['/media/developer/.cytv-installer','/tmp/.cytv-installer'];
var rootInstaller='/var/lib/clean-your-tv-installer', rootPrivate=rootInstaller+'/private';
if(uid===0)installerRoots.push('/tmp/.cytv-installer-root',rootInstaller);
else installerRoots.push('/.cytv-installer');
function privateInstaller(root){
 if(root===rootInstaller)root=rootPrivate;
 if(root!=='/.cytv-installer'&&root!==rootPrivate)return;
 var s=exists(root);if(!s)return;
 if(!s.isDirectory()||s.isSymbolicLink()||s.uid!==uid||(s.mode&4095)!==448)fail();
 for(var p=root;;p=path.dirname(p)){
  var parent=fs.lstatSync(p);
  if(!parent.isDirectory()||parent.isSymbolicLink()||(parent.uid!==0&&parent.uid!==uid)||
     ((parent.mode&18)&&!(parent.uid===0&&(parent.mode&512)))||
     (root===rootPrivate&&parent.uid!==0))fail();
  if(path.dirname(p)===p)break;
 }
}
if(input.guard_owner){
 try{
  var selected=input.cancellation, owned=null, hasOwner=false;
  var receipt=input.missing_capsule;
  if(receipt){
   var candidates=receipt.roots.filter(function(root){
    return exact(root+'/operations/'+receipt.operation,true);
   });
   if(candidates.length>1){reply.owner_conflict=true;fail();}
   if(candidates.length===1)selected=candidates[0];
  }
  // Check all other roots first. A cancellation can publish a marker only
  // inside the exact inherited reservation, and it grants no other scope.
  installerRoots.forEach(function(root){
   var a=(root===rootInstaller?rootPrivate:root)+'/active',stat=exists(a);
   if(stat){
    ancestry(a);
    var names=fs.readdirSync(a);
    if(!names.length)return;
    if(root!==selected||receipt&&names.indexOf('owner-'+receipt.operation+'.json')<0&&
       names.indexOf('cancel-removal.json')<0){reply.owner_conflict=true;fail();}
    hasOwner=true;
   }
  });
  if(selected){
   var cancellationInput={root:selected,public_root:input.public_root,plan:input.plan,goal:input.removal,
                          finalizing:input.finalizing,retire:input.action==='history',
                          inspect:input.action==='binding'||input.inspect_only===true,receipt:receipt};
   try{owned=/* CYTV_OWNED_CANCELLATION */null;}
   catch(e){
    // Old history is optional once both reservation paths are absent.
    // The ordinary writer and package checks still apply before removal.
    if(hasOwner||e.cancelReservation||
       receipt&&exact(selected+'/operations/'+receipt.operation+'/reservation',true))throw e;
    blocked('installer-private',e);owned={};
   }
   reply.cancellation=owned;
   var active=selected+'/active', current=exists(active);
   if(current&&fs.readdirSync(active).length&&(!owned.reservation||!same(current,owned.reservation))){
    reply.owner_conflict=true;fail();
   }
  }
 }catch(e){if(!reply.owner_conflict)reply.owner_unverified=true;process.stdout.write(JSON.stringify(reply));return;}
}
if(input.action==='binding'){
 var binding=reply.cancellation;
 reply.reservation=binding&&binding.interrupted?'interrupted':binding&&binding.reservation?'matched':'absent';
 process.stdout.write(JSON.stringify(reply));return;
}
installerRoots.forEach(function(root){try{privateInstaller(root);var operations=(root===rootInstaller?rootPrivate:root)+'/operations';if(exists(operations)){ancestry(operations);var ids=fs.readdirSync(operations);reply.resident_installer=reply.resident_installer||ids.length>0;ids.forEach(function(id){if(/^[a-f0-9]{32}$/.test(id)&&reply.staging_ids.indexOf(id)<0)reply.staging_ids.push(id);});if(reply.staging_ids.length>128)fail();}}catch(e){blocked('installer-private',e);}});
if(input.action==='history'){
 installerRoots.forEach(function(root){try{
  if(input.hd_stage&&selected!==root)return;
  privateInstaller(root);
  // Releasing the owned reservation opens ordinary installation again.
  // Retire its exact operation only, without sweeping any successor's root.
  if(selected===root){
   var opdir=root+'/operations/'+(receipt?receipt.operation:input.plan.operation),stat=exists(opdir);
   if(stat)remove(opdir,stat);
  }
  else if(root===rootInstaller){
   // This disjoint Root public staging root was already guarded on entry.
   var stageRoot=exists(root);
   if(stageRoot)remove(root,stageRoot);
  }else{
   if(exists(root+'/active')&&fs.readdirSync(root+'/active').length)fail();
   var operations=root+'/operations';
   if(exists(operations))fs.readdirSync(operations).forEach(function(id){
    var entry=operations+'/'+id;
    if(input.staging_ids.indexOf(id)>=0){
     if(exists(entry+'/reservation')||exists(root+'/active')&&fs.readdirSync(root+'/active').length)fail();
     remove(entry,fs.lstatSync(entry));
    }
   });
  }
  var directory=root+'/operations';
  [directory,root+'/active',root].forEach(function(name){
   try{fs.rmdirSync(name);}catch(e){if(['ENOENT','ENOTEMPTY','EEXIST'].indexOf(e.code)<0)throw e;}
  });
 }catch(e){blocked('installer-private',e);}});
 process.stdout.write(JSON.stringify(reply));return;
}
if(input.action==='idle'){
 // File absence alone cannot prove that a deleted service or installer stopped.
 var prefixes=installerRoots.concat([publicRoot+'/cytv-', '/var/lib/clean-your-tv-', '/tmp/cytv-', '/tmp/clean-your-tv-']);
 var targets=apps.concat(services);
 var componentNames=['helper','home','updater','screensaver','ribbon','overlay'].slice(0,apps.length)
   .concat(['helper-service','renewal-service','updater-service']);
 var componentPaths=apps.map(function(app){return base+'/applications/'+app;})
  .concat(services.map(function(service){return base+'/services/'+service;}));
 var shellPrefixes=prefixes.concat(componentPaths);
 var afterStop=input.after_stop===true,waitForIdle=input.wait_for_idle===true,idleDeadline=Date.now()+8000;
 var drainDeadline=Date.now()+20000, drainKinds=[];
 var drainServices=Array.isArray(input.drain_services)?input.drain_services:[];
 if(drainServices.indexOf(services[0])>=0)drainKinds.push('helper-service');
 if(drainServices.indexOf(services[1])>=0)drainKinds.push('renewal-service');
 var hasNoUserspace=function(directory){
  var stat=fs.readFileSync(directory+'/stat','utf8'),close=stat.lastIndexOf(')');
  if(close<0)return false;
  var fields=stat.slice(close+1).trim().split(/\s+/);
  // State (field 3) and flags (field 9, PF_KTHREAD) from proc_pid_stat.
  return fields[0]==='Z'||fields[0]==='X'||(Number(fields[6])&0x00200000)!==0;
 };
 var readProcLink=function(file,args,argc){
  try{args.push(fs.readlinkSync(file).replace(/ \(deleted\)$/,''));}
  catch(e){
   if(e.code==='ENOENT')return;
   reply.process_links_unreadable=true;
   // After startup shutdown, the readable command
   // line identifies project invocations even if Linux restricts these links.
   if(afterStop&&(e.code==='EACCES'||e.code==='EPERM')&&
      (argc>0||hasNoUserspace(path.dirname(file))))return;
   throw e;
  }
 };
 var under=function(arg,prefix){return arg===prefix||arg.indexOf(prefix+'/')===0;};
 var readOnlyShell=function(command){
  // Single literal commands only. Shell expansions, redirections and compounds
  // can hide a delayed writer before its child appears in /proc.
  return /^(?:printf|echo)(?:[ \t]+(?:[\w./:%+-]+|'[\w./:%+-]+'|"[\w./:%+-]+"))+[ \t]*$/.test(command);
 };
 var projectMatch=function(args){
  // Match complete IDs and owned paths in individual arguments or proc links.
  for(var i=0;i<targets.length;i++){
   if(args.indexOf(targets[i])>=0||args.some(function(arg){return under(arg,componentPaths[i]);}))
    return componentNames[i];
  }
  if(args.some(function(arg){return prefixes.some(function(prefix){
   return under(arg,prefix)||(/[-]$/.test(prefix)&&arg.indexOf(prefix)===0);
  });}))return 'project-path';
  if(/(^|\/)(sh|ash|bash|dash|zsh|ksh)$/.test(args[0])&&args.some(function(arg,index){
   if(index===2&&(args[0]==='sh'||args[0]==='/bin/sh')&&args[1]==='-c'&&readOnlyShell(arg))return false;
   return apps.some(function(app){return arg.indexOf(app)>=0;})||
    shellPrefixes.some(function(prefix){return arg.indexOf(prefix)>=0;});
  }))return 'shell-command';
 };
 var packageSender=function(args,prefix){
  return args.some(function(arg){return arg.indexOf(prefix)===0;})&&
   args.some(function(request){try{return apps.indexOf(JSON.parse(request).id)>=0;}catch(e){return false;}});
 };
 var isInstaller=function(args){
  return args.some(function(arg){return installerRoots.some(function(root){
   return arg===root||arg.indexOf(root+'/')===0;});})||
   args.some(function(arg){return arg.indexOf('no-root-original-stream-v1')>=0&&
    /"command":"(?:start|prepare|worker|upload-artifact|upload-configuration|config-claim|config-result|release)"/.test(arg);})||
   args.some(function(arg){return arg===services[2]||arg.indexOf(base+'/services/'+services[2])===0;})||
   packageSender(args,'luna://com.webos.appInstallService/dev/');
 };
 var onlyDraining;
 var recordProcess=function(args,homebrew,argv){
  var installer=homebrew||isInstaller(args), match=projectMatch(args);
  if(installer)reply.installer_running=true;
  if(!match&&!installer)return false;
  [match,homebrew?'homebrew':installer?'installer':null].forEach(function(kind){
   if(kind&&reply.process_matches.indexOf(kind)<0)reply.process_matches.push(kind);
  });
  reply.project_running=true;
  // Only original argv identifies a package runtime. A proc link or another
  // program's argument can identify a blocker, never a delegation target.
  var helper=componentPaths[0], node=argv[0]==='node'||argv[0]==='/usr/bin/node';
  var controller=node&&argv[1]===helper+'/native.js';
  var relay=argv[0]===helper+'/relay';
  var helperApp=controller||relay||argv[0]===helper+'/detach'||(node&&argv[1]===helper+'/helper-entry.js');
  var webApp=argv.length===2&&['/usr/bin/WebProcess','/usr/bin/QtWebProcess','/usr/bin/WebAppMgr'].indexOf(argv[0])>=0;
  var homeApp=webApp&&argv[1]===apps[1],ribbonApp=webApp&&apps.slice(4).indexOf(argv[1])>=0;
  var host=node&&argv.length===3&&argv[1]==='/usr/bin/run-js-service';
  if(controller)reply.helper_controller_running=true;
  if(relay)reply.helper_relay_running=true;
  if(homeApp)reply.home_app_running=true;
  if(ribbonApp)reply.ribbon_app_running=true;
  if(host&&argv[2]===services[0])reply.helper_service_host_running=true;
  if(host&&argv[2]===services[1])reply.home_service_host_running=true;
  if(!installer&&!helperApp&&!homeApp&&!ribbonApp&&!host)reply.project_path_reference_running=true;
  if(afterStop&&!installer&&((helperApp&&input.allow_helper_app===true)||(homeApp&&input.allow_home_app===true)||
     (ribbonApp&&input.allow_ribbon_app===true))){
   reply.package_runtime_running=true;
  }else{
   reply.active_project_running=true;reply.idle=false;
   if(installer||drainKinds.indexOf(match)<0)onlyDraining=false;
  }
  return true;
 };
 var checkIdle=function(){
  reply.idle=true;
  reply.proc_enumerated=false;
  reply.project_running=false;reply.active_project_running=false;reply.package_runtime_running=false;
  reply.helper_controller_running=false;reply.helper_relay_running=false;
  reply.helper_service_host_running=false;reply.home_service_host_running=false;reply.home_app_running=false;reply.ribbon_app_running=false;reply.project_path_reference_running=false;
  reply.process_matches=[];
  onlyDraining=true;
  reply.installer_running=false;
  reply.process_cmdline_unreadable=false;reply.process_links_unreadable=false;
  reply.opaque_interpreter=false;reply.process_limit_exceeded=false;
  // Keep observed Homebrew activity even if it exits during this poll.
  try{var proc='/proc/',pids=fs.readdirSync(proc).filter(function(pid){return /^[1-9][0-9]*$/.test(pid)&&Number(pid)!==process.pid;});
   reply.proc_enumerated=pids.length<=4096;
   if(pids.length>4096){reply.idle=false;reply.process_limit_exceeded=true;}
   pids.forEach(function(pid){try{
    var args,argc;
    try{args=fs.readFileSync(proc+pid+'/cmdline','utf8').split('\0').filter(Boolean);argc=args.length;}
    catch(e){if(e.code!=='ENOENT'||exists(proc+pid))reply.process_cmdline_unreadable=true;throw e;}
    var homebrew=packageSender(args,'luna://org.webosbrew.hbchannel.service/install');
    if(homebrew)reply.homebrew_observed=true;
    if(recordProcess(args,homebrew,args))return;
    readProcLink(proc+pid+'/exe',args,argc);
    readProcLink(proc+pid+'/cwd',args,argc);
    if(recordProcess(args,false,args.slice(0,argc)))return;
    // Known LS2 launcher with an explicit service ID. Project IDs and
    // project paths were already checked above.
    var serviceLauncher=afterStop&&argc===3&&/(^|\/)node$/.test(args[0])&&
     args[1]==='/usr/bin/run-js-service'&&/^[a-zA-Z0-9_-]+(?:[.][a-zA-Z0-9_-]+)+$/.test(args[2]);
    // Interpreter flags do not establish the script's identity.
    if(!serviceLauncher&&args.some(function(arg){return /(^|\/)(node|python[0-9.]*)$/.test(arg);})&&
       (argc<2||!/^\/.*[.](js|cjs|mjs|py|pyc)$/.test(args[1]))){reply.idle=false;reply.opaque_interpreter=true;}
   }catch(e){if(e.code!=='ENOENT'||exists(proc+pid))reply.idle=false;}});
  }catch(e){reply.idle=false;}
  // LS2 may acknowledge disable before the activity completion and idle
  // timer finish. Only the acknowledged startup services get extra time.
  var now=Date.now();
  if(waitForIdle&&reply.active_project_running&&(now<idleDeadline||(onlyDraining&&now<drainDeadline))){
   setTimeout(checkIdle,250);return;
  }
  process.stdout.write(JSON.stringify(reply));
 };
 checkIdle();return;
}
function helperState(state){
 ancestry(path.dirname(state));var s=fs.lstatSync(state);
 // Published Helper accepts legacy shared state0777 when chmod is unavailable.
 // Only this exact directory is relaxed; at() pins it without following links.
 if(!s.isDirectory()||s.isSymbolicLink()||[0,uid,5999].indexOf(s.uid)<0||((s.mode&2)&&(s.mode&4095)!==511))fail();
 return s;
}
if(input.action==='stop'){
 var state=base+'/applications/'+apps[0]+'/state',s=null;
 try{
  s=input.guard_owner?exact(state,true):exists(state);
  // An already removed, proven idle Helper has no reader for a new Stop latch.
  if(s&&input.allow_empty_helper===true){
   var helper=path.dirname(state);
   if(retainEmptyDirectories(helper,exact(helper,true),'empty_helper_dirs_retained'))s=null;
  }
 }
 catch(e){if(input.guard_owner)developerBlocked('helper-control',e);else blocked('helper-control',e);}
 if(s)try{
  helperState(state);
  (function(){
   /* CYTV_HELPER_STORAGE_LOADER */
   try{load('./state-permissions').requestStop(state,{legacyCleanup:true,expectedDirectory:s});}
   catch(error){
    // Only the canonical refusal for this exact leaf can take the restart path.
    // Other Stop failures (including generation/latch failures) still block.
    var event=error.contractEvents&&error.contractEvents[0];
    if(!event||event.field!=='control'||event.expected!=='single-regular-file'||
       !at(state,s,function(){
        var control=exists('control.json');
        return control&&control.isDirectory();
       }))throw error;
    reply.invalid_stop_record=true;
   }
  }());
 }catch(e){blocked('helper-control',e);}
 var deadline=Date.now()+8000;
 var stopped=function(){var running=false;
  try{
   var pidFile=state+'/controller.pid',pidStat=input.guard_owner&&!exact(state,true)?null:exists(pidFile);
   if(pidStat){
    helperState(state);
    if(pidStat.isDirectory()||(pidStat.isFile()&&pidStat.nlink===1&&pidStat.size>32)){
     reply.invalid_stop_record=true;
    }else{
     if(!pidStat.isFile()||pidStat.nlink!==1)fail();
     var text=fs.readFileSync(pidFile,'utf8').trim();
     if(!/^[1-9][0-9]{0,8}$/.test(text))reply.invalid_stop_record=true;
     else try{
      var args=fs.readFileSync('/proc/'+text+'/cmdline','utf8').split('\0');
      if(args[0]===apps[0]||args.indexOf(base+'/applications/'+apps[0]+'/native.js')>=0){
       process.kill(Number(text),0);running=true;
      }
     }catch(e){if(e.code!=='ENOENT'&&e.code!=='ESRCH')throw e;}
    }
   }
  }
  catch(e){if(input.guard_owner)developerBlocked('helper-control',e);else blocked('helper-control',e);}
  if(running&&Date.now()<deadline){setTimeout(stopped,100);return;}
  reply.controller_running=running;process.stdout.write(JSON.stringify(reply));
 };stopped();return;
}
if(input.guard_owner){reply.footprints=[];reply.protected_targets=[];reply.legacy_registered=[];reply.legacy_registration_absent=[];}
// Only the next unclaimed slot is expected to be empty after an earlier
// package has passed readback. The active reservation was inspected above.
if(input.install_slot){
 var slotIndex=apps.indexOf(input.install_slot);
 if(input.action!=='inventory'||!input.guard_owner||!input.inspect_only||!input.plan||
    slotIndex<0||slotIndex>1)fail();
 apps=[apps[slotIndex]];services=[services[slotIndex]];
}
apps.forEach(function(app,index){
 function project(p,area){
  if(input.guard_owner)developerVisit(base+p,app+' '+area,app);
  else if(input.connection==='root-ssh')rootResidue(base+p,app,services[index],area);
  else visit(base+p,app+' '+area);
 }
 project('/applications/'+app,'app');project('/packages/'+app,'package');if(services[index])project('/services/'+services[index],'service');
});
if(input.guard_owner){
 var legacy='/var/palm/ls2-dev',pub=legacy+'/services/pub';
 try{reply.legacy_layout=!!exact(pub,true);}
 catch(e){
  if(e.code==='EACCES'||e.code==='EPERM')reply.legacy_registrations_unverified=true;
  else developerBlocked('registrations legacy-public',e);
 }
 if(reply.legacy_layout){
  var missingPeers=0;
  var registrations=function(folder,ids,suffix,peer){
   var dir=legacy+'/'+folder;
   try{
    if(!exact(dir,true)){if(peer)missingPeers++;return;}
   }catch(e){
    if(e.code==='EACCES'||e.code==='EPERM')reply.legacy_registrations_unverified=true;
    else developerBlocked('registrations '+folder,e);
    return;
   }
   ids.forEach(function(id){
    var name=id+suffix,n=reply.present.length;
    var absent=developerVisit(dir+'/'+name,'registration '+name);
    if(!peer){
     var app=apps[services.indexOf(id)];
     if(absent)reply.legacy_registration_absent.push(app);
     else if(reply.present.length>n)reply.legacy_registered.push(app);
    }
   });
  };
  registrations('services/pub',services,'.service',false);
  registrations('services/prv',services,'.service',true);
  registrations('roles/pub',apps.concat(services),'.json',true);
  registrations('roles/prv',apps.concat(services),'.json',true);
  // Only ENOENT on all peers, with every public service accounted for.
  // Keep the audit limitation even for this known Developer Mode layout.
  if(missingPeers){
   if(missingPeers===3&&!reply.legacy_registrations_unverified&&
      reply.legacy_registration_absent.length+reply.legacy_registered.length===services.length)
    reply.legacy_public_only=true;
   reply.legacy_registrations_unverified=true;
  }
 }
}
if(!input.guard_owner)installerRoots.forEach(function(root){try{privateInstaller(root);visit(root,'installer-private');}catch(e){blocked('installer-private',e);}});
// Only fixed project registration names. Existing foreign roles/routes are not
// inferred to belong to this project merely because they reference an app.
['services.d','roles.d','client-permissions.d','api-permissions.d','manifests.d','groups.d'].forEach(function(folder){
 var dir='/var/luna-service2-dev/'+folder;
 try{if(!exists(dir))return;ancestry(dir);}catch(e){blocked('registrations '+folder,e);return;}
 // Developer Mode can search the registry without being allowed to list it.
 apps.concat(services).forEach(function(id){
  ['.json','.service','.app.json','.api.json','.group.json','.groups.json','.manifest.json','.package.json','.permissions.json'].forEach(function(suffix){
   var name=id+suffix;visit(dir+'/'+name,'registration '+name);
  });
 });
});
// Inspect only the small IPK control member, never extract an archive or trust
// the cytv-* directory prefix alone. Foreign payloads remain in place.
function controlIdentity(file,done){var fd,stat,raw;
 try{ancestry(path.dirname(file));stat=fs.lstatSync(file);if(!stat.isFile()||stat.nlink!==1)fail();fd=fs.openSync(file,c.O_RDONLY|c.O_NOFOLLOW|c.O_NONBLOCK);if(!same(stat,fs.fstatSync(fd)))fail();
  var read=function(n,offset){var b=new Buffer(n);if(fs.readSync(fd,b,0,n,offset)!==n)fail();return b;};
  if(read(8,0).toString()!=='!<arch>\n')fail();var offset=8,count=0;
  while(offset+60<=stat.size&&++count<=4){var h=read(60,offset),name=h.slice(0,16).toString().trim().replace(/\/$/,''),sizeText=h.slice(48,58).toString().trim();if(h.slice(58).toString()!=='`\n'||!/^\d+$/.test(sizeText))fail();var size=Number(sizeText);offset+=60;if(offset+size>stat.size)fail();if(name==='control.tar.gz'){if(size>65536)fail();raw=read(size,offset);}offset+=size+(size%2);}
  if(!raw||!same(stat,fs.lstatSync(file)))fail();fs.closeSync(fd);fd=null;
 }catch(e){if(fd!==undefined&&fd!==null)fs.closeSync(fd);done(e);return;}
 var unzip=zlib.createGunzip(),parts=[],length=0,finished=false;
 function finish(error,value){if(finished)return;finished=true;done(error,value,stat);}
 unzip.on('data',function(b){length+=b.length;if(length>65536){unzip.destroy();finish(Error('unsafe-path'));}else parts.push(b);});
 unzip.on('error',finish);unzip.on('end',function(){try{var tar=Buffer.concat(parts,length),offset=0,app=null;
  while(offset+512<=tar.length){var h=tar.slice(offset,offset+512),name=h.slice(0,100).toString().replace(/\0.*$/,'').replace(/^\.\//,''),size=parseInt(h.slice(124,136).toString().replace(/\0.*$/,'').trim(),8);offset+=512;if(!name)break;if(!isFinite(size)||size<0||offset+size>tar.length)fail();
   if(name==='control'){var text=tar.slice(offset,offset+size).toString(),match=text.match(/^Package: ([a-zA-Z0-9_.-]+)\s*$/m);if(!match||app!==null)fail();app=match[1];}offset+=Math.ceil(size/512)*512;}
  if(!same(stat,fs.lstatSync(file)))fail();finish(null,app);
 }catch(e){finish(e);}});unzip.end(raw);
}
var stages=[];try{if(exists(publicRoot)){ancestry(publicRoot);stages=fs.readdirSync(publicRoot).filter(function(name){return /^cytv-[a-f0-9]{32}$/.test(name);});}}catch(e){blocked('installer-staging',e);}
if(input.hd_stage)stages=stages.filter(function(name){return name==='cytv-'+input.hd_stage;});
function next(){if(!stages.length){process.stdout.write(JSON.stringify(reply));return;}var stage=stages.shift(),dir=publicRoot+'/'+stage,known=reply.staging_ids.indexOf(stage.slice(5))>=0,pin,files,owned=false;
 try{pin=fs.lstatSync(dir);if(!pin.isDirectory()||pin.isSymbolicLink()){if(known)visit(dir,'installer-staging');next();return;}files=fs.readdirSync(dir);}catch(e){if(known)blocked('installer-staging',e);next();return;}
 function retire(name,expected){if(!expected)return;owned=true;try{if(!same(pin,fs.lstatSync(dir)))fail();if(input.action==='sweep')remove(dir+'/'+name,expected);if(exists(dir+'/'+name))reply.present.push('installer-staging '+name);}catch(e){blocked('installer-staging',e);}}
 function file(){if(!files.length){try{if(input.action==='sweep'&&(known||owned)&&same(pin,fs.lstatSync(dir))&&!fs.readdirSync(dir).length)fs.rmdirSync(dir);}catch(e){blocked('installer-staging',e);}next();return;}
  var name=files.shift(),index=['helper.ipk','launcher.ipk','updater.ipk','screensaver.ipk','ribbon.ipk','overlay.ipk','tile-no-root.ipk','prior-home.ipk'].indexOf(name);if(index<0){if(known)retire(name,exists(dir+'/'+name));file();return;}
  controlIdentity(dir+'/'+name,function(error,app,expected){if(error){if(known)retire(name,exists(dir+'/'+name));file();return;}if(app===(name==='tile-no-root.ipk'?'io.github.razdva122.cytvinstaller':name==='prior-home.ipk'?apps[1]:apps[index]))retire(name,expected);file();});
 }file();
}next();
}());
'''.replace('/* CYTV_BOOT_PROOF_CONTRACT */', trusted_source('boot-proof')).replace(
    '/* CYTV_HELPER_STORAGE_LOADER */', node_loader(('state-permissions', 'contract-events')))


def _program(request):
    # Keep the SSH exec request tiny; old TV SSH servers reject long argv.
    source = PRIVATE_CLEANUP_PROGRAM
    if request.get('cancellation') or request.get('missing_capsule'):
        from .no_root_cancellation import COMPANION_SOURCE, SOURCE, cancellation_source
        from .no_root_observer import PROGRAM, companion_source
        plan = request.get('plan') or request.get('missing_capsule') or {}
        if plan.get('tile') is True or plan.get('ribbon') is True or plan.get('maintenance'):
            cancellation = cancellation_source(companion_source(PROGRAM, tile=plan.get('tile') is True,
                screensaver=plan.get('screensaver') is True, maintenance=plan.get('maintenance'),
                ribbon=plan.get('ribbon') is True))
        else:
            cancellation = COMPANION_SOURCE if plan.get('screensaver') is True else SOURCE
        source = source.replace('/* CYTV_OWNED_CANCELLATION */null', cancellation)
    if request.get('action') in CLEANUP_BOOT_ACTIONS:
        # Semantic failure envelope follows the observer protocol: SSH completion
        # is not cleanup success. The host refuses it before using any proof.
        source = "try {\n" + source + r"""
} catch(error) {
 function category(value,allowed){return typeof value==='string'&&allowed.indexOf(value)>=0?value:'unknown';}
 var detail={step:cleanupStep,failure:'runtime-error',
  exception_name:category(error&&error.name,NAMES),exception_code:category(error&&error.code,CODES),
  filesystem_operation:category(error&&error.syscall,OPERATIONS),
  reason:category(error&&error.message,['unsafe-path','invalid-boot-identity','invalid-cleanup-action','invalid-staging-scope','kernel-boot-unchanged'])};
 if(cleanupDirectory){
  detail.directory_mode=('0000'+(cleanupDirectory.mode&4095).toString(8)).slice(-4);
  detail.directory_owner=cleanupDirectory.uid===0?'root':cleanupDirectory.uid===process.getuid()?'current-user':'other';
  detail.directory_type=cleanupDirectory.isSymbolicLink()?'symlink':cleanupDirectory.isDirectory()?'directory':'other';
 }
 process.stdout.write(JSON.stringify({schema:1,cleanup_error:detail}));
}
""".replace('NAMES',json.dumps(OBSERVER_EXCEPTION_NAMES)).replace('CODES',json.dumps(OBSERVER_EXCEPTION_CODES)).replace('OPERATIONS',json.dumps(OBSERVER_FILESYSTEM_OPERATIONS))
    return ('process.argv.push(' + json.dumps(json.dumps(request)) + ');\n' + source).encode()


def _missing_capsule_receipt(previous):
    from . import no_root_observer as observer
    from .operations import HELPER_STATE

    operation = previous.get('observer_operation')
    diagnostic_id = previous.get('diagnostic_id')
    digest = previous.get('capsule_sha256')
    if not all(isinstance(value, str) and re.fullmatch('[a-f0-9]{%d}' % size, value)
               for value, size in ((operation, 32), (diagnostic_id, 32), (digest, 64))):
        return None
    if 'previous' in previous:
        return None
    try:
        screensaver = SCREENSAVER_APP in previous['versions']
        tile = TILE_APP in previous['versions']
        ribbon = RIBBON_APP in previous['versions']
        maintenance = previous.get('maintenance')
        components = [app for app, _ in observer.installation_components(screensaver, tile, maintenance, ribbon=ribbon)]
        versions = [previous['versions'][app] for app in components]
        configuration = {} if maintenance else {
            name: previous['expected'][HELPER_STATE+'/'+name] for name in ('ssap-key.json', 'apps.json')}
    except (KeyError, TypeError, UserError):
        return None
    if not all(isinstance(value, str) for value in versions) or not all(
            isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value)
            for value in configuration.values()):
        return None
    original_source = hashlib.sha256(observer.PROGRAM.encode()).hexdigest()
    packaged_source = hashlib.sha256(observer.PACKAGED_STATE_PROGRAM.encode()).hexdigest()
    source = previous.get('observer_source_sha256', original_source)
    supported = (original_source, packaged_source)
    if screensaver or tile or maintenance or ribbon:
        supported = tuple(hashlib.sha256(observer.companion_source(program, tile=tile, screensaver=screensaver,
                          maintenance=maintenance, ribbon=ribbon).encode()).hexdigest()
                          for program in (observer.PROGRAM, observer.PACKAGED_STATE_PROGRAM))
    if maintenance == observer.MIGRATION_FILES:
        from .no_root_rollback import source as rollback_source
        program = observer.companion_source(observer.PROGRAM, screensaver=False, maintenance=maintenance)
        supported += (hashlib.sha256(rollback_source(program).encode()).hexdigest(),)
    if source not in supported:
        return None
    return {'operation': operation, 'diagnostic_id': diagnostic_id, 'versions': versions,
            'configuration_sha256': hashlib.sha256(observer.canonical(configuration).encode()).hexdigest(),
            'screensaver': screensaver, **({'tile': True} if tile else {}),
            **({'ribbon': True} if ribbon else {}),
            **({'maintenance': maintenance} if maintenance else {}),
            'source_sha256': source,
            'default_root': observer.ROOT, 'roots': [observer.ROOT, observer.JAIL_ROOT]}


_PRIOR_OPERATION_RESTART = 'prior-operation-unresolved'
_BOOT_PROOF_KINDS = {1: 'volatile-marker', 2: 'kernel-only', 3: 'kernel-uptime'}


def _device(installer, action, proof=None, *, after_stop=False, wait_for_idle=False, guard=False, inspect_only=False,
            allow_empty_dirs=False, pending=None, drain_services=(), allow_home_app=False,
            allow_helper_app=False, allow_ribbon_app=False, install_slot=None):
    if pending is None:
        pending = installer.store.pending(installer.profile) or {}
    request = {'action':action, 'staging_ids':pending.get('cleanup_staging_ids', []),
               'removal':pending.get('removal_operation'), 'proof':proof}
    if (action in ('boot-create', 'boot-probe') and installer.profile.get('connection') != 'root-ssh'
            and pending.get('cleanup_restart_triggers') == [_PRIOR_OPERATION_RESTART]):
        request['allow_uptime'] = True
    if action == 'idle' and after_stop:
        request['allow_home_app'] = allow_home_app is True
        request['allow_helper_app'] = allow_helper_app is True
        request['allow_ribbon_app'] = allow_ribbon_app is True
    capsule = 'no-original-install'
    if guard and installer.profile.get('connection') != 'root-ssh':
        from . import no_root_observer
        from .errors import connection_interrupted
        request['guard_owner'] = True
        if inspect_only:
            request['inspect_only'] = True
            if install_slot:
                request['install_slot'] = install_slot
        if 'hd_slots' in pending:
            request['hd_stage'] = pending['previous']['observer_operation']
        if (allow_empty_dirs and action in ('inventory', 'sweep', 'stop')
                and pending.get('removals', {}).get(APPS[0]) == 'terminal'):
            request['allow_empty_helper'] = True
        if allow_empty_dirs and action in ('inventory', 'sweep'):
            request['allow_empty_services'] = [app for app in APPS[:3]
                                               if pending.get('removals', {}).get(app) == 'terminal']
            request['allow_empty_packages'] = [app for app in APPS
                                               if pending.get('removals', {}).get(app) == 'terminal']
        previous = pending.get('previous')
        if (isinstance(previous, dict) and previous.get('recovery_protocol') == no_root_observer.PROTOCOL
                and previous.get('action') == 'install'):
            try:
                plan = no_root_observer.capsule(installer, previous)['plan']
            except UserError as error:
                if error.reason_code != 'pending-operation' or connection_interrupted(error):
                    raise
                capsule = getattr(error, 'local_recovery', {}).get('reason', 'unverified')
                receipt = _missing_capsule_receipt(previous) if capsule == 'capsule-missing' else None
                if receipt is not None:
                    request.update(missing_capsule=receipt, public_root=no_root_observer.PUBLIC_ROOT,
                                   finalizing=pending.get('stage') == 'verified-clean')
            else:
                capsule = 'verified'
                request.update(cancellation=no_root_observer.private_root(plan), plan=plan,
                               public_root=no_root_observer.PUBLIC_ROOT,
                               finalizing=pending.get('stage') == 'verified-clean')
    if after_stop:
        request['after_stop'] = True
    if wait_for_idle:
        request['wait_for_idle'] = True
        if drain_services:
            request['drain_services'] = drain_services
    if installer.profile.get('connection') == 'root-ssh':
        request['connection'] = 'root-ssh'
    try:
        raw = installer.remote.run('/usr/bin/node', data=_program(request), timeout=90)
    except (UserError, OSError) as error:
        if action in CLEANUP_BOOT_ACTIONS:
            error.no_root_cleanup = no_root_cleanup_details({'action':action,
                'failure':'command-failed' if isinstance(error,TVCommandError) else 'transport-error'})
        raise
    value = json.loads(raw)
    if isinstance(value,dict) and value.get('schema') == 1 and 'cleanup_error' in value:
        detail = value['cleanup_error'] if type(value['cleanup_error']) is dict else {}
        detail = no_root_cleanup_details(dict(detail,action=action))
        storage_full = detail.get('exception_code') in ('ENOSPC', 'EDQUOT')
        error = UserError(TV_STORAGE_FULL if storage_full else 'Removal could not be verified. Review recovery options before continuing.',
                          reason_code='tv-storage-full' if storage_full else 'pending-operation')
        error.no_root_cleanup = detail
        raise error
    if (not isinstance(value, dict) or value.get('schema') != 1 or
            not all(isinstance(value.get(k), list) for k in ('present', 'blocked', 'root_present'))):
        raise UserError('Removal could not be verified. Review recovery options before continuing.')
    cancellation = value.get('cancellation')
    if isinstance(cancellation, dict):
        app = cancellation.pop('failed_install_app', None)
        if isinstance(app, str) and (app == TILE_APP or app in REMOVAL_COMPONENTS):
            cancellation['failed_install_component'] = 'tile' if app == TILE_APP else REMOVAL_COMPONENTS[app]
    reservation = ('conflict' if value.get('owner_conflict') else
                   'unverified' if value.get('owner_unverified') else value.get('reservation'))
    binding = {'capsule': capsule, 'reservation': reservation}
    if action == 'binding':
        return binding
    if value.get('owner_conflict') or value.get('owner_unverified'):
        error = UserError('The current TV installer reservation could not be verified. Recovery data was kept.',
                          reason_code='ownership-conflict')
        error.removal_binding = binding
        raise error
    return value


def inspect_binding(installer, *, pending=None):
    return _device(installer, 'binding', guard=True, pending=pending)


def _catalog_conflicts(removals, listed):
    return [name for app, name in REMOVAL_COMPONENTS.items()
            if app in listed and removals.get(app) == 'terminal']


def inspect_catalog_conflicts(installer, pending):
    """Identify surviving registrations for older receipts without resuming removal."""
    removals = pending.get('removals')
    if (pending.get('removal_reason') not in ('removal-failed', 'removal-terminal-unknown')
            or not isinstance(removals, dict) or 'terminal' not in removals.values()):
        return None
    try:
        listed = {app['id'] for app in installer.installed_apps(timeout=5)}
    except (UserError, OSError, ValueError):
        return None
    return _catalog_conflicts(removals, listed)


def _package_installer_idle(installer, pending, *, optional_monitor):
    from .operations import require_removal_idle
    try:
        idle = require_removal_idle(installer.remote, installer.profile, pending,
                                    report_busy=True, optional_monitor=optional_monitor)
    except TVRejected as error:
        if not error.package_status_denied:
            raise
        return False
    return idle is not False


def inspect_package_removal(installer, pending):
    """Read the LG installer monitor for a submitted request without changing its receipt."""
    removals = pending.get('removals', {})
    if not isinstance(removals, dict) or not any(removals.get(app) == 'submitted' for app in APPS):
        return None
    try:
        idle = _package_installer_idle(installer, pending, optional_monitor=True)
    except UserError as error:
        if error.reason_code != 'original-writer-active':
            raise
        return 'busy'
    return 'idle' if idle else 'unverified'


def _protected_package(row):
    """Only permission failures in fixed No-root OS-owned namespaces qualify."""
    if row.get('reason') != 'permission-denied':
        return None
    scope = row.get('scope', '')
    for app in (SCREENSAVER_APP, *PANELS):
        if scope in (app + ' app', app + ' package') or scope.startswith('registration ' + app + '.'):
            return app
    for app, service in zip(APPS, ('com.local.nativehome.service', 'com.gathin.tvhome.renewal', 'com.cleanyourtv.updater.service')):
        if scope in (app + ' app', app + ' package', app + ' service', 'startup-service ' + service):
            return app
        if scope == 'helper-control':
            return APPS[0]
        if scope.startswith('registration ') and scope[13:].startswith((app + '.', service + '.')):
            return app
    return None


def _blocked_area(row):
    prefix, _, suffix = row.get('scope', '').partition(' ')
    if prefix in APPS:
        return suffix
    return {'startup-service': 'service', 'registration': 'ls2-registration',
            'registrations': 'ls2-registry', 'helper-control': 'helper-state',
            'installer-private': 'installer-private'}.get(prefix)


def _check_access(value, defer_packages=False, *, action='inventory', guard=False):
    optional = ('installer-staging', 'installer-private') if guard else ('installer-staging',)
    blocked = [row for row in value['blocked'] if row.get('scope') not in optional
               and not (defer_packages and (_protected_package(row) or
                        row.get('developer_path') and row.get('reason') == 'permission-denied'))]
    access_denied = [row for row in blocked if row.get('reason') == 'permission-denied']
    root_required = value['root_present'] or any(not row.get('developer_path') for row in access_denied)
    if root_required or access_denied:
        error = (UserError(ROOT_CLEANUP_ACCESS_REQUIRED, reason_code='root-access-required') if root_required else
                 UserError('Developer Mode could not verify removal of some project files. Save a diagnostic report from Recovery options.',
                           reason_code='cleanup-check-failed'))
        if action == 'sweep' or not root_required:
            areas = ['root-location'] if value['root_present'] else []
            areas.extend(_blocked_area(row) for row in access_denied)
            detail = {'action': action, 'blocked_areas': areas}
            if action == 'sweep':
                scopes = [row.get('scope') for row in access_denied]
                detail['blocked_apps'] = [component for app, component in REMOVAL_COMPONENTS.items()
                                          if app + ' app' in scopes]
                detail['packages'] = [dict(row, component=component)
                                      for app, component in REMOVAL_COMPONENTS.items()
                                      for row in access_denied if row.get('scope') == app + ' package']
            error.no_root_cleanup = no_root_cleanup_details(detail)
        raise error
    if blocked:
        error = UserError('Some project paths changed. Close other installers, then review recovery options.')
        error.no_root_cleanup = no_root_cleanup_details({
            'action': action, 'reason': 'unsafe-path',
            'blocked_areas': [_blocked_area(row) for row in blocked],
        })
        raise error


def _developer_app_status(installer, app):
    uri = 'com.webos.applicationManager/getAppInfo'
    try:
        result = installer.remote.luna(uri, {'id': app}, timeout=5)
    except TVRejected:
        return 'rejected'
    except ValueError:
        return 'invalid'
    except UserError as error:
        if error.reason_code == 'operation-timeout':
            return 'timeout'
        if str(error) == 'TV command ended without a confirmed result. Run cytv status.':
            return 'unconfirmed'
        raise
    info = result.get('appInfo') if isinstance(result, dict) and result.get('returnValue') is True else None
    if not isinstance(info, dict) or not isinstance(info.get('id'), str) or not isinstance(info.get('folderPath'), str):
        return 'incomplete'
    if (result.get('appId', app) != app or info.get('id') != app or
            info.get('folderPath') not in (f'/media/developer/apps/usr/palm/applications/{app}',
                                           f'/media/developer/apps/usr/palm/applications/{app}/')):
        return 'location'
    return 'verified'


def _exact_developer_app(installer, app):
    status = _developer_app_status(installer, app)
    if status == 'location':
        raise UserError('The TV returned a different application location. Recovery data was kept.',
                        reason_code='cleanup-check-failed')
    return status == 'verified'


def verify_retained_pair(installer, pair, removals, result, *, pending=None, removal=None):
    # Never replay a previous cancellation, staging scope or other package receipts.
    terminals = {app: 'terminal' for app in pair if removals.get(app) == 'terminal'}
    if not terminals:
        return False
    scope = {'removals': terminals}
    if pending:
        # Use the existing read-only reservation check. Never claim or cancel it.
        scope.update(previous=pending, removal_operation=removal)
    current = _device(installer, 'inventory', guard=True, inspect_only=True,
                      allow_empty_dirs=True, pending=scope, install_slot=pair[0] if pending else None)
    _check_access(current, guard=True)
    if (pending and not (current.get('cancellation') or {}).get('reservation')
            or current.get('legacy_registered')
            or any(scope != 'installer-staging' and not scope.startswith('installer-staging ')
                   for scope in current['present'])
            or not isinstance(current.get('footprints'), list)
            or any(app not in terminals for app in current['footprints'])
            or any(current.get(key) is True and result.get(key) is not True for key in RETAINED_DIR_FLAGS)
            or any(_exact_developer_app(installer, app) for app in pair)):
        raise UserError('Check the existing Clean Your TV installation before continuing.',
                        reason_code='existing-installation')
    return True


def _has_developer_target(observation, app):
    return (app in observation.get('protected_targets', ()) or
            app in observation.get('footprints', ()) and app in observation.get('legacy_registered', ()))


def _unverified_package_removal():
    error = UserError('The TV package result could not be verified.', reason_code='removal-failed')
    error.removal_failure_phase = 'removal-terminal-unknown'
    return error


def _remove_package(installer, app):
    from .transport import terminal_reply
    uri = 'com.webos.appInstallService/dev/remove'
    try:
        reply = installer.remote.luna(uri, {'id': app, 'subscribe': True}, terminal='removed', timeout=150)
        if (not isinstance(reply, dict) or not terminal_reply(reply, 'removed', uri)
                or reply.get('id', app) != app or reply.get('details', {}).get('id', app) != app):
            raise _unverified_package_removal()
    except TVRejected as error:
        error.reason_code = 'removal-failed'
        if error.definite_package_removal_rejection(app):
            error.args = ('The TV rejected removal. Check the error details and try again.',)
        else:
            error.args = ('The TV package result could not be verified. Review recovery options before continuing.',)
            error.removal_failure_phase = 'removal-terminal-unknown'
        raise
    except UserError as error:
        if isinstance(error, LunaReplyUnconfirmed) or error.reason_code == 'operation-timeout':
            error.removal_failure_phase = 'removal-terminal-unknown'
        raise


def remove_handoff_overlay(installer, pending):
    """Retire the No-root panel before the shared worker claims the removal."""
    from . import unified_no_root as split
    from .no_root_migration import verify_original
    from .root_no_root_handoff import cleanup_target
    from .single_tile_setup import app_metadata

    if HOME_OVERLAY not in PANELS:
        return
    profile, store = installer.profile, installer.store
    removals = dict(pending.get('removals', {}))
    receipt = removals.get(HOME_OVERLAY)

    def conflict():
        return UserError('Removal could not be verified. Review recovery options before continuing.',
                         reason_code='cleanup-check-failed')

    if receipt == 'submitted':
        raise _unverified_package_removal()
    if (profile.get('connection') != 'root-ssh' or profile['edition'] != 'no-root'
            or receipt not in (None, 'terminal') or store.pending(profile) != pending):
        raise conflict()

    def listed():
        return {app['id'] for app in installer.installed_apps()}

    apps = listed()
    if HOME_OVERLAY not in apps:
        installer.verify_absent(HOME_OVERLAY)
        return
    if receipt or not set(split.TRIPLE) <= apps:
        raise conflict()
    stamp = {key: pending['root_cleanup_' + key] for key in ('lease', 'operation', 'node')}
    if cleanup_target(installer) != stamp:
        raise conflict()
    bundles, versions, _ = split.selected_packages(installer)
    for app in split.TRIPLE:
        info = app_metadata(installer, app)
        if not split.split_component(app, info) or info.get('version') != versions.get(app):
            raise conflict()
    prior = {HOME_OVERLAY: dict(version=versions[HOME_OVERLAY], files=split.digests(bundles['overlay.ipk']))}
    verify_original(installer, prior, [HOME_OVERLAY])
    if installer.helper_state() == 'running':
        installer.stop_helper()
    if installer.helper_state() not in ('stopped', 'stale'):
        raise conflict()

    def running():
        response = installer.remote.luna('com.webos.applicationManager/running', {})
        rows = response.get('running')
        if response.get('returnValue') is not True or not isinstance(rows, list):
            raise conflict()
        return any(HOME_OVERLAY in (row.get('id'), row.get('appId')) for row in rows)

    if running():
        result = installer.remote.luna('com.webos.applicationManager/closeByAppId', {'id': HOME_OVERLAY})
        if result.get('returnValue') is not True:
            raise conflict()
        for attempt in range(10):
            if not running():
                break
            sleep(.25)
        else:
            raise conflict()
    if cleanup_target(installer) != stamp or store.pending(profile) != pending:
        raise conflict()
    removals[HOME_OVERLAY] = 'submitted'
    store.checkpoint(profile, removals=removals)
    try:
        _remove_package(installer, HOME_OVERLAY)
    except TVRejected as error:
        if error.definite_package_removal_rejection(HOME_OVERLAY):
            removals.pop(HOME_OVERLAY)
            store.checkpoint(profile, removals=removals)
        raise
    removals[HOME_OVERLAY] = 'terminal'
    store.checkpoint(profile, removals=removals)
    if HOME_OVERLAY in listed():
        raise conflict()
    installer.verify_absent(HOME_OVERLAY)


def remove_single_tile(installer, *, check_only=False):
    """Retire only this edition's verified light entry on explicit product removal."""
    manifest = getattr(installer, 'manifest', {})
    pending = installer.store.pending(installer.profile) or {}
    status = pending.get('tile_removal')
    if status == 'submitted':
        raise UserError('The TV package result could not be verified. Review recovery options before continuing.',
                        reason_code='pending-operation')
    installed = any(row.get('id') == TILE_APP for row in installer.installed_apps())
    if 'hd_slots' in pending and installed:
        from .no_root_observer import refuse
        refuse()
    if not installed:
        if 'single_tile' in manifest or status is not None:
            installer.verify_absent(TILE_APP)
        return
    if status == 'terminal':
        raise UserError('A removed package is present again. Recovery data was kept.', reason_code='cleanup-check-failed')
    from .operations import BASE
    # Some SAMs filter custom appinfo keys. Classify the installed metadata
    # independently instead of treating a missing API field as Homebrew.
    from .single_tile_setup import installed_role
    role = installed_role(installer)
    if role == 'homebrew':
        return
    if role != installer.profile['edition']:
        raise UserError('The installed Clean Your TV entry belongs to another installation.',
                        reason_code='cleanup-check-failed')
    if 'single_tile' not in manifest:
        raise UserError('Use the installer for the installed Clean Your TV version.',
                        reason_code='cleanup-check-failed')
    from . import package
    from .no_root_observer import files_match
    raw, _ = package.tile_payload(installer.payload, installer.manifest, installer.profile['edition'])
    files_match(installer, {BASE.removesuffix('/usr/palm') + '/' + path: hashlib.sha256(data).hexdigest()
                            for path, data in package.data_files(raw).items()})
    if check_only:
        return
    installer.store.checkpoint(installer.profile, tile_removal='submitted')
    _remove_package(installer, TILE_APP)
    installer.store.checkpoint(installer.profile, tile_removal='terminal')
    installer.verify_absent(TILE_APP)


def _input_request(installer, method, payload):
    try:
        return installer.remote.luna('com.webos.service.eim/' + method, payload)
    except (TVRejected, ValueError):
        return {}
    except UserError as error:
        if error.reason_code != 'operation-timeout' and str(error) not in (
                'TV operation timed out. Run cytv status before retrying.',
                'TV command ended without a confirmed result. Run cytv status.'):
            raise
        _device(installer, 'inventory')
        return {}


def home_input_state(reply):
    """One exact match proves presence. Only a complete list proves absence."""
    if not isinstance(reply, dict) or reply.get('returnValue') is not True:
        return 'unknown'
    devices = reply.get('devices')
    if not isinstance(devices, list):
        return 'unknown'
    if any(isinstance(row, dict) and APPS[1] in (row.get('appId'), row.get('id')) for row in devices):
        return True
    if not all(isinstance(row, dict) and any(
            isinstance(row.get(key), str) and row[key].strip() for key in ('id', 'appId'))
            for row in devices):
        return 'unknown'
    return False


def home_input_cleared(remaining, *, observed, acknowledged=True):
    """An acknowledged delete can stand alone only for an unobserved shortcut."""
    return remaining is False or (acknowledged and not observed and remaining == 'unknown')


def _delete_input_shortcut(installer):
    return _input_request(installer, 'deleteDevice', {'appId': APPS[1]}).get('returnValue') is True


def restore_stock_home(installer, *, allow_legacy_launch_ack=False, confirm_pairing=None):
    """Distinguish a launch acknowledgement from a foreground observation."""
    uri='com.webos.applicationManager/'
    home = 'com.webos.app.home'
    legacy_home = False
    try:
        result=installer.remote.luna(uri+'launch', {'id':home})
    except TVRejected as error:
        if (error.luna.get('operation')!='application-launch' or error.luna.get('error_code')!=-101
                or error.luna.get('return_value') is not False):
            raise
        legacy_home = True
    except LunaReplyUnconfirmed:
        if installer.profile.get('connection') == 'root-ssh':
            raise
    else:
        if isinstance(result,dict) and result.get('returnValue') is True:
            return {'stock': 'launch-accepted'}
        raise UserError('Removal could not be verified. Review recovery options before continuing.', reason_code='controls-unverified')
    stock={home,'com.webos.app.livetv',
           'com.webos.app.hdmi1','com.webos.app.hdmi2','com.webos.app.hdmi3','com.webos.app.hdmi4'}
    message = 'Removal could not be verified. Review recovery options before continuing.'
    method = uri + 'getForegroundAppInfo'
    live_tv = 'com.webos.app.livetv'
    with ExitStack() as connection:
        paired = None

        def foreground(timeout=5):
            nonlocal paired
            if paired is None:
                try:
                    reply = installer.remote.luna(method, {}, timeout=timeout)
                except TVRejected as error:
                    if (installer.profile.get('connection') == 'root-ssh'
                            or error.luna.get('error_code') != -1
                            or error.luna.get('return_value') is not False):
                        raise
                    from websockets.exceptions import WebSocketException
                    from .tv import SSAP
                    profile = installer.profile
                    try:
                        directory = installer.store.device_dir(profile)
                        try:
                            paired = connection.enter_context(SSAP(profile['host'], directory, installer.progress,
                                                                   reuse_only=True))
                        except UserError as pairing_error:
                            # Only the interactive Restore linked to a confirmed uninstall can ask.
                            if (not legacy_home or pairing_error.reason_code not in ('pairing-required', 'pairing-rejected')
                                    or not confirm_pairing or not confirm_pairing()):
                                raise
                            paired = connection.enter_context(SSAP(profile['host'], directory, installer.progress))
                    except (OSError, ValueError, UserError, WebSocketException) as exc:
                        if legacy_home and allow_legacy_launch_ack:
                            return None
                        raise UserError(message, reason_code='controls-unverified') from exc
            if paired is not None:
                try:
                    reply = paired.call('ssap://' + method, timeout=timeout)
                except (OSError, ValueError, UserError) as exc:
                    raise UserError(message, reason_code='controls-unverified') from exc
            app = None
            if isinstance(reply, dict):
                accepted = reply.get('returnValue', paired is not None) is True
                if accepted and not reply.get('pairingType') and (legacy_home or 'errorCode' not in reply):
                    app = reply.get('appId')
            if not isinstance(app, str) or not app:
                raise UserError(message, reason_code='controls-unverified')
            return app

        if not legacy_home:
            try:
                app = foreground()
            except (UserError, ValueError) as error:
                if connection_interrupted(error) or isinstance(error, TVCommandError):
                    raise
                raise UserError(message, reason_code='controls-unverified') from error
            if app == home:
                return {'stock': 'stock-observed', 'stock_surface': app}
            raise UserError(message, reason_code='controls-unverified')

        active = foreground()
        if active in stock:
            return {'stock': 'stock-observed', 'stock_surface': active}
        launched = installer.remote.luna(uri+'launch', {'id':live_tv})
        if not isinstance(launched, dict) or launched.get('returnValue') is not True:
            raise UserError(message, reason_code='controls-unverified')
        if active is None:
            # Legacy SAM can launch the fixed stock app even when neither
            # transport can read its foreground. Require its own positive reply.
            if ('errorCode' not in launched and not launched.get('pairingType')
                    and launched.get('appId', live_tv) == live_tv and launched.get('id', live_tv) == live_tv):
                return {'stock': 'launch-accepted'}
            raise UserError(message, reason_code='controls-unverified')
        deadline = monotonic() + 5
        while (remaining := deadline - monotonic()) > 0:
            active = foreground(remaining)
            if active in stock:
                return {'stock': 'stock-observed', 'stock_surface': active}
            sleep(min(.1, remaining))
        raise UserError(message, reason_code='controls-unverified')


def continue_removal(installer, expected_pending):
    pending = installer.store.pending(installer.profile)
    if pending != expected_pending or not pending or pending.get('recovery_protocol') != 'clean-removal-v1':
        raise UserError('Removal evidence changed. Recovery data was kept.', reason_code='pending-operation')
    from .lightweight import possible_hd_install, removal_scope
    from .no_root_observer import refuse
    original = pending.get('previous') or {}
    scoped = possible_hd_install(original)
    if scoped != ('hd_slots' in pending):
        refuse()
    if scoped and pending.get('stage') != 'verified-clean':
        removal_scope(installer, original, pending)
    # A mismatched installer cannot begin dismantling the daily product and
    # discover only at the last step that it cannot remove the entry it owns.
    remove_single_tile(installer, check_only=True)
    previous = pending.get('previous')
    legacy_install = (isinstance(previous, dict) and previous.get('action') == 'install'
                      and previous.get('stage') == 'pending' and 'recovery_protocol' not in previous)
    profile = installer.profile
    store = installer.store
    evidence = getattr(installer, 'tv_info', {})['removal_evidence'] = {'cleanup': 'pending'}
    guard = profile.get('connection') != 'root-ssh'
    # Restore and full removal share the same shortcut, even across sessions.
    restore_marker = store.device_dir(profile) / RESTORE_INPUT_OBSERVED
    input_observed = pending.get('cleanup_input_observed') is True or restore_marker.exists()

    def read_home_input():
        # A restart or retry must not turn a known shortcut into an optional check.
        nonlocal input_observed
        present = home_input_state(_input_request(installer, 'getAllInputStatus', {}))
        if present != 'unknown' and present != input_observed:
            input_observed = present
            store.checkpoint(profile, cleanup_input_observed=present)
        if present is False and restore_marker.exists():
            restore_marker.unlink(missing_ok=True)
        return present

    def can_delete_input(present):
        # Do not repeat a delete blindly after an observed shortcut.
        return present is True or (present == 'unknown' and not input_observed)

    # Keep the existing durable field for compatibility with saved removals.
    retained_cleanup_reboot = (guard and pending.get('stage') == 'verified-clean'
                              and pending.get('cleanup_helper_kernel_changed') is True
                              and pending.get('removals', {}).get(APPS[0]) == 'terminal')

    restart_observation = {'previous_present': previous is not None, 'decision': 'observing'}

    def record_restart(**values):
        from .recovery_state import restart_evidence
        restart_observation.update(restart_evidence(values))
        store.checkpoint(profile, cleanup_restart_evidence=dict(restart_observation))

    proof = pending.get('cleanup_boot_proof')
    proof_kind = ('none' if proof is None else _BOOT_PROOF_KINDS.get(proof.get('schema'), 'unknown')
                  if isinstance(proof, dict) and type(proof.get('schema')) is int else 'unknown')
    record_restart(proof_present=proof is not None, proof_kind=proof_kind)
    process_phase = 'writers'

    terminals_this_pass = set()
    surviving_registrations = set()

    def device(action, **options):
        value = _device(installer, action, guard=guard, **options)
        if action == 'idle':
            record_restart(phase=process_phase, **{key: value[key] for key in
                ('idle', 'proc_enumerated', 'project_running', 'installer_running', 'homebrew_observed',
                 'process_cmdline_unreadable', 'process_links_unreadable', 'opaque_interpreter',
                 'process_limit_exceeded', 'process_matches', 'active_project_running', 'package_runtime_running',
                 'helper_controller_running', 'helper_relay_running', 'helper_service_host_running',
                 'home_service_host_running', 'home_app_running', 'project_path_reference_running') if key in value})
        if guard and action in ('inventory', 'sweep'):
            # Track only public registration leaves observed after this pass's
            # vendor terminal. A hidden directory cannot refute that evidence.
            surviving_registrations.update(terminals_this_pass.intersection(value.get('legacy_registered', ())))
            surviving_registrations.difference_update(value.get('legacy_registration_absent', ()))
        return value

    def check(value, **options):
        _check_access(value, guard=guard, **options)

    def observe_catalog(apps):
        if APPS[0] in apps:
            evidence['packages'] = 'helper-present'
        elif any(app in apps for app in APPS):
            evidence['packages'] = 'present'
        else:
            # Catalogue absence alone cannot rule out a legacy package.
            evidence.pop('packages', None)

    delegated_package_processes = pending.get('cleanup_package_runtime_delegated') is True

    def wait_for_stopped_processes(require_idle, *, verify_after_remove=False, allow_opaque=False,
                                   drain_services=(), allow_home_app=False, allow_helper_app=False, allow_ribbon_app=False):
        nonlocal delegated_package_processes
        idle = device('idle', after_stop=True, wait_for_idle=True, drain_services=drain_services,
                      allow_home_app=allow_home_app, allow_helper_app=allow_helper_app, allow_ribbon_app=allow_ribbon_app)
        check(defer_catalogued_paths(idle) if not verify_after_remove else idle,
              defer_packages=True, action='idle')
        if idle.get('package_runtime_running') is True and not delegated_package_processes:
            store.checkpoint(profile, cleanup_package_runtime_delegated=True)
            delegated_package_processes = True
        active = idle.get('active_project_running', idle.get('project_running'))
        if active is True:
            record_restart(decision='process-blocked')
            raise UserError('A Clean Your TV process did not stop in time. Removal data was kept.',
                            reason_code='cleanup-check-failed')
        return active is False and (not require_idle or idle.get('idle') is True
            or allow_opaque and idle.get('proc_enumerated') is True)

    # The fixed IDs from this goal's package requests still need readback
    # if a vendor request changes the SDK's public legacy view.
    sam_readback = {app for app in APPS if app in pending.get('removals', {})}

    def check_surviving_registrations():
        if surviving_registrations:
            error = UserError('Removal could not verify that a remaining service registration was cleared.',
                              reason_code='cleanup-check-failed')
            error.no_root_cleanup = no_root_cleanup_details({'action': 'sweep', 'blocked_areas': ['ls2-registration']})
            raise error

    def verify_functional(require_idle, allow_empty_dirs=False):
        nonlocal process_phase
        final = device('inventory', allow_empty_dirs=allow_empty_dirs)
        check(final)
        check_surviving_registrations()
        remaining = [scope for scope in final['present']
                     if scope != 'installer-staging' and not scope.startswith('installer-staging ')]
        catalog_remains = {app['id'] for app in installer.installed_apps()}.intersection(APPS)
        observe_catalog(catalog_remains)
        sam_apps = APPS if final.get('legacy_layout') else sam_readback
        if final.get('empty_service_dirs_retained') is True:
            sam_apps = set(sam_apps) | set(APPS[:3])
        if final.get('empty_helper_dirs_retained') is True:
            sam_apps = set(sam_apps) | {APPS[0]}
        if final.get('empty_package_dirs_retained') is True:
            sam_apps = set(sam_apps) | terminals_this_pass
        packages_remain = bool(catalog_remains) or (not remaining and guard and any(
            _exact_developer_app(installer, app) for app in APPS if app in sam_apps))
        if remaining or packages_remain:
            error = UserError('Final cleanup could not be verified. Review recovery options before continuing.',
                              reason_code='cleanup-check-failed')
            error.removal_failure_phase = 'removal-terminal-unknown' if packages_remain else 'private-cleanup-incomplete'
            raise error
        evidence['packages'] = 'absent'
        retained_dirs = any(final.get(key) is True for key in RETAINED_DIR_FLAGS)
        record_restart(allow_opaque=retained_cleanup_reboot and retained_dirs,
                       **{key: final.get(key) is True for key in RETAINED_DIR_FLAGS})
        return final, wait_for_stopped_processes(require_idle or retained_dirs, verify_after_remove=True,
            allow_opaque=retained_cleanup_reboot and retained_dirs)

    def finish(result):
        nonlocal process_phase
        from .root_no_root_handoff import release
        if guard:
            history = device('history')
            if history['blocked']:
                result = dict(result, temporary_files_retained=True)
                store.checkpoint(profile, result=result)
                installer.progress('Some temporary recovery files were kept.')
        if result.get('legacy_registrations_unverified'):
            installer.progress('Developer Mode could not inspect all legacy service registration directories.')
        if any(result.get(key) is True for key in RETAINED_DIR_FLAGS):
            # Controls and history operations ran after the first readback.
            process_phase = 'finish-readback'
            final, stopped = verify_functional(True, allow_empty_dirs=True)
            if not stopped:
                record_restart(decision='observation-blocked')
                raise UserError('Removal could not be verified. Review recovery options before continuing.',
                                reason_code='cleanup-check-failed')
            updated = dict(result)
            for key, message in (
                    ('empty_helper_dirs_retained', 'Empty Helper directories were left on the TV.'),
                    ('empty_service_dirs_retained', 'Empty service directories were left on the TV.'),
                    ('empty_package_dirs_retained', 'Empty package directories were left on the TV.')):
                if final.get(key) is True:
                    updated[key] = True
                    installer.progress(message)
                else:
                    updated.pop(key, None)
            if updated != result:
                result = updated
                store.checkpoint(profile, result=result)
        release(installer)
        record_restart(decision='completed')
        store.finish_clean_removal(profile)
        return result

    if pending.get('stage') == 'verified-clean':
        record_restart(proof_present=pending.get('cleanup_boot_proof') is not None,
                       boot_probe_returned=False,
                       restart_observed=(pending.get('cleanup_boot_verified') is True
                                         or pending.get('cleanup_boot_uptime_reset') is True),
                       kernel_changed=retained_cleanup_reboot,
                       reused_proof=(pending.get('cleanup_boot_verified') is True
                                     or pending.get('cleanup_boot_uptime_reset') is True),
                       uptime_reset=pending.get('cleanup_boot_uptime_reset') is True)
        process_phase = 'final-readback'
        _, stopped = verify_functional(not guard or pending.get('removal_reason') in (
            'original-writer-active', 'ownership-conflict', 'cleanup-check-failed'),
            allow_empty_dirs=any(pending['result'].get(key) is True for key in RETAINED_DIR_FLAGS))
        if not stopped:
            record_restart(decision='observation-blocked')
        if not stopped or not home_input_cleared(read_home_input(), observed=input_observed):
            raise UserError('TV controls could not be verified. Recovery data was kept.', reason_code='controls-unverified')
        remove_single_tile(installer)
        return finish(pending['result'])

    def catalog(timeout=30):
        app_info = installer.installed_apps(timeout=timeout)
        apps = {app['id'] for app in app_info}
        observe_catalog(apps)
        if apps.intersection(('com.cleanyourtv.root.preview', 'com.cleanyourtv.root.updater',
                              'com.cleanyourtv.system.updater', ROOT_OVERLAY, 'click.cytv.root.ribbon.popup')):
            raise UserError(ROOT_CLEANUP_ACCESS_REQUIRED, reason_code='root-access-required')
        if HOME_OVERLAY in apps and HOME_OVERLAY not in PANELS:
            raise UserError('Use the installer for the installed Clean Your TV version.', reason_code='existing-installation')
        # An older cytv may have left an inert cleanup package registered.
        carriers = {app['id'] for app in app_info
                    if app.get('title') == 'Clean Your TV cleanup' and app.get('visible') is False}
        return apps, carriers

    if not guard:
        apps, carriers = catalog()

    def defer_catalogued_paths(value):
        if guard:
            return value
        # A rejected local probe does not invalidate an LG catalog entry.
        # Keep the original observation for service shutdown and recheck
        # remaining paths after the vendor removal has finished.
        covered = {'startup-service ' + service for app, service in zip(APPS, STARTUP_SERVICES)
                   if app in apps}
        covered.update(app + ' ' + area for app in apps.intersection(APPS)
                       for area in ('app', 'package', 'service'))
        return dict(value, blocked=[row for row in value['blocked'] if row.get('scope') not in covered])

    current = device('inventory')
    check(defer_catalogued_paths(current), defer_packages=True)
    store.checkpoint(profile, cleanup_staging_ids=current['staging_ids'])

    proof = pending.get('cleanup_boot_proof')
    boot_triggers = pending.get('cleanup_restart_triggers', [])
    reused_restart = proof is not None and pending.get('cleanup_boot_verified') is True
    restarted = reused_restart
    new_kernel = reused_restart
    saved_uptime_reset = (guard and isinstance(proof, dict) and proof.get('schema') == 3
                          and pending.get('cleanup_boot_uptime_reset') is True)
    uptime_reset = saved_uptime_reset
    uptime_baseline = None
    observed_new_kernel = reused_restart and pending.get('cleanup_helper_kernel_changed') is True
    record_restart(phase='boot-probe', proof_present=proof is not None, boot_probe_returned=False,
                   restart_observed=restarted, kernel_changed=observed_new_kernel, reused_proof=reused_restart)
    if proof is not None and not reused_restart and not pending.get('cleanup_boot_release_started'):
        boot = _device(installer, 'boot-probe', proof=proof)
        new_kernel = boot.get('boot_id') not in (None, proof.get('kernel'))
        observed_new_kernel = new_kernel and boot['boot_restarted'] is True
        critical = set(boot_triggers) & {
            'package-removal-unverified', 'original-configuration-unverified',
            'original-package-unverified', 'homebrew-request-unverified', 'catalog-helper-stop-unverified'}
        if guard and boot_triggers == [_PRIOR_OPERATION_RESTART]:
            if proof.get('schema') == 3 and not uptime_reset and boot.get('uptime_reset') is True:
                # The observation only settles the prior request. Persist it
                # before cleanup outlasts the original uptime baseline.
                store.checkpoint(profile, cleanup_boot_uptime_reset=True)
                uptime_reset = True
            elif proof.get('schema') == 2 and not new_kernel:
                uptime_baseline = boot.get('boot_proof')
        restarted = boot['boot_restarted'] is True and (not (legacy_install or critical) or new_kernel)

    record_restart(phase='boot-probe', proof_present=proof is not None,
                   boot_probe_returned=proof is not None and not reused_restart and not pending.get('cleanup_boot_release_started'),
                   restart_observed=restarted or uptime_reset, kernel_changed=observed_new_kernel,
                   reused_proof=reused_restart or saved_uptime_reset, uptime_reset=uptime_reset)

    def require_restart(triggers, *, rearm=False, observed_writer=False):
        nonlocal proof
        stage = 'restart-required'
        reason = triggers[0]
        if reason == 'process-idle-unverified' and restarted:
            record_restart(decision='observation-blocked')
            store.checkpoint(profile, removal_reason='cleanup-check-failed')
            raise UserError('Removal could not be verified. Review recovery options before continuing.',
                            reason_code='cleanup-check-failed')
        record_restart(decision='restart-requested')
        # A vendor idle observation cannot settle an independent Homebrew
        # request. A newer shared baseline still covers both outstanding scopes.
        if guard and not new_kernel and 'homebrew-request-unverified' in boot_triggers:
            triggers = ['homebrew-request-unverified', *(trigger for trigger in triggers
                                                        if trigger != 'homebrew-request-unverified')]
        if rearm and proof is not None and not pending.get('cleanup_boot_release_started'):
            _device(installer, 'boot-release', proof=proof)
        reuse_proof = proof is not None and not rearm and not pending.get('cleanup_boot_release_started')
        if reuse_proof and uptime_baseline is not None and triggers == [_PRIOR_OPERATION_RESTART]:
            # A legacy receipt can only establish a baseline for a future boot.
            # Keep its goal and original kernel, and surface one fresh request.
            proof = uptime_baseline
            store.checkpoint(profile, stage=stage, removal_reason=stage, cleanup_restart_triggers=triggers,
                             cleanup_boot_proof=proof, cleanup_boot_uptime_reset=False)
            record_restart(proof_kind=_BOOT_PROOF_KINDS[3])
            reuse_proof = False
        elif not reuse_proof:
            installer.store.checkpoint(installer.profile, stage=stage, cleanup_boot_proof=None,
                                       cleanup_boot_verified=False, cleanup_boot_release_started=False,
                                       cleanup_helper_kernel_changed=False, cleanup_boot_uptime_reset=False,
                                       removal_reason=stage, cleanup_restart_triggers=triggers)
            proof = _device(installer, 'boot-create')['boot_proof']
            installer.store.checkpoint(installer.profile, cleanup_boot_proof=proof)
            record_restart(proof_present=True, proof_kind=_BOOT_PROOF_KINDS[proof['schema']])
        else:
            installer.store.checkpoint(installer.profile, stage=stage, removal_reason=stage,
                                       cleanup_restart_triggers=triggers)
        if observed_writer:
            raise UserError('A Homebrew package request was observed. Wait for it to settle before continuing.',
                            reason_code='original-writer-active')
        if reuse_proof and set(triggers).issubset(boot_triggers):
            if guard and reason in ('package-removal-unverified', 'original-configuration-unverified',
                                    'original-package-unverified', 'homebrew-request-unverified'):
                store.checkpoint(profile, stage='package-removal', removal_reason='removal-terminal-unknown')
                raise UserError('The TV still has an unconfirmed earlier request. Try again after it settles or the TV fully restarts.',
                                reason_code='removal-terminal-unknown')
            # This check still needs the original proof. Keep its baseline and
            # surface the current result without repeating the power-cycle steps.
            record_restart(decision='awaiting-restart')
            store.checkpoint(profile, removal_reason='restart-unverified')
            raise UserError('The TV restart could not be verified. Save the diagnostic report and keep recovery data.',
                            reason_code='restart-unverified')
        installer.progress(RESTART_MESSAGE)
        return {'removed': False, 'verified_clean': False, 'restart_required': True}

    if pending.get('stage') == 'restart-required':
        store.checkpoint(profile, stage='requested', removal_reason='removal-recheck-required')
    resident = current.get('resident_installer') is True
    cancellation = current.get('cancellation', {})
    if cancellation.get('failed_install_component'):
        record_restart(failed_install_component=cancellation['failed_install_component'])
    if guard:
        writers = device('idle', after_stop=True, wait_for_idle=True)
        if writers.get('homebrew_observed') is True:
            return require_restart(['homebrew-request-unverified'], observed_writer=True,
                                   rearm=proof is not None and (new_kernel or
                                       'homebrew-request-unverified' not in pending.get('cleanup_restart_triggers', [])))
        if writers.get('installer_running') is True:
            raise UserError('An original TV operation is still running. Wait and try again.',
                            reason_code='original-writer-active')

    # The optional monitor can settle older requests. The first supported
    # fixed-ID remove has its own terminal, even without monitoring privilege.
    removals = dict(pending.get('removals', {}))
    submitted = {app for app in APPS if removals.get(app) == 'submitted'}
    uncertain_install = previous is not None or resident
    package_idle = False
    if uncertain_install or submitted:
        deadline = monotonic() + 20
        waiting = False
        while True:
            try:
                package_idle = _package_installer_idle(installer, pending, optional_monitor=guard)
            except UserError as error:
                if error.reason_code != 'original-writer-active':
                    raise
                if not waiting:
                    installer.progress('Waiting for the original TV operation…')
                    waiting = True
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise
                sleep(min(1, remaining))
                continue
            break

    if guard:
        # The drain and package-manager wait can finish an old registration.
        # Read current paths and exact package IDs before changing controls.
        if uncertain_install or submitted or 'cancellation' in writers:
            current = device('inventory')
            check(current, defer_packages=True)
            store.checkpoint(profile, cleanup_staging_ids=current['staging_ids'])
            cancellation = current.get('cancellation', {})
    if guard or uncertain_install or submitted:
        apps, carriers = catalog()

    def nominated(observation, app):
        footprint = _has_developer_target(observation, app)
        # SAM is optional, but a positive conflicting mapping raises before
        # the vendor request, even when an exact footprint is visible.
        if footprint or observation.get('legacy_layout') or app in sam_readback:
            return _exact_developer_app(installer, app) or footprint
        return False

    targets = apps.copy()
    if guard:
        for app in APPS:
            if app not in apps and nominated(current, app):
                targets.add(app)
                sam_readback.add(app)

    if scoped and not targets.intersection(APPS).issubset(pending['hd_slots']):
        refuse()
    configuration_pending = cancellation.get('eim_pending') or cancellation.get('launch_pending')
    configuration_settled = False
    if configuration_pending:
        # The original configuration is bound to the immutable capsule under
        # this removal goal. Save its verified settlement before another
        # request can replace the shared boot proof.
        original = previous['observer_operation']
        configuration_settled = pending.get('cleanup_original_configuration_settled') == original
        if not configuration_settled and new_kernel and 'original-configuration-unverified' in boot_triggers:
            store.checkpoint(profile, cleanup_original_configuration_settled=original)
            configuration_settled = True

    bound_package_pending = cancellation.get('package_pending') is True
    record_restart(resident_history=resident, cancellation_present=bool(cancellation),
                   configuration_pending=bool(configuration_pending), package_pending=bound_package_pending)

    # A proof predating our new vendor request cannot settle that request.
    if submitted and not package_idle and not (new_kernel and 'package-removal-unverified' in boot_triggers):
        return require_restart(['package-removal-unverified'], rearm=proof is not None
                               and 'package-removal-unverified' not in boot_triggers)
    if configuration_pending and not configuration_settled:
        return require_restart(['original-configuration-unverified'], rearm=proof is not None
                               and 'original-configuration-unverified' not in boot_triggers)
    older_request = legacy_install or (isinstance(previous, dict)
        and (previous.get('stage') in ('submitted', 'removing') or
             isinstance(previous.get('removals'), dict) and 'submitted' in previous['removals'].values()))
    older_request = older_request or not guard and uncertain_install
    older_pending = older_request and not (package_idle or new_kernel or uptime_reset)
    if older_pending and (not guard or not targets.intersection(APPS)):
        return require_restart([_PRIOR_OPERATION_RESTART])
    original_package_settled = package_idle or new_kernel and 'original-package-unverified' in boot_triggers
    if bound_package_pending and not original_package_settled and not targets.intersection(APPS):
        return require_restart(['original-package-unverified'], rearm=proof is not None
                               and 'original-package-unverified' not in boot_triggers)
    def terminal_cleanup_ready(catalog_apps):
        return (guard and removals.get(APPS[0]) == 'terminal'
                and not any(removals.get(app) == 'submitted' for app in APPS)
                and not catalog_apps.intersection(APPS)
                and targets.intersection(APPS) <= {app for app in APPS if removals.get(app) == 'terminal'}
                and not older_pending
                and (not configuration_pending or configuration_settled)
                and (not bound_package_pending or original_package_settled))

    terminal_cleanup = terminal_cleanup_ready(apps)
    retained_cleanup_reboot = (terminal_cleanup and observed_new_kernel
                              and 'process-idle-unverified' in boot_triggers)
    record_restart(phase='before-stop', terminal_cleanup=terminal_cleanup,
                   all_targets_terminal=targets.intersection(APPS) <= {app for app in APPS if removals.get(app) == 'terminal'},
                   project_catalog_absent=not bool(apps.intersection(APPS)), resident_history=resident,
                   cancellation_present=bool(cancellation), configuration_pending=bool(configuration_pending),
                   package_pending=bound_package_pending, older_pending=older_pending,
                   decision='continuing')
    process_phase = 'before-stop'
    installer.progress('Restoring TV controls…')
    idle_helper = False
    if guard and removals.get(APPS[0]) == 'terminal':
        before_stop = device('idle')
        if before_stop.get('project_running') is False:
            idle_helper = (before_stop.get('idle') is True or retained_cleanup_reboot
                           and before_stop.get('proc_enumerated') is True)
            if terminal_cleanup and not idle_helper:
                residue = device('inventory', allow_empty_dirs=True)
                check(residue, defer_packages=True)
                if residue.get('empty_helper_dirs_retained') is True:
                    return require_restart(['process-idle-unverified'], rearm=restarted)
    stopped = device('stop', allow_empty_dirs=idle_helper)
    helper_stop_blocked = any(row.get('scope') == 'helper-control' for row in stopped['blocked'])
    helper_stop_restarted = not guard and new_kernel and 'catalog-helper-stop-unverified' in boot_triggers
    unverified_helper_stop = not guard and APPS[0] in apps and helper_stop_blocked and not helper_stop_restarted
    if unverified_helper_stop:
        return require_restart(['catalog-helper-stop-unverified'], rearm=restarted)
    stop_check = defer_catalogued_paths(stopped)
    if helper_stop_restarted:
        stop_check = dict(stop_check, blocked=[row for row in stop_check['blocked']
                                              if row.get('scope') != 'helper-control'])
    check(stop_check, defer_packages=True, action='stop')
    invalid_stop_record = stopped.get('invalid_stop_record') is True
    if invalid_stop_record:
        # A missing volatile marker alone cannot replace a failed Stop.
        if not new_kernel:
            return require_restart(['invalid-helper-stop-record'])
    unavailable = set(pending.get('cleanup_startup_unavailable', []))
    inaccessible_packages = {_protected_package(row) for row in current['blocked'] + stopped['blocked']
                             if not row.get('developer_path')}
    inaccessible_packages.discard(None)
    startup_access_blocked = not restarted and bool(inaccessible_packages - targets)
    startup_disable_unverified = False
    disabled_services = []
    inaccessible_startup = ({row['scope'] for row in current['blocked'] + stopped['blocked']
                             if _protected_package(row)} if invalid_stop_record else set())
    for app, service in zip(APPS, STARTUP_SERVICES):
        catalogued = not guard and app in apps
        if ((not catalogued and service not in current['startup_services']
             and 'startup-service ' + service not in inaccessible_startup)
                or app in carriers
                or (restarted and service in unavailable and not invalid_stop_record)):
            continue
        try:
            if guard:
                device('inventory')
            reply = installer.remote.luna(service + '/disable', {}, timeout=10)
            if service == 'com.local.nativehome.service':
                cancel = reply.get('cancel', {})
                disabled = cancel.get('returnValue') is True or cancel.get('errorCode') == 2
            else:
                state = reply.get('state', {})
                disabled = state.get('enabled') is False and not state.get('error')
            if not disabled:
                raise UserError('TV startup could not be disabled. Try again.')
            disabled_services.append(service)
        except UserError as error:
            if not isinstance(error, TVRejected) and str(error) not in (
                    'TV startup could not be disabled. Try again.',
                    'TV operation timed out. Run cytv status before retrying.',
                    'TV command ended without a confirmed result. Run cytv status.'):
                raise
            # A failed optional service cannot make its own broken files
            # undeletable. Check the SSH connection, then move restart earlier.
            device('inventory')
            unavailable.add(service)
            startup_disable_unverified |= invalid_stop_record or app not in targets
    if unavailable:
        installer.store.checkpoint(installer.profile, cleanup_startup_unavailable=sorted(unavailable))
    if guard:
        device('inventory')
    initial_input = read_home_input()
    inputs_removed = initial_input is False or (
        can_delete_input(initial_input) and _delete_input_shortcut(installer))
    store.checkpoint(profile, cleanup_inputs_pending=input_observed or not inputs_removed)
    if guard:
        device('inventory')
    try:
        evidence.update(restore_stock_home(installer, allow_legacy_launch_ack=retained_cleanup_reboot and idle_helper))
    except TVRejected as error:
        error.removal_failure_phase = 'controls-unverified'
        raise
    installer.store.checkpoint(installer.profile, stage='controls-restored')
    external_update = current.get('external_update_hint')
    if external_update is not None:
        installer.store.checkpoint(installer.profile, previous_update_status=external_update)
    restart_triggers = []
    if startup_access_blocked:
        restart_triggers.append('protected-package-access')
    if startup_disable_unverified:
        restart_triggers.append('startup-disable-unverified')
    if not guard and external_update is not None and not restarted:
        restart_triggers.append('resident-installer-evidence')
    if invalid_stop_record and restart_triggers:
        raise UserError('Removal could not be verified. Review recovery options before continuing.', reason_code='cleanup-check-failed')
    if restart_triggers:
        return require_restart(restart_triggers, rearm=restarted)

    process_phase = 'before-packages'
    for panel in PANELS:
        if guard or panel not in apps or device('idle', after_stop=True).get('ribbon_app_running') is not True:
            continue
        for uri in ('com.webos.applicationManager/closeByAppId', 'com.webos.applicationManager/dev/closeByAppId'):
            try:
                closed = installer.remote.luna(uri, {'id': panel}, timeout=5)
                if not isinstance(closed, dict) or closed.get('returnValue') is not True:
                    raise TVRejected('The Ribbon window could not be closed.', closed, uri)
            except TVRejected as error:
                if error.close_method_missing and '/dev/' not in uri:
                    continue
                if not (error.overlay_not_running if panel == HOME_OVERLAY else error.ribbon_not_running):
                    raise
                idle = device('idle', after_stop=True)
                if idle.get('proc_enumerated') is not True or idle.get('ribbon_app_running') is not False:
                    raise UserError('The Ribbon window is not confirmed stopped. Recovery data was kept.',
                                    reason_code='cleanup-check-failed') from error
            break
    if not wait_for_stopped_processes(invalid_stop_record or
                                     not restarted and (uncertain_install or inaccessible_packages or unavailable),
                                     drain_services=disabled_services, allow_home_app=guard and APPS[1] in apps and not invalid_stop_record,
                                     allow_helper_app=guard and APPS[0] in apps and not invalid_stop_record,
                                     allow_ribbon_app=guard and bool(apps.intersection(PANELS)) and not invalid_stop_record):
        if invalid_stop_record:
            raise UserError('Removal could not be verified. Review recovery options before continuing.', reason_code='cleanup-check-failed')
        return require_restart(['process-idle-unverified'], rearm=restarted)
    rejected = None
    unchanged_apps = apps.copy()

    def catalog_after_removal(expected_absent):
        listed, _ = catalog()
        if terminals_this_pass and listed.intersection(expected_absent):
            # LG's catalog can lag the vendor terminal. Retry only the read.
            sleep(1)
            listed, _ = catalog(timeout=5)
        return listed

    def catalog_conflict(listed):
        record_restart(catalog_conflicts=_catalog_conflicts(removals, listed))
        return _unverified_package_removal()

    # opkg 0.1.8 deletes com.gathin.tvhome.* metadata when removing Home,
    # including the separate Ribbon package's file list. Keep APPS in service order.
    for app, message in ((APPS[0], 'Removing Helper…'), *((panel, 'Removing the Ribbon window…') for panel in PANELS),
                         (APPS[1], 'Removing Home…'), (APPS[2], 'Removing the updater…'),
                         (SCREENSAVER_APP, 'Removing the screensaver…')):
        if app not in targets:
            continue
        if removals.get(app) == 'terminal':
            if app in apps:
                raise catalog_conflict(unchanged_apps)
            # A surviving exact footprint still needs readback or safe sweep.
            continue
        if guard:
            fresh = device('inventory')
            check(fresh, defer_packages=True)
            if app not in apps and not nominated(fresh, app):
                continue
        if app == APPS[1]:
            for panel in PANELS:
                if panel not in targets:
                    continue
                if removals.get(panel) != 'terminal' and rejected:
                    raise rejected
                if panel in terminals_this_pass:
                    listed = catalog_after_removal((panel,))
                    if panel in listed:
                        raise catalog_conflict(listed)
        installer.progress(message)
        if scoped:
            live = store.pending(profile)
            if (not live or live.get('previous') != original or live.get('removal_operation') != pending['removal_operation']
                    or app not in removal_scope(installer, original, live)):
                refuse()
        removals[app] = 'submitted'
        checkpoint = {'stage': 'package-removal', 'removals': removals}
        if guard and 'package-removal-unverified' in boot_triggers:
            # The earlier reboot can settle other work, but it predates this
            # request. Retire its vendor coverage before sending the request.
            checkpoint['cleanup_restart_triggers'] = [
                trigger for trigger in boot_triggers if trigger != 'package-removal-unverified']
        store.checkpoint(profile, **checkpoint)
        unchanged_apps.discard(app)
        observe_catalog(unchanged_apps)
        try:
            _remove_package(installer, app)
        except TVRejected as error:
            # A malformed stream can also raise TVRejected. Only a scoped,
            # definite rejection releases our submitted checkpoint.
            if not guard or error.definite_package_removal_rejection(app):
                removals.pop(app)
                store.checkpoint(profile, removals=removals)
                if app not in apps:
                    # We know this request finished. Try independent targets,
                    # but leave the failed target and its dependent sweep pending.
                    if rejected is None:
                        from .diagnostic_context import record_first_failure
                        record_first_failure(store, profile, pending, {
                            'action': 'uninstall', 'phase': 'uninstall',
                            'error_type': type(error).__name__, 'reason_code': error.reason_code,
                            'luna': error.luna,
                        })
                        rejected = error
                    continue
            raise
        removals[app] = 'terminal'
        terminals_this_pass.add(app)
        store.checkpoint(profile, removals=removals)
    if rejected:
        raise rejected
    if older_pending:
        return require_restart([_PRIOR_OPERATION_RESTART])
    if 'homebrew-request-unverified' in boot_triggers and not new_kernel:
        return require_restart(['homebrew-request-unverified'])
    if bound_package_pending and not original_package_settled:
        return require_restart(['original-package-unverified'], rearm=proof is not None
                               and 'original-package-unverified' not in boot_triggers)
    if not guard:
        remaining_apps = {entry['id'] for entry in installer.installed_apps()}
        observe_catalog(remaining_apps)
        if any(app in remaining_apps for app in APPS):
            raise catalog_conflict(remaining_apps)
    if guard:
        # This pass may have obtained the missing terminals. Recompute from
        # those receipts and a fresh catalogue before the final process check.
        remaining_apps = catalog_after_removal(APPS)
        terminal_cleanup = terminal_cleanup_ready(remaining_apps)
        retained_cleanup_reboot = (terminal_cleanup and observed_new_kernel
                                  and 'process-idle-unverified' in boot_triggers)
        project_catalog_absent = not remaining_apps.intersection(APPS)
        record_restart(terminal_cleanup=terminal_cleanup,
                       all_targets_terminal=targets.intersection(APPS) <= {app for app in APPS if removals.get(app) == 'terminal'},
                       project_catalog_absent=project_catalog_absent)
        if not project_catalog_absent:
            # A terminal reply does not authorize sweeping a registered package.
            raise catalog_conflict(remaining_apps)
    # Vendor terminal must also retire a delegated package runtime before its
    # files are swept. A failed/partial vendor stop is never permission to unlink.
    process_phase = 'after-packages'
    if delegated_package_processes and not wait_for_stopped_processes(True, verify_after_remove=True):
        return require_restart(['process-idle-unverified'], rearm=restarted)
    installer.progress('Removing project files…')
    store.checkpoint(profile, stage='private-cleanup')
    swept = device('sweep', allow_empty_dirs=True)
    check(swept, action='sweep')
    installer.progress('Verifying removal…')
    process_phase = 'final-readback'
    final, process_stopped = verify_functional(not restarted or reused_restart or invalid_stop_record,
        allow_empty_dirs=any(swept.get(key) is True for key in RETAINED_DIR_FLAGS))
    if not process_stopped:
        return require_restart(['process-idle-unverified'], rearm=restarted)
    if guard:
        device('inventory')
        check_surviving_registrations()
    remaining_input = read_home_input()
    if not inputs_removed and guard and can_delete_input(remaining_input):
        inputs_removed = _delete_input_shortcut(installer)
        if inputs_removed:
            remaining_input = read_home_input()
    if not home_input_cleared(remaining_input, observed=input_observed, acknowledged=inputs_removed):
        store.checkpoint(profile, removal_reason='controls-unverified', cleanup_inputs_pending=True)
        raise UserError('TV controls could not be verified. Review recovery options before continuing.', reason_code='controls-unverified')
    if proof is not None and not pending.get('cleanup_boot_release_started'):
        if restarted:
            store.checkpoint(profile, cleanup_boot_verified=True,
                             cleanup_helper_kernel_changed=retained_cleanup_reboot)
        elif not uptime_reset:
            store.checkpoint(profile, cleanup_boot_release_started=True)
        # The scoped uptime observation is already saved. It has no marker
        # to retire and cannot set the broader cleanup_boot_verified field.
        _device(installer, 'boot-retire' if restarted else 'boot-release', proof=proof)
    result = {'removed': True, 'verified_clean': True}
    for key in RETAINED_DIR_FLAGS:
        if final.get(key) is True:
            result[key] = True
    if (final.get('legacy_registrations_unverified')
            or guard and current.get('legacy_layout') and not final.get('legacy_layout')):
        result['legacy_registrations_unverified'] = True
    if final['present'] or final['blocked'] or swept['blocked']:
        result['temporary_files_retained'] = True
        installer.progress('Some temporary recovery files were kept.')
    remove_single_tile(installer)
    store.checkpoint(profile, stage='verified-clean', removal_reason='removal-verified', result=result,
                     cleanup_inputs_pending=False,
                     cleanup_helper_kernel_changed=retained_cleanup_reboot and
                     any(result.get(key) is True for key in RETAINED_DIR_FLAGS))
    return finish(result)
