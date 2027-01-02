const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require.resolve('./split-routing.js'), 'utf8');
const card = 'click.cytv.root.home';
const overlay = 'click.cytv.root.overlay';
const classic = 'builtin:classic';
const ribbon = 'builtin:ribbon';
const events = {};
const calls = [];
let current,
  saved,
  marker = null;
const document = {
  addEventListener(key, fn) {
    events[key] = fn;
  }
};
const window = {
  ThemeManager: { current: () => current },
  localStorage: {
    getItem: (key) => (key === 'tvhome.theme.choice.v1' ? saved : marker)
  }
};
vm.runInNewContext(source, { window, document });
window.installSplitRouting((uri, payload, callback) => {
  assert.equal(uri, 'luna://com.webos.applicationManager/launch');
  assert.equal(payload.id, 'org.webosbrew.homechooser');
  calls.push(payload.params.request);
  callback({ returnValue: false });
});
function change(id, trial, stored = id) {
  current = { id, trial };
  saved = JSON.stringify({ id: stored });
  events['home-theme-change']();
  const targets = window.SplitRouting.targets();
  assert.equal(targets.eim, card);
  assert.equal(targets.home, !trial && id === ribbon ? overlay : card);
}
change(classic, false);
assert.equal(window.SplitRouting.request(), false);
events['ribbon-rendered']();
change(ribbon, true);
assert.equal(window.SplitRouting.request(), false);
change(classic, false); // Cancel
assert.deepEqual(calls, []);
change(ribbon, true);
change(ribbon, false);
change(ribbon, false); // Redraw
change(classic, true);
change(ribbon, false); // Cancel
assert.deepEqual(calls, [overlay]);
change(classic, true);
change(classic, false);
change('builtin:glass', true);
change('builtin:glass', false);
assert.deepEqual(calls, [overlay, card]);
change(ribbon, true);
change(ribbon, false, classic);
change(classic, false);
marker = 'pending';
change(ribbon, true);
change(ribbon, false);
marker = null;
document.hidden = true;
change(classic, true);
change(classic, false);
assert.deepEqual(calls, [overlay, card]);
document.hidden = false;
let opened;
assert.equal(
  window.SplitRouting.request((result) => (opened = result)),
  true
);
assert.equal(opened, false);
assert.equal(window.SplitRouting.choosing(), false);
assert.deepEqual(calls, [overlay, card, card]);

// Exercise the actual installed-theme path, including transient apply events
// and the order in which the choice and trial markers are committed.
async function installedTheme() {
  const values = new Map();
  const entry = {
    id: ribbon,
    title: 'Ribbon',
    version: '1.0.0',
    digest: 'a'.repeat(64),
    url: 'themes/ribbon/cytv-theme.json'
  };
  const ctx = {
    setTimeout,
    clearTimeout,
    requestAnimationFrame: (fn) => fn(),
    CustomEvent: class {
      constructor(type) {
        this.type = type;
      }
    },
    document: { ...document, dispatchEvent: (event) => events[event.type]() },
    localStorage: {
      getItem: (key) => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, value),
      removeItem: (key) => values.delete(key)
    },
    ThemeStore: { list: async () => [] },
    ThemeRuntime: { apply() {}, reset() {} },
    ThemeData: {
      request: async (path) =>
        JSON.stringify(
          path === 'appinfo.json'
            ? { version: '1.0.0' }
            : { schemaVersion: 1, themes: [entry] }
        ),
      decode: (value) => value,
      load: async () => entry,
      prepare: async () => ({ manifest: entry })
    }
  };
  ctx.window = ctx;
  vm.runInNewContext(fs.readFileSync('launcher/theme-manager.js', 'utf8'), ctx);
  vm.runInNewContext(source, ctx);
  const prompts = [];
  let primes = 0;
  ctx.SplitCard = {
    prime() {
      primes++;
    }
  };
  let reply;
  ctx.installSplitRouting((uri, payload, callback) => {
    assert.equal(ctx.SplitRouting.choosing(), true);
    prompts.push(payload.params.request);
    reply = callback;
  });
  const manager = ctx.ThemeManager;
  await manager.start(() => events['ribbon-rendered']());
  await manager.begin(entry, true);
  await manager.cancel();
  assert.deepEqual(prompts, []);
  await manager.selectInstalled(entry);
  assert.deepEqual(prompts, [overlay]);
  assert.equal(ctx.SplitRouting.choosing(), true);
  reply({ returnValue: true });
  assert.equal(ctx.SplitRouting.choosing(), true);
  ctx.SplitRouting.relaunch();
  assert.equal(ctx.SplitRouting.choosing(), false);
  await manager.selectInstalled({ id: classic });
  assert.deepEqual(prompts, [overlay, card]);
  assert.equal(primes, 1);
}
installedTheme().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
