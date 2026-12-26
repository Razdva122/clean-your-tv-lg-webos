'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const source = fs.readFileSync(path.join(__dirname, '../app/tile.js'), 'utf8');

function fixture(
  edition,
  saved = {},
  response = { returnValue: true },
  params = {},
  initiallyHidden = false
) {
  const calls = [],
    pages = [],
    events = {},
    timers = new Map();
  let nextTimer = 0,
    closed = 0,
    reply;
  const storage = new Map(Object.entries(saved));
  const window = {
    CYTVTileEdition: edition,
    addEventListener(name, callback) {
      events[name] = callback;
    },
    close() {
      closed++;
    },
    location: { hash: '', replace: (page) => pages.push(page) },
    PalmSystem: { launchParams: JSON.stringify(params) },
    localStorage: {
      getItem: (key) => storage.get(key),
      setItem: (key, value) => storage.set(key, value)
    },
    document: {
      hidden: initiallyHidden,
      addEventListener: (name, callback) => {
        events[name] = callback;
      }
    },
    PalmServiceBridge: function () {
      this.cancel = () => {};
      this.call = (uri, raw) => {
        calls.push({ uri, payload: JSON.parse(raw) });
        reply = (value) => this.onservicecallback(JSON.stringify(value));
        if (response) reply(response);
      };
    }
  };
  const setTimeout = (cb) => {
    timers.set(++nextTimer, cb);
    return nextTimer;
  };
  const clearTimeout = (id) => timers.delete(id);
  const launchFile = path.join(__dirname, '../app/tile-launch.js');
  vm.runInNewContext(fs.readFileSync(launchFile, 'utf8'), { window });
  vm.runInNewContext(source, { window, setTimeout, clearTimeout });
  return {
    calls,
    pages,
    window,
    events,
    get closed() {
      return closed;
    },
    reply(value) {
      reply(value);
    },
    runTimers() {
      for (const [id, cb] of [...timers]) {
        timers.delete(id);
        cb();
      }
    }
  };
}
// On C3 the installer remains the visible CARD under the Root popup.
for (const earlyBlur of [false, true]) {
  const tile = fixture(null, { 'cytv.tile.home': 'root' }, null);
  if (earlyBlur) tile.events.blur();
  tile.reply({ returnValue: true });
  if (!earlyBlur) tile.events.blur();
  tile.runTimers();
  assert.deepEqual(tile.pages, [], 'no failure behind a working popup');
  assert.equal(tile.closed, 0, 'leave the popup alone until Back');
  tile.events.focus();
  tile.runTimers();
  assert.equal(tile.closed, 1, 'Back dismisses the underlying tile');
  assert.equal(tile.calls.length, 1, 'Back does not relaunch Home');
  assert.deepEqual(tile.pages, []);
}
{
  const tile = fixture('root');
  tile.window.document.hidden = true;
  tile.events.visibilitychange();
  tile.window.document.hidden = false;
  tile.events.visibilitychange();
  tile.runTimers();
  assert.equal(tile.closed, 1);
  assert.deepEqual(tile.pages, []);
}
{
  const tile = fixture('root', {}, null);
  tile.events.blur();
  tile.reply({ returnValue: false });
  tile.events.focus();
  tile.runTimers();
  assert.deepEqual(tile.pages, ['recovery.html']);
  assert.equal(tile.closed, 0);
}
{
  const tile = fixture('root');
  tile.events.blur();
  tile.events.focus();
  tile.events.webOSRelaunch({});
  tile.runTimers();
  assert.equal(tile.closed, 0, 'deliberate relaunch cancels Back');
  assert.equal(tile.calls.length, 2);
}
{
  const tile = fixture('no-root');
  tile.events.blur();
  tile.events.focus();
  tile.runTimers();
  assert.deepEqual(tile.pages, ['recovery.html'], 'No-root still needs a CARD');
  assert.equal(tile.closed, 0);
}
{
  const tile = fixture('root', {}, null);
  tile.events.blur();
  tile.events.focus();
  tile.reply({ returnValue: true });
  tile.runTimers();
  assert.equal(tile.closed, 1, 'Back just before the success callback');
  assert.deepEqual(tile.pages, []);
}
{
  const tile = fixture('root', {}, null);
  tile.events.blur();
  tile.runTimers();
  assert.deepEqual(
    tile.pages,
    ['recovery.html'],
    'blur alone cannot confirm launch'
  );
}
{
  const tile = fixture('root');
  tile.window.document.hidden = true;
  tile.events.visibilitychange();
  tile.events.webOSRelaunch({ detail: {} });
  tile.window.document.hidden = false;
  tile.events.visibilitychange();
  tile.runTimers();
  assert.equal(tile.closed, 0, 'a relaunch just before visibility is not Back');
  assert.equal(tile.calls.length, 2);
}
for (const [edition, target] of [
  ['root', 'com.cleanyourtv.root.preview'],
  ['no-root', 'com.gathin.tvhome']
]) {
  const f = fixture(edition, {
    'cytv.tile.home': edition === 'root' ? 'no-root' : 'root'
  });
  assert.deepStrictEqual(f.calls, [
    {
      uri: 'luna://com.webos.applicationManager/launch',
      payload: { id: target }
    }
  ]);
  assert.deepStrictEqual(f.pages, []);
  f.window.document.hidden = true;
  f.events.visibilitychange();
  f.runTimers();
  assert.deepStrictEqual(f.pages, []);
  f.window.document.hidden = false;
  f.events.visibilitychange();
  f.events.webOSRelaunch({});
  assert.strictEqual(
    f.calls.length,
    2,
    'a deliberate relaunch opens Home again'
  );
  f.runTimers();
  assert.deepStrictEqual(
    f.pages,
    [edition === 'root' ? 'recovery.html#controls' : 'recovery.html'],
    'a visible tile retains manual recovery, but Root may be a popup'
  );
}
for (const [edition, target] of [
  [null, null],
  ['root', 'com.cleanyourtv.root.preview']
]) {
  const hiddenLaunch = fixture(edition, {}, { returnValue: true }, {}, true);
  assert.equal(hiddenLaunch.calls.length, 0);
  assert.deepEqual(hiddenLaunch.pages, []);
  hiddenLaunch.window.document.hidden = false;
  hiddenLaunch.events.visibilitychange();
  hiddenLaunch.runTimers();
  if (target) {
    assert.deepEqual(hiddenLaunch.calls[0].payload, { id: target });
    assert.deepEqual(hiddenLaunch.pages, []);
  } else {
    assert.deepEqual(hiddenLaunch.pages, ['setup.html#open']);
    assert.equal(hiddenLaunch.calls.length, 0);
  }
}
{
  const initial = fixture(null, {}, null, { params: { cytvDebloat: true } });
  assert.deepEqual(initial.pages, ['debloat.html']);
  assert.equal(initial.calls.length, 0);
  const returning = fixture(null, { 'cytv.tile.home': 'root' }, null);
  returning.window.document.hidden = true;
  returning.events.visibilitychange();
  returning.events.webOSRelaunch({
    detail: { params: JSON.stringify({ params: { cytvDebloat: true } }) }
  });
  assert.deepEqual(returning.pages, ['debloat.html']);
  assert.equal(
    returning.calls.length,
    1,
    'the root launch made before the handoff'
  );
  for (const params of [
    { cytvDebloat: false },
    { cytvDebloat: 1 },
    { cytvDebloat: 'true' },
    { cytvDebloat: true, path: 'unexpected' },
    { cytvDebloat: { enabled: true } }
  ]) {
    const unsupported = fixture(null, {}, null, params);
    assert.deepEqual(unsupported.pages, ['setup.html#open']);
  }
  for (const edition of ['root', 'no-root']) {
    const thin = fixture(edition, {}, null, { cytvDebloat: true });
    assert.deepEqual(thin.pages, []);
    assert.equal(thin.calls.length, 1);
  }
}
assert.deepStrictEqual(fixture(null).pages, ['setup.html#open']);
assert.deepStrictEqual(
  fixture(null, {
    'cytv.installer.operation': 'a'.repeat(32),
    'cytv.tile.home': 'root'
  }).pages,
  ['setup.html#open']
);
{
  const saved = {
    'cytv.installer.clean-removal': 'b'.repeat(32),
    'cytv.tile.home': 'root'
  };
  const removal = fixture(null, saved);
  assert.deepEqual(removal.pages, ['setup.html#open']);
  assert.equal(removal.calls.length, 0);
  for (const [edition, expected] of [
    [null, 'setup.html#maintenance'],
    ['root', 'recovery.html']
  ]) {
    const maintenance = fixture(edition, saved, null, {
      params: { cytvMaintenance: true }
    });
    assert.deepEqual(maintenance.pages, [expected]);
    assert.equal(maintenance.calls.length, 0);
  }
  assert.equal(fixture('root', saved).calls.length, 1);
}
assert.deepStrictEqual(
  fixture(null, { 'cytv.tile.home': 'no-root' }).calls[0].payload,
  { id: 'com.gathin.tvhome' }
);
assert.deepStrictEqual(fixture('root', {}, { returnValue: false }).pages, [
  'recovery.html'
]);
const explicit = fixture('root', {}, null, { cytvRecovery: true });
assert.deepStrictEqual(explicit.pages, ['recovery.html#status']);
assert.strictEqual(explicit.calls.length, 0);
const nested = fixture('root', {}, null, { params: { cytvRecovery: true } });
assert.deepStrictEqual(nested.pages, ['recovery.html#status']);
assert.strictEqual(nested.calls.length, 0);
const unknown = fixture('neither', { 'cytv.tile.home': 'root' });
assert.deepStrictEqual(unknown.pages, ['recovery.html']);
assert.strictEqual(unknown.calls.length, 0);
const timeout = fixture('root', {}, null);
timeout.runTimers();
assert.deepStrictEqual(timeout.pages, ['recovery.html']);
{
  const events = {},
    pages = [];
  const elements = {};
  function node() {
    return {
      focus() {},
      click() {
        this.onclick();
      },
      scrollIntoView() {},
      appendChild() {}
    };
  }
  const document = {
    getElementById(id) {
      if (!elements[id]) elements[id] = node();
      return elements[id];
    },
    createElement: node,
    addEventListener(name, fn) {
      events[name] = fn;
    }
  };
  let external, saved, shown;
  const window = {
    CYTVTileLaunch: {
      openDebloat() {
        return false;
      }
    },
    InstallerDiagnostics: {
      explain() {},
      load() {
        return saved;
      },
      save(value) {
        saved = value;
        return true;
      },
      render(parent, value, translate, persisted) {
        shown = { value, persisted };
      },
      record(source, detail, code) {
        return { source, code };
      }
    },
    InstallerDiagnosticI18n: (key) => key,
    location: {
      hash: '',
      replace(page) {
        pages.push(page);
      }
    },
    CYTVTileEdition: 'no-root',
    HomeI18n: {
      ready(callback) {
        callback();
      },
      t(key) {
        return key;
      }
    },
    SystemUpdates: {
      open(options) {
        options.fallback();
      },
      openExternal(options) {
        external = options;
      }
    }
  };
  function loadRecovery() {
    vm.runInNewContext(
      fs.readFileSync('homebrew/app/tile-recovery.js', 'utf8'),
      {
        window,
        document
      }
    );
  }
  loadRecovery();
  elements.recover.onclick();
  assert.equal(external.edition, 'no-root');
  assert.equal(elements.tileActions.hidden, true);
  external.onClose();
  assert.equal(elements.tileActions.hidden, false);
  assert.equal(elements['save-report'].hidden, false);
  elements['save-report'].onclick();
  assert.equal(elements['tile-main'].hidden, true);
  assert.equal(elements['tile-report-body'].hidden, false);
  assert.equal(shown.persisted, true);
  assert.equal(shown.value.source, 'recovery');
  assert.equal(shown.value.code, 'update_service_unavailable');

  window.CYTVTileEdition = 'root';
  window.location.hash = '#controls';
  vm.runInNewContext(fs.readFileSync('homebrew/app/tile-launch.js', 'utf8'), {
    window
  });
  elements['tile-report-body'].hidden = true;
  elements.tileActions.hidden = false;
  loadRecovery();
  assert.equal(
    elements['save-report'].hidden,
    true,
    'no fabricated launch error'
  );
  assert.equal(elements.recover.disabled, false);
  events.webOSRelaunch({ detail: { params: { cytvRecovery: true } } });
  assert.equal(
    external.edition,
    'root',
    'recovery opens even on the same document'
  );
  assert.equal(elements.tileActions.hidden, true);
  external.onClose();
  events.webOSRelaunch({ detail: { cytvMaintenance: true } });
  assert.deepEqual(
    pages,
    ['recovery.html'],
    'host tile maintenance stays accessible'
  );
  pages.length = 0;
  elements.tileActions.hidden = true;
  events.webOSRelaunch({ detail: {} });
  assert.deepEqual(pages, [], 'do not leave active recovery');
  elements.tileActions.hidden = false;
  events.webOSRelaunch({ detail: {} });
  assert.deepEqual(
    pages,
    ['index.html#openHome'],
    'relaunch opens Home from the controls'
  );
}
{
  const pages = [],
    events = {};
  const window = {
    CYTVTileEdition: null,
    location: { replace: (page) => pages.push(page) },
    document: {
      addEventListener: (name, fn) => {
        events[name] = fn;
      }
    }
  };
  for (const name of ['tile-launch.js', 'debloat-page.js'])
    vm.runInNewContext(
      fs.readFileSync(path.join(__dirname, '../app', name), 'utf8'),
      { window }
    );
  assert.equal(window.CYTVDebloatPage, true);
  events.webOSRelaunch({ detail: { params: { cytvDebloat: true } } });
  assert.deepEqual(
    pages,
    [],
    'a repeated explicit launch keeps the dedicated screen'
  );
  events.webOSRelaunch({ detail: { params: {} } });
  assert.deepEqual(
    pages,
    ['index.html#openHome'],
    'ordinary device launch opens Home'
  );
}
console.log(
  'PASS edition-bound tile, daily launch, no Home activation, crash/timeout and explicit recovery'
);
