// Home loads this after apps.js and SystemUpdates. The profile bootstrap
// still decides when Home can open.
(function () {
  'use strict';
  var connection = window.CYTVNoRootConnection;
  if (!connection) {
    try {
      connection = window.localStorage.getItem('tvhome.no-root-connection.v1');
    } catch (_) {}
  }
  if (connection !== 'root-ssh') return;

  var request = window.SystemUpdates.restoreStartupProfile('no-root', true);
  // A fast rejection may precede the bootstrap by several scripts. Observe it
  // now, but give the bootstrap the original promise, including its error.
  request.catch(function () {});
  window.NoRootInitialSystemProfile = request;
})();
