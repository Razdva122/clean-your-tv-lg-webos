"""Read-only proof for an explicitly reviewed, restored profile activation."""

from textwrap import indent

HOME_OFF_ONLY = 'CYTV_ACTIVATION_HOME_OFF_ONLY'
BLOCKED = 'CYTV_ACTIVATION_BLOCKED '
STEPS = ('runtime', 'intent', 'control', 'trial-lock', 'disabled', 'blocker',
         'binding', 'transaction', 'restoration', 'identity', 'baseline', 'complete')

SCRIPT = '''import fcntl,os,stat,sys
sys.path.insert(0,'/var/lib/clean-your-tv-root/runtime')
import device_adapter as d
from persistent_recovery import Coordinator
from persistent_store import Store
from update_guard import control
step='intent'
c=Coordinator(Store(d.STATE));intent=c.store.read()
step='control'
with control(d.STATE,d.EXPECTED_UID),c.locked(intent):
    step='trial-lock'
    fd=os.open(d.STATE/'profile-trial.lock',os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=d.EXPECTED_UID
                or info.st_nlink!=1 or info.st_mode&0o022):raise ValueError('Unsafe trial lock')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        step='disabled'
        if intent['phase']!='disabled' or intent['enabled']:raise ValueError('Intent is unresolved')
        step='blocker'
        if any(os.path.lexists(p) for p in (d.FAILSAFE,d.STATE/'update-block.json',d.TARGET,d.STATE/'profile-candidate.stage')):
            raise ValueError('Activation is blocked')
        step='binding'
        binding=c.read_binding()
        step='transaction'
        journal=c.route(binding['transaction'])
        step='restoration'
        if not binding['restored'] or journal['state']!='restored' or d.active_guardian(journal):
            raise ValueError('Recovery is unresolved')
        step='identity'
        same=(binding['generation'],binding['token'])==(intent['generation'],intent['token'])
        # Boot and explicit Off advance disabled intent without republishing the route.
        # Only a staged trial that never acquired an inode may finish locally.
        identity=journal.get('candidate_identity')
        if not same and not (binding['generation'] < intent['generation']
                and journal.get('publication')=='staged-v1'
                and identity=={'device':0,'inode':0}
                and all(type(v) is int for v in identity.values())):
            raise ValueError('Activation identity changed')
        step='baseline'
        current=d.read();profiles=current['profiles']
        if (current!=journal['baseline'] or current['sam_home']!='com.webos.app.home'
                or profiles['defaultApps']['categories']['home']!='com.webos.app.home'
                or profiles['idleApp']['appId']!='com.webos.app.home'):
            raise ValueError('Stock Home is unverified')
        step='complete'
        marker='CYTV_ACTIVATION_RECOVERABLE' if same else 'CYTV_ACTIVATION_HOME_OFF_ONLY'
    finally:os.close(fd)
print(marker)
'''

# Emit only the failed step. Never forward exception text or journal data.
PROBE = ("step='runtime'\ntry:\n" + indent(SCRIPT, '    ') +
         "except Exception:\n    print(" + repr(BLOCKED) + " + step)\n")
