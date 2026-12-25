const assert = require('node:assert/strict');
const check = require('../legacy-guard');
const stopped = {
  returnValue: true,
  state: { enabled: false },
  blocked: true,
  running: null
};
for (const [presence, status, expected] of [
  [null, null, false],
  [false, null, true],
  [true, null, false],
  [true, stopped, true],
  [true, { ...stopped, running: true }, false],
  [true, { ...stopped, state: { enabled: true } }, false],
  [true, { ...stopped, blocked: false }, true]
]) {
  let result;
  check(
    (uri, args, reply) => {
      if (uri.endsWith('/getAppLoadStatus')) {
        assert.equal(args.appId, 'com.local.nativehome');
        reply({ returnValue: true, exist: presence });
      } else {
        assert.equal(uri, 'com.local.nativehome.service/status');
        reply(status);
      }
    },
    (value) => (result = value)
  );
  assert.equal(result, expected);
}
