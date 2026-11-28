'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const perform = require('../app/owner-pairing');
function fixture() {
  let key = null,
    generation = 'I' + 'a'.repeat(32);
  const io = {
    legacy: () => null,
    generation: () => generation,
    probe: async () => 'a'.repeat(64),
    read: async () => ({ key }),
    write: async (s) => {
      key = s.key;
    },
    pair: async () => ({ key: 'fixture-only' })
  };
  return {
    io,
    call: () => perform('pairWithTV', io),
    stop: () => {
      generation = 'S' + 'b'.repeat(32);
    },
    key: () => key
  };
}
test('probe is non-secret and first enrollment requests start once', async () => {
  const f = fixture();
  assert.deepEqual(await perform('pairingProbe', f.io), {
    proof: 'a'.repeat(64)
  });
  assert.equal(f.key(), null);
  assert.deepEqual(await f.call(), { generation: 'I' + 'a'.repeat(32) });
  f.stop();
  assert.deepEqual(await f.call(), { generation: null });
});
test('desktop credentials survive and a concurrent Stop suppresses activation', async () => {
  const f = fixture();
  f.io.legacy = () => 'existing';
  f.io.pair = () => {
    throw Error('unexpected');
  };
  assert.deepEqual(await f.call(), { generation: null });
  assert.equal(f.key(), null);
  f.io.legacy = () => null;
  f.io.pair = async () => {
    throw Error('pairing-declined');
  };
  await assert.rejects(f.call(), /pairing-declined/);
  assert.equal(f.key(), null);
  f.io.pair = async () => {
    f.stop();
    return { key: 'second' };
  };
  assert.deepEqual(await f.call(), { generation: null });
});
