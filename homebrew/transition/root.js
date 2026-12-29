// The existing tile remains the owner of pending operations and recovery.
// Forward only the documented navigation flags, never arbitrary launch data.
(function (root) {
  'use strict';
  let active;
  function open(event) {
    if (active) return;
    const params = {};
    for (const key of ['cytvRecovery', 'cytvMaintenance', 'cytvDebloat']) {
      if (
        root.CYTVTileLaunch[
          key === 'cytvRecovery'
            ? 'recoveryRequested'
            : key === 'cytvMaintenance'
              ? 'maintenanceRequested'
              : 'debloatRequested'
        ](event)
      ) {
        params[key] = true;
        break;
      }
    }
    const fail = () => {
      active = null;
      document.body.textContent = /^ru/i.test(navigator.language)
        ? 'Откройте прежний CYTV Root Setup.'
        : 'Open the previous CYTV Root Setup.';
    };
    try {
      const bridge = (active = new PalmServiceBridge());
      const timer = setTimeout(fail, 6000);
      bridge.onservicecallback = (raw) => {
        if (active !== bridge) return;
        clearTimeout(timer);
        try {
          if (JSON.parse(raw).returnValue === true) {
            active = null;
            root.close();
            return;
          }
        } catch (_) {}
        fail();
      };
      bridge.call(
        'luna://com.webos.applicationManager/launch',
        JSON.stringify({ id: 'io.github.razdva122.cytvinstaller', params })
      );
    } catch (_) {
      fail();
    }
  }
  document.addEventListener('webOSRelaunch', open);
  open();
})(window);
