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
    startController: async (generation) => starts.push(generation),
    openHome: async () => starts.push(null),
    finish() {},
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
test('first eligible pairing hands presentation to the controller; re-pair opens only Home', async () => {
  const calls = [];
  const token = 'I' + 'b'.repeat(32);
  let generation = token,
    action;
  await screen(
    {
      active: () => true,
      show() {},
      onAction(f) {
        action = f;
      }
    },
    {
      log() {},
      probe: async () => ({}),
      pair: async () => ({ generation }),
      startController: async (id) => calls.push(['start', id]),
      openHome: async () => calls.push(['home']),
      finish: () => calls.push(['close'])
    }
  );
  await action('pair');
  assert.deepEqual(calls, [['start', token], ['close']]);
  generation = null;
  await action('pair');
  assert.deepEqual(calls.slice(2), [['home'], ['close']]);
});
