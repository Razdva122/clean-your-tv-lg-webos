// Loaded only in the companion POPUP. Back gives focus back to the existing CARD.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var html = document.documentElement;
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
  var heldEdit = null;
  function cancelEdit() {
    heldEdit = null;
  }
  function releaseEdit(event) {
    var edit = heldEdit;
    if (!edit || event.type !== edit.release) return;
    if (event.type === 'keyup' ? event.keyCode !== 13 : event.button !== 0)
      return;
    // Finish this gesture (including the pointer click) in its original window.
    setTimeout(function () {
      if (heldEdit !== edit) return;
      cancelEdit();
      popup.openHome(edit.call, { ribbonEdit: edit.id, ribbonSlot: edit.slot });
    }, 0);
  }
  document.addEventListener('keyup', releaseEdit, true);
  document.addEventListener('mouseup', releaseEdit, true);
  window.addEventListener('blur', cancelEdit);
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) cancelEdit();
  });
  function hide() {
    cancelEdit();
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
    editOnRelease: function (call, id, release, slot) {
      if (!heldEdit)
        heldEdit = { call: call, id: id, release: release, slot: slot };
    },
    openHome: function (call, action) {
      call(
        'luna://com.webos.applicationManager/launch',
        { id: 'com.cleanyourtv.root.preview', params: action },
        function (reply) {
          if (reply.returnValue === true) hide();
        },
        2500
      );
    }
  });
  var wanted = !(initial.preload || initial.ribbonPreload);
  var ready = false;
  function present() {
    if (!ready || !wanted) return;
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
  document.addEventListener('webOSRelaunch', function (event) {
    cancelEdit();
    var detail = params(event.detail);
    var next = layout(detail.ribbonLayout);
    if (next && JSON.stringify(next) !== JSON.stringify(popup.layout)) {
      popup.layout = next;
      if (ready) popup.refresh();
    }
    if (detail.preload || detail.ribbonPreload) return;
    wanted = true;
    present();
  });
  document.addEventListener(
    'keydown',
    function (event) {
      if (!wanted || (event.keyCode !== 461 && event.keyCode !== 27)) return;
      event.stopImmediatePropagation();
      event.preventDefault();
      hide();
    },
    true
  );
})();
