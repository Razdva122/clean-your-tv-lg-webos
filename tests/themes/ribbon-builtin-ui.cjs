'use strict';
// Packaged themes are available and persistent with every remote request blocked.
const { assert, fs, path, chromium, stage } = require('./browser.cjs'),
  http = require('node:http');
(async () => {
  const site = stage(),
    server = http.createServer((req, res) => {
      const file = path.resolve(
        site,
        '.' + new URL(req.url, 'http://localhost').pathname
      );
      if (!file.startsWith(site + path.sep) || !fs.existsSync(file))
        return res.writeHead(404).end();
      res.setHeader(
        'Content-Type',
        file.endsWith('.js')
          ? 'application/javascript'
          : file.endsWith('.json')
            ? 'application/json'
            : file.endsWith('.css')
              ? 'text/css'
              : file.endsWith('.png')
                ? 'image/png'
                : file.endsWith('.jpg')
                  ? 'image/jpeg'
                  : file.endsWith('.svg')
                    ? 'image/svg+xml'
                    : 'text/html'
      );
      res.end(fs.readFileSync(file));
    });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    for (const edition of ['launcher', 'root-launcher']) {
      const page = await browser.newPage({
          viewport: { width: 1920, height: 1080 },
          locale: 'en-US'
        }),
        errors = [];
      page.setDefaultTimeout(10000);
      page.on('pageerror', (e) => errors.push(e.message));
      await page.addInitScript(() => {
        const getImageData = CanvasRenderingContext2D.prototype.getImageData;
        window.fullSizeIconReads = 0;
        CanvasRenderingContext2D.prototype.getImageData = function () {
          if (this.canvas.width * this.canvas.height > 144)
            window.fullSizeIconReads++;
          return getImageData.apply(this, arguments);
        };
      });
      let remote = 0;
      await page.route(/^https?:\/\/(?!127\.0\.0\.1:)/, (route) => {
        remote++;
        return route.abort();
      });
      await page.route('**/config.js', (route) =>
        route.fulfill({
          body:
            'window.CONFIG=' +
            JSON.stringify({
              columns: 5,
              dockApps: [],
              hiddenApps: ['com.webos.app.browser'],
              liveTvApp: 'preview.live'
            }) +
            ';'
        })
      );
      const inventory = JSON.parse(
        fs.readFileSync(path.resolve('preview/reference-apps/inventory.json'))
      );
      inventory.referenceApps = true;
      inventory.inputs = [{ label: 'HDMI 1', appId: 'preview.hdmi1' }];
      await page.route('**/apps.js', (route) =>
        route.fulfill({
          body: 'window.TV_APPS=' + JSON.stringify(inventory) + ';'
        })
      );
      await page.goto(
        'http://127.0.0.1:' +
          server.address().port +
          '/' +
          edition +
          '/index.html'
      );
      await page.locator('#tiles .focused').waitFor();
      await page.evaluate(() => document.fonts.ready);
      await page.addStyleTag({
        content: '*{transition:none!important;animation:none!important;}'
      });
      try {
        const settings = async () => {
          await page.locator('#btnSettings').click();
          await page.locator('[data-category=themes]').click();
          await page.locator('[data-theme-id="builtin:ribbon"]').waitFor();
        };
        await page.evaluate(() => HomeLayoutState.setColumns(4));
        await settings();
        const ribbon = page
          .locator('.theme-option')
          .filter({ has: page.locator('[data-theme-id="builtin:ribbon"]') });
        assert.equal(
          await ribbon.locator('.theme-remove').count(),
          0,
          'packaged Ribbon has no remove action'
        );
        const metadata = JSON.parse(
          fs.readFileSync(path.join(site, edition, 'theme-catalog.json'))
        ).themes.find((item) => item.id === 'builtin:ribbon');
        assert.equal(
          metadata.builtin,
          true,
          'the packaged catalog identifies Ribbon as built-in'
        );
        assert.equal(
          await ribbon.evaluate((row) => row.themeItem.builtin),
          true,
          'the installed choice retains built-in identity'
        );
        assert(
          Number.isInteger(metadata.packageSize) && metadata.packageSize > 0,
          'the packaged catalog supplies the theme size'
        );
        assert.equal(
          await ribbon.locator('.theme-choice > small').textContent(),
          (metadata.packageSize / 1000000).toFixed(1) + ' MB',
          'installed metadata shows the packaged theme size'
        );
        await ribbon.locator('.theme-choice').focus();
        const choice = await ribbon.locator('.theme-choice').boundingBox();
        assert(
          choice.x >= 0 && choice.x + choice.width <= 1920,
          'remote focus reveals the packaged Ribbon choice in the installed lane'
        );
        await ribbon.locator('img').waitFor();
        await ribbon.locator('img').evaluate((img) =>
          img.complete
            ? Promise.resolve()
            : new Promise((resolve) => {
                img.onload = resolve;
                img.onerror = resolve;
              })
        );
        assert(
          await ribbon.locator('img').evaluate((img) => img.naturalWidth > 0),
          'built-in preview loads from packaged registry catalog path'
        );
        await ribbon.locator('.theme-choice').click();
        await page.waitForFunction(
          () =>
            ThemeManager.current().id === 'builtin:ribbon' &&
            !ThemeManager.current().trial
        );
        assert.equal(
          await page.locator('#themeKeep').count(),
          0,
          'installed built-in applies immediately without a trial'
        );
        await page
          .getByRole('button', { name: 'Back to Home', exact: true })
          .click();
        await page.locator('#homeThemePanel').waitFor({ state: 'hidden' });
        assert.equal(await page.locator('#timeRow').isVisible(), false);
        assert.equal(await page.locator('#hero').isVisible(), false);
        assert.equal(
          await page.evaluate(() => HomeLayoutState.state().columns),
          8
        );
        const controls = await page
          .locator('#topButtons .pill')
          .evaluateAll((ns) =>
            ns.map((n) => n.getBoundingClientRect().toJSON())
          );
        assert(
          controls.every(
            (b) =>
              b.left >= 0 && b.top >= 0 && b.right <= 1920 && b.bottom <= 1080
          ),
          'compact controls stay onscreen'
        );
        await page.locator('#btnInputs').click();
        const input = await page.locator('#inputsPanel').boundingBox();
        assert(
          input.y >= 0 && input.y + input.height <= 1080,
          'packaged Ribbon inputs remain accessible'
        );
        await page.keyboard.press('Escape');
        await page.reload();
        await page.locator('#tiles .focused').waitFor();
        await page.evaluate(() => ThemeManager.start());
        assert.equal(
          await page.evaluate(() => ThemeManager.current().id),
          'builtin:ribbon',
          'Ribbon survives an offline reload'
        );
        await page.waitForFunction(() => {
          const icon = document.querySelector('#tiles .focused img');
          return icon && icon.naturalWidth > 0;
        });
        assert.equal(await page.evaluate(() => window.fullSizeIconReads), 0);
        const unloadedIcon = page.locator('#tiles img:not([src])').first();
        await unloadedIcon.waitFor({ state: 'attached' });
        const tileId = await unloadedIcon.evaluate((image) =>
          image.closest('[data-app-id]').getAttribute('data-app-id')
        );
        for (let i = 0; i < 9; i++) await page.keyboard.press('ArrowRight');
        await page
          .locator('#tiles [data-app-id="' + tileId + '"] img[src]')
          .waitFor({ state: 'attached' });
        assert.equal(
          remote,
          0,
          'packaged application and reload require no internet'
        );
        await page.screenshot({
          path: path.resolve('build/ribbon-builtin-' + edition + '.png'),
          animations: 'disabled'
        });
        await settings();
        assert.equal(
          await page.locator('#ctv-theme-style').evaluate((n) => n.disabled),
          true,
          'trusted settings suspend packaged appearance'
        );
        await page.setViewportSize({ width: 1280, height: 720 });
        for (const control of await page
          .locator('#homeThemePanel button:visible:not(:disabled)')
          .all()) {
          await control.focus();
          const box = await control.boundingBox();
          assert(
            box.x >= 0 &&
              box.y >= 0 &&
              box.x + box.width <= 1280.1 &&
              box.y + box.height <= 720.1,
            'settings controls remain reachable with four installed themes at 720p'
          );
        }
        await page.setViewportSize({ width: 1920, height: 1080 });
        await page.locator('#themeCatalog').click();
        await page.locator('#themeCatalogRefresh').waitFor();
        assert.equal(
          await page
            .locator('.theme-catalog-card[data-theme-id^="builtin:"]')
            .count(),
          0,
          'installed built-ins do not leak into Showcase'
        );
        await page.keyboard.press('Escape');
        await page.locator('[data-theme-id="builtin:classic"]').click();
        await page.waitForFunction(
          () => ThemeManager.current().id === 'builtin:classic'
        );
        await page
          .getByRole('button', { name: 'Back to Home', exact: true })
          .click();
        await page.locator('#homeThemePanel').waitFor({ state: 'hidden' });
        assert.equal(
          await page.evaluate(() => HomeLayoutState.state().columns),
          4,
          'Classic restores the saved column preference'
        );
        assert.equal(
          await page.evaluate(() => HomeLayoutState.state().override),
          4
        );
        assert.equal(
          await page.locator('#homeSurface').getAttribute('data-ribbon'),
          null
        );
        assert.equal(await page.locator('#timeRow').isVisible(), true);
        assert.deepEqual(errors, []);
        console.log(
          'PASS packaged Ribbon offline picker, persistence, controls, reset: ' +
            edition
        );
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
    await new Promise((r) => server.close(r));
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
