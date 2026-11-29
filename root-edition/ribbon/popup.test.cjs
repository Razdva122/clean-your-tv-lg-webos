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
    win.NoRootRibbon = {};
    win.close = () => closed++;
    win.webOSSystem = {
      launchParams: JSON.stringify({ ribbonSession: token }),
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
      assert.equal(uri, 'luna://com.gathin.tvhome.renewal/ribbonSession');
      queries.push(reply);
    });
    doc.dispatchEvent(new Event('ribbon-rendered'));
    assert.equal(activations, 0);
    const stale = queries.shift();
    doc.dispatchEvent(
      Object.assign(new Event('webOSRelaunch'), {
        detail: { ribbonSession: token }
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
        detail: { ribbonSession: token }
      })
    );
    queries.shift()({ returnValue: true, session: 'b'.repeat(32) });
    assert.equal(closed, 1);
    assert.equal(activations, 1);
  }
);
