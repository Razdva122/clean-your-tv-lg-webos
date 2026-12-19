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
    spec.trigger.method==='luna://com.webos.bootManager/getBootStatus'&&
    same(spec.type,{continuous:true,foreground:true,persist:true})&&
    samples[path].hash===release.files['usr/palm/services/'+app+'.service/activity.json']&&
    pending.version===1&&pending.mode==='recovery-only'&&pending.files[path]===samples[path].hash&&
    same(record(root+'activity-registration.json'),{creator:creator,activity:spec})&&unchanged());
  return spec;
 }
 // Compare only fixed CYTV paths against the pending installer's own receipts.
 // A match says nothing about effective LS2 policy or previous callback delivery.
 function snapshot(p){
  // The transpiled Node 0.12 service includes its dependencies (about 2.6 MiB).
  var item=optional(p,p===root+'service/service.js'?4194304:1048576,18);
  return item?sha(item.bytes):null;
 }
 function compare(paths,proof){
  try{
   var first=proof(), result='match', snapshots=[];
   requireTrue(object(first));
   paths.forEach(function(p){
    var expected=first[p];
    requireTrue(digest(expected));
    var hash=snapshot(p);
    if(hash!==expected)result='different';
    snapshots.push(hash);
   });
   requireTrue(same(first,proof())&&paths.every(function(p,i){
    return snapshots[i]===snapshot(p);
   }));
   return result;
  }catch(_){return 'unavailable';}
 }
 function registration(){
  var prefix='/var/luna-service2-dev/',name=app+'.service';
  var paths=['services.d/'+name+'.service','roles.d/'+name+'.service.json',
   'client-permissions.d/'+name+'.service.json','api-permissions.d/'+name+'.api.json'].map(function(s){return prefix+s;});
  return compare(paths,function(){
   var saved=parse(read(root+'ls2-provision-snapshot.json',1048576)), result={};
   requireTrue(saved.version===1&&saved.service===name&&!('phase' in saved)&&
    same(saved.capabilities,['theme-receiver-v1','wallpaper-media-v1','c1-keyfilter-v2','palm-lunasend-v1'])&&
    object(saved.files)&&Object.keys(saved.files).length===paths.length);
   paths.forEach(function(p){
    var entry=saved.files[p];
    requireTrue(object(entry)&&entry.uid===0&&typeof entry.original==='string'&&
     sha(entry.original)===entry.original_sha256&&!('previous_installed_sha256' in entry));
    result[p]=entry.installed_sha256;
   });
   return result;
  });
 }
 function recovery(){
  var paths=['home-backend.json','run-recovery-service','service/boot-recover.sh','service/service.js',
    'service/handlers.js','python_boot.js','runtime/cli.py','runtime/c1_gate.py','runtime/c1_keyfilter.py'];
  return compare(paths.map(function(p){return root+p;}),function(){
   var p=root+'recovery-provision.pending.json',raw=read(p,1048576);
   requireTrue(sha(raw.bytes)===samples[p].hash);
   return parse(raw).files;
  });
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
   Object.keys(spec.type).every(function(k){return item.type[k]===spec.type[k];})?'matched':'mismatch';
 }
 function stop(){failed=true;child.kill('SIGKILL');}
 try{
  var spec=original(), child=require('child_process').spawn('/usr/bin/luna-send',
   ['-n','1','luna://com.palm.activitymanager/list',
    JSON.stringify({details:true,subscribers:true,current:false,internal:false})],{stdio:['pipe','pipe','pipe']});
  var chunks=[],size=0,failed=false,timer=setTimeout(stop,8000);
  child.on('error',function(){failed=true;});
  [child.stdin,child.stdout,child.stderr].forEach(function(s){s.on('error',stop);});
  child.stderr.on('data',stop);
  child.stdout.on('data',function(chunk){
   size+=chunk.length;
   if(size>2097152)stop();
   else if(!failed)chunks.push(chunk);
  });
  child.on('close',function(code,signal){
   clearTimeout(timer);
   var status='unavailable';
   try{
    if(!failed&&!signal&&code===0&&unchanged()){
     var result=classify(JSON.parse(Buffer.concat(chunks).toString()),spec);
     if(result==='absent')result+=' '+registration()+' '+recovery();
     if(unchanged())status=result;
    }
   }catch(_){}
   console.log(status);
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
                if fields in (['matched'], ['mismatch']):
                    return {'startup_activity': fields[0]}
                if (len(fields) == 3 and fields[0] == 'absent'
                        and all(x in ('match', 'different', 'unavailable') for x in fields[1:])):
                    return dict(startup_activity='absent', registration_files=fields[1], recovery_files=fields[2])
        except (OSError, RuntimeError, ValueError, TypeError):
            pass
    return {'startup_activity': 'unavailable'}
