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
    host.context(function (content, session, source, liveCard, ribbonVisible) {
      if (current !== generation) return;
      if (content !== true || !host.eligible()) {
        if (!host.homeRequest || liveCard !== false) host.activate();
        return;
      }
      // A repeated Home keeps the displayed popup, including its editor and token.
      if (ribbonVisible === true) return;
      host.launch(
        function (shown) {
          if (current !== generation || shown) return;
          if (!host.homeRequest) return host.activate();
          host.context(
            function (live, owner, revision) {
              if (
                current === generation &&
                live &&
                session === owner &&
                Number.isSafeInteger(source) &&
                source >= 0 &&
                source === revision
              )
                host.activate();
            },
            params,
            true
          );
        },
        session,
        source,
        params
      );
    }, params);
  };
});
