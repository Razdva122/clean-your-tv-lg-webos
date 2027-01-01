'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    const page = await browser.newPage({ locale: 'en-US' });
    page.setDefaultTimeout(5000);
    const installed = new Set();
    const launches = [];
    let denied = 0;
    let mixed = false,
      previous = false;
    let acknowledge;
    const waitForLaunch = () =>
      new Promise((resolve, reject) => {
        const deadline = setTimeout(
          () => reject(Error('No launch request')),
          5000
        );
        acknowledge = () => {
          clearTimeout(deadline);
          resolve();
        };
      });
    await page.exposeFunction('rpc', (uri, args) => {
      if (uri.endsWith('/getAppLoadStatus'))
        return { returnValue: true, exist: installed.has(args.appId) };
      if (uri.endsWith('/getAppInfo')) {
        if (denied && args.id.endsWith('.home'))
          return { returnValue: false, errorCode: denied };
        const appInfo = require(
          path.join(process.argv[2], 'applications', args.id, 'appinfo.json')
        );
        if (previous) {
          const info = { ...appInfo, cytvPairOTA: 1 };
          delete info.cytvSplitOverlay;
          delete info.cytvTripleOTA;
          if (args.id.endsWith('.home')) info.defaultWindowType = 'popup';
          return { returnValue: true, appInfo: info };
        }
        return {
          returnValue: true,
          appInfo: mixed ? { ...appInfo, cytvTripleOTA: 0 } : appInfo
        };
      }
      assert.equal(uri, 'luna://com.webos.applicationManager/launch');
      launches.push(args);
      acknowledge();
      return { returnValue: true };
    });
    await page.addInitScript(() => {
      window.PalmServiceBridge = class {
        cancel() {}
        call(uri, raw) {
          window
            .rpc(uri, JSON.parse(raw))
            .then((result) => this.onservicecallback(JSON.stringify(result)));
        }
      };
    });
    const url = 'https://setup.test/index.html';
    await page.route('https://setup.test/**', (r) =>
      r.fulfill({
        path: path.join(
          process.argv[2],
          'applications/click.cytv.setup',
          new URL(r.request().url()).pathname
        )
      })
    );
    for (const id of [
      'com.cleanyourtv.root.preview',
      'click.cytv.root.home',
      'click.cytv.system.updater',
      'click.cytv.root.ribbon.popup',
      'io.github.razdva122.cytvhelper',
      'io.github.razdva122.cytvhome'
    ]) {
      installed.add(id);
      await page.goto(url);
      await page.getByText(/Another CYTV/).waitFor();
      assert(await page.locator('#pair').isHidden());
      installed.clear();
    }
    await page.goto(url);
    await page.locator('#catalog').waitFor();
    const feed = await page.evaluate(() => window.desktopFeed);
    await Promise.all([waitForLaunch(), page.locator('#catalog').click()]);
    installed.add('click.cytv.home');
    installed.add('click.cytv.helper');
    previous = true;
    await page.reload();
    await page.getByText(/Do not add Overlay manually/).waitFor();
    assert(await page.locator('#catalog').isHidden());
    assert(await page.locator('#pair').isHidden());
    assert(
      !/Install/.test(await page.locator('#components li').nth(1).innerText())
    );
    assert.equal(launches.length, 1);
    previous = false;
    denied = -1;
    await page.reload();
    await page.getByText(/Restore Overlay in Homebrew only/).waitFor();
    assert(await page.locator('#catalog').isHidden());
    assert(await page.locator('#pair').isHidden());
    denied = 0;
    await page.reload();
    await page
      .locator('#heading')
      .getByText(/CYTV Overlay/)
      .waitFor();
    assert(await page.locator('#pair').isHidden());
    installed.add('click.cytv.overlay');
    denied = -1;
    mixed = true;
    await page.reload();
    await page.getByText(/components do not match/).waitFor();
    assert(await page.locator('#pair').isHidden());
    mixed = false;
    await page.reload();
    await page.getByText(/Compare installed versions/).waitFor();
    assert(await page.locator('#pair').isHidden());
    assert(await page.locator('#catalog').isHidden());
    await Promise.all([
      waitForLaunch(),
      page.getByRole('button', { name: 'Versions in Homebrew' }).click()
    ]);
    assert.deepEqual(launches.pop(), {
      id: 'org.webosbrew.hbchannel',
      params: {}
    });
    denied = 0;
    await page.reload();
    await Promise.all([waitForLaunch(), page.locator('#pair').click()]);
    assert.deepEqual(launches, [
      {
        id: 'org.webosbrew.hbchannel',
        params: { launchMode: 'addRepository', url: feed }
      },
      { id: 'click.cytv.helper', params: {} }
    ]);
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
