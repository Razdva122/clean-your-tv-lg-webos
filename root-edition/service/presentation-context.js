'use strict';
// Only sanitized facts leave this fixed, read-only compositor query.
var excluded = [
  'com.cleanyourtv.root.preview',
  'com.gathin.tvhome',
  'com.local.nativehome',
  'com.webos.app.home',
  'com.webos.app.fullhome',
  'com.webos.app.homeconnect',
  'com.webos.app.cpcover',
  'com.webos.app.screensaver',
  'com.webos.app.systemui',
  'com.palm.app.settings',
  'com.webos.app.settings',
  'com.webos.app.inputpicker',
  'com.webos.app.boot'
];
function ribbonPopup(surface) {
  return (
    surface &&
    (surface.displayId === undefined || surface.displayId === 0) &&
    surface.appId === 'com.cleanyourtv.root.ribbon.popup' &&
    surface.windowType === '_WEBOS_WINDOW_TYPE_POPUP'
  );
}
// A native startup can leave LG's loading surface underneath the Home popup.
// This exact pair has no playable CARD. Keep the existing content classification.
function loadingCover(surfaces) {
  return (
    surfaces.length === 2 &&
    surfaces.every(function (s) {
      return (
        s.displayId === 0 &&
        (s.visible === undefined || s.visible === true) &&
        (s.pip === undefined || s.pip === false) &&
        (s.multiview === undefined || s.multiview === false) &&
        (s.viewType === undefined || s.viewType === 'normal')
      );
    }) &&
    surfaces.some(function (s) {
      return (
        s.appId === 'com.webos.app.cpcover' &&
        s.windowType === '_WEBOS_WINDOW_TYPE_COVERUI'
      );
    }) &&
    surfaces.some(function (s) {
      return (
        s.appId === 'com.cleanyourtv.root.preview' &&
        s.windowType === '_WEBOS_WINDOW_TYPE_POPUP'
      );
    })
  );
}
function frameInfo(response, observation) {
  if (
    !response ||
    response.returnValue !== true ||
    !Array.isArray(response.foregroundAppInfo) ||
    response.foregroundAppInfo.length > 128 ||
    response.foregroundAppInfo.some(function (s) {
      return (
        !s ||
        typeof s.appId !== 'string' ||
        !s.appId ||
        typeof s.windowType !== 'string'
      );
    })
  )
    return { content: null };
  var surfaces = response.foregroundAppInfo.filter(function (surface) {
    return surface.visible !== false;
  });
  var result = { content: null, ribbonVisible: surfaces.some(ribbonPopup) };
  if (loadingCover(surfaces)) result.loadingCover = true;
  if (
    surfaces.some(function (s) {
      return (
        (s.displayId === undefined || s.displayId === 0) &&
        s.appId === 'com.cleanyourtv.root.preview' &&
        s.windowType === '_WEBOS_WINDOW_TYPE_CARD'
      );
    })
  )
    result.homeCard = true;
  if (
    surfaces.some(function (surface) {
      if (surface.displayId !== undefined && surface.displayId !== 0)
        return false;
      return (
        surface.pip === true ||
        surface.multiview === true ||
        (surface.viewType !== undefined && surface.viewType !== 'normal') ||
        (surface.windowType !== '_WEBOS_WINDOW_TYPE_CARD' &&
          surface.appId !== 'com.cleanyourtv.root.preview' &&
          !ribbonPopup(surface))
      );
    })
  )
    return result;
  var cards = surfaces.filter(function (surface) {
    return (
      (surface.displayId === undefined || surface.displayId === 0) &&
      surface.windowType === '_WEBOS_WINDOW_TYPE_CARD'
    );
  });
  if (cards.length > 1) return result;
  result.content = cards.length === 1 && excluded.indexOf(cards[0].appId) < 0;
  if (observation && cards.length === 1) {
    var card = cards[0];
    // On firmware that reports it, a new process for the same app is a new underlay.
    observation.card =
      typeof card.processId === 'string' &&
      card.processId.length > 0 &&
      card.processId.length <= 64
        ? JSON.stringify([card.appId, card.processId])
        : card.appId;
  }
  return result;
}
// The service's LS2 role deliberately does not grant compositor access.
// Use the existing Root broker pattern with a fixed command and bounded reply.
module.exports = function (execFile, uid, pythonCommand, runtime) {
  var lastContent = null,
    source = null,
    epoch = 0,
    owner = null,
    pending = null,
    retirementRevision = 0,
    awaitingHidden = false,
    startedRead = 0,
    acceptedRead = 0;
  function read(timeout) {
    return new Promise(function (resolve) {
      // Only frame is returned to the caller. The underlying CARD stays private.
      var observation = {
        frame: { content: null },
        card: null,
        sequence: ++startedRead,
        sampledAt: Date.now()
      };
      if (uid() !== 0) {
        resolve(observation);
        return;
      }
      try {
        execFile(
          '/usr/bin/luna-send',
          [
            '-n',
            '1',
            'luna://com.webos.surfacemanager/getForegroundAppInfo',
            '{}'
          ],
          { timeout: timeout || 1500, maxBuffer: 65536 },
          function (error, stdout) {
            if (error || typeof stdout !== 'string' || stdout.length > 65536) {
              resolve(observation);
              return;
            }
            try {
              observation.frame = frameInfo(JSON.parse(stdout), observation);
            } catch (_) {}
            resolve(observation);
          }
        );
      } catch (_) {
        resolve(observation);
      }
    });
  }
  async function context(requested) {
    // Supersede before the first await. A stale call cannot reclaim an epoch.
    if (requested > epoch) {
      epoch = requested;
      owner = { source: null, card: null };
    }
    var session = owner;
    // Keep a Home pressed during an accepted close bound to the app it came from.
    var beforeClose =
      requested === epoch && awaitingHidden && pending ? read(400) : null;
    if (pending) await pending.catch(function () {});
    if (
      requested !== undefined &&
      (requested !== epoch || !session || session !== owner)
    )
      throw Error('presentation-owner-lost');
    if (pending) throw Error('presentation-retiring');
    var revision = retirementRevision,
      needsHidden = awaitingHidden;
    var observation = await read();
    if (beforeClose) {
      var first = await beforeClose;
      if (!first.card || first.card !== observation.card)
        throw Error('presentation-retiring');
    }
    if (pending || revision !== retirementRevision)
      throw Error('presentation-retiring');
    if (
      (requested !== undefined && session !== owner) ||
      observation.sequence < acceptedRead
    )
      throw Error('presentation-owner-lost');
    if (needsHidden) {
      if (observation.frame.ribbonVisible !== false)
        throw Error('presentation-retiring');
      awaitingHidden = false;
    }
    acceptedRead = observation.sequence;
    if (observation.frame.content === true) {
      if (observation.card !== lastContent)
        source = require('crypto').randomBytes(16).toString('hex');
      lastContent = observation.card;
      observation.frame.source = source;
    } else if (observation.frame.content === false) lastContent = null;
    // A cold startup has no Home-key epoch. Time the actual foreground read
    // so service startup latency cannot make a fresh cover look stale.
    if (requested !== undefined || observation.frame.loadingCover)
      observation.frame.sampledAt = observation.sampledAt;
    if (
      requested !== undefined &&
      !session.source &&
      observation.frame.content === true
    ) {
      session.source = observation.frame.source;
      session.card = observation.card;
    }
    return observation.frame;
  }
  function changed(observation, session) {
    return (
      observation.frame.ribbonVisible === true &&
      observation.card !== null &&
      observation.card !== session.card
    );
  }
  function closeVerified(session, original) {
    return new Promise(function (resolve, reject) {
      var started = process.hrtime(),
        ready = '',
        checking = false,
        authorized = false,
        finished = false;
      var child = execFile(
        pythonCommand(),
        [runtime, 'ribbon-retire'],
        { timeout: 6000, maxBuffer: 4096, killSignal: 'SIGKILL' },
        function (error, stdout) {
          finished = true;
          try {
            if (error) throw error;
            var terminal = JSON.parse(
              checking ? stdout.slice('ready\n'.length) : stdout
            );
            if (
              terminal.returnValue !== true ||
              typeof terminal.result !== 'boolean' ||
              (terminal.result && !authorized)
            )
              throw Error();
            resolve(terminal.result);
          } catch (_) {
            reject(Error('Ribbon retirement unavailable'));
          }
        }
      );
      // The child can exit before the second compositor read returns.
      child.stdin.on('error', function () {});
      child.stdout.on('data', function (chunk) {
        if (checking || finished) return;
        ready += chunk.toString();
        if (ready !== 'ready\n') {
          if (!'ready\n'.startsWith(ready)) child.stdin.end();
          return;
        }
        checking = true;
        read().then(function (observation) {
          if (finished || child.killed) return;
          authorized =
            owner === session &&
            session.source === original &&
            // Leave room inside the worker deadline for SAM's bounded close and cleanup.
            process.hrtime(started)[0] < 4 &&
            changed(observation, session);
          if (authorized) {
            // Consume the authority even if the vendor reply is subsequently lost.
            owner = null;
            awaitingHidden = true;
          }
          child.stdin.end(authorized ? 'close\n' : '');
        });
      });
    });
  }
  // SAM can acknowledge close before the old popup leaves the compositor.
  // A later Home must never claim that retiring surface as its own.
  async function waitHidden() {
    var started = process.hrtime();
    while (process.hrtime(started)[0] < 2) {
      if ((await read(400)).frame.ribbonVisible === false) {
        awaitingHidden = false;
        return;
      }
      await new Promise(function (resolve) {
        setTimeout(resolve, 125);
      });
    }
    throw Error('presentation-retiring');
  }
  context.retire = async function (requested, original) {
    var session = owner;
    if (
      uid() !== 0 ||
      !session ||
      requested !== epoch ||
      session.source !== original
    )
      throw Error('presentation-owner-lost');
    if (awaitingHidden) throw Error('presentation-retiring');
    if (pending) return false;
    retirementRevision++;
    pending = (async function () {
      var observation = await read();
      if (owner !== session) throw Error('presentation-owner-lost');
      if (!changed(observation, session)) return false;
      try {
        var retired = await closeVerified(session, original);
      } finally {
        if (awaitingHidden) await waitHidden();
      }
      if (!retired && owner !== session) throw Error('presentation-owner-lost');
      return retired;
    })();
    try {
      return await pending;
    } finally {
      pending = null;
    }
  };
  context.stop = function () {
    owner = null;
  };
  return context;
};

// Shared by the experimental Ribbon dispatcher before it launches a window.
module.exports.content = function (response) {
  return frameInfo(response).content;
};
