!(function () {
  'use strict';

  function tr(text, params) {
    return window.HomeI18n
      ? HomeI18n.t(text, params)
      : text.replace(/\{(\w+)\}/g, function (m, k) {
          return params && params[k] !== undefined ? params[k] : m;
        });
  }
  function sceneRect(element) {
    return window.HomeViewport
      ? HomeViewport.rect(element)
      : element.getBoundingClientRect();
  }
  function ht(markup) {
    return window.HomeI18n ? HomeI18n.html(markup) : markup;
  }
  // Limit costly repaints to the affected webOS 3.x application host.
  if (
    (window.PalmSystem || window.webOSSystem) &&
    window.navigator &&
    /\bWeb0S\b.*\bChrome\/38\..*\bWebAppManager\b/.test(
      window.navigator.userAgent
    )
  )
    document.documentElement.classList.add('ctv-light-effects');
  window.RootLauncherRendered = false;
  // Shared layout, focus and remote-control state.
  var layoutState = window.HomeLayout
    ? HomeLayout.create(
        localStorage,
        CONFIG,
        window.RootProfileData || window.HomeData
      )
    : null;
  window.HomeLayoutState = layoutState;
  var GRID_LEFT = 112,
    GRID_WIDTH = 1696,
    FOCUS_SCALE = 1.1,
    FOCUS_PADDING = 12,
    ROW_GAP = 90,
    DOCK_PADDING = 28,
    DOCK_TOP = 680,
    columnCount = Math.max(1, Math.min(8, CONFIG.columns || 5)),
    columnWidth,
    CARD_WIDTH,
    CARD_HEIGHT,
    DOCK_HEIGHT,
    TILE_BASE = DOCK_TOP + DOCK_PADDING,
    HERO_OFFSET = 176,
    layoutPreset = 'dock-grid',
    layoutGeometry,
    ribbonStart = 0,
    ribbonWheelTime = 0;
  function updateGeometry(columns, preset, ribbon) {
    layoutPreset = preset || 'dock-grid';
    ribbonStart = 0;
    layoutGeometry = HomeLayout.geometry(
      layoutPreset,
      columns,
      ribbon,
      window.HomeWeather ? HomeWeather.reservation() : null
    );
    columnCount = columns;
    GRID_LEFT = layoutGeometry.left;
    GRID_WIDTH = layoutGeometry.width;
    columnWidth = layoutGeometry.columnWidth;
    CARD_WIDTH = layoutGeometry.cardWidth;
    CARD_HEIGHT = layoutGeometry.cardHeight;
    DOCK_TOP = layoutGeometry.dockTop;
    DOCK_PADDING = layoutGeometry.padding;
    TILE_BASE = layoutGeometry.top;
    ROW_GAP = layoutGeometry.rowGap;
    DOCK_HEIGHT = CARD_HEIGHT + DOCK_PADDING * 2;
    document
      .getElementById('homeSurface')
      .setAttribute('data-layout', layoutPreset);
    if (layoutGeometry.ribbon)
      document
        .getElementById('homeSurface')
        .setAttribute('data-ribbon', 'true');
    else document.getElementById('homeSurface').removeAttribute('data-ribbon');
    document
      .getElementById('homeSurface')
      .classList.toggle(
        'ctv-channel-multi',
        layoutPreset === 'channel-list' && columns > 1
      );
    document
      .getElementById('homeSurface')
      .classList.toggle(
        'ctv-channel-compact',
        layoutPreset === 'channel-list' && columns >= 5
      );
  }
  updateGeometry(columnCount);
  var toastTimer,
    KEY_OK = 13,
    KEY_BACK = 461,
    greetings = [
      [5, tr('Good night')],
      [12, tr('Good morning')],
      [17, tr('Good afternoon')],
      [22, tr('Good evening')],
      [24, tr('Good night')]
    ],
    weekdays = [
      'Sunday',
      'Monday',
      'Tuesday',
      'Wednesday',
      'Thursday',
      'Friday',
      'Saturday'
    ],
    months = [
      'January',
      'February',
      'March',
      'April',
      'May',
      'June',
      'July',
      'August',
      'September',
      'October',
      'November',
      'December'
    ],
    getElement = function (e) {
      return document.getElementById(e);
    },
    stage = getElement('stage'),
    tilesContainer = getElement('tiles'),
    header = document.querySelector('header'),
    focusGlass = getElement('glass'),
    heroTitle = getElement('hero'),
    ambientLayers = [getElement('ambientA'), getElement('ambientB')],
    ambientIndex = 0,
    ambientColor = null,
    ambientTimer = null,
    ambientBake = null,
    // Focus rest before the glow changes: longer than a browsing cadence of presses, so
    // the crossfade and bake never land on the next press (measured on an LG G1).
    AMBIENT_SETTLE = 800,
    // style.css's 600 ms .ambient fade plus a few frames, before the glow is baked.
    AMBIENT_FADE = 650,
    AMBIENT_BAKED = '#ambientBase{',
    topButtons = [
      getElement('btnInputs'),
      getElement('btnWifi'),
      getElement('btnSettings')
    ],
    inputsPanel = getElement('inputsPanel'),
    tiles = [],
    tileIconsReady = false,
    focusZone = 'grid',
    focusedTile = 0,
    focusedTopButton = 0,
    focusedInput = 0,
    inputRows = [],
    scrollOffset = 0,
    heroVisible = false,
    channelArtwork = null,
    focusGlassVisible = false,
    moveState = null,
    activeBridges = [];
  // Classic Inputs shelf: one row of TV sources between the header and the dock.
  // Whole 1080p pixels throughout: UHD panels upscale the graphics plane exactly 2x.
  var SHELF_TOP = 236,
    SHELF_WINDOW_TOP = 28,
    SHELF_TILE_WIDTH = 288,
    SHELF_TILE_HEIGHT = 162,
    // The focused tile grows instead of scaling, so its text stays sharp; its
    // 10px-framed picture is exactly 384x216.
    SHELF_FOCUS_WIDTH = 404,
    SHELF_FOCUS_HEIGHT = 236,
    SHELF_GAP = 24,
    SHELF_INSET = 16,
    // style.css's .input-tile transitions without transform; held while a FLIP is inverted.
    SHELF_FADES = 'background 160ms ease, opacity 200ms ease',
    INPUT_ICONS = {
      hdmi: 'M18,7V4c0,-1.1 -0.9,-2 -2,-2H8C6.9,2 6,2.9 6,4v3H5v6l3,6v3h8v-3l3,-6V7H18zM8,4h8v3h-2V5h-1v2h-2V5h-1v2H8V4z',
      tv: 'M21,6h-7.59l3.29,-3.29L16,2l-4,4l-4,-4l-0.71,0.71L10.59,6H3c-1.1,0 -2,0.89 -2,2v12c0,1.1 0.9,2 2,2h18c1.1,0 2,-0.89 2,-2V8C23,6.89 22.1,6 21,6zM21,20H3V8h18V20zM9,10v8l7,-4L9,10z',
      game: 'M15,7.5V2H9v5.5l3,3 3,-3zM7.5,9H2v6h5.5l3,-3 -3,-3zM9,16.5V22h6v-5.5l-3,-3 -3,3zM16.5,9l-3,3 3,3H22V9h-5.5z',
      stream:
        'M21,3H3c-1.1,0 -2,0.9 -2,2v3h2V5h18v14h-7v2h7c1.1,0 2,-0.9 2,-2V5c0,-1.1 -0.9,-2 -2,-2zM1,18v3h3c0,-1.66 -1.34,-3 -3,-3zM1,14v2c2.76,0 5,2.24 5,5h2c0,-3.87 -3.13,-7 -7,-7zM1,10v2c4.97,0 9,4.03 9,9h2c0,-6.08 -4.93,-11 -11,-11z',
      pc: 'M20,18c1.1,0 1.99,-0.9 1.99,-2L22,6c0,-1.1 -0.9,-2 -2,-2H4c-1.1,0 -2,0.9 -2,2v10c0,1.1 0.9,2 2,2H0v2h24v-2h-4zM4,6h16v10H4V6z'
    },
    inputSources = window.InputSources
      ? InputSources.create({
          root: !!document.querySelector('script[src="root-settings.js"]'),
          inventory: function () {
            return window.TV_APPS && TV_APPS.inputs;
          },
          call: callLuna
        })
      : null,
    shelf = getElement('inputShelf'),
    shelfTrack = getElement('inputShelfTrack'),
    shelfTiles = [],
    focusedShelf = 0,
    shelfOffset = 0,
    shelfLayout = null,
    // An input launch can select its shelf tile on the next Home return.
    returnInput = null,
    // Cleared while a system overlay or another app holds window focus.
    windowFocused = true,
    homeWasHidden = HomePageVisibility.isHidden(),
    inputPreview = window.InputPreview
      ? InputPreview.create({
          onclaim: function () {
            if (window.HomeWallpaper) HomeWallpaper.suspend('input-preview');
          },
          onrelease: function () {
            if (window.HomeWallpaper) HomeWallpaper.resume('input-preview');
          },
          createMedia: function (uri) {
            return window.PREVIEW_INPUT_MEDIA
              ? window.PREVIEW_INPUT_MEDIA(uri)
              : InputPreview.createVideo(uri);
          },
          // The CARD owns the screen; preview still respects visibility and modal ownership.
          enabled: function () {
            return (
              layoutPreset === 'dock-grid' &&
              !HomePageVisibility.isHidden() &&
              windowFocused &&
              !previewDialogOpen() &&
              window.HomeInputShelf.enabled() &&
              window.HomeInputShelf.previewEnabled()
            );
          },
          mount: function (media, input) {
            var tile = shelfTiles[focusedShelf];
            if (!tile || tile.input.appId !== input.appId) return false;
            media.className = 'input-preview ctv-input-preview';
            tile.el.insertBefore(media, tile.el.firstChild);
            return true;
          },
          onchange: function (input) {
            shelfTiles.forEach(function (tile) {
              setPartState(
                tile.el,
                'previewing',
                !!input && tile.input.appId === input.appId
              );
            });
          }
        })
      : null;
  // Retain service bridges until their replies arrive; subscriptions stay alive.
  function callLuna(uri, params, callback, timeout) {
    var bridge,
      timer,
      done = false;
    function finish(result) {
      if (done) return;
      var subscribed = params && params.subscribe;
      if (!subscribed || !result || result.returnValue === false) {
        done = true;
        clearTimeout(timer);
        var index = activeBridges.indexOf(bridge);
        if (index >= 0) activeBridges.splice(index, 1);
        if ((timeout || subscribed) && bridge)
          try {
            bridge.cancel();
          } catch (_) {}
      }
      callback && callback(result);
    }
    try {
      bridge = new PalmServiceBridge();
      bridge.onservicecallback = function (e) {
        var i;
        try {
          i = JSON.parse(e);
        } catch (e) {
          i = {
            returnValue: false
          };
        }
        finish(i);
      };
      activeBridges.push(bridge);
      if (timeout)
        timer = setTimeout(function () {
          finish({ returnValue: false, bridgeTimeout: true });
        }, timeout);
      bridge.call(uri, JSON.stringify(params || {}));
    } catch (e) {
      finish({
        returnValue: false,
        errorText: String(e)
      });
    }
  }
  // Canonical Home owns one persistent CARD and has no transient controller.
  window.HomePresentationController = null;
  function recordTileLaunch(appId) {
    try {
      library.recordLaunch(appId);
    } catch (_) {
      // Launch still succeeds if local preferences cannot be written.
    }
  }
  function launchApp(appId, title, params, fromTile) {
    var homeWindow = window.NoRootHomeWindow;
    var launchToken = homeWindow && homeWindow.beginLaunch();
    callLuna(
      'luna://com.webos.applicationManager/launch',
      {
        id: appId,
        params: params || {}
      },
      function (n) {
        if (window.RibbonPopup && n.returnValue === true)
          window.RibbonPopup.hide();
        if (fromTile && n.returnValue === true) recordTileLaunch(appId);
        if (homeWindow && n.returnValue === true)
          homeWindow.dismiss(launchToken);
        else if (homeWindow) homeWindow.launchFailed(launchToken);
        false === n.returnValue &&
          showToast(
            tr("Can't open {app}", {
              app: title || appId
            })
          );
      }
    );
  }
  function showToast(message, duration) {
    var toast = getElement('toast');
    toast.textContent = message;
    toast.classList.add('shown');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toast.classList.remove('shown');
    }, duration || 2200);
  }
  function openNetworkSettings() {
    var candidates = [
      { id: 'com.webos.app.firstuse-overlay', params: { target: 'network' } },
      { id: 'com.palm.app.settings', params: { target: 'network' } },
      { id: 'com.palm.app.settings', params: {} }
    ];
    // Keep every fallback bound to the No-root popup that received OK.
    var homeWindow = !window.ROOT_VERSION && window.NoRootHomeWindow;
    if (homeWindow && !homeWindow.acceptsInput()) return;
    var launch = homeWindow && homeWindow.beginLaunch();
    function attempt(index) {
      callLuna(
        'luna://com.webos.applicationManager/launch',
        candidates[index],
        function (reply) {
          if (reply && reply.returnValue === true) {
            if (homeWindow) homeWindow.dismissAfterLaunch(launch);
            return;
          }
          if (
            homeWindow &&
            (!homeWindow.acceptsInput() ||
              homeWindow.token().activation !== launch.activation)
          )
            return;
          // A timeout may mean LG has already opened the requested panel.
          if (
            reply &&
            reply.returnValue === false &&
            !reply.bridgeTimeout &&
            index + 1 < candidates.length
          )
            return attempt(index + 1);
          if (homeWindow) homeWindow.launchFailed(launch);
          showToast(tr("Can't open {app}", { app: tr('Network settings') }));
        },
        homeWindow ? 5000 : 0
      );
    }
    attempt(0);
  }
  // App editing uses the existing grid positions and focus highlight.
  var library, hideButton, editHint, picker;
  var pickerOpen = false,
    pickerGeneration = 0,
    inventoryRefreshPending = false,
    inputTilesDirty = false,
    initialInputFocus = null;
  var hideSelected = false,
    undoState = null,
    tileEditMode = false,
    undoBar,
    undoButton,
    pointerTimer = null,
    pointerNavigation = true,
    pointerX,
    pointerY,
    suppressClick = false,
    // Held arrows repeat; taps glide the rows, held runs stay immediate.
    lastKeyRepeat = false,
    lastArrow = 0,
    lastArrowAt = 0,
    // Some remote paths send a held key as keydown/keyup pairs without `repeat`; presses
    // of the same arrow this close together count as held.
    REPEAT_GAP = 150,
    scrollGlideTimer = null,
    gridWheelScrollTimer = null,
    gridWheelFrame = null,
    gridWheelTarget = null,
    gridWheelDelta = 0,
    gridWheelAt = -Infinity,
    gridWheelPointer = null,
    gridWheelMotionUntil = 0,
    gridWheelReducedMotion =
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)'),
    gridWheelHandoffPoint = null,
    gridWheelHandoffTile = null,
    gridScrollTile = 0,
    edgeBumpTimer = null;
  // A scrolling list can cross a stationary cursor and generate mouseover.
  // Remote input owns focus until the pointer actually moves or is clicked.
  function pointerInput(event) {
    if (event.type === 'mousemove') {
      if (
        HomePageVisibility.isHidden() ||
        (!pointerNavigation &&
          event.clientX === pointerX &&
          event.clientY === pointerY)
      )
        return;
      updateGridWheelHandoff(event);
      if (
        gridWheelPointer &&
        Math.abs(event.clientX - gridWheelPointer.x) < 8 &&
        Math.abs(event.clientY - gridWheelPointer.y) < 8
      )
        return;
      gridWheelPointer = null;
    } else cancelGridWheel();
    pointerX = event.clientX;
    pointerY = event.clientY;
    initialInputFocus = null;
    pointerNavigation = true;
    lastKeyRepeat = false;
    getElement('homeSurface').classList.remove('ctv-remote-navigation');
  }
  document.addEventListener('mousemove', pointerInput, true);
  document.addEventListener(
    'keydown',
    function (event) {
      if ([13, 27, 37, 38, 39, 40, 461].indexOf(event.keyCode) >= 0) {
        cancelGridWheel();
        initialInputFocus = null;
        pointerNavigation = false;
      }
      if ([37, 38, 39, 40].indexOf(event.keyCode) >= 0) {
        // The event's own clock: only ever compared with the previous arrow's.
        var surface = getElement('homeSurface'),
          at = event.timeStamp || Date.now();
        lastKeyRepeat =
          event.repeat === true ||
          (event.keyCode === lastArrow && at - lastArrowAt < REPEAT_GAP);
        lastArrow = event.keyCode;
        lastArrowAt = at;
        surface.classList.add('ctv-remote-navigation');
        // A held arrow cuts any running glide short, even if this step does not scroll.
        if (lastKeyRepeat) {
          clearTimeout(scrollGlideTimer);
          surface.classList.remove('ctv-scroll-glide');
        }
      }
    },
    true
  );
  // Glide and bump belong to the Classic layout, unthemed or with a theme that opts into
  // Classic motion (layout.motion); other layouts and themes stay immediate.
  function classicMotion() {
    var surface = getElement('homeSurface');
    return (
      layoutPreset === 'dock-grid' &&
      (!surface.classList.contains('ctv-theme-active') ||
        surface.classList.contains('ctv-classic-motion'))
    );
  }
  // Remote scrolling: a tap glides to the new row; a held arrow (or a repeat during a
  // glide) jumps straight there, so the list never chases an unfinished scroll.
  function setScroll(offset, fromGridWheel) {
    var surface = getElement('homeSurface'),
      target = 'translateY(' + -offset + 'px)';
    if (
      stage.style.transform !== target &&
      surface.classList.contains('ctv-remote-navigation')
    ) {
      clearTimeout(scrollGlideTimer);
      if (fromGridWheel || lastKeyRepeat || !classicMotion())
        surface.classList.remove('ctv-scroll-glide');
      else {
        surface.classList.add('ctv-scroll-glide');
        scrollGlideTimer = setTimeout(function () {
          surface.classList.remove('ctv-scroll-glide');
        }, 320);
      }
    }
    if (!fromGridWheel || stage.style.transform !== target) {
      stage.style.webkitTransform = stage.style.transform = target;
      if (window.HomeWeather)
        HomeWeather.setScroll(offset, DOCK_TOP, layoutPreset);
    }
  }
  // A fresh press that cannot move nudges the grid or shelf toward that direction.
  function edgeBump(direction) {
    var surface = getElement('homeSurface');
    if (lastKeyRepeat || moveState || !classicMotion()) return;
    clearTimeout(edgeBumpTimer);
    [
      'ctv-edge-bump',
      'bump-down',
      'bump-left',
      'bump-right',
      'bump-shelf-left',
      'bump-shelf-right'
    ].forEach(function (name) {
      surface.classList.remove(name);
    });
    surface.offsetWidth;
    surface.classList.add('ctv-edge-bump');
    surface.classList.add('bump-' + direction);
    edgeBumpTimer = setTimeout(function () {
      surface.classList.remove('ctv-edge-bump');
      surface.classList.remove('bump-' + direction);
    }, 200);
  }
  document.addEventListener('mousedown', pointerInput, true);
  function bindPointerFocus(element, action) {
    function hover(event) {
      // A moving stage can dispatch mouseover without movement from the user.
      if (
        pointerNavigation &&
        (event.type === 'mousemove' ||
          (gridWheelFrame === null && Date.now() >= gridWheelMotionUntil))
      )
        action();
    }
    element.addEventListener('mouseover', hover);
    element.addEventListener('mousemove', hover);
  }
  function editableTileCount() {
    var last = tiles[tiles.length - 1];
    return tiles.length - (last && last.add ? 1 : 0);
  }
  function setTileEditMode(active) {
    var previous = tileEditMode;
    tileEditMode = active && editableTileCount() > 0;
    if (
      previous !== tileEditMode &&
      library &&
      library.usageSorted() &&
      !moveState
    ) {
      var focused = tiles[focusedTile];
      if (orderTiles(orderedApps())) {
        focusedTile = Math.max(0, tiles.indexOf(focused));
        layoutTiles();
      }
    }
    editHint.hidden = !tileEditMode;
    if (tileEditMode) editHint.textContent = tr('OK Pick up   ·   Back Exit');
  }
  // The canonical Home owns the layout. The service-free popup gets only the
  // visible tiles for this presentation, never the updater profile.
  function ribbonSnapshot() {
    return {
      cards: orderedApps().map(function (app) {
        return app.input
          ? [app.id, app.title, app.input.source]
          : [app.id, app.title];
      }),
      showAddApp: library.showAddApp()
    };
  }
  function saveRibbonOrder(ids, hidden) {
    if (moveState || pickerOpen || undoState) return false;
    try {
      library.save(ids, hidden || library.hidden());
    } catch (_) {
      return false;
    }
    rebuild(tiles[focusedTile] && tiles[focusedTile].app.id);
    return true;
  }
  function hideRibbonTile(id) {
    var order = library.visible().map(function (app) {
      return app.id;
    });
    var index = order.indexOf(id);
    if (index < 0) return null;
    order.splice(index, 1);
    if (!saveRibbonOrder(order, library.hidden().concat(id))) return null;
    // Undo belongs only to the next popup session. Preserve all other hidden
    // cards and reject a restore if another editor changed the manual order.
    return function () {
      var hidden = library.hidden();
      var current = library.visible().map(function (app) {
        return app.id;
      });
      if (
        hidden.indexOf(id) < 0 ||
        JSON.stringify(current) !== JSON.stringify(order)
      )
        return false;
      current.splice(index, 0, id);
      return saveRibbonOrder(
        current,
        hidden.filter(function (appId) {
          return appId !== id;
        })
      );
    };
  }
  function focusRibbonTile(id, slot) {
    for (var i = 0; i < tiles.length; i++) {
      if (!tiles[i].add && tiles[i].app.id === id) {
        pointerNavigation = false;
        if (slot >= 0 && slot < Math.min(tiles.length, columnCount))
          ribbonStart = (i - slot + tiles.length) % tiles.length;
        focusTile(i, true);
        return tiles[i];
      }
    }
  }
  function editRibbonTile(id, slot) {
    if (id === null) return openPicker();
    var tile = focusRibbonTile(id, slot);
    if (tile) beginMoving(tile);
  }
  function screenIds() {
    return tiles
      .filter(function (item) {
        return !item.add;
      })
      .map(function (item) {
        return item.app.id;
      });
  }
  function saveScreen(hidden) {
    try {
      library.save(screenIds(), hidden || library.hidden());
      return true;
    } catch (error) {
      showToast(tr("Couldn't save changes. Please try again."));
      return false;
    }
  }
  function orderedApps() {
    if (window.RibbonPopup && window.RibbonPopup.layout)
      return window.RibbonPopup.cards(library);
    return tileEditMode
      ? library.visible()
      : library.ordered(layoutGeometry.dock ? columnCount : 0);
  }
  function orderTiles(apps) {
    var previous = tiles.slice();
    var focused = previous[focusedTile];
    var positions = Object.create(null);
    apps.forEach(function (app, index) {
      positions[app.id] = index;
    });
    tiles.sort(function (a, b) {
      if (a.add || b.add) return Number(!!a.add) - Number(!!b.add);
      var left = positions[a.app.id],
        right = positions[b.app.id];
      return (
        (left === undefined ? apps.length : left) -
        (right === undefined ? apps.length : right)
      );
    });
    focusedTile = Math.max(0, tiles.indexOf(focused));
    return tiles.some(function (item, index) {
      return item !== previous[index];
    });
  }
  function rebuild(focusId) {
    cancelGridWheel();
    inventoryRefreshPending = false;
    inputTilesDirty = false;
    var fragment = document.createDocumentFragment();
    tiles = orderedApps().map(createTile);
    tiles.forEach(function (tile) {
      fragment.appendChild(tile.el);
    });
    if (tileEditMode && !tiles.length) setTileEditMode(false);
    if (
      window.RibbonPopup && window.RibbonPopup.layout
        ? window.RibbonPopup.layout.showAddApp
        : library.showAddApp()
    ) {
      var el = document.createElement('div');
      el.className = 'item add-app ctv-tile';
      el.setAttribute('role', 'button');
      el.setAttribute('aria-label', tr('Add app'));
      el.innerHTML = ht(
        '<div class="card ctv-card"><svg class="ctv-icon" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 10v28M10 24h28"/></svg></div><div class="name ctv-label">Add app</div>'
      );
      var item = {
        add: true,
        app: {
          title: tr('Add app')
        },
        el: el,
        card: el.firstElementChild,
        color: [100, 110, 125]
      };
      bindPointerFocus(el, function () {
        if (
          !moveState &&
          !tileEditMode &&
          !pickerOpen &&
          !undoState &&
          (focusZone !== 'grid' || tiles[focusedTile] !== item)
        ) {
          focusHoveredTile(tiles.length - 1);
        }
      });
      el.addEventListener('click', function () {
        if (!moveState && !tileEditMode) {
          openPicker();
        }
      });
      fragment.appendChild(el);
      tiles.push(item);
    }
    tilesContainer.innerHTML = '';
    tilesContainer.appendChild(fragment);
    layoutTiles();
    tiles.forEach(function (tile) {
      tile.el.classList.add('shown');
    });
    focusZone = 'none';
    var nextFocus = 0;
    for (var i = 0; i < tiles.length; i++) {
      if (focusId && tiles[i].app.id === focusId) {
        nextFocus = i;
        break;
      }
    }
    focusTile(nextFocus);
  }
  function activateTile(item) {
    if (item.add) {
      openPicker();
    } else if (item.app.input) {
      var input =
        library.input(item.app.id) || (window.RibbonPopup && item.app.input);
      if (input) launchApp(input.appId, input.label);
    } else if (item.app.id === 'airplay') {
      callLuna(
        'luna://airplay.service/showAirplayPage',
        {},
        function (result) {
          if (!result || !result.returnValue) {
            launchApp(item.app.id, item.app.title, null, true);
          } else if (result.returnValue === true) {
            recordTileLaunch(item.app.id);
          }
        },
        5000
      );
    } else {
      launchApp(item.app.id, item.app.title, null, true);
    }
  }
  function cancelTileHold() {
    clearTimeout(okHoldTimer);
    okHoldTimer = null;
    okTile = null;
    clearPressed();
  }
  function cancelHold() {
    cancelTileHold();
    clearTimeout(pointerTimer);
    pointerTimer = null;
    okPressed = false;
  }
  function clearRibbonEditor() {
    if (moveState) {
      var arrows = moveState.item.el.querySelectorAll('.ribbon-edit-arrow');
      for (var i = 0; i < arrows.length; i++)
        arrows[i].parentNode.removeChild(arrows[i]);
    }
    document.body.classList.remove('ribbon-editing');
    if (hideButton.parentNode !== document.body)
      document.body.appendChild(hideButton);
    hideButton.style.left = '';
    hideButton.style.top = '';
    hideButton.style.webkitTransition = hideButton.style.transition = '';
    editHint.style.top = '';
  }
  function positionRibbonEditor() {
    if (!moveState || !layoutGeometry.ribbon) return;
    var ribbon = layoutGeometry.ribbon,
      item = moveState.item,
      scene = getElement('homeSurface');
    // Keep the control in logical scene coordinates at every graphics resolution.
    if (hideButton.parentNode !== scene) scene.appendChild(hideButton);
    if (!item.el.querySelector('.ribbon-edit-arrow')) {
      ['left', 'right'].forEach(function (side) {
        var arrow = document.createElement('span');
        arrow.className = 'ribbon-edit-arrow ribbon-edit-' + side;
        arrow.setAttribute('aria-hidden', 'true');
        arrow.innerHTML =
          '<svg viewBox="0 0 24 40" aria-hidden="true"><path d="' +
          (side === 'left' ? 'M16 4L6 20l10 16' : 'M8 4l10 16L8 36') +
          '"/></svg>';
        arrow.style.top = -(ribbon.focusLift + 32) / 2 - 20 + 'px';
        arrow.style.webkitTransform = arrow.style.transform =
          'skewX(' + -ribbon.skewDeg + 'deg)';
        item.el.appendChild(arrow);
      });
    }
    hideButton.style.webkitTransition = hideButton.style.transition =
      item.el.style.transition;
    var slant =
      -(ribbon.cardHeight + ribbon.focusLift + 32) *
      Math.tan((ribbon.skewDeg * Math.PI) / 180);
    hideButton.style.left =
      tileLeft(focusedTile) + CARD_WIDTH / 2 + slant + 'px';
    hideButton.style.top = TILE_BASE - ribbon.focusLift - 96 + 'px';
    editHint.style.top = TILE_BASE - ribbon.focusLift - 178 + 'px';
  }
  function beginMoving(item) {
    clearPressed();
    if (!item || item.add || moveState || pickerOpen || undoState) {
      return;
    }
    if (
      !window.RibbonPopup &&
      library.usageSorted() &&
      orderTiles(library.visible())
    ) {
      layoutTiles();
    }
    moveState = {
      item: item,
      snapshot: tiles.slice()
    };
    setPartState(item.el, 'moving', true);
    document.body.classList.add('editing');
    document.body.classList.toggle('ribbon-editing', !!layoutGeometry.ribbon);
    if (!layoutGeometry.ribbon)
      editHint.textContent = tr(
        '← ↑ ↓ → Move   ·   OK Place   ·   Back Cancel   ·   ↓ Below last row to hide'
      );
    hideButton.hidden = false;
    editHint.hidden = !!layoutGeometry.ribbon;
    hideButton.classList.remove('focused');
    hideSelected = false;
    focusTile(tiles.indexOf(item));
  }
  function pointerMove(item) {
    if (!moveState || moveState.saving || item.add) {
      return;
    }
    hideSelected = false;
    hideButton.classList.remove('focused');
    moveTile(tiles.indexOf(item));
  }
  function bindHold(item) {
    item.el.addEventListener('mousedown', function (event) {
      if (
        event.button !== 0 ||
        moveState ||
        tileEditMode ||
        pickerOpen ||
        undoState
      ) {
        return;
      }
      focusHoveredTile(tiles.indexOf(item));
      setPressed(item.el, true);
      clearTimeout(pointerTimer);
      suppressClick = false;
      pointerTimer = setTimeout(function () {
        pointerTimer = null;
        suppressClick = true;
        beginMoving(item);
      }, 600);
    });
    item.el.addEventListener('mouseleave', function () {
      clearTimeout(pointerTimer);
      pointerTimer = null;
      setPressed(item.el, false);
    });
    item.el.addEventListener('mouseup', function () {
      setPressed(item.el, false);
    });
  }
  // Engine-only press feedback; not a theme state.
  function setPressed(element, pressed) {
    element && element.classList.toggle('pressed', pressed);
  }
  function clearPressed() {
    var pressed = document.querySelectorAll('.pressed');
    for (var index = 0; index < pressed.length; index++)
      pressed[index].classList.remove('pressed');
  }
  function tileClick(item) {
    // A click from the same OK press must not bypass or finish its hold.
    if (okPressed && focusZone === 'grid' && tiles[focusedTile] === item) {
      return;
    }
    if (suppressClick) {
      suppressClick = false;
      return;
    }
    if (pickerOpen || undoState) {
      return;
    }
    if (moveState) {
      pointerMove(item);
      finishMoving(true);
    } else if (tileEditMode) {
      beginMoving(item);
    } else {
      activateTile(item);
    }
  }
  function selectHide() {
    if (!moveState || moveState.saving) {
      return;
    }
    hideSelected = true;
    hideButton.classList.add('focused');
    hideButton.focus();
  }
  function hideApp() {
    if (!moveState || moveState.saving) {
      return;
    }
    var item = moveState.item,
      snapshot = moveState.snapshot.slice(),
      resumeEdit = tileEditMode;
    if (window.RibbonPopup) {
      var state = moveState;
      var neighbors = snapshot.filter(function (tile) {
        return !tile.add;
      });
      var index = neighbors.indexOf(item);
      var neighbor = neighbors[index + 1] || neighbors[index - 1];
      state.saving = true;
      window.RibbonPopup.saveLayout(
        callLuna,
        { hide: item.app.id },
        function (accepted) {
          if (moveState !== state) return;
          endMoving(false);
          window.RibbonPopup.refresh(
            accepted && neighbor ? neighbor.app.id : item.app.id
          );
          if (accepted) offerUndo({ id: item.app.id });
          else showToast(tr("Couldn't save changes. Please try again."));
        }
      );
      return;
    }
    var oldHidden = library.hidden();
    var previous = tiles.slice();
    tiles = tiles.filter(function (tile) {
      return tile !== item;
    });
    if (!saveScreen(oldHidden.concat(item.app.id))) {
      tiles = previous;
      return;
    }
    clearRibbonEditor();
    moveState = null;
    hideSelected = false;
    setPartState(item.el, 'moving', false);
    document.body.classList.remove('editing');
    hideButton.hidden = true;
    setTileEditMode(false);
    item.el.remove();
    var next = tiles[Math.min(focusedTile, tiles.length - 1)];
    if (library.usageSorted()) orderTiles(orderedApps());
    layoutTiles();
    focusZone = 'none';
    focusTile(tiles.indexOf(next));
    offerUndo({
      ids: snapshot
        .filter(function (tile) {
          return !tile.add;
        })
        .map(function (tile) {
          return tile.app.id;
        }),
      hidden: oldHidden,
      id: item.app.id,
      resumeEdit: resumeEdit
    });
  }
  function offerUndo(state) {
    undoState = state;
    undoBar.hidden = false;
    undoButton.focus();
  }
  function dismissUndo() {
    if (!undoState) {
      return;
    }
    var resumeEdit = !!undoState.resumeEdit;
    undoState = null;
    undoBar.hidden = true;
    setTileEditMode(resumeEdit);
    focusTile(focusedTile);
  }
  function undoHide() {
    if (!undoState || undoState.saving) return;
    var undo = undoState;
    if (window.RibbonPopup) {
      undo.saving = true;
      window.RibbonPopup.saveLayout(
        callLuna,
        { undo: true },
        function (accepted) {
          if (undoState !== undo) return;
          dismissUndo();
          window.RibbonPopup.refresh(undo.id);
          if (!accepted)
            showToast(tr("Couldn't restore app. Please try again."));
        }
      );
      return;
    }
    try {
      library.save(undo.ids, undo.hidden);
      dismissUndo();
      rebuild(undo.id);
      if (undo.resumeEdit && !tileEditMode) setTileEditMode(true);
    } catch (error) {
      showToast(tr("Couldn't restore app. Please try again."));
    }
  }
  function createAppPicker() {
    var dialog = document.createElement('section');
    dialog.id = 'appPicker';
    dialog.className = 'ctv-library';
    dialog.hidden = true;
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-labelledby', 'appPickerTitle');
    dialog.setAttribute('aria-describedby', 'appPickerStatus');
    dialog.innerHTML = ht(
      '<div class="app-picker-card ctv-library-panel">' +
        '<div class="app-picker-heading"><h2 id="appPickerTitle">Add app</h2><span id="appPickerPosition"></span></div>' +
        '<div id="appPickerFilters"><span class="app-picker-key" aria-hidden="true">←</span>' +
        '<button>All</button><button>Hidden</button><button>HDMI inputs</button></div>' +
        '<div id="appPickerStatus" role="status"><p id="appPickerHint"></p><p id="appPickerEmpty"></p></div>' +
        '<div id="appPickerList"></div>' +
        '<div class="app-picker-actions"><button id="appPickerClose" class="ctv-library-close">Back to Home</button>' +
        '<span class="app-picker-key" aria-hidden="true">→</span><button id="appPickerAction"></button></div></div>'
    );
    getElement('homeSurface').appendChild(dialog);
    var filters = Array.prototype.slice.call(
        getElement('appPickerFilters').querySelectorAll('button')
      ),
      position = getElement('appPickerPosition'),
      list = getElement('appPickerList'),
      hint = getElement('appPickerHint'),
      empty = getElement('appPickerEmpty'),
      close = getElement('appPickerClose'),
      action = getElement('appPickerAction'),
      active,
      filter,
      rows,
      groups,
      available,
      remembered,
      selected, // null for single-add, otherwise IDs in the order marked.
      loading,
      warning,
      error;

    function updatePosition(row) {
      remembered[filter] = row && row.dataset.appId;
      position.textContent = rows.length
        ? rows.indexOf(row) + 1 + ' / ' + rows.length
        : '';
    }
    function currentRow() {
      return (
        rows.filter(function (row) {
          return row.dataset.appId === remembered[filter];
        })[0] || rows[0]
      );
    }
    // On older TV engines scrollIntoView ignores the nearest-edge option.
    function reveal(row) {
      if (!row) return;
      var top = row.offsetTop,
        bottom = top + row.offsetHeight;
      if (top < list.scrollTop) list.scrollTop = top;
      else if (bottom > list.scrollTop + list.clientHeight)
        list.scrollTop = bottom - list.clientHeight;
    }
    function updateActions() {
      hint.textContent =
        error ||
        warning ||
        (loading
          ? tr('Checking installed apps…')
          : selected
            ? tr('OK selects or deselects. Back cancels.')
            : rows.length
              ? tr('Choose an app or input to add to Home.')
              : '');
      hint.classList.toggle('notice', !!(warning || error));
      action.textContent = selected
        ? tr('Add ({count})', { count: selected.length })
        : tr('Select multiple');
      action.disabled = selected ? !selected.length : !rows.length;
      close.textContent = selected ? tr('Cancel') : tr('Back to Home');
    }
    function finish(id) {
      pickerOpen = false;
      pickerGeneration++;
      dialog.hidden = true;
      cancelHold();
      selected = null;
      list.innerHTML = '';
      available = groups = rows = active = null;
      rebuild(id || (tiles[focusedTile] && tiles[focusedTile].app.id));
      if (!id && library.showAddApp()) focusTile(tiles.length - 1);
    }
    function save(app) {
      var ids = selected || [app.id];
      var missingIcons = ids.filter(function (id) {
        return !available[id].input && !available[id].icon;
      });
      try {
        if (selected) library.addMany(ids);
        else library.add(app.id);
      } catch (_) {
        error = tr("Couldn't save changes. Please try again.");
        updateActions();
        return;
      }
      finish(ids[0]);
      if (window.ROOT_VERSION && missingIcons.length)
        refreshInstalledApps(missingIcons);
      showToast(
        app
          ? tr('{app} added', { app: app.title })
          : tr('Added to Home ({count})', { count: ids.length })
      );
    }
    function createRow(app, hidden) {
      var button = document.createElement('button');
      button.className = 'app-choice ctv-library-row';
      button.dataset.appId = app.id;
      var icon = document.createElement('img');
      icon.className = 'ctv-icon';
      icon.src = app.input ? inputIcon(app.input) : appIcon(app) || '';
      icon.alt = '';
      icon.onerror = function () {
        icon.style.visibility = 'hidden';
      };
      var title = document.createElement('span');
      title.className = 'ctv-label';
      title.textContent = app.title;
      button.appendChild(icon);
      button.appendChild(title);
      if (hidden || app.input) {
        var detail = document.createElement('span');
        detail.className = 'app-choice-detail';
        detail.textContent = hidden
          ? tr('Hidden from Home')
          : inputDetail(app.input);
        button.appendChild(detail);
      }
      if (selected)
        button.setAttribute(
          'aria-pressed',
          String(selected.indexOf(app.id) >= 0)
        );
      button.onclick = function () {
        if (!pickerOpen || button.parentNode !== list) return;
        if (!selected) return save(app);
        var index = selected.indexOf(app.id);
        if (index < 0) selected.push(app.id);
        else selected.splice(index, 1);
        button.setAttribute('aria-pressed', String(index < 0));
        error = '';
        updateActions();
      };
      return button;
    }
    function refresh() {
      // Reuse the same buttons across groups. Changing a filter should not
      // sort the entire TV catalog or restart hundreds of image loads.
      groups = [[], [], []];
      available = Object.create(null);
      var hidden = library.hidden();
      if (!loading)
        library.available().forEach(function (app) {
          var isHidden = hidden.indexOf(app.id) >= 0;
          var row = createRow(app, isHidden);
          available[app.id] = app;
          groups[0].push(row);
          if (isHidden) groups[1].push(row);
          if (app.input) groups[2].push(row);
        });
      // Reconcile marks against all available items, including other filters.
      if (selected && selected.length) {
        var remaining = selected.filter(function (id) {
          return available[id];
        });
        if (remaining.length !== selected.length) {
          selected = remaining;
          error = tr(
            'Some items are no longer available. Review your selection.'
          );
          if (active === action) active = filters[filter];
        }
      }
      dialog.classList.toggle('long-list', groups[0].length > 3);
      render();
    }
    function render() {
      rows = groups[filter];
      var fragment = document.createDocumentFragment();
      rows.forEach(function (row) {
        fragment.appendChild(row);
      });
      filters.forEach(function (button, index) {
        button.setAttribute('aria-pressed', String(index === filter));
      });
      list.innerHTML = '';
      list.appendChild(fragment);
      list.hidden = !rows.length;
      empty.hidden = loading || !!rows.length;
      empty.textContent = empty.hidden
        ? ''
        : filter === 1
          ? tr('No hidden items to add.')
          : filter === 2
            ? tr('No HDMI inputs to add.')
            : warning
              ? tr('No apps or inputs to add.')
              : tr('All installed apps are already on Home.');
      updateActions();
      var row = currentRow();
      updatePosition(row);
      reveal(row);
      if (active && active.dataset.appId && !available[active.dataset.appId])
        active = filters[filter];
      if (!active || active.dataset.appId || active.disabled)
        active = row || filters[filter];
      active.focus();
    }
    function chooseFilter(index) {
      filter = index;
      active = filters[filter];
      render();
    }
    filters.forEach(function (button, index) {
      button.onclick = function () {
        chooseFilter(index);
      };
    });
    action.onclick = function () {
      if (selected) return save();
      selected = [];
      groups[0].forEach(function (row) {
        row.setAttribute('aria-pressed', 'false');
      });
      updateActions();
      currentRow().focus();
    };
    close.onclick = function () {
      finish();
    };
    dialog.addEventListener(
      'focus',
      function (event) {
        active = event.target;
        setPartState(active, 'focused', true);
        if (active.dataset.appId) updatePosition(active);
      },
      true
    );
    dialog.addEventListener(
      'blur',
      function (event) {
        setPartState(event.target, 'focused', false);
      },
      true
    );
    dialog.addEventListener('mousemove', function (event) {
      if (!pointerNavigation) return;
      var target = event.target;
      while (target !== dialog && target.tagName !== 'BUTTON')
        target = target.parentNode;
      if (target !== dialog && target !== active) target.focus();
    });

    function keyDown(event) {
      var key = event.keyCode,
        tab = filters.indexOf(active),
        row = rows.indexOf(active),
        primary = action.disabled ? close : action;
      if (key === 27 || key === 461) finish();
      else if (key === 13 || key === 32) {
        if (!event.repeat) active.click();
      } else if (key === 9) {
        var buttons = filters.concat(
          rows,
          close,
          action.disabled ? [] : [action]
        );
        buttons[
          (buttons.indexOf(active) +
            (event.shiftKey ? -1 : 1) +
            buttons.length) %
            buttons.length
        ].focus();
      } else if (tab >= 0) {
        if (key === 37 || key === 39)
          chooseFilter(
            (tab + (key === 37 ? -1 : 1) + filters.length) % filters.length
          );
        else if (key === 40) (currentRow() || primary).focus();
      } else if (row >= 0) {
        if (key === 37) filters[filter].focus();
        if (key === 39) primary.focus();
        if (key === 38 || key === 40) {
          var next = rows[row + (key === 38 ? -1 : 1)];
          reveal(next);
          (next || (key === 38 ? filters[filter] : primary)).focus();
        }
      } else {
        if (key === 37) close.focus();
        if (key === 39) primary.focus();
        if (key === 38) (currentRow() || filters[filter]).focus();
      }
    }
    return {
      open: function () {
        filter = 0;
        remembered = [];
        selected = null;
        loading = true;
        error = warning = '';
        active = close;
        // A wide, fading toast can still intercept the next pointer action.
        var toast = getElement('toast');
        toast.classList.remove('shown');
        toast.textContent = '';
        dialog.hidden = false;
        refresh();
      },
      loaded: function (message) {
        loading = false;
        warning = message;
        if (active === close) active = null;
        refresh();
      },
      refresh: function () {
        if (!loading) refresh();
      },
      close: finish,
      keyDown: keyDown
    };
  }
  function openPicker() {
    if (window.RibbonPopup) {
      window.RibbonPopup.openHome(callLuna, { ribbonEdit: null });
      return;
    }
    if (moveState || pickerOpen) {
      return;
    }
    dismissUndo();
    cancelHold();
    pickerOpen = true;
    var generation = ++pickerGeneration,
      request = ++catalogRequest;
    picker.open();
    setFocusZone('picker');
    refreshInputStatus();
    AppLibrary.installed(function (apps, installedIds, token) {
      if (
        !pickerOpen ||
        generation !== pickerGeneration ||
        request < appliedCatalogRequest
      ) {
        return;
      }
      if (apps === null) {
        picker.loaded(
          tr('Showing the saved list. Could not refresh apps from the TV.')
        );
        return;
      }
      try {
        applyInstalledApps(request, apps, installedIds, token);
      } catch (_) {
        picker.loaded(tr("Couldn't save changes. Please try again."));
        return;
      }
      picker.loaded('');
    }, visibleAppIds());
  }
  function visibleAppIds(first) {
    var ids = library
      .visible()
      .filter(function (app) {
        return !app.input;
      })
      .map(function (app) {
        return app.id;
      });
    return first
      ? first.concat(
          ids.filter(function (id) {
            return first.indexOf(id) < 0;
          })
        )
      : ids;
  }
  var inventoryRequests = 0,
    catalogRequest = 0,
    appliedCatalogRequest = 0,
    appliedCatalogToken;
  function applyInstalledApps(request, apps, installedIds, token) {
    library.refresh(
      apps,
      installedIds,
      !document.querySelector('script[src="root-settings.js"]')
    );
    // A cancelled or failed picker lookup must not discard the only usable
    // startup catalog. Only a newer applied result supersedes an older reply.
    if (window.CYTVTwoPackage && apps && apps.length && window.HomeHelper)
      window.HomeHelper.catalogReady();
    appliedCatalogRequest = request;
    appliedCatalogToken = token;
  }
  function canRefreshVisibleCatalog() {
    var homeWindow = window.NoRootHomeWindow;
    return (
      window.RootLauncherRendered === true &&
      windowFocused &&
      !HomePageVisibility.isHidden() &&
      (!homeWindow || homeWindow.acceptsInput()) &&
      focusZone === 'grid' &&
      !tileEditMode &&
      canRefreshInputGrid()
    );
  }
  function refreshVisibleCatalog() {
    if (!inventoryRequests && canRefreshVisibleCatalog())
      refreshInstalledApps(null, true);
  }
  function refreshInstalledApps(first, passive) {
    var generation = pickerGeneration,
      request = ++catalogRequest,
      knownToken = passive ? appliedCatalogToken : undefined;
    inventoryRequests++;
    AppLibrary.installed(
      function (apps, installedIds, token) {
        inventoryRequests--;
        if (request < appliedCatalogRequest) return;
        if (
          apps === null &&
          window.CYTVChooser &&
          !passive &&
          !library.visible().length
        )
          showToast(window.CYTVChooser.recovery(), 8000);
        if (apps === null && !token && appliedCatalogToken === knownToken)
          appliedCatalogToken = undefined;
        if (
          apps !== null &&
          (!passive ||
            (inventoryRequests === 0 &&
              generation === pickerGeneration &&
              canRefreshVisibleCatalog()))
        ) {
          try {
            applyInstalledApps(request, apps, installedIds, token);
          } catch (_) {
            return;
          }
          inventoryRefreshPending = true;
          if (pickerOpen) picker.refresh();
          // Keep inventory updates, but let the next normal rebuild render them
          // when a menu, edit or button hold already owns the interaction.
          if (
            focusZone === 'grid' &&
            !moveState &&
            !pickerOpen &&
            !undoState &&
            !okHoldTimer &&
            !pointerTimer &&
            !HomePageVisibility.isHidden() &&
            !(window.RenewalPanel && window.RenewalPanel.isOpen())
          ) {
            refreshInventoryGrid(focusedTile);
          }
        }
      },
      visibleAppIds(first),
      knownToken
    );
  }
  function refreshInventoryGrid(index) {
    if (
      !inventoryRefreshPending ||
      tileEditMode ||
      (window.HomePageVisibility
        ? window.HomePageVisibility.isHidden()
        : document.hidden) ||
      !canRefreshInputGrid() ||
      (window.RenewalPanel && window.RenewalPanel.isOpen())
    )
      return false;
    inventoryRefreshPending = false;
    var apps = orderedApps();
    if (
      apps.length === editableTileCount() &&
      apps.every(function (app, position) {
        var displayed = tiles[position].app;
        // Input status and labels already have their own refresh path.
        return (
          app.id === displayed.id &&
          (!!app.input ||
            (app.title === displayed.title &&
              app.icon === displayed.icon &&
              app.iconColor === displayed.iconColor))
        );
      })
    )
      return false;
    rebuild(tiles[index] && tiles[index].app.id);
    return true;
  }
  function initializeApps() {
    library = AppLibrary.create(
      localStorage,
      (window.TV_APPS && TV_APPS.apps) || [],
      CONFIG,
      inputSources && inputSources.list,
      window.HomePackagedInventory
    );
    var firstInput = library.firstInput();
    if (firstInput && !library.input(firstInput))
      initialInputFocus = firstInput;
    window.HomeAppControls = {
      launch: launchApp,
      reportInfo: function (isRoot) {
        function read(uri, params) {
          return new Promise(function (resolve) {
            callLuna(
              uri,
              params,
              function (reply) {
                resolve(reply && reply.returnValue === true ? reply : {});
              },
              2000
            );
          });
        }
        var helperId = 'com.local.nativehome',
          launcher = window.ThemeData
            ? ThemeData.request(
                'appinfo.json',
                65536,
                true,
                null,
                Date.now() + 2000
              )
                .then(function (bytes) {
                  return JSON.parse(ThemeData.decode(bytes)).version;
                })
                .catch(function () {
                  return null;
                })
            : null;
        return Promise.all([
          read('luna://com.webos.service.tv.systemproperty/getSystemInfo', {
            keys: ['modelName', 'firmwareVersion', 'sdkVersion']
          }),
          isRoot
            ? {}
            : read('luna://com.webos.applicationManager/getAppInfo', {
                id: helperId
              }),
          launcher
        ]).then(function (results) {
          var tv = results[0],
            helper = results[1].appInfo;
          return {
            launcher: results[2],
            model: tv.modelName,
            firmware: tv.firmwareVersion,
            sdk: tv.sdkVersion,
            helper: helper && helper.id === helperId ? helper.version : null
          };
        });
      },
      refresh: function () {
        var editButton = getElement('homeEditTiles');
        if (editButton) editButton.disabled = !editableTileCount();
        var button = getElement('homeShowAddApp');
        if (button)
          button.setAttribute('aria-checked', String(library.showAddApp()));
        var sort = getElement('homeUsageSort');
        if (sort)
          sort.setAttribute('aria-checked', String(library.usageSorted()));
      },
      toggle: function (sort) {
        var error = getElement('homeAppsError');
        try {
          if (sort) library.setUsageSort(!library.usageSorted());
          else library.setShowAddApp(!library.showAddApp());
          if (error) error.textContent = '';
          var id = tiles[focusedTile] && tiles[focusedTile].app.id;
          rebuild(id);
          window.HomeAppControls.refresh();
        } catch (_) {
          if (error)
            error.textContent = tr("Couldn't save changes. Please try again.");
        }
      },
      add: openPicker,
      edit: function () {
        cancelHold();
        setTileEditMode(true);
        if (tileEditMode) focusTile(focusedTile);
      }
    };
    hideButton = document.createElement('button');
    hideButton.id = 'hideApp';
    hideButton.hidden = true;
    hideButton.innerHTML = ht(
      '<svg class="hide-standard-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3l18 18M10 5.2c5.5-1 10 6.8 10 6.8a20 20 0 0 1-3 3M6 6C3.4 8 2 12 2 12s4 7 10 7c1.4 0 2.7-.4 4-1M9 9a4.2 4.2 0 0 0 6 6"/></svg><svg class="ribbon-delete-mark" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19"/></svg><span>Hide from Home</span>'
    );
    bindPointerFocus(hideButton, function () {
      if (!hideSelected) selectHide();
    });
    hideButton.addEventListener('click', hideApp);
    document.body.appendChild(hideButton);
    editHint = document.createElement('div');
    editHint.id = 'editHint';
    editHint.hidden = true;
    editHint.setAttribute('role', 'status');
    editHint.textContent = tr(
      '← ↑ ↓ → Move   ·   OK Place   ·   Back Cancel   ·   ↓ Below last row to hide'
    );
    document.body.appendChild(editHint);
    undoBar = document.createElement('div');
    undoBar.id = 'appUndo';
    undoBar.hidden = true;
    undoBar.setAttribute('role', 'status');
    var message = document.createElement('span');
    message.textContent = tr('App hidden. Restore it with Add app.');
    undoBar.appendChild(message);
    undoButton = document.createElement('button');
    undoButton.textContent = tr('Undo');
    undoButton.addEventListener('click', undoHide);
    undoBar.appendChild(undoButton);
    document.body.appendChild(undoBar);
    picker = createAppPicker();
    document.addEventListener('mouseup', function () {
      clearTimeout(pointerTimer);
      pointerTimer = null;
      setTimeout(function () {
        suppressClick = false;
      }, 0);
    });
    window.addEventListener('blur', cancelHold);
    HomePageVisibility.onChange(function () {
      if (HomePageVisibility.isHidden()) {
        cancelHold();
        if (tileEditMode) setTileEditMode(false);
        if (moveState) {
          finishMoving(false);
        }
      }
    });
    document.addEventListener(
      'keydown',
      function (event) {
        var key = event.keyCode;
        if (pickerOpen) {
          event.preventDefault();
          event.stopImmediatePropagation();
          picker.keyDown(event);
        } else if (undoState) {
          event.preventDefault();
          event.stopImmediatePropagation();
          if (undoState.saving) return;
          if (key === 13 && !event.repeat) {
            undoHide();
          } else if (key === 27 || key === 461 || (key >= 37 && key <= 40)) {
            dismissUndo();
          }
        } else if (moveState && hideSelected) {
          event.preventDefault();
          event.stopImmediatePropagation();
          if (key === 13 && !event.repeat) {
            hideApp();
          } else if (key === 27 || key === 461) {
            if (!tileEditMode || !event.repeat) finishMoving(false);
          } else if (key === (layoutGeometry.ribbon ? 40 : 38)) {
            hideSelected = false;
            hideButton.classList.remove('focused');
            hideButton.blur();
            focusTile(focusedTile);
          }
        }
      },
      true
    );
    document.addEventListener(
      'keyup',
      function (event) {
        if (pickerOpen || undoState || hideSelected) {
          cancelHold();
          event.stopImmediatePropagation();
        }
      },
      true
    );
    rebuild();
    refreshInstalledApps();
    // External installs and removals can happen without relaunching Home.
    setInterval(refreshVisibleCatalog, 60000);
  }
  // Tile rendering, icon colors and grid geometry.
  function createTile(app) {
    var element = document.createElement('div');
    element.className = 'item ctv-tile';
    element.dataset.appId = app.id;
    element.setAttribute('role', 'button');
    element.setAttribute('aria-label', app.title);
    var card = document.createElement('div');
    card.className = 'card ctv-card';
    var image = document.createElement('img'),
      tile = {
        app: app,
        el: element,
        card: card,
        image: image,
        color: null
      };
    image.className = 'ctv-icon';
    image.onload = function () {
      image.style.display = '';
      card.classList.remove('missing-icon');
      card.removeAttribute('data-initial');
      !(function (e, t) {
        var n = null,
          a = null;
        try {
          var i = document.createElement('canvas');
          i.width = 12;
          i.height = 12;
          var o = i.getContext('2d');
          o.drawImage(t, 0, 0, 12, 12);
          n = o.getImageData(0, 0, 12, 12).data;
          var sample = function (y) {
            o.clearRect(0, 0, 1, 1);
            if (t.naturalWidth > 2 && t.naturalHeight > y)
              o.drawImage(t, 2, y, 1, 1, 0, 0, 1, 1);
            return o.getImageData(0, 0, 1, 1).data;
          };
          a = sample(2);
          if (a[3] <= 200) a = sample(Math.floor(t.naturalHeight / 2));
        } catch (e) {}
        var r = null;
        a && a[3] > 200
          ? (e.card.style.background =
              'rgb(' + a[0] + ',' + a[1] + ',' + a[2] + ')')
          : (e.card.classList.add('glyph'),
            (e.card.style.background = tileBackground(e.app.iconColor)),
            (r =
              '#2c2c2e' === tileBackground(e.app.iconColor)
                ? null
                : parseHexColor(e.app.iconColor)));
        t.classList[a && a[3] <= 200 ? 'add' : 'remove']('is-glyph');
        t.classList[
          a && a[3] > 200 && a[0] >= 240 && a[1] >= 240 && a[2] >= 240
            ? 'add'
            : 'remove'
        ]('is-light');
        var iconLuma =
          a && a[3] > 200
            ? (a[0] * 0.2126 + a[1] * 0.7152 + a[2] * 0.0722) / 255
            : -1;
        t.classList[iconLuma >= 0 && iconLuma < 0.25 ? 'add' : 'remove'](
          'is-dark'
        );
        t.classList[iconLuma >= 0.25 && iconLuma < 0.5 ? 'add' : 'remove'](
          'is-mid'
        );
        t.classList[iconLuma >= 0.5 ? 'add' : 'remove']('is-bright');
        t.classList[t.naturalWidth > t.naturalHeight * 1.5 ? 'add' : 'remove'](
          'is-wide'
        );
        e.brandBackground = e.card.style.background;
        if (layoutPreset === 'channel-list') e.card.style.background = '';
        e.color =
          r ||
          (n
            ? (function (e) {
                for (
                  var t = null, n = -1, a = [0, 0, 0], i = 0, o = 0;
                  o < e.length;
                  o += 4
                )
                  if (!(e[o + 3] < 128)) {
                    var r = [e[o], e[o + 1], e[o + 2]];
                    a[0] += r[0];
                    a[1] += r[1];
                    a[2] += r[2];
                    i++;
                    var s = rgbToHsv(r),
                      l = s[1] * Math.min(1, 1.4 * s[2]);
                    l > n && ((n = l), (t = r));
                  }
                if (!i) {
                  return [68, 68, 68];
                }
                if (n < 0.25) {
                  var c = rgbToHsv([a[0] / i, a[1] / i, a[2] / i]);
                  return ((c[2] = Math.max(c[2], 0.55)), hsvToRgb(c));
                }
                var u = rgbToHsv(t);
                return (
                  (u[1] = Math.min(1, 1.1 * u[1])),
                  (u[2] = Math.max(0.5, u[2])),
                  hsvToRgb(u)
                );
              })(n)
            : parseHexColor(e.app.iconColor));
        tiles[focusedTile] === e && updateAmbient(e.color);
      })(tile, image);
    };
    image.onerror = function () {
      card.style.background = '';
      tile.brandBackground = '';
      image.style.display = 'none';
      card.classList.add('missing-icon');
      card.setAttribute('data-initial', app.title.charAt(0));
    };
    if (app.input) image.src = inputIcon(app.input);
    card.appendChild(image);
    element.appendChild(card);
    var label = document.createElement('div');
    if (app.input) {
      var dot = document.createElement('span');
      dot.className = 'input-dot';
      dot.setAttribute('aria-hidden', 'true');
      element.classList.add('pinned-input');
      image.alt = '';
      card.appendChild(dot);
      tile.inputLabel = label;
      tile.inputIcon = image;
      updateInputTile(tile, app.input);
    }
    return (
      (label.className = 'name ctv-label'),
      (label.textContent = app.title),
      element.appendChild(label),
      bindPointerFocus(element, function () {
        'inputs' === focusZone ||
          pickerOpen ||
          undoState ||
          (moveState
            ? pointerMove(tile)
            : (focusZone !== 'grid' || tiles[focusedTile] !== tile) &&
              focusHoveredTile(tiles.indexOf(tile)));
      }),
      element.addEventListener('click', function () {
        tileClick(tile);
      }),
      bindHold(tile),
      tile
    );
  }
  function ribbonSlot(index) {
    return (
      (((index - ribbonStart) % tiles.length) + tiles.length) % tiles.length
    );
  }
  function stepRibbon(direction) {
    if (
      !tileEditMode &&
      direction < 0 &&
      ribbonSlot(focusedTile) === 0 &&
      layoutGeometry.ribbon &&
      layoutGeometry.ribbon.edgeNavigation === 'shortcuts'
    ) {
      focusTopButton(2);
      return;
    }
    var count = tileEditMode ? editableTileCount() : tiles.length;
    var index = (focusedTile + direction + count) % count;
    if (tiles.length > columnCount && ribbonSlot(index) >= columnCount) {
      ribbonStart =
        direction < 0
          ? index
          : (index - columnCount + 1 + tiles.length) % tiles.length;
    }
    focusTile(index);
  }
  function rowFor(index) {
    return layoutPreset === 'scenic-grid' ? 0 : Math.floor(index / columnCount);
  }
  function tileLeft(index) {
    return (
      GRID_LEFT +
      (layoutPreset === 'scenic-grid'
        ? ribbonSlot(index)
        : index % columnCount) *
        columnWidth +
      (columnWidth - CARD_WIDTH) / 2
    );
  }
  function tileTop(index) {
    var row = rowFor(index);
    return (
      TILE_BASE +
      (CARD_HEIGHT + ROW_GAP) * row +
      (row > 0 ? layoutGeometry.rowExtra : 0)
    );
  }
  function loadTileIcon(tile) {
    if (tile.image && !tile.image.hasAttribute('src'))
      tile.image.src = appIcon(tile.app) || 'missing-icon';
  }
  function layoutTiles(instant, ribbonShift) {
    tiles.forEach(function (e, t) {
      if (!ribbonShift) {
        if (tilesContainer.children[t] !== e.el)
          tilesContainer.insertBefore(e.el, tilesContainer.children[t] || null);
        e.el.style.width = CARD_WIDTH + 'px';
        e.card.style.height = CARD_HEIGHT + 'px';
        if (e.card && typeof e.brandBackground === 'string')
          e.card.style.background =
            layoutPreset === 'channel-list' ? '' : e.brandBackground;
      }
      var slot = layoutPreset === 'scenic-grid' ? ribbonSlot(t) : null;
      if (
        slot === null ? tileIconsReady || t <= columnCount : slot <= columnCount
      )
        loadTileIcon(e);
      var previous = e.el.getAttribute('data-ribbon-slot');
      var previousSlot = Number(previous);
      e.el.style.webkitTransition = e.el.style.transition =
        slot === null
          ? ''
          : !instant &&
              previous !== null &&
              Math.abs(previousSlot - slot) === 1 &&
              previousSlot <= columnCount &&
              slot <= columnCount
            ? 'left 160ms ease-out'
            : 'none';
      e.el.style.pointerEvents =
        slot !== null && slot >= columnCount ? 'none' : '';
      e.el.style.visibility =
        slot !== null && slot >= columnCount + (layoutGeometry.ribbon ? 1 : 0)
          ? 'hidden'
          : '';
      if (slot === null && previous !== null)
        e.el.removeAttribute('data-ribbon-slot');
      else if (slot !== null && String(slot) !== previous)
        e.el.setAttribute('data-ribbon-slot', slot);
      e.el.style.left = tileLeft(t) + 'px';
      if (!ribbonShift) {
        e.el.style.top = tileTop(t) + 'px';
        e.el.classList.toggle('dock', layoutGeometry.dock && 0 === rowFor(t));
        var channel = t < 9 ? '0' + (t + 1) : String(t + 1);
        if (e.el.getAttribute('data-channel') !== channel)
          e.el.setAttribute('data-channel', channel);
      }
    });
    if (ribbonShift) return;
    focusGlass.style.width =
      FOCUS_SCALE * CARD_WIDTH + FOCUS_PADDING * 2 + 'px';
    focusGlass.style.height =
      FOCUS_SCALE * CARD_HEIGHT + FOCUS_PADDING * 2 + 'px';
    var dockBand = getElement('dockBand'),
      dockCount = Math.min(columnCount, tiles.length);
    // Keep the title in the same scrolling stage as the dock.
    var heroAnchor = layoutGeometry.dock ? dockBand : header;
    if (heroTitle.parentNode !== heroAnchor.parentNode)
      heroAnchor.parentNode.insertBefore(heroTitle, heroAnchor);
    dockBand.style.display =
      dockCount && layoutGeometry.dock ? 'block' : 'none';
    dockBand.style.left = tileLeft(0) - DOCK_PADDING + 'px';
    dockBand.style.top = DOCK_TOP + 'px';
    dockBand.style.width =
      (dockCount - 1) * columnWidth + CARD_WIDTH + DOCK_PADDING * 2 + 'px';
    dockBand.style.height = DOCK_HEIGHT + 'px';
  }
  if (layoutState)
    layoutState.onchange = function (state) {
      cancelGridWheel();
      updateGeometry(state.columns, state.preset, state.ribbon);
      scrollOffset = 0;
      if (library && library.usageSorted() && !moveState)
        orderTiles(orderedApps());
      layoutTiles();
      renderShelf();
      'shelf' !== focusZone && focusTile(focusedTile);
      updateClock();
      window.HomeInputShelf && window.HomeInputShelf.refresh();
      var event = document.createEvent('Event');
      event.initEvent('home-layout-change', false, false);
      document.dispatchEvent(event);
    };
  function tileBackground(hex) {
    var rgb = parseHexColor(hex);
    if (!rgb) {
      return '#2c2c2e';
    }
    var hsv = rgbToHsv(rgb);
    return hsv[1] < 0.15 && (hsv[2] > 0.85 || hsv[2] < 0.1)
      ? '#2c2c2e'
      : 'rgb(' + rgb.join(',') + ')';
  }
  function parseHexColor(hex) {
    var match = /^#?([0-9a-f]{6})$/i.exec(hex || '');
    if (!match) {
      return null;
    }
    var value = parseInt(match[1], 16);
    return [(value >> 16) & 255, (value >> 8) & 255, 255 & value];
  }
  function rgbToHsv(rgb) {
    var red = rgb[0] / 255,
      green = rgb[1] / 255,
      blue = rgb[2] / 255,
      maximum = Math.max(red, green, blue),
      delta = maximum - Math.min(red, green, blue),
      hue = 0;
    return (
      delta &&
        ((hue =
          maximum === red
            ? ((green - blue) / delta) % 6
            : maximum === green
              ? (blue - red) / delta + 2
              : (red - green) / delta + 4),
        (hue *= 60) < 0 && (hue += 360)),
      [hue, maximum ? delta / maximum : 0, maximum]
    );
  }
  function hsvToRgb(hsv) {
    var hue = hsv[0],
      saturation = hsv[1],
      value = hsv[2],
      chroma = value * saturation,
      secondary = chroma * (1 - Math.abs(((hue / 60) % 2) - 1)),
      offset = value - chroma;
    return (
      hue < 60
        ? [chroma, secondary, 0]
        : hue < 120
          ? [secondary, chroma, 0]
          : hue < 180
            ? [0, chroma, secondary]
            : hue < 240
              ? [0, secondary, chroma]
              : hue < 300
                ? [secondary, 0, chroma]
                : [chroma, 0, secondary]
    ).map(function (e) {
      return Math.round(255 * (e + offset));
    });
  }
  // Focus follows both remote navigation and Magic Remote hover.
  function setPartState(element, state, enabled) {
    if (!element) return;
    element.classList.toggle(state, enabled);
    element.classList.toggle('is-' + state, enabled);
    var label = element.querySelector('.ctv-label');
    if (label) label.classList.toggle('is-' + state, enabled);
    var card = element.querySelector('.ctv-card');
    if (card) card.classList.toggle('is-' + state, enabled);
  }
  function hideHeroTitle() {
    clearTimeout(heroTitle.swap);
    if (!heroVisible) return;
    heroVisible = false;
    heroTitle.style.opacity = '0';
  }
  function focusHoveredTile(index) {
    // Pointing can preview any visible tile without scrolling the grid under it.
    focusTile(
      index,
      false,
      layoutPreset !== 'scenic-grid' && !tileEditMode ? 'hover' : undefined
    );
  }
  function focusTile(index, instant, source) {
    var fromPointerHover = source === 'hover',
      fromGridWheel = source === 'wheel';
    if (!fromPointerHover && refreshInventoryGrid(index)) return;
    if (!fromPointerHover && inputTilesDirty && canRefreshInputGrid()) {
      rebuild(tiles[index] && tiles[index].app.id);
      return;
    }
    if (!tiles.length) {
      focusGlassVisible = false;
      focusGlass.style.opacity = '0';
      scrollOffset = 0;
      gridScrollTile = 0;
      stage.style.webkitTransform = stage.style.transform = 'translateY(0px)';
      hideHeroTitle();
      if (channelArtwork) channelArtwork.style.visibility = 'hidden';
      getElement('viewport').removeAttribute('data-position');
      heroTitle.removeAttribute('data-position');
      focusTopButton(0);
      return;
    }
    if (tiles.length) {
      var count = tileEditMode ? editableTileCount() : tiles.length;
      // Read once before writing focus and scroll styles.
      var headerBottom =
        shelf || (!fromPointerHover && layoutGeometry.dock)
          ? header.offsetTop + header.offsetHeight
          : 0;
      index = Math.max(0, Math.min(index, count - 1));
      if (okHoldTimer && index !== focusedTile) cancelTileHold();
      setFocusZone('grid');
      tiles[focusedTile] &&
        setPartState(tiles[focusedTile].el, 'focused', false);
      focusedTile = index;
      if (layoutPreset === 'scenic-grid') {
        ribbonStart = ribbonStart % tiles.length;
        if (ribbonSlot(index) >= Math.min(columnCount, tiles.length))
          ribbonStart = (index - columnCount + 1 + tiles.length) % tiles.length;
        // A window shift changes slots, while rebuilds and geometry changes
        // have already laid out the tile order, card sizes and dock.
        if (tiles[ribbonStart].el.getAttribute('data-ribbon-slot') !== '0')
          layoutTiles(instant, true);
      }
      setPartState(tiles[index].el, 'focused', true);
      var top = tileTop(index),
        row = rowFor(index);
      if (layoutPreset === 'scenic-grid') {
        var position = '← ' + (index + 1) + ' / ' + tiles.length + ' →';
        getElement('viewport').setAttribute('data-position', position);
        getElement('ribbonPosition').textContent = position;
      }
      var ceiling = layoutGeometry.scrollTop;
      var floor = moveState ? 850 : layoutGeometry.scrollBottom;
      if (!fromPointerHover) {
        gridScrollTile = index;
        if (layoutPreset === 'scenic-grid')
          scrollOffset = layoutGeometry.ribbon
            ? 0
            : top - (moveState ? 640 : TILE_BASE);
        else if (row === 0 && !moveState) scrollOffset = 0;
        else {
          if (top - scrollOffset + CARD_HEIGHT + 70 > floor)
            scrollOffset = top + CARD_HEIGHT + 70 - floor;
          if (top - scrollOffset - 24 < ceiling)
            scrollOffset = Math.max(0, top - 24 - ceiling);
        }
        setScroll(scrollOffset, fromGridWheel);
        // Fade the header before the hero title above the dock can overlap it.
        document.body.classList.toggle(
          'scrolled',
          layoutPreset === 'dock-grid' &&
            Math.min(DOCK_TOP, TILE_BASE - HERO_OFFSET) - scrollOffset <
              headerBottom + 24
        );
      }
      coverShelf(false, headerBottom);
      var glassWidth = FOCUS_SCALE * CARD_WIDTH + FOCUS_PADDING * 2,
        glassHeight = FOCUS_SCALE * CARD_HEIGHT + FOCUS_PADDING * 2,
        glassLeft = tileLeft(index) + CARD_WIDTH / 2 - glassWidth / 2,
        glassTop = top + CARD_HEIGHT / 2 - glassHeight / 2;
      var glassAt = 'translate(' + glassLeft + 'px,' + glassTop + 'px)';
      // Remote focus is immediate: the glass lands on the new card at card size, then
      // grows with it, so it never trails the card. A pointer keeps the glide.
      if (
        !fromGridWheel &&
        focusGlassVisible &&
        glassAt !== focusGlass.glassAt &&
        getElement('homeSurface').classList.contains('ctv-remote-navigation')
      ) {
        focusGlass.style.webkitTransition = focusGlass.style.transition =
          'none';
        focusGlass.style.webkitTransform = focusGlass.style.transform =
          glassAt +
          ' scale(' +
          (CARD_WIDTH + FOCUS_PADDING * 2) / glassWidth +
          ',' +
          (CARD_HEIGHT + FOCUS_PADDING * 2) / glassHeight +
          ')';
        focusGlass.offsetWidth;
        focusGlass.style.webkitTransition = focusGlass.style.transition = '';
      }
      focusGlass.glassAt = glassAt;
      focusGlass.style.webkitTransform = focusGlass.style.transform =
        glassAt + ' scale(1,1)';
      if (!focusGlassVisible) {
        if (!fromGridWheel) {
          focusGlass.style.webkitTransition = focusGlass.style.transition =
            'none';
          focusGlass.offsetWidth;
          focusGlass.style.webkitTransition = focusGlass.style.transition = '';
        }
        focusGlass.style.opacity = '1';
        focusGlassVisible = true;
      }
      if (layoutPreset === 'channel-list') {
        if (!channelArtwork) {
          channelArtwork = document.createElement('img');
          channelArtwork.id = 'channelArtwork';
          channelArtwork.className = 'ctv-icon';
          channelArtwork.alt = '';
          channelArtwork.setAttribute('aria-hidden', 'true');
          channelArtwork.onload = function () {
            channelArtwork.style.visibility =
              channelArtwork.naturalWidth > 0 ? 'visible' : 'hidden';
          };
          channelArtwork.onerror = function () {
            channelArtwork.style.visibility = 'hidden';
          };
          getElement('homeSurface').appendChild(channelArtwork);
        }
        var artwork = appIcon(tiles[index].app);
        if (artwork) {
          channelArtwork.style.visibility =
            channelArtwork.complete &&
            channelArtwork.naturalWidth > 0 &&
            channelArtwork.getAttribute('src') === artwork
              ? 'visible'
              : 'hidden';
          if (channelArtwork.getAttribute('src') !== artwork)
            channelArtwork.src = artwork;
        } else {
          channelArtwork.style.visibility = 'hidden';
          channelArtwork.removeAttribute('src');
        }
        heroTitle.setAttribute(
          'data-position',
          index + 1 + ' / ' + tiles.length
        );
      }
      layoutPreset === 'channel-list' ||
      layoutPreset === 'scenic-grid' ||
      (layoutPreset === 'dock-grid' && 0 === row)
        ? (function (e) {
            var t = e.app.title,
              weatherRegion =
                layoutPreset === 'channel-list' &&
                window.HomeWeather &&
                HomeWeather.reservation();
            heroTitle.style.fontSize =
              layoutPreset === 'scenic-grid' && t.length > 100
                ? t.length > 160
                  ? '20px'
                  : '26px'
                : '';
            heroTitle.style.top =
              (layoutPreset === 'channel-list'
                ? Math.max(
                    548,
                    weatherRegion && weatherRegion.format !== 'text'
                      ? weatherRegion.bottom + 36
                      : 0
                  )
                : layoutPreset === 'scenic-grid'
                  ? TILE_BASE - 142
                  : TILE_BASE - HERO_OFFSET) + 'px';
            if (
              fromGridWheel ||
              layoutPreset !== 'dock-grid' ||
              !heroVisible ||
              heroTitle.textContent === t
            ) {
              clearTimeout(heroTitle.swap);
              heroTitle.style.webkitTransition = heroTitle.style.transition =
                '';
              if (heroTitle.textContent !== t) heroTitle.textContent = t;
              heroTitle.style.webkitTransform = heroTitle.style.transform =
                'none';
              heroTitle.style.opacity = '1';
              heroVisible = true;
            } else {
              clearTimeout(heroTitle.swap);
              // Quick fade out, then the new title glides in with the focus motion.
              heroTitle.style.webkitTransition = heroTitle.style.transition =
                'opacity 100ms linear, transform 100ms linear';
              heroTitle.style.opacity = '0';
              heroTitle.style.webkitTransform = heroTitle.style.transform =
                'translateX(-12px)';
              heroTitle.swap = setTimeout(function () {
                heroTitle.textContent = t;
                heroTitle.style.webkitTransition = heroTitle.style.transition =
                  'none';
                heroTitle.style.webkitTransform = heroTitle.style.transform =
                  'translateX(12px)';
                heroTitle.offsetWidth;
                heroTitle.style.webkitTransition = heroTitle.style.transition =
                  '';
                heroTitle.style.webkitTransform = heroTitle.style.transform =
                  'none';
                heroTitle.style.opacity = '1';
              }, 100);
            }
          })(tiles[index])
        : hideHeroTitle();
      updateAmbient(tiles[index].color);
      positionRibbonEditor();
    }
  }
  // Classic without a theme changes colour with the focus, as on Android TV. The colour is
  // a flat layer beneath a fixed black shade whose alpha is the inverse of the glow's, so a
  // press never rasterizes a full-screen gradient, and a new colour starts from the one on
  // screen. style.css shows this pair or the layers below, never both.
  function paintClassicGlow(rgb) {
    var tint = getElement('ambientTint');
    if (!tint) {
      var live = document.createElement('div'),
        shade = document.createElement('div');
      live.id = 'ambientLive';
      live.setAttribute('aria-hidden', 'true');
      tint = document.createElement('div');
      tint.id = 'ambientTint';
      shade.id = 'ambientShade';
      live.appendChild(tint);
      live.appendChild(shade);
      ambientLayers[0].parentNode.insertBefore(
        live,
        getElement('ambientBase') || ambientLayers[0]
      );
    }
    tint.style.backgroundColor = 'rgb(' + rgb.join(',') + ')';
  }
  // With a theme, the glow follows once the focus rests, so its full-screen crossfade never
  // competes with focus motion for a 4K TV's GPU. Home then bakes the settled glow into a plain
  // (uncomposited) #ambientBase beneath the layers and hides both layers (style.css keeps
  // the layers for themes without Classic motion). The base is also .ctv-ambient, so a
  // theme's ambient rule (which outranks the trusted #ambientBase rule) styles it like the
  // layers, but only while it carries .baked; #homeSurface's background stays the wallpaper's.
  function updateAmbient(rgb, settled) {
    clearTimeout(ambientTimer);
    if (!rgb) return;
    if (!settled) paintClassicGlow(rgb);
    if (!settled) {
      ambientTimer = setTimeout(function () {
        updateAmbient(rgb, true);
      }, AMBIENT_SETTLE);
      return;
    }
    var color = rgb.join(',');
    if (color === ambientColor) return;
    ambientColor = color;
    var current = ambientLayers[ambientIndex],
      nextLayer = ambientLayers[1 - ambientIndex];
    if (!getElement('ambientBase')) {
      var base = document.createElement('div');
      base.id = 'ambientBase';
      base.className = 'ambient-base ctv-ambient';
      current.parentNode.insertBefore(base, ambientLayers[0]);
    }
    var ambientSheet = getElement('ctv-ambient-style');
    if (!ambientSheet) {
      ambientSheet = document.createElement('style');
      ambientSheet.id = 'ctv-ambient-style';
      document.head.appendChild(ambientSheet);
    }
    function glow(value) {
      return (
        'background-image:radial-gradient(circle 1190px at 32% 42%, rgba(' +
        value +
        ',0.36) 0%, rgba(' +
        value +
        ',0.15) 50%, rgba(' +
        value +
        ',0) 100%);}'
      );
    }
    // A scoped author rule can override this trusted default; inline CSS could not.
    // The baked page glow goes away in the same frame its layer reappears.
    var rules = ambientSheet.textContent.split('\n').filter(function (rule) {
      return (
        rule &&
        rule.indexOf('#' + nextLayer.id + '{') !== 0 &&
        rule.indexOf(AMBIENT_BAKED) !== 0
      );
    });
    rules.push('#' + nextLayer.id + '{' + glow(color));
    ambientSheet.textContent = rules.join('\n');
    getElement('ambientBase').classList.remove('baked');
    if (current.classList.contains('baked')) {
      current.style.webkitTransition = current.style.transition = 'none';
      current.classList.remove('baked');
      getComputedStyle(current).opacity;
      current.style.webkitTransition = current.style.transition = '';
    }
    nextLayer.classList.remove('baked');
    nextLayer.style.opacity = '1';
    current.style.opacity = '0';
    ambientIndex = 1 - ambientIndex;
    clearTimeout(ambientBake);
    ambientBake = setTimeout(function () {
      ambientSheet.textContent = ambientSheet.textContent
        .split('\n')
        .filter(function (rule) {
          return rule && rule.indexOf(AMBIENT_BAKED) !== 0;
        })
        .concat(AMBIENT_BAKED + glow(color))
        .join('\n');
      nextLayer.classList.add('baked');
      getElement('ambientBase').classList.add('baked');
    }, AMBIENT_FADE);
  }
  function focusTopButton(index, fromPointerHover) {
    setFocusZone('top');
    if (!fromPointerHover) document.body.classList.remove('scrolled');
    setPartState(topButtons[focusedTopButton], 'focused', false);
    focusedTopButton = Math.max(
      topButtons[0].hidden ? 1 : 0,
      Math.min(index, topButtons.length - 1)
    );
    setPartState(topButtons[focusedTopButton], 'focused', true);
  }
  function setFocusZone(zone) {
    if (okHoldTimer && zone !== 'grid') cancelTileHold();
    if (tileEditMode && zone !== 'grid') setTileEditMode(false);
    // Some paths reset focusZone directly, so clear a shelf highlight and preview on every exit.
    if ('shelf' !== zone) {
      setPartState(
        shelfTiles[focusedShelf] && shelfTiles[focusedShelf].el,
        'focused',
        false
      );
      stopPreview();
      returnInput = null;
    }
    focusZone !== zone &&
      ('top' === focusZone &&
        setPartState(topButtons[focusedTopButton], 'focused', false),
      'grid' === focusZone &&
        (tiles[focusedTile] &&
          setPartState(tiles[focusedTile].el, 'focused', false),
        (focusGlassVisible = false),
        (focusGlass.style.opacity = '0')),
      (focusZone = zone));
    if ('shelf' !== zone) layoutShelf();
  }
  function nearestTopButton(center) {
    var nearest = 0,
      distance = 1 / 0;
    topButtons.forEach(function (button, index) {
      if (button.hidden) return;
      var rect = sceneRect(button),
        offset = Math.abs(rect.left + rect.width / 2 - center);
      if (offset < distance) {
        distance = offset;
        nearest = index;
      }
    });
    return nearest;
  }
  function appIcon(app) {
    if (
      !window.ROOT_VERSION &&
      app.id === 'com.webos.app.livetv' &&
      (!app.icon ||
        app.icon === window.CYTVBrandIconFallback ||
        app.icon === window.CYTVPackagedIconFallback)
    )
      return inputIcon({ kind: 'tv' });
    return app.icon;
  }
  function inputIcon(input) {
    return (
      'data:image/svg+xml,' +
      encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">' +
          '<rect width="24" height="24" rx="3" fill="#252938"/><path fill="#fff" d="' +
          (INPUT_ICONS[input.kind] || INPUT_ICONS.hdmi) +
          '"/></svg>'
      )
    );
  }
  function updateInputTile(tile, input) {
    var detail = input ? inputDetail(input) : '',
      renamed = input && tile.app.title !== input.label;
    if (input) {
      if (input.kind !== tile.app.input.kind)
        tile.inputIcon.src = inputIcon(input);
      tile.app.input = input;
      tile.app.title = tile.inputLabel.textContent = input.label;
    }
    tile.el.setAttribute(
      'aria-label',
      detail ? tile.app.title + ', ' + detail : tile.app.title
    );
    setPartState(tile.el, 'connected', !!input && input.connected === true);
    setPartState(tile.el, 'disconnected', !!input && input.connected === false);
    return renamed;
  }
  function canRefreshInputGrid() {
    return (
      !pickerOpen &&
      !moveState &&
      !undoState &&
      !okHoldTimer &&
      !pointerTimer &&
      !previewDialogOpen()
    );
  }
  function syncInputTiles() {
    var current = tiles.filter(function (tile) {
      return tile.app.input;
    });
    var visible = library.visible().filter(function (app) {
      return app.input;
    });
    inputTilesDirty =
      current.length !== visible.length ||
      current.some(function (tile, index) {
        return tile.app.id !== visible[index].id;
      });
    var focused = tiles[focusedTile],
      renamed = false;
    current.forEach(function (tile) {
      if (updateInputTile(tile, library.input(tile.app.id)) && tile === focused)
        renamed = true;
    });
    if (
      initialInputFocus &&
      library.input(initialInputFocus) &&
      canRefreshInputGrid()
    ) {
      var id = initialInputFocus;
      initialInputFocus = null;
      rebuild(id);
      return;
    }
    if (
      ((focusZone === 'grid' && (inputTilesDirty || renamed)) ||
        (!tiles.length && inputTilesDirty)) &&
      canRefreshInputGrid()
    )
      focusTile(focusedTile);
  }
  function inputEntries() {
    var entries = inputSources ? inputSources.list() : [];
    if (CONFIG.liveTvApp)
      entries.push({
        appId: CONFIG.liveTvApp,
        label: tr('Live TV'),
        deviceName: null,
        connected: null,
        kind: 'tv',
        source: null
      });
    return entries;
  }
  function stopPreview() {
    inputPreview && inputPreview.stop();
  }
  // Dialogs share ownership regardless of how they opened (including manual Helper
  // relaunches and theme trials that deliberately resume ThemeRuntime). The hardware
  // video plane cannot be covered by the normal dialog backdrop.
  function previewDialogOpen() {
    var dialogs = document.querySelectorAll(
      '[role="dialog"], [role="alertdialog"]'
    );
    for (var index = 0; index < dialogs.length; index++) {
      if (dialogs[index].getClientRects().length) return true;
    }
    return false;
  }
  var previewDialogVisible = previewDialogOpen();
  new MutationObserver(function () {
    var open = previewDialogOpen();
    if (window.NoRootHomeWindow && window.RenewalPanel)
      window.NoRootHomeWindow.settings(window.RenewalPanel.isOpen());
    if (open === previewDialogVisible) return;
    previewDialogVisible = open;
    if (open) {
      cancelGridWheel();
      stopPreview();
    } else if (focusZone === 'grid') {
      refreshInventoryGrid(focusedTile);
    } else if (
      'shelf' === focusZone &&
      shelfTiles[focusedShelf] &&
      inputPreview
    )
      inputPreview.focus(shelfTiles[focusedShelf].input);
  }).observe(document.body, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ['hidden', 'class', 'style', 'role']
  });
  // Launching hands the input to its own app; release the preview first. Returning to
  // Home lands back on this input's tile, so switching back is one press.
  function launchInput(input, element) {
    stopPreview();
    if (element) {
      setPressed(element, true);
      setTimeout(function () {
        setPressed(element, false);
      }, 160);
    }
    launchApp(input.appId, input.label);
    returnInput = input.appId;
  }
  function inputDetail(input) {
    if (input.noSignal) return tr('No signal');
    return input.connected === false
      ? tr('Not connected')
      : input.deviceName || (input.connected === true ? tr('Connected') : '');
  }
  function shelfVisible() {
    return !!shelf && !shelf.hidden;
  }
  // Grow and push: while the shelf has focus, the focused tile is wider and the
  // tiles after it move right. Earlier tiles never move, so a pointer stays put.
  function shelfTileLeft(index) {
    return (
      SHELF_INSET +
      index * (SHELF_TILE_WIDTH + SHELF_GAP) +
      ('shelf' === focusZone && index > focusedShelf
        ? SHELF_FOCUS_WIDTH - SHELF_TILE_WIDTH
        : 0)
    );
  }
  function shelfTileWidth(index) {
    return 'shelf' === focusZone && index === focusedShelf
      ? SHELF_FOCUS_WIDTH
      : SHELF_TILE_WIDTH;
  }
  function shelfCenter(index) {
    return (
      GRID_LEFT -
      SHELF_INSET +
      shelfTileLeft(index) -
      shelfOffset +
      shelfTileWidth(index) / 2
    );
  }
  function nearestShelf(center) {
    var nearest = 0,
      distance = 1 / 0;
    shelfTiles.forEach(function (tile, index) {
      var offset = Math.abs(shelfCenter(index) - center);
      if (offset < distance) {
        distance = offset;
        nearest = index;
      }
    });
    return nearest;
  }
  function nearestDockTile(center) {
    var nearest = 0,
      distance = 1 / 0;
    for (var index = 0; index < Math.min(columnCount, tiles.length); index++) {
      var offset = Math.abs(tileLeft(index) + CARD_WIDTH / 2 - center);
      if (offset < distance) {
        distance = offset;
        nearest = index;
      }
    }
    return nearest;
  }
  function createShelfTile(input, index) {
    var element = document.createElement('div'),
      detail = inputDetail(input);
    element.className = 'input-tile ctv-input-tile';
    element.setAttribute('role', 'button');
    element.setAttribute(
      'aria-label',
      detail ? input.label + ', ' + detail : input.label
    );
    element.innerHTML =
      '<svg class="input-glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="' +
      (INPUT_ICONS[input.kind] || INPUT_ICONS.hdmi) +
      '"/></svg><span class="input-dot" aria-hidden="true"></span>';
    var name = document.createElement('span');
    name.className = 'input-name';
    name.textContent = input.label;
    element.appendChild(name);
    var status = document.createElement('span');
    status.className = 'input-detail ctv-input-status';
    status.textContent = detail;
    element.appendChild(status);
    setPartState(element, 'connected', input.connected === true);
    setPartState(element, 'disconnected', input.connected === false);
    bindPointerFocus(element, function () {
      if (
        !moveState &&
        !pickerOpen &&
        !undoState &&
        !tileEditMode &&
        'inputs' !== focusZone &&
        ('shelf' !== focusZone || focusedShelf !== index)
      )
        focusShelf(index, false, true);
    });
    element.addEventListener('click', function () {
      if (!moveState && !pickerOpen && !undoState) {
        if (tileEditMode) setTileEditMode(false);
        launchInput(input);
      }
    });
    element.addEventListener('mousedown', function (event) {
      if (event.button === 0) setPressed(element, true);
    });
    element.addEventListener('mouseup', function () {
      setPressed(element, false);
    });
    element.addEventListener('mouseleave', function () {
      setPressed(element, false);
    });
    return { el: element, input: input };
  }
  // Rebuilds in place; focus follows the same source, or its old position if it left.
  // A running preview of the same source moves to the rebuilt tile in the same task,
  // so a CEC name or status update never blanks or restarts it.
  function renderShelf() {
    if (!shelf) return;
    var focusedId =
        shelfTiles[focusedShelf] && shelfTiles[focusedShelf].input.appId,
      enabled = window.HomeInputShelf && window.HomeInputShelf.enabled(),
      entries = enabled ? inputEntries() : [],
      next = Math.min(focusedShelf, Math.max(0, entries.length - 1));
    shelfTrack.innerHTML = '';
    shelfTiles = entries.map(createShelfTile);
    shelfTiles.forEach(function (tile, index) {
      shelfTrack.appendChild(tile.el);
      if (tile.input.appId === focusedId) next = index;
    });
    shelf.hidden = !shelfTiles.length;
    topButtons[0].hidden = !shelf.hidden;
    if (topButtons[0].hidden && focusZone === 'inputs') closeInputs();
    if (topButtons[0].hidden && focusZone === 'top' && focusedTopButton === 0)
      focusTopButton(1);
    shelf.setAttribute('aria-label', tr('Inputs'));
    shelf.style.left = GRID_LEFT - SHELF_INSET + 'px';
    shelf.style.top =
      (window.HomeWeather ? HomeWeather.shelfTop() : SHELF_TOP) + 'px';
    shelf.style.width = GRID_WIDTH + SHELF_INSET * 2 + 'px';
    focusedShelf = next;
    shelfLayout = null;
    if ('shelf' === focusZone && shelfTiles.length) {
      // Keeps a preview of the same eligible source (else stops it), then moves it in.
      focusShelf(focusedShelf, true);
      inputPreview && inputPreview.remount();
    } else if ('shelf' === focusZone) {
      stopPreview();
      focusTile(rowFor(focusedTile) === 0 ? focusedTile : 0);
    } else layoutShelf();
  }
  // Applies the grow-and-push geometry; skipped when nothing changed since the last pass.
  // Tiles snap to their final size (sharp text at rest) and a compositor-only transform
  // animates from where they were on screen, so growing never relayouts per frame.
  function layoutShelf() {
    if (!shelf) return;
    var key =
      ('shelf' === focusZone ? focusedShelf : -1) + ':' + shelfTiles.length;
    if (key === shelfLayout) return;
    var animate = shelfLayout !== null && !shelf.hidden;
    shelfLayout = key;
    // Measured against the track, so a shelf scroll in flight is not added twice.
    function boxes() {
      var origin = shelfTrack.getBoundingClientRect();
      return shelfTiles.map(function (tile) {
        var box = tile.el.getBoundingClientRect();
        return {
          x: box.left - origin.left + box.width / 2,
          y: box.top - origin.top + box.height / 2,
          width: box.width,
          height: box.height
        };
      });
    }
    var before = animate ? boxes() : null;
    shelfTiles.forEach(function (tile, index) {
      var grown = shelfTileWidth(index) === SHELF_FOCUS_WIDTH;
      // Everything but transform keeps style.css's transitions, so the focus fill still fades.
      tile.el.style.webkitTransition = tile.el.style.transition = SHELF_FADES;
      tile.el.style.webkitTransform = tile.el.style.transform = 'none';
      tile.el.style.left = shelfTileLeft(index) + 'px';
      tile.el.style.width = shelfTileWidth(index) + 'px';
      tile.el.style.height =
        (grown ? SHELF_FOCUS_HEIGHT : SHELF_TILE_HEIGHT) + 'px';
    });
    if (animate) {
      var after = boxes(),
        scale = shelfTrack.offsetWidth
          ? shelfTrack.getBoundingClientRect().width / shelfTrack.offsetWidth
          : 1;
      shelfTiles.forEach(function (tile, index) {
        var from = before[index],
          to = after[index];
        if (
          !to.width ||
          !to.height ||
          (Math.abs(from.x - to.x) < 0.5 &&
            Math.abs(from.y - to.y) < 0.5 &&
            Math.abs(from.width - to.width) < 0.5 &&
            Math.abs(from.height - to.height) < 0.5)
        )
          return;
        // Centre-based, so the default transform origin (also used by the press dip) works.
        tile.el.style.webkitTransform = tile.el.style.transform =
          'translate(' +
          (from.x - to.x) / scale +
          'px,' +
          (from.y - to.y) / scale +
          'px) scale(' +
          from.width / to.width +
          ',' +
          from.height / to.height +
          ')';
      });
      shelfTrack.offsetWidth;
    }
    shelfTiles.forEach(function (tile) {
      tile.el.style.webkitTransition = tile.el.style.transition = '';
      tile.el.style.webkitTransform = tile.el.style.transform = '';
    });
    scrollShelf();
  }
  // Whole-tile scrolling over variable widths: keep the first visible tile unless the
  // focused one would leave the window, and never scroll past the last tile.
  function scrollShelf() {
    var last = shelfTiles.length - 1,
      first = Math.round(shelfOffset / (SHELF_TILE_WIDTH + SHELF_GAP));
    function span(from, to) {
      return shelfTileLeft(to) + shelfTileWidth(to) - shelfTileLeft(from);
    }
    first = Math.max(0, Math.min(first, focusedShelf, last));
    while (first < focusedShelf && span(first, focusedShelf) > GRID_WIDTH)
      first++;
    while (first > 0 && span(first - 1, last) <= GRID_WIDTH) first--;
    shelfOffset = last < 0 ? 0 : shelfTileLeft(first) - SHELF_INSET;
    shelfTrack.style.webkitTransform = shelfTrack.style.transform =
      'translateX(' + -shelfOffset + 'px)';
    shelf.classList.toggle('overflow-left', first > 0);
    shelf.classList.toggle(
      'overflow-right',
      last >= 0 && span(first, last) > GRID_WIDTH
    );
  }
  // Lower rows scroll the shelf beneath the header, and the translucent Inputs
  // dropdown overlaps it; fade it in both cases rather than stack content.
  function coverShelf(covered, headerBottom) {
    if (!shelf) return;
    if (!covered && headerBottom === undefined)
      headerBottom = header.offsetTop + header.offsetHeight;
    shelf.classList.toggle(
      'covered',
      covered ||
        (window.HomeWeather ? HomeWeather.shelfTop() : SHELF_TOP) +
          SHELF_WINDOW_TOP -
          scrollOffset <
          Math.max(
            headerBottom,
            window.HomeWeather ? HomeWeather.bottom() : 0
          ) +
            16
    );
    // The video plane ignores the fade, so a covered shelf has no preview.
    if (shelf.classList.contains('covered')) stopPreview();
    // Classic fades the screen edges while more rows lie beyond them, so the grid reads
    // as one continuous list rather than a cut-off page.
    var viewport = getElement('viewport'),
      lastRow = tiles.length ? rowFor(tiles.length - 1) : 0;
    viewport.classList.toggle(
      'row-peek',
      layoutPreset === 'dock-grid' &&
        ('grid' === focusZone
          ? rowFor(focusedTile) < lastRow
          : scrollOffset === 0 && lastRow > 0)
    );
    viewport.classList.toggle(
      'row-above',
      layoutPreset === 'dock-grid' && scrollOffset > 0
    );
  }
  function refreshInputStatus() {
    if (inputSources && !HomePageVisibility.isHidden() && windowFocused)
      inputSources.refresh();
  }
  function pollVisibleInputs() {
    // Older brokers may lack input status. Retry a failed read on the usual
    // foreground interactions before resuming idle polling.
    var homeWindow = window.NoRootHomeWindow;
    if (
      !inputSources.live() ||
      !window.RootLauncherRendered ||
      HomePageVisibility.isHidden() ||
      !windowFocused ||
      (homeWindow && !homeWindow.acceptsInput()) ||
      previewDialogOpen()
    )
      return;
    if (
      focusZone === 'inputs' ||
      (shelfVisible() && !shelf.classList.contains('covered'))
    )
      inputSources.refresh();
  }
  function focusShelf(index, remount, fromPointerHover) {
    if (!shelfTiles.length) return;
    var changed = !remount && (focusZone !== 'shelf' || focusedShelf !== index);
    setFocusZone('shelf');
    setPartState(
      shelfTiles[focusedShelf] && shelfTiles[focusedShelf].el,
      'focused',
      false
    );
    focusedShelf = Math.max(0, Math.min(index, shelfTiles.length - 1));
    setPartState(shelfTiles[focusedShelf].el, 'focused', true);
    layoutShelf();
    if (!fromPointerHover) {
      gridScrollTile %= columnCount;
      scrollOffset = 0;
      setScroll(0);
      document.body.classList.remove('scrolled');
    }
    coverShelf(false);
    hideHeroTitle();
    inputPreview && inputPreview.focus(shelfTiles[focusedShelf].input);
    if (changed) {
      returnInput = null;
      refreshInputStatus();
    }
  }
  window.HomeInputShelf = {
    enabled: function () {
      return !!layoutState && layoutState.state().inputs === 'shelf';
    },
    previewEnabled: function () {
      return !!window.InputSources && InputSources.previewEnabled(localStorage);
    },
    // Only a theme with a shelf exposes the live-preview preference.
    refresh: function () {
      refreshInputStatus();
      var preview = getElement('homePreviewInputs');
      if (preview) {
        preview.setAttribute(
          'aria-checked',
          String(window.HomeInputShelf.previewEnabled())
        );
        preview.hidden = !window.HomeInputShelf.enabled();
      }
    },
    togglePreview: function () {
      var error = getElement('homeAppsError');
      try {
        InputSources.setPreviewEnabled(
          localStorage,
          !window.HomeInputShelf.previewEnabled()
        );
        if (error) error.textContent = '';
      } catch (_) {
        if (error)
          error.textContent = tr("Couldn't save changes. Please try again.");
      }
      stopPreview();
      if ('shelf' === focusZone && shelfTiles[focusedShelf] && inputPreview)
        inputPreview.focus(shelfTiles[focusedShelf].input);
      window.HomeInputShelf.refresh();
    }
  };
  // Classic breaks the date after the weekday, keeping the locale's own order.
  function classicDate(now) {
    var full = HomeI18n.formatDate(now),
      weekday = HomeI18n.formatDate(now, { weekday: 'long' }),
      at = weekday && weekday !== full ? full.indexOf(weekday) : -1,
      rest;
    if (at === 0) {
      rest = full.slice(weekday.length).replace(/^[\s,，、]+/, '');
      return rest ? weekday + '\n' + rest : full;
    }
    if (at > 0 && at + weekday.length === full.length) {
      rest = full.slice(0, at).replace(/[\s,，、]+$/, '');
      return rest ? rest + '\n' + weekday : full;
    }
    return full;
  }
  function updateClock() {
    var now = new Date(),
      hour = now.getHours();
    for (var idx = 0; idx < greetings.length; idx++)
      if (hour < greetings[idx][0]) {
        getElement('greeting').textContent = greetings[idx][1];
        break;
      }
    if (window.HomeI18n) {
      var time = HomeI18n.formatTime(now),
        period =
          layoutPreset === 'scenic-grid' ? time.match(/\s+(AM|PM)$/i) : null;
      getElement('clock').textContent = period
        ? time.slice(0, period.index)
        : time;
      getElement('ampm').textContent = period ? period[1] : '';
      getElement('date').textContent =
        layoutPreset === 'dock-grid'
          ? classicDate(now)
          : HomeI18n.formatDate(now);
    } else {
      getElement('clock').textContent =
        (hour % 12 || 12) + ':' + ('0' + now.getMinutes()).slice(-2);
      getElement('ampm').textContent = hour < 12 ? 'am' : 'pm';
      getElement('date').textContent =
        weekdays[now.getDay()] +
        '  ' +
        now.getDate() +
        ' ' +
        months[now.getMonth()];
    }
  }
  function fillInputsPanel() {
    inputsPanel.innerHTML = '';
    inputRows = [];
    inputEntries().forEach(function (input) {
      if (input.kind === 'tv' && inputRows.length) addInputSeparator();
      addInputRow(input);
    });
    return inputRows.length;
  }
  function activateTopButton(index, okHeld) {
    if (window.RibbonPopup && index === 2) {
      window.RibbonPopup.openHome(callLuna, { ribbonSettings: true });
      return;
    }
    if (tileEditMode) setTileEditMode(false);
    0 === index
      ? (function () {
          if (fillInputsPanel()) {
            var e = sceneRect(topButtons[0]);
            inputsPanel.style.left = e.left + 'px';
            inputsPanel.style.top = e.bottom + 20 + 'px';
            inputsPanel.style.minWidth = Math.max(e.width, 300) + 'px';
            inputsPanel.style.maxHeight = '';
            inputsPanel.style.overflowY = '';
            if (
              layoutGeometry.ribbon &&
              layoutGeometry.ribbon.shortcuts === 'bottom-left'
            ) {
              inputsPanel.style.maxHeight = Math.max(100, e.top - 32) + 'px';
              inputsPanel.style.overflowY = 'auto';
              inputsPanel.style.top =
                Math.max(16, e.top - inputsPanel.offsetHeight - 20) + 'px';
            }
            inputsPanel.classList.remove('hidden');
            coverShelf(true);
            setPartState(topButtons[focusedTopButton], 'focused', false);
            focusZone = 'inputs';
            focusInput(0);
          } else {
            showToast(tr('No inputs found'));
          }
        })()
      : 1 === index
        ? openNetworkSettings()
        : window.RenewalPanel.open(okHeld);
  }
  function addInputSeparator() {
    var separator = document.createElement('div');
    separator.className = 'separator';
    inputsPanel.appendChild(separator);
  }
  function addInputRow(input) {
    var iconPath = INPUT_ICONS[input.kind] || INPUT_ICONS.hdmi,
      label = input.label,
      appId = input.appId,
      connected = input.connected,
      element = document.createElement('div');
    element.className = 'inputRow ctv-input-row';
    element.innerHTML =
      ht('<svg viewBox="0 0 24 24"><path d="') + iconPath + '"/></svg>';
    element.appendChild(
      document.createTextNode(
        input.noSignal ? label + ' · ' + inputDetail(input) : label
      )
    );
    if (typeof connected === 'boolean') {
      var dot = document.createElement('span');
      dot.className = 'input-dot';
      dot.setAttribute('aria-hidden', 'true');
      element.appendChild(dot);
      setPartState(element, connected ? 'connected' : 'disconnected', true);
    }
    var index = inputRows.length;
    bindPointerFocus(element, function () {
      if (focusedInput !== index) focusInput(index);
    });
    element.addEventListener('click', function () {
      closeInputs();
      launchApp(appId, label);
      returnInput = appId;
    });
    element.appId = appId;
    element.label = label;
    inputRows.push(element);
    inputsPanel.appendChild(element);
  }
  function focusInput(index) {
    inputRows[focusedInput] &&
      setPartState(inputRows[focusedInput], 'focused', false);
    focusedInput = Math.max(0, Math.min(index, inputRows.length - 1));
    setPartState(inputRows[focusedInput], 'focused', true);
    if (
      layoutGeometry.ribbon &&
      layoutGeometry.ribbon.shortcuts === 'bottom-left' &&
      inputRows[focusedInput]
    ) {
      var row = inputRows[focusedInput];
      if (row.offsetTop < inputsPanel.scrollTop)
        inputsPanel.scrollTop = row.offsetTop;
      else if (
        row.offsetTop + row.offsetHeight >
        inputsPanel.scrollTop + inputsPanel.clientHeight
      )
        inputsPanel.scrollTop =
          row.offsetTop + row.offsetHeight - inputsPanel.clientHeight;
    }
  }
  function closeInputs() {
    inputsPanel.classList.add('hidden');
    coverShelf(false);
    focusZone = 'none';
    focusTopButton(0);
  }
  function moveTile(index) {
    moveState.saving ||
      index < 0 ||
      index >= screenIds().length ||
      index === focusedTile ||
      (tiles.splice(index, 0, tiles.splice(focusedTile, 1)[0]),
      (focusedTile = index),
      layoutTiles(),
      focusTile(index));
  }
  function finishMoving(commit) {
    if (commit && window.RibbonPopup) {
      if (moveState.saving) return;
      var state = moveState;
      state.saving = true;
      window.RibbonPopup.saveLayout(
        callLuna,
        { ids: screenIds() },
        function (accepted) {
          if (moveState !== state) return;
          state.saving = false;
          if (!accepted)
            showToast(tr("Couldn't save changes. Please try again."));
          endMoving(accepted);
          if (
            JSON.stringify(screenIds()) !==
            JSON.stringify(
              orderedApps().map(function (app) {
                return app.id;
              })
            )
          )
            window.RibbonPopup.refresh(state.item.app.id);
        }
      );
      return;
    }
    if (commit && !saveScreen()) return;
    endMoving(commit);
  }
  function endMoving(commit) {
    var item = moveState.item;
    if (!commit) {
      tiles = moveState.snapshot;
    }
    clearRibbonEditor();
    moveState = null;
    setPartState(item.el, 'moving', false);
    document.body.classList.remove('editing');
    hideSelected = false;
    hideButton.hidden = true;
    setTileEditMode(tileEditMode);
    if (library.usageSorted() && !tileEditMode) orderTiles(orderedApps());
    layoutTiles();
    focusTile(tiles.indexOf(item));
  }
  // Short OK launches on release; holding OK enters tile editing instead.
  var okPressed = false,
    okTile = null,
    okHoldTimer = null;
  function restoreFocus() {
    // Foreground restoration can dispatch hover for a new target at the old coordinates.
    pointerNavigation = false;
    if (HomePageVisibility.isHidden()) {
      homeWasHidden = true;
      return;
    }
    var returning = homeWasHidden || !windowFocused;
    homeWasHidden = false;
    refreshInputStatus();
    updateClock();
    // webOS may relaunch an already-visible Home while it owns a transient UI.
    if (
      !returning &&
      (pickerOpen ||
        undoState ||
        moveState ||
        tileEditMode ||
        focusZone === 'inputs')
    )
      return;
    cancelHold();
    if (pickerOpen) picker.close();
    dismissUndo();
    var wasEditing = tileEditMode;
    if (tileEditMode) setTileEditMode(false);
    if (moveState) finishMoving(false);
    var reordered = library.usageSorted() && orderTiles(orderedApps());
    if (reordered) layoutTiles();
    var returnTile = -1;
    if (returnInput && shelfVisible())
      returnTile = shelfTiles.findIndex(function (tile) {
        return tile.input.appId === returnInput;
      });
    returnInput = null;
    if (focusZone === 'inputs') {
      closeInputs();
      focusTile(focusedTile);
    }
    if (
      returnTile >= 0 &&
      (focusZone !== 'shelf' || focusedShelf !== returnTile)
    )
      focusShelf(returnTile);
    else if (focusZone === 'shelf' && inputPreview && shelfTiles[focusedShelf])
      inputPreview.focus(shelfTiles[focusedShelf].input);
    else if (
      focusZone === 'none' ||
      (focusZone === 'grid' && (wasEditing || reordered))
    )
      focusTile(focusedTile);
    syncInputTiles();
  }
  document.addEventListener('keyup', function (event) {
    if (window.RootLauncherRendered !== true) return;
    if (window.RenewalPanel && window.RenewalPanel.isOpen()) {
      okPressed = false;
      return;
    }
    if (event.keyCode === KEY_OK && ((okPressed = false), okHoldTimer)) {
      var tile = okTile;
      cancelTileHold();
      if (
        focusZone === 'grid' &&
        tile &&
        tiles[focusedTile] === tile &&
        !moveState
      )
        activateTile(tile);
    }
  });
  document.addEventListener('keydown', function (event) {
    // Leave early Back/Home and key-up delivery to their native/recovery owners.
    if (window.RootLauncherRendered !== true) return;
    var key = event.keyCode;
    if (key !== KEY_OK && okHoldTimer) {
      cancelHold();
    }
    if (
      window.NoRootHomeWindow &&
      (key === KEY_BACK || key === 27) &&
      (focusZone === 'grid' || focusZone === 'top') &&
      !tileEditMode &&
      !moveState &&
      !pickerOpen &&
      !undoState &&
      !previewDialogOpen()
    ) {
      if (!event.repeat) window.NoRootHomeWindow.dismiss(undefined, true);
      event.preventDefault();
      return;
    }
    if (tileEditMode && (key === KEY_BACK || key === 27)) {
      if (!event.repeat) {
        if (moveState) finishMoving(false);
        else {
          setTileEditMode(false);
          refreshInventoryGrid(focusedTile);
        }
      }
      event.preventDefault();
      return;
    }
    if (key === KEY_OK && (okPressed || (tileEditMode && event.repeat))) {
      event.preventDefault();
    } else {
      if ((key === KEY_OK && (okPressed = true), moveState)) {
        if (37 === key) {
          moveTile(
            layoutPreset === 'scenic-grid'
              ? (focusedTile - 1 + screenIds().length) % screenIds().length
              : focusedTile - 1
          );
        } else if (39 === key) {
          moveTile(
            layoutPreset === 'scenic-grid'
              ? (focusedTile + 1) % screenIds().length
              : focusedTile + 1
          );
        } else if (38 === key) {
          if (layoutGeometry.ribbon) selectHide();
          else if (layoutPreset !== 'scenic-grid')
            moveTile(focusedTile - columnCount);
        } else if (40 === key) {
          if (!layoutGeometry.ribbon) {
            if (rowFor(focusedTile) >= rowFor(screenIds().length - 1))
              selectHide();
            else
              moveTile(
                Math.min(focusedTile + columnCount, screenIds().length - 1)
              );
          }
        } else if (key === KEY_OK) {
          finishMoving(true);
        } else {
          if (key !== KEY_BACK && 27 !== key) {
            return;
          }
          finishMoving(false);
        }
      } else if ('inputs' === focusZone) {
        if (38 === key) {
          if (0 === focusedInput) {
            closeInputs();
          } else {
            focusInput(focusedInput - 1);
          }
        } else if (40 === key) {
          focusInput(focusedInput + 1);
        } else if (key === KEY_OK) {
          var input = inputRows[focusedInput];
          closeInputs();
          launchApp(input.appId, input.label);
          returnInput = input.appId;
        } else {
          if (key !== KEY_BACK && 27 !== key && 37 !== key && 39 !== key) {
            return;
          }
          closeInputs();
        }
      } else if ('shelf' === focusZone) {
        if (37 === key) {
          focusedShelf > 0
            ? focusShelf(focusedShelf - 1)
            : edgeBump('shelf-left');
        } else if (39 === key) {
          focusedShelf < shelfTiles.length - 1
            ? focusShelf(focusedShelf + 1)
            : edgeBump('shelf-right');
        } else if (38 === key) {
          focusTopButton(nearestTopButton(shelfCenter(focusedShelf)));
        } else if (40 === key) {
          focusTile(nearestDockTile(shelfCenter(focusedShelf)));
        } else if (key === KEY_OK) {
          launchInput(
            shelfTiles[focusedShelf].input,
            shelfTiles[focusedShelf].el
          );
        } else if (key === KEY_BACK || 27 === key) {
          focusTile(0 === rowFor(focusedTile) ? focusedTile : 0);
        } else {
          return;
        }
      } else if ('top' === focusZone) {
        if (layoutPreset === 'side-grid' && (38 === key || 40 === key)) {
          focusTopButton(focusedTopButton + (40 === key ? 1 : -1));
        } else if (layoutPreset === 'side-grid' && 39 === key) {
          focusTile(focusedTile);
        } else if (37 === key) {
          focusTopButton(focusedTopButton - 1);
        } else if (39 === key) {
          if (
            focusedTopButton === 2 &&
            layoutGeometry.ribbon &&
            layoutGeometry.ribbon.edgeNavigation === 'shortcuts'
          ) {
            focusTile(ribbonStart);
          } else focusTopButton(focusedTopButton + 1);
        } else if (40 === key) {
          if (shelfVisible()) {
            var buttonRect = sceneRect(topButtons[focusedTopButton]);
            focusShelf(nearestShelf(buttonRect.left + buttonRect.width / 2));
          } else focusTile(0 === rowFor(focusedTile) ? focusedTile : 0);
        } else if (key === KEY_OK) {
          activateTopButton(focusedTopButton, true);
        } else if (key !== KEY_BACK) {
          return;
        }
      } else {
        var column = focusedTile % columnCount,
          lastIndex = (tileEditMode ? editableTileCount() : tiles.length) - 1;
        if (37 === key) {
          if (layoutPreset === 'scenic-grid') stepRibbon(-1);
          else if (column > 0) focusTile(focusedTile - 1);
          else if (!tileEditMode && layoutPreset === 'side-grid')
            focusTopButton(focusedTopButton);
          else edgeBump('left');
        } else if (39 === key) {
          if (layoutPreset === 'scenic-grid') stepRibbon(1);
          else if (column < columnCount - 1 && focusedTile < lastIndex)
            focusTile(focusedTile + 1);
          else edgeBump('right');
        } else if (38 === key) {
          if (0 !== rowFor(focusedTile)) focusTile(focusedTile - columnCount);
          else if (!tileEditMode && shelfVisible())
            focusShelf(nearestShelf(tileLeft(focusedTile) + CARD_WIDTH / 2));
          else if (!tileEditMode)
            focusTopButton(
              nearestTopButton(tileLeft(focusedTile) + CARD_WIDTH / 2)
            );
        } else if (40 === key) {
          rowFor(focusedTile) < rowFor(lastIndex)
            ? focusTile(Math.min(focusedTile + columnCount, lastIndex))
            : edgeBump('down');
        } else if (key === KEY_OK && tileEditMode) {
          beginMoving(tiles[focusedTile]);
        } else if (key === KEY_OK) {
          okTile = tiles[focusedTile];
          setPressed(okTile && okTile.el, true);
          okHoldTimer = setTimeout(function () {
            var held = okTile;
            cancelTileHold();
            if (focusZone === 'grid' && held && tiles[focusedTile] === held)
              beginMoving(held);
          }, 600);
        } else if (key !== KEY_BACK) {
          return;
        }
      }
      event.preventDefault();
    }
  });
  topButtons.forEach(function (e, t) {
    bindPointerFocus(e, function () {
      'inputs' !== focusZone &&
        !tileEditMode &&
        !moveState &&
        !pickerOpen &&
        !undoState &&
        (focusZone !== 'top' || focusedTopButton !== t) &&
        focusTopButton(t, true);
    });
    e.addEventListener('click', function () {
      if (!moveState && !pickerOpen && !undoState) {
        activateTopButton(t);
      }
    });
  });
  function canWheelGrid() {
    return (
      window.RootLauncherRendered === true &&
      tiles.length > 0 &&
      !HomePageVisibility.isHidden() &&
      windowFocused &&
      !previewDialogVisible &&
      layoutPreset !== 'scenic-grid' &&
      (focusZone === 'grid' || focusZone === 'top' || focusZone === 'shelf') &&
      !tileEditMode &&
      !moveState &&
      !pickerOpen &&
      !undoState &&
      !okHoldTimer &&
      !pointerTimer &&
      !(
        window.ThemeRuntime &&
        ThemeRuntime.isSuspended &&
        ThemeRuntime.isSuspended()
      )
    );
  }
  function updateGridWheelHandoff(event) {
    if (!canWheelGrid()) {
      gridWheelHandoffTile = null;
      return;
    }
    if (gridWheelHandoffTile && !gridWheelHandoffTile.contains(event.target))
      gridWheelHandoffTile = null;
    var point = { x: event.clientX, y: event.clientY };
    if (
      gridWheelFrame !== null ||
      (Date.now() < gridWheelMotionUntil &&
        !(gridWheelReducedMotion && gridWheelReducedMotion.matches))
    ) {
      // Movement during a scroll may highlight a tile, but can't choose its anchor.
      gridWheelHandoffPoint = point;
      return;
    }
    if (
      gridWheelHandoffPoint &&
      Math.abs(point.x - gridWheelHandoffPoint.x) < 8 &&
      Math.abs(point.y - gridWheelHandoffPoint.y) < 8
    )
      return;
    gridWheelHandoffPoint = point;
    var tile = event.target;
    while (tile && tile.parentNode !== tilesContainer) tile = tile.parentNode;
    gridWheelHandoffTile = tile;
  }
  function takeGridWheelHandoff() {
    if (gridWheelHandoffTile) {
      for (var index = 0; index < tiles.length; index++) {
        if (tiles[index].el === gridWheelHandoffTile) {
          gridScrollTile = index;
          gridWheelDelta = 0;
          break;
        }
      }
      gridWheelHandoffTile = null;
    }
  }
  function cancelGridWheel() {
    if (gridWheelFrame !== null) window.cancelAnimationFrame(gridWheelFrame);
    clearTimeout(gridWheelScrollTimer);
    gridWheelScrollTimer = null;
    gridWheelFrame = gridWheelTarget = null;
    gridWheelDelta = 0;
    gridWheelAt = -Infinity;
    gridWheelPointer = null;
    gridWheelMotionUntil = 0;
    gridWheelHandoffPoint = null;
    gridWheelHandoffTile = null;
    getElement('homeSurface').classList.remove('ctv-wheel-scroll');
  }
  function flushGridWheel() {
    var target = gridWheelTarget;
    gridWheelFrame = gridWheelTarget = null;
    if (
      !canWheelGrid() ||
      (target === gridScrollTile &&
        focusZone === 'grid' &&
        target === focusedTile &&
        (rowFor(target) !== 0 || !scrollOffset))
    )
      return;
    initialInputFocus = null;
    pointerNavigation = false;
    lastKeyRepeat = false;
    var surface = getElement('homeSurface');
    clearTimeout(gridWheelScrollTimer);
    surface.classList.add('ctv-remote-navigation');
    surface.classList.add('ctv-wheel-scroll');
    gridWheelScrollTimer = setTimeout(function () {
      surface.classList.remove('ctv-wheel-scroll');
      gridWheelScrollTimer = null;
    }, 240);
    gridWheelMotionUntil = Date.now() + 220;
    focusTile(target, false, 'wheel');
  }
  getElement('homeSurface').addEventListener(
    'wheel',
    function (event) {
      if (
        !canWheelGrid() ||
        inputsPanel.contains(event.target) ||
        event.defaultPrevented ||
        event.ctrlKey ||
        !event.deltaY ||
        Math.abs(event.deltaY) < Math.abs(event.deltaX)
      )
        return;
      takeGridWheelHandoff();
      var index =
          gridWheelTarget === null
            ? Math.min(gridScrollTile, tiles.length - 1)
            : gridWheelTarget,
        direction = event.deltaY > 0 ? 1 : -1,
        lastIndex = tiles.length - 1,
        next = Math.min(index + direction * columnCount, lastIndex),
        restoreTop = next < 0 && scrollOffset > 0;
      // The pointer can select the first row while the viewport is still scrolled.
      if (!restoreTop && (next < 0 || rowFor(next) === rowFor(index))) {
        gridWheelDelta = 0;
        return;
      }

      event.preventDefault();
      var point = { x: event.clientX, y: event.clientY },
        at = event.timeStamp || Date.now();
      gridWheelPointer = point;
      gridWheelHandoffPoint = point;
      gridWheelMotionUntil = Date.now() + 220;
      pointerNavigation = false;
      // One detent can arrive as a large pixel delta or several small events.
      // Limit each event to one row and apply the accumulated focus once per frame.
      var threshold = 40,
        unit = event.deltaMode ? threshold : 1;
      if (at - gridWheelAt > 200 || gridWheelDelta * direction < 0)
        gridWheelDelta = 0;
      gridWheelAt = at;
      gridWheelDelta +=
        direction * Math.min(Math.abs(event.deltaY) * unit, threshold);
      if (Math.abs(gridWheelDelta) < threshold) return;
      gridWheelDelta -= direction * threshold;
      gridWheelTarget = restoreTop ? index : next;
      if (gridWheelFrame === null)
        gridWheelFrame = window.requestAnimationFrame(flushGridWheel);
    },
    false
  );
  getElement('viewport').addEventListener(
    'wheel',
    function (event) {
      if (
        layoutPreset !== 'scenic-grid' ||
        focusZone !== 'grid' ||
        okHoldTimer ||
        pointerTimer ||
        moveState ||
        pickerOpen ||
        undoState ||
        (window.ThemeRuntime &&
          ThemeRuntime.isSuspended &&
          ThemeRuntime.isSuspended())
      )
        return;
      var delta =
        Math.abs(event.deltaX) > Math.abs(event.deltaY)
          ? event.deltaX
          : event.deltaY;
      if (!delta) return;
      event.preventDefault();
      if (ribbonWheelTime && event.timeStamp - ribbonWheelTime < 140) return;
      ribbonWheelTime = event.timeStamp;
      pointerNavigation = false;
      getElement('homeSurface').classList.add('ctv-remote-navigation');
      stepRibbon(delta > 0 ? 1 : -1);
    },
    false
  );
  document.addEventListener('webOSRelaunch', function () {
    cancelGridWheel();
    restoreFocus();
  });
  if (window.CYTVTwoPackage)
    document.addEventListener('webOSRelaunch', function () {
      // Pairing can return to an existing document after its first inventory
      // request failed. Refresh even if WAM never sent a visibility transition.
      if (window.HomeHelper && window.HomeHelper.needsCatalog())
        refreshInstalledApps();
    });
  HomePageVisibility.onChange(function () {
    if (HomePageVisibility.isHidden()) {
      homeWasHidden = true;
      pointerNavigation = false;
      cancelGridWheel();
    }
    if (window.ThemeRuntime) {
      // Retain validated styles/assets while hidden: the compositor may expose Home
      // before delivering the next visible/relaunch event. Dialog owners stay separate.
      if (!HomePageVisibility.isHidden()) ThemeRuntime.resume('visibility');
    }
    HomePageVisibility.isHidden() ? stopPreview() : restoreFocus();
  });
  // A system overlay can take window focus without hiding Home; resume the preview after it.
  window.addEventListener('blur', function () {
    cancelGridWheel();
    windowFocused = false;
    stopPreview();
  });
  window.addEventListener('focus', function () {
    windowFocused = true;
    refreshInputStatus();
    if ('shelf' === focusZone && shelfTiles[focusedShelf] && inputPreview)
      inputPreview.focus(shelfTiles[focusedShelf].input);
  });
  if (window.RibbonPopup) {
    if (window.RibbonPopup.bindSession)
      window.RibbonPopup.bindSession(callLuna);
    window.RibbonPopup.refresh = function (id) {
      rebuild(id || (tiles[focusedTile] && tiles[focusedTile].app.id));
    };
  }
  initializeApps();
  renderShelf();
  if (inputSources) {
    inputSources.onchange(function () {
      syncInputTiles();
      if (pickerOpen) picker.refresh();
      renderShelf();
      if ('inputs' === focusZone) {
        var focusedId =
            inputRows[focusedInput] && inputRows[focusedInput].appId,
          next = focusedInput;
        fillInputsPanel()
          ? (inputRows.forEach(function (row, index) {
              if (row.appId === focusedId) next = index;
            }),
            focusInput(next))
          : closeInputs();
      }
    });
    inputSources.start();
    // Broker reads can start a luna-send process. Limit idle reads to twice a minute.
    setInterval(pollVisibleInputs, 30000);
  }
  updateClock();
  setInterval(updateClock, 1e4);
  document.addEventListener('home-clock-format-change', updateClock);
  callLuna(
    'luna://com.palm.connectionmanager/getStatus',
    {
      subscribe: true
    },
    function (e) {
      if (false !== e.returnValue || e.wifi || e.wired) {
        var t = 'Wi-Fi';
        e.wired && 'connected' === e.wired.state
          ? (t = tr('Ethernet'))
          : e.wifi && 'connected' === e.wifi.state
            ? (t = e.wifi.ssid || 'Wi-Fi')
            : false === e.isInternetConnectionAvailable && (t = tr('Offline'));
        getElement('wifiLabel').textContent = t;
      }
    }
  );
  focusZone = 'none';
  focusTile(0);
  // Independent appearance restoration can run while the theme is prepared.
  // Presentation still waits for both, with decoder ownership already fenced.
  var personalAppearance = window.PersonalWallpaper
    ? PersonalWallpaper.start().catch(function () {})
    : Promise.resolve();
  function presentHome() {
    // The platform owns CARD foreground activation; expose only restored appearance.
    return personalAppearance.then(function () {
      tileIconsReady = true;
      tiles.forEach(function (tile) {
        if (layoutPreset !== 'scenic-grid') loadTileIcon(tile);
        tile.el.classList.add('shown');
      });
      getElement('homeSurface').classList.remove('ctv-starting');
      if (window.HomeName) HomeName.refresh();
    });
  }
  // Weather changes reserve layout space without resetting the user's app/row.
  document.addEventListener('home-weather-layout', function () {
    var state = layoutState.state();
    updateGeometry(state.columns, state.preset, state.ribbon);
    layoutTiles();
    renderShelf();
    if (focusZone === 'grid') focusTile(focusedTile);
    else setScroll(scrollOffset);
  });
  function startOptional(start) {
    Promise.resolve()
      .then(start)
      .catch(function () {});
  }
  window.HomeUIReady = (
    window.ThemeManager
      ? ThemeManager.start(presentHome)
      : Promise.resolve().then(presentHome)
  ).then(function () {
    window.RootLauncherRendered = true;
    // Optional modules start independently after required presentation.
    if (window.HomeWeather)
      startOptional(function () {
        return HomeWeather.start();
      });
    if (window.HomeScreensaver)
      startOptional(function () {
        return HomeScreensaver.start();
      });
    if (window.CYTVInstallSettings)
      startOptional(function () {
        return CYTVInstallSettings.listen(function () {
          showToast(tr("Couldn't save changes. Please try again."));
        });
      });
  });
})();
