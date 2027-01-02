const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function card(id = 'builtin:ribbon', params = {}) {
  const events = {},
    calls = [],
    queue = [],
    timers = new Set(),
    attrs = new Set();
  const state = {
    theme: { id },
    busy: false,
    calls,
    attrs,
    active: 0,
    queue,
    timers,
    cards: [['one', 'One']]
  };
  const doc = {
    hidden: false,
    getElementById: () => ({
      setAttribute: (key) => attrs.add(key),
      removeAttribute: (key) => attrs.delete(key)
    }),
    addEventListener: (name, fn) => (events[name] = fn)
  };
  let sequence = 0;
  const window = {
    addEventListener(name, fn) {
      events[name] = fn;
    },
    localStorage: { getItem: () => JSON.stringify({ id }) },
    webOSSystem: {
      launchParams: JSON.stringify(params),
      activate: () => state.active++
    },
    HomeWallpaper: {
      suspend(owner) {
        state.hold = owner;
      },
      resume(owner) {
        if (owner === state.hold) state.hold = null;
      }
    },
    RenewalPanel: {
      open() {
        state.busy = true;
      }
    },
    ThemeManager: { current: () => state.theme },
    crypto: { getRandomValues: (b) => b.fill(++sequence) }
  };
  vm.runInNewContext(fs.readFileSync(require.resolve('./split-card'), 'utf8'), {
    document: doc,
    window,
    requestAnimationFrame: (fn) => queue.push(fn),
    setTimeout(fn, delay) {
      if (delay) timers.add(fn);
      else queue.push(fn);
      return fn;
    },
    clearTimeout: (fn) => timers.delete(fn)
  });
  window.installSplitCard(
    (uri, payload, cb) => calls.push({ uri, payload, cb }),
    () => ({ cards: state.cards, showAddApp: true }),
    (id, slot) => {
      state.edit = [id, slot];
      state.busy = true;
    },
    () => state.busy
  );
  function flush() {
    while (queue.length) queue.shift()();
  }
  state.start = () => {
    window.RootLauncherRendered = true;
    events['ribbon-rendered']();
  };
  state.send = (detail) => {
    events.webOSRelaunch({
      detail: JSON.stringify(detail),
      stopImmediatePropagation() {}
    });
    flush();
  };
  state.close = () => {
    state.busy = false;
    window.SplitCard.refresh();
    flush();
  };
  return Object.assign(state, {
    window,
    doc,
    events,
    flush,
    controller: window.SplitCard
  });
}
const a = card();
a.start();
assert.equal(a.hold, 'split-card');
assert.equal(a.calls.length, 1);
assert.equal(a.calls[0].payload.preload, 'full');
a.flush();
const first = a.calls[1];
assert.equal(first.payload.id, 'click.cytv.root.overlay');
const token = first.payload.params.ribbonToken;
assert.match(token, /^[a-f0-9]{32}$/);
first.cb({ returnValue: true });
const mask = 'data-root-ribbon-delegated';
assert.equal(a.attrs.has(mask), false);
a.send({ ribbonPainted: true, ribbonToken: 'stale' });
assert.equal(a.attrs.has(mask), false);
assert.equal(a.hold, 'split-card');
a.send({ ribbonPainted: true, ribbonToken: token });
assert.equal(a.attrs.has(mask), true);
assert.equal(a.active, 0);
assert.equal(a.hold, null);
assert.equal(a.timers.size, 0);
a.send({ ribbonToken: token, ribbonEdit: 'one', ribbonSlot: 0 });
assert.deepEqual(a.edit, ['one', 0]);
assert.equal(a.attrs.size, 0);
assert.equal(a.calls.length, 2);
a.cards = [['two', 'Two']];
a.close();
const next = a.calls[2];
assert.deepEqual(next.payload.params.ribbonLayout.cards, a.cards);
a.send({ ribbonPainted: true, ribbonToken: token });
assert.equal(a.attrs.has(mask), false);
next.cb({ returnValue: false });
assert.equal(a.controller.presenting(), false);
a.send({ ribbonSettings: true });
assert.ok(a.busy);
a.theme = { id: 'builtin:classic' };
a.events['home-theme-change']();
a.close();
assert.equal(a.calls.length, 3);
const cold = card('builtin:ribbon', { ribbonSettings: true });
cold.start();
assert.equal(cold.calls.length, 0);
cold.close();
assert.equal(cold.calls.length, 2);
for (const timer of cold.timers) timer();
assert.equal(cold.controller.presenting(), false);
const hidden = card();
hidden.start();
hidden.doc.hidden = true;
hidden.events.visibilitychange();
hidden.flush();
assert.equal(hidden.calls.length, 1);
for (const id of ['builtin:classic', 'builtin:ribbon']) {
  const normal = card(id);
  normal.theme.trial = id === 'builtin:ribbon';
  normal.start();
  normal.send({});
  assert.equal(normal.active, 1);
  assert.equal(normal.calls.length, 0);
  assert.ok(!normal.hold);
}
const chooser = card();
chooser.start();
chooser.window.SplitRouting = {
  choosing: () => true,
  relaunch() {
    this.choosing = () => false;
  }
};
chooser.flush();
assert.equal(chooser.calls.length, 1);
assert.equal(chooser.controller.presenting(), false);
chooser.events['home-theme-change']();
assert.equal(chooser.calls.length, 1);
chooser.send({});
assert.equal(chooser.calls.length, 2);
const delayed = card();
delayed.start();
delayed.flush();
const attempt = delayed.calls[1];
delayed.send({
  ribbonPainted: true,
  ribbonToken: attempt.payload.params.ribbonToken
});
attempt.cb({ returnValue: false, bridgeTimeout: true });
assert.ok(delayed.attrs.has(mask));

const changed = card();
changed.start();
changed.controller.prime();
assert.equal(changed.calls.length, 1);
changed.send({ ribbonSettings: true });
changed.cards = [['fresh', 'Fresh']];
changed.controller.prime();
assert.equal(changed.calls.at(-1).payload.preload, 'full');
assert.deepEqual(
  changed.calls.at(-1).payload.params.ribbonLayout.cards,
  changed.cards
);
assert.equal(changed.controller.presenting(), false);

const restoring = card();
restoring.start();
restoring.flush();
let healthy = 0;
const restoredToken = restoring.calls[1].payload.params.ribbonToken;
restoring.controller.afterRestore(() => healthy++);
restoring.send({ ribbonPainted: true, ribbonToken: 'stale' });
assert.equal(healthy, 0);
restoring.send({ ribbonPainted: true, ribbonToken: restoredToken });
restoring.send({ ribbonPainted: true, ribbonToken: restoredToken });
assert.equal(healthy, 1);
restoring.controller.afterRestore(() => healthy++);
assert.equal(healthy, 2);
const expired = card();
expired.start();
expired.flush();
expired.controller.afterRestore(() => healthy++);
for (const timer of expired.timers) timer();
expired.send({
  ribbonPainted: true,
  ribbonToken: expired.calls[1].payload.params.ribbonToken
});
assert.equal(healthy, 2);
const ordinary = card('builtin:classic');
ordinary.start();
ordinary.controller.afterRestore(() => healthy++);
assert.equal(healthy, 3);
const safe = ordinary.window.splitSnapshot(
  [
    { id: 'test.one', title: 'One', icon: 'https://example.invalid/icon' },
    { id: 'test.two', title: 'Two', icon: 'data:image/png;base64,AAAA' },
    { id: 'click.cytv.root.overlay', title: 'Recursive' },
    { id: 'bad/app', title: 'Invalid' }
  ],
  false,
  [{ appId: 'com.webos.app.hdmi3', label: 'HDMI' }]
);
assert.deepEqual(JSON.parse(JSON.stringify(safe)), {
  cards: [
    ['test.one', 'One'],
    ['test.two', 'Two']
  ],
  icons: [['test.two', 'data:image/png;base64,AAAA']],
  inputs: [['input:com.webos.app.hdmi3', 'HDMI']],
  showAddApp: false
});
for (const early of [true, false]) {
  const generic = card();
  generic.window.TV_APPS = { apps: [] };
  generic.cards = [];
  if (early) generic.controller.catalogChanged();
  generic.start();
  generic.flush();
  if (!early) {
    assert.equal(generic.calls.length, 0);
    generic.controller.catalogChanged();
    generic.flush();
  }
  assert.equal(generic.calls.length, 2);
}

for (const hide of [false, true]) {
  const panel = card();
  panel.start();
  panel.flush();
  const ribbonToken = panel.calls[1].payload.params.ribbonToken;
  panel.send({ ribbonPainted: true, ribbonToken });
  if (hide) {
    panel.doc.hidden = true;
    panel.events.visibilitychange();
  } else panel.events.focus();
  assert.equal(panel.controller.presenting(), false);
  assert.equal(panel.attrs.has(mask), false);
  panel.send({ ribbonPainted: true, ribbonToken });
  assert.equal(panel.attrs.has(mask), false);
  panel.send({ ribbonSettings: true, ribbonToken });
  if (hide) {
    panel.doc.hidden = false;
    panel.events.visibilitychange();
    panel.flush();
  }
  assert.equal(panel.busy, true);
  panel.send({ ribbonEdit: 'one', ribbonSlot: 0, ribbonToken });
  assert.equal(panel.edit, undefined);
}

// WAM can return focus or visibility after standby. A late catalog reply
// must not put a second Overlay over the restored, interactive CARD.
for (const hide of [false, true]) {
  const wake = card();
  wake.window.TV_APPS = { apps: [] };
  wake.cards = [];
  wake.start();
  wake.cards = [['one', 'One']];
  wake.controller.catalogChanged();
  wake.flush();
  const ribbonToken = wake.calls[1].payload.params.ribbonToken;
  wake.send({ ribbonPainted: true, ribbonToken });
  if (hide) {
    wake.doc.hidden = true;
    wake.events.visibilitychange();
    wake.doc.hidden = false;
    wake.events.visibilitychange();
  } else wake.events.focus();
  wake.controller.catalogChanged();
  wake.flush();
  assert.equal(wake.controller.presenting(), false);
  assert.equal(wake.attrs.size, 0);
  assert.equal(wake.calls.length, 2);
  wake.send({});
  assert.equal(wake.controller.presenting(), true);
}
