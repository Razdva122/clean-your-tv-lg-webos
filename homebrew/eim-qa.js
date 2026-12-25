'use strict';
// Private C3 test only. No caller-supplied app ID, no retries or last-input writes.
module.exports = function register(call, enabled, report) {
  var appId = 'com.gathin.tvhome';
  function inventory(done) {
    call('getAllInputStatus', {}, function (reply) {
      if (
        !reply ||
        reply.returnValue !== true ||
        !Array.isArray(reply.devices) ||
        reply.devices.some(function (d) {
          return !d || typeof d !== 'object' || (!d.id && !d.appId);
        })
      )
        return done('unknown');
      var matches = reply.devices.filter(function (d) {
        return d.appId === appId || d.id === 'MVPD_IP-' + appId;
      });
      if (!matches.length) return done('absent');
      done(
        matches.length === 1 &&
          matches[0].appId === appId &&
          matches[0].id === 'MVPD_IP-' + appId
          ? 'present'
          : 'unknown'
      );
    });
  }
  inventory(function (before) {
    if (before !== 'absent') return report(before);
    if (!enabled()) return report('cancelled');
    report('submitted');
    call(
      'addDevice',
      { appId: appId, pigImage: '', mvpdIcon: '' },
      function (reply) {
        inventory(function (after) {
          if (reply && reply.returnValue === true && after === 'present')
            return report('added');
          report(
            reply && reply.returnValue === false && after === 'absent'
              ? 'rejected'
              : 'unconfirmed'
          );
        });
      }
    );
  });
};
module.exports.once = function (data, enabled, log) {
  if (!enabled()) return;
  try {
    require('fs').writeFileSync(data + '/eim-qa-018', 'claimed', {
      flag: 'wx',
      mode: 384
    });
  } catch (e) {
    log({
      event: 'eim-qa',
      phase: e.code === 'EEXIST' ? 'already-run' : 'storage-failed'
    });
    return;
  }
  function call(method, payload, done) {
    var args = [
      '-n',
      '1',
      'luna://com.webos.service.eim/' + method,
      JSON.stringify(payload)
    ];
    require('child_process').execFile(
      '/usr/bin/luna-send-pub',
      args,
      { timeout: 4000, maxBuffer: 131072 },
      function (err, stdout) {
        var reply = null;
        if (!err)
          try {
            reply = JSON.parse(stdout);
          } catch (ignore) {}
        log({
          event: 'eim-qa',
          phase: method,
          ok: !!(reply && reply.returnValue === true),
          code:
            reply && typeof reply.errorCode === 'number'
              ? reply.errorCode
              : null,
          transport: err ? 'error' : reply ? 'reply' : 'invalid'
        });
        done(reply);
      }
    );
  }
  module.exports(call, enabled, function (phase) {
    log({ event: 'eim-qa', phase: phase });
  });
};
