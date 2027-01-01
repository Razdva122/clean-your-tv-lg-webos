// Home Chooser mode (#997): Change Home and startup choices are hidden.
// "Open LG Home" opens Home Chooser.
const assert = require('node:assert/strict'),
  vm = require('vm'),
  fs = require('fs');
const buttons = [],
  elements = [],
  listeners = {},
  calls = [];
let finishOpening,
  selected,
  failLaunch = false,
  closed = 0,
  restores = 0,
  delayStatus = false;
const pending = [];
class Element {
  constructor(tag) {
    this.tag = tag;
    this.hidden = false;
    this.disabled = false;
    this.attrs = {};
    elements.push(this);
    if (tag === 'button') buttons.push(this);
  }
  appendChild() {}
  setAttribute(k, v) {
    this.attrs[k] = v;
  }
  removeAttribute(k) {
    delete this.attrs[k];
  }
  focus() {
    selected = this;
    if (this.onfocus) this.onfocus();
  }
}
const document = {
  body: new Element('body'),
  activeElement: { focus() {} },
  createElement: (t) => new Element(t),
  addEventListener: (n, f) => (listeners[n] = f)
};
const status = {
  intent: { phase: 'disabled', enabled: false },
  effective: {},
  recovery: { integrity_verified: true },
  external_home: 'home-chooser',
  persistent_enable_available: false
};
const context = {
  window: {
    addEventListener() {},
    close() {
      closed++;
    },
    RootUpdates: { open() {} }
  },
  document,
  Promise,
  setTimeout: (callback, ms) =>
    ms === 1500 ? (finishOpening = callback) : setTimeout(callback, ms),
  clearTimeout,
  createRootExit: () => async () => {
    restores++;
  },
  PalmServiceBridge: class {
    cancel() {}
    call(uri, raw) {
      const payload = JSON.parse(raw);
      calls.push({ uri, payload });
      let r = { returnValue: true };
      if (payload.startup) {
        r.result = {
          returnValue: true,
          result: { sources: { tv: true, youtube: false }, active: false }
        };
      } else if (uri.endsWith('/status')) {
        if (delayStatus) {
          pending.push(this);
          return;
        }
        r.result = { returnValue: true, result: status };
      } else if (uri.endsWith('/enable')) {
        r.result = { returnValue: true, result: {} };
      } else if (uri.endsWith('/launch') && failLaunch) r.returnValue = false;
      this.onservicecallback(JSON.stringify(r));
    }
  }
};
vm.runInNewContext(
  fs.readFileSync(__dirname + '/root-settings.js', 'utf8'),
  context
);
const panel = context.window.RenewalPanel,
  tick = () => new Promise((r) => setImmediate(r));
function key(keyCode) {
  listeners.keydown({
    keyCode,
    preventDefault() {},
    stopImmediatePropagation() {}
  });
}
// A fresh Settings page on the real service handler, which refuses overlapping
// reads. `replies` are the Root status per read, the last one repeats; null means
// the read fails, 'hang' never answers and a promise answers later. Time passes only through advance().
function early(...replies) {
  const pause = () => new Promise((r) => setImmediate(r)),
    own = [],
    events = {},
    launched = [],
    methods = [];
  let closed = 0,
    now = 0,
    timers = [];
  const handlers = require('../service/handlers')(
    async (method) => {
      methods.push(method);
      await pause();
      const reply = replies.length > 1 ? replies.shift() : replies[0];
      if (reply === 'hang') return new Promise(() => {});
      if (!reply) throw new Error('Status unavailable');
      return reply;
    },
    null,
    async (operation) => {
      await pause();
      if (operation === 'card-on' || operation === 'card-off') {
        methods.push(operation);
        return {
          returnValue: true,
          result: {
            native_input: operation === 'card-on' ? 'active' : 'disabled'
          }
        };
      }
      return { sources: { tv: true, youtube: false }, active: false };
    }
  );
  const create = (tag) => {
      const element = new Element(tag);
      own.push(element);
      return element;
    },
    page = {
      body: create('body'),
      activeElement: { focus() {} },
      createElement: create,
      addEventListener: (n, f) => (events[n] = f)
    },
    window = { addEventListener() {}, close: () => closed++ };
  vm.runInNewContext(fs.readFileSync(__dirname + '/root-settings.js', 'utf8'), {
    window,
    document: page,
    Promise,
    setTimeout: (run, delay) => {
      timers.push({ run, at: now + delay });
      return timers.at(-1);
    },
    clearTimeout: (timer) => (timers = timers.filter((t) => t !== timer)),
    createRootExit: () => async () => {},
    PalmServiceBridge: class {
      cancel() {}
      call(uri, raw) {
        const payload = JSON.parse(raw),
          method = uri.split('/').pop(),
          done = (value) => this.onservicecallback(JSON.stringify(value));
        if (method === 'launch') {
          launched.push(payload.id);
          done({ returnValue: true });
        } else
          handlers[method](payload).then((result) =>
            done({ returnValue: true, result })
          );
      }
    }
  });
  return {
    panel: window.RenewalPanel,
    handlers,
    methods,
    message: () =>
      own.find((e) => e.className === 'settings-status').textContent,
    startup: () =>
      own.find(
        (e) =>
          e.textContent === 'Open Clean Your TV first' && e.tag === 'button'
      ),
    change: () => own.find((e) => e.textContent === 'Change Home'),
    visit: () => own.find((e) => e.className === 'home-visit-button'),
    launched,
    closed: () => closed,
    reopen: () => events.webOSRelaunch(),
    back: (code = 461) =>
      events.keydown({
        keyCode: code,
        preventDefault() {},
        stopImmediatePropagation() {}
      }),
    hide: () => {
      page.hidden = true;
      events.visibilitychange();
    },
    advance: (ms) => {
      now += ms;
      const due = timers.filter((t) => t.at <= now);
      timers = timers.filter((t) => t.at > now);
      due.forEach((t) => t.run());
    },
    settle: async (turns = 40) => {
      for (let i = 0; i < turns; i++) await pause();
    }
  };
}
const enables = () => calls.filter((c) => c.uri.endsWith('/enable')).length;
const launches = () => calls.filter((c) => c.uri.endsWith('/launch'));
(async () => {
  panel.open();
  assert(buttons[0].hidden);
  assert(elements.find((e) => e.className === 'startup-sources').hidden);
  await tick();
  assert(!calls.some((c) => c.payload.startup));
  const change = buttons[0],
    visit = buttons[1],
    message = elements.find((e) => e.className === 'settings-status'),
    sourceButtons = buttons.filter((b) =>
      ['LG Channels / Live TV', 'YouTube'].includes(b.textContent)
    ),
    sourceGroup = elements.find((e) => e.className === 'startup-sources');
  assert.equal(change.textContent, 'Change Home');
  assert.equal(visit.textContent, 'Restore LG Home in Home Chooser');
  assert(change.hidden && change.disabled);
  assert(!elements.some((e) => e.id === 'rootHomeManagerHint' && !e.hidden));
  assert.equal(
    message.textContent,
    'Home opens the launcher selected in Home Chooser.'
  );
  assert(sourceGroup.hidden, 'startup choices are hidden');
  assert.equal(sourceButtons.length, 2);
  assert(sourceButtons.every((b) => b.hidden && b.disabled));
  const chooserHint = elements.find((e) => e.id === 'rootHomeChooserHint');
  assert(!chooserHint.hidden, 'visit hint explains selecting LG Home');
  assert.equal(chooserHint.textContent, 'Select LG Home in Home Chooser.');
  assert.equal(visit.attrs['aria-describedby'], 'rootHomeChooserHint');
  // Remote focus starts on Restore and skips Change Home in both directions.
  assert.equal(selected, visit);
  key(39);
  assert.notEqual(selected, change);
  key(37);
  assert.equal(selected, visit);
  key(37);
  assert.notEqual(selected, change);
  key(39);
  assert.equal(selected, visit);
  assert.equal(enables(), 0);
  // A status refresh keeps startup choices hidden while it is checking.
  delayStatus = true;
  listeners.webOSRelaunch();
  await tick();
  assert(change.hidden && change.disabled);
  assert(sourceGroup.hidden, 'no flicker while status is checking');
  assert.equal(visit.textContent, 'Restore LG Home in Home Chooser');
  pending.splice(0).forEach((bridge) =>
    bridge.onservicecallback(
      JSON.stringify({
        returnValue: true,
        result: { returnValue: true, result: status }
      })
    )
  );
  delayStatus = false;
  await tick();
  assert(change.hidden && change.disabled);
  // A failed launch keeps Settings and Root Home open; nothing falls back to LG Home.
  failLaunch = true;
  visit.onclick();
  assert.equal(message.textContent, 'Opening Home Chooser…');
  await tick();
  await tick();
  assert.equal(launches().at(-1).payload.id, 'org.webosbrew.homechooser');
  assert(panel.isOpen());
  assert.equal(closed, 0);
  assert(!visit.disabled);
  assert.equal(
    message.textContent,
    'Could not open Home Chooser. Try again.',
    'the status refresh keeps the error readable'
  );
  failLaunch = false;
  const before = calls.length;
  // The Home Chooser visit launches Home Chooser, never LG Home or restore.
  visit.onclick();
  await tick();
  await tick();
  assert.equal(launches().at(-1).payload.id, 'org.webosbrew.homechooser');
  assert(
    launches().every((c) => c.payload.id !== 'com.webos.app.home'),
    'LG Home is never launched in Home Chooser mode'
  );
  assert.equal(restores, 0);
  // Home Chooser is a side panel: an empty foreground would start the selected
  // Home again and close that panel before LG Home can be selected.
  assert.equal(closed, 0, 'Root Home stays open behind Home Chooser');
  assert(panel.isOpen(), 'Settings stays open');
  assert.equal(calls.length, before + 1);
  assert.equal(message.textContent, 'Opening Home Chooser…');
  finishOpening();
  assert(!visit.disabled);
  assert.equal(
    message.textContent,
    'Home opens the launcher selected in Home Chooser.'
  );
  assert.equal(enables(), 0);
  // A never-activated legacy Root install reports no intent at all (#997).
  status.intent = null;
  key(461);
  assert(!panel.isOpen());
  panel.open();
  await tick();
  assert.equal(
    message.textContent,
    'Home opens the launcher selected in Home Chooser.'
  );
  assert(change.hidden && change.disabled);
  assert.equal(selected, visit);
  for (const active of [false, true]) {
    const run = early({ ...status, intent: null, card_startup: active });
    run.panel.open();
    await run.settle();
    const startup = run.startup();
    assert(!startup.hidden && !startup.disabled);
    assert.equal(startup.attrs['aria-checked'], String(active));
    startup.onclick();
    await run.settle();
    assert(run.methods.includes(active ? 'card-off' : 'card-on'));
    assert(!run.methods.includes('enable') && !run.methods.includes('restore'));
  }
  const ordinary = { intent: { phase: 'disabled' }, effective: {} };
  for (const [reply, id] of [
    [ordinary, 'com.webos.app.home'],
    [status, 'org.webosbrew.homechooser'],
    [{ ...ordinary, home_chooser_detected: true }, 'org.webosbrew.homechooser']
  ]) {
    for (const next of [null, 'hang']) {
      const run = early(reply, next);
      run.panel.open();
      assert(run.visit().disabled, 'unknown owner');
      run.visit().onclick();
      await run.settle();
      assert.equal(run.change().hidden, reply !== ordinary);
      assert.equal(run.change().disabled, reply !== ordinary);
      assert.deepEqual(run.launched, [], 'no deferred launch');
      run.reopen();
      await run.settle();
      run.visit().onclick();
      assert.deepEqual(
        run.launched,
        [id],
        'confirmed owner launches immediately'
      );
    }
  }
  for (const method of ['restore', 'status']) {
    let release;
    const run = early(
      new Promise((resolve) => {
        release = resolve;
      }),
      status
    );
    const holder = run.handlers[method]({});
    run.panel.open();
    await run.settle();
    assert(run.visit().disabled);
    if (method === 'restore') assert.equal(run.message(), 'Recovery busy');
    release(status);
    await holder;
    run.advance(500);
    await run.settle();
    assert.deepEqual(
      run.methods,
      method === 'restore' ? ['restore'] : ['status', 'status']
    );
    assert.equal(run.visit().disabled, method === 'restore');
  }
  let releaseRead;
  const locked = early(
    new Promise((resolve) => {
      releaseRead = resolve;
    })
  );
  const heldRead = locked.handlers.status({});
  locked.panel.open();
  await locked.settle();
  for (let i = 0; i < 13; i++) {
    locked.advance(500);
    await locked.settle();
  }
  assert(locked.visit().disabled);
  assert.equal(
    locked.message(),
    'Response timed out. Check status before retrying.'
  );
  releaseRead(status);
  await heldRead;
  for (const code of [27, 461]) {
    let answer;
    const run = early(
      new Promise((resolve) => {
        answer = resolve;
      }),
      status
    );
    run.panel.open();
    await run.settle();
    run.back(code);
    assert(!run.panel.isOpen());
    run.panel.open();
    run.visit().onclick();
    answer(ordinary);
    await run.settle();
    assert(run.change().hidden);
    assert.deepEqual(run.launched, []);
    run.visit().onclick();
    assert.deepEqual(run.launched, ['org.webosbrew.homechooser']);
  }
  for (const invalid of [
    null,
    'hang',
    { intent: false },
    { intent: null, external_home: 'invalid' }
  ]) {
    const run = early(invalid);
    run.panel.open();
    await run.settle();
    run.advance(15000);
    await run.settle();
    run.visit().onclick();
    assert.deepEqual(run.launched, []);
    assert(run.visit().disabled);
  }
  for (const action of ['back', 'hide', 'reopen']) {
    let answer;
    const late = early(
      new Promise((resolve) => {
        answer = resolve;
      }),
      status
    );
    late.panel.open();
    await late.settle();
    late.visit().onclick();
    late[action]();
    if (action === 'back')
      assert(!late.panel.isOpen(), 'Back works during lookup');
    answer(status);
    await late.settle();
    assert.deepEqual(late.launched, [], action);
  }
  console.log(
    'PASS Home Chooser mode: hidden Change Home, Home Chooser visit, early press and hidden startup choices'
  );
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
