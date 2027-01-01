'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const route = require('../split-route');

test('only the authorized Home can persist the boolean Helper preference', () => {
  let handler, raw;
  const store = {
    atomicRecord(dir, field, bytes) {
      assert.equal(dir, 'channel');
      assert.equal(field, 'split-route-request');
      raw = bytes;
      return true;
    },
    readChannelRecord(dir, field) {
      assert.equal(dir, 'channel');
      assert.equal(field, 'split-route-request');
      return raw;
    }
  };
  route.register(
    {
      register(method, fn) {
        assert.equal(method, 'setSplitRoute');
        handler = fn;
      }
    },
    store,
    'channel',
    (m, id) => m.caller === id
  );
  function send(caller, payload) {
    let result;
    handler({
      caller,
      payload,
      respond(reply) {
        result = reply.returnValue;
      }
    });
    return result;
  }
  const card = 'com.gathin.tvhome';
  assert.equal(send('other', { ribbon: true }), false);
  assert.equal(send(card, { ribbon: true, id: 'external' }), false);
  assert.equal(send(card, { ribbon: 1 }), false);
  assert.equal(route.ribbon(store, 'channel'), false);
  assert.equal(send(card, { ribbon: true }), true);
  assert.equal(route.ribbon(store, 'channel'), true);
  assert.equal(send(card, { ribbon: false }), true);
  assert.equal(route.ribbon(store, 'channel'), false);
  for (raw of [
    'invalid',
    '{"schema":1,"ribbon":true,"id":"external"}',
    '{"schema":2,"ribbon":true}'
  ])
    assert.equal(route.ribbon(store, 'channel'), false);
});

test('startup, wake and recovery stay on CARD. Only a live Home key may launch the strip', () => {
  const card = 'com.gathin.tvhome',
    overlay = 'click.cytv.overlay';
  function run(reason, stored, reply = [true, true], stopped = false) {
    const launches = [],
      params = { request: 1 };
    let live = stopped !== 'before',
      done = 0;
    route.dispatch(
      reason,
      {
        readChannelRecord() {
          return JSON.stringify({ schema: 1, ribbon: stored });
        }
      },
      'channel',
      () => live,
      (id, callback, p, timeout) => {
        assert.equal(p, params);
        assert.equal(timeout, 15000);
        launches.push(id);
        if (stopped) live = false;
        callback(...reply);
      },
      () => done++,
      params,
      15000
    );
    assert.equal(done, 1);
    return launches;
  }
  for (const reason of ['startup', 'wake', 'return'])
    assert.deepEqual(run(reason, true), [card]);
  assert.deepEqual(run('home', false), [card]);
  assert.deepEqual(run('home', true), [overlay]);
  assert.deepEqual(run('home', true, [false, true], 'before'), []);
  assert.deepEqual(run('home', true, [false, true]), [overlay, card]);
  assert.deepEqual(run('home', true, [false, false]), [overlay]);
  assert.deepEqual(run('home', true, [false, true], true), [overlay]);
});

test('coalesce accepted theme changes and preserve the route through previews', () => {
  const timers = new Set();
  const events = {},
    calls = [];
  let theme = { id: 'builtin:classic', trial: false };
  const window = {
    RootLauncherRendered: false,
    ThemeManager: { current: () => theme }
  };
  vm.runInNewContext(
    fs.readFileSync('root-edition/ribbon/helper-routing.js', 'utf8'),
    {
      window,
      setTimeout(fn) {
        timers.add(fn);
        return fn;
      },
      clearTimeout(fn) {
        timers.delete(fn);
      },
      document: {
        addEventListener(key, fn) {
          events[key] = fn;
        }
      }
    }
  );
  window.installSplitRouting((uri, p, done) => {
    assert.equal(uri, 'luna://com.gathin.tvhome.renewal/setSplitRoute');
    calls.push({ ribbon: p.ribbon, done });
  });
  const update = events['home-theme-change'];
  update();
  assert.equal(calls.length, 0);
  window.RootLauncherRendered = true;
  events['ribbon-rendered']();
  theme = { id: 'builtin:ribbon', trial: true };
  update();
  assert.deepEqual(
    calls.map((c) => c.ribbon),
    [false]
  );
  theme.trial = false;
  update();
  calls[0].done({ returnValue: true });
  assert.deepEqual(
    calls.map((c) => c.ribbon),
    [false, true]
  );
  calls[1].done({ returnValue: false });
  assert.equal(timers.size, 1);
  window.SplitRouting.relaunch();
  assert.equal(timers.size, 0);
  assert.deepEqual(
    calls.map((c) => c.ribbon),
    [false, true, true]
  );
  calls[2].done({ returnValue: true });
  update();
  assert.equal(calls.length, 3);
  theme.id = 'builtin:classic';
  update();
  calls[3].done({ bridgeTimeout: true });
  for (let i = 0; i < 3; i++) {
    assert.equal(timers.size, 1);
    [...timers][0]();
    assert.equal(calls[4 + i].ribbon, false);
    calls[4 + i].done({ returnValue: false });
  }
  assert.equal(timers.size, 0);
  assert.equal(calls.length, 7);
});
