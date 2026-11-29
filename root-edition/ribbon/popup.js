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
  function layout(value) {
    if (
      !value ||
      !Array.isArray(value.cards) ||
      value.cards.length > 400 ||
      typeof value.showAddApp !== 'boolean' ||
      !value.cards.every(function (card) {
        return (
          Array.isArray(card) &&
          card.length === 2 &&
          typeof card[0] === 'string' &&
          /^[A-Za-z0-9_.:-]{1,256}$/.test(card[0]) &&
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
  function hide() {
    completeSave(false);
    wanted = false;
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
        var app = known[card[0]];
        return app || { id: card[0], title: card[1], icon: '' };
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
  var wanted = !(
    initial.preload ||
    initial.ribbonPreload ||
    initial.ribbonSaved
  );
  var ready = false;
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
      verifySession();
    };
  function present() {
    if (!ready || !wanted || !sessionVerified) return;
    html.removeAttribute('data-ribbon-hidden');
    if (native && native.activate) native.activate();
  }
  html.setAttribute('data-ribbon-hidden', '');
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
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      var detail = params(event.detail);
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
      completeSave(false);
      if (window.NoRootRibbon) {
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
    },
    true
  );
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
