// Standard Root Home owns both the full view and Ribbon in one WAM window.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var pending,
    route,
    cancel,
    earlyBack,
    received = false;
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
  function receive(raw, relaunch) {
    var params = parameters(raw);
    if (params.preload || params.ribbonPreload || params.ribbonDismiss) return;
    received = true;
    pending = {
      home:
        (Object.keys(params).length === 2 &&
          params.launchType === 'homeKey' &&
          params.activateType === 'home') ||
        (relaunch && Object.keys(params).length === 0)
    };
    if (route) route();
  }
  var initial = parameters(native && native.launchParams);
  if (!native || Object.keys(initial).length) receive(initial, false);
  document.addEventListener(
    'webOSLaunch',
    function (event) {
      if (!received)
        receive(event.detail || (native && native.launchParams), false);
    },
    true
  );
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      receive(event.detail, true);
    },
    true
  );
  function background() {
    pending = null;
    received = true;
    if (cancel) cancel();
  }
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) background();
  });
  window.addEventListener('pagehide', background);
  function hideNative() {
    if (native && typeof native.hide === 'function') native.hide();
    else if (native) window.close();
  }
  document.addEventListener(
    'keydown',
    function (event) {
      if (event.keyCode !== 461 && event.keyCode !== 27) return;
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

  window.installRootWindow = function (call) {
    var mode = 'closed',
      revision = 0,
      checking = false,
      ready = false;
    var source = null,
      epoch = 0,
      monitor,
      settings = false,
      outcome;
    function paint(next) {
      mode = next;
      document.documentElement.setAttribute('data-home-presentation', next);
      document.body.setAttribute('data-home-presentation', next);
      if (window.HomeWallpaper)
        window.HomeWallpaper[next !== 'full' || source ? 'suspend' : 'resume'](
          'root-home-window'
        );
    }
    cancel = function () {
      ++revision;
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
    function context(done) {
      call(
        'luna://com.cleanyourtv.root.preview.service/status',
        { presentation: 'context', epoch: epoch },
        function (reply) {
          done(reply && reply.returnValue === true && reply.result);
        },
        1700
      );
    }
    function underlay(state) {
      return state &&
        state.content === true &&
        typeof state.source === 'string' &&
        /^[a-f0-9]{32}$/.test(state.source)
        ? state.source
        : null;
    }
    function observe(current) {
      monitor = setTimeout(function () {
        if (current !== revision || !source) return;
        context(function (state) {
          if (current !== revision) return;
          if (underlay(state) !== source) dismiss(current);
          else observe(current);
        });
      }, 650);
    }
    function show() {
      if (!ready || !outcome) return;
      var next = outcome;
      outcome = null;
      if (next.source && Date.now() - next.observedAt > 650) {
        verify(revision, next.source);
        return;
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
      if (source) observe(revision);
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
    function verify(current, expected) {
      checking = true;
      context(function (state) {
        if (current !== revision) return;
        var foreground = underlay(state);
        if (!state || (expected && expected !== foreground)) {
          dismiss(current);
          return;
        }
        checking = false;
        outcome = { source: foreground, observedAt: Date.now() };
        show();
      });
    }
    route = function () {
      if (!pending) return;
      var request = pending,
        current = ++revision;
      pending = outcome = null;
      checking = false;
      clearTimeout(monitor);
      if (!request.home || !claim()) {
        settings = false;
        outcome = { source: null };
        show();
        return;
      }
      verify(current);
    };
    document.addEventListener('ribbon-rendered', function () {
      ready = true;
      show();
    });
    document.addEventListener('home-theme-change', function () {
      if (mode === 'overlay' && !ribbon()) paint('full');
    });
    earlyBack = function () {
      return !ready && dismiss();
    };
    paint('closed');
    route();
    return {
      dismiss: dismiss,
      token: function () {
        return revision;
      },
      full: function () {
        return mode === 'full';
      },
      settings: function (open) {
        if (!source || settings === open) return;
        settings = open;
        if (mode !== 'closed')
          paint(settings || !ribbon() ? 'full' : 'overlay');
      }
    };
  };
})();
