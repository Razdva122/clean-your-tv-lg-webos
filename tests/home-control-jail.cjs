'use strict';
const assert = require('node:assert/strict'),
  fs = require('node:fs'),
  os = require('node:os'),
  path = require('node:path'),
  vm = require('node:vm');
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'home-service-jail-'));
const own = '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal';
const methods = {},
  cancels = {},
  watches = [],
  writes = [];
// Model the service mount namespace: its own package exists; the Helper app
// remains absent even though a native controller can access it outside this jail.
function local(p) {
  if (!p.startsWith(own + '/')) {
    const e = new Error('outside service jail');
    e.code = 'ENOENT';
    throw e;
  }
  return root + p.slice(own.length);
}
const jailed = {
  readFileSync: (p) => fs.readFileSync(local(p), 'utf8'),
  existsSync: (p) => fs.existsSync(local(p)),
  mkdirSync: (p) => fs.mkdirSync(local(p)),
  writeFileSync(p, b, o) {
    writes.push(p);
    fs.writeFileSync(local(p), b, o);
  },
  chmodSync: (p, m) => fs.chmodSync(local(p), m),
  renameSync(a, b) {
    fs.renameSync(local(a), local(b));
    if (/\/(home|input|catalog|ribbon)-request[.]json$/.test(b)) {
      const request = JSON.parse(fs.readFileSync(local(b), 'utf8'));
      if (request.method === 'handoffSession') {
        fs.writeFileSync(
          local(b.replace('-request', '-response')),
          JSON.stringify({
            id: request.id,
            returnValue: true,
            handoffSupported: true,
            session: 'b'.repeat(32),
            generation: 9
          })
        );
        return;
      }
      const response =
        request.method === 'ribbonSession'
          ? {
              id: request.id,
              returnValue: true,
              session: 'a'.repeat(32),
              privateField: true
            }
          : request.method === 'listApps'
            ? {
                id: request.id,
                returnValue: true,
                apps: [{ id: 'org.example', title: 'Example' }]
              }
            : request.method === 'inputStatus'
              ? {
                  id: request.id,
                  returnValue: true,
                  devices: [{ appId: 'com.webos.app.hdmi3', connected: true }]
                }
              : request.method === 'presentationContext'
                ? {
                    id: request.id,
                    returnValue: true,
                    eligible: false,
                    content: false,
                    generation: 7,
                    observedAgeMs: 0
                  }
                : request.method === 'presentationDismissed'
                  ? {
                      id: request.id,
                      returnValue: true,
                      dismissed: true,
                      generation: request.generation
                    }
                  : { id: request.id, returnValue: true, enabled: true };
      fs.writeFileSync(
        local(b.replace('-request', '-response')),
        JSON.stringify(response)
      );
    }
  }
};
function Service() {
  this.register = (n, f, cancel) => {
    methods[n] = f;
    cancels[n] = cancel;
  };
  this.call = () => {
    throw Error('Home must use its installed same-package service');
  };
}
fs.mkdirSync(root + '/state/home-control', { recursive: true });
let clock;
vm.runInNewContext(fs.readFileSync('renewal-service/service.js', 'utf8'), {
  __dirname: own,
  Date: class extends Date {
    static now() {
      return clock ?? Date.now();
    }
  },
  setTimeout,
  clearTimeout,
  require(n) {
    if (n === 'fs') return jailed;
    if (n === './contract-events')
      return require('../native/app/contract-events');
    if (n === './state-permissions') {
      const storage = require('./storage-fixture.cjs').create(jailed);
      storage.watchChannelRecord = (dir, kind, callback) => {
        assert.equal(dir, own + '/state/home-control');
        assert.equal(kind, 'presentation-handoff');
        const watch = new (require('node:events').EventEmitter)();
        watch.changed = callback;
        watch.close = () => (watch.closed = true);
        watches.push(watch);
        return watch;
      };
      return storage;
    }
    if (n === 'webos-service') return Service;
    if (n === './contract-events')
      return require('../native/app/contract-events');
    if (n === './home-control') {
      const storage = require('./storage-fixture.cjs').create(jailed);
      return require('./storage-fixture.cjs').load(
        path.resolve('renewal-service/home-control.js'),
        storage
      );
    }
    if (n === './manager') return () => ({});
    if (n === './local-io') return { createLocalIO: () => ({}) };
    if (n === './transport') return { createRequest: () => {} };
    if (n === './renewal') return { createRenewal: () => ({}) };
    return require('../renewal-service/' + n.slice(2));
  }
});
function call(app, method = 'homeStatus', payload = {}) {
  return new Promise((resolve) =>
    methods[method]({
      payload,
      ls2Message: { applicationID: () => app },
      respond: resolve
    })
  );
}
async function handoff() {
  const file = root + '/state/home-control/presentation-handoff.json';
  const current = { generation: 7, session: 'a'.repeat(32) };
  const request = { ...current, subscribe: true };
  const initial = { ...current, subscribed: true, returnValue: true };
  const app = 'com.gathin.tvhome';
  const cancelled = [];
  const subscribe = (payload, caller = app, token = 'first') => {
    const replies = [];
    methods.presentationHandoff({
      payload,
      isSubscription: true,
      uniqueToken: token,
      ls2Message: { applicationID: () => caller },
      cancel(reply) {
        cancelled.push(token);
        replies.push({ ...reply, subscribed: false });
      },
      respond(reply) {
        replies.push({ ...reply });
      }
    });
    return replies;
  };
  assert.equal(typeof methods.presentationHandoff, 'function');
  const before = writes.length;
  assert.equal(subscribe(request, 'other.app')[0].returnValue, false);
  assert.deepEqual(cancelled, ['first'], 'retire an unauthorized LS2 activity');
  assert.equal(
    (await call(app, 'presentationHandoff', request)).returnValue,
    false
  );
  for (const payload of [
    { ...request, session: 'bad' },
    { ...request, generation: -1 },
    { ...request, other: 1 },
    { ...request, subscribe: false }
  ])
    assert.equal(subscribe(payload)[0].returnValue, false);
  assert.equal(watches.length, 0);
  clock = 5000;
  fs.writeFileSync(file, JSON.stringify({ ...current, observedAt: clock - 1 }));
  const messages = subscribe(request);
  assert.equal(writes.length, before, 'reuse the confirmed physical session');
  const watcher = watches[0];
  clock += 3000;
  for (const bad of [
    { observedAt: 5100 },
    { observedAt: clock + 1 },
    { session: 'b'.repeat(32) },
    { generation: 8 },
    { observedAt: String(clock) }
  ]) {
    fs.writeFileSync(
      file,
      JSON.stringify({ ...current, observedAt: clock, ...bad })
    );
    watcher.changed();
  }
  assert.deepEqual(messages, [initial], 'no snapshot, stale or foreign event');
  fs.writeFileSync(file, JSON.stringify({ ...current, observedAt: clock }));
  watcher.changed();
  watcher.changed();
  assert.deepEqual(messages, [initial, { ...initial, observedAt: clock }]);
  const ordinary = subscribe({ subscribe: true }, app, 'ordinary');
  await new Promise(setImmediate);
  assert.equal(watcher.closed, true);
  assert.equal(messages.at(-1).subscribed, false);
  assert.equal(
    JSON.parse(
      fs.readFileSync(root + '/state/home-control/ribbon-request.json')
    ).method,
    'handoffSession'
  );
  assert.deepEqual(ordinary, [
    { ...initial, session: 'b'.repeat(32), generation: 9 }
  ]);
  cancels.presentationHandoff({ uniqueToken: 'first' });
  assert.ok(!watches[1].closed);
  watches[1].emit('error', Error('watch unavailable'));
  assert.equal(watches[1].closed, true);
  assert.equal(ordinary.at(-1).returnValue, false);
  assert.equal(cancelled.at(-1), 'ordinary');
  subscribe(request);
  cancels.presentationHandoff({ uniqueToken: 'first' });
  assert.equal(watches[2].closed, true);
  methods.presentationHandoff({
    payload: request,
    isSubscription: true,
    uniqueToken: 'gone',
    ls2Message: { applicationID: () => app },
    respond() {
      throw Error('subscriber gone');
    }
  });
  assert.equal(
    watches[3].closed,
    true,
    'dead subscriber cannot leak a watcher'
  );
}
async function olderHelper() {
  // An old Helper may ignore the optional method. The physical Home lookup
  // must still issue immediately and exclusively own its response.
  const queue = [];
  let request, response;
  const open = require('./storage-fixture.cjs').load(
    path.resolve('renewal-service/home-control.js'),
    {
      atomicRecord(dir, kind, value) {
        request = JSON.parse(value);
      },
      readChannelRecord() {
        return JSON.stringify(response);
      }
    }
  );
  const ribbon = open(jailed, own, {
    ribbon: true,
    later: (fn) => queue.push(fn)
  });
  const ordinary = ribbon('handoffSession', {});
  const physical = ribbon('presentationContext', {});
  assert.equal(request.method, 'presentationContext');
  queue.shift()();
  assert.equal((await ordinary).returnValue, false);
  assert.equal((await ribbon('handoffSession', {})).returnValue, false);
  response = { id: request.id, returnValue: true };
  queue.shift()();
  assert.equal((await physical).returnValue, true);
}
(async () => {
  try {
    assert.equal((await call('other.app')).returnValue, false);
    assert.equal(writes.length, 0, 'authorization precedes all I/O');
    assert.equal(
      typeof methods.inputStatus,
      'function',
      'same-package service must expose a fixed authorized input read'
    );
    assert.equal((await call('other.app', 'inputStatus')).returnValue, false);
    assert.equal(writes.length, 0);
    assert.equal(
      (await call('com.gathin.tvhome', 'inputStatus', { uri: 'PRIVATE' }))
        .returnValue,
      false
    );
    assert.equal(writes.length, 0);
    for (const method of [
      'presentationContext',
      'ribbonPresentationContext',
      'fullscreenHomeContext',
      'presentationDismissed'
    ]) {
      assert.equal(
        typeof methods[method],
        'function',
        'presentation methods must be registered through the Home caller gate'
      );
      for (const app of [
        'other.app',
        'com.gathin.tvhome.other',
        '',
        null,
        undefined
      ])
        assert.equal(
          (
            await call(
              app,
              method,
              method === 'presentationContext' ? {} : { generation: 7 }
            )
          ).returnValue,
          false
        );
    }
    assert.equal(
      writes.length,
      0,
      'unauthorized presentation requests cannot touch either channel'
    );
    assert.equal(
      (await call('com.gathin.tvhome', 'presentationContext', { extra: true }))
        .returnValue,
      false
    );
    assert.equal(
      (
        await call('com.gathin.tvhome', 'presentationDismissed', {
          generation: 1,
          extra: true
        })
      ).returnValue,
      false
    );
    assert.equal(
      writes.length,
      0,
      'malformed authorized presentation requests are denied before I/O'
    );
    const reply = await call('com.gathin.tvhome');
    assert.equal(reply.returnValue, true, JSON.stringify(reply));
    assert.equal(reply.enabled, true);
    assert.equal(writes.length, 1);
    assert(
      writes.every((name) => name.startsWith(own + '/state/home-control/')),
      'service never needs the other app mount'
    );
    assert.equal(typeof methods.listApps, 'function');
    const report = { trace: 'a'.repeat(32), outcome: 'timeout' };
    assert.equal(
      (await call('other.app', 'presentationOutcome', report)).returnValue,
      false
    );
    for (const bad of [
      { ...report, extra: true },
      { ...report, outcome: 'PRIVATE' },
      { ...report, trace: 'bad' }
    ])
      assert.equal(
        (await call('com.gathin.tvhome', 'presentationOutcome', bad))
          .returnValue,
        false
      );
    assert.equal(writes.length, 1);
    assert.equal(
      (await call('com.gathin.tvhome', 'presentationOutcome', report))
        .returnValue,
      true
    );
    assert.deepEqual(
      JSON.parse(
        fs.readFileSync(root + '/state/home-control/presentation-outcome.json')
      ),
      report
    );
    const progress = {
      trace: report.trace,
      launchEntry: 'launch',
      windowStage: 'received',
      rendererReady: false,
      contextTimeouts: 0,
      cancelledBy: 'blur'
    };
    const record = (p, app = 'com.gathin.tvhome') =>
      call(app, 'presentationProgress', p);
    assert.equal(typeof methods.presentationProgress, 'function');
    assert.equal((await record(progress, 'other.app')).returnValue, false);
    for (const bad of [
      { trace: 'bad' },
      { extra: 'private' },
      { launchEntry: 'private' },
      { windowStage: 'unobserved' },
      { rendererReady: 1 },
      { cancelledBy: 'private' },
      { contextTimeouts: 3 },
      { contextTimeouts: 1 },
      { contextTimeouts: false }
    ])
      assert.equal((await record({ ...progress, ...bad })).returnValue, false);
    assert.equal((await record(progress)).returnValue, true);
    assert.deepEqual(
      JSON.parse(
        fs.readFileSync(root + '/state/home-control/presentation-progress.json')
      ),
      progress
    );
    const timing = {
      ...report,
      outcome: 'blur',
      host: 'card',
      entry: 'launch',
      elapsedMs: 25211,
      readyMs: 25122,
      focused: false,
      visible: true
    };
    for (const bad of [
      { ...timing, host: 'private' },
      { ...timing, entry: 'private' },
      { ...timing, elapsedMs: -1 },
      { ...timing, readyMs: 25212 },
      { ...timing, extra: 'private' }
    ])
      assert.equal(
        (await call('com.gathin.tvhome', 'presentationOutcome', bad))
          .returnValue,
        false
      );
    assert.equal(
      (await call('com.gathin.tvhome', 'presentationOutcome', timing))
        .returnValue,
      true
    );
    assert.deepEqual(
      JSON.parse(
        fs.readFileSync(root + '/state/home-control/presentation-outcome.json')
      ),
      timing
    );
    const beforeCatalog = writes.length;
    for (const app of [
      'other.app',
      'com.gathin.tvhome.other',
      '',
      null,
      undefined
    ])
      assert.equal((await call(app, 'listApps')).returnValue, false);
    assert.equal(
      (await call('com.gathin.tvhome', 'listApps', { path: 'PRIVATE' }))
        .returnValue,
      false
    );
    assert.equal(writes.length, beforeCatalog);
    assert.equal(
      (await call('com.gathin.tvhome', 'listApps')).apps[0].id,
      'org.example'
    );
    assert(writes.at(-1).startsWith(own + '/state/home-control/'));
    assert.equal(
      JSON.parse(
        fs.readFileSync(
          root + '/state/home-control/catalog-request.json',
          'utf8'
        )
      ).method,
      'listApps'
    );
    const inputs = await call('com.gathin.tvhome', 'inputStatus');
    assert.equal(inputs.devices[0].connected, true);
    const concurrent = await Promise.all([
      call('com.gathin.tvhome', 'homeStatus'),
      call('com.gathin.tvhome', 'ribbonPresentationContext')
    ]);
    assert.equal(concurrent[0].returnValue, true);
    assert.equal(concurrent[1].generation, 7);
    for (const payload of [
      {},
      { generation: -1 },
      { generation: 1.5 },
      { generation: 7, browserOnly: false },
      { generation: 7, browserOnly: 'true' },
      { generation: 7, browserOnly: true, extra: true },
      { browserOnly: true },
      { generation: 1, appId: 'other' }
    ])
      assert.equal(
        (await call('com.gathin.tvhome', 'fullscreenHomeContext', payload))
          .returnValue,
        false
      );
    const start = Date.now();
    const full = await call('com.gathin.tvhome', 'fullscreenHomeContext', {
      generation: 7
    });
    assert.equal(full.generation, 7);
    const fullRequest = JSON.parse(
      fs.readFileSync(root + '/state/home-control/ribbon-request.json', 'utf8')
    );
    assert.equal(fullRequest.method, 'presentationContext');
    assert.equal(fullRequest.pauseGeneration, 7);
    assert(
      fullRequest.pauseUntil >= start &&
        fullRequest.pauseUntil <= Date.now() + 1500
    );
    const restricted = await call(
      'com.gathin.tvhome',
      'fullscreenHomeContext',
      {
        generation: 7,
        browserOnly: true
      }
    );
    assert.equal(restricted.generation, 7);
    const browserRequest = JSON.parse(
      fs.readFileSync(root + '/state/home-control/ribbon-request.json', 'utf8')
    );
    assert.equal(browserRequest.method, 'presentationContext');
    assert.equal(browserRequest.browserPauseGeneration, 7);
    assert.equal(
      browserRequest.pauseGeneration,
      undefined,
      'old Helpers must not pause other players'
    );
    assert(
      browserRequest.pauseUntil >= start &&
        browserRequest.pauseUntil <= Date.now() + 1500
    );
    const beforeSession = writes.length;
    for (const id of [
      'com.gathin.tvhome',
      'org.example',
      'com.gathin.tvhome.ribbon.other'
    ]) {
      assert.equal((await call(id, 'ribbonSession')).returnValue, false);
    }
    assert.equal(
      (await call('com.gathin.tvhome.ribbon', 'ribbonPresentationContext'))
        .returnValue,
      false
    );
    assert.equal(
      (await call('com.gathin.tvhome.ribbon', 'ribbonSession', { extra: true }))
        .returnValue,
      false
    );
    assert.equal(writes.length, beforeSession);
    const session = await call('com.gathin.tvhome.ribbon', 'ribbonSession');
    assert.deepEqual(Object.keys(session).sort(), ['returnValue', 'session']);
    assert.equal(session.session, 'a'.repeat(32));
    const ribbonRequest = root + '/state/home-control/ribbon-request.json';
    assert.equal(
      JSON.parse(fs.readFileSync(ribbonRequest)).method,
      'ribbonSession'
    );
    assert.equal(
      (
        await call('com.gathin.tvhome', 'ribbonPresentationContext', {
          extra: true
        })
      ).returnValue,
      false
    );
    const context = await call('com.gathin.tvhome', 'presentationContext', {});
    assert.equal(context.returnValue, true);
    assert.equal(context.content, false);
    assert.equal(context.generation, 7);
    const dismissed = await call('com.gathin.tvhome', 'presentationDismissed', {
      generation: 7
    });
    assert.equal(dismissed.returnValue, true);
    assert.equal(dismissed.dismissed, true);
    assert.equal(dismissed.generation, 7);
    const request = JSON.parse(
      fs.readFileSync(root + '/state/home-control/home-request.json', 'utf8')
    );
    assert.equal(request.method, 'presentationDismissed');
    assert.equal(request.generation, 7);
    assert(
      writes.slice(-2).every((p) => p.startsWith(own + '/state/home-control/')),
      'presentation uses only the existing HOME jail path'
    );
    await handoff();
    await olderHelper();
    console.log(
      'PASS actual service Home RPC in a service-only filesystem namespace'
    );
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
