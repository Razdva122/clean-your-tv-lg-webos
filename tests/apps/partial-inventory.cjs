const assert = require('node:assert/strict');
const { test } = require('node:test');
const { create } = require('../../launcher/app-library');
const inventory = [
  { id: 'a', title: 'Alpha' },
  { id: 'b', title: 'Beta' },
  { id: 'c', title: 'Gamma' }
];
function setup() {
  const values = new Map();
  const storage = {
    getItem: (k) => values.get(k) || null,
    setItem: (k, v) => values.set(k, v)
  };
  return {
    storage,
    model: create(storage, inventory, { dockApps: ['a', 'b', 'c'] })
  };
}
test('hidden app remains available after an incomplete TV inventory response', () => {
  const { model, storage } = setup();
  model.save(['b', 'c'], ['a']);
  model.refresh([
    { id: 'b', title: 'Beta updated' },
    { id: 'd', title: 'Delta' }
  ]);
  assert.deepEqual(
    model.available().map((a) => a.id),
    ['a', 'd']
  );
  model.add('a');
  assert.deepEqual(
    model.visible().map((a) => a.id),
    ['b', 'c', 'a']
  );
  assert.equal(model.visible()[0].title, 'Beta updated');
  assert.deepEqual(
    create(storage, [], {})
      .visible()
      .map((a) => a.id),
    ['b', 'c', 'a']
  );
});
test('Undo restores the whole layout after a partial or empty refresh', () => {
  for (const response of [[{ id: 'a', title: 'Alpha' }], []]) {
    const { model } = setup();
    model.refresh(response);
    model.save(['b', 'c'], ['a']);
    model.save(['a', 'b', 'c'], []);
    assert.deepEqual(
      model.visible().map((a) => a.id),
      ['a', 'b', 'c']
    );
  }
});
test('a full refresh cannot evict pinned or hidden tiles just by filling the catalog', () => {
  const discoveries = Array.from({ length: 200 }, (_, i) => ({
    id: 'new' + i,
    title: 'New ' + i
  }));
  const old = inventory.map((a) => a.id);
  const known = old.concat(discoveries.map((a) => a.id));
  for (const installed of [undefined, known]) {
    const { model, storage } = setup();
    model.save(['c', 'a'], ['b']);
    model.refresh(discoveries, installed);
    assert.deepEqual(
      model.visible().map((a) => a.id),
      ['c', 'a']
    );
    assert(model.available().some((a) => a.id === 'b'));
    assert.equal(model.available().length, 198);
    model.add('new0');
    const restored = create(storage, discoveries, {});
    assert.deepEqual(
      restored.visible().map((a) => a.id),
      ['c', 'a', 'new0']
    );
    assert(restored.available().some((a) => a.id === 'b'));
    restored.refresh(
      discoveries,
      known.filter((id) => id !== 'c')
    );
    assert.deepEqual(
      restored.visible().map((a) => a.id),
      ['a', 'new0']
    );
  }
});
test('batch add validates the current TV snapshot and writes the selection once', () => {
  const { storage, model } = setup();
  model.save(['b'], ['a', 'c']);
  model.setShowAddApp(false);
  let reads = 0,
    writes = 0;
  const write = storage.setItem;
  storage.setItem = (key, value) => {
    writes++;
    write(key, value);
  };
  const input = { appId: 'hdmi1', label: 'HDMI 1', source: 'ext://hdmi:1' };
  const home = create(storage, inventory, {}, () => {
    reads++;
    return [input];
  });
  assert.throws(() => home.addMany(['a', 'input:missing']), /app-unavailable/);
  assert.throws(() => home.addMany([]));
  assert.equal(writes, 0);
  assert.deepEqual(home.hidden(), ['a', 'c']);
  reads = 0;
  home.addMany(['c', 'input:hdmi1', 'a']);
  assert.equal(writes, 1);
  assert.equal(reads, 1);
  const restored = create(storage, inventory, {}, () => [input]);
  assert.deepEqual(
    restored.visible().map((a) => a.id),
    ['b', 'c', 'input:hdmi1', 'a']
  );
  assert.deepEqual(restored.hidden(), []);
  assert.equal(restored.showAddApp(), false);
});
test('rejected storage writes never publish a partial selection or catalog', () => {
  const { storage, model } = setup();
  model.save(['b'], ['a', 'c']);
  storage.setItem = () => {};
  assert.throws(() => model.addMany(['a', 'c']), /not saved/);
  assert.throws(
    () => model.refresh([{ id: 'b', title: 'Changed' }], ['b']),
    /not saved/
  );
  assert.deepEqual(
    model.visible().map((a) => a.title),
    ['Beta']
  );
  assert.deepEqual(model.hidden(), ['a', 'c']);
});
test('special property names are ordinary app IDs and utilities stay excluded', () => {
  const { storage } = setup();
  const ids = ['__proto__', 'constructor', 'toString'];
  const utility = 'com.sdk.ares.hostedapp';
  const apps = ids.concat(utility).map((id) => ({ id, title: id }));
  const home = create(storage, apps, { hiddenApps: ids.concat(utility) });
  assert.throws(() => home.addMany([ids[0], utility]), /app-unavailable/);
  home.addMany(ids);
  assert.deepEqual(
    home.visible().map((a) => a.id),
    ids
  );
  assert.deepEqual(home.available(), []);
});
