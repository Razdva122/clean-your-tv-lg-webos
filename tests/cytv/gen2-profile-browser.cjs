// The platform service is a fixture. Both origins run CYTV's real Home profile
// code, Chromium localStorage, and Chromium's two IndexedDB stores.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const input =
  process.argv[2] === '--archived'
    ? JSON.parse(fs.readFileSync(0, 'utf8'))
    : {
        fn: execFileSync(
          process.env.PYTHON || 'python3',
          ['-c', 'from cytv.gen2_profile import _FUNCTION; print(_FUNCTION)'],
          { encoding: 'utf8' }
        ),
        resolution: '1920x1080',
        sourceVersion: '1.22.0',
        targetVersion: '1.23.1',
        before: 'launcher',
        after: 'launcher'
      };
const names = [
  'theme-policy',
  'theme-data',
  'theme-store',
  'wallpaper-library',
  'personal-wallpaper',
  'browser-profile',
  'user-data',
  'profile-bootstrap'
];
const app = 'com.gathin.tvhome';
const origin = 'https://cytv-home.test/index.html';
const sample = require('../../scripts/check-theme-submissions.cjs')
  .loadRegistry()
  .find((entry) => entry.record.title === 'Channel');
const sampleFile = (name) =>
  fs.readFileSync(path.join('showcase', sample.base, name)).toString('base64');
const theme = {
  digest: sample.record.descriptorSha256,
  descriptor: sampleFile('cytv-theme.json'),
  files: Object.fromEntries(
    sample.files
      .filter((f) => f !== 'cytv-theme.json')
      .map((f) => [f, sampleFile(f)])
  )
};
const image = fs.readFileSync('assets/icons/installer-256.png');
const digest = crypto.createHash('sha256').update(image).digest('hex');
const media = 'media:' + digest + ':';
const icon = 'data:image/png;base64,YQ==';
const inventory = {
  apps: [
    { id: 'video', title: 'Video', icon },
    { id: 'music', title: 'Music', icon }
  ],
  inputs: []
};
const config = { columns: 5, dockApps: ['video'], hiddenApps: ['music'] };
const layout = {
  version: 1,
  ids: ['video', 'music'],
  hidden: ['music'],
  catalog: inventory.apps,
  showAddApp: false
};
const state = {
  schema: 1,
  local: {
    'tvhome.order': JSON.stringify({ dock: 'video', ids: ['video', 'music'] }),
    'tvhome.layout': JSON.stringify(layout),
    'tvhome.language': 'ru',
    'tvhome.theme.choice.v1': JSON.stringify({
      id: sample.manifest.id,
      title: 'Channel',
      digest: theme.digest
    }),
    'tvhome.wallpaper.preferences.v1': JSON.stringify([
      { id: 'personal', dim: 0.4, quality: '1080p' }
    ]),
    'tvhome.clockFormat': '24h',
    'tvhome.name': 'Lab'
  },
  themes: [theme],
  wallpapers: [
    { key: 'library:photo', value: media },
    {
      key: media,
      value: {
        schemaVersion: 1,
        kind: 'wallpaper',
        source: 'phone',
        mediaKind: 'photo',
        image: {
          mediaType: 'image/png',
          width: image.readUInt32BE(16),
          height: image.readUInt32BE(20),
          size: image.length,
          sha256: digest,
          data: image.toString('base64')
        },
        variants: []
      }
    },
    { key: 'slot', value: { source: 'personal', mediaRef: media } }
  ]
};
const saver = {
  enabled: true,
  scope: 'cytv',
  mode: 'photo',
  assetId: 'personal-photo',
  clockOverlay: false,
  quality: '1080p',
  idleTimeoutMs: 300000,
  clock: { locale: 'ru', hour12: false }
};

async function home(browser, directory, version, source) {
  const context = await browser.newContext();
  let saved = source
    ? structuredClone(saver)
    : {
        ...saver,
        enabled: false,
        scope: 'global',
        mode: 'ambient',
        assetId: ''
      };
  let configureResult = 'ok';
  await context.exposeBinding('testService', (_, method, args) => {
    if (method === 'status')
      return {
        returnValue: true,
        state: { enabled: false, error: 'synthetic-excluded-history' }
      };
    if (method === 'screensaverConfigure') {
      if (configureResult === 'denied')
        return { returnValue: false, available: false, state: args };
      if (configureResult === 'different')
        return { returnValue: true, available: false, state: { ...args, enabled: !args.enabled } };
      saved = args;
    } else assert.equal(method, 'screensaverStatus');
    return { returnValue: true, available: false, reason: 'popup-unavailable', state: saved };
  });
  await context.route('**/*', (route) => {
    const name = new URL(route.request().url()).pathname.slice(1);
    if (name === 'index.html')
      return route.fulfill({
        contentType: 'text/html',
        body:
          '<div id="tiles"></div>' +
          names.map((n) => '<script src="' + n + '.js"></script>').join('')
      });
    if (name === 'appinfo.json')
      return route.fulfill({
        json: {
          id: app,
          version,
          type: 'web',
          main: 'index.html',
          cytvProductGeneration: 2,
          resolution: input.resolution
        }
      });
    if (name === 'app.js')
      return route.fulfill({
        contentType: 'text/javascript',
        body: 'window.RootLauncherRendered = true;'
      });
    if (names.includes(name.replace(/\.js$/, '')))
      return route.fulfill({
        contentType: 'text/javascript',
        path: path.resolve(directory, name)
      });
    return route.abort();
  });
  await context.addInitScript(
    ({ source, inventory, config }) => {
      window.CYTVProductGeneration = 2;
      window.TV_APPS = source ? inventory : { apps: [], inputs: [] };
      window.CONFIG = source
        ? config
        : { columns: 3, dockApps: [], hiddenApps: [] };
      window.PalmServiceBridge = class {
        call(uri, raw) {
          const base = 'luna://com.gathin.tvhome.renewal/';
          if (!uri.startsWith(base)) throw Error('foreign service');
          window
            .testService(uri.slice(base.length), JSON.parse(raw))
            .then((v) => this.onservicecallback(JSON.stringify(v)));
        }
        cancel() {}
      };
    },
    { source, inventory, config }
  );
  const page = await context.newPage();
  await page.goto(origin);
  await page.waitForFunction(() => window.RootLauncherRendered === true);
  const session = await context.newCDPSession(page);
  async function operation(name, data = null) {
    const object = await session.send('Runtime.evaluate', {
      expression: 'window'
    });
    const response = await session.send('Runtime.callFunctionOn', {
      objectId: object.result.objectId,
      functionDeclaration: input.fn,
      returnByValue: true,
      awaitPromise: true,
      arguments: [
        name,
        {
          origin,
          app,
          version,
          resolution: input.resolution,
          theme: input.targetVersion
        },
        data
      ].map((value) => ({ value }))
    });
    assert.equal(response.exceptionDetails, undefined);
    return response.result.value;
  }
  return { context, page, operation, configureReply(value) { configureResult = value; } };
}
(async () => {
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    const before = await home(browser, input.before, input.sourceVersion, true);
    await before.page.evaluate(async (state) => {
      await HomeBrowserProfile.restore(state);
      localStorage.setItem('foreign.pairing', 'synthetic-excluded-key');
    }, state);
    const backup = await before.operation('capture');
    assert.deepEqual(backup.browser, state);
    assert.deepEqual(backup.screensaver, saver);
    assert.deepEqual(backup.home.config, config);
    assert.deepEqual(backup.home.inventory, inventory);
    assert.ok(!JSON.stringify(backup).includes('synthetic-excluded'));
    await before.context.close();
    const after = await home(browser, input.after, input.targetVersion, false);
    assert.notDeepEqual(await after.operation('capture'), backup);
    for (const reply of ['denied', 'different']) {
      after.configureReply(reply);
      await assert.rejects(after.operation('restore', backup), assert.AssertionError);
    }
    after.configureReply('ok');
    const reloaded = after.page.waitForNavigation();
    const previous = await after.operation('restore', backup);
    assert.ok(Number.isSafeInteger(previous) && previous > 0);
    await reloaded;
    await after.page.waitForFunction(
      () => window.RootLauncherRendered === true
    );
    assert.notEqual(await after.operation('ready'), previous);
    assert.deepEqual(await after.operation('capture'), backup);
    await after.context.close();
  } finally {
    await browser.close();
  }
  console.log(
    'PASS durable gen2 PC profile across separate browser origins and independent service storage'
  );
})().catch((err) => {
  console.error(err.message);
  process.exitCode = 1;
});
