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
