// Installed only in a developer build whose normal Home CARD handles relaunches.
window.installRibbonHomeEntry = function (callLuna, labEvent) {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  if (!native || typeof native.activate !== 'function') return;
  var popup = 'com.cleanyourtv.root.ribbon.popup';
  var launcher = 'luna://com.webos.applicationManager/launch';
  var preloaded = false;
  function ribbon() {
    var theme = window.ThemeManager && ThemeManager.current();
    return (
      window.RootLauncherRendered &&
      theme &&
      !theme.trial &&
      theme.id === 'builtin:ribbon'
    );
  }
  function params(detail) {
    if (typeof detail === 'string') {
      try {
        detail = JSON.parse(detail);
      } catch (_) {
        return null;
      }
    }
    return detail == null
      ? {}
      : typeof detail === 'object' && !Array.isArray(detail)
        ? detail
        : null;
  }
  var relaunch = window.createRibbonHomeEntry({
    eligible: function () {
      return ribbon();
    },
    context: function (callback) {
      if (labEvent) return callback(labEvent.content);
      callLuna(
        'luna://com.cleanyourtv.root.preview.service/status',
        { presentation: 'context' },
        function (reply) {
          callback(
            reply.returnValue === true &&
              reply.result &&
              reply.result.content === true
          );
        },
        1800
      );
    },
    launch: function (callback) {
      callLuna(
        launcher,
        { id: popup },
        function (reply) {
          callback(reply.returnValue === true);
        },
        2500
      );
    },
    activate: function () {
      native.activate();
    }
  });
  document.addEventListener('webOSRelaunch', function (event) {
    var detail = params(event.detail);
    relaunch(labEvent ? labEvent.read(detail) : detail);
  });
  function preload() {
    if (preloaded || document.hidden || !ribbon()) return;
    preloaded = true;
    callLuna(
      launcher,
      { id: popup, preload: 'full', params: { ribbonPreload: true } },
      function (reply) {
        if (reply.returnValue !== true) preloaded = false;
      },
      2500
    );
  }
  document.addEventListener('home-theme-change', preload);
  document.addEventListener('visibilitychange', preload);
  document.addEventListener('ribbon-rendered', preload);
};
