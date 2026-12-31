// Only use reviewed project scripts. No network, GitHub account or submission.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
async function run() {
  const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
  const browser = await chromium.launch();
  try {
    const results = [];
    for (const { scripts, root, info } of cases) {
      const page = await browser.newPage({ offline: true });
      page.setDefaultTimeout(5000);
      await page.setContent(
        '<main><div><header class="settings-heading"></header><footer class="settings-footer"></footer></div></main>'
      );
      for (const content of scripts) await page.addScriptTag({ content });
      await page.evaluate(
        ({ root, info }) => {
          const panel = document.querySelector('main');
          panel.classList.toggle('root-settings', root);
          window.calls = [];
          window.HomeAppControls = {
            reportInfo: async () => ({
              ...info,
              serial: 'PRIVATE',
              apps: ['PRIVATE'],
              address: 'PRIVATE'
            }),
            launch: (...params) => window.calls.push(params)
          };
          window.HomeI18n = { language: () => 'ru', t: (s) => s };
          window.ThemeManager = {
            current: () => ({ title: 'Classic', id: 'builtin:classic' })
          };
          window.HomeWallpaperPanel = {
            activate() {},
            loadQr: async () => window.WallpaperQR
          };
          window.SettingsCategories.attach(panel, panel.firstChild, [
            { id: 'advanced', label: 'Advanced', elements: [] }
          ]);
        },
        { root, info }
      );
      await page.locator('#settings-tab-report').click();
      const pane = page.locator('#settings-pane-report');
      const qr = await pane
        .locator('canvas')
        .evaluate((canvas) => canvas.toDataURL());
      await pane.locator('button').click();
      const calls = await page.evaluate(() => window.calls);
      assert.equal(calls.length, 1);
      const [[app, label, params]] = calls;
      assert.equal(app, 'com.webos.app.browser');
      assert.equal(label, 'GitHub');
      assert.deepEqual(Object.keys(params), ['target']);
      results.push({ url: params.target, png: qr.split(',')[1] });
      await page.close();
    }
    process.stdout.write(JSON.stringify(results));
  } finally {
    await browser.close();
  }
}
run().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
