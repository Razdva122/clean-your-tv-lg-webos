"""Removal-only adapter for the immutable Developer Mode observer."""
from .no_root_observer import PROGRAM, companion_source

# Run trusted helpers in the same TV process as the guarded mutation. The
# retained observer is read only to authenticate its original plan binding.
def cancellation_source(program):
    return program.replace(
        "var input=JSON.parse(process.argv[process.argv.length-1]), plan=input.plan;",
        "var input=cancellationInput, plan=input.plan;"
    ).replace(
        "if(typeof c.O_NOFOLLOW",
        r"""if(input.receipt){
 var receipt=input.receipt, operationDir=root+'/operations/'+receipt.operation;
 directory(root,true);directory(root+'/operations',true);directory(operationDir,true);
 plan=json(operationDir+'/plan.json');
 if(!plan||plan.action!=='install'||plan.operation!==receipt.operation||
    plan.diagnostic_id!==receipt.diagnostic_id||plan.source_sha256!==receipt.source_sha256||
    plan.configuration_sha256!==receipt.configuration_sha256||plan.connection!==undefined||
    plan.root_handoff!==undefined||(plan.private_root||receipt.default_root)!==root||
    !Array.isArray(plan.slots)||plan.slots.length!==apps.length||
    plan.slots.some(function(slot,i){return !slot||slot.version!==receipt.versions[i];}))
  fail('foreign-evidence');
}
if(typeof c.O_NOFOLLOW""",
    ).replace("var result;\nswitch(input.command){", r"""
function cancel(){
 var goal=input.goal, fence='cancel-removal.json', prepared=opdir+'/reservation';
 var beforeRequest=input.inspect&&input.receipt&&goal===null;
 if(plan.action!=='install'||(!beforeRequest&&!/^[a-f0-9]{32}$/.test(goal)))fail('invalid-cancellation');
 if(!exists(opdir)||!exists(opdir+'/prepared.json'))return {};
 var inActive=exists(active+'/'+marker)||exists(active+'/'+fence);
 if(!inActive&&!exists(prepared)&&!exists(opdir+'/closed.json')){
  // The old reservation is absent. Read only this original operation's
  // effects, if it was able to submit anything.
  if(!plan.slots.some(function(s,i){return exists(claimName(i));}))return {};
 }
 var identity=checked(), closure=closed(), dir=inActive?active:exists(prepared)?prepared:null;
 if(!dir)return input.finalizing?{}:effects(closure);
 var pinned=directory(dir,true);
 if(pinned.dev!==identity.dev||pinned.ino!==identity.ino)fail('foreign-reservation');
 var expected=binding();expected.goal=goal;expected.nonce=identity.nonce;expected.dev=identity.dev;expected.ino=identity.ino;
 var tmp=opdir+'/.cancel-'+goal;
 function check(name){
  if(!same(pinned,directory(name,true))||!same(pinned,fs.statSync('.')))fail('changed-reservation');
  var names=fs.readdirSync('.'), owner=names.indexOf(marker)>=0, marked=names.indexOf(fence)>=0;
  if(names.length!==Number(owner)+Number(marked)||!marked&&!owner||
      !owner&&!closure&&!input.finalizing)fail('foreign-reservation');
  if(owner&&bound(json(name+'/'+marker)).nonce!==identity.nonce)fail('foreign-reservation');
  if(marked){
   if(beforeRequest)fail('foreign-reservation');
   // Recover the extra link if the previous process died during publication.
   var leaf=fs.lstatSync(fence);
   if(leaf.nlink===2&&exists(tmp)&&same(leaf,fs.lstatSync(tmp))){
    if(input.inspect)return {owner:owner,marked:marked,interrupted:true};
    fs.unlinkSync(tmp);sync(opdir);
   }
   if(canonical(json(name+'/'+fence))!==canonical(expected))fail('foreign-reservation');
  }
  return {owner:owner,marked:marked};
 }
 var prior=process.cwd(), fd=fs.openSync(dir,c.O_RDONLY|c.O_DIRECTORY|c.O_NOFOLLOW), result;
 try{
  if(!same(pinned,fs.fstatSync(fd)))fail('changed-reservation');
  process.chdir(dir);
  var state=check(dir);
  if(input.inspect)return {reservation:{dev:identity.dev,ino:identity.ino},interrupted:state.interrupted===true};
  if(!state.marked){
   if(input.finalizing)fail('foreign-reservation');
   // Publish complete bytes without an intermediate child in the reservation.
   if(exists(tmp)){
    var staging=fs.lstatSync(tmp);
    if(!staging.isFile()||staging.uid!==uid||staging.nlink!==1||(staging.mode&511)!==384)fail('changed-cancellation');
    fs.unlinkSync(tmp);
    exclusive(tmp,canonical(expected));
   }else exclusive(tmp,canonical(expected));
   check(dir);fs.linkSync(tmp,fence);fs.fsyncSync(fd);
   fs.unlinkSync(tmp);sync(opdir);
  }
  if(dir===prepared){
   if(exists(active)&&fs.readdirSync(active).length)fail('foreign-reservation');
   // A competing prepare can win this rename. Its nonempty directory cannot
   // be replaced. An old prepare may already have moved our pinned inode.
   try{fs.renameSync(prepared,active);}catch(e){if(e.code!=='ENOENT')throw e;}
   dir=active;sync(root);sync(opdir);
  }
  state=check(dir);if(!state.marked)fail('foreign-reservation');
  result=input.finalizing?{}:effects(closure);
  result.reservation={dev:identity.dev,ino:identity.ino};
  if(input.retire){
   if(!input.finalizing)fail('invalid-cancellation');
   if(state.owner){fs.unlinkSync(marker);fs.fsyncSync(fd);}
   check(dir);fs.unlinkSync(fence);fs.fsyncSync(fd);
  }
 }finally{process.chdir(prior);fs.closeSync(fd);}
 if(input.retire){
  try{fs.rmdirSync(dir);}catch(e){if(['ENOENT','ENOTEMPTY','EEXIST'].indexOf(e.code)<0)throw e;}
  sync(root);result.reservation=null;
 }
 return result;
}
function effects(closure){
 if(closure)return {};
 var failedApp=null;
 var inspected=plan.rollback?plan.slots.concat([plan.slots[1],plan.slots[0]]):plan.slots;
 var unresolved=inspected.some(function(slot,i){
  var claim=evidence(i,'claim'), terminal=evidence(i,'terminal');
  if(claim&&claim.disposition==='request'&&terminal&&terminal.terminal==='failure'&&
     terminal.reply&&terminal.reply.details&&terminal.reply.details.reason==='FAILED_IPKG_INSTALL')
   failedApp=slot.app;
  return claim&&claim.disposition==='request'&&(!terminal||Object.keys(terminal.reply||{}).length===0||
    ['success','failure'].indexOf(terminal.terminal)<0);
 });
 var result={package_pending:unresolved, eim_pending:configState('eim')==='unknown',
             launch_pending:configState('launch')==='unknown'};
 if(failedApp)result.failed_install_app=failedApp;
 return result;
}
try{return cancel();}catch(e){
 // A real staged reservation can still be promoted by an old process.
 // Unreadable operation history by itself does not establish such a writer.
 try{e.cancelReservation=exists(opdir+'/reservation');}catch(ignored){}
 throw e;
}
var result;
switch(input.command){
""")


SOURCE = cancellation_source(PROGRAM)
COMPANION_SOURCE = cancellation_source(companion_source(PROGRAM))
