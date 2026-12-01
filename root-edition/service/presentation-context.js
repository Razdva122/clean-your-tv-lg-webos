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
function frameInfo(response) {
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
  var surfaces = response.foregroundAppInfo;
  var result = { content: null, ribbonVisible: surfaces.some(ribbonPopup) };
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
  return result;
}
// The service's LS2 role deliberately does not grant compositor access.
// Use the existing Root broker pattern with a fixed command and bounded reply.
module.exports = function (execFile, uid) {
  var lastContent = null,
    source = null;
  return function () {
    return new Promise(function (resolve) {
      if (uid() !== 0) {
        resolve({ content: null });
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
          { timeout: 1500, maxBuffer: 65536 },
          function (error, stdout) {
            if (error || typeof stdout !== 'string' || stdout.length > 65536) {
              resolve({ content: null });
              return;
            }
            try {
              var frame = JSON.parse(stdout);
              var result = frameInfo(frame);
              if (result.content === true) {
                var app = frame.foregroundAppInfo.filter(function (s) {
                  return (
                    (s.displayId === undefined || s.displayId === 0) &&
                    s.windowType === '_WEBOS_WINDOW_TYPE_CARD'
                  );
                })[0].appId;
                // An opaque, process-local comparison for delayed fallbacks.
                if (app !== lastContent)
                  source = require('crypto').randomBytes(16).toString('hex');
                lastContent = app;
                result.source = source;
              } else lastContent = null;
              resolve(result);
            } catch (_) {
              resolve({ content: null });
            }
          }
        );
      } catch (_) {
        resolve({ content: null });
      }
    });
  };
};

// Shared by the experimental Ribbon dispatcher before it launches a window.
module.exports.content = function (response) {
  return frameInfo(response).content;
};
