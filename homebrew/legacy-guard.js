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
module.exports.run = function (start, manualLanguage) {
  function call(uri, args, done) {
    require('child_process').execFile(
      '/usr/bin/luna-send-pub',
      ['-n', '1', 'luna://' + uri, JSON.stringify(args)],
      {
        timeout: 2500,
        maxBuffer:
          uri === 'com.webos.applicationManager/listApps' ? 1048576 : 131072
      },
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
    if (ok) return start();
    if (!manualLanguage) return process.exit(1);
    // Home has already dismissed its panel. Only an explicit pairing action
    // should display a failure, never an unattended boot or controller start.
    call(
      'com.webos.notification/createToast',
      {
        message:
          manualLanguage === 'ru'
            ? 'Сопряжение остановлено. Не удалось подтвердить, что прежний Home Helper отключён.'
            : 'Pairing stopped. Could not confirm that the previous Home Helper is disabled.'
      },
      function () {
        process.exit(1);
      }
    );
  });
};
