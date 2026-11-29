(function (root, create) {
  if (typeof module === 'object' && module.exports) module.exports = create;
  else root.createRibbonHomeEntry = create;
})(this, function (host) {
  'use strict';
  var generation = 0;
  return function relaunch(params) {
    if (params && (params.preload || params.ribbonPreload)) return;
    var current = ++generation;
    // A bare Home relaunch is the only operation that can transfer focus.
    // Settings, recovery and startup launches must reach the normal CARD.
    if (!params || Object.keys(params).length || !host.eligible()) {
      host.activate();
      return;
    }
    host.context(function (content) {
      if (current !== generation) return;
      if (content !== true || !host.eligible()) {
        host.activate();
        return;
      }
      host.launch(function (accepted) {
        if (current === generation && !accepted) host.activate();
      });
    });
  };
});
