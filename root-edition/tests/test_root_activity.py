import sys,tempfile,json,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parents[1]))
import activity as a
class Tests(unittest.TestCase):
 def test_palm_create_error_does_not_repeat_the_response(self):
  launch=a.subprocess.Popen
  def reply(args,**kw):
   self.assertEqual(args[-2],'luna://com.palm.activitymanager/create')
   text=json.dumps(dict(returnValue=False,errorCode=13,errorText='PRIVATE'))
   return launch([sys.executable,'-c','import sys;print(sys.argv[1])',text],**kw)
  with patch.object(a.subprocess,'Popen',side_effect=reply):
   with self.assertRaises(ValueError) as caught:a.call('create',{},sender='com.palm.lunasend')
  self.assertEqual(caught.exception.activity_create,'negative-reply')
  self.assertNotIn('PRIVATE',str(caught.exception))

 def test_palm_sender_needs_receipt_and_matching_creator(self):
  sender='com.palm.lunasend'
  spec=json.loads((Path(__file__).parents[1]/'service/activity.json').read_text())
  items=[dict(spec,creator={'serviceId':sender},activityId=4)]
  def call(method,payload,*,sender):
   self.assertEqual(sender,'com.palm.lunasend')
   if method=='create':
    row=json.loads(json.dumps(spec).replace('luna://','palm://'))
    row['type']['bus']='private'
    items.append(dict(row,creator={'serviceId':sender},activityId=4))
    return {'returnValue':True,'activityId':4}
   if method=='cancel':
    self.assertEqual(payload,dict(activityId=4))
    items.clear()
   return dict(activities=list(items))
  with tempfile.TemporaryDirectory() as t, patch.object(a,'STATE',Path(t)), patch.object(a.os,'geteuid',return_value=0),patch.object(a,'call',side_effect=call):
   (a.STATE/'service').mkdir()
   (a.STATE/'service/activity.json').write_text(json.dumps(spec))
   def manage(action):return a.manage(action,Path.read_bytes,Path.write_bytes,sender=sender)
   with self.assertRaisesRegex(ValueError,'Missing recovery activity owner'):manage('unregister')
   self.assertEqual(len(items),1)
   items.clear()
   self.assertTrue(manage('register')['registered'])
   items[0]['trigger']['params']['subscribe']=False
   with self.assertRaisesRegex(ValueError,'Foreign'):manage('unregister')
   items[0]['trigger']['params']['subscribe']=True
   items[0]['creator']={'serviceId':a.SENDER}
   with self.assertRaisesRegex(ValueError,'Foreign'):manage('unregister')
   items[0]['creator']={'serviceId':sender}
   self.assertFalse(manage('unregister')['registered'])

 def test_registration_repeat_and_owned_removal(self):
  spec=json.loads((Path(__file__).parents[1]/'service/activity.json').read_text());items=[]
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'service').mkdir();(root/'service/activity.json').write_text(json.dumps(spec))
   def call(method,payload,*,sender):
    self.assertEqual(sender,a.SENDER)
    if method=='list':
     self.assertEqual(payload,dict(details=True,subscribers=True,current=False,internal=False));return {'activities':list(items)}
    if method=='create':items.append(dict(spec,creator={'serviceId':a.SENDER},activityId=12))
    if method=='cancel':items.clear()
    return {'returnValue':True}
   with patch.object(a,'STATE',root),patch.object(a.os,'geteuid',return_value=0),patch.object(a,'call',side_effect=call):
    for _ in range(2):self.assertTrue(a.manage('register',Path.read_bytes,lambda p,b:p.write_bytes(b))['registered'])
    self.assertEqual(len(items),1)
    items[0]['creator']={'serviceId':'foreign'}
    with self.assertRaises(ValueError):a.manage('unregister',Path.read_bytes,lambda p,b:p.write_bytes(b))
    self.assertEqual(len(items),1)
    items[0]['creator']={'serviceId':a.SENDER}
    self.assertFalse(a.manage('unregister',Path.read_bytes,lambda p,b:p.write_bytes(b))['registered'])
