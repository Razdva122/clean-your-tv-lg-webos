'use strict';
const assert = require('assert');
const createHandlers = require('./handlers');
(async () => {
  let finish;
  const handlers = createHandlers(
    () => new Promise((r) => (finish = r)),
    null,
    null,
    async () => ({ content: true })
  );
  const busy = handlers.restore({});
  assert.deepStrictEqual(await handlers.status({ presentation: 'context' }), {
    returnValue: true,
    result: { content: true }
  });
  for (const payload of [
    { presentation: 'context', extra: true },
    { presentation: 'other' }
  ])
    assert.strictEqual((await handlers.status(payload)).returnValue, false);
  finish({});
  await busy;
  const context = require('./presentation-context');
  const card = (appId) => ({ appId, windowType: '_WEBOS_WINDOW_TYPE_CARD' });
  const overlay = {
    appId: 'com.cleanyourtv.root.preview',
    windowType: '_WEBOS_WINDOW_TYPE_OVERLAY'
  };
  let response = {
      returnValue: true,
      foregroundAppInfo: [overlay, card('youtube.leanback.v4')]
    },
    calls = 0;
  const service = (file, args, options, callback) => {
    calls++;
    assert.strictEqual(file, '/usr/bin/luna-send');
    assert.deepStrictEqual(args, [
      '-n',
      '1',
      'luna://com.webos.surfacemanager/getForegroundAppInfo',
      '{}'
    ]);
    assert.deepStrictEqual(options, { timeout: 1500, maxBuffer: 65536 });
    callback(null, JSON.stringify(response));
  };
  const query = context(service, () => 0);
  for (const [surfaces, want] of [
    [[overlay, card('youtube.leanback.v4')], true],
    [[card('com.webos.app.hdmi1')], true],
    [[card('com.webos.app.livetv')], true],
    [[{ ...card('youtube.leanback.v4'), visible: false }], false],
    [[card('youtube.leanback.v4'), card('com.cleanyourtv.root.preview')], null],
    [[], false],
    [[overlay], false],
    [[card('com.webos.app.home')], false],
    [[card('com.gathin.tvhome')], false],
    [[card('com.webos.app.cpcover')], false],
    [[card('com.webos.app.fullhome')], false],
    [[{ appId: 'org.player', windowType: '_WEBOS_WINDOW_TYPE_OVERLAY' }], null],
    [
      [
        card('youtube.leanback.v4'),
        {
          appId: 'com.palm.app.settings',
          windowType: '_WEBOS_WINDOW_TYPE_OVERLAY'
        }
      ],
      null
    ],
    [[{ ...card('youtube.leanback.v4'), pip: true }], null],
    [[{ appId: 'org.player' }], null],
    [null, null],
    [[{ ...card('org.player'), displayId: 1 }], false]
  ]) {
    response = { returnValue: true, foregroundAppInfo: surfaces };
    assert.strictEqual((await query()).content, want);
  }
  const popup = {
    appId: 'com.cleanyourtv.root.ribbon.popup',
    windowType: '_WEBOS_WINDOW_TYPE_POPUP'
  };
  // C3 reports display 0 and omits visible on both startup surfaces.
  const home = { ...overlay, displayId: 0, windowType: popup.windowType };
  const cover = {
    displayId: 0,
    appId: 'com.webos.app.cpcover',
    windowType: '_WEBOS_WINDOW_TYPE_COVERUI'
  };
  for (const surfaces of [
    [home, cover],
    [
      { ...cover, visible: true },
      { ...home, viewType: 'normal' }
    ],
    [home, cover, { ...card('player'), visible: false }]
  ]) {
    response = { returnValue: true, foregroundAppInfo: surfaces };
    const start = Date.now();
    const { sampledAt, ...facts } = await query();
    assert.ok(sampledAt >= start && sampledAt <= Date.now());
    assert.deepStrictEqual(facts, {
      content: null,
      ribbonVisible: false,
      loadingCover: true
    });
  }
  const rejected = [
    [cover],
    [home],
    [cover, cover],
    [home, home],
    [home, cover, card('player')],
    [home, cover, popup],
    [home, cover, home],
    [home, cover, cover],
    [home, cover, { ...card('player'), displayId: 1 }],
    [home, { ...cover, appId: 'other' }],
    [home, { ...cover, windowType: '_WEBOS_WINDOW_TYPE_CARD' }],
    [cover, { ...home, appId: popup.appId }],
    [cover, { ...home, windowType: overlay.windowType }]
  ];
  for (const change of [
    { visible: false },
    { visible: null },
    { displayId: 1 },
    { displayId: undefined },
    { displayId: '0' },
    { pip: true },
    { pip: 0 },
    { multiview: true },
    { multiview: 'false' },
    { viewType: 'pip' },
    { viewType: null }
  ]) {
    rejected.push(
      [home, { ...cover, ...change }],
      [cover, { ...home, ...change }]
    );
  }
  for (const surfaces of rejected) {
    response = { returnValue: true, foregroundAppInfo: surfaces };
    assert.ok(!('loadingCover' in (await query())), JSON.stringify(surfaces));
  }
  for (const [underlay, expected] of [
    ['youtube.leanback.v4', true],
    ['com.cleanyourtv.root.preview', false]
  ]) {
    response = {
      returnValue: true,
      foregroundAppInfo: [popup, card(underlay)]
    };
    const state = await query();
    if (expected) {
      assert.match(state.source, /^[a-f0-9]{32}$/);
      delete state.source;
    }
    assert.deepStrictEqual(state, {
      content: expected,
      ribbonVisible: true,
      ...(expected ? {} : { homeCard: true })
    });
  }
  response = {
    returnValue: true,
    foregroundAppInfo: [{ ...card('youtube.leanback.v4'), processId: '42' }]
  };
  const firstProcess = (await query()).source;
  assert.equal((await query()).source, firstProcess);
  response.foregroundAppInfo[0].processId = '43';
  assert.notEqual((await query()).source, firstProcess);
  const replies = [];
  const orderedReader = context(
    (file, args, options, done) => {
      replies.push((app) =>
        done(
          null,
          JSON.stringify({
            returnValue: true,
            foregroundAppInfo: Array.isArray(app) ? app : [card(app)]
          })
        )
      );
    },
    () => 0
  );
  const older = assert.rejects(orderedReader(1), /presentation-owner-lost/);
  const newer = orderedReader(2);
  replies[1]('player.b');
  const currentSource = (await newer).source;
  replies[0]('player.a');
  await older;
  const next = orderedReader(2);
  replies[2]('player.b');
  assert.equal((await next).source, currentSource);
  const unknown = orderedReader(2);
  replies[3](undefined);
  assert.equal((await unknown).content, null);
  const recovered = orderedReader(2);
  replies[4]('player.b');
  assert.equal((await recovered).source, currentSource);
  const staleCover = assert.rejects(
    orderedReader(2),
    /presentation-owner-lost/
  );
  const resumed = orderedReader(2);
  replies[6]('player.b');
  assert.equal((await resumed).source, currentSource);
  replies[5]([home, cover]);
  await staleCover;
  response = { returnValue: false, errorText: 'private' };
  assert.deepStrictEqual(await query(), { content: null });
  let before = calls;
  assert.deepStrictEqual(await context(service, () => 1)(), { content: null });
  assert.strictEqual(calls, before);
  for (const run of [
    (file, args, options, cb) => cb(Error('timeout'), ''),
    (file, args, options, cb) => cb(null, 'invalid json'),
    (file, args, options, cb) => cb(null, ' '.repeat(65537)),
    () => {
      throw Error('spawn failed');
    }
  ])
    assert.deepStrictEqual(await context(run, () => 0)(), { content: null });
  await checkRetirement(card, popup);
  console.log('presentation context tests passed');
})().catch((e) => {
  console.error(e);
  process.exit(1);
});

async function checkRetirement(card, popup) {
  const { PassThrough } = require('stream');
  const runtime = '/var/lib/clean-your-tv-root/runtime/cli.py';
  const home = 'com.cleanyourtv.root.preview';
  const tick = () => new Promise((resolve) => setImmediate(resolve));
  let stack,
    child,
    finish,
    input,
    reads = 0,
    workers = 0,
    delay = false,
    finishRead;
  const runner = (file, args, options, done) => {
    if (file === '/usr/bin/luna-send') {
      assert.equal(
        args[2],
        'luna://com.webos.surfacemanager/getForegroundAppInfo'
      );
      reads++;
      const read = () =>
        done(
          null,
          JSON.stringify({ returnValue: true, foregroundAppInfo: stack })
        );
      if (delay) {
        delay = false;
        finishRead = read;
      } else read();
      return;
    }
    assert.equal(file, '/owned/python');
    assert.deepEqual(args, [runtime, 'ribbon-retire']);
    assert.deepEqual(options, {
      timeout: 6000,
      maxBuffer: 4096,
      killSignal: 'SIGKILL'
    });
    workers++;
    input = '';
    child = { stdin: new PassThrough(), stdout: new PassThrough() };
    child.stdin.on('data', (chunk) => {
      input += chunk;
    });
    finish = done;
    return child;
  };
  const reader = require('./presentation-context')(
    runner,
    () => 0,
    () => '/owned/python',
    runtime
  );
  const api = createHandlers(async () => ({}), null, null, reader);
  const status = (epoch) =>
    api.status({
      presentation: 'context',
      ...(epoch === undefined ? {} : { epoch })
    });
  const retire = (epoch, source) =>
    api.enable({ presentation: 'retire', epoch, source });
  const ok = (result) => ({ returnValue: true, result });
  const lost = { returnValue: false, errorCode: 'presentation-owner-lost' };
  const retiring = { returnValue: false, errorCode: 'presentation-retiring' };
  stack = [card('qa.player')];
  assert.deepEqual(
    await retire(10, 'a'.repeat(32)),
    lost,
    'service restarted without an owner'
  );
  const original = (await status(10)).result.source;
  stack = [popup, card('qa.player')];
  for (const [epoch, source] of [
    [9, original],
    [11, original],
    [10, '0'.repeat(32)]
  ])
    assert.deepEqual(await retire(epoch, source), lost);
  assert.deepEqual(await retire(10, original), ok(false));
  for (const invalid of [-1, 0, 0.1, '10', Number.MAX_SAFE_INTEGER + 1])
    assert.equal((await status(invalid)).returnValue, false);
  assert.equal((await retire(10, home)).returnValue, false);
  for (const surfaces of [
    null,
    [popup],
    [card('different')],
    [popup, card('a'), card('b')]
  ]) {
    stack = surfaces;
    assert.deepEqual(await retire(10, original), ok(false));
  }
  assert.equal(workers, 0);
  // A transient read failure must not make an unchanged source look different.
  stack = [popup, card('qa.player')];
  const again = (await status(11)).result.source;
  stack = [popup, card('qa.media')];
  assert.notEqual((await status()).result.source, again);
  stack = [popup, card('qa.player')];
  assert.notEqual(
    (await status()).result.source,
    again,
    'A→B→A invalidates the old fullscreen fallback'
  );
  assert.deepEqual(
    await retire(11, again),
    ok(false),
    'the active underlying CARD is still A'
  );
  stack = [popup, card('a'), card('b')];
  assert.equal((await status()).result.content, null);
  stack = [popup, card('qa.player')];
  assert.deepEqual(await retire(11, again), ok(false));
  assert.equal(workers, 0);
  stack = [popup, card('qa.media')];
  let work = retire(11, again);
  await tick();
  assert.equal(workers, 1);
  child.stdout.write('re');
  assert.equal(input, '');
  delay = true;
  child.stdout.write('ady\n');
  assert.ok(finishRead);
  let completed = 0;
  const record = (p) =>
    p.then((v) => {
      completed++;
      return v;
    });
  const fresh = record(status(12)),
    stale = record(status(11)),
    plain = record(status());
  const waiting = reads;
  finishRead();
  await tick();
  assert.equal(input, '');
  assert.equal(child.stdin.writableEnded, true);
  assert.equal(completed, 0);
  assert.equal(reads, waiting);
  finish(null, 'ready\n{"returnValue":true,"result":false}\n');
  assert.deepEqual(await work, lost);
  const second = (await fresh).result.source;
  assert.deepEqual(await stale, lost);
  assert.equal((await plain).result.source, second);
  assert.deepEqual(await retire(11, again), lost);
  for (const cancel of [
    'hidden',
    'unknown',
    'unchanged',
    'restore',
    'timeout',
    'success'
  ]) {
    stack = [popup, card('qa.media')];
    const epoch =
      20 +
      [
        'hidden',
        'unknown',
        'unchanged',
        'restore',
        'timeout',
        'success'
      ].indexOf(cancel);
    const source = (await status(epoch)).result.source;
    stack = [popup, card('com.webos.app.home')];
    work = retire(epoch, source);
    await tick();
    assert.deepEqual(
      await retire(epoch, source),
      ok(false),
      'at most one worker'
    );
    if (cancel === 'timeout') {
      finish(Error('timeout'), '');
      assert.equal((await work).returnValue, false);
      continue;
    }
    if (cancel === 'hidden') stack = [card(home)];
    if (cancel === 'unknown') stack = null;
    if (cancel === 'unchanged') stack = [popup, card('qa.media')];
    if (cancel === 'restore') await api.restore({});
    child.stdout.write('ready\n');
    await tick();
    assert.equal(input, cancel === 'success' ? 'close\n' : '', cancel);
    finish(null, 'ready\n' + JSON.stringify(ok(cancel === 'success')));
    if (cancel !== 'success') {
      assert.deepEqual(await work, cancel === 'restore' ? lost : ok(false));
      continue;
    }
    // SAM already accepted close, but the original popup is still onscreen.
    let reported = false;
    stack = [popup, card('qa.media')];
    const newHome = status(epoch + 1).then((result) => {
      reported = true;
      return result;
    });
    // Firmware can keep composing the old surface for several hundred ms.
    await new Promise((resolve) => setTimeout(resolve, 420));
    assert.equal(reported, false);
    stack = [card('qa.media')];
    assert.deepEqual(await work, ok(true));
    const next = await newHome;
    assert.equal(next.result.ribbonVisible, false);
    assert.deepEqual(await retire(epoch, source), lost);
    // If even the bounded readback cannot confirm disappearance, subsequent
    // Home requests keep the fence until a fresh frame really lacks the popup.
    stack = [popup, card('qa.player')];
    work = retire(epoch + 1, next.result.source);
    await tick();
    child.stdout.write('ready\n');
    await tick();
    assert.equal(input, 'close\n');
    finish(null, 'ready\n' + JSON.stringify(ok(true)));
    assert.deepEqual(await work, retiring);
    assert.deepEqual(await status(epoch + 2), retiring);
    assert.deepEqual(await status(), retiring);
    const count = workers;
    assert.deepEqual(await retire(epoch + 1, next.result.source), lost);
    assert.equal(workers, count);
    stack = [card('qa.player')];
    assert.equal((await status(epoch + 3)).result.ribbonVisible, false);
  }
}
