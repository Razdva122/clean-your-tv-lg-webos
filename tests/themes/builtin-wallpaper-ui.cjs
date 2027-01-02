const { chromium, fs, path } = require('./browser.cjs'),
  assert = require('node:assert/strict'),
  http = require('node:http');

// Keep Chrome's real decoder and load events. Model only the intrinsic size
// reported for UHD poster blobs on the webOS 26 TV in #1249.
function simulateReducedPosters() {
  const proto = HTMLImageElement.prototype;
  const width = Object.getOwnPropertyDescriptor(proto, 'naturalWidth').get;
  const height = Object.getOwnPropertyDescriptor(proto, 'naturalHeight').get;
  for (const [name, read] of [
    ['naturalWidth', width],
    ['naturalHeight', height]
  ]) {
    Object.defineProperty(proto, name, {
      get() {
        const reduced =
          this.src.startsWith('blob:') &&
          width.call(this) === 3840 &&
          height.call(this) === 2160;
        return read.call(this) / (reduced ? 2 : 1);
      }
    });
  }
}

async function applyPhoto({ source, width, height }) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const data = canvas.toDataURL('image/jpeg').split(',')[1];
  const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
  await PersonalWallpaper.receive({
    schemaVersion: 1,
    kind: 'wallpaper',
    source,
    image: {
      mediaType: 'image/jpeg',
      width,
      height,
      size: bytes.length,
      sha256: ThemeData.hash(bytes),
      data
    },
    variants: []
  });
  await PersonalWallpaper.apply();
}

async function checkRibbonAndPersonalRestore(page) {
  await page.evaluate(() =>
    ThemeManager.selectInstalled({ id: 'builtin:ribbon' })
  );
  await page.evaluate(applyPhoto, {
    source: 'cytv',
    width: 3840,
    height: 2160
  });
  await page.reload();
  await page.locator('#tiles .focused').waitFor();
  await page.evaluate(() => HomeUIReady);
  assert.equal(
    await page.evaluate(() => ThemeManager.current().id),
    'builtin:ribbon'
  );
  const restored = await page.evaluate(() => HomeWallpaper.state());
  assert.equal(restored.origin, 'cytv');
  assert.deepEqual([restored.posterWidth, restored.posterHeight], [3840, 2160]);
  await page.evaluate(async () => {
    await PersonalWallpaper.select('theme');
    await PersonalWallpaper.selectMedia('photo');
  });
  assert.equal(
    await page.evaluate(() => HomeWallpaper.state().source),
    'personal'
  );
}

// Exercise the external package and offline cache paths with a static UHD
// wallpaper. The preview server supplies the repository's reviewed snapshot.
async function checkDownloadedTheme(page) {
  const id = 'github:axistem-dev/neon86-theme:neon86';
  await page.evaluate(async (id) => {
    const { packages } = await fetch('/preview/themes.json').then((r) =>
      r.json()
    );
    const pack = await fetch('/preview/' + packages[id]).then((r) => r.json());
    const installed = await ThemeManager.installEnvelope(pack);
    await ThemeManager.selectInstalled(installed);
  }, id);
  await page.reload();
  await page.locator('#tiles .focused').waitFor();
  await page.evaluate(() => HomeUIReady);
  assert.equal(await page.evaluate(() => ThemeManager.current().id), id);
  const wallpaper = await page.evaluate(() => HomeWallpaper.state());
  assert.equal(wallpaper.source, 'theme');
  assert.equal(wallpaper.posterWidth, 3840);
}

(async () => {
  const site = path.resolve('build/tests/builtin-wallpaper-site');
  require('node:child_process').execFileSync(process.env.PYTHON || 'python3', [
    'scripts/preview.py',
    '--build',
    site
  ]);
  const server = http.createServer((req, res) => {
    const file = path.resolve(
      site,
      '.' + new URL(req.url, 'http://localhost').pathname
    );
    if (!file.startsWith(site + path.sep) || !fs.existsSync(file))
      return res.writeHead(404).end();
    res.setHeader(
      'Content-Type',
      {
        '.js': 'application/javascript',
        '.html': 'text/html',
        '.css': 'text/css',
        '.json': 'application/json',
        '.mp4': 'video/mp4',
        '.jpg': 'image/jpeg'
      }[path.extname(file)] || 'application/octet-stream'
    );
    res.end(fs.readFileSync(file));
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    for (const edition of ['launcher', 'root-launcher']) {
      const page = await browser.newPage({
          viewport: { width: 1280, height: 720 },
          locale: 'en-US'
        }),
        errors = [];
      page.on('pageerror', (e) => errors.push(e.message));
      await page.addInitScript(() =>
        Object.defineProperty(window, 'WallpaperMediaCache', {
          configurable: true,
          get: () => undefined,
          set: () => {}
        })
      );
      await page.route(/^https:/, (r) => r.abort());
      await page.goto(
        'http://127.0.0.1:' +
          server.address().port +
          '/' +
          edition +
          '/index.html'
      );
      await page.locator('#tiles .focused').waitFor();
      await page.evaluate(() => HomeUIReady);
      await page.locator('#btnSettings').click();
      await page.locator('[data-category=wallpapers]').click();
      assert.equal(
        await page.locator('#wallpaperBuiltin-black-hole').count(),
        1,
        'Black Hole must be available independently of themes'
      );
      // A stalled video request must not hold up the poster or the next choice.
      const videos = /\/themes\/ribbon\/videos\/.*\.mp4$/;
      let release;
      const gate = new Promise((resolve) => {
        release = resolve;
      });
      await page.route(videos, async (route) => {
        await gate;
        await route.continue();
      });
      try {
        await page.locator('#wallpaperBuiltin-black-hole').click();
        await page.waitForFunction(
          () =>
            HomeWallpaper.state().source === 'builtin' &&
            HomeWallpaper.state().posterURL,
          null,
          { timeout: 5000 }
        );
        await page.locator('#wallpaperSourceTheme').click();
        await page.waitForFunction(
          () => HomeWallpaper.state().source === 'theme',
          null,
          { timeout: 5000 }
        );
      } finally {
        release();
        await page.unroute(videos);
      }
      await page.locator('#wallpaperBuiltin-black-hole').click();
      await page.waitForFunction(
        () => HomeWallpaper.state().source === 'builtin'
      );
      assert.match(
        await page.locator('#wallpaperSourceInfo').textContent(),
        /Xecutioner/
      );
      await page.evaluate(simulateReducedPosters);
      await page.addInitScript(simulateReducedPosters);
      await page.evaluate(async () => {
        await ThemeManager.selectInstalled({ id: 'builtin:liquid-glass' });
        if (HomeWallpaper.state().source !== 'theme')
          throw Error('New theme did not restore its own wallpaper');
        await PersonalWallpaper.select('builtin:black-hole');
        ThemeManager.reset();
      });
      await page.reload();
      await page.locator('#tiles .focused').waitFor();
      await page.evaluate(() => HomeUIReady);
      await page.waitForFunction(
        () => HomeWallpaper.state().source === 'builtin'
      );
      assert.equal(
        await page.evaluate(() => HomeWallpaper.state().title),
        'Black Hole'
      );
      await page.evaluate(applyPhoto, {
        source: 'phone',
        width: 1280,
        height: 720
      });
      await page.evaluate(async () => {
        await PersonalWallpaper.select('builtin:black-hole');
        if (!PersonalWallpaper.state().installed)
          throw Error('Built-in replaced personal slot');
        await PersonalWallpaper.select('personal');
        if (HomeWallpaper.state().origin !== 'phone')
          throw Error('Personal wallpaper was lost');
        await PersonalWallpaper.select('builtin:black-hole');
        HomeWallpaper.setQuality('4k');
      });
      await page.waitForFunction(() => {
        const v = document.querySelector('video');
        return v && v.videoWidth === 3840 && v.currentTime > 1;
      });
      const result = await page.evaluate(() => ({
        source: HomeWallpaper.state().source,
        stream: WallpaperStream.state(),
        width: document.querySelector('video').videoWidth
      }));
      assert.equal(result.stream.mode, 'mse');
      await page.locator('#btnSettings').click();
      await page.locator('[data-category=wallpapers]').click();
      assert.equal(
        await page
          .locator('#wallpaperBuiltin-black-hole')
          .getAttribute('aria-pressed'),
        'true'
      );
      assert.ok(
        await page
          .locator('#homeWallpaperPanel')
          .evaluate((e) => e.scrollWidth <= e.clientWidth + 1)
      );
      await page.screenshot({
        path: 'build/tests/builtin-wallpaper-' + edition + '.png'
      });
      await checkRibbonAndPersonalRestore(page);
      await checkDownloadedTheme(page);
      assert.deepEqual(errors, []);
      await page.close();
      console.log(
        'PASS ' +
          edition +
          ': built-in media, author credit, UHD stream and reduced Black Hole, Ribbon and personal poster restore'
      );
    }
  } finally {
    await browser.close();
    await new Promise((r) => server.close(r));
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
