const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const HomePresentation = require('../launcher/home-presentation');

function host(
  initial,
  theme = 'builtin:ribbon',
  beforeInstall,
  clock = {},
  prefixedVisibility = false,
  userAgent = '',
  usePalm = false,
  fullscreen = false,
  beforeController
) {
  const doc = new EventTarget();
  const win = new EventTarget();
  const root = {},
    body = {},
    events = [],
    permits = [],
    progress = [],
    handoffs = [],
    calls = [];
  const reports = [];
  win.document = doc;
  win.navigator = { userAgent };
  doc.documentElement = {
    setAttribute: (k, v) => (root[k] = v),
    getAttribute: (name) =>
      name === 'data-cytv-window' && fullscreen ? 'card' : null
  };
  doc.body = { setAttribute: (k, v) => (body[k] = v) };
  doc[prefixedVisibility ? 'webkitHidden' : 'hidden'] = false;
  win.HomePresentation = HomePresentation;
  win.close = () => events.push('close');
  win.localStorage = { getItem: () => null };
  win.PalmServiceBridge = class {
    call(uri, raw) {
      if (uri === 'luna://com.gathin.tvhome.renewal/presentationProgress') {
        progress.push(JSON.parse(raw));
        this.onservicecallback('{"returnValue":true}');
        return;
      }
      if (uri.endsWith('/presentationOutcome')) {
        reports.push(JSON.parse(raw));
        return;
      }
      if (uri === 'luna://com.gathin.tvhome.renewal/presentationHandoff') {
        this.args = JSON.parse(raw);
        this.reply = (result) => this.onservicecallback(JSON.stringify(result));
        handoffs.push(this);
        return;
      }
      assert.equal(
        uri,
        'luna://com.gathin.tvhome.renewal/ribbonPresentationContext'
      );
      permits.push(this);
    }
    cancel() {
      this.cancelled = true;
    }
  };
  win[usePalm ? 'PalmSystem' : 'webOSSystem'] = {
    launchParams: initial,
    activate: () => events.push('show'),
    hide: () => events.push('hide')
  };
  win.ThemeManager = { current: () => ({ id: theme, trial: false }) };
  win.HomeWallpaper = { suspend() {}, resume() {} };
  vm.runInNewContext(
    fs.readFileSync(require.resolve('../launcher/page-visibility'), 'utf8'),
    { window: win, document: doc }
  );
  if (beforeController) beforeController(doc, win);
  vm.runInNewContext(
    fs.readFileSync(require.resolve('../launcher/no-root-window'), 'utf8'),
    { window: win, document: doc, Date, setTimeout, clearTimeout, ...clock }
  );
  const send = (type, detail) =>
    doc.dispatchEvent(Object.assign(new Event(type), { detail }));
  const physical = (n) => ({ cytvHome: { reason: 'home', generation: n } });
  if (beforeInstall) beforeInstall(doc, win, send);
  const controller = win.installNoRootWindow((uri, args, reply, timeout) =>
    calls.push({ uri, args, reply, timeout })
  );
  function render() {
    win.RootLauncherRendered = true;
    send('ribbon-rendered');
  }
  function context(n) {
    return {
      returnValue: true,
      eligible: true,
      content: true,
      generation: n,
      observedAgeMs: 1,
      session: 'a'.repeat(32),
      sourceRevision: 1
    };
  }
  return {
    win,
    doc,
    send,
    physical,
    controller,
    render,
    context,
    calls,
    progress,
    permits,
    handoffs,
    reports,
    events,
    mode: () => body['data-home-presentation']
  };
}
const lease = {
  returnValue: true,
  subscribed: true,
  session: 'a'.repeat(32),
  generation: 4
};
function popup(physical = true, theme = 'builtin:classic') {
  let now = 5000;
  const h = host('{}', theme, undefined, { Date: { now: () => now } });
  h.send('webOSLaunch', physical ? h.physical(4) : { reason: 'startup' });
  h.render();
  if (physical) {
    assert.match(h.calls[0].uri, /status$/);
    h.calls.shift().reply({ returnValue: true });
    h.calls[0].reply({ ...h.context(4), handoffSupported: true });
  }
  assert.equal(h.mode(), theme === 'builtin:ribbon' ? 'overlay' : 'full');
  const stream = h.handoffs[0];
  assert.ok(stream, 'observe external launches while the popup is visible');
  assert.deepEqual(
    stream.args,
    physical
      ? { subscribe: true, session: lease.session, generation: 4 }
      : { subscribe: true }
  );
  stream.reply(lease);
  assert.deepEqual(h.events, ['show'], 'subscription is not a transition');
  h.transition = (extra = {}) =>
    stream.reply({ ...lease, observedAt: ++now, ...extra });
  return h;
}
test('#1182: Home reactivates Liquid Glass and only the new panel handoff can hide it', () => {
  const h = popup(true, 'builtin:liquid-glass');
  h.send('webOSRelaunch', h.physical(5));
  h.calls.at(-1).reply({ ...h.context(5), handoffSupported: true });
  assert.equal(h.mode(), 'full');
  assert.deepEqual(h.events, ['show', 'show']);
  h.transition();
  assert.equal(h.mode(), 'full');
  const current = { ...lease, generation: 5 };
  h.handoffs[1].reply(current);
  h.handoffs[1].reply({ ...current, observedAt: 5001 });
  assert.deepEqual(h.events, ['show', 'show', 'hide']);
  assert.equal(h.calls.at(-1).args.generation, 5);
});
test('#1136: a confirmed external streaming launch uncovers the new app without Back', () => {
  for (const [physical, theme] of [
    [true, 'builtin:classic'],
    [true, 'builtin:ribbon'],
    [false, 'builtin:classic']
  ]) {
    const h = popup(physical, theme);
    h.win.dispatchEvent(new Event('blur'));
    assert.deepEqual(h.events, ['show'], 'blur alone is inconclusive');
    h.transition();
    assert.equal(h.mode(), 'closed');
    assert.equal(h.handoffs[0].cancelled, true);
    assert.deepEqual(h.events, ['show', 'hide']);
    if (physical) {
      assert.match(h.calls.at(-1).uri, /presentationDismissed$/);
      assert.equal(h.calls.at(-1).args.generation, 4);
    } else assert.deepEqual(h.calls, []);
    h.transition();
    assert.deepEqual(h.events, ['show', 'hide']);
  }
});
test('#1136: another launch, stale notice or revoked subscription cannot dismiss Home', () => {
  for (const bad of [
    { observedAt: 5000 },
    { observedAt: 10000 },
    { observedAt: 1 },
    { observedAt: '5001' },
    { generation: 7 },
    { session: 'b'.repeat(32) },
    { subscribed: false },
    { returnValue: false }
  ]) {
    const h = popup();
    h.transition(bad);
    assert.equal(h.mode(), 'full', JSON.stringify(bad));
  }
  for (const exit of ['hidden', 'pagehide', 'back', 'relaunch']) {
    const h = popup();
    if (exit === 'hidden') {
      h.doc.hidden = true;
      h.send('visibilitychange');
    }
    if (exit === 'pagehide') h.win.dispatchEvent(new Event('pagehide'));
    if (exit === 'back') h.controller.dismiss();
    if (exit === 'relaunch') h.send('webOSRelaunch', {});
    assert.equal(h.handoffs[0].cancelled, true, exit);
    const events = h.events.slice();
    h.transition();
    assert.deepEqual(h.events, events, exit);
  }
});
test('#1136: unsupported Helper and an invalid first reply preserve ordinary Home and Back', () => {
  for (const first of [
    { returnValue: false },
    { ...lease, observedAt: 5500 },
    { ...lease, session: 'invalid' }
  ]) {
    const h = host('{"reason":"startup"}', 'builtin:classic', undefined, {
      Date: { now: () => 6000 }
    });
    h.render();
    const stream = h.handoffs[0];
    stream.reply(first);
    assert.ok(stream.cancelled);
    assert.equal(h.mode(), 'full');
    assert.equal(h.controller.dismiss(), true);
    h.send('webOSRelaunch', h.physical(4));
    h.calls[0].reply(h.context(4));
    assert.equal(h.handoffs.length, 1, 'old Helper does not advertise support');
    assert.deepEqual(h.events, ['show', 'hide', 'show']);
  }
});
test('#1136: the tile acknowledgement still owns an in-flight launch', () => {
  const h = popup();
  const launch = h.controller.beginLaunch();
  const secondLaunch = h.controller.beginLaunch();
  h.transition();
  assert.equal(h.mode(), 'full');
  h.controller.launchFailed(launch);
  assert.equal(h.handoffs.length, 1, 'another tile still owns the handoff');
  h.controller.launchFailed(secondLaunch);
  assert.equal(h.handoffs[0].cancelled, true);
  assert.deepEqual(h.handoffs[1].args, { subscribe: true });
  h.transition();
  assert.equal(h.mode(), 'full', 'late notice from the failed launch');
  const fresh = { ...lease, session: 'b'.repeat(32) };
  h.handoffs[1].reply(fresh);
  h.handoffs[1].reply({ ...fresh, observedAt: 5002 });
  assert.deepEqual(h.events, ['show', 'hide']);
  const success = popup();
  const second = success.controller.beginLaunch();
  success.transition();
  assert.equal(success.controller.dismissAfterLaunch(second), true);
  assert.deepEqual(success.events, ['show', 'hide']);
  const newer = popup();
  const old = newer.controller.beginLaunch();
  newer.send('webOSRelaunch', {});
  newer.controller.beginLaunch();
  newer.controller.launchFailed(old);
  assert.equal(newer.handoffs.length, 2);
  assert.ok(!newer.handoffs[1].cancelled);
});
test('ordinary launch renders once after appearance is ready; physical relaunch uses only own context', () => {
  const h = host('{}');
  h.send('webOSLaunch', {});
  h.render();
  assert.equal(h.mode(), 'full');
  h.send('webOSRelaunch', h.physical(4));
  assert.equal(
    h.calls[0].uri,
    'luna://com.gathin.tvhome.renewal/ribbonPresentationContext'
  );
  h.calls[0].reply(h.context(4));
  assert.equal(h.mode(), 'overlay');
  assert.equal(h.controller.dismiss(undefined, true), true);
  assert.equal(h.mode(), 'closed');
  assert.equal(
    h.calls[1].uri,
    'luna://com.gathin.tvhome.renewal/presentationDismissed'
  );
  assert.equal(h.calls[1].args.generation, 4);
  assert.equal(h.calls[1].args.directBack, true);
  assert.deepEqual(h.events, ['show', 'show', 'hide']);
});
test('a late cold launch and a superseded reply cannot reopen Home', () => {
  const h = host('{}');
  h.send('webOSRelaunch', h.physical(4));
  h.send('webOSLaunch', {});
  h.render();
  h.send('webOSRelaunch', h.physical(5));
  h.calls[0].reply(h.context(4));
  h.calls[1].reply(h.context(4));
  assert.ok(!h.events.includes('show'));
});
test('a late launch acknowledgement cannot dismiss a newer Home activation', () => {
  const h = host('{"reason":"startup"}', 'builtin:liquid-glass');
  h.render();
  const first = h.controller.token();
  h.send('webOSRelaunch', h.physical(4));
  h.calls[0].reply(h.context(4));
  assert.equal(h.mode(), 'full');
  assert.equal(h.controller.dismissAfterLaunch(first), false);
  assert.equal(h.mode(), 'full');
});
test('Back cancels an outstanding private lookup without acknowledging an unverified generation', () => {
  const h = host('{}');
  h.send('webOSLaunch', h.physical(4));
  h.render();
  assert.equal(h.controller.dismiss(), true);
  h.calls[0].reply(h.context(4));
  assert.deepEqual(h.events, ['hide']);
  assert.equal(h.calls.length, 1);
});

test('hiding before the renderer loads cancels only the older cold activation', () => {
  const h = host('{}', 'builtin:ribbon', (doc, win, send) => {
    send('webOSLaunch', {});
    doc.hidden = true;
    send('visibilitychange');
  });
  h.render();
  assert.deepEqual(h.events, []);
  h.send('webOSRelaunch', h.physical(11));
  h.calls[0].reply(h.context(11));
  assert.deepEqual(h.events, ['show']);
});
test('a visibility change before the first launch does not consume that launch', () => {
  const h = host('{}', 'builtin:ribbon', (doc, _win, send) => {
    doc.hidden = true;
    send('visibilitychange');
    doc.hidden = false;
    send('visibilitychange');
    send('webOSLaunch', { cytvHome: { reason: 'home', generation: 12 } });
  });
  h.render();
  assert.match(h.calls[0].uri, /status$/);
  h.calls.shift().reply({ returnValue: true });
  assert.equal(
    h.calls[0]?.uri,
    'luna://com.gathin.tvhome.renewal/ribbonPresentationContext'
  );
  h.calls[0].reply(h.context(12));
  assert.equal(h.mode(), 'overlay');
  assert.deepEqual(h.events, ['show']);
});

test('pagehide before the first launch retires that document', () => {
  const h = host('{}', 'builtin:ribbon', (_doc, win, send) => {
    win.dispatchEvent(new Event('pagehide'));
    send('webOSLaunch', { cytvHome: { reason: 'home', generation: 12 } });
  });
  h.render();
  assert.deepEqual(h.calls, []);
  assert.deepEqual(h.events, []);
});

test('WebKit visibility clears a pending cold activation before the renderer loads', () => {
  const h = host(
    '{}',
    'builtin:ribbon',
    (doc, win, send) => {
      send('webOSLaunch', {});
      doc.webkitHidden = true;
      send('webkitvisibilitychange');
    },
    undefined,
    true
  );
  h.render();
  assert.deepEqual(h.events, []);
  h.doc.webkitHidden = false;
  h.send('webOSRelaunch', h.physical(11));
  h.calls[0].reply(h.context(11));
  assert.deepEqual(h.events, ['show']);
});
test('blur cancels a stale lookup even if WAM keeps the document visible', () => {
  const h = host('{"reason":"startup"}');
  h.render();
  h.send('webOSRelaunch', h.physical(13));
  h.win.dispatchEvent(new Event('blur'));
  h.calls[0].reply(h.context(13));
  assert.equal(h.mode(), 'closed');
  assert.equal(h.events.filter((x) => x === 'show').length, 1);
});
test('#1084: a cold context timeout gets one fresh lookup without hiding the popup', () => {
  for (const result of [
    'valid',
    'stale',
    'back',
    'timeout',
    'superseded',
    'blur'
  ]) {
    let now = 807;
    const h = host('{}', 'builtin:classic', undefined, {
      Date: { now: () => now }
    });
    h.send('webOSLaunch', h.physical(4));
    h.render();
    assert.match(h.calls[0].uri, /status$/);
    h.calls.shift().reply({ returnValue: true });
    now += 1900;
    h.calls[0].reply({ returnValue: false, bridgeTimeout: true });
    assert.equal(h.calls.length, 2);
    assert.deepEqual(h.events, []);
    assert.equal(h.mode(), 'closed');
    if (result === 'back') h.controller.dismiss();
    if (result === 'blur') h.win.dispatchEvent(new Event('blur'));
    if (result === 'superseded') h.send('webOSRelaunch', h.physical(5));
    now += result === 'timeout' ? 1900 : 173;
    h.calls[1].reply(
      result === 'timeout'
        ? { returnValue: false, bridgeTimeout: true }
        : h.context(result === 'stale' ? 3 : 4)
    );
    assert.equal(h.mode(), result === 'valid' ? 'full' : 'closed');
    if (result === 'superseded') h.calls[2].reply(h.context(5));
    assert.deepEqual(
      h.events,
      result === 'valid' || result === 'superseded'
        ? ['show']
        : result === 'blur'
          ? []
          : ['hide']
    );
  }
});

test('#1079: a busy Helper can release its channel after the first Home lookup budget', () => {
  for (const outcome of ['fresh', 'stale', 'busy', 'back', 'hidden']) {
    let now = 1000,
      wake;
    const h = host('{}', 'builtin:classic', undefined, {
      Date: { now: () => now },
      setTimeout: (fn, delay) => {
        wake = () => {
          now += delay;
          fn();
        };
        return 1;
      },
      clearTimeout() {
        wake = null;
      }
    });
    h.send('webOSLaunch', h.physical(21));
    h.render();
    assert.match(h.calls[0].uri, /status$/);
    h.calls.shift().reply({ returnValue: true });
    const busy = { returnValue: false, errorText: 'Home control busy' };
    now += 1820;
    h.calls[0].reply(busy);
    assert.deepEqual(h.events, [], 'do not hide the popup on contention');
    assert.equal(h.mode(), 'closed');
    wake();
    if (outcome === 'back') h.controller.dismiss();
    if (outcome === 'hidden') {
      h.doc.hidden = true;
      h.send('visibilitychange');
    }
    if (outcome === 'busy') now = 4730;
    h.calls[1].reply(
      outcome === 'busy' ? busy : h.context(outcome === 'stale' ? 20 : 21)
    );
    assert.deepEqual(
      h.events,
      outcome === 'fresh' ? ['show'] : outcome === 'hidden' ? [] : ['hide']
    );
    assert.equal(h.calls.length, 2);
    assert.equal(h.mode(), outcome === 'fresh' ? 'full' : 'closed');
  }
});

test('a busy lookup that wakes after its deadline releases the focused window', () => {
  let now = 1000,
    wake;
  const h = host('{"reason":"startup"}', 'builtin:ribbon', undefined, {
    Date: { now: () => now },
    setTimeout: (fn) => {
      wake = fn;
      return 1;
    },
    clearTimeout() {}
  });
  h.render();
  h.send('webOSRelaunch', h.physical(21));
  h.calls[0].reply({ returnValue: false, errorText: 'Home control busy' });
  now += 2001;
  wake();
  assert.deepEqual(h.events, ['show', 'hide']);
  assert.equal(h.controller.dismiss(), false);
});

test('hidden preparation stays passive, including a late prepare over an active or pending Home', async () => {
  const warm = { cytvPrepareHome: true, cytvPrepareGeneration: 19 };
  const h = host(JSON.stringify(warm));
  h.permits[0].onservicecallback(JSON.stringify(h.context(19)));
  await h.controller.startTheme({ start: (present) => present() }, () =>
    Promise.resolve()
  );
  h.send('webOSLaunch', {});
  assert.equal(h.mode(), 'closed');
  assert.deepEqual(h.events, []);
  h.send('webOSRelaunch', h.physical(20));
  assert.equal(h.controller.acceptsInput(461), true);
  assert.equal(h.controller.acceptsInput(39), false);
  h.send('webOSRelaunch', warm);
  h.calls[0].reply(h.context(20));
  assert.equal(h.mode(), 'overlay');
  assert.equal(h.controller.acceptsInput(), true);
  h.send('webOSRelaunch', warm);
  assert.deepEqual(h.events, ['show']);
  assert.equal(h.mode(), 'overlay');
  h.controller.dismiss();
  h.send('webOSRelaunch', warm);
  assert.equal(h.mode(), 'closed');
  assert.deepEqual(h.events, ['show', 'hide']);
});

test('passive preload leaves preview recovery to an authenticated or ordinary Home', async () => {
  const h = host('{"cytvPrepareHome":true,"cytvPrepareGeneration":7}');
  h.permits[0].onservicecallback(JSON.stringify(h.context(7)));
  h.win.localStorage = { getItem: () => 'saved-preview' };
  let recoveries = 0;
  const appearance = h.controller.startTheme(
    {
      start(present) {
        ++recoveries;
        return present();
      }
    },
    () => {}
  );
  assert.equal(recoveries, 0);
  h.send('webOSRelaunch', h.physical(8));
  h.calls[0].reply(h.context(7));
  assert.equal(recoveries, 0);
  h.send('webOSRelaunch', {});
  await appearance;
  assert.equal(recoveries, 1);
  assert.equal(h.mode(), 'full');
});

test('a hidden document can be evicted without recording a failed visible theme boot', async () => {
  const h = host('{"cytvPrepareHome":true,"cytvPrepareGeneration":30}');
  h.permits[0].onservicecallback(JSON.stringify(h.context(30)));
  const frames = [];
  h.win.requestAnimationFrame = (f) => frames.push(f);
  const entries = new Map();
  h.win.localStorage = {
    getItem: (k) => entries.get(k) || null,
    removeItem: (k) => entries.delete(k)
  };
  const key = 'tvhome.theme.trial.v1';
  const marker = JSON.stringify({ kind: 'boot', id: 'builtin:ribbon' });
  h.controller.armBootMarker(() => entries.set(key, marker), marker);
  await h.controller.startTheme({ start: (present) => present() }, () =>
    Promise.resolve()
  );
  assert.equal(entries.size, 0);
  h.send('webOSRelaunch', h.physical(31));
  assert.equal(entries.size, 0);
  h.calls[0].reply(h.context(31));
  assert.equal(entries.get(key), marker);
  assert.equal(h.mode(), 'overlay');
  // A deliberately hidden window may not receive another frame before eviction.
  h.controller.dismiss();
  assert.equal(entries.size, 0);
  entries.set(key, 'later-theme-preview');
  frames.shift()();
  frames.shift()();
  assert.equal(entries.get(key), 'later-theme-preview');
});

test('ordinary startup keeps crash recovery but an orderly hide clears only its boot marker', () => {
  const marker = JSON.stringify({ kind: 'boot', id: 'builtin:liquid-glass' });
  for (const timing of ['before', 'after', 'new-preview']) {
    const h = host('{"reason":"startup"}', 'builtin:liquid-glass');
    const storage = new Map();
    const key = 'tvhome.theme.trial.v1';
    h.win.localStorage = {
      getItem: (k) => storage.get(k) || null,
      removeItem: (k) => storage.delete(k)
    };
    function leave() {
      h.doc.hidden = true;
      h.send('visibilitychange');
    }
    if (timing === 'before') leave();
    h.controller.armBootMarker(() => storage.set(key, marker), marker);
    if (timing !== 'before') {
      assert.equal(
        storage.get(key),
        marker,
        'an abrupt crash retains its marker'
      );
      if (timing === 'new-preview') storage.set(key, 'new-preview');
      leave();
    }
    assert.equal(
      storage.get(key),
      timing === 'new-preview' ? timing : undefined,
      timing
    );
  }
});

test('superseded preload still expires without an actual relaunch', () => {
  let expire;
  const h = host(
    '{"cytvPrepareHome":true,"cytvPrepareGeneration":7}',
    'builtin:classic',
    null,
    {
      setTimeout(fn, ms) {
        assert.equal(ms, 1800);
        expire = fn;
        return 1;
      },
      clearTimeout() {
        expire = null;
      }
    }
  );
  h.permits[0].onservicecallback('{"returnValue":false,"superseded":true}');
  assert.deepEqual(h.events, []);
  expire();
  assert.deepEqual(h.events, ['close']);
});

test('a stopped or replaced preparation owner closes only the still passive instance', () => {
  const params = '{"cytvPrepareHome":true,"cytvPrepareGeneration":7}';
  const stopped = host(params);
  stopped.permits[0].onservicecallback('{"returnValue":false}');
  assert.deepEqual(stopped.events, ['close']);
  const newer = host(params);
  newer.send('webOSRelaunch', newer.physical(8));
  newer.permits[0].onservicecallback('{"returnValue":false}');
  newer.render();
  newer.calls[0].reply(newer.context(8));
  assert.deepEqual(newer.events, ['show']);
  let wake;
  const changed = host(params, 'builtin:ribbon', null, {
    setTimeout(fn) {
      wake = fn;
      return 1;
    },
    clearTimeout() {}
  });
  changed.permits[0].onservicecallback(JSON.stringify(changed.context(7)));
  wake();
  changed.permits[1].onservicecallback(
    JSON.stringify({ ...changed.context(9), session: 'b'.repeat(32) })
  );
  assert.deepEqual(changed.events, ['close']);
});

const webOS4UA =
  'Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/53.0.2785.34 Safari/537.36 WebAppManager';
function coldPopup(setup, initial = '{}', ua = webOS4UA, pair = true, early) {
  return host(
    initial,
    'builtin:classic',
    (doc, win, send) => {
      doc.visibilityState = 'launching';
      if (setup) setup(doc, win, send);
      send('DOMContentLoaded');
    },
    {},
    false,
    ua,
    false,
    false,
    (doc, win) => {
      win.CYTVTwoPackage = pair;
      if (early) {
        win.CYTVScreenHost = {
          retire() {},
          show(item) {
            win.offer = item.generation;
          }
        };
        doc.documentElement.getAttribute = () => 'popup';
        vm.runInNewContext(
          fs.readFileSync(require.resolve('../homebrew/cold-launch'), 'utf8'),
          { window: win, document: doc }
        );
        doc.dispatchEvent(
          Object.assign(new Event('webOSLaunch'), { detail: early })
        );
      }
    }
  );
}

test('#1379: launching webOS 4 pair with no launch event opens exactly once', () => {
  const h = coldPopup();
  h.render();
  assert.equal(h.mode(), 'full');
  assert.equal(h.controller.acceptsInput(39), true);
  h.send('webOSLaunch', {});
  assert.deepEqual(h.events, ['show']);
  assert.deepEqual(h.calls, []);
});

test('#1379: DOM readiness cannot activate passive or retired windows', () => {
  for (const h of [
    coldPopup((doc) => {
      doc.visibilityState = 'hidden';
      doc.hidden = true;
    }),
    coldPopup((doc) => {
      doc.visibilityState = 'visible';
      doc.hasFocus = () => true;
    }),
    coldPopup((doc, win, send) => {
      doc.hidden = true;
      send('visibilitychange');
      doc.hidden = false;
    }),
    coldPopup(undefined, '{}', webOS4UA, false),
    coldPopup((doc, win) => win.dispatchEvent(new Event('pagehide'))),
    coldPopup((doc, win, send) => send('webOSLaunch', { preload: true })),
    coldPopup(undefined, '{"ribbonPreload":true}'),
    coldPopup(undefined, 'invalid'),
    coldPopup(undefined, '{}', webOS4UA.replace('53.', '68.'))
  ]) {
    h.render();
    assert.ok(!h.controller.acceptsInput(39));
    assert.ok(!h.events.includes('show'));
  }
});

test('#1379: capture an early screensaver offer without opening Home', () => {
  const h = coldPopup(undefined, '{}', webOS4UA, true, {
    cytvScreensaver: { generation: 2 }
  });
  h.render();
  assert.equal(h.win.offer, 2);
  assert.ok(!h.controller.acceptsInput(39));
  assert.equal(h.win.takeColdHomeLaunch, undefined);
});

test('#1379: late native parameters still require physical Home validation', () => {
  const h = coldPopup((doc, win) => {
    win.webOSSystem.launchParams = JSON.stringify({
      cytvHome: { reason: 'home', generation: 4 }
    });
  });
  h.render();
  assert.ok(!h.controller.acceptsInput(39));
  assert.match(h.calls[0].uri, /status$/);
  h.calls.shift().reply({ returnValue: true });
  h.calls.shift().reply(h.context(4));
  assert.equal(h.mode(), 'full');
});

test('webOS 4 popup closes on dismiss so focus returns to the app', () => {
  let now = 5000;
  const h = host(
    '{}',
    'builtin:classic',
    undefined,
    { Date: { now: () => now } },
    false,
    webOS4UA
  );
  h.send('webOSLaunch', h.physical(4));
  h.render();
  assert.match(h.calls[0].uri, /status$/);
  h.calls.shift().reply({ returnValue: true });
  assert.match(h.calls[0].uri, /ribbonPresentationContext$/);
  h.calls[0].reply({ ...h.context(4), handoffSupported: true });
  const stream = h.handoffs[0];
  stream.reply(lease);
  stream.reply({ ...lease, observedAt: ++now });
  assert.equal(h.mode(), 'closed');
  assert.deepEqual(h.events, ['show', 'close']);
  assert.match(h.calls.at(-1).uri, /presentationDismissed$/);
});

test('#1079 #1228: ready fullscreen Home limits newer WAM pause to the LG browser', () => {
  for (const [chrome, theme, pause] of [
    [68, 'builtin:classic', true],
    [68, 'builtin:liquid-glass', true],
    [68, 'builtin:ribbon', false],
    [53, 'builtin:classic', false],
    [79, 'builtin:classic', 'browser'],
    [120, 'builtin:liquid-glass', 'browser'],
    [120, 'builtin:ribbon', false]
  ]) {
    const h = host(
      '{}',
      theme,
      undefined,
      {},
      false,
      'Mozilla/5.0 (Web0S; Linux/SmartTV) Chrome/' + chrome + '.0 WebAppManager'
    );
    h.send('webOSLaunch', {});
    h.render();
    assert.equal(h.calls.length, 0);
    h.send('webOSRelaunch', h.physical(9));
    const request = h.calls[0];
    assert.equal(
      request.uri.split('/').pop(),
      pause ? 'fullscreenHomeContext' : 'ribbonPresentationContext'
    );
    assert.deepEqual(
      { ...request.args },
      pause === 'browser'
        ? { generation: 9, browserOnly: true }
        : pause
          ? { generation: 9 }
          : {}
    );
    request.reply(h.context(9));
    assert.equal(h.mode(), theme === 'builtin:ribbon' ? 'overlay' : 'full');
    h.controller.settings(true);
    assert.equal(h.calls.length, 1);
  }
});

test('#1228: a trial or hidden popup cannot request a browser pause', () => {
  for (const reason of ['trial', 'hidden', 'unknown']) {
    const h = host(
      '{}',
      'builtin:classic',
      undefined,
      {},
      false,
      'Mozilla/5.0 (Web0S; Linux/SmartTV) Chrome/120.0 WebAppManager'
    );
    h.send('webOSLaunch', {});
    h.render();
    if (reason === 'hidden') h.doc.hidden = true;
    if (reason === 'trial')
      h.win.ThemeManager.current = () => ({
        id: 'builtin:classic',
        trial: true
      });
    if (reason === 'unknown') h.win.ThemeManager.current = () => null;
    h.send('webOSRelaunch', h.physical(4));
    assert.equal(
      h.calls.some((call) => call.uri.endsWith('/fullscreenHomeContext')),
      false,
      reason
    );
  }
});

test('#1167: a pending launch records its cancellation even before window installation', () => {
  const trace = 'a'.repeat(32);
  for (const cancelledBy of ['blur', 'hidden', 'pagehide']) {
    const h = host('{}', undefined, (doc, win, send) => {
      send('webOSLaunch', {
        cytvHome: { reason: 'home', generation: 4, trace }
      });
      if (cancelledBy === 'hidden') {
        doc.hidden = true;
        send('visibilitychange');
      } else win.dispatchEvent(new Event(cancelledBy));
      win.dispatchEvent(new Event('pagehide'));
    });
    h.render();
    const received = {
      trace,
      launchEntry: 'launch',
      windowStage: 'received',
      rendererReady: false,
      contextTimeouts: 0,
      cancelledBy: null
    };
    assert.deepEqual(h.progress, [received, { ...received, cancelledBy }]);
    assert.equal(h.mode(), 'closed');
    assert.equal(h.calls.length, 0);
  }
});

test('#1167: the cold status probe is separate from the context timeout budget', () => {
  const h = host('{}');
  const params = h.physical(4);
  params.cytvHome.trace = 'a'.repeat(32);
  h.send('webOSLaunch', params);
  h.render();
  assert.match(h.calls[0].uri, /status$/);
  assert.equal(h.progress.at(-1).windowStage, 'status');
  assert.equal(h.progress.at(-1).rendererReady, true);
  h.calls[0].reply({ returnValue: true });
  assert.equal(h.progress.at(-1).windowStage, 'context');
  assert.equal(h.progress.at(-1).contextTimeouts, 0);
  h.calls[1].reply(h.context(4));
  const count = h.progress.length;
  h.win.dispatchEvent(new Event('pagehide'));
  assert.equal(
    h.progress.length,
    count,
    'hiding a shown window is not a cancelled lookup'
  );
});

test('#1167: distinguish two context timeouts even if the outcome never arrives', () => {
  const trace = 'b'.repeat(32);
  const h = host(
    JSON.stringify({ cytvHome: { reason: 'home', generation: 7, trace } }),
    undefined,
    null,
    {},
    false,
    'Mozilla/5.0 (Web0S; Linux/SmartTV) Chrome/79.0 WebAppManager'
  );
  h.render();
  for (let i = 0; i < 2; i++) {
    assert.match(h.calls[i].uri, /ribbonPresentationContext$/);
    h.calls[i].reply({ returnValue: false, bridgeTimeout: true });
  }
  assert.deepEqual(
    h.progress.map((p) => [
      p.launchEntry,
      p.windowStage,
      p.rendererReady,
      p.contextTimeouts,
      p.cancelledBy
    ]),
    [
      ['initial', 'received', false, 0, null],
      ['initial', 'context', true, 0, null],
      ['initial', 'context', true, 1, null],
      ['initial', 'context', true, 2, null]
    ]
  );
  assert.equal(h.mode(), 'closed');
  assert.equal(h.reports.at(-1).outcome, 'timeout');
});

test('#1167: ignore stale callbacks, untraced activations and broken diagnostic transport', () => {
  const h = host('{}');
  h.render();
  const params = h.physical(4);
  params.cytvHome.trace = 'a'.repeat(32);
  h.send('webOSRelaunch', params);
  h.win.dispatchEvent(new Event('blur'));
  h.calls[0].reply({ returnValue: false, bridgeTimeout: true });
  assert.deepEqual(h.progress.at(-1), {
    trace: params.cytvHome.trace,
    launchEntry: 'relaunch',
    windowStage: 'context',
    rendererReady: true,
    contextTimeouts: 0,
    cancelledBy: 'blur'
  });
  const count = h.progress.length;
  for (const trace of [undefined, 'private', 'a'.repeat(32)]) {
    if (trace && trace.length === 32)
      h.win.PalmServiceBridge = class {
        constructor() {
          throw Error('offline');
        }
      };
    h.send('webOSRelaunch', {
      cytvHome: { reason: 'home', generation: 5, trace }
    });
    h.calls.at(-1).reply(h.context(5));
    assert.equal(h.mode(), 'overlay');
    assert.equal(h.progress.length, count);
  }
});

test('#1121: only diagnostic launches report the renderer outcome', () => {
  for (const outcome of [
    'overlay',
    'full',
    'timeout',
    'invalid',
    'superseded'
  ]) {
    const h = host(
      '{}',
      outcome === 'full' ? 'builtin:classic' : 'builtin:ribbon'
    );
    h.render();
    const params = h.physical(4);
    params.cytvHome.trace = 'a'.repeat(32);
    h.send('webOSRelaunch', params);
    if (outcome === 'timeout') {
      const timeout = { returnValue: false, bridgeTimeout: true };
      h.calls[0].reply(timeout);
      h.calls[1].reply(timeout);
    } else
      h.calls[0].reply(
        outcome === 'invalid'
          ? {}
          : outcome === 'superseded'
            ? { returnValue: false, superseded: true }
            : h.context(4)
      );
    assert.equal(h.reports.at(-1).trace, params.cytvHome.trace);
    assert.equal(h.reports.at(-1).outcome, outcome);
    assert.equal(
      h.mode(),
      ['overlay', 'full'].includes(outcome) ? outcome : 'closed'
    );
  }
});

function coldHome(userAgent, theme) {
  let now = 0,
    timer;
  const h = host(
    '{"cytvHome":{"reason":"home","generation":7}}',
    theme,
    null,
    {
      Date: { now: () => now },
      setTimeout(fn, delay) {
        return (timer = { fn, at: now + delay });
      },
      clearTimeout(id) {
        if (id === timer) timer = null;
      }
    },
    false,
    userAgent
  );
  h.render();
  h.advance = (ms) => {
    now += ms;
    if (timer && now >= timer.at) timer.fn();
  };
  return h;
}

test('#1084: cold registration waits without holding Home control and leaves only the original budget', () => {
  const h = coldHome();
  assert.match(h.calls[0].uri, /\/status$/);
  assert.equal(h.calls[0].timeout, 1900);
  h.advance(3500);
  assert.equal(h.calls.length, 1);
  h.calls[0].reply({ returnValue: true });
  assert.equal(h.mode(), 'closed');
  assert.match(h.calls[1].uri, /\/ribbonPresentationContext$/);
  assert.equal(h.calls[1].timeout, 300);
  h.advance(200);
  h.calls[1].reply(h.context(7));
  assert.deepEqual(h.events, ['show']);
});

test('#1084: slow cold registration leaves one bounded context lookup after the readiness timeout', () => {
  for (const outcome of [
    'fresh',
    'stale',
    'back',
    'blur',
    'pagehide',
    'timeout',
    'late'
  ]) {
    const h = coldHome();
    // Registration at 3400 ms, 125 ms each way, 200 ms of Helper work.
    // Waiting for the readiness reply at 3525 would postpone facts to 3975.
    h.advance(1900);
    h.calls[0].reply({ returnValue: false, bridgeTimeout: true });
    assert.equal(h.mode(), 'closed');
    assert.match(h.calls[1].uri, /\/ribbonPresentationContext$/);
    assert.equal(h.calls[1].timeout, 1900);
    if (outcome === 'back') h.controller.dismiss();
    if (outcome === 'blur' || outcome === 'pagehide')
      h.win.dispatchEvent(new Event(outcome));
    h.advance(outcome === 'late' ? 1901 : outcome === 'timeout' ? 1900 : 1825);
    const grant = h.context(7);
    if (outcome === 'stale') grant.observedAgeMs = 200;
    h.calls[1].reply(
      outcome === 'timeout'
        ? { returnValue: false, bridgeTimeout: true }
        : grant
    );
    assert.equal(h.calls.length, 2);
    assert.deepEqual(
      h.events,
      outcome === 'fresh'
        ? ['show']
        : ['blur', 'pagehide'].includes(outcome)
          ? []
          : ['hide']
    );
  }
});

test('#1084: Back, blur, pagehide and replacement revoke a pending readiness reply', () => {
  for (const action of ['Back', 'blur', 'pagehide', 'replace']) {
    const h = coldHome();
    if (action === 'Back') {
      assert.ok(h.controller.acceptsInput(461));
      h.controller.dismiss();
    } else if (action === 'replace') h.send('webOSRelaunch', h.physical(8));
    else h.win.dispatchEvent(new Event(action));
    h.calls[0].reply({ returnValue: true });
    assert.equal(h.calls.length, action === 'replace' ? 2 : 1);
    assert.equal(h.mode(), 'closed');
    if (action === 'replace') {
      h.calls[1].reply(h.context(8));
      assert.deepEqual(h.events, ['show']);
    }
  }
});

function newerColdGrant(userAgent, expired) {
  for (const relaunch of [true, false]) {
    for (const timedOut of [true, false]) {
      const h = coldHome(userAgent);
      assert.match(h.calls[0].uri, /status$/);
      h.advance(2500);
      h.calls[0].reply(
        timedOut
          ? { returnValue: false, bridgeTimeout: true }
          : { returnValue: true }
      );
      assert.equal(h.calls[1].timeout, 1300);
      h.advance(25);
      h.calls[1].reply(h.context(8));
      assert.deepEqual(h.events, []);
      if (relaunch) {
        h.advance(9);
        h.send('webOSRelaunch', h.physical(8));
        h.calls[2].reply(h.context(8));
      }
      h.advance(1300);
      assert.deepEqual(h.events, [relaunch ? 'show' : expired]);
    }
  }
}

test('#1164: webOS 4 waits for a newer cold Home and closes on expiry', () => {
  newerColdGrant(webOS4UA, 'close');
});

test('#1084: a newer grant before WAM relaunch cannot reveal or prematurely hide the window', () => {
  newerColdGrant('', 'hide');
});

test('#1084: failed, clock-reversed or late readiness cannot authorize presentation', () => {
  for (const [ms, reply] of [
    [10, { returnValue: false }],
    [1900, { returnValue: false, errorText: 'denied' }],
    [1899, { returnValue: false, bridgeTimeout: true }],
    [-1, { returnValue: true }],
    [3800, { returnValue: true }],
    [3800, { returnValue: false, bridgeTimeout: true }]
  ]) {
    const h = coldHome();
    h.advance(ms);
    h.calls[0].reply(reply);
    assert.deepEqual(h.events, ['hide']);
    assert.equal(h.calls.length, 1);
  }
});

const wam38 = 'Web0S Chrome/38.0 Safari/537.36 WebAppManager';
function firstHome(ua = wam38) {
  const h = host('{}', 'builtin:classic', undefined, {}, false, ua, true);
  h.win.PalmSystem.isActivated = false;
  h.doc.hasFocus = () => false;
  h.send('webOSLaunch', h.physical(4));
  h.render();
  assert.match(h.calls[0].uri, /status$/);
  h.calls.shift().reply({ returnValue: true });
  h.calls.shift().reply(h.context(4));
  assert.equal(h.mode(), 'full');
  assert.deepEqual(h.events, ['show']);
  return h;
}
test('WAM 38 separates a visible first Home from activation on second Home', () => {
  const h = firstHome();
  h.win.PalmSystem.activate = () => {
    h.events.push('show');
    h.win.PalmSystem.isActivated = true;
    h.doc.hasFocus = () => true;
  };
  h.send('webOSRelaunch', h.physical(5));
  h.calls.shift().reply(h.context(5));
  assert.deepEqual(h.events, ['show', 'show']);
  assert.equal(h.calls.length, 0);
  assert.deepEqual(Array.from(h.controller.focusHistory()), [
    'launch visible inactive unfocused',
    'shown visible inactive unfocused',
    'relaunch visible inactive unfocused',
    'shown visible active focused'
  ]);
});
test('late focus and app switch leave no active observer after hide', () => {
  const h = firstHome();
  h.win.PalmSystem.isActivated = true;
  h.doc.hasFocus = () => true;
  h.win.dispatchEvent(new Event('focus'));
  h.doc.hasFocus = () => false;
  h.win.dispatchEvent(new Event('blur'));
  h.doc.hidden = true;
  h.send('visibilitychange');
  h.win.dispatchEvent(new Event('focus'));
  assert.equal(h.mode(), 'closed');
  assert.deepEqual(h.events, ['show']);
  assert.equal(h.calls.length, 0);
  assert.deepEqual(Array.from(h.controller.focusHistory()), [
    'launch visible inactive unfocused',
    'shown visible inactive unfocused',
    'focus visible active focused',
    'blur visible active unfocused',
    'visibility hidden active unfocused'
  ]);
});
test('focus history is bounded, category-only and limited to WAM 38', () => {
  for (const ua of [wam38.replace('38.', '53.'), 'Web0S Chrome/38.0']) {
    assert.equal(firstHome(ua).controller.focusHistory(), null);
  }
  const h = firstHome();
  Object.defineProperty(h.win.PalmSystem, 'isActivated', {
    get() {
      throw Error('private data');
    }
  });
  h.doc.hasFocus = () => 'private data';
  for (let i = 0; i < 15; i++) h.win.dispatchEvent(new Event('focus'));
  assert.deepEqual(
    Array.from(h.controller.focusHistory()),
    Array(12).fill('focus visible activation-unknown focus-unknown')
  );
  h.send('webOSRelaunch', { showHelper: true });
  h.win.dispatchEvent(new Event('blur'));
  assert.equal(
    h.controller.focusHistory()[11],
    'focus visible activation-unknown focus-unknown'
  );
});

for (const twoPackage of [true, false]) {
  test(
    (twoPackage ? 'Homebrew: ' : 'desktop: ') +
      'Home keeps a visible grant only for its own repeated activation',
    () => {
      const h = host('{}');
      h.win.CYTVTwoPackage = twoPackage;
      h.send('webOSLaunch', {});
      h.render();
      h.send('webOSRelaunch', h.physical(4));
      h.calls.at(-1).reply(h.context(4));
      assert.equal(h.mode(), 'overlay');
      h.send('webOSRelaunch', h.physical(4));
      assert.equal(h.controller.acceptsInput(13), false);
      assert.equal(h.controller.acceptsInput(461), true);
      assert.equal(h.mode(), 'overlay');
      h.calls.at(-1).reply(h.context(4));
      h.send('webOSRelaunch', h.physical(5));
      assert.equal(h.mode(), 'closed');
      h.calls.at(-1).reply(h.context(5));
      h.send('webOSRelaunch', h.physical(5));
      h.calls.at(-1).reply({ returnValue: false });
      assert.equal(h.mode(), 'closed');
    }
  );
}

test('desktop keeps pixels only across matching frame hints and rejects stale replies', () => {
  const h = host('{}');
  h.send('webOSLaunch', {});
  h.render();
  h.send('webOSRelaunch', h.physical(4));
  h.calls.at(-1).reply(h.context(4));
  assert.equal(h.mode(), 'overlay');
  const next = h.physical(5);
  next.cytvHome.previousFrame = 4;
  h.send('webOSRelaunch', next);
  assert.equal(h.mode(), 'overlay');
  assert.equal(h.controller.acceptsInput(13), false);
  h.calls.at(-1).reply(h.context(4));
  assert.equal(h.mode(), 'closed');
});

function wakingHome(
  theme = 'builtin:classic',
  reason = 'wake',
  twoPackage = true
) {
  const h = host(
    '{}',
    theme,
    undefined,
    {},
    false,
    'Web0S Chrome/108.0 WebAppManager'
  );
  h.win.CYTVTwoPackage = twoPackage;
  h.send('webOSLaunch', { reason });
  h.render();
  assert.equal(h.mode(), 'full');
  return h;
}

for (const twoPackage of [true, false]) {
  test(
    (twoPackage ? 'Homebrew: ' : 'desktop: ') +
      'first physical Home after visible wake keeps Classic while validating the request',
    () => {
      const h = wakingHome(undefined, undefined, twoPackage);
      h.send('webOSRelaunch', h.physical(4));
      assert.match(h.calls[0].uri, /fullscreenHomeContext$/);
      assert.equal(h.mode(), 'full');
      assert.equal(h.controller.token().generation, null);
      assert.equal(h.controller.acceptsInput(13), false);
      assert.equal(h.controller.acceptsInput(461), true);
      h.calls[0].reply({ ...h.context(4), eligible: false, content: null });
      assert.equal(h.mode(), 'full');
      assert.equal(h.controller.token().generation, 4);
      h.send('webOSRelaunch', h.physical(5));
      assert.equal(h.mode(), 'closed');
    }
  );
}

test('visible wake does not grant Home on a stale reply or after Back', () => {
  for (const back of [false, true]) {
    const h = wakingHome();
    h.send('webOSRelaunch', h.physical(4));
    assert.equal(h.mode(), 'full');
    if (back) h.controller.dismiss();
    h.calls[0].reply(h.context(back ? 4 : 3));
    assert.equal(h.mode(), 'closed');
  }
});

test('wake retention excludes blur, dismissal, Ribbon and ordinary startup', () => {
  for (const scenario of ['blur', 'launch', 'dismiss', 'ribbon', 'startup']) {
    const h = wakingHome(
      scenario === 'ribbon' ? 'builtin:ribbon' : 'builtin:classic',
      scenario === 'startup' ? 'startup' : 'wake'
    );
    if (scenario === 'launch') h.controller.beginLaunch();
    if (scenario === 'blur') h.win.dispatchEvent(new Event('blur'));
    if (scenario === 'dismiss') h.controller.dismiss();
    h.send('webOSRelaunch', h.physical(4));
    assert.equal(h.mode(), 'closed', scenario);
  }
});

for (const twoPackage of [true, false]) {
  test(
    (twoPackage ? 'Homebrew: ' : 'desktop: ') +
      'native input restoration keeps an uninterrupted full Home through the first physical lookup',
    () => {
      for (const interrupted of [false, true]) {
        const h = host(
          '{}',
          'builtin:classic',
          undefined,
          {},
          false,
          'Web0S Chrome/108.0 WebAppManager'
        );
        h.win.CYTVTwoPackage = twoPackage;
        h.send('webOSLaunch', {});
        h.render();
        h.controller.dismiss();
        h.send('webOSRelaunch', {});
        assert.equal(h.mode(), 'full');
        if (interrupted) h.win.dispatchEvent(new Event('blur'));
        h.send('webOSRelaunch', h.physical(7));
        assert.equal(h.mode(), interrupted ? 'closed' : 'full');
        assert.equal(h.controller.acceptsInput(13), false);
        h.calls.at(-1).reply(h.context(7));
        assert.equal(h.mode(), 'full');
        assert.equal(h.controller.acceptsInput(13), true);
      }
    }
  );
}
test('full tile keeps its launch frame until handoff or deadline, without hiding a newer activation', () => {
  for (const action of ['timeout', 'new', 'hidden', 'back', 'failure']) {
    const timers = [];
    const h = host('{}', 'builtin:classic', undefined, {
      setTimeout(fn, ms) {
        timers.push({ fn, ms });
      }
    });
    h.send('webOSLaunch', {});
    h.render();
    const t = h.controller.beginLaunch(true);
    if (action === 'failure') {
      h.controller.launchFailed(t);
      assert.equal(h.mode(), 'full');
      assert.equal(h.controller.acceptsInput(13), true);
      continue;
    }
    assert.equal(h.controller.dismissAfterLaunch(t), true);
    assert.equal(h.mode(), 'full');
    assert.equal(h.controller.acceptsInput(13), false);
    assert.equal(h.controller.acceptsInput(461), true);
    if (action === 'back') h.controller.dismiss();
    if (action === 'hidden') h.win.dispatchEvent(new Event('pagehide'));
    if (action === 'new') h.send('webOSRelaunch', {});
    timers.find((t) => t.ms === 350).fn();
    assert.equal(h.mode(), action === 'new' ? 'full' : 'closed', action);
    assert.equal(
      h.events.filter((x) => x === 'hide').length,
      ['timeout', 'back'].includes(action) ? 1 : 0
    );
  }
});
test('modern WAM communicates fullscreen, trial and Ribbon changes to its own service', () => {
  const h = host(
    '{}',
    'builtin:classic',
    undefined,
    {},
    false,
    'Web0S Chrome/132.0 WebAppManager'
  );
  for (const [id, trial, expected] of [
    ['builtin:classic', false, true],
    ['builtin:classic', true, false],
    ['builtin:ribbon', false, false]
  ]) {
    h.win.ThemeManager.current = () => ({ id, trial });
    h.send('home-theme-change');
    assert.match(h.calls.at(-1).uri, /browserPresentation$/);
    assert.equal(h.calls.at(-1).args.fullscreen, expected);
  }
});

test('#1274: pre-launch visibility is not a request to dismiss a card', () => {
  const h = host('{}', 'builtin:ribbon', null, {}, false, '', false, true);
  h.doc.hidden = true;
  h.doc.dispatchEvent(new Event('visibilitychange'));
  h.doc.hidden = false;
  h.send('webOSLaunch', {});
  h.render();
  assert.deepEqual(h.events, ['show']);
  h.controller.dismiss();
});

test('#1274: opaque card keeps the grant check, Ribbon and Back never expose an overlay', () => {
  const h = host('{}', 'builtin:ribbon', null, {}, false, '', false, true);
  h.render();
  h.send('webOSRelaunch', h.physical(7));
  assert.equal(h.mode(), 'closed');
  h.calls[0].reply(h.context(7));
  assert.equal(h.mode(), 'full');
  assert.equal(h.handoffs.length, 0);
  assert.deepEqual(h.reports, []);
  h.controller.settings(true);
  h.controller.settings(false);
  assert.equal(h.mode(), 'full');
  h.controller.dismiss();
  assert.deepEqual(h.events, ['show', 'close']);
  h.send('webOSRelaunch', h.physical(8));
  h.calls
    .findLast((c) => c.uri.endsWith('/ribbonPresentationContext'))
    .reply(h.context(7));
  assert.equal(h.mode(), 'closed');
  assert.deepEqual(h.events, ['show', 'close', 'close']);
});

test('#1274: a blank card closes on a lost pending launch or a stalled renderer', () => {
  for (const reason of ['blur', 'hidden', 'timeout', 'missing']) {
    const timers = new Map();
    const h = host(
      '{}',
      'builtin:classic',
      null,
      {
        setTimeout(fn, ms) {
          timers.set(fn, ms);
          return fn;
        },
        clearTimeout(fn) {
          timers.delete(fn);
        }
      },
      false,
      '',
      false,
      true
    );
    if (reason !== 'missing') h.send('webOSLaunch', h.physical(3));
    if (reason === 'blur') h.win.dispatchEvent(new Event('blur'));
    if (reason === 'hidden') {
      h.doc.hidden = true;
      h.doc.dispatchEvent(new Event('visibilitychange'));
    }
    for (const [fn, ms] of timers) {
      assert.ok(ms <= 40000);
      fn();
    }
    if (reason === 'missing') h.send('webOSLaunch', {});
    h.render();
    assert.deepEqual(h.events, ['close'], reason);
    assert.equal(h.mode(), 'closed');
  }
});

test('#1274: Back can leave a cold card before profile restoration', () => {
  for (const keyCode of [461, 27]) {
    const hint = { reason: 'home', generation: 1, trace: 'b'.repeat(32) };
    const h = host(
      JSON.stringify({ cytvHome: hint }),
      undefined,
      null,
      {},
      false,
      '',
      false,
      true
    );
    const back = Object.assign(new Event('keydown', { cancelable: true }), {
      keyCode
    });
    h.doc.dispatchEvent(back);
    h.render();
    assert.equal(back.defaultPrevented, true);
    assert.deepEqual(h.events, ['close']);
    assert.equal(h.reports.at(-1).outcome, 'back');
    assert.equal(h.reports.at(-1).entry, 'initial');
  }
});

test('#1274: recorded Home distinguishes early loss, readiness and a frame opportunity', () => {
  const h = host('{}', 'builtin:classic');
  const hint = h.physical(3);
  hint.cytvHome.trace = 'b'.repeat(32);
  h.send('webOSLaunch', hint);
  h.win.dispatchEvent(new Event('blur'));
  assert.deepEqual(
    h.reports.map((r) => r.outcome),
    ['received', 'blur']
  );
  assert.equal(h.reports[1].entry, 'launch');
  assert.equal(h.reports[1].host, 'popup');
  assert.equal(h.reports[1].readyMs, undefined);
  h.render();
  assert.deepEqual(h.events, []);
  h.win.requestAnimationFrame = (fn) => fn();
  h.send('webOSRelaunch', hint);
  h.calls
    .find((c) => c.uri.endsWith('/ribbonPresentationContext'))
    .reply(h.context(3));
  assert.deepEqual(
    h.reports.slice(-4).map((r) => r.outcome),
    ['received', 'ready', 'full', 'frame']
  );
  assert.equal(h.reports.at(-1).entry, 'relaunch');
  assert.ok(h.reports.at(-1).readyMs >= 0);
  assert.ok(h.reports.at(-1).elapsedMs >= h.reports.at(-1).readyMs);
});

test('#1277: only fresh context after a timed-out, busy channel can reveal Home', () => {
  const busy = { returnValue: false, errorText: 'Home control busy' };
  const timeout = { returnValue: false, bridgeTimeout: true };
  for (const action of [
    'show',
    'stale',
    'aged',
    'back',
    'blur',
    'hidden',
    'replace',
    'busy',
    'timeout',
    'lateTimer',
    'replaceTimer',
    'rollback'
  ]) {
    let now = 1000,
      wake;
    const h = host(
      '{}',
      'builtin:ribbon',
      null,
      {
        Date: { now: () => now },
        setTimeout(fn, ms) {
          wake = () => {
            now += ms;
            fn();
          };
          return 1;
        },
        clearTimeout() {
          wake = null;
        }
      },
      false,
      'Web0S Chrome/79.0 WebAppManager'
    );
    h.render();
    h.send('webOSRelaunch', h.physical(7));
    now += 1900;
    h.calls[0].reply(timeout);
    // The broker can still own the first request for five seconds.
    const releaseAt = 1000 + 5000;
    while (now < releaseAt) {
      h.calls.at(-1).reply(busy);
      assert.equal(typeof wake, 'function', action);
      if (now + 120 >= releaseAt) {
        if (action === 'replaceTimer') {
          const staleTimer = wake;
          h.send('webOSRelaunch', h.physical(8));
          const count = h.calls.length;
          staleTimer();
          assert.equal(h.calls.length, count);
          h.calls.at(-1).reply(h.context(8));
          assert.deepEqual(h.events, ['show']);
          break;
        }
        if (action === 'lateTimer') now += 1000;
        if (action === 'rollback') now -= 200;
        wake();
        break;
      }
      wake();
    }
    if (action === 'replaceTimer') continue;
    if (action === 'lateTimer' || action === 'rollback') {
      assert.deepEqual(h.events, ['close']);
      continue;
    }
    assert.deepEqual(h.events, []);
    const last = h.calls.at(-1);
    assert.equal(last.timeout, 1900);
    if (action === 'back') h.controller.dismiss();
    if (action === 'blur') h.win.dispatchEvent(new Event('blur'));
    if (action === 'hidden') {
      h.doc.hidden = true;
      h.send('visibilitychange');
    }
    if (action === 'replace') h.send('webOSRelaunch', h.physical(8));
    now += 300;
    const grant = h.context(action === 'stale' ? 6 : 7);
    if (action === 'aged') grant.observedAgeMs = 1800;
    last.reply(
      action === 'busy' ? busy : action === 'timeout' ? timeout : grant
    );
    if (action === 'replace') {
      assert.deepEqual(h.events, []);
      h.calls.at(-1).reply(h.context(8));
    }
    assert.deepEqual(
      h.events,
      ['show', 'replace'].includes(action)
        ? ['show']
        : ['hidden', 'blur'].includes(action)
          ? []
          : ['close'],
      action
    );
    assert.equal(
      h.mode(),
      ['show', 'replace'].includes(action) ? 'overlay' : 'closed'
    );
  }
});

function lateFullscreenRefusal(chrome) {
  for (const action of [
    'relaunch',
    'expiry',
    'back',
    'hidden',
    'generic',
    'older',
    'invalid',
    'late'
  ]) {
    const h = coldHome(
      `Web0S Chrome/${chrome}.0 WebAppManager`,
      'builtin:classic'
    );
    assert.equal(h.calls[0].args.browserOnly, chrome === 79 ? true : undefined);
    assert.match(h.calls[0].uri, /\/fullscreenHomeContext$/);
    h.advance(action === 'late' ? 1901 : 125);
    const reply = {
      returnValue: false,
      superseded: true,
      pendingGeneration: 8
    };
    if (action === 'generic') delete reply.pendingGeneration;
    if (action === 'older') reply.pendingGeneration = 6;
    if (action === 'invalid') reply.pendingGeneration = '8';
    h.calls[0].reply(reply);
    if (['generic', 'older', 'invalid', 'late'].includes(action)) {
      assert.deepEqual(h.events, ['close'], action);
      continue;
    }
    assert.deepEqual(h.events, [], action);
    assert.equal(h.mode(), 'closed');
    assert.equal(h.controller.acceptsInput(13), false);
    if (action === 'relaunch') {
      h.send('webOSRelaunch', h.physical(8));
      assert.equal(h.calls[1].args.generation, 8);
      assert.deepEqual(h.events, []);
      h.calls[1].reply(h.context(8));
    } else if (action === 'back') h.controller.dismiss();
    else if (action === 'hidden') {
      h.doc.hidden = true;
      h.send('visibilitychange');
    } else {
      h.advance(3674);
      assert.deepEqual(h.events, []);
    }
    h.advance(3800);
    assert.deepEqual(
      h.events,
      action === 'relaunch' ? ['show'] : action === 'hidden' ? [] : ['close'],
      action
    );
  }
}
test('#1079: a late BX fullscreen refusal must not close the next physical Home', () =>
  lateFullscreenRefusal(68));
test('#1121: a late C1 fullscreen refusal must not close the next physical Home', () =>
  lateFullscreenRefusal(79));

test('#1121: a late webOS 6 popup must not close ahead of the next Home launch', () => {
  for (const action of [
    'relaunch',
    'expiry',
    'back',
    'blur',
    'stale',
    'invalid',
    'denied'
  ]) {
    const h = coldHome('Web0S Chrome/79.0 WebAppManager');
    assert.match(h.calls[0].uri, /\/ribbonPresentationContext$/);
    // Profile restoration can finish after Helper has advanced to the next
    // press but before WAM delivers the corresponding relaunch.
    h.advance(125);
    const grant = h.context(8);
    if (action === 'stale') grant.observedAgeMs = 1900;
    if (action === 'invalid') grant.session = '';
    if (action === 'denied') grant.returnValue = false;
    h.calls[0].reply(grant);
    if (['stale', 'invalid', 'denied'].includes(action)) {
      assert.deepEqual(h.events, ['close'], action);
      continue;
    }
    assert.deepEqual(h.events, [], action);
    assert.equal(h.mode(), 'closed');
    if (action === 'relaunch') {
      h.advance(100);
      h.send('webOSRelaunch', h.physical(8));
      assert.deepEqual(h.events, []);
      h.calls[1].reply(h.context(8));
    } else if (action === 'back') h.controller.dismiss();
    else if (action === 'blur') h.win.dispatchEvent(new Event('blur'));
    else {
      h.advance(3674);
      assert.deepEqual(h.events, []);
      h.advance(1);
      assert.deepEqual(h.events, ['close']);
    }
    h.advance(3800);
    assert.deepEqual(
      h.events,
      action === 'relaunch' ? ['show'] : action === 'blur' ? [] : ['close'],
      action
    );
  }
});

test('Back acknowledges only the current automatic Home return or wake', () => {
  for (const reason of ['return', 'wake']) {
    const h = host('{}');
    h.send('webOSLaunch', { reason, cytvDismissGeneration: 42 });
    h.render();
    assert.equal(h.mode(), 'full');
    assert.equal(h.controller.token().generation, null);
    h.controller.dismiss();
    assert.match(h.calls.at(-1)?.uri || '', /presentationDismissed$/);
    assert.equal(h.calls.at(-1).args.generation, 42);
    for (const request of [
      { reason },
      { reason: 'startup', cytvDismissGeneration: 42 },
      { reason, cytvDismissGeneration: -1 },
      { reason, cytvDismissGeneration: '42' }
    ]) {
      h.send('webOSRelaunch', request);
      h.controller.dismiss();
      assert.equal(h.calls.length, 1);
    }
  }
});

test('Back uses the live ordinary popup lease when WAM omits launch parameters', () => {
  const h = popup(false);
  assert.equal(h.controller.token().generation, null);
  h.controller.dismiss();
  assert.match(h.calls.at(-1)?.uri || '', /presentationDismissed$/);
  assert.equal(h.calls.at(-1).args.generation, lease.generation);
  h.send('webOSRelaunch', {});
  h.handoffs[0].reply(lease);
  h.controller.dismiss();
  assert.equal(h.calls.length, 1);
});

test('immediate Back drains one pending acknowledgement unless already superseded', () => {
  for (const action of ['ack', 'relaunch', 'timeout', 'transition']) {
    let now = 3000;
    const h = host('{}', 'builtin:classic', undefined, {
      Date: { now: () => now }
    });
    h.send('webOSLaunch', { reason: 'return' });
    h.render();
    const bridge = h.handoffs[0];
    h.controller.dismiss();
    assert.equal(h.mode(), 'closed');
    if (action === 'relaunch') h.send('webOSRelaunch', {});
    if (action === 'timeout') now += 1500;
    if (action === 'transition') bridge.reply({ ...lease, observedAt: now });
    bridge.reply(lease);
    bridge.reply(lease);
    assert.ok(bridge.cancelled);
    assert.equal(h.calls.length, action === 'ack' ? 1 : 0);
  }
});
