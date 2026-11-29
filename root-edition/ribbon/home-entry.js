(function (root, create) {
  if (typeof module === 'object' && module.exports) module.exports = create;
  else root.createRibbonHomeEntry = create;
})(this, function (host) {
  'use strict';
  var generation = 0;
  return function relaunch(params) {
    if (params && (params.preload || params.ribbonPreload)) return;
    var current = ++generation;
    var keys = params && Object.keys(params);
    var systemHome =
      keys &&
      keys.length === 2 &&
      params.launchType === 'homeKey' &&
      params.activateType === 'home';
    var usePopup = host.homeRequest
      ? host.homeRequest(params)
      : keys && (!keys.length || systemHome);
    if (!usePopup || !host.eligible()) {
      host.activate();
      return;
    }
    host.context(function (content, session) {
      if (current !== generation) return;
      if (content !== true || !host.eligible()) {
        host.activate();
        return;
      }
      host.launch(function (accepted) {
        if (current === generation && !accepted) host.activate();
      }, session);
    }, params);
  };
});
