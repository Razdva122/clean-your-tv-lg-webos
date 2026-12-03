// Only the isolated fixture can reach LS2. All original renderer call sites
// are bound to QAReadOnlyBridge by the QA packager.
(function (root) {
  'use strict';
  var own = 'luna://com.cleanyourtv.lab.singlehome.service/';
  var allowed = [own + 'ribbonPresentationContext', own + 'presentationDismissed', own + 'restoreProfile'];
  var nativeBridge = root.PalmServiceBridge;
  function Bridge() {}
  Bridge.prototype.call = function (uri) {
    var self = this;
    if (allowed.indexOf(uri) >= 0 && nativeBridge) {
      this.request = new nativeBridge();
      this.request.onservicecallback = function (raw) {
        if (typeof self.onservicecallback === 'function') self.onservicecallback(raw);
      };
      this.request.call(uri, '{}');
      return;
    }
    var reply = {returnValue: false, errorText: 'Unavailable in isolated Home'};
    if (uri === 'fixture://display/getSystemInfo') reply = {returnValue: true, UHD: false};
    if (uri === 'fixture://updates/restoreProfile') reply = {returnValue: true, result: null};
    setTimeout(function () {
      if (typeof self.onservicecallback === 'function') self.onservicecallback(JSON.stringify(reply));
    }, 0);
  };
  Bridge.prototype.cancel = function () { if (this.request) this.request.cancel(); };
  Object.defineProperty(root, 'QAReadOnlyBridge', {value: Bridge});
})(window);
