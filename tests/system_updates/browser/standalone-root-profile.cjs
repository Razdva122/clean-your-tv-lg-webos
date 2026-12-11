'use strict';

const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { gunzipSync } = require('node:zlib');
const { spawnSync } = require('node:child_process');

module.exports = async function standaloneRootProfile(page, root, origin) {
  // Immutable root-edition/ui/root-profile.js from v1.31.0, commit 5efec54c.
  const source = gunzipSync(
    fs.readFileSync(
      path.join(__dirname, '../fixtures/public-1.31.0-root-profile.js.gz')
    )
  );
  assert.equal(
    crypto.createHash('sha256').update(source).digest('hex'),
    'be8eacc6cb9bdbb5d36ef88636ef78c7c5025fea6870376d047c323fd162417c'
  );
  const icon =
    'data:image/png;base64,' +
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=';
  const music = { id: 'fixture.music', title: 'Music', icon };
  const video = { id: 'fixture.video', title: 'Video', icon };
  const news = { id: 'fixture.news', title: 'News', icon };
  const inventory = {
    apps: [music, video],
    inputs: [{ appId: 'com.webos.app.hdmi1', label: 'Console' }]
  };
  const config = {
    columns: 6,
    dockApps: [music.id],
    hiddenApps: [],
    liveTvApp: 'com.webos.app.livetv'
  };
  const order = JSON.stringify({ dock: music.id, ids: [music.id, video.id] });
  const layout = {
    version: 1,
    ids: [news.id, video.id],
    hidden: [music.id],
    catalog: [music, video, news],
    showAddApp: false,
    catalogConfirmed: true
  };
  const state = {
    schema: 1,
    local: {
      'tvhome.language': 'ru',
      'tvhome.order': order,
      'tvhome.layout': JSON.stringify(layout),
      'tvhome.columns.v1': JSON.stringify({ version: 1, columns: 6 }),
      'tvhome.theme.choice.v1': JSON.stringify({
        id: 'builtin:ribbon',
        title: 'Ribbon'
      }),
      'tvhome.wallpaper.preferences.v1': JSON.stringify([
        { id: 'builtin:black-hole', quality: '1080p', dim: 0.4 }
      ]),
      'tvhome.clockFormat': '24h',
      'tvhome.usage.v1': JSON.stringify({
        enabled: true,
        counts: { [video.id]: 8 }
      })
    },
    themes: [],
    wallpapers: [
      { key: 'slot', value: { source: 'builtin:black-hole', envelope: null } }
    ]
  };
  const sentinel = 'synthetic-excluded-pairing-value';
  const privateValues = [sentinel, news.id, music.id, video.id, icon];
  let leaked = false;
  page.on('console', (message) => {
    if (privateValues.some((value) => message.text().includes(value)))
      leaked = true;
  });
  await page.evaluate(
    async ({ inventory, config, state, sentinel }) => {
      window.TV_APPS = inventory;
      window.CONFIG = config;
      window.CYTVProductGeneration = 1;
      window.SystemUpdates = null;
      window.RootUpdates.rpc = () => Promise.resolve(null);
      await HomeBrowserProfile.restore(state);
      localStorage.setItem('foreign.pairing', sentinel);
    },
    { inventory, config, state, sentinel }
  );
  await page.addScriptTag({ content: source.toString('utf8') });
  await page.waitForFunction(() => window.RootLauncherRendered === true);
  const captures = await page.evaluate(async () => {
    const standalone = await RootProfile.capture();
    const system = await RootProfile.capture({ system: true });
    return {
      standalone,
      system,
      generation2: {
        ...system,
        browserState: await HomeBrowserProfile.capture()
      }
    };
  });
  assert.equal(JSON.stringify(captures).includes(sentinel), false);
  assert.equal(leaked, false);
  assert.deepEqual(captures.standalone, {
    schema: 1,
    inventory,
    config,
    settings: { 'tvhome.order': order, 'tvhome.language': 'ru' }
  });
  const { catalogConfirmed, ...transferLayout } = layout;
  assert.deepEqual(
    JSON.parse(captures.system.settings['tvhome.layout']),
    transferLayout
  );
  assert.deepEqual(captures.system.inventory.apps, layout.catalog);
  assert.deepEqual(captures.generation2.browserState, state);

  // Use stdio so the fixture is private even when the test runner captures logs.
  const report = spawnSync(
    process.env.PYTHON || 'python3',
    [path.join(__dirname, 'validate_standalone_capture.py')],
    {
      cwd: root,
      input: JSON.stringify(captures),
      encoding: 'utf8',
      timeout: 10000
    }
  );
  assert.ifError(report.error);
  assert.equal(
    report.status,
    0,
    'Profile validator or offline screensaver check failed'
  );
  assert.ok(
    report.stdout === '' && report.stderr === '',
    'Profile validator emitted output'
  );

  async function restoreStandalone() {
    await page.reload();
    await page.evaluate((profile) => {
      window.CYTVProductGeneration = 1;
      window.SystemUpdates = null;
      window.ROOT_VERSION = '0.27.0';
      window.RootUpdates.rpc = (method) =>
        Promise.resolve(
          method === 'restoreProfile'
            ? {
                profile,
                phase: 'complete',
                transaction: 'b'.repeat(32),
                version: window.ROOT_VERSION
              }
            : null
        );
    }, captures.standalone);
    await page.addScriptTag({ content: source.toString('utf8') });
    await page.waitForFunction(() => window.RootLauncherRendered === true);
  }

  // The first standalone restore also resets appearance on an intact origin.
  await restoreStandalone();
  const retained = { ...state, local: { ...state.local } };
  delete retained.local['tvhome.columns.v1'];
  delete retained.local['tvhome.theme.choice.v1'];
  delete retained.local['tvhome.wallpaper.preferences.v1'];
  assert.deepEqual(
    await page.evaluate(() => HomeBrowserProfile.capture()),
    retained
  );

  // Destroy the source origin before each restore so surviving keys cannot mask a gap.
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Storage.clearDataForOrigin', { origin, storageTypes: 'all' });
  await restoreStandalone();
  const recovered = await page.evaluate(async () => {
    const library = AppLibrary.create(
      localStorage,
      window.TV_APPS.apps,
      window.CONFIG
    );
    return {
      browser: await HomeBrowserProfile.capture(),
      inventory: window.TV_APPS,
      config: window.CONFIG,
      showAddApp: library.showAddApp(),
      visible: library.visible().map((app) => app.id)
    };
  });
  assert.deepEqual(recovered, {
    browser: {
      schema: 1,
      local: { 'tvhome.order': order, 'tvhome.language': 'ru' },
      themes: [],
      wallpapers: []
    },
    inventory,
    config,
    showAddApp: true,
    visible: [music.id, video.id]
  });

  await cdp.send('Storage.clearDataForOrigin', { origin, storageTypes: 'all' });
  await page.reload();
  assert.deepEqual(await page.evaluate(() => HomeBrowserProfile.capture()), {
    schema: 1,
    local: {},
    themes: [],
    wallpapers: []
  });
  await page.evaluate(
    (saved) => HomeBrowserProfile.restore(saved),
    captures.generation2.browserState
  );
  assert.deepEqual(
    await page.evaluate(() => HomeBrowserProfile.capture()),
    state
  );
  assert.equal(
    await page.evaluate(() => localStorage.getItem('foreign.pairing')),
    null
  );
  assert.equal(leaked, false);
  await cdp.send('Storage.clearDataForOrigin', { origin, storageTypes: 'all' });
  await cdp.detach();
  await page.reload();
};
