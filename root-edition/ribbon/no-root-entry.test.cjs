const assert = require('node:assert/strict');
const create = require('./home-entry');
const policy = require('../../launcher/home-presentation');
const fs = require('node:fs');
const vm = require('node:vm');
const window = { HomePresentation: policy };
const filename = require('node:path').join(__dirname, 'no-root-entry.js');
let time = 100;
const timers = [];
function tick() {
  const { callback, delay } = timers.shift();
  assert.ok(delay > 0);
  time += delay;
  callback();
}
vm.runInNewContext(fs.readFileSync(filename, 'utf8'), {
  window,
  Date: { now: () => time },
  setTimeout: (callback, delay) => timers.push({ callback, delay })
});
const pending = [],
  events = [];
const entry = create({
  eligible: () => true,
  homeRequest: window.NoRootRibbon.homeRequest,
  context(done, params) {
    window.NoRootRibbon.context(
      (uri, payload, cb) => {
        assert.equal(
          uri,
          'luna://com.gathin.tvhome.renewal/ribbonPresentationContext'
        );
        pending.push(cb);
      },
      done,
      params
    );
  },
  launch: (done) => {
    events.push('popup');
    done(true);
  },
  activate: () => events.push('card')
});
const physical = { cytvHome: { reason: 'home', generation: 17 } };
const fact = {
  session: 'a'.repeat(32),
  returnValue: true,
  content: true,
  eligible: true,
  generation: 17,
  observedAgeMs: 5
};
entry(physical);
assert.equal(
  pending.length,
  1,
  'physical Home must ask No-root Helper for the foreground'
);
pending.shift()(fact);
assert.deepEqual(events.splice(0), ['popup']);
for (const req of [
  {},
  { reason: 'startup' },
  { launchType: 'homeKey', activateType: 'home' },
  { cytvHome: { reason: 'home', generation: null } }
]) {
  entry(req);
  assert.equal(pending.length, 0);
  assert.deepEqual(events.splice(0), ['card']);
}
for (const reply of [
  { ...fact, generation: 16 },
  { ...fact, eligible: false },
  { ...fact, observedAgeMs: 2200 },
  { returnValue: false }
]) {
  entry(physical);
  pending.shift()(reply);
  assert.deepEqual(events.splice(0), reply.eligible === false ? ['card'] : []);
}
entry(physical);
entry({ reason: 'startup' });
pending.shift()(fact);
assert.deepEqual(events.splice(0), ['card']);

entry(physical);
time += 2100;
pending.shift()(fact);
assert.deepEqual(
  events.splice(0),
  [],
  'an old foreground sample cannot become current in transit'
);

const busy = { returnValue: false, errorText: 'Home control busy' };
entry(physical);
pending.shift()(busy);
assert.deepEqual(
  events,
  [],
  'an occupied Helper has not evaluated the foreground'
);
tick();
pending.shift()(fact);
assert.deepEqual(events.splice(0), ['popup']);

const started = time;
entry(physical);
pending.shift()(busy);
while (timers.length) {
  assert.ok(
    time - started < 2000,
    'busy retries must stop within the freshness budget'
  );
  tick();
  if (pending.length) pending.shift()(busy);
}
assert.deepEqual(events.splice(0), []);

entry(physical);
pending.shift()(busy);
time += 2000;
tick();
assert.equal(pending.length, 0, 'do not dispatch an expired retry');
assert.deepEqual(events.splice(0), []);

entry(physical);
pending.shift()(busy);
entry({ reason: 'startup' });
tick();
pending.shift()(fact);
assert.deepEqual(
  events.splice(0),
  ['card'],
  'startup supersedes a pending Home'
);
