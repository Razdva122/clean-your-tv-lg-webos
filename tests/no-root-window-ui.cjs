'use strict';
// Executed by no-root-window-ui.py against the personalized files of a selected IPK.
// webOS notifications, native window methods and LS2 replies are simulated. The
// packaged DOM, themes, wallpaper decoder, keyboard handlers and paint are real.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const directory = path.resolve(process.argv[2]);
const info = JSON.parse(fs.readFileSync(path.join(directory, 'appinfo.json')));
const [width, height] = info.resolution.split('x').map(Number);
let origin;
const contextURI = 'luna://com.gathin.tvhome.renewal/ribbonPresentationContext';
const webOS2UA =
  'Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/538.2 (KHTML, like Gecko) Large Screen WebAppManager Safari/538.2';
const webOS4UA =
  'Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/53.0.2785.34 Safari/537.36 WebAppManager';
const webOS5UA =
  'Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/68.0.3440.106 Safari/537.36 WebAppManager';
const webOS6UA =
  'Mozilla/5.0 (Web0S; Linux/SmartTV) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/79.0.3945.79 Safari/537.36 WebAppManager';
const dismissURI = 'luna://com.gathin.tvhome.renewal/presentationDismissed';
const mime = {
  '.js': 'application/javascript',
  '.css': 'text/css',
  '.html': 'text/html',
  '.json': 'application/json',
  '.mp4': 'video/mp4',
  '.jpg': 'image/jpeg',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ttf': 'font/ttf'
};

async function home(browser, userAgent) {
  const page = await browser.newPage({
    viewport: { width, height },
    locale: 'en-US',
    userAgent,
    deviceScaleFactor: 1
  });
  page.setDefaultTimeout(7500);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const cacheDirectory = fs.mkdtempSync(path.join(directory, 'test-cache-'));
  const cache = require('../theme-receiver/wallpaper-cache').create({
    directory: cacheDirectory
  });
  const sessions = new Set(),
    handles = new Set();
  page.on('response', (r) => {
    if (handles.has(r.url()) && r.status() >= 400)
      errors.push('media response ' + r.status());
  });
  page.on('requestfailed', (r) => {
    if (handles.has(r.url()) && r.failure().errorText !== 'net::ERR_ABORTED')
      errors.push('media request ' + r.failure().errorText);
  });
  const methods = {
    wallpaperCacheStart: 'start',
    wallpaperCacheWrite: 'write',
    wallpaperCacheCommit: 'commit',
    wallpaperCacheStop: 'stop',
    wallpaperCacheKeepAlive: 'keepAlive'
  };
  await page.exposeFunction('cacheRequest', async (method, payload) => {
    assert(Object.hasOwn(methods, method));
    try {
      const result = await cache[methods[method]](payload);
      if (result.sessionId) sessions.add(result.sessionId);
      if (result.handles)
        Object.values(result.handles).forEach((handle) => handles.add(handle));
      if (method === 'wallpaperCacheStop') sessions.delete(payload.sessionId);
      return { ...result, returnValue: true };
    } catch {
      errors.push(method + ' failed');
      return { returnValue: false };
    }
  });
  page.once('close', () => {
    for (const sessionId of sessions) cache.stop({ sessionId });
  });
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url());
    if (handles.has(url.href)) return route.continue();
    if (url.origin !== origin) return route.abort();
    return route.continue();
  });
  await page.addInitScript(
    ({ contextURI, dismissURI }) => {
      const native = (window.tvFixture = {
        calls: [],
        shows: 0,
        hides: 0,
        closes: 0,
        reply: null,
        mediaErrors: []
      });
      document.addEventListener(
        'error',
        (e) => {
          if (e.target instanceof HTMLVideoElement && e.target.error)
            native.mediaErrors.push(e.target.error.code);
        },
        true
      );
      window.PalmSystem = window.webOSSystem = {
        launchParams: '{}',
        activate() {
          native.shows++;
        },
        hide() {
          native.hides++;
        }
      };
      window.close = () => native.closes++;
      window.PalmServiceBridge = class {
        call(uri, raw) {
          if (
            uri.startsWith('luna://com.gathin.tvhome.renewal/wallpaperCache')
          ) {
            window
              .cacheRequest(uri.split('/').pop(), JSON.parse(raw))
              .then((result) => this.onservicecallback(JSON.stringify(result)));
            return;
          }
          const payload = JSON.parse(raw);
          native.calls.push({ uri, payload });
          if (uri.endsWith('/presentationHandoff')) {
            const lease = {
              returnValue: true,
              subscribed: payload.subscribe,
              session: payload.session || 'a'.repeat(32),
              generation: payload.generation ?? 0
            };
            const send = (reply) =>
              this.onservicecallback(JSON.stringify(reply));
            native.external = () => send({ ...lease, observedAt: Date.now() });
            this.cancel = () => delete native.external;
            send(lease);
            return;
          }
          let reply = {
            returnValue: false,
            errorText: 'Service not registered'
          };
          if (uri === contextURI || uri.endsWith('/fullscreenHomeContext')) {
            reply = native.reply;
            if (native.holdContext) {
              native.releaseContext = () =>
                this.onservicecallback(JSON.stringify(reply));
              return;
            }
          }
          if (native.helperReady && uri.endsWith('/status'))
            reply = { returnValue: true };
          if (uri === dismissURI) reply = { returnValue: true };
          if (uri.endsWith('/homeStatus'))
            reply = { returnValue: true, enabled: true };
          if (uri.endsWith('/openLGHome')) {
            native.replyToVisit = (returnValue) => {
              delete native.replyToVisit;
              this.onservicecallback(JSON.stringify({ returnValue }));
            };
            return;
          }
          if (uri.endsWith('/restoreProfile')) {
            const finish = () =>
              this.onservicecallback(
                JSON.stringify({
                  returnValue: true,
                  result: payload.startup ? { startupState: null } : null
                })
              );
            if (native.startupReleased) setTimeout(finish, 0);
            else
              native.releaseStartup = () => {
                native.startupReleased = true;
                finish();
              };
            return;
          }
          if (uri.endsWith('/getSystemInfo'))
            reply = { returnValue: true, UHD: false };
          if (uri === 'luna://com.palm.connectionmanager/getStatus')
            reply = { returnValue: true, wired: { state: 'connected' } };
          if (
            uri === 'luna://com.webos.applicationManager/launch' &&
            (payload.id.startsWith('test.window.') ||
              payload.id === 'com.webos.app.firstuse-overlay' ||
              payload.id === 'com.palm.app.settings')
          ) {
            native.replyToLaunch = (returnValue) => {
              delete native.replyToLaunch;
              this.onservicecallback(JSON.stringify({ returnValue }));
            };
            return;
          }
          setTimeout(() => this.onservicecallback(JSON.stringify(reply)), 0);
        }
        cancel() {}
      };
    },
    { contextURI, dismissURI }
  );
  await page.goto(origin + '/index.html');
  return { page, errors };
}

async function event(page, name, params, reply = null) {
  await page.evaluate(
    ({ name, params, reply }) => {
      tvFixture.reply = reply;
      webOSSystem.launchParams = JSON.stringify(params);
      document.dispatchEvent(new CustomEvent(name, { detail: params }));
    },
    { name, params, reply }
  );
}
async function mode(page, expected) {
  await page.waitForFunction(
    (mode) =>
      document.documentElement.dataset.homePresentation === mode &&
      document.body.dataset.homePresentation === mode,
    expected
  );
}
async function paint(page) {
  // Decode a real compositor screenshot, preserving alpha. Sampling paint catches
  // a stale wallpaper/poster covering the view even with correct DOM attributes.
  const image = (await page.screenshot({ omitBackground: true })).toString(
    'base64'
  );
  return page.evaluate(async (encoded) => {
    const image = new Image();
    image.src = 'data:image/png;base64,' + encoded;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = 64;
    canvas.height = 36;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(image, 0, 0, 64, 36);
    const alpha = Array.from(ctx.getImageData(0, 0, 64, 36).data).filter(
      (_, i) => i % 4 === 3
    );
    return {
      topMax: Math.max(...alpha.slice(0, 64 * 8)),
      min: Math.min(...alpha),
      max: Math.max(...alpha),
      lowerMax: Math.max(...alpha.slice(64 * 24))
    };
  }, image);
}
async function start(page, reason, focused = '#tiles .focused') {
  await page.waitForFunction(() => !!tvFixture.releaseStartup);
  const early = Object.keys(reason).length === 0;
  if (early) await event(page, 'webOSLaunch', {});
  await mode(page, 'closed');
  assert.equal(
    (await paint(page)).max,
    0,
    'cold package is transparent before profile readiness'
  );
  await page.waitForFunction(() => {
    if (window.RootLauncherRendered === true) return true;
    if (tvFixture.releaseStartup) {
      // A legacy null startup reply causes one plain profile request.
      const release = tvFixture.releaseStartup;
      delete tvFixture.releaseStartup;
      release();
    }
    return false;
  });
  if (!early) await event(page, 'webOSLaunch', reason);
  await mode(page, 'full');
  await page.locator(focused).waitFor();
  assert.equal(
    (await paint(page)).min,
    255,
    'ordinary Home covers the viewport'
  );
}
async function physical(page, generation, content, overrides = {}) {
  const before = await page.evaluate(
    (uri) =>
      tvFixture.calls.filter(
        (c) => c.uri === uri || c.uri.endsWith('/fullscreenHomeContext')
      ).length,
    contextURI
  );
  await event(
    page,
    'webOSRelaunch',
    { cytvHome: { reason: 'home', generation } },
    Object.assign(
      {
        returnValue: true,
        eligible: content,
        content,
        generation,
        observedAgeMs: 1,
        session: '1234567890abcdef1234567890abcdef',
        sourceRevision: 1
      },
      overrides
    )
  );
  await page.waitForFunction(
    ({ before, uri }) =>
      tvFixture.calls.filter(
        (c) => c.uri === uri || c.uri.endsWith('/fullscreenHomeContext')
      ).length > before,
    { before, uri: contextURI }
  );
}
async function theme(page, id) {
  await page.locator('#btnSettings').click();
  await page.locator('[data-category="themes"]').click();
  await page.locator('[data-theme-id="' + id + '"]').click();
  await page.waitForFunction(
    (id) => ThemeManager.current().id === id && !ThemeManager.current().trial,
    id
  );
  await page.getByRole('button', { name: 'Back to Home', exact: true }).click();
  await page.locator('#homeThemePanel').waitFor({ state: 'hidden' });
}
async function visibility(page, hidden) {
  await page.evaluate((hidden) => {
    Object.defineProperty(document, 'hidden', {
      configurable: true,
      value: hidden
    });
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      value: hidden ? 'hidden' : 'visible'
    });
    document.dispatchEvent(new Event('visibilitychange'));
  }, hidden);
}
// Single-tile Developer Mode loads local state without restoreProfile.
// Hold the physical grant so both paths can assert the closed state.
async function holdColdLaunch(page) {
  if (info.cytvProductGeneration === 2 && info.defaultWindowType === 'card') {
    await page.waitForFunction(() => window.RootLauncherRendered === true);
    assert.equal(
      await page.evaluate(() =>
        tvFixture.calls.some((c) => c.uri.endsWith('/restoreProfile'))
      ),
      false
    );
  } else {
    await page.waitForFunction(() => !!tvFixture.releaseStartup);
  }
  await page.evaluate(() => {
    tvFixture.helperReady = true;
    tvFixture.holdContext = true;
  });
}
async function releaseColdLaunch(page) {
  await page.evaluate(() => {
    if (tvFixture.releaseStartup) tvFixture.releaseStartup();
  });
  await page.waitForFunction(() => !!tvFixture.releaseContext);
  await page.evaluate(() => {
    tvFixture.holdContext = false;
    tvFixture.releaseContext();
  });
}

async function fullscreenCard(browser) {
  const { page, errors } = await home(browser, webOS4UA);
  try {
    const trace = 'b'.repeat(32);
    await holdColdLaunch(page);
    await event(
      page,
      'webOSLaunch',
      { cytvHome: { reason: 'home', generation: 10, trace: 'c'.repeat(32) } },
      {
        returnValue: true,
        eligible: false,
        content: false,
        generation: 10,
        observedAgeMs: 1,
        session: 'a'.repeat(32)
      }
    );
    await page.waitForFunction(() =>
      tvFixture.calls.some(
        (c) =>
          c.uri.endsWith('/presentationOutcome') &&
          c.payload.outcome === 'received'
      )
    );
    await mode(page, 'closed');
    await releaseColdLaunch(page);
    await mode(page, 'full');
    await page.waitForFunction(() =>
      tvFixture.calls.some(
        (c) =>
          c.uri.endsWith('/presentationOutcome') &&
          c.payload.outcome === 'frame' &&
          c.payload.entry === 'launch'
      )
    );
    await theme(page, 'builtin:ribbon');
    await event(
      page,
      'webOSRelaunch',
      { cytvHome: { reason: 'home', generation: 11, trace } },
      {
        returnValue: true,
        eligible: true,
        content: true,
        generation: 11,
        observedAgeMs: 1,
        session: 'a'.repeat(32)
      }
    );
    await page.waitForFunction(() =>
      tvFixture.calls.some(
        (c) =>
          c.uri.endsWith('/presentationOutcome') &&
          c.payload.outcome === 'frame' &&
          c.payload.entry === 'relaunch'
      )
    );
    await mode(page, 'full');
    assert.equal(
      (await paint(page)).min,
      255,
      'opaque Ribbon covers the screen'
    );
    const reports = await page.evaluate(() =>
      tvFixture.calls
        .filter(
          (c) =>
            c.uri.endsWith('/presentationOutcome') &&
            c.payload.entry === 'relaunch'
        )
        .map((c) => c.payload)
    );
    assert.deepEqual(
      reports.map((r) => r.outcome),
      ['received', 'ready', 'full', 'frame']
    );
    assert.ok(reports.every((r) => r.host === 'card' && r.trace === trace));
    await page.locator('#btnSettings').click();
    await page.locator('#settingsMain').waitFor();
    await page.keyboard.press('Escape');
    await page.locator('#settingsMain').waitFor({ state: 'hidden' });
    await mode(page, 'full');
    await page.keyboard.press('Escape');
    await mode(page, 'closed');
    assert.equal(await page.evaluate(() => tvFixture.closes), 1);
    assert.deepEqual(errors, []);
    console.log(
      'PASS Developer Mode full-screen Home, opaque Ribbon, trace and Back'
    );
  } finally {
    await page.close();
  }
}

async function lifecycle(browser) {
  const { page, errors } = await home(browser);
  try {
    await start(page, {});
    assert.equal(
      await page.evaluate(() => ThemeManager.current().id),
      'builtin:classic'
    );
    // Replay #1084 with the first service reply withheld beyond the bridge
    // timeout. A fresh lookup must recover this same popup before Helper retries.
    const before = await page.evaluate(() => {
      tvFixture.holdContext = true;
      return tvFixture.hides;
    });
    await physical(page, 1, true);
    await mode(page, 'full');
    assert.equal(
      (await paint(page)).min,
      255,
      'visible wake stays opaque during lookup'
    );
    assert.equal(
      await page.evaluate(() => window.NoRootHomeWindow.acceptsInput(13)),
      false
    );
    await page.evaluate(() => {
      tvFixture.holdContext = false;
    });
    await page.waitForFunction(
      () => window.NoRootHomeWindow.token().generation === 1
    );
    await mode(page, 'full');
    assert.equal(await page.evaluate(() => tvFixture.hides), before);
    const scene = await page.locator('#homeSurface').boundingBox();
    assert(
      Math.abs(scene.width - width) < 1 && Math.abs(scene.height - height) < 1
    );
    assert.equal(
      (await paint(page)).min,
      255,
      'Classic stays opaque over external content'
    );
    await page.locator('#btnSettings').click();
    await page.locator('#settingsMain').waitFor();
    await page.keyboard.press('Escape');
    await page.locator('#settingsMain').waitFor({ state: 'hidden' });
    await mode(page, 'full');
    await theme(page, 'builtin:liquid-glass');
    await physical(page, 2, true);
    await mode(page, 'full');
    assert.equal(
      await page.locator('#homeSurface').getAttribute('data-layout'),
      'dock-grid'
    );
    assert.equal(
      (await paint(page)).min,
      255,
      'Liquid Glass retains an opaque viewport'
    );
    await theme(page, 'builtin:ribbon');
    await physical(page, 3, true);
    await mode(page, 'overlay');
    const overlay = await paint(page);
    assert.equal(overlay.topMax, 0, 'content is unobstructed above Ribbon');
    assert(overlay.lowerMax > 180, 'a visible Ribbon is painted at the bottom');
    const card = await page.locator('#tiles .focused .card').boundingBox();
    assert(card.y > height / 2 && card.y + card.height <= height + 1);
    await page.locator('#btnSettings').click();
    await page.locator('#settingsMain').waitFor();
    await mode(page, 'full');
    assert.equal(
      (await paint(page)).min,
      255,
      'settings own the full, opaque window'
    );
    await page.keyboard.press('Escape');
    await page.locator('#settingsMain').waitFor({ state: 'hidden' });
    await mode(page, 'overlay');
    await page.locator('#tiles .item[data-app-id]').first().hover();
    await page.locator('#tiles .item.focused[data-app-id]').waitFor();
    const original = await page
      .locator('#tiles .item')
      .evaluateAll((nodes) => nodes.map((n) => n.dataset.appId));
    const priorHides = await page.evaluate(() => tvFixture.hides);
    await page.keyboard.down('Enter');
    await page.locator('#tiles .moving').waitFor();
    await page.keyboard.up('Enter');
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('Escape');
    await page.locator('#tiles .moving').waitFor({ state: 'detached' });
    assert.deepEqual(
      await page
        .locator('#tiles .item')
        .evaluateAll((nodes) => nodes.map((n) => n.dataset.appId)),
      original,
      'Back cancels the unsaved reorder'
    );
    assert.equal(
      await page.evaluate(() => tvFixture.hides),
      priorHides,
      'editor consumes the first Back'
    );
    await mode(page, 'overlay');
    await page.keyboard.press('Escape');
    await mode(page, 'closed');
    await page.waitForFunction((n) => tvFixture.hides > n, priorHides);
    assert.equal((await paint(page)).max, 0, 'Back clears the entire popup');
    assert.deepEqual(
      await page.evaluate(
        (uri) => tvFixture.calls.filter((c) => c.uri === uri).at(-1).payload,
        dismissURI
      ),
      { generation: 3 }
    );
    for (const [generation, override] of [
      [4, { generation: 3 }],
      [5, { session: 'invalid' }]
    ]) {
      const before = await page.evaluate(() => ({
        shows: tvFixture.shows,
        hides: tvFixture.hides
      }));
      await physical(page, generation, true, override);
      await page.waitForFunction(
        (hides) => tvFixture.hides > hides,
        before.hides
      );
      await mode(page, 'closed');
      assert.equal(
        await page.evaluate(() => tvFixture.shows),
        before.shows,
        'rejected context never reactivates Home'
      );
    }
    await physical(page, 6, true);
    await mode(page, 'overlay');
    const beforeQueryBack = await page.evaluate(() => {
      tvFixture.holdContext = true;
      return { shows: tvFixture.shows, hides: tvFixture.hides };
    });
    await physical(page, 7, true);
    await mode(page, 'closed');
    await page.keyboard.press('Escape');
    await page.waitForFunction(
      (hides) => tvFixture.hides > hides,
      beforeQueryBack.hides
    );
    await page.evaluate(() => {
      tvFixture.holdContext = false;
      tvFixture.releaseContext();
    });
    assert.equal(
      await page.evaluate(() => tvFixture.shows),
      beforeQueryBack.shows,
      'late confirmation cannot undo Back while checking'
    );
    await mode(page, 'closed');
    await physical(page, 8, true);
    await mode(page, 'overlay');
    assert.equal(
      await page.evaluate(() => tvFixture.closes),
      0,
      'same persistent Home handles the next physical Home'
    );
    assert(
      !(await page.evaluate(() =>
        tvFixture.calls.some(
          (c) =>
            c.uri.endsWith('/launch') &&
            c.payload.id === 'com.gathin.tvhome.ribbon'
        )
      ))
    );
    assert.deepEqual(errors, []);
    console.log(
      'PASS Classic, Liquid Glass, settings, Ribbon paint, editor Back, native hide, stale route and resident relaunch'
    );
  } finally {
    await page.close();
  }
}
async function webOS4ColdRelaunch(browser) {
  const { page, errors } = await home(browser, webOS4UA);
  try {
    await holdColdLaunch(page);
    await event(
      page,
      'webOSLaunch',
      { cytvHome: { reason: 'home', generation: 7 } },
      {
        returnValue: true,
        eligible: true,
        content: true,
        generation: 8,
        observedAgeMs: 1,
        session: 'a'.repeat(32),
        sourceRevision: 1
      }
    );
    await releaseColdLaunch(page);
    await mode(page, 'closed');
    assert.deepEqual(
      await page.evaluate(() => [
        tvFixture.shows,
        tvFixture.hides,
        tvFixture.closes
      ]),
      [0, 0, 0]
    );
    await physical(page, 8, true);
    await mode(page, 'full');
    await page.locator('#tiles .focused').waitFor();
    assert.deepEqual(errors, []);
  } finally {
    await page.close();
  }
}

async function lgSettingsHandoff(browser) {
  const { page, errors } = await home(browser);
  try {
    await start(page, {});
    await theme(page, 'builtin:liquid-glass');
    for (const result of ['refused', 'stale', 'accepted']) {
      await page.locator('#btnSettings').click();
      await page.locator('[data-category="advanced"]').click();
      await page.locator('#renewalTV').click();
      await page.waitForFunction(() => !!tvFixture.replyToLaunch);
      if (result === 'stale') await event(page, 'webOSRelaunch', {});
      await page.evaluate(
        (ok) => tvFixture.replyToLaunch(ok),
        result !== 'refused'
      );
      if (result === 'refused') await page.locator('#toast.shown').waitFor();
      await mode(page, result === 'accepted' ? 'closed' : 'full');
      assert.equal(
        await page.evaluate(() => tvFixture.hides),
        result === 'accepted' ? 1 : 0
      );
    }
    assert.deepEqual(errors, []);
    console.log(
      'PASS LG TV settings from Liquid Glass: refused, stale and accepted launch'
    );
  } finally {
    await page.close();
  }
}

async function networkSettingsHandoff(browser) {
  const { page, errors } = await home(browser);
  const button = page.locator('#btnWifi');
  const calls = (uri) =>
    page.evaluate(
      (uri) =>
        tvFixture.calls.filter((c) => c.uri === uri).map((c) => c.payload),
      uri
    );
  const launches = () => calls('luna://com.webos.applicationManager/launch');
  const reply = (ok) => page.evaluate((ok) => tvFixture.replyToLaunch(ok), ok);
  const overlay = {
    id: 'com.webos.app.firstuse-overlay',
    params: { target: 'network' }
  };
  const network = {
    id: 'com.palm.app.settings',
    params: { target: 'network' }
  };
  const settings = { id: 'com.palm.app.settings', params: {} };
  try {
    await start(page, {});
    await physical(page, 11, false, { handoffSupported: true });
    await mode(page, 'full');
    await page.locator('#btnSettings').hover();
    await page.keyboard.press('ArrowLeft');
    assert.equal(
      await page.locator('#btnWifi.is-focused').innerText(),
      'Ethernet'
    );
    await page.keyboard.press('Enter');
    assert.deepEqual(await launches(), [overlay]);
    await mode(page, 'full');
    await reply(true);
    assert.equal(
      (await paint(page)).max,
      0,
      'Ethernet must uncover LG network settings'
    );
    assert.deepEqual(await calls(dismissURI), [{ generation: 11 }]);

    // A reply from the previous Home cannot hide the new one or start a fallback.
    await event(page, 'webOSRelaunch', {});
    for (const ok of [true, false]) {
      await button.click();
      const before = await launches();
      await event(page, 'webOSRelaunch', {});
      await reply(ok);
      await mode(page, 'full');
      assert.deepEqual(await launches(), before);
    }

    for (const [attempts, accepted] of [
      [2, true],
      [3, true],
      [3, false]
    ]) {
      const before = (await launches()).length;
      await button.click();
      for (let i = 1; i < attempts; i++) {
        await reply(false);
        await mode(page, 'full');
      }
      await reply(accepted);
      assert.deepEqual(
        (await launches()).slice(before),
        [overlay, network, settings].slice(0, attempts)
      );
      if (accepted) {
        await mode(page, 'closed');
        await event(page, 'webOSRelaunch', {});
      } else {
        await mode(page, 'full');
        assert.match(
          await page.locator('#toast.shown').innerText(),
          /Network settings/
        );
      }
    }
    // A missing reply must neither launch another panel nor block a later
    // remote shortcut. Ignore the original launch if it eventually succeeds.
    await page.clock.install();
    const hides = await page.evaluate(() => tvFixture.hides);
    assert.equal(hides, 3);
    await button.click();
    const pending = await launches();
    await page.clock.fastForward(6000);
    await reply(true);
    assert.deepEqual(await launches(), pending);
    assert.equal(await page.evaluate(() => tvFixture.hides), hides);
    await page.clock.fastForward(100);
    await page.evaluate(() => tvFixture.external());
    await mode(page, 'closed');
    assert.deepEqual(errors, []);
    console.log(
      'PASS Ethernet handoff, fallbacks, stale replies, refusal and timeout'
    );
  } finally {
    await page.close();
  }
}

async function appHandoff(browser, userAgent = webOS6UA) {
  const { page, errors } = await home(browser, userAgent);
  const counters = () =>
    page.evaluate(() => [tvFixture.closes, tvFixture.hides]);
  const startApp = async () => {
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => !!tvFixture.replyToLaunch);
  };
  const reply = (ok) => page.evaluate((ok) => tvFixture.replyToLaunch(ok), ok);
  try {
    await start(page, {});
    await startApp();
    await reply(false);
    await mode(page, 'full');
    assert.deepEqual(
      await counters(),
      [0, 0],
      'rejected launch keeps Home open'
    );

    await startApp();
    await event(page, 'webOSRelaunch', {});
    await reply(true);
    await mode(page, 'full');
    assert.deepEqual(
      await counters(),
      [0, 0],
      'older launch cannot close relaunched Home'
    );

    await page.keyboard.press('ArrowRight');
    await startApp();
    const focused = await page.locator('#tiles .focused').textContent();
    await visibility(page, true);
    await mode(page, 'closed');
    await reply(true);
    assert.deepEqual(
      await counters(),
      [1, 0],
      'Home closes its popup after app launch even if visibility changed first'
    );
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('#tiles .focused').textContent(), focused);
    assert.equal(await page.evaluate(() => !!tvFixture.replyToLaunch), false);

    // A real popup close loses the JS context. Reload the document in the same
    // app origin to check focus survives the next cold Home.
    await page.reload();
    await start(page, {});
    await physical(page, 1, true);
    await mode(page, 'full');
    const pauses = await page.evaluate(() =>
      tvFixture.calls
        .filter((c) => c.uri.endsWith('/fullscreenHomeContext'))
        .map((c) => c.payload)
    );
    assert.deepEqual(
      pauses,
      userAgent === webOS5UA
        ? [{ generation: 1 }]
        : userAgent === webOS6UA
          ? [{ generation: 1, browserOnly: true }]
          : []
    );
    assert.equal(await page.locator('#tiles .focused').count(), 1);
    assert.equal(await page.locator('#tiles .focused').textContent(), focused);
    await page.locator('#btnSettings').hover();
    await page.locator('#btnSettings.is-focused').waitFor();
    await page.keyboard.press('Escape');
    await mode(page, 'closed');
    assert.deepEqual(await counters(), [1, 0], 'Back releases popup focus');
    await page.reload();
    await start(page, {}, '#btnSettings.is-focused');
    assert.equal(await page.locator('#tiles .focused').count(), 0);
    assert.deepEqual(errors, []);
    console.log(
      'PASS app handoff, hidden keys, stale launch, restored focus, and Back',
      userAgent
    );
  } finally {
    await page.close();
  }
}
async function externalHandoff(browser) {
  const { page, errors } = await home(browser);
  try {
    await start(page, { reason: 'startup' });
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => !!tvFixture.replyToLaunch);
    await page.evaluate(() => {
      tvFixture.external();
      tvFixture.replyToLaunch(false);
    });
    await mode(page, 'full');
    assert.equal(
      await page.evaluate(
        () =>
          tvFixture.calls.filter((c) => c.uri.endsWith('/presentationHandoff'))
            .length
      ),
      2,
      'rearm after a rejected tile launch'
    );
    for (const generation of [0, 27]) {
      if (generation) {
        await physical(page, generation, false, { handoffSupported: true });
        await mode(page, 'full');
      }
      assert.equal((await paint(page)).min, 255);
      await page.evaluate(() => tvFixture.external());
      await mode(page, 'closed');
      assert.equal(
        (await paint(page)).max,
        0,
        'external app is no longer covered'
      );
      assert.equal(await page.evaluate(() => !!tvFixture.external), false);
    }
    assert.deepEqual(
      await page.evaluate(() => [tvFixture.hides, tvFixture.closes]),
      [2, 0]
    );
    assert.deepEqual(errors, []);
    // Without a confirmed change the service sends no handoff. Back still
    // belongs to the reopened Home and releases the visible popup once.
    await physical(page, 28, false, { handoffSupported: true });
    await mode(page, 'full');
    await page.keyboard.press('Escape');
    await mode(page, 'closed');
    assert.equal((await paint(page)).max, 0);
    assert.equal(await page.evaluate(() => tvFixture.hides), 3);
    assert.deepEqual(errors, []);
    console.log(
      'PASS #1136 external app handoff after startup and physical Home'
    );
  } finally {
    await page.close();
  }
}
async function stockHomeHandoff(browser, ribbon = false) {
  const { page, errors } = await home(browser);
  const counters = () =>
    page.evaluate(() => [tvFixture.closes, tvFixture.hides]);
  const visit = async () => {
    await page.locator('#homeVisit').click();
    await page.waitForFunction(() => !!tvFixture.replyToVisit);
  };
  const reply = (ok) => page.evaluate((ok) => tvFixture.replyToVisit(ok), ok);
  try {
    await start(page, {});
    if (ribbon) await theme(page, 'builtin:ribbon');
    await physical(page, 11, true);
    await mode(page, ribbon ? 'overlay' : 'full');
    await page.locator('#btnSettings').click();
    await mode(page, 'full');

    await visit();
    await reply(false);
    assert(await page.locator('#settingsMain').isVisible());
    assert.match(
      await page.locator('#homeRoutingStatus').textContent(),
      /Could not open LG Home/
    );
    assert.deepEqual(
      await counters(),
      [0, 0],
      'rejected visit keeps the popup'
    );

    await visit();
    await physical(page, 12, true);
    await reply(true);
    await page.locator('#settingsMain').waitFor({ state: 'hidden' });
    await mode(page, ribbon ? 'overlay' : 'full');
    assert.deepEqual(
      await counters(),
      [0, 0],
      'a newer Home cannot be closed by an older reply'
    );

    await page.locator('#btnSettings').hover();
    await page.locator('#btnSettings.is-focused').click();
    await visit();
    if (ribbon) await visibility(page, true);
    await reply(true);
    await page.locator('#settingsMain').waitFor({ state: 'hidden' });
    assert.deepEqual(
      await counters(),
      [1, 0],
      'accepted stock visit removes the native popup'
    );
    await mode(page, 'closed');
    const changedRoute = await page.evaluate(() =>
      tvFixture.calls.some((c) => c.uri.endsWith('/setHomeControl'))
    );
    assert.equal(
      changedRoute,
      false,
      'stock visit preserves the saved Home route'
    );
    await page.reload();
    await start(page, {}, '#btnSettings.is-focused');
    await physical(page, 13, true);
    await mode(page, ribbon ? 'overlay' : 'full');
    assert.deepEqual(errors, []);
    console.log(
      'PASS Open LG Home popup handoff',
      ribbon ? 'Ribbon' : 'Classic'
    );
  } finally {
    await page.close();
  }
}

async function video(browser) {
  const { page, errors } = await home(browser);
  try {
    await start(page, { reason: 'startup' });
    await page.locator('#btnSettings').click();
    await page.locator('[data-category="wallpapers"]').click();
    await page.locator('#wallpaperBuiltin-black-hole').click();
    await page.waitForFunction(
      () => HomeWallpaper.state().source === 'builtin'
    );
    await page
      .getByRole('button', { name: 'Back to Home', exact: true })
      .click();
    await page.locator('#homeWallpaperPanel').waitFor({ state: 'hidden' });
    const playing = () =>
      page.waitForFunction(
        () => {
          const v = document.querySelector('#ctvWallpaper video');
          return (
            HomeWallpaper.state().title === 'Black Hole' &&
            HomeWallpaper.state().actualQuality === '1080p' &&
            v &&
            !v.paused &&
            v.videoWidth >= 1920 &&
            v.currentTime > 0 &&
            v.getVideoPlaybackQuality().totalVideoFrames > 0
          );
        },
        null,
        { timeout: 15000 }
      );
    await playing();
    assert.deepEqual(
      await page.locator('#ctvWallpaper video').boundingBox(),
      { x: 0, y: 0, width, height },
      'the visible video plane fills the actual viewport'
    );
    assert.equal(
      (await paint(page)).min,
      255,
      'the playing full-screen wallpaper paints an opaque Home'
    );
    const previousVideo = await page
      .locator('#ctvWallpaper video')
      .elementHandle();
    await visibility(page, true);
    await mode(page, 'closed');
    await page.waitForFunction(
      () => !document.querySelector('#ctvWallpaper video')
    );
    assert(
      await previousVideo.evaluate((v) => v.paused && !v.hasAttribute('src')),
      'decoder source is released'
    );
    await visibility(page, false);
    await mode(page, 'closed');
    await event(page, 'webOSRelaunch', { reason: 'startup' });
    await mode(page, 'full');
    await playing();
    await physical(page, 7, true);
    await mode(page, 'full');
    await page.waitForFunction(
      () => !document.querySelector('#ctvWallpaper video')
    );
    assert.equal(
      (await paint(page)).min,
      255,
      'Classic remains opaque with decoder relinquished'
    );
    assert.deepEqual(errors, []);
    console.log(
      'PASS packaged Black Hole video decodes on ordinary Home, releases on hidden and yields to existing content'
    );
  } catch (error) {
    const snapshot = await page.evaluate(() => {
      const {
        title,
        available,
        paused,
        actualQuality,
        preferenceQuality,
        notice
      } = HomeWallpaper.state();
      const video = document.querySelector('video');
      return {
        mediaErrors: tvFixture.mediaErrors,
        title,
        available,
        paused,
        actualQuality,
        preferenceQuality,
        notice,
        mode: document.body.dataset.homePresentation,
        video: video && [
          video.readyState,
          video.videoWidth,
          video.paused,
          video.error && video.error.code
        ]
      };
    });
    throw new Error(JSON.stringify({ snapshot, errors }), { cause: error });
  } finally {
    await page.close();
  }
}
(async () => {
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1');
    const file = path.resolve(
      directory,
      '.' + decodeURIComponent(url.pathname)
    );
    if (
      !file.startsWith(directory + path.sep) ||
      !fs.existsSync(file) ||
      !fs.statSync(file).isFile()
    )
      return res.writeHead(404).end();
    res.setHeader(
      'content-type',
      mime[path.extname(file)] || 'application/octet-stream'
    );
    fs.createReadStream(file).pipe(res);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  origin = 'http://127.0.0.1:' + server.address().port;
  server.unref();
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
    headless: true,
    args: ['--autoplay-policy=no-user-gesture-required']
  });
  try {
    if (info.defaultWindowType === 'card') {
      await webOS4ColdRelaunch(browser);
      await fullscreenCard(browser);
      return;
    }
    const failures = [];
    const scenarios = [
      (browser) => appHandoff(browser, webOS2UA),
      webOS4ColdRelaunch,
      (browser) => appHandoff(browser, webOS4UA),
      (browser) => appHandoff(browser, webOS5UA),
      appHandoff,
      lgSettingsHandoff,
      networkSettingsHandoff,
      externalHandoff,
      stockHomeHandoff,
      (browser) => stockHomeHandoff(browser, true),
      lifecycle,
      video
    ];
    if (info.cytvPreparesHome) {
      scenarios.push(() =>
        require('./no-root-profile-prefetch.cjs')(
          browser,
          origin,
          directory,
          info.version
        )
      );
      scenarios.push(() =>
        require('./no-root-preparation.cjs')(browser, origin, { width, height })
      );
    }
    for (const scenario of scenarios) {
      try {
        await scenario(browser);
      } catch (error) {
        failures.push(error);
      }
    }
    if (failures.length)
      throw new AggregateError(failures, 'Home window browser scenarios');
  } finally {
    await browser.close();
    await new Promise((resolve) => server.close(resolve));
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
