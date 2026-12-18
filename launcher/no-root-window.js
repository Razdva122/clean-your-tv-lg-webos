// Canonical No-root Home renders its wallpaper or Ribbon in one WAM window.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var service = 'luna://com.gathin.tvhome.renewal/';
  // On webOS TV 2.x the popup plane releases focus on surface removal.
  // TV 5.x and 6.x can also retain input focus after a popup is hidden.
  var closeOnDismiss =
    native &&
    window.navigator &&
    /\bWeb0S\b.*\b(?:AppleWebKit\/538\.2\b|Chrome\/(?:68|79)\.).*\bWebAppManager\b/.test(
      window.navigator.userAgent
    );
  var webOS5 =
    closeOnDismiss && /\bChrome\/68\./.test(window.navigator.userAgent);
  var focusKey = 'tvhome.popup-return-focus.v1';
  var revision = 0,
    activation = 0,
    pending,
    coldRevision,
    route,
    clearView,
    checking = false,
    backgrounded = false,
    passive = false,
    prepareTimer,
    prepareBridge,
    coldReceived = false;
  function params(raw) {
    try {
      return typeof raw === 'string' ? JSON.parse(raw) : raw;
    } catch (_) {
      return null;
    }
  }
  function cancelPrepareCheck() {
    clearTimeout(prepareTimer);
    if (prepareBridge) {
      var bridge = prepareBridge;
      prepareBridge = null;
      try {
        bridge.cancel();
      } catch (_) {}
    }
  }
  function verifyPreparation(generation, session) {
    if (!passive) return;
    var started = Date.now(),
      bridge = null;
    prepareBridge = null;
    function finish(reply) {
      if (!passive || bridge !== prepareBridge) return;
      // Helper can invalidate this read just before WAM delivers the
      // physical relaunch. Stay passive until then or the original timeout.
      if (reply && reply.returnValue === false && reply.superseded === true)
        return;
      cancelPrepareCheck();
      var expected = session && reply ? reply.generation : generation;
      if (
        !reply ||
        !window.HomePresentation.nativeContext(
          reply,
          expected,
          Date.now() - started
        ) ||
        typeof reply.session !== 'string' ||
        !/^[a-f0-9]{32}$/.test(reply.session) ||
        (session && reply.session !== session)
      ) {
        // A stopped controller can receive a late SAM completion. Only retire
        // this passive process, never a document now owned by a newer launch.
        passive = false;
        window.close();
        return;
      }
      var owner = reply.session;
      prepareTimer = setTimeout(function () {
        verifyPreparation(generation, owner);
      }, 5000);
    }
    try {
      prepareBridge = bridge = new window.PalmServiceBridge();
      prepareTimer = setTimeout(function () {
        finish(null);
      }, 1800);
      bridge.onservicecallback = function (raw) {
        try {
          finish(JSON.parse(raw));
        } catch (_) {
          finish(null);
        }
      };
      bridge.call(service + 'ribbonPresentationContext', '{}');
    } catch (_) {
      finish(null);
    }
  }
  function receive(raw, cold) {
    var request = params(raw) || {};
    if (request.cytvPrepareHome === true) {
      // A late background launch must leave a newer physical request alone.
      if (!revision) {
        backgrounded = passive = true;
        ++revision;
        if (
          Number.isSafeInteger(request.cytvPrepareGeneration) &&
          request.cytvPrepareGeneration >= 0
        )
          verifyPreparation(request.cytvPrepareGeneration, null);
        else {
          passive = false;
          window.close();
        }
      }
      return;
    }
    passive = false;
    cancelPrepareCheck();
    pending = request;
    ++activation;
    ++revision;
    if (cold) coldRevision = revision;
    if (route) route();
  }
  // WAM can hide a document before profile restoration loads the renderer.
  function hide() {
    backgrounded = true;
    ++revision;
    pending = null;
    checking = false;
    if (clearView) clearView();
  }
  window.HomePageVisibility.onChange(function () {
    if (window.HomePageVisibility.isHidden()) hide();
  });
  window.addEventListener('pagehide', function () {
    coldReceived = true;
    hide();
  });
  window.addEventListener('blur', function () {
    if (pending || checking) hide();
  });
  var initial = params(native && native.launchParams);
  if (!native || (initial && Object.keys(initial).length)) {
    coldReceived = true;
    receive(initial, true);
  }
  document.addEventListener(
    'webOSLaunch',
    function (event) {
      if (coldReceived) return;
      // Visibility can change before WAM delivers the first launch request.
      coldReceived = true;
      receive(event.detail || (native && native.launchParams), true);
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

  window.installNoRootWindow = function (call, readFocus, restoreFocus) {
    var mode = 'closed',
      generation = null,
      underlay = false,
      retry;
    var ready = !!window.RootLauncherRendered,
      settingsFromOverlay = false,
      deferredTheme,
      deferredBoot,
      visibleBoot;
    function finishBoot(boot) {
      if (!boot || visibleBoot !== boot) return;
      visibleBoot = null;
      try {
        if (
          window.localStorage.getItem('tvhome.theme.trial.v1') === boot.marker
        )
          window.localStorage.removeItem('tvhome.theme.trial.v1');
      } catch (_) {}
    }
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
      finishBoot(visibleBoot);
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
      return releaseWindow(generation);
    }
    function releaseWindow(previous, closePopup) {
      ++activation;
      hide();
      if (previous !== null)
        call(
          service + 'presentationDismissed',
          { generation: previous },
          function () {},
          1200
        );
      if (native) {
        if (closeOnDismiss || closePopup) {
          if (ready)
            try {
              window.localStorage.setItem(
                focusKey,
                JSON.stringify(readFocus())
              );
            } catch (_) {}
          window.close();
        } else if (typeof native.hide === 'function') native.hide();
        else window.close();
      }
      return true;
    }
    function ribbon() {
      var theme = window.ThemeManager && window.ThemeManager.current();
      return theme && theme.id === 'builtin:ribbon' && !theme.trial;
    }
    function show(next) {
      var boot = deferredBoot;
      deferredBoot = null;
      if (boot && boot.theme === window.ThemeManager.current().id) {
        try {
          if (window.localStorage.getItem('tvhome.theme.trial.v1') === null) {
            boot.write();
            visibleBoot = boot;
          }
        } catch (_) {
          hide();
          if (native && native.hide) native.hide();
          return;
        }
      }
      boot = visibleBoot;
      backgrounded = false;
      paint(next);
      try {
        var saved = window.localStorage.getItem(focusKey);
        if (saved !== null) {
          window.localStorage.removeItem(focusKey);
          var focus = params(saved);
          if (focus) restoreFocus(focus);
        }
      } catch (_) {}
      if (native && typeof native.activate === 'function') native.activate();
      if (boot)
        window.requestAnimationFrame(function () {
          window.requestAnimationFrame(function () {
            finishBoot(boot);
          });
        });
    }
    function resumeTheme(request) {
      if (!deferredTheme) return false;
      var begin = deferredTheme;
      deferredTheme = null;
      pending = request;
      begin();
      return true;
    }
    route = function () {
      if ((!ready && !deferredTheme) || !pending) return;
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
        if (resumeTheme(request)) return;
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
      function report(outcome) {
        if (
          typeof hint.trace !== 'string' ||
          !/^[a-f0-9]{32}$/.test(hint.trace)
        )
          return;
        try {
          call(
            service + 'presentationOutcome',
            { trace: hint.trace, outcome: outcome },
            function () {},
            1200
          );
        } catch (ignore) {}
      }
      // Never reveal the previous wallpaper while a physical request is pending.
      paint('closed');
      checking = true;
      var cold = current === coldRevision && !closeOnDismiss,
        started = Date.now(),
        limit = 1900,
        deadline = started + 2 * limit,
        retried = false;
      function query() {
        if (revision !== current) return;
        var remaining = limit - (Date.now() - started);
        if (remaining <= 0 || remaining > limit) {
          report('late');
          return dismiss(current);
        }
        // Ask before activating the popup, while the player can still
        // receive Pause. A trial or deferred theme does not establish intent.
        var theme =
          webOS5 &&
          ready &&
          !deferredTheme &&
          window.ThemeManager &&
          window.ThemeManager.current();
        var fullscreen =
          theme &&
          !theme.trial &&
          theme.id !== 'builtin:ribbon' &&
          remaining >= 1500 &&
          !window.HomePageVisibility.isHidden();
        call(
          service +
            (fullscreen
              ? 'fullscreenHomeContext'
              : 'ribbonPresentationContext'),
          fullscreen ? { generation: hint.generation } : {},
          function (reply) {
            if (current !== revision) return;
            var now = Date.now(),
              elapsed = now - started;
            // Cold startup (#1084) or a previous request still owning the
            // channel (#1079) may consume the first lookup. Spend at most one
            // more budget on fresh facts, never on a stale or denied reply.
            var busy =
              reply &&
              reply.returnValue === false &&
              reply.errorText === 'Home control busy';
            if (busy && elapsed >= 0 && elapsed + 120 < limit) {
              retry = setTimeout(query, 120);
              return;
            }
            if (
              !retried &&
              elapsed >= 0 &&
              now + (busy ? 120 : 0) < deadline &&
              reply &&
              reply.returnValue === false &&
              (reply.bridgeTimeout === true || busy)
            ) {
              retried = true;
              started = now;
              limit = Math.min(limit, deadline - now);
              if (busy) retry = setTimeout(query, 120);
              else query();
              return;
            }
            // Helper may see the next press before WAM delivers its relaunch.
            // Never use its grant or hide its window during that handoff.
            if (
              cold &&
              reply &&
              reply.generation > hint.generation &&
              elapsed <= limit &&
              now < deadline &&
              window.HomePresentation.nativeContext(
                reply,
                reply.generation,
                elapsed
              ) &&
              typeof reply.session === 'string' &&
              /^[a-f0-9]{32}$/.test(reply.session)
            ) {
              report('superseded');
              retry = setTimeout(function () {
                dismiss(current);
              }, deadline - now);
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
              report(
                busy
                  ? 'busy'
                  : reply && reply.bridgeTimeout === true
                    ? 'timeout'
                    : reply && reply.superseded === true
                      ? 'superseded'
                      : elapsed > limit
                        ? 'late'
                        : 'invalid'
              );
              dismiss(current);
              return;
            }
            // Read Helper again after recovery. Validation can take longer
            // than the lifetime of this physical request's presentation facts.
            if (resumeTheme(request)) return;
            checking = false;
            generation = hint.generation;
            underlay = fact.content !== false;
            show(fact.eligible && ribbon() ? 'overlay' : 'full');
            if (current === revision && mode !== 'closed') report(mode);
          },
          remaining
        );
      }
      if (!cold) return query();
      // A timed-out call can still reach a starting service and occupy the
      // single Home channel. Queue only a read until renewal is listening.
      // Readiness grants nothing. Fetch fresh context within the same deadline.
      call(
        service + 'status',
        {},
        function (reply) {
          if (current !== revision) return;
          var now = Date.now();
          if (
            !reply ||
            reply.returnValue !== true ||
            now < started ||
            now >= deadline
          ) {
            report(
              reply && reply.bridgeTimeout === true
                ? 'timeout'
                : now >= deadline
                  ? 'late'
                  : 'invalid'
            );
            return dismiss(current);
          }
          started = now;
          limit = Math.min(limit, deadline - now);
          query();
        },
        deadline - started
      );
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
    function presentationReady(present) {
      return function () {
        return Promise.resolve(present()).then(function () {
          ready = true;
          route();
        });
      };
    }
    return {
      dismiss: dismiss,
      acceptsInput: function (code) {
        return (
          (ready && mode !== 'closed') ||
          (checking && (code === 461 || code === 27))
        );
      },
      armBootMarker: function (write, marker) {
        var boot = {
          write: write,
          marker: marker,
          theme: JSON.parse(marker).id
        };
        if (backgrounded) deferredBoot = boot;
        else {
          write();
          visibleBoot = boot;
        }
      },
      startTheme: function (manager, present) {
        function start() {
          return manager.start(presentationReady(present));
        }
        if (
          !backgrounded ||
          window.localStorage.getItem('tvhome.theme.trial.v1') === null
        )
          return start();
        // An interrupted trial may reset the user's selection. A background
        // preload must wait for an actual launch before invoking recovery.
        return new Promise(function (resolve) {
          deferredTheme = function () {
            resolve(Promise.resolve().then(start));
          };
          route();
        });
      },
      token: function () {
        return { activation: activation, generation: generation };
      },
      dismissAfterLaunch: function (launch, closePopup) {
        // An external app can hide Home before SAM acknowledges its launch.
        // Only a newer activation or dismissal revokes this handoff.
        if (
          launch.activation !== activation ||
          (!closeOnDismiss && !closePopup && mode === 'closed' && !checking)
        )
          return false;
        return releaseWindow(launch.generation, closePopup);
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
