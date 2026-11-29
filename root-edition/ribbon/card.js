// Keep the canonical Home behind an external CARD when Ribbon handles Home.
window.installRibbonHomeEntry = function (
  callLuna,
  labEvent,
  snapshot,
  edit,
  focusTile,
  saveOrder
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
  // Only the latest displayed popup may replace its exact visible order.
  var session = null;
  function layoutForPopup() {
    var layout = snapshot();
    session = null;
    if (window.crypto && window.crypto.getRandomValues) {
      var bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      var token = Array.prototype.map
        .call(bytes, function (b) {
          return ('0' + b.toString(16)).slice(-2);
        })
        .join('');
      session = { token: token, ids: cardIds(layout) };
      layout.token = token;
    }
    return layout;
  }
  function cardIds(layout) {
    return layout.cards.map(function (card) {
      return card[0];
    });
  }
  function receiveOrder(request) {
    if (!session || !request || request.token !== session.token) return;
    var previous = session;
    session = null;
    var ids = request.ids;
    var accepted = false;
    if (
      ribbon() &&
      Array.isArray(ids) &&
      ids.length === previous.ids.length &&
      ids.every(function (id) {
        return typeof id === 'string';
      }) &&
      JSON.stringify(ids.slice().sort()) ===
        JSON.stringify(previous.ids.slice().sort()) &&
      JSON.stringify(previous.ids) === JSON.stringify(cardIds(snapshot()))
    ) {
      accepted = saveOrder(ids);
    }
    callLuna(
      launcher,
      {
        id: popup,
        params: {
          ribbonSaved: previous.token,
          accepted: accepted,
          ribbonLayout: layoutForPopup()
        }
      },
      function () {},
      2500
    );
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
        { id: popup, params: { ribbonLayout: layoutForPopup() } },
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
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      var detail = params(event.detail);
      if (
        detail &&
        Object.prototype.hasOwnProperty.call(detail, 'ribbonSave')
      ) {
        event.stopImmediatePropagation();
        receiveOrder(detail.ribbonSave);
        return;
      }
      session = null;
      pending = requestedAction(detail);
      relaunch(labEvent ? labEvent.read(detail) : detail);
      openAction();
    },
    true
  );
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
