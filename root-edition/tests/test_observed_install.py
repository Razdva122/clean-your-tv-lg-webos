import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import unittest,os,json,io,tempfile
from unittest.mock import patch
from observed_install import install,OutcomeUnknown
class Fake:
 def __init__(self,pid):
  self.pid=pid;self.code=None;self.stdin=io.BytesIO();self.stderr=io.BytesIO();r,w=os.pipe();self.stdout=os.fdopen(r,'rb',buffering=0);self.writer=w
 def send(self,obj):os.write(self.writer,json.dumps(obj,ensure_ascii=False).encode())
 def poll(self):return self.code
 def terminate(self):self.code=-15
 def kill(self):self.code=-9
 def communicate(self,timeout):return b'',b''
 def close(self):self.stdout.close();os.close(self.writer)
class Tests(unittest.TestCase):
 def run_case(self,final=True,mismatch=False,active=False,callback=None,accepted_event=False,accept_error=False,ready_callback=None,check_stage=False,completed_callback=None,direct_reply=None):
  tmp=tempfile.TemporaryDirectory();root=Path(tmp.name);source=root/'private';source.mkdir(mode=0o700)
  package=source/'test.ipk';package.write_bytes(b'verified package');package.chmod(0o600)
  public=root/'public'
  procs=[]
  def popen(args,**kwargs):
   p=Fake(41+len(procs));procs.append(p)
   if len(procs)==1:p.send({'subscribed':True,'returnValue':True,'status':{'apps':[{'id':'other'}] if active else []}})
   else:
    self.assertIn('/status',procs[0].uri)
    ipk=json.loads(args[3])['ipkUrl']
    if check_stage:
     self.assertNotEqual(Path(ipk),package)
     self.assertEqual(Path(ipk).parent.parent,public)
     self.assertEqual(Path(ipk).read_bytes(),b'verified package')
     self.assertEqual(Path(ipk).stat().st_mode & 0o777,0o644)
     self.assertEqual(Path(ipk).parent.stat().st_mode & 0o777,0o755)
     self.assertEqual(source.stat().st_mode & 0o777,0o700)
     self.assertEqual(package.stat().st_mode & 0o777,0o600)
    p.send({'statusValue':37} if direct_reply is None else direct_reply)
    if accepted_event:procs[0].send({'id':'test.app','returnValue':False if accept_error else True,'statusValue':37,'details':{'packageId':'test.app','ipkFile':ipk,'client':'wrong' if mismatch else 'com.webos.lunasend-42'}})
    if final:procs[0].send({'message':'Готово','id':'test.app','statusValue':30,'details':{'packageId':'test.app','ipkFile':ipk,'client':'wrong' if mismatch else 'com.webos.lunasend-42'}})
   p.uri=args[2];return p
  try:
   with patch('observed_install.subprocess.Popen',popen),patch('observed_install.STAGING_ROOT',public,create=True),patch('observed_install.TRUST_ANCHOR',root,create=True):
    options={'on_completed':completed_callback} if completed_callback is not None else {}
    result=install('test.app',str(package),timeout=.03,on_accepted=callback,on_ready=ready_callback,**options)
    if check_stage:self.assertEqual(list(public.iterdir()),[])
    return result,procs
  finally:
   if check_stage and not final:self.assertTrue(list(public.glob('*/package.ipk')),'unknown install must retain its backend-readable IPK')
   for p in procs:p.close()
   tmp.cleanup()
 def test_only_the_verified_package_is_exposed_to_appinstalld(self):self.run_case(check_stage=True)
 def test_unknown_install_retains_the_backend_package(self):
  with self.assertRaises(OutcomeUnknown):self.run_case(final=False,check_stage=True)
 def test_unsafe_staging_root_is_rejected_before_luna_submission(self):
  import observed_install
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp).resolve();public=root/'public';public.mkdir();public.chmod(0o777)
   package=root/'test.ipk';package.write_bytes(b'verified package')
   with patch('observed_install.STAGING_ROOT',public),patch('observed_install.TRUST_ANCHOR',root,create=True),patch('observed_install.subprocess.Popen') as start:
    with self.assertRaisesRegex(ValueError,'Unsafe installer staging'):install('test.app',str(package))
    start.assert_not_called()
 def test_error_acceptance_never_reported(self):
  events=[]
  self.run_case(callback=events.append,accepted_event=True,accept_error=True)
  self.assertEqual(events,[])
 def test_ready_hook_precedes_submission(self):
  called=[]
  self.run_case(ready_callback=lambda:called.append('ready'))
  self.assertEqual(called,['ready'])
 def test_acceptance_saved_before_injected_loss(self):
  events=[]
  def accepted(event):events.append(event);raise OutcomeUnknown('Injected')
  with self.assertRaises(OutcomeUnknown):self.run_case(callback=accepted,accepted_event=True)
  self.assertEqual(len(events),1);self.assertEqual(events[0]['statusValue'],37)
 def test_completion_saved_before_observer_shutdown(self):
  receipts=[]
  with patch('observed_install.stop',side_effect=KeyboardInterrupt('lost during cleanup')):
   with self.assertRaises(KeyboardInterrupt):
    self.run_case(completed_callback=receipts.append)
  self.assertEqual(len(receipts),1)
  self.assertTrue(receipts[0]['completed'])
  self.assertEqual(receipts[0]['event']['statusValue'],30)

 def test_missing_or_foreign_terminal_is_never_saved(self):
  for scenario in ({'final':False},{'mismatch':True}):
   receipts=[]
   with self.subTest(scenario=scenario), self.assertRaises(OutcomeUnknown):
    self.run_case(completed_callback=receipts.append,**scenario)
   self.assertEqual(receipts,[])

 def test_foreign_acceptance_not_reported(self):
  events=[]
  with self.assertRaises(OutcomeUnknown):self.run_case(mismatch=True,callback=events.append,accepted_event=True)
  self.assertEqual(events,[])
 def test_split_utf8_response(self):
  real_read=os.read
  with patch('observed_install.os.read',lambda fd,n:real_read(fd,1)):
   self.assertTrue(self.run_case()[0]['completed'])
 def test_matching_independent_completion(self):self.assertTrue(self.run_case()[0]['completed'])
 def test_missing_completion_unknown(self):
  with self.assertRaises(OutcomeUnknown):self.run_case(final=False)
 def test_direct_install_failure_is_reported_without_claiming_an_outcome(self):
  from deploy import install_failure, install_failure_details
  from cytv.errors import root_driver_details
  event={'returnValue':False,'errorCode':-102,'errorText':'PRIVATE'}
  accepted=[];completed=[]
  with self.assertRaises(OutcomeUnknown) as caught:
   self.run_case(final=False,check_stage=True,callback=accepted.append,
                 completed_callback=completed.append,direct_reply=event)
  detail=install_failure_details(install_failure(caught.exception,attempt='a'*32),'a'*32)
  report=root_driver_details(detail)
  self.assertEqual(report['exception_type'],'InstallReplyRejected')
  self.assertEqual(report['luna_error_code'],-102)
  self.assertNotIn('PRIVATE',json.dumps(report))
  self.assertEqual((accepted,completed),([],[]))
 def test_only_a_negative_reply_for_this_request_is_reported(self):
  for event in ({'returnValue':True,'subscribed':True},
                {'returnValue':False,'id':'other','errorCode':-102}, []):
   with self.subTest(event=event),self.assertRaisesRegex(OutcomeUnknown,'No matching backend completion'):
    self.run_case(final=False,direct_reply=event)
 def test_independent_completion_remains_authoritative(self):
  result,_=self.run_case(direct_reply={'returnValue':False,'errorCode':-102})
  self.assertTrue(result['completed'])
 def test_other_client_completion_unknown(self):
  with self.assertRaises(OutcomeUnknown):self.run_case(mismatch=True)
 def test_nonidle_refuses_start(self):
  with self.assertRaises(OutcomeUnknown):self.run_case(active=True)
class EmbeddedSubmission(unittest.TestCase):
 def run_pair(self, change=None, initial=None):
  from observed_install import _install
  app='com.cleanyourtv.root.preview'
  path='/var/lib/clean-your-tv-installer/cytv-root-install-'+'a'*64+'/package.ipk'
  processes=[]
  def start(args, **kw):
   p=Fake(100+len(processes));processes.append(p)
   if len(processes)==1:
    p.send(initial if initial is not None else dict(subscribed=True,returnValue=True,status=dict(apps=[])))
   else:
    for channel,process in enumerate(processes):
     events=[]
     if channel:events.append(dict(returnValue=True,subscribed=True))
     for status in (35,36,37,11,30):
      events.append(dict(id=app,statusValue=status,details=dict(ipkFile=path,packageId='' if status in (35,36) else app,
         state='installed' if status==30 else 'installing' if status==11 else 'ipk parsing')))
     if change:change(channel,events,process)
     for event in events:process.send(event)
   return p
  try:
   with patch('observed_install.subprocess.Popen',start):
    return _install(app,path,timeout=.1,private_submission=True)
  finally:
   for p in processes:p.close()

 def test_negative_or_ambiguous_snapshot_never_submits(self):
  def submitted(*args):self.fail('Submission despite an invalid initial snapshot')
  idle=dict(subscribed=True,returnValue=True,status=dict(apps=[]))
  for initial in (dict(idle,errorCode=-1),dict(idle,subscribed=1),[],dict(idle,status=dict(apps=['other']))):
   with self.subTest(initial=initial),self.assertRaises(OutcomeUnknown):self.run_pair(submitted,initial)

 def test_original_pair_is_required_again_on_readback(self):
  from installation import terminal_install
  result=self.run_pair()
  app=result['event']['id']
  self.assertNotIn('client',result['event']['details'])
  self.assertTrue(terminal_install(result,app))
  self.assertFalse(terminal_install(result,'com.cleanyourtv.root.updater'))
  self.assertFalse(terminal_install(dict(result,submission=None),app))
  result['submission']['request'][-1]['details']['ipkFile']='/other'
  self.assertFalse(terminal_install(result,app))

 def test_same_id_broadcast_and_incomplete_pairs_never_authorize_activation(self):
  for case in ('no-ack','no-acceptance','missing-terminal','foreign-path','other-client','empty-client',
               'rejected','ambiguous','disconnected','wrong-state','out-of-order','other-app','unexpected-progress'):
   def change(channel,events,process):
    if not channel and case!='other-client':return
    if case=='no-ack':events.pop(0)
    if case=='no-acceptance':events.pop(-3)
    if case=='missing-terminal':events.pop()
    if case=='foreign-path':events[-1]['details']['ipkFile']='/other/package.ipk'
    if case=='other-client':events[-3]['details']['client']='com.webos.lunasend-999'
    if case=='empty-client':events[-1]['details']['client']=''
    if case=='rejected':events[0]['returnValue']=False
    if case=='ambiguous':events.insert(-1,events[-3])
    if case=='disconnected':process.terminate()
    if case=='wrong-state':events[-1]['details']['state']='failed'
    if case=='out-of-order':events[-1],events[-3]=events[-3],events[-1]
    if case=='other-app':events[1]['id']='other'
    if case=='unexpected-progress':events[-2]['statusValue']=44
   with self.subTest(case=case),self.assertRaises(OutcomeUnknown):self.run_pair(change)

if __name__=='__main__':unittest.main()

class RemoveTests(unittest.TestCase):
 def run_remove(self,event):
  import observed_install
  self.assertTrue(hasattr(observed_install,'remove'), 'Observed remove is missing')
  p=Fake(45);p.send(event)
  try:
   with patch('observed_install.subprocess.Popen',return_value=p):
    return observed_install.remove('test.app',timeout=.02)
  finally:p.close()
 def test_terminal_removed(self):
  self.assertTrue(self.run_remove({'returnValue':True,'details':{'state':'removed'}})['completed'])
 def test_terminal_success(self):
  self.assertTrue(self.run_remove({'returnValue':True,'details':{'state':'SUCCESS'}})['completed'])
 def test_terminal_rejection_requires_a_well_formed_reply_for_the_requested_package(self):
  from install_driver import failure_summary
  for event,rejected in (
   ({'returnValue':False,'id':'test.app','errorCode':-102},True),
   ({'returnValue':False,'id':'other','errorCode':-102},False),
   ({'returnValue':False,'details':[]},False),
   ({'returnValue':True,'subscribed':True},False),
  ):
   with self.subTest(event=event):
    with self.assertRaises(OutcomeUnknown) as caught:
     self.run_remove(event)
    self.assertIs(failure_summary(caught.exception).get('package_rejected',False),rejected)
 def test_acceptance_or_error_never_completes(self):
  for event in ({'returnValue':True,'subscribed':True}, {'returnValue':False,'details':{'state':'removed'}}, {'returnValue':True,'details':{'state':'not removed'}}, {'returnValue':True,'id':'other','details':{'state':'removed'}}):
   with self.subTest(event=event), self.assertRaises(OutcomeUnknown):self.run_remove(event)
