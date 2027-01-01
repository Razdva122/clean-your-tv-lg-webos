const fs = require('fs'),
  vm = require('vm'),
  a = require('node:assert/strict'),
  { EventEmitter } = require('events'),
  legacyPing = require('../app/vendor/ws-legacy').prototype.ping;
const source = fs.readFileSync(require.resolve('../app/screen-watch'), 'utf8');
function setup(withPower, secure = true) {
  let seq = 0,
    timers = new Map(),
    logs = [],
    events = [],
    cards = [],
    power = [],
    resets = 0,
    reads = 0;
  class WS extends EventEmitter {
    constructor(url, opts) {
      super();
      this.url = url;
      this.sent = [];
      this.readyState = 1;
      // Substitute the transport, retaining the real legacy ws ping contract.
      this._sender = {
        ping: (data, mask, cb) => {
          this.pings = (this.pings || 0) + 1;
          if (cb) cb();
        }
      };
      WS.last = this;
    }
    send(v) {
      this.sent.push(JSON.parse(v));
    }
    terminate() {
      if (!this.ended) {
        this.ended = true;
        this.emit('close', 1006);
      }
    }
    ping(cb) {
      return legacyPing.call(this, cb);
    }
  }
  const sandbox = {
    module: { exports: {} },
    require(n) {
      return n === './state-permissions'
        ? Object.assign(
            () => (typeof secure === 'function' ? secure() : secure),
            {
              readConfiguration(directory, kind) {
                a.equal(directory, '/state');
                a.equal(kind, 'key');
                reads++;
                return '{"key":"private-test-key"}';
              }
            }
          )
        : n === 'fs'
          ? {}
          : n === 'os'
            ? {
                networkInterfaces: () => ({
                  lo: [
                    { internal: true, family: 'IPv4', address: '127.0.0.1' }
                  ],
                  wlan: [
                    { internal: false, family: 'IPv4', address: '192.0.2.50' }
                  ]
                })
              }
            : WS;
    },
    setTimeout(f, ms) {
      timers.set(++seq, { f, ms });
      return seq;
    },
    clearTimeout(i) {
      timers.delete(i);
    },
    setInterval(f, ms) {
      timers.set(++seq, { f, ms, interval: true });
      return seq;
    },
    clearInterval(i) {
      timers.delete(i);
    }
  };
  vm.runInNewContext(source, sandbox);
  let watcher = sandbox.module.exports(
    '/state',
    (x) => logs.push(x),
    (x, ribbonWindow) => {
      events.push(x);
      if (ribbonWindow) cards.push(ribbonWindow);
    },
    () => resets++,
    withPower ? (x) => power.push(x) : undefined
  );
  return {
    watcher,
    WS,
    logs,
    events,
    cards,
    power,
    timers,
    resets: () => resets,
    reads: () => reads
  };
}
let t = setup(),
  s = t.WS.last;
a.equal(s.url, 'wss://192.0.2.50:3001');
s.emit('open');
a.equal(s.sent[0].payload['client-key'], 'private-test-key');
a.deepEqual(
  Array.from(s.sent[0].payload.manifest.permissions),
  [
    'READ_APP_STATUS',
    'READ_RUNNING_APPS',
    'READ_POWER_STATE',
    'CONTROL_POWER',
    'READ_INSTALLED_APPS',
    'READ_INPUT_DEVICE_LIST',
    'CONTROL_INPUT_MEDIA_PLAYBACK'
  ],
  'screen watcher and inventory retain the same full SSAP permission set'
);

s.emit('message', JSON.stringify({ type: 'registered' }));
a.equal(s.sent[1].type, 'subscribe');
s.emit(
  'message',
  JSON.stringify({
    id: 'foreground',
    type: 'response',
    payload: { appId: 'app' }
  })
);
const initialResets = t.resets();
const pauseReplies = [];
a.equal(
  t.watcher.pausePlayback((state) => pauseReplies.push(state)),
  true
);
const pause = s.sent.at(-1);
a.equal(pause.uri, 'ssap://media.controls/pause');
a.deepEqual(pause.payload, {});
s.emit(
  'message',
  JSON.stringify({
    id: pause.id,
    type: 'error',
    error: '401 insufficient permissions'
  })
);
a.equal(
  t.resets(),
  initialResets,
  'optional pause rejection cannot retire the foreground monitor'
);
a.deepEqual(pauseReplies, ['refused']);
a.equal(
  t.watcher.pausePlayback((state) => pauseReplies.push(state)),
  true
);
s.emit(
  'message',
  JSON.stringify({
    id: pause.id,
    type: 'response',
    payload: { returnValue: true }
  })
);
a.deepEqual(pauseReplies, ['refused']);
s.emit(
  'message',
  JSON.stringify({
    id: s.sent.at(-1).id,
    type: 'response',
    payload: { returnValue: true }
  })
);
a.deepEqual(pauseReplies, ['refused', 'acknowledged']);
const overlapping = [];
const identifiers = [0, 1].map((n) => {
  a.equal(
    t.watcher.pausePlayback((state) => overlapping.push([n, state])),
    true
  );
  return s.sent.at(-1).id;
});
for (const n of [1, 0])
  s.emit(
    'message',
    JSON.stringify({
      id: identifiers[n],
      type: 'response',
      payload: { returnValue: !!n }
    })
  );
a.deepEqual(overlapping, [
  [1, 'acknowledged'],
  [0, 'refused']
]);
a.deepEqual(t.events, ['app']);
a.equal([...t.timers.values()].filter((x) => x.interval).length, 1);
t.watcher.close();
a.equal(t.watcher.pausePlayback(), false);
s.emit(
  'message',
  JSON.stringify({ id: 'foreground', payload: { appId: 'com.webos.app.home' } })
);
a.deepEqual(t.events, ['app']);
a.equal(t.timers.size, 0);
a.equal(JSON.stringify(t.logs).includes('private-test-key'), false);
t = setup();
s = t.WS.last;
s.emit(
  'message',
  JSON.stringify({ type: 'error', error: '401 insufficient permissions' })
);
a.equal(t.timers.size, 0);
t = setup();
s = t.WS.last;
s.terminate();
a.equal([...t.timers.values()][0].ms, 10000);
console.log(
  'PASS: local endpoint, registration, subscription, stop, key redaction, permanent error, reconnect'
);

t = setup(true);
s = t.WS.last;
s.emit(
  'message',
  JSON.stringify({
    id: 'power',
    type: 'response',
    payload: { state: 'Suspend' }
  })
);
s.emit('message', JSON.stringify({ type: 'registered' }));
a.equal(s.sent[1].id, 'power');
for (const flags of [{ subscribed: false }, { returnValue: false }])
  s.emit(
    'message',
    JSON.stringify({
      id: 'power',
      type: 'response',
      payload: { state: 'Suspend', ...flags }
    })
  );
a.deepEqual(t.power, [], 'a rejected subscription cannot arm a wake');
s.emit(
  'message',
  JSON.stringify({
    id: 'power',
    type: 'response',
    payload: { returnValue: true, state: 'Active Standby' }
  })
);
a.equal(t.power[0].state, 'Active Standby');
s.emit(
  'message',
  JSON.stringify({ id: 'power', type: 'error', error: '403 access denied' })
);
a.equal(s.ended, undefined);
t.watcher.close();
s.emit(
  'message',
  JSON.stringify({ id: 'power', payload: { state: 'Active' } })
);
a.equal(t.power.length, 1);
console.log(
  'PASS: power subscription, isolated permission failure, stopped power callback'
);

t = setup(false, false);
a.equal(t.WS.last, undefined);
a.equal(t.logs[0].reason, 'state-permissions');
a.equal(t.reads(), 0);
a.equal(t.timers.size, 1, 'unsafe boot permissions must schedule recovery');
t.watcher.close();
a.equal(t.timers.size, 0, 'stop cancels pending permission recovery');
let safe = false;
t = setup(true, () => safe);
function retryPermissionCheck() {
  const [id, timer] = [...t.timers.entries()][0];
  t.timers.delete(id);
  timer.f();
}
retryPermissionCheck();
a.equal(t.WS.last, undefined);
a.equal(t.reads(), 0, 'never read the key while state is unsafe');
a.equal(t.timers.size, 1);
a.equal([...t.timers.values()][0].ms, 20000);
safe = true;
retryPermissionCheck();
s = t.WS.last;
a.ok(s, 'monitor connects after boot permissions become safe');
a.equal(t.reads(), 1);
s.emit('open');
s.emit('message', JSON.stringify({ type: 'registered' }));
s.emit(
  'message',
  JSON.stringify({ id: 'foreground', payload: { appId: 'app' } })
);
s.emit(
  'message',
  JSON.stringify({ id: 'power', payload: { state: 'Active' } })
);
a.deepEqual(t.events, ['app']);
a.equal(t.power[0].state, 'Active');
a.equal(JSON.stringify(t.logs).includes('private-test-key'), false);
t.watcher.close();
a.equal(t.timers.size, 0);
console.log(
  'PASS: unsafe boot retries without key access, recovery enables foreground/power monitoring, stop cancels retries'
);

function registered() {
  const t = setup(true),
    s = t.WS.last;
  s.emit('open');
  s.emit('message', JSON.stringify({ type: 'registered' }));
  return { t, s };
}
function foregroundRequest(t, s, results) {
  t.watcher.foreground((v) => results.push(v));
  return s.sent.at(-1);
}
function fireTimer(t, ms) {
  const entry = [...t.timers.entries()].find(
    ([, v]) => v.ms === ms && !v.interval
  );
  a.ok(entry, 'expected ' + ms + 'ms timer');
  t.timers.delete(entry[0]);
  entry[1].f();
}
{
  const t = setup(),
    out = [];
  a.equal(typeof t.watcher.foreground, 'function');
  t.watcher.foreground((v) => out.push(v));
  a.deepEqual(out, [null]);
  a.equal(t.WS.last.sent.length, 0);
  t.watcher.close();
}
{
  const { t, s } = registered(),
    out = [];
  const request = foregroundRequest(t, s, out);
  a.equal(request.type, 'request');
  a.equal(
    request.uri,
    'ssap://com.webos.applicationManager/getForegroundAppInfo'
  );
  a.deepEqual(request.payload, {});
  a.notEqual(request.id, 'foreground');
  a.equal([...t.timers.values()].filter((v) => v.ms === 800).length, 1);
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: 'wrong-id',
      payload: { appId: 'wrong' }
    })
  );
  a.deepEqual(out, []);
  const second = [];
  t.watcher.foreground((v) => second.push(v));
  a.deepEqual(second, [null]);
  a.equal(s.sent.at(-1).id, request.id);
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: request.id,
      payload: { appId: 'test.app' }
    })
  );
  a.deepEqual(out, ['test.app']);
  a.deepEqual(t.events, [], 'fresh reply is not a subscription event');
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: request.id,
      payload: { appId: 'late' }
    })
  );
  a.deepEqual(out, ['test.app']);
  a.equal([...t.timers.values()].filter((v) => v.ms === 800).length, 0);
  t.watcher.close();
}
{
  const { t, s } = registered(),
    passive = [],
    active = [];
  t.watcher.foreground((value) => passive.push(value), true);
  const old = s.sent.at(-1);
  const next = foregroundRequest(t, s, active);
  a.deepEqual(
    passive,
    [null],
    'physical Home immediately takes the one-shot read slot'
  );
  s.emit(
    'message',
    JSON.stringify({ type: 'error', id: old.id, error: '403 denied' })
  );
  a.equal(
    s.ended,
    undefined,
    'retired preparation reply cannot disconnect the real Home request'
  );
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: next.id,
      payload: { appId: 'youtube.leanback.v4' }
    })
  );
  a.deepEqual(active, ['youtube.leanback.v4']);
  t.watcher.close();
}
for (const bad of [
  { type: 'error', error: '403 denied' },
  { type: 'response', payload: { returnValue: false, appId: 'bad' } },
  { type: 'response', payload: { returnValue: 'true', appId: 'bad' } },
  { type: 'response', payload: { appId: 7 } },
  { type: 'response', payload: { appId: '' } },
  { type: 'response', payload: null },
  { type: 'event', payload: { appId: 'bad' } }
]) {
  const { t, s } = registered(),
    out = [],
    q = foregroundRequest(t, s, out);
  s.emit('message', JSON.stringify({ ...bad, id: q.id }));
  a.deepEqual(out, [null]);
  a.equal(s.ended, undefined, 'one-shot refusal must not stop subscriptions');
  t.watcher.close();
}
for (const invalid of ['not-json', 'null', '[]']) {
  const { t, s } = registered(),
    out = [];
  foregroundRequest(t, s, out);
  s.emit('message', invalid);
  a.deepEqual(out, [null]);
  t.watcher.close();
}
{
  const { t, s } = registered(),
    out = [],
    q = foregroundRequest(t, s, out);
  fireTimer(t, 800);
  a.deepEqual(out, [null]);
  const newer = [],
    next = foregroundRequest(t, s, newer);
  a.notEqual(next.id, q.id);
  s.emit(
    'message',
    JSON.stringify({ type: 'response', id: q.id, payload: { appId: 'stale' } })
  );
  a.deepEqual(newer, []);
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: next.id,
      payload: { returnValue: true, appId: 'current' }
    })
  );
  a.deepEqual(newer, ['current']);
  t.watcher.close();
}
for (const reason of ['close', 'error', 'stop', 'global-error', 'pairing']) {
  const { t, s } = registered(),
    out = [],
    q = foregroundRequest(t, s, out);
  if (reason === 'close') s.terminate();
  if (reason === 'error')
    s.emit('error', Object.assign(Error('network'), { code: 'EIO' }));
  if (reason === 'stop') t.watcher.close();
  if (reason === 'global-error')
    s.emit(
      'message',
      JSON.stringify({ type: 'error', error: '500 disconnected' })
    );
  if (reason === 'pairing')
    s.emit('message', JSON.stringify({ payload: { pairingType: 'PROMPT' } }));
  a.deepEqual(out, [null], reason);
  s.emit(
    'message',
    JSON.stringify({ type: 'response', id: q.id, payload: { appId: 'late' } })
  );
  a.deepEqual(out, [null], reason);
  t.watcher.close();
  a.equal(t.timers.size, 0);
}
{
  const { t, s } = registered(),
    out = [],
    q = foregroundRequest(t, s, out);
  s.terminate();
  a.deepEqual(out, [null]);
  fireTimer(t, 10000);
  const newerSocket = t.WS.last;
  a.notEqual(newerSocket, s);
  const unready = [];
  t.watcher.foreground((v) => unready.push(v));
  a.deepEqual(unready, [null]);
  newerSocket.emit('open');
  newerSocket.emit('message', JSON.stringify({ type: 'registered' }));
  const newer = [],
    next = foregroundRequest(t, newerSocket, newer);
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: next.id,
      payload: { appId: 'old-socket' }
    })
  );
  s.emit('close', 1006);
  s.emit('error', Error('old'));
  a.deepEqual(newer, []);
  newerSocket.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id: next.id,
      payload: { appId: 'new-socket' }
    })
  );
  a.deepEqual(newer, ['new-socket']);
  t.watcher.close();
}
{
  const { t, s } = registered(),
    out = [];
  s.send = () => {
    throw Error('send failure');
  };
  t.watcher.foreground((v) => out.push(v));
  a.deepEqual(out, [null]);
  t.watcher.close();
}
{
  const { t, s } = registered(),
    out = [],
    q = foregroundRequest(t, s, out),
    oldTimer = [...t.timers.values()].find((v) => v.ms === 800).f;
  s.emit(
    'message',
    JSON.stringify({ type: 'response', id: q.id, payload: { appId: 'first' } })
  );
  const newer = [],
    next = foregroundRequest(t, s, newer);
  oldTimer();
  a.deepEqual(newer, [], 'queued old timer cannot settle a newer request');
  s.emit(
    'message',
    JSON.stringify({ id: 'power', type: 'error', error: '403 isolated' })
  );
  a.deepEqual(newer, []);
  s.emit(
    'message',
    JSON.stringify({
      id: 'foreground',
      type: 'response',
      payload: { appId: 'subscription' }
    })
  );
  a.deepEqual(t.events, ['subscription']);
  a.deepEqual(newer, []);
  s.emit(
    'message',
    JSON.stringify({
      id: next.id,
      type: 'response',
      payload: { appId: 'fresh' }
    })
  );
  a.deepEqual(newer, ['fresh']);
  a.deepEqual(t.events, ['subscription']);
  t.watcher.close();
}
for (const state of [2, 3]) {
  // Power-off: the socket can stop being OPEN before close clears the timer.
  const t = setup(),
    s = t.WS.last;
  s.emit('open');
  s.emit('message', JSON.stringify({ type: 'registered' }));
  s.emit(
    'message',
    JSON.stringify({
      id: 'foreground',
      type: 'response',
      payload: { appId: 'app' }
    })
  );
  const beat = [...t.timers.values()].find((x) => x.interval).f,
    resets = t.resets();
  s.readyState = state;
  a.doesNotThrow(
    beat,
    'heartbeat on socket state ' + state + ' must not throw'
  );
  a.equal(s.ended, undefined);
  beat();
  a.equal(s.ended, true, 'a missed pong still terminates the socket');
  a.equal(t.resets(), resets + 1, 'termination resets the foreground state');
  a.equal([...t.timers.values()].filter((x) => x.interval).length, 0);
  fireTimer(t, 10000);
  a.notEqual(t.WS.last, s, 'a failed heartbeat still allows reconnection');
  t.watcher.close();
  a.equal(t.timers.size, 0);
}
{
  const { t, s } = registered();
  s.emit(
    'message',
    JSON.stringify({ id: 'foreground', payload: { appId: 'app' } })
  );
  const beat = [...t.timers.values()].find((x) => x.interval).f;
  beat();
  a.equal(s.pings, 1, 'the heartbeat invokes the legacy ws ping sender');
  s.emit('pong');
  beat();
  a.equal(s.pings, 2, 'a pong permits the next heartbeat');
  a.equal(s.ended, undefined, 'a responsive socket stays connected');
  beat();
  a.equal(s.ended, true, 'a missing pong still terminates an OPEN socket');
  t.watcher.close();
  a.equal(t.timers.size, 0);
}
console.log(
  'PASS: legacy ws CLOSING/CLOSED heartbeat, reconnect, pong and timeout'
);
console.log(
  'PASS: fresh registered foreground request, correlation, timeout, reset/close/errors, stale socket and single settlement'
);

t = setup(true);
s = t.WS.last;
s.emit('message', JSON.stringify({ type: 'registered' }));
a.equal(
  s.sent.some(
    (request) => request.type === 'subscribe' && request.payload.extraInfo
  ),
  false
);
const windowsSeen = [];
t.watcher.setForegroundDiagnostics((windows) => windowsSeen.push(windows));
const extra = s.sent.at(-1);
a.equal(extra.type, 'subscribe');
a.equal(extra.payload.extraInfo, true);
a.equal(extra.uri, s.sent.find((request) => request.id === 'foreground').uri);
t.watcher.foreground((id) => a.equal(id, 'youtube.leanback.v4'));
const normal = s.sent.at(-1);
const windows = [
  { appId: 'youtube.leanback.v4', windowType: '_WEBOS_WINDOW_TYPE_CARD' },
  { appId: 'com.webos.app.fullhome', windowType: '_WEBOS_WINDOW_TYPE_HOME' }
];
const sendWindows = (socket, id, list = windows) =>
  socket.emit(
    'message',
    JSON.stringify({
      id,
      type: 'response',
      payload: { foregroundAppInfo: list }
    })
  );
sendWindows(s, extra.id);
s.emit(
  'message',
  JSON.stringify({
    id: normal.id,
    type: 'response',
    payload: { appId: 'youtube.leanback.v4' }
  })
);
a.deepEqual(JSON.parse(JSON.stringify(windowsSeen)), [windows]);
a.deepEqual(t.events, []);
s.emit(
  'message',
  JSON.stringify({
    id: extra.id,
    type: 'error',
    error: '403 access denied'
  })
);
a.equal(s.ended, undefined);
s.terminate();
[...t.timers.values()][0].f();
const reconnected = t.WS.last;
reconnected.emit('message', JSON.stringify({ type: 'registered' }));
const resumed = reconnected.sent.at(-1);
a.equal(resumed.payload.extraInfo, true);
a.notEqual(resumed.id, extra.id);
sendWindows(reconnected, resumed.id);
t.watcher.setForegroundDiagnostics(null);
const unsubscribe = reconnected.sent.at(-1);
a.equal(unsubscribe.type, 'unsubscribe');
a.equal(unsubscribe.id, resumed.id);
sendWindows(reconnected, resumed.id);
a.equal(windowsSeen.length, 2);
t.watcher.close();
console.log('PASS: diagnostic windows are isolated, resubscribed, and stopped');

// The one-shot IR decision must not borrow diagnostics or displace a context query.
t = setup();
s = t.WS.last;
s.emit('message', JSON.stringify({ type: 'registered' }));
const lg = {
  appId: 'com.webos.app.home',
  windowType: '_WEBOS_WINDOW_TYPE_CARD'
};
const ribbonWindow = {
  appId: 'click.cytv.overlay',
  windowType: '_WEBOS_WINDOW_TYPE_OVERLAY'
};
// An extended subscription replaces scalar foreground on some TVs. A
// visible card under CYTV is evidence for handoff only, never for Back.
{
  const c = setup();
  const socket = c.WS.last;
  socket.emit('message', JSON.stringify({ type: 'registered' }));
  sendWindows(socket, 'home-layout');
  sendWindows(socket, 'home-windows');
  const player = windows[0];
  const owner = { ...ribbonWindow, params: { cytvHome: { generation: 42 } } };
  for (const list of [
    [player, { ...owner, hidden: true }],
    [player, { ...owner, displayId: 2 }],
    [player, { ...owner, appId: 'another.ribbonWindow' }],
    [player, owner, lg],
    [player, owner, owner],
    [{ ...player, pip: true }, owner],
    [{ ...player, multiview: true }, owner],
    [player, { ...owner, params: { cytvHome: {} } }],
    [{ ...player, visible: false }, owner]
  ])
    sendWindows(socket, 'home-windows', list);
  a.deepEqual(c.cards, []);
  sendWindows(socket, 'home-windows', [owner, player, windows[1]]);
  a.equal(c.events.at(-1), null);
  a.equal(c.cards.length, 1);
  a.equal(c.cards[0].appId, player.appId);
  a.equal(c.cards[0].generation, 42);
  c.watcher.close();
}
// G6 can initially report only the CYTV ribbonWindow as the primary app. Do not
// require a preceding fullhome HOME layout or change the routing stream.
{
  const c = setup();
  const socket = c.WS.last;
  socket.emit('message', JSON.stringify({ type: 'registered' }));
  const changes = [];
  const evidence = [];
  c.watcher.setOverlayObserver(
    (card) => changes.push(card.appId),
    (state) => evidence.push(state)
  );
  const first = socket.sent.at(-1);
  a.equal(first.type, 'subscribe');
  a.equal(first.payload.extraInfo, true);
  const hint = (card) => {
    sendWindows(socket, first.id, [card, ribbonWindow]);
    const read = socket.sent.at(-1);
    a.equal(read.type, 'request');
    a.equal(read.payload.extraInfo, true);
    return read.id;
  };
  const stale = hint(windows[0]);
  const baseline = hint(lg);
  sendWindows(socket, stale, [windows[0], ribbonWindow]);
  a.deepEqual(changes, []);
  sendWindows(socket, baseline, [lg, ribbonWindow]);
  sendWindows(socket, hint(windows[0]), [lg, ribbonWindow]);
  const expired = hint(windows[0]);
  const timeout = [...c.timers.values()].find((t) => t.ms === 400);
  a.ok(timeout);
  timeout.f();
  sendWindows(socket, expired, [windows[0], ribbonWindow]);
  const partial = hint(windows[0]);
  socket.emit(
    'message',
    JSON.stringify({
      id: partial,
      type: 'response',
      payload: { appId: windows[0].appId }
    })
  );
  const interrupted = hint(windows[0]);
  sendWindows(socket, first.id, [
    lg,
    ribbonWindow,
    { ...ribbonWindow, appId: 'settings' }
  ]);
  sendWindows(socket, interrupted, [windows[0], ribbonWindow]);
  a.deepEqual(changes, [lg.appId]);
  sendWindows(socket, hint(windows[0]), [windows[0], ribbonWindow]);
  a.deepEqual(changes, [lg.appId, windows[0].appId]);
  c.watcher.setOverlayObserver(null);
  a.deepEqual(socket.sent.at(-1), { type: 'unsubscribe', id: first.id });
  sendWindows(socket, first.id, [lg, ribbonWindow]);
  a.equal(changes.length, 2);
  a.deepEqual(evidence, [
    'subscribing',
    'read-replaced',
    'read-mismatch',
    'read-timeout',
    'read-invalid',
    'read-replaced',
    'layout-unconfirmed'
  ]);
  c.watcher.setOverlayObserver(
    () => a.fail('denied observation'),
    (state) => evidence.push(state)
  );
  const next = socket.sent.at(-1);
  a.notEqual(next.id, first.id);
  socket.emit(
    'message',
    JSON.stringify({ type: 'error', id: next.id, error: '403' })
  );
  a.equal(evidence.at(-1), 'rejected');
  a.equal(socket.ended, undefined);
  c.watcher.setOverlayObserver(() => {});
  const active = socket.sent.at(-1);
  sendWindows(socket, active.id, [lg]);
  a.equal(socket.sent.at(-1), active, 'WAM can still be opening');
  sendWindows(socket, active.id, [lg, ribbonWindow]);
  sendWindows(socket, active.id, [lg]);
  a.deepEqual(socket.sent.at(-1), { type: 'unsubscribe', id: active.id });
  a.deepEqual(c.events, []);
  c.watcher.close();
}
let answer;
function probe() {
  answer = undefined;
  t.watcher.homeSurface((value) => {
    answer = value;
  }, 5);
  const sent = s.sent.at(-1);
  a.equal(sent.payload.extraInfo, true);
  a.equal(sent.type, 'request');
  return sent.id;
}
function replyWindows(id, list, appId = lg.appId) {
  s.emit(
    'message',
    JSON.stringify({
      type: 'response',
      id,
      payload: { appId, foregroundAppInfo: list }
    })
  );
}
let primary;
t.watcher.foreground((id) => {
  primary = id;
});
const pendingId = s.sent.at(-1).id;
replyWindows(probe(), [lg, ribbonWindow]);
a.equal(answer, true);
replyWindows(pendingId, [lg]);
a.equal(primary, lg.appId);
replyWindows(probe(), [lg]);
a.equal(answer, false);
for (const entry of [
  { ...ribbonWindow, visible: false },
  { ...ribbonWindow, hidden: true },
  { ...ribbonWindow, displayId: 2 },
  { ...ribbonWindow, appId: ribbonWindow.appId + '.ribbon' },
  { ...ribbonWindow, windowType: lg.windowType }
]) {
  replyWindows(probe(), [lg, entry]);
  a.notEqual(answer, true);
}
replyWindows(probe(), [lg, ribbonWindow, null]);
a.equal(answer, null);
replyWindows(probe(), [lg, ribbonWindow], 'other.app');
a.equal(answer, 'other');
// Some firmware returns a list without a top-level appId.
sendWindows(s, probe(), [lg, ribbonWindow]);
a.equal(answer, true);
sendWindows(s, probe(), [lg]);
a.equal(answer, false);
sendWindows(s, probe(), [{ ...lg, appId: 'other.app' }]);
a.equal(answer, 'other');
sendWindows(s, probe(), [ribbonWindow]);
a.equal(answer, true);
replyWindows(probe(), [lg, { ...ribbonWindow, obscured: true }]);
a.equal(answer, false);
replyWindows(probe(), [
  lg,
  { ...ribbonWindow, params: { cytvHome: { generation: 4 } } }
]);
a.equal(
  answer,
  null,
  'do not treat an explicit stale generation as the current ribbonWindow'
);
const stale = probe();
[...t.timers.values()].find((x) => x.ms === 400).f();
a.equal(answer, null);
const live = probe();
replyWindows(stale, [lg, ribbonWindow]);
a.equal(answer, undefined);
s.emit(
  'message',
  JSON.stringify({
    id: live,
    type: 'error',
    error: '403 extraInfo unavailable'
  })
);
a.equal(answer, null);
a.equal(s.ended, undefined);
const last = probe();
t.watcher.close();
replyWindows(last, [lg, ribbonWindow]);
a.notEqual(answer, true);
a.equal(t.timers.size, 0);
console.log(
  'PASS: fresh IR ribbonWindow requests stay independent and bounded'
);

const test = require('node:test');
const fullHomeWindow = windows[1];
function registeredWatcher() {
  const watch = setup();
  const socket = watch.WS.last;
  socket.emit('message', JSON.stringify({ type: 'registered' }));
  return { watch, socket, startup: socket.sent.at(-1).id };
}
function foregroundReply(socket, id, payload) {
  socket.emit('message', JSON.stringify({ id, type: 'response', payload }));
}

test('an explicitly unsubscribed window reply leaves scalar foreground active', () => {
  const { watch, socket, startup } = registeredWatcher();
  sendWindows(socket, startup);
  const extended = socket.sent.at(-1);
  a.equal(extended.type, 'subscribe');
  foregroundReply(socket, extended.id, {
    subscribed: false,
    foregroundAppInfo: [fullHomeWindow]
  });
  foregroundReply(socket, 'foreground', { appId: 'live.app' });
  a.equal(
    socket.sent.some((message) => message.type === 'unsubscribe'),
    false
  );
  a.deepEqual(watch.events, ['live.app']);
  watch.watcher.close();
});

test('a rejected live window stream falls back to scalar on reconnect', () => {
  const { watch, socket, startup } = registeredWatcher();
  sendWindows(socket, startup);
  const extended = socket.sent.at(-1);
  sendWindows(socket, extended.id, [fullHomeWindow]);
  a.deepEqual(watch.events, [null, fullHomeWindow.appId]);
  foregroundReply(socket, extended.id, {
    subscribed: false,
    foregroundAppInfo: [fullHomeWindow]
  });
  a.equal(socket.ended, true);
  [...watch.timers.values()].find((timer) => timer.ms === 10000).f();
  const resumedSocket = watch.WS.last;
  resumedSocket.emit('message', JSON.stringify({ type: 'registered' }));
  watch.watcher.probeHomeLayout();
  a.deepEqual(
    resumedSocket.sent.map((message) => message.id),
    ['foreground']
  );
  foregroundReply(resumedSocket, 'foreground', { appId: 'live.app' });
  a.equal(watch.events.at(-1), 'live.app');
  watch.watcher.close();
});

test('a second Home layout probe ignores startup responses and runs only once', () => {
  const { watch, socket, startup } = registeredWatcher();
  a.equal(typeof watch.watcher.probeHomeLayout, 'function');
  watch.watcher.probeHomeLayout();
  const followup = socket.sent.at(-1);
  a.equal(followup.type, 'request');
  a.equal(followup.payload.extraInfo, true);
  a.notEqual(followup.id, startup);
  sendWindows(socket, startup);
  a.equal(socket.sent.at(-1), followup);
  sendWindows(socket, followup.id, [lg]);
  watch.watcher.probeHomeLayout();
  a.equal(socket.sent.at(-1), followup);
  foregroundReply(socket, 'foreground', { appId: 'live.app' });
  a.deepEqual(watch.events, ['live.app']);
  watch.watcher.close();
});

test('a fresh second probe can recognize fullscreen LG Home after the startup deadline', () => {
  const { watch, socket, startup } = registeredWatcher();
  [...watch.timers.values()].find((timer) => timer.ms === 1000).f();
  sendWindows(socket, startup, [fullHomeWindow]);
  a.equal(socket.sent.at(-1).id, startup);
  watch.watcher.probeHomeLayout();
  const followup = socket.sent.at(-1).id;
  sendWindows(socket, followup, [fullHomeWindow]);
  const extended = socket.sent.at(-1);
  a.equal(extended.type, 'subscribe');
  sendWindows(socket, extended.id, [fullHomeWindow]);
  a.deepEqual(watch.events, [null, fullHomeWindow.appId]);
  watch.watcher.close();
});

test('a visible CYTV ribbonWindow over raw fullscreen LG Home is the current Home', () => {
  const { watch, socket } = registeredWatcher();
  function check(list, appId, expected) {
    let result;
    watch.watcher.homeSurface((value) => {
      result = value;
    }, 5);
    foregroundReply(socket, socket.sent.at(-1).id, {
      appId,
      foregroundAppInfo: list
    });
    a.equal(result, expected);
  }
  check([fullHomeWindow, ribbonWindow], fullHomeWindow.appId, true);
  check([fullHomeWindow, ribbonWindow], undefined, true);
  check(
    [fullHomeWindow, { ...ribbonWindow, displayId: 2 }],
    fullHomeWindow.appId,
    false
  );
  check(
    [fullHomeWindow, { ...ribbonWindow, hidden: true }],
    fullHomeWindow.appId,
    false
  );
  check([fullHomeWindow, ribbonWindow], 'other.app', 'other');
  watch.watcher.close();
});

test('fresh Home-only Back probe carries the confirmed app to fullscreen Home transition', () => {
  const { watch, socket } = registeredWatcher();
  foregroundReply(socket, 'foreground', { appId: 'watched.app' });
  watch.watcher.probeHomeLayout();
  sendWindows(socket, socket.sent.at(-1).id, [fullHomeWindow]);
  a.deepEqual(watch.events, ['watched.app', fullHomeWindow.appId]);
  sendWindows(socket, socket.sent.at(-1).id, [fullHomeWindow]);
  a.deepEqual(watch.events, [
    'watched.app',
    fullHomeWindow.appId,
    null,
    fullHomeWindow.appId
  ]);
  watch.watcher.close();
});

test('only an uninterrupted app observation can make a Back probe emit Home', () => {
  for (const [origin, newer, layout] of [
    [undefined, undefined, [fullHomeWindow]],
    [fullHomeWindow.appId, undefined, [fullHomeWindow]],
    [lg.appId, undefined, [fullHomeWindow]],
    [ribbonWindow.appId, undefined, [fullHomeWindow]],
    ['com.webos.app.cpcover', undefined, [fullHomeWindow]],
    ['watched.app', 'different.app', [fullHomeWindow]],
    ['watched.app', 'watched.app', [fullHomeWindow]],
    ['watched.app', '', [fullHomeWindow]],
    ['watched.app', undefined, windows]
  ]) {
    const { watch, socket } = registeredWatcher();
    if (origin !== undefined)
      foregroundReply(socket, 'foreground', { appId: origin });
    watch.watcher.probeHomeLayout();
    const followup = socket.sent.at(-1);
    if (newer !== undefined)
      foregroundReply(socket, 'foreground', { appId: newer });
    const scalar = watch.events.slice();
    sendWindows(socket, followup.id, layout);
    a.deepEqual(watch.events, scalar);
    a.equal(socket.sent.at(-1).type, 'subscribe');
    watch.watcher.close();
  }
});

test('#1182: only a confirmed LG Settings or Input overlay on the ribbonWindow display is a handoff hint', () => {
  const c = setup(),
    socket = c.WS.last,
    seen = [];
  socket.emit('message', JSON.stringify({ type: 'registered' }));
  c.watcher.setOverlayObserver((x) => seen.push(x.panelOverlay));
  const subscription = socket.sent.at(-1).id;
  for (const appId of [
    'com.palm.app.settings',
    'com.webos.app.quicksettings',
    'com.webos.app.quickinputpicker',
    'com.webos.app.homeconnect-overlay'
  ]) {
    const overlay = { appId, windowType: '_WEBOS_WINDOW_TYPE_OVERLAY' };
    for (const invalid of [
      { hidden: true },
      { visible: false },
      { obscured: true },
      { displayId: 2 },
      { appId: 'other' },
      { windowType: '_WEBOS_WINDOW_TYPE_CARD' }
    ]) {
      const before = socket.sent.length;
      sendWindows(socket, subscription, [
        lg,
        ribbonWindow,
        { ...overlay, ...invalid }
      ]);
      a.equal(socket.sent.length, before);
    }
    sendWindows(socket, subscription, [lg, ribbonWindow, overlay]);
    const read = socket.sent.at(-1);
    a.equal(read.type, 'request');
    sendWindows(socket, read.id, [lg, ribbonWindow]);
    a.ok(!seen.includes(appId));
    sendWindows(socket, subscription, [lg, ribbonWindow, overlay]);
    sendWindows(socket, socket.sent.at(-1).id, [overlay, ribbonWindow, lg]);
    a.equal(seen.at(-1), appId);
  }
  a.equal(seen.length, 4);
  a.deepEqual(c.events, []);
  c.watcher.close();
});

test('#1182: settings over one card and resident LG Home still require a matching display and overlay', () => {
  const c = setup(),
    socket = c.WS.last,
    seen = [];
  socket.emit('message', JSON.stringify({ type: 'registered' }));
  c.watcher.setOverlayObserver((x) => seen.push(x.panelOverlay));
  const subscription = socket.sent.at(-1).id;
  const overlay = {
    appId: 'com.webos.app.quicksettings',
    windowType: '_WEBOS_WINDOW_TYPE_OVERLAY'
  };
  for (const extra of [
    lg,
    ribbonWindow,
    overlay,
    { ...windows[1], displayId: 2 }
  ]) {
    const before = socket.sent.length;
    sendWindows(socket, subscription, [
      windows[0],
      ribbonWindow,
      overlay,
      extra
    ]);
    a.equal(socket.sent.length, before);
  }
  const stack = [...windows, ribbonWindow, overlay];
  sendWindows(socket, subscription, stack);
  a.equal(socket.sent.at(-1).type, 'request');
  sendWindows(socket, socket.sent.at(-1).id, [
    ...windows,
    ribbonWindow,
    { ...overlay, appId: 'com.palm.app.settings' }
  ]);
  a.deepEqual(seen, []);
  sendWindows(socket, subscription, stack);
  sendWindows(socket, socket.sent.at(-1).id, stack.slice().reverse());
  a.deepEqual(seen, [overlay.appId]);
  a.deepEqual(c.events, []);
  c.watcher.close();
});

test('#1182: G6 LG and tuner cards can only establish absence of AirPlay under the ribbonWindow', () => {
  const { watch, socket } = registeredWatcher();
  const seen = [];
  watch.watcher.setOverlayObserver((x) => seen.push(x));
  const sub = socket.sent.at(-1).id;
  const tuner = { ...lg, appId: 'com.webos.app.livetv' };
  for (const bad of [
    { appId: 'other' },
    { pip: true },
    { displayId: 1 },
    { hidden: true },
    { multiview: true },
    { viewType: 'split' }
  ]) {
    const before = socket.sent.length;
    sendWindows(socket, sub, [lg, { ...tuner, ...bad }, ribbonWindow]);
    a.equal(socket.sent.length, before);
  }
  sendWindows(socket, sub, [lg, tuner, ribbonWindow]);
  a.equal(socket.sent.at(-1).type, 'request');
  sendWindows(socket, socket.sent.at(-1).id, [lg, ribbonWindow]);
  a.equal(seen.length, 0);
  sendWindows(socket, sub, [lg, tuner, ribbonWindow]);
  sendWindows(socket, socket.sent.at(-1).id, [ribbonWindow, tuner, lg]);
  a.equal(seen[0].tunerPair, true);
  a.equal(seen[0].appId, undefined);
  const airplay = { ...lg, appId: 'airplay' };
  sendWindows(socket, sub, [ribbonWindow, airplay]);
  sendWindows(socket, socket.sent.at(-1).id, [airplay, ribbonWindow]);
  a.equal(seen[1].appId, 'airplay');
  a.deepEqual(watch.events, []);
  watch.watcher.close();
});

test('#687: distinguish the stock Home ribbon from navigation and ambiguous layouts', () => {
  const { watch, socket } = registeredWatcher();
  const source = 'youtube.leanback.v4';
  const card = { appId: source, windowType: '_WEBOS_WINDOW_TYPE_CARD' };
  const bar = {
    appId: 'com.webos.app.home',
    windowType: '_WEBOS_WINDOW_TYPE_HOME'
  };
  function read(list, appId, origin) {
    let result;
    watch.watcher.homeSurface(
      (value) => {
        result = value;
      },
      5,
      origin
    );
    foregroundReply(socket, socket.sent.at(-1).id, {
      appId,
      foregroundAppInfo: list
    });
    return result;
  }
  a.equal(read([card, bar], source, source), 'ribbon');
  a.equal(read([bar, card], undefined, source), 'ribbon');
  a.equal(read([card, bar], source, undefined), 'other');
  for (const list of [
    [card],
    [card, bar, ribbonWindow],
    [card, fullHomeWindow],
    [{ ...card, appId: 'another.app' }, bar],
    [card, { ...bar, hidden: true }],
    [card, { ...bar, displayId: 1 }],
    [{ ...card, pip: true }, bar]
  ]) {
    a.notEqual(read(list, source, source), 'ribbon');
  }
  a.notEqual(read([card, bar], 'another.app', source), 'ribbon');
  watch.watcher.close();
});
