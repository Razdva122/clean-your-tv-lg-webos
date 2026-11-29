// Offline EF950V symptom replay; synthetic app IDs and URIs, no TV connection.
// Build first: python scripts/tv_web_build.py --input launcher --output build/legacy-ui
// TV_WEB_DIR=build/legacy-ui node tests/ef950-navigation.cjs
// CPU throttling and missing APIs do not emulate the TV's GPU/WebKit engine.
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const appRoot = path.resolve(root, process.env.TV_WEB_DIR || 'build/legacy-ui');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('fs');
const { pathToFileURL } = require('url');
const assert = require('assert').strict;
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
    headless: true
  });
  try {
    for (const legacy of [false, true]) {
      const page = await browser.newPage({
        viewport: { width: 1920, height: 1080 }
      });
      const errors = [];
      page.on('pageerror', (e) => errors.push(e.message));
      const icon =
        'data:image/png;base64,' +
        fs
          .readFileSync(root + '/launcher/brand-v2-icon.png')
          .toString('base64');
      await page.route('**/config.js', (r) =>
        r.fulfill({
          body: 'window.CONFIG={columns:5,dockApps:[],hiddenApps:[]};'
        })
      );
      await page.route('**/apps.js', (r) =>
        r.fulfill({
          body:
            'window.TV_APPS=' +
            JSON.stringify({
              apps: Array.from({ length: 23 }, (_, i) => ({
                id: 'fixture.' + i,
                title: 'Fixture app ' + i,
                icon
              })),
              inputs: []
            }) +
            ';'
        })
      );
      await page.route(/^https?:/, (r) => r.abort());
      await page.addInitScript((legacy) => {
        if (legacy) {
          delete Array.prototype.findIndex;
          delete Object.assign;
        }
        window.PalmServiceBridge = function () {
          this.cancel = function () {};
          this.call = function () {
            setTimeout(
              () =>
                this.onservicecallback(
                  JSON.stringify({
                    returnValue: false,
                    errorCode: -1,
                    errorText: 'Service does not exist'
                  })
                ),
              0
            );
          };
        };
      }, legacy);
      if (legacy)
        await page.route('**/*.css', (r) =>
          r.fulfill({
            contentType: 'text/css',
            body: fs
              .readFileSync(new URL(r.request().url()), 'utf8')
              .replace(/\binset\s*:[^;}]+;?/g, '')
          })
        );
      const cdp = await page.context().newCDPSession(page);
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 6 });
      await page.goto(pathToFileURL(path.join(appRoot, 'index.html')).href);
      await page.waitForFunction(() => window.RootLauncherRendered === true);
      await page.waitForFunction(
        () => document.querySelectorAll('#tiles .item').length === 24
      );
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(1600);
      const timings = [];
      for (let i = 0; i < 40; i++) {
        const data = await page.evaluate(
          (code) =>
            new Promise((resolve) => {
              const before = performance.now();
              const prev = document
                .querySelector('#tiles .focused')
                .getAttribute('aria-label');
              document.dispatchEvent(
                new KeyboardEvent('keydown', {
                  keyCode: code,
                  which: code,
                  bubbles: true,
                  cancelable: true
                })
              );
              const next = document
                .querySelector('#tiles .focused')
                .getAttribute('aria-label');
              const handlerMs = performance.now() - before;
              requestAnimationFrame(() =>
                requestAnimationFrame(() =>
                  resolve({
                    prev,
                    next,
                    handlerMs,
                    frameMs: performance.now() - before
                  })
                )
              );
            }),
          i % 8 < 4 ? 39 : 37
        );
        assert.notEqual(
          data.prev,
          data.next,
          'each direction updates focus synchronously'
        );
        timings.push(data);
        await page.waitForTimeout(100);
      }
      assert.deepEqual(errors, []);
      console.log(
        JSON.stringify({
          legacy,
          apps: 23,
          cpuThrottle: 6,
          samples: 40,
          maxHandlerMs: Math.max(...timings.map((t) => t.handlerMs)),
          maxTwoFramesMs: Math.max(...timings.map((t) => t.frameMs)),
          errors
        })
      );
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
