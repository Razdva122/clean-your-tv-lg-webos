'use strict';
var assert = require('assert'),
  fs = require('fs'),
  vm = require('vm');
var source = fs.existsSync(__dirname + '/../runtime/compositor-home-filter.js')
  ? fs.readFileSync(__dirname + '/../runtime/compositor-home-filter.js', 'utf8')
  : '';
function setup(change, ribbon) {
  var callbacks = [],
    timers = [],
    launches = [],
    sends = [],
    homeCallbacks = [],
    subscriptions = [],
    cancellations = [];
  var ctx = {
    Qt: { Key_Super_L: 42 },
    KeyPolicy: { NextPolicy: 0, Accepted: 1 },
    genericTimer: {
      set: function (ms, fn) {
        assert(ms <= 3000);
        timers.push(fn);
        return timers.length;
      }
    },
    applicationManager: {
      launch: function (id, params) {
        launches.push([id, params]);
      }
    },
    lunaCall: {
      send: function (service, method, payload, cb) {
        assert.strictEqual(service, 'com.webos.cleanyourtv.root.lease');
        assert.strictEqual(method, '/c1Home');
        sends.push(JSON.parse(payload));
        homeCallbacks.push(cb);
      },
      subscribe: function (service, method, payload, cb) {
        assert.strictEqual(service, 'com.webos.cleanyourtv.root.lease');
        assert.strictEqual(method, '/c1Lease');
        assert.strictEqual(JSON.parse(payload).subscribe, true);
        subscriptions.push(JSON.parse(payload));
        callbacks.push(cb);
        return callbacks.length;
      },
      unsubscribe: function (token) {
        cancellations.push(token);
      }
    }
  };
  if (change) change(ctx);
  if (ribbon) {
    ctx.allowRibbon = true;
    ctx.global = {
      prepareToGoHome: function () {},
      goHome: function (callback) {
        if (ctx.allowRibbon) {
          launches.push(['LG ribbon']);
          callback();
        }
      }
    };
    ctx.access = { keyFilter: { home: true }, keyAction: { launchApp: true } };
    ctx.modalAlert = { visible: false };
    ctx.bootManager = { bootFirstUse: false };
    ctx.systemPropertyService = { powerOnlyMode: false };
  }
  vm.createContext(ctx);
  vm.runInContext((ribbon ? 'var cytvC1Ribbon = true;\n' : '') + source, ctx);
  assert.strictEqual(typeof ctx.init, 'function', 'filter must export init');
  ctx.init();
  assert.strictEqual(
    callbacks.length,
    change ? 0 : 1,
    'filter must subscribe to private alias'
  );
  return {
    ctx: ctx,
    callbacks: callbacks,
    subscriptions: subscriptions,
    cancellations: cancellations,
    timers: timers,
    launches: launches,
    sends: sends,
    homeCallbacks: homeCallbacks,
    key: function (d, r, k) {
      return ctx.cytvC1HomeKey(k === undefined ? 42 : k, d, !!r);
    },
    reply: function (v) {
      callbacks[callbacks.length - 1](JSON.stringify(v));
    }
  };
}
function lease(sequence, token) {
  return {
    returnValue: true,
    subscribed: true,
    backend: 'c1-native-gate',
    routing: 'compositor-keyfilter-v1',
    healthy: true,
    token: token || 'a'.repeat(32),
    sequence: sequence
  };
}
var ribbon = setup(null, true);
ribbon.reply(lease(1));
assert.deepStrictEqual(ribbon.subscriptions[0], {
  subscribe: true,
  adapter: 'embedded-keyfilter-v1'
});
assert.strictEqual(ribbon.key(true, false, 99), 0);
ribbon.ctx.modalAlert.visible = true;
assert.strictEqual(ribbon.key(true), 0);
assert.strictEqual(ribbon.key(false), 0);
ribbon.ctx.modalAlert.visible = false;
ribbon.ctx.bootManager.bootFirstUse = true;
assert.strictEqual(ribbon.key(true), 0);
assert.strictEqual(ribbon.key(false), 0);
ribbon.ctx.bootManager.bootFirstUse = false;
ribbon.ctx.allowRibbon = false;
assert.strictEqual(ribbon.key(true), 1);
assert.strictEqual(ribbon.key(false), 1);
assert.strictEqual(ribbon.sends.length, 0, 'LG policy denied the transition');
ribbon.ctx.allowRibbon = true;
assert.strictEqual(ribbon.key(true), 1);
assert.strictEqual(ribbon.key(true, true), 1);
assert.strictEqual(ribbon.sends.length, 0);
assert.strictEqual(ribbon.key(false, true), 1);
assert.strictEqual(ribbon.key(false), 1);
assert.strictEqual(ribbon.sends.length, 1);
ribbon.homeCallbacks[0](JSON.stringify({ returnValue: false }));
assert.deepStrictEqual(ribbon.launches, [['LG ribbon']]);
assert.deepStrictEqual(ribbon.cancellations, [1]);
assert.strictEqual(ribbon.key(true), 0);
assert.strictEqual(ribbon.key(false), 0);
var brokerRetry = setup();
brokerRetry.reply(lease(10));
brokerRetry.timers[0]();
assert.deepStrictEqual(brokerRetry.subscriptions[1], {
  subscribe: true,
  reconnect: 'a'.repeat(32)
});
assert.strictEqual(brokerRetry.key(true), 0);
assert.strictEqual(brokerRetry.key(false), 0);
brokerRetry.callbacks[0](JSON.stringify(lease(11)));
assert.strictEqual(brokerRetry.key(true), 0, 'old callback cannot rearm');
assert.strictEqual(brokerRetry.key(false), 0);
brokerRetry.reply(
  Object.assign(lease(1), { healthy: false, reconnecting: true })
);
brokerRetry.reply(lease(2));
assert.strictEqual(brokerRetry.key(true), 1, 'fresh stream restores Home');

var disconnected = setup();
disconnected.reply(lease(1));
assert.strictEqual(disconnected.key(true), 1);
disconnected.reply({ returnValue: false, errorCode: -1 });
disconnected.reply(lease(2));
disconnected.timers[0]();
assert.deepStrictEqual(disconnected.launches, [['com.webos.app.home', '{}']]);
assert.strictEqual(disconnected.key(false), 1, 'captured release stays paired');
disconnected.homeCallbacks[0]('{}');
assert.strictEqual(
  disconnected.launches.length,
  1,
  'old dispatch cannot fall back twice'
);
assert.strictEqual(disconnected.subscriptions.length, 2);
disconnected.reply(lease(1));
assert.strictEqual(disconnected.key(true), 1);

var dispatchLost = setup();
dispatchLost.reply(lease(1));
assert.strictEqual(dispatchLost.key(true), 1);
dispatchLost.homeCallbacks[0](
  JSON.stringify({ returnValue: false, errorCode: -1 })
);
assert.deepStrictEqual(dispatchLost.launches, [['com.webos.app.home', '{}']]);
assert.strictEqual(dispatchLost.key(false), 1, 'captured release stays paired');
assert.strictEqual(
  dispatchLost.key(true),
  0,
  'Home stays with LG while reconnecting'
);
assert.strictEqual(dispatchLost.key(false), 0);
assert.deepStrictEqual(dispatchLost.subscriptions[1], {
  subscribe: true,
  reconnect: 'a'.repeat(32)
});
dispatchLost.callbacks[0](JSON.stringify(lease(2)));
assert.strictEqual(dispatchLost.key(true), 0, 'old stream cannot rearm Home');
assert.strictEqual(dispatchLost.key(false), 0);
dispatchLost.reply(lease(1));
assert.strictEqual(dispatchLost.key(true), 1, 'a fresh stream restores Home');

var recovery = setup();
recovery.reply(lease(1));
recovery.reply(Object.assign(lease(2), { healthy: false, reconnecting: true }));
assert.strictEqual(
  recovery.key(true),
  0,
  'input reconnect leaves Home with LG'
);
assert.strictEqual(recovery.key(false), 0);
recovery.reply(lease(3));
assert.strictEqual(recovery.key(true), 1, 'verified input reopens the route');
assert.strictEqual(recovery.key(false), 1);
recovery.reply(Object.assign(lease(4), { healthy: false, reconnecting: true }));
recovery.reply({ returnValue: false });
recovery.reply(lease(5));
assert.strictEqual(
  recovery.key(true),
  0,
  'revocation cannot be undone by recheck'
);

var fallback = setup();
fallback.reply(lease(1));
assert.strictEqual(fallback.key(true), 1);
fallback.homeCallbacks[0](
  JSON.stringify({
    returnValue: false,
    reconnecting: true,
    backend: 'c1-native-gate',
    routing: 'compositor-keyfilter-v1',
    token: 'a'.repeat(32)
  })
);
assert.deepStrictEqual(fallback.launches, [['com.webos.app.home', '{}']]);
assert.strictEqual(fallback.key(false), 1);
assert.strictEqual(fallback.key(true), 0);
assert.strictEqual(fallback.key(false), 0);
fallback.reply(lease(2));
assert.strictEqual(
  fallback.key(true),
  1,
  'input-only refusal keeps verified subscription'
);

var s = setup();
assert.strictEqual(s.key(true), 0);
s.reply(lease(1));
assert.strictEqual(s.key(false), 0, 'unmatched LG release stays LG');
assert.strictEqual(s.key(true), 1);
assert.strictEqual(
  s.launches.length,
  0,
  'compositor never directly launches Root'
);
assert.strictEqual(s.sends.length, 1);
assert.strictEqual(s.sends[0].token, 'a'.repeat(32));
assert.strictEqual(s.key(true, true), 1);
assert.strictEqual(s.sends.length, 1);
s.timers[0]();
assert.strictEqual(s.key(false), 1, 'consume own release after expiry');
assert.strictEqual(s.key(true), 0);
s = setup();
s.key(true);
s.reply(lease(1));
assert.strictEqual(
  s.key(true, true),
  0,
  'LG press cannot be stolen by renewal'
);
assert.strictEqual(s.key(false), 0);
assert.strictEqual(s.key(true), 1);
assert.strictEqual(s.key(true, false, 99), 0);
assert.strictEqual(s.key(false, false, 99), 0);
s.key(false);
s = setup();
s.reply(lease(1));
s.reply(lease(2));
s.timers[0]();
assert.strictEqual(
  s.key(true),
  1,
  'cancelled older timer cannot expire fresh lease'
);
s.key(false);
s.reply(lease(2));
assert.strictEqual(s.key(true), 0, 'duplicate disarms');
s.key(false);
s.reply(lease(3));
assert.strictEqual(
  s.key(true),
  0,
  'bad stream stays disarmed until new subscription'
);
s = setup();
s.reply(lease(1));
s.reply(lease(2, 'b'.repeat(32)));
assert.strictEqual(
  s.key(true),
  0,
  'changed attempt cannot rearm existing filter'
);
[
  null,
  {},
  { returnValue: false },
  Object.assign(lease(1), { subscribed: false }),
  Object.assign(lease(1), { sequence: 1.5 }),
  Object.assign(lease(1), { healthy: 'true' })
].forEach(function (bad) {
  var a = setup();
  a.reply(bad);
  a.reply(lease(2));
  assert.strictEqual(a.key(true), 0);
});
s = setup();
var old = s.callbacks[0];
s.ctx.init();
old(JSON.stringify(lease(9)));
assert.strictEqual(s.key(true), 0, 'retired subscription callback cannot arm');
s.key(false);
s.reply(lease(1));
assert.strictEqual(s.key(true), 1);
s.key(false);
s.callbacks[1]('bad JSON');
assert.strictEqual(s.key(true), 0);
s = setup();
s.reply(Object.assign(lease(1), { healthy: false }));
assert.strictEqual(s.key(true), 0);
s.key(false);
s.reply(lease(2));
assert.strictEqual(
  s.key(true),
  1,
  'initial pending lease permits later readiness'
);
s.key(false);
s.reply(Object.assign(lease(3), { healthy: false }));
s.reply(lease(4));
assert.strictEqual(s.key(true), 0, 'readiness loss cannot automatically rearm');
s = setup();
s.reply(Object.assign(lease(1), { unexpected: true }));
assert.strictEqual(
  s.key(true),
  0,
  'unexpected healthy reply fields fail closed'
);
s = setup();
s.callbacks[0](lease(1));
assert.strictEqual(s.key(true), 1, 'Qt may deliver an already parsed reply');
s = setup();
s.reply(lease(1));
s.key(true);
s.homeCallbacks[0](JSON.stringify({ returnValue: false }));
assert.strictEqual(s.launches.length, 1);
assert.strictEqual(
  s.launches[0][0],
  'com.webos.app.home',
  'stopped native dispatch falls back to LG'
);
assert.strictEqual(s.key(false), 1);
assert.strictEqual(s.key(true), 0);
s = setup();
s.reply(lease(1));
s.key(true);
s.timers[1]();
assert.strictEqual(
  s.launches[0][0],
  'com.webos.app.home',
  'dispatch timeout falls back LG'
);
s.homeCallbacks[0](
  JSON.stringify({
    returnValue: true,
    backend: 'c1-native-gate',
    routing: 'compositor-keyfilter-v1',
    token: 'a'.repeat(32)
  })
);
assert.strictEqual(s.launches.length, 1, 'late callback has no second effect');
s.reply(lease(2));
assert.strictEqual(s.key(false), 1, 'finish the captured press after timeout');
assert.strictEqual(s.key(true), 0, 'late renewal cannot steal the next press');
assert.strictEqual(s.key(false), 0, 'LG receives the next release as well');
assert.strictEqual(s.sends.length, 1, 'no second native launch was submitted');
s = setup();
s.reply(lease(1));
s.key(true);
var pendingHome = s.homeCallbacks[0];
var pendingTimeout = s.timers[1];
s.ctx.init();
pendingHome(JSON.stringify({ returnValue: false }));
pendingTimeout();
assert.strictEqual(
  s.launches.length,
  0,
  'retired generation callbacks cannot launch LG'
);
s = setup();
s.reply(lease(1));
delete s.ctx.lunaCall.send;
assert.strictEqual(
  s.key(true),
  0,
  'missing send fails open before key capture'
);
s = setup();
s.reply(lease(1));
s.key(true);
s.homeCallbacks[0]({
  returnValue: true,
  backend: 'c1-native-gate',
  routing: 'compositor-keyfilter-v1',
  token: 'a'.repeat(32)
});
assert.strictEqual(s.launches.length, 0, 'native owns successful Root effect');
s.key(false);
s.key(true);
assert.strictEqual(
  s.sends.length,
  2,
  'next physical press dispatches once after completion'
);
[
  function (ctx) {
    delete ctx.genericTimer;
  },
  function (ctx) {
    delete ctx.genericTimer.set;
  },
  function (ctx) {
    delete ctx.lunaCall.subscribe;
  },
  function (ctx) {
    delete ctx.lunaCall.send;
  },
  function (ctx) {
    delete ctx.applicationManager.launch;
  },
  function (ctx) {
    ctx.Qt.Key_Super_L = NaN;
  },
  function (ctx) {
    delete ctx.KeyPolicy.Accepted;
  }
].forEach(function (change) {
  var unavailable = setup(change);
  assert.strictEqual(
    unavailable.callbacks.length,
    0,
    'missing Qt capability must not establish a broker lease'
  );
  assert.strictEqual(
    unavailable.key(true),
    0,
    'unverified Qt contract must leave Home with LG'
  );
  assert.strictEqual(unavailable.sends.length, 0);
});
console.log('C1 compositor filter tests passed');
