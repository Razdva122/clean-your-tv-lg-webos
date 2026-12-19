"""Root installer controls only the candidate's fixed recovery activity."""
import json,os,select,subprocess,time
from pathlib import Path
NAME='com.cleanyourtv.root.preview.service'
SENDER='com.webos.lunasend-cytvrootrecovery'
STATE=Path('/var/lib/clean-your-tv-root')

def call(method,payload,*,sender=SENDER):
    if method not in ('list','create','cancel'):raise ValueError('Unsupported activity operation')
    if sender not in (SENDER,'com.palm.lunasend'):raise ValueError('Unexpected recovery activity creator')
    p=subprocess.Popen(['/usr/bin/luna-send','-m',sender,'-n','1','luna://com.palm.activitymanager/'+method,json.dumps(payload)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        data=b'';end=time.monotonic()+15
        while time.monotonic()<end:
            if not select.select([p.stdout],[],[],max(0,end-time.monotonic()))[0]:break
            chunk=os.read(p.stdout.fileno(),65536)
            if not chunk:break
            data+=chunk
            if len(data)>2097152:raise ValueError('Activity reply too large')
            try:reply=json.loads(data)
            except ValueError:continue
            if reply.get('returnValue') is not True:
                if method != 'create' or sender != 'com.palm.lunasend':
                    raise ValueError('Activity '+method+': '+str(reply))
                error = ValueError('Activity create failed')
                if reply.get('returnValue') is False:
                    # W17M uses the same denial for the callback and the
                    # trigger. Never infer which check failed from its wording.
                    denied = (type(reply.get('errorCode')) is int and reply == {
                        'returnValue': False, 'errorCode': 13,
                        'errorText': "Activity creator doesn't have rights to call its callback"})
                    error.activity_create = 'access-denied' if denied else 'negative-reply'
                raise error
            return reply
        error = TimeoutError('Activity '+method)
        if method == 'create' and sender == 'com.palm.lunasend' and not data:
            error.activity_create = 'no-reply'
        raise error
    finally:
        if p.poll() is None:p.terminate()
        try:p.communicate(timeout=1)
        except subprocess.TimeoutExpired:p.kill();p.communicate()

def manage(method,secure,write,*,sender=SENDER):
    if os.geteuid()!=0:raise PermissionError('Root required')
    if method not in ('register','unregister'):raise ValueError('Invalid operation')
    spec=json.loads(secure(STATE/'service/activity.json'))
    if spec.get('name')!=NAME+'.recovery' or spec.get('callback',{}).get('method')!='luna://'+NAME+'/boot':raise ValueError('Unexpected recovery activity')
    def matches_definition(item, key):
        expected = spec[key]
        if sender == 'com.palm.lunasend' and expected['method'].startswith('luna://'):
            # This private bus canonicalizes both URIs on readback. Only
            # normalize the scheme of the two exact local definitions.
            return item.get(key) in (expected,dict(expected,method='palm://'+expected['method'][7:]))
        return item.get(key) == expected
    def listing():
        values=call('list',dict(details=True,subscribers=True,current=False,internal=False),sender=sender).get('activities')
        if not isinstance(values,list):raise ValueError('Invalid activity list')
        matches=[x for x in values if x.get('name')==spec['name']]
        if len(matches)>1:raise ValueError('Duplicate recovery activity')
        for item in matches:
            if (item.get('creator')!={'serviceId':sender}
                    or not all(matches_definition(item,k) for k in ('callback','trigger'))
                    or any(item.get('type',{}).get(k)!=v for k,v in spec['type'].items())):
                raise ValueError('Foreign recovery activity')
        return matches
    matches=listing()
    # Intent is durable before submission; unknown responses are inspected by name.
    receipt=STATE/'activity-registration.json'
    expected={'creator':sender,'activity':spec}
    if sender!=SENDER and matches and not receipt.exists():raise ValueError('Missing recovery activity owner')
    if receipt.exists() and json.loads(secure(receipt))!=expected:raise ValueError('Activity receipt drift')
    if not receipt.exists():write(receipt,json.dumps(expected).encode())
    created = None
    if method=='register' and not matches:
        created=call('create',{'activity':spec,'start':True,'replace':False},sender=sender)
    if method=='unregister' and matches:call('cancel',{'activityId':matches[0]['activityId']},sender=sender)
    try:
        found=listing()
        if bool(found)!=(method=='register'):raise ValueError('Activity readback mismatch')
    except Exception as error:
        # Only this call's reply, never a prior intent file or a matching inventory row.
        if (sender == 'com.palm.lunasend' and isinstance(created, dict) and created.get('returnValue') is True
                and type(created.get('activityId')) is int and created['activityId'] > 0
                and 'errorCode' not in created and 'errorText' not in created):
            error.activity_create = 'accepted'
        raise
    return {'returnValue':True,'root':True,'registered':bool(found),'activityName':spec['name']}
