// Rehearse the extracted QA page and its actual service handlers on the host.
// Chromium supplies decoding and storage. WAM, LS2 delivery and input are simulated.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const root = path.resolve(process.argv[2]);
const id = 'com.cleanyourtv.lab.singlehome';
const app = path.join(root, 'usr/palm/applications', id);
const svc = path.join(root, 'usr/palm/services', id + '.service');
const origin = 'http://127.0.0.1:49100';
const handlers = new Map(),
  nativeCalls = [],
  requests = [],
  errors = [];
class Service {
  constructor(name) {
    assert.equal(name, id + '.service');
  }
  register(name, fn) {
    handlers.set(name, fn);
  }
}
vm.runInNewContext(fs.readFileSync(path.join(svc, 'service.js'), 'utf8'), {
  require(key) {
    if (key === 'webos-service') return Service;
    assert.equal(key, './package.json');
    return JSON.parse(fs.readFileSync(path.join(svc, 'package.json')));
  }
});
function reply(method, sender) {
  let response;
  handlers.get(method)({
    ls2Message: { applicationID: () => sender },
    respond: (value) => {
      response = value;
    }
  });
  return response;
}
assert.deepEqual([...handlers.keys()].sort(), [
  'presentationDismissed',
  'restoreProfile',
  'ribbonPresentationContext'
]);
for (const name of handlers.keys())
  assert.equal(reply(name, 'unrelated.app').returnValue, false);
const browserOptions = {
  channel: process.env.BROWSER_CHANNEL || 'chrome',
  headless: true,
  args: ['--autoplay-policy=no-user-gesture-required']
};
(async () => {
  const browser = await chromium.launch(browserOptions);
  try {
    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 },
      locale: 'en-US'
    });
    page.setDefaultTimeout(9000);
    page.on('pageerror', (err) => errors.push(err.message));
    await page.route('**/*', (route) => {
      const url = new URL(route.request().url());
      assert.equal(url.origin, origin);
      const file = path.resolve(app, '.' + decodeURIComponent(url.pathname));
      assert.ok(file.startsWith(app + path.sep));
      requests.push(url.pathname);
      return fs.existsSync(file)
        ? route.fulfill({ path: file })
        : route.fulfill({ status: 404 });
    });
    await page.exposeFunction('bus', (uri, params) => {
      const prefix = 'luna://' + id + '.service/';
      assert.ok(uri.startsWith(prefix), uri);
      const method = uri.slice(prefix.length);
      assert.ok(handlers.has(method), method);
      assert.equal(params, '{}');
      nativeCalls.push(method);
      return reply(method, id);
    });
    await page.addInitScript(() => {
      window.webOSSystem = window.PalmSystem = {
        launchParams: '{"reason":"startup"}',
        activate() {},
        hide() {
          window.hiddenCount = (window.hiddenCount || 0) + 1;
        }
      };
      window.PalmServiceBridge = class {
        call(uri, params) {
          bus(uri, params).then((r) =>
            this.onservicecallback(JSON.stringify(r))
          );
        }
        cancel() {}
      };
    });
    await page.goto(origin + '/index.html');
    const mode = (expected) =>
      page.waitForFunction(
        (mode) => document.body.dataset.homePresentation === mode,
        expected
      );
    const launch = async (hint) => {
      await page.evaluate((hint) => {
        webOSSystem.launchParams = JSON.stringify(hint);
        document.dispatchEvent(
          new CustomEvent('webOSRelaunch', { detail: hint })
        );
      }, hint);
    };
    await mode('full');
    assert.ok((await page.locator('#tiles .item').count()) >= 6);
    const denied = await page.evaluate(async () => {
      const addresses = [
        'luna://com.local.nativehome.service/start',
        'luna://com.cleanyourtv.system.updater.service/install',
        'luna://com.gathin.tvhome.renewal/ribbonPresentationContext',
        'luna://com.webos.settingsservice/setSystemSettings',
        'luna://com.webos.applicationManager/launch'
      ];
      return Promise.all(
        addresses.map(
          (uri) =>
            new Promise((resolve) => {
              const b = new QAReadOnlyBridge();
              b.onservicecallback = (r) => resolve(JSON.parse(r).returnValue);
              b.call(uri, '{}');
            })
        )
      );
    });
    assert.ok(denied.every((v) => v === false));
    await page.locator('#btnSettings').click();
    await page.locator('[data-category="wallpapers"]').click();
    await page.locator('#wallpaperBuiltin-black-hole').click();
    try {
      await page.waitForFunction(
        () => HomeWallpaper.state().source === 'builtin',
        null,
        { timeout: 10000 }
      );
    } catch (e) {
      console.error(
        await page.evaluate(() => ({
          state: HomeWallpaper.state(),
          text: document
            .querySelector('#homeWallpaperPanel')
            .innerText.slice(-1800)
        })),
        errors,
        requests.slice(-18)
      );
      throw e;
    }
    await page
      .getByRole('button', { name: 'Back to Home', exact: true })
      .click();
    try {
      await page.waitForFunction(
        () => {
          const video = document.querySelector('#ctvWallpaper video');
          return (
            video &&
            !video.paused &&
            video.videoWidth >= 1920 &&
            video.currentTime > 0.2 &&
            video.getVideoPlaybackQuality().totalVideoFrames > 1
          );
        },
        null,
        { timeout: 25000 }
      );
    } catch (e) {
      console.error(
        await page.evaluate(() => ({
          state: HomeWallpaper.state(),
          video: document.querySelector('video')?.outerHTML
        }))
      );
      console.error(
        requests.filter((p) => p.endsWith('.mp4')),
        errors
      );
      throw e;
    }
    const before = await page.evaluate(
      () => document.querySelector('#ctvWallpaper video').currentTime
    );
    await page.waitForFunction(
      (t) =>
        document.querySelector('#ctvWallpaper video').currentTime > t + 0.2,
      before
    );
    console.log(
      'Decoded selected Black Hole in Home',
      await page.evaluate(() => {
        const v = document.querySelector('#ctvWallpaper video');
        return {
          width: v.videoWidth,
          height: v.videoHeight,
          frames: v.getVideoPlaybackQuality().totalVideoFrames,
          time: v.currentTime,
          quality: HomeWallpaper.state().actualQuality
        };
      })
    );
    await page.locator('#btnSettings').click();
    await page.locator('[data-category="themes"]').click();
    await page.locator('[data-theme-id="builtin:ribbon"]').click();
    await page.waitForFunction(
      () =>
        ThemeManager.current().id === 'builtin:ribbon' &&
        !ThemeManager.current().trial
    );
    await page
      .getByRole('button', { name: 'Back to Home', exact: true })
      .click();
    await launch({ cytvHome: { reason: 'home', generation: 17 } });
    await mode('overlay');
    await page.keyboard.down('Enter');
    await page.locator('#tiles .moving').waitFor();
    await page.keyboard.up('Enter');
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('Escape');
    await page.locator('#tiles .moving').waitFor({ state: 'detached' });
    await mode('overlay');
    await page.keyboard.press('Escape');
    await mode('closed');
    await launch({ cytvHome: { reason: 'home', generation: 17 } });
    await mode('overlay');
    assert.ok(nativeCalls.includes('ribbonPresentationContext'));
    assert.ok(nativeCalls.includes('presentationDismissed'));
    assert.deepEqual(errors, []);
    console.log(
      'Passed QA catalog, settings, theme selection, edit/cancel, Back/hide and resident relaunch. Only outgoing LS2 methods:',
      [...new Set(nativeCalls)]
    );
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
