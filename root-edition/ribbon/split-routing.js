// Loaded only by the split CARD development build. Home Chooser owns the
// decision. A successful launch does not confirm the owner's selection.
window.installSplitRouting = function (call, failed) {
  'use strict';
  var card = 'click.cytv.root.home';
  var overlay = 'click.cytv.root.overlay';
  var attempt = 0,
    previous,
    preview,
    choosing = false;
  function theme() {
    return window.ThemeManager && window.ThemeManager.current();
  }
  function targets() {
    var current = theme();
    return {
      home:
        current && current.trial === false && current.id === 'builtin:ribbon'
          ? overlay
          : card,
      // Never change a remembered input when changing the Home button.
      eim: card
    };
  }
  function request(done) {
    var current = theme();
    if (!previous || !current || current.trial !== false || document.hidden)
      return false;
    if (
      targets().home === overlay &&
      window.SplitAvailability &&
      !window.SplitAvailability.available()
    )
      return false;
    // A late refusal cannot cancel a newer prompt or a completed relaunch.
    var ticket = ++attempt;
    choosing = true;
    if (targets().home === overlay && window.SplitCard)
      window.SplitCard.prime();
    call(
      'luna://com.webos.applicationManager/launch',
      { id: 'org.webosbrew.homechooser', params: { request: targets().home } },
      function (reply) {
        var ok = !!reply && reply.returnValue === true;
        if (!ok && ticket === attempt) {
          choosing = false;
          if (failed) failed();
          if (window.SplitCard && window.SplitCard.resume)
            window.SplitCard.resume();
        }
        if (done) done(ok);
      },
      5000
    );
    return true;
  }
  document.addEventListener('ribbon-rendered', function () {
    previous = targets().home;
    preview = null;
  });
  document.addEventListener('home-theme-change', function () {
    var current = theme();
    if (!previous || !current) return;
    if (current.trial) {
      preview = current.id;
      return;
    }
    var next = targets().home;
    var changed = next !== previous && preview === current.id;
    previous = next;
    preview = null;
    if (!changed) return;
    // Keep commits the choice before this event. Recovery, a browser preview
    // and failed persistence must never open the chooser.
    try {
      var saved = JSON.parse(
        window.localStorage.getItem('tvhome.theme.choice.v1')
      );
      if (
        !saved ||
        saved.id !== current.id ||
        window.localStorage.getItem('tvhome.theme.trial.v1') !== null
      )
        return;
    } catch (_) {
      return;
    }
    request();
  });
  window.SplitRouting = {
    targets: targets,
    request: request,
    choosing: function () {
      return choosing;
    },
    relaunch: function () {
      attempt++;
      choosing = false;
    }
  };
};
