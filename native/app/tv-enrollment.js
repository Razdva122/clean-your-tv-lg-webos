'use strict';
module.exports = function (bus, root) {
  var storage = require('./state-permissions');
  var data = root + '/state';
  var vault = require('./pair-store')(bus, true);
  function legacy() {
    try {
      var existing = JSON.parse(storage.readConfiguration(data, 'key')).key;
      if (typeof existing !== 'string' || !existing) throw Error('invalid-key');
      return existing;
    } catch (e) {
      if (e.code === 'ENOENT') return null;
      throw e;
    }
  }
  function savedKey() {
    return vault.read().then(function (state) {
      return state.key;
    });
  }
  var io = {
    legacy: legacy,
    probe: async function () {
      await vault.credentialsReady();
      return (await vault.evidence()).canarySha256;
    },
    generation: function () {
      // An unwritable or already stopped installation can pair for manual use.
      try {
        return storage.stopGeneration(data, 'setup');
      } catch (_) {
        return null;
      }
    },
    read: vault.read,
    write: vault.write,
    pair: function () {
      return require('./pair-local')(
        null,
        function () {
          return true;
        },
        {
          manifest: {
            manifestVersion: 1,
            appVersion: '1.1',
            permissions: [
              'READ_APP_STATUS',
              'READ_RUNNING_APPS',
              'READ_POWER_STATE',
              'CONTROL_POWER',
              'READ_INSTALLED_APPS',
              'READ_INPUT_DEVICE_LIST'
            ]
          }
        }
      );
    }
  };
  function call(method, args) {
    return new Promise(function (resolve, reject) {
      var timer = setTimeout(function () {
        reject(Error('service-unavailable'));
      }, 8000);
      bus.call(
        'luna://com.local.nativehome.service/' + method,
        args,
        function (reply) {
          clearTimeout(timer);
          if (reply && reply.payload && reply.payload.returnValue === true)
            resolve(reply.payload);
          else reject(Error('service-unavailable'));
        }
      );
    });
  }
  return {
    run: async function (token) {
      var grant = await call('claimEnrollment', { token: token }),
        result;
      try {
        result = await require('./owner-pairing')(grant.method, io);
      } catch (e) {
        var reason = e && e.message;
        result = {
          error:
            [
              'pairing-declined',
              'pairing-timeout',
              'network-unavailable'
            ].indexOf(reason) >= 0
              ? reason
              : 'setup-unavailable'
        };
      }
      await call('finishEnrollment', Object.assign({ token: token }, result));
    },
    savedKey: savedKey,
    inventory: async function (options) {
      if (legacy()) return require('./app-inventory')(options);
      var ownKey = await savedKey();
      if (!ownKey) throw Error('missing-pairing');
      return require('./app-inventory')(
        Object.assign({}, options, {
          readKey: function () {
            return { key: ownKey };
          }
        })
      );
    }
  };
};
