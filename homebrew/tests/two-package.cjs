'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');
const root = path.resolve(process.argv[2]);
const seen = [];
const server = http.createServer((req, res) => {
  if (req.url === '/screensaver') {
    let data = '';
    req.on('data', (chunk) => (data += chunk));
    req.on('end', () => {
      seen.push(JSON.parse(data));
      res.setHeader('Content-Type', 'application/json');
      res.end(JSON.stringify({ close: false, content: { mode: 'clock' } }));
    });
    return;
  }
  const file = path.resolve(root, '.' + req.url.split('?')[0]);
  if (
    !file.startsWith(root + path.sep) ||
    !fs.existsSync(file) ||
    !fs.statSync(file).isFile()
  )
    return res.writeHead(404).end();
  res.setHeader(
    'Content-Type',
    {
      '.html': 'text/html',
      '.js': 'application/javascript',
      '.css': 'text/css',
      '.json': 'application/json'
    }[path.extname(file)] || 'application/octet-stream'
  );
  fs.createReadStream(file).pipe(res);
});
(async () => {
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    for (const mode of ['missing', 'pair', 'stopped', 'global', 'handoff']) {
      const page = await browser.newPage({ locale: 'en-US' });
      const errors = [];
      page.setDefaultTimeout(6000);
      page.on('pageerror', (err) => errors.push(err.message));
      await page.addInitScript(
        ({ mode, base }) => {
          if (window !== window.top) return;
          window.launches = [];
          window.PalmSystem = window.webOSSystem = {
            launchParams: JSON.stringify(
              mode === 'global' || mode === 'handoff'
                ? {
                    cytvScreensaver: {
                      generation: 1,
                      sessionId: 'a'.repeat(32),
                      endpoint: base + '/screensaver'
                    }
                  }
                : mode === 'pair'
                  ? { showHelper: true }
                  : mode === 'stopped'
                    ? {
                        showHelper: true,
                        helperPaired: true,
                        helperStopped: true
                      }
                    : {}
            ),
            hide() {
              window.hiddenByHost = true;
            },
            activate() {
              window.activated = true;
            }
          };
          window.PalmServiceBridge = class {
            cancel() {}
            call(uri, data) {
              let response = { returnValue: false };
              if (uri.endsWith('/restoreProfile'))
                response = {
                  returnValue: true,
                  result: JSON.parse(data).startup
                    ? { startupState: null }
                    : null
                };
              if (uri.endsWith('/getSystemInfo'))
                response = { returnValue: true, UHD: false };
              if (uri.endsWith('/getAppLoadStatus'))
                response = { returnValue: true, exist: mode !== 'missing' };
              if (uri.endsWith('/launch')) {
                window.launches.push(JSON.parse(data));
                response = { returnValue: true };
              }
              setTimeout(
                () => this.onservicecallback(JSON.stringify(response)),
                5
              );
            }
          };
        },
        { mode, base }
      );
      await page.goto(base + '/index.html');
      await page.evaluate(() =>
        document.dispatchEvent(
          new CustomEvent('webOSLaunch', {
            detail: window.webOSSystem.launchParams
          })
        )
      );
      await page.waitForFunction(() => window.RootLauncherRendered === true);
      assert.deepEqual(errors, []);
      if (mode === 'stopped') {
        await page
          .locator('.helper-panel')
          .getByText('Start Helper', { exact: true })
          .waitFor();
        assert.equal(await page.evaluate(() => window.launches.length), 0);
      } else if (mode === 'handoff') {
        await page.waitForFunction(() => window.activated);
        await page.evaluate(() => {
          window.webOSSystem.launchParams = '{}';
          document.dispatchEvent(
            new CustomEvent('webOSRelaunch', { detail: {} })
          );
        });
        await page.waitForFunction(
          () => document.body.dataset.homePresentation === 'full'
        );
        assert.equal(
          await page.locator('iframe[src$="#cytv-host"]').count(),
          0
        );
        assert.equal(await page.evaluate(() => !!window.hiddenByHost), false);
      } else if (mode === 'global') {
        await page.waitForFunction(() => window.activated);
        await page.waitForFunction(() =>
          document
            .querySelector('iframe[src$="#cytv-host"]')
            ?.contentDocument.hasFocus()
        );
        await page.waitForTimeout(1100);
        assert.ok(
          seen.some(
            (row) => row.visible && row.focused && row.mediaState === 'ready'
          )
        );
        await page.keyboard.press('Enter');
        await page.waitForFunction(() => window.hiddenByHost);
        assert.equal(
          await page.locator('iframe[src$="#cytv-host"]').count(),
          0
        );
      } else if (mode === 'missing') {
        await page.getByText(/Install 2. CYTV Helper/).waitFor();
        assert.equal(await page.evaluate(() => window.launches.length), 0);
      } else {
        await page.getByText('Pair with LG', { exact: true }).waitFor();
        await page.keyboard.press('Enter');
        await page.waitForFunction(() => window.launches.length === 1);
        await page.waitForFunction(() => window.hiddenByHost);
        assert.equal(
          await page.evaluate(
            () => window.launches[0].params.nativeHomePairingScreen
          ),
          true
        );
      }
      assert.deepEqual(errors, []);
      console.log('PASS', mode);
      await page.close();
    }
  } finally {
    await browser.close();
  }
})()
  .catch((err) => {
    console.error(err);
    process.exitCode = 1;
  })
  .finally(() => server.close());
