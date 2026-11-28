'use strict';
var nativeApp = 'com.local.nativehome';
var tiles = ['io.github.razdva122.cytvdesktopsetup', 'com.gathin.tvhome'];
var errors = [
  'pairing-declined',
  'pairing-timeout',
  'network-unavailable',
  'setup-unavailable'
];
function sender(m) {
  if (typeof m.sender === 'string' && m.sender) return m.sender.split(' ')[0];
  try {
    return m.ls2Message.applicationID().split(' ')[0];
  } catch (_) {
    return '';
  }
}
function exact(args, fields) {
  return (
    args &&
    typeof args === 'object' &&
    !Array.isArray(args) &&
    Object.keys(args).sort().join(',') === fields
  );
}
module.exports = function (bus) {
  var pending = null;
  function fail(m, code) {
    m.respond({ returnValue: false, errorCode: code });
  }
  function finish(job, result) {
    if (pending !== job) return;
    clearTimeout(job.timer);
    pending = null;
    job.message.respond(result);
  }
  ['pairingProbe', 'pairWithTV'].forEach(function (method) {
    bus.register(method, function (m) {
      if (tiles.indexOf(sender(m)) < 0) return fail(m, 'denied');
      if (
        method === 'pairWithTV'
          ? !exact(m.payload, 'confirm') || m.payload.confirm !== true
          : !exact(m.payload, '')
      )
        return fail(m, 'invalid-request');
      if (pending) return fail(m, 'busy');
      var job = {
        message: m,
        method: method,
        token: require('crypto').randomBytes(16).toString('hex'),
        claimed: false
      };
      pending = job;
      job.timer = setTimeout(
        function () {
          finish(job, { returnValue: false, errorCode: 'helper-unavailable' });
        },
        method === 'pairingProbe' ? 12000 : 85000
      );
      try {
        bus.call(
          'luna://com.webos.applicationManager/launch',
          { id: nativeApp, params: { nativeHomeEnrollment: job.token } },
          function (r) {
            if (!r || !r.payload || r.payload.returnValue !== true)
              finish(job, {
                returnValue: false,
                errorCode: 'helper-unavailable'
              });
          }
        );
      } catch (_) {
        finish(job, { returnValue: false, errorCode: 'helper-unavailable' });
      }
    });
  });
  bus.register('claimEnrollment', function (m) {
    if (
      sender(m) !== nativeApp ||
      !exact(m.payload, 'token') ||
      !pending ||
      pending.claimed ||
      m.payload.token !== pending.token
    )
      return fail(m, 'denied');
    pending.claimed = true;
    m.respond({ returnValue: true, method: pending.method });
  });
  bus.register('finishEnrollment', function (m) {
    var p = m.payload,
      job = pending;
    if (
      sender(m) !== nativeApp ||
      !job ||
      !job.claimed ||
      !p ||
      p.token !== job.token
    )
      return fail(m, 'denied');
    var result;
    if (exact(p, 'error,token') && errors.indexOf(p.error) >= 0)
      result = { returnValue: false, errorCode: p.error };
    else if (
      job.method === 'pairingProbe' &&
      exact(p, 'proof,token') &&
      typeof p.proof === 'string' &&
      /^[a-f0-9]{64}$/.test(p.proof)
    )
      result = { returnValue: true, proof: p.proof };
    else if (
      job.method === 'pairWithTV' &&
      exact(p, 'generation,token') &&
      (p.generation === null ||
        (typeof p.generation === 'string' &&
          /^I[a-f0-9]{32}$/.test(p.generation)))
    )
      result = { returnValue: true, paired: true, startRequested: false };
    else return fail(m, 'invalid-request');
    m.respond({ returnValue: true });
    if (!p.generation) return finish(job, result);
    // The existing controller checks this generation again before activation.
    bus.call(
      'luna://com.webos.applicationManager/launch',
      { id: nativeApp, params: { nativeHomeSetup: p.generation } },
      function (r) {
        result.startRequested = !!(
          r &&
          r.payload &&
          r.payload.returnValue === true
        );
        finish(job, result);
      }
    );
  });
};
