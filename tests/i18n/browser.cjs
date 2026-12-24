const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const base = process.env.PREVIEW_URL || 'http://127.0.0.1:8876';
(async () => {
  const browser = await chromium.launch({ headless: true, channel: 'chrome' });
  try {
    const samples = {
      en: 'Settings',
      cs: 'Nastavení',
      de: 'Einstellungen',
      es: 'Ajustes',
      'pt-BR': 'Configurações',
      fr: 'Paramètres',
      hu: 'Beállítások',
      it: 'Impostazioni',
      ko: '설정',
      hi: 'सेटिंग्स',
      pl: 'Ustawienia',
      ro: 'Setări',
      ru: 'Настройки',
      'zh-Hans': '设置',
      'zh-Hant': '設定'
    };
    for (const edition of ['launcher', 'root-launcher'])
      for (const [locale, label] of Object.entries(samples)) {
        const context = await browser.newContext({
          viewport: { width: 1920, height: 1080 },
          locale: locale === 'hu' ? 'hu-HU' : locale
        });
        const page = await context.newPage(),
          errors = [];
        page.on('pageerror', (e) => errors.push(e.message));
        page.on('response', (r) => {
          if (r.status() >= 400 && r.url().includes('/fonts/'))
            errors.push('Font resource failed: ' + r.url());
        });
        await page.goto(base + '/' + edition + '/index.html');
        await page.locator('#tiles .add-app').waitFor();
        await page.evaluate(() => document.fonts.ready);
        assert.equal(await page.locator('html').getAttribute('lang'), locale);
        assert(
          await page
            .locator('#topButtons')
            .evaluate((el) => el.getBoundingClientRect().right <= 1809),
          'localized date must keep shortcuts inside header'
        );
        assert.equal(
          await page.locator('#btnSettings span').textContent(),
          label
        );
        if (locale.indexOf('zh-') === 0) {
          const client = await context.newCDPSession(page);
          await client.send('DOM.enable');
          await client.send('CSS.enable');
          const document = await client.send('DOM.getDocument'),
            node = await client.send('DOM.querySelector', {
              nodeId: document.root.nodeId,
              selector: '#btnSettings span'
            });
          const { fonts } = await client.send('CSS.getPlatformFontsForNode', {
            nodeId: node.nodeId
          });
          assert(
            fonts.some(
              (font) =>
                font.isCustomFont &&
                font.familyName ===
                  'Noto Sans ' + (locale === 'zh-Hans' ? 'SC' : 'TC') &&
                font.glyphCount > 0
            ),
            'Chinese settings must render with the packaged script font: ' +
              JSON.stringify(fonts)
          );
          await client.detach();
        }
        if (locale === 'en' || locale === 'zh-Hant') {
          await page.evaluate(() => {
            const node = document.createElement('span');
            node.id = 'fontFallbackProbe';
            node.textContent = '简體';
            document.body.append(node);
            getComputedStyle(node).fontFamily;
          });
          await page.evaluate(() => document.fonts.ready);
          const client = await context.newCDPSession(page);
          await client.send('DOM.enable');
          await client.send('CSS.enable');
          const document = await client.send('DOM.getDocument'),
            node = await client.send('DOM.querySelector', {
              nodeId: document.root.nodeId,
              selector: '#fontFallbackProbe'
            });
          const { fonts } = await client.send('CSS.getPlatformFontsForNode', {
            nodeId: node.nodeId
          });
          assert(
            fonts.some(
              (font) =>
                font.isCustomFont &&
                font.familyName === 'Noto Sans SC' &&
                font.glyphCount > 0
            ),
            'shared Simplified glyph uses packaged SC fallback in ' +
              locale +
              ': ' +
              JSON.stringify(fonts)
          );
          if (locale === 'zh-Hant')
            assert(
              fonts.some(
                (font) =>
                  font.isCustomFont &&
                  font.familyName === 'Noto Sans TC' &&
                  font.glyphCount > 0
              ),
              'Traditional glyph retains its preferred TC face'
            );
          await client.detach();
          await page
            .locator('#fontFallbackProbe')
            .evaluate((node) => node.remove());
        }
        assert(
          (await page.locator('#tiles .item .name').allTextContents()).includes(
            'YouTube'
          ),
          'third-party app names must not be translated'
        );
        if (locale === 'en')
          await page.evaluate(() => {
            const Bridge = window.PalmServiceBridge;
            window.languagePendingStatus = [];
            window.PalmServiceBridge = function () {
              const bridge = new Bridge();
              this.cancel = () => bridge.cancel();
              this.call = (uri, payload) => {
                bridge.onservicecallback = (raw) => {
                  const reply = () => this.onservicecallback(raw);
                  if (/\/(?:status|homeStatus)$/.test(uri))
                    languagePendingStatus.push(reply);
                  else reply();
                };
                bridge.call(uri, payload);
              };
            };
          });
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=language]').click();
        assert.equal(
          await page.locator('#settingsLanguageChoices button').count(),
          16,
          'languages are directly available in the category'
        );
        assert.equal(
          await page.locator('#languagePicker').isVisible(),
          false,
          'no extra modal is needed'
        );
        assert(
          await page
            .locator(
              edition === 'launcher' ? '#renewalPanel' : '.root-settings'
            )
            .evaluate((el) => getComputedStyle(el).fontFamily.includes('CYTV')),
          'settings retain packaged language fonts'
        );
        for (const [code, font] of [
          ['zh-Hans', 'CYTV NotoSansSC'],
          ['zh-Hant', 'CYTV NotoSansTC']
        ])
          assert(
            (
              await page
                .locator(
                  '#settingsLanguageChoices [data-language="' + code + '"]'
                )
                .evaluate((el) => getComputedStyle(el).fontFamily)
            ).includes(font),
            'Chinese option retains its script font in ' + locale
          );
        await page.keyboard.press('ArrowRight');
        assert.equal(
          await page.evaluate(() => document.activeElement.dataset.language),
          'auto'
        );
        if (locale === 'en') {
          await page.waitForFunction(() => languagePendingStatus.length > 0);
          await page.evaluate(() =>
            languagePendingStatus.splice(0).forEach((reply) => reply())
          );
          assert.equal(
            await page.evaluate(() => document.activeElement.dataset.language),
            'auto',
            'late settings status preserves inline language focus'
          );
        }
        await page.keyboard.press('ArrowDown');
        assert.equal(
          await page.evaluate(() => document.activeElement.dataset.language),
          'en'
        );
        await page.keyboard.press('ArrowRight');
        assert.equal(
          await page.evaluate(() => document.activeElement.dataset.language),
          'cs'
        );
        await page.keyboard.press('ArrowLeft');
        assert.equal(
          await page.evaluate(() => document.activeElement.dataset.language),
          'en'
        );
        await page.keyboard.press('Escape');
        assert.equal(
          await page.evaluate(() =>
            document.activeElement.getAttribute('data-category')
          ),
          'language'
        );
        const target = locale === 'en' ? 'hu' : locale === 'ro' ? 'cs' : 'ro';
        await page.locator('[data-language="' + target + '"]').click();
        await page.waitForFunction(
          (code) => document.documentElement.lang === code,
          target
        );
        await page.locator('#tiles .add-app').waitFor();
        assert.equal(
          await page.evaluate(() => localStorage.getItem('tvhome.language')),
          target
        );
        await page.reload();
        await page.locator('#tiles .add-app').waitFor();
        assert.equal(await page.locator('html').getAttribute('lang'), target);
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=language]').click();
        await page.locator('[data-language="auto"]').click();
        await page.waitForFunction(
          (code) => document.documentElement.lang === code,
          locale
        );
        await page.locator('#tiles .add-app').waitFor();
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=language]').click();
        await page
          .locator('#settingsLanguageChoices')
          .waitFor({ state: 'visible' });
        await page.screenshot({
          path: '/tmp/cytv-settings-' + edition + '-' + locale + '.png'
        });
        assert.deepEqual(errors, [], locale + ' browser errors');
        await context.close();
      }
    console.log(
      'PASS fifteen TV languages, app name preservation, inline remote navigation, persisted override and automatic reset'
    );
    for (const edition of ['launcher', 'root-launcher']) {
      const context = await browser.newContext({
        viewport: { width: 1280, height: 720 },
        locale: 'da-DK',
        timezoneId: 'UTC'
      });
      const page = await context.newPage();
      await page.clock.setFixedTime(new Date('2026-11-07T13:40:36Z'));
      await page.goto(base + '/' + edition + '/index.html');
      await page.locator('#tiles .add-app').waitFor();
      assert.equal(await page.locator('html').getAttribute('lang'), 'en');
      assert.equal(await page.locator('#clock').textContent(), '13:40');
      await page.locator('#btnSettings').click();
      const format = page.getByRole('group', { name: 'Clock format' });
      const automatic = format.getByRole('button', {
        name: 'Automatic (TV locale)'
      });
      const twelve = format.getByRole('button', { name: '12-hour' });
      const twentyFour = format.getByRole('button', { name: '24-hour' });
      assert.equal(await automatic.getAttribute('aria-pressed'), 'true');
      assert.equal(
        await automatic.locator('.settings-clock-example').textContent(),
        '13:40'
      );
      assert.equal(
        await twelve.locator('.settings-clock-example').textContent(),
        '1:40 PM'
      );
      assert.equal(
        await twentyFour.locator('.settings-clock-example').textContent(),
        '13:40'
      );
      await automatic.focus();
      await page.keyboard.press('ArrowRight');
      assert.equal(
        await twelve.evaluate((el) => el === document.activeElement),
        true
      );
      assert.equal(await automatic.getAttribute('aria-pressed'), 'true');
      assert.equal(await twelve.getAttribute('aria-pressed'), 'false');
      await page.keyboard.press('Enter');
      assert.equal(await twelve.getAttribute('aria-pressed'), 'true');
      assert.equal(
        await automatic.locator('.settings-clock-example').textContent(),
        '13:40'
      );
      assert.equal(await page.locator('#clock').textContent(), '1:40 PM');
      if (edition === 'launcher') {
        await page.locator('[data-category=developer]').click();
        await page
          .locator('#renewalHistory')
          .filter({ hasText: '1:40:36 PM' })
          .waitFor({
            state: 'attached'
          });
      }
      await page.reload();
      await page.locator('#tiles .add-app').waitFor();
      assert.equal(await page.locator('#clock').textContent(), '1:40 PM');
      await page.locator('#btnSettings').click();
      assert.equal(await twelve.getAttribute('aria-pressed'), 'true');
      await twentyFour.click();
      assert.equal(await page.locator('#clock').textContent(), '13:40');
      assert.equal(await twentyFour.getAttribute('aria-pressed'), 'true');
      await automatic.click();
      assert.equal(await automatic.getAttribute('aria-pressed'), 'true');
      assert.equal(await page.locator('#clock').textContent(), '13:40');
      await context.close();
    }
    console.log(
      'PASS clock formats, remote activation and persistence in both Home editions'
    );
    for (const edition of ['launcher', 'root-launcher']) {
      const context = await browser.newContext({
        viewport: { width: 1280, height: 720 },
        locale: 'ru'
      });
      await context.addInitScript(() => {
        window.Intl = undefined;
        Date.prototype.toLocaleTimeString = function () {
          return '10:57:36 PM GMT+04:00';
        };
      });
      const page = await context.newPage();
      await page.goto(base + '/' + edition + '/index.html');
      await page.locator('#tiles .add-app').waitFor();
      await page.evaluate(() => document.fonts.ready);
      assert.match(await page.locator('#clock').textContent(), /^\d{2}:\d{2}$/);
      assert.equal(await page.locator('#ampm').textContent(), '');
      assert(
        await page.evaluate(() => {
          const clock = document
            .getElementById('clock')
            .getBoundingClientRect();
          const buttons = document
            .getElementById('topButtons')
            .getBoundingClientRect();
          return clock.right <= buttons.left;
        }),
        edition + ' legacy clock must not overlap header shortcuts'
      );
      await context.close();
    }
    console.log('PASS compact clock without Intl in both 720p Home editions');
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
