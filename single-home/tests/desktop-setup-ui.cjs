'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    const page = await browser.newPage({ locale: 'en-US' });
    page.setDefaultTimeout(4500);
    const calls = [];
    let installed = false,
      unreadable = false,
      allowLaunch = true;
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.exposeFunction('rpc', (uri, raw) => {
      const args = JSON.parse(raw);
      calls.push({ uri, args });
      if (uri.endsWith('/getAppLoadStatus'))
        return unreadable
          ? { returnValue: false }
          : { returnValue: true, exist: installed };
      if (uri.endsWith('/launch')) {
        return { returnValue: allowLaunch };
      }
      throw Error('Unexpected RPC ' + uri);
    });
    await page.addInitScript(() => {
      window.PalmServiceBridge = function () {
        this.cancel = () => {};
        this.call = (uri, raw) =>
          window.rpc(uri, raw).then((result) => {
            if (uri.endsWith('/launch')) window.lastLaunch = JSON.parse(raw).id;
            this.onservicecallback(JSON.stringify(result));
          });
      };
    });
    const origin = 'https://setup.test',
      feed = 'https://example.org/components/apps.json';
    const app = process.argv[2];
    await page.route(origin + '/**', (route) => {
      const file = new URL(route.request().url()).pathname.slice(1);
      if (
        !/^[a-zA-Z0-9._-]+$/.test(file) ||
        !fs.existsSync(path.join(app, file))
      )
        return route.fulfill({ status: 404 });
      return route.fulfill({ path: path.join(app, file) });
    });
    const launches = () =>
      calls.filter((c) => c.uri.endsWith('/launch')).map((c) => c.args);
    await page.goto(origin + '/index.html');
    await page.locator('#catalog:focus').waitFor();
    assert.equal(await page.locator('#pair').isVisible(), false);
    assert.deepEqual(launches(), []);
    allowLaunch = false;
    await page.keyboard.press('Enter');
    await page.getByText(feed, { exact: false }).waitFor();
    assert.deepEqual(launches(), [
      {
        id: 'org.webosbrew.hbchannel',
        params: { launchMode: 'addRepository', url: feed }
      }
    ]);
    installed = true;
    allowLaunch = true;
    await page.evaluate(() =>
      document.dispatchEvent(new Event('visibilitychange'))
    );
    await page.locator('#pair').waitFor();
    await page.keyboard.press('ArrowRight');
    await page.locator('#pair:focus').waitFor();
    await page.keyboard.press('ArrowLeft');
    await page.locator('#catalog:focus').waitFor();
    await page.keyboard.press('ArrowDown');
    await page.keyboard.press('Enter');
    await page.waitForFunction(
      () => window.lastLaunch === 'com.local.nativehome'
    );
    assert.deepEqual(launches().at(-1), {
      id: 'com.local.nativehome',
      params: { nativeHomePairingScreen: true, nativeHomeLanguage: 'en' }
    });
    unreadable = true;
    await page.evaluate(() =>
      document.dispatchEvent(new Event('visibilitychange'))
    );
    await page.locator('#pair').waitFor({ state: 'hidden' });
    await page.getByText(/could not check/i).waitFor();
    await page.locator('#catalog:focus').waitFor();
    assert.deepEqual(errors, []);
    console.log(
      'PASS Setup catalog handoff, remote navigation, Helper launch and unavailable query'
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
