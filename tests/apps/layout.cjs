const assert = require('node:assert/strict');
const fs = require('fs');
assert.ok(
  fs.existsSync(__dirname + '/../../launcher/app-library.js'),
  'app library must exist'
);
const create = require('../../launcher/app-library').create;
const inventory = [
  { id: 'a', title: 'A', icon: '' },
  { id: 'b', title: 'B', icon: '' },
  { id: 'c', title: 'C', icon: '' },
  { id: 'io.github.razdva122.cytvinstaller', title: 'Clean Your TV', icon: '' }
];
const map = new Map();
const storage = {
  getItem: (k) => map.get(k) || null,
  setItem: (k, v) => map.set(k, v)
};
const config = { columns: 5, dockApps: ['b'], hiddenApps: ['c'] };
let model = create(storage, inventory, config);
assert.deepEqual(
  model.visible().map((a) => a.id),
  ['b', 'a']
);
model.save(['a', 'b'], ['c']);
model.save(['b'], ['c', 'a']);
model = create(storage, inventory, config);
assert.deepEqual(
  model.visible().map((a) => a.id),
  ['b']
);
assert.deepEqual(
  model.available().map((a) => a.id),
  ['a', 'c']
);
model.refresh([...inventory, { id: 'd', title: 'D', icon: '' }]);
assert.deepEqual(
  model.visible().map((a) => a.id),
  ['b'],
  'refresh must not add tiles automatically'
);
model.add('d');
assert.deepEqual(
  model.visible().map((a) => a.id),
  ['b', 'd']
);
model = create(storage, inventory, config);
assert.deepEqual(
  model.visible().map((a) => a.id),
  ['b', 'd'],
  'newly discovered app survives restart'
);
model.save([], ['a', 'b', 'c', 'd']);
assert.deepEqual(model.visible(), []);
model.add('a');
model.add('a');
assert.deepEqual(
  model.visible().map((a) => a.id),
  ['a'],
  'no duplicate tiles'
);
model.refresh([
  { id: 'a', title: 'A', icon: '' },
  { id: 'com.local.nativehome', title: 'Helper', icon: '' },
  { id: 'com.gathin.tvhome.ribbon', title: 'Ribbon', icon: '' }
]);
assert.deepEqual(
  model.available().map((a) => a.id),
  ['b', 'c', 'd'],
  'partial inventory preserves known apps and excludes internal components'
);
const bad = create(
  {
    getItem: () => '{bad',
    setItem() {
      throw Error('full');
    }
  },
  inventory,
  config
);
assert.deepEqual(
  bad.visible().map((a) => a.id),
  ['b', 'a']
);
assert.throws(() => bad.save([], ['a', 'b', 'c']));
assert.deepEqual(
  bad.visible().map((a) => a.id),
  ['b', 'a'],
  'failed writes must not change layout'
);
const utilities = [
  { id: 'com.sdk.ares.hostedapp', title: 'Ares Hosted App', icon: '' },
  { id: 'com.cleanyourtv.root.updater', title: 'Root Updater', icon: '' }
];
const saved = { version: 1, ids: ['a'], hidden: [], catalog: utilities };
const picker = create(
  { getItem: () => JSON.stringify(saved), setItem() {} },
  inventory,
  config
);
assert.deepEqual(
  picker.available().map((a) => a.id),
  ['b', 'c'],
  'saved development/updater utilities must not appear in Add app'
);
picker.refresh(utilities.concat({ id: 'd', title: 'D', icon: '' }));
assert.deepEqual(
  picker.available().map((a) => a.id),
  ['b', 'c', 'd'],
  'fresh inventory keeps ordinary apps selectable and hides only the two utilities'
);
const existing = create(
  {
    getItem: () => JSON.stringify({ ...saved, ids: utilities.map((a) => a.id) })
  },
  utilities,
  config
);
assert.deepEqual(
  existing.visible().map((a) => a.id),
  utilities.map((a) => a.id),
  'picker exclusions must preserve existing Home tiles'
);
// HDMI choices use their own IDs and follow the independent EIM inventory.
const hdmi = 'com.webos.app.hdmi1';
const pinned = 'input:' + hdmi;
let inputs = [
  { appId: hdmi, label: 'Xbox', source: 'ext://hdmi:1', connected: true },
  { appId: 'com.webos.app.livetv', label: 'Live TV', source: null }
];
map.clear();
let withInputs = create(storage, inventory, config, () => inputs);
assert.deepEqual(
  withInputs.visible().map((a) => a.id),
  ['b', 'a']
);
assert.deepEqual(
  withInputs.available().map((a) => a.id),
  ['c', pinned]
);
withInputs.add(pinned);
withInputs.save([pinned, 'b', 'a'], ['c']);
withInputs.refresh(inventory, ['a', 'b', 'c']);
assert.equal(withInputs.visible()[0].title, 'Xbox');
inputs = [];
withInputs = create(storage, inventory, config, () => inputs);
assert.deepEqual(
  withInputs.visible().map((a) => a.id),
  ['b', 'a']
);
withInputs.save(['a', 'b'], ['c']);
withInputs.add('c');
inputs = [
  { appId: hdmi, label: 'Console', source: 'ext://hdmi:1', connected: false }
];
assert.deepEqual(
  withInputs.visible().map((a) => a.id),
  [pinned, 'a', 'b', 'c']
);
assert.equal(withInputs.visible()[0].title, 'Console');
assert.equal(withInputs.visible()[0].input.connected, false);
withInputs.save(['a', 'b', 'c'], [pinned]);
withInputs.refresh(inventory, ['a', 'b', 'c']);
assert.deepEqual(withInputs.hidden(), [pinned]);
assert.equal(withInputs.available()[0].id, pinned);
withInputs.add(pinned);
assert.deepEqual(
  withInputs.visible().map((a) => a.id),
  ['a', 'b', 'c', pinned]
);
assert.equal(
  JSON.parse(map.get('tvhome.layout')).catalog.some((a) => a.id === pinned),
  false
);

const requestedApps = [
  'oqee.tv',
  'netflix',
  'youtube.leanback.v4',
  'com.webos.app.livetv',
  'com.webos.app.discovery'
].map((id) => ({ id, title: id, icon: '' }));
map.clear();
const requestedOrder = create(storage, requestedApps, {
  ...config,
  dockApps: requestedApps.map((app) => app.id).reverse(),
  hiddenApps: requestedApps.map((app) => app.id)
});
assert.deepEqual(
  requestedOrder.visible().map((app) => app.id),
  requestedApps.map((app) => app.id),
  'the requested Home app order is visible even when earlier preferences hide or reorder those apps'
);

console.log(
  'PASS app layout, migration, refresh, restart, empty screen and storage errors'
);
