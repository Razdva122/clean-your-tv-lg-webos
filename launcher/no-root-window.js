// Canonical No-root Home renders its wallpaper or Ribbon in one WAM window.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var service = 'luna://com.gathin.tvhome.renewal/';
  var card =
    document.documentElement &&
    document.documentElement.getAttribute &&
    document.documentElement.getAttribute('data-cytv-window') === 'card';
  var startupTimer, recording;
  // Only a physical launch during a Helper recording carries a trace. Use
  // the existing bounded slot, even before app.js and the profile are ready.
  function report(outcome, mode) {
    if (!recording) return;
    try {
      var elapsed = Math.max(0, Date.now() - recording.started);
      if (outcome === 'ready') recording.readyMs = elapsed;
      var bridge = new window.PalmServiceBridge();
      bridge.onservicecallback = function () {};
      bridge.call(
        service + 'presentationOutcome',
        JSON.stringify({
          trace: recording.trace,
          outcome: outcome,
          host: card ? 'card' : 'popup',
          entry: recording.entry,
          elapsedMs: elapsed,
          readyMs: recording.readyMs,
          visible: !window.HomePageVisibility.isHidden(),
          focused:
            typeof document.hasFocus === 'function' && document.hasFocus(),
          mode: mode
        })
      );
    } catch (ignore) {}
  }
  // An opaque window cannot wait indefinitely with its document hidden.
  // Never synthesize a launch or a grant just because the TV restored focus.
  function guardCard() {
    if (!card) return;
    clearTimeout(startupTimer);
    var current = revision;
    startupTimer = setTimeout(function () {
      if (current !== revision) return;
      coldReceived = true;
      cancelLaunch('startup-timeout');
    }, 35000);
  }
  function cancelLaunch(reason) {
    // A cold WAM document may be hidden before it receives its first launch.
    if (card && !coldReceived && reason === 'hidden') return;
    var waiting = pending || checking || startupTimer != null;
    if (waiting) report(reason);
    hide(/^(hidden|blur|pagehide)$/.test(reason) ? reason : null);
    if (waiting && card && reason !== 'pagehide') window.close();
  }
  // On webOS TV 2.x the popup plane releases focus on surface removal.
  // TV 4.x, 5.x and 6.x can also retain input focus after a popup is hidden.
  var closeOnDismiss =
    native &&
    window.navigator &&
    /\bWeb0S\b.*\b(?:AppleWebKit\/538\.2\b|Chrome\/(?:53|68|79)\.).*\bWebAppManager\b/.test(
      window.navigator.userAgent
    );
  // webOS 4 still needs the cold readiness and superseded-grant checks.
  var webOS4 =
    closeOnDismiss && /\bChrome\/53\./.test(window.navigator.userAgent);
  var webOS6Popup =
    !card &&
    closeOnDismiss &&
    /\bChrome\/79\./.test(window.navigator.userAgent);
  var webOS5 =
    closeOnDismiss && /\bChrome\/68\./.test(window.navigator.userAgent);
  var wam =
    native &&
    window.navigator &&
    /\bWeb0S\b.*\bChrome\/(\d+)\..*\bWebAppManager\b/.exec(
      window.navigator.userAgent
    );
  var browserPause = wam && Number(wam[1]) >= 79;
  var focusKey = 'tvhome.popup-return-focus.v1';
  // A visible popup need not own input. Keep only local categories for the
  // Helper panel, never use these observations to decide whether to launch.
  var focusEvents =
    native &&
    window.navigator &&
    /\bWeb0S\b.*\bChrome\/38\..*\bWebAppManager\b/.test(
      window.navigator.userAgent
    )
      ? []
      : null;
  var observing = false;
  function observe(event) {
    if (!observing) return;
    var active, focused;
    try {
      active = native.isActivated;
    } catch (_) {}
    try {
      focused = document.hasFocus();
    } catch (_) {}
    focusEvents.push(
      [
        event,
        window.HomePageVisibility.isHidden() ? 'hidden' : 'visible',
        active === true
          ? 'active'
          : active === false
            ? 'inactive'
            : 'activation-unknown',
        focused === true
          ? 'focused'
          : focused === false
            ? 'unfocused'
            : 'focus-unknown'
      ].join(' ')
    );
    if (focusEvents.length > 12) focusEvents.shift();
  }
  if (focusEvents)
    window.addEventListener('focus', function () {
      observe('focus');
    });
  var revision = 0,
    activation = 0,
    pending,
    coldRevision,
    route,
    clearView,
    tileExit,
    visibleWake = false,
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
  // This script runs before callLuna and the renderer are installed. Send
  // self-contained snapshots outside the context queue. Never wait for them.
  var progress;
  function publishProgress() {
    var bridge, timer;
    function finish() {
      clearTimeout(timer);
      if (bridge) {
        try {
          bridge.cancel();
        } catch (_) {}
        bridge = null;
      }
    }
    try {
      bridge = new window.PalmServiceBridge();
      timer = setTimeout(finish, 1200);
      bridge.onservicecallback = finish;
      bridge.call(service + 'presentationProgress', JSON.stringify(progress));
    } catch (_) {
      finish();
    }
  }
  function beginProgress(request, entry) {
    progress = null;
    var hint = request.cytvHome;
    if (
      !hint ||
      typeof hint.trace !== 'string' ||
      !/^[a-f0-9]{32}$/.test(hint.trace) ||
      hint.reason !== 'home' ||
      !Number.isSafeInteger(hint.generation) ||
      hint.generation < 0 ||
      Object.keys(request).length !== 1
    )
      return;
    progress = {
      trace: hint.trace,
      launchEntry: entry,
      windowStage: 'received',
      rendererReady: !!window.RootLauncherRendered,
      contextTimeouts: 0,
      cancelledBy: null
    };
    publishProgress();
  }
  function receive(raw, entry) {
    var request = params(raw) || {};
    if (window.CYTVScreenHost && request.params)
      request = params(request.params) || {};
    if (window.CYTVScreenHost) {
      if (request.cytvScreensaver && Object.keys(request).length === 1) {
        // A delayed idle offer cannot replace an interactive Home.
        if (pending || checking || (!backgrounded && revision)) return;
        hide();
        window.CYTVScreenHost.show(request.cytvScreensaver);
        return;
      }
      window.CYTVScreenHost.retire(false);
    }
    if (request.cytvPrepareHome === true) {
      if (card) {
        if (!revision) cancelLaunch('invalid');
        return;
      }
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
    observing = false;
    tileExit = null;
    var hint = request.cytvHome;
    recording =
      hint &&
      hint.reason === 'home' &&
      typeof hint.trace === 'string' &&
      /^[a-f0-9]{32}$/.test(hint.trace)
        ? { trace: hint.trace, started: Date.now(), entry: entry }
        : null;
    report('received');
    pending = request;
    ++activation;
    ++revision;
    guardCard();
    if (entry !== 'relaunch') coldRevision = revision;
    beginProgress(request, entry);
    if (route) route();
  }
  // WAM can hide a document before profile restoration loads the renderer.
  function hide(cause) {
    if (progress && cause && (pending || checking)) {
      progress.cancelledBy = cause;
      publishProgress();
    }
    progress = null;
    clearTimeout(startupTimer);
    startupTimer = null;
    recording = null;
    if (window.CYTVScreenHost) window.CYTVScreenHost.retire(false);
    tileExit = null;
    observing = false;
    visibleWake = false;
    backgrounded = true;
    ++revision;
    pending = null;
    checking = false;
    if (clearView) clearView();
  }
  window.HomePageVisibility.onChange(function () {
    observe('visibility');
    if (window.HomePageVisibility.isHidden()) cancelLaunch('hidden');
  });
  window.addEventListener('pagehide', function () {
    coldReceived = true;
    cancelLaunch('pagehide');
  });
  window.addEventListener('blur', function () {
    visibleWake = false;
    observe('blur');
    if (pending || checking) cancelLaunch('blur');
  });
  if (card)
    document.addEventListener(
      'keydown',
      function (event) {
        // Profile loading can outlast the user's patience. Once the normal
        // controller owns input it handles Back, including nested settings.
        if (
          startupTimer == null ||
          checking ||
          (event.keyCode !== 461 && event.keyCode !== 27)
        )
          return;
        event.preventDefault();
        event.stopImmediatePropagation();
        coldReceived = true;
        cancelLaunch('back');
      },
      true
    );
  guardCard();
  var early = window.takeColdHomeLaunch && window.takeColdHomeLaunch();
  var initial = params(native && native.launchParams);
  if (!native || (initial && Object.keys(initial).length)) {
    coldReceived = true;
    receive(initial, 'initial');
  } else if (early) {
    coldReceived = true;
    receive(early.detail || initial, 'launch');
  } else if (
    webOS4 &&
    !card &&
    window.CYTVTwoPackage &&
    initial &&
    !Array.isArray(initial) &&
    typeof initial === 'object'
  ) {
    // #1379: an empty direct launch can also omit the event entirely.
    // Only the fresh launching document gets this opportunity. Never
    // reactivate on a later focus/visibility change or invent a Home grant.
    document.addEventListener('DOMContentLoaded', function () {
      if (coldReceived || revision || document.visibilityState !== 'launching')
        return;
      var current = params(native.launchParams);
      if (!current || typeof current !== 'object' || Array.isArray(current))
        return;
      coldReceived = true;
      receive(current, 'initial');
    });
  }
  document.addEventListener(
    'webOSLaunch',
    function (event) {
      if (coldReceived) return;
      // Visibility can change before WAM delivers the first launch request.
      coldReceived = true;
      receive(event.detail || (native && native.launchParams), 'launch');
    },
    true
  );
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      coldReceived = true;
      receive(event.detail || (native && native.launchParams), 'relaunch');
    },
    true
  );

  window.installNoRootWindow = function (call, readFocus, restoreFocus) {
    var mode = 'closed',
      fromWakePending = false,
      generation = null,
      dismissGeneration = null,
      handoff,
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
      stopHandoff();
      finishBoot(visibleBoot);
      underlay = false;
      generation = null;
      dismissGeneration = null;
      settingsFromOverlay = false;
      paint('closed');
    };
    function dismiss(expected, directBack) {
      if (
        (expected !== undefined && expected !== revision) ||
        (mode === 'closed' && !checking)
      )
        return false;
      // A warm WAM popup can lose its launch parameters. Only a direct
      // dismissal can use the current subscription's acknowledgement.
      var previous = generation === null ? dismissGeneration : generation;
      if (previous === null && expected === undefined && handoff) {
        if (handoff.ready) previous = handoff.generation;
        else if (!closeOnDismiss) {
          // Hide immediately. Allow only the in-flight acknowledgement to
          // finish, never a transition notification or a new activation.
          var owner = handoff;
          handoff = null;
          owner.closing = activation + 1;
          owner.directBack = directBack;
          owner.closedAt = Date.now();
          owner.timer = setTimeout(function () {
            cancelOwner(owner);
          }, 1200);
        }
      }
      return releaseWindow(previous, false, directBack);
    }
    function acknowledge(previous, directBack) {
      var payload = { generation: previous };
      if (directBack === true) payload.directBack = true;
      call(service + 'presentationDismissed', payload, function () {}, 1200);
    }
    function releaseWindow(previous, closePopup, directBack) {
      ++activation;
      hide();
      if (previous !== null) acknowledge(previous, directBack);
      if (native) {
        if (card || closeOnDismiss || closePopup) {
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
    function stopHandoff() {
      var owner = handoff;
      handoff = null;
      if (owner) cancelOwner(owner);
    }
    function cancelOwner(owner) {
      clearTimeout(owner.timer);
      owner.closing = null;
      try {
        owner.bridge.cancel();
      } catch (_) {}
    }
    // Dedicated remote buttons launch outside our SAM callback. A still-visible
    // popup can uncover that app only on a fresh transition for this activation.
    function watchHandoff(context, current) {
      if (!native || revision !== current || mode === 'closed') return;
      var request = { subscribe: true };
      if (context) {
        if (context.handoffSupported !== true) return;
        request.session = context.session;
        request.generation = context.generation;
      }
      var owner = (handoff = { since: Date.now(), launches: 0 });
      try {
        var bridge = (owner.bridge = new window.PalmServiceBridge());
        bridge.onservicecallback = function (raw) {
          var closing = owner.closing;
          if (!closing && (handoff !== owner || current !== revision)) return;
          if (closing) {
            cancelOwner(owner);
            var elapsed = Date.now() - owner.closedAt;
            if (activation !== closing || elapsed < 0 || elapsed > 1200) return;
          }
          var reply = params(raw);
          if (
            !reply ||
            reply.returnValue !== true ||
            reply.subscribed !== true ||
            typeof reply.session !== 'string' ||
            !/^[a-f0-9]{32}$/.test(reply.session) ||
            !Number.isSafeInteger(reply.generation) ||
            reply.generation < 0 ||
            (context &&
              (reply.session !== context.session ||
                reply.generation !== context.generation))
          )
            return closing ? undefined : stopHandoff();
          if (closing) {
            if (reply.observedAt === undefined)
              acknowledge(reply.generation, owner.directBack);
            return;
          }
          if (!owner.ready) {
            // Ordinary launches acquire their session asynchronously. The
            // subscription acknowledgement never describes an app switch.
            if (reply.observedAt !== undefined) return stopHandoff();
            context = reply;
            owner.generation = reply.generation;
            owner.ready = true;
            return;
          }
          if (!Number.isSafeInteger(reply.observedAt)) return;
          var age = Date.now() - reply.observedAt;
          if (
            (!owner.launches ||
              (tileExit && reply.observedAt > tileExit.started)) &&
            !window.HomePageVisibility.isHidden() &&
            reply.observedAt > owner.since &&
            age >= 0 &&
            age <= 1500
          )
            dismiss(current);
        };
        bridge.call(service + 'presentationHandoff', JSON.stringify(request));
      } catch (_) {
        if (handoff === owner) stopHandoff();
      }
    }
    function show(next, context) {
      var current = revision;
      var boot = deferredBoot;
      deferredBoot = null;
      if (boot && boot.theme === window.ThemeManager.current().id) {
        try {
          if (window.localStorage.getItem('tvhome.theme.trial.v1') === null) {
            boot.write();
            visibleBoot = boot;
          }
        } catch (_) {
          cancelLaunch('invalid');
          if (!card && native && native.hide) native.hide();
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
      try {
        if (native && typeof native.activate === 'function') native.activate();
      } catch (ignore) {
        report('activation-error');
        releaseWindow(generation, true);
        return;
      }
      clearTimeout(startupTimer);
      startupTimer = null;
      if (!card) watchHandoff(context, current);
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
        previousGeneration = generation,
        fromWake = visibleWake,
        current = revision;
      pending = null;
      visibleWake = fromWakePending = false;
      stopHandoff();
      settingsFromOverlay = false;
      checking = false;
      clearTimeout(retry);
      generation = null;
      dismissGeneration = null;
      if (
        request.preload ||
        request.ribbonPreload ||
        request.ribbonSave ||
        request.ribbonSaved
      ) {
        cancelLaunch('invalid');
        return;
      }
      if (!Object.prototype.hasOwnProperty.call(request, 'cytvHome')) {
        if (resumeTheme(request)) return;
        // Automatic launches have no physical presentation grant. Keep only
        // the acknowledgement for Back, separate from tile and focus tokens.
        if (
          (request.reason === 'return' || request.reason === 'wake') &&
          Number.isSafeInteger(request.cytvDismissGeneration) &&
          request.cytvDismissGeneration >= 0
        )
          dismissGeneration = request.cytvDismissGeneration;
        underlay = false;
        visibleWake =
          (request.reason === 'wake' || !request.reason) &&
          !request.showHelper &&
          !ribbon();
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
        cancelLaunch('invalid');
        return;
      }
      if (ready) report('ready');
      // Native input restoration can open Home without a wake reason or
      // physical generation. Keep only the uninterrupted full view
      // for one lookup, without granting input or assuming a free decoder.
      fromWakePending =
        fromWake &&
        ready &&
        mode === 'full' &&
        !ribbon() &&
        !backgrounded &&
        !window.HomePageVisibility.isHidden();
      if (fromWakePending) wallpaper('decoder-context', true);
      if (
        backgrounded ||
        mode === 'closed' ||
        (!fromWakePending &&
          previousGeneration !== hint.generation &&
          !(
            Number.isSafeInteger(previousGeneration) &&
            previousGeneration === hint.previousFrame &&
            previousGeneration < hint.generation
          )) ||
        window.HomePageVisibility.isHidden()
      )
        paint('closed');
      checking = true;
      var cold = current === coldRevision && (!closeOnDismiss || webOS4),
        started = Date.now(),
        limit = 1900,
        deadline = started + 2 * limit,
        retried = false,
        busyUntil = 0,
        pollMs = 120;
      function checkpoint(stage) {
        if (
          !progress ||
          (progress.windowStage === stage && progress.rendererReady === ready)
        )
          return;
        progress.windowStage = stage;
        progress.rendererReady = ready;
        publishProgress();
      }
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
          (webOS5 || browserPause) &&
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
        checkpoint('context');
        call(
          service +
            (fullscreen
              ? 'fullscreenHomeContext'
              : 'ribbonPresentationContext'),
          fullscreen
            ? browserPause
              ? { generation: hint.generation, browserOnly: true }
              : { generation: hint.generation }
            : {},
          function (reply) {
            if (current !== revision) return;
            var now = Date.now(),
              elapsed = now - started;
            if (
              progress &&
              reply &&
              reply.returnValue === false &&
              reply.bridgeTimeout === true
            ) {
              ++progress.contextTimeouts;
              publishProgress();
            }
            // Cold startup (#1084) or a previous request still owning the
            // channel (#1079) may consume the first lookup. Spend at most one
            // more budget on fresh facts, never on a stale or denied reply.
            var busy =
              reply &&
              reply.returnValue === false &&
              reply.errorText === 'Home control busy';
            // Cancelling the bridge does not release the service's five-second
            // request. BUSY means no new read started. Give the first free
            // slot a fresh lookup, never another launch or a longer-lived grant.
            if (
              busy &&
              busyUntil &&
              elapsed >= 0 &&
              elapsed <= limit &&
              now + pollMs <= busyUntil
            ) {
              retry = setTimeout(function () {
                if (revision !== current) return;
                var next = Date.now();
                if (next <= now || next > busyUntil) {
                  report('late');
                  return dismiss(current);
                }
                started = next;
                query();
              }, pollMs);
              return;
            }
            if (
              busy &&
              !busyUntil &&
              elapsed >= 0 &&
              elapsed + pollMs < limit
            ) {
              retry = setTimeout(query, pollMs);
              return;
            }
            if (
              !retried &&
              elapsed >= 0 &&
              now + (busy ? pollMs : 0) < deadline &&
              reply &&
              reply.returnValue === false &&
              (reply.bridgeTimeout === true || busy)
            ) {
              retried = true;
              // Allow one polling interval beyond the broker deadline.
              if (!busy) busyUntil = started + 5000 + pollMs;
              started = now;
              limit = Math.min(limit, deadline - now);
              if (busy) retry = setTimeout(query, pollMs);
              else query();
              return;
            }
            // Helper may see the next press before WAM delivers its relaunch.
            // Never use its grant or hide its window during that handoff.
            var pendingFullscreen =
              (webOS5 || webOS6Popup) &&
              !card &&
              current === coldRevision &&
              fullscreen &&
              reply &&
              reply.returnValue === false &&
              reply.superseded === true &&
              Number.isSafeInteger(reply.pendingGeneration) &&
              reply.pendingGeneration > hint.generation;
            if (
              elapsed >= 0 &&
              elapsed <= limit &&
              now < deadline &&
              (pendingFullscreen ||
                ((cold || (webOS6Popup && current === coldRevision)) &&
                  reply &&
                  reply.generation > hint.generation &&
                  window.HomePresentation.nativeContext(
                    reply,
                    reply.generation,
                    elapsed
                  ) &&
                  typeof reply.session === 'string' &&
                  /^[a-f0-9]{32}$/.test(reply.session)))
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
            progress = null;
            generation = hint.generation;
            underlay = fact.content !== false;
            if (focusEvents) {
              observing = true;
              observe(current === coldRevision ? 'launch' : 'relaunch');
            }
            show(
              !card && fact.eligible && ribbon() ? 'overlay' : 'full',
              reply
            );
            if (current === revision) observe('shown');
            if (recording && current === revision && mode !== 'closed') {
              report(mode);
              if (window.requestAnimationFrame) {
                var presented = mode;
                window.requestAnimationFrame(function () {
                  if (current !== revision) return;
                  window.requestAnimationFrame(function () {
                    if (
                      current === revision &&
                      mode === presented &&
                      !window.HomePageVisibility.isHidden()
                    )
                      report('frame', presented);
                  });
                });
              }
            }
          },
          remaining
        );
      }
      if (!cold) return query();
      // Queue only a read during the first budget. A timed-out context
      // could still occupy the single Helper channel on service startup.
      // Reserve the second budget for actual facts even if status is late.
      checkpoint('status');
      call(
        service + 'status',
        {},
        function (reply) {
          if (current !== revision) return;
          var now = Date.now();
          var timedOut =
            reply &&
            reply.returnValue === false &&
            reply.bridgeTimeout === true &&
            now - started >= limit;
          if (
            !reply ||
            (reply.returnValue !== true && !timedOut) ||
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
          if (timedOut) retried = true;
          started = now;
          limit = Math.min(limit, deadline - now);
          query();
        },
        limit
      );
    };
    paint('closed');
    document.addEventListener('ribbon-rendered', function () {
      ready = true;
      route();
    });
    document.addEventListener('home-theme-change', function () {
      if (mode === 'overlay' && !ribbon()) paint('full');
      // A foreground browser only accepts Pause before SAM shows our popup.
      // Share the committed presentation choice, never the app inventory.
      if (!card && browserPause) {
        var theme = window.ThemeManager && window.ThemeManager.current();
        call(
          service + 'browserPresentation',
          {
            fullscreen: !!(
              theme &&
              theme.id &&
              !theme.trial &&
              theme.id !== 'builtin:ribbon'
            )
          },
          function () {},
          1200
        );
      }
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
      focusHistory: function () {
        return focusEvents && focusEvents.slice();
      },
      acceptsInput: function (code) {
        return (
          (ready && mode !== 'closed' && !checking && !tileExit) ||
          ((checking || tileExit) && (code === 461 || code === 27))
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
      beginLaunch: function (fromTile) {
        visibleWake = false;
        tileExit = null;
        if (handoff) handoff.launches++;
        var token = this.token();
        if (
          !card &&
          fromTile === true &&
          !closeOnDismiss &&
          mode === 'full' &&
          !ribbon()
        )
          token.started = Date.now();
        return token;
      },
      launchFailed: function (launch) {
        if (handoff && launch.activation === activation && handoff.launches) {
          if (--handoff.launches) return;
          // Helper reports at most one transition per session. A pending
          // tile could have consumed it even though SAM refused the launch.
          stopHandoff();
          watchHandoff(null, revision);
        }
      },
      dismissAfterLaunch: function (launch, closePopup) {
        // An external app can hide Home before SAM acknowledges its launch.
        // Only a newer activation or dismissal revokes this handoff.
        if (
          launch.activation !== activation ||
          (!card &&
            !closeOnDismiss &&
            !closePopup &&
            mode === 'closed' &&
            !checking)
        )
          return false;
        // SAM acknowledges a tile before the new card is painted. Keep the
        // opaque frame until handoff or visibility loss. Offline launches may
        // have neither signal, so never hold the remote indefinitely.
        if (
          launch.started !== undefined &&
          !closePopup &&
          mode === 'full' &&
          !backgrounded &&
          !window.HomePageVisibility.isHidden()
        ) {
          tileExit = launch;
          setTimeout(function () {
            if (tileExit === launch && launch.activation === activation)
              releaseWindow(launch.generation);
          }, 350);
          return true;
        }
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
