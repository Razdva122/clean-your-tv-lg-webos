"""Explicit, observation-only check of the interrupted embedded Beta's boot task."""
import json
import re

from .root_passive import READERS, is_native_pending
from .root_staging import product_path


def eligible(profile, pending):
    return (profile.get('edition') == 'root' and profile.get('root_variant') == 'node012-beta'
            and isinstance(pending, dict) and is_native_pending(pending)
            and pending.get('requires_updater') is False and pending.get('migrate') is False
            and not any(k in pending for k in ('previous', 'activation_restore_pending',
                                              'recovery_protocol', 'native_payload'))
            and product_path(pending.get('product_payload'))
            and all(isinstance(pin, str) and re.fullmatch('[a-f0-9]{64}', pin)
                    for pin in (pending.get('release_sha'), pending.get('bundle_sha'))))


# getDetails looks up a name under the caller's bus identity on W17M.
# Use the same ordinary inventory read as clean_removal.activities, without
# naming a sender. No inventory, paths or service errors leave the TV.
PROGRAM = READERS + r"""
 var host=HOST_BINDING, base='/var/lib/clean-your-tv-installation/', root='/var/lib/clean-your-tv-root/';
 var app='com.cleanyourtv.root.preview', creator='com.palm.lunasend', samples={};
 function object(v){return v!==null&&typeof v==='object'&&!Array.isArray(v);}
 function requireTrue(ok){if(!ok)fail('unavailable');}
 function same(a,b){
  if(a===b)return true;
  if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false;
  var keys=Object.keys(a);
  return keys.length===Object.keys(b).length&&keys.every(function(k){
   return Object.prototype.hasOwnProperty.call(b,k)&&same(a[k],b[k]);
  });
 }
 function record(path,limit){
  var raw=read(path,limit||65536);
  samples[path]={hash:sha(raw.bytes),limit:limit||65536};
  return parse(raw);
 }
 function unchanged(){
  return !optional(root+'recovery-provision.json',1048576)&&Object.keys(samples).every(function(p){
   return sha(read(p,samples[p].limit).bytes)===samples[p].hash;
  });
 }
 function original(){
  requireTrue(process.getuid()===0);
  var r=record(base+'request-'+host.op+'.json'), l=record(base+'operation.json');
  requireTrue(r.operation===host.op&&r.action==='install'&&r.state==='recovery_required'&&
    r.stage==='root-deploy'&&r.home_changed===false&&r.code==='installation_requires_recovery'&&
    typeof r.clean_predecessor==='string'&&/^[a-f0-9]{32}$/.test(r.clean_predecessor)&&r.clean_predecessor!==host.op&&
    typeof r.lease==='string'&&/^[a-f0-9]{32}$/.test(r.lease)&&l.schema===1&&l.owner==='product'&&
    l.id===r.lease&&l.journal==='product-'+host.op+'.json'&&l.stage===r.stage&&l.terminal===false);
  requireTrue(same(record(root+'deploy.json'),{version:1,app:app,stage:'provision-finalize-starting'}));
  var release=record(root+'release.json',1048576);
  record(root+'bundle.json',1048576);
  requireTrue(samples[root+'release.json'].hash===host.release&&samples[root+'bundle.json'].hash===host.bundle&&
    release.runtime_variant==='node012-beta'&&release.embedded_install_receipt==='private-ipk-v1');
  var path=root+'service/activity.json', spec=record(path), pending=record(root+'recovery-provision.pending.json',1048576);
  requireTrue(spec.name===app+'.service.recovery'&&spec.callback.method==='luna://'+app+'.service/boot'&&
    same(spec.trigger,{method:'luna://com.webos.bootManager/getBootStatus',params:{subscribe:true},
     where:{op:'=',prop:['signals','core-boot-done'],val:true}})&&
    same(spec.type,{continuous:true,foreground:true,persist:true})&&
    samples[path].hash===release.files['usr/palm/services/'+app+'.service/activity.json']&&
    pending.version===1&&pending.mode==='recovery-only'&&pending.files[path]===samples[path].hash&&
    same(record(root+'activity-registration.json'),{creator:creator,activity:spec})&&unchanged());
  return spec;
 }
 function classify(reply,spec){
  requireTrue(object(reply)&&reply.returnValue===true&&Object.keys(reply).length===2&&
    Array.isArray(reply.activities)&&reply.activities.length>0);
  var ids=Object.create(null);
  var matches=reply.activities.filter(function(row){
   var id=row&&row.activityId;
   requireTrue(object(row)&&typeof row.name==='string'&&row.name.length>0&&
    typeof id==='number'&&id>0&&id<=9007199254740991&&id%1===0&&!ids[id]);
   ids[id]=true;
   return row.name===spec.name;
  });
  if(!matches.length)return 'absent';
  requireTrue(matches.length===1);
  var item=matches[0];
  requireTrue(object(item.creator)&&object(item.trigger)&&object(item.callback)&&object(item.type));
  function method(k){
   if(same(item[k],spec[k]))return true;
   var expected=JSON.parse(JSON.stringify(spec[k]));
   expected.method='palm://'+expected.method.slice(7);
   return same(item[k],expected);
  }
  return (!('bus' in item.type)||item.type.bus==='private')&&
   same(item.creator,{serviceId:creator})&&method('callback')&&method('trigger')&&
   Object.keys(spec.type).every(function(k){return item.type[k]===spec.type[k];})?
   (['complete','cancelling','stopping'].indexOf(item.state)>=0?'terminating':'matched'):'mismatch';
 }
 // Version 3 writes this private receipt after successful registration
 // readback, before it publishes the startup file. Never follow its path.
 function hookReceipt(){
  var raw=optional(root+'startup-hook.json',4096);
  if(!raw)return 'absent';
  var code=root.slice(0,-1);
  var content='#!/bin/sh\nunset NODE_OPTIONS NODE_PATH PYTHONHOME PYTHONPATH\n'+
    'exec /usr/bin/node '+root+'python_boot.js '+code+' '+root+'startup_guard.py '+app+'\n';
  return same(parse(raw),{version:3,path:'/var/lib/webosbrew/init.d/50-clean-your-tv-root',
   owner_app:app,sha256:sha(content)})?'recorded':'different';
 }
 function once(uri,payload,limit,done){
  var child=require('child_process').spawn('/usr/bin/luna-send',
   ['-n','1',uri,JSON.stringify(payload)],{stdio:['pipe','pipe','pipe']});
  var chunks=[],size=0,failed=false,timer=setTimeout(stop,8000);
  function stop(){failed=true;child.kill('SIGKILL');}
  child.on('error',function(){failed=true;});
  [child.stdin,child.stdout,child.stderr].forEach(function(s){s.on('error',stop);});
  child.stderr.on('data',stop);
  child.stdout.on('data',function(chunk){
   size+=chunk.length;
   if(size>limit)stop();
   else if(!failed)chunks.push(chunk);
  });
  child.on('close',function(code,signal){
   clearTimeout(timer);
   var reply=null;
   try{if(!failed&&!signal&&code===0)reply=JSON.parse(Buffer.concat(chunks).toString());}catch(_){}
   done(reply);
  });
 }
 function trigger(reply){
  if(!object(reply)||reply.returnValue!==true||'errorCode' in reply||'errorText' in reply||
     ('subscribed' in reply&&reply.subscribed!==false))return 'unavailable';
  if(!object(reply.signals)||typeof reply.signals['core-boot-done']!=='boolean')return 'unexpected';
  return reply.signals['core-boot-done']?'satisfied':'unsatisfied';
 }
 try{
  var spec=original();
  once('luna://com.palm.activitymanager/list',
   {details:true,subscribers:true,current:false,internal:false},2097152,function(reply){
    try{
     requireTrue(unchanged());
     var category=classify(reply,spec);
     if(category!=='absent'){console.log(category);return;}
     var hook=hookReceipt();
     // One ordinary status read. Do not copy the subscription from the task.
     once('luna://com.webos.bootManager/getBootStatus',{},65536,function(boot){
      try{
       requireTrue(hook===hookReceipt()&&unchanged());
       console.log('absent '+hook+' '+trigger(boot));
      }catch(_){console.log('unavailable');}
     });
    }catch(_){console.log('unavailable');}
   });
 }catch(_){console.log('unavailable');}
}());
"""


def observe(remote, profile, pending):
    if eligible(profile, pending):
        binding = dict(op=pending['product_operation'], release=pending['release_sha'], bundle=pending['bundle_sha'])
        source = PROGRAM.replace('HOST_BINDING', json.dumps(binding))
        try:
            raw = remote.run('env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node',
                             data=source.encode(), timeout=20)
            if isinstance(raw, str) and len(raw) <= 64:
                fields = raw.strip().split(' ')
                if fields in (['matched'], ['mismatch'], ['terminating']):
                    return {'startup_activity': fields[0]}
                if (len(fields) == 3 and fields[0] == 'absent'
                        and fields[1] in ('absent', 'recorded', 'different')
                        and fields[2] in ('satisfied', 'unsatisfied', 'unexpected', 'unavailable')):
                    return dict(startup_activity='absent', hook_receipt=fields[1], boot_trigger=fields[2])
        except (OSError, RuntimeError, ValueError, TypeError):
            pass
    return {'startup_activity': 'unavailable'}
