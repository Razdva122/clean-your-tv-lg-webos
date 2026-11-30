const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const HomePresentation = require('../launcher/home-presentation');

function host(initial, theme = 'builtin:ribbon', beforeInstall, clock = {}) {
  const doc = new EventTarget();
  const win = new EventTarget();
  const root = {},
    body = {},
    events = [],
    calls = [];
  doc.documentElement = { setAttribute: (k, v) => (root[k] = v) };
  doc.body = { setAttribute: (k, v) => (body[k] = v) };
  doc.hidden = false;
  win.HomePresentation = HomePresentation;
  win.webOSSystem = {
    launchParams: initial,
    activate: () => events.push('show'),
    hide: () => events.push('hide')
  };
  win.ThemeManager = { current: () => ({ id: theme, trial: false }) };
  win.HomeWallpaper = { suspend() {}, resume() {} };
  vm.runInNewContext(
    fs.readFileSync(require.resolve('../launcher/no-root-window'), 'utf8'),
    { window: win, document: doc, Date, setTimeout, clearTimeout, ...clock }
  );
  const send = (type, detail) =>
    doc.dispatchEvent(Object.assign(new Event(type), { detail }));
  const physical = (n) => ({ cytvHome: { reason: 'home', generation: n } });
  if (beforeInstall) beforeInstall(doc, win, send);
  const controller = win.installNoRootWindow((uri, args, reply) =>
    calls.push({ uri, args, reply })
  );
  function render() {
    win.RootLauncherRendered = true;
    send('ribbon-rendered');
  }
  function context(n) {
    return {
      returnValue: true,
      eligible: true,
      content: true,
      generation: n,
      observedAgeMs: 1,
      session: 'a'.repeat(32),
      sourceRevision: 1
    };
  }
  return {
    win,
    doc,
    send,
    physical,
    controller,
    render,
    context,
    calls,
    events,
    mode: () => body['data-home-presentation']
  };
}
test('ordinary launch renders once after appearance is ready; physical relaunch uses only own context', () => {
  const h = host('{}');
  h.send('webOSLaunch', {});
  h.render();
  assert.equal(h.mode(), 'full');
  h.send('webOSRelaunch', h.physical(4));
  assert.equal(
    h.calls[0].uri,
    'luna://com.gathin.tvhome.renewal/ribbonPresentationContext'
  );
  h.calls[0].reply(h.context(4));
  assert.equal(h.mode(), 'overlay');
  assert.equal(h.controller.dismiss(), true);
  assert.equal(h.mode(), 'closed');
  assert.equal(
    h.calls[1].uri,
    'luna://com.gathin.tvhome.renewal/presentationDismissed'
  );
  assert.equal(h.calls[1].args.generation, 4);
  assert.deepEqual(h.events, ['show', 'show', 'hide']);
});
test('a late cold launch and a superseded reply cannot reopen Home', () => {
  const h = host('{}');
  h.send('webOSRelaunch', h.physical(4));
  h.send('webOSLaunch', {});
  h.render();
  h.send('webOSRelaunch', h.physical(5));
  h.calls[0].reply(h.context(4));
  h.calls[1].reply(h.context(4));
  assert.ok(!h.events.includes('show'));
});
test('Back after switching documents cannot dismiss a newer launch', () => {
  const h = host('{"reason":"startup"}', 'builtin:liquid-glass');
  h.render();
  const first = h.controller.token();
  h.send('webOSRelaunch', h.physical(4));
  h.calls[0].reply(h.context(4));
  assert.equal(h.mode(), 'full');
  assert.equal(h.controller.dismiss(first), false);
  assert.equal(h.mode(), 'full');
});
test('Back cancels an outstanding private lookup without acknowledging an unverified generation', () => {
  const h = host('{}');
  h.send('webOSLaunch', h.physical(4));
  h.render();
  assert.equal(h.controller.dismiss(), true);
  h.calls[0].reply(h.context(4));
  assert.deepEqual(h.events, ['hide']);
  assert.equal(h.calls.length, 1);
});

test('hiding before the renderer loads cancels only the older cold activation', () => {
  const h = host('{}', 'builtin:ribbon', (doc, win, send) => {
    send('webOSLaunch', {});
    doc.hidden = true;
    send('visibilitychange');
  });
  h.render();
  assert.deepEqual(h.events, []);
  h.send('webOSRelaunch', h.physical(11));
  h.calls[0].reply(h.context(11));
  assert.deepEqual(h.events, ['show']);
});
test('blur cancels a stale lookup even if WAM keeps the document visible', () => {
  const h = host('{"reason":"startup"}');
  h.render();
  h.send('webOSRelaunch', h.physical(13));
  h.win.dispatchEvent(new Event('blur'));
  h.calls[0].reply(h.context(13));
  assert.equal(h.mode(), 'closed');
  assert.equal(h.events.filter((x) => x === 'show').length, 1);
});
test('a busy lookup that wakes after its deadline releases the focused window', () => {
  let now = 1000,
    wake;
  const h = host('{"reason":"startup"}', 'builtin:ribbon', undefined, {
    Date: { now: () => now },
    setTimeout: (fn) => {
      wake = fn;
      return 1;
    },
    clearTimeout() {}
  });
  h.render();
  h.send('webOSRelaunch', h.physical(21));
  h.calls[0].reply({ returnValue: false, errorText: 'Home control busy' });
  now += 2001;
  wake();
  assert.deepEqual(h.events, ['show', 'hide']);
  assert.equal(h.controller.dismiss(), false);
});
