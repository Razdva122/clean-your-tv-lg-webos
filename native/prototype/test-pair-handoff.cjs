'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const register = require('../service/pair-handoff');
test('only an authorized tile can start a probe and only the native Helper can finish it', async () => {
  const handlers = {},
    launches = [];
  register({
    register: (m, f) => {
      handlers[m] = f;
    },
    call: (uri, args, cb) => {
      launches.push(args);
      cb({ payload: { returnValue: true } });
    }
  });
  const call = (method, id, payload) =>
    new Promise((resolve) =>
      handlers[method]({
        ls2Message: { applicationID: () => id },
        payload,
        respond: resolve
      })
    );
  const tile = 'io.github.razdva122.cytvdesktopsetup',
    native = 'com.local.nativehome';
  assert.equal(
    (await call('pairWithTV', 'other', { confirm: true })).returnValue,
    false
  );
  assert.equal(
    (await call('pairWithTV', tile, { confirm: true, key: 'x' })).returnValue,
    false
  );
  const result = call('pairingProbe', tile, {});
  const token = launches[0].params.nativeHomeEnrollment;
  assert.equal(
    (await call('claimEnrollment', 'other', { token })).returnValue,
    false
  );
  assert.equal(
    (await call('claimEnrollment', native, { token: '0'.repeat(32) }))
      .returnValue,
    false
  );
  assert.deepEqual(await call('claimEnrollment', native, { token }), {
    returnValue: true,
    method: 'pairingProbe'
  });
  assert.equal(
    (await call('claimEnrollment', native, { token })).returnValue,
    false
  );
  assert.equal(
    (await call('finishEnrollment', native, { token, proof: 'x', key: 'x' }))
      .returnValue,
    false
  );
  const proof = 'a'.repeat(64);
  assert.equal(
    (await call('finishEnrollment', native, { token, proof })).returnValue,
    true
  );
  assert.deepEqual(await result, { returnValue: true, proof });
});
