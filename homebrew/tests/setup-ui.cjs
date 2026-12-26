'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');
const ids = ['io.github.razdva122.cytvhome', 'io.github.razdva122.cytvhelper'];
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    for (const locale of ['ru-RU', 'en-US']) {
      const page = await browser.newPage({
        locale,
        viewport: { width: 1280, height: 720 }
      });
      page.setDefaultTimeout(4000);
      const errors = [],
        calls = [];
      const installed = new Set(['io.github.razdva122.cytvinstaller']);
      let legacyStatus = { returnValue: false };
      let unknown = false,
        allow = false;
      page.on('pageerror', (e) => errors.push(e.message));
      await page.exposeFunction('rpc', (uri, data) => {
        const args = JSON.parse(data);
        if (uri.endsWith('nativehome.service/status')) return legacyStatus;
        if (uri.endsWith('/getAppLoadStatus')) {
          if (unknown && args.appId === ids[0]) return { returnValue: false };
          return { returnValue: true, exist: installed.has(args.appId) };
        }
        assert.equal(uri, 'luna://com.webos.applicationManager/launch');
        calls.push(args);
        return { returnValue: allow };
      });
      await page.addInitScript(() => {
        window.activations = 0;
        window.webOSSystem = {
          activate() {
            window.activations++;
          }
        };
        window.PalmServiceBridge = class {
          cancel() {}
          call(uri, raw) {
            window
              .rpc(uri, raw)
              .then((result) => this.onservicecallback(JSON.stringify(result)));
          }
        };
      });
      await page.route('https://setup.test/**', (route) => {
        const file = new URL(route.request().url()).pathname.slice(1);
        if (!/^[a-zA-Z0-9._-]+$/.test(file) || file === 'favicon.ico')
          return route.fulfill({ status: 404 });
        return route.fulfill({ path: path.join(process.argv[2], file) });
      });
      async function refresh(event = 'webOSRelaunch') {
        await page.evaluate(
          (type) => document.dispatchEvent(new Event(type)),
          event
        );
      }
      async function step(n, imageName = n) {
        await page
          .locator(n === 2 ? '#pair:focus' : '#catalog:focus')
          .waitFor();
        assert.equal(await page.locator('#count').innerText(), n + ' / 2');
        assert.equal(await page.locator('li').count(), 2);
        if (n === 2) {
          assert.match(await page.locator('#pair').innerText(), /CYTV Helper$/);
          assert.match(
            await page.locator('#catalog').innerText(),
            /CYTV Home$/
          );
          assert.match(await page.locator('body').innerText(), /LG/);
        }
        if (n < 2)
          assert.equal(
            await page.locator('li[data-state=current] strong').textContent(),
            n ? '2. CYTV Helper' : '1. CYTV Home'
          );
        assert.ok(
          await page.evaluate(
            () =>
              document.body.scrollHeight <= innerHeight &&
              document.body.scrollWidth <= innerWidth
          )
        );
        if (locale === 'ru-RU' && process.argv[4])
          await page.screenshot({
            path: path.join(process.argv[4], 'step-' + imageName + '.png')
          });
      }
      await page.goto('https://setup.test/index.html');
      await step(0);
      assert.deepEqual(calls, []);
      // A silent launch can time out before a late success reaches Setup.
      await page.evaluate(() => {
        const original = window.PalmServiceBridge.prototype.call;
        const timer = window.setTimeout;
        window.setTimeout = function (fn, delay, ...args) {
          if (delay === 8000) {
            window.setTimeout = timer;
            window.timeoutLaunch = fn;
            return 0;
          }
          return timer(fn, delay, ...args);
        };
        window.PalmServiceBridge.prototype.call = function (uri) {
          if (!uri.endsWith('/launch')) throw Error('Expected catalog launch');
          window.PalmServiceBridge.prototype.call = original;
          window.lateReply = () =>
            this.onservicecallback('{"returnValue":true}');
        };
      });
      await page.keyboard.press('Enter');
      await page.evaluate(() => window.timeoutLaunch());
      await page.getByText(process.argv[3], { exact: false }).waitFor();
      await page.evaluate(() => window.lateReply());
      await page.reload();
      await step(0);
      assert.equal(
        await page.evaluate(() =>
          localStorage.getItem('cytv.requestedCatalog')
        ),
        null
      );
      await page.keyboard.press('Enter');
      await page.getByText(process.argv[3], { exact: false }).waitFor();
      const catalog = {
        id: 'org.webosbrew.hbchannel',
        params: { launchMode: 'addRepository', url: process.argv[3] }
      };
      assert.deepEqual(calls, [catalog]);
      allow = true;
      await page.keyboard.press('Enter');
      // Homebrew may have accepted the URL or the owner may have cancelled.
      await refresh('visibilitychange');
      await step(0, 'return');
      assert.match(
        await page.locator('#catalog').innerText(),
        /^(Открыть|Open) Homebrew$/
      );
      await page.keyboard.press('Enter');
      await page.reload();
      await step(0, 'return');
      assert.match(
        await page.locator('#catalog').innerText(),
        /^(Открыть|Open) Homebrew$/
      );
      assert.deepEqual(calls.pop(), { id: catalog.id, params: {} });
      await page.keyboard.press('ArrowRight');
      await page.keyboard.press('Enter');
      assert.deepEqual(calls.pop(), catalog);
      installed.add(ids[0]);
      await refresh('visibilitychange');
      await step(1);
      await page.reload();
      await step(1);
      assert.deepEqual(calls, [catalog, catalog]);
      await page.keyboard.press('Enter');
      installed.add(ids[1]);
      await refresh();
      await step(2);
      assert.ok(await page.evaluate(() => window.activations === 1));
      assert.deepEqual(calls[2], { id: catalog.id, params: {} });
      await page.keyboard.press('Enter');
      await page.keyboard.press('ArrowLeft');
      await page.locator('#catalog:focus').waitFor();
      assert.deepEqual(calls[3], { id: ids[1], params: {} });
      await page.keyboard.press('Enter');
      await refresh();
      await step(2);
      assert.ok(await page.evaluate(() => window.activations === 2));
      assert.deepEqual(calls[4], { id: ids[0], params: {} });
      await page.keyboard.press('ArrowRight');
      await page
        .getByRole('button', {
          name:
            locale === 'ru-RU' ? 'Версии в Homebrew' : 'Versions in Homebrew',
          exact: true
        })
        .click();
      await refresh();
      await step(2);
      assert.ok(await page.evaluate(() => window.activations === 3));
      assert.deepEqual(calls[5], { id: catalog.id, params: {} });
      installed.delete(ids[0]);
      await refresh();
      await page.locator('#catalog:focus').waitFor();
      assert.match(
        await page.locator('#heading').innerText(),
        /1 · CYTV Home$/
      );
      for (const owner of [
        'com.cleanyourtv.system.updater',
        'com.cleanyourtv.root.preview',
        'com.gathin.tvhome.ribbon',
        'com.cleanyourtv.screensaver',
        null
      ]) {
        if (owner) installed.add(owner);
        else unknown = true;
        await refresh();
        await page.locator('li[data-state=installed]').waitFor();
        assert.equal(await page.locator('button:visible').count(), 1);
        assert.equal(await page.locator('#refresh:focus').count(), 1);
        installed.delete(owner);
      }
      assert.equal(calls.length, 6);
      unknown = false;
      for (const id of [ids[0], 'com.gathin.tvhome', 'com.local.nativehome'])
        installed.add(id);
      const stopped = {
        returnValue: true,
        running: false,
        state: { enabled: false }
      };
      for (const status of [
        { returnValue: false },
        { returnValue: true, running: false },
        { ...stopped, running: true },
        { ...stopped, state: { enabled: true } }
      ]) {
        legacyStatus = status;
        await refresh();
        const active = status.running || status.state?.enabled;
        await page
          .getByText(
            active
              ? /Остановите прежний|Stop the previous/
              : /Проверить прежний Helper не удалось|Could not check the previous Helper/
          )
          .waitFor();
        assert.equal(await page.locator('button:visible').count(), 1);
        assert.equal(await page.locator('#refresh:focus').count(), 1);
      }
      assert.equal(calls.length, 6);
      legacyStatus = { ...stopped, running: null };
      await page.keyboard.press('Enter');
      await step(2);
      legacyStatus = stopped;
      await refresh();
      await step(2);
      assert.doesNotMatch(
        await page.locator('body').innerText(),
        /перенести|move layout/i
      );
      assert.deepEqual(errors, []);
      console.log(
        'PASS',
        locale,
        'guided setup, both orders, launch failure, owner guards, existing pair'
      );
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
