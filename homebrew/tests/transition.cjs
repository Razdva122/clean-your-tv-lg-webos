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
assert.match(source, /disable-boot/);
const disable = require(path.join(helper, 'disable-boot.js'));
for (const cancel of [true, false, undefined]) {
  const events = [],
    requests = [];
  let done = 0;
  disable(
    {
      call(uri, args, callback) {
        requests.push({ uri, args, callback });
      }
    },
    (event) => events.push(event),
    () => done++
  );
  assert.equal(requests[0].uri, 'luna://click.cytv.helper.service/disable');
  assert.equal(requests[1].uri, 'luna://com.palm.activitymanager/cancel');
  assert.deepEqual(requests[1].args, {
    activityName: 'click.cytv.helper.boot'
  });
  requests[1].callback({ payload: { returnValue: cancel } });
  requests[1].callback({ payload: { returnValue: true } });
  assert.equal(done, 0);
  requests[0].callback({ payload: { returnValue: true } });
  assert.equal(done, 1);
  assert.equal(events[0].event, 'boot-activity-cancelled');
  assert.equal(events[0].result, cancel === true);
  assert.equal(events[1].result, true);
}

// Even stale preferences must never select a managed update transaction.
const vm = require('node:vm');
const fs = require('node:fs');
for (const saved of [
  null,
  { inventory: { apps: [] }, config: { columns: 4 } }
]) {
  const calls = [];
  const context = {
    CYTVNoRootConnection: 'root-ssh',
    localStorage: {},
    HomeData: { load: () => saved },
    SystemUpdates: {
      restoreStartupProfile: () => calls.push('restore'),
      rpc: () => calls.push('rpc')
    },
    PalmServiceBridge: function () {
      calls.push('bridge');
    },
    document: {
      createElement: () => ({}),
      body: {
        appendChild(el) {
          calls.push(el.src);
          el.onload();
        }
      }
    }
  };
  context.window = context;
  vm.createContext(context);
  for (const script of ['no-root-profile-request.js', 'profile-bootstrap.js']) {
    const file = path.join(
      process.argv[2],
      'applications/click.cytv.home',
      script
    );
    vm.runInContext(fs.readFileSync(file, 'utf8'), context);
  }
  assert.deepEqual(calls, ['app.js']);
  if (saved) assert.equal(context.CONFIG, saved.config);
}
