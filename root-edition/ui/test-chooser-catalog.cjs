const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const calls = [];
const info = {
  apiVersion: 3,
  root: true,
  permitted: true,
  isSelectedHome: false
};
const icon = 'data:image/png;base64,AAAA';
const replies = {
  getInfo: () => info,
  listApps: () => ({
    apps: [
      { id: 'one', title: 'One', icon: 'file:///private' },
      { id: 'two', title: 'Two' },
      { id: 'hidden', title: 'Hidden', visible: false }
    ]
  }),
  getIcons: ({ items }) => ({
    icons: items.map((item) =>
      item.id === 'two'
        ? { dataUrl: icon }
        : items.length > 1
          ? { errorCode: 'overBudget' }
          : { dataUrl: 'file:///private' }
    )
  }),
  listInputs: () => ({
    inputs: [
      {
        id: 'com.webos.app.hdmi1',
        inputId: 'HDMI_1',
        label: 'HDMI',
        connected: true,
        signal: false
      }
    ]
  })
};
const context = {
  setTimeout,
  clearTimeout,
  document: { querySelector: () => true },
  PalmServiceBridge: class {
    call(url, raw) {
      calls.push([url, JSON.parse(raw)]);
      const reply = replies[url.split('/').pop()](JSON.parse(raw));
      this.onservicecallback(JSON.stringify({ returnValue: true, ...reply }));
    }
    cancel() {}
  }
};
context.window = context;
for (const file of [
  'chooser-catalog.js',
  '../../launcher/app-library.js',
  '../../launcher/input-sources.js'
])
  vm.runInNewContext(fs.readFileSync(__dirname + '/' + file, 'utf8'), context);
function read() {
  let result;
  context.AppLibrary.installed(
    (apps, ids) => {
      result = { apps, ids };
    },
    ['two']
  );
  return result;
}
const catalog = read();
assert.equal(catalog.apps.length, 2);
assert.equal(catalog.apps[0].icon, '');
assert.equal(catalog.apps[1].icon, icon);
assert.equal(calls[2][1].items[0].id, 'two');
assert.equal(calls.length, 4);
const values = new Map();
const storage = {
  getItem(key) {
    return values.get(key) || null;
  },
  setItem(key, value) {
    values.set(key, value);
  }
};
let library = context.AppLibrary.create(storage, [], {});
library.refresh(catalog.apps, catalog.ids, false);
assert.deepEqual(Array.from(library.visible(), (a) => a.id).sort(), [
  'one',
  'two'
]);
const layout = JSON.stringify({
  version: 1,
  ids: ['two', 'absent', 'one'],
  hidden: ['one'],
  catalog: catalog.apps
});
storage.setItem('tvhome.layout', layout);
library = context.AppLibrary.create(storage, [], {});
library.refresh(catalog.apps, catalog.ids, false);
assert.deepEqual(
  Array.from(library.visible(), (a) => a.id),
  ['two']
);
assert.equal(storage.getItem('tvhome.layout'), layout);
const sources = context.InputSources.create({
  root: true,
  call: () => assert.fail()
});
sources.start();
assert.equal(sources.list()[0].appId, 'com.webos.app.hdmi1');
assert.equal(sources.list()[0].noSignal, true);
info.permitted = false;
assert.equal(read().apps, null);
info.permitted = true;
replies.listApps = () => ({ apps: [] });
assert.equal(read().apps, null);
assert.ok(
  calls.every(([url]) =>
    url.startsWith('luna://org.webosbrew.homechooser.service/')
  )
);
