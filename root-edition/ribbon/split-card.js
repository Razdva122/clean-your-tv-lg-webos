// No personal inventory is embedded in a public package. Limit the handoff
// to display data and small raster icons, never URLs, service state or tokens.
window.splitSnapshot = function (apps, showAddApp, sources) {
  'use strict';
  function allowed(id) {
    return (
      typeof id === 'string' &&
      /^(input:)?[a-zA-Z0-9_.-]{1,250}$/.test(id) &&
      !/^(input:)?click\.cytv\./.test(id)
    );
  }
  var icons = [],
    remaining = 96000;
  var cards = apps
    .filter(function (app) {
      return allowed(app.id);
    })
    .slice(0, 400)
    .map(function (item) {
      var icon = item.icon;
      if (
        typeof icon === 'string' &&
        icon.length <= remaining &&
        icons.length < 200 &&
        /^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/]+={0,2}$/.test(
          icon
        )
      ) {
        remaining -= icon.length;
        icons.push([item.id, icon]);
      }
      var card = [item.id, String(item.title || item.id).slice(0, 256)];
      if (item.input && /^ext:\/\/hdmi:[1-9]$/.test(item.input.source))
        card.push(item.input.source);
      return card;
    });
  var inputs = sources
    .filter(function (item) {
      return allowed(item.appId);
    })
    .slice(0, 100)
    .map(function (item) {
      return [
        'input:' + item.appId,
        String(item.label || item.appId).slice(0, 256)
      ];
    });
  return { cards: cards, icons: icons, inputs: inputs, showAddApp: showAddApp };
};

// The real Home grid doubles as the first frame. Keep the wallpaper, profile,
// settings and editing in this CARD throughout the handoff.
window.installSplitCard = function (call, snapshot, edit, busy, focus) {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var surface = document.getElementById('homeSurface');
  var current,
    deadline,
    pending,
    health,
    painted,
    local = false,
    preloaded = false,
    catalogReady = false,
    waitingCatalog = false,
    catalogDirty = false;
  function parameters(raw) {
    try {
      var value = typeof raw === 'string' ? JSON.parse(raw) : raw;
      if (value && typeof value === 'object' && !Array.isArray(value))
        return value;
    } catch (_) {}
    return {};
  }
  function ribbon() {
    var theme = window.ThemeManager && window.ThemeManager.current();
    return theme && !theme.trial && theme.id === 'builtin:ribbon';
  }
  var wallpaper = window.HomeWallpaper;
  // Defer decoder allocation, retaining the validated poster on cold launch.
  try {
    if (
      native &&
      wallpaper &&
      parameters(window.localStorage.getItem('tvhome.theme.choice.v1')).id ===
        'builtin:ribbon'
    )
      wallpaper.suspend('split-card');
  } catch (_) {}
  function resumeVideo() {
    if (wallpaper) wallpaper.resume('split-card');
  }
  function release() {
    clearTimeout(deadline);
    current = painted = null;
    catalogDirty = false;
    resumeVideo();
    surface.removeAttribute('data-root-ribbon-delegated');
    surface.removeAttribute('data-root-ribbon-preview');
  }
  function choosing() {
    return window.SplitRouting && window.SplitRouting.choosing();
  }
  function newToken() {
    var bytes = new Uint8Array(16);
    window.crypto.getRandomValues(bytes);
    return Array.prototype.map
      .call(bytes, function (byte) {
        return ('0' + byte.toString(16)).slice(-2);
      })
      .join('');
  }
  function launch(token, preload) {
    var params = { ribbonToken: token, ribbonLayout: snapshot() };
    var request = { id: 'click.cytv.root.overlay', params: params };
    if (preload) {
      request.preload = 'full';
      params.ribbonPreload = true;
    }
    call(
      'luna://com.webos.applicationManager/launch',
      request,
      function (reply) {
        if (preload) {
          if (!reply || !reply.returnValue) preloaded = false;
        } else if (
          deadline &&
          current === token &&
          (!reply || !reply.returnValue)
        ) {
          release();
        }
      },
      6500
    );
  }
  function checkSaved() {
    if (!window.SplitAvailability || !ribbon()) return refresh();
    window.SplitAvailability.refresh(function () {
      document.dispatchEvent(new Event('split-availability'));
      refresh();
    });
  }
  function refresh() {
    if (!window.RootLauncherRendered || document.hidden || !native) return;
    if (!ribbon()) {
      health = null;
      release();
      pending = null;
      local = false;
      return;
    }
    if (pending) {
      var action = pending;
      pending = null;
      resumeVideo();
      local = true;
      if (action.ribbonSettings) window.RenewalPanel.open(false);
      else edit(action.ribbonEdit, action.ribbonSlot);
    }
    if (current) return;
    if (window.SplitAvailability && !window.SplitAvailability.available())
      return resumeVideo();
    if (choosing()) {
      local = false;
      return resumeVideo();
    }
    if (busy()) {
      local = true;
      return resumeVideo();
    }
    if (!window.crypto || !window.crypto.getRandomValues) return resumeVideo();
    local = false;
    var first = snapshot().cards[0];
    if (
      !first &&
      !catalogReady &&
      window.TV_APPS &&
      !window.TV_APPS.apps.length
    ) {
      waitingCatalog = true;
      resumeVideo();
      return;
    }
    if (focus && first) focus(first[0], 0);
    var token = newToken();
    current = token;
    surface.setAttribute('data-root-ribbon-preview', '');
    if (!preloaded) {
      preloaded = true;
      launch(token, true);
    }
    // Leave the actual grid usable if the companion fails to start.
    deadline = setTimeout(function () {
      if (current === token) release();
    }, 6500);
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        if (current !== token) return;
        if (document.hidden || !ribbon() || choosing() || busy())
          return release();
        launch(token, false);
      });
    });
  }
  function actionFor(detail) {
    if (detail.ribbonSettings === true || detail.ribbonEdit === null)
      return detail;
    if (
      typeof detail.ribbonEdit === 'string' &&
      detail.ribbonEdit.length <= 256 &&
      Number.isInteger(detail.ribbonSlot) &&
      detail.ribbonSlot >= 0 &&
      detail.ribbonSlot < 400
    )
      return detail;
    return null;
  }
  window.SplitCard = {
    // Update health belongs to this presentation, never a later theme switch.
    afterRestore: function (done) {
      if (!ribbon() || (current && painted === current)) return done();
      health = done;
      setTimeout(function () {
        if (health === done) health = null;
      }, 12000);
    },
    prime: function () {
      // Home can be pressed directly from the chooser before CARD ever
      // relaunches. Seed the standalone cache without activating the strip.
      if (
        native &&
        ribbon() &&
        (!window.SplitAvailability || window.SplitAvailability.available()) &&
        !current &&
        window.crypto &&
        window.crypto.getRandomValues
      )
        launch(newToken(), true);
    },
    catalogChanged: function () {
      // Discovery can finish before the first render or the overlay probe.
      catalogReady = true;
      if (!ribbon() || !window.RootLauncherRendered || document.hidden) return;
      if (!current && waitingCatalog) return refresh();
      if (!current) return;
      if (deadline) {
        catalogDirty = true;
        return;
      }
      catalogDirty = false;
      call(
        'luna://com.webos.applicationManager/launch',
        {
          id: 'click.cytv.root.overlay',
          params: {
            ribbonToken: current,
            ribbonLayout: snapshot(),
            ribbonUpdate: true
          }
        },
        function () {},
        3000
      );
    },
    presenting: function () {
      return !!current;
    },
    refresh: function () {
      if (local && !pending && !busy()) refresh();
    }
  };
  pending = actionFor(parameters(native && native.launchParams));
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      var detail = parameters(event.detail);
      if (detail.preload || detail.ribbonPreload) return;
      var action = actionFor(detail);
      if ('ribbonToken' in detail || 'ribbonPainted' in detail || action) {
        event.stopImmediatePropagation();
        if ('ribbonToken' in detail && detail.ribbonToken !== current) return;
        if (
          detail.ribbonPainted === true &&
          current &&
          detail.ribbonToken === current
        ) {
          clearTimeout(deadline);
          deadline = null;
          surface.setAttribute('data-root-ribbon-delegated', '');
          painted = current;
          if (catalogDirty) window.SplitCard.catalogChanged();
          if (health && ribbon()) {
            var done = health;
            health = null;
            done();
          }
          if (wallpaper) wallpaper.resume('window-focus');
          resumeVideo();
          return;
        }
        if (!action) return;
      }
      if (window.SplitRouting) window.SplitRouting.relaunch();
      release();
      pending = action;
      if (native && native.activate) native.activate();
      setTimeout(checkSaved, 0);
    },
    true
  );
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) release();
    else setTimeout(checkSaved, 0);
  });
  document.addEventListener('ribbon-rendered', checkSaved);
  document.addEventListener('home-theme-change', refresh);
};
