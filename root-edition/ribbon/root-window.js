// Standard Root Home owns both the full view and Ribbon in one WAM window.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var pending,
    route,
    cancel,
    earlyBack,
    received = false,
    recovering = false;
  function parameters(raw) {
    try {
      var value = typeof raw === 'string' ? JSON.parse(raw) : raw;
      return value && typeof value === 'object' && !Array.isArray(value)
        ? value
        : {};
    } catch (_) {
      return {};
    }
  }
  function homeRequest(params) {
    // WAM also sends empty relaunch parameters for ordinary app launches.
    return (
      Object.keys(params).length === 2 &&
      params.launchType === 'homeKey' &&
      params.activateType === 'home'
    );
  }
  function receive(raw) {
    var params = parameters(raw);
    if (params.preload || params.ribbonPreload || params.ribbonDismiss) return;
    if (recovering) {
      window.showRootRecovery();
      return;
    }
    received = true;
    pending = { home: homeRequest(params) };
    if (route) route();
  }
  var initial = parameters(native && native.launchParams);
  if (!native || Object.keys(initial).length) receive(initial);
  document.addEventListener(
    'webOSLaunch',
    function (event) {
      if (!received) receive(event.detail || (native && native.launchParams));
    },
    true
  );
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      receive(event.detail);
    },
    true
  );
  function background() {
    pending = null;
    received = true;
    if (cancel) cancel();
  }
  function appearance(mode) {
    document.documentElement.setAttribute('data-home-presentation', mode);
    if (document.body)
      document.body.setAttribute('data-home-presentation', mode);
  }
  window.showRootRecovery = function () {
    recovering = true;
    background();
    appearance('full');
    if (native && typeof native.activate === 'function') native.activate();
  };
  document.addEventListener('visibilitychange', function () {
    // A cold or preloaded window may be hidden before its first launch.
    if (document.hidden && received) background();
  });
  window.addEventListener('pagehide', background);
  function hideNative() {
    if (native && typeof native.hide === 'function') native.hide();
    else if (native) window.close();
  }
  document.addEventListener(
    'keydown',
    function (event) {
      if (recovering || (event.keyCode !== 461 && event.keyCode !== 27)) return;
      if (earlyBack ? !earlyBack() : !pending) return;
      if (!earlyBack) {
        background();
        hideNative();
      }
      event.preventDefault();
      event.stopImmediatePropagation();
    },
    true
  );

  window.installRootWindow = function (call, cancelHold) {
    var mode = 'closed',
      revision = 0,
      checking = false,
      ready = false;
    var source = null,
      epoch = 0,
      monitor,
      pendingBack,
      settings = false,
      outcome;
    function paint(next) {
      mode = next;
      appearance(next);
      if (window.HomeWallpaper)
        window.HomeWallpaper[next !== 'full' || source ? 'suspend' : 'resume'](
          'root-home-window'
        );
    }
    cancel = function () {
      ++revision;
      pendingBack = null;
      // The launch reply can hide Home before blur or visibilitychange.
      if (cancelHold) cancelHold();
      checking = settings = false;
      source = outcome = null;
      clearTimeout(monitor);
      paint('closed');
    };
    function dismiss(expected) {
      if (
        (expected !== undefined && expected !== revision) ||
        (mode === 'closed' && !pending && !checking && !outcome)
      )
        return false;
      background();
      hideNative();
      return true;
    }
    function ribbon() {
      var current = window.ThemeManager && window.ThemeManager.current();
      return current && current.id === 'builtin:ribbon' && !current.trial;
    }
    function context(done, timeout) {
      var payload = { presentation: 'context' };
      if (epoch) payload.epoch = epoch;
      call(
        'luna://com.cleanyourtv.root.preview.service/status',
        payload,
        function (reply) {
          done(reply && reply.returnValue === true && reply.result);
        },
        timeout
      );
    }
    // After wake, hiding the only usable window can strand the loading cover.
    // Only a user Back may request stock Home, never a tile launch or blur.
    function back() {
      if (pendingBack) return true;
      if (mode !== 'full' || source || checking) return dismiss();
      var current = revision,
        request = { started: Date.now() };
      pendingBack = request;
      function active() {
        return pendingBack === request && current === revision;
      }
      context(function (state) {
        if (!active()) return;
        if (!state || state.loadingCover !== true) {
          dismiss(current);
          return;
        }
        var now = Date.now(),
          sampled =
            state.sampledAt === undefined ? request.started : state.sampledAt;
        if (
          !Number.isSafeInteger(sampled) ||
          sampled < request.started ||
          sampled > now ||
          now - sampled > 650
        ) {
          pendingBack = null;
          return;
        }
        request.launching = true;
        call(
          'luna://com.webos.applicationManager/launch',
          { id: 'com.webos.app.home' },
          function (reply) {
            if (!active()) return;
            pendingBack = null;
            if (reply && reply.returnValue === true) dismiss(current);
          },
          10000
        );
      }, 1700);
      return true;
    }
    function underlay(state) {
      return state &&
        state.content === true &&
        typeof state.source === 'string' &&
        /^[a-f0-9]{32}$/.test(state.source)
        ? state.source
        : null;
    }
    function observe(current, retry) {
      monitor = setTimeout(
        function () {
          if (current !== revision || !source || settings) return;
          context(function (state) {
            if (current !== revision || settings) return;
            if ((!state || state.content === null) && !retry)
              observe(current, true);
            else if (underlay(state) !== source) dismiss(current);
            else observe(current);
          }, 1700);
        },
        retry ? 100 : 400
      );
    }
    function show() {
      if (!ready || !outcome) return;
      var next = outcome;
      outcome = null;
      if (next.sampledAt !== undefined) {
        var age = Date.now() - next.sampledAt;
        if (age < 0 || age > 650) {
          verify(revision, next.source, true);
          return;
        }
      }
      var prior = mode;
      source = ribbon() ? next.source : null;
      paint(source && !settings ? 'overlay' : 'full');
      if (
        (prior === 'closed' || (document.hasFocus && !document.hasFocus())) &&
        native &&
        typeof native.activate === 'function'
      )
        native.activate();
      if (source && !settings) observe(revision);
    }
    function claim() {
      var key = 'tvhome.root.ribbon.sequence.v1';
      try {
        var saved = Number(window.localStorage.getItem(key)) || 0;
        if (
          !Number.isSafeInteger(saved) ||
          saved < 0 ||
          saved === Number.MAX_SAFE_INTEGER
        )
          return false;
        epoch = Math.max(Date.now(), saved + 1);
        window.localStorage.setItem(key, String(epoch));
        return true;
      } catch (_) {
        return false;
      }
    }
    function verify(current, expected, refresh) {
      checking = true;
      var requestedAt = Date.now();
      context(function (state) {
        if (current !== revision) return;
        var foreground = underlay(state);
        // An unclassified underlay can open full Home or leave it visible.
        if (
          !refresh &&
          (mode === 'closed' || (mode === 'full' && source === null)) &&
          state &&
          state.content === null &&
          state.ribbonVisible === false
        ) {
          checking = false;
          if (mode === 'full') return;
          outcome = { source: null };
          show();
          return;
        }
        var valid = state && (state.content === false || foreground);
        var now = Date.now();
        // A cold bridge can spend time starting the service before the actual
        // foreground read. Older services provide only the request's start.
        var sampledAt =
          state &&
          Number.isSafeInteger(state.sampledAt) &&
          state.sampledAt >= requestedAt &&
          state.sampledAt <= now
            ? state.sampledAt
            : requestedAt;
        var age = now - sampledAt;
        if (
          !valid ||
          (refresh && (expected !== foreground || age < 0 || age > 650))
        ) {
          dismiss(current);
          return;
        }
        checking = false;
        outcome = { source: foreground || null, sampledAt: sampledAt };
        show();
      }, 1700);
    }
    route = function () {
      if (!pending) return;
      pendingBack = null;
      var request = pending,
        current = ++revision;
      pending = outcome = null;
      checking = false;
      clearTimeout(monitor);
      if (!request.home) {
        epoch = 0;
        settings = false;
        outcome = { source: null };
        show();
        return;
      }
      if (!claim()) {
        background();
        hideNative();
        return;
      }
      verify(current);
    };
    document.addEventListener('ribbon-rendered', function () {
      ready = true;
      show();
    });
    document.addEventListener('home-theme-change', function () {
      pendingBack = null;
      if (mode === 'overlay' && !ribbon()) paint('full');
    });
    window.addEventListener('blur', function () {
      // LG Home can take focus before acknowledging its own launch.
      if (pendingBack && !pendingBack.launching) pendingBack = null;
    });
    earlyBack = function () {
      return !ready && dismiss();
    };
    paint('closed');
    route();
    return {
      back: back,
      dismiss: dismiss,
      token: function () {
        return revision;
      },
      beginLaunch: function () {
        pendingBack = null;
        return revision;
      },
      // Only the window that requested the launch may show its error.
      launchFailed: function (expected) {
        return expected === revision && mode !== 'closed';
      },
      acceptsInput: function () {
        return mode !== 'closed';
      },
      full: function () {
        return mode === 'full';
      },
      retainFocus: function (event) {
        return !!source && homeRequest(parameters(event.detail));
      },
      settings: function (open) {
        // The launcher reports false on unrelated DOM mutations too.
        if (open) pendingBack = null;
        if (!source || settings === open) return;
        settings = open;
        var current = ++revision;
        var previous = source;
        clearTimeout(monitor);
        checking = false;
        if (settings) paint('full');
        else verify(current, previous, true);
      }
    };
  };
})();
