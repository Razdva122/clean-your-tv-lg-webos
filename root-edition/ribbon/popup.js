// Loaded only in the companion POPUP. Back gives focus back to the existing CARD.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var html = document.documentElement;
  function params(value) {
    try { return typeof value === 'string' ? JSON.parse(value) : value || {}; }
    catch (_) { return {}; }
  }
  var initial = params(native && native.launchParams);
  var wanted = !(initial.preload || initial.ribbonPreload);
  var ready = false;
  function present() {
    if (!ready || !wanted) return;
    html.removeAttribute('data-ribbon-hidden');
    if (native && native.activate) native.activate();
  }
  html.setAttribute('data-ribbon-hidden', '');
  document.addEventListener('ribbon-rendered', function () {
    ready = true;
    present();
  });
  document.addEventListener('webOSRelaunch', function (event) {
    var detail = params(event.detail);
    if (detail.preload || detail.ribbonPreload) return;
    wanted = true;
    present();
  });
  document.addEventListener('keydown', function (event) {
    if (!wanted || (event.keyCode !== 461 && event.keyCode !== 27)) return;
    event.stopImmediatePropagation();
    event.preventDefault();
    wanted = false;
    html.setAttribute('data-ribbon-hidden', '');
    if (native && native.hide) native.hide();
    else window.close();
  }, true);
}());
