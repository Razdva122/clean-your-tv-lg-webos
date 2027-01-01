'use strict';
var fs = require('fs'),
  cp = require('child_process'),
  policy = require('./runtime-policy');
function monotonic() {
  var t = process.hrtime();
  return t[0] * 1000 + t[1] / 1e6;
}
var root = '/media/developer/apps/usr/palm/applications/com.local.nativehome';
var data = root + '/state';
var twoPackage =
  typeof CYTV_TWO_PACKAGE !== 'undefined' && CYTV_TWO_PACKAGE === true;
var screensaverOwner = null;
var screensaverPowerActive = false;
var screensaverCatalogAt = null,
  screensaverCatalogIds = [];
function stopScreensaver() {
  if (screensaverOwner) screensaverOwner.stop();
}
var launchParams = JSON.parse(process.argv[2] || '{}'),
  automatic = launchParams.nativeHomeAuto === true;
var storage = require('./state-permissions'),
  setupGeneration = launchParams.nativeHomeSetup,
  startGeneration = null;
try {
  if (setupGeneration !== undefined) {
    if (
      typeof setupGeneration !== 'string' ||
      !/^[IS][a-f0-9]{32}$/.test(setupGeneration)
    )
      throw Error('Invalid setup generation');
    automatic = false;
    startGeneration = setupGeneration;
  } else if (!automatic) {
    startGeneration = storage.stopGeneration(data, 'manual');
  } else {
    // Bind boot-started controllers when checked setup storage is available.
    // A change then stops the existing relay without publishing another Stop.
    try {
      startGeneration = storage.stopGeneration(data);
    } catch (ignore) {}
  }
} catch (e) {
  process.exit(1);
}
function generationCurrent() {
  if (!startGeneration) return true;
  try {
    if (storage.stopGeneration(data) === startGeneration) return true;
  } catch (e) {}
  // Preserve cancellation across automatic boot even if the Stop producer's
  // later legacy-latch write did not complete. Never consume its generation.
  try {
    storage.retainStop(data);
  } catch (e) {}
  return false;
}
if (!generationCurrent()) process.exit(0);
function syncStartupInput() {
  if (startupInput && ready && !stopping && !stopRequested)
    startupInput.set(homeControl.enabled() && !homeControl.keepSource());
}
function block(close) {
  stopScreensaver();
  retirePreparedHome();
  retireRibbon();
  try {
    if (generationCurrent()) storage.publishStopGeneration(data);
  } catch (ignore) {}
  try {
    storage.retainStop(data);
  } catch (ignore) {}
  invalidatePresentation(close !== false);
  disableBoot();
  if (startupInput) startupInput.set(false);
}
// Some TVs deny the service a stat of this state directory (ENOENT), so its boot
// tick cannot see the Stop latch and would launch a stopped Helper at power-on.
// Every Stop therefore also turns the power-on start off; an explicit Start
// enables it again. Exits wait up to 10 s, because the service may start cold.
var bootOff = null;
function disableBoot() {
  if (bootOff) return;
  var state = (bootOff = { done: false, waiters: [] }),
    deadline = setTimeout(function () {
      log({ event: 'boot-start-disable-timeout' });
      settle();
    }, 10000);
  function settle() {
    if (state.done) return;
    state.done = true;
    clearTimeout(deadline);
    state.waiters.splice(0).forEach(function (f) {
      f();
    });
  }
  try {
    service.call(
      'luna://com.local.nativehome.service/disable',
      {},
      function (m) {
        log({
          event: 'boot-start-disabled',
          result: !!(m && m.payload && m.payload.returnValue)
        });
        settle();
      }
    );
  } catch (e) {
    settle();
  }
}
function afterBootOff(f) {
  function drained() {
    if (startupInput && bootOff) startupInput.drain(f);
    else f();
  }
  if (!bootOff || bootOff.done) drained();
  else bootOff.waiters.push(drained);
}
if (
  (automatic &&
    (fs.existsSync(data + '/blocked') || fs.existsSync(data + '/watchdog'))) ||
  (setupGeneration !== undefined && fs.existsSync(data + '/watchdog'))
)
  process.exit(0);
if (
  !require('./state-permissions')(
    data,
    function (x) {
      console.error(
        JSON.stringify({
          schema: 1,
          error: 'contract-error',
          telemetry: 'unavailable',
          events: require('./contract-events').safeEvents([x.contract])
        })
      );
    },
    true
  )
)
  throw Error('Helper control initialization failed');
var pidPath = data + '/controller.pid';
require('./state-permissions').atomicRecord(data, 'pid', String(process.pid));
// Preserve bounded preceding evidence across controller restarts.
var contractEvents = require('./contract-events').create();
function log(x) {
  try {
    if (x && x.contract) {
      contractEvents.record(x.contract);
      x = { event: 'contract-snapshot', contract: contractEvents.snapshot() };
    }
    require('./state-permissions').appendLog(
      data,
      JSON.stringify(Object.assign({ time: Date.now() }, x))
    );
  } catch (e) {
    try {
      console.error('Helper telemetry unavailable');
    } catch (ignore) {}
  }
}
process.on('uncaughtException', function (e) {
  try {
    block();
  } catch (ignore) {}
  try {
    disableBoot();
  } catch (ignore) {}
  stopping = true;
  clearTimeout(restartTimer);
  clearTimeout(startupTimer);
  clearInterval(timer);
  log({ error: String(e), stack: e && e.stack });
  setTimeout(function () {
    afterBootOff(function () {
      process.exit(2);
    });
  }, 2500);
  try {
    if (child) child.stdin.end();
  } catch (ignore) {}
});
var Service = require('/usr/lib/node_modules/webos-service');
var service = new Service('com.local.nativehome');
var enrollment = require('./tv-enrollment')(service, root);
service.activityManager.create('native-home-controller', function () {});
// A confirmed restart can precede enumeration of the Magic Remote after wake.
var resumeStoppedInput =
  !automatic &&
  launchParams.nativeHomeStart === true &&
  launchParams.nativeHomePanel === true &&
  setupGeneration === undefined &&
  startGeneration &&
  startGeneration.charAt(0) === 'S' &&
  fs.existsSync(data + '/blocked');
if (!automatic) {
  if (!generationCurrent()) process.exit(0);
  var clearedLatches =
    setupGeneration === undefined ? ['blocked', 'watchdog'] : ['blocked'];
  clearedLatches.forEach(function (name) {
    try {
      fs.unlinkSync(data + '/' + name);
    } catch (e) {
      if (e.code !== 'ENOENT') throw e;
    }
  });
  if (
    !generationCurrent() ||
    (setupGeneration !== undefined && fs.existsSync(data + '/watchdog'))
  )
    process.exit(0);
}
var foregroundSequence = 0,
  stockWindowSequence = 0,
  lastForeground = null,
  lastForegroundAt = null,
  monitor = 'starting',
  monitorReason = null,
  shouldResumeLaunch = require('./resume-policy'),
  createScreenPolicy = require('./screen-policy'),
  isStockHome = createScreenPolicy.isStockHome,
  stockHome = 'com.webos.app.home';
var child,
  ready = false,
  stopping = false,
  lastAck = monotonic(),
  buffer = '',
  lastCommand = '',
  launching = false,
  resumePendingUntil = 0,
  resumeWaitingForActive = false,
  resumeReconnect = null,
  resumeProbe = null;
var restarts = [],
  restartTimer = null,
  startupTimer = null,
  startupAttempts = 0,
  startupWaiting = null,
  powerSettled = null,
  cleaning = false,
  waitingForInput = false,
  stopRequested = false,
  irHomeTimer = null,
  irHomeGuard = null;
// The standard IR remote is observed, not grabbed, so webOS also opens its own Home
// on IR Home. Use its foreground signal when available, with a delayed fallback
// and bounded recovery when LG's queued launch takes foreground back (#687).
var IR_HOME_DELAY = 700;
// Live TV can report LG Home after the usual fallback has fired (#818).
var IR_LIVE_TV_HOME_DELAY = 3000;
// Input discovery can take 2.6 s (#818), before the relay's key-release wait.
var RELAY_STARTUP_TIMEOUT = 8000;
var homeCloseState = 'idle',
  homeCloseWaiters = [],
  terminalUI = false,
  homeLaunchPending = false,
  pendingHomePress = null,
  homeLaunchUnknown = false;
var presentation = require('./presentation-context')({
  now: monotonic,
  content: function (id) {
    return (
      id !== 'com.gathin.tvhome' &&
      !isStockHome(id) &&
      id !== 'com.webos.app.cpcover' &&
      ((watchedApps || []).indexOf(id) !== -1 ||
        /^com\.webos\.app\.hdmi[1-4]$/.test(id))
    );
  }
});
var startupQueryGeneration = null,
  startupRetryOnHome = null,
  startupPrepare = null,
  preparedHome = null,
  ribbonSession = null,
  ribbonClosing = false;
function ribbonOwnerLive() {
  return !(
    ribbonClosing ||
    stopping ||
    stopRequested ||
    !ready ||
    !child ||
    child.exited ||
    child.watchdogKill ||
    child.reason !== undefined ||
    !homeControl.enabled() ||
    fs.existsSync(data + '/blocked') ||
    fs.existsSync(data + '/watchdog') ||
    (startGeneration && storage.stopGeneration(data) !== startGeneration)
  );
}
function liveRibbonSession(issue) {
  if (!ribbonOwnerLive()) return null;
  if (issue && !ribbonSession)
    ribbonSession = require('crypto').randomBytes(16).toString('hex');
  return ribbonSession;
}
// System panels and streaming shortcuts belong to webOS. Only the popup that requested
// this observation can consume it. Never relay app IDs or press a key.
var pendingHandoff = null;
// Keep only the existing grant across Stop's invalidation. It can dismiss
// that exact popup after relay cleanup, never authorize another launch.
var terminalHandoff = null;
function rememberTerminalHandoff() {
  if (pendingHandoff && pendingHandoff.generation === presentation.generation())
    terminalHandoff = {
      session: pendingHandoff.session,
      generation: pendingHandoff.generation
    };
}
function forgetHandoff() {
  if (pendingHandoff && screenWatch && screenWatch.setPopupObserver)
    screenWatch.setPopupObserver(null);
  pendingHandoff = null;
}
function handoffPlayer(id) {
  return (
    ['youtube.leanback.v4', 'netflix', 'amazon', 'lovefilm.de'].indexOf(id) !==
    -1
  );
}
function watchHandoff(context, physical) {
  context.handoffSupported = true;
  var pending = (pendingHandoff = {
    session: context.session,
    generation: context.generation,
    source: null
  });
  // Bound evidence to the recording and activation that armed this observer.
  // Never export the grant, window parameters or player identity here.
  var capture = diagnosticUntil && diagnosticSession;
  var sequence = launchSequence;
  var since = monotonic();
  // A fresh panel key was forwarded to LG by this relay. Unlike a window
  // notification it has its own timestamp, even if SSAP omits popup params.
  pending.panel = function (stamp) {
    var age = Math.floor(monotonic()) - stamp;
    if (stamp <= since || age < 0 || age > 1500) return;
    handoff(Date.now() - age);
  };
  function handoff(observedAt) {
    if (pending !== pendingHandoff) return;
    forgetHandoff();
    publishHandoff(
      pending,
      observedAt,
      capture && capture === diagnosticSession ? sequence : null
    );
  }
  var seen = Object.create(null);
  // Diagnostic only. A change of class proves different cards without
  // retaining either ID or granting an unbound observation to pending.source.
  var sawOtherCard = false;
  function report(state) {
    if (
      !capture ||
      capture !== diagnosticSession ||
      pending !== pendingHandoff ||
      seen[state]
    )
      return;
    seen[state] = true;
    diagnostic('popup-handoff', {
      launchSequence: sequence,
      handoffState: state
    });
  }
  // The shared foreground stream can deliver an earlier launch after Home
  // reopens. Only this activation's private, checked CARD reads can hand off.
  if (screenWatch && screenWatch.setPopupObserver)
    screenWatch.setPopupObserver(
      function (popup) {
        if (pending !== pendingHandoff) return;
        if (
          capture &&
          capture === diagnosticSession &&
          diagnosticUntil &&
          physical &&
          !popup.panelOverlay &&
          popup.generation === undefined &&
          (popup.displayId === undefined || popup.displayId === 0) &&
          popup.appId &&
          popup.appId !== 'com.gathin.tvhome' &&
          popup.appId !== 'com.webos.app.cpcover' &&
          popup.appId !== 'com.webos.app.settings'
        ) {
          if (!handoffPlayer(popup.appId)) sawOtherCard = true;
          else if (sawOtherCard) report('missing-generation-card-changed');
        }
        if (
          (physical || popup.generation !== undefined) &&
          popup.generation !== pending.generation
        )
          return report(
            popup.generation === undefined
              ? 'missing-generation'
              : 'wrong-generation'
          );
        // A confirmed LG + tuner pair proves only that AirPlay was
        // absent. Never use it as a player or panel origin.
        if (popup.tunerPair) {
          if (!pending.source && !pending.tunerPair) pending.tunerPair = popup;
          return;
        }
        var id = popup.appId;
        if (
          !pending.source &&
          pending.tunerPair &&
          id === 'airplay' &&
          !popup.panelOverlay &&
          popup.displayId === pending.tunerPair.displayId &&
          popup.generation === pending.tunerPair.generation
        )
          return handoff(popup.observedAt);
        if (
          !id ||
          id === 'com.gathin.tvhome' ||
          id === 'com.webos.app.cpcover' ||
          id === 'com.webos.app.settings'
        )
          return;
        // Establish a CARD baseline without a system overlay. An LG panel
        // changes the overlay, whereas a streaming shortcut changes the CARD.
        if (!pending.source) {
          if (popup.panelOverlay) return;
          pending.source = popup;
          return report('baseline');
        }
        if (
          popup.displayId !== pending.source.displayId ||
          popup.generation !== pending.source.generation
        )
          return report('pair-changed');
        if (popup.panelOverlay) {
          if (id !== pending.source.appId) return;
        } else {
          if (id === pending.source.appId) return report('unchanged');
          // W26O can show Home Hub as a card or a separate overlay.
          // An incoming AirPlay session also replaces the underlying card.
          if (
            !handoffPlayer(id) &&
            id !== 'airplay' &&
            id !== 'com.webos.app.homeconnect'
          )
            return report('unsupported-player');
        }
        handoff(popup.observedAt);
      },
      capture ? report : null
    );
}
function publishHandoff(pending, observedAt, sequence) {
  try {
    if (!ribbonOwnerLive() || readStop()) return;
  } catch (ignore) {
    return;
  }
  writeHandoff(pending, observedAt, sequence);
}
function writeHandoff(pending, observedAt, sequence) {
  try {
    storage.atomicRecord(
      renewalChannel,
      'presentation-handoff',
      JSON.stringify({
        session: pending.session,
        generation: pending.generation,
        observedAt: observedAt
      })
    );
  } catch (ignore) {
    // A missing service or unsafe channel must not interrupt Home monitoring.
    log({ event: 'presentation-handoff-unavailable' });
    if (sequence !== null)
      diagnostic('popup-handoff', {
        launchSequence: sequence,
        handoffState: 'write-failed'
      });
    return false;
  }
  if (sequence !== null)
    diagnostic('popup-handoff', {
      launchSequence: sequence,
      handoffState: 'published'
    });
  return true;
}
function prepareOwnerCurrent() {
  try {
    return storage.readRecord(data, 'pid') === String(process.pid);
  } catch (ignore) {
    return false;
  }
}
function retirePreparedHome() {
  startupPrepare = null;
  if (!preparedHome || !preparedHome.session) return;
  if (presentation.generation() === preparedHome.generation)
    presentation.invalidate();
  // Late passive queries cannot acquire the legacy companion session.
  preparedHome.session = null;
  log({ event: 'home-prepare-retired' });
}
// Only the canonical opt-in popup treats this marker as inert on an existing
// document. On a cold document its private Home context must prove ownership.
function preparePreservedHome(worker) {
  var intent = startupPrepare;
  startupPrepare = null;
  if (!intent) return;
  function current() {
    try {
      return (
        startGeneration &&
        prepareOwnerCurrent() &&
        !readStop() &&
        ribbonOwnerLive() &&
        worker === child &&
        !visitingLG &&
        !launching &&
        !irHomeGuard &&
        homeCloseState === 'idle' &&
        intent.generation === presentation.generation() &&
        (intent.sequence === foregroundSequence ||
          lastForeground === intent.source)
      );
    } catch (ignore) {
      return false;
    }
  }
  function skip(reason) {
    log({ event: 'home-prepare-skipped', reason: reason });
  }
  if (!current()) return skip('lifecycle');
  try {
    var info = JSON.parse(
      fs.readFileSync(
        '/media/developer/apps/usr/palm/applications/com.gathin.tvhome/appinfo.json',
        'utf8'
      )
    );
    if (
      info.id !== 'com.gathin.tvhome' ||
      info.type !== 'web' ||
      info.defaultWindowType !== 'popup' ||
      info.transparent !== true ||
      info.handlesRelaunch !== true ||
      info.cytvPreparesHome !== true
    )
      return skip('capability');
  } catch (ignore) {
    return skip('capability');
  }
  // Input discovery may take seconds. The ordinary foreground query is bounded
  // by screen-watch and never delays relay readiness or a real Home press.
  var expires = monotonic() + 2000,
    checked = false;
  screenWatch.foreground(function (source) {
    if (checked) return;
    checked = true;
    if (source !== intent.source || monotonic() > expires || !current())
      return skip('lifecycle');
    preparedHome = {
      generation: intent.generation,
      session: require('crypto').randomBytes(16).toString('hex')
    };
    var receipt = preparedHome;
    log({ event: 'home-prepare-requested' });
    var timer = setTimeout(function () {
      timer = null;
      if (preparedHome === receipt) retirePreparedHome();
      log({ event: 'home-prepare-result', result: 'unknown' });
    }, 3000);
    function result(message) {
      // Neither transport acceptance nor a late reply can grant or renew the lease.
      if (timer === null) return;
      clearTimeout(timer);
      timer = null;
      var accepted = message && message.payload && message.payload.returnValue;
      if (accepted !== true && preparedHome === receipt) retirePreparedHome();
      log({
        event: 'home-prepare-result',
        result:
          accepted === true
            ? 'accepted'
            : accepted === false
              ? 'rejected'
              : 'unknown'
      });
    }
    try {
      service.call(
        'luna://com.webos.applicationManager/launch',
        {
          id: 'com.gathin.tvhome',
          preload: 'full',
          params: {
            cytvPrepareHome: true,
            cytvPrepareGeneration: intent.generation
          }
        },
        result
      );
    } catch (ignore) {
      result(null);
    }
  }, true);
}
function retireRibbon() {
  if (!ribbonSession) return;
  ribbonSession = null;
  if (twoPackage) return;
  ribbonClosing = true;
  var timer = setTimeout(function () {
    finish(false);
  }, 3000);
  function finish(closed) {
    if (timer === null) return;
    clearTimeout(timer);
    timer = null;
    ribbonClosing = false;
    if (!closed) log({ event: 'ribbon-popup-close-unverified' });
  }
  function close(method) {
    try {
      service.call(
        'luna://com.webos.applicationManager/' + method,
        { id: 'com.gathin.tvhome.ribbon' },
        function (m) {
          if (timer === null) return;
          var reply = m && m.payload;
          var closed =
            reply &&
            (reply.returnValue === true ||
              (reply.returnValue === false &&
                reply.errorCode === 40 &&
                reply.errorText === 'com.gathin.tvhome.ribbon is not running'));
          if (method === 'closeByAppId' && !closed) close('dev/closeByAppId');
          else finish(closed);
        }
      );
    } catch (_) {
      finish(false);
    }
  }
  close('closeByAppId');
}
function closeOwnedHome(terminal) {
  if (homeCloseState !== 'idle' || !service) return;
  homeCloseState = 'pending';
  var started = monotonic(),
    replies = { normal: 'untried', developer: 'untried' },
    route = 'normal';
  var settled = false,
    timer = setTimeout(function () {
      replies[route] = 'timeout';
      finish('unknown');
    }, 3000);
  function finish(state) {
    if (settled) return;
    settled = true;
    clearTimeout(timer);
    homeCloseState = state;
    if (state !== 'closed')
      log({
        event: 'presentation-close-failed',
        result: state,
        normal: replies.normal,
        developer: replies.developer,
        elapsedMs: Math.round(monotonic() - started)
      });
    var waiters = homeCloseWaiters;
    homeCloseWaiters = [];
    waiters.forEach(function (done) {
      done(state !== 'unknown');
    });
  }
  function close(method) {
    route = method === 'closeByAppId' ? 'normal' : 'developer';
    var attempt = route;
    try {
      service.call(
        'luna://com.webos.applicationManager/' + method,
        { id: 'com.gathin.tvhome' },
        function (m) {
          if (settled || route !== attempt) return;
          var reply = m && m.payload;
          if (!reply || typeof reply.returnValue !== 'boolean') {
            replies[route] = 'invalid';
            return finish('unknown');
          }
          if (
            reply.returnValue ||
            (reply.errorCode === 40 &&
              reply.errorText === 'com.gathin.tvhome is not running') ||
            (reply.errorCode === 1 && reply.errorText === 'app is not running')
          )
            return finish('closed');
          replies[route] = 'refused';
          // Developer Mode may expose a separate close route. Both attempts
          // share the deadline and only target the canonical Home popup.
          if (terminal && method === 'closeByAppId')
            return close('dev/closeByAppId');
          finish('idle');
        }
      );
    } catch (e) {
      if (settled || route !== attempt) return;
      replies[route] = 'error';
      finish('unknown');
    }
  }
  close('closeByAppId');
}
function afterHomeClose(done) {
  if (homeCloseState === 'pending') homeCloseWaiters.push(done);
  else done(homeCloseState !== 'unknown');
}
// A cold popup may see the same empty foreground gap as screen-policy.
// Preserve only the in-flight physical launch, never a decoder observation.
var browserLookup = null,
  openingHome = null,
  liveGapUntil = 0;
function inTransitionGap(id) {
  return id === '' || id === 'com.webos.app.cpcover';
}
function inOpeningGap(opening, id) {
  return (
    id === '' ||
    (opening.source === 'com.webos.app.livetv' && inTransitionGap(id))
  );
}
function installedFullScreenHome() {
  try {
    var info = JSON.parse(
      fs.readFileSync(
        '/media/developer/apps/usr/palm/applications/com.gathin.tvhome/appinfo.json',
        'utf8'
      )
    );
    return (
      info.id === 'com.gathin.tvhome' &&
      info.type === 'web' &&
      info.defaultWindowType === 'card' &&
      info.cytvHomeWindow === 'fullscreen' &&
      info.transparent === false &&
      info.handlesRelaunch === true
    );
  } catch (ignore) {
    return false;
  }
}
function expireOpeningGap(opening) {
  if (opening.gapTimer) return;
  opening.gapTimer = expire;
  function expire() {
    if (
      openingHome !== opening ||
      !inOpeningGap(opening, lastForeground) ||
      opening.generation !== presentation.generation()
    )
      return;
    // A foreground callback may have already extended the wait before
    // the original timer ran. Leave the final timer in charge.
    if (opening.cardUntil && monotonic() < opening.cardUntil) return;
    // #1277: SAM accepted the card before the usual 2.5 s cutoff, but
    // webOS 6 still reported an empty foreground at the first WAM lookup.
    // Leave only that physical activation pending up to 10 s from dispatch.
    // The source-return deadline stays fixed and the player loses Pause.
    var until = opening.gapUntil + 7500;
    if (
      !opening.cardUntil &&
      opening.acceptedMagicApp &&
      monotonic() < until &&
      installedFullScreenHome()
    ) {
      opening.cardUntil = until;
      opening.pauseUntil = -1;
      presentation.observe(opening.generation, null);
      setTimeout(expire, Math.max(0, until - monotonic()));
      return;
    }
    invalidatePresentation(false);
  }
  setTimeout(expire, Math.max(0, opening.gapUntil - monotonic()));
}
// An event-loop stall can deliver a foreground callback before the overdue
// timer. Apply the same deadline and manifest checks in either order.
function checkOpeningDeadline() {
  var opening = openingHome;
  if (
    opening &&
    opening.acceptedMagicApp &&
    opening.gapTimer &&
    lastForeground === '' &&
    monotonic() >= (opening.cardUntil || opening.gapUntil)
  )
    opening.gapTimer();
}
function keepOpeningHome(id) {
  var opening = openingHome;
  if (!opening || opening.generation !== presentation.generation())
    return false;
  if (monotonic() >= opening.gapUntil) return false;
  var live = opening.source === 'com.webos.app.livetv';
  // An embedded LG Home can briefly take the foreground and then report
  // the same tuner. Consume that return once, within the original deadline.
  if (
    live &&
    opening.stock &&
    (lastForeground === opening.stock || inTransitionGap(lastForeground))
  ) {
    if (id === opening.stock) return true;
    if (inTransitionGap(id)) {
      if (lastForeground === opening.stock) expireOpeningGap(opening);
      return true;
    }
    openingHome = null;
    return id === opening.source;
  }
  var fromSource = lastForeground === opening.source;
  if (!fromSource && !inOpeningGap(opening, lastForeground)) return false;
  // Live TV and IR can expose LG Home after our dispatch (#1084, #1182).
  // Keep the launch but discard the old player's Pause intent.
  if (
    isStockHome(id) &&
    (live ||
      (irHomeGuard &&
        irHomeGuard.generation === opening.generation &&
        irHomeGuard.source === opening.source))
  ) {
    if (live) {
      opening.stock = id;
      opening.pauseUntil = -1;
    } else openingHome = null;
    return true;
  }
  if (inOpeningGap(opening, id)) {
    // An empty snapshot and a cover can alternate during one transition.
    // The first timer owns the original deadline, even when the gap changes.
    if (fromSource) expireOpeningGap(opening);
    return true;
  }
  return !fromSource && id === opening.source;
}
function invalidatePresentation(close, foregroundChange) {
  pendingHomePress = null;
  if (magicWatch) magicWatch.close();
  // An empty transition can retire decoder facts while the same popup
  // still covers the next card. Its own handoff ends on a real change.
  if (!foregroundChange) {
    liveGapUntil = 0;
    forgetHandoff();
  }
  openingHome = null;
  if (presentation) presentation.invalidate();
  if (close) closeOwnedHome();
}
function refreshPresentation(generation, done) {
  var sequence = foregroundSequence;
  function finish(id) {
    if (presentation.generation() !== generation) {
      done(false);
      return;
    }
    if (sequence !== foregroundSequence) id = lastForeground;
    presentation.observe(generation, id);
    done(true, id);
  }
  if (!screenWatch || typeof screenWatch.foreground !== 'function') {
    finish(null);
    return;
  }
  screenWatch.foreground(finish);
}
function browserFullscreen() {
  try {
    var choice = JSON.parse(
      storage.readChannelRecord(renewalChannel, 'browser-presentation')
    );
    var age = Date.now() - choice.at;
    return (
      choice.fullscreen === true &&
      typeof choice.at === 'number' &&
      age >= 0 &&
      age < 2 * 60 * 60 * 1000
    );
  } catch (ignore) {
    return false;
  }
}
function launchHome(reason, done) {
  forgetHandoff();
  if (reason !== 'startup') {
    retirePreparedHome();
    preparedHome = null;
  }
  // A deferred close reply cannot transfer an old activation to a new relay.
  var worker = child;
  var retained =
    reason === 'home' &&
    (lastForeground === 'com.gathin.tvhome' ||
      (twoPackage && presentation.sameSource(lastForeground))) &&
    presentation.active();
  // Desktop observers and Pause replies need a fresh generation. The old
  // number is only a paint hint, never a presentation grant.
  var previousSource = lastForeground;
  var previousFrame =
    !twoPackage && reason === 'home' && presentation.sameSource(lastForeground)
      ? presentation.generation()
      : null;
  var generation = presentation.begin(reason, retained);
  var ir = reason === 'home' && irHomeGuard;
  function open(current) {
    if (
      !current ||
      !generationCurrent() ||
      stopping ||
      stopRequested ||
      child !== worker ||
      (worker &&
        (worker.reason !== undefined ||
          worker.exited ||
          worker.watchdogKill)) ||
      visitingLG ||
      generation !== presentation.generation()
    ) {
      if (done) done(true);
      return;
    }
    afterHomeClose(function (known) {
      if (
        stopping ||
        !generationCurrent() ||
        stopRequested ||
        child !== worker ||
        (worker &&
          (worker.reason !== undefined ||
            worker.exited ||
            worker.watchdogKill)) ||
        visitingLG ||
        generation !== presentation.generation()
      ) {
        if (done) done(true);
        return;
      }
      if (!known) {
        if (done) done(false);
        return;
      }
      var earlyPause = false;
      function dispatch() {
        if (
          stopping ||
          stopRequested ||
          readStop() ||
          !generationCurrent() ||
          child !== worker ||
          visitingLG ||
          generation !== presentation.generation()
        ) {
          if (done) done(true);
          return;
        }
        homeCloseState = 'idle';
        var params =
          reason === 'home'
            ? { cytvHome: { reason: 'home', generation: generation } }
            : { reason: reason };
        // A network Back can reach the popup without a relay key event.
        // Bind its dismissal to this retry window, never to a later launch.
        if (reason === 'return' || reason === 'wake')
          params.cytvDismissGeneration = generation;
        if (previousFrame !== null && lastForeground === previousSource)
          params.cytvHome.previousFrame = previousFrame;
        if (ir && ir === irHomeGuard) accelerateIrContext(ir, generation);
        else if (reason === 'home' && !ir) watchMagicContext(generation);
        // The tuner can go through a cover before the relay reports HOME.
        // Keep only the original gap budget. A gap alone never launches Home.
        var tunerGap =
          reason === 'home' &&
          !ir &&
          inTransitionGap(lastForeground) &&
          monotonic() < liveGapUntil;
        openingHome =
          reason === 'home' &&
          !retained &&
          (tunerGap ||
            canWatchApp(lastForeground) ||
            isStockHome(lastForeground))
            ? {
                generation: generation,
                source: tunerGap ? 'com.webos.app.livetv' : lastForeground,
                gapUntil: tunerGap ? liveGapUntil : monotonic() + 2500,
                pauseUntil: tunerGap || earlyPause ? -1 : monotonic() + 15000
              }
            : null;
        if (tunerGap) expireOpeningGap(openingHome);
        homeLaunchPending = true;
        launch(
          'com.gathin.tvhome',
          function (ok, known) {
            if (ir && ok) ir.acceptedLaunches++;
            if (openingHome && openingHome.generation === generation) {
              if (!ok) openingHome = null;
              else if (
                !ir &&
                canWatchApp(openingHome.source) &&
                !shouldResumeLaunch.source(openingHome.source) &&
                monotonic() < openingHome.gapUntil
              )
                openingHome.acceptedMagicApp = true;
            }
            // A later accepted launch cannot settle an older timed-out SAM request.
            homeLaunchPending = false;
            homeLaunchUnknown = homeLaunchUnknown || !known;
            if (stopping || stopRequested || visitingLG) {
              if (homeCloseState === 'closed') homeCloseState = 'idle';
              invalidatePresentation(!terminalUI);
            }
            function complete(ok, known, delivered) {
              // Decide before the physical refusal handler releases the relay
              // and clears the newer press. An unknown SAM outcome never replays.
              var press = pendingHomePress;
              var keepRelay = !!(
                press &&
                known &&
                (generation !== press.generation ||
                  (!ok && reason !== 'home')) &&
                press.worker === child &&
                press.generation === presentation.generation() &&
                monotonic() < press.until &&
                !readStop()
              );
              if (done) done(ok, known, delivered, keepRelay);
              if (press !== pendingHomePress) return;
              pendingHomePress = null;
              // While IR waits for LG Home, only its timer or the LG
              // foreground event may dispatch the new press.
              if (keepRelay && !irHomeTimer) openHome(press.worker);
            }
            // A late refusal can follow a generation-bound WAM request.
            // Keep delivery evidence separate from a newer queued press.
            // Only a matching live window can confirm the original delivery.
            if (!done) return complete(ok, known);
            var grant = pendingHandoff;
            if (
              !ok &&
              known &&
              reason === 'home' &&
              !ir &&
              !retained &&
              previousSource === 'com.webos.app.livetv' &&
              grant &&
              grant.fullscreenDelivered &&
              grant.generation === generation
            ) {
              if (presentation.generation() === generation)
                return complete(ok, known, true);
              // The tuner may already have retired the decoder context.
              // Only a fresh popup read in that same LG dwell can confirm it.
              if (
                grant.tunerExit === stockWindowSequence &&
                screenWatch.homePopup
              )
                return screenWatch.homePopup(function (visible) {
                  complete(
                    ok,
                    known,
                    visible === true &&
                      grant === pendingHandoff &&
                      grant.tunerExit === stockWindowSequence
                  );
                }, generation);
            }
            complete(ok, known);
          },
          params,
          reason === 'home' ? 15000 : 3000
        );
      }
      // A successful SSAP reply after WAM takes focus does not mean that
      // the browser player saw the key. Confirm the live card before launch.
      var browser = 'com.webos.app.browser';
      if (
        reason === 'home' &&
        !ir &&
        !retained &&
        previousFrame === null &&
        lastForeground === browser &&
        (watchedApps || []).indexOf(browser) !== -1 &&
        screenWatch &&
        screenWatch.foreground &&
        screenWatch.pausePlayback &&
        browserFullscreen()
      ) {
        var sourceSequence = foregroundSequence,
          press = homeSequence;
        var settled = false;
        var deadlineTimer = setTimeout(function () {
          finishBrowser(null);
        }, 120);
        var finishBrowser = (browserLookup = function (id) {
          if (settled) return;
          settled = true;
          browserLookup = null;
          clearTimeout(deadlineTimer);
          if (id === false) {
            if (done) done(true);
            return;
          }
          if (
            id === browser &&
            lastForeground === browser &&
            foregroundSequence === sourceSequence &&
            press === homeSequence &&
            generation === presentation.generation() &&
            child === worker &&
            generationCurrent() &&
            !visitingLG &&
            !readStop() &&
            liveRibbonSession(true) &&
            browserFullscreen()
          ) {
            earlyPause = screenWatch.pausePlayback();
            diagnostic('home-pause', {
              pauseState: earlyPause ? 'sent' : 'send-failed',
              launchSequence: launchSequence + 1,
              homeSequence: press
            });
          }
          dispatch();
        });
        screenWatch.foreground(finishBrowser);
        return;
      }
      if (reason !== 'startup' || !automatic) {
        dispatch();
        return;
      }
      startupQueryGeneration = generation;
      var deadline = monotonic() + 12000,
        expedited = false;
      function checkForeground() {
        if (
          stopping ||
          stopRequested ||
          readStop() ||
          !generationCurrent() ||
          visitingLG ||
          generation !== presentation.generation()
        ) {
          if (done) done(true);
          return;
        }
        var sequence = foregroundSequence;
        function observed(id) {
          if (
            stopping ||
            stopRequested ||
            readStop() ||
            !generationCurrent() ||
            visitingLG ||
            generation !== presentation.generation()
          ) {
            if (done) done(true);
            return;
          }
          // A newer app wins. A gap can veto a launch but must never
          // discard a player that the fresh read would preserve.
          if (foregroundSequence !== sequence) {
            if (
              lastForeground &&
              !isStockHome(lastForeground) &&
              lastForeground !== 'com.webos.app.cpcover'
            )
              id = lastForeground;
            else if (
              lastForeground === '' &&
              (isStockHome(id) || id === 'com.webos.app.cpcover')
            )
              id = null;
          }
          if (id || monotonic() >= deadline) startupQueryGeneration = null;
          diagnostic('startup-foreground', { id: id });
          if (!id) {
            if (monotonic() < deadline) {
              // LG can appear just after an unregistered SSAP read. Let
              // one snapshot advance the retry, never authorize a launch.
              var retry = function (early) {
                if (startupRetryOnHome === retry) startupRetryOnHome = null;
                if (early === true) {
                  expedited = true;
                  clearTimeout(timer);
                }
                checkForeground();
              };
              var timer = setTimeout(retry, 200);
              if (!expedited && !homeControl.keepSource())
                startupRetryOnHome = retry;
              return;
            }
            log({ event: 'startup-foreground-unavailable' });
          } else if (isStockHome(id) || id === 'com.webos.app.cpcover') {
            dispatch();
            return;
          } else {
            log({ event: 'startup-preserved-foreground', id: id });
            if (
              typeof id === 'string' &&
              /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,255}$/.test(id) &&
              !/^(?:com\.gathin\.tvhome(?:\.|$)|com\.local\.nativehome(?:\.|$)|com\.cleanyourtv\.|io\.github\.razdva122\.cytv)/.test(
                id
              )
            )
              startupPrepare = {
                generation: generation,
                sequence: foregroundSequence,
                source: id
              };
          }
          if (done) done(true);
        }
        if (screenWatch && typeof screenWatch.foreground === 'function')
          screenWatch.foreground(observed);
        else observed(null);
      }
      checkForeground();
    });
  }
  // Ordinary Home activation never waits for a background preparation probe.
  open(true);
}
var resumeGuardUntil = 0,
  resumeRetries = 0,
  earlyReturn = null,
  lgHomeSince = null,
  lastLaunchSettledAt = 0;
// Opt-in, bounded observation only; never changes routing or starts another watcher.
var diagnosticUntil = 0,
  diagnosticExpires = 0,
  diagnosticControl = null,
  diagnosticAsleep = false,
  diagnosticNext = 0,
  homeSequence = 0,
  lastHomeAt = null,
  launchSequence = 0,
  diagnosticSession = null,
  diagnosticOpening = null;
function diagnostic(trigger, details) {
  if (!diagnosticUntil) return;
  var now = monotonic();
  if (now >= diagnosticUntil && trigger !== 'expired') {
    if (diagnosticControl) {
      // Retire this capture before publishing its terminal event. A newer
      // installer command still belongs to its own capture.
      try {
        storage.atomicRecord(data, 'control', '{}', {
          expectedControl: diagnosticControl
        });
      } catch (ignore) {}
      diagnosticControl = null;
    }
    diagnostic('expired');
    diagnosticUntil = 0;
    syncDiagnosticWindows();
    return;
  }
  // A first press near the one-minute cutoff can lose the last window
  // sample and the delayed renderer reply. Keep the original installer TTL.
  if (trigger === 'home' && homeSequence === 1 && diagnosticExpires) {
    diagnosticUntil = Math.max(
      diagnosticUntil,
      now + Math.min(15000, diagnosticExpires - Date.now())
    );
  }
  log(
    Object.assign(
      {
        event: 'home-diagnostic',
        session: diagnosticSession,
        controllerPid: process.pid,
        trigger: trigger,
        homeSequence: homeSequence,
        sinceHomeMs: lastHomeAt === null ? null : Math.round(now - lastHomeAt),
        foreground: trigger === 'popup-handoff' ? null : lastForeground,
        foregroundSource: 'subscription-cache',
        foregroundAgeMs:
          lastForegroundAt === null ? null : Math.round(now - lastForegroundAt),
        monitor: monitor,
        monitorReason: monitorReason,
        ready: ready,
        enabled: homeControl ? homeControl.enabled() : null,
        launching: launching,
        visitingLG: !!visitingLG
      },
      details || {}
    )
  );
}
var pendingDiagnosticOutcome;
function syncDiagnosticWindows() {
  pendingDiagnosticOutcome = null;
  if (screenWatch && screenWatch.setForegroundDiagnostics)
    screenWatch.setForegroundDiagnostics(
      diagnosticUntil ? recordDiagnosticWindows : null
    );
}
// A cached card can remain unchanged under a popup. Sample before and
// after the two context deadlines without touching the routing state.
function observeHomeLaunch(sequence, capture, hint) {
  // A retry can replace the single renderer record between the last two
  // samples. Check the preceding attempt once, only for this recorded press.
  if (pendingDiagnosticOutcome) pendingDiagnosticOutcome();
  var trace, lastProgress;
  try {
    trace = require('crypto').randomBytes(16).toString('hex');
    hint.trace = trace;
  } catch (ignore) {}
  var outcomeSeen = false;
  diagnosticOpening = {
    sequence: sequence,
    press: homeSequence,
    generation: hint.generation
  };
  function readProgress(final) {
    try {
      var record = JSON.parse(
        storage.readChannelRecord(renewalChannel, 'presentation-progress')
      );
      var progress =
        record &&
        record.trace === trace &&
        require('./contract-events').presentationProgress(record);
      if (progress && JSON.stringify(progress) !== lastProgress) {
        lastProgress = JSON.stringify(progress);
        progress.launchSequence = sequence;
        diagnostic('presentation-progress', progress);
      }
    } catch (ignore) {}
    if (final && !lastProgress)
      diagnostic('presentation-progress', {
        launchSequence: sequence,
        windowStage: 'unobserved'
      });
  }
  var lastOutcome,
    started = monotonic();
  function readOutcome(extended, final) {
    if (!trace) return;
    readProgress(final);
    if (outcomeSeen) return;
    try {
      var result = JSON.parse(
        storage.readChannelRecord(renewalChannel, 'presentation-outcome')
      );
      if (!result || result.trace !== trace) return;
      var clean = require('./contract-events').presentationRecord(result);
      // Older renderer reports have no clock. Keep their original deadline.
      if (!clean || (extended && !clean.entry) || clean.outcome === lastOutcome)
        return;
      lastOutcome = clean.outcome;
      clean.launchSequence = sequence;
      diagnostic('presentation-outcome', clean);
      if (
        !clean.entry ||
        ['received', 'ready', 'full', 'overlay'].indexOf(lastOutcome) < 0
      )
        outcomeSeen = true;
    } catch (ignore) {}
  }
  // Slow cold launches can spend over 25 s loading the profile. Poll only
  // the local slot, with no extra launches, input or SSAP traffic.
  function followRenderer() {
    if (!current() || !trace || outcomeSeen) return;
    readOutcome(true);
    if (outcomeSeen) return;
    if (monotonic() - started >= 40000) {
      if (!lastOutcome)
        diagnostic('presentation-outcome', {
          launchSequence: sequence,
          outcome: 'no-signal'
        });
      return;
    }
    setTimeout(followRenderer, 2000);
  }
  var press = homeSequence;
  function current(retrying) {
    return (
      diagnosticUntil &&
      monotonic() < diagnosticUntil &&
      capture === diagnosticSession &&
      sequence + (retrying ? 1 : 0) === launchSequence &&
      press === homeSequence &&
      !stopping &&
      !stopRequested
    );
  }
  function finishPrevious() {
    if (current(true)) readOutcome();
  }
  pendingDiagnosticOutcome = trace ? finishPrevious : null;
  function sample(index) {
    if (!current()) return;
    readOutcome();
    if (index === 3) {
      // WAM may deliver Home after all three window samples. Allow one
      // more renderer budget for its local result, without another SSAP read.
      if (trace && !outcomeSeen)
        setTimeout(function () {
          if (!current()) return;
          readOutcome(false, true);
          if (pendingDiagnosticOutcome === finishPrevious)
            pendingDiagnosticOutcome = null;
          if (trace) setTimeout(followRenderer, 2000);
        }, 3800);
      return;
    }
    function record(windows) {
      if (!current()) return;
      var state = 'unavailable';
      if (windows && windows.length && windows.length <= 16) {
        state = 'not-listed';
        for (var i = 0; i < windows.length; i++) {
          var item = windows[i];
          if (
            !item ||
            typeof item.appId !== 'string' ||
            typeof item.windowType !== 'string'
          ) {
            state = 'unavailable';
            break;
          }
          if (item.appId !== 'com.gathin.tvhome') continue;
          state =
            item.hidden === true ||
            item.visible === false ||
            item.obscured === true
              ? 'hidden'
              : item.windowType === '_WEBOS_WINDOW_TYPE_POPUP'
                ? 'popup'
                : item.windowType === '_WEBOS_WINDOW_TYPE_CARD'
                  ? 'card'
                  : 'listed';
          break;
        }
      }
      diagnostic('home-window', {
        launchSequence: sequence,
        windowState: state
      });
    }
    if (screenWatch && screenWatch.readDiagnosticWindows)
      screenWatch.readDiagnosticWindows(record);
    else record(null);
    setTimeout(
      function () {
        sample(index + 1);
      },
      index ? 2000 : 1400
    );
  }
  setTimeout(function () {
    sample(0);
  }, 800);
}
function recordDiagnosticWindows(windows) {
  var safe = [];
  windows.slice(0, 16).forEach(function (window) {
    if (
      window &&
      typeof window.appId === 'string' &&
      /^[a-zA-Z0-9_.-]{1,256}$/.test(window.appId) &&
      typeof window.windowType === 'string' &&
      /^[a-zA-Z0-9_]{1,64}$/.test(window.windowType)
    )
      safe.push({ appId: window.appId, windowType: window.windowType });
  });
  diagnostic('foreground-windows', { windows: safe });
}
function diagnosticCommand(command, raw, restored) {
  var cmd = command.cmd,
    nonce = command.nonce,
    expires = command.expires,
    durationMs = command.durationMs;
  if (cmd === 'diagnostics-start') {
    if (durationMs !== undefined) {
      if (
        durationMs !== 180000 ||
        typeof nonce !== 'string' ||
        !/^[a-f0-9]{32}$/.test(nonce)
      )
        return;
      expires = Date.now() + durationMs;
      var request = JSON.stringify({
        cmd: cmd,
        nonce: nonce,
        expires: expires
      });
      try {
        if (
          !storage.atomicRecord(data, 'control', request, {
            expectedControl: raw
          })
        )
          return;
      } catch (ignore) {
        return;
      }
      lastCommand = raw = request;
    }
    if (
      expires !== undefined &&
      (typeof expires !== 'number' ||
        !isFinite(expires) ||
        expires <= Date.now() ||
        expires - Date.now() > 180000)
    )
      return;
    diagnosticExpires = expires || 0;
    diagnosticControl = diagnosticExpires ? raw : null;
    diagnosticAsleep = false;
    diagnosticSession =
      typeof nonce === 'string' && /^[a-f0-9]{32}$/.test(nonce) ? nonce : null;
    diagnosticUntil =
      monotonic() +
      Math.min(
        60000,
        diagnosticExpires ? diagnosticExpires - Date.now() : 60000
      );
    diagnosticNext = monotonic() + 1000;
    homeSequence = 0;
    diagnosticOpening = null;
    lastHomeAt = null;
    diagnostic(restored ? 'resumed' : 'started', { durationMs: 60000 });
    syncDiagnosticWindows();
  }
  if (cmd === 'diagnostics-stop') {
    diagnostic('stopped');
    diagnosticUntil = 0;
    diagnosticControl = null;
    syncDiagnosticWindows();
  }
}
// Restore the bounded request before startup launches or subscriptions can fire.
try {
  var retainedControl = fs.readFileSync(data + '/control.json', 'utf8');
  var retainedRequest = JSON.parse(retainedControl);
  if (retainedRequest.cmd === 'diagnostics-start' && retainedRequest.expires) {
    diagnosticCommand(retainedRequest, retainedControl, true);
    lastCommand = retainedControl;
  }
} catch (ignore) {}
function screenLog(x) {
  if (x.event.indexOf('screen-watch-') === 0) {
    monitor = x.event;
    monitorReason = x.reason || null;
  }
  log(x);
  diagnostic('monitor');
}
function cancelResume() {
  resumeReconnect = null;
  resumePendingUntil = 0;
  resumeProbe = null;
  resumeGuardUntil = 0;
  earlyReturn = null;
  lgHomeSince = null;
}
log({
  event: 'start',
  startupSchema: 1,
  generation: startGeneration,
  pid: process.pid,
  uid: process.getuid(),
  automatic: automatic,
  diagnosticsSchema: 1
});
function launch(id, done, params, timeout) {
  var request = ++launchSequence;
  diagnostic('launch-request', { launchSequence: request, id: id });
  if (
    diagnosticUntil &&
    params &&
    params.cytvHome &&
    params.cytvHome.reason === 'home'
  )
    observeHomeLaunch(request, diagnosticSession, params.cytvHome);
  var settled = false;
  var deadline = setTimeout(function () {
    if (settled) return;
    settled = true;
    lastLaunchSettledAt = monotonic();
    log({ event: 'launch-timeout', id: id });
    diagnostic('launch-timeout', { launchSequence: request, id: id });
    if (done) done(false, false);
  }, timeout || 3000);
  service.call(
    'luna://com.webos.applicationManager/launch',
    params ? { id: id, params: params } : { id: id },
    function (m) {
      if (settled) return;
      settled = true;
      lastLaunchSettledAt = monotonic();
      clearTimeout(deadline);
      log({ event: 'launch', id: id, result: m.payload });
      diagnostic('launch-result', {
        launchSequence: request,
        id: id,
        returnValue: !!(m.payload && m.payload.returnValue === true)
      });
      if (done)
        done(
          m.payload && m.payload.returnValue === true,
          !!(m.payload && typeof m.payload.returnValue === 'boolean')
        );
    }
  );
}
var visitingLG = false,
  dismissedUntil = 0,
  suppressReturnUntil = 0;
function visitLG(done) {
  cancelIrHome();
  if (visitingLG) {
    if (done) done(false);
    return;
  }
  visitingLG = true;
  retirePreparedHome();
  invalidatePresentation(true);
  cancelResume();
  suppressReturnUntil = monotonic() + 7000;
  var deadline = monotonic() + 3500;
  function open() {
    if (launching && monotonic() < deadline) {
      setTimeout(open, 50);
      return;
    }
    if (launching || stopping) {
      visitingLG = false;
      if (done) done(false);
      return;
    }
    if (screenPolicy) screenPolicy.reset();
    launch(stockHome, function (ok) {
      visitingLG = false;
      if (done) done(ok);
    });
  }
  open();
}
var startupInput = twoPackage
  ? require('./startup-input').open(storage, data, log, function () {
      return (
        ready &&
        !stopping &&
        !stopRequested &&
        generationCurrent() &&
        !fs.existsSync(data + '/blocked') &&
        homeControl.enabled() &&
        !homeControl.keepSource()
      );
    })
  : null;
var homeControl = require('./home-control')(
  fs,
  data,
  function (enabled) {
    cancelIrHome();
    cancelResume();
    if (screenPolicy) screenPolicy.reset();
    if (child) child.stdin.write(enabled ? 'E' : 'D');
    if (!enabled) {
      retirePreparedHome();
      stopScreensaver();
      retireRibbon();
      invalidatePresentation(true);
    }
  },
  visitLG
);
if (setupGeneration !== undefined) {
  if (!generationCurrent()) process.exit(0);
  homeControl.set(true);
  if (!generationCurrent()) process.exit(0);
}
// Keep the legacy channel for older Home packages during upgrade/rollback.
// New Home submits only through its own service directory, visible in its jail.
var renewalChannel =
  '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control';
var seenRequests = {};
var homeChannels = [
  { directory: data, last: '' },
  {
    directory: renewalChannel,
    last: ''
  },
  {
    directory: renewalChannel,
    last: '',
    inputOnly: true
  },
  {
    directory: renewalChannel,
    last: '',
    catalogOnly: true
  },
  {
    directory: renewalChannel,
    last: '',
    ribbonOnly: true
  }
];
var inputStatusPending = null,
  catalogPending = null;
function readCatalog() {
  if (!catalogPending) {
    catalogPending = Promise.resolve().then(function () {
      return enrollment.inventory({ timeout: 3000, details: true });
    });
    catalogPending = catalogPending.then(
      function (apps) {
        catalogPending = null;
        return apps;
      },
      function () {
        catalogPending = null;
        throw Error('App inventory unavailable');
      }
    );
  }
  return catalogPending;
}
function readInputs() {
  if (!inputStatusPending) {
    inputStatusPending = Promise.resolve().then(function () {
      return enrollment.inventory({ inputs: true, timeout: 3000 });
    });
    inputStatusPending = inputStatusPending.then(
      function (devices) {
        inputStatusPending = null;
        return devices;
      },
      function () {
        inputStatusPending = null;
        throw Error('Input status unavailable');
      }
    );
  }
  return inputStatusPending;
}
function screensaverRequest(request, current, respond) {
  if (!screensaverOwner) {
    screensaverOwner = require('./screensaver-owner')({
      sharedHome: twoPackage,
      service: service,
      now: monotonic,
      log: log,
      powerActive: function () {
        return screensaverPowerActive;
      },
      loadSettings: function () {
        return JSON.parse(storage.readRecord(data, 'screensaver-preference'));
      },
      saveSettings: function (value) {
        storage.atomicRecord(
          data,
          'screensaver-preference',
          JSON.stringify(value)
        );
      },
      healthy: function () {
        return (
          ready &&
          !stopping &&
          !stopRequested &&
          homeControl.enabled() &&
          generationCurrent() &&
          !fs.existsSync(data + '/blocked') &&
          !(child && child.reason !== undefined)
        );
      }
    });
  }
  var owner = screensaverOwner;
  if (request.method === 'screensaverStop') {
    respond(owner.handle(request.method));
    return;
  }
  function finish(id) {
    if (!current()) return;
    function fail() {
      if (!current()) return;
      owner.stop();
      respond({
        returnValue: false,
        available: false,
        errorText: 'Screensaver unavailable'
      });
    }
    try {
      owner.foreground(id);
      var payload =
        request.method === 'screensaverConfigure'
          ? request.settings
          : undefined;
      if (
        (request.method === 'screensaverPreview' ||
          request.method === 'screensaverEligible') &&
        request.mediaUrl !== undefined
      )
        payload = { mediaUrl: request.mediaUrl };
      var result = owner.handle(request.method, payload, current);
      if (result && typeof result.then === 'function') {
        result.then(function (reply) {
          if (current()) respond(reply);
        }, fail);
      } else respond(result);
    } catch (ignore) {
      fail();
    }
  }
  var currentTime = monotonic();
  var inventory =
    screensaverCatalogAt !== null &&
    currentTime >= screensaverCatalogAt &&
    currentTime - screensaverCatalogAt < 30000
      ? Promise.resolve({ installedIds: screensaverCatalogIds })
      : readCatalog();
  inventory.then(
    function (catalog) {
      if (!current()) return;
      var ids = catalog && catalog.installedIds;
      if (!Array.isArray(ids)) {
        var apps = Array.isArray(catalog) ? catalog : catalog && catalog.apps;
        ids = Array.isArray(apps)
          ? apps.map(function (app) {
              return app && app.id;
            })
          : [];
      }
      if (
        screensaverCatalogAt === null ||
        currentTime - screensaverCatalogAt >= 30000
      ) {
        screensaverCatalogAt = currentTime;
        screensaverCatalogIds = ids.slice();
      }
      // A partial upgrade must never launch a screensaver intent into a
      // desktop Home that would interpret it as an ordinary activation.
      if (twoPackage) {
        try {
          var home = JSON.parse(
            fs.readFileSync(
              '/media/developer/apps/usr/palm/applications/com.gathin.tvhome/appinfo.json',
              'utf8'
            )
          );
          if (home.id !== 'com.gathin.tvhome' || home.cytvTwoPackage !== true)
            ids = [];
        } catch (_) {
          ids = [];
        }
      }
      owner.installed(ids);
      if (!screenWatch || typeof screenWatch.foreground !== 'function')
        finish(null);
      else {
        try {
          screenWatch.foreground(finish);
        } catch (ignore) {
          finish(null);
        }
      }
    },
    function () {
      if (!current()) return;
      screensaverCatalogAt = null;
      screensaverCatalogIds = [];
      owner.installed([]);
      finish(null);
    }
  );
}
function readHomeRequest(channel, hints) {
  var directory = channel.directory,
    prefix = channel.ribbonOnly
      ? 'ribbon'
      : channel.catalogOnly
        ? 'catalog'
        : channel.inputOnly
          ? 'input'
          : 'home';
  if (directory === renewalChannel && hints && !hints[prefix]) return;
  var request;
  try {
    request = JSON.parse(
      directory === data
        ? fs.readFileSync(directory + '/' + prefix + '-request.json', 'utf8')
        : require('./state-permissions').readChannelRecord(
            directory,
            prefix + '-request',
            seenRequests
          )
    );
  } catch (e) {
    return;
  }
  if (
    !request ||
    typeof request.id !== 'string' ||
    !/^[a-f0-9]{32}$/.test(request.id) ||
    request.id === channel.last
  )
    return;
  // Startup can display the window before READY. Revisit only this optional
  // request until its normal deadline, without reserving the channel.
  var validTime =
    typeof request.expires === 'number' &&
    request.expires >= Date.now() &&
    request.expires <= Date.now() + 6000;
  if (
    validTime &&
    channel.ribbonOnly &&
    request.method === 'handoffSession' &&
    !ready
  ) {
    delete seenRequests['ribbon-request'];
    return;
  }
  channel.last = request.id;
  if (!validTime) return;
  if (
    channel.catalogOnly &&
    (stopping ||
      stopRequested ||
      fs.existsSync(data + '/blocked') ||
      (child && child.reason !== undefined))
  )
    return;
  // Snapshot the latest launch at read time. A delayed reply may cross a
  // new launch or recording. Never log the channel nonce or session grant.
  var capture =
    diagnosticUntil &&
    channel.ribbonOnly &&
    request.method === 'presentationContext' &&
    diagnosticSession;
  var sequence = launchSequence,
    press = homeSequence,
    pressedAt = lastHomeAt;
  // Only a guarded fullscreen lookup carries the opening generation.
  // An ordinary lookup or a retained window is not proof of this launch.
  var opening = diagnosticOpening;
  function recordContext(state) {
    if (!capture || capture !== diagnosticSession) return;
    var details = {
      launchSequence: sequence,
      homeSequence: press,
      sinceHomeMs:
        pressedAt === null ? null : Math.round(monotonic() - pressedAt),
      contextState: state
    };
    if (
      opening &&
      opening.sequence === sequence &&
      opening.press === press &&
      typeof request.pauseGeneration === 'number' &&
      request.browserPauseGeneration === undefined
    )
      details.generationMatched =
        request.pauseGeneration === opening.generation;
    diagnostic('presentation-context', details);
  }
  recordContext('requested');
  handleHomeRequest(channel, request, function (result) {
    result.id = request.id;
    try {
      require('./state-permissions').atomicRecord(
        directory,
        prefix + '-response',
        JSON.stringify(result),
        { role: directory === data ? 'app' : 'channel' }
      );
    } catch (e) {
      log({ event: 'home-response-error', error: String(e) });
      return recordContext('write-failed');
    }
    // A written context may let the first popup appear while an older
    // window query is still in flight (#1084). It does not prove visibility.
    if (
      irHomeGuard &&
      channel.ribbonOnly &&
      request.method === 'presentationContext' &&
      result.returnValue &&
      result.session &&
      result.generation === irHomeGuard.generation
    )
      irHomeGuard.repliedGeneration = result.generation;
    // A fullscreen request echoes the generation sent in SAM launch params.
    // Generic/preload reads cannot establish delivery of this physical press.
    if (
      channel.ribbonOnly &&
      request.method === 'presentationContext' &&
      result.returnValue &&
      result.session &&
      pendingHandoff &&
      pendingHandoff.session === result.session &&
      pendingHandoff.generation === result.generation &&
      typeof request.pauseUntil === 'number' &&
      request.pauseUntil > Date.now() &&
      request.pauseUntil <= Date.now() + 1500 &&
      (request.browserPauseGeneration === result.generation ||
        request.pauseGeneration === result.generation)
    )
      pendingHandoff.fullscreenDelivered = true;
    recordContext(
      result.superseded
        ? 'superseded'
        : result.returnValue && result.session
          ? 'replied'
          : 'unavailable'
    );
  });
}
function handleHomeRequest(channel, request, respond) {
  var directory = channel.directory;
  if (
    (channel.ribbonOnly &&
      request.method !== 'presentationContext' &&
      request.method !== 'handoffSession' &&
      request.method !== 'ribbonSession') ||
    (channel.inputOnly && request.method !== 'inputStatus') ||
    (channel.catalogOnly && request.method !== 'listApps')
  )
    return respond({ returnValue: false });
  try {
    if (channel.ribbonOnly && request.method === 'handoffSession') {
      // Ordinary launches do not carry a physical Home generation. Use
      // a fresh grant even if the previous window had the same generation.
      if (!ribbonOwnerLive() || readStop())
        return respond({ returnValue: false });
      var grant = {
        returnValue: true,
        generation: presentation.generation(),
        session: require('crypto').randomBytes(16).toString('hex')
      };
      watchHandoff(grant, false);
      respond(grant);
    } else if (channel.ribbonOnly && request.method === 'ribbonSession') {
      var session = liveRibbonSession();
      respond({ returnValue: !!session, session: session });
    } else if (
      !channel.inputOnly &&
      !channel.catalogOnly &&
      directory !== data &&
      [
        'screensaverStatus',
        'screensaverConfigure',
        'screensaverPreview',
        'screensaverActivity',
        'screensaverEligible',
        'screensaverStop'
      ].indexOf(request.method) >= 0
    ) {
      screensaverRequest(
        request,
        function () {
          return (
            channel.last === request.id &&
            request.expires > Date.now() &&
            !stopping &&
            !stopRequested &&
            !(child && child.reason !== undefined)
          );
        },
        respond
      );
    } else if (
      !channel.inputOnly &&
      directory !== data &&
      request.method === 'presentationContext'
    ) {
      var generation = presentation.generation();
      var browserOnly = request.browserPauseGeneration !== undefined;
      var pauseGeneration = browserOnly
        ? request.browserPauseGeneration
        : request.pauseGeneration;
      // A late fullscreen read can reach us before WAM delivers the
      // newer physical launch. Signal only a pending handoff, never a grant.
      var supersededContext = function () {
        var result = { returnValue: false, superseded: true };
        if (
          channel.ribbonOnly &&
          (!browserOnly || request.pauseGeneration === undefined) &&
          typeof pauseGeneration === 'number' &&
          openingHome &&
          openingHome.generation === presentation.generation() &&
          openingHome.generation > pauseGeneration &&
          monotonic() < openingHome.gapUntil
        )
          result.pendingGeneration = openingHome.generation;
        respond(result);
      };
      // Another Home press can win before we even read the previous
      // fullscreen request. Leave the new launch and its watcher intact.
      if (
        channel.ribbonOnly &&
        ((pauseGeneration !== undefined && pauseGeneration !== generation) ||
          (browserOnly && request.pauseGeneration !== undefined))
      )
        return supersededContext();
      if (channel.ribbonOnly && magicWatch) magicWatch.close();
      var capture = diagnosticUntil && diagnosticSession;
      var sequence = launchSequence,
        press = homeSequence,
        pressedAt = lastHomeAt;
      function recordPause(state) {
        if (capture && capture === diagnosticSession)
          diagnostic('home-pause', {
            launchSequence: sequence,
            homeSequence: press,
            sinceHomeMs:
              pressedAt === null ? null : Math.round(monotonic() - pressedAt),
            pauseState: state
          });
      }
      if (
        channel.ribbonOnly &&
        irHomeGuard &&
        irHomeGuard.generation === generation
      ) {
        irHomeGuard.presentationContextRequested = true;
        stopIrContext(irHomeGuard);
      }
      refreshPresentation(generation, function (current, foreground) {
        if (
          channel.last !== request.id ||
          stopping ||
          stopRequested ||
          (child && child.reason !== undefined) ||
          request.expires <= Date.now()
        )
          return;
        // A new launch can supersede an in-flight foreground read. Settle
        // the old nonce without granting it the new activation's context.
        // Silence would keep the single-flight broker busy for five seconds.
        checkOpeningDeadline();
        if (!current || generation !== presentation.generation())
          return supersededContext();
        var context = presentation.context();
        if (channel.ribbonOnly) {
          var opening = openingHome;
          // Only a live, visible full-screen lookup echoes this generation.
          // A generic/preload read cannot consume the pending card.
          if (opening && opening.cardUntil) {
            if (foreground && foreground !== 'com.gathin.tvhome') {
              invalidatePresentation(false);
              return respond({ returnValue: false, superseded: true });
            }
            if (
              pauseGeneration !== opening.generation ||
              typeof request.pauseUntil !== 'number' ||
              request.pauseUntil <= Date.now() ||
              request.pauseUntil > Date.now() + 1500
            )
              return respond({ returnValue: false, superseded: true });
          }
          openingHome = null;
          // A passive canonical window never acquires the old companion's
          // session. Retiring this lease needs no cross-app close or new launch.
          if (preparedHome)
            context.session =
              prepareOwnerCurrent() && !readStop() && ribbonOwnerLive()
                ? preparedHome.session
                : null;
          else context.session = liveRibbonSession(true);
          if (!preparedHome && context.session && presentation.active())
            watchHandoff(context, true);
          // Only the first live lookup for the physical launch can pause the
          // very same app. Never send a key to another app, source or LG Home.
          if (
            opening &&
            context.session &&
            context.eligible &&
            pauseGeneration === generation &&
            (!browserOnly || foreground === 'com.webos.app.browser') &&
            opening.generation === generation &&
            channel.last === request.id &&
            typeof request.pauseUntil === 'number' &&
            monotonic() <= opening.pauseUntil &&
            request.pauseUntil > Date.now() &&
            request.pauseUntil <= Date.now() + 1500 &&
            foreground === opening.source &&
            lastForeground === foreground &&
            !shouldResumeLaunch.source(foreground) &&
            !readStop() &&
            screenWatch &&
            screenWatch.pausePlayback
          ) {
            var sent = screenWatch.pausePlayback(
              capture ? recordPause : undefined
            );
            recordPause(sent ? 'sent' : 'send-failed');
          } else if (pauseGeneration !== undefined) {
            recordPause(
              !opening
                ? 'no-opening'
                : !context.session
                  ? 'no-session'
                  : !context.eligible
                    ? 'ineligible'
                    : foreground !== opening.source ||
                        lastForeground !== foreground
                      ? 'source-changed'
                      : 'guard-skipped'
            );
          }
          context.sourceRevision = presentation.sourceRevision();
          context.ribbonForeground =
            foreground === 'com.gathin.tvhome' || context.eligible;
        }
        respond(context);
      });
    } else if (
      !channel.inputOnly &&
      directory !== data &&
      request.method === 'presentationDismissed'
    ) {
      if (pendingHandoff && request.generation === pendingHandoff.generation)
        forgetHandoff();
      var dismissed = presentation.dismiss(request.generation);
      if (dismissed) {
        diagnostic('presentation-dismissed', {
          launchSequence: launchSequence
        });
        cancelIrHome();
        cancelResume();
        screenPolicy.reset();
        // Explicit Back over stock Home has no pending tile launch. Reset
        // above consumes the old origin, so another LG notification alone
        // cannot reopen Home. A later watched app can exit immediately.
        dismissedUntil =
          request.directBack === true && isStockHome(lastForeground)
            ? 0
            : monotonic() + 7000;
      }
      respond({
        returnValue: dismissed,
        dismissed: dismissed,
        generation: request.generation
      });
    } else if (request.method === 'homeStatus')
      respond({
        returnValue: true,
        enabled: homeControl.enabled(),
        keepSource: homeControl.keepSource()
      });
    else if (request.method === 'setHomeControl') {
      homeControl.set(request.enabled);
      syncStartupInput();
      respond({ returnValue: true, enabled: homeControl.enabled() });
    } else if (request.method === 'setKeepSource') {
      homeControl.setKeepSource(request.enabled);
      syncStartupInput();
      log({ event: 'keep-source', enabled: homeControl.keepSource() });
      respond({
        returnValue: true,
        enabled: homeControl.enabled(),
        keepSource: homeControl.keepSource()
      });
    } else if (request.method === 'openLGHome')
      visitLG(function (ok) {
        respond({ returnValue: ok });
      });
    else if (channel.catalogOnly && request.method === 'listApps')
      readCatalog().then(
        function (apps) {
          if (
            !stopping &&
            !stopRequested &&
            !fs.existsSync(data + '/blocked') &&
            !(child && child.reason !== undefined) &&
            request.expires > Date.now()
          )
            respond(
              Array.isArray(apps)
                ? { returnValue: true, apps: apps }
                : {
                    returnValue: true,
                    apps: apps.apps,
                    installedIds: apps.installedIds
                  }
            );
        },
        function () {
          if (
            !stopping &&
            !stopRequested &&
            !fs.existsSync(data + '/blocked') &&
            !(child && child.reason !== undefined) &&
            request.expires > Date.now()
          )
            respond({
              returnValue: false,
              errorText: 'App inventory unavailable'
            });
        }
      );
    else if (channel.inputOnly && request.method === 'inputStatus')
      readInputs().then(
        function (devices) {
          if (
            !stopping &&
            !stopRequested &&
            !fs.existsSync(data + '/blocked') &&
            request.expires > Date.now()
          )
            respond({ returnValue: true, devices: devices });
        },
        function () {
          if (
            !stopping &&
            !stopRequested &&
            !fs.existsSync(data + '/blocked') &&
            request.expires > Date.now()
          )
            respond({
              returnValue: false,
              errorText: 'Input status unavailable'
            });
        }
      );
    else respond({ returnValue: false, errorText: 'Invalid Home request' });
  } catch (e) {
    respond({ returnValue: false, errorText: String(e) });
  }
}
// A watchdog latch also prevents a new controller from restarting an orphaned
// relay. Only this live controller's successful READY may clear it, never blocked.
function watchdogLatch() {
  // This controller owns the bounded recovery attempt. A terminal decision
  // advances the Stop generation through block(), not this temporary fence.
  fs.writeFileSync(data + '/watchdog', 'stopped', { mode: 420 });
  retirePreparedHome();
  retireRibbon();
}
function readStop() {
  if (!generationCurrent()) {
    stopRequested = true;
    retirePreparedHome();
    return true;
  }
  try {
    if (
      JSON.parse(fs.readFileSync(data + '/control.json', 'utf8')).cmd === 'stop'
    ) {
      stopRequested = true;
      cancelIrHome();
      rememberTerminalHandoff();
      block(false);
      cancelResume();
    }
  } catch (e) {
    if (e.code && e.code !== 'ENOENT') throw e;
  }
  return stopRequested;
}
function cleanupRelay(done) {
  cleaning = true;
  var timeoutMs = 2500,
    expires = monotonic() + timeoutMs,
    settled = false,
    c;
  var deadline = setTimeout(function () {
    if (c) c.kill('SIGKILL');
    complete(false);
  }, timeoutMs);
  function complete(ok) {
    if (settled) return;
    settled = true;
    clearTimeout(deadline);
    cleaning = false;
    done(ok);
  }
  // TV Node 8.12 can abort in uv_close when spawning from the old relay's
  // close callback (#1167). Leave that turn within the original time limit.
  setTimeout(function () {
    if (settled) return;
    if (monotonic() >= expires) return complete(false);
    try {
      c = cp.spawn(root + '/relay', ['cleanup'], { stdio: 'ignore' });
      c.on('error', function () {
        complete(false);
      });
      c.on('close', function (code, signal) {
        log({ event: 'cleanup', code: code, signal: signal });
        if (code !== 0 || signal)
          log({
            event: 'contract-event',
            contract: require('./contract-events').runtimeOutcome(
              code,
              undefined,
              signal,
              true
            )
          });
        complete(code === 0 && !signal);
      });
    } catch (e) {
      complete(false);
    }
  }, 1);
}
function classifyExit(snapshot) {
  var decision = policy.classifyExit(snapshot);
  decision.diagnostics.forEach(function (event) {
    log({ event: 'contract-event', contract: event });
  });
  return decision;
}
function liveStop(recovering) {
  return (
    readStop() ||
    fs.existsSync(data + '/blocked') ||
    (!recovering && fs.existsSync(data + '/watchdog'))
  );
}
function finish(decision) {
  if (stopping) return;
  if (typeof decision !== 'object' || decision === null)
    decision = classifyExit({
      code: decision,
      ready: ready,
      stop: stopRequested
    });
  var code = decision.code,
    signal = decision.signal;
  if (decision.terminalUI) rememberTerminalHandoff();
  stopping = true;
  retirePreparedHome();
  retireRibbon();
  stopScreensaver();
  terminalUI = decision.terminalUI;
  invalidatePresentation(!terminalUI);
  clearTimeout(restartTimer);
  clearTimeout(startupTimer);
  cancelIrHome();
  cancelResume();
  if (screenWatch) screenWatch.close();
  clearInterval(timer);
  log({
    event: 'worker-exit',
    code: code,
    signal: signal,
    release: decision.release
  });
  if (
    decision.action === 'terminal' &&
    (code || signal) &&
    code !== 22 &&
    decision.reportedReason !== 27 &&
    !(decision.diagnostics || []).some(function (e) {
      return e.field === 'exit';
    })
  ) {
    log({
      event: 'contract-event',
      contract: require('./contract-events').runtimeOutcome(
        code,
        decision.reportedReason,
        signal,
        false
      )
    });
  }
  if (decision.block && generationCurrent()) block(!terminalUI);
  // A signal can replace the OS exit code after the relay reported emergency.
  // Keep the real code/signal above for cleanup policy and diagnostics.
  function end() {
    if (
      ribbonClosing ||
      (screensaverOwner && screensaverOwner.closePending())
    ) {
      if (monotonic() < finishDeadline) {
        setTimeout(end, 50);
        return;
      }
      log({
        event: ribbonClosing
          ? 'ribbon-popup-close-pending-on-exit'
          : 'screensaver-popup-close-pending-on-exit'
      });
    }
    try {
      fs.unlinkSync(pidPath);
    } catch (e) {}
    afterBootOff(function () {
      process.exit(decision.exitCode);
    });
  }
  // Let an already-issued custom-Home request settle before the final LG launch.
  var finishDeadline = monotonic() + 3200,
    relayClean = true;
  function failed(reason) {
    log({ event: 'terminal-ui-failed', reason: reason });
    end();
  }
  function cleaned() {
    if (!terminalUI) {
      end();
      return;
    }
    if (
      (launching || homeLaunchPending || ribbonClosing) &&
      monotonic() < finishDeadline
    ) {
      setTimeout(cleaned, 50);
      return;
    }
    if (launching || homeLaunchPending) {
      failed('home-launch-pending');
      return;
    }
    if (!relayClean) {
      failed('input-cleanup-failed');
      return;
    }
    if (homeLaunchUnknown) {
      failed('home-launch-unknown');
      return;
    }
    // Let a subscribed window dismiss itself in parallel with SAM. Keep
    // the same close deadline and require a separate SAM acknowledgement.
    var handoffRequested =
      !!terminalHandoff &&
      prepareOwnerCurrent() &&
      writeHandoff(terminalHandoff, Date.now(), null);
    // A surviving popup can outrank LG Home for input focus. Wait for its
    // bounded close attempt, but never require close permission to request LG.
    closeOwnedHome(true);
    afterHomeClose(function () {
      var closed = homeCloseState === 'closed';
      launch(stockHome, function (ok) {
        if (!ok) {
          failed('lg-launch-unconfirmed');
          return;
        }
        log({
          event: 'terminal-ui-requested',
          handoffRequested: handoffRequested,
          homeClosed: closed,
          lgLaunchAccepted: true
        });
        setTimeout(end, 300);
      });
    });
  }
  if (decision.cleanup)
    cleanupRelay(function (ok) {
      relayClean = ok;
      if (!ok) block(!terminalUI);
      cleaned();
    });
  else cleaned();
}
function workerClosed(worker, code, signal) {
  if (child !== worker || stopping) return;
  startupPrepare = null;
  cancelIrHome();
  readStop();
  var now = monotonic();
  restarts = restarts.filter(function (t) {
    return now - t < 600000;
  });
  var decision = classifyExit({
    code: code,
    signal: signal,
    reportedReason: worker.reason,
    tracked: child === worker,
    ready: ready,
    watchdogKill: worker.watchdogKill,
    stop: stopRequested,
    blocked: fs.existsSync(data + '/blocked'),
    watchdog: fs.existsSync(data + '/watchdog'),
    watchdogOwned: worker.watchdogKill || worker.reason === 20,
    retryCount: restarts.length
  });
  child = null;
  ready = false;
  stopScreensaver();
  buffer = '';
  waitingForInput = false;
  if (code === 27 && worker.reason === 27) decision.release = worker.release;
  diagnostic('relay-exit', {
    relayCode: code,
    release: decision.release,
    retry: decision.action === 'retry-watchdog'
  });
  if (decision.action === 'terminal') {
    if (decision.retryLimit) log({ event: 'worker-restart-limit' });
    finish(decision);
    return;
  }
  restarts.push(now);
  watchdogLatch();
  log({
    event: 'worker-restart',
    code: code,
    signal: signal,
    attempt: restarts.length
  });
  cleanupRelay(function (ok) {
    if (stopping) return;
    if (!ok) {
      finish(11);
      return;
    }
    if (liveStop(true)) {
      finish(0);
      return;
    }
    restartTimer = setTimeout(function () {
      restartTimer = null;
      if (stopping) return;
      if (liveStop(true)) {
        finish(0);
        return;
      }
      start(true);
    }, 1500);
  });
}
function start(recovering) {
  if (stopping || liveStop(recovering)) {
    if (!stopping) finish(0);
    return;
  }
  buffer = '';
  ready = false;
  waitingForInput =
    (automatic && launchParams.nativeHomeBoot === true) || !!resumeStoppedInput;
  var args = waitingForInput ? ['boot'] : startGeneration ? ['setup'] : [];
  if (startGeneration) args.push(startGeneration);
  if (!homeControl.enabled()) args.push('--home-off');
  var worker = cp.spawn(root + '/relay', args, {
    // Older relays ignore this. Older controllers require plain numeric EXIT.
    env: Object.assign({}, process.env, { CYTV_RELAY_RELEASE_V1: '1' }),
    stdio: ['pipe', 'pipe', 'pipe']
  });
  // Synchronous setup and spawn can stall during a power transition.
  lastAck = monotonic();
  worker.recovering = recovering;
  worker.startupDeadline = lastAck + RELAY_STARTUP_TIMEOUT;
  child = worker;
  log({ event: 'worker-start', pid: worker.pid });
  worker.stderr.on('data', function (b) {
    if (child === worker) log({ stderr: String(b) });
  });
  worker.on('error', function (e) {
    if (child !== worker || stopping) return;
    log({ error: String(e) });
    finish(1);
  });
  // close follows exit AND stdio drain; the old relay/lock cannot overlap a retry.
  worker.on('exit', function () {
    worker.exited = true;
    if (child === worker) cancelIrHome();
  });
  worker.on('close', function (code, signal) {
    workerClosed(worker, code, signal);
  });
  worker.stdout.on('data', function (b) {
    if (child !== worker || stopping) return;
    buffer += b;
    var i;
    while ((i = buffer.indexOf('\n')) >= 0) {
      var line = buffer.slice(0, i);
      buffer = buffer.slice(i + 1);
      if (line === 'P') {
        lastAck = monotonic();
        continue;
      }
      // Keep the terminal fence and policy on the original numeric announcement.
      var release = /^EXIT 27 (triple-home|sync-dropped)$/.exec(line);
      if (release) line = 'EXIT 27';
      var panel = line.indexOf('PANEL ') === 0;
      if (!panel) log({ event: 'worker', message: line });
      if (/^EXIT [0-9]+$/.test(line)) {
        worker.reason = Number(line.slice(5));
        worker.release = release ? release[1] : undefined;
        cancelIrHome();
      }
      if (worker.reason !== undefined || worker.watchdogKill || worker.exited)
        continue;
      if (line === 'INPUT_WAIT') {
        if (worker.startupDeadline) lastAck = monotonic();
        worker.startupDeadline = 0;
        powerPolicy.inputLost();
        ready = false;
        waitingForInput = true;
        stopScreensaver();
        cancelIrHome();
        screenPolicy.reset();
        invalidatePresentation(false);
        continue;
      }
      if (line === 'IR_LOST' && irHomeGuard) cancelIrHome();
      if (waitingForInput && line !== 'READY') continue;
      if (panel) {
        if (pendingHandoff && /^PANEL [0-9]{1,15}$/.test(line))
          pendingHandoff.panel(Number(line.slice(6)));
        continue;
      }
      if (line === 'BACK_DOWN') {
        if (browserLookup) browserLookup(false);
        liveGapUntil = 0;
        if (openingHome && inOpeningGap(openingHome, lastForeground))
          invalidatePresentation(false);
        openingHome = null;
        cancelIrHome();
        cancelResume();
        screenPolicy.back(true, monotonic());
      }
      if (
        line === 'BACK_UP' &&
        screenPolicy.back(false, monotonic()) &&
        ready &&
        !stopping &&
        !stopRequested &&
        homeControl.enabled() &&
        screenWatch &&
        typeof screenWatch.probeHomeLayout === 'function'
      )
        probeBackExit(worker);
      if (line === 'HOME' || line === 'IRHOME') {
        screenPolicy.clearBack();
        homeSequence++;
        lastHomeAt = monotonic();
        diagnostic('home');
      }
      if (line === 'READY') {
        if (liveStop(worker.recovering)) {
          worker.stdin.write('Q');
          continue;
        }
        waitingForInput = false;
        worker.startupDeadline = 0;
        ready = true;
        try {
          screensaverRequest(
            { method: 'screensaverStatus' },
            function () {
              return ready && !stopping && !stopRequested;
            },
            function () {}
          );
        } catch (ignore) {}
        lastAck = monotonic();
        if (worker.recovering) {
          try {
            fs.unlinkSync(data + '/watchdog');
          } catch (e) {
            if (e.code !== 'ENOENT') throw e;
          }
          worker.recovering = false;
        }
        worker.stdin.write(homeControl.enabled() ? 'E' : 'D');
        log({ event: 'worker-ready', homeEnabled: homeControl.enabled() });
        syncStartupInput();
        preparePreservedHome(worker);
      }
      if (line === 'HOME') {
        // A coalesced Magic press still needs the original context watch.
        if (!launching || irHomeGuard) cancelIrHome();
        openHome(worker);
      }
      // Repeated IR Home presses restart the delay, so they open Home once.
      if (line === 'IRHOME') {
        cancelIrHome();
        cancelResume();
        irHomeGuard = {
          worker: worker,
          source: lastForeground,
          until: monotonic() + 10000,
          retries: 0,
          lastLaunch: monotonic(),
          homeSeen: false,
          homeObserved: lastForeground === 'com.gathin.tvhome',
          acceptedLaunches: 0,
          presentationContextRequested: false
        };
        // A retired launch may be refused before the IR delay elapses.
        // Track the new press now so that refusal cannot release its relay.
        var delay =
          lastForeground === 'com.webos.app.livetv'
            ? IR_LIVE_TV_HOME_DELAY
            : IR_HOME_DELAY;
        if (launching) queueHomePress(worker, monotonic() + delay);
        irHomeTimer = setTimeout(function () {
          irHomeTimer = null;
          if (child === worker && ready && !stopping) openHome(worker);
        }, delay);
      }
    }
  });
  worker.stdin.on('error', function () {});
}
// A Magic Home request can arrive just after the 400 ms heartbeat.
// Wake only the checked presentation channel for this launch. Missed events
// and unavailable watches still use the ordinary controller poll.
var magicWatch;
function watchMagicContext(generation) {
  if (magicWatch) magicWatch.close();
  var owner = { close: close };
  function close() {
    if (magicWatch !== owner) return;
    magicWatch = null;
    clearTimeout(owner.timer);
    if (owner.watcher) {
      try {
        owner.watcher.close();
      } catch (ignore) {}
    }
  }
  magicWatch = owner;
  try {
    owner.watcher = storage.watchChannelRecord(
      renewalChannel,
      'ribbon-request',
      function () {
        if (magicWatch !== owner) return;
        // A watch notification is optional. Leave a failed probe to the
        // regular heartbeat and never service an unchecked request.
        try {
          if (
            presentation.generation() !== generation ||
            readStop() ||
            !ribbonOwnerLive()
          )
            return close();
        } catch (ignore) {
          return close();
        }
        homeChannels.forEach(function (channel) {
          if (channel.ribbonOnly) readHomeRequest(channel);
        });
      }
    );
    owner.watcher.on('error', close);
    owner.timer = setTimeout(close, 3800);
  } catch (ignore) {
    close();
  }
}
function stopIrContext(guard) {
  clearTimeout(guard.contextTimer);
  guard.contextTimer = null;
}
// The warm popup stays transparent until this one channel replies. Leave
// the worker heartbeat, all other channels and cold-launch fallback alone.
function accelerateIrContext(guard, generation) {
  stopIrContext(guard);
  guard.generation = generation;
  var deadline = monotonic() + 400;
  function read() {
    if (
      irHomeGuard !== guard ||
      presentation.generation() !== generation ||
      monotonic() > deadline ||
      !ribbonOwnerLive() ||
      readStop()
    )
      return;
    homeChannels.forEach(function (channel) {
      if (channel.ribbonOnly) readHomeRequest(channel);
    });
    if (guard.contextTimer !== null && monotonic() < deadline)
      guard.contextTimer = setTimeout(read, 40);
  }
  guard.contextTimer = setTimeout(read, 40);
}
function cancelIrHome() {
  pendingHomePress = null;
  if (magicWatch) magicWatch.close();
  if (irHomeGuard) stopIrContext(irHomeGuard);
  clearTimeout(irHomeTimer);
  irHomeTimer = null;
  irHomeGuard = null;
}
// An accepted cold launch may leave LG's ribbon over the original card
// without any scalar transition (#687). Require two independent snapshots.
// A missing reply or a renderer that has already asked for context vetoes it.
function checkIrRibbon(guard, now) {
  function current() {
    return (
      guard === irHomeGuard &&
      monotonic() < guard.until &&
      !launching &&
      guard.acceptedLaunches === 1 &&
      !guard.retries &&
      !guard.homeObserved &&
      !guard.presentationContextRequested &&
      guard.generation === presentation.generation() &&
      guard.source === lastForeground
    );
  }
  if (
    !screenWatch ||
    !screenWatch.homePopup ||
    guard.ribbonDone ||
    !canWatchApp(guard.source) ||
    guard.source === 'com.webos.app.livetv' ||
    now - guard.lastLaunch < (guard.ribbonAt ? 6000 : 800) ||
    (guard.ribbonAt && now - guard.ribbonAt < 600) ||
    !current()
  )
    return;
  guard.checking = true;
  guard.ribbonDone = true;
  var sequence = stockWindowSequence;
  screenWatch.homePopup(
    function (result) {
      guard.checking = false;
      if (result !== 'ribbon' || sequence !== stockWindowSequence || !current())
        return;
      if (!guard.ribbonAt) {
        guard.ribbonAt = monotonic();
        guard.ribbonDone = false;
        return;
      }
      guard.retries++;
      log({ event: 'ir-home-retry', attempt: guard.retries });
      openHome(guard.worker);
    },
    guard.generation,
    guard.source
  );
}
function irProbeDue(guard, now) {
  var elapsed = now - guard.lastLaunch;
  // A popup can appear and disappear before the cold fallback (#1084).
  // Take one early sample, then follow only a positively observed popup.
  var early =
    guard.retries === 0 &&
    guard.acceptedLaunches > 0 &&
    !guard.sampled &&
    elapsed >= 800;
  return (
    irHomeGuard === guard &&
    now < guard.until &&
    guard.retries < 2 &&
    !irHomeTimer &&
    !launching &&
    isStockHome(lastForeground) &&
    lgHomeSince !== null &&
    now - lgHomeSince >= 600 &&
    (guard.homeSeen
      ? elapsed >= 600
      : guard.popup
        ? now >= guard.nextProbe
        : early || elapsed >= 6000)
  );
}
function checkIrRetry(guard) {
  // The stock card can be reported again while the popup read is in
  // flight. Repeated snapshots alone do not invalidate the read (#1084).
  var sequence = stockWindowSequence,
    repliedGeneration = guard.repliedGeneration;
  guard.checking = true;
  function decide(visible) {
    guard.checking = false;
    var now = monotonic();
    if (sequence !== stockWindowSequence || !irProbeDue(guard, now)) return;
    if (visible === 'other') return cancelIrHome();
    // Recheck absence on the next guard tick after the first reply.
    // Keep positive observations and other-app vetoes authoritative.
    if (
      repliedGeneration !== guard.repliedGeneration &&
      (visible === false || (!guard.popup && visible == null))
    )
      return;
    // A popup can be foreground over an unchanged LG card (#970).
    // Earlier probes only allow recovery after sustained, explicit loss.
    var early = !guard.homeSeen && now - guard.lastLaunch < 6000;
    guard.sampled = true;
    if (visible === true) {
      guard.nextProbe = now + 1000;
      if (!early) guard.homeObserved = true;
      guard.popup = true;
      guard.lostAt = null;
      return;
    }
    if (early && !guard.popup) return;
    if (guard.popup) {
      guard.nextProbe = now + 600;
      // An optional transport error does not prove that the popup went away.
      if (visible !== false) {
        guard.lostAt = null;
        return;
      }
      if (guard.lostAt === null) guard.lostAt = now;
      if (now - guard.lostAt < 600) return;
    }
    guard.popup = false;
    guard.retries++;
    log({ event: 'ir-home-retry', attempt: guard.retries });
    openHome(guard.worker);
  }
  if (screenWatch && screenWatch.homePopup)
    screenWatch.homePopup(decide, guard.generation);
  else decide(null);
}
function queueHomePress(worker, until) {
  if (
    homeLaunchPending &&
    lastForeground &&
    lastForeground !== 'com.webos.app.cpcover' &&
    lastForeground !== 'com.gathin.tvhome'
  )
    pendingHomePress = {
      worker: worker,
      generation: presentation.generation(),
      until: until
    };
}
function openHome(worker) {
  if (
    child !== worker ||
    !generationCurrent() ||
    !ready ||
    stopping ||
    worker.exited ||
    worker.watchdogKill ||
    worker.reason !== undefined ||
    !homeControl.enabled() ||
    visitingLG ||
    stopRequested
  )
    return;
  if (launching) {
    queueHomePress(worker, monotonic() + 2500);
    return;
  }
  dismissedUntil = suppressReturnUntil = 0;
  if (resumeGuardUntil) cancelResume();
  if (irHomeGuard) {
    irHomeGuard.lastLaunch = monotonic();
    irHomeGuard.homeSeen = false;
  }
  launching = true;
  launchHome('home', function (ok, known, delivered, keepRelay) {
    launching = false;
    if (!ok && known && delivered) {
      log({ event: 'home-refused-after-delivery' });
      return;
    }
    if (!ok) {
      log({ event: 'home-launch-failed' });
      if (
        !keepRelay &&
        (known || homeCloseState === 'unknown') &&
        child === worker
      ) {
        cancelIrHome();
        worker.stdin.end();
      }
    }
  });
}
function launchAfterResume(foreground) {
  var due = resumePendingUntil;
  resumeReconnect = null;
  resumePendingUntil = 0;
  if (!shouldResumeLaunch(foreground)) {
    log({ event: 'resume-already-foreground' });
  } else if (monotonic() <= due) {
    launching = true;
    earlyReturn = { seen: false, dwell: 1500 };
    log({ event: 'resume-launch' });
    launchHome('wake', function (ok) {
      launching = false;
      if (!ok) log({ event: 'resume-launch-failed' });
    });
  }
}
function canResumeLaunch() {
  return (
    !stopping &&
    !stopRequested &&
    !launching &&
    !visitingLG &&
    ready &&
    homeControl.enabled() &&
    monotonic() < resumePendingUntil
  );
}
function checkResumeForeground() {
  if (monotonic() >= resumePendingUntil) {
    cancelResume();
    log({ event: 'resume-foreground-unavailable' });
    return;
  }
  if (
    resumeProbe ||
    !screenWatch ||
    typeof screenWatch.foreground !== 'function'
  )
    return;
  var probe = { sequence: foregroundSequence };
  resumeProbe = probe;
  screenWatch.foreground(function (id) {
    if (resumeProbe !== probe) return;
    resumeProbe = null;
    if (!canResumeLaunch()) return;
    // Prefer a subscription update that arrived after this query was sent.
    if (foregroundSequence !== probe.sequence) id = lastForeground;
    if (resumeReconnect) {
      if (id && !isStockHome(id) && id !== 'com.webos.app.cpcover')
        return cancelResume();
      if (!resumeReconnect.active || !isStockHome(lastForeground)) return;
    }
    if (!id || id === 'com.webos.app.cpcover') {
      lgHomeSince = null;
      return;
    }
    if (homeControl.keepSource() && shouldResumeLaunch.source(id)) {
      cancelResume();
      log({ event: 'resume-preserved-source', id: id });
      return;
    }
    if (isStockHome(id)) {
      // LG Home can flash while firmware is still restoring the input.
      var now = monotonic();
      if (lgHomeSince === null) lgHomeSince = now;
      // Only delay the pair when an input can still be restored. Keep
      // the power, reconnect, foreground and popup checks in either case.
      if ((!twoPackage || homeControl.keepSource()) && now - lgHomeSince < 1500)
        return;
      // LG can be the card underneath the restored popup. A fresh scalar
      // read still works on older firmware without window information.
      if (screenWatch.homePopup) {
        probe.sequence = stockWindowSequence;
        probe.generation = presentation.generation();
        resumeProbe = probe;
        screenWatch.homePopup(function (visible) {
          if (resumeProbe !== probe) return;
          resumeProbe = null;
          if (
            !canResumeLaunch() ||
            probe.sequence !== stockWindowSequence ||
            probe.generation !== presentation.generation() ||
            (resumeReconnect && !resumeReconnect.active)
          )
            return;
          if (visible === 'other') return cancelResume();
          if (visible === true) lgHomeSince = null;
          launchAfterResume(visible === true ? 'com.gathin.tvhome' : id);
        }, probe.generation);
        return;
      }
    } else lgHomeSince = null;
    launchAfterResume(id);
  });
}
function resumeRetryDue(now) {
  var dwell = earlyReturn && earlyReturn.seen ? earlyReturn.dwell : 0;
  return (
    now < resumeGuardUntil &&
    !resumePendingUntil &&
    resumeRetries < 2 &&
    ready &&
    !stopping &&
    !stopRequested &&
    !launching &&
    !visitingLG &&
    homeControl.enabled() &&
    isStockHome(lastForeground) &&
    lgHomeSince !== null &&
    now - lgHomeSince >= (dwell || 1500) &&
    now - lastLaunchSettledAt >= (dwell || 5000)
  );
}
function checkResumeRetry() {
  var probe = {
    sequence: stockWindowSequence,
    generation: presentation.generation()
  };
  resumeProbe = probe;
  function current() {
    return (
      resumeProbe === probe &&
      probe.sequence === stockWindowSequence &&
      probe.generation === presentation.generation() &&
      resumeRetryDue(monotonic())
    );
  }
  function decide(visible) {
    if (resumeProbe !== probe) return;
    var valid = current();
    resumeProbe = null;
    if (!valid) return;
    if (visible === 'other') return cancelResume();
    // A visible popup or an unknown screen ends this LG dwell. A later
    // subscription update can still establish a fresh takeover.
    if (visible !== false) {
      lgHomeSince = null;
      return;
    }
    // One fast retry for an observed return or wake that LG Home took back.
    // Once used, give an unconfirmed retry the usual cold-start window.
    earlyReturn = null;
    resumeRetries++;
    launching = true;
    log({ event: 'resume-retry', attempt: resumeRetries });
    launchHome('return', function (ok) {
      launching = false;
      if (!ok) log({ event: 'resume-retry-failed' });
    });
  }
  function windows(visible) {
    if (visible !== null || !current() || !screenWatch.foreground)
      return decide(visible);
    // A scalar-only TV can still confirm LG Home. Yield this background
    // read to any foreground request from a physical Home press.
    screenWatch.foreground(function (id) {
      if (isStockHome(id)) return decide(false);
      if (!id || id === 'com.webos.app.cpcover') return decide(null);
      decide(id === 'com.gathin.tvhome' ? true : 'other');
    }, true);
  }
  // The subscription can lag an app switch or name the LG card beneath
  // a visible CYTV popup. Confirm it just before a bounded retry.
  if (screenWatch.homePopup) screenWatch.homePopup(windows, probe.generation);
  else windows(null);
}
var timer = setInterval(function () {
  if (stopping) return;
  if (waitingForInput ? liveStop(child && child.recovering) : readStop()) {
    if (child) child.stdin.write('Q');
    else if (!cleaning) finish(0);
  }
  if (stopping) return;
  refreshWatchCatalog();
  var hints;
  try {
    hints = storage.channelRequestHints(renewalChannel, seenRequests);
  } catch (ignore) {
    // A failed probe must not hide a valid request on another channel.
  }
  homeChannels.forEach(function (channel) {
    readHomeRequest(channel, hints);
  });
  try {
    var raw = fs.readFileSync(data + '/control.json', 'utf8');
    if (raw !== lastCommand) {
      lastCommand = raw;
      var command = JSON.parse(raw);
      diagnosticCommand(command, raw);
      if (command.cmd === 'startup-status')
        service.call(
          'luna://com.local.nativehome.service/status',
          {},
          function (r) {
            log({ event: 'startup-status', result: r.payload });
          }
        );
      if (command.cmd === 'stall-worker' && child) child.stdin.write('S');
      if (command.cmd === 'stall-controller') {
        cp.spawn(root + '/resume', [String(process.pid)], { stdio: 'ignore' });
        log({ event: 'simulate-controller-stall' });
        process.kill(process.pid, 'SIGSTOP');
      }
    }
  } catch (e) {}
  if (
    resumePendingUntil &&
    ready &&
    !launching &&
    !visitingLG &&
    homeControl.enabled()
  ) {
    // Active power can arrive before webOS restores the focused surface.
    checkResumeForeground();
  }
  // A successful Luna reply only acknowledges the request. LG Home can win
  // later, including while a launch is in flight, so check the current level.
  var now = monotonic();
  if (diagnosticUntil && now >= diagnosticNext) {
    diagnostic('sample');
    diagnosticNext = now + 1000;
  }
  if (irHomeGuard && now >= irHomeGuard.until) {
    if (irHomeGuard.acceptedLaunches && !irHomeGuard.homeObserved) {
      var surface = !lastForeground
        ? 'unknown'
        : isStockHome(lastForeground)
          ? 'lg-home'
          : lastForeground === 'com.webos.app.cpcover'
            ? 'transition'
            : 'other';
      var handoff = {
        acceptedLaunches: irHomeGuard.acceptedLaunches,
        presentationContextRequested: irHomeGuard.presentationContextRequested,
        surface: surface
      };
      log(Object.assign({ event: 'ir-home-unconfirmed' }, handoff));
      diagnostic('ir-home-unconfirmed', handoff);
    }
    cancelIrHome();
  }
  if (irHomeGuard && !irHomeGuard.checking && irProbeDue(irHomeGuard, now))
    checkIrRetry(irHomeGuard);
  else if (irHomeGuard && !irHomeGuard.checking)
    checkIrRibbon(irHomeGuard, now);
  if (resumeGuardUntil && now >= resumeGuardUntil) cancelResume();
  if (!resumeProbe && resumeRetryDue(now)) checkResumeRetry();
  if (
    child &&
    child.reason === undefined &&
    !child.watchdogKill &&
    !child.exited
  ) {
    var startupDeadline = child.startupDeadline,
      watchdogNow = monotonic();
    if (
      startupDeadline
        ? watchdogNow >= startupDeadline
        : policy.expired(lastAck, watchdogNow)
    ) {
      log({
        event: startupDeadline ? 'worker-startup-timeout' : 'worker-watchdog'
      });
      watchdogLatch();
      child.watchdogKill = true;
      cancelIrHome();
      child.kill('SIGKILL');
      return;
    }
    child.stdin.write('P');
  }
}, 400);
// webOS can run the boot activity while the TV is still suspended and reject the
// Home launch. That is not a Helper failure: wait for the screen, or retry
// briefly while the power state is unknown, before latching Helper off.
function scheduleStartup(delay) {
  clearTimeout(startupTimer);
  startupTimer = null;
  if (powerSettled === false) {
    log({ event: 'startup-wait-power' });
    return;
  }
  startupTimer = setTimeout(function () {
    var startup = startupWaiting;
    startupTimer = startupWaiting = null;
    startupAttempts++;
    log({ event: 'startup-launch-retry', attempt: startupAttempts });
    startup();
  }, delay);
}
function deferStartup(startup) {
  if (!automatic || startupAttempts >= 4) return false;
  startupWaiting = startup;
  scheduleStartup(3000);
  return true;
}
function startupPower(settled) {
  var previous = powerSettled;
  powerSettled = settled;
  if (!startupWaiting || stopping || previous === settled) return;
  // Keep the existing retry deadline unless sleep interrupts it or ends.
  if (settled === false || previous === false)
    scheduleStartup(settled === true ? 1500 : 3000);
}
setTimeout(
  function startup() {
    if (stopping || readStop()) {
      if (!stopping) finish(0);
      return;
    }
    // The panel already runs inside Home. Explicit Start should report relay
    // readiness even if SAM would refuse to relaunch the foreground CARD.
    if (
      (!automatic &&
        setupGeneration === undefined &&
        launchParams.nativeHomePanel === true) ||
      !homeControl.enabled()
    ) {
      start();
      return;
    }
    launchHome('startup', function (ok, known) {
      if (stopping) return;
      if (ok) start();
      // A timed-out SAM request may still open Home after emergency release.
      else if (!known || !deferStartup(startup)) {
        block();
        afterBootOff(function () {
          process.exit(3);
        });
      }
    });
  },
  automatic ? 0 : 1000
);

process.on('exit', function (code) {
  log({ event: 'controller-exit', code: code });
});

service.call('luna://com.local.nativehome.service/status', {}, function (m) {
  log({ event: 'startup-status', result: m.payload });
  if (!m.payload || !m.payload.returnValue || stopping || stopRequested) return;
  var state = m.payload.state,
    // These firmware builds cold-start the service for each activity tick.
    // Keep the faster startup interval on runtimes without that evidence.
    legacyNode = process.versions && process.versions.node === '8.12.0';
  if (state && state.enabled === true && state.schema === 3) {
    if (legacyNode && state.intervalSeconds !== 30) scheduleBootWatch(30);
    return;
  }
  service.call('luna://com.local.nativehome.service/enable', {}, function (a) {
    if (!a.payload || !a.payload.returnValue) {
      log({ event: 'startup-arm-error', result: a.payload });
      return;
    }
    if (!stopping && !stopRequested) scheduleBootWatch(legacyNode ? 30 : 10);
  });
});
function scheduleBootWatch(seconds) {
  service.call(
    'luna://com.palm.activitymanager/create',
    {
      activity: {
        name: 'com.local.nativehome.boot',
        description: 'Bounded Native Home once per boot',
        type: { foreground: true, persist: true },
        schedule: { interval: seconds + 's', precise: true },
        callback: {
          method: 'luna://com.local.nativehome.service/tick',
          params: seconds === 30 ? { intervalSeconds: 30 } : {}
        }
      },
      start: true,
      replace: true,
      subscribe: false
    },
    function (r) {
      log({ event: 'startup-create', result: r.payload });
    }
  );
}

var powerPolicy = require('./power-policy')();
var watchedApps = [],
  needsWatchCatalog = false,
  retryWatchCatalog = false,
  watchCatalogPending = null,
  nextWatchCatalog = 0;
try {
  watchedApps = JSON.parse(
    require('./state-permissions').readConfiguration(data, 'apps')
  );
  if (!Array.isArray(watchedApps)) throw Error('Invalid apps configuration');
} catch (e) {
  watchedApps = [];
  needsWatchCatalog = retryWatchCatalog = true;
}
// The built-in Media Player can reach LG Home before the first catalog
// reply on a fresh pair. Trust only its exact system ID, in memory. Keep
// normal Back, dismissal and standby protections for this origin.
if (watchedApps.indexOf('com.webos.app.mediadiscovery') === -1)
  watchedApps.push('com.webos.app.mediadiscovery');
var screenPolicy = createScreenPolicy(watchedApps, function (id) {
  return canWatchApp(id) && !shouldResumeLaunch.source(id);
});
function canWatchApp(id) {
  return (
    typeof id === 'string' &&
    /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,255}$/.test(id) &&
    !isStockHome(id) &&
    id !== 'com.webos.app.cpcover' &&
    id !== 'com.gathin.tvhome' &&
    id !== 'com.local.nativehome' &&
    id !== 'com.cleanyourtv.root.preview'
  );
}
function refreshWatchCatalog() {
  if (
    !needsWatchCatalog ||
    watchCatalogPending ||
    stopping ||
    stopRequested ||
    monotonic() < nextWatchCatalog
  )
    return;
  // A valid saved list remains usable if its single startup refresh fails.
  // Only missing/invalid configuration needs the existing boot retry.
  needsWatchCatalog = retryWatchCatalog;
  nextWatchCatalog = monotonic() + 10000;
  // Routing needs IDs only. Keep installer hints for inputs and for firmware
  // which can return a partial app catalog.
  var catalog =
    catalogPending ||
    Promise.resolve().then(function () {
      return enrollment.inventory({ timeout: 3000 });
    });
  watchCatalogPending = catalog.then(
    function (reply) {
      watchCatalogPending = null;
      var apps = Array.isArray(reply) ? reply : reply && reply.apps;
      if (!Array.isArray(apps) || stopping || stopRequested) return;
      var ids =
        reply && Array.isArray(reply.installedIds)
          ? reply.installedIds
          : apps.map(function (app) {
              return app && app.id;
            });
      ids.forEach(function (id) {
        if (canWatchApp(id) && watchedApps.indexOf(id) === -1)
          watchedApps.push(id);
      });
      needsWatchCatalog = false;
    },
    function () {
      watchCatalogPending = null;
      log({ event: 'app-watch-catalog-unavailable' });
    }
  );
}
function watchedTap() {
  var tap = screenPolicy.recentTap(monotonic());
  return tap && watchedApps.indexOf(tap.app) !== -1 ? tap : null;
}
function waitForCatalogExit(source, tap) {
  if (!watchCatalogPending || !canWatchApp(source)) return;
  var generation = presentation.generation(),
    id = lastForeground,
    until = monotonic() + 2500;
  watchCatalogPending.then(function () {
    if (
      monotonic() <= until &&
      lastForeground === id &&
      generation === presentation.generation() &&
      watchedApps.indexOf(source) !== -1 &&
      (!tap || tap === watchedTap())
    )
      returnAfterExit(tap);
  });
}
function probeBackExit(worker) {
  var tap = screenPolicy.recentTap(monotonic());
  if (tap && isStockHome(lastForeground)) {
    if (watchedApps.indexOf(tap.app) !== -1) returnAfterExit(tap);
    else waitForCatalogExit(tap.app, tap);
    return;
  }
  if (!watchedTap()) return screenWatch.probeHomeLayout();
  var sequence = foregroundSequence,
    generation = presentation.generation();
  function current() {
    return (
      tap === watchedTap() &&
      tap.app === lastForeground &&
      sequence === foregroundSequence &&
      generation === presentation.generation() &&
      worker === child &&
      worker.reason === undefined &&
      !worker.exited &&
      !worker.watchdogKill &&
      !stopping &&
      !stopRequested &&
      !visitingLG &&
      ready &&
      homeControl.enabled()
    );
  }
  // Give the normal subscription first chance. A burst of Back taps needs
  // only one read, after the last release, and never an idle poll.
  setTimeout(function () {
    if (current()) screenWatch.probeHomeLayout(current);
  }, 250);
}
function returnAfterExit(tap) {
  if (
    irHomeGuard ||
    resumeWaitingForActive ||
    resumePendingUntil ||
    !homeControl.enabled() ||
    visitingLG ||
    monotonic() <= suppressReturnUntil ||
    // A tile handoff also dismisses the popup. Only a fresh short Back
    // from a subsequently observed app may bypass that dismissal guard.
    (!tap && monotonic() <= dismissedUntil) ||
    !ready ||
    stopping ||
    stopRequested ||
    launching
  )
    return;
  resumeProbe = null;
  resumeGuardUntil = monotonic() + 30000;
  resumeRetries = 0;
  earlyReturn = { seen: false, dwell: 600 };
  launching = true;
  log({ event: 'return-after-exit' });
  launchHome('return', function (ok) {
    launching = false;
    if (!ok) log({ event: 'return-after-exit-failed' });
  });
}
var screenWatch = require('./screen-watch')(
  data,
  screenLog,
  function (id, popup) {
    // Repeated snapshots of one stock card are not a window transition.
    // Keep the raw sequence for scalar queries that need the newest reply.
    var changed = id !== lastForeground;
    if (changed || popup) pendingHomePress = null;
    if (changed || popup || !isStockHome(id)) stockWindowSequence++;
    foregroundSequence++;
    if (
      diagnosticUntil &&
      diagnosticExpires &&
      diagnosticAsleep &&
      id &&
      id !== 'com.webos.app.cpcover'
    ) {
      diagnosticAsleep = false;
      diagnosticUntil =
        monotonic() +
        Math.max(0, Math.min(60000, diagnosticExpires - Date.now()));
    }
    if (
      id !== lastForeground &&
      canWatchApp(id) &&
      !shouldResumeLaunch.source(id) &&
      watchedApps.indexOf(id) === -1
    ) {
      needsWatchCatalog = true;
      refreshWatchCatalog();
    }
    if (screensaverOwner) screensaverOwner.foreground(id);
    if (isStockHome(id)) {
      stockHome = id;
      if (lgHomeSince === null) lgHomeSince = monotonic();
    } else {
      lgHomeSince = null;
      if (
        id &&
        id !== 'com.webos.app.cpcover' &&
        id !== 'com.gathin.tvhome' &&
        !(
          resumePendingUntil &&
          !resumeReconnect &&
          (homeControl.keepSource() || shouldResumeLaunch.source(id))
        )
      )
        cancelResume();
    }
    if (!inTransitionGap(id)) liveGapUntil = 0;
    else if (lastForeground === 'com.webos.app.livetv')
      liveGapUntil = monotonic() + 2500;
    // A tuner can leave long after the renderer consumed openingHome.
    // Save only its current fullscreen grant before retiring decoder facts.
    var tunerWindow =
      isStockHome(id) &&
      lastForeground === 'com.webos.app.livetv' &&
      pendingHandoff &&
      pendingHandoff.fullscreenDelivered &&
      pendingHandoff.generation === presentation.generation() &&
      pendingHandoff;
    if (tunerWindow && launching) tunerWindow.tunerExit = stockWindowSequence;
    checkOpeningDeadline();
    var openingKept = keepOpeningHome(id);
    if (
      !openingKept &&
      !(
        popup &&
        (popup.generation === presentation.generation() ||
          (popup.generation === undefined &&
            openingHome &&
            openingHome.source === popup.appId))
      ) &&
      lastForeground !== null &&
      id !== 'com.gathin.tvhome' &&
      id !== lastForeground &&
      // The boot cover can clear while the automatic foreground read is
      // in flight. Its reply must still independently permit startup (#1084).
      !(
        inTransitionGap(lastForeground) &&
        (id === '' || isStockHome(id)) &&
        startupQueryGeneration === presentation.generation()
      )
    )
      invalidatePresentation(false, true);
    // An embedded LG Home can keep Live TV as the fullscreen app. Its first
    // subscription reply or return from a transition cover is not an app exit.
    var pendingLiveTV =
      irHomeTimer &&
      id === 'com.webos.app.livetv' &&
      (!lastForeground || lastForeground === 'com.webos.app.cpcover') &&
      (!irHomeGuard.source || irHomeGuard.source === id);
    if (
      irHomeGuard &&
      !pendingLiveTV &&
      id &&
      id !== lastForeground &&
      id !== 'com.gathin.tvhome' &&
      !isStockHome(id) &&
      id !== 'com.webos.app.cpcover'
    )
      cancelIrHome();
    lastForeground = id;
    lastForegroundAt = monotonic();
    if (id === 'com.gathin.tvhome') {
      openingHome = null;
      if (irHomeGuard) {
        irHomeGuard.homeSeen = true;
        irHomeGuard.homeObserved = true;
        // A subsequent primary CYTV -> LG transition has its own evidence.
        irHomeGuard.popup = false;
      }
      if (earlyReturn) earlyReturn.seen = true;
    }
    if (irHomeTimer && isStockHome(id) && !launching) {
      clearTimeout(irHomeTimer);
      irHomeTimer = null;
      log({ event: 'ir-home-on-lg' });
      openHome(irHomeGuard.worker);
    }
    if (changed || diagnosticUntil) log({ event: 'foreground', id: id });
    var tap = watchedTap();
    // Account for the transition in Back/exit tracking, but don't replace
    // the same live HOME with a second return launch (including late catalog).
    var liveOpening = openingKept && openingHome && openingHome.stock === id;
    var exited = screenPolicy.next(
      id,
      monotonic(),
      liveOpening ? null : waitForCatalogExit
    );
    if (diagnosticUntil)
      diagnostic('foreground', {
        launchSequence: launchSequence,
        openingKept: openingKept,
        watchedExit: exited
      });
    if (exited && !liveOpening) {
      if (tunerWindow && screenWatch.homePopup && !launching && !resumeProbe) {
        // LG Home may simply be the card behind the active popup. Back,
        // standby, a different window or a new press cancels this one read.
        var probe = (resumeProbe = { sequence: stockWindowSequence });
        screenWatch.homePopup(function (visible) {
          if (resumeProbe !== probe) return;
          resumeProbe = null;
          if (
            visible === false &&
            pendingHandoff === tunerWindow &&
            probe.sequence === stockWindowSequence &&
            !readStop()
          )
            returnAfterExit(tap);
        }, tunerWindow.generation);
      } else returnAfterExit(tap);
    }
    if (startupRetryOnHome && isStockHome(id)) startupRetryOnHome(true);
  },
  function () {
    startupPower(null);
    screensaverPowerActive = false;
    stopScreensaver();
    invalidatePresentation(false);
    foregroundSequence++;
    stockWindowSequence++;
    lastForeground = null;
    lastForegroundAt = null;
    monitor = 'reset';
    monitorReason = null;
    // The monitor's first reconnect already takes the entire 10 s wake
    // window. Reuse the existing outer deadline only for a proven wake.
    if (resumePendingUntil && monotonic() < resumePendingUntil) {
      resumeProbe = null;
      resumeReconnect = { active: false };
      resumePendingUntil = resumeGuardUntil;
    }
    cancelIrHome();
    earlyReturn = null;
    lgHomeSince = null;
    screenPolicy.reset();
    refreshWatchCatalog();
    if (diagnosticUntil && diagnosticExpires) {
      diagnosticAsleep = true;
      diagnosticUntil =
        monotonic() + Math.max(0, diagnosticExpires - Date.now());
    }
    diagnostic('monitor-reset');
  },
  function (p) {
    log({
      event: 'power',
      state: p.state,
      processing: p.processing,
      onOff: p.onOff
    });
    var power = powerPolicy.observe(p);
    startupPower(
      power.knownState || power.cancelPresentation ? power.settledActive : null
    );
    if (diagnosticUntil && diagnosticExpires) {
      var remaining = diagnosticExpires - Date.now();
      if (power.cancelPresentation) {
        diagnosticAsleep = true;
        diagnosticUntil = monotonic() + Math.max(0, remaining);
      } else if (diagnosticAsleep && power.settledActive) {
        diagnosticAsleep = false;
        diagnosticUntil = monotonic() + Math.max(0, Math.min(60000, remaining));
      }
      diagnostic('power', { powerState: p.state });
    }

    var wasActive = screensaverPowerActive;
    screensaverPowerActive = p.state === 'Active';
    if (!screensaverPowerActive) {
      cancelIrHome();
      stopScreensaver();
    } else if (!wasActive && screensaverOwner)
      screensaverOwner.foreground(lastForeground);
    power.diagnostics.forEach(function (event) {
      log({ event: 'contract-event', contract: event });
    });
    if (power.cancelPresentation) {
      resumeWaitingForActive = true;
      invalidatePresentation(false);
      cancelResume();
    } else if (power.settledActive) resumeWaitingForActive = false;
    if (resumeReconnect) resumeReconnect.active = power.settledActive;
    if (power.resumed && homeControl.enabled() && !visitingLG && !stopping) {
      var now = monotonic();
      resumeProbe = null;
      resumePendingUntil = now + 10000;
      resumeGuardUntil = now + 30000;
      resumeRetries = 0;
      lgHomeSince = isStockHome(lastForeground) ? now : null;
      // Start the same guarded foreground check on settled wake instead of
      // waiting for the next controller tick. Keep the tick for unavailable data.
      if (twoPackage && !homeControl.keepSource() && canResumeLaunch())
        checkResumeForeground();
    }
  },
  enrollment.savedKey,
  service
);
if (diagnosticUntil) syncDiagnosticWindows();
