// Keep the canonical Home behind an external CARD when Ribbon handles Home.
window.installRibbonHomeEntry = function (
  callLuna,
  labEvent,
  snapshot,
  edit,
  focusTile
) {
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
        { id: popup, params: { ribbonLayout: snapshot() } },
        function (reply) {
          callback(reply.returnValue === true);
        },
        2500
      );
    },
    activate: function () {
      if (pending && typeof pending.ribbonEdit === 'string' && ribbon())
        focusTile(pending.ribbonEdit, pending.ribbonSlot);
      native.activate();
    }
  });
  function requestedAction(detail) {
    if (!detail) return null;
    var count = Object.keys(detail).length;
    if (
      count === 2 &&
      typeof detail.ribbonEdit === 'string' &&
      detail.ribbonEdit.length <= 256 &&
      typeof detail.ribbonSlot === 'number' &&
      Math.floor(detail.ribbonSlot) === detail.ribbonSlot &&
      detail.ribbonSlot >= 0 &&
      detail.ribbonSlot < 400
    )
      return detail;
    if (count !== 1) return null;
    if (
      detail.ribbonSettings === true ||
      detail.ribbonEdit === null ||
      (typeof detail.ribbonEdit === 'string' && detail.ribbonEdit.length <= 256)
    )
      return detail;
    return null;
  }
  var pending = requestedAction(params(native.launchParams));
  function openAction() {
    if (!pending || document.hidden || !window.RootLauncherRendered) return;
    var action = pending;
    // Let visibility/relaunch handlers finish restoring normal focus first.
    setTimeout(function () {
      if (pending !== action || document.hidden) return;
      pending = null;
      if (!ribbon()) return;
      if (action.ribbonSettings) window.RenewalPanel.open(false);
      else edit(action.ribbonEdit, action.ribbonSlot);
    }, 0);
  }
  document.addEventListener('webOSRelaunch', function (event) {
    var detail = params(event.detail);
    pending = requestedAction(detail);
    relaunch(labEvent ? labEvent.read(detail) : detail);
    openAction();
  });
  function preload() {
    if (preloaded || document.hidden || !ribbon()) return;
    preloaded = true;
    callLuna(
      launcher,
      {
        id: popup,
        preload: 'full',
        params: { ribbonPreload: true, ribbonLayout: snapshot() }
      },
      function (reply) {
        if (reply.returnValue !== true) preloaded = false;
      },
      2500
    );
  }
  document.addEventListener('home-theme-change', preload);
  function resume() {
    openAction();
    preload();
  }
  document.addEventListener('visibilitychange', resume);
  document.addEventListener('ribbon-rendered', resume);
};
