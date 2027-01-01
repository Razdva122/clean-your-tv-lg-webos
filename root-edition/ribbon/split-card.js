window.splitToken = function () {
  var bytes = new Uint8Array(16);
  window.crypto.getRandomValues(bytes);
  return Array.prototype.map
    .call(bytes, function (byte) {
      return ('0' + byte.toString(16)).slice(-2);
    })
    .join('');
};
window.splitThumbnail = function (image, original, limit) {
  if (
    !image ||
    !image.complete ||
    !image.naturalWidth ||
    image.getAttribute('src') !== original
  )
    return original;
  if (image.ribbonSource === original && image.ribbonIcon.length <= limit)
    return image.ribbonIcon;
  try {
    var canvas = document.createElement('canvas');
    function scale(size) {
      var ratio = Math.min(
        1,
        size / Math.max(image.naturalWidth, image.naturalHeight)
      );
      canvas.width = Math.max(1, Math.round(image.naturalWidth * ratio));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * ratio));
      canvas
        .getContext('2d')
        .drawImage(image, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL('image/webp', 0.78);
    }
    var small = scale(84);
    // Even a lossless PNG fallback must leave space for the remaining apps.
    if (small.length > limit) small = scale(44);
    if (small.length > limit)
      small = scale(Math.max(6, Math.floor(Math.sqrt((limit - 240) / 5.5))));
    image.ribbonSource = original;
    image.ribbonIcon =
      small.length < original.length &&
      /^data:image\/(png|webp);base64,/.test(small)
        ? small
        : original;
    return image.ribbonIcon;
  } catch (ignore) {
    return original;
  }
};

// No personal inventory is embedded in a public package. Limit the handoff
// to display data and small raster icons, never URLs, service state or tokens.
window.splitSnapshot = function (apps, showAddApp, sources, tiles) {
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
  // Reuse already decoded tiles. Never fetch icon URLs or wait for images.
  var decoded = Object.create(null);
  (tiles || []).forEach(function (tile) {
    if (tile.app && tile.image) decoded[tile.app.id] = tile.image;
  });
  var cards = apps
    .filter(function (app) {
      return allowed(app.id);
    })
    .slice(0, 400)
    .map(function (item, position) {
      var icon = item.icon;
      if (
        position < 8 &&
        remaining > 0 &&
        typeof icon === 'string' &&
        icon.length > 4000 &&
        /^data:image\/(png|jpeg|webp|gif);base64,/.test(icon)
      )
        icon = window.splitThumbnail(decoded[item.id], icon, 12000);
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
window.installSplitCard = function (
  call,
  snapshot,
  edit,
  busy,
  focus,
  applications
) {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var surface = document.getElementById('homeSurface');
  var artJob = 0,
    suspended,
    current,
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
  // The first paint only needs the front row. Afterwards decode missing
  // embedded icons one at a time and send one bounded, versioned cache update.
  // Never send URLs, and never wake CARD from Overlay when the user scrolls.
  function update(layout, artwork) {
    call(
      'luna://com.webos.applicationManager/launch',
      {
        id: 'click.cytv.root.overlay',
        params: {
          ribbonToken: current,
          ribbonLayout: layout,
          ribbonUpdate: true,
          ribbonArtwork: !!artwork
        }
      },
      function () {},
      3000
    );
  }
  function completeArtwork() {
    if (!applications || !painted) return;
    var epoch = ++artJob,
      token = painted,
      layout = snapshot(),
      byId = Object.create(null);
    applications().forEach(function (app) {
      byId[app.id] = app.icon;
    });
    var queue = layout.cards
      .filter(function (card) {
        var icon = byId[card[0]];
        return (
          typeof icon === 'string' &&
          /^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/]+={0,2}$/.test(
            icon
          )
        );
      })
      .slice(0, 200);
    if (queue.length <= layout.icons.length) return;
    var budget = 96000,
      icons = [],
      index = 0;
    function next() {
      if (epoch !== artJob || current !== token || document.hidden || !ribbon())
        return;
      if (index === queue.length) {
        if (icons.length <= layout.icons.length) return;
        layout.icons = icons;
        update(layout, true);
        return;
      }
      var limit = Math.floor(budget / (queue.length - index)),
        id = queue[index++][0],
        original = byId[id];
      function save(icon) {
        if (icon && icon.length <= limit) {
          budget -= icon.length;
          icons.push([id, icon]);
        }
        setTimeout(next, 0);
      }
      if (original.length <= limit) return save(original);
      var image = new Image();
      image.onload = function () {
        save(window.splitThumbnail(image, original, limit));
      };
      image.onerror = function () {
        save(null);
      };
      image.src = original;
    }
    setTimeout(next, 0);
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
      health = suspended = null;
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
    // A paint receipt can outlive Overlay. Once CARD has regained focus,
    // a visibility or catalog callback is not a new Home request. Keep the
    // local row interactive until an explicit relaunch or theme change.
    if (current || suspended) return;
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
    waitingCatalog = false;
    var token = window.splitToken();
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
    resume: refresh,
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
        launch(window.splitToken(), true);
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
      update(snapshot());
      completeArtwork();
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
      if ('ribbonProbeReply' in detail) {
        event.stopImmediatePropagation();
        window.SplitAvailability.receive(detail);
        return;
      }
      if (detail.preload || detail.ribbonPreload) return;
      var action = actionFor(detail);
      if ('ribbonToken' in detail || 'ribbonPainted' in detail || action) {
        event.stopImmediatePropagation();
        if (
          'ribbonToken' in detail &&
          detail.ribbonToken !== current &&
          !(action && !current && suspended && detail.ribbonToken === suspended)
        )
          return;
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
          else completeArtwork();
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
      suspended = null;
      if (window.SplitRouting) window.SplitRouting.relaunch();
      release();
      pending = action;
      if (native && native.activate) native.activate();
      setTimeout(checkSaved, 0);
    },
    true
  );
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) {
      // WAM may hide CARD before delivering the editor's relaunch.
      if (painted) suspended = painted;
      release();
    } else setTimeout(checkSaved, 0);
  });
  // Back can close Overlay without a CARD visibility transition. Restore the
  // grid when focus comes back, without relaunching Home over another app.
  if (window.addEventListener)
    window.addEventListener('focus', function () {
      if (painted && !document.hidden) {
        suspended = painted;
        release();
      }
    });
  document.addEventListener('ribbon-rendered', checkSaved);
  document.addEventListener('home-theme-change', function () {
    suspended = null;
    refresh();
  });
};
