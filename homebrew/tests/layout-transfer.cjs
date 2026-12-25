const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const script = fs.readFileSync('homebrew/layout-transfer.js', 'utf8');
function app(source, values, params = {}) {
  const window = new EventTarget();
  const document = new EventTarget();
  document.body = {
    appendChild(node) {
      node.parentNode = this;
    },
    removeChild() {}
  };
  document.createElement = () => ({
    style: {},
    click() {
      this.onclick();
    },
    focus() {},
    appendChild() {}
  });
  window.webOSSystem = { launchParams: JSON.stringify(params) };
  window.CYTVLegacyExport = source;
  window.location = {
    reload() {
      window.reloaded = true;
    }
  };
  const localStorage = {
    getItem: (k) => values[k] ?? null,
    setItem: (k, v) => (values[k] = v),
    removeItem: (k) => delete values[k]
  };
  class PalmServiceBridge {
    call(uri, raw) {
      assert.equal(uri, 'luna://com.webos.applicationManager/launch');
      window.sent = JSON.parse(raw);
      this.onservicecallback('{"returnValue":true}');
    }
  }
  vm.runInNewContext(script, {
    window,
    document,
    localStorage,
    PalmServiceBridge,
    navigator: { language: 'ru' }
  });
  window.key = (keyCode) =>
    window.dispatchEvent(Object.assign(new Event('keydown'), { keyCode }));
  window.accept = () => {
    window.key(39);
    window.key(13);
  };
  return window;
}
const old = {
  'tvhome.layout': JSON.stringify({
    version: 1,
    ids: ['a', 'input:HDMI_3'],
    hidden: ['b'],
    catalog: [{ title: 'private' }],
    showAddApp: false
  }),
  'tvhome.language': 'ru',
  'tvhome.theme.choice.v1': JSON.stringify({
    id: 'builtin:classic',
    title: 'Classic'
  }),
  secret: 'private'
};
const cancelled = app(true, { ...old });
cancelled.key(13);
assert.equal(cancelled.sent, undefined);
const w = app(true, { ...old });
w.accept();
assert.equal(w.sent.id, 'io.github.razdva122.cytvhome');
assert.ok(!JSON.stringify(w.sent).includes('private'));
const values = {},
  n = app(false, values, w.sent.params);
assert.deepEqual(values, {});
n.accept();
assert(n.reloaded);
assert.equal(values['tvhome.language'], 'ru');
assert.deepEqual(JSON.parse(values['tvhome.layout']), {
  version: 1,
  ids: ['a', 'input:HDMI_3'],
  hidden: ['b'],
  showAddApp: false,
  catalog: []
});
const occupied = { 'tvhome.layout': 'old' };
app(false, occupied, w.sent.params).accept();
assert.deepEqual(occupied, { 'tvhome.layout': 'old' });
w.sent.params.cytvLayoutTransfer.layout.ids = ['bad/url'];
const bad = {};
app(false, bad, w.sent.params).accept();
assert.deepEqual(bad, {});
console.log(
  'PASS consent, fixed destination, limited payload, invalid and occupied receivers'
);
