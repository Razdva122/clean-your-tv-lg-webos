"""Intent-bound trial, explicit promotion and guarded boot recovery."""
import os
from contextlib import contextmanager, ExitStack
import re
import fcntl
import stat
import json
import tempfile
import time
from pathlib import Path
import uuid
import device_adapter as d
from persistent_store import Store
from persistent_recovery import Coordinator
from persistent_lifecycle import identifier


def _read_session(path):
    try: value = d.safe_json(path)
    except FileNotFoundError: return None
    if (not isinstance(value,dict) or set(value) != {'version','kernel','token'}
            or type(value['version']) is not int or value['version'] != 1
            or not isinstance(value['kernel'],str) or not identifier(value['kernel'])
            or not isinstance(value['token'],str) or len(value['token']) != 32
            or any(c not in '0123456789abcdef' for c in value['token'])):
        raise ValueError('Invalid startup session')
    return value


def boot_identity(proc=None, session=None):
    # Firmware snapshots can reuse boot_id; btime moves with clock correction.
    # The tested cold-start path clears this private volatile directory.
    from boot_gate import ROOT
    proc = d.PROC if proc is None else Path(proc)
    boot = (proc/'sys/kernel/random/boot_id').read_text().strip()
    if not identifier(boot) or len(boot) > 64: raise ValueError('Invalid kernel boot identity')
    root = ROOT if session is None else Path(session)
    try: root.mkdir(mode=0o700)
    except FileExistsError: pass
    d.trusted_dir(root)
    record = root/'session.json'
    fd = os.open(root/'session.lock', os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != d.EXPECTED_UID
                or info.st_nlink != 1 or info.st_mode & 0o022):
            raise ValueError('Unsafe session lock')
        # The record is immutable for this kernel boot. Health readers only
        # need the writer lock when a new session must be created.
        value = _read_session(record)
        if value is not None and value['kernel'] == boot:
            return boot+':session-'+value['token']
        for attempt in range(50):
            try:
                fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if attempt == 49: raise
                time.sleep(.01)
        value = _read_session(record)
        if value is None or value['kernel'] != boot:
            value = dict(version=1,kernel=boot,token=uuid.uuid4().hex)
            temp_fd, name = tempfile.mkstemp(dir=root,prefix='.session-')
            try:
                with os.fdopen(temp_fd,'w') as out: json.dump(value,out)
                os.replace(name,record)
            finally:
                if os.path.lexists(name): os.unlink(name)
        return boot+':session-'+value['token']
    finally: os.close(fd)


def coordinator():
    if not os.path.lexists(d.STATE/'persistent-intent.json'): return None
    return Coordinator(Store(d.STATE))


def start():
    from provision import verify
    from helper_bridge import require_idle
    verify(); require_idle()
    c = Coordinator(Store(d.STATE)); intent = c.store.read()
    if intent['phase'] != 'disabled':
        raise ValueError('Restore previous intent before starting another trial')
    return c.start_trial(intent, boot_identity(), str(uuid.uuid4()))


def enable(*, setup_operation=None, admission=None):
    from provision import verify
    from helper_bridge import require_idle
    verify(); require_idle()
    c = Coordinator(Store(d.STATE))
    expected = c.store.read()
    if setup_operation is None:
        result = c.enable(expected, boot_identity(), str(uuid.uuid4()))
    else:
        from persistent_lifecycle import initial
        if expected != initial():
            raise ValueError('Fresh Home intent required for install activation')
        result = c.enable(expected, boot_identity(), setup_operation, admission=admission)
    startup_after_ready(result)
    return result


def later_legacy_trial(c):
    if not os.path.lexists(c.binding) or not os.path.lexists(d.STATE/'profile-trial.json'):
        return False
    from profile_recovery import validate
    binding = c.read_binding()
    journal = d.safe_json(d.STATE/'profile-trial.json'); validate(journal)
    return binding['restored'] and journal.get('transaction') != binding['transaction']


def _legacy_native_recovery(c=None):
    # Without an owned receipt, retain the legacy caller's recovery fallback.
    if not os.path.lexists(d.STATE/'native-input.json'): return None
    c = Coordinator(Store(d.STATE)) if c is None else c
    expected = c.store.read()
    with c.locked(expected):
        if expected['phase'] != 'disabled': expected,_ = c.event(expected,'exit')
        result = d.main('recover')
        if result not in ('restored','absent'): raise ValueError('Routing restoration incomplete')
        if expected['phase'] == 'recovering': c.event(expected,'restored')
        d.native_input_disable()  # A bad EIM receipt may block completion, never route restoration.
        return result


def restore(*, cancel_rearm=True):
    c = coordinator()
    if c is None or later_legacy_trial(c): return _legacy_native_recovery(c)
    # A late standby decision may briefly own the operation lock after the
    # stock profile is restored. Retry contention before applying explicit Off.
    deadline = time.monotonic() + 1
    while True:
        try:
            result = c.exit(cleanup_disabled=False, cancel_rearm=cancel_rearm)
            break
        except BlockingIOError:
            # A confirmed boot restart holds the route lock through guarded
            # publication. Revoke that attempt using the intent store's own
            # compare-and-swap lock; the route restore still takes the normal
            # operation lock below. A concurrent publication rechecks intent.
            pending=c.store.read()
            if cancel_rearm and pending['phase']=='starting' and pending['enabled']:
                try:
                    c.event(pending,'exit')
                    deadline=time.monotonic()+60
                except (BlockingIOError,ValueError):
                    if c.store.read()==pending and time.monotonic()>=deadline:raise
            if time.monotonic() >= deadline: raise
            time.sleep(.01)
    if result.get('restored_transaction'): return 'restored'
    return _legacy_native_recovery(c)


def boot():
    if not os.path.lexists(d.STATE/'persistent-intent.json'):
        if os.path.lexists(d.STATE/'profile-trial.json'):
            from profile_recovery import validate
            journal = d.safe_json(d.STATE/'profile-trial.json');validate(journal)
            if d.active_guardian(journal): return None
        return _legacy_native_recovery()
    d.trusted_dir(d.STATE)
    fd=os.open(d.STATE/'boot-dispatch.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        info=os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != d.EXPECTED_UID
                or info.st_nlink != 1 or info.st_mode & 0o022):
            raise ValueError('Unsafe boot dispatch lock')
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return 'boot-in-progress'
        try:return _boot()
        except Exception as exc:
            from boot_gate import audit
            audit('boot-error',error=type(exc).__name__+': '+str(exc))
            raise
    finally:os.close(fd)


def _boot():
    c = coordinator()
    if c is None: return _legacy_native_recovery()
    if later_legacy_trial(c): return None
    intent = c.store.read()
    from boot_gate import load as continuation_record
    if continuation_record() is not None:
        # An interrupted handoff is recovery-only, never proof of fresh health.
        c.exit(intent, reason='fault')
        return 'restored'
    try: identity = boot_identity()
    except (OSError,ValueError):
        c.exit(intent,reason='fault')
        raise
    failsafe = d.FAILSAFE.exists() or not d.home_present()
    if not failsafe and identity == intent['boot']:
        if intent['phase'] == 'stopping':
            c.shutdown(intent)
            return 'shutdown-pending'
        try: journal = d.safe_json(d.STATE/'profile-trial.json')
        except FileNotFoundError: journal = None
        if journal is not None and d.active_guardian(journal,allow_wait=True): return 'guarded-intent-trial'
        if intent['phase'] == 'disabled':
            _legacy_native_recovery(c)
            return 'restored'
        # Expired trial or interrupted startup in this same boot: disable intent,
        # never infer health from an application merely existing in /proc.
        from boot_gate import audit, observation
        try:
            audit('same-session-fault',phase=intent['phase'],generation=intent['generation'],
                  observation=observation())
        except Exception: pass  # Diagnostic storage must never block fault recovery.
        c.exit(intent, reason='fault')
        return 'restored'
    from boot_gate import eligible, start as continue_boot
    if eligible(c, intent, identity):
        result = continue_boot(c, intent, identity)
        startup_after_ready(result)
        return result
    # Restore first. Normal startup also sets FAILSAFE temporarily; only the
    # current-boot init.d marker plus a cleared flag permits reactivation.
    from boot_gate import audit, observation
    audit('recover-before-gate',prior=intent,boot=identity,observation=observation())
    result = c.boot(intent, identity, str(uuid.uuid4()), False if identity != intent['boot'] else failsafe)
    if result['effect'] == 'start_guarded':
        from boot_gate import wait
        ready = wait()
        audit('gate-complete',prior=intent,boot=identity,ready=ready,observation=observation())
        if not ready:
            c.exit(result['intent'], reason='fault')
            return 'restored'
        result=c.restart(result['intent'])
        startup_after_ready(result)
        return result
    return 'restored'


def confirm(transaction=None):
    c = coordinator()
    if c is None: raise ValueError('No intent-bound trial to confirm')
    if transaction != c.read_binding()['transaction']: raise ValueError('Stale confirmation transaction')
    return c.confirm(c.store.read())


# Native startup policy stays in the pinned runtime inventory for old supervisors.
startup_DEFAULTS = {'tv':True, 'youtube':False}
startup_ROOT_INPUT = {'type':'MVPD_IP', 'appId':d.CANDIDATE}
startup_CHANNEL = 'mgg4.5.channelplus'
_HDMI_APP_ID = re.compile(r'com\.webos\.app\.hdmi[1-4]')
startup_YOUTUBE = 'youtube.leanback.v4'


def startup_validate(sources):
    if (not isinstance(sources,dict) or set(sources)!=set(startup_DEFAULTS)
            or any(type(value) is not bool for value in sources.values())):
        raise ValueError('Invalid startup sources')
    return dict(sources)


def startup_load(read=None):
    try: value=read() if read is not None else d.safe_json(d.STATE/'startup-policy.json')
    except FileNotFoundError:return dict(startup_DEFAULTS)
    if (not isinstance(value,dict) or set(value)!={'version','sources'}
            or type(value['version']) is not int or value['version'] not in (1,2)):
        raise ValueError('Invalid startup policy')
    if value['version']==1:
        legacy=value['sources']
        if (not isinstance(legacy,dict) or set(legacy)!={'tv','youtube','hdmi'}
                or any(type(setting) is not bool for setting in legacy.values())):
            raise ValueError('Invalid startup policy')
        # Old HDMI preferences cannot authorize selection; status stays read-only.
        return {key:legacy[key] for key in startup_DEFAULTS}
    return startup_validate(value['sources'])


def startup_status():
    sources=startup_load();c=coordinator();intent=c.store.read() if c is not None else None
    return dict(sources=sources,active=bool(intent and intent['enabled'] and intent['phase']=='active'))


def startup_configure(sources):
    sources=startup_validate(sources);startup_load()  # Do not overwrite unreadable prior evidence.
    c=coordinator()
    if c is None:raise ValueError('Change Home is off')
    intent=c.store.read()
    with c.locked(intent):
        if not intent['enabled'] or intent['phase']!='active':raise ValueError('Change Home is off')
        d.trusted_dir(d.STATE)
        fd,name=tempfile.mkstemp(dir=d.STATE,prefix='.startup-policy-')
        try:
            with os.fdopen(fd,'w') as out:
                json.dump(dict(version=2,sources=sources),out);out.flush();os.fsync(out.fileno())
            os.replace(name,d.STATE/'startup-policy.json');d.sync(d.STATE)
        finally:
            if os.path.lexists(name):os.unlink(name)
    # An explicit setting change may withdraw a previous selection immediately.
    binding=c.read_binding()
    startup_reconcile(binding['transaction'],intent['boot'],event='policy')
    return startup_status()


def startup_call(uri,payload,deadline):
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('Native startup deadline')
    return d.sam_transport().call('luna://'+uri,payload,timeout=min(.5,remaining/2))


# The same root-private decision is read by the C1 filter. Its identity stamp
# is generated only after comparing Overlay with the current CARD recipe.
# No user-supplied path, app id or launch parameter is ever forwarded.
SPLIT_FILE = 'split-route.json'
SPLIT_OVERLAY = 'click.cytv.root.overlay'
SPLIT_TIMEOUT = dict(timeout=.35, cleanup_timeout=.05)


def split_stamp():
    result = []
    for app, leaf in ((d.CANDIDATE,'appinfo.json'), (SPLIT_OVERLAY,'appinfo.json'),
                      (SPLIT_OVERLAY,'index.html'), (SPLIT_OVERLAY,'split-overlay.js')):
        path = d.APPLICATIONS/app/leaf
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != d.EXPECTED_UID
                or info.st_nlink != 1 or info.st_mode & 0o7000):
            raise ValueError('Unsafe Home metadata')
        result.extend((info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns))
    return ':'.join(str(n) for n in result)


def split_record():
    try:
        record = d.safe_json(d.STATE/SPLIT_FILE)
    except FileNotFoundError:
        return None
    if (not isinstance(record,dict) or set(record) != {'ribbon','stamp'}
            or type(record['ribbon']) is not bool or not isinstance(record['stamp'],str)
            or not re.fullmatch(r'(?:[0-9]{1,20}:){15}[0-9]{1,20}' if record['ribbon'] else '',record['stamp'])):
        raise ValueError('Invalid native Home selection')
    return record


def split_decision(ribbon):
    from package_identity import identity
    home = identity(d.CANDIDATE, installed=d.APPLICATIONS.parents[2], uid=d.EXPECTED_UID)
    if (d.CANDIDATE != 'click.cytv.root.home' or home.get('cytvNativeOverlay') is not True
            or home.get('defaultWindowType') != 'card' or home.get('appCategory') != ['home']):
        raise ValueError('Native split Home required')
    if ribbon:
        try:
            stamp = split_stamp()
            overlay = d._verified_panel(routing=True)
            info = d.sam_transport().call('luna://com.webos.applicationManager/getAppInfo',
                    {'id':SPLIT_OVERLAY}, timeout=1, cleanup_timeout=.1).get('appInfo')
            if (overlay and isinstance(info,dict) and info.get('id') == SPLIT_OVERLAY
                    and info.get('defaultWindowType') == 'overlay'
                    and info.get('version') == home['version'] == overlay['version']
                    and info.get('resolution') == home['resolution'] == overlay['resolution']
                    and split_stamp() == stamp):
                return dict(ribbon=True,stamp=stamp)
        except (OSError,ValueError,TypeError,KeyError,RuntimeError,AttributeError):
            pass  # Registration or package loss selects CARD, never another app.
    return dict(ribbon=False,stamp='')


def split_current(record):
    if not record or not record['ribbon']:
        return False
    try:
        return split_stamp() == record['stamp']
    except (OSError,ValueError):
        return False


def split_switch(c, intent, record, transaction=None):
    """Called under the lifecycle lock. Never promotes, resumes or creates intent."""
    import boot_gate
    if not intent['enabled'] or intent['phase'] != 'active':
        return False
    tx = c.read_binding()['transaction']
    if transaction is not None and transaction != tx:
        raise ValueError('Superseded Home transaction')
    fd = os.open(d.STATE/'profile-trial.lock', os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB)
        journal = c.route(tx)
        if journal['state'] != 'pending' or boot_gate.load() is not None:
            raise ValueError('Home transaction not ready')
        startup_require(c,intent,tx,intent['boot'])
        current = d.read(**SPLIT_TIMEOUT)
        boot_gate.owned(journal,current=current)
        target = SPLIT_OVERLAY if split_current(record) else d.CANDIDATE
        if current['sam_home'] == target:
            return True
        if target == SPLIT_OVERLAY and 'split_route' not in journal:
            # Persist the inverse BEFORE issuing any new SAM write. Keep it
            # through a lost reply so emergency recovery can restore either.
            d.save(dict(journal,split_route=SPLIT_OVERLAY))
        startup_require(c,intent,tx,intent['boot'])
        d.sam_transport().switch_split(current['sam_home'],target,**SPLIT_TIMEOUT)
        return True
    finally:
        os.close(fd)


def publish_split(ribbon, *, keyfilter=False):
    """The privileged service accepts only a boolean from the verified CARD."""
    if type(ribbon) is not bool or os.path.lexists(d.FAILSAFE):
        raise ValueError('Invalid Home selection')
    d.trusted_dir(d.STATE)
    previous = split_record()
    selected = split_decision(ribbon)
    c = Coordinator(Store(d.STATE))
    with c.locked(None):
        if previous != split_record() or os.path.lexists(d.FAILSAFE):
            raise ValueError('Home selection changed')
        if selected != previous:
            fd, name = tempfile.mkstemp(dir=d.STATE, prefix='.split-route-')
            try:
                with os.fdopen(fd,'w') as stream:
                    json.dump(selected,stream,separators=(',',':'))
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(name,d.STATE/SPLIT_FILE)
                d.sync(d.STATE)
            finally:
                if os.path.lexists(name): os.unlink(name)
        if not keyfilter:
            split_switch(c,c.store.read(),selected)
    return dict(ribbon=selected['ribbon'])


def reconcile_split(transaction):
    if d.CANDIDATE != 'click.cytv.root.home' or not os.path.lexists(d.STATE/SPLIT_FILE):
        return
    c = coordinator()
    if c is None:
        return
    with c.locked(None):
        return split_switch(c,c.store.read(),split_record(),transaction)


def startup_source(app,deadline):
    if not isinstance(app,str) or not app:return None
    if app in (d.CANDIDATE,'com.webos.app.home'):return 'home'
    if app=='com.webos.app.livetv':return 'tv'
    if app==startup_YOUTUBE:return 'youtube'
    if _HDMI_APP_ID.fullmatch(app):return 'hdmi'
    if app=='com.webos.app.cpcover':return None
    info=startup_call('com.webos.applicationManager/getAppInfo',{'id':app},deadline).get('appInfo')
    if not isinstance(info,dict) or info.get('id')!=app:return None
    if app==startup_CHANNEL:
        store='/media/cryptofs/apps/usr/palm/applications/'+app
        expected=dict(type='web',vendor='LifeStream ltd.',folderPath=store,activeFolderPath=store)
        if (all(info.get(k)==v for k,v in expected.items())
                and info.get('CPApp') is True and info.get('internalInstallationOnly') is True):return 'tv'
    return 'protected' if info.get('visible') is True else None


def startup_presentation(deadline,event):
    """Fresh compositor guard; unknown context must never imply an input request."""
    value=startup_call('com.webos.surfacemanager/getForegroundAppInfo',{},deadline)
    surfaces=value.get('foregroundAppInfo')
    if value.get('returnValue') is not True or not isinstance(surfaces,list) or len(surfaces)>128:
        return 'unknown-presentation'
    if any(not isinstance(s,dict) or not isinstance(s.get('appId'),str) or not s['appId']
           or not isinstance(s.get('windowType'),str) for s in surfaces):return 'unknown-presentation'
    primary=[s for s in surfaces if s.get('displayId',0)==0]
    own = (d.CANDIDATE, SPLIT_OVERLAY) if d.CANDIDATE == 'click.cytv.root.home' else (d.CANDIDATE,)
    overlay=any(s['appId'] in own and s['windowType'] in
                ('_WEBOS_WINDOW_TYPE_OVERLAY', '_WEBOS_WINDOW_TYPE_POPUP') for s in primary)
    content=any(s['appId']!=d.CANDIDATE and s['windowType']=='_WEBOS_WINDOW_TYPE_CARD' for s in primary)
    if overlay and (content or event!='activation'):return 'overlay-visible'
    return None


def startup_matching_input(app,pair):
    if app==startup_CHANNEL:return pair=={'type':'MVPD_IP','appId':startup_CHANNEL}
    if app=='com.webos.app.livetv':return pair=={'type':'DTV','appId':app}
    if _HDMI_APP_ID.fullmatch(app):
        return pair=={'type':'HDMI_'+app[-1],'appId':app}
    return pair.get('appId')==app


def startup_require(c,intent,transaction,boot):
    from persistent_health import require_fresh,require_guardian
    if (not intent['enabled'] or intent['phase']!='active' or intent['boot']!=boot
            or boot_identity()!=boot or c.store.read()!=intent or d.FAILSAFE.exists()):
        raise ValueError('Inactive startup context')
    binding=c.read_binding()
    if (binding['transaction']!=transaction or binding['restored']
            or binding['generation']!=intent['generation'] or binding['token']!=intent['token']):
        raise ValueError('Stale startup binding')
    require_fresh(transaction);require_guardian(transaction)
    if not d.active_guardian(c.route(transaction)):raise ValueError('Inactive guardian')


def startup_active(receipt):
    result=dict(receipt,phase='active');result.pop('pending',None);return result


def startup_observer_mark(transaction,boot,ready):
    """Volatile eligibility belongs to the current guardian process, not intent."""
    from persistent_health import ROOT,path
    target=path(transaction).with_suffix('.startup')
    ticks=d.process_start(os.getpid())
    value=dict(transaction=transaction,boot=boot,pid=os.getpid(),start_ticks=ticks)
    if not ready:
        try:
            if d.safe_json(target)==value:target.unlink()
        except FileNotFoundError:pass
        return
    if boot_identity()!=boot:raise ValueError('Stale startup observer')
    try:ROOT.mkdir(mode=0o700)
    except FileExistsError:pass
    d.trusted_dir(ROOT)
    fd,name=tempfile.mkstemp(dir=ROOT,prefix='.startup-')
    try:
        with os.fdopen(fd,'w') as out:json.dump(value,out)
        os.replace(name,target)
    finally:
        if os.path.lexists(name):os.unlink(name)


def startup_observing(transaction,boot):
    from persistent_health import ROOT,path
    try:
        d.trusted_dir(ROOT)
        value=d.safe_json(path(transaction).with_suffix('.startup'))
        guardian=d.safe_json(d.STATE/'profile-guardian-ready.json')
        pid=guardian['pid'];ticks=guardian['start_ticks']
        return (type(pid) is int and pid>0 and isinstance(ticks,str) and ticks.isdigit()
                and guardian['transaction']==transaction
                and value==dict(transaction=transaction,boot=boot,pid=pid,start_ticks=ticks)
                and d.process_start(pid)==ticks)
    except (OSError,ValueError,KeyError,TypeError):return False


@contextmanager
def startup_locked(c,wait):
    deadline=time.monotonic()+2
    while True:
        intent=c.store.read();stack=ExitStack()
        try:stack.enter_context(c.locked(intent))
        except BlockingIOError:
            stack.close()
            if not wait or time.monotonic()>=deadline:raise
            time.sleep(.01);continue
        with stack:yield intent
        return


def startup_reconcile(transaction,boot,cancelled=lambda:False,event='foreground',withdraw=False,wait_lock=False):
    """One fresh observation/effect; a subsequent event is never a blind retry."""
    try:
        if cancelled():return 'canceled'
        c=coordinator()
        if c is None:return 'unavailable'
        with startup_locked(c,wait_lock) as intent:
            startup_require(c,intent,transaction,boot)
            saved=d._native_read()
            if saved is None or saved['phase'] not in ('active','selecting'):return 'unavailable'
            deadline=time.monotonic()+1.5
            withdraw=withdraw or not startup_observing(transaction,boot)
            settings={} if withdraw else startup_call('com.webos.settingsservice/getSystemSettings',
                {'category':'general','keys':['homeAutoLaunch']},deadline)
            withdraw=withdraw or settings.get('settings',{}).get('homeAutoLaunch')!='on'
            if not withdraw:
                presentation=startup_presentation(deadline,event)
                if presentation:return presentation
            if not d._native_entry(deadline):return 'unavailable'
            current=d._native_pair(startup_call('com.webos.service.eim/getLastInput',{},deadline))
            reconciled=False
            if saved['phase']=='selecting':
                target=startup_ROOT_INPUT if saved['pending']=='select' else saved['baseline']
                if current!=target:return 'pending'
                saved=startup_active(saved);d._native_save(saved);reconciled=True
            app=None;source=None
            if not withdraw:
                app=startup_call('com.webos.applicationManager/getForegroundAppInfo',{},deadline).get('appId')
                source=startup_source(app,deadline)
                if source is None:return 'reconciled' if reconciled else 'unknown-foreground'
            sources={} if withdraw else startup_load()
            allowed=(not withdraw and settings.get('settings',{}).get('homeAutoLaunch')=='on'
                     and (source=='home' or sources.get(source) is True))
            if allowed:
                if current==startup_ROOT_INPUT:return 'reconciled' if reconciled else 'already-selected'
                if ((source in ('tv','hdmi') or event=='input') and not startup_matching_input(app,current)):
                    return 'inconsistent-input'
                target=startup_ROOT_INPUT;updated=dict(saved,baseline=current,phase='selecting',pending='select')
                outcome='selected'
            else:
                if current!=startup_ROOT_INPUT:return 'reconciled' if reconciled else 'preserved-input'
                target=saved['baseline'];updated=dict(saved,phase='selecting',pending='restore')
                outcome='withdrawn'
            # EIM and foreground are separate RPCs; reject observed changes.
            if d._native_pair(startup_call('com.webos.service.eim/getLastInput',{},deadline))!=current:
                return 'superseded'
            if app is not None and startup_call('com.webos.applicationManager/getForegroundAppInfo',{},deadline).get('appId')!=app:
                return 'superseded'
            startup_require(c,intent,transaction,boot)
            if cancelled() or allowed and not startup_observing(transaction,boot):return 'canceled'
            if not withdraw:
                presentation=startup_presentation(deadline,event)
                if presentation:return presentation
            d._native_save(updated)  # Persist the inverse before any optional effect.
            try:
                startup_require(c,intent,transaction,boot)
                if cancelled() or allowed and not startup_observing(transaction,boot):
                    d._native_save(saved);return 'canceled'  # No RPC was submitted.
            except Exception:
                d._native_save(saved);raise
            d._native_set(target,deadline)
            # Confirm a submitted effect even if a newer event canceled its work.
            d._native_save(startup_active(updated))
            return outcome
    except Exception:
        return 'unavailable'


def startup_after_ready(result):
    """Initial subscription frames may precede confirmation; apply once ready."""
    try:
        intent=result['intent']
        transaction=result.get('transaction') or result['trial']['transaction']
        try: reconcile_split(transaction)
        except (OSError,ValueError,RuntimeError,KeyError): pass
        return startup_reconcile(transaction,intent['boot'],event='activation')
    except Exception:return 'unavailable'


def startup_entry(args):
    if args==['status']:return startup_status()
    if args==['configure']:
        import sys
        raw=sys.stdin.buffer.read(2049)
        if len(raw)>2048:raise ValueError('Oversized startup sources')
        return startup_configure(json.loads(raw))
    raise ValueError('Unknown startup operation')


# Optional application-owned screensaver. Reuses existing guarded ownership.
import math as _screensaver_math
from transport import call as _screensaver_luna

_SCREENSAVER_DEFAULTS = dict(enabled=True, scope='cytv', mode='ambient', assetId='', idleTimeoutMs=60000, clockOverlay=True, quality='auto')
_SCREENSAVER_HOME = 'com.cleanyourtv.root.preview'
_SCREENSAVER_POPUP = 'com.cleanyourtv.screensaver'


def _screensaver_verify():
    from provision import verify
    return verify()


def _screensaver_require_idle():
    from helper_bridge import require_idle
    return require_idle()


def screensaver_validate(value):
    defaults = set(_SCREENSAVER_DEFAULTS)
    if (not isinstance(value, dict)
            or not defaults - {'clockOverlay', 'quality'} <= set(value) <= defaults | {'clock'}
            or value.get('quality', 'auto') not in ('auto', '4k', '1080p', 'image')
            or type(value.get('clockOverlay', True)) is not bool
            or type(value['enabled']) is not bool or value['scope'] not in ('cytv', 'global')
            or value['mode'] not in ('ambient', 'clock', 'photo', 'video')
            or not isinstance(value['assetId'], str)
            or value['assetId'] and not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value['assetId'])
            or type(value['idleTimeoutMs']) is not int or not 30000 <= value['idleTimeoutMs'] <= 1800000):
        raise ValueError('Invalid screensaver settings')
    if 'clock' in value:
        clock = value['clock']
        if (not isinstance(clock, dict) or set(clock) != {'locale', 'hour12'}
                or not isinstance(clock['locale'], str)
                or not re.fullmatch(r'[a-z]{2,3}(?:-[A-Z][a-z]{3}|-[A-Z]{2})?', clock['locale'])
                or type(clock['hour12']) is not bool):
            raise ValueError('Invalid screensaver clock presentation')
    return dict(_SCREENSAVER_DEFAULTS, **value)


def screensaver_settings():
    d.trusted_dir(d.STATE)
    try:
        return screensaver_validate(d.safe_json(d.STATE/'screensaver-settings.json'))
    except FileNotFoundError:
        return dict(_SCREENSAVER_DEFAULTS)


def screensaver_configure(value):
    value = screensaver_validate(value)
    screensaver_settings()  # Reject an unsafe existing leaf before replacing it.
    fd, temporary = tempfile.mkstemp(prefix='.screensaver-', dir=d.STATE)
    try:
        with os.fdopen(fd, 'w') as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump(value, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, d.STATE/'screensaver-settings.json')
        d.sync(d.STATE)
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)
    return value


def screensaver_remaining_health_ms(transaction):
    import persistent_health as health
    fresh = health.require_fresh(transaction)
    health.require_guardian(transaction)
    guard = d.safe_json(health.path(transaction).with_suffix('.guard'))
    remaining = min(fresh['expires'], guard['issued'] + 2) - time.monotonic()
    return min(1500, max(0, _screensaver_math.floor(remaining * 1000)))


def screensaver_foreground_own(response, popup=False, foreign=False):
    items = response.get('foregroundAppInfo') if isinstance(response, dict) and response.get('returnValue') is True else None
    if not isinstance(items, list) or not 1 <= len(items) <= 16:
        return False
    found = False
    found_popup = False
    own_popup = False
    content_cards = 0
    for item in items:
        if (not isinstance(item, dict) or item.get('displayId', 0) != 0
                or item.get('pip') is True or item.get('multiview') is True
                or item.get('viewType', 'normal') != 'normal'):
            return False
        pair = item.get('appId'), item.get('windowType')
        if pair == (_SCREENSAVER_HOME, '_WEBOS_WINDOW_TYPE_CARD'):
            if foreign or found:
                return False
            found = True
        elif pair == (_SCREENSAVER_HOME, '_WEBOS_WINDOW_TYPE_POPUP'):
            if foreign or found:
                return False
            found = own_popup = True
        elif pair == (_SCREENSAVER_POPUP, '_WEBOS_WINDOW_TYPE_POPUP'):
            if found_popup:
                return False
            found_popup = True
        elif (isinstance(pair[0], str) and pair[0]
              and pair[0] not in (_SCREENSAVER_POPUP, 'com.webos.app.screensaver', 'com.webos.app.cpcover')
              and pair[1] == '_WEBOS_WINDOW_TYPE_CARD' and content_cards == 0):
            content_cards = 1
            if foreign and (popup or not _HDMI_APP_ID.fullmatch(pair[0])):
                found = True
        else:
            return False
    if not foreign and content_cards and not own_popup:
        return False
    return found_popup if popup else found and (not foreign or not found_popup)


def screensaver_status():
    result = dict(state=screensaver_settings(), owner=None, foregroundOwn=False, foregroundForeign=False, popupOwn=False, popupInstalled=False, validForMs=0)
    try:
        if _screensaver_verify().get('integrity_verified') is not True:
            return result
        _screensaver_require_idle()
        current = coordinator()
        if current is None:
            return result
        intent = current.store.read()
        generation = intent['generation']
        if (type(generation) is not int or not 0 <= generation <= 9007199254740991
                or intent.get('enabled') is not True or intent.get('phase') != 'active'):
            return result
        transaction = current.read_binding()['transaction']
        boot = boot_identity()
        startup_require(current, intent, transaction, boot)
        try:
            installed = _screensaver_luna('luna://com.webos.applicationManager/getAppInfo', {'id':_SCREENSAVER_POPUP}, timeout=.5)
            info = installed.get('appInfo')
            if (installed.get('returnValue') is not True or not isinstance(info, dict)
                    or info.get('id') != _SCREENSAVER_POPUP or info.get('type') != 'web'
                    or info.get('defaultWindowType') != 'popup'):
                return result
            # Anchor the lifetime before reading the foreground on the shared
            # monotonic clock, after the expensive owner checks.
            observed_at_ms = _screensaver_math.floor(time.monotonic() * 1000)
            foreground = _screensaver_luna('luna://com.webos.surfacemanager/getForegroundAppInfo', {}, timeout=.5)
            power = _screensaver_luna('luna://com.webos.service.tvpower/power/getPowerState', {}, timeout=.5)
        except TimeoutError:
            startup_require(current, intent, transaction, boot)
            result['retryable'] = True
            return result
        startup_require(current, intent, transaction, boot)
        ttl = screensaver_remaining_health_ms(transaction)
        if power.get('returnValue') is not True or power.get('state') != 'Active' or ttl <= 0:
            return result
        result.update(owner=dict(active=True, healthy=True, legacyHelperActive=False, generation=generation),
                      popupInstalled=True,
                      foregroundOwn=screensaver_foreground_own(foreground),
                      foregroundForeign=screensaver_foreground_own(foreground, foreign=True),
                      popupOwn=(screensaver_foreground_own(foreground, popup=True)
                                or screensaver_foreground_own(foreground, popup=True, foreign=True)),
                      observedAtMs=observed_at_ms, validForMs=ttl)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        pass
    return result


def screensaver_entry(operation, value=None):
    if operation == 'configure':
        screensaver_configure(value)
    elif operation != 'status':
        raise ValueError('Unknown screensaver operation')
    return screensaver_status()
