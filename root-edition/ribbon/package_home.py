"""Build the persistent Root Home and its service-free Ribbon window."""
import hashlib
import json
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
READY = b'window.RootLauncherRendered = true;'


def add_ready_event(files):
    if files['app.js'].count(READY) != 1:
        raise ValueError('Root renderer readiness marker changed')
    files['app.js'] = files['app.js'].replace(
        READY, READY + b"\n    document.dispatchEvent(new Event('ribbon-rendered'));")


def prefetch_bundled_appearance(html):
    # Prepare the saved appearance while the profile request is in flight.
    stylesheet = b'<link rel="stylesheet" href="style.css" />'
    theme_scripts = [b'<script src="' + name + b'"></script>' for name in
                     (b'theme-policy.js', b'theme-data.js', b'theme-manager.js',
                      b'wallpaper-media-cache.js', b'wallpaper-library.js', b'personal-wallpaper.js')]
    if html.count(stylesheet) != 1 or any(html.count(tag) != 1 for tag in theme_scripts):
        raise ValueError('Unexpected Home appearance bootstrap')
    for tag in theme_scripts:
        html = html.replace(tag, b'')
    appearance = (b'\n'.join(theme_scripts) +
                  b'\n<script>ThemeManager.preloadBundledAppearance().catch(function () {});'
                  b'PersonalWallpaper.prefetch();</script>\n')
    return html.replace(stylesheet, appearance + stylesheet)


def configure_root_window(files):
    manifest = json.loads(files['appinfo.json'])
    manifest.update(defaultWindowType='popup', transparent=True, handlesRelaunch=True, keepAlive=True)
    files['appinfo.json'] = encoded(manifest)
    files['root-window.js'] = (HERE / 'root-window.js').read_bytes()
    html = files['index.html']
    if html.count(b'<html lang="en">') != 1 or html.count(b'<body>') != 1 or html.count(b'</head>') != 1:
        raise ValueError('Unexpected Root Home document')
    html = prefetch_bundled_appearance(html)
    files['index.html'] = (html.replace(b'<html lang="en">', b'<html lang="en" data-home-presentation="closed">')
                           .replace(b'<body>', b'<body data-home-presentation="closed">')
                           .replace(b'</head>', b'<style>body[data-home-presentation="overlay"] #ctvWallpaper{display:none!important}</style>'
                                    b'<script src="root-window.js"></script></head>'))
    entry = b'window.HomePresentationController = null;'
    if files['app.js'].count(entry) != 1:
        raise ValueError('Root Home entry marker changed')
    files['app.js'] = files['app.js'].replace(b'window.NoRootHomeWindow', b'window.RootHomeWindow').replace(
        entry, entry + b'\n  window.RootHomeWindow = window.installRootWindow(callLuna, cancelHold);')
    # Only the user's grid/top Back may need to recover a loading cover.
    # App launches still dismiss by revision and must never open LG Home.
    back = b'if (!event.repeat) window.RootHomeWindow.dismiss(undefined, true);'
    if files['app.js'].count(back) != 1:
        raise ValueError('Root Home Back marker changed')
    files['app.js'] = files['app.js'].replace(back, b'if (!event.repeat) window.RootHomeWindow.back();')
    # A queued click or hold timer can run after the resident window closes.
    for action in (b'function activateTile(item) {', b'function beginMoving(item) {'):
        if files['app.js'].count(action) != 1:
            raise ValueError('Root Home tile action marker changed')
        files['app.js'] = files['app.js'].replace(
            action, action + b'\n    if (!window.RootHomeWindow.acceptsInput()) return;')
    refused = b'else if (homeWindow) homeWindow.launchFailed(launchToken);'
    if files['app.js'].count(refused) != 1:
        raise ValueError('Root Home launch failure marker changed')
    files['app.js'] = files['app.js'].replace(
        refused, b'else if (homeWindow && !homeWindow.launchFailed(launchToken)) return;')
    relaunch = (b"document.addEventListener('webOSRelaunch', function () {\n"
                b"    cancelGridWheel();\n"
                b"    restoreFocus();\n  });")
    if files['app.js'].count(relaunch) != 1:
        raise ValueError('Root Home focus marker changed')
    files['app.js'] = files['app.js'].replace(
        relaunch, b"document.addEventListener('webOSRelaunch', function (event) {\n"
                  b"    cancelGridWheel();\n"
                  b"    if (!window.RootHomeWindow.retainFocus(event)) restoreFocus();\n  });")
    settings = b'window.RootHomeWindow.settings(window.RenewalPanel.isOpen());'
    if files['app.js'].count(settings) != 1:
        raise ValueError('Root Home settings marker changed')
    files['app.js'] = files['app.js'].replace(settings, b'window.RootHomeWindow.settings(open);')
    add_ready_event(files)


def limit_root_screensaver(files):
    entry = b'function localContext(allowSettings) {'
    if files['screensaver-settings.js'].count(entry) != 1:
        raise ValueError('Root screensaver context marker changed')
    files['screensaver-settings.js'] = files['screensaver-settings.js'].replace(
        entry, entry + b'\n    if (window.RootHomeWindow && !window.RootHomeWindow.full()) return false;')


def encoded(value):
    return (json.dumps(value, indent=2) + '\n').encode()


def without_ribbon_video(files):
    catalog = json.loads(files['builtin-themes.json'])
    entry = next(t for t in catalog['themes'] if t['id'] == 'builtin:ribbon')
    path = entry['url']
    theme = json.loads(files[path])
    inventory = json.loads(files['builtin-theme-files.json'])
    for variant in theme.pop('wallpaperVideo')['variants']:
        video = str(PurePosixPath(path).parent / variant['path'])
        if hashlib.sha256(files.pop(video)).hexdigest() != variant['sha256']:
            raise ValueError('Ribbon video digest mismatch')
        inventory.remove(video)
    theme['requires']['capabilities'].remove('video-wallpaper-v1')
    files[path] = encoded(theme)
    entry['digest'] = hashlib.sha256(files[path]).hexdigest()
    files['builtin-themes.json'] = encoded(catalog)
    files['builtin-theme-files.json'] = encoded(inventory)


def compatibility_files(shared, version):
    """Inert wire-3 receipt for reference packages. Never launch a renderer."""
    files = shared.copy()
    info = json.loads(files['appinfo.json'])
    info.update(id='com.cleanyourtv.root.ribbon.popup', version=version, title='Root Ribbon',
                visible=False, defaultWindowType='popup', transparent=True,
                handlesRelaunch=True, keepAlive=True)
    info.pop('appCategory', None)
    files['appinfo.json'] = encoded(info)
    del files['root-profile.js']
    without_ribbon_video(files)
    files['ribbon-popup.js'] = b'window.close();\n'
    files['index.html'] = (b'<!doctype html><html><head><meta charset="utf-8">'
                           b'<title>Ribbon</title><script src="ribbon-popup.js"></script>'
                           b'</head><body></body></html>\n')
    return files
