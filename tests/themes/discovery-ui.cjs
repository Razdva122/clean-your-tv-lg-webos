'use strict';
const { assert, fs, path, chromium, stage } = require('./browser.cjs'),
  http = require('http');
const builtinCount =
  1 +
  JSON.parse(fs.readFileSync(path.resolve('launcher/builtin-themes.json')))
    .themes.length;
const registry =
  require('../../scripts/check-theme-submissions.cjs').loadRegistry();
function packageFor(entry) {
  const envelope = {
    schemaVersion: 1,
    descriptor: fs
      .readFileSync(path.resolve('showcase', entry.base, 'cytv-theme.json'))
      .toString('base64'),
    files: {}
  };
  for (const f of entry.files.filter((f) => f !== 'cytv-theme.json'))
    envelope.files[f] = fs
      .readFileSync(path.resolve('showcase', entry.base, f))
      .toString('base64');
  return envelope;
}

async function checkUpdates(page) {
  const upstream = 'github:invrnt/tv-themes:minimal',
    fork = 'github:razdva122/tv-themes:minimal',
    original = registry.find((e) => e.record.id === upstream),
    previous = packageFor(original),
    catalog = JSON.parse(fs.readFileSync('launcher/theme-catalog.json')),
    listing = catalog.themes.find((e) => e.id === upstream),
    base = new URL('.', listing.url).href,
    card = page.locator(
      '.theme-catalog-card[data-theme-id="' + upstream + '"]'
    ),
    choice = (id) => page.locator('.theme-choice[data-theme-id="' + id + '"]');
  // Use a previous version without depending on Git history in a shallow checkout.
  previous.descriptor = Buffer.from(
    JSON.stringify({ ...original.manifest, themeVersion: '1.0.1' })
  ).toString('base64');
  assert(!catalog.themes.some((e) => e.id === fork));
  catalog.themes = [listing];
  await page.route('**/theme-catalog.json', (route) =>
    route.fulfill({ json: catalog })
  );
  await page.route(base + '**', (route) => {
    const file = route.request().url().slice(base.length);
    return original.files.includes(file)
      ? route.fulfill({
          body: fs.readFileSync(path.resolve('showcase', original.base, file))
        })
      : route.abort();
  });
  await page.evaluate(
    (pkg) => ThemeManager.installEnvelope(pkg),
    packageFor(registry.find((e) => e.record.id === fork))
  );
  await page.locator('#btnSettings').click();
  await page.locator('[data-category=themes]').click();
  await page.locator('#themeCatalog').click();
  await card.waitFor();
  assert.doesNotMatch(
    await card.innerText(),
    /→/,
    'a fork is a separate install'
  );
  await page.keyboard.press('Escape');
  const oldDigest = await page.evaluate(async (pkg) => {
    const item = await ThemeManager.installEnvelope(pkg);
    await ThemeManager.selectInstalled(item);
    return item.digest;
  }, previous);
  await page.locator('#themeCatalog').click();
  await page.locator('#themeCatalogRefresh').waitFor();
  assert.equal(
    await card.count(),
    1,
    'an installed older version must not hide an update'
  );
  assert((await card.innerText()).includes('1.0.1 → ' + listing.version));
  assert.match(await card.innerText(), /Original · @invrnt/);
  await card.click();
  assert.match(
    await page.locator('#homeThemePanel h2').innerText(),
    /Original · @invrnt/
  );
  await page.locator('#themeDownload').click();
  await page.locator('#themeTry').waitFor();
  assert.equal(
    await page.evaluate(() => ThemeManager.current().digest),
    oldDigest
  );
  await page.locator('#themeTry').click();
  await page.locator('#themeKeep').click();
  await choice(fork).waitFor();
  assert.equal(await choice(upstream).count(), 2);
  assert(
    await page
      .locator('.theme-option')
      .filter({ has: choice(upstream) })
      .evaluateAll((rows) =>
        rows.every((row) => row.scrollWidth <= row.clientWidth + 1)
      ),
    'source and version fit inside the installed cards'
  );
  assert.equal(
    await page.evaluate(() => ThemeManager.current().digest),
    listing.digest
  );
  assert.match(await choice(fork).innerText(), /Fork · @razdva122/);
  await choice(fork).click();
  await page.waitForFunction((id) => ThemeManager.current().id === id, fork);
  assert.match(
    await choice(fork).getAttribute('aria-label'),
    /Fork · @razdva122.*Selected/
  );
  for (const label of await choice(upstream).allInnerTexts())
    assert.match(label, /Original · @invrnt/);
  await page.locator('#themeCatalog').click();
  await page.locator('#themeCatalogRefresh').waitFor();
  assert.equal(
    await card.count(),
    0,
    'an inactive current version still counts'
  );
  listing.digest = 'b'.repeat(64);
  await page.locator('#themeCatalogRefresh').click();
  await page.locator('#themeCatalogRefresh').waitFor();
  assert.equal(
    await card.count(),
    0,
    'a changed digest alone is not an update'
  );
  listing.version = '1.0.0';
  await page.locator('#themeCatalogRefresh').click();
  await page.locator('#themeCatalogRefresh').waitFor();
  assert.equal(
    await card.count(),
    0,
    'a stale catalogue cannot offer a downgrade'
  );
  await page.keyboard.press('Escape');
  await page
    .locator('.theme-option')
    .filter({ has: choice(fork) })
    .locator('.theme-remove')
    .click();
  assert.match(
    await page.locator('#homeThemePanel').innerText(),
    /Fork · @razdva122/
  );
  await page.locator('#themeRemoveConfirm').click();
  await choice(upstream).first().waitFor();
  assert.equal(await choice(fork).count(), 0);
  assert.equal(await choice(upstream).count(), 2);
}

(async () => {
  const site = stage(),
    entry = registry.find(
      (e) => e.record.id === 'github:razdva122/clean-your-tv-lg-webos:alpine'
    ),
    base = entry.record.descriptorUrl.slice(
      0,
      entry.record.descriptorUrl.lastIndexOf('/') + 1
    ),
    envelope = packageFor(entry);
  // This lifecycle scenario intentionally contains one external choice (Alpine).
  // Keep its navigation/removal assertions independent of new reviewed listings.
  for (const edition of ['launcher', 'root-launcher']) {
    const file = path.join(site, edition, 'theme-catalog.json'),
      catalog = JSON.parse(fs.readFileSync(file));
    catalog.themes = catalog.themes.filter(
      (e) => e.builtin || e.title === 'Classic' || e.id === entry.record.id
    );
    fs.writeFileSync(file, JSON.stringify(catalog));
  }
  const server = http.createServer((req, res) => {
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
        : file.endsWith('.css')
          ? 'text/css'
          : file.endsWith('.json')
            ? 'application/json'
            : file.endsWith('.png')
              ? 'image/png'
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
      const context = await browser.newContext({
          viewport: { width: 1920, height: 1080 },
          locale: 'en-US'
        }),
        page = await context.newPage(),
        errors = [];
      page.setDefaultTimeout(10000);
      page.on('pageerror', (e) => errors.push(e.message));
      let refreshCatalog = false;
      const catalogCommit = 'a'.repeat(40),
        catalogBase =
          'https://raw.githubusercontent.com/Razdva122/clean-your-tv-lg-webos/' +
          catalogCommit +
          '/launcher/';
      await context.route(
        'https://api.github.com/repos/Razdva122/clean-your-tv-lg-webos/git/ref/heads/main',
        (route) =>
          route.fulfill({
            json: {
              ref: 'refs/heads/main',
              object: { sha: catalogCommit, type: 'commit' }
            }
          })
      );
      await context.route('https://raw.githubusercontent.com/**', (route) => {
        const url = route.request().url();
        if (url === catalogBase + 'theme-catalog.json') {
          const catalog = JSON.parse(
            fs.readFileSync(path.join(site, 'launcher', 'theme-catalog.json'))
          );
          if (refreshCatalog)
            catalog.themes.find((e) => e.title === 'Alpine').title =
              'Alpine refreshed';
          return route.fulfill({ json: catalog });
        }
        if (url.startsWith(catalogBase)) {
          const file = path.resolve(
            site,
            'launcher',
            url.slice(catalogBase.length)
          );
          return fs.existsSync(file)
            ? route.fulfill({ body: fs.readFileSync(file) })
            : route.abort();
        }
        const name = route.request().url().slice(base.length);
        return entry.files.includes(name)
          ? route.fulfill({
              body: fs.readFileSync(path.resolve('showcase', entry.base, name))
            })
          : route.abort();
      });
      await page.goto(
        'http://127.0.0.1:' +
          server.address().port +
          '/' +
          edition +
          '/index.html'
      );
      await page.locator('#tiles .focused').waitFor();
      await page.evaluate(() => ThemeManager.start());
      await page.evaluate(() => {
        window.CYTV_BROWSER_PREVIEW = false;
      });
      await page.locator('#btnSettings').click();
      await page.locator('[data-category=themes]').click();
      await page.locator('[data-category=themes]').click();
      await page.locator('.theme-option img').first().waitFor();
      if (process.env.THEME_DISCOVERY_SCREENSHOTS) {
        fs.mkdirSync(process.env.THEME_DISCOVERY_SCREENSHOTS, {
          recursive: true
        });
        for (const height of [1080, 720]) {
          await page.setViewportSize({
            width: height === 1080 ? 1920 : 1280,
            height
          });
          await page.waitForTimeout(150);
          await page.screenshot({
            path: path.join(
              process.env.THEME_DISCOVERY_SCREENSHOTS,
              edition + '-appearance-' + height + '.png'
            )
          });
        }
        await page.setViewportSize({ width: 1920, height: 1080 });
      }
      await page.locator('.theme-choice').first().focus();
      await page.keyboard.press('ArrowRight');
      assert.match(
        await page.locator(':focus').innerText(),
        /Liquid Glass/,
        'Right moves to the neighbouring theme'
      );
      await page.keyboard.press('ArrowLeft');
      assert.match(await page.locator(':focus').innerText(), /Classic/);
      await page.locator('#themeAdd').click();
      assert(await page.locator('#themeAddUrl').isVisible());
      await page.keyboard.press('Escape');
      await page.locator('#themeCatalog').click();
      await page.locator('.theme-catalog-card').first().waitFor();
      assert.equal(await page.locator('.theme-catalog-card').count(), 1);
      if (process.env.THEME_DISCOVERY_SCREENSHOTS) {
        fs.mkdirSync(process.env.THEME_DISCOVERY_SCREENSHOTS, {
          recursive: true
        });
        for (const height of [1080, 720]) {
          await page.setViewportSize({
            width: height === 1080 ? 1920 : 1280,
            height
          });
          await page.waitForTimeout(150);
          await page.screenshot({
            path: path.join(
              process.env.THEME_DISCOVERY_SCREENSHOTS,
              edition + '-showcase-' + height + '.png'
            )
          });
        }
        await page.setViewportSize({ width: 1920, height: 1080 });
      }
      assert.equal(
        await page
          .locator('.theme-catalog-card img')
          .evaluateAll((images) =>
            images.every((i) => i.complete && i.naturalWidth > 0)
          ),
        true
      );
      await page.evaluate(() => (window.catalogNoReload = true));
      refreshCatalog = true;
      await page.locator('#themeCatalogRefresh').click();
      await page
        .locator('.theme-catalog-card')
        .filter({ hasText: 'Alpine refreshed' })
        .waitFor();
      assert.equal(
        await page.evaluate(() => window.catalogNoReload),
        true,
        'refresh does not reload Home'
      );
      assert.equal(
        await page.evaluate(() => ThemeManager.current().id),
        'builtin:classic',
        'refresh preserves selected appearance'
      );
      refreshCatalog = false;
      await page.locator('#themeCatalogRefresh').click();
      await page.waitForFunction(
        () =>
          document.querySelector('.theme-catalog-card strong') &&
          document.querySelector('.theme-catalog-card strong').textContent ===
            'Alpine'
      );
      await page.locator('.theme-catalog-card').first().focus();
      await page.keyboard.press('ArrowDown');
      assert.equal(await page.locator(':focus').innerText(), 'Back');
      await page.keyboard.press('Shift+Tab');
      assert.equal(await page.locator(':focus').innerText(), 'Refresh');
      await page.keyboard.press('Shift+Tab');
      assert.match(await page.locator(':focus').innerText(), /Alpine/);
      await page
        .locator('.theme-catalog-card')
        .filter({ hasText: 'Alpine' })
        .click();
      await page.locator('#themeDownload').click();
      await page.locator('#themeTry').waitFor();
      assert.equal(
        await page.evaluate(() => ThemeManager.current().id),
        'builtin:classic',
        'download alone never applies'
      );
      await page.locator('#themeTry').click();
      await page.locator('#themeKeep').click();
      await page.locator('#themeCatalog').click();
      await page.locator('#themeCatalogRefresh').waitFor();
      assert.equal(
        await page.locator('.theme-catalog-card').count(),
        0,
        'installed themes including built-ins are hidden'
      );
      await page.locator('#themeCatalogRefresh').click();
      await page.locator('#themeCatalogRefresh').waitFor();
      assert.equal(
        await page.locator('.theme-catalog-card').count(),
        0,
        'refresh keeps installed themes hidden'
      );
      await page.keyboard.press('Escape');
      await page
        .locator('.theme-choice[data-theme-id="builtin:classic"]')
        .click();
      await page.waitForFunction(
        () => ThemeManager.current().id === 'builtin:classic'
      );
      await page
        .locator('.theme-option')
        .filter({ hasText: 'Alpine' })
        .getByRole('button', { name: 'Remove', exact: true })
        .click();
      await page.locator('#themeRemoveConfirm').click();
      await page.waitForFunction(
        (count) => document.querySelectorAll('.theme-option').length === count,
        builtinCount
      );
      await page.locator('#themeCatalog').click();
      await page
        .locator('.theme-catalog-card')
        .filter({ hasText: 'Alpine' })
        .waitFor();
      assert.equal(
        await page.locator('.theme-catalog-card').count(),
        1,
        'removed theme returns to showcase'
      );
      await page.keyboard.press('Escape');
      await page.evaluate((env) => ThemeManager.installEnvelope(env), envelope);
      await page.locator('[data-category=language]').click();
      await page.locator('[data-category=themes]').click();
      await page
        .locator('.theme-option')
        .filter({ hasText: 'Alpine' })
        .locator('.theme-choice')
        .click();
      await page.waitForFunction((id) => {
        var panel = document.querySelector('#homeThemePanel.theme-inline'),
          add = document.getElementById('themeAdd');
        return (
          panel &&
          add &&
          !add.disabled &&
          ThemeManager.current().id === id &&
          !ThemeManager.current().trial &&
          localStorage.getItem(ThemeManager.trialKey) === null &&
          JSON.parse(localStorage.getItem(ThemeManager.choiceKey)).id === id
        );
      }, entry.record.id);
      assert.equal(
        await page.locator('#themeKeep').count(),
        0,
        'received installed theme applies without timer'
      );
      await page.reload();
      await page.locator('#tiles .focused').waitFor();
      await page.evaluate(() => ThemeManager.start());
      assert.equal(
        await page.evaluate(() => ThemeManager.current().id),
        entry.record.id
      );
      await checkUpdates(page);
      await page.reload();
      await page.locator('#tiles .focused').waitFor();
      await page.evaluate(() => ThemeManager.start());
      await page.evaluate(() => {
        ThemeManager.catalog = function () {
          const layout =
            'loading' in document.createElement('img') ? 'native' : 'eager';
          return Promise.resolve(
            Array.from({ length: 36 }, (_, i) => ({
              id: 'github:example/themes:sample-' + i,
              title: 'Sample ' + i,
              version: '1.0.0',
              preview:
                'theme-catalog/classic-preview.png?sample=' +
                i +
                '&layout=' +
                layout
            }))
          );
        };
      });
      const previewRequests = [];
      page.on('request', (request) => {
        if (request.url().includes('classic-preview.png?sample='))
          previewRequests.push(request.url());
      });
      await page.locator('#btnSettings').click();
      await page.locator('[data-category=themes]').click();
      await page.locator('#themeCatalog').click();
      await page.waitForFunction(
        () => document.querySelectorAll('.theme-catalog-card').length === 36
      );
      const previews = page.locator('.theme-catalog-card img');
      await page.waitForFunction(() => {
        const image = document.querySelector('.theme-catalog-card img');
        return image.complete && image.naturalWidth > 0;
      });
      assert.equal(await previews.first().getAttribute('loading'), null);
      assert.equal(await previews.last().getAttribute('loading'), 'lazy');
      assert(
        !previewRequests.some((url) =>
          url.includes('?sample=35&layout=native')
        ),
        'initial showcase leaves a distant preview unfetched'
      );
      await page.locator('.theme-catalog-card').first().focus();
      await page.keyboard.press('ArrowDown');
      assert.match(
        await page.locator(':focus').innerText(),
        /Sample 2/,
        'Down follows the visible two-column showcase'
      );
      await page.keyboard.press('ArrowUp');
      assert.match(await page.locator(':focus').innerText(), /Sample 0/);
      await page.keyboard.press('ArrowRight');
      await page.keyboard.press('ArrowDown');
      assert.match(await page.locator(':focus').innerText(), /Sample 3/);
      for (let i = 3; i < 35; i += 2) await page.keyboard.press('ArrowDown');
      assert.match(await page.locator(':focus').innerText(), /Sample 35/);
      await page.waitForFunction(() => {
        const image = document.querySelector(
          '.theme-catalog-card:last-child img'
        );
        return image.complete && image.naturalWidth > 0;
      });
      assert(
        previewRequests.some((url) => url.includes('?sample=35&layout=native'))
      );

      await page.evaluate(() => {
        delete HTMLImageElement.prototype.loading;
      });
      await page.locator('#themeCatalogRefresh').click();
      await page.waitForFunction(() => {
        const image = document.querySelector(
          '.theme-catalog-card:last-child img'
        );
        return (
          image &&
          image.src.includes('layout=eager') &&
          image.complete &&
          image.naturalWidth > 0
        );
      });
      assert.equal(await previews.last().getAttribute('loading'), null);
      assert.deepEqual(errors, []);
      console.log(
        'PASS catalogue navigation, download/preview, received package import and offline persistence: ' +
          edition
      );
      await context.close();
    }
  } finally {
    await browser.close();
    await new Promise((r) => server.close(r));
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
