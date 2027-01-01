// Pass the unpacked application directories from a development pair.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const [cardDir, overlayDir, edition] = process.argv.slice(2);
const noRoot = edition === '--no-root';
async function check(browser) {
  const errors = [];
  async function load(dir, theme, params) {
    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 }
    });
    page.setDefaultTimeout(4000);
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== 'http://localhost') return route.abort();
      return route.fulfill({ path: path.join(dir, url.pathname) });
    });
    await page.addInitScript(
      ({ theme, params, noRoot }) => {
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
            calls.push(JSON.parse(b));
            if (uri === 'luna://click.cytv.home.renewal/setSplitRoute')
              routes.push(JSON.parse(b));
            setTimeout(
              () =>
                this.onservicecallback(JSON.stringify({ returnValue: true })),
              0
            );
          };
        };
      },
      { theme, params, noRoot }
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
  if (noRoot)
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
  await overlay.locator('#btnSettings').click();
  const edit = await overlay.evaluate(() =>
    calls.find((c) => c.params?.ribbonSettings)
  );
  await send(home, edit.params);
  await home.waitForFunction(() => RenewalPanel.isOpen());
  assert.equal(await home.locator('[data-root-ribbon-delegated]').count(), 0);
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
  const classic = await load(cardDir, null, {});
  await classic.waitForFunction(() => window.RootLauncherRendered);
  if (noRoot)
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
