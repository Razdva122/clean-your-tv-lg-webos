'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const old = 'io.github.razdva122.cytvhome';
const receiver = 'click.cytv.home';
const apps = [
  old,
  'io.github.razdva122.cytvhelper',
  receiver,
  'click.cytv.helper'
];
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    const handlers = {};
    const register = require(
      path.join(process.argv[2], 'services', old + '.renewal', 'transition.js')
    );
    register(
      { register: (method, f) => (handlers[method] = f) },
      async () => ({ returnValue: false }),
      () => () => {}
    );
    const errors = [];
    let launch;
    async function open(id, params, source = false) {
      const page = await browser.newPage({
        locale: 'en-US',
        viewport: { width: 1920, height: 1080 }
      });
      page.setDefaultTimeout(7500);
      page.on('pageerror', (err) => errors.push(err.message));
      await page.route('**/*', (route) => {
        const url = new URL(route.request().url());
        if (url.hostname !== 'test.invalid' || url.pathname === '/favicon.ico')
          return route.abort();
        return route.fulfill({
          path: path.join(process.argv[2], 'applications', id, url.pathname)
        });
      });
      await page.exposeFunction('rpc', async (uri, p) => {
        if (uri.endsWith('/restoreProfile'))
          return {
            returnValue: true,
            result: p.startup ? { startupState: null } : null
          };
        if (uri.endsWith('/getSystemInfo'))
          return { returnValue: true, UHD: false };
        if (uri.endsWith('/getAppLoadStatus'))
          return { returnValue: true, exist: apps.includes(p.appId) };
        if (uri.endsWith('/status'))
          return { returnValue: true, state: { enabled: true }, running: true };
        if (uri.endsWith('/launch')) {
          launch = p;
          return { returnValue: true };
        }
        const method = uri.split('/').pop();
        if (handlers[method])
          return new Promise((resolve) =>
            handlers[method]({
              ls2Message: { applicationID: () => id },
              payload: p,
              respond: resolve
            })
          );
        return { returnValue: false };
      });
      await page.addInitScript(
        ({ params, source }) => {
          if (source) localStorage.setItem('tvhome.clockFormat', '12h');
          window.PalmSystem = window.webOSSystem = {
            launchParams: JSON.stringify(params),
            activate() {},
            hide() {}
          };
          window.PalmServiceBridge = class {
            cancel() {}
            call(uri, data) {
              window
                .rpc(uri, JSON.parse(data))
                .then((r) => this.onservicecallback(JSON.stringify(r)));
            }
          };
        },
        { params, source }
      );
      await page.goto('https://test.invalid/index.html');
      return page;
    }
    async function wait(id) {
      for (let i = 0; i < 100; i++) {
        if (launch && launch.id === id) return launch.params;
        await new Promise((resolve) => setTimeout(resolve, 75));
      }
      throw Error('Missing launch ' + id + ' errors ' + JSON.stringify(errors));
    }
    const root = await open('click.cytv.installer', { cytvRecovery: true });
    assert.deepEqual(await wait('io.github.razdva122.cytvinstaller'), {
      cytvRecovery: true
    });
    await root.close();
    const setup = await open('click.cytv.setup', {});
    await setup
      .getByText('Transfer settings and Home', { exact: true })
      .click();
    const source = await open(old, await wait(old), true);
    await source
      .locator('#homeConfirmation')
      .getByText('Transfer', { exact: true })
      .click();
    const target = await open(receiver, await wait(receiver));
    const request = await wait('click.cytv.helper');
    assert.equal(request.nativeHomePairingScreen, true);
    assert.equal(
      await target.evaluate(() => localStorage.getItem('tvhome.clockFormat')),
      '12h'
    );
    assert.deepEqual(errors, []);
    console.log(
      'PASS packaged Root recovery, Setup, Home consent, browser profile readback and pairing request on mock LS2'
    );
  } finally {
    await browser.close();
  }
})().then(
  () => process.exit(0),
  (err) => {
    console.error(err);
    process.exit(1);
  }
);
