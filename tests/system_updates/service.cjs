'use strict';
const assert = require('assert'),
  fs = require('fs'),
  vm = require('vm');
let handlers = {},
  calls = [];
const sandbox = {
  module: { exports: {} },
  exports: {},
  require(name) {
    if (name === 'webos-service')
      return function () {
        this.register = (n, fn) => (handlers[n] = fn);
      };
    if (name === 'child_process')
      return {
        execFile() {
          throw Error('not called');
        }
      };
    return require(name);
  },
  __dirname: '/fixed',
  process: { getuid: () => 0 },
  Buffer,
  Promise
};
let source;
try {
  source = fs.readFileSync(
    require('path').resolve(__dirname, '../../system-updater/service.js'),
    'utf8'
  );
} catch (e) {
  assert.fail('independent authorized service is missing');
}
vm.runInNewContext(source, sandbox);
let dispatch = sandbox.module.exports.createDispatch(async (m, p) => {
  calls.push({ m, p });
  return 'ok';
});
function caller(id) {
  return {
    ls2Message: {
      applicationID() {
        return id;
      }
    }
  };
}
(async () => {
  const tile = caller('io.github.razdva122.cytvinstaller');
  assert.equal(await dispatch(tile, 'status', { edition: 'root' }), 'ok');
  for (const method of ['reconcile', 'rollback']) {
    assert.equal(
      await dispatch(tile, method, {
        edition: 'no-root',
        transaction: 'f'.repeat(32)
      }),
      'ok'
    );
    for (const invalid of [
      {},
      { edition: 'root' },
      { edition: 'root', transaction: 'current' }
    ])
      await assert.rejects(() => dispatch(tile, method, invalid));
  }
  await assert.rejects(
    () => dispatch(tile, 'status', { edition: 'constructor' }),
    /edition/
  );
  for (const method of [
    'check',
    'install',
    'repair',
    'restoreProfile',
    'healthy'
  ])
    await assert.rejects(() => dispatch(tile, method, {}), /authorized/);
  calls.length = 0;
  const applied = 'system:' + 'a'.repeat(32) + ':1.2.3:install';
  assert.equal(
    await dispatch(caller('com.cleanyourtv.root.preview'), 'restoreProfile', {
      edition: 'root',
      applied
    }),
    'ok'
  );
  assert.equal(
    await dispatch(caller('com.cleanyourtv.root.preview'), 'restoreProfile', {
      edition: 'root',
      startup: true,
      applied
    }),
    'ok'
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.cleanyourtv.root.preview'), 'restoreProfile', {
        edition: 'root',
        startup: 1
      }),
    /request/
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.gathin.tvhome'), 'restoreProfile', {
        edition: 'root',
        applied,
        startup: true
      }),
    /authorized/
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.gathin.tvhome'), 'restoreProfile', {
        edition: 'no-root',
        applied: 'invalid'
      }),
    /request/
  );
  calls.length = 0;
  assert.equal(
    await dispatch(caller('com.gathin.tvhome 123'), 'install', {
      edition: 'no-root',
      release: 'v1.2.3',
      profile: {}
    }),
    'ok'
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.cleanyourtv.updater'), 'install', {
        edition: 'no-root',
        release: 'v1.2.3',
        profile: {}
      }),
    /authorized/
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.gathin.tvhome'), 'healthy', {
        edition: 'root',
        transaction: 'a'.repeat(32),
        version: '1.2.3'
      }),
    /authorized/
  );
  await assert.rejects(
    () => dispatch(caller('foreign'), 'status', {}),
    /authorized/
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.gathin.tvhome'), 'install', {
        edition: 'no-root',
        release: 'v1.2.3',
        profile: {},
        url: 'evil'
      }),
    /request/
  );
  assert.equal(
    await dispatch(caller('com.cleanyourtv.root.updater'), 'rollback', {}),
    'ok'
  );
  assert.equal(
    await dispatch(caller('com.gathin.tvhome'), 'repair', {
      edition: 'no-root',
      profile: {}
    }),
    'ok'
  );
  await assert.rejects(
    () =>
      dispatch(caller('com.cleanyourtv.root.updater'), 'repair', {
        edition: 'root',
        profile: {}
      }),
    /authorized/
  );
  assert.equal(Object.keys(handlers).length, 8);
  console.log('System updater authorization tests passed');
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
