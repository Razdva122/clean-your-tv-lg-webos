'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const guard = require(
  path.join(process.argv[2], 'applications/click.cytv.helper/legacy-guard.js')
);
for (const reply of [
  null,
  {},
  { returnValue: false, exist: false },
  { returnValue: true, exist: true },
  { returnValue: true, exist: false }
]) {
  let allowed;
  guard(
    (uri, args, done) => {
      assert.equal(uri, 'com.webos.applicationManager/getAppLoadStatus');
      if (args.appId === 'com.local.nativehome')
        return done({ returnValue: true, exist: false });
      assert.equal(args.appId, 'io.github.razdva122.cytvhelper');
      done(reply);
    },
    (ok) => {
      allowed = ok;
    }
  );
  assert.equal(allowed, reply?.returnValue === true && reply.exist === false);
}
const helper = path.join(process.argv[2], 'applications/click.cytv.helper');
const stop = require(path.join(helper, 'external-stop.js'));
const initial = 'S' + '1'.repeat(32);
const next = 'S' + '2'.repeat(32);
for (const token of [initial, next, 'I' + '2'.repeat(32), 'S', null]) {
  const calls = [];
  stop(
    {
      stopGeneration() {
        if (token === null) throw Error('unreadable');
        return token;
      }
    },
    'state',
    initial,
    {
      set(value) {
        calls.push(value);
      }
    },
    () => calls.push('disable')
  );
  assert.deepEqual(calls, token === next ? ['disable', false] : []);
}
const source = require('node:fs').readFileSync(
  path.join(helper, 'native.js'),
  'utf8'
);
assert.match(source, /external-stop/);
