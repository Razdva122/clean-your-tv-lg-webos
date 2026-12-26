'use strict';
module.exports = function (bus, root) {
  var storage = require('./state-permissions');
  var data = root + '/state';
  var vault = require('./pair-store')(bus, true);
  function legacy() {
    try {
      var config = JSON.parse(storage.readConfiguration(data, 'key'));
      if (storage.isLocal(config)) return config;
      var existing = config.key;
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
    pair: function (current) {
      return require('./pair-local')(null, current, {
        manifest: {
          manifestVersion: 1,
          appVersion: '1.1',
          permissions: [
            'READ_APP_STATUS',
            'READ_RUNNING_APPS',
            'READ_POWER_STATE',
            'CONTROL_POWER',
            'READ_INSTALLED_APPS',
            'READ_INPUT_DEVICE_LIST',
            'CONTROL_INPUT_MEDIA_PLAYBACK'
          ]
        }
      });
    }
  };
  return {
    perform: function (method, current) {
      return require('./owner-pairing')(method, io, current);
    },
    savedKey: savedKey,
    inventory: async function (options) {
      var config = legacy();
      if (storage.isLocal(config))
        return require('./local-data').inventory(bus, options || {});
      if (config) return require('./app-inventory')(options);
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
