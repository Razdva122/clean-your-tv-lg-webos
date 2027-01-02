'use strict';
// Only the standalone two-package Helper owns this receipt. An existing
// desktop registration (same app ID) must never be adopted on discovery.
module.exports = function create(call, read, save, report, stillEnabled) {
  var appId = 'com.gathin.tvhome',
    busy = false,
    wanted = null,
    waiters = [];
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
  function reconcile(enable) {
    busy = true;
    function finish(result) {
      report(result);
      busy = false;
      if (enable !== wanted) return reconcile(wanted);
      waiters.splice(0).forEach(function (f) {
        f();
      });
    }
    function store(value) {
      try {
        save(value);
        return true;
      } catch (e) {
        finish('storage-error');
        return false;
      }
    }
    var state;
    try {
      state = read();
    } catch (e) {
      return finish('storage-error');
    }
    if (['none', 'owned', 'adding', 'removing'].indexOf(state) < 0)
      return finish('invalid-receipt');
    if (!enable && state === 'none') return finish('inactive');
    inventory(function (before) {
      if (enable !== wanted) return finish('superseded');
      if (before === 'unknown') return finish('unavailable');
      // A crash or lost response cannot authorize adoption or blind replay.
      if (state === 'adding' || state === 'removing') {
        if (state === 'removing' && before === 'absent' && !store('none'))
          return;
        return finish(
          state === 'removing' && before === 'absent' ? 'removed' : 'uncertain'
        );
      }
      if (before === 'present' && state !== 'owned')
        return finish('pre-existing');
      if (enable && before === 'present') {
        // webOS may widen the receipt on reboot. Re-publish through the
        // Helper's checked 0600 writer only after matching owned + live input.
        if (store('owned')) finish('retained');
        return;
      }
      if (!enable && before === 'absent') {
        if (store('none')) finish('absent');
        return;
      }
      if (enable && stillEnabled && !stillEnabled()) return finish('cancelled');
      if (!store(enable ? 'adding' : 'removing')) return;
      call(
        enable ? 'addDevice' : 'deleteDevice',
        enable
          ? { appId: appId, pigImage: '', mvpdIcon: '' }
          : { appId: appId },
        function (reply) {
          inventory(function (after) {
            if (!enable && after === 'absent') {
              if (store('none')) finish('removed');
            } else if (
              enable &&
              reply &&
              reply.returnValue === true &&
              after === 'present'
            ) {
              if (store('owned')) finish('registered');
            } else if (
              reply &&
              reply.returnValue === false &&
              after === before
            ) {
              if (store(enable ? 'none' : 'owned')) finish('rejected');
            } else finish('uncertain');
          });
        }
      );
    });
  }
  return {
    set: function (enabled) {
      if (wanted === enabled) return;
      wanted = enabled;
      if (!busy) reconcile(enabled);
    },
    drain: function (done) {
      if (!busy) return done();
      waiters.push(done);
    }
  };
};
module.exports.open = function (storage, data, log, stillEnabled) {
  function report(phase) {
    log({ event: 'startup-input', phase: phase });
  }
  function call(method, payload, done) {
    var args = [
      '-n',
      '1',
      'luna://com.webos.service.eim/' + method,
      JSON.stringify(payload)
    ];
    try {
      require('child_process').execFile(
        '/usr/bin/luna-send-pub',
        args,
        { timeout: 1200, maxBuffer: 131072 },
        function (err, stdout) {
          var reply = null;
          if (!err)
            try {
              reply = JSON.parse(stdout);
            } catch (ignore) {}
          done(reply);
        }
      );
    } catch (e) {
      done(null);
    }
  }
  return module.exports(
    call,
    function () {
      try {
        return storage.readRecord(data, 'startup-input');
      } catch (e) {
        if (e.code === 'ENOENT') return 'none';
        throw e;
      }
    },
    function (value) {
      storage.atomicRecord(data, 'startup-input', value);
    },
    report,
    stillEnabled
  );
};
