const assert = require('node:assert/strict');
const run = require('../eim-qa');
const appId = 'com.gathin.tvhome';
const entry = { appId, id: 'MVPD_IP-' + appId };
function test(first, expected, add, last, active = true) {
  const calls = [],
    events = [];
  run(
    (name, args, reply) => {
      calls.push(name);
      if (name === 'addDevice')
        assert.deepEqual(args, { appId, pigImage: '', mvpdIcon: '' });
      reply([first, add, last][calls.length - 1]);
    },
    () => active,
    (e) => events.push(e)
  );
  assert.equal(events.at(-1), expected);
  assert.deepEqual(
    calls,
    add === undefined
      ? ['getAllInputStatus']
      : ['getAllInputStatus', 'addDevice', 'getAllInputStatus']
  );
}
const list = (...devices) => ({ returnValue: true, devices });
test(null, 'unknown');
test({ returnValue: false }, 'unknown');
test(list(null), 'unknown');
test(list(entry), 'present');
test(list(), 'cancelled', undefined, undefined, false);
test(list(), 'added', { returnValue: true }, list(entry));
test(list(), 'unconfirmed', null, list(entry));
test(list(), 'rejected', { returnValue: false }, list());
test(list(), 'unconfirmed', { returnValue: true }, list());
console.log('PASS EIM QA');
