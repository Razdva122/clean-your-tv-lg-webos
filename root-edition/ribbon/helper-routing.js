// Helper and native Root own physical Home and emergency release in their respective builds.
window.installSplitRouting = function (call, failed) {
  'use strict';
  var retry,
    failures = 0,
    saved,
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
    if (retry) {
      clearTimeout(retry);
      retry = null;
    }
    var ribbon = desired();
    if (ribbon === undefined || pending !== undefined || saved === ribbon)
      return;
    pending = ribbon;
    call(
      'luna://com.gathin.tvhome.renewal/setSplitRoute',
      { ribbon: ribbon },
      function (reply) {
        pending = undefined;
        var ok = reply && reply.returnValue === true;
        // A timeout may mean the write succeeded. Invalidate the prior receipt.
        saved = ok ? ribbon : undefined;
        if (ok || desired() !== ribbon) failures = 0;
        if (desired() !== ribbon) return publish();
        if (ok) return;
        if (++failures <= 3) {
          retry = setTimeout(publish, 250 * Math.pow(3, failures - 1));
        } else {
          failures = 0;
          if (failed) failed();
        }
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
      failures = 0;
      publish();
    }
  };
};
