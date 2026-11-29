const assert = require('node:assert/strict');
const create = require('./home-entry.js');

function setup() {
  const calls = [];
  const context = [];
  const launches = [];
  const state = { ribbon: true, ready: true };
  const entry = create({
    eligible: () => state.ribbon && state.ready,
    context: (cb) => context.push(cb),
    launch: (cb) => {
      calls.push('popup');
      launches.push(cb);
    },
    activate: () => calls.push('card')
  });
  return { entry, calls, context, launches, state };
}
for (const params of [{}, { launchType: 'homeKey', activateType: 'home' }]) {
  const t = setup();
  t.entry(params);
  assert.equal(t.context.length, 1);
  t.context.shift()(true);
  t.launches.shift()(true);
  assert.deepEqual(t.calls, ['popup']);
}
for (const detail of [
  { showSettings: true },
  { reason: 'startup' },
  { arbitrary: true },
  { launchType: 'homeKey' },
  { launchType: 'homeKey', activateType: 'startup' },
  { launchType: 'homeKey', activateType: 'home', showSettings: true }
]) {
  const t = setup();
  t.entry(detail);
  assert.deepEqual(t.calls, ['card']);
}
for (const field of ['ribbon', 'ready']) {
  const t = setup();
  t.state[field] = false;
  t.entry({});
  assert.deepEqual(t.calls, ['card']);
}
for (const result of [false, null]) {
  const t = setup();
  t.entry({});
  t.context.shift()(result);
  assert.deepEqual(t.calls, ['card']);
}
{
  const t = setup();
  t.entry({});
  t.context.shift()(true);
  t.launches.shift()(false);
  assert.deepEqual(t.calls, ['popup', 'card']);
}
{
  const t = setup();
  t.entry({});
  t.entry({ showSettings: true });
  t.context.shift()(true);
  assert.deepEqual(t.calls, ['card']);
}
{
  const t = setup();
  t.entry({});
  t.state.ribbon = false;
  t.context.shift()(true);
  assert.deepEqual(t.calls, ['card']);
}
{
  const t = setup();
  t.entry({ preload: 'full' });
  t.entry({ ribbonPreload: true });
  assert.deepEqual(t.calls, []);
}
