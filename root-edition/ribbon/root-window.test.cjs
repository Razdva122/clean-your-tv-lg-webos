'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, 'root-window.js'), 'utf8');
const key = { launchType: 'homeKey', activateType: 'home' };
const youtube = { content: true, source: 'a'.repeat(32) };
const player = { content: true, source: 'b'.repeat(32) };
function fixture(initial = {}, theme = 'builtin:ribbon') {
  const callbacks = [],
    contexts = [],
    launches = [],
    deadlines = [],
    timers = new Map(),
    values = new Map();
  const attrs = new Map();
  function target() {
    const listeners = new Map();
    return {
      addEventListener(name, fn) {
        listeners.set(name, [...(listeners.get(name) || []), fn]);
      },
      emit(name, event = {}) {
        for (const fn of listeners.get(name) || []) fn(event);
      }
    };
  }
  const el = { setAttribute: (name, value) => attrs.set(name, value) };
  const doc = { ...target(), documentElement: el, body: el, hidden: false };
  let now = 100000,
    hides = 0,
    activations = 0,
    next = 0;
  const win = {
    ...target(),
    webOSSystem: {
      launchParams: JSON.stringify(initial),
      activate() {
        activations++;
      },
      hide() {
        hides++;
      }
    },
    ThemeManager: { current: () => ({ id: theme, trial: false }) },
    localStorage: {
      getItem: (name) => values.get(name),
      setItem: (name, value) => values.set(name, value)
    }
  };
  vm.runInNewContext(source, {
    window: win,
    document: doc,
    Date: { now: () => now },
    setTimeout: (callback) => (timers.set(++next, callback), next),
    clearTimeout: (timer) => timers.delete(timer)
  });
  const home = win.installRootWindow((uri, payload, callback, timeout) => {
    if (uri === 'luna://com.webos.applicationManager/launch') {
      assert.deepEqual({ ...payload }, { id: 'com.webos.app.home' });
      assert(timeout > 0);
      launches.push(callback);
      return;
    }
    assert.equal(uri, 'luna://com.cleanyourtv.root.preview.service/status');
    assert.equal(payload.presentation, 'context');
    contexts.push({ ...payload });
    callbacks.push(callback);
    deadlines.push(timeout);
  });
  return {
    home,
    doc,
    win,
    contexts,
    launches,
    mode: () => attrs.get('data-home-presentation'),
    reply: (result) => callbacks.shift()({ returnValue: !!result, result }),
    requested: () => callbacks.length,
    deadline: () => deadlines[deadlines.length - 1],
    timer: () => {
      const [id, fn] = timers.entries().next().value;
      timers.delete(id);
      fn();
    },
    activations: () => activations,
    hides: () => hides,
    wait: (ms) => {
      now += ms;
    }
  };
}
{
  const f = fixture();
  assert.equal(f.home.acceptsInput(), false);
  f.doc.emit('webOSLaunch', { detail: {} });
  f.doc.emit('ribbon-rendered');
  assert.equal(f.home.acceptsInput(), true);
  const launch = f.home.beginLaunch();
  assert.equal(launch, f.home.token());
  assert.equal(f.home.launchFailed(launch), true);
  assert.equal(f.mode(), 'full');
  assert.equal(f.hides(), 0);

  const stale = f.home.beginLaunch();
  f.doc.emit('webOSRelaunch', { detail: {} });
  assert.equal(f.home.launchFailed(stale), false);
  assert.equal(f.home.dismiss(stale), false);
  assert.equal(f.home.dismiss(f.home.beginLaunch()), true);
  assert.equal(f.hides(), 1);
  assert.equal(f.home.acceptsInput(), false);
}
{
  const f = fixture(key);
  assert.equal(f.mode(), 'closed');
  f.doc.emit('webOSLaunch', { detail: key });
  assert.equal(f.requested(), 1);
  f.reply(youtube);
  assert.equal(f.mode(), 'closed');
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'overlay');
  assert.equal(f.home.acceptsInput(), true);
  assert.equal(f.activations(), 1);
  f.doc.emit('webOSRelaunch', { detail: key });
  assert.equal(f.home.retainFocus({ detail: key }), true);
  f.reply(youtube);
  assert.equal(f.activations(), 1);
  f.home.settings(true);
  assert.equal(f.mode(), 'full');
  f.home.settings(false);
  f.reply(youtube);
  assert.equal(f.mode(), 'overlay');
  f.timer();
  f.reply(player);
  assert.equal(f.mode(), 'closed');
  assert.equal(f.hides(), 1);
}
{
  const f = fixture(key);
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  f.timer();
  f.reply(null);
  assert.equal(f.mode(), 'overlay', 'one missed read does not dismiss Ribbon');
  assert.equal(f.deadline(), 1700, 'allow the compositor probe to finish');
  f.timer();
  f.reply(youtube);
  assert.equal(f.mode(), 'overlay', 'the original application is still active');
  f.timer();
  f.reply(null);
  f.timer();
  f.reply(null);
  assert.equal(f.mode(), 'closed', 'unconfirmed foreground still expires');
}
{
  const f = fixture();
  f.doc.emit('webOSLaunch', { detail: {} });
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'full');
  assert.equal(f.requested(), 0);
}
{
  const f = fixture(key);
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'overlay');
  f.home.dismiss();
  assert.equal(f.mode(), 'closed');
  // On the C3, an explicit launch from the same underlay arrives without params.
  f.doc.emit('webOSRelaunch', { detail: {} });
  if (f.requested()) f.reply(youtube);
  assert.equal(f.mode(), 'full', 'ordinary relaunch must open full Home');
  assert.equal(f.activations(), 2);
  f.doc.emit('webOSRelaunch', { detail: key });
  f.reply(youtube);
  assert.equal(f.mode(), 'overlay', 'Home key still opens Ribbon');
}
{
  const f = fixture({ preload: true });
  f.doc.hidden = true;
  f.doc.emit('visibilitychange');
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'closed');
  f.doc.emit('webOSLaunch', { detail: {} });
  assert.equal(f.mode(), 'full', 'the first ordinary launch must wake Home');
  assert.equal(f.activations(), 1);
}
{
  const f = fixture();
  f.doc.emit('webOSLaunch', { detail: key });
  assert.equal(f.requested(), 1);
  f.home.dismiss();
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'closed');
  assert.equal(f.activations(), 0);
}
{
  const f = fixture(key, 'builtin:liquid-glass');
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'full');
}
{
  const f = fixture();
  f.doc.emit('webOSLaunch', { detail: {} });
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'full');
  f.doc.emit('webOSRelaunch', { detail: {} });
  assert.equal(f.requested(), 0);
  assert.equal(
    f.mode(),
    'full',
    'boot relaunch must keep the existing full Home'
  );
  assert.equal(f.hides(), 0);
  assert.equal(f.activations(), 1);
}
{
  const f = fixture({ preload: true });
  f.doc.emit('ribbon-rendered');
  f.doc.emit('webOSRelaunch', { detail: key });
  f.reply({ content: null, ribbonVisible: false });
  assert.equal(f.mode(), 'full', 'an unclassified underlay still opens Home');
  assert.equal(f.activations(), 1);
}
{
  const f = fixture(key);
  f.reply({ content: false });
  f.wait(651);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'closed');
  f.reply(youtube);
  assert.equal(f.mode(), 'closed');
  assert.equal(f.activations(), 0);
}
{
  const f = fixture(key);
  f.wait(651);
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'closed');
  f.reply(youtube);
  assert.equal(f.mode(), 'overlay');
}
{
  const f = fixture(key);
  f.wait(800);
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  f.wait(800);
  f.reply({ ...youtube, sampledAt: 101400 });
  assert.equal(
    f.mode(),
    'overlay',
    'fresh compositor read during a slow bridge reply'
  );
}
{
  const f = fixture(key);
  f.wait(800);
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  f.wait(800);
  f.reply({ ...youtube, sampledAt: 100850 });
  assert.equal(f.mode(), 'closed', 'old compositor read must stay hidden');
}
{
  const f = fixture(key);
  f.win.showRootRecovery();
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'full');
  assert.equal(f.activations(), 1);
}
for (const state of [
  null,
  { content: null },
  { content: null, ribbonVisible: true }
]) {
  const f = fixture(key);
  f.reply(state);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'closed');
  assert.equal(f.activations(), 0);
}
for (const state of [youtube, { content: null, ribbonVisible: false }]) {
  const f = fixture(key);
  f.doc.hidden = true;
  f.doc.emit('visibilitychange');
  f.reply(state);
  f.doc.emit('ribbon-rendered');
  assert.equal(f.mode(), 'closed');
  assert.equal(f.activations(), 0);
}
const cover = { content: null, ribbonVisible: false, loadingCover: true };
function wake() {
  const f = fixture();
  f.doc.emit('webOSLaunch', { detail: {} });
  f.doc.emit('ribbon-rendered');
  f.home.back();
  assert.deepEqual(f.contexts, [{ presentation: 'context' }]);
  return f;
}
{
  const f = wake();
  f.home.settings(false);
  f.home.back();
  assert.equal(f.requested(), 1);
  f.reply(cover);
  f.home.back();
  assert.equal(f.requested(), 0);
  assert.equal(f.launches.length, 1);
  assert.equal(f.hides(), 0);
  f.win.emit('blur');
  f.home.settings(false);
  f.launches[0]({ returnValue: true });
  assert.equal(f.hides(), 1);
  assert.equal(f.mode(), 'closed');
}
{
  const f = fixture(key);
  f.reply(cover);
  f.doc.emit('ribbon-rendered');
  f.home.back();
  assert.equal(f.contexts[1].epoch, f.contexts[0].epoch);
  assert(f.contexts[1].epoch > 0);
  f.reply(cover);
  f.launches[0]({ returnValue: false });
  assert.equal(f.mode(), 'full');
  assert.equal(f.hides(), 0);
  f.home.back();
  f.reply(player);
  assert.equal(f.launches.length, 1);
  assert.equal(f.hides(), 1);
}
for (const state of [null, player, { content: false }, { content: null }]) {
  const f = wake();
  f.reply(state);
  assert.equal(f.launches.length, 0);
  assert.equal(f.hides(), 1);
}
{
  const f = fixture(key);
  f.reply(youtube);
  f.doc.emit('ribbon-rendered');
  f.home.back();
  assert.equal(f.requested(), 0);
  assert.equal(f.hides(), 1);
}
{
  const f = wake();
  f.win.emit('blur');
  f.reply(cover);
  assert.equal(f.launches.length, 0);
  assert.equal(f.hides(), 0);
}
{
  const f = wake();
  f.doc.emit('webOSRelaunch', { detail: key });
  f.reply(cover);
  f.reply(youtube);
  assert.equal(f.mode(), 'overlay');
  assert.equal(f.launches.length, 0);
}
{
  // A slow service start may still produce a fresh compositor sample.
  const f = wake();
  f.wait(800);
  f.reply({ ...cover, sampledAt: 100750 });
  assert.equal(f.launches.length, 1);
  f.launches[0]({ returnValue: true });
  assert.equal(f.hides(), 1);
}
{
  const f = wake();
  f.wait(800);
  f.reply(cover);
  assert.equal(f.launches.length, 0);
  assert.equal(f.hides(), 0);
}
for (const interrupt of [
  (f) => f.home.beginLaunch(),
  (f) => f.home.settings(true),
  (f) => f.doc.emit('home-theme-change'),
  (f) => f.doc.emit('webOSRelaunch', { detail: {} }),
  (f) => f.win.showRootRecovery(),
  (f) => f.win.emit('pagehide')
]) {
  for (const launching of [false, true]) {
    const f = wake();
    if (launching) f.reply(cover);
    interrupt(f);
    if (launching) f.launches[0]({ returnValue: true });
    else f.reply(cover);
    assert.equal(f.launches.length, Number(launching));
    assert.equal(f.hides(), 0);
  }
}
console.log('Root single-window cold launch, full mode and Back passed');
