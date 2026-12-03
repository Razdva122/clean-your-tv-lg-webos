const assert = require('node:assert/strict');
const { destination, home, popup } = require('./route.cjs');
const screen = (appId, windowType = '_WEBOS_WINDOW_TYPE_CARD') => ({
  returnValue: true, foregroundAppInfo: [{appId, windowType, displayId: 0}]
});
assert.equal(destination('startup', screen('youtube.leanback.v4')), home);
assert.equal(destination('home', screen('youtube.leanback.v4')), popup);
assert.equal(destination('home', screen('some.other.application')), popup);
assert.equal(destination('home', screen('com.webos.app.home')), home);
assert.equal(destination('home', screen(home)), home);
assert.equal(destination('home', {}), home);
assert.equal(destination('home', screen('com.webos.app.settings', 'popup')), home);
