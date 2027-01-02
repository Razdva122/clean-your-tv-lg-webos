#!/usr/bin/env python3
"""Build public TV payload and a native single-file cytv executable. Never contacts a TV."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'root-edition')]
from cytv import package
from cytv.tv_sources import stage_sources
from scripts.tv_web_build import build_lock, compile_web
from scripts.helper_build import compile_helper
from scripts.lifecycle_support import build_lifecycle_gate
from scripts.home_assets import THEME_FILES
from scripts.no_root_assets import renewal_service_assets, updater_sources


def tracked_files(prefix):
    result = subprocess.run(['git', 'ls-files', '--', prefix], cwd=ROOT, capture_output=True, check=True, text=True)
    files = {}
    # Explicit public runtime dependencies may be new files in a source checkout.
    # Do not include arbitrary untracked files or local profile data.
    required = {'native/app': ['native/app/helper-entry.js', 'native/app/stop-generation.h', 'native/app/state-permissions.js', 'native/app/contract-events.js', 'native/app/home-control.js', 'native/app/websocket.js'],
                'renewal-service': ['renewal-service/home-control.js', 'renewal-service/diagnostics.js', 'renewal-service/ca-bundle.crt', 'renewal-service/ca-LICENSE.txt'],
                'launcher': ['launcher/viewport.js', 'launcher/system-updates.js', 'launcher/helper-control.js', 'launcher/release-notes.js', 'launcher/app-library.js', 'launcher/input-sources.js', 'launcher/input-preview.js','launcher/i18n.js', 'launcher/catalogs.js', 'launcher/i18n.css', 'launcher/theme-defaults.css', 'launcher/theme-policy.js', 'launcher/theme-runtime.js', 'launcher/home-layout.js', 'launcher/layout-panel.js', 'launcher/settings-categories.js', 'launcher/layout-panel.css', 'launcher/settings-panel.css',
                             'launcher/fonts/outfit-300.ttf', 'launcher/fonts/outfit-400.ttf',
                             'launcher/fonts/outfit-500.ttf', 'launcher/fonts/outfit-700.ttf',
                             'launcher/fonts/NotoSans.ttf', 'launcher/fonts/NotoSans-OFL.txt',
                             'launcher/fonts/NotoSansDevanagari.ttf', 'launcher/fonts/NotoSansDevanagari-OFL.txt',
                             'launcher/fonts/NotoSansKR.ttf', 'launcher/fonts/NotoSansKR-OFL.txt',
                             'launcher/fonts/NotoSansSC.ttf', 'launcher/fonts/NotoSansSC-OFL.txt',
                             'launcher/fonts/NotoSansTC.ttf', 'launcher/fonts/NotoSansTC-OFL.txt'],
                'native/service': ['native/service/app-inventory.js']}
    if prefix == 'launcher':
        required[prefix] += ['launcher/home-presentation.js', 'launcher/page-visibility.js', 'launcher/no-root-window.js', 'launcher/no-root-profile-request.js']
        required[prefix] += ['launcher/' + name for name in THEME_FILES]
        required[prefix] += ['launcher/screensaver-' + name for name in ('idle.js', 'personal.js', 'settings.js', 'settings.css')]
    if prefix == 'native/app':
        required[prefix] += ['native/app/screensaver-' + name + '.js' for name in ('controller', 'lg', 'owner')]
    for name in sorted(set(result.stdout.splitlines()) | set(required.get(prefix, []))):
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing or indirect public source: ' + name)
        files[str(Path(name).relative_to(prefix)).replace('\\', '/')] = path.read_bytes()
    return files


def helper_sources():
    app = {name: raw for name, raw in tracked_files('native/app').items()
           if not name.startswith('state/')
           and (name.endswith(('.js', '.json', '.png')) or name.startswith('vendor/'))}
    service = {name: raw for name, raw in tracked_files('native/service').items()
               if not name.startswith('state/') and name.endswith(('.js', '.json'))}
    return app, service


def compile_helper_sources(app, service):
    if 'owner-pairing.js' in app:
        from scripts.helper_pair_art import assets, reviewed_assets
        info = json.loads(app['appinfo.json'])
        homebrew = info.get('cytvProductGeneration') == 2 or info.get('cytvTwoPackage') is True
        app = {**app, **(reviewed_assets(ROOT) if homebrew else assets(ROOT))}
    if 'screensaver-controller.js' in app:
        from scripts.screensaver_package import runtime_files
        app = {**app, **runtime_files()}
    if 'app-inventory.js' in service:
        app = {**app, 'app-inventory.js': service['app-inventory.js']}
    # Each jail needs its own copy of the shared modules.
    service = {**service, **{name: app[name] for name in ('state-permissions.js', 'contract-events.js')}}
    return compile_helper(app), compile_helper(service)


def stage_helper(app_dir, service_dir):
    app, service = compile_helper_sources(*helper_sources())
    for directory, files in ((app_dir, app), (service_dir, service)):
        for name, raw in files.items():
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)


def pack_app(appfiles, servicefiles, architecture='all', helper=False, *, ribbon=None):
    if helper:
        appfiles, servicefiles = compile_helper_sources(appfiles, servicefiles)
    info = json.loads(appfiles['appinfo.json'])
    if info.get('type') == 'web':
        if 'screensaver-settings.js' in appfiles:
            from scripts.screensaver_package import settings_script
            appfiles = dict(appfiles, **{'screensaver-config.js': settings_script()})
        appfiles = compile_web(appfiles)
    app, version = info['id'], info['version']
    service = json.loads(servicefiles['services.json'])['id']
    if service == 'com.gathin.tvhome.renewal':
        servicefiles = {**servicefiles, **renewal_service_assets(ROOT)}
    if not helper:
        # Packaged services run on the TV's own Node (0.12 on webOS 3.x), like Helper:
        # uncompiled async functions stop them from loading at all.
        servicefiles = compile_helper(servicefiles)
    files = {'usr/palm/applications/' + app + '/' + n: b for n, b in appfiles.items()}
    if app == 'com.gathin.tvhome':
        add_no_root_companions(files, ribbon)
        if info.get('cytvTwoPackage') is True:
            prefix = 'usr/palm/applications/com.gathin.tvhome/'
            sources = json.loads(files[prefix + 'screensaver-companion/manifest.json'])['files']
            assets = {name: '../../' + package.safe_name(path[len(prefix):])
                      for name, path in sources.items() if path.startswith(prefix) and name.endswith(('.jpg', '.mp4'))}
            files[prefix + 'host-assets.js'] = b'window.CYTVHostAssets = ' + json.dumps(assets, sort_keys=True).encode() + b';\n'
    files.update({'usr/palm/services/' + service + '/' + n: b for n, b in servicefiles.items()})
    files['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps({
        'id': app, 'version': version, 'app': app, 'services': [service]}).encode()
    if service == 'com.gathin.tvhome.renewal':
        files['usr/palm/services/' + service + '/state/home-control/.keep'] = b''
    executables = set()
    if helper:
        executables = {'usr/palm/applications/' + app + '/' + n for n in ('detach', 'relay', 'resume', 'pair-screen') if n in appfiles}
        files['usr/palm/applications/' + app + '/state/.keep'] = b''
        files['usr/palm/services/' + service + '/state/.keep'] = b''
    return package.ipk(app, version, files, executables, helper_state=helper,
                       architecture=architecture, shared_directories=True)


GRAPHICS = {'1920x1080': {'launcher': 'launcher.ipk', 'root': 'root'},
            '1280x720': {'launcher': 'launcher-720p.ipk', 'root': 'root-720p'}}
C1_GRAPHICS = {'1920x1080': 'root-c1', '1280x720': 'root-c1-720p'}
ROOT_BACKENDS = {'c1-native-gate': {'experimental': True, 'hardware_validated': False,
                                  'admission_schema': 3, 'graphics': C1_GRAPHICS}}


def stage_c1_root(payload, work, version, run=subprocess.run, *, scratch=None, native_split=False):
    """Compile once with the existing pinned build-only Zig dependency."""
    scratch = Path(work if scratch is None else scratch)
    helper = compile_keyfilter(work, scratch, run)
    recovery = scratch / 'c1-home-gate'
    environment = zig_environment(work)
    run([sys.executable, '-m', 'ziglang', 'cc', '-target', 'arm-linux-musleabi',
         '-Os', '-static', '-s', 'root-edition/gate/gate.c', '-o', str(recovery)],
        cwd=ROOT, env=environment, check=True)
    stage_keyfilter_variants(payload, version, helper, run=run, mount_recovery=recovery, native_split=native_split)
    return helper


def zig_environment(work):
    return dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(Path(work) / 'zig-global-cache'),
                ZIG_LOCAL_CACHE_DIR=str(Path(work) / 'zig-cache'))


def compile_keyfilter(work, scratch, run):
    helper = scratch / 'c1-keyfilter-guard'
    environment = zig_environment(work)
    run([sys.executable, '-m', 'ziglang', 'cc', '-target', 'arm-linux-musleabi',
         '-Os', '-static', '-s', 'root-edition/gate/keyfilter.c', '-o', str(helper)],
        cwd=ROOT, env=environment, check=True)
    return helper


def stage_beta_removal(work):
    # Build with the original package IDs before the isolated Desktop rebinding.
    target = work / 'beta-removal'
    target.mkdir()
    helper = compile_keyfilter(work, work, subprocess.run)
    version = json.loads((ROOT / 'release-versions.json').read_bytes())['root']
    subprocess.run([sys.executable, 'root-edition/build.py', '--output', str(target/'root-c1'),
                    '--version', version, '--resolution', '1920x1080', '--experimental-c1-keyfilter',
                    str(helper), '--legacy-node-beta'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, 'root-edition/build_updater.py', '--output', str(target/'root-updater'),
                    '--legacy-node-beta'], cwd=ROOT, check=True)


def stage_keyfilter_variants(payload, version, helper, run=subprocess.run, legacy_node_beta=False, mount_recovery=None, *, native_split=False):
    for graphics, folder in C1_GRAPHICS.items():
        run([sys.executable, 'root-edition/build.py', '--output', str(Path(payload) / folder),
             '--version', version, '--resolution', graphics, '--experimental-c1-keyfilter', str(helper),
             *(['--legacy-node-beta'] if legacy_node_beta else []),
             *(['--split-overlay'] if native_split else []),
             *(['--c1-mount-recovery', str(mount_recovery)] if mount_recovery is not None else [])],
            cwd=ROOT, check=True)


def stage_legacy_root_beta(payload, version, keyfilter_guard, run=subprocess.run):
    target = Path(payload)/'legacy-root-beta'
    target.mkdir()
    for graphics, paths in GRAPHICS.items():
        run([sys.executable, 'root-edition/build.py', '--output', str(target/paths['root']),
             '--version', version, '--resolution', graphics, '--legacy-node-beta'], cwd=ROOT, check=True)
    for script, folder in [('root-edition/build_updater.py','root-updater'), ('system-updater/build.py','system-updater')]:
        run([sys.executable, script, '--output', str(target/folder), '--legacy-node-beta'], cwd=ROOT, check=True)
    stage_keyfilter_variants(target, version, keyfilter_guard, run=run, legacy_node_beta=True)
    shutil.copy2(Path(payload)/'fallback.png', target/'fallback.png')
    shutil.copytree(Path(payload)/'installer-support', target/'installer-support')
    manifest = {'schema':1, 'graphics':GRAPHICS, 'runtime_variant':'node012-beta', 'root_backends':ROOT_BACKENDS,
                'files':{p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in sorted(target.rglob('*')) if p.is_file()}}
    (target/'payload.json').write_text(json.dumps(manifest,indent=2)+'\n', encoding='utf-8')
    from cytv.root_policy import LEGACY_VARIANT, verify_root_build
    verify_root_build(lambda name: (target/name).read_bytes(), package.verify_payload(target), version, variant=LEGACY_VARIANT)



def verify_release_versions(payload, versions):
    from cytv import __version__
    if __version__ != versions['cytv']:
        raise ValueError('cytv version does not match release metadata')
    manifest = json.loads((payload/'payload.json').read_bytes())
    if 'canonical_root' in manifest:
        from homebrew.transition.desktop import verify_embedded
        verify_embedded(lambda name: (payload/name).read_bytes(), manifest, versions)
        return
    from cytv.root_policy import verify_root_build
    updaters = verify_root_build(lambda name: (payload/name).read_bytes(), json.loads((payload/'payload.json').read_bytes()),
                                 versions['root'], variant=None)
    if updaters['root-updater'] != versions['updater']:
        raise ValueError('Root Updater version mismatch')
    if (payload/'updater.ipk').exists():
        files=package.data_files((payload/'updater.ipk').read_bytes())
        for name in ('usr/palm/applications/com.cleanyourtv.updater/appinfo.json','usr/palm/services/com.cleanyourtv.updater.service/package.json'):
            if json.loads(files[name])['version']!=versions['updater']:raise ValueError('No-root Updater version mismatch')
    for graphics, paths in GRAPHICS.items():
        for kind, app in (('launcher', 'com.gathin.tvhome'), ('root', package.ROOT_APP)):
            folder=payload/paths[kind]
            raw=(folder/json.loads((folder/'bundle.json').read_text())['package']).read_bytes() if kind=='root' else folder.read_bytes()
            files=package.data_files(raw);info=json.loads(files['usr/palm/applications/'+app+'/appinfo.json'])
            service=app+'.service' if kind=='root' else 'com.gathin.tvhome.renewal'
            if json.loads(files['usr/palm/services/'+service+'/package.json']).get('version')!=versions['root' if kind=='root' else 'home']:raise ValueError('Embedded application/service version mismatch')
            if info.get('id')!=app or info.get('version')!=versions['root' if kind=='root' else 'home'] or info.get('resolution')!=graphics:raise ValueError('Embedded graphics resolution/version mismatch')
    root = payload / 'root'
    bundle = json.loads((root / 'bundle.json').read_text())
    if json.loads((root / 'release.json').read_text())['version'] != versions['root']:
        raise ValueError('Root release version does not match release metadata')
    for filename, app, service, version in (
        ('launcher.ipk', 'com.gathin.tvhome', 'com.gathin.tvhome.renewal', versions['home']),
        ('helper.ipk', 'com.local.nativehome', 'com.local.nativehome.service', versions['helper']),
        ('root/' + bundle['package'], package.ROOT_APP, package.ROOT_APP + '.service', versions['root']),
    ):
        files = package.data_files((payload / filename).read_bytes())
        info = json.loads(files['usr/palm/applications/' + app + '/appinfo.json'])
        metadata = json.loads(files['usr/palm/services/' + service + '/package.json'])
        if info['id'] != app or info['version'] != version or metadata['version'] != version:
            raise ValueError('Embedded application/service version does not match release metadata: ' + app)


def stage_brand_assets(payload):
    for packaged, master in (('brand-symbol.svg', 'symbol-reversed.svg'),
                             ('brand-stacked.svg', 'logo-stacked-dark.svg')):
        (payload / packaged).write_bytes((ROOT / 'assets/brand' / master).read_bytes())


def stage_installer_docs(payload):
    target = payload / 'setup-guide'
    target.mkdir(exist_ok=True)
    for name in ('sign-in.png', 'dev-mode.png', 'key-server.png', 'README.md'):
        shutil.copy2(ROOT / 'android/app/src/main/assets/ui/guide' / name, target / name)
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        (payload / name).write_bytes((ROOT / name).read_bytes())


def stage_theme_previews(payload):
    target = payload / 'setup-themes'
    target.mkdir(exist_ok=True)
    for name, source in (('classic.png', 'showcase/assets/classic-preview.png'),
                         ('liquid-glass.jpg', 'themes/liquid-glass/assets/preview.jpg'),
                         ('ribbon.jpg', 'themes/ribbon/assets/preview.jpg')):
        shutil.copy2(ROOT / source, target / name)


def stage_updater(payload):
    app, service = updater_sources(ROOT)
    versions = json.loads((ROOT / 'release-versions.json').read_text())
    if json.loads(app['appinfo.json'])['version'] != versions['updater']:
        raise ValueError('No-root Updater version mismatch')
    (payload / 'updater.ipk').write_bytes(pack_app(app, service))


def stage_installer_support(payload, work):
    """Independent static support; never alter a pinned Helper package."""
    build_lifecycle_gate(Path(payload) / 'installer-support/lifecycle-gate', work)


def no_root_home_sources():
    launcher = {n: b for n, b in tracked_files('launcher').items() if n != 'apps.js' and not n.startswith('icons/')}
    launcher['config.js'] = b'window.CONFIG = {columns:5,dockApps:[],hiddenApps:["com.gathin.tvhome","com.local.nativehome","com.gathin.tvhome.ribbon"]};\n'
    launcher['apps.js'] = b'window.TV_APPS = {apps:[],inputs:[]};\n'
    renewal = {n: b for n, b in tracked_files('renewal-service').items() if not n.startswith('state/')}
    return launcher, renewal


def replace_home_source(source, original, replacement, *, count=1):
    if source.count(original) != count:
        raise ValueError('Unexpected canonical Home source: ' + original.splitlines()[0].decode())
    return source.replace(original, replacement)


def configure_profile_prefetch(app, *, single_tile):
    page = app['index.html']
    scripts = b'<link rel="preload" href="app.js" as="script">'
    if single_tile:
        scripts += b'<script>window.CYTVProductGeneration=2;</script>'
    for name in (b'apps.js', b'system-updates.js'):
        tag = b'<script src="' + name + b'"></script>'
        page = replace_home_source(page, tag, b'')
        scripts += tag
    scripts += b'<script src="no-root-profile-request.js"></script>'
    app['index.html'] = replace_home_source(page, b'<head>', b'<head>' + scripts)


def configure_no_root_window(app):
    """Activate the controller only in the canonical, data-owning Home origin."""
    from ribbon.package_home import add_ready_event, prefetch_bundled_appearance

    page = app['index.html']
    marker = b'window.HomePresentationController = null;'
    if (page.count(b'<html ') != 1 or page.count(b'<head>') != 1 or page.count(b'</head>') != 1
            or page.count(b'<body>') != 1 or app['app.js'].count(marker) != 1):
        raise ValueError('Unexpected canonical Home document or renderer')
    # The first document paint must stay transparent while Home selects a mode.
    closed = b' data-home-presentation="closed"'
    critical = (b'<style>html[data-home-presentation="closed"],body[data-home-presentation="closed"]'
                b'{background:transparent!important}html[data-home-presentation="closed"] body'
                b'{visibility:hidden!important}</style>')
    # Observe launch and focus before the app inventory and blocking styles.
    visibility = b'<script src="page-visibility.js"></script>'
    page = replace_home_source(page, visibility, b'')
    scripts = visibility + b'<script src="home-presentation.js"></script><script src="no-root-window.js"></script>'
    app['index.html'] = (prefetch_bundled_appearance(page).replace(b'<html ', b'<html' + closed + b' data-cytv-window="popup" style="background:transparent" ')
                         .replace(b'<body>', b'<body' + closed + b'>')
                         .replace(b'<head>', b'<head>' + critical + scripts))
    app['app.js'] = app['app.js'].replace(
        marker, marker + b"""
  window.NoRootHomeWindow = window.installNoRootWindow(callLuna, function () {
    var tile = tiles[focusedTile],
      source = focusZone === 'shelf' && shelfTiles[focusedShelf];
    return {
      tile: tile && tile.app.id,
      input: returnInput || (source && source.input.appId) || null,
      shortcut: focusZone === 'top' ? topButtons[focusedTopButton].id : null
    };
  }, function (selection) {
    var input = shelfTiles.findIndex(function (tile) {
      return tile.input.appId === selection.input;
    });
    if (input >= 0 && shelfVisible()) {
      focusShelf(input);
      return;
    }
    var shortcut = topButtons.findIndex(function (button) {
      return !button.hidden && button.id === selection.shortcut;
    });
    if (shortcut >= 0) {
      focusTopButton(shortcut);
      return;
    }
    var index = tiles.findIndex(function (tile) {
      return tile.app.id === selection.tile;
    });
    if (index >= 0) focusTile(index);
  });""")
    app['app.js'] = replace_home_source(app['app.js'], b'ThemeManager.start(presentHome)',
        b'window.NoRootHomeWindow.startTheme(ThemeManager, presentHome)')
    app['app.js'] = replace_home_source(app['app.js'], b'var launchToken = homeWindow && homeWindow.beginLaunch();',
        b'var launchToken = homeWindow && homeWindow.beginLaunch(fromTile);')
    app['app.js'] = replace_home_source(app['app.js'], b'homeWindow.dismiss(launchToken);',
        b'homeWindow.dismissAfterLaunch(launchToken);')
    app['app.js'] = replace_home_source(app['app.js'],
        b"document.addEventListener('keyup', function (event) {\n    if (window.RootLauncherRendered !== true) return;",
        b"document.addEventListener('keyup', function (event) {\n"
        b"    if (!window.NoRootHomeWindow.acceptsInput()) { cancelHold(); return; }")
    app['app.js'] = replace_home_source(app['app.js'], b'if (window.RootLauncherRendered !== true) return;',
        b'if (!window.NoRootHomeWindow.acceptsInput(event.keyCode)) return;')
    app['app.js'] = replace_home_source(app['app.js'],
        b'HomePageVisibility.isHidden() ? stopPreview() : restoreFocus();',
        b'if (HomePageVisibility.isHidden()) {\n      cancelHold();\n      stopPreview();\n    } else restoreFocus();')
    boot_marker = b"marker = JSON.stringify({ kind: 'boot', id: saved.id });\n"
    write_marker = (b'          localStorage.setItem(trialKey, marker);\n'
                    b'          if (localStorage.getItem(trialKey) !== marker)\n'
                    b"            throw Error('Could not save theme recovery marker');")
    app['theme-manager.js'] = replace_home_source(app['theme-manager.js'], boot_marker + write_marker,
        boot_marker + b'          window.NoRootHomeWindow.armBootMarker(function () {\n' +
        b'\n'.join(b'  ' + line for line in write_marker.splitlines()) + b'\n          }, marker);')
    add_ready_event(app)
    # Previously shipped wire-3 readers identify the Home/companion pair using
    # these two nonempty leaves. Neither script is loaded by the current Home.
    app['no-root-entry.js'] = app['ribbon-card.js'] = b'void 0;\n'


def retired_no_root_companion(app, info):
    """Keep installed wire-3 readers and rollback compatible with this package."""
    from ribbon.package_home import encoded

    manifest = {key: info[key] for key in ('version', 'resolution', 'vendor', 'icon', 'largeIcon', 'requiredACG')}
    manifest['requiredACG'] = [group for group in manifest['requiredACG'] if group != 'activity.operation']
    manifest.update(id=package.RIBBON_APP, title='Ribbon', type='web', main='index.html', visible=False,
                    defaultWindowType='popup', transparent=True, handlesRelaunch=True, keepAlive=True,
                    noSplashOnLaunch=True, spinnerOnLaunch=False)
    return compile_web({
        'appinfo.json': encoded(manifest),
        'index.html': b'<!doctype html><html style="background:transparent"><head><meta charset="utf-8"></head>'
                      b'<body><script src="ribbon-popup.js"></script></body></html>',
        'ribbon-popup.js': b'window.close();\n',
        'no-root-entry.js': b'void 0;\n',
        'apps.js': app['apps.js'],
        'config.js': app['config.js'],
        manifest['icon']: app[manifest['icon']],
        manifest['largeIcon']: app[manifest['largeIcon']],
    })


def no_root_web_apps(launcher, resolution, *, single_tile=False, version=None):
    from ribbon.package_home import encoded
    from scripts.screensaver_package import settings_script

    app = dict(launcher)
    info = json.loads(app['appinfo.json'])
    if info.get('id') != 'com.gathin.tvhome' or info.get('type') != 'web' or info.get('main') != 'index.html':
        raise ValueError('Unexpected canonical No-root Home identity')
    info.update(resolution=resolution, defaultWindowType='popup', transparent=True, handlesRelaunch=True, keepAlive=True)
    info.pop('splashBackground', None)
    if version is not None and version != info['version']:
        info.update(version=version, themeEngineVersion=info.get('themeEngineVersion', info['version']))
    if single_tile:
        info.update(visible=False, cytvProductGeneration=2, cytvPreparesHome=True)
    app['appinfo.json'] = encoded(info)
    app['screensaver-config.js'] = settings_script()
    popup = retired_no_root_companion(app, info)
    configure_profile_prefetch(app, single_tile=single_tile)
    configure_no_root_window(app)
    return app, popup


def no_root_companion_ipk(popup):
    from ribbon.package_home import encoded
    app = package.RIBBON_APP
    version = json.loads(popup['appinfo.json'])['version']
    files = {'usr/palm/applications/' + app + '/' + name: raw for name, raw in popup.items()}
    files['usr/palm/packages/' + app + '/packageinfo.json'] = encoded(
        dict(id=app, version=version, app=app, services=[]))
    return package.ipk(app, version, files, shared_directories=True)


def add_no_root_companions(files, ribbon):
    from scripts.screensaver_package import add_companion_resources, add_root_resources
    prefix = 'usr/palm/applications/com.gathin.tvhome/'
    add_root_resources(files, prefix)
    if ribbon is not None:
        add_companion_resources(files, prefix, 'ribbon-companion', json.loads(ribbon['appinfo.json']), ribbon)


def build_no_root_home(launcher, renewal, resolution, *, single_tile=False, version=None):
    from ribbon.package_home import encoded
    app, popup = no_root_web_apps(launcher, resolution, single_tile=single_tile, version=version)
    if version is not None and version != json.loads(launcher['appinfo.json'])['version']:
        service = json.loads(renewal['package.json'])
        renewal = {**renewal, 'package.json': encoded(dict(service, version=version))}
    return pack_app(app, renewal, ribbon=popup), no_root_companion_ipk(popup)


def stage_sdk_home(output, resolution):
    """Use the SDK's locked personal inventory and atomic Home directory swap."""
    from scripts.tv_web_build import stage
    companion = None

    def compile_home(launcher):
        nonlocal companion
        app, popup = no_root_web_apps(launcher, resolution)
        prefix = 'usr/palm/applications/com.gathin.tvhome/'
        files = {prefix + name: raw for name, raw in compile_web(app).items()}
        add_no_root_companions(files, popup)
        companion = no_root_companion_ipk(popup)
        return {name.removeprefix(prefix): raw for name, raw in files.items()}

    stage(ROOT / 'launcher', output, compiler=compile_home, resolution=resolution)
    return companion


def compile_no_root_helper(app, service, work, scratch, *, source_root=ROOT):
    import ziglang
    zig = Path(ziglang.__file__).parent / ('zig.exe' if os.name == 'nt' else 'zig')
    environment = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(work / 'zig-global-cache'), ZIG_LOCAL_CACHE_DIR=str(work / 'zig-cache'))
    for name, sources in {
        'detach': ['native/app/detach.c'],
        'relay': ['native/prototype/relay.c', 'native/prototype/filter.c'],
        'resume': ['native/app/resume.c'],
    }.items():
        output = scratch / name
        subprocess.run([str(zig), 'cc', '-target', 'arm-linux-musleabi', '-Os', '-static', '-s',
                        *sources, '-o', str(output)], cwd=source_root, env=environment, check=True)
        app[name] = output.read_bytes()
    if 'open-pair-screen.js' in app:
        gui = scratch / 'pair-screen'
        subprocess.run([str(zig), 'cc', '-target', 'arm-linux-gnueabi.2.17', '-Os', '-s',
                        'native/app/pair-screen.c', '-ldl', '-o', str(gui)], cwd=source_root, env=environment, check=True)
        app['pair-screen'] = gui.read_bytes()
    return pack_app(app, service, architecture='arm', helper=True)


def stage_unified_no_root_packages(payload, *, split=False):
    """Stage the clean Homebrew components, without desktop pairing or inventory."""
    from cytv import package_identity as ids
    if split:
        from homebrew.split_no_root import unified_packages
        from cytv.unified_no_root import split_manifest, verify_split_package
    else:
        from homebrew.two_package import unified_packages
    from homebrew.component_catalog import encode, verify_no_root_control
    output = Path(payload) / 'unified-no-root'
    if os.path.lexists(output):
        raise ValueError('Choose an unused unified package directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / output.name
        stage.mkdir()
        files = {}
        expected = {name: (ids.HOME, ids.HOME_SERVICE, ids.HOME_VERSION, 'all', resolution)
                    for resolution, name in ids.GRAPHICS.items()}
        expected['helper.ipk'] = (ids.HELPER, ids.HELPER_SERVICE, ids.HELPER_VERSION, 'arm', None)
        if split:
            expected.update({name: (ids.HOME_OVERLAY, None, ids.HOME_VERSION, 'all', resolution)
                             for resolution, name in ids.OVERLAY_GRAPHICS.items()})
        for name, raw in unified_packages():
            if name not in expected or name in files:
                raise ValueError('Unexpected unified package')
            app, service, version, architecture, resolution = expected[name]
            verify_no_root_control(raw, app, version, architecture)
            if split:
                verify_split_package(name, raw)
                (stage / name).write_bytes(raw)
                files[name] = hashlib.sha256(raw).hexdigest()
                continue
            content = package.data_files(raw)
            info = json.loads(content[f'usr/palm/applications/{app}/appinfo.json'])
            metadata = json.loads(content[f'usr/palm/packages/{app}/packageinfo.json'])
            manifest = json.loads(content[f'usr/palm/services/{service}/services.json'])
            service_info = json.loads(content[f'usr/palm/services/{service}/package.json'])
            if resolution and content.get(f'usr/palm/applications/{app}/apps.js') != b'window.TV_APPS = {apps:[],inputs:[]};\n':
                raise ValueError('Personalized Home in shared package')
            if (info.get('id') != app or info.get('version') != version
                    or info.get('cytvTwoPackage') is not True
                    or type(info.get('cytvPairOTA')) is not int or info['cytvPairOTA'] != 1
                    or resolution and info.get('resolution') != resolution
                    or metadata != dict(id=app, app=app, services=[service], version=version)
                    or manifest.get('id') != service
                    or service_info.get('name') != service or service_info.get('version') != version
                    or any('/state/' in path and (data or not path.endswith('/.keep'))
                           for path, data in content.items())):
                raise ValueError('Unexpected unified package contents')
            (stage / name).write_bytes(raw)
            files[name] = hashlib.sha256(raw).hexdigest()
        if files.keys() != expected.keys():
            raise ValueError('Incomplete unified package set')
        (stage / 'manifest.json').write_bytes(encode(split_manifest(files) if split else dict(
            schema=1, home=ids.HOME, helper=ids.HELPER,
            home_version=ids.HOME_VERSION, helper_version=ids.HELPER_VERSION,
            graphics=ids.GRAPHICS, files=files)))
        stage.rename(output)
    return output


def stage_no_root_packages(payload, work, versions, *, single_tile=False, scratch):
    app, service = helper_sources()
    info = json.loads(app['appinfo.json'])
    if info['version'] != versions['helper']:
        raise ValueError('Helper source version differs from the selected release')
    if single_tile:
        app['appinfo.json'] = json.dumps(dict(info, visible=False, cytvProductGeneration=2)).encode()
    helper = compile_no_root_helper(app, service, work, scratch)
    (payload / 'helper.ipk').write_bytes(helper)
    from scripts.screensaver_package import build as screensaver_package
    (payload / 'screensaver.ipk').write_bytes(screensaver_package())
    launcher, renewal = no_root_home_sources()
    for resolution, paths in GRAPHICS.items():
        home, popup = build_no_root_home(launcher, renewal, resolution, single_tile=single_tile)
        (payload / paths['launcher']).write_bytes(home)
        (payload / package.RIBBON_FILES[resolution]).write_bytes(popup)
    (payload / 'fallback.png').write_bytes(launcher['brand-v2-icon.png'])
    return launcher


def stage_root_graphics(directory, version, *, single_tile, chooser=False, native_split=False):
    for graphics, paths in GRAPHICS.items():
        folder = paths['root'].replace('root', 'root-chooser') if chooser and not single_tile else paths['root']
        subprocess.run([sys.executable, 'root-edition/build.py', '--output', str(directory / folder),
                        *(['--home-chooser'] if chooser else []),
                        *(['--split-overlay'] if chooser or native_split else []),
                        '--version', version, '--resolution', graphics,
                        *(['--single-tile'] if single_tile else [])], cwd=ROOT, check=True)


def _prepare_payload(payload, work, versions, *, single_tile=False, fresh_pair=None):
    # Compiler intermediates stay local to this attempt. Only Zig's own caches
    # are shared, so a child left running cannot write into a later attempt.
    scratch = payload.parent
    stage_installer_support(payload, work)
    if fresh_pair is None:
        launcher = stage_no_root_packages(payload, work, versions, single_tile=single_tile, scratch=scratch)
    else:
        from cytv import package_identity as ids
        if single_tile or package.ROOT_APP != ids.ROOT_HOME:
            raise ValueError('Fresh pair requires the isolated Desktop build')
        shutil.copytree(fresh_pair, payload / 'unified-no-root')
        shutil.copytree(fresh_pair.parent / 'beta-removal', payload / 'beta-removal')
        shutil.copytree(fresh_pair.parent / 'original-updater', payload / 'original-updater')
        launcher = no_root_home_sources()[0]
        (payload / 'fallback.png').write_bytes(launcher['brand-v2-icon.png'])
    from scripts.chinese_fonts import with_fonts
    launcher = with_fonts(launcher)
    (payload / 'fonts').mkdir()
    for name, data in launcher.items():
        if name.startswith('fonts/Noto'):
            (payload / name).write_bytes(data)
    (payload / 'installer.png').write_bytes((ROOT / 'assets/icons/installer.png').read_bytes())
    stage_brand_assets(payload)
    stage_installer_docs(payload)
    stage_theme_previews(payload)
    stage_root_graphics(payload, versions['root'], single_tile=single_tile, native_split=fresh_pair is not None)
    if fresh_pair is not None:
        # Keep generation 2 catalog inputs out of the visible Desktop and C1
        # selectors. Release assembly consumes only the archived candidate.
        catalog = payload / 'pair-catalog'
        catalog.mkdir()
        stage_root_graphics(catalog, versions['root'], single_tile=True, chooser=True)
        stage_root_graphics(payload, versions['root'], single_tile=False, chooser=True)
    keyfilter_guard = stage_c1_root(payload, work, versions['root'], scratch=scratch, native_split=fresh_pair is not None)
    subprocess.run([sys.executable, 'root-edition/build_updater.py', '--output', str(payload / 'root-updater')], cwd=ROOT, check=True)
    if fresh_pair is None:
        stage_updater(payload)
    subprocess.run([sys.executable,'system-updater/build.py','--output',str(payload/'system-updater'),
                    *(['--single-tile'] if single_tile else [])],cwd=ROOT,check=True)
    if fresh_pair is not None:
        subprocess.run([sys.executable, 'system-updater/build.py', '--output',
                        str(payload / 'pair-system-updater'), '--single-tile'], cwd=ROOT, check=True)
    if fresh_pair is None:
        stage_legacy_root_beta(payload, versions['root'], keyfilter_guard)
    if single_tile:
        from homebrew.build import build_tile
        for edition, name in package.TILE_FILES.items():
            build_tile(payload / name, versions['release'], edition)
    shutil.copytree(ROOT / 'cytv/licenses', payload / 'licenses/Qt', dirs_exist_ok=True)
    # Ship dependency license metadata as well as application notices in the executable.
    import importlib.metadata
    for name in ('paramiko', 'websockets', 'cryptography', 'bcrypt', 'PyNaCl', 'cffi', 'psutil', 'PySide6-Essentials', 'shiboken6'):
        try:
            distribution = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            if name in ('PySide6-Essentials', 'shiboken6'):
                continue
            raise
        for item in distribution.files or ():
            if any('license' in part.lower() or part.lower() == 'copying' for part in item.parts):
                path = Path(distribution.locate_file(item))
                if path.is_file():
                    target = payload / 'licenses' / name / path.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(path.read_bytes())
    manifest = {'schema': 1, 'launcher': 'launcher.ipk', 'helper': 'helper.ipk', 'graphics': GRAPHICS,
                'legacy_root_beta': 'legacy-root-beta', 'ribbon': package.RIBBON_FILES,
                'screensaver': package.SCREENSAVER_IPK, 'lightweight_media': 1,
                'screensaver_version': json.loads((ROOT / 'screensaver/appinfo.json').read_text())['version'],
                'home_version': json.loads(launcher['appinfo.json'])['version'],
                'helper_version': versions['helper'],
                'root_backends': ROOT_BACKENDS,
                'files': {p.relative_to(payload).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted(payload.rglob('*')) if p.is_file()}}
    if fresh_pair is not None:
        for key in ('legacy_root_beta', 'ribbon', 'screensaver', 'screensaver_version', 'lightweight_media'):
            del manifest[key]
        manifest.update(unified_no_root=True, canonical_root=True, root_chooser=True, root_native_overlay=True, pair_catalog=True, beta_removal=1,
                        home_version=ids.HOME_VERSION, helper_version=ids.HELPER_VERSION)
    if single_tile:
        manifest['single_tile'] = {**package.TILE_FILES, 'version': versions['release']}
    (payload / 'payload.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')


@contextmanager
def _payload_build(*, single_tile=False, unified_no_root=False, clean_install=False, freeze=False, desktop=False):
    if clean_install and (single_tile or unified_no_root):
        raise ValueError('Clean installation requires its dedicated installer')
    if unified_no_root and single_tile:
        raise ValueError('Unified pair requires the multi-tile Desktop build')
    work = ROOT / 'build/cytv'
    workspace = work / '.cytv-payload-build'
    if workspace.resolve() != workspace:
        raise ValueError('Indirect payload build directory: ' + str(workspace))
    workspace.mkdir(parents=True, mode=0o700, exist_ok=True)
    lock = workspace / '.cytv-payload-build-v1.lock'
    if any(workspace.iterdir()) and not lock.exists():
        raise ValueError('Unmanaged payload build directory: ' + str(workspace))

    output, previous, attempts = work / 'payload', workspace / 'previous', workspace / 'attempts'
    with build_lock(lock):
        if any(path.name not in (lock.name, previous.name, attempts.name) for path in workspace.iterdir()):
            raise ValueError('Unmanaged payload build directory: ' + str(workspace))
        for path in (output, previous, attempts):
            if path.is_symlink() or (path.exists() and (not path.is_dir() or path.resolve() != path)):
                raise ValueError('Invalid payload build directory: ' + str(path))

        # After an interruption between renames, restore the previous payload.
        if previous.exists():
            if output.exists():
                shutil.rmtree(previous)
            else:
                previous.rename(output)
        if attempts.exists():
            shutil.rmtree(attempts)
        attempts.mkdir()
        try:
            attempt = Path(tempfile.mkdtemp(dir=attempts))
            versions = json.loads((ROOT / 'release-versions.json').read_text())
            if clean_install:
                from homebrew.transition.desktop import build
                if freeze and ((ROOT / 'dist').exists() or (ROOT / 'dist').is_symlink()):
                    raise ValueError('Clean Desktop build requires an unused dist directory')
                build(attempt / 'clean', freeze=freeze, desktop=desktop)
                staged = attempt / 'clean/payload'
            else:
                staged = attempt / 'payload'
                staged.mkdir()
                if single_tile:
                    _prepare_payload(staged, work, versions, single_tile=True)
                else:
                    _prepare_payload(staged, work, versions)
            if unified_no_root:
                directory = stage_unified_no_root_packages(staged)
                manifest_path = staged / 'payload.json'
                manifest = json.loads(manifest_path.read_bytes())
                manifest['unified_no_root'] = True
                for path in sorted(directory.iterdir()):
                    manifest['files'][path.relative_to(staged).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
                manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
            package.verify_payload(staged)
            verify_release_versions(staged, versions)
            # Replace whole directories. Unlocked readers can briefly see
            # an absent path between these renames, never the unverified tree.
            if output.exists():
                output.rename(previous)
            staged.rename(output)
            if clean_install and freeze:
                (attempt / 'clean/dist').rename(ROOT / 'dist')
        except BaseException:
            if previous.exists() and not output.exists():
                previous.rename(output)
            raise
        finally:
            shutil.rmtree(attempts)
        if previous.exists():
            shutil.rmtree(previous)

        yield output


def build_payload():
    with _payload_build() as payload:
        return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload-only', action='store_true', help='Build and verify TV assets, without freezing')
    parser.add_argument('--desktop', action='store_true', help='Also build the Windows GUI ZIP, macOS app or Debian package')
    parser.add_argument('--single-tile', action='store_true', help='Build the single-entry candidate installer payload')
    parser.add_argument('--clean-install', action='store_true', help='Build the click.cytv installer and shared pair')
    parser.add_argument('--unified-no-root', action='store_true',
                        help='Include the clean pair in a multi-tile Desktop payload for integration testing')
    parser.add_argument('--unified-no-root-output', type=Path,
                        help='Build the shared Home and Helper in a separate unified-no-root subdirectory')
    args = parser.parse_args()
    if args.clean_install:
        if (args.single_tile or args.unified_no_root or args.unified_no_root_output is not None
                or (args.payload_only and args.desktop)):
            parser.error('Use --clean-install alone or with --payload-only or --desktop')
        with _payload_build(clean_install=True, freeze=not args.payload_only, desktop=args.desktop) as payload:
            print('Clean TV payload verified:', payload)
        return
    if args.unified_no_root and (args.single_tile or (args.payload_only and args.desktop)):
        parser.error('--unified-no-root requires a multi-tile build, either --payload-only or a full build')
    if args.unified_no_root_output is not None:
        if args.single_tile or args.payload_only or args.desktop:
            parser.error('Use --unified-no-root-output separately from full installer builds')
        print(stage_unified_no_root_packages(args.unified_no_root_output))
        return
    with _payload_build(single_tile=args.single_tile, unified_no_root=args.unified_no_root) as payload:
        print('Public TV payload verified:', payload)
        if not args.payload_only:
            build_host(payload, args.desktop)


def build_host(payload, desktop):
    trusted = ROOT / 'build/cytv/trusted-js'
    stage_sources(trusted)
    environment = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(ROOT / 'build/cytv/pyinstaller-cache'))
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--console',
                    '--exclude-module', 'imageio_ffmpeg',
                    '--name', 'cytv', *(['--icon', str(ROOT / 'assets/icons/installer.ico')] if os.name == 'nt' else []),
                    '--paths', str(ROOT), '--add-data', str(payload) + os.pathsep + 'payload',
                    '--add-data', str(trusted) + os.pathsep + 'cytv/tv',
                    '--add-data', str(ROOT / 'cytv/root_ota_reader.py') + os.pathsep + 'cytv',
                    '--workpath', str(ROOT / 'build/cytv/freeze'), '--specpath', str(ROOT / 'build/cytv'),
                    '--distpath', str(ROOT / 'dist'), str(ROOT / 'cytv/__main__.py')], cwd=ROOT, env=environment, check=True)
    executable = ROOT / 'dist' / ('cytv.exe' if os.name == 'nt' else 'cytv')
    subprocess.run([str(executable), '--version'], check=True)
    subprocess.run([str(executable), '--check-payload'], check=True)
    subprocess.run([str(executable), '--check-runtime'], check=True)
    subprocess.run([str(executable), 'upgrade-root-reader', '--help'], check=True)
    print('Built:', executable)
    if desktop:
        from desktop_packaging import build_desktop
        from cytv import __version__
        build_desktop(ROOT, payload, environment, __version__)


if __name__ == '__main__':
    main()
