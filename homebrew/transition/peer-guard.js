// A clean installation must never take over from a previous standalone Helper.
const desktopGuard = module.exports;
module.exports = function guard(call, done) {
  desktopGuard(call, function (ok) {
    if (!ok) return done(false);
    call(
      'com.webos.applicationManager/getAppLoadStatus',
      { appId: 'io.github.razdva122.cytvhelper' },
      function (r) {
        done(
          !!(r && r.returnValue === true && !r.errorCode && r.exist === false)
        );
      }
    );
  });
};
module.exports.run = desktopGuard.run;
