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
        body: 'window.TV_APPS={apps:[{id:"fallback",title:"Fallback"}]}'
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
        this.onservicecallback('{"returnValue":true}');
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
  await page.keyboard.press('ArrowRight');
  await relaunch({});
  assert.equal(
    await page.locator('.item.focused').getAttribute('data-ribbon-slot'),
    '1'
  );
  await page.keyboard.press('ArrowLeft');
  for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowRight');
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
});
