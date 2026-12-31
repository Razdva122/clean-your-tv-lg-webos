'use strict';

// One bounded status command (2 s) plus one monitor interval (500 ms).
var STATUS_RETRY_WINDOW_MS = 2500;

// Fixed Home-only RPCs. Runtime snapshots attest the existing Root generation;
// no web payload can choose a generation, process, path or launch destination.
module.exports = function (service, options) {
  var settings = options.settings,
    now = options.now || options.controller.monotonic,
    schedule = options.setInterval || setInterval,
    unschedule = options.clearInterval || clearInterval,
    state = settings.normalize(),
    observation = null,
    expires = 0,
    refreshFailed = false,
    revision = 0,
    disposed = false,
    polling = false,
    pendingStatus = null,
    queue = Promise.resolve(),
    monitor = null;
  var binding = null,
    personal = null,
    releaseHold = null;
  function personalSelected() {
    return (
      (state.mode === 'photo' || state.mode === 'video') &&
      state.assetId === 'personal-' + state.mode
    );
  }
  function personalUrl() {
    var value = owner();
    return personal &&
      value &&
      personal.generation === value.generation &&
      personal.mode === state.mode &&
      personal.assetId === state.assetId
      ? personal.url
      : '';
  }
  function globalMode() {
    return state.scope === 'global' && !personalSelected();
  }
  function owner() {
    return !disposed &&
      observation &&
      observation.popupInstalled === true &&
      (globalMode() ||
        (observation.foregroundOwn === true && observation.popupOwn !== true) ||
        (observation.popupOwn === true &&
          binding &&
          binding.local &&
          observation.owner &&
          binding.generation === observation.owner.generation &&
          now() < binding.expires)) &&
      !refreshFailed &&
      now() < expires
      ? observation.owner
      : null;
  }
  function adapterOwner() {
    var current = owner();
    if (
      current ||
      !globalMode() ||
      !state.enabled ||
      monitor === null ||
      !observation ||
      !observation.owner ||
      observation.popupInstalled !== true ||
      expires === 0 ||
      !(now() < expires + STATUS_RETRY_WINDOW_MS)
    )
      return current;
    // A missed read can keep the current popup connected for a bounded time.
    // The adapter requires fresh authority to launch or defer stock LG.
    return Object.assign({}, observation.owner, { stale: true });
  }
  function healthy(value) {
    return !!(
      value &&
      value.active === true &&
      value.healthy === true &&
      value.legacyHelperActive === false
    );
  }
  function available() {
    return healthy(owner());
  }
  function canStart() {
    return (
      available() &&
      state.enabled === true &&
      (state.scope === 'cytv' || globalMode()) &&
      (state.mode === 'ambient' ||
        state.mode === 'clock' ||
        personalSelected() ||
        !!settings.background(state.mode, state.assetId))
    );
  }
  function localForeground() {
    return (
      canStart() &&
      observation.foregroundOwn === true &&
      observation.popupOwn !== true
    );
  }
  function foreignForeground() {
    return (
      canStart() &&
      globalMode() &&
      observation.foregroundForeign === true &&
      observation.popupOwn !== true
    );
  }
  var adapter = options.createAdapter({
    service: service,
    controller: options.controller,
    createLG: options.createLG,
    now: now,
    setInterval: schedule,
    clearInterval: unschedule,
    getOwner: adapterOwner,
    context: function (continuing) {
      return {
        popupSupported: continuing === true || canStart(),
        previewEligible: localForeground(),
        inAppEligible: localForeground(),
        globalTriggerVerified: globalMode(),
        globalEligible: foreignForeground(),
        idleTimeoutMs: state.idleTimeoutMs,
        clockOverlay: state.clockOverlay,
        clock: state.clock,
        quality: state.quality,
        mode: state.mode,
        assetId: state.assetId,
        personalMediaUrl: personalUrl()
      };
    },
    launch: function (id, params, done) {
      if (
        (!localForeground() && !foreignForeground()) ||
        id !== 'com.cleanyourtv.screensaver'
      )
        return done(false);
      var launch = {
        generation: params.generation,
        sessionId: params.sessionId,
        local: localForeground(),
        expires: now() + 10000
      };
      binding = launch;

      function completed(message) {
        if (launch.settled) return;
        launch.settled = true;
        var accepted = !!(
          message &&
          message.payload &&
          message.payload.returnValue === true
        );
        if (!accepted && binding === launch) stop();
        done(accepted);
        if (launch.report) launch.report(accepted);
      }
      try {
        service.call(
          'luna://com.webos.applicationManager/launch',
          { id: id, params: params },
          completed
        );
      } catch (_) {
        completed(null);
      }
    },
    released: function (sessionId) {
      if (!binding || binding.sessionId !== sessionId) return;
      binding = null;
      personal = null;
    }
  });
  function stop() {
    personal = null;
    if (monitor !== null) unschedule(monitor);
    monitor = null;
    if (releaseHold) releaseHold();
    releaseHold = null;
    var value = owner();
    if (value) adapter.stop(value.generation);
    binding = null;
    adapter.reconcile();
  }
  function invalidate(command) {
    if (
      command === 'status' &&
      globalMode() &&
      state.enabled &&
      monitor !== null
    )
      refreshFailed = true;
    else {
      stop();
      observation = null;
      expires = 0;
    }
    adapter.reconcile();
  }
  function apply(snapshot, began, expected) {
    if (disposed || expected !== revision) return false;
    var previous = observation && observation.owner;
    var previousExpires = expires;
    state = settings.normalize(snapshot && snapshot.state);
    observation = snapshot && typeof snapshot === 'object' ? snapshot : null;
    refreshFailed = false;
    if (
      personal &&
      (!observation ||
        !observation.owner ||
        observation.owner.generation !== personal.generation ||
        state.mode !== personal.mode ||
        state.assetId !== personal.assetId)
    )
      personal = null;
    var ttl = snapshot && snapshot.validForMs;
    var observedAt = snapshot && snapshot.observedAtMs;
    var received = now();
    expires =
      typeof observedAt === 'number' &&
      Math.floor(observedAt) === observedAt &&
      observedAt >= began &&
      observedAt <= received &&
      typeof ttl === 'number' &&
      isFinite(ttl) &&
      ttl > 0 &&
      ttl <= 1500
        ? observedAt + ttl
        : 0;
    if (expires > 0 && expires <= received) {
      // A reply that arrived expired cannot renew the retry window.
      var current = observation && observation.owner;
      expires =
        previous && current && previous.generation === current.generation
          ? Math.min(previousExpires, expires)
          : 0;
    }
    adapter.reconcile();
    var ready = canStart();
    if (
      ready &&
      binding &&
      binding.preview &&
      observation.popupOwn === true &&
      binding.generation === observation.owner.generation
    )
      binding.popupObserved = true;
    if (globalMode() && state.enabled) {
      // Keep watching the saved opt-in even when boot or standby temporarily
      // prevents the runtime from attesting an owner.
      startMonitor();
      if (ready) adapter.enable(observation.owner.generation);
      else {
        personal = null;
        // A brief status gap can retain the renderer. Its RELEASE event
        // clears the matching binding when the controller actually exits.
        adapter.reconcile();
      }
    } else if (!ready) stop();
    return true;
  }
  function execute(command, payload, expected, recheckSharedTimeout) {
    // Share an in-flight check across the monitor, focus refresh and Preview.
    // Recheck if the runtime sampled the foreground before this request.
    if (
      command === 'status' &&
      pendingStatus &&
      pendingStatus.revision === expected
    ) {
      // A focus refresh or OK can join a poll already inside Luna. If that
      // poll times out, give the callers one shared read of their own.
      // Never replay a launch or retry an explicit loss of authority.
      var requested = now();
      var shared = pendingStatus;
      var recheck = recheckSharedTimeout && shared.started;
      return shared.promise.then(function (snapshot) {
        if (
          ((snapshot && snapshot.observedAtMs < requested) ||
            (recheck && shared.retryable)) &&
          expected === revision &&
          !disposed
        )
          return execute('status', null, expected);
        return snapshot;
      });
    }
    var began;
    queue = queue
      .catch(function () {})
      .then(function () {
        if (disposed || expected !== revision) return null;
        began = now();
        if (read) read.started = true;
        return options.execute(command, payload);
      })
      .then(
        function (snapshot) {
          var retryable =
            command === 'status' &&
            snapshot &&
            snapshot.retryable === true &&
            snapshot.state &&
            snapshot.state.enabled === true &&
            snapshot.state.scope === 'global';
          if (read) read.retryable = retryable;
          if (snapshot && !retryable) {
            apply(snapshot, began, expected);
            return snapshot;
          }
          if (!disposed && expected === revision) invalidate(command);
          return null;
        },
        function () {
          if (!disposed && expected === revision) invalidate(command);
          return null;
        }
      );
    if (command === 'status') {
      var read = { revision: expected, promise: queue };
      pendingStatus = read;
      queue.then(function () {
        if (pendingStatus === read) pendingStatus = null;
      });
    }
    return queue;
  }
  function response(ok, started) {
    var result = {
      returnValue: ok,
      available: available(),
      state: settings.normalize(state)
    };
    if (started !== undefined) result.started = started;
    // Global idle can remain available while manual Preview has no safe
    // local foreground. Only diagnose that case from a fresh observation.
    if (
      ok &&
      !disposed &&
      !refreshFailed &&
      now() < expires &&
      observation &&
      healthy(observation.owner) &&
      observation.popupInstalled === true &&
      observation.foregroundOwn === false &&
      observation.popupOwn === false
    )
      result.previewBlocked = 'foreground';
    if (!result.available) result.reason = 'local-clock-owner-unavailable';
    return result;
  }
  function startMonitor() {
    if (monitor !== null) return;
    if (globalMode() && options.hold) releaseHold = options.hold();
    monitor = schedule(function () {
      if (binding && binding.local) {
        var session = adapter.getSession();
        if (
          session &&
          session.generation === binding.generation &&
          session.visible === true &&
          session.focused === true &&
          typeof session.lastHeartbeatMs === 'number' &&
          now() >= session.lastHeartbeatMs &&
          now() - session.lastHeartbeatMs < 3000
        )
          binding.expires = Math.min(
            now() + 1500,
            session.lastHeartbeatMs + 3000
          );
      }
      adapter.reconcile();
      if (!canStart() && !(globalMode() && state.enabled)) {
        stop();
        return;
      }
      if (disposed || polling || !state.enabled) return;
      polling = true;
      execute('status', null, revision).then(function () {
        polling = false;
      });
    }, 500);
  }
  var methods = [
    'screensaverStatus',
    'screensaverConfigure',
    'screensaverPreview',
    'screensaverActivity',
    'screensaverEligible',
    'screensaverStop'
  ];
  methods.forEach(function (method) {
    service.register(method, function (message) {
      var caller;
      try {
        caller = message.ls2Message.applicationID();
      } catch (_) {}
      if (
        typeof caller !== 'string' ||
        caller.split(' ')[0] !== 'com.cleanyourtv.root.preview'
      ) {
        message.respond({
          returnValue: false,
          errorCode: 'caller-not-authorized'
        });
        return;
      }
      if (disposed) {
        message.respond(response(false, false));
        return;
      }
      var payload = message.payload || {},
        preview = method === 'screensaverPreview',
        activation = preview || method === 'screensaverEligible',
        hasMedia = Object.prototype.hasOwnProperty.call(payload, 'mediaUrl');
      if (hasMedia && !activation) {
        revision += 1;
        stop();
        message.respond(response(false, false));
        return;
      }
      if (method === 'screensaverStop') {
        revision += 1;
        stop();
        message.respond(response(true));
        return;
      }
      var replyDeadline = now() + 4000,
        expected = revision,
        command = 'status';
      if (method === 'screensaverConfigure') {
        revision += 1;
        expected = revision;
        command = 'configure';
        stop();
        payload = settings.normalize(payload);
      }
      var data = command === 'configure' ? payload : null;
      var recheckSharedTimeout = preview || method === 'screensaverStatus';
      execute(command, data, expected, recheckSharedTimeout).then(
        function (snapshot) {
          if (!snapshot || expected !== revision || disposed) {
            message.respond(response(false, false));
            return;
          }
          var value = owner();
          if (!activation && method !== 'screensaverActivity') {
            message.respond(response(true));
            return;
          }
          if (
            !localForeground() ||
            !value ||
            !adapter.enable(value.generation)
          ) {
            if (activation && !globalMode() && !(value && observation.popupOwn))
              stop();
            message.respond(response(activation, false));
            return;
          }
          startMonitor();
          if (!activation) {
            message.respond(
              response(adapter.activity(value.generation) === true, false)
            );
            return;
          }
          return adapter.whenReady(value.generation).then(function (ready) {
            var current = owner();
            if (
              !ready ||
              expected !== revision ||
              !localForeground() ||
              !current ||
              current.generation !== value.generation
            ) {
              message.respond(response(false, false));
              return;
            }
            // A duplicate must leave the pending launch and its media alone.
            if (
              binding &&
              (!preview ||
                !binding.preview ||
                binding.generation !== value.generation ||
                observation.popupOwn !== false ||
                !adapter.retirePreview(
                  value.generation,
                  observation.observedAtMs,
                  binding.popupObserved
                ))
            ) {
              message.respond(response(true, false));
              return;
            }
            personal = null;
            if (personalSelected()) {
              if (
                typeof settings.personalMediaUrl !== 'function' ||
                settings.personalMediaUrl(state.mode, payload.mediaUrl) !== true
              ) {
                stop();
                message.respond(response(false, false));
                return;
              }
              personal = {
                generation: value.generation,
                mode: state.mode,
                assetId: state.assetId,
                url: payload.mediaUrl
              };
            } else if (hasMedia) {
              stop();
              message.respond(response(false, false));
              return;
            }
            var started = preview
              ? adapter.preview(value.generation)
              : adapter.eligible(value.generation);
            if (started && binding) binding.preview = preview;
            if (!started) stop();
            // SAM can reject after adapter.preview returns. Launch is already
            // underway. Wait only within the Home RPC budget (5 s), keeping
            // the normal handoff guard if SAM never answers.
            if (preview && started && binding && !binding.settled) {
              var launch = binding;
              var timer = setTimeout(
                function () {
                  launch.report(true);
                },
                Math.max(0, replyDeadline - now())
              );
              launch.report = function (accepted) {
                clearTimeout(timer);
                launch.report = null;
                message.respond(response(true, accepted && binding === launch));
              };
              return;
            }
            message.respond(response(true, started));
          });
        }
      );
    });
  });
  return {
    resume: function () {
      return execute('status', null, revision);
    },
    dispose: function () {
      if (disposed) return;
      revision += 1;
      stop();
      disposed = true;
      adapter.dispose();
    }
  };
};
