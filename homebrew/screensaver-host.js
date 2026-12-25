// Homebrew No-root only. Use Home's existing popup, never close it by app ID.
(function (root, doc) {
  'use strict';
  root.CYTVTwoPackage = true;
  var host;
  var system = root.webOSSystem || root.PalmSystem;
  function retire(close) {
    var old = host;
    if (!old) return;
    host = null;
    root.clearTimeout(old.timeout);
    if (old.frame && old.frame.parentNode)
      old.frame.parentNode.removeChild(old.frame);
    if (!close) return;
    if (system && typeof system.hide === 'function') system.hide();
    else root.close();
  }
  function mount(item) {
    if (item !== host) return;
    var frame = doc.createElement('iframe');
    item.frame = frame;
    frame.style.cssText =
      'position:fixed;left:0;top:0;width:100%;height:100%;visibility:visible;border:0;z-index:10001';
    frame.onload = function () {
      if (host !== item) return;
      frame.contentWindow.focus();
      frame.contentWindow.postMessage(
        {
          type: 'cytv-host-start',
          params: item.params,
          assets: root.CYTVHostAssets
        },
        '*'
      );
    };
    frame.src = 'screensaver-companion/files/index.html#cytv-host';
    doc.body.appendChild(frame);
  }
  root.addEventListener('message', function (e) {
    if (!host || !host.frame || e.source !== host.frame.contentWindow) return;
    if (e.data === 'cytv-host-closed') retire(true);
    else if (e.data === 'cytv-host-active') {
      root.clearTimeout(host.timeout);
      if (system && typeof system.activate === 'function') system.activate();
      host.frame.contentWindow.focus();
    }
  });
  root.CYTVScreenHost = {
    retire: retire,
    show: function (params) {
      retire(false);
      var item = (host = { params: params });
      item.timeout = root.setTimeout(function () {
        if (item === host) retire(true);
      }, 4000);
      if (doc.body) mount(item);
      else
        doc.addEventListener('DOMContentLoaded', function ready() {
          doc.removeEventListener('DOMContentLoaded', ready);
          mount(item);
        });
    }
  };
})(window, document);
