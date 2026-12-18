const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const document = new EventTarget();
const window = new EventTarget();
const token = 'a'.repeat(32);
const layout = {
  token,
  cards: [
    ['a', 'A'],
    ['b', 'B']
  ],
  showAddApp: false
};
document.documentElement = { setAttribute() {} };
window.webOSSystem = { launchParams: JSON.stringify({ ribbonLayout: layout }) };
vm.runInNewContext(fs.readFileSync(require.resolve('./popup'), 'utf8'), {
  document,
  window,
  localStorage: { setItem() {} },
  setTimeout,
  clearTimeout
});
const popup = window.RibbonPopup;
const result = [];
popup.saveLayout(
  (uri, payload, reply) => {
    assert.equal(payload.params.ribbonSave.token, token);
    reply({ returnValue: true });
  },
  { ids: ['b', 'a'] },
  (ok) => result.push(ok)
);
assert.deepEqual(result, []);
function ack(id, next) {
  document.dispatchEvent(
    Object.assign(new Event('webOSRelaunch'), {
      detail: { ribbonSaved: id, accepted: true, ribbonLayout: next }
    })
  );
}
ack('stale', layout);
assert.deepEqual(result, []);
ack(token, {
  ...layout,
  token: 'b'.repeat(32),
  cards: layout.cards.slice().reverse()
});
assert.deepEqual(result, [true]);
assert.equal(popup.layout.cards[0][0], 'b');

require('node:test')(
  'a generic popup launches the HDMI input pinned on Home',
  () => {
    const InputSources = require('../../launcher/input-sources');
    const AppLibrary = require('../../launcher/app-library');
    const app = fs.readFileSync(require.resolve('../../launcher/app'), 'utf8');
    const snapshot = app.match(/  function ribbonSnapshot\([\s\S]*?\n  }/)[0];
    const activate = app.match(/  function activateTile\([\s\S]*?\n  }/)[0];
    const devices = [
      { appId: 'com.webos.app.hdmi1', id: 'HDMI_1', label: 'PS5' },
      { appId: 'vendor.hdmi', id: 'HDMI_2', label: 'Computer' }
    ];
    const inputs = InputSources.create({
      call(uri, args, done) {
        done({ returnValue: true, devices });
      }
    });
    inputs.start();
    // The launcher reads its layout back after each write. The popup has
    // separate storage and must rely on the supplied ribbon snapshot.
    const saved = new Map();
    const canonical = AppLibrary.create(
      {
        getItem: (key) => saved.get(key) ?? null,
        setItem: (key, value) => saved.set(key, value)
      },
      [],
      {},
      inputs.list
    );
    devices.forEach((device) => canonical.add('input:' + device.appId));
    const ribbonLayout = vm.runInNewContext(snapshot + '\nribbonSnapshot()', {
      orderedApps: canonical.visible,
      library: canonical
    });
    const storage = { getItem: () => null, setItem() {} };
    const generic = AppLibrary.create(storage, [], {}, () => []);
    function open(ribbonLayout) {
      const doc = new EventTarget();
      doc.documentElement = { setAttribute() {} };
      const win = {
        InputSources,
        webOSSystem: { launchParams: JSON.stringify({ ribbonLayout }) }
      };
      vm.runInNewContext(fs.readFileSync(require.resolve('./popup'), 'utf8'), {
        window: win,
        document: doc,
        localStorage: storage
      });
      return win;
    }
    const win = open(ribbonLayout);
    const launches = [];
    const select = vm.runInNewContext(activate + '\nactivateTile', {
      library: generic,
      window: win,
      launchApp: (id, label) => launches.push([id, label])
    });
    const cards = win.RibbonPopup.cards(generic);
    cards.forEach((app) => select({ app }));
    assert.deepEqual(
      launches,
      devices.map((device) => [device.appId, device.label])
    );
    assert.deepEqual(
      Array.from(cards, (card) => card.input.source),
      ['ext://hdmi:1', 'ext://hdmi:2']
    );
    const legacy = open({
      ...ribbonLayout,
      cards: [['input:com.webos.app.hdmi1', 'PS5']]
    });
    assert.equal(
      legacy.RibbonPopup.cards(generic)[0].input.source,
      'ext://hdmi:1'
    );
    for (const card of [
      ['ordinary.app', 'App', 'ext://hdmi:1'],
      ['input:vendor.hdmi', 'Computer', 'ext://hdmi:22']
    ]) {
      assert.equal(
        open({ ...ribbonLayout, cards: [card] }).RibbonPopup.layout,
        null
      );
    }
  }
);

// A SAM launch accepted before Stop can start or relaunch the popup afterward.
// Reveal only after a live reply for the same Helper session.
require('node:test')(
  'a late No-root relaunch cannot activate after its Helper session expires',
  () => {
    const doc = new EventTarget(),
      win = new EventTarget(),
      queries = [],
      timers = new Map();
    let timer = 0,
      closed = 0,
      activations = 0;
    doc.documentElement = { setAttribute() {}, removeAttribute() {} };
    doc.hidden = false;
    win.NoRootRibbon = {};
    const detail = {
      ribbonSession: token,
      ribbonDisplay: { token: token, expires: Date.now() + 4400 }
    };
    win.close = () => closed++;
    win.webOSSystem = {
      launchParams: JSON.stringify(detail),
      hide() {},
      activate() {
        activations++;
      }
    };
    vm.runInNewContext(fs.readFileSync(require.resolve('./popup'), 'utf8'), {
      document: doc,
      window: win,
      localStorage: { setItem() {} },
      setTimeout(fn) {
        timers.set(++timer, fn);
        return timer;
      },
      clearTimeout(id) {
        timers.delete(id);
      }
    });
    win.RibbonPopup.bindSession((uri, args, reply) => {
      if (
        uri.endsWith('/ribbonDisplayPermit') ||
        uri.endsWith('/ribbonDisplayResult')
      ) {
        reply({ returnValue: true });
        return;
      }
      assert.equal(uri, 'luna://com.gathin.tvhome.renewal/ribbonSession');
      queries.push(reply);
    });
    doc.dispatchEvent(new Event('ribbon-rendered'));
    assert.equal(activations, 0);
    const stale = queries.shift();
    doc.dispatchEvent(
      Object.assign(new Event('webOSRelaunch'), {
        detail
      })
    );
    stale({ returnValue: true, session: token });
    assert.equal(activations, 0);
    queries.shift()({ returnValue: true, session: token });
    assert.equal(activations, 1);
    [...timers.values()][0]();
    queries.shift()({ returnValue: true, session: token });
    assert.equal(activations, 1, 'a liveness check must never take focus');
    doc.dispatchEvent(
      Object.assign(new Event('webOSRelaunch'), {
        detail
      })
    );
    queries.shift()({ returnValue: true, session: 'b'.repeat(32) });
    assert.equal(closed, 1);
    assert.equal(activations, 1);
  }
);

require('node:test')(
  'Root preload and repeated render events cannot take the foreground',
  () => {
    const doc = new EventTarget(),
      win = new EventTarget();
    let active = false,
      activations = 0;
    doc.documentElement = { setAttribute() {}, removeAttribute() {} };
    win.webOSSystem = {
      launchParams: '{}',
      activate() {
        active = true;
        activations++;
      },
      hide() {
        active = false;
      }
    };
    vm.runInNewContext(fs.readFileSync(require.resolve('./popup'), 'utf8'), {
      window: win,
      document: doc,
      localStorage: { setItem() {} },
      clearTimeout,
      setTimeout
    });
    win.RibbonPopup.refresh = () => {};
    const render = () => doc.dispatchEvent(new Event('ribbon-rendered'));
    const launch = (type, detail) =>
      doc.dispatchEvent(Object.assign(new Event(type), { detail }));
    render();
    assert.equal(
      active,
      false,
      'empty cold params while Home shows its wallpaper'
    );
    launch('webOSLaunch', { ribbonPreload: true, ribbonLayout: layout });
    render();
    assert.equal(active, false);
    let seq = 5;
    win.RibbonPopup.bindSession((uri, payload) =>
      launch('webOSRelaunch', {
        ribbonPresent: payload.params.ribbonReady,
        expires: Date.now() + 1500
      })
    );
    launch('webOSRelaunch', { ribbonLayout: layout, ribbonSequence: seq });
    launch('webOSRelaunch', {
      ribbonPreload: true,
      ribbonLayout: { ...layout, token: undefined }
    });
    assert.equal(win.RibbonPopup.layout.token, token);
    render();
    assert.equal(activations, 1, 'one display request takes focus only once');
    win.dispatchEvent(new Event('blur'));
    assert.equal(active, false, 'a new foreground retires the shown popup');
    render();
    launch('webOSRelaunch', {});
    assert.equal(active, false);
    launch('webOSRelaunch', { ribbonLayout: layout, ribbonSequence: ++seq });
    assert.equal(active, true);
    win.RibbonPopup.hide();
    render();
    assert.equal(active, false);
  }
);
