#!/usr/bin/env python3
"""Read only the paired project TV's Helper state. Never start, stop or repair it."""
import json
import logging
from pathlib import Path
import runpy
import sys
import time
from contextlib import closing, contextmanager

ROOT = Path(__file__).resolve().parents[1]
PAIR = runpy.run_path(str(ROOT / 'scripts/pair-candidate-qa.py'))
MARKERS = """
cd /media/developer/apps/usr/palm/applications/click.cytv.helper/state || exit 1
for f in controller.pid blocked watchdog; do
    if test -f "$f"; then echo yes; else echo no; fi
done
"""


def sample(installer):
    before_time = time.time()
    before = installer.helper_state()
    service = installer.remote.luna('click.cytv.helper.service/status', {}, timeout=7)
    if service.get('returnValue') is not True:
        raise ValueError()
    markers = installer.remote.run(MARKERS).split()
    if len(markers) != 3 or set(markers) - {'yes', 'no'}:
        raise ValueError()
    after = installer.helper_state()
    if {before, after} - {'running', 'stopped', 'uncertain', 'stale'}:
        raise ValueError()
    pid, stop, watchdog = (v == 'yes' for v in markers)
    running = service.get('running')
    blocked = service.get('blocked')
    if any(k not in service or (service[k] is not None and type(service[k]) is not bool)
           for k in ('running', 'blocked')):
        raise ValueError()
    return dict(start=before_time, end=time.time(), installer=[before, after], pid_file=pid,
                stop=stop, watchdog=watchdog, service_running=running, service_blocked=blocked,
                marker_disagreement=None if blocked is None else blocked != (stop or watchdog),
                false_stop=before == after == 'running' and running is False,
                broker_verified=False, release_acceptance=False)


@contextmanager
def checked_installer():
    with PAIR['trusted_tools']() as tree:
        TV = runpy.run_path(str(tree / 'scripts/tv-qa.py'))
        host, mac, _ = TV['saved_profile'](TV['PROFILE'].expanduser())
        if TV['neighbor_mac'](host) != mac:
            host = TV['discover_matching_host'](mac)
        from cytv import state, transport, operations
        if operations.HELPER != 'click.cytv.helper':
            raise ValueError()
        store = state.Store()
        target = state.target(host, 'no-root', connection='root-ssh')
        def refuse(*_):
            raise ValueError()
        with store.lock(target):
            profile = store.saved_profile(target)
            if not profile or any(store.pending(p) for p in store.profiles(require_operation_profiles=True)
                                  if p['host'] == host):
                raise ValueError()
            saved, _ = store.connection_profile(profile, create=False)
            with closing(transport.SSH.connect(saved, store.device_path(profile), refuse, refuse,
                                               persist=False, require_pin=True)) as remote:
                installer = operations.Installer(remote, store, saved, tree, {})
                installed = [x['id'] for x in installer.installed_apps()]
                if any(installed.count(app) != 1 for app in PAIR['PAIR'].values()):
                    raise ValueError()
                yield installer


def inspect():
    with checked_installer() as installer:
        return sample(installer)


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    try:
        if sys.platform != 'darwin' or len(sys.argv) != 1:
            raise ValueError()
        print(json.dumps(inspect()))
    except Exception:
        print(json.dumps(dict(status='blocked', release_acceptance=False)))
        sys.exit(1)
