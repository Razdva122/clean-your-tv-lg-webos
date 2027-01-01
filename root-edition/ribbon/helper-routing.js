// No-root only. Helper retains ownership of physical Home and emergency release.
window.installSplitRouting = function (call) {
  'use strict';
  var saved,
    pending,
    hosting = false;
  function desired() {
    if (!window.RootLauncherRendered) return;
    var theme = window.ThemeManager.current();
    if (!theme || theme.trial) return;
    var ribbon = theme.id === 'builtin:ribbon';
    if (ribbon && window.SplitAvailability) {
      var available = window.SplitAvailability.available();
      if (available === null) return;
      ribbon = available;
    }
    return ribbon;
  }
  function publish() {
    var ribbon = desired();
    if (ribbon === undefined || pending !== undefined || saved === ribbon)
      return;
    pending = ribbon;
    call(
      'luna://com.gathin.tvhome.renewal/setSplitRoute',
      { ribbon: ribbon },
      function (reply) {
        pending = undefined;
        if (reply && reply.returnValue === true) saved = ribbon;
        if (desired() !== ribbon) publish();
      },
      3000
    );
  }
  function host(raw) {
    var p;
    try {
      p = typeof raw === 'string' ? JSON.parse(raw) : raw;
    } catch (ignore) {
      return false;
    }
    if (p && p.params) p = p.params;
    if (
      !p ||
      !p.cytvScreensaver ||
      Object.keys(p).length !== 1 ||
      !window.CYTVScreenHost
    )
      return false;
    hosting = true;
    window.CYTVScreenHost.show(p.cytvScreensaver);
    return true;
  }
  document.addEventListener('split-availability', publish);
  document.addEventListener('ribbon-rendered', publish);
  document.addEventListener('home-theme-change', publish);
  document.addEventListener(
    'webOSRelaunch',
    function (e) {
      if (host(e.detail)) e.stopImmediatePropagation();
    },
    true
  );
  host((window.webOSSystem || window.PalmSystem || {}).launchParams);
  window.SplitRouting = {
    choosing: function () {
      return hosting;
    },
    relaunch: function () {
      if (hosting) window.CYTVScreenHost.retire(false);
      hosting = false;
      publish();
    }
  };
};
