const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const create = require('./home-entry');
const listeners = {};
let theme = { id: 'builtin:ribbon', trial: false };
let content = true;
let activations = 0;
let calls = [];
const edits = [];
const focus = [];
const timers = [];
function mockSurface(style) {
  return {
    setAttribute() {
      style.opacity = '0';
    },
    removeAttribute() {
      style.opacity = '';
    }
  };
}
const viewport = { style: {} };
const surface = mockSurface(viewport.style);
const document = {
  getElementById: () => surface,
  // C3 reports visible at relaunch even while YouTube is the only compositor CARD.
  hidden: false,
  addEventListener: (name, fn) => {
    listeners[name] = fn;
  }
};
const window = {
  RootLauncherRendered: true,
  webOSSystem: { activate: () => activations++ },
  ThemeManager: { current: () => theme },
  createRibbonHomeEntry: create
};
vm.runInNewContext(fs.readFileSync(require.resolve('./card'), 'utf8'), {
  document,
  window,
  clearTimeout() {},
  setTimeout: (fn) => timers.push(fn),
  ThemeManager: window.ThemeManager
});
window.installRibbonHomeEntry(
  (uri, payload, reply) => {
    calls.push([uri, JSON.parse(JSON.stringify(payload))]);
    reply({ returnValue: true, result: { content, ribbonVisible: false } });
    if (payload.params && payload.params.ribbonDismiss)
      listeners.webOSRelaunch({
        detail: { ribbonDismissed: payload.params.ribbonDismiss },
        stopImmediatePropagation() {}
      });
  },
  null,
  () => ({ cards: [], showAddApp: false }),
  (id) => edits.push(id),
  (id, slot) => focus.push([id, slot, activations])
);
const launch = 'luna://com.webos.applicationManager/launch';
const status = 'luna://com.cleanyourtv.root.preview.service/status';
const popup = 'com.cleanyourtv.root.ribbon.popup';
calls = []; // Initial independent CARD reconciliation.
listeners['ribbon-rendered']();
listeners['home-theme-change']();
assert.deepEqual(calls, [
  [
    launch,
    {
      id: popup,
      preload: 'full',
      params: {
        ribbonPreload: true,
        ribbonLayout: { cards: [], showAddApp: false }
      }
    }
  ]
]);
calls = [];
listeners.webOSRelaunch({ detail: {} });
assert.deepEqual(calls, [
  [status, { presentation: 'context', epoch: calls[0][1].epoch }],
  [
    launch,
    {
      id: popup,
      params: {
        ribbonLayout: { cards: [], showAddApp: false },
        ribbonSequence: calls[1][1].params.ribbonSequence
      }
    }
  ]
]);
assert.equal(activations, 0);
calls = [];
listeners.webOSRelaunch({ detail: { ribbonTestContent: true } });
assert.equal(activations, 1);
assert.ok(calls.length >= 1);
assert.ok(calls[0][1].params.ribbonDismiss);
assert.equal(viewport.style.opacity, '');
content = null;
calls = [];
listeners.webOSRelaunch({ detail: {} });
assert.equal(activations, 2);
assert.ok(Number.isSafeInteger(calls[0][1].epoch));
assert.deepEqual(calls, [
  [status, { presentation: 'context', epoch: calls[0][1].epoch }]
]);
theme = { id: 'builtin:classic', trial: false };
calls = [];
listeners.webOSRelaunch({ detail: {} });
assert.equal(activations, 3);
assert.deepEqual(calls, []);

theme = { id: 'builtin:ribbon', trial: false };
document.hidden = true;
listeners.webOSRelaunch({ detail: { ribbonEdit: 'youtube' } });
assert.deepEqual(edits, []);
document.hidden = false;
listeners.visibilitychange();
timers.splice(0).forEach((fn) => fn());
assert.deepEqual(edits, ['youtube']);
const previousActivations = activations;
listeners.webOSRelaunch({ detail: { ribbonEdit: 'lampa', ribbonSlot: 3 } });
assert.deepEqual(focus.at(-1), ['lampa', 3, previousActivations]);
timers.splice(0).forEach((fn) => fn());
assert.deepEqual(edits, ['youtube', 'lampa']);
const previousFocus = focus.length;
listeners.webOSRelaunch({ detail: { ribbonEdit: 'invalid', ribbonSlot: -1 } });
assert.equal(focus.length, previousFocus);
listeners.webOSRelaunch({ detail: { ribbonEdit: 'stale' } });
listeners.webOSRelaunch({
  detail: { launchType: 'homeKey', activateType: 'home' }
});
timers.splice(0).forEach((fn) => fn());
assert.deepEqual(edits, ['youtube', 'lampa']);

// Saving uses the most recently displayed authoritative order and acknowledgement.
let nonce = 0;
window.crypto = {
  getRandomValues(bytes) {
    bytes.fill(++nonce);
  }
};
let ids = ['one', 'two'];
let writes = 0;
let visibleLayout;
let result;
window.installRibbonHomeEntry(
  (uri, payload, reply) => {
    if (uri === status)
      return reply({ returnValue: true, result: { content: true } });
    assert.equal(uri, launch);
    visibleLayout = payload.params.ribbonLayout;
    result = payload.params.accepted;
    reply({ returnValue: true });
  },
  null,
  () => ({ cards: ids.map((id) => [id, id]), showAddApp: false }),
  () => assert.fail('unexpected full editor'),
  () => assert.fail('unexpected full focus'),
  (newIds) => {
    ids = newIds.slice();
    writes++;
    return true;
  },
  (id) => {
    const index = ids.indexOf(id);
    assert.ok(index >= 0);
    ids.splice(index, 1);
    return () => {
      ids.splice(index, 0, id);
      return true;
    };
  }
);
listeners.webOSRelaunch({ detail: {} });
function submit(token, order) {
  listeners.webOSRelaunch({
    detail: { ribbonSave: { token, ids: order } },
    stopImmediatePropagation() {}
  });
}
const session = visibleLayout.token;
const initialActivations = activations;
submit('invalid', ['two', 'one']);
assert.equal(writes, 0);
submit(session, ['two', 'two']);
assert.equal(result, false);
assert.equal(writes, 0);
const valid = visibleLayout.token;
submit(valid, ['two', 'one']);
assert.equal(result, true);
assert.equal(writes, 1);
assert.deepEqual(ids, ['two', 'one']);
submit(valid, ['one', 'two']);
assert.equal(writes, 1, 'a previous request cannot overwrite the next order');
ids = ['two', 'three', 'one'];
submit(visibleLayout.token, ['one', 'two']);
assert.equal(result, false, 'inventory changed while popup was open');
assert.equal(writes, 1);
assert.equal(activations, initialActivations);

function change(fields, token = visibleLayout.token) {
  listeners.webOSRelaunch({
    detail: { ribbonSave: { token, ...fields } },
    stopImmediatePropagation() {}
  });
}
const original = ids.slice();
change({ hide: 'missing' });
assert.equal(result, false);
change({ hide: 'three', undo: true });
assert.equal(result, false);
assert.deepEqual(ids, original);
const beforeHide = visibleLayout.token;
change({ hide: 'three' });
assert.equal(result, true);
assert.deepEqual(ids, ['two', 'one']);
change({ undo: true }, beforeHide);
assert.deepEqual(ids, ['two', 'one']);
change({ undo: true });
assert.equal(result, true);
assert.deepEqual(ids, original);
change({ undo: true });
assert.equal(result, false);
change({ hide: 'three' });
listeners.webOSRelaunch({ detail: {} });
change({ undo: true });
assert.equal(result, false);
assert.deepEqual(ids, ['two', 'one']);
assert.equal(activations, initialActivations);

require('node:test')(
  'Root transfers the visible strip between CARD and popup',
  () => {
    const readContext = require('../service/presentation-context');
    const home = 'com.cleanyourtv.root.preview';
    const youtube = 'youtube.leanback.v4';
    const style = {};
    let rootDoc, rootWindow;
    const popDoc = new EventTarget(),
      popWindow = new EventTarget();
    const queue = [];
    let underlay = home,
      visible = false,
      popActivations = 0,
      fullActivations = 0;
    let frames = 0;
    let popupLaunches = 0;
    function frame() {
      frames++;
      assert.ok(
        !(underlay === home && style.opacity !== '0' && visible),
        'two visible strips'
      );
    }
    function event(doc, name, detail) {
      doc.dispatchEvent(Object.assign(new Event(name), { detail }));
      frame();
    }
    const scheduled = new Map(),
      storage = new Map();
    let time = Date.now(),
      timer = 0,
      dropAck = false,
      changeOnDismiss = null,
      rejectDismiss = false,
      readFailures = 0,
      delayHide = false,
      holdNextRead = false,
      deliverHeldRead;
    const clock = {
      Date: class extends Date {
        static now() {
          return time;
        }
      },
      setTimeout(fn) {
        scheduled.set(++timer, fn);
        return timer;
      },
      clearTimeout(id) {
        scheduled.delete(id);
      }
    };
    popDoc.documentElement = { setAttribute() {}, removeAttribute() {} };
    popDoc.body = { classList: { contains: () => false } };
    popDoc.getElementById = () => ({ hidden: true });
    popWindow.webOSSystem = {
      launchParams: '{}',
      hide() {
        if (!delayHide) visible = false;
        frame();
      },
      activate() {
        visible = true;
        popActivations++;
        frame();
      }
    };
    const EventEmitter = require('node:events');
    const makeQuery = () =>
      readContext(
        (file, args, options, terminal) => {
          if (file === 'python') {
            assert.deepEqual(args, ['cli.py', 'ribbon-retire']);
            const stdout = new EventEmitter(),
              stdin = new EventEmitter();
            stdin.end = (decision) => {
              const close = decision === 'close\n';
              if (close) popWindow.RibbonPopup.hide();
              terminal(
                null,
                'ready\n' + JSON.stringify({ returnValue: true, result: close })
              );
            };
            queueMicrotask(() => stdout.emit('data', 'ready\n'));
            return { stdin, stdout };
          }
          assert.equal(file, '/usr/bin/luna-send');
          const surfaces = [
            { appId: underlay, windowType: '_WEBOS_WINDOW_TYPE_CARD' }
          ];
          if (visible)
            surfaces.unshift({
              appId: popup,
              windowType: '_WEBOS_WINDOW_TYPE_POPUP'
            });
          terminal(
            null,
            JSON.stringify({ returnValue: true, foregroundAppInfo: surfaces })
          );
        },
        () => 0,
        () => 'python',
        'cli.py'
      );
    function startService() {
      return require('../service/handlers')(null, null, null, makeQuery());
    }
    let service = startService();
    function bus(uri, data, reply) {
      if (uri.endsWith('/enable')) {
        assert.equal(data.presentation, 'retire');
        service.enable(data).then(reply);
        return;
      }
      if (uri === status) {
        if (readFailures > 0) {
          readFailures--;
          reply({ returnValue: false });
          return;
        }
        const hold = holdNextRead;
        holdNextRead = false;
        service.status(data).then((result) => {
          const deliver = () => reply(result);
          if (hold) deliverHeldRead = deliver;
          else deliver();
        });
      } else {
        assert.equal(uri, launch);
        if (data.id === popup) popupLaunches++;
        if (data.params.ribbonDismiss && changeOnDismiss) {
          underlay = changeOnDismiss;
          changeOnDismiss = null;
        }
        if (data.params.ribbonDismiss && rejectDismiss) {
          reply({ returnValue: false });
          return;
        }
        if (data.params.ribbonDismissed && dropAck) {
          reply({ returnValue: true });
          return;
        }
        queue.push(() =>
          event(
            data.id === popup ? popDoc : rootDoc,
            'webOSRelaunch',
            data.params
          )
        );
        reply({ returnValue: true });
      }
    }
    vm.runInNewContext(fs.readFileSync(require.resolve('./popup'), 'utf8'), {
      window: popWindow,
      document: popDoc,
      localStorage: { setItem() {} },
      ...clock
    });
    function startCard() {
      rootDoc = new EventTarget();
      rootWindow = new EventTarget();
      rootWindow.localStorage = {
        getItem: (k) => storage.get(k) || null,
        setItem: (k, v) => storage.set(k, v)
      };
      rootDoc.getElementById = () => mockSurface(style);
      rootWindow.webOSSystem = {
        activate() {
          underlay = home;
          fullActivations++;
          frame();
        }
      };
      rootWindow.ThemeManager = { current: () => ({ id: 'builtin:ribbon' }) };
      rootWindow.RootLauncherRendered = true;
      rootWindow.createRibbonHomeEntry = create;
      vm.runInNewContext(fs.readFileSync(require.resolve('./card'), 'utf8'), {
        window: rootWindow,
        document: rootDoc,
        ThemeManager: rootWindow.ThemeManager,
        ...clock
      });
      rootWindow.installRibbonHomeEntry(bus, null, () => ({
        cards: [['a', 'A']],
        showAddApp: false
      }));
    }
    startCard();
    popWindow.RibbonPopup.bindSession(bus);
    popWindow.RibbonPopup.refresh = () => {};
    const tick = () => new Promise((resolve) => setImmediate(resolve));
    async function drain() {
      await tick();
      while (queue.length) {
        queue.shift()();
        await tick();
      }
    }
    async function advanceWatch() {
      time += 2500;
      for (const [id, fn] of [...scheduled]) {
        scheduled.delete(id);
        fn();
      }
      await drain();
    }
    const homeKey = () =>
      event(rootDoc, 'webOSRelaunch', {
        launchType: 'homeKey',
        activateType: 'home'
      });
    return (async () => {
      event(popDoc, 'ribbon-rendered');
      event(rootDoc, 'ribbon-rendered');
      await drain();
      assert.equal(popActivations, 0);
      underlay = youtube;
      homeKey();
      await drain();
      assert.equal(visible, true);
      homeKey();
      await drain();
      assert.equal(popActivations, 1);
      assert.equal(fullActivations, 0);
      popDoc.dispatchEvent(
        Object.assign(new Event('keydown'), { keyCode: 461 })
      );
      assert.equal(visible, false);
      assert.equal(underlay, youtube);
      homeKey();
      await drain();
      assert.equal(popActivations, 2);
      // On C3 the app underneath a focused popup can change without a DOM event.
      const media = 'com.webos.app.mediadiscovery';
      rootDoc.hidden = true;
      await advanceWatch();
      assert.equal(visible, true, 'unchanged external CARD retains its strip');
      underlay = media;
      readFailures = 2;
      await advanceWatch();
      await advanceWatch();
      await advanceWatch();
      assert.equal(
        visible,
        false,
        'Ribbon must release a replacement external CARD'
      );
      assert.equal(underlay, media);
      assert.equal(fullActivations, 0);
      underlay = youtube;
      homeKey();
      await drain();
      holdNextRead = true;
      underlay = media;
      await advanceWatch();
      assert.equal(typeof deliverHeldRead, 'function');
      popWindow.RibbonPopup.hide();
      underlay = youtube;
      homeKey();
      deliverHeldRead();
      await drain();
      assert.equal(
        visible,
        true,
        'late source change must not retire a newer show'
      );
      // Only the service died. The visible popup retains its local Back handler.
      service = startService();
      const beforeRestart = popupLaunches;
      underlay = media;
      await advanceWatch();
      assert.equal(
        scheduled.size,
        0,
        'owner loss ends this presentation watch'
      );
      assert.equal(popupLaunches, beforeRestart);
      assert.equal(visible, true);
      popDoc.dispatchEvent(
        Object.assign(new Event('keydown'), { keyCode: 461 })
      );
      assert.equal(visible, false);
      underlay = youtube;
      homeKey();
      await drain();
      assert.equal(visible, true, 'Home registers a fresh owner');
      // Stop closes the popup independently while the underlying CARD changes.
      underlay = media;
      holdNextRead = true;
      await advanceWatch();
      popWindow.RibbonPopup.hide();
      const beforeStop = popupLaunches;
      deliverHeldRead();
      await drain();
      await advanceWatch();
      assert.equal(scheduled.size, 0);
      assert.equal(visible, false);
      assert.equal(
        popupLaunches,
        beforeStop,
        'Stop must not start a new popup'
      );
      assert.equal(fullActivations, 0);
      rootDoc.hidden = false;
      underlay = youtube;
      homeKey();
      await drain();
      assert.equal(visible, true);
      // Window manager restores the full CARD underneath a still-focused popup.
      underlay = home;
      frame();
      event(rootDoc, 'visibilitychange');
      await drain();
      assert.equal(visible, false);
      assert.equal(style.opacity, '');
      assert.equal(
        fullActivations,
        0,
        'a foreground observation must not itself take focus'
      );
      underlay = youtube;
      homeKey();
      await tick(); // SAM accepted; its display request is still in flight
      const lateDisplay = queue.shift();
      event(rootDoc, 'webOSRelaunch', { reason: 'startup' });
      assert.equal(fullActivations, 0);
      await drain();
      assert.equal(fullActivations, 1);
      lateDisplay();
      await drain();
      assert.equal(
        visible,
        false,
        'old accepted display delivered after full Home'
      );
      assert.equal(style.opacity, '');
      // Foreground switches between the accepted show and renderer readiness.
      underlay = youtube;
      homeKey();
      await tick();
      const request = queue.shift();
      underlay = 'com.webos.app.home';
      request();
      await drain();
      assert.equal(visible, false);
      assert.equal(underlay, 'com.webos.app.home');

      underlay = youtube;
      homeKey();
      await drain();
      assert.equal(visible, true);
      // The surviving popup is still in the compositor while a new full CARD starts.
      underlay = home;
      style.opacity = '';
      time -= 10000;
      delayHide = true;
      startCard();
      frame();
      await drain();
      assert.equal(
        style.opacity,
        '0',
        'native hide receipt precedes physical removal'
      );
      visible = false;
      delayHide = false;
      for (const [id, fn] of [...scheduled]) {
        scheduled.delete(id);
        fn();
      }
      await drain();
      assert.equal(style.opacity, '');
      underlay = youtube;
      homeKey();
      await drain();
      assert.equal(
        visible,
        true,
        'new CARD can use the existing popup after clock correction'
      );
      // Delayed final permit, refused retire, missing ack and unavailable first read.
      popWindow.RibbonPopup.hide();
      homeKey();
      await tick();
      queue.shift()();
      await tick();
      queue.shift()();
      await tick();
      const delayedPermit = queue.shift();
      rejectDismiss = true;
      dropAck = true;
      readFailures = 1;
      event(rootDoc, 'webOSRelaunch', { reason: 'startup' });
      await drain();
      assert.equal(style.opacity, '0');
      time += 2500;
      for (const [id, fn] of [...scheduled]) {
        scheduled.delete(id);
        fn();
      }
      await drain();
      delayedPermit();
      await drain();
      assert.equal(
        visible,
        false,
        'expired accepted permit cannot reopen above the full CARD'
      );
      assert.equal(style.opacity, '');
      rejectDismiss = false;
      dropAck = false;
      // Refused final permit: renderer reports failure; only the same app may fall back.
      underlay = youtube;
      homeKey();
      await tick();
      queue.shift()();
      await tick();
      queue.shift()();
      await tick();
      queue.shift(); // dropped final permit
      for (const [id, fn] of [...scheduled]) {
        scheduled.delete(id);
        fn();
      }
      await drain();
      assert.equal(underlay, home);
      underlay = youtube;
      homeKey();
      await tick();
      queue.shift()();
      await tick();
      queue.shift()();
      await tick();
      const lostBeforeBack = queue.shift();
      popDoc.dispatchEvent(
        Object.assign(new Event('keydown'), { keyCode: 461 })
      );
      for (const [id, fn] of [...scheduled]) {
        scheduled.delete(id);
        fn();
      }
      lostBeforeBack();
      await drain();
      assert.equal(underlay, youtube);
      assert.equal(
        visible,
        false,
        'Back cancels both fallback and delayed permit'
      );
      // Change to another content app after the fallback sampled YouTube.
      homeKey();
      await tick();
      queue.shift()();
      await tick();
      queue.shift()();
      await tick();
      queue.shift();
      changeOnDismiss = 'org.second.player';
      for (const [id, fn] of [...scheduled]) {
        scheduled.delete(id);
        fn();
      }
      await drain();
      assert.equal(
        underlay,
        'org.second.player',
        'last compositor read must still match the fallback source'
      );
      // Blocked browser storage falls back to the full UI.
      rootWindow.localStorage.setItem = () => {
        throw new Error('QuotaExceededError');
      };
      homeKey();
      await drain();
      assert.equal(underlay, home);
      assert.ok(frames > 12);
    })();
  }
);
