'use strict';
const { assert, chromium, stage, open, fs, path } = require('./browser.cjs');

(async () => {
  const site = stage('app-inventory-refresh');
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    for (const edition of ['launcher', 'root-launcher']) {
      const context = await browser.newContext();
      const { page, errors } = await open(context, site, edition);
      await page.clock.install({ time: new Date('2026-10-28T12:00:00Z') });
      await page.reload();
      await page.waitForFunction(
        () => window.RootLauncherRendered === true,
        null,
        { timeout: 5000 }
      );
      await page.waitForTimeout(150);
      const tiles = page.locator('#tiles .item[data-app-id]');
      const apps = await tiles.evaluateAll((items) =>
        items.map((item) => ({
          id: item.dataset.appId,
          title: item.querySelector('.ctv-label').textContent
        }))
      );
      assert(apps.length > 1);
      const removed = apps.pop().id;
      await page.evaluate(
        ({ apps, edition }) => {
          window.inventoryReads = 0;
          window.pollTokens = [];
          const token = 'c'.repeat(64);
          AppLibrary.installed = function (done, priorityIds, knownToken) {
            pollTokens.push(knownToken || null);
            inventoryReads++;
            window.deliverInventory = () =>
              knownToken === token
                ? done(null, undefined, token)
                : done(
                    apps,
                    apps.map((app) => app.id),
                    edition === 'root-launcher' ? token : undefined
                  );
          };
          Object.defineProperty(document, 'hidden', {
            configurable: true,
            value: true
          });
        },
        { apps, edition }
      );
      await page.clock.fastForward(61000);
      assert.equal(await page.evaluate(() => inventoryReads), 0);
      await page.evaluate(() => {
        delete document.hidden;
        window.dispatchEvent(new Event('focus'));
      });
      await page.clock.fastForward(61000);
      await page.clock.fastForward(61000);
      assert.equal(await page.evaluate(() => inventoryReads), 1, edition);
      await page.evaluate(() => deliverInventory());
      assert.equal(
        await tiles.evaluateAll(
          (items, removed) =>
            items.some((item) => item.dataset.appId === removed),
          removed
        ),
        false
      );
      assert.equal(
        await page.locator('#tiles .focused').getAttribute('data-app-id'),
        apps[0].id
      );
      await page.evaluate(() => {
        window.originalTile = document.querySelector('#tiles .focused');
      });
      await page.clock.fastForward(61000);
      assert.equal(await page.evaluate(() => inventoryReads), 2);
      assert.deepEqual(await page.evaluate(() => pollTokens), [
        null,
        edition === 'root-launcher' ? 'c'.repeat(64) : null
      ]);
      await page.evaluate(() => deliverInventory());
      assert.equal(
        await page.evaluate(
          () => document.querySelector('#tiles .focused') === originalTile
        ),
        true,
        'an unchanged catalog does not remount tiles'
      );
      // Open Add while the original startup lookup is still outstanding.
      const source = fs.readFileSync(
        path.join(site, edition, 'app-library.js'),
        'utf8'
      );
      await page.route('**/app-library.js', (route) =>
        route.fulfill({
          contentType: 'application/javascript',
          body:
            source +
            '\nwindow.replies=[];AppLibrary.installed=function(done){replies.push(done);};'
        })
      );
      await page.reload();
      await page.waitForFunction(
        () => window.RootLauncherRendered && replies.length === 1
      );
      await page.locator('.add-app').evaluate((el) => el.click());
      const added = {
        id: 'preview.new',
        title: 'New application',
        icon: 'icon.png'
      };
      const fresh = [...apps, added];
      await page.evaluate(
        (rows) =>
          replies[1](
            rows,
            rows.map((app) => app.id)
          ),
        fresh
      );
      await page.locator('.app-choice[data-app-id="preview.new"]').click();
      await page.evaluate(
        (rows) =>
          replies[0](
            rows,
            rows.map((app) => app.id)
          ),
        apps
      );
      const hasAdded = () =>
        page.evaluate(() =>
          JSON.parse(localStorage.getItem('tvhome.layout')).ids.includes(
            'preview.new'
          )
        );
      assert(
        await hasAdded(),
        'late startup response cannot delete a new selection'
      );
      await page.reload();
      await page.waitForFunction(
        () => window.RootLauncherRendered && replies.length === 1
      );
      await page.evaluate(
        (rows) =>
          replies[0](
            rows,
            rows.map((app) => app.id)
          ),
        fresh
      );
      assert(await hasAdded(), 'selection persists after restart');
      assert.deepEqual(errors, []);
      await context.close();
    }
    console.log(
      'PASS foreground catalog refresh, coalescing and confirmed removal in both editions'
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
