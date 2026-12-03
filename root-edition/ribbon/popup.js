// Loaded only in the companion POPUP. Back gives focus back to the existing CARD.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var html = document.documentElement;
  var home = window.NoRootRibbon
    ? 'com.gathin.tvhome'
    : 'com.cleanyourtv.root.preview';
  function params(value) {
    try {
      return typeof value === 'string' ? JSON.parse(value) : value || {};
    } catch (_) {
      return {};
    }
  }
  localStorage.setItem(
    'tvhome.theme.choice.v1',
    JSON.stringify({ id: 'builtin:ribbon', title: 'Ribbon' })
  );
  var initial = params(native && native.launchParams);
  // On a cold launch webOS can deliver parameters after DOMContentLoaded.
  var awaitingLaunch = window.NoRootRibbon
    ? !initial.ribbonSession
    : !Object.keys(initial).length;
  var launchTimer;
  var inputTile = /^input:([A-Za-z0-9_.-]{1,250})$/;
  function layout(value) {
    if (
      !value ||
      !Array.isArray(value.cards) ||
      value.cards.length > 400 ||
      typeof value.showAddApp !== 'boolean' ||
      !value.cards.every(function (card) {
        return (
          Array.isArray(card) &&
          typeof card[0] === 'string' &&
          /^[A-Za-z0-9_.:-]{1,256}$/.test(card[0]) &&
          (card.length === 2 ||
            (card.length === 3 &&
              inputTile.test(card[0]) &&
              typeof card[2] === 'string' &&
              /^ext:\/\/hdmi:[1-9]$/.test(card[2]))) &&
          typeof card[1] === 'string' &&
          card[1].length <= 256
        );
      })
    )
      return null;
    return value;
  }
  var pendingSave = null;
  function completeSave(accepted) {
    if (!pendingSave) return;
    var request = pendingSave;
    pendingSave = null;
    clearTimeout(request.timer);
    request.done(accepted);
  }
  var rootPresented = false,
    readyTicket = 0,
    permitTimer;
  function hide() {
    rootPresented = false;
    readyTicket = 0;
    if (permitTimer) clearTimeout(permitTimer);
    completeSave(false);
    wanted = false;
    settleDisplay(false);
    html.setAttribute('data-ribbon-hidden', '');
    if (native && native.hide) native.hide();
    else window.close();
  }
  var popup = (window.RibbonPopup = {
    layout: layout(initial.ribbonLayout),
    cards: function (library) {
      var known = Object.create(null);
      library
        .visible()
        .concat(library.available())
        .forEach(function (app) {
          known[app.id] = app;
        });
      return popup.layout.cards.map(function (card) {
        if (known[card[0]]) return known[card[0]];
        var app = { id: card[0], title: card[1], icon: '' };
        var input = inputTile.exec(app.id);
        if (input) {
          app.input = {
            appId: input[1],
            label: app.title,
            source: card[2] || window.InputSources.source(input[1]),
            kind: window.InputSources.classify(app.title),
            deviceName: null,
            connected: null
          };
        }
        return app;
      });
    },
    hide: hide,
    saveLayout: function (call, change, done) {
      var token = popup.layout && popup.layout.token;
      if (
        pendingSave ||
        typeof token !== 'string' ||
        !/^[a-f0-9]{32}$/.test(token)
      )
        return done(false);
      change.token = token;
      var request = { token: token, done: done };
      pendingSave = request;
      request.timer = setTimeout(function () {
        completeSave(false);
      }, 5000);
      call(
        'luna://com.webos.applicationManager/launch',
        {
          id: home,
          params: { ribbonSave: change }
        },
        function (reply) {
          if (pendingSave === request && reply.returnValue !== true)
            completeSave(false);
        },
        2500
      );
    },
    openHome: function (call, action) {
      call(
        'luna://com.webos.applicationManager/launch',
        { id: home, params: action },
        function (reply) {
          if (reply.returnValue === true) hide();
        },
        2500
      );
    }
  });
  var wanted =
    !awaitingLaunch &&
    !(initial.preload || initial.ribbonPreload || initial.ribbonSaved) &&
    (!!window.NoRootRibbon || !!popup.layout);
  var ready = false;
  var display = null,
    displayTimer;
  function settleDisplay(shown) {
    var active = display;
    if (!active) return;
    clearTimeout(displayTimer);
    display = null;
    if (sessionCall)
      sessionCall(
        'luna://com.gathin.tvhome.renewal/ribbonDisplayResult',
        { token: active.token, shown: shown },
        function () {},
        750
      );
  }
  function setDisplay(detail) {
    var attempt = detail.ribbonDisplay,
      now = Date.now();
    settleDisplay(false);
    if (
      !attempt ||
      typeof attempt.token !== 'string' ||
      !/^[a-f0-9]{32}$/.test(attempt.token) ||
      !Number.isSafeInteger(attempt.expires) ||
      now >= attempt.expires ||
      attempt.expires - now > 4500
    )
      return;
    var active = (display = {
      token: attempt.token,
      expires: attempt.expires,
      start: now
    });
    displayTimer = setTimeout(function () {
      if (display === active) hide();
    }, attempt.expires - now);
  }
  function displayed() {
    if (
      display &&
      (Date.now() < display.start || Date.now() >= display.expires)
    )
      return hide();
    if (
      display &&
      display.activated &&
      document.hidden === false &&
      (typeof document.hasFocus !== 'function' || document.hasFocus())
    )
      settleDisplay(true);
  }
  if (window.NoRootRibbon) {
    setDisplay(initial);
    document.addEventListener('visibilitychange', displayed);
    if (window.addEventListener) {
      window.addEventListener('focus', displayed);
      window.addEventListener('pagehide', function () {
        wanted = false;
        ++sessionRequest;
        clearTimeout(sessionTimer);
        settleDisplay(false);
      });
    }
  }
  var rootSequence = 0,
    dismissTicket,
    rootCall;
  function acceptRootSequence(value) {
    // Older matched packages supplied layouts without a sequence. Once this
    // document sees an ordered request, a delayed older launch cannot revive it.
    if (value === undefined) return rootSequence === 0;
    if (!Number.isSafeInteger(value) || value <= rootSequence) return false;
    rootSequence = value;
    return true;
  }
  function acknowledgeDismissal() {
    if (!rootCall || !dismissTicket) return;
    var ticket = dismissTicket;
    dismissTicket = null;
    rootCall(
      'luna://com.webos.applicationManager/launch',
      { id: home, params: { ribbonDismissed: ticket } },
      function () {},
      2500
    );
  }
  function dismiss(ticket) {
    if (!Number.isSafeInteger(ticket) || ticket < 1 || ticket < rootSequence)
      return;
    rootSequence = ticket;
    hide();
    dismissTicket = ticket;
    acknowledgeDismissal();
  }
  if (!window.NoRootRibbon) {
    popup.bindSession = function (call) {
      rootCall = call;
      acknowledgeDismissal();
      present();
    };
  }
  var expectedSession = initial.ribbonSession,
    sessionVerified = !window.NoRootRibbon;
  var sessionCall,
    sessionRequest = 0,
    sessionTimer;
  function verifySession(retry) {
    if (!window.NoRootRibbon || !sessionCall) return;
    clearTimeout(sessionTimer);
    var request = ++sessionRequest;
    sessionCall(
      'luna://com.gathin.tvhome.renewal/ribbonSession',
      {},
      function (reply) {
        if (request !== sessionRequest) return;
        if (reply && reply.busy === true && retry !== true) {
          sessionTimer = setTimeout(function () {
            verifySession(true);
          }, 350);
          return;
        }
        if (
          !reply ||
          reply.returnValue !== true ||
          typeof expectedSession !== 'string' ||
          !/^[a-f0-9]{32}$/.test(expectedSession) ||
          reply.session !== expectedSession
        ) {
          sessionVerified = false;
          hide();
          window.close();
          return;
        }
        if (!sessionVerified) {
          sessionVerified = true;
          present();
        }
        if (wanted) sessionTimer = setTimeout(verifySession, 5000);
      },
      2500
    );
  }
  if (window.NoRootRibbon)
    popup.bindSession = function (call) {
      sessionCall = call;
      if (awaitingLaunch) {
        launchTimer = setTimeout(function () {
          awaitingLaunch = false;
          hide();
          window.close();
        }, 4500);
        return;
      }
      if (wanted && !display) {
        hide();
        window.close();
        return;
      }
      verifySession();
    };
  function permitFailed(ticket) {
    if (!wanted || rootPresented || !ticket || ticket !== readyTicket) return;
    hide();
    rootCall(
      'luna://com.webos.applicationManager/launch',
      { id: home, params: { ribbonFailed: ticket } },
      function () {},
      2500
    );
  }
  function present() {
    if (!ready || !wanted || !sessionVerified) return;
    if (!window.NoRootRibbon) {
      if (
        !rootCall ||
        !rootSequence ||
        rootPresented ||
        readyTicket === rootSequence
      )
        return;
      var ticket = (readyTicket = rootSequence);
      clearTimeout(permitTimer);
      permitTimer = setTimeout(function () {
        permitFailed(ticket);
      }, 5000);
      rootCall(
        'luna://com.webos.applicationManager/launch',
        { id: home, params: { ribbonReady: ticket } },
        function (reply) {
          if (reply && reply.returnValue === false) permitFailed(ticket);
        },
        2500
      );
      return;
    }
    var active = display;
    if (!active || active.checking || !sessionCall) return;
    active.checking = true;
    sessionCall(
      'luna://com.gathin.tvhome.renewal/ribbonDisplayPermit',
      { token: active.token },
      function (reply) {
        if (display !== active || !wanted || !sessionVerified) return;
        var now = Date.now();
        if (
          !reply ||
          reply.returnValue !== true ||
          now < active.start ||
          now >= active.expires ||
          !native ||
          typeof native.activate !== 'function'
        ) {
          hide();
          return;
        }
        html.removeAttribute('data-ribbon-hidden');
        native.activate();
        active.activated = true;
        displayed();
      },
      Math.min(2500, Math.max(1, active.expires - Date.now()))
    );
  }
  html.setAttribute('data-ribbon-hidden', '');
  if (!window.NoRootRibbon) {
    if (initial.ribbonDismiss) dismiss(initial.ribbonDismiss);
    else if (wanted && !acceptRootSequence(initial.ribbonSequence))
      wanted = false;
  }
  // Only the canonical Home can restore a Root updater profile. The popup
  // renders its packaged inventory and the preferences stored in its own origin.
  document.addEventListener('DOMContentLoaded', function () {
    window.HomeI18n.ready(function () {
      var renderer = document.createElement('script');
      renderer.src = 'app.js';
      document.body.appendChild(renderer);
    });
  });
  document.addEventListener('ribbon-rendered', function () {
    ready = true;
    present();
  });
  function receiveLaunch(event) {
    if (event.type === 'webOSLaunch' && !awaitingLaunch) return;
    var detail = params(
      event.detail ||
        (event.type === 'webOSLaunch' && native && native.launchParams)
    );
    awaitingLaunch = false;
    clearTimeout(launchTimer);
    if (!window.NoRootRibbon && detail.ribbonDismiss) {
      event.stopImmediatePropagation();
      dismiss(detail.ribbonDismiss);
      return;
    }
    if (
      !window.NoRootRibbon &&
      Object.prototype.hasOwnProperty.call(detail, 'ribbonPresent')
    ) {
      event.stopImmediatePropagation();
      var remaining = detail.expires - Date.now();
      if (
        wanted &&
        ready &&
        readyTicket &&
        detail.ribbonPresent === readyTicket &&
        readyTicket === rootSequence &&
        !rootPresented &&
        remaining > 0 &&
        remaining <= 2000
      ) {
        clearTimeout(permitTimer);
        rootPresented = true;
        html.removeAttribute('data-ribbon-hidden');
        if (native && native.activate) native.activate();
      }
      return;
    }
    if ((detail.preload || detail.ribbonPreload) && wanted) return;
    var next = layout(detail.ribbonLayout);
    if (Object.prototype.hasOwnProperty.call(detail, 'ribbonSaved')) {
      event.stopImmediatePropagation();
      if (next && popup.layout && popup.layout.token === detail.ribbonSaved) {
        popup.layout = next;
        if (pendingSave) completeSave(detail.accepted === true);
        else if (ready) popup.refresh();
      }
      return;
    }
    if (
      !window.NoRootRibbon &&
      !detail.preload &&
      !detail.ribbonPreload &&
      (!next || !acceptRootSequence(detail.ribbonSequence))
    )
      return;
    completeSave(false);
    if (window.NoRootRibbon) {
      setDisplay(detail);
      if (!detail.preload && !detail.ribbonPreload && !display) {
        hide();
        if (event.type === 'webOSLaunch') window.close();
        return;
      }
      sessionVerified = false;
      expectedSession = detail.ribbonSession;
      html.setAttribute('data-ribbon-hidden', '');
    }
    if (next && JSON.stringify(next) !== JSON.stringify(popup.layout)) {
      popup.layout = next;
      if (ready) popup.refresh();
    }
    if (detail.preload || detail.ribbonPreload) {
      verifySession();
      return;
    }
    wanted = true;
    verifySession();
    present();
  }
  document.addEventListener('webOSLaunch', receiveLaunch, true);
  if (!window.NoRootRibbon && window.addEventListener) {
    window.addEventListener('blur', function () {
      if (rootPresented) hide();
    });
    document.addEventListener('visibilitychange', function () {
      if (document.hidden && rootPresented) hide();
    });
  }
  document.addEventListener('webOSRelaunch', receiveLaunch, true);
  document.addEventListener(
    'keydown',
    function (event) {
      if (!wanted || (event.keyCode !== 461 && event.keyCode !== 27)) return;
      if (
        (document.body.classList.contains('ribbon-editing') ||
          (ready && !document.getElementById('appUndo').hidden)) &&
        !pendingSave &&
        !event.repeat
      )
        return;
      event.stopImmediatePropagation();
      event.preventDefault();
      if (!event.repeat && !pendingSave) hide();
    },
    true
  );
})();
