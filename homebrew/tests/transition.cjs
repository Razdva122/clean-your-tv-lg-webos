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
// The package builder injects the guard into the manual entry. Exercise
// both compiled files together, substituting only LS2 and window creation.
for (const allowed of [true, false]) {
  const events = [];
  const mod = {};
  const context = {
    module: mod,
    process: {
      argv: [
        'node',
        'entry',
        JSON.stringify({
          nativeHomePairingScreen: true,
          nativeHomeLanguage: 'en'
        })
      ],
      exit(code) {
        events.push(code);
      }
    },
    require(name) {
      if (name === './compat-runtime') return {};
      if (name === './legacy-guard') return mod.exports;
      if (name === './open-pair-screen') return () => events.push('open');
      assert.equal(name, 'child_process');
      return {
        execFile(file, args, options, cb) {
          const method = args[2].split('/').pop();
          events.push(method);
          if (method === 'getAppLoadStatus')
            return cb(
              null,
              JSON.stringify({
                returnValue: false,
                errorText: 'Unknown method'
              })
            );
          if (method === 'listApps')
            return cb(
              null,
              JSON.stringify({
                returnValue: allowed,
                apps: [
                  'click.cytv.home',
                  'click.cytv.helper',
                  'com.webos.app.home'
                ].map((id) => ({ id }))
              })
            );
          assert.equal(method, 'createToast');
          assert.match(JSON.parse(args[3]).message, /Pairing stopped/);
          cb(null, '{}');
        }
      };
    }
  };
  for (const file of ['legacy-guard.js', 'helper-entry.js'])
    require('node:vm').runInNewContext(
      require('node:fs').readFileSync(path.join(helper, file), 'utf8'),
      context
    );
  assert.deepEqual(events, [
    'getAppLoadStatus',
    'listApps',
    ...(allowed ? ['open'] : ['createToast', 1])
  ]);
}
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

// Only System Updates may restore a transaction. An absent service boots locally.
async function checkPairStartup() {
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
        restoreStartupProfile: (edition) => {
          assert.equal(edition, 'no-root');
          calls.push('restore');
          return Promise.reject({ unavailable: true });
        },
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
    for (const script of [
      'no-root-profile-request.js',
      'profile-bootstrap.js'
    ]) {
      const file = path.join(
        process.argv[2],
        'applications/click.cytv.home',
        script
      );
      vm.runInContext(fs.readFileSync(file, 'utf8'), context);
    }
    await new Promise(setImmediate);
    assert.deepEqual(calls, ['restore', 'app.js']);
    if (saved) assert.equal(context.CONFIG, saved.config);
  }
  const app = path.join(process.argv[2], 'applications/click.cytv.home');
  const info = fs.readFileSync(path.join(app, 'appinfo.json'), 'utf8');
  const version = JSON.parse(info).version;
  const transaction = 'a'.repeat(32);
  for (const phase of ['verifying', 'verifying-rollback']) {
    const calls = [];
    const profile = { inventory: { apps: [] }, config: { columns: 4 } };
    const context = {
      localStorage: {},
      HomeData: { load: () => profile, validate: (v) => v, save() {} },
      HomeBrowserProfile: {
        async resume(value, id) {
          calls.push(id);
          return value.profile;
        }
      },
      SystemUpdates: {
        async restoreStartupProfile() {
          return { transaction, phase, version, profile };
        },
        async rpc(method, args) {
          calls.push([method, args.edition, args.transaction, args.version]);
        }
      },
      XMLHttpRequest: function () {
        this.open = () => {};
        this.send = () => {
          this.status = 200;
          this.responseText = info;
          this.onload();
        };
      },
      AppLibrary: { create: () => ({ visible: () => [] }) },
      document: {
        createElement: () => ({}),
        querySelectorAll: () => [],
        body: {
          appendChild(el) {
            context.RootLauncherRendered = true;
            el.onload();
          }
        }
      }
    };
    context.window = context;
    vm.createContext(context);
    for (const script of ['no-root-profile-request.js', 'profile-bootstrap.js'])
      vm.runInContext(fs.readFileSync(path.join(app, script), 'utf8'), context);
    await new Promise(setImmediate);
    const leg = phase === 'verifying' ? 'install' : 'rollback';
    assert.deepEqual(calls, [
      ['browser1', 'system', transaction, version, leg].join(':'),
      ['healthy', 'no-root', transaction, version]
    ]);
  }
}
checkPairStartup().catch((error) => {
  throw error;
});
