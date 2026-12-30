"""Fixed operation CLI. JSON input cannot select paths, URLs or commands."""
from contextlib import contextmanager, ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
from .core import Manager, SETS, FINISHED, version, RECOVERY_FIELDS, tile_product, check_tile_transaction, profile_read_request
from .device import Device, STATE
from .support.store import Store, prune_peer_caches, prune_update_caches
LEGACY_NODE_BETA = False

FIELDS={'check':{'edition'},'status':set(),'install':{'edition','release','profile'},'restoreProfile':{'edition'},'healthy':{'edition','transaction','version'},'rollback':set(),'reconcile':set()}


def validate_request(method,payload):
    if LEGACY_NODE_BETA and method in ('check','install'):
        raise ValueError('Root automatic updates are unavailable. Keep the saved connection for recovery.')
    if (method not in FIELDS or not isinstance(payload, dict) or
            (set(payload) not in (FIELDS[method], RECOVERY_FIELDS.get(method)) and
             not (method == 'restoreProfile' and profile_read_request(payload)))):
        raise ValueError('Invalid system updater request')
    if 'edition' in payload and payload['edition'] not in SETS:raise ValueError('Invalid edition')
    if 'version' in payload:version(payload['version'])
    if 'release' in payload:
        if not isinstance(payload['release'],str) or not payload['release'].startswith('v'):raise ValueError('Invalid release')
        version(payload['release'][1:])
    if 'transaction' in payload and (not isinstance(payload['transaction'],str) or not re.fullmatch('[a-f0-9]{32}',payload['transaction'])):raise ValueError('Invalid transaction')
    return payload


def spawn_worker():
    subprocess.Popen([sys.executable,str(STATE/'code/run-system-updater.py'),'worker'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,close_fds=True)


def handle(method,payload,store,device,wake=spawn_worker):
    p=validate_request(method,payload);manager=Manager(store,device)
    if method in RECOVERY_FIELDS and 'edition' in p:
        # Mutating handlers run inside the shared device_operation lock.
        check_tile_transaction(tile_product(store, p['edition']), p)
    device.integrity()
    if method=='status':return manager.status()
    if method=='restoreProfile':return manager.restore_profile(p['edition'], p.get('applied'), startup=p.get('startup') is True)
    device.require_components()
    if method=='check':return device.check(p['edition'])
    if method=='install':result=manager.install(p['edition'],p['release'],p['profile'])
    elif method=='healthy':result=manager.healthy(p['edition'],p['transaction'],p['version'])
    elif method=='rollback':result=manager.rollback()
    else:result=manager.status()
    wake();return result


def worker(store,device):
    # Lifetime lock is independent of the short journal lock, allowing health
    # receipts and status while the detached installer is waiting on the bus.
    fd=os.open(Path(store.root)/'daemon.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=0 or st.st_nlink!=1 or st.st_mode & 0o022:raise ValueError('Unsafe worker lock')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        device.integrity();manager=Manager(store,device)
        from installation import device_operation, retry_staging_at_startup
        retry_staging_at_startup()
        while True:
            if store.read('transaction') is None:return
            with device_operation('system-update', recovery=True):
                from package_identity import TransitionUnknown
                try:present=device.components_present()
                except TransitionUnknown:present=True  # Every owner was checked; only the original touched leg remains uncertain.
                if not present:
                    manager.component_removed();return
                tx=manager.run()
                if tx is None or tx['phase']=='recovery-required':return
                if tx['phase'] in FINISHED:
                    if tx.get('homeResumePhase')!=tx['phase']:
                        with store.lock():
                            current=store.read('transaction')
                            if current and (current['id'],current['phase'])==(tx['id'],tx['phase']):
                                try:
                                    current['homeResume']=device.finish(current);current['homeResumePhase']=current['phase']
                                except Exception as error:
                                    current['homeResume']={'status':'failed','error':str(error)[:512]};current['error']=str(error)[:1024]
                                store.write('transaction',current)
                    if device.product_schema() == 2:
                        prune_update_caches([store])
                    else:
                        prune_peer_caches(store, device.root_updater)
                    return
            time.sleep(1 if tx['phase'] in ('verifying','verifying-rollback') else .05)
    finally:os.close(fd)


@contextmanager
def healthy_operation(payload,store,device):
    """Wait only for context acquisition; never replay a handler or context exit."""
    from installation import Ownership, Busy, device_operation, pending_journals
    ownership=Ownership();lease=ownership.status();manager=Manager(store,device)
    if not lease or lease['terminal'] or (lease['owner'],lease['journal'])!=('system-update','transaction.json'):
        raise ValueError('Matching active System update ownership required')
    stop=time.monotonic()+10;health=None
    def eligible():
        nonlocal health
        current=ownership.status();tx=manager._load()
        if not current or current['id']!=lease['id'] or current['terminal'] or (current['owner'],current['journal'])!=('system-update','transaction.json'):
            raise ValueError('System update ownership changed')
        if not tx or tx['phase'] not in ('verifying','verifying-rollback') or (tx['id'],tx['edition'])!=(payload['transaction'],payload['edition']):
            raise ValueError('Stale health transaction')
        if manager._launcher_version(tx,tx['phase']=='verifying-rollback')!=payload['version']:
            raise ValueError('Stale health version')
        observed=(tx['id'],tx['edition'],tx['phase'],payload['version'],tx['launched'],tx['deadline'])
        if health is None:health=observed
        elif health!=observed:raise ValueError('Health window changed during ownership wait')
        now=manager._now()
        if not tx['launched']<=now<tx['deadline']:raise ValueError('Stale health deadline')
        pending_journals('system-update')  # Foreign journals never grant a wait.
        return tx['deadline']-now
    while True:
        remaining=eligible()
        if time.monotonic()>=stop:raise Busy()
        stack=ExitStack()
        try:stack.enter_context(device_operation('system-update',recovery=True))
        except Busy:
            stack.close();remaining=eligible()
            delay=min(.05,remaining,max(0,stop-time.monotonic()))
            if delay<=0:raise
            time.sleep(delay)
            continue
        with stack:
            eligible()
            if time.monotonic()>=stop:raise Busy()
            yield
        return


def engine_request(method, payload, store, device):
    if method=='engine-state':
        if set(payload)!={'edition'} or payload['edition'] not in ('root','no-root'):raise ValueError('Invalid state request')
        device.integrity(enforce=False);device.require_components()
        baseline=device._baseline(payload['edition'])
        if not device.verify_baseline(baseline):raise ValueError('Installed baseline changed')
        return {'edition':payload['edition'],'release':baseline['release'],'resolution':device.graphics_resolution(),
                'components':[{'name':c['name'],'version':c['version']} for c in baseline['components']]}
    if method=='engine-profile':
        if set(payload)!={'edition','profile'}:raise ValueError('Invalid profile request')
        from .core import validate_profile
        return validate_profile(payload['profile'],payload['edition'],captured=True)
    from installation import Ownership
    from .bootstrap import Bootstrap
    runtime = Bootstrap()
    tx = runtime.active_transition()
    owner = Ownership().status()
    if tx and 'qaStage' in tx:
        from .bootstrap import LocalQA
        LocalQA.bound(tx, store.uid)
        if payload != {'operation': tx['id'], 'qaStage': tx['qaStage']} or not owner or owner['id'] != tx['lease']:
            raise ValueError('Original local QA request required')
    elif set(payload) != {'operation'}:
        raise ValueError('Invalid engine request')
    if (not tx or tx['id'] != payload['operation']
            or not owner or owner['owner'] != 'system-engine' or owner['terminal']):
        raise ValueError('Original engine transition required')
    if tx['edition']=='root' and not tx.get('engineOnly'):
        device.observe_root_home(tx['id'])
    device.integrity()
    device.require_components()
    prior = device._baseline(tx['edition'])
    if not device.verify_baseline(prior): raise ValueError('Engine cannot verify the retained baseline')
    if method == 'engine-health':
        # Resolve the signed target with this engine before committing activation.
        if tx.get('engineOnly'):
            manifest=device.fetch('verify',{'proof':{'bootstrap':tx['proof'],'variant':tx['variant']}})
            if manifest['release']!=tx['release']:raise ValueError('Engine target changed')
            return {'operation':tx['id'],'ready':True}
        offer = device.offer(tx['edition'])
        if not offer['canInstall'] or offer['release'] != tx['release']:
            raise ValueError('Engine cannot install the selected release')
        return {'operation':tx['id'], 'ready':True}
    if tx['phase'] != 'handoff': raise ValueError('Engine is not ready for product reservation')
    current = store.read('transaction')
    if current and current.get('id') == tx['id']:
        return Manager(store,device).status()
    if current != tx['previousTransaction']: raise ValueError('Retained product transaction changed')
    profile = runtime.store.read(tx['profile'])
    import hashlib
    from .support.store import encode
    if hashlib.sha256(encode(profile)).hexdigest() != tx['profileDigest']:
        raise ValueError('Transition profile changed')
    return Manager(store,device).install(tx['edition'], tx['release'], profile, operation=tx['id'],
                                         local_qa='qaStage' in tx)


def main():
    if os.geteuid()!=0:raise PermissionError('Root System Updater service required')
    if len(sys.argv)!=2:raise ValueError('Expected one supervisor operation')
    store=Store(STATE);device=Device(store);method=sys.argv[1]
    if method=='worker':return worker(store,device)
    limit = (10 if method in ('install', 'engine-profile') else 4) * 1024 * 1024
    raw=sys.stdin.buffer.read(limit+1)
    if len(raw)>limit:raise ValueError('Request too large')
    payload=json.loads(raw or b'{}')
    if method in ('engine-health','engine-reserve','engine-state','engine-profile'):
        return engine_request(method,payload,store,device)
    validate_request(method,payload)
    if method in ('status','check','restoreProfile'):
        return handle(method,payload,store,device)
    if method != 'install' and store.read('transaction') is None:
        if method in ('rollback','reconcile'):
            if 'transaction' in payload:raise ValueError('Recovery transaction changed')
            return None
        raise ValueError('Stale health signal')
    from installation import device_operation
    operation=healthy_operation(payload,store,device) if method=='healthy' else device_operation('system-update',recovery=True)
    with operation:
        result=handle(method,payload,store,device,wake=lambda:None)
    spawn_worker()
    return result


def entry():
    from .support.store import encode
    try:sys.stdout.buffer.write(encode({'returnValue':True,'result':main()}) + b'\n')
    except Exception as error:
        print(json.dumps({'returnValue':False,'errorText':str(error)[:512]}),flush=True);sys.exit(1)
