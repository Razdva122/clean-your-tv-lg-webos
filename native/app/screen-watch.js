'use strict';
var fs = require('fs'),
  os = require('os'),
  WebSocket = require('./websocket'),
  foregroundUri = 'ssap://com.webos.applicationManager/getForegroundAppInfo',
  backPrefix = 'home-layout-after-back-',
  pausePrefix = 'cytv-home-pause-',
  surfacePrefix = 'cytv-ir-surface-',
  cardPrefix = 'cytv-overlay-card-',
  diagnosticPrefix = 'cytv-foreground-windows-';
var ribbonOverlay = 'click.cytv.overlay';
var fullHome = 'com.webos.app.fullhome',
  stockHome = 'com.webos.app.home';
// Only the reported CARD/HOME layout establishes an app or Home transition.
// An overlay, multiple cards, or an unknown HOME cannot establish an origin.
function windowForeground(windows) {
  if (!Array.isArray(windows) || !windows.length || windows.length > 2)
    return null;
  var card = null,
    home = null;
  for (var i = 0; i < windows.length; i++) {
    var item = windows[i];
    if (
      !item ||
      typeof item.appId !== 'string' ||
      !item.appId ||
      item.hidden === true ||
      item.visible === false ||
      item.obscured === true
    )
      return null;
    if (item.windowType === '_WEBOS_WINDOW_TYPE_CARD' && !card) card = item;
    else if (
      item.windowType === '_WEBOS_WINDOW_TYPE_HOME' &&
      !home &&
      (item.appId === stockHome || item.appId === fullHome)
    )
      home = item;
    else return null;
  }
  if (card && home && card.displayId !== home.displayId) return null;
  return (card || home).appId;
}
// A CYTV overlay over a single CARD is not a routing origin. Only the
// overlay's own subscription may use the card change to dismiss itself.
function overlayCard(payload) {
  var list = payload.foregroundAppInfo;
  if (!Array.isArray(list) || list.length < 2 || list.length > 3) return;
  for (var i = 0; i < list.length; i++) {
    var overlay = list[i];
    if (!overlay || overlay.windowType !== '_WEBOS_WINDOW_TYPE_OVERLAY')
      continue;
    if (
      overlay.appId !== ribbonOverlay ||
      overlay.hidden === true ||
      overlay.obscured === true ||
      overlay.visible === false
    )
      return;
    var underlay = list.slice();
    underlay.splice(i, 1);
    var id = windowForeground(underlay);
    if (
      !id ||
      !underlay.some(function (item) {
        return (
          item.windowType === '_WEBOS_WINDOW_TYPE_CARD' &&
          item.pip !== true &&
          item.multiview !== true &&
          (item.viewType === undefined || item.viewType === 'normal')
        );
      }) ||
      overlay.displayId !== underlay[0].displayId ||
      (payload.appId && payload.appId !== overlay.appId && payload.appId !== id)
    )
      return;
    var hint = overlay.params && overlay.params.cytvHome;
    if (
      hint !== undefined &&
      (!hint || !Number.isSafeInteger(hint.generation) || hint.generation < 0)
    )
      return;
    return {
      appId: id,
      displayId: overlay.displayId,
      generation: hint ? hint.generation : undefined
    };
  }
}
// Only the overlay's private observer may use an LG panel overlay. The shared
// foreground stream must never turn it into an app switch or Back origin.
function handoffWindow(payload) {
  var list = payload.foregroundAppInfo;
  // A resident LG HOME may accompany the single CARD and CYTV overlay.
  if (!Array.isArray(list) || list.length < 3 || list.length > 4)
    return overlayCard(payload);
  for (var i = 0; i < list.length; i++) {
    var item = list[i];
    if (
      !item ||
      item.appId === ribbonOverlay ||
      item.windowType !== '_WEBOS_WINDOW_TYPE_OVERLAY'
    )
      continue;
    if (
      (item.appId !== 'com.palm.app.settings' &&
        item.appId !== 'com.webos.app.quicksettings' &&
        item.appId !== 'com.webos.app.quickinputpicker' &&
        item.appId !== 'com.webos.app.homeconnect-overlay') ||
      item.hidden === true ||
      item.visible === false ||
      item.obscured === true
    )
      return;
    var pair = list.slice();
    pair.splice(i, 1);
    var card = overlayCard({
      appId: payload.appId === item.appId ? undefined : payload.appId,
      foregroundAppInfo: pair
    });
    if (!card || card.displayId !== item.displayId) return;
    card.panelOverlay = item.appId;
    return card;
  }
  // G6 can keep both LG Home and the tuner as cards. Neither is a
  // reliable foreground origin. Only the private observer may confirm
  // this exact stack as a baseline for incoming AirPlay.
  if (list.length === 3) {
    var lg, tuner, overlay;
    for (var j = 0; j < list.length; j++) {
      var win = list[j];
      if (!win) return;
      if (win.appId === stockHome) lg = win;
      if (win.appId === 'com.webos.app.livetv') tuner = win;
      if (win.appId === ribbonOverlay) overlay = win;
    }
    if (
      lg &&
      tuner &&
      overlay &&
      (!payload.appId ||
        payload.appId === lg.appId ||
        payload.appId === tuner.appId ||
        payload.appId === overlay.appId)
    ) {
      var pair = overlayCard({ foregroundAppInfo: [lg, overlay] });
      if (pair && overlayCard({ foregroundAppInfo: [tuner, overlay] }))
        return {
          tunerPair: true,
          displayId: pair.displayId,
          generation: pair.generation
        };
    }
  }
  return overlayCard(payload);
}
// Return only a routing fact. Do not retain the list or log other apps.
function currentHomeSurface(payload, generation, ribbonSource) {
  if (
    !payload ||
    (payload.returnValue !== undefined && payload.returnValue !== true)
  )
    return null;
  // webOS 5 can leave the player as the scalar foreground while showing
  // LG's HOME ribbon. Only an IR check for that same player may use it.
  if (ribbonSource) {
    var layout = payload.foregroundAppInfo;
    return (payload.appId === undefined ||
      payload.appId === ribbonSource ||
      payload.appId === stockHome) &&
      windowForeground(layout) === ribbonSource &&
      layout.length === 2 &&
      layout.every(function (item) {
        return (
          (item.displayId === undefined || item.displayId === 0) &&
          (item.viewType === undefined || item.viewType === 'normal') &&
          !item.pip &&
          !item.multiview &&
          (item.windowType === '_WEBOS_WINDOW_TYPE_CARD'
            ? item.appId === ribbonSource
            : item.appId === stockHome)
        );
      })
      ? 'ribbon'
      : null;
  }
  if (
    typeof payload.appId === 'string' &&
    payload.appId &&
    payload.appId !== stockHome &&
    payload.appId !== fullHome
  )
    return payload.appId === 'com.gathin.tvhome' ||
      payload.appId === ribbonOverlay
      ? true
      : 'other';
  var windows = payload.foregroundAppInfo,
    card,
    overlay;
  if (!Array.isArray(windows) || !windows.length || windows.length > 16)
    return null;
  // A resident LG HOME window can sit behind a newly opened CARD even
  // while the scalar app ID still names LG. Never retry over that app.
  var front = windowForeground(windows);
  if (front && front !== stockHome && front !== fullHome)
    return front === 'com.gathin.tvhome' ? true : 'other';
  for (var i = 0; i < windows.length; i++) {
    var item = windows[i];
    if (
      !item ||
      typeof item.appId !== 'string' ||
      typeof item.windowType !== 'string'
    )
      return null;
    if (
      item.hidden === true ||
      item.visible === false ||
      item.obscured === true
    )
      continue;
    if (
      (payload.appId !== fullHome &&
        item.appId === stockHome &&
        item.windowType === '_WEBOS_WINDOW_TYPE_CARD') ||
      (payload.appId !== stockHome &&
        item.appId === fullHome &&
        item.windowType === '_WEBOS_WINDOW_TYPE_HOME')
    ) {
      if (card) return null;
      card = item;
    }
    if (
      item.appId === ribbonOverlay &&
      item.windowType === '_WEBOS_WINDOW_TYPE_OVERLAY'
    ) {
      var hint = item.params && item.params.cytvHome;
      if (overlay || (hint && hint.generation !== generation)) return null;
      overlay = item;
    }
  }
  if (!card)
    return overlay && windows.length === 1 && !payload.appId ? true : null;
  return !!overlay && overlay.displayId === card.displayId;
}
// Local self-connection: the TV rejects loopback, but accepts its own LAN address.
// Never accepts a remote endpoint or launches anything itself.
module.exports = function (
  data,
  log,
  onForeground,
  onReset,
  onPower,
  readMissingKey,
  bus
) {
  var closed = false,
    socket = null,
    retry = null,
    index = 0,
    cleanup = null,
    backoff = 10000,
    registered = false,
    pending = null,
    pauseReplies = [],
    surfaceRequest = null,
    cardId = null,
    cardRead = null,
    cardObserver = null,
    cardDiagnostic = null,
    overlaySeen = false,
    displacedId = null,
    diagnosticId = null,
    diagnosticRead = null,
    onDiagnosticWindows = null,
    requestSequence = 0,
    retryHomeLayout = null,
    windowStreamRejected = false;
  function settle(value) {
    var request = pending;
    if (!request) return;
    pending = null;
    clearTimeout(request.timer);
    request.done(value);
  }
  function foreground(done, background) {
    if (typeof done !== 'function') return;
    if (pending && pending.background && !background) {
      displacedId = pending.id;
      settle(null);
    }
    if (
      closed ||
      !registered ||
      !socket ||
      pending ||
      requestSequence >= 9007199254740991
    ) {
      done(null);
      return;
    }
    var s = socket,
      request = {
        socket: s,
        background: background === true,
        id: 'cytv-foreground-' + ++requestSequence,
        done: done,
        timer: null
      };
    pending = request;
    request.timer = setTimeout(function () {
      if (pending === request) settle(null);
    }, 800);
    try {
      s.send(
        JSON.stringify({
          type: 'request',
          id: request.id,
          uri: foregroundUri,
          payload: {}
        })
      );
    } catch (ignore) {
      if (pending === request) settle(null);
    }
  }
  // The BX maps this to a discrete Pause key. Never toggle, retry,
  // change TV volume or wait for a player before allowing Home to show.
  function pausePlayback(onReply) {
    if (closed || !registered || !socket || requestSequence >= 9007199254740991)
      return false;
    var id = pausePrefix + ++requestSequence;

    try {
      socket.send(
        JSON.stringify({
          type: 'request',
          id: id,
          uri: 'ssap://media.controls/pause',
          payload: {}
        })
      );
      if (onReply) {
        // A silent gateway must not retain callbacks indefinitely.
        if (pauseReplies.length === 16) pauseReplies.shift();
        pauseReplies.push({ id: id, done: onReply });
      }
      return true;
    } catch (ignore) {
      return false;
    }
  }
  // Optional, one-shot SSAP read. Never compete for the foreground slot
  // used by the renderer.
  function settleSurface(value) {
    var request = surfaceRequest;
    if (!request) return;
    surfaceRequest = null;
    clearTimeout(request.timer);
    request.done(value);
  }
  function homeSurface(done, generation, ribbonSource) {
    if (
      !registered ||
      !socket ||
      closed ||
      surfaceRequest ||
      requestSequence >= 9007199254740991
    )
      return done(null);
    var request = {
      id: surfacePrefix + ++requestSequence,
      ribbonSource: ribbonSource,
      done: done,
      generation: generation
    };
    surfaceRequest = request;
    request.timer = setTimeout(function () {
      if (surfaceRequest === request) settleSurface(null);
    }, 400);
    try {
      socket.send(
        JSON.stringify({
          type: 'request',
          id: request.id,
          uri: foregroundUri,
          payload: { extraInfo: true }
        })
      );
    } catch (ignore) {
      if (surfaceRequest === request) settleSurface(null);
    }
  }
  // The recorder must never occupy a routing, IR retry or renderer slot.
  function finishDiagnosticRead(windows) {
    var read = diagnosticRead;
    if (!read) return;
    diagnosticRead = null;
    clearTimeout(read.timer);
    read.done(windows);
  }
  function readDiagnosticWindows(done) {
    if (
      !onDiagnosticWindows ||
      !registered ||
      !socket ||
      closed ||
      diagnosticRead
    )
      return done(null);
    var read = { id: diagnosticPrefix + ++requestSequence, done: done };
    diagnosticRead = read;
    read.timer = setTimeout(function () {
      if (diagnosticRead === read) finishDiagnosticRead(null);
    }, 400);
    try {
      socket.send(
        JSON.stringify({
          type: 'request',
          id: read.id,
          uri: foregroundUri,
          payload: { extraInfo: true }
        })
      );
    } catch (ignore) {
      if (diagnosticRead === read) finishDiagnosticRead(null);
    }
  }
  function subscribeWindows(prefix) {
    if (!registered || !socket || closed) return null;
    var id = prefix + ++requestSequence;
    try {
      socket.send(
        JSON.stringify({
          type: 'subscribe',
          id: id,
          uri: foregroundUri,
          payload: { extraInfo: true }
        })
      );
    } catch (ignore) {
      return null;
    }
    return id;
  }
  function unsubscribeWindows(previousId) {
    if (registered && previousId) {
      try {
        socket.send(JSON.stringify({ type: 'unsubscribe', id: previousId }));
      } catch (ignore) {}
    }
  }
  function cardState(state) {
    if (cardDiagnostic) cardDiagnostic(state);
  }
  function cancelCardRead() {
    if (cardRead) clearTimeout(cardRead.timer);
    cardRead = null;
  }
  // A subscription is a change hint. A separate request on the same
  // connection must confirm the same visible pair before we use it.
  function confirmCard(hint) {
    var read = {
      id: cardPrefix + ++requestSequence,
      hint: hint,
      started: Date.now()
    };
    cardRead = read;
    read.timer = setTimeout(function () {
      if (cardRead === read) {
        cancelCardRead();
        cardState('read-timeout');
      }
    }, 400);
    try {
      socket.send(
        JSON.stringify({
          type: 'request',
          id: read.id,
          uri: foregroundUri,
          payload: { extraInfo: true }
        })
      );
    } catch (ignore) {
      cancelCardRead();
      cardState('read-failed');
    }
  }
  function setOverlayObserver(callback, report) {
    cancelCardRead();
    unsubscribeWindows(cardId);
    overlaySeen = false;
    cardId = callback ? subscribeWindows(cardPrefix) : null;
    cardObserver = cardId ? callback : null;
    cardDiagnostic = cardId ? report : null;
    if (report) report(cardId ? 'subscribing' : 'unavailable');
  }
  function setForegroundDiagnostics(callback) {
    finishDiagnosticRead(null);
    unsubscribeWindows(diagnosticId);
    onDiagnosticWindows = callback;
    diagnosticId = callback ? subscribeWindows(diagnosticPrefix) : null;
  }
  function later() {
    if (!closed) {
      retry = setTimeout(connect, backoff);
      backoff = Math.min(backoff * 2, 60000);
    }
  }
  function connect() {
    if (closed) return;
    registered = false;
    socket = null;
    diagnosticId = null;
    settle(null);
    onReset();
    if (!require('./state-permissions')(data, log)) {
      log({ event: 'screen-watch-unavailable', reason: 'state-permissions' });
      later();
      return;
    }
    var key;
    try {
      var storage = require('./state-permissions');
      var config = JSON.parse(storage.readConfiguration(data, 'key'));
      if (bus && storage.isLocal(config)) {
        observe(require('./local-data').monitor(bus));
        return;
      }
      key = config.key;
      if (typeof key !== 'string' || !key) throw Error('missing-key');
    } catch (e) {
      if (readMissingKey && e.code === 'ENOENT') {
        readMissingKey().then(function (saved) {
          if (!closed && saved) connectKey(saved);
        }, later);
      } else
        log({
          event: 'screen-watch-unavailable',
          reason: 'missing-pairing-key'
        });
      return;
    }
    connectKey(key);
  }
  function connectKey(key) {
    var addresses = [];
    var interfaces = os.networkInterfaces();
    Object.keys(interfaces).forEach(function (name) {
      interfaces[name].forEach(function (a) {
        if (
          !a.internal &&
          (a.family === 'IPv4' || a.family === 4) &&
          a.address.indexOf('169.254.') !== 0
        )
          addresses.push(a.address);
      });
    });
    if (!addresses.length) {
      later();
      return;
    }
    var host = addresses[index++ % addresses.length],
      s;
    try {
      s = new WebSocket('wss://' + host + ':3001', {
        rejectUnauthorized: false,
        handshakeTimeout: 5000,
        maxPayload: 65536,
        perMessageDeflate: false
      });
    } catch (e) {
      later();
      return;
    }
    observe(s, key);
  }
  function observe(s, key) {
    socket = s;
    var deadline = setTimeout(function () {
        s.terminate();
      }, 10000),
      pulse = null,
      alive = true,
      probeId = null,
      probeTimer = null,
      scalarForeground = null,
      backProbeCanRoute = false,
      backProbeCurrent = null,
      backProbed = false,
      windowStream = false,
      usingWindows = false;
    function clearHomeLayoutProbe() {
      clearTimeout(probeTimer);
      probeId = null;
      backProbeCurrent = null;
    }
    function requestHomeLayout(id, current) {
      clearHomeLayoutProbe();
      probeId = id;
      backProbeCurrent = current;
      probeTimer = setTimeout(function () {
        if (probeId === id) clearHomeLayoutProbe();
      }, 1000);
      try {
        s.send(
          JSON.stringify({
            type: 'request',
            id: id,
            uri: foregroundUri,
            payload: { extraInfo: true }
          })
        );
      } catch (ignore) {
        clearHomeLayoutProbe();
      }
    }
    retryHomeLayout = function (current) {
      if (
        closed ||
        socket !== s ||
        !registered ||
        windowStreamRejected ||
        windowStream ||
        (backProbed && !current)
      )
        return;
      // Discovery still runs once. Only a new watched-app gesture can
      // request another observation on this connection.
      backProbed = true;
      backProbeCanRoute =
        !!scalarForeground &&
        scalarForeground !== ribbonOverlay &&
        scalarForeground !== stockHome &&
        scalarForeground !== fullHome &&
        scalarForeground !== 'com.gathin.tvhome' &&
        scalarForeground !== 'com.webos.app.cpcover';
      requestHomeLayout(backPrefix + ++requestSequence, current);
    };
    cleanup = function () {
      clearTimeout(deadline);
      clearInterval(pulse);
      clearHomeLayoutProbe();
    };
    s.on('open', function () {
      if (closed || socket !== s) return;
      // Same full manifest as app-inventory.js: webOS 3.x stores the LAST registered
      // permission set per key, so a smaller request revokes the others.
      s.send(
        JSON.stringify({
          type: 'register',
          id: 'register',
          payload: {
            forcePairing: false,
            pairingType: 'PROMPT',
            'client-key': key,
            manifest: {
              manifestVersion: 1,
              appVersion: '1.1',
              permissions: [
                'READ_APP_STATUS',
                'READ_RUNNING_APPS',
                'READ_POWER_STATE',
                'CONTROL_POWER',
                'READ_INSTALLED_APPS',
                'READ_INPUT_DEVICE_LIST',
                'CONTROL_INPUT_MEDIA_PLAYBACK'
              ]
            }
          }
        })
      );
    });
    s.on('pong', function () {
      if (!closed && socket === s) alive = true;
    });
    s.on('message', function (raw) {
      if (closed || socket !== s) return;
      var m;
      try {
        m = JSON.parse(String(raw));
      } catch (e) {
        settle(null);
        return;
      }
      if (!m || typeof m !== 'object' || Array.isArray(m)) {
        settle(null);
        return;
      }
      if (
        typeof m.id === 'string' &&
        m.id.indexOf(pausePrefix) === 0 &&
        !(m.payload && m.payload.pairingType)
      ) {
        // A denied media command is not a foreground subscription failure.
        var refused =
          m.type === 'error' || (m.payload && m.payload.returnValue === false);
        if (refused) log({ event: 'home-pause-refused' });
        for (var i = 0; i < pauseReplies.length; i++) {
          if (pauseReplies[i].id !== m.id) continue;
          var reply = pauseReplies.splice(i, 1)[0];
          reply.done(
            refused
              ? 'refused'
              : m.type === 'response' &&
                  m.payload &&
                  m.payload.returnValue === true
                ? 'acknowledged'
                : 'unknown-reply'
          );
          break;
        }
        return;
      }
      if (
        typeof m.id === 'string' &&
        m.id.indexOf(surfacePrefix) === 0 &&
        !(m.payload && m.payload.pairingType)
      ) {
        if (registered && surfaceRequest && m.id === surfaceRequest.id)
          settleSurface(
            m.type === 'response'
              ? currentHomeSurface(
                  m.payload,
                  surfaceRequest.generation,
                  surfaceRequest.ribbonSource
                )
              : null
          );
        return;
      }
      if (
        typeof m.id === 'string' &&
        m.id.indexOf(cardPrefix) === 0 &&
        !(m.payload && m.payload.pairingType)
      ) {
        if (!registered || !cardObserver) return;
        if (cardRead && m.id === cardRead.id) {
          var read = cardRead;
          cancelCardRead();
          var age = Date.now() - read.started;
          var current =
            m.type === 'response' &&
            m.payload &&
            m.payload.returnValue !== false &&
            handoffWindow(m.payload);
          if (
            age >= 0 &&
            age <= 400 &&
            current &&
            current.tunerPair === read.hint.tunerPair &&
            current.appId === read.hint.appId &&
            current.panelOverlay === read.hint.panelOverlay &&
            current.displayId === read.hint.displayId &&
            current.generation === read.hint.generation
          ) {
            current.observedAt = read.started;
            cardObserver(current);
          } else
            cardState(
              age < 0 || age > 400
                ? 'read-timeout'
                : !current
                  ? 'read-invalid'
                  : 'read-mismatch'
            );
          return;
        }
        if (m.id !== cardId) return;
        if (cardRead) cardState('read-replaced');
        cancelCardRead();
        if (
          m.type === 'error' ||
          (m.payload &&
            (m.payload.returnValue === false || m.payload.subscribed === false))
        ) {
          cardState('rejected');
          cardId = cardObserver = cardDiagnostic = null;
        } else if (m.type === 'response' && m.payload) {
          var observed = handoffWindow(m.payload);
          if (!observed) cardState('layout-unconfirmed');
          if (observed) {
            overlaySeen = true;
            confirmCard(observed);
          } else if (
            overlaySeen &&
            windowForeground(m.payload.foregroundAppInfo)
          ) {
            // Ordinary startup windows may close without a physical Home
            // dismissal message. Retire only this optional subscription.
            cardState('retired');
            setOverlayObserver(null);
          }
        }
        return;
      }
      if (typeof m.id === 'string' && m.id.indexOf(diagnosticPrefix) === 0) {
        var windows =
          m.type === 'response' &&
          m.payload &&
          m.payload.returnValue !== false &&
          Array.isArray(m.payload.foregroundAppInfo)
            ? m.payload.foregroundAppInfo
            : null;
        if (diagnosticRead && m.id === diagnosticRead.id)
          finishDiagnosticRead(windows);
        else if (m.id === diagnosticId) {
          if (m.type === 'error') diagnosticId = null;
          else if (windows) onDiagnosticWindows(windows);
        }
        return;
      }
      if (
        displacedId &&
        m.id === displacedId &&
        !(m.payload && m.payload.pairingType)
      )
        return;
      if (pending && pending.socket === s && m.id === pending.id) {
        var payload = m.payload,
          value =
            m.type === 'response' &&
            payload &&
            typeof payload === 'object' &&
            !Array.isArray(payload) &&
            (payload.returnValue === undefined ||
              payload.returnValue === true) &&
            !payload.pairingType &&
            typeof payload.appId === 'string' &&
            payload.appId.length > 0 &&
            payload.appId.indexOf('\x00') < 0
              ? payload.appId
              : null;
        if (value !== null) {
          backProbeCanRoute = false;
          if (value !== scalarForeground) scalarForeground = null;
        }
        settle(value);
        if (!(payload && payload.pairingType)) return;
      }
      if (
        (m.id === 'home-layout' ||
          (typeof m.id === 'string' && m.id.indexOf(backPrefix) === 0)) &&
        !(m.payload && m.payload.pairingType)
      ) {
        if (m.id !== probeId) return;
        var checkTap = backProbeCurrent;
        clearHomeLayoutProbe();
        if (checkTap && !checkTap()) return;
        var layout = m.payload && m.payload.foregroundAppInfo,
          layoutForeground = windowForeground(layout);
        if (
          !registered ||
          m.type !== 'response' ||
          !m.payload ||
          m.payload.returnValue === false ||
          !layoutForeground
        )
          return;
        if (
          layout.some(function (item) {
            return (
              item.appId === fullHome &&
              item.windowType === '_WEBOS_WINDOW_TYPE_HOME'
            );
          })
        ) {
          windowStream = true;
          s.send(
            JSON.stringify({
              type: 'subscribe',
              id: 'home-windows',
              uri: foregroundUri,
              payload: { extraInfo: true }
            })
          );
        }
        // A single visible LG window can fill a missing scalar exit.
        // Ordinary Home is a CARD and does not require changing streams.
        if (
          m.id !== 'home-layout' &&
          backProbeCanRoute &&
          layout.length === 1 &&
          (m.payload.appId === undefined ||
            m.payload.appId === layoutForeground) &&
          (layout[0].displayId === undefined || layout[0].displayId === 0) &&
          (layout[0].viewType === undefined ||
            layout[0].viewType === 'normal') &&
          layout[0].pip !== true &&
          layout[0].multiview !== true &&
          ((layoutForeground === fullHome &&
            layout[0].windowType === '_WEBOS_WINDOW_TYPE_HOME') ||
            (checkTap &&
              layoutForeground === stockHome &&
              layout[0].windowType === '_WEBOS_WINDOW_TYPE_CARD'))
        ) {
          scalarForeground = layoutForeground;
          onForeground(layoutForeground);
        }
        return;
      }
      if (m.id === 'home-windows' && !(m.payload && m.payload.pairingType)) {
        if (!registered || !windowStream) return;
        if (
          m.type === 'error' ||
          (m.payload &&
            (m.payload.returnValue === false || m.payload.subscribed === false))
        ) {
          windowStream = false;
          if (usingWindows) {
            // The scalar subscription was canceled. Reconnect once in scalar mode.
            windowStreamRejected = true;
            s.terminate();
          }
          return;
        }
        if (m.type !== 'response' || !m.payload) return;
        var active = windowForeground(m.payload.foregroundAppInfo);
        if (m.payload.appId && m.payload.appId !== active) active = null;
        if (!usingWindows) {
          if (!active) return;
          usingWindows = true;
          s.send(JSON.stringify({ type: 'unsubscribe', id: 'foreground' }));
          onForeground(null); // Do not join transitions across subscription snapshots.
        }
        var card = !active && overlayCard(m.payload);
        m = { id: 'foreground', type: 'response', payload: { appId: active } };
      } else if (
        m.id === 'foreground' &&
        usingWindows &&
        !(m.payload && m.payload.pairingType)
      )
        return;
      if (m.type === 'registered') {
        if (registered) return;
        registered = true;
        s.send(
          JSON.stringify({
            type: 'subscribe',
            id: 'foreground',
            uri: foregroundUri,
            payload: {}
          })
        );
        if (onPower)
          s.send(
            JSON.stringify({
              type: 'subscribe',
              id: 'power',
              uri: 'ssap://com.webos.service.tvpower/power/getPowerState',
              payload: {}
            })
          );
        // Some TVs omit Home from the scalar stream. Try the extended stream
        // only after observing the reported fullhome HOME layout.
        if (!windowStreamRejected) requestHomeLayout('home-layout');
        if (onDiagnosticWindows)
          diagnosticId = subscribeWindows(diagnosticPrefix);
      } else if (m.id === 'power' && !(m.payload && m.payload.pairingType)) {
        if (m.type === 'error')
          log({ event: 'power-watch-error', error: String(m.error) });
        else if (
          registered &&
          (m.type === undefined || m.type === 'response') &&
          m.payload &&
          m.payload.subscribed !== false &&
          m.payload.returnValue !== false &&
          typeof m.payload.state === 'string' &&
          onPower
        )
          onPower(m.payload);
      } else if (
        m.id === 'foreground' &&
        registered &&
        m.type !== 'error' &&
        m.payload &&
        !m.payload.pairingType &&
        m.payload.returnValue !== false &&
        (typeof m.payload.appId === 'string' ||
          (usingWindows && m.payload.appId === null))
      ) {
        if (!pulse) {
          backoff = 10000;
          clearTimeout(deadline);
          log({ event: 'screen-watch-connected' });
          pulse = setInterval(function () {
            if (!alive) {
              s.terminate();
              return;
            }
            alive = false;
            // ws throws from ping() unless the socket is OPEN. At power-off it
            // can be CLOSING before 'close' clears this interval; the callback
            // takes that error instead, and the next tick terminates.
            s.ping(function () {});
          }, 5000);
        }
        if (!usingWindows) {
          scalarForeground = m.payload.appId;
          backProbeCanRoute = false;
        }
        onForeground(m.payload.appId, card);
      } else if (m.type === 'error') {
        registered = false;
        settle(null);
        log({ event: 'screen-watch-error', error: String(m.error) });
        if (/^(400|401|403|404)\b/.test(String(m.error))) closed = true;
        s.terminate();
      } else if (m.payload && m.payload.pairingType) {
        // A revoked key must not leave an unattended pairing flow running.
        log({ event: 'screen-watch-unavailable', reason: 'pairing-required' });
        registered = false;
        closed = true;
        settle(null);
        s.terminate();
      }
    });
    s.on('error', function (e) {
      if (closed || socket !== s) return;
      registered = false;
      settle(null);
      log({ event: 'screen-watch-error', error: e.code || e.message });
    });
    s.on('close', function (code) {
      clearTimeout(deadline);
      clearInterval(pulse);
      clearHomeLayoutProbe();
      if (socket !== s) return;
      retryHomeLayout = null;
      registered = false;
      socket = null;
      cancelCardRead();
      cardId = cardObserver = cardDiagnostic = null;
      pauseReplies.length = 0;
      settle(null);
      onReset();
      settleSurface(null);
      finishDiagnosticRead(null);
      log({ event: 'screen-watch-disconnected', code: code });
      later();
    });
  }
  connect();
  return {
    foreground: foreground,
    homeSurface: homeSurface,
    setOverlayObserver: setOverlayObserver,
    readDiagnosticWindows: readDiagnosticWindows,
    pausePlayback: pausePlayback,
    probeHomeLayout: function (current) {
      if (retryHomeLayout) retryHomeLayout(current);
    },
    setForegroundDiagnostics: setForegroundDiagnostics,
    close: function () {
      pauseReplies.length = 0;
      closed = true;
      registered = false;
      settle(null);
      clearTimeout(retry);
      if (cleanup) cleanup();
      onReset();
      settleSurface(null);
      finishDiagnosticRead(null);
      if (socket) socket.terminate();
    }
  };
};
