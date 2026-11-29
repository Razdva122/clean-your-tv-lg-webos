const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const document = new EventTarget();
const window = new EventTarget();
document.documentElement = { setAttribute() {} };
window.webOSSystem = { hide() {} };
const timers = [];
vm.runInNewContext(fs.readFileSync(require.resolve('./popup'), 'utf8'), {
  document,
  window,
  localStorage: { setItem() {} },
  setTimeout: (callback) => timers.push(callback)
});
const popup = window.RibbonPopup;
const launches = [];
const slots = [];
function call(uri, payload) {
  assert.equal(uri, 'luna://com.webos.applicationManager/launch');
  assert.equal(payload.id, 'com.cleanyourtv.root.preview');
  launches.push(payload.params.ribbonEdit);
  slots.push(payload.params.ribbonSlot);
}
function input(type, fields) {
  document.dispatchEvent(Object.assign(new Event(type), fields));
  timers.splice(0).forEach((callback) => callback());
}

popup.editOnRelease(call, 'selected', 'keyup', 3);
input('keydown', { keyCode: 13, repeat: true });
input('mouseup', { button: 0 });
input('keyup', { keyCode: 39 });
assert.deepEqual(launches, []);
input('keyup', { keyCode: 13 });
input('keyup', { keyCode: 13 });
assert.deepEqual(launches, ['selected']);
assert.deepEqual(slots, [3]);

popup.editOnRelease(call, 'cancelled', 'mouseup');
input('keydown', { keyCode: 461 });
input('mouseup', { button: 0 });
assert.deepEqual(launches, ['selected']);

input('webOSRelaunch', { detail: {} });
popup.editOnRelease(call, 'pointer', 'mouseup');
input('mouseup', { button: 1 });
assert.deepEqual(launches, ['selected']);
input('mouseup', { button: 0 });
assert.deepEqual(launches, ['selected', 'pointer']);
