'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const install = require('../desktop-setup/install.js');

function fixture() {
  const components = ['home', 'helper', 'screensaver'].map((id) => ({
    id,
    hash: 'digest-' + id
  }));
  const present = new Set();
  const journal = new Map();
  const calls = [];
  const api = {
    exists: async (id) => present.has(id),
    get: (c) => journal.get(c.id + c.hash),
    set: (c, status) => journal.set(c.id + c.hash, status),
    install: async (c) => {
      calls.push(c.id);
      present.add(c.id);
    },
    progress: () => {}
  };
  return {
    components,
    present,
    journal,
    calls,
    api,
    run: () => install(components, api)
  };
}
test('installs pinned components once and retains confirmed progress', async () => {
  const f = fixture();
  await f.run();
  await f.run();
  assert.deepEqual(f.calls, ['home', 'helper', 'screensaver']);
});
test('pre-existing components block all writes on a fresh install', async () => {
  const f = fixture();
  f.present.add('screensaver');
  await assert.rejects(f.run(), /existing/);
  assert.deepEqual(f.calls, []);
});
test('a lost install reply is never replayed on reopen', async () => {
  const f = fixture();
  f.api.install = async (c) => {
    f.calls.push(c.id);
    throw Error('unknown');
  };
  await assert.rejects(f.run(), /unknown/);
  await assert.rejects(f.run(), /unconfirmed/);
  assert.deepEqual(f.calls, ['home']);
});
test('denied install stops; a new explicit attempt can retry definitive denial', async () => {
  const f = fixture();
  f.api.install = async () => {
    throw Error('denied');
  };
  await assert.rejects(f.run(), /denied/);
  assert.equal(f.api.get(f.components[0]), 'denied');
  f.api.install = async (c) => {
    f.calls.push(c.id);
    f.present.add(c.id);
  };
  await f.run();
  assert.equal(f.calls.length, 3);
});
