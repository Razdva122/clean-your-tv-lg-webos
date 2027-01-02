'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
function setup() {
  const calls = [],
    timers = new Set(),
    notices = [];
  let serial = 0;
  const window = {
    HomeI18n: { t: (s) => s },
    ThemeManager: { current: () => ({ id: 'builtin:ribbon' }) },
    crypto: { getRandomValues() {} },
    splitToken: () => String(++serial)
  };
  vm.runInNewContext(
    fs.readFileSync(require.resolve('./split-availability.js'), 'utf8'),
    {
      window,
      document: { hidden: false },
      setTimeout(fn) {
        timers.add(fn);
        return fn;
      },
      clearTimeout(fn) {
        timers.delete(fn);
      }
    }
  );
  window.installSplitAvailability(
    (uri, args, reply) => calls.push({ uri, args, reply }),
    '1.0.0',
    'Overlay',
    (s) => notices.push(s)
  );
  return { api: window.SplitAvailability, calls, notices, timers };
}
test('saved Ribbon coalesces refresh and retries a lost reply once with a fresh nonce', async () => {
  const { api, calls, notices, timers } = setup();
  let done = 0;
  const refresh = () => api.refresh(() => done++);
  refresh();
  refresh();
  assert.equal(calls.length, 1);
  calls.shift().reply({ returnValue: false, errorCode: -1 });
  const first = calls.shift();
  first.reply({ returnValue: true });
  const fire = Array.from(timers)[0];
  timers.delete(fire);
  fire();
  const second = calls.shift();
  assert.notEqual(
    first.args.params.ribbonProbe,
    second.args.params.ribbonProbe
  );
  const respond = (x) =>
    api.receive({
      ribbonProbeReply: x.args.params.ribbonProbe,
      id: x.args.id,
      version: '1.0.0',
      defaultWindowType: 'overlay',
      transparent: true
    });
  respond(first);
  assert.notEqual(api.available(), true);
  respond(second);
  await new Promise(setImmediate);
  assert.equal(api.available(), true);
  assert.equal(done, 1);
  assert.equal(timers.size, 0);
  assert.equal(notices.length, 0);
});
test('explicit absence never launches a probe', async () => {
  const { api, calls, notices } = setup();
  api.refresh(() => {});
  calls.shift().reply({ returnValue: false, errorCode: 1 });
  await new Promise(setImmediate);
  assert.equal(api.available(), false);
  assert.equal(notices.length, 1);
  assert.equal(calls.length, 0);
});
test('a second timeout stops probing and a late first refusal cannot cancel the retry', async () => {
  const { api, calls, notices, timers } = setup();
  api.refresh(() => {});
  calls.shift().reply({ returnValue: false, errorCode: -1 });
  const first = calls.shift();
  function timeout() {
    const fire = Array.from(timers)[0];
    timers.delete(fire);
    fire();
  }
  timeout();
  const second = calls.shift();
  first.reply({ returnValue: false });
  assert.equal(api.available(), null);
  assert.ok(second.args.params.ribbonProbe);
  timeout();
  await new Promise(setImmediate);
  assert.equal(api.available(), false);
  assert.equal(calls.length, 0);
  assert.equal(notices.length, 1);
});
