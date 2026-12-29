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
