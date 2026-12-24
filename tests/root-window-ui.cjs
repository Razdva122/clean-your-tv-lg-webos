'use strict';
// Run with an optional local Root Home IPK. WAM, Luna and the saved profile are simulated.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

function extract(directory) {
  execFileSync(process.env.PYTHON || process.env.CYTV_PYTHON || 'python3', [
    '-c',
    `
from pathlib import Path
import sys
from cytv.package import ROOT_APP, data_files, safe_name
out = Path(sys.argv[1]).resolve()
if sys.argv[2]:
    ipk = Path(sys.argv[2])
else:
    sys.path.insert(0, 'root-edition')
    from build import build
    ipk = build(out / 'bundle', resolution='1920x1080')
prefix = 'usr/palm/applications/' + ROOT_APP + '/'
for name, data in data_files(ipk.read_bytes()).items():
    if name.startswith(prefix):
        target = out / 'app' / safe_name(name[len(prefix):])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
`,
    directory,
    process.argv[2] || ''
  ]);
  return path.join(directory, 'app');
}

function simulateTV() {
  const icon =
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=';
  const apps = ['Alpha', 'Beta'].map((title) => ({
    id: 'test.' + title.toLowerCase(),
    title,
    icon
  }));
  const inputs = [{ appId: 'com.webos.app.hdmi1', label: 'HDMI 1' }];
  localStorage.setItem(
    'tvhome.root.profile.v1',
    JSON.stringify({
      schema: 1,
      inventory: { apps, inputs },
      config: { columns: 5, dockApps: [], hiddenApps: [] },
      settings: {}
    })
  );
  const tv = (window.tv = {
    launches: [],
    pending: [],
    hides: 0,
    catalog: 0,
    inputs: 0
  });
  window.webOSSystem = {
    launchParams: '{}',
    activate() {},
    // Model a final key release before blur or visibilitychange.
    hide() {
      tv.hides++;
    }
  };
  window.PalmServiceBridge = class {
    cancel() {}
    call(uri, raw) {
      const params = JSON.parse(raw);
      const send = (reply) => this.onservicecallback(JSON.stringify(reply));
      if (uri === 'luna://com.webos.applicationManager/launch') {
        tv.launches.push(params.id);
        tv.pending.push((returnValue) => send({ returnValue }));
      } else if (uri.endsWith('/restoreProfile')) {
        send({
          returnValue: true,
          result: params.startup ? { startupState: null } : null
        });
      } else if (
        uri === 'luna://com.cleanyourtv.root.preview.service/listApps'
      ) {
        if (params.inputs) {
          tv.inputs++;
          send({ returnValue: true, devices: inputs });
        } else {
          tv.catalog++;
          send({ returnValue: true, apps });
        }
      } else send({ returnValue: false, errorText: 'Service not registered' });
    }
  };
}

test('Root Home tile launches in the packaged window', async (t) => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'root-window-'));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  const app = extract(directory);
  const info = JSON.parse(fs.readFileSync(path.join(app, 'appinfo.json')));
  const [width, height] = info.resolution.split('x').map(Number);
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chromium'
  });
  t.after(() => browser.close());
  async function home(t) {
    const page = await browser.newPage({
      viewport: { width, height },
      locale: 'en-US'
    });
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    t.after(async () => {
      await page.close();
      assert.deepEqual(errors, []);
    });
    await page.route('**/*', (route) => {
      const url = new URL(route.request().url());
      const file = path.resolve(app, '.' + url.pathname);
      if (
        url.origin !== 'https://home.invalid' ||
        !file.startsWith(app + path.sep)
      )
        return route.abort();
      return route.fulfill({ path: file });
    });
    await page.clock.install({ time: new Date('2026-01-01T12:00:00Z') });
    await page.addInitScript(simulateTV);
    await page.goto('https://home.invalid/index.html');
    await page.evaluate(() =>
      document.dispatchEvent(new CustomEvent('webOSLaunch', { detail: {} }))
    );
    await page.waitForFunction(
      () =>
        window.RootLauncherRendered &&
        document.body.dataset.homePresentation === 'full'
    );
    await page.clock.pauseAt(new Date('2026-01-01T12:00:30Z'));
    return {
      page,
      ok: () => page.keyboard.press('Enter'),
      answer: (ok) => page.evaluate((ok) => tv.pending.shift()(ok), ok),
      relaunch: () =>
        page.evaluate(() =>
          document.dispatchEvent(
            new CustomEvent('webOSRelaunch', { detail: {} })
          )
        ),
      launches: () => page.evaluate(() => tv.launches),
      mode: () => page.evaluate(() => document.body.dataset.homePresentation)
    };
  }
  await t.test(
    'a refusal keeps Home usable and the next OK retries',
    async (t) => {
      const { page, ok, answer, launches, mode } = await home(t);
      await ok();
      assert.deepEqual(await launches(), ['test.alpha']);
      await answer(false);
      assert.equal(await mode(), 'full');
      assert.match(await page.locator('#toast.shown').textContent(), /Alpha/);
      await ok();
      await answer(true);
      assert.deepEqual(await launches(), ['test.alpha', 'test.alpha']);
      assert.equal(await mode(), 'closed');
      assert.equal(await page.evaluate(() => tv.hides), 1);
      const reads = await page.evaluate(() => tv.catalog);
      await page.clock.fastForward(60000);
      assert.equal(await page.evaluate(() => tv.catalog), reads);
    }
  );
  await t.test(
    'closing Home cancels a second OK before its release',
    async (t) => {
      const { page, ok, answer, relaunch, launches, mode } = await home(t);
      await ok();
      await page.keyboard.press('ArrowRight');
      await page.keyboard.down('Enter');
      assert.equal(
        await page.locator('[data-app-id="test.beta"].pressed').count(),
        1
      );
      await answer(true);
      assert.equal(await mode(), 'closed');
      assert.equal(await page.locator('#tiles .pressed').count(), 0);
      await page.keyboard.up('Enter');
      assert.deepEqual(await launches(), ['test.alpha']);
      await ok();
      assert.deepEqual(await launches(), ['test.alpha']);
      await relaunch();
      await ok();
      assert.deepEqual(await launches(), ['test.alpha', 'test.beta']);
      await answer(false);
      assert.match(await page.locator('#toast.shown').textContent(), /Beta/);
      await page.keyboard.press('Escape');
      assert.equal(await mode(), 'closed');
      assert.equal(await page.evaluate(() => tv.hides), 2);
    }
  );
  await t.test(
    'old replies cannot dismiss or show an error over relaunched Home',
    async (t) => {
      const { page, ok, answer, relaunch, mode } = await home(t);
      await ok();
      await relaunch();
      await answer(true);
      assert.equal(await mode(), 'full');
      await ok();
      await relaunch();
      await answer(false);
      assert.equal(await page.locator('#toast.shown').count(), 0);
      assert.equal(await page.evaluate(() => tv.hides), 0);
    }
  );
  await t.test(
    'held OK only edits a visible tile and still delivers keyup',
    async (t) => {
      const { page, ok, answer, relaunch, launches } = await home(t);
      await ok();
      await answer(true);
      await page.evaluate(() => {
        tv.releases = 0;
        document.addEventListener('keyup', () => tv.releases++);
        document.querySelector('#tiles .focused').click();
      });
      const holdOK = async () => {
        await page.keyboard.down('Enter');
        await page.clock.fastForward(700);
        await page.keyboard.up('Enter');
      };
      await holdOK();
      assert.equal(await page.locator('#tiles .moving').count(), 0);
      await relaunch();
      await holdOK();
      assert.equal(await page.locator('#tiles .moving').count(), 1);
      assert.equal(await page.evaluate(() => tv.releases), 2);
      assert.deepEqual(await launches(), ['test.alpha']);
    }
  );
  await t.test(
    'catalog and input polling follow window visibility',
    async (t) => {
      const { page, mode } = await home(t);
      const reads = () => page.evaluate(() => [tv.catalog, tv.inputs]);
      const [catalog] = await reads();
      await page.clock.fastForward(60000);
      assert.equal((await reads())[0], catalog + 1);
      await page.locator('#btnInputs').evaluate((el) => el.click());
      const inputs = (await reads())[1];
      await page.clock.fastForward(30000);
      assert.equal((await reads())[1], inputs + 1);
      // Keep input focus and document visibility unchanged to isolate the window guard.
      await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
      assert.equal(await mode(), 'closed');
      const before = await reads();
      await page.clock.fastForward(60000);
      assert.deepEqual(await reads(), before);
    }
  );
});
