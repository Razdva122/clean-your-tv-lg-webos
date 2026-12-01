// Only the single-tile No-root Home loads this, immediately after apps.js and
// SystemUpdates. The normal profile bootstrap still decides when Home can open.
(function () {
  'use strict';
  var connection = window.CYTVNoRootConnection;
  if (!connection) {
    try {
      connection = window.localStorage.getItem('tvhome.no-root-connection.v1');
    } catch (_) {}
  }
  if (connection !== 'root-ssh') return;

  var updates = window.SystemUpdates;
  var rpc = updates.rpc;
  var request = rpc('restoreProfile', { edition: 'no-root' });
  // A fast rejection may precede the bootstrap by several scripts. Observe it
  // now, but give the bootstrap the original promise, including its error.
  request.catch(function () {});
  updates.rpc = function (method, payload) {
    if (
      method === 'restoreProfile' &&
      payload &&
      payload.edition === 'no-root'
    ) {
      updates.rpc = rpc;
      return request;
    }
    return rpc(method, payload);
  };
})();
