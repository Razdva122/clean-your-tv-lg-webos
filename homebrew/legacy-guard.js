'use strict';
// During a migration the previous Helper remains installed for rollback.
// The service can see its own disabled state even when its jail hides the app latch.
module.exports = function check(call, done) {
  var legacy = 'com.local.nativehome';
  call(
    'com.webos.applicationManager/getAppLoadStatus',
    { appId: legacy },
    function (r) {
      if (!r || r.returnValue !== true || typeof r.exist !== 'boolean')
        return done(false);
      if (!r.exist) return done(true);
      call(legacy + '.service/status', {}, function (s) {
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
};
module.exports.run = function (start) {
  function call(uri, args, done) {
    require('child_process').execFile(
      '/usr/bin/luna-send-pub',
      ['-n', '1', 'luna://' + uri, JSON.stringify(args)],
      { timeout: 2500, maxBuffer: 131072 },
      function (err, raw) {
        var result = null;
        if (!err)
          try {
            result = JSON.parse(raw);
          } catch (ignore) {}
        done(result);
      }
    );
  }
  module.exports(call, function (ok) {
    if (ok) start();
    else process.exit(1);
  });
};
