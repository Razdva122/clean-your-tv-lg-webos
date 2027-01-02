// A clean installation must never take over from a previous standalone Helper.
const desktopGuard = module.exports;
module.exports = function guard(call, done) {
  const presence = 'com.webos.applicationManager/getAppLoadStatus';
  let inventory;
  // Older SAM versions lack getAppLoadStatus. Reuse one unfiltered response
  // for both identities and retain the desktop Helper's stopped-state check.
  function query(uri, args, reply) {
    if (uri !== presence) return call(uri, args, reply);
    function answer() {
      reply({ returnValue: true, exist: inventory.indexOf(args.appId) !== -1 });
    }
    if (inventory) return answer();
    call(uri, args, function (r) {
      if (
        !r ||
        r.returnValue !== false ||
        (r.errorCode !== undefined && r.errorCode !== -1) ||
        [
          'Unknown method',
          'Unknown method getAppLoadStatus',
          'Unknown method "getAppLoadStatus" for category "/"'
        ].indexOf(r.errorText) < 0
      )
        return reply(r);
      call('com.webos.applicationManager/listApps', {}, function (list) {
        if (
          !list ||
          list.returnValue !== true ||
          list.errorCode ||
          list.more ||
          list.next ||
          !Array.isArray(list.apps) ||
          !list.apps.every(function (app) {
            return (
              app &&
              typeof app.id === 'string' &&
              app.id &&
              app.id.trim() === app.id
            );
          })
        )
          return reply(null);
        inventory = list.apps.map(function (app) {
          return app.id;
        });
        // Reject empty or restricted views missing the installed pair or stock Home.
        if (
          inventory.indexOf('click.cytv.home') < 0 ||
          inventory.indexOf('click.cytv.helper') < 0 ||
          inventory.indexOf('com.webos.app.home') < 0
        )
          return reply(null);
        answer();
      });
    });
  }
  desktopGuard(query, function (ok) {
    if (!ok) return done(false);
    query(presence, { appId: 'io.github.razdva122.cytvhelper' }, function (r) {
      done(
        !!(r && r.returnValue === true && !r.errorCode && r.exist === false)
      );
    });
  });
};
module.exports.run = desktopGuard.run;
