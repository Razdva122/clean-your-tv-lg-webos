const desktopGuard = module.exports;
module.exports = function guard(call, done) {
  desktopGuard(call, function (ok) {
    if (!ok) return done(false);
    call(
      'com.webos.applicationManager/getAppLoadStatus',
      { appId: peerId },
      function (r) {
        if (!r || r.returnValue !== true || typeof r.exist !== 'boolean')
          return done(false);
        if (!r.exist) return done(true);
        call(peerId + '.service/status', {}, function (s) {
          done(
            !!(
              s &&
              s.returnValue === true &&
              (s.running === false || s.running === null) &&
              s.state &&
              s.state.enabled === false
            )
          );
        });
      }
    );
  });
};
// The entry point calls .run(), which resolves module.exports at call time.
module.exports.run = desktopGuard.run;
