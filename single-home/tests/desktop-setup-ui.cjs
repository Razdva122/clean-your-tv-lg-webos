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
      partial = false,
      managed = false,
      unreadable = false,
      allowLaunch = true;
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.exposeFunction('rpc', (uri, raw) => {
      const args = JSON.parse(raw);
      calls.push({ uri, args });
      if (uri.endsWith('/getAppLoadStatus')) {
        const owner = [
          'com.cleanyourtv.root.preview',
          'com.cleanyourtv.system.updater',
          'io.github.razdva122.cytvinstaller'
        ].includes(args.appId);
        return unreadable && !owner
          ? { returnValue: false }
          : {
              returnValue: true,
              exist: owner
                ? managed && args.appId === 'com.cleanyourtv.system.updater'
                : installed || (partial && args.appId === 'com.gathin.tvhome')
            };
      }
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
    assert.equal(await page.locator('[data-state=missing]').count(), 3);
    partial = true;
    await page.locator('#refresh').click();
    await page.locator('#catalog:focus').waitFor();
    assert.equal(await page.locator('#count').innerText(), '1 / 3');
    assert.equal(await page.locator('[data-state=missing]').count(), 2);
    assert.equal(await page.locator('#pair').isVisible(), false);
    installed = true;
    allowLaunch = true;
    await page.evaluate(() =>
      document.dispatchEvent(new Event('visibilitychange'))
    );
    await page.locator('#pair').waitFor();
    await page.locator('#pair:focus').waitFor();
    assert.equal(await page.locator('#count').innerText(), '3 / 3');
    await page.keyboard.press('ArrowRight');
    await page.locator('#refresh:focus').waitFor();
    await page.keyboard.press('ArrowLeft');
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
    unreadable = false;
    managed = true;
    await page.evaluate(() =>
      document.dispatchEvent(new Event('webOSRelaunch'))
    );
    await page.getByText('Managed by Clean Your TV').waitFor();
    assert.equal(await page.locator('#pair').isVisible(), false);
    assert.equal(await page.locator('#catalog').isVisible(), false);
    assert.equal(launches().length, 2);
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
