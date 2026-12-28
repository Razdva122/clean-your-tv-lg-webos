(function (root) {
  'use strict';
  var homes = {
    root: 'com.cleanyourtv.root.preview',
    'no-root': 'com.gathin.tvhome'
  };
  var storageKey = 'cytv.tile.home';
  var doc = root.document;
  var busy = false;
  var opened = false;
  var rootLaunch = false;
  var accepted = false;
  var popup = '';
  var handoff;
  var returned;
  var relaunch;
  var currentBridge;
  var generation = 0;
  function saved(key) {
    try {
      return root.localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }
  function valid(value) {
    return value === 'root' || value === 'no-root';
  }
  function requestedRecovery(event) {
    try {
      var params = event && event.detail;
      if (!params) params = root.PalmSystem && root.PalmSystem.launchParams;
      if (params && params.params) params = params.params;
      if (typeof params === 'string') params = JSON.parse(params);
      if (params && params.params) params = params.params;
      return (
        params &&
        params.cytvRecovery === true &&
        root.location.hash !== '#openHome'
      );
    } catch (_) {
      return false;
    }
  }
  function open(event) {
    clearTimeout(returned);
    if (
      root.CYTVTileLaunch.openDebloat(event) ||
      root.CYTVTileLaunch.openMaintenance(event)
    ) {
      stopHandoff();
      return;
    }
    if (doc.hidden) {
      relaunch = event;
      return;
    }
    if (busy) return;
    relaunch = null;
    opened = true;
    rootLaunch = accepted = false;
    popup = '';
    var request = ++generation;
    var bound = root.CYTVTileEdition;
    var edition = valid(bound) ? bound : saved(storageKey);
    if (
      bound === null &&
      (saved('cytv.installer.operation') ||
        /^[a-f0-9]{32}$/.test(saved('cytv.installer.clean-removal') || '') ||
        !valid(edition))
    ) {
      root.location.replace('setup.html#open');
      return;
    }
    function recovery() {
      root.location.replace('recovery.html');
    }
    if ((!valid(bound) && bound !== null) || !valid(edition)) {
      recovery();
      return;
    }
    if (requestedRecovery(event)) {
      root.location.replace('recovery.html#status');
      return;
    }
    rootLaunch = edition === 'root';
    busy = true;
    var bridge;
    function finish(ok) {
      if (generation !== request || !busy) return;
      clearTimeout(handoff);
      if (bridge) {
        bridge.onservicecallback = function () {};
        try {
          bridge.cancel();
        } catch (_) {}
        currentBridge = null;
      }
      busy = false;
      if (!ok) {
        rootLaunch = false;
        recovery();
        return;
      }
      // Remembering a daily launch grants no access to installation or routing.
      try {
        root.localStorage.setItem(storageKey, edition);
      } catch (_) {}
      accepted = true;
      if (popup) {
        if (popup === 'returned') onReturn();
        return;
      }
      if (!doc.hidden) {
        busy = true;
        handoff = setTimeout(function () {
          busy = false;
          // An accepted popup can leave the tile visible without a focus event.
          if (!doc.hidden) showControls();
        }, 5000);
      }
    }
    try {
      handoff = setTimeout(function () {
        finish(false);
      }, 6000);
      currentBridge = bridge = new root.PalmServiceBridge();
      bridge.onservicecallback = function (raw) {
        try {
          finish(JSON.parse(raw).returnValue === true);
        } catch (_) {
          finish(false);
        }
      };
      bridge.call(
        'luna://com.webos.applicationManager/launch',
        JSON.stringify({ id: homes[edition] })
      );
    } catch (_) {
      finish(false);
    }
  }
  function stopHandoff() {
    clearTimeout(handoff);
    clearTimeout(returned);
    if (currentBridge) {
      try {
        currentBridge.cancel();
      } catch (_) {}
      currentBridge = null;
    }
    ++generation;
    busy = false;
  }
  function showControls() {
    root.location.replace(
      rootLaunch ? 'recovery.html#controls' : 'recovery.html'
    );
  }
  function onReturn() {
    // A deliberate tile launch can follow visibility/focus in the same turn.
    clearTimeout(returned);
    returned = setTimeout(function () {
      if (busy || doc.hidden) return;
      if (!opened || relaunch) open(relaunch);
      else if (rootLaunch && accepted) root.close();
      else showControls();
    }, 300);
  }
  // Root Home can take focus as a POPUP over the still-visible tile CARD.
  // Never dismiss the card under the popup or infer success from blur alone.
  root.addEventListener('blur', function () {
    if (!rootLaunch || doc.hidden) return;
    clearTimeout(returned);
    popup = 'away';
    if (accepted) {
      clearTimeout(handoff);
      busy = false;
    }
  });
  root.addEventListener('focus', function () {
    if (popup !== 'away' || doc.hidden) return;
    popup = 'returned';
    if (accepted) onReturn();
  });
  doc.addEventListener('visibilitychange', function () {
    if (doc.hidden) {
      stopHandoff();
      popup = '';
    } else if (!busy) onReturn();
  });
  doc.addEventListener('webOSRelaunch', open);
  open();
})(window);
