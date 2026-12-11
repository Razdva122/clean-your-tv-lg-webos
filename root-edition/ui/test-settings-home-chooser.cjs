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
  assert.equal(visit.textContent, 'LG Home via Home Chooser');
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
  assert.equal(visit.textContent, 'LG Home via Home Chooser');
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
  assert.equal(closed, 1, 'Root Home window closes after the launch');
  assert(!panel.isOpen());
  assert.equal(enables(), 0);
  // A never-activated legacy Root install reports no intent at all (#997).
  status.intent = null;
  panel.open();
  await tick();
  assert.equal(
    message.textContent,
    'Home opens the launcher selected in Home Chooser.'
  );
  assert(!hint.hidden, 'manager hint stays shown without an intent');
  assert(!change.disabled);
  assert.equal(change.attrs['aria-checked'], 'false');
  console.log(
    'PASS Home Chooser mode: locked Change Home, Home Chooser visit and hidden startup choices'
  );
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
