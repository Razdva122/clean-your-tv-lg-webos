const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const { webcrypto } = require('node:crypto');
const home = 'com.gathin.tvhome',
  popup = home + '.ribbon';
const lease = 'a'.repeat(32);

function scenario({ samePackageOnly = false } = {}) {
  const methods = {},
    events = [],
    timers = new Map();
  let now = 1000,
    seq = 0,
    live = true,
    source = 1,
    pendingSession,
    detail,
    busyUntil = 0;
  const clock = {
    Date: { now: () => now },
    setTimeout(fn, ms) {
      timers.set(++seq, { fn, at: now + ms });
      return seq;
    },
    clearTimeout(id) {
      timers.delete(id);
    }
  };
  function advance(ms) {
    const end = now + ms;
    for (;;) {
      const next = [...timers.entries()].sort((a, b) => a[1].at - b[1].at)[0];
      if (!next || next[1].at > end) break;
      timers.delete(next[0]);
      now = next[1].at;
      next[1].fn();
    }
    now = end;
  }
  function fact() {
    return {
      returnValue: live,
      session: live ? lease : null,
      generation: 7,
      sourceRevision: source,
      ribbonForeground: live,
      eligible: true,
      content: true,
      observedAgeMs: 0
    };
  }
  function run(name, ctx) {
    vm.runInNewContext(fs.readFileSync(require.resolve(name), 'utf8'), {
      ...clock,
      ...ctx
    });
  }
  function Service() {
    this.register = (name, fn) => {
      methods[name] = fn;
    };
  }
  const receiver = () => {};
  receiver.activityHold = () => {};
  run('../../renewal-service/service.js', {
    __dirname: '/service',
    require(name) {
      if (name === 'webos-service') return Service;
      if (name === './local-io') return { createLocalIO: () => ({}) };
      if (name === './transport') return { createRequest: () => () => {} };
      if (name === './renewal') return { createRenewal: () => ({}) };
      if (name === './manager' || name === './weather') return () => ({});
      if (name === './theme-receiver') return receiver;
      if (name === './diagnostics') return { describe: () => ({}) };
      if (name === 'fs') return {};
      if (name === './home-control')
        return () => (method) => ({
          then(done) {
            const response = fact();
            if (method === 'ribbonSession') pendingSession = done;
            else
              done(
                now < busyUntil
                  ? { returnValue: false, errorText: 'Home control busy' }
                  : response
              );
          }
        });
      throw Error(name);
    }
  });
  function call(caller) {
    return (uri, payload, respond) => {
      const name = uri.split('/').pop();
      if (name === 'launch') {
        assert.equal(payload.id, popup);
        events.push('SAM accepted');
        detail = payload.params;
        respond({ returnValue: true });
      } else if (samePackageOnly && caller !== home) {
        events.push('LS2 denied ' + name);
        respond({
          returnValue: false,
          errorCode: -1,
          errorText: 'Denied method call "' + name + '" for category "/"'
        });
      } else
        methods[name]({
          payload,
          respond,
          ls2Message: { applicationID: () => caller }
        });
    };
  }
  const cardDoc = new EventTarget(),
    popupDoc = new EventTarget();
  cardDoc.hidden = false;
  popupDoc.hidden = false;
  const theme = { current: () => ({ id: 'builtin:ribbon' }) };
  const cardWindow = {
    RootLauncherRendered: true,
    crypto: webcrypto,
    ThemeManager: theme,
    createRibbonHomeEntry: require('./home-entry'),
    HomePresentation: require('../../launcher/home-presentation'),
    webOSSystem: {
      activate() {
        events.push('CARD');
      }
    }
  };
  run('./no-root-entry', { window: cardWindow });
  run('./card', { window: cardWindow, document: cardDoc, ThemeManager: theme });
  cardWindow.installRibbonHomeEntry(
    call(home),
    null,
    () => ({ cards: [], showAddApp: false }),
    () => {},
    () => {}
  );
  function requestHome() {
    cardDoc.dispatchEvent(
      Object.assign(new Event('webOSRelaunch'), {
        detail: { cytvHome: { reason: 'home', generation: 7 } }
      })
    );
  }
  function startPopup(launchEvent) {
    assert.ok(detail);
    popupDoc.documentElement = { setAttribute() {}, removeAttribute() {} };
    const win = {
      NoRootRibbon: {},
      close() {
        events.push('close');
      },
      webOSSystem: {
        launchParams: JSON.stringify(launchEvent ? {} : detail),
        hide() {},
        activate() {
          events.push('POPUP');
        }
      }
    };
    run('./popup', {
      window: win,
      document: popupDoc,
      localStorage: { setItem() {} }
    });
    const deliver = (type = 'webOSLaunch', params = detail) =>
      popupDoc.dispatchEvent(
        Object.assign(new Event(type), { detail: params })
      );
    if (launchEvent === 'before renderer') deliver();
    win.RibbonPopup.bindSession(call(popup));
    win.RibbonPopup.refresh = () => {};
    popupDoc.dispatchEvent(new Event('ribbon-rendered'));
    if (launchEvent === 'after renderer') deliver();
    return deliver;
  }
  return {
    events,
    advance,
    requestHome,
    startPopup,
    call,
    detail: () => detail,
    focus(value) {
      popupDoc.hasFocus = () => value;
      popupDoc.dispatchEvent(new Event('visibilitychange'));
    },
    reply(value) {
      assert.ok(pendingSession);
      const done = pendingSession;
      pendingSession = null;
      done(value);
    },
    stop() {
      live = false;
    },
    move() {
      source++;
    },
    busy(ms) {
      busyUntil = now + ms;
    }
  };
}
test('C3 same-package service boundary reproduces the full Home fallback', () => {
  const s = scenario({ samePackageOnly: true });
  s.requestHome();
  s.startPopup();
  s.advance(6000);
  assert.ok(s.events.includes('LS2 denied ribbonSession'));
  assert.ok(!s.events.includes('POPUP'));
  assert.equal(s.events.filter((event) => event === 'CARD').length, 1);
});

for (const timing of ['before renderer', 'after renderer']) {
  test('cold popup accepts its request in webOSLaunch ' + timing, () => {
    const s = scenario();
    s.requestHome();
    s.startPopup(timing);
    assert.deepEqual(s.events, ['SAM accepted']);
    s.reply({ returnValue: true, session: lease });
    s.advance(4700);
    assert.deepEqual(s.events, ['SAM accepted', 'POPUP']);
  });
}
test('cold preload stays hidden and its later Home request activates once', () => {
  const s = scenario();
  s.requestHome();
  const deliver = s.startPopup('deferred');
  deliver('webOSLaunch', { ribbonPreload: true, ribbonSession: lease });
  s.reply({ returnValue: true, session: lease });
  assert.deepEqual(s.events, ['SAM accepted']);
  deliver('webOSRelaunch');
  s.reply({ returnValue: true, session: lease });
  deliver('webOSLaunch');
  s.advance(4700);
  assert.deepEqual(s.events, ['SAM accepted', 'POPUP']);
});
test('a missing initial event times out hidden and a late launch cannot reopen it', () => {
  const s = scenario();
  s.requestHome();
  const deliver = s.startPopup('deferred');
  s.advance(4700);
  deliver();
  assert.deepEqual(s.events, ['SAM accepted', 'CARD', 'close']);
});
test('SAM accepted but the popup session lookup failed: fresh Helper evidence returns to full Home', () => {
  const s = scenario();
  s.requestHome();
  s.startPopup();
  assert.deepEqual(s.events, ['SAM accepted']);
  s.reply({ returnValue: false });
  assert.equal(s.events.filter((x) => x === 'CARD').length, 1);
  assert.ok(!s.events.includes('POPUP'));
  s.advance(6000);
  assert.equal(s.events.filter((x) => x === 'CARD').length, 1);
});
test('a timed-out popup lookup releases a busy bridge before full Home rechecks its underlay', () => {
  const s = scenario();
  s.requestHome();
  s.startPopup();
  s.busy(3200);
  s.reply({ returnValue: false });
  s.advance(2000);
  assert.ok(!s.events.includes('CARD'));
  s.advance(1500);
  assert.equal(s.events.filter((x) => x === 'CARD').length, 1);
});
for (const change of ['stop', 'move']) {
  test(
    'a session reply formed before ' + change + ' cannot display either window',
    () => {
      const s = scenario();
      s.requestHome();
      s.startPopup();
      s[change]();
      s.reply({ returnValue: true, session: lease });
      s.advance(6000);
      assert.ok(!s.events.includes('CARD'));
      assert.ok(!s.events.includes('POPUP'));
    }
  );
}
test('the visible popup acknowledges its matching launch; fallback never steals its focus', () => {
  const s = scenario();
  s.requestHome();
  s.startPopup();
  s.reply({ returnValue: true, session: lease });
  s.advance(4700);
  assert.deepEqual(s.events, ['SAM accepted', 'POPUP']);
});
test('a popup that SAM accepts but never gives focus cannot claim it was displayed', () => {
  const s = scenario();
  s.requestHome();
  s.startPopup();
  s.focus(false);
  s.reply({ returnValue: true, session: lease });
  s.advance(4700);
  assert.equal(s.events.filter((x) => x === 'CARD').length, 1);
});
test('only the exact popup may acknowledge or request the pending display', () => {
  const s = scenario();
  s.requestHome();
  s.startPopup();
  const token = s.detail().ribbonDisplay.token;
  for (const caller of [home, 'foreign', 'com.gathin.tvhome.ribbon.other']) {
    for (const [method, payload] of [
      ['ribbonDisplayResult', { token, shown: true }],
      ['ribbonDisplayPermit', { token }]
    ])
      s.call(caller)(method, payload, (r) =>
        assert.equal(r.returnValue, false)
      );
  }
  for (const payload of [
    { token: 'b'.repeat(32), shown: false },
    { token, shown: true }
  ])
    s.call(popup)('ribbonDisplayResult', payload, (r) =>
      assert.equal(r.returnValue, false)
    );
  s.advance(4700);
  assert.deepEqual(s.events, ['SAM accepted', 'CARD']);
  s.reply({ returnValue: true, session: lease });
  assert.ok(!s.events.includes('POPUP'));
});
