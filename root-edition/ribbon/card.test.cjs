const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const create = require('./home-entry');
const listeners = {};
let theme = { id: 'builtin:ribbon', trial: false };
let content = true;
let activations = 0;
let calls = [];
const document = {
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
  ThemeManager: window.ThemeManager
});
window.installRibbonHomeEntry((uri, payload, reply) => {
  calls.push([uri, JSON.parse(JSON.stringify(payload))]);
  reply({ returnValue: true, result: { content } });
}, null);
const launch = 'luna://com.webos.applicationManager/launch';
const status = 'luna://com.cleanyourtv.root.preview.service/status';
const popup = 'com.cleanyourtv.root.ribbon.popup';
listeners['ribbon-rendered']();
listeners['home-theme-change']();
assert.deepEqual(calls, [
  [launch, { id: popup, preload: 'full', params: { ribbonPreload: true } }]
]);
calls = [];
listeners.webOSRelaunch({ detail: {} });
assert.deepEqual(calls, [
  [status, { presentation: 'context' }],
  [launch, { id: popup }]
]);
assert.equal(activations, 0);
calls = [];
listeners.webOSRelaunch({ detail: { ribbonTestContent: true } });
assert.equal(activations, 1);
assert.deepEqual(calls, []);
content = null;
listeners.webOSRelaunch({ detail: {} });
assert.equal(activations, 2);
assert.deepEqual(calls, [[status, { presentation: 'context' }]]);
theme = { id: 'builtin:classic', trial: false };
calls = [];
listeners.webOSRelaunch({ detail: {} });
assert.equal(activations, 3);
assert.deepEqual(calls, []);
