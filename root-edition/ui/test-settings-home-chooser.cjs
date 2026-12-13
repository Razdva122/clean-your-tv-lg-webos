// Home Chooser mode (#997): Change Home stays focusable but can never be
// switched on, "Open LG Home" opens Home Chooser and startup choices are hidden.
const assert = require('node:assert/strict'),
  vm = require('vm'),
  fs = require('fs');
const buttons = [],
  elements = [],
  listeners = {},
  calls = [];
let selected,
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
  setTimeout,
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
    launched = [];
  let closed = 0,
    now = 0,
    timers = [];
  const handlers = require('../service/handlers')(
    async () => {
      await pause();
      const reply = replies.length > 1 ? replies.shift() : replies[0];
      if (reply === 'hang') return new Promise(() => {});
      if (!reply) throw new Error('Status unavailable');
      return reply;
    },
    null,
    async () => {
      await pause();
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
    visit: () => own.find((e) => e.className === 'home-visit-button'),
    launched,
    closed: () => closed,
    reopen: () => events.webOSRelaunch(),
    hide: () => {
      page.hidden = true;
      events.visibilitychange();
    },
    advance: (ms) => {
      now += ms;
      timers.filter((t) => t.at <= now).forEach((t) => t.run());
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
  await tick();
  const change = buttons[0],
    visit = buttons[1],
    hint = elements.find((e) => e.id === 'rootHomeManagerHint'),
    message = elements.find((e) => e.className === 'settings-status'),
    sourceButtons = buttons.filter((b) =>
      ['LG Channels / Live TV', 'YouTube'].includes(b.textContent)
    ),
    sourceGroup = elements.find((e) => e.className === 'startup-sources');
  assert.equal(change.textContent, 'Change Home');
  assert.equal(visit.textContent, 'Restore LG Home in Home Chooser');
  assert(!change.disabled, 'Change Home stays focusable');
  assert(!change.hidden);
  assert.equal(change.attrs.role, 'switch');
  assert.equal(change.attrs['aria-checked'], 'false');
  assert.equal(change.attrs['aria-describedby'], 'rootHomeManagerHint');
  assert(!hint.hidden, 'manager hint is shown');
  assert.equal(hint.textContent, 'Home button is managed by Home Chooser.');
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
  // Remote focus starts on Change Home and skips hidden startup switches.
  assert.equal(selected, change);
  key(39);
  assert.equal(selected, visit);
  key(37);
  assert.equal(selected, change);
  // OK and click both explain the state and never request enable.
  key(13);
  listeners.keyup && listeners.keyup({ keyCode: 13 });
  change.onclick();
  await tick();
  assert.equal(enables(), 0, 'Change Home never requests enable');
  assert.equal(message.textContent, 'Home button is managed by Home Chooser.');
  assert.equal(change.attrs['aria-checked'], 'false');
  assert(!change.disabled);
  assert(panel.isOpen());
  // A status refresh keeps startup choices hidden while it is checking.
  delayStatus = true;
  listeners.webOSRelaunch();
  await tick();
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
  assert(!change.disabled);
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
  assert(!hint.hidden, 'manager hint stays shown without an intent');
  assert(!change.disabled);
  assert.equal(change.attrs['aria-checked'], 'false');
  // Pressed before the first status reply, with the real single-flight service.
  for (const [name, reply, expected, closes] of [
    ['Home Chooser mode', status, 'org.webosbrew.homechooser', 0],
    [
      'without Home Chooser',
      { intent: { phase: 'disabled' }, effective: {} },
      'com.webos.app.home',
      1
    ],
    ['failed status', null, 'com.webos.app.home', 1]
  ]) {
    // At every moment: the startup read, the status read and after both.
    for (let moment = 0; moment < 12; moment++) {
      const run = early(reply),
        label = name + ', moment ' + moment;
      run.panel.open();
      await run.settle(moment);
      run.visit().onclick();
      if (!moment)
        assert.equal(run.launched.length, 0, 'nothing opens unchecked');
      await run.settle();
      assert.deepEqual(run.launched, [expected], label);
      assert.equal(run.closed(), closes, label);
    }
  }
  // Hidden or reopened during the check: nothing opens late.
  for (const action of ['hide', 'reopen']) {
    const late = early(status);
    late.panel.open();
    late.visit().onclick();
    late[action]();
    await late.settle();
    assert.deepEqual(late.launched, [], action);
    assert.equal(late.closed(), 0, action);
    assert(!late.visit().disabled, action);
    if (action === 'reopen')
      assert.equal(late.visit().textContent, 'Restore LG Home in Home Chooser');
  }
  // A refused first read, such as during TV startup, leaves the manager unknown.
  const recovered = early(null, status);
  recovered.panel.open();
  await recovered.settle();
  assert.equal(recovered.visit().textContent, 'Open LG Home');
  recovered.visit().onclick();
  await recovered.settle();
  assert.deepEqual(recovered.launched, ['org.webosbrew.homechooser']);
  // A hanging service never blocks the way to LG Home for longer than 15 s.
  const hung = early('hang');
  hung.panel.open();
  hung.visit().onclick();
  await hung.settle();
  hung.advance(14999);
  await hung.settle();
  assert.deepEqual(hung.launched, []);
  hung.advance(1);
  await hung.settle();
  assert.deepEqual(hung.launched, ['com.webos.app.home']);
  // A reply after the limit: the next refresh waits for it instead of colliding.
  let answer;
  const slow = early(new Promise((r) => (answer = r)), status);
  slow.panel.open();
  slow.visit().onclick();
  await slow.settle();
  slow.reopen();
  slow.advance(15000);
  await slow.settle();
  answer(status);
  await slow.settle();
  assert.deepEqual(slow.launched, []);
  assert.equal(slow.visit().textContent, 'Restore LG Home in Home Chooser');
  console.log(
    'PASS Home Chooser mode: locked Change Home, Home Chooser visit, early press and hidden startup choices'
  );
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
