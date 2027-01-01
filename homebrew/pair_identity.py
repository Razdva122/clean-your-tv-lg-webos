"""Bind shared sources to the unified pair or reproduce a legacy catalog."""
import json
from pathlib import Path
from cytv import package, package_identity as ids
from cytv.package_identity import HOME as CLEAN_HOME, HELPER as CLEAN_HELPER, NO_ROOT_SETUP as CLEAN_SETUP

ROOT = Path(__file__).resolve().parents[1]
HOME = 'io.github.razdva122.cytvhome'
HELPER = 'io.github.razdva122.cytvhelper'
CLEAN_WEBOS = '>=4.0'
OLD_HOME = 'com.gathin.tvhome'
OLD_HELPER = 'com.local.nativehome'


def bind(raw, target=False):
    if target:
        from homebrew.transition.identity import bind_current
        raw = bind_current(raw)
        return (raw.replace(b'io.github.razdva122.cytvinstaller', ids.ROOT_INSTALLER.encode())
                .replace(b'/tmp/nativehome-', b'/tmp/click-cytv-helper-'))
    home, helper = HOME, HELPER
    # Shared app sources refer to the managed pair. Keep the desktop bundle,
    # retired companions and all previously published archives unchanged.
    return (raw.replace(OLD_HOME.encode(), home.encode())
            .replace(OLD_HELPER.encode(), helper.encode())
            .replace(b'/tmp/nativehome-', b'/tmp/cytvhelper-'))


def native_tree(scratch, target_pair=False):
    for name in ('app/detach.c', 'app/lock.h', 'app/resume.c', 'app/pair-screen.c',
                 'app/stop-generation.h', 'prototype/filter.c', 'prototype/filter.h',
                 'prototype/relay.c', 'prototype/startup.h'):
        target = scratch / 'native' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(bind((ROOT / 'native' / name).read_bytes(), target_pair))
    return scratch


def standalone(raw, app, version, *, split=False):
    target_pair = app in (CLEAN_HOME, CLEAN_HELPER)
    helper = app in (HELPER, CLEAN_HELPER)
    prefix = 'usr/palm/applications/' + app + '/'
    files = {}
    for name, data in package.data_files(raw).items():
        target = bind(name.encode(), target_pair).decode()
        legacy_guard = target == prefix + 'legacy-guard.js'
        if not legacy_guard and target.endswith(('.js', '.json', '.html', '.css')):
            data = bind(data, target_pair)
        if target in files or (not legacy_guard and OLD_HELPER.encode() in data) or OLD_HOME.encode() in data:
            raise ValueError('Unbound pair member: ' + name)
        files[target] = data
    info = json.loads(files[prefix + 'appinfo.json'])
    if target_pair and not helper:
        # Keep embedded host assets but never publish a third package recipe.
        del files[prefix + 'screensaver-companion/manifest.json']
    if split:
        info['cytvSplitOverlay'] = 1
    elif target_pair:
        info['cytvPairOTA'] = 1
    info.update(title='CYTV Helper' if helper else 'CYTV Home', vendor='Clean Your TV')
    files[prefix + 'appinfo.json'] = json.dumps(info).encode()
    executables = {prefix + n for n in ('detach','relay','resume','pair-screen')} if helper else set()
    return package.ipk(app, version, files, executables, helper_state=helper,
                       architecture='arm' if helper else 'all', shared_directories=True)
