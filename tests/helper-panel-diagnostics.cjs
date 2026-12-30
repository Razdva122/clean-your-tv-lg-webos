// Real panel code with simulated DOM and caller-side LS2 transport; no TV is contacted.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('launcher/helper-control.js', 'utf8');
function panel(transportError = false, twoPackage = false) {
  const elements = [],
    calls = [],
    timers = new Map(),
    listeners = {};
  let timer = 0,
    confirms = 0;
  const document = {
    body: { appendChild() {} },
    createEvent() {
      return { initEvent() {} };
    },
    dispatchEvent() {},
    addEventListener(name, fn) {
      listeners[name] = fn;
    },
    createElement(tag) {
      const element = {
        tag,
        hidden: false,
        disabled: false,
        attrs: {},
        scrollTop: 0,
        appendChild() {},
        setAttribute(key, value) {
          this.attrs[key] = value;
        },
        focus() {
          document.activeElement = this;
          if (this.onfocus) this.onfocus();
        },
        click() {
          if (this.onclick) this.onclick();
        }
      };
      elements.push(element);
      return element;
    }
  };
  const window = {
    CYTVTwoPackage: twoPackage,
    PalmSystem: { launchParams: JSON.stringify({ showHelper: true }) },
    HomeI18n: {
      ready: (callback) => callback(),
      t: (text) => text,
      confirm(options, callback) {
        confirms++;
        window.confirmStart = callback;
      }
    },
    RenewalPanel: {
      open() {
        throw Error('unexpected settings');
      }
    }
  };
  vm.runInNewContext(source, {
    window,
    document,
    setTimeout(fn, delay) {
      const id = ++timer;
      timers.set(id, () => {
        timers.delete(id);
        fn();
      });
      timers.get(id).delay = delay;
      return id;
    },
    clearTimeout(id) {
      timers.delete(id);
    },
    PalmServiceBridge: class {
      constructor() {
        if (transportError) throw Error('SECRET transport');
      }
      cancel() {}
      call(uri, raw) {
        calls.push({
          uri,
          params: JSON.parse(raw),
          reply: (raw) => this.onservicecallback(raw)
        });
      }
    }
  });
  const buttons = elements.filter((e) => e.tag === 'button'),
    details = elements.find((e) => e.tag === 'pre');
  const ui = {
    window,
    document,
    calls,
    timers,
    buttons,
    details,
    status: elements.filter((e) => e.tag === 'p')[1],
    get confirms() {
      return confirms;
    },
    key(keyCode) {
      listeners.keydown({
        keyCode,
        preventDefault() {},
        stopImmediatePropagation() {}
      });
    },
    respond(i, value) {
      calls[i].reply(JSON.stringify(value));
    },
    snapshot() {
      return JSON.parse(details.textContent);
    }
  };
  assert.ok(
    buttons.find((b) => b.textContent === 'Show diagnostics'),
    'visible diagnostics action is available'
  );
  return ui;
}
function view(ui) {
  const before = ui.calls.length;
  ui.buttons[4].click();
  assert.equal(
    ui.calls.length,
    before,
    'viewing diagnostics performs no RPC or launch'
  );
  assert.equal(ui.buttons[4].attrs['aria-expanded'], 'true');
  assert.equal(ui.buttons[4].attrs['aria-controls'], ui.details.id);
  assert.equal(ui.document.activeElement, ui.details);
  assert.equal(ui.details.hidden, false);
  return ui.snapshot();
}
{
  const cold = panel();
  [...cold.timers.values()][0]();
  assert.equal(
    cold.calls[1]?.uri,
    'luna://com.gathin.tvhome.renewal/homeStatus',
    'the first open checks the Home broker even if Helper status times out'
  );
  cold.respond(1, { returnValue: true, enabled: true });
  assert.equal(
    cold.status.textContent,
    'Home and return from apps open Clean Your TV.'
  );
  assert.equal(cold.buttons[1].disabled, false);
  assert.equal(cold.buttons[2].hidden, true);
}
for (const enabled of [true, false]) {
  const ui = panel();
  ui.respond(0, { returnValue: false, errorCode: -1 });
  ui.respond(1, { returnValue: true, enabled });
  assert.equal(
    ui.status.textContent,
    enabled
      ? 'Home and return from apps open Clean Your TV.'
      : 'Home and return from apps open LG Home.'
  );
  const snapshot = view(ui);
  assert.equal(snapshot.helper_status.outcome, 'rejected');
  assert.equal(snapshot.helper_status.errorCode, -1);
  assert.equal(snapshot.home_status.enabled, enabled);
}
for (const action of [
  'reply',
  'unknown',
  'close',
  'refresh',
  'blocked',
  'busy again'
]) {
  const cold = panel();
  cold.respond(0, { returnValue: false, errorCode: -1 });
  const busy = {
    returnValue: false,
    diagnostic: { component: 'home', operation: 'wait', code: 'BUSY' }
  };
  cold.respond(1, action === 'unknown' ? { returnValue: false } : busy);
  assert.equal(cold.status.textContent, 'Checking Home control…');
  assert.equal(cold.buttons[2].hidden, true);
  if (action === 'close') cold.key(461);
  if (action === 'refresh') cold.window.HomeHelper.open();
  [...cold.timers.values()][0]();
  if (action === 'close' || action === 'refresh') {
    assert.equal(cold.calls.length, action === 'close' ? 2 : 3);
    continue;
  }
  assert.equal(cold.calls[2].uri, cold.calls[0].uri);
  if (action === 'blocked') {
    cold.respond(2, { returnValue: true, blocked: true });
    assert.match(cold.status.textContent, /stopped for safety/);
    assert.equal(cold.calls.length, 3, 'a verified safety stop ends checking');
    assert.equal(cold.snapshot().home_status.outcome, null);
    continue;
  }
  cold.respond(2, { returnValue: action === 'unknown' });
  assert.equal(cold.calls[3].uri, cold.calls[1].uri);
  if (action === 'busy again') {
    cold.respond(3, busy);
    assert.equal(cold.timers.size, 0, 'a persistent failure does not loop');
    assert.equal(cold.status.textContent, 'Status is unavailable.');
    assert.equal(cold.buttons[2].hidden, false);
  } else {
    cold.respond(3, { returnValue: true, enabled: false });
    assert.equal(
      cold.status.textContent,
      'Home and return from apps open LG Home.'
    );
    assert.equal(cold.buttons[1].disabled, false);
    assert.equal(cold.buttons[2].hidden, true);
  }
}
{
  const cold = panel();
  const stopped = { returnValue: true, blocked: false, running: false };
  const busy = {
    returnValue: false,
    diagnostic: { component: 'home', operation: 'wait', code: 'BUSY' }
  };
  cold.respond(0, stopped);
  cold.respond(1, busy);
  assert.equal(cold.buttons[2].hidden, true, 'wait for the existing retry');
  [...cold.timers.values()][0]();
  cold.respond(2, stopped);
  cold.respond(3, busy);
  assert.equal(cold.status.textContent, 'Status is unavailable.');
  assert.equal(
    cold.buttons[2].hidden,
    false,
    'offer Start after persistent BUSY'
  );
  assert.equal(cold.buttons[2].disabled, false);
  assert.equal(cold.buttons[1].disabled, true);
  assert.equal(cold.timers.size, 0, 'persistent BUSY does not add retries');
}
let ui = panel();
assert.equal(view(ui).helper_status.outcome, 'pending');
assert.equal(
  ui.snapshot().home_status.outcome,
  null,
  'unrequested Home status stays unknown'
);
ui.key(40);
assert.equal(ui.details.scrollTop, 80, 'remote can scroll diagnostics');
ui.key(461);
assert.equal(ui.details.hidden, true);
assert.equal(
  ui.document.activeElement,
  ui.buttons[4],
  'Back returns focus to disclosure'
);
assert.equal(ui.calls.length, 1);
ui.respond(0, {
  returnValue: false,
  errorCode: -1,
  errorText: 'SECRET SSID key /private/path',
  appId: 'secret'
});
let snapshot = view(ui);
assert.deepEqual(snapshot, {
  schema: 1,
  source: 'home-helper-panel',
  helper_status: {
    outcome: 'rejected',
    errorCode: -1,
    returnValue: false,
    running: null,
    blocked: null
  },
  home_status: {
    outcome: 'pending',
    errorCode: null,
    returnValue: null,
    enabled: null
  }
});
assert.equal(
  ui.calls.length,
  2,
  'refused service status probes only the independent Home broker'
);
ui.respond(1, { returnValue: false });
assert.ok(!ui.details.textContent.includes('SECRET'));
[...ui.timers.values()][0]();
ui.respond(2, { returnValue: false });
ui.respond(3, { returnValue: false });
ui.buttons[2].click();
assert.equal(ui.calls.length, 4);
assert.equal(ui.confirms, 1, 'manual start still requires confirmation');
ui.window.confirmStart();
assert.equal(ui.calls.length, 5);
assert.equal(ui.calls[4].params.params.nativeHomeStart, true);
ui.buttons[4].click();
assert.equal(ui.details.hidden, true);
view(ui);
assert.equal(
  ui.calls.length,
  5,
  'diagnostics stay read-only during manual start'
);
for (const enabled of [false, true]) {
  const unavailable = panel();
  unavailable.respond(0, { returnValue: true, blocked: false, running: null });
  unavailable.respond(1, { returnValue: true, enabled });
  assert.equal(unavailable.snapshot().helper_status.running, null);
  assert.equal(unavailable.snapshot().home_status.enabled, enabled);
  assert.equal(
    unavailable.buttons[2].hidden,
    true,
    'a verified Home broker needs no Start'
  );
}
for (const running of [true, false, null]) {
  const started = panel();
  started.respond(0, { returnValue: true, blocked: true, running: false });
  started.buttons[2].click();
  started.window.confirmStart();
  started.respond(1, { returnValue: true });
  [...started.timers.values()][0]();
  const helperReply =
    running === null ? { returnValue: false } : { returnValue: true, running };
  started.respond(2, helperReply);
  started.respond(3, { returnValue: false });
  [...started.timers.values()][0]();
  started.respond(4, helperReply);
  started.respond(5, { returnValue: false, errorCode: -1 });
  assert.equal(
    started.status.textContent,
    running
      ? 'Helper is running. Home control status is unavailable.'
      : 'Start request accepted. Helper status could not be verified.'
  );
  assert.equal(started.buttons[2].hidden, true);
  assert.equal(started.buttons[1].disabled, true);
  assert.equal(started.snapshot().start_request.outcome, 'success');
}
for (const homeAvailable of [true, false]) {
  const started = panel();
  started.respond(0, { returnValue: true, blocked: true, running: false });
  started.buttons[2].click();
  started.window.confirmStart();
  started.respond(1, { returnValue: false, errorCode: -1 });
  assert.equal(
    started.calls[2]?.uri,
    'luna://com.local.nativehome.service/status',
    'recheck Helper after the launch request is rejected'
  );
  for (const call of homeAvailable ? [2] : [2, 4]) {
    started.respond(call, { returnValue: true, running: true });
    assert.equal(
      started.calls[call + 1]?.uri,
      'luna://com.gathin.tvhome.renewal/homeStatus'
    );
    started.respond(
      call + 1,
      homeAvailable
        ? { returnValue: true, enabled: true }
        : { returnValue: false }
    );
    if (!homeAvailable && call === 2) [...started.timers.values()][0]();
  }
  assert.equal(
    started.status.textContent,
    homeAvailable
      ? 'Home and return from apps open Clean Your TV.'
      : 'Helper is running. Home control status is unavailable.'
  );
  assert.equal(started.buttons[1].disabled, !homeAvailable);
  assert.equal(started.buttons[2].hidden, true);
  assert.equal(started.snapshot().start_request.outcome, 'rejected');
  assert.equal(started.timers.size, 0);
}
for (const [raw, expected] of [
  ['{SECRET', 'invalid-json'],
  ['null', 'invalid-response'],
  ['[]', 'invalid-response'],
  ['"SECRET"', 'invalid-response'],
  ['{}', 'invalid-response'],
  ['{"returnValue":"true"}', 'invalid-response'],
  ['{"returnValue":null}', 'invalid-response']
]) {
  ui = panel();
  ui.calls[0].reply(raw);
  snapshot = view(ui);
  assert.equal(snapshot.helper_status.outcome, expected);
  assert.equal(snapshot.helper_status.running, null);
  assert.equal(ui.calls.length, 2);
}
ui = panel();
[...ui.timers.values()][0]();
assert.equal(view(ui).helper_status.outcome, 'timeout');
assert.equal(ui.calls.length, 2);
for (const code of ['SECRET', 1e50, 1.1, null]) {
  ui = panel();
  ui.respond(0, { returnValue: false, errorCode: code });
  assert.equal(view(ui).helper_status.errorCode, null);
}
ui = panel();
ui.respond(0, { returnValue: false, errorCode: -1 });
ui.respond(1, {
  returnValue: false,
  channelMode: 0o770,
  diagnostic: {
    component: 'home',
    operation: 'write',
    code: 'INVALID_STATE',
    path: 'SECRET'
  }
});
assert.deepEqual(view(ui).home_status.diagnostic, {
  operation: 'write',
  code: 'INVALID_STATE',
  channelMode: '770'
});
assert(!JSON.stringify(ui.snapshot()).includes('SECRET'));
ui = panel();
ui.respond(0, { returnValue: false, errorCode: -1 });
ui.respond(1, {
  returnValue: false,
  channelMode: 'SECRET',
  diagnostic: { component: 'home', operation: 'SECRET', code: 'INVALID_STATE' }
});
assert.equal(view(ui).home_status.diagnostic, undefined);
ui = panel();
ui.respond(0, { returnValue: true, running: 'SECRET', blocked: 'SECRET' });
snapshot = view(ui);
assert.equal(snapshot.helper_status.running, null);
assert.equal(snapshot.helper_status.blocked, null);
ui = panel();
ui.respond(0, { returnValue: true, running: false, blocked: false });
assert.equal(ui.calls.length, 2);
ui.respond(1, { returnValue: false });
assert.equal(view(ui).helper_status.running, false);
assert.equal(ui.status.textContent, 'Status is unavailable.');
assert.equal(ui.buttons[2].hidden, false);
ui = panel();
ui.respond(0, { returnValue: true, blocked: false });
assert.equal(ui.calls.length, 2);
ui.respond(1, {
  returnValue: false,
  errorCode: 403,
  enabled: 'SECRET',
  errorText: 'SECRET'
});
snapshot = view(ui);
assert.equal(snapshot.home_status.outcome, 'rejected');
assert.equal(snapshot.home_status.errorCode, 403);
assert.equal(snapshot.home_status.enabled, null);
assert.ok(!ui.details.textContent.includes('SECRET'));
ui = panel();
ui.respond(0, { returnValue: true, running: true });
ui.respond(1, { returnValue: true, enabled: false });
assert.equal(view(ui).home_status.enabled, false);
assert.equal(ui.calls.length, 2);
ui = panel();
ui.buttons[3].click();
ui.respond(1, { returnValue: false, errorCode: 2 });
ui.respond(0, { returnValue: true, running: true });
assert.equal(view(ui).helper_status.errorCode, 2);
assert.equal(ui.calls.length, 3, 'stale callback cannot trigger Home status');
ui = panel();
ui.buttons[0].click();
ui.window.HomeHelper.open();
ui.respond(1, { returnValue: false, errorCode: 3 });
ui.respond(0, { returnValue: false, errorCode: 4 });
assert.equal(
  view(ui).helper_status.errorCode,
  3,
  'closed generation cannot replace relaunch diagnostics'
);
ui = panel(true);
assert.equal(view(ui).helper_status.outcome, 'transport-error');
assert.equal(ui.calls.length, 0);
for (const failure of ['timeout', 'invalid-json', 'invalid-response']) {
  ui = panel();
  ui.respond(0, { returnValue: true });
  if (failure === 'timeout') [...ui.timers.values()][0]();
  else ui.calls[1].reply(failure === 'invalid-json' ? '{SECRET' : '{}');
  assert.equal(view(ui).home_status.outcome, failure);
  assert.equal(ui.calls.length, 2);
}
ui = panel();
for (const call of [0, 2]) {
  ui.respond(call, { returnValue: true, running: true });
  ui.timers.values().next().value();
  if (call === 0) ui.timers.values().next().value();
}
assert.equal(
  ui.status.textContent,
  'Helper is running. Home control status is unavailable.'
);
assert.equal(view(ui).home_status.outcome, 'timeout');
assert.equal(ui.buttons[1].disabled, true);
assert.equal(ui.buttons[2].hidden, true);
ui = panel();
ui.respond(0, { returnValue: true });
ui.buttons[3].click();
ui.respond(2, { returnValue: true });
ui.respond(3, { returnValue: true, enabled: false });
ui.respond(1, { returnValue: true, enabled: true });
assert.equal(
  view(ui).home_status.enabled,
  false,
  'stale Home callback cannot replace current diagnostics'
);
assert.ok(
  ui.details.textContent.length < 1024,
  'allowlisted snapshot has bounded output'
);
const catalogSource = fs.readFileSync('launcher/catalogs.js', 'utf8');
const catalogs = [];
vm.runInNewContext(catalogSource, {
  HomeI18n: {
    add(value) {
      catalogs.push(...Object.values(value));
    }
  }
});
for (const label of [
  'Show diagnostics',
  'Hide diagnostics',
  'Status is unavailable.',
  'Helper is running. Home control status is unavailable.',
  'Start request accepted. Helper status could not be verified.'
])
  assert.equal(
    catalogs.filter((locale) => Object.hasOwn(locale, label)).length,
    15,
    'reuse all fifteen locale strings'
  );

// A delayed status reply must not steal focus from read-only diagnostics.
for (const outcome of [
  'home-success',
  'home-failure',
  'blocked',
  'status-failure'
]) {
  const pending = panel();
  view(pending);
  pending.respond(
    0,
    outcome === 'status-failure'
      ? { returnValue: true, running: 'invalid' }
      : { returnValue: true, running: false, blocked: outcome === 'blocked' }
  );
  if (outcome !== 'blocked')
    pending.respond(1, {
      returnValue: outcome === 'home-success',
      enabled: true
    });
  assert.equal(
    pending.document.activeElement,
    pending.details,
    outcome + ': retain diagnostics focus'
  );
  pending.key(40);
  assert.equal(
    pending.details.scrollTop,
    80,
    outcome + ': remote still scrolls diagnostics'
  );
  pending.key(461);
  assert.equal(pending.details.hidden, true);
  assert.equal(pending.document.activeElement, pending.buttons[4]);
}
console.log(
  'PASS Helper panel: cold-open recovery, bounded retry, safe diagnostics, stale generations, navigation and start consent'
);

// Optional real-browser geometry: node tests/helper-panel-diagnostics.cjs --browser
if (process.argv.includes('--browser'))
  (async () => {
    const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
    const browser = await chromium.launch({
      headless: true,
      channel: process.env.BROWSER_CHANNEL || 'chrome'
    });
    const translations = {};
    vm.runInNewContext(catalogSource, {
      HomeI18n: {
        add(values) {
          Object.assign(translations, values);
        }
      }
    });
    try {
      for (const [width, height] of [
        [1280, 720],
        [1920, 1080]
      ]) {
        for (const locale of Object.keys(translations)) {
          const page = await browser.newPage({ viewport: { width, height } });
          const errors = [];
          page.on('pageerror', (e) => errors.push(e.message));
          await page.setContent(
            '<html><body><button id="previous">Home</button></body></html>'
          );
          await page.addStyleTag({ path: 'launcher/settings-panel.css' });
          await page.addStyleTag({ path: 'launcher/renewal-panel.css' });
          await page.evaluate((map) => {
            window.calls = [];
            window.HomeI18n = {
              ready: (f) => f(),
              t: (text) => map[text] || text,
              confirm() {
                throw Error('unexpected start');
              }
            };
            window.PalmServiceBridge = function () {
              this.cancel = function () {};
              this.call = function (uri) {
                window.calls.push(uri);
                this.onservicecallback(
                  JSON.stringify({
                    returnValue: false,
                    errorCode: -1,
                    errorText: 'SECRET'
                  })
                );
              };
            };
            document.getElementById('previous').focus();
          }, translations[locale]);
          await page.addScriptTag({ content: source });
          await page.evaluate(() => HomeHelper.open());
          await page.locator('.helper-panel button').nth(2).waitFor();
          await page.locator('.helper-panel button').nth(4).click();
          const geometry = await page.evaluate(() => {
            const pre = document.getElementById('helperPanelDiagnostics'),
              card = pre.parentNode;
            const rect = (e) => {
              const r = e.getBoundingClientRect();
              return {
                left: r.left,
                top: r.top,
                right: r.right,
                bottom: r.bottom
              };
            };
            return {
              card: rect(card),
              pre: rect(pre),
              actions: [...card.querySelectorAll('button')]
                .filter((b) => !b.hidden)
                .map(rect),
              calls: window.calls.length,
              scrollHeight: pre.scrollHeight,
              clientHeight: pre.clientHeight
            };
          });
          for (const r of [geometry.card, geometry.pre, ...geometry.actions]) {
            assert(
              r.left >= 0 &&
                r.top >= 0 &&
                r.right <= width &&
                r.bottom <= height,
              locale +
                ' ' +
                width +
                ': controls and diagnostics fit physical viewport'
            );
          }
          assert.equal(geometry.calls, 4);
          if (geometry.scrollHeight > geometry.clientHeight) {
            await page.keyboard.press('ArrowDown');
            assert(
              await page
                .locator('#helperPanelDiagnostics')
                .evaluate((e) => e.scrollTop > 0),
              'remote scrolls actual long pre'
            );
          }
          await page.keyboard.press('Escape');
          assert.equal(
            await page
              .locator('.helper-panel button')
              .nth(4)
              .evaluate((e) => document.activeElement === e),
            true
          );
          assert.equal(
            await page.locator('#helperPanelDiagnostics').isVisible(),
            false
          );
          assert.deepEqual(errors, []);
          await page.close();
        }
        console.log(
          'PASS Helper diagnostic browser geometry/navigation: ' +
            width +
            'x' +
            height +
            ', all fifteen locales'
        );
      }
    } finally {
      await browser.close();
    }
  })().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
{
  const ui = panel();
  assert.equal(ui.snapshot().home_focus, undefined);
  const history = [
    'launch visible inactive unfocused',
    'shown visible active focused'
  ];
  ui.window.NoRootHomeWindow = { focusHistory: () => history };
  assert.deepEqual(view(ui).home_focus, history);
}

for (const exist of [true, false]) {
  const h = panel(false, true);
  h.respond(0, { returnValue: false });
  h.respond(1, { returnValue: false });
  assert.match(h.calls[2].uri, /getAppLoadStatus$/);
  h.respond(2, { returnValue: true, exist });
  assert.equal(h.buttons[2].hidden, !exist);
  if (!exist) assert.match(h.status.textContent, /Homebrew Channel/);
  else {
    assert.equal(h.buttons[2].textContent, 'Pair with LG');
    h.buttons[2].click();
    assert.equal(h.calls[3].params.id, 'com.local.nativehome');
    assert.equal(h.calls[3].params.params.nativeHomePairingScreen, true);
    assert.equal(h.calls[3].params.params.nativeHomeStart, undefined);
  }
}

// The first screensaver read owns the real Home channel for up to five
// seconds when no paired controller is listening. Substitute only storage/time.
const coldDeadline = setTimeout(
  () => assert.fail('cold broker replay did not settle'),
  5000
);
(async () => {
  const fixture = require('./storage-fixture.cjs');
  const broker = fixture.load(
    require.resolve('../renewal-service/home-control.js'),
    fixture.create({
      writeFileSync() {},
      readFileSync() {
        throw Object.assign(Error(), { code: 'ENOENT' });
      }
    })
  );
  let now = 0,
    tick;
  const read = broker({}, 'fixture', {
    now: () => now,
    monotonic: () => now,
    later: (fn) => {
      tick = fn;
    }
  });
  const startup = read('screensaverStatus', {});
  const cold = panel(false, true);
  for (let i = 0; i < 5; i++) {
    cold.respond(i * 2, { returnValue: true, running: false, blocked: false });
    const result = read('homeStatus', {});
    if (i === 4) {
      now += 5100;
      tick();
    }
    cold.respond(i * 2 + 1, await result);
    if (i === 4) break;
    assert.equal(cold.buttons[2].hidden, true);
    const retry = [...cold.timers.values()][0];
    assert(retry, 'cold Helper must retry beyond the initial broker deadline');
    now += retry.delay;
    tick();
    if (i === 3) {
      assert(now > 5000 && now < 7000);
      await startup;
    }
    retry();
  }
  assert.match(cold.calls[10].uri, /getAppLoadStatus$/);
  cold.respond(10, { returnValue: true, exist: true });
  assert.equal(cold.buttons[2].textContent, 'Pair with LG');
  assert.equal(cold.buttons[2].hidden, false);
  assert.equal(cold.timers.size, 0);
  assert(
    cold.calls.every((c) =>
      /\/(status|homeStatus|getAppLoadStatus)$/.test(c.uri)
    )
  );
  console.log('PASS cold Helper status recovers without automatic pairing');
})()
  .catch((error) => {
    console.error(error);
    process.exitCode = 1;
  })
  .finally(() => clearTimeout(coldDeadline));

for (const action of ['busy', 'close', 'reopen']) {
  const cold = panel(false, true);
  for (let i = 0; i < 5; i++) {
    cold.respond(i * 2, { returnValue: true, running: null });
    cold.respond(i * 2 + 1, {
      returnValue: false,
      diagnostic: { component: 'home', operation: 'wait', code: 'BUSY' }
    });
    if (i === 4) break;
    const retry = [...cold.timers.values()][0];
    assert(retry, 'the last delayed status read is still pending');
    if (i === 3 && action !== 'busy') {
      if (action === 'close') cold.key(461);
      else cold.window.HomeHelper.open();
      const count = cold.calls.length;
      retry();
      assert.equal(
        cold.calls.length,
        count,
        'stale retries must not query a new panel'
      );
      break;
    }
    retry();
  }
  if (action === 'busy') {
    assert.equal(cold.status.textContent, 'Status is unavailable.');
    assert.equal(cold.timers.size, 0);
    assert.equal(cold.buttons[2].hidden, true);
    assert.equal(cold.calls.length, 10);
  }
}

for (const recover of [true, false]) {
  const ui = panel(false, true);
  for (let i = 0; i < 4; i++) {
    ui.respond(2 * i, { returnValue: true, running: true });
    ui.respond(
      2 * i + 1,
      recover && i === 3
        ? { returnValue: true, enabled: true }
        : {
            returnValue: false,
            diagnostic: { component: 'home', operation: 'wait', code: 'BUSY' }
          }
    );
    if (i < 3) {
      assert.equal(
        ui.timers.size,
        1,
        'paired Helper retries transient contention'
      );
      [...ui.timers.values()][0]();
    }
  }
  assert.equal(ui.timers.size, 0);
  assert.equal(ui.buttons[1].disabled, !recover);
  assert.equal(ui.calls.length, 8);
}
