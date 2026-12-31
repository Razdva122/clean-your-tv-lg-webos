'use strict';
const assert = require('node:assert/strict'),
  fs = require('node:fs');
const { test } = require('node:test');
assert.ok(
  fs.existsSync(__dirname + '/screensaver-register.js'),
  'Root service screensaver registration must exist'
);
const register = require('./screensaver-register');
const settings = require('../../screensaver/settings');
const personalPhoto = 'http://127.0.0.1:38123/' + 'a'.repeat(32) + '/photo.jpg';
const personalVideo = 'http://127.0.0.1:38123/' + 'a'.repeat(32) + '/1080p.mp4';
function fixture(whenReady = () => Promise.resolve(true), createAdapter) {
  const methods = {},
    calls = [],
    monitors = [],
    canceled = [],
    operations = [],
    payloads = [];
  let time = 1000,
    snapshot = {
      state: settings.normalize(),
      owner: {
        active: true,
        healthy: true,
        legacyHelperActive: false,
        generation: 7
      },
      foregroundOwn: true,
      popupInstalled: true,
      validForMs: 1500
    };
  let adapterOptions,
    statusGate,
    deliveryMs = 0,
    launchOK = true,
    readFailed = false;
  const adapter = {
    enable(g) {
      calls.push(['enable', g]);
      return true;
    },
    whenReady,
    preview(g) {
      calls.push(['preview', g]);
      return true;
    },
    eligible(g) {
      calls.push(['eligible', g]);
      return true;
    },
    activity(g) {
      calls.push(['activity', g]);
      return true;
    },
    stop(g) {
      calls.push(['stop', g]);
      return true;
    },
    getSession() {
      return null;
    },
    reconcile() {
      calls.push(['reconcile']);
    },
    dispose() {
      calls.push(['dispose']);
    }
  };
  const service = {
    register(name, fn) {
      methods[name] = fn;
    },
    call(uri, payload, callback) {
      if (launchOK === 'throw') throw Error('Launch transport unavailable');
      calls.push(['luna', uri, payload]);
      if (typeof launchOK === 'function') return launchOK(callback);
      callback({ payload: { returnValue: launchOK } });
    }
  };
  const api = register(service, {
    settings: {
      ...settings,
      personalMediaUrl: (mode, url) =>
        (mode === 'photo' && url === personalPhoto) ||
        (mode === 'video' && url === personalVideo)
    },
    createAdapter(options) {
      adapterOptions = options;
      return createAdapter ? createAdapter(options) : adapter;
    },
    controller: { monotonic: () => time },
    createLG() {},
    now: () => time,
    execute(command, payload) {
      operations.push(command);
      payloads.push(payload);
      if (command === 'configure') snapshot = { ...snapshot, state: payload };
      if (readFailed && command === 'status')
        return Promise.reject(new Error('Root status timed out'));
      const observedAtMs = snapshot.observedAtMs ?? time + deliveryMs;
      time += deliveryMs;
      const result = { ...snapshot, observedAtMs };
      return statusGate
        ? statusGate.then(() => result)
        : Promise.resolve(result);
    },
    setInterval(fn) {
      monitors.push(fn);
      return 1;
    },
    clearInterval(id) {
      canceled.push(id);
    }
  });
  async function request(
    name,
    payload = {},
    id = 'com.cleanyourtv.root.preview'
  ) {
    return new Promise((resolve) =>
      methods[name]({
        payload,
        ls2Message: { applicationID: () => id },
        respond: resolve
      })
    );
  }
  return {
    request,
    calls,
    operations,
    payloads,
    api,
    monitors,
    canceled,
    holdStatus() {
      let release;
      statusGate = new Promise((resolve) => {
        release = resolve;
      });
      return () => {
        statusGate = null;
        release();
      };
    },
    setTime(n) {
      time = n;
    },
    setDeliveryMs(n) {
      deliveryMs = n;
    },
    setReadFailed(value) {
      readFailed = value;
    },
    getSnapshot() {
      return snapshot;
    },
    setSnapshot(s) {
      snapshot = s;
    },
    options: () => adapterOptions,
    setLaunchOK(value) {
      launchOK = value;
    }
  };
}
// Exercise the real Root registration, adapter and popup state machine. Only
// the TV's status command, SAM, LG subscription and loopback I/O are simulated.
function popupFixture(t, failFirstListen = false) {
  let update;
  const f = fixture(undefined, (options) =>
    require('./screensaver')({
      ...options,
      controller: require('../../screensaver/controller'),
      createLG: () => ({
        start() {},
        stop() {},
        status: () => ({ running: true })
      }),
      listen(current, receive, ready) {
        if (failFirstListen) {
          failFirstListen = false;
          return ready(Error('Listener unavailable'));
        }
        update = receive;
        ready(null, {
          endpoint: 'http://127.0.0.1:12345/screensaver',
          close() {}
        });
      }
    })
  );
  t.after(() => f.api.dispose());
  f.setSnapshot({
    ...f.getSnapshot(),
    state: settings.normalize({ enabled: true, mode: 'clock' }),
    popupOwn: false
  });
  f.launches = () =>
    f.calls
      .filter(([name]) => name === 'luna')
      .map(([, , payload]) => payload.params);
  f.render = (params, mediaState = 'ready') =>
    update({ schema: 1, ...params, visible: true, focused: true, mediaState });
  return f;
}

test('Root reports a blocked Preview separately from global availability', async (t) => {
  for (const scope of ['global', 'cytv']) {
    const f = popupFixture(t);
    const normal = {
      ...f.getSnapshot(),
      state: settings.normalize(
        scope === 'global'
          ? { enabled: true, mode: 'clock' }
          : { enabled: true, mode: 'photo', assetId: 'personal-photo' }
      ),
      foregroundForeign: false
    };
    const blocked = { ...normal, foregroundOwn: false };
    f.setSnapshot(blocked);
    const status = await f.request('screensaverStatus');
    assert.equal(status.available, scope === 'global');
    assert.equal(status.previewBlocked, 'foreground');
    const denied = await f.request('screensaverPreview');
    assert.equal(denied.started, false);
    assert.equal(denied.previewBlocked, 'foreground');
    assert.equal((await f.request('screensaverEligible')).started, false);
    assert.equal(f.launches().length, 0);
    for (const change of [
      { owner: null },
      { popupOwn: true },
      { validForMs: 0 },
      { popupInstalled: false }
    ]) {
      f.setSnapshot({ ...blocked, ...change });
      assert.equal(
        (await f.request('screensaverStatus')).previewBlocked,
        undefined
      );
    }
    f.setSnapshot(normal);
    assert.equal(
      (await f.request('screensaverStatus')).previewBlocked,
      undefined
    );
    const payload = scope === 'global' ? {} : { mediaUrl: personalPhoto };
    assert.equal(
      (await f.request('screensaverPreview', payload)).started,
      true
    );
  }
});

test('Root accepts a repeat Preview after the visible popup exits without a final report', async (t) => {
  const f = popupFixture(t);
  assert.equal((await f.request('screensaverPreview')).started, true);
  const [first] = f.launches();
  assert.equal(f.render(first).close, false);
  f.setTime(1250);
  await f.request('screensaverStatus'); // Home regained focus after OK or Back.
  assert.equal((await f.request('screensaverPreview')).started, true);
  const [, second] = f.launches();
  assert.notEqual(second.sessionId, first.sessionId);
  assert.equal(f.render(first, 'closed').close, true);
  assert.equal(f.render(second).close, false);
});

test('duplicate Preview while the popup is starting leaves the original launch intact', async (t) => {
  const f = popupFixture(t);
  const replies = await Promise.all([
    f.request('screensaverPreview'),
    f.request('screensaverPreview')
  ]);
  assert.deepEqual(
    replies.map((reply) => reply.started),
    [true, false]
  );
  assert.equal(f.launches().length, 1);
  assert.equal(f.render(f.launches()[0]).close, false);
});

test('an asynchronous SAM rejection frees Preview for the next OK', async (t) => {
  const f = popupFixture(t);
  f.setLaunchOK((reply) =>
    setImmediate(() => reply({ payload: { returnValue: false } }))
  );
  assert.equal((await f.request('screensaverPreview')).started, false);
  f.setLaunchOK(true);
  assert.equal((await f.request('screensaverPreview')).started, true);
  assert.equal(f.launches().length, 2);
  assert.equal(f.render(f.launches()[1]).close, false);
});

test('a late SAM rejection of a retired popup cannot stop its successor', async (t) => {
  const f = popupFixture(t);
  let firstReply;
  f.setLaunchOK((reply) => {
    firstReply = reply;
  });
  assert.equal((await f.request('screensaverPreview')).started, true);
  f.render(f.launches()[0], 'closed');
  f.setLaunchOK(true);
  assert.equal((await f.request('screensaverPreview')).started, true);
  firstReply({ payload: { returnValue: false } });
  assert.equal(f.render(f.launches()[1]).close, false);
});

test('a popup dismissed before its first frame can reopen after a verified return to Home', async (t) => {
  const f = popupFixture(t);
  assert.equal((await f.request('screensaverPreview')).started, true);
  const home = f.getSnapshot();
  f.setSnapshot({ ...home, popupOwn: true });
  f.setTime(1200);
  assert.equal((await f.request('screensaverPreview')).started, false);
  assert.equal(f.launches().length, 1);
  f.setTime(1450);
  f.setSnapshot(home);
  assert.equal((await f.request('screensaverPreview')).started, true);
  assert.equal(f.launches().length, 2);
});

test('a failed Root popup listener can recover on the next Preview', async (t) => {
  const f = popupFixture(t, true);
  assert.equal((await f.request('screensaverPreview')).started, false);
  assert.equal(f.launches().length, 0);
  assert.equal((await f.request('screensaverPreview')).started, true);
  assert.equal(f.launches().length, 1);
});

test('repeat OK and focus share one fresh check after an in-flight poll times out', async (t) => {
  const f = popupFixture(t);
  const home = f.getSnapshot();
  await f.api.resume();
  assert.equal((await f.request('screensaverPreview')).started, true);
  const [first] = f.launches();
  assert.equal(f.render(first).close, false);
  f.operations.length = 0;
  const release = f.holdStatus();
  f.setSnapshot({ ...home, owner: null, validForMs: 0, retryable: true });
  f.monitors[0]();
  await new Promise((resolve) => setImmediate(resolve));
  f.setTime(1300);
  f.render(first, 'closed');
  const focus = f.request('screensaverStatus');
  const repeat = f.request('screensaverPreview');
  f.setSnapshot(home);
  release();
  assert.equal((await repeat).started, true);
  assert.equal((await focus).available, true);
  assert.deepEqual(f.operations, ['status', 'status']);
  assert.equal(f.launches().length, 2);
  assert.equal(f.render(f.launches()[1]).close, false);
});

test('a shared timeout never replays launch or bypasses a new foreground check', async (t) => {
  for (const result of ['timeout', 'foreign', 'stop', 'owner-loss']) {
    const f = popupFixture(t);
    const home = f.getSnapshot();
    const timeout = { ...home, owner: null, validForMs: 0, retryable: true };
    const release = f.holdStatus();
    f.setSnapshot({ ...timeout, retryable: result !== 'owner-loss' });
    const poll = f.api.resume();
    await new Promise((resolve) => setImmediate(resolve));
    if (result !== 'owner-loss') f.setTime(1100);
    const preview = f.request('screensaverPreview');
    if (result === 'stop') await f.request('screensaverStop');
    if (result !== 'timeout')
      f.setSnapshot({ ...home, foregroundOwn: result !== 'foreign' });
    release();
    await poll;
    assert.equal((await preview).started, false, result);
    assert.equal(f.launches().length, 0);
    assert.equal(
      f.operations.length,
      ['stop', 'owner-loss'].includes(result) ? 1 : 2
    );
  }
});

test('one fresh status read serves the Root poll, focus refresh and Preview', async (t) => {
  const f = popupFixture(t);
  await f.api.resume();
  f.operations.length = 0;
  f.setDeliveryMs(700);
  f.monitors[0]();
  const [, preview] = await Promise.all([
    f.request('screensaverStatus'),
    f.request('screensaverPreview')
  ]);
  assert.equal(preview.started, true);
  assert.deepEqual(f.operations, ['status']);
});

test('a pre-click status cannot authorize a Preview after Home loses foreground', async (t) => {
  const f = popupFixture(t);
  const release = f.holdStatus();
  const earlier = f.api.resume();
  await new Promise((resolve) => setImmediate(resolve));
  f.setTime(1100);
  f.setSnapshot({
    ...f.getSnapshot(),
    foregroundOwn: false,
    foregroundForeign: true
  });
  const preview = f.request('screensaverPreview');
  release();
  await earlier;
  assert.equal((await preview).started, false);
  assert.equal(f.launches().length, 0);
  assert.deepEqual(f.operations, ['status', 'status']);
});

test('a heartbeat newer than the Home observation protects the live popup', async (t) => {
  const f = popupFixture(t);
  assert.equal((await f.request('screensaverPreview')).started, true);
  f.setTime(1100);
  const release = f.holdStatus();
  const duplicate = f.request('screensaverPreview');
  await new Promise((resolve) => setImmediate(resolve));
  f.setTime(1200);
  const [first] = f.launches();
  assert.equal(f.render(first).close, false);
  release();
  assert.equal((await duplicate).started, false);
  assert.equal(f.launches().length, 1);
  assert.equal(f.render(first).close, false);
});

test('a personal popup keeps its own media on a duplicate and drops it on close', async (t) => {
  const f = popupFixture(t);
  const state = settings.normalize({
    enabled: true,
    mode: 'photo',
    assetId: 'personal-photo'
  });
  const home = { ...f.getSnapshot(), state };
  f.setSnapshot(home);
  const preview = () =>
    f.request('screensaverPreview', { mediaUrl: personalPhoto });
  assert.equal((await preview()).started, true);
  const [first] = f.launches();
  f.setSnapshot({ ...home, popupOwn: true });
  assert.equal((await preview()).started, false);
  assert.equal(f.render(first).content.cacheUrl, personalPhoto);
  assert.equal(f.render(first, 'closed').close, true);
  f.setSnapshot(home);
  await f.request('screensaverStatus');
  assert.equal(f.options().context().personalMediaUrl, '');
  assert.equal((await preview()).started, true);
  assert.equal(f.launches().length, 2);
});

test('Stop cancels a Preview waiting for the same status as a focus refresh', async (t) => {
  const f = popupFixture(t);
  const release = f.holdStatus();
  const focus = f.request('screensaverStatus');
  const preview = f.request('screensaverPreview');
  await new Promise((resolve) => setImmediate(resolve));
  await f.request('screensaverStop');
  release();
  assert.equal((await focus).returnValue, false);
  assert.equal((await preview).started, false);
  assert.equal(f.launches().length, 0);
});

test('incomplete foreground evidence cannot retire a visible preview', async (t) => {
  const f = popupFixture(t);
  assert.equal((await f.request('screensaverPreview')).started, true);
  const [first] = f.launches();
  assert.equal(f.render(first).close, false);
  f.setTime(1200);
  f.setSnapshot({ ...f.getSnapshot(), popupOwn: undefined });
  assert.equal((await f.request('screensaverPreview')).started, false);
  assert.equal(f.render(first).close, false);
});

test('a briefly expired poll must not forget a retained preview', async (t) => {
  const f = popupFixture(t);
  assert.equal((await f.request('screensaverPreview')).started, true);
  const [first] = f.launches();
  const home = f.getSnapshot();
  assert.equal(f.render(first).close, false);
  f.setSnapshot({ ...home, observedAtMs: 1100, validForMs: 100 });
  f.setTime(1100);
  f.setDeliveryMs(250);
  assert.equal((await f.request('screensaverStatus')).available, false);
  assert.equal(f.render(first).close, false);
  f.setSnapshot(home);
  assert.equal((await f.request('screensaverPreview')).started, true);
  assert.equal(f.launches().length, 2);
});

(async () => {
  const startup = fixture();
  const saved = settings.normalize({
    enabled: true,
    scope: 'global',
    mode: 'ambient'
  });
  const awake = {
    ...startup.getSnapshot(),
    state: saved,
    foregroundOwn: false,
    foregroundForeign: true
  };
  startup.setSnapshot({ ...awake, owner: null, validForMs: 0 });
  await startup.api.resume();
  assert.equal(
    startup.monitors.length,
    1,
    'saved global mode waits for a healthy owner after service startup'
  );
  assert.equal(startup.options().context().globalEligible, false);
  startup.setSnapshot(awake);
  startup.monitors[0]();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(
    startup.options().context().globalEligible,
    true,
    'an active foreign app re-arms LG without an RPC from Home'
  );
  startup.api.dispose();

  const disabled = fixture();
  await disabled.api.resume();
  assert.equal(
    disabled.monitors.length,
    0,
    'disabled mode needs no background monitor'
  );
  disabled.api.dispose();

  for (const stopBeforeReady of [false, true]) {
    let ready, entered;
    const waiting = new Promise((resolve) => {
      entered = resolve;
    });
    const cold = fixture(
      () =>
        new Promise((resolve) => {
          ready = resolve;
          entered();
        })
    );
    await cold.request('screensaverConfigure', {
      enabled: true,
      mode: 'photo',
      assetId: 'personal-photo'
    });
    const preview = cold.request('screensaverPreview', {
      mediaUrl: personalPhoto
    });
    await waiting;
    assert.equal(
      cold.calls.some(([operation]) => operation === 'preview'),
      false
    );
    if (stopBeforeReady) await cold.request('screensaverStop');
    ready(true);
    assert.equal((await preview).started, !stopBeforeReady);
    cold.api.dispose();
  }
  let f = fixture();
  assert.equal(
    f.operations.length,
    0,
    'service import registers without probing or starting'
  );
  let result = await f.request('screensaverPreview', {}, 'attacker');
  assert.equal(result.returnValue, false);
  assert.equal(f.operations.length, 0);
  result = await f.request('screensaverStatus');
  assert.equal(result.state.enabled, false);
  assert.equal(result.available, true);
  assert.equal(
    f.monitors.length,
    0,
    'status does not start recurring subprocesses'
  );
  f.setSnapshot({ ...f.getSnapshot(), popupInstalled: false });
  result = await f.request('screensaverStatus');
  assert.equal(
    result.available,
    false,
    'disabled setting without installed companion is unavailable'
  );
  f.setSnapshot({ ...f.getSnapshot(), popupInstalled: true });
  result = await f.request('screensaverConfigure', {
    enabled: true,
    scope: 'cytv',
    mode: 'clock',
    idleTimeoutMs: 30000
  });
  assert.equal(result.available, true);
  assert.equal(result.state.idleTimeoutMs, 30000);
  assert.equal(
    f.monitors.length,
    1,
    'enabled built-in arms background observation by default'
  );
  result = await f.request('screensaverPreview');
  assert.equal(result.started, true);
  assert.equal(
    f.monitors.length,
    1,
    'authorized local controller starts observation'
  );
  assert.ok(f.calls.some((x) => x[0] === 'preview' && x[1] === 7));
  assert.equal(f.options().context().globalTriggerVerified, true);
  const localSnapshot = f.getSnapshot();
  f.setSnapshot({ ...localSnapshot, foregroundOwn: false });
  result = await f.request('screensaverActivity');
  assert.equal(
    result.returnValue,
    false,
    'foreign foreground does not acknowledge local activity'
  );
  f.setSnapshot(localSnapshot);
  result = await f.request('screensaverActivity');
  assert.equal(result.returnValue, true);
  result = await f.request('screensaverEligible');
  assert.equal(result.started, true);
  result = await f.request('screensaverStop');
  assert.equal(
    result.state.enabled,
    true,
    'stop does not clear saved user intent'
  );
  assert.ok(f.calls.some((x) => x[0] === 'stop'));
  assert.equal(
    f.canceled.length,
    1,
    'explicit stop cancels recurring observation'
  );
  for (const override of [
    { mode: 'photo', assetId: 'image_1' },
    { mode: 'video', assetId: 'clip_1' }
  ]) {
    result = await f.request('screensaverConfigure', {
      enabled: true,
      scope: 'cytv',
      mode: 'clock',
      ...override
    });
    assert.equal(result.available, true);
    result = await f.request('screensaverPreview');
    assert.equal(result.started, false);
  }
  await f.request('screensaverConfigure', {
    enabled: true,
    scope: 'cytv',
    mode: 'photo',
    assetId: 'alpine-photo'
  });
  assert.equal((await f.request('screensaverPreview')).started, true);
  assert.equal(f.options().context().assetId, 'alpine-photo');
  f = fixture();
  await f.request('screensaverConfigure', {
    enabled: true,
    scope: 'global',
    mode: 'ambient'
  });
  assert.equal(f.options().context().globalEligible, false);
  assert.equal(f.monitors.length, 1);
  f.setSnapshot({
    ...f.getSnapshot(),
    foregroundOwn: false,
    foregroundForeign: true
  });
  await f.request('screensaverStatus');
  assert.equal(f.options().context().globalEligible, true);
  assert.equal(f.options().context().inAppEligible, false);
  assert.equal((await f.request('screensaverPreview')).started, false);
  assert.equal(
    f.canceled.length,
    0,
    'rejected Home commands do not disarm the LG owner'
  );

  f = fixture();
  f.setSnapshot({
    ...f.getSnapshot(),
    foregroundOwn: false,
    foregroundForeign: true
  });
  f.setDeliveryMs(1000);
  await f.request('screensaverConfigure', {
    enabled: true,
    scope: 'global',
    mode: 'ambient'
  });
  f.setTime(2750);
  assert.equal(
    f.options().context().globalEligible,
    true,
    'slow Root checks must not age a foreground observation before it was made'
  );
  f.setTime(3500);
  assert.equal(
    f.options().context().globalEligible,
    false,
    'the observation still expires before authorizing a launch'
  );
  assert.equal(
    f.options().getOwner()?.stale,
    true,
    'a late poll must leave time for an existing global popup to recover'
  );
  for (const observedAtMs of [3499, 3501]) {
    f.setDeliveryMs(0);
    f.setSnapshot({ ...f.getSnapshot(), observedAtMs });
    assert.equal((await f.request('screensaverStatus')).available, false);
    assert.equal(
      f.options().getOwner(),
      null,
      'invalid timestamps revoke ownership'
    );
  }
  f.api.dispose();

  f = fixture();
  f.setSnapshot({ ...awake });
  await f.api.resume();
  f.setSnapshot({
    ...awake,
    owner: null,
    popupInstalled: false,
    validForMs: 0,
    retryable: true
  });
  assert.equal((await f.request('screensaverStatus')).available, false);
  assert.equal(
    f.options().getOwner()?.stale,
    true,
    'a Luna timeout can be retried'
  );
  f.setSnapshot({ ...awake });
  await f.api.resume();
  f.setReadFailed(true);
  assert.equal((await f.request('screensaverStatus')).available, false);
  assert.equal(f.options().getOwner()?.stale, true);
  f.setTime(4999);
  assert.equal((await f.request('screensaverStatus')).available, false);
  assert.equal(f.options().getOwner()?.stale, true);
  f.setTime(5000);
  assert.equal(
    f.options().getOwner(),
    null,
    'failed polls cannot extend the retry window'
  );
  f.setReadFailed(false);
  await f.api.resume();
  assert.equal(f.options().context().globalEligible, true);
  f.setTime(8000);
  f.setSnapshot({ ...awake, observedAtMs: 8000, validForMs: 200 });
  f.setDeliveryMs(700);
  assert.equal((await f.request('screensaverStatus')).available, false);
  assert.equal(f.options().getOwner()?.stale, true);
  f.setTime(9000);
  assert.equal(
    f.options().getOwner(),
    null,
    'a reply received expired cannot renew the retry window'
  );
  f.setDeliveryMs(0);
  f.setSnapshot({ ...awake });
  await f.api.resume();
  f.setReadFailed(true);
  await f.api.resume();
  await f.request('screensaverStop');
  assert.equal(f.options().getOwner(), null, 'Stop revokes the retry window');
  f.setReadFailed(false);
  await f.api.resume();
  f.setSnapshot({ ...awake, owner: null, validForMs: 0 });
  await f.api.resume();
  assert.equal(
    f.options().getOwner(),
    null,
    'an explicit owner loss revokes immediately'
  );
  f.api.dispose();

  f = fixture();
  await f.request('screensaverConfigure', {
    enabled: true,
    mode: 'photo',
    assetId: 'personal-photo'
  });
  await f.request('screensaverActivity');
  f.setSnapshot({ ...f.getSnapshot(), foregroundOwn: false });
  result = await f.request('screensaverPreview');
  assert.equal(result.started, false);
  assert.equal(f.options().getOwner(), null);
  assert.equal(
    f.canceled.length,
    1,
    'leaving known CYTV foreground ends observation'
  );
  f = fixture();
  await f.request('screensaverConfigure', {
    enabled: true,
    mode: 'photo',
    assetId: 'personal-photo'
  });
  await f.request('screensaverActivity');
  f.setTime(3000);
  assert.equal(
    f.options().getOwner(),
    null,
    'expired owner cache never grants lifecycle'
  );
  const count = f.operations.length;
  f.monitors[0]();
  await Promise.resolve();
  assert.equal(f.canceled.length, 1, 'expired observation ends polling');
  assert.equal(f.operations.length, count);
  f = fixture();
  await f.request('screensaverConfigure', { enabled: true });
  const denied = Object.assign({}, f.getSnapshot(), { owner: null });
  f.setSnapshot(denied);
  result = await f.request('screensaverPreview');
  assert.equal(result.started, false);
  await f.request('screensaverConfigure', { enabled: false });
  assert.equal(f.options().context().popupSupported, false);
  f = fixture();
  await f.request('screensaverConfigure', { enabled: true });
  await f.request('screensaverPreview');
  f.setSnapshot({ ...f.getSnapshot(), foregroundOwn: false, popupOwn: true });
  result = await f.request('screensaverStatus');
  assert.ok(
    f.options().getOwner(),
    'locally started popup keeps existing owner during startup'
  );
  result = await f.request('screensaverPreview');
  assert.equal(result.started, false, 'popup cannot authorize another start');
  f.setTime(12000);
  assert.equal(f.options().getOwner(), null);
  f = fixture();
  await f.request('screensaverConfigure', {
    enabled: true,
    mode: 'photo',
    assetId: 'personal-photo'
  });
  f.setSnapshot({ ...f.getSnapshot(), foregroundOwn: false, popupOwn: true });
  result = await f.request('screensaverPreview');
  assert.equal(result.started, false, 'unbound own popup grants no authority');
  f.setSnapshot({ ...f.getSnapshot(), foregroundOwn: true });
  result = await f.request('screensaverPreview');
  assert.equal(
    result.available,
    false,
    'underlying Home does not authorize an unbound popup'
  );
  assert.equal(result.started, false);
  f.api.dispose();
  assert.ok(f.calls.some((x) => x[0] === 'dispose'));
  for (const [mode, mediaUrl] of [
    ['photo', personalPhoto],
    ['video', personalVideo]
  ]) {
    f = fixture();
    await f.request('screensaverConfigure', {
      enabled: true,
      mode,
      assetId: 'personal-' + mode
    });
    await f.request('screensaverActivity');
    assert.equal(
      f.monitors.length,
      1,
      'personal selection arms idle without exposing a URL'
    );
    result = await f.request('screensaverPreview', { mediaUrl });
    assert.equal(
      result.started,
      true,
      'valid personal capability starts selected mode'
    );
    assert.equal(f.options().context().personalMediaUrl, mediaUrl);
    assert.equal(
      JSON.stringify(f.payloads).includes(mediaUrl),
      false,
      'URL never crosses runtime/persistence boundary'
    );
    assert.equal(
      JSON.stringify(result).includes(mediaUrl),
      false,
      'URL is not saved state'
    );
    await f.request('screensaverStop');
    assert.equal(f.options().context().personalMediaUrl, '');
    assert.equal(
      (await f.request('screensaverPreview')).started,
      false,
      'stopped URL cannot be reused'
    );
    await f.request('screensaverEligible', { mediaUrl });
    assert.equal(f.options().context().personalMediaUrl, mediaUrl);
    f.setSnapshot({
      ...f.getSnapshot(),
      owner: { ...f.getSnapshot().owner, generation: 8 }
    });
    await f.request('screensaverStatus');
    assert.equal(
      f.options().context().personalMediaUrl,
      '',
      'generation change clears capability'
    );
    assert.equal((await f.request('screensaverPreview')).started, false);
    for (const bad of [
      'file:///tmp/photo.jpg',
      'https://example.org/photo.jpg',
      personalVideo + '?x=1',
      42,
      '',
      undefined
    ]) {
      result = await f.request('screensaverPreview', { mediaUrl: bad });
      assert.equal(result.started, false);
      assert.equal(f.options().context().personalMediaUrl, '');
    }
    await f.request('screensaverPreview', { mediaUrl });
    await f.request('screensaverConfigure', { enabled: true, mode: 'clock' });
    assert.equal(
      f.options().context().personalMediaUrl,
      '',
      'reconfigure clears capability'
    );
    result = await f.request('screensaverPreview', { mediaUrl });
    assert.equal(result.started, false, 'clock cannot consume personal media');
    assert.equal(
      (await f.request('screensaverActivity', { mediaUrl })).returnValue,
      false
    );
    assert.equal(
      (await f.request('screensaverConfigure', { enabled: true, mediaUrl }))
        .returnValue,
      false
    );
    await f.request('screensaverConfigure', {
      enabled: true,
      mode,
      assetId: 'personal-' + mode
    });
    f.setSnapshot({ ...f.getSnapshot(), foregroundOwn: false });
    assert.equal(
      (await f.request('screensaverPreview', { mediaUrl })).started,
      false
    );
    assert.equal(
      f.options().context().personalMediaUrl,
      '',
      'foreign foreground never retains capability'
    );
    f.api.dispose();
    f = fixture();
    await f.request('screensaverConfigure', {
      enabled: true,
      mode,
      assetId: 'personal-' + mode
    });
    await f.request('screensaverPreview', { mediaUrl });
    f.setLaunchOK(false);
    f.options().launch('com.cleanyourtv.screensaver', {}, () => {});
    assert.equal(
      f.options().context().personalMediaUrl,
      '',
      'failed launch clears capability'
    );
    await f.request('screensaverPreview', { mediaUrl });
    f.setLaunchOK('throw');
    assert.doesNotThrow(() =>
      f.options().launch('com.cleanyourtv.screensaver', {}, () => {})
    );
    assert.equal(
      f.options().context().personalMediaUrl,
      '',
      'throwing launch clears capability'
    );
    await f.request('screensaverPreview', { mediaUrl });
    f.setSnapshot(null);
    await f.request('screensaverStatus');
    assert.equal(
      f.options().context().personalMediaUrl,
      '',
      'failed snapshot clears capability'
    );
    f.api.dispose();
  }
  console.log(
    'PASS Root screensaver registration: authenticated methods, verified owner, saved intent, local clock gates'
  );
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
