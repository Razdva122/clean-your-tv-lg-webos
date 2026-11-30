(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var buttons = document.querySelectorAll('button');
  var revision = 0;
  var ready = false;
  var pending;
  var initialEvent = false;
  function hide() {
    ++revision;
    pending = null;
    document.body.setAttribute('data-mode', 'hidden');
    if (native && typeof native.hide === 'function') native.hide();
    else window.close();
  }
  function render() {
    if (!ready || !pending || pending.revision !== revision) return;
    var mode = pending.mode;
    pending = null;
    document.body.setAttribute('data-mode', mode);
    if (native && typeof native.activate === 'function') native.activate();
    document.getElementById(mode).focus();
  }
  function show(params) {
    if (typeof params === 'string') {
      try {
        params = JSON.parse(params);
      } catch (_) {
        return hide();
      }
    }
    params = params || {};
    var keys = Object.keys(params);
    var mode = keys.length ? params.mode : 'full';
    if (keys.length > 1 || (mode !== 'full' && mode !== 'ribbon'))
      return hide();
    pending = { revision: ++revision, mode: mode };
    render();
  }
  document.addEventListener('webOSLaunch', function (event) {
    if (initialEvent) return;
    initialEvent = true;
    show(event.detail || native.launchParams);
  });
  document.addEventListener('webOSRelaunch', function (event) {
    initialEvent = true;
    show(event.detail);
  });
  document.getElementById('full').onclick = function () {
    show({ mode: 'full' });
  };
  document.getElementById('ribbon').onclick = function () {
    show({ mode: 'ribbon' });
  };
  document.getElementById('hide').onclick = hide;
  document.addEventListener('keydown', function (event) {
    if (event.keyCode === 461 || event.keyCode === 27) {
      event.preventDefault();
      if (!event.repeat) {
        initialEvent = true;
        hide();
      }
    } else if (event.keyCode === 37 || event.keyCode === 39) {
      event.preventDefault();
      var index = Array.prototype.indexOf.call(buttons, document.activeElement);
      buttons[(index + (event.keyCode === 39 ? 1 : 2)) % 3].focus();
    }
  });
  if (!native) return;
  var launch = native.launchParams;
  if (launch && launch !== '{}') {
    initialEvent = true;
    show(launch);
  }
  var bridge = new PalmServiceBridge();
  var timeout = setTimeout(function () {
    bridge.cancel();
    hide();
  }, 4000);
  bridge.onservicecallback = function (raw) {
    clearTimeout(timeout);
    try {
      ready = JSON.parse(raw).returnValue === true;
    } catch (_) {
      ready = false;
    }
    if (ready) render();
    else hide();
  };
  bridge.call('luna://' + window.ribbonWindowId + '.service/ready', '{}');
})();
