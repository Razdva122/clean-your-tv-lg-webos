const assert = require('node:assert/strict');
const create = require('../startup-input');
const appId = 'com.gathin.tvhome',
  entry = { appId, id: 'MVPD_IP-' + appId };
const ok = { returnValue: true },
  list = (...devices) => ({ ...ok, devices });
function scenario(initial = 'none') {
  let saved = initial;
  const calls = [],
    writes = [],
    results = [];
  const api = create(
    (method, payload, cb) => calls.push({ method, payload, cb }),
    () => saved,
    (v) => {
      writes.push(v);
      saved = v;
    },
    (phase) => results.push(phase)
  );
  function reply(method, value) {
    const c = calls.shift();
    assert.equal(c.method, method);
    assert.deepEqual(
      c.payload,
      method === 'getAllInputStatus'
        ? {}
        : method === 'addDevice'
          ? { appId, pigImage: '', mvpdIcon: '' }
          : { appId }
    );
    c.cb(value);
  }
  return {
    api,
    calls,
    results,
    writes,
    read: () => saved,
    inventory: (...items) => reply('getAllInputStatus', list(...items)),
    reply
  };
}
for (const devices of [
  [entry],
  [entry, entry],
  [{ id: entry.id, appId: 'other' }],
  [null],
  [{}]
]) {
  const s = scenario();
  s.api.set(true);
  s.inventory(...devices);
  s.api.set(false);
  assert.equal(s.calls.length, 0);
  assert.equal(s.read(), 'none');
}
for (const stop of ['before', 'pending', 'after']) {
  const s = scenario();
  s.api.set(true);
  if (stop === 'before') s.api.set(false);
  s.inventory();
  if (stop !== 'before') {
    assert.equal(s.read(), 'adding');
    if (stop === 'pending') s.api.set(false);
    s.reply('addDevice', ok);
    s.inventory(entry);
    if (stop === 'after') {
      assert.equal(s.read(), 'owned');
      s.api.set(false);
    }
    s.inventory(entry);
    assert.equal(s.read(), 'removing');
    s.reply('deleteDevice', ok);
    s.inventory();
  }
  assert.equal(s.read(), 'none');
  assert.equal(s.calls.length, 0);
}
for (const state of ['adding', 'removing', 'malformed']) {
  const s = scenario(state);
  s.api.set(false);
  if (s.calls.length) s.inventory(entry);
  assert.equal(s.calls.length, 0);
}
{
  const s = scenario();
  s.api.set(true);
  s.inventory();
  s.reply('addDevice', null);
  s.inventory(entry);
  s.api.set(false);
  if (s.calls.length) s.inventory(entry);
  assert.equal(s.calls.length, 0);
  assert.notEqual(s.read(), 'owned');
}
{
  const s = scenario('owned');
  s.api.set(false);
  s.inventory(entry);
  s.reply('deleteDevice', null);
  s.inventory();
  assert.equal(s.read(), 'none');
  s.api.set(true);
  s.inventory();
  s.reply('addDevice', ok);
  s.inventory(entry);
  assert.equal(s.read(), 'owned');
}
{
  const s = scenario('owned');
  s.api.set(false);
  s.inventory();
  assert.equal(s.read(), 'none');
  assert.equal(s.calls.length, 0);
}
console.log(
  'PASS two-package input ownership, interruption, stop, stale and uncertain replies'
);

{
  const s = scenario('owned');
  s.api.set(true);
  s.inventory(entry);
  assert.deepEqual(s.writes, ['owned']);
  assert.equal(s.calls.length, 0);
  assert.deepEqual(s.results, ['retained']);
}
