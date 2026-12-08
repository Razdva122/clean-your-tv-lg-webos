'use strict';
const { assert, fs, path, chromium, stage } = require('./browser.cjs'),
  http = require('node:http');
const entry = require('../../scripts/check-theme-submissions.cjs')
  .loadRegistry()
  .find((e) => e.record.title === 'Channel');
(async () => {
  const site = stage(),
    server = http.createServer((req, res) => {
      const f = path.resolve(
        site,
        '.' + new URL(req.url, 'http://localhost').pathname
      );
      if (!f.startsWith(site + path.sep) || !fs.existsSync(f))
        return res.writeHead(404).end();
      res.end(fs.readFileSync(f));
    });
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  try {
    await new Promise((resolve, reject) =>
      server.once('error', reject).listen(0, '127.0.0.1', resolve)
    );
    for (const edition of ['launcher', 'root-launcher']) {
      const p = await browser.newPage();
      await p.route('https://da.gd/**', (r) =>
        r.fulfill({
          body: entry.record.descriptorUrl + '\n',
          contentType: 'text/plain'
        })
      );
      await p.route('https://raw.githubusercontent.com/**', (r) => {
        const name = new URL(r.request().url()).pathname
            .split('/')
            .slice(4)
            .join('/'),
          base = entry.record.descriptorUrl.slice(
            0,
            entry.record.descriptorUrl.lastIndexOf('/') + 1
          ),
          relative = r.request().url().slice(base.length);
        if (!entry.files.includes(relative)) return r.abort();
        return r.fulfill({
          body: fs.readFileSync(path.resolve('showcase', entry.base, relative))
        });
      });
      await p.goto(
        'http://127.0.0.1:' +
          server.address().port +
          '/' +
          edition +
          '/index.html'
      );
      await p.locator('#tiles .focused').waitFor();
      await p.locator('#btnSettings').click();
      await p.locator('[data-category=themes]').click();
      await p.locator('#themeAdd').click();
      await p.locator('#themeAddUrl').click();
      await p.locator('#themeUrl').fill('102300a209');
      assert.match(
        await p.locator('#themeUrlHint').innerText(),
        /https:\/\/da.gd\/102300a209/
      );
      await p.locator('#themeLoad').click();
      await p
        .locator('#homeThemePanel')
        .getByRole('button', { name: /Channel/ })
        .click();
      await p.locator('.theme-option').filter({ hasText: 'Channel' }).waitFor();
      assert.equal(
        await p.evaluate(() => ThemeManager.current().id),
        'builtin:classic'
      );
      console.log(
        'PASS bare ID hint, lookup and package installation: ' + edition
      );
      await p.close();
    }
  } finally {
    try {
      await browser.close();
    } finally {
      if (server.listening) await new Promise((r) => server.close(r));
    }
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
