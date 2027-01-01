// Pass the unpacked application directories from a development pair.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const [cardDir, overlayDir, edition] = process.argv.slice(2);
const noRoot = edition === '--no-root';
const info = require(path.join(cardDir, 'appinfo.json'));
const native = info.cytvNativeOverlay === true;
async function check(browser) {
  const errors = [];
  async function load(dir, theme, params, missing = false) {
    const page = await browser.newPage({
      viewport:
        info.resolution === '1280x720'
          ? { width: 1280, height: 720 }
          : { width: 1920, height: 1080 }
    });
    page.setDefaultTimeout(4000);
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== 'http://localhost') return route.abort();
      const file = path.join(dir, url.pathname);
      if (!require('node:fs').existsSync(file))
        return route.fulfill({ status: 404 });
      return route.fulfill({ path: file });
    });
    await page.addInitScript(
      ({ theme, params, noRoot, version, missing }) => {
        if (missing)
          window.override = {
            returnValue: false,
            errorCode: missing === 'denied' ? -1 : 1
          };
        if (noRoot) localStorage.setItem('tvhome.helper.configured', '1');
        window.overlayID = noRoot
          ? 'click.cytv.overlay'
          : 'click.cytv.root.overlay';
        window.routes = [];
        window.calls = [];
        if (theme)
          localStorage.setItem(
            'tvhome.theme.choice.v1',
            JSON.stringify({ id: theme, title: 'Ribbon' })
          );
        window.webOSSystem = {
          launchParams: JSON.stringify(params),
          activate() {}
        };
        window.close = () => (window.dismissed = true);
        window.PalmServiceBridge = function () {
          this.cancel = () => {};
          this.call = (uri, b) => {
            if (
              uri.endsWith('/getAppInfo') &&
              JSON.parse(b).id === window.overlayID
            ) {
              var appInfo = {
                id: window.overlayID,
                version,
                defaultWindowType: 'overlay',
                transparent: true
              };
              var result = window.override || { returnValue: true, appInfo };
              return setTimeout(
                () => this.onservicecallback(JSON.stringify(result)),
                0
              );
            }
            if (
              uri.endsWith('/getInfo') ||
              uri.endsWith('/listApps') ||
              uri.endsWith('/getIcons')
            ) {
              const apps = Array.from({ length: 40 }, (_, i) => ({
                id: 'test.app' + i,
                title: 'Test ' + String(i).padStart(2, '0')
              }));
              const reply = {
                returnValue: true,
                root: true,
                permitted: true,
                apiVersion: 2,
                apps,
                installedIds: apps.map((app) => app.id),
                icons: apps.map(() => ({
                  dataUrl:
                    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
                }))
              };
              return setTimeout(
                () => this.onservicecallback(JSON.stringify(reply)),
                0
              );
            }
            calls.push(JSON.parse(b));
            if (uri === 'luna://click.cytv.home.renewal/setSplitRoute')
              routes.push(JSON.parse(b));
            if (
              uri === 'luna://click.cytv.root.home.service/enable' &&
              typeof JSON.parse(b).splitRoute === 'boolean'
            )
              routes.push({ ribbon: JSON.parse(b).splitRoute });
            setTimeout(
              () =>
                this.onservicecallback(JSON.stringify({ returnValue: true })),
              0
            );
          };
        };
      },
      {
        theme,
        params,
        noRoot,
        missing,
        version: require(path.join(cardDir, 'appinfo.json')).version
      }
    );
    await page.goto('http://localhost/index.html');
    return page;
  }
  function send(page, detail) {
    return page.evaluate(
      (detail) =>
        document.dispatchEvent(new CustomEvent('webOSRelaunch', { detail })),
      detail
    );
  }
  const home = await load(cardDir, 'builtin:ribbon', {});
  await home.waitForFunction(
    () => calls.filter((c) => c.id === window.overlayID).length === 2
  );
  const [preload, show] = await home.evaluate(() =>
    calls.filter((c) => c.id === window.overlayID)
  );
  assert.equal(preload.preload, 'full');
  assert.ok(show.params.ribbonLayout.cards.length > 0);
  if (await home.evaluate(() => window.TV_APPS.apps.length === 0))
    assert.equal(show.params.ribbonLayout.cards.length, 40);
  // Large embedded artwork must not exhaust the budget on the first tile.
  const compressed = await home.evaluate(async () => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 256;
    const ctx = canvas.getContext('2d');
    const pixels = ctx.createImageData(256, 256);
    for (let i = 0; i < pixels.data.length; i += 65536)
      crypto.getRandomValues(pixels.data.subarray(i, i + 65536));
    ctx.putImageData(pixels, 0, 0);
    const icon = canvas.toDataURL();
    const image = new Image();
    image.src = icon;
    await image.decode();
    const apps = Array.from({ length: 8 }, (_, n) => ({
      id: 'app.' + n,
      icon
    }));
    const snapshot = window.splitSnapshot(
      apps,
      false,
      [],
      apps.map((app) => ({ app, image }))
    );
    return [
      icon.length,
      snapshot.icons.length,
      snapshot.icons.reduce((total, x) => total + x[1].length, 0)
    ];
  });
  assert.ok(
    compressed[0] > 96000 && compressed[1] === 8 && compressed[2] <= 96000,
    JSON.stringify(compressed)
  );
  const overlay = await load(overlayDir, null, preload.params);
  assert.equal(await overlay.locator('.item').first().isVisible(), false);
  await send(overlay, show.params);
  await overlay.waitForFunction(() =>
    calls.some((c) => c.params?.ribbonPainted)
  );
  const ack = await overlay.evaluate(() =>
    calls.find((c) => c.params?.ribbonPainted)
  );
  assert.equal(ack.id, noRoot ? 'click.cytv.home' : 'click.cytv.root.home');
  if (noRoot || native)
    assert.deepEqual(await home.evaluate(() => routes), [{ ribbon: true }]);
  const selector = '[data-ribbon-slot="0"] .card';
  const first = await home.locator(selector).boundingBox();
  const second = await overlay.locator(selector).boundingBox();
  assert.ok(first && second);
  for (const field of ['x', 'y', 'width', 'height'])
    assert.ok(Math.abs(first[field] - second[field]) < 1, field);
  assert.equal(await home.locator('#ctvWallpaperVideo[src]').count(), 0);
  await send(home, ack.params);
  await home.waitForSelector('[data-root-ribbon-delegated]', {
    state: 'attached'
  });
  assert.equal(
    await home
      .locator(selector)
      .evaluate((el) => getComputedStyle(el.closest('#viewport')).opacity),
    '0'
  );
  // A personalized development build may already have its own saved grid.
  if (show.params.ribbonLayout.cards.length === 40) {
    for (let i = 1; i < 40; i++) await overlay.keyboard.press('ArrowRight');
    assert.equal(
      await overlay.locator('.item.focused .name').textContent(),
      show.params.ribbonLayout.cards[39][1]
    );
    await overlay.keyboard.press('ArrowRight');
    if (show.params.ribbonLayout.showAddApp)
      await overlay.keyboard.press('ArrowRight');
  }
  await overlay.locator('#btnSettings').click();
  const edit = await overlay.evaluate(() =>
    calls.find((c) => c.params?.ribbonSettings)
  );
  await send(home, edit.params);
  await home.waitForFunction(() => RenewalPanel.isOpen());
  assert.equal(await home.locator('[data-root-ribbon-delegated]').count(), 0);
  if (noRoot) {
    // The supervisor status read can take longer than the first two frames.
    // Keep ownership even while neither dialog is visible.
    await home.evaluate(() => {
      window.HomeUpdates.open = ({ onClose }) => {
        window.finishUpdates = onClose;
      };
      document.getElementById('renewalUpdates').click();
    });
    await home.evaluate(
      () =>
        new Promise((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(resolve))
        )
    );
    assert.equal(await home.evaluate(() => SplitCard.presenting()), false);
    await home.evaluate(() => window.finishUpdates());
    await home.keyboard.press('Escape');
    assert.equal(await home.evaluate(() => RenewalPanel.isOpen()), true);
  }
  await home.keyboard.press('Escape');
  await home.waitForFunction(() => !RenewalPanel.isOpen());
  await home.waitForFunction(
    () => calls.filter((c) => c.id === window.overlayID).length > 2
  );
  const updated = await home.evaluate(
    () => calls.filter((c) => c.id === window.overlayID).pop().params
  );
  await send(overlay, updated);
  await overlay.waitForFunction(
    () => calls.filter((c) => c.params?.ribbonPainted).length === 2
  );
  await overlay.keyboard.down('Enter');
  await overlay.waitForFunction(() => calls.some((c) => c.params?.ribbonEdit));
  await overlay.keyboard.up('Enter');
  await send(
    home,
    await overlay.evaluate(() => calls.find((c) => c.params?.ribbonEdit).params)
  );
  await home.waitForSelector('body.ribbon-editing');
  await home.keyboard.press('Escape');
  await home.waitForFunction(
    () => !document.body.classList.contains('editing')
  );
  await home.close();
  const incomplete = await load(cardDir, 'builtin:ribbon', {}, true);
  await incomplete.waitForFunction(
    () => window.RootLauncherRendered && SplitAvailability.available() === false
  );
  assert.equal(
    await incomplete.evaluate(() =>
      calls.some((c) => c.id === overlayID || c.params?.request === overlayID)
    ),
    false
  );
  assert.equal(await incomplete.evaluate(() => SplitCard.presenting()), false);
  if (noRoot || native)
    assert.deepEqual(await incomplete.evaluate(() => routes), [
      { ribbon: false }
    ]);
  await incomplete.close();
  // The C3 public bus denies SAM metadata even with the correct pair installed.
  const restricted = await load(cardDir, null, {}, 'denied');
  await restricted.waitForFunction(() => window.RootLauncherRendered);
  async function probe(page) {
    await page.waitForFunction(() => calls.some((c) => c.params?.ribbonProbe));
    const request = await page.evaluate(
      () =>
        calls.splice(
          calls.findIndex((c) => c.params?.ribbonProbe),
          1
        )[0]
    );
    assert.equal(request.preload, undefined);
    assert.equal(request.id, require(path.join(overlayDir, 'appinfo.json')).id);
    assert.equal(request.params.ribbonLayout, undefined);
    return request.params;
  }
  await restricted.evaluate(() => {
    window.result = SplitAvailability.verify().then(
      () => true,
      (e) => !e.overlayUnavailable
    );
  });
  const firstProbe = await probe(restricted);
  const peer = await load(overlayDir, null, firstProbe);
  async function reply() {
    await peer.waitForFunction(() =>
      calls.some((c) => c.params?.ribbonProbeReply)
    );
    const ack = await peer.evaluate(() => calls.shift());
    assert.equal(ack.id, info.id);
    assert.equal(await peer.locator('#homeSurface').isVisible(), false);
    await peer.waitForFunction(() => window.dismissed);
    await peer.evaluate(() => (window.dismissed = false));
    return ack.params;
  }
  const stale = await reply();
  await send(restricted, { ...stale, version: '0.0.0' });
  assert.equal(await restricted.evaluate(() => window.result), false);
  await restricted.evaluate(() => {
    window.result = ThemeManager.list().then((items) =>
      ThemeManager.selectInstalled(
        items.find((item) => item.id === 'builtin:ribbon')
      )
    );
  });
  const secondProbe = await probe(restricted);
  assert.notEqual(firstProbe.ribbonProbe, secondProbe.ribbonProbe);
  await send(restricted, stale);
  assert.equal(
    await restricted.evaluate(() => SplitAvailability.available()),
    false
  );
  // Some builds return the ID but omit the window metadata on confirmation.
  await restricted.evaluate(() => {
    window.override = { returnValue: true, appInfo: { id: overlayID } };
  });
  await send(peer, secondProbe);
  await send(restricted, await reply());
  // The confirmation rechecks availability after preview.
  await send(peer, await probe(restricted));
  await send(restricted, await reply());
  await restricted.evaluate(() => window.result);
  assert.equal(
    await restricted.evaluate(() => ThemeManager.current().id),
    'builtin:ribbon'
  );
  await restricted.close();
  const saved = await load(cardDir, 'builtin:ribbon', {}, 'denied');
  await send(peer, await probe(saved));
  await send(saved, JSON.stringify(await reply()));
  await saved.waitForFunction(() =>
    calls.some((c) => c.params?.ribbonLayout && !c.preload)
  );
  await saved.close();
  await peer.close();
  const classic = await load(cardDir, null, {});
  await classic.waitForFunction(() => window.RootLauncherRendered);
  if (noRoot || native)
    assert.deepEqual(await classic.evaluate(() => routes), [{ ribbon: false }]);
  assert.equal(
    await classic.evaluate(() => calls.some((c) => c.id === window.overlayID)),
    false
  );
  for (const keyCode of [461, 1005, 403]) {
    assert.equal(
      await classic.evaluate(
        (keyCode) =>
          document.dispatchEvent(
            new KeyboardEvent('keydown', {
              keyCode,
              bubbles: true,
              cancelable: true
            })
          ),
        keyCode
      ),
      true
    );
  }
  await classic.locator('#btnWifi').click();
  assert.equal(
    await classic.evaluate(() =>
      calls.some((c) => c.params?.target === 'network')
    ),
    true
  );
  await classic.evaluate(async () => {
    const choice = 'tvhome.theme.choice.v1',
      trial = 'tvhome.theme.trial.v1';
    const old = localStorage.getItem(choice);
    const ribbon = (await ThemeManager.list()).find(
      (item) => item.id === 'builtin:ribbon'
    );
    if (!ribbon) throw Error('Missing built-in Ribbon');
    async function blocked(action) {
      try {
        await action();
      } catch (error) {
        if (
          error.overlayUnavailable &&
          localStorage.getItem(choice) === old &&
          !localStorage.getItem(trial) &&
          !ThemeManager.current().trial
        )
          return;
        throw error;
      }
      throw Error('Unverified Overlay accepted');
    }
    for (const override of [
      { returnValue: false, errorCode: 1 },
      { returnValue: false, bridgeTimeout: true },
      {
        returnValue: true,
        appInfo: {
          id: overlayID,
          version: '0.0.0',
          defaultWindowType: 'overlay'
        }
      }
    ]) {
      window.override = override;
      await blocked(() => ThemeManager.selectInstalled(ribbon));
    }
    delete window.override;
    await ThemeManager.begin(ribbon);
    window.override = { returnValue: false };
    await blocked(() => ThemeManager.confirm());
    if (
      routes.some((r) => r.ribbon) ||
      calls.some((c) => c.params?.request === overlayID)
    )
      throw Error('Changed Home route without Overlay');
    delete window.override;
    await ThemeManager.selectInstalled(ribbon);
    if (ThemeManager.current().id !== ribbon.id)
      throw Error('Failed after repair');
  });
  assert.deepEqual(errors, []);
  console.log('Split web pair passed');
}
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    await check(browser);
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
