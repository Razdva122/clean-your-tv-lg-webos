'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const screen = require('../app/manual-screen');
test('showing the screen or losing focus cannot enroll, and Stop never triggers activation', async () => {
  let fn,
    active = true,
    paired = 0;
  const sent = [],
    starts = [];
  const view = {
    onAction(f) {
      fn = f;
    },
    show(s) {
      sent.push(s);
    },
    active: () => active
  };
  const io = {
    probe: async () => ({ proof: 'a'.repeat(64) }),
    pair: async () => {
      paired++;
      return { generation: null };
    },
    finish: async (generation) => starts.push(generation),
    log() {}
  };
  await screen(view, io);
  assert.equal(paired, 0);
  assert.ok(sent.includes('ready'));
  active = false;
  await fn('pair');
  assert.equal(paired, 0);
  active = true;
  await fn('pair');
  assert.equal(paired, 1);
  assert.deepEqual(starts, [null]);
});
test('unavailable private storage cannot cause a pairing prompt', async () => {
  let fn,
    paired = 0;
  const sent = [];
  await screen(
    {
      onAction(f) {
        fn = f;
      },
      show(s) {
        sent.push(s);
      },
      active: () => true
    },
    {
      probe: async () => {
        throw Error('private-store');
      },
      pair() {
        paired++;
      },
      log() {}
    }
  );
  await fn('pair');
  assert.equal(paired, 0);
  assert.ok(sent.includes('unavailable'));
});
