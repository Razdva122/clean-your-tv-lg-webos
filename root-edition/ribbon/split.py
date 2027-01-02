"""Build the Root CARD and its independently launchable, service-free Overlay."""
import json
from pathlib import Path

from ribbon.package_home import add_ready_event, encoded, prefetch_bundled_appearance

HERE = Path(__file__).resolve().parent
OVERLAY = 'click.cytv.root.overlay'


def once(source, marker, replacement):
    if source.count(marker) != 1:
        raise ValueError('Split Home source contract changed at ' + repr(marker))
    return source.replace(marker, replacement)


def configure(files, *, no_root=False, native=False):
    if native and no_root:
        raise ValueError('Only one Home routing owner is allowed')
    info = json.loads(files['appinfo.json'])
    expected = 'com.gathin.tvhome' if no_root else 'click.cytv.root.home'
    if info['id'] != expected or info['defaultWindowType'] != 'card':
        raise ValueError('Unexpected split CARD identity or window type')
    info.update(handlesRelaunch=True, keepAlive=True)
    files['appinfo.json'] = encoded(info)
    files['app-library.js'] = once(files['app-library.js'], b'var internal = [',
                                   b"var internal = ['click.cytv.root.overlay',")
    for name in ('split-card.js', 'split-routing.js'):
        files[name] = (HERE / name).read_bytes()
    files['split-card.js'] = (HERE / 'split-availability.js').read_bytes() + files['split-card.js']
    if no_root:
        files['split-card.js'] = files['split-card.js'].replace(OVERLAY.encode(), b'click.cytv.overlay')
        files['split-routing.js'] = (HERE / 'helper-routing.js').read_bytes()
        files['app-library.js'] = files['app-library.js'].replace(OVERLAY.encode(), b'click.cytv.overlay')
    elif native:
        # Share the committed-theme and availability state machine with Helper.
        route = (HERE / 'helper-routing.js').read_bytes()
        route = once(route, b'com.gathin.tvhome.renewal/setSplitRoute',
                     b'click.cytv.root.home.service/enable')
        route = once(route, b'{ ribbon: ribbon }', b'{ splitRoute: ribbon }')
        files['split-routing.js'] = once(route, b'      3000\n', b'      12000\n')
        files['app.js'] = once(files['app.js'],
                               b"""      !document.querySelector('script[src="root-settings.js"]')""", b'      true')
    files['index.html'] = once(prefetch_bundled_appearance(files['index.html']), b'</head>', b"""
    <script src="split-routing.js"></script>
    <script src="split-card.js"></script>
    <style>
      #homeSurface[data-ribbon="true"][data-root-ribbon-preview] {pointer-events:none!important}
      #homeSurface[data-ribbon="true"][data-root-ribbon-delegated] > * {opacity:0!important;pointer-events:none!important}
    </style></head>""")
    entry = b'window.HomePresentationController = null;'
    app = once(files['app.js'], entry, entry + b"""
  window.installSplitAvailability(callLuna, """ + encoded(info['version']).strip() + b", " +
        encoded('CYTV Overlay' if no_root else 'Clean Your TV' if native else 'CYTV Setup').strip() + b""", showToast);
  window.installSplitRouting(callLuna, function () {
    showToast(tr("Couldn't save changes. Please try again."), 6000);
  });
  window.installSplitCard(callLuna, function () {
    return window.splitSnapshot(orderedApps(), library.showAddApp(), inputSources ? inputSources.list() : [], tiles);
  }, editRibbonTile, function () {
    return !!(moveState || pickerOpen || tileEditMode || undoState || previewDialogOpen() ||
      focusZone === 'inputs' || (window.RenewalPanel && window.RenewalPanel.isOpen()));
  }, focusRibbonTile, orderedApps);""")
    # Keep Back inside editors and submenus. On the main grid and shortcuts
    # leave it to webOS, including while the preview is visible.
    start = app.index(b'    if (\n      window.NoRootHomeWindow &&')
    end = app.index(b'    if (tileEditMode && (key === KEY_BACK', start)
    app = app[:start] + app[end:]
    if app.count(b'} else if (key !== KEY_BACK) {') != 2:
        raise ValueError('Unexpected grid/shortcut navigation')
    app = app.replace(b'} else if (key !== KEY_BACK) {', b'} else {')
    for key in (b'keydown', b'keyup'):
        marker = b"document.addEventListener('" + key + b"', function (event) {"
        app = once(app, marker, marker + b'\n    if (window.SplitCard.presenting()) return;')
    app = once(app, b"""    if (window.NoRootHomeWindow && window.RenewalPanel)
      window.NoRootHomeWindow.settings(window.RenewalPanel.isOpen());""", b'    window.SplitCard.refresh();')
    # Launch LG settings directly. Keep the firmware-specific network targets
    # and retry only an explicit refusal, with no popup dismissal or recovery.
    begin = app.index(b'    // Keep every fallback bound to the No-root popup')
    end = app.index(b'    attempt(0);', begin)
    app = app[:begin] + b"""    function attempt(index) {
      callLuna('luna://com.webos.applicationManager/launch', candidates[index], function (reply) {
        if (reply && reply.returnValue === true) return;
        if (reply && reply.returnValue === false && !reply.bridgeTimeout && index + 1 < candidates.length)
          return attempt(index + 1);
        showToast(tr("Can't open {app}", { app: tr('Network settings') }));
      }, 5000);
    }
""" + app[end:]
    app = once(app, b'            applyInstalledApps(request, apps, installedIds, token);',
               b'            applyInstalledApps(request, apps, installedIds, token);\n            window.SplitCard.catalogChanged();')
    # The reference installer still uses a window controller. CARD delegates
    # foreground changes to SAM and must not inherit that controller's callbacks.
    for marker in (b'    var launchToken = homeWindow && homeWindow.beginLaunch();\n',
                   b'        if (homeWindow && n.returnValue === true)\n'
                   b'          homeWindow.dismiss(launchToken);\n'
                   b'        else if (homeWindow) homeWindow.launchFailed(launchToken);\n',
                   b'      (!homeWindow || homeWindow.acceptsInput()) &&\n',
                   b'      (homeWindow && !homeWindow.acceptsInput()) ||\n'):
        app = once(app, marker, b'')
    app = app.replace(b'    var homeWindow = window.NoRootHomeWindow;\n', b'')
    if no_root:
        for name, markers in {
            'helper-control.js': (
                b'            if (pair && window.NoRootHomeWindow)\n              window.NoRootHomeWindow.dismiss();\n',
                b'      var home = window.NoRootHomeWindow;\n'
                b'      var history = home && home.focusHistory && home.focusHistory();\n'
                b'      if (history && history.length) diagnostic.home_focus = history;\n'),
            'renewal-panel.js': (
                b'      var homeWindow = window.NoRootHomeWindow,\n        launch = homeWindow && homeWindow.token();\n',
                b'          // LG Home may launch underneath a focused popup. Remove our window\n'
                b'          // only after Helper acknowledges the visit.\n'
                b'          if (homeWindow) homeWindow.dismissAfterLaunch(launch, true);\n')
        }.items():
            for marker in markers:
                files[name] = once(files[name], marker, b'')
    files['app.js'] = app
    add_ready_event(files)
    wallpaper = once(files['wallpaper.js'], b"owner === 'decoder-context'",
                     b"owner === 'decoder-context' || owner === 'split-card'")
    files['wallpaper.js'] = once(wallpaper, b"suspend('window-focus');",
        b"if (!root.SplitCard || !root.SplitCard.presenting()) suspend('window-focus');")


def overlay_files(files, *, no_root=False):
    info = json.loads(files['appinfo.json'])
    info.update(id=OVERLAY, title='Clean Your TV Overlay', visible=False,
                defaultWindowType='overlay', transparent=True, bgColor='transparent',
                requiredACG=['application.launcher'])
    overlay = {name: files[name] for name in ('apps.js', 'config.js', 'app-library.js')}
    # Keep the existing Root updater resource names. The companion manifest
    # stores distinct bytes under its own directory when artwork differs.
    icons = HERE.parents[1] / 'assets' / 'icons'
    overlay[info['icon']] = (icons / 'overlay.png').read_bytes()
    overlay[info['largeIcon']] = (icons / 'overlay-large.png').read_bytes()
    overlay['appinfo.json'] = encoded(info)
    overlay['index.html'] = (HERE / 'split-overlay.html').read_bytes()
    for name in ('split-overlay.css', 'split-overlay.js'):
        overlay[name] = (HERE / name).read_bytes()
    overlay['split-overlay.js'] = once(overlay['split-overlay.js'], b'cytv.split.layout.v2',
                                       b'cytv.split.layout.v2.' + info['version'].encode('ascii'))
    if no_root:
        info.update(id='click.cytv.overlay')
        overlay['appinfo.json'] = encoded(info)
        overlay['split-overlay.js'] = (overlay['split-overlay.js']
            .replace(OVERLAY.encode(), b'click.cytv.overlay')
            .replace(b'click.cytv.root.home', b'click.cytv.home'))
    return overlay
