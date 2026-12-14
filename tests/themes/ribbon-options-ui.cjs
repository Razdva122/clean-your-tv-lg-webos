'use strict';
const { assert, fs, path, chromium, stage, open } = require('./browser.cjs');
const fixture = require('./fixtures/valid-manifest.json');
const ribbon = {
  left: 340,
  right: 84,
  bottom: 0,
  cardHeight: 180,
  gap: 0,
  skewDeg: -13,
  focusLift: 36,
  shortcuts: 'bottom-left',
  edgeNavigation: 'shortcuts',
  labels: 'focused-above',
  showClock: false
};
(async () => {
  const site = stage(),
    browser = await chromium.launch({
      headless: true,
      channel: process.env.BROWSER_CHANNEL || 'chrome'
    });
  try {
    for (const edition of ['launcher', 'root-launcher']) {
      const { page, errors } = await open(browser, site, edition);
      try {
        async function apply(options = ribbon) {
          await page.evaluate(
            ({ fixture, options }) => {
              const manifest = JSON.parse(JSON.stringify(fixture));
              manifest.layout = {
                preset: 'scenic-grid',
                columns: 8,
                allowColumnOverride: false,
                spacingScale: 1,
                textScale: 1,
                focusScale: 1.1,
                ribbon: options
              };
              manifest.requires.capabilities.push('ribbon-layout-v1');
              ThemeRuntime.apply({
                manifest,
                rules: { schemaVersion: 1, rules: [] },
                assetHandles: {}
              });
            },
            { fixture, options }
          );
        }
        await apply();
        const rejection = await page.evaluate(
          ({ fixture, ribbon }) => {
            const before =
                document.getElementById('ctv-theme-style').textContent,
              state = JSON.stringify(HomeLayoutState.state()),
              support = HomeLayoutState.supportsRibbonOptions;
            HomeLayoutState.supportsRibbonOptions = false;
            const manifest = JSON.parse(JSON.stringify(fixture));
            manifest.layout = {
              preset: 'scenic-grid',
              columns: 8,
              allowColumnOverride: false,
              spacingScale: 1,
              textScale: 1,
              focusScale: 1.1,
              ribbon
            };
            manifest.requires.capabilities.push('ribbon-layout-v1');
            let message = '';
            try {
              ThemeRuntime.apply({
                manifest,
                rules: { schemaVersion: 1, rules: [] }
              });
            } catch (e) {
              message = e.message;
            }
            HomeLayoutState.supportsRibbonOptions = support;
            return {
              message,
              unchanged:
                before ===
                  document.getElementById('ctv-theme-style').textContent &&
                state === JSON.stringify(HomeLayoutState.state())
            };
          },
          { fixture, ribbon }
        );
        assert.match(rejection.message, /unsupported ribbon options/);
        assert.equal(rejection.unchanged, true);
        const items = page.locator('#tiles .item'),
          selected = () =>
            items.evaluateAll((ns) =>
              ns.findIndex((n) => n.classList.contains('focused'))
            );
        assert.equal(await page.locator('#timeRow').isVisible(), false);
        assert.equal(await page.locator('#hero').isVisible(), false);
        assert.equal(
          await page.locator('#tiles .name:visible').count(),
          1,
          'only selected caption is visible'
        );
        await page.screenshot({
          path: path.resolve('build/ribbon-options-' + edition + '.png'),
          animations: 'disabled'
        });
        const original = await page
          .locator('#tiles img')
          .evaluateAll((ns) => ns.map((n) => n.src));
        for (let i = 0; i < (await items.count()); i++) {
          const bounds = await page
            .locator('#tiles .item .card')
            .evaluateAll((ns) =>
              ns
                .filter(
                  (n) =>
                    Number(n.parentNode.getAttribute('data-ribbon-slot')) <
                    HomeLayoutState.state().columns
                )
                .map((n) => n.getBoundingClientRect().toJSON())
            );
          assert(
            bounds.every(
              (b) =>
                b.x >= 0 && b.y >= 0 && b.right <= 1920.1 && b.bottom <= 1080.1
            ),
            'every complete card stays onscreen; next card is a clipped continuation'
          );
          const box = await page.locator('#tiles .focused .card').boundingBox();
          assert(
            box.x >= 0 &&
              box.y >= 0 &&
              box.x + box.width <= 1920.1 &&
              box.y + box.height <= 1080.1,
            'focused card entirely onscreen'
          );
          assert(
            Math.abs(box.y + box.height - 1080) < 1,
            'focused card keeps bottom alignment'
          );
          await page.keyboard.press('ArrowRight');
        }
        // Logical app zero is now in the middle of a scrolled window, so both adjacent arrows stay in the ribbon.
        while ((await selected()) !== 0)
          await page.keyboard.press('ArrowRight');
        assert(
          Number(await items.first().getAttribute('data-ribbon-slot')) >= 2,
          'logical zero is not the visible left edge after wrapping'
        );
        const beforeZero = (await items.count()) - 1;
        await page.keyboard.press('ArrowLeft');
        assert.equal(
          await selected(),
          beforeZero,
          'Left from logical zero in the middle selects its visible neighbor'
        );
        await page.keyboard.press('ArrowRight');
        assert.equal(
          await selected(),
          0,
          'Right returns to logical zero without leaving the visible row'
        );
        const edge = await items.evaluateAll((ns) =>
            ns.findIndex((n) => n.getAttribute('data-ribbon-slot') === '0')
          ),
          windowBefore = await items.evaluateAll((ns) =>
            ns.map((n) => n.getAttribute('data-ribbon-slot'))
          );
        await items.nth(edge).hover();
        await page.keyboard.press('ArrowLeft');
        assert.equal(await page.locator('#btnSettings.focused').count(), 1);
        assert.deepEqual(
          await items.evaluateAll((ns) =>
            ns.map((n) => n.getAttribute('data-ribbon-slot'))
          ),
          windowBefore,
          'entering shortcuts preserves the visible ribbon window'
        );
        await page.keyboard.press('ArrowRight');
        assert.equal(
          await selected(),
          edge,
          'Settings returns to the same visible left-edge card'
        );
        assert.deepEqual(
          await items.evaluateAll((ns) =>
            ns.map((n) => n.getAttribute('data-ribbon-slot'))
          ),
          windowBefore
        );
        await page.keyboard.press('ArrowLeft');
        await page.keyboard.press('ArrowLeft');
        assert.equal(await page.locator('#btnWifi.focused').count(), 1);
        await page.keyboard.press('ArrowLeft');
        await page.keyboard.press('Enter');
        const input = await page.locator('#inputsPanel').boundingBox();
        assert(
          input.y >= 0 && input.y + input.height < 1080,
          'inputs opens above shortcuts'
        );
        await page.keyboard.press('Escape');
        await page.keyboard.press('ArrowRight');
        await page.keyboard.press('ArrowRight');
        await page.keyboard.press('ArrowRight');
        await page.evaluate(() => {
          window.originalInputs = TV_APPS.inputs;
          TV_APPS.inputs = Array.from({ length: 16 }, (_, i) => ({
            label: 'HDMI ' + (i + 1),
            appId: 'preview.hdmi' + i
          }));
        });
        await page.locator('#btnInputs').click();
        for (let i = 0; i < 15; i++) await page.keyboard.press('ArrowDown');
        const scrolledInput = await page
          .locator('#inputsPanel .focused')
          .evaluate((n) => {
            const b = n.getBoundingClientRect(),
              p = n.parentNode.getBoundingClientRect();
            return {
              inside: b.top >= p.top && b.bottom <= p.bottom,
              scroll: n.parentNode.scrollTop
            };
          });
        assert(
          scrolledInput.inside && scrolledInput.scroll > 0,
          'long input lists scroll the remote-selected row into view'
        );
        await page.keyboard.press('Escape');
        await page.evaluate(() => {
          TV_APPS.inputs = window.originalInputs;
          delete window.originalInputs;
        });
        while ((await selected()) !== 0)
          await page.keyboard.press('ArrowRight');
        await apply();
        await items.nth(3).hover();
        assert.equal(await selected(), 3);
        await page.mouse.wheel(100, 0);
        await page.waitForTimeout(200);
        assert.equal(await selected(), 4);
        await page.evaluate(() => {
          window.launches = [];
          const call = PalmServiceBridge.prototype.call;
          PalmServiceBridge.prototype.call = function (uri, raw) {
            if (uri === 'luna://com.webos.applicationManager/launch') {
              launches.push(JSON.parse(raw).id);
              return;
            }
            return call.apply(this, arguments);
          };
        });
        await page.keyboard.down('Enter');
        await page.mouse.wheel(100, 0);
        await page.waitForTimeout(170);
        await page.keyboard.up('Enter');
        assert.deepEqual(await page.evaluate(() => launches), [
          await items.nth(4).getAttribute('data-app-id')
        ]);
        await page.keyboard.down('Enter');
        await items.nth(2).hover();
        assert.equal(await selected(), 2);
        await page.keyboard.up('Enter');
        assert.equal(
          await page.evaluate(() => launches.length),
          1,
          'hover cancels pending OK'
        );
        await items.nth(4).hover();
        await page.keyboard.down('Enter');
        await page.mouse.wheel(100, 0);
        await page.waitForTimeout(200);
        assert.equal(await selected(), 4, 'wheel cannot retarget OK');
        await page.waitForTimeout(500);
        await page.keyboard.up('Enter');
        await page.keyboard.press('ArrowRight');
        await page.keyboard.press('Escape');
        assert.equal(await selected(), 4);
        await page.locator('#btnSettings').click();
        assert.equal(
          await page.locator('#ctv-theme-style').evaluate((n) => n.disabled),
          true
        );
        assert.equal(
          await page
            .locator('#tiles .card')
            .first()
            .evaluate((n) => getComputedStyle(n).transform),
          'none'
        );
        await page.keyboard.press('Escape');
        await apply({
          ...ribbon,
          left: 180,
          right: 180,
          bottom: 100,
          cardHeight: 140,
          gap: 12,
          skewDeg: 9,
          focusLift: 20,
          shortcuts: 'header',
          edgeNavigation: 'wrap',
          labels: 'below',
          showClock: true
        });
        assert.equal(await page.locator('#timeRow').isVisible(), true);
        await page.keyboard.press('ArrowLeft');
        assert.equal(await page.locator('#topButtons .focused').count(), 0);
        const labels = await page
          .locator('#tiles .item .name')
          .evaluateAll((ns) =>
            ns
              .filter(
                (n) => getComputedStyle(n.parentNode).visibility !== 'hidden'
              )
              .map((n) => n.getBoundingClientRect().toJSON())
          );
        assert(
          labels.every((b) => b.y >= 0 && b.bottom <= 1080.1),
          'below captions fit reserved bottom space, including focused card'
        );
        assert.deepEqual(
          await page
            .locator('#tiles img')
            .evaluateAll((ns) => ns.map((n) => n.src)),
          original
        );
        await apply({ ...ribbon, iconScale: 0.65 });
        const compact = await page
          .locator('#tiles img')
          .first()
          .evaluate((n) => {
            const s = getComputedStyle(n),
              card = n.parentNode;
            return {
              width: parseFloat(s.width),
              height: parseFloat(s.height),
              left: parseFloat(s.left),
              top: parseFloat(s.top),
              cardWidth: card.clientWidth
            };
          });
        assert(
          Math.abs(compact.width - compact.cardWidth * 0.65) < 1,
          'ribbon icon width follows generic iconScale'
        );
        assert.equal(compact.height, 117);
        assert.equal(compact.top, 31.5);
        assert(Math.abs(compact.left - compact.cardWidth * 0.175) < 1);
        const svgSource = await page
          .locator('.add-app svg')
          .evaluate((n) => n.innerHTML);
        while ((await selected()) !== (await items.count()) - 1)
          await page.keyboard.press('ArrowRight');
        const add = await page.locator('.add-app svg').evaluate((n) => {
          const s = getComputedStyle(n),
            b = n.getBoundingClientRect(),
            c = n.parentNode.getBoundingClientRect();
          return {
            width: parseFloat(s.width),
            height: parseFloat(s.height),
            inside:
              b.left >= c.left &&
              b.right <= c.right &&
              b.top >= c.top &&
              b.bottom <= c.bottom,
            transform: s.transform,
            source: n.innerHTML
          };
        });
        assert(
          Math.abs(add.width - 41.6) < 0.1 && Math.abs(add.height - 41.6) < 0.1,
          'Add app preserves its original 64px SVG base at generic iconScale'
        );
        assert.equal(add.inside, true);
        assert.notEqual(
          add.transform,
          'none',
          'Add app counter-skews with app icons'
        );
        assert.equal(add.source, svgSource);
        assert.deepEqual(
          await page
            .locator('#tiles img')
            .evaluateAll((ns) => ns.map((n) => n.src)),
          original,
          'compact icons retain original sources'
        );
        await page.screenshot({
          path: path.resolve(
            'build/ribbon-options-compact-' + edition + '.png'
          ),
          animations: 'disabled'
        });
        await page.evaluate(() => ThemeRuntime.reset());
        assert.equal(
          await page.locator('#homeSurface').getAttribute('data-ribbon'),
          null
        );
        assert.equal(
          await items.first().evaluate((n) => n.style.pointerEvents),
          ''
        );
        assert.deepEqual(errors, []);
        console.log('PASS configurable ribbon: ' + edition);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
