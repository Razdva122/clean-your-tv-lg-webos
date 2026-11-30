// Canonical No-root Home renders its wallpaper or Ribbon in one WAM window.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var revision = 0,
    pending,
    route,
    clearView,
    checking = false,
    coldReceived = false;
  function params(raw) {
    try {
      return typeof raw === 'string' ? JSON.parse(raw) : raw;
    } catch (_) {
      return null;
    }
  }
  function receive(raw) {
    pending = params(raw) || {};
    ++revision;
    if (route) route();
  }
  // WAM can hide a document before profile restoration loads the renderer.
  function hide() {
    ++revision;
    pending = null;
    checking = false;
    if (clearView) clearView();
  }
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) hide();
  });
  window.addEventListener('pagehide', hide);
  window.addEventListener('blur', function () {
    if (pending || checking) hide();
  });
  var initial = params(native && native.launchParams);
  if (!native || (initial && Object.keys(initial).length)) receive(initial);
  document.addEventListener(
    'webOSLaunch',
    function (event) {
      if (coldReceived) return;
      coldReceived = true;
      if (!revision) receive(event.detail || (native && native.launchParams));
    },
    true
  );
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      coldReceived = true;
      receive(event.detail || (native && native.launchParams));
    },
    true
  );

  window.installNoRootWindow = function (call) {
    var service = 'luna://com.gathin.tvhome.renewal/';
    var mode = 'closed',
      generation = null,
      underlay = false,
      retry;
    var ready = !!window.RootLauncherRendered,
      settingsFromOverlay = false;
    function wallpaper(owner, hold) {
      if (window.HomeWallpaper)
        window.HomeWallpaper[hold ? 'suspend' : 'resume'](owner);
    }
    function paint(next) {
      mode = next;
      document.documentElement.setAttribute('data-home-presentation', next);
      document.body.setAttribute('data-home-presentation', next);
      // The visible popup may share a decoder with the application underneath.
      wallpaper('decoder-context', underlay);
      wallpaper('no-root-window', next !== 'full');
    }
    clearView = function () {
      clearTimeout(retry);
      underlay = false;
      generation = null;
      settingsFromOverlay = false;
      paint('closed');
    };
    function dismiss(expected) {
      if (
        (expected !== undefined && expected !== revision) ||
        (mode === 'closed' && !checking)
      )
        return false;
      var previous = generation;
      hide();
      if (native && typeof native.hide === 'function') native.hide();
      else if (native) window.close();
      if (previous !== null)
        call(
          service + 'presentationDismissed',
          { generation: previous },
          function () {},
          1200
        );
      return true;
    }
    function ribbon() {
      var theme = window.ThemeManager && window.ThemeManager.current();
      return theme && theme.id === 'builtin:ribbon' && !theme.trial;
    }
    function show(next) {
      paint(next);
      if (native && typeof native.activate === 'function') native.activate();
    }
    route = function () {
      if (!ready || !pending) return;
      var request = pending,
        current = revision;
      pending = null;
      settingsFromOverlay = false;
      checking = false;
      clearTimeout(retry);
      generation = null;
      if (
        request.preload ||
        request.ribbonPreload ||
        request.ribbonSave ||
        request.ribbonSaved
      ) {
        hide();
        return;
      }
      if (!Object.prototype.hasOwnProperty.call(request, 'cytvHome')) {
        underlay = false;
        show('full');
        return;
      }
      var hint = request.cytvHome;
      if (
        Object.keys(request).length !== 1 ||
        !hint ||
        hint.reason !== 'home' ||
        !Number.isSafeInteger(hint.generation) ||
        hint.generation < 0
      ) {
        hide();
        return;
      }
      // Never reveal the previous wallpaper while a physical request is pending.
      paint('closed');
      checking = true;
      var started = Date.now(),
        limit = 1900;
      function query() {
        if (revision !== current) return;
        var remaining = limit - (Date.now() - started);
        if (remaining <= 0 || remaining > limit) return dismiss(current);
        call(
          service + 'ribbonPresentationContext',
          {},
          function (reply) {
            if (current !== revision) return;
            var elapsed = Date.now() - started;
            if (
              reply &&
              reply.errorText === 'Home control busy' &&
              elapsed >= 0 &&
              elapsed + 120 < limit
            ) {
              retry = setTimeout(query, 120);
              return;
            }
            var fact = window.HomePresentation.nativeContext(
              reply,
              hint.generation,
              elapsed
            );
            if (
              !fact ||
              elapsed > limit ||
              typeof reply.session !== 'string' ||
              !/^[a-f0-9]{32}$/.test(reply.session)
            ) {
              dismiss(current);
              return;
            }
            checking = false;
            generation = hint.generation;
            underlay = fact.content !== false;
            show(fact.eligible && ribbon() ? 'overlay' : 'full');
          },
          remaining
        );
      }
      query();
    };
    paint('closed');
    document.addEventListener('ribbon-rendered', function () {
      ready = true;
      route();
    });
    document.addEventListener('home-theme-change', function () {
      if (mode === 'overlay' && !ribbon()) paint('full');
    });
    route();
    return {
      dismiss: dismiss,
      token: function () {
        return revision;
      },
      settings: function (open) {
        if (open && mode === 'overlay') {
          settingsFromOverlay = true;
          paint('full');
        } else if (!open && settingsFromOverlay) {
          settingsFromOverlay = false;
          if (ribbon()) paint('overlay');
        }
      }
    };
  };
})();
