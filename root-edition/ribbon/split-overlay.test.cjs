const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');

test('Split overlay preloads silently, acknowledges a visible layout, and works without CARD', async (t) => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  t.after(() => browser.close());
  const page = await browser.newPage({
    viewport: { width: 1920, height: 1080 }
  });
  page.setDefaultTimeout(3000);
  const input = {
    ribbonToken: 'a'.repeat(32),
    ribbonLayout: {
      cards: Array.from({ length: 10 }, (_, i) => ['app.' + i, 'App ' + i]),
      showAddApp: true
    }
  };
  await page.route('http://split/**', (route) => {
    const name = path.basename(new URL(route.request().url()).pathname);
    if (name === 'apps.js')
      return route.fulfill({
        body: 'window.TV_APPS={apps:[]}'
      });
    return route.fulfill({
      path: name.startsWith('split-')
        ? path.join(__dirname, name)
        : path.resolve('launcher', name)
    });
  });
  await page.addInitScript((input) => {
    window.calls = [];
    window.closedCount = 0;
    window.close = () => window.closedCount++;
    window.webOSSystem = {
      launchParams: location.search
        ? ''
        : JSON.stringify({ ...input, ribbonPreload: true }),
      activate() {}
    };
    window.PalmServiceBridge = function () {
      this.call = (uri, body) => {
        calls.push(JSON.parse(body));
        this.onservicecallback(
          JSON.stringify(window.answers?.shift() || { returnValue: true })
        );
      };
    };
  }, input);
  await page.goto('http://split/split-overlay.html');
  assert.equal(await page.locator('.item').first().isVisible(), false);
  assert.deepEqual(await page.evaluate(() => calls), []);
  const relaunch = (p) =>
    page.evaluate(
      (detail) =>
        document.dispatchEvent(new CustomEvent('webOSRelaunch', { detail })),
      p
    );
  await relaunch({ ...input, ribbonToken: 'bad' });
  await relaunch(input);
  await page.waitForFunction(() => calls.length);
  assert.deepEqual(await page.evaluate(() => calls), [
    {
      id: 'click.cytv.root.home',
      params: { ribbonPainted: true, ribbonToken: input.ribbonToken }
    }
  ]);
  assert.equal(await page.locator('.item').count(), 9);
  assert.equal(
    await page
      .locator('.item')
      .last()
      .evaluate((el) => el.style.pointerEvents),
    'none'
  );
  await page.evaluate(() =>
    document.dispatchEvent(new WheelEvent('wheel', { deltaY: 10 }))
  );
  await relaunch({});
  assert.equal(
    await page.locator('.item.focused').getAttribute('data-ribbon-slot'),
    '1'
  );
  await page.keyboard.press('ArrowLeft');
  for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowRight');
  const refresh = () => relaunch({ ...input, ribbonUpdate: true });
  await page.keyboard.press('ArrowLeft');
  await refresh();
  assert.equal(
    await page.locator('.item.focused').getAttribute('data-ribbon-slot'),
    '6'
  );
  for (let i = 0; i < 3; i++) await page.keyboard.press('ArrowRight');
  await refresh();
  assert.equal(await page.locator('.item.focused .name').textContent(), '+');
  await page.keyboard.press('ArrowRight');
  for (const id of ['btnSettings', 'btnWifi']) {
    await page.keyboard.press('ArrowLeft');
    await refresh();
    assert.equal(await page.locator('#' + id + '.focused').count(), 1);
  }
  for (let i = 0; i < 10; i++) await page.keyboard.press('ArrowRight');
  await page.keyboard.down('Enter');
  await page.waitForFunction(() => calls.length === 2);
  await page.keyboard.up('Enter');
  assert.deepEqual(await page.evaluate(() => calls[1].params), {
    ribbonEdit: 'app.8',
    ribbonSlot: 7,
    ribbonToken: input.ribbonToken
  });
  await page.goto('http://split/split-overlay.html?direct');
  await page.keyboard.press('Enter');
  assert.deepEqual(await page.evaluate(() => calls), [{ id: 'app.0' }]);
  await relaunch({});
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('Enter');
  assert.deepEqual(await page.evaluate(() => calls[1].params), {
    ribbonSettings: true
  });
  await relaunch({});
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(() => closedCount), 3);
  await relaunch({});
  await page.evaluate(
    () => (window.answers = [{ returnValue: false }, { returnValue: false }])
  );
  await page.locator('#btnWifi').click();
  assert.deepEqual(await page.evaluate(() => calls.slice(-3)), [
    { id: 'com.webos.app.firstuse-overlay', params: { target: 'network' } },
    { id: 'com.palm.app.settings', params: { target: 'network' } },
    { id: 'com.palm.app.settings', params: {} }
  ]);
  await relaunch({});
  await page.evaluate(
    () => (window.answers = [{ returnValue: false, bridgeTimeout: true }])
  );
  await page.locator('#btnWifi').click();
  assert.equal(await page.evaluate(() => calls.length), 6);
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  assert.deepEqual(await page.evaluate(() => calls), [
    { id: 'click.cytv.root.home', params: { ribbonRestore: true } }
  ]);
  assert.equal(await page.locator('.item').count(), 0);
  await relaunch({ ...input, ribbonLayout: { cards: [], showAddApp: true } });
  await page.waitForFunction(() => calls.length === 2);
  assert.equal(await page.locator('.item').count(), 1);
});

test('40 distinct large icons survive paging and direct Home without a running CARD', async (t) => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  t.after(() => browser.close());
  const home = await browser.newPage();
  await home.goto('about:blank');
  await home.setContent('<main id="homeSurface"></main>');
  await home.addScriptTag({ path: path.join(__dirname, 'split-card.js') });
  const result = await home.evaluate(async () => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 192;
    const ctx = canvas.getContext('2d');
    const apps = Array.from({ length: 40 }, (_, i) => {
      const pixels = ctx.createImageData(192, 192);
      for (let j = 0; j < pixels.data.length; j += 65536)
        crypto.getRandomValues(pixels.data.subarray(j, j + 65536));
      ctx.putImageData(pixels, 0, 0);
      return { id: 'app.' + i, title: 'App ' + i, icon: canvas.toDataURL() };
    });
    window.RootLauncherRendered = true;
    window.webOSSystem = {};
    window.ThemeManager = { current: () => ({ id: 'builtin:ribbon' }) };
    return new Promise((resolve, reject) => {
      setTimeout(() => reject(Error('Missing artwork update')), 6000);
      let initial;
      window.installSplitCard(
        (uri, { params }, cb) => {
          cb({ returnValue: true });
          if (params.ribbonPreload) return;
          if (params.ribbonUpdate) return resolve({ initial, updated: params });
          initial = params;
          document.dispatchEvent(
            new CustomEvent('webOSRelaunch', {
              detail: { ribbonPainted: true, ribbonToken: params.ribbonToken }
            })
          );
        },
        () => window.splitSnapshot(apps, false, []),
        () => {},
        () => false,
        null,
        () => apps
      );
      document.dispatchEvent(new Event('ribbon-rendered'));
    });
  });
  const icons = result.updated.ribbonLayout.icons;
  assert.equal(icons.length, 40);
  assert.equal(new Set(icons.map((x) => x[1])).size, 40);
  assert.ok(icons.reduce((sum, x) => sum + x[1].length, 0) <= 96000);
  const page = await browser.newPage();
  await page.route('http://forty/**', (route) => {
    const name = path.basename(new URL(route.request().url()).pathname);
    if (!name.startsWith('split-')) return route.fulfill({ body: '' });
    return route.fulfill({ path: path.join(__dirname, name) });
  });
  await page.addInitScript((initial) => {
    window.webOSSystem = { launchParams: location.search ? '' : initial };
    window.calls = [];
    window.close = () => {};
    window.PalmServiceBridge = function () {
      this.call = (uri, body) => {
        calls.push(JSON.parse(body));
        this.onservicecallback('{"returnValue":true}');
      };
    };
  }, result.initial);
  await page.goto('http://forty/split-overlay.html');
  for (let i = 0; i < 11; i++) await page.keyboard.press('ArrowRight');
  await page.evaluate(
    (detail) =>
      document.dispatchEvent(new CustomEvent('webOSRelaunch', { detail })),
    result.updated
  );
  assert.equal(
    await page.locator('.item.focused .name').textContent(),
    'App 11'
  );
  await home.close();
  await page.goto('http://forty/split-overlay.html?direct');
  for (let i = 0; i < 40; i++) {
    if (i) await page.keyboard.press('ArrowRight');
    const current = page.locator('.item.focused');
    assert.equal(await current.locator('.name').textContent(), 'App ' + i);
    await current.locator('img').evaluate((img) => img.decode());
  }
  await page.keyboard.press('Enter');
  assert.deepEqual(await page.evaluate(() => calls), [{ id: 'app.39' }]);
});
