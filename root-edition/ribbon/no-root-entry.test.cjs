const assert = require('node:assert/strict');
const create = require('./home-entry');
const policy = require('../../launcher/home-presentation');
const fs = require('node:fs');
const vm = require('node:vm');
const window = { HomePresentation: policy };
const filename = require('node:path').join(__dirname, 'no-root-entry.js');
let time = 100;
vm.runInNewContext(fs.readFileSync(filename, 'utf8'), {
  window,
  Date: { now: () => time }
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
          'luna://com.gathin.tvhome.renewal/presentationContext'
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
  assert.deepEqual(events.splice(0), ['card']);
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
  ['card'],
  'an old foreground sample cannot become current in transit'
);
