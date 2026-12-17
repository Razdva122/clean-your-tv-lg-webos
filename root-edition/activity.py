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
            if reply.get('returnValue') is not True:raise ValueError('Activity '+method+': '+str(reply))
            return reply
        raise TimeoutError('Activity '+method)
    finally:
        if p.poll() is None:p.terminate()
        try:p.communicate(timeout=1)
        except subprocess.TimeoutExpired:p.kill();p.communicate()

def _listing(spec, sender):
    def matches_definition(item, key):
        expected = spec[key]
        if sender == 'com.palm.lunasend' and expected['method'].startswith('luna://'):
            # This private bus canonicalizes both URIs on readback. Only
            # normalize the scheme of the two exact local definitions.
            return item.get(key) in (expected,dict(expected,method='palm://'+expected['method'][7:]))
        return item.get(key) == expected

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


def _activity_id(row):
    value = row.get('activityId')
    if type(value) is not int or value <= 0:
        raise ValueError('Invalid recovery activity ID')
    return value


def verify_palm_registration(secure, proof):
    # Local to this finalize call. An ID is not a durable boot or retry token.
    expected, identifier = proof
    if (json.loads(secure(STATE/'activity-registration.json')) != expected
            or json.loads(secure(STATE/'service/activity.json')) != expected['activity']):
        raise ValueError('Recovery registration changed')
    found = _listing(expected['activity'], expected['creator'])
    if not found or _activity_id(found[0]) != identifier:
        raise ValueError('Recovery activity changed before publication')


def manage(method,secure,write,*,sender=SENDER):
    if os.geteuid()!=0:raise PermissionError('Root required')
    if method not in ('register','unregister'):raise ValueError('Invalid operation')
    spec=json.loads(secure(STATE/'service/activity.json'))
    if spec.get('name')!=NAME+'.recovery' or spec.get('callback',{}).get('method')!='luna://'+NAME+'/boot':raise ValueError('Unexpected recovery activity')
    matches=_listing(spec, sender)
    # Intent is durable before submission; unknown responses are inspected by name.
    receipt=STATE/'activity-registration.json'
    expected={'creator':sender,'activity':spec}
    if sender!=SENDER and matches and not receipt.exists():raise ValueError('Missing recovery activity owner')
    if receipt.exists() and json.loads(secure(receipt))!=expected:raise ValueError('Activity receipt drift')
    if not receipt.exists():write(receipt,json.dumps(expected).encode())
    if method=='register':
        source = matches[0] if matches else call('create',{'activity':spec,'start':True,'replace':False},sender=sender)
        if sender == 'com.palm.lunasend':
            identifier = _activity_id(source)
    if method=='unregister' and matches:call('cancel',{'activityId':matches[0]['activityId']},sender=sender)
    found=_listing(spec, sender)
    if bool(found)!=(method=='register'):raise ValueError('Activity readback mismatch')
    result = {'returnValue':True,'root':True,'registered':bool(found),'activityName':spec['name']}

    if method == 'register' and sender == 'com.palm.lunasend':
        if _activity_id(found[0]) != identifier:
            raise ValueError('Recovery activity changed during registration')
        result['palm_registration'] = (expected, identifier)
    return result
