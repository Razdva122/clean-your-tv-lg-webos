// Classic's glow follows the focus at once, costs no gradient raster per press, and never
// covers a theme, a wallpaper or live TV.
const { assert, chromium, stage, open } = require('./browser.cjs');
const fixture = require('./fixtures/valid-manifest.json');

(async () => {
  const site = stage(process.env.THEME_STAGE || 'classic-glow'),
    browser = await chromium.launch({
      headless: true,
      channel: process.env.BROWSER_CHANNEL || 'chrome'
    });
  try {
    for (const edition of ['launcher', 'root-launcher']) {
      const { page, errors } = await open(browser, site, edition);
      try {
        await page.evaluate(() => {
          // Let this test see the real glow transition.
          Array.from(document.querySelectorAll('style'))
            .filter((el) => /transition: none !important/.test(el.textContent))
            .forEach((el) => el.remove());
          window.press = (code) =>
            ['keydown', 'keyup'].forEach((type) =>
              document.dispatchEvent(
                new KeyboardEvent(type, {
                  keyCode: code,
                  which: code,
                  bubbles: true,
                  cancelable: true
                })
              )
            );
          window.tint = () => document.getElementById('ambientTint');
          window.shown = () =>
            getComputedStyle(tint()).backgroundColor.replace(/\s/g, '');
          window.wanted = () => tint().style.backgroundColor.replace(/\s/g, '');
          window.visible = () => tint().getClientRects().length > 0;
        });

        const steps = await page.evaluate(async () => {
          const wait = (ms) => new Promise((done) => setTimeout(done, ms)),
            result = [];
          for (const code of [39, 39, 39, 37, 40, 38]) {
            const before = wanted();
            press(code);
            const target = wanted();
            await wait(260);
            result.push({ changed: before !== target, target, shown: shown() });
          }
          return result;
        });
        assert(
          steps.filter((step) => step.changed).length >= 3,
          'the press itself changes the colour: ' + JSON.stringify(steps)
        );
        steps.forEach((step) =>
          assert.equal(step.shown, step.target, 'and it settles within 260 ms')
        );

        // Fast browsing never pops: each new colour starts from the one on screen.
        const burst = await page.evaluate(async () => {
          const jumps = [];
          const shade = document.getElementById('ambientShade');
          const gradient = getComputedStyle(shade).backgroundImage;
          let stable = gradient.includes('radial-gradient');
          for (let i = 0; i < 12; i++) {
            const from = shown();
            press(i % 6 < 3 ? 39 : 37);
            jumps.push(from === shown());
            stable =
              stable &&
              getComputedStyle(shade).backgroundImage === gradient &&
              getComputedStyle(tint()).backgroundImage === 'none';
            await new Promise((done) => setTimeout(done, 60));
          }
          await new Promise((done) => setTimeout(done, 260));
          return { jumps, stable, settled: shown() === wanted() };
        });
        assert(burst.jumps.every(Boolean), 'no colour jump on a press');
        assert(burst.stable, 'Classic keeps the gradient on the fixed shade');
        assert(burst.settled);

        // Same picture as the gradient glow it replaces.
        await page.waitForTimeout(1600);
        const flat = await page.screenshot();
        await page.addStyleTag({
          content:
            '#homeSurface #ambientLive{display:none!important}' +
            '#homeSurface #ambientBase{display:block!important}'
        });
        const gradient = await page.screenshot();
        await page.evaluate(() => document.head.lastElementChild.remove());
        const diff = await page.evaluate(
          async (shots) => {
            const [a, b] = await Promise.all(
              shots.map(async (data) => {
                const image = new Image();
                image.src = 'data:image/png;base64,' + data;
                await image.decode();
                const canvas = document.createElement('canvas');
                canvas.width = image.width;
                canvas.height = image.height;
                const context = canvas.getContext('2d');
                context.drawImage(image, 0, 0);
                return context.getImageData(0, 0, image.width, image.height)
                  .data;
              })
            );
            let max = 0,
              lit = 0;
            for (let i = 0; i < a.length; i++) {
              max = Math.max(max, Math.abs(a[i] - b[i]));
              if (i % 4 < 3 && a[i] > 20) lit++;
            }
            return { max, lit };
          },
          [flat.toString('base64'), gradient.toString('base64')]
        );
        assert(diff.lit > 1000 && diff.max <= 3, JSON.stringify(diff));

        await page.emulateMedia({ reducedMotion: 'reduce' });
        const reduced = await page.evaluate(() => {
          const before = wanted();
          for (const code of [39, 39, 37, 37]) {
            press(code);
            if (wanted() !== before) break;
          }
          return {
            changed: wanted() !== before,
            immediate: shown() === wanted(),
            duration: getComputedStyle(tint()).transitionDuration
          };
        });
        assert.deepEqual(reduced, {
          changed: true,
          immediate: true,
          duration: '0s'
        });
        await page.emulateMedia({ reducedMotion: 'no-preference' });

        // The shade is opaque at its edges: it must vanish wherever something lies beneath.
        const states = await page.evaluate((fixture) => {
          const surface = document.getElementById('homeSurface'),
            body = document.body,
            before = body.getAttribute('data-home-presentation'),
            result = { classic: visible() };
          surface.classList.add('ctv-wallpaper-active');
          result.wallpaper = visible();
          surface.classList.remove('ctv-wallpaper-active');
          surface.classList.add('ctv-theme-suspended');
          result.suspended = visible();
          surface.classList.remove('ctv-theme-suspended');
          body.setAttribute('data-home-presentation', 'closed');
          result.closed = visible();
          body.setAttribute('data-home-presentation', 'overlay');
          result.overlay = visible();
          if (before === null) body.removeAttribute('data-home-presentation');
          else body.setAttribute('data-home-presentation', before);
          ThemeRuntime.apply({
            manifest: fixture,
            rules: { schemaVersion: 1, rules: [] },
            assetHandles: {}
          });
          result.theme = visible();
          result.themeLayers =
            document.getElementById('ambientA').getClientRects().length > 0;
          press(39);
          const target = wanted();
          ThemeRuntime.reset();
          result.back = visible() && wanted() === target;
          return result;
        }, fixture);
        assert.deepEqual(states, {
          classic: true,
          wallpaper: false,
          suspended: false,
          closed: false,
          overlay: false,
          theme: false,
          themeLayers: true,
          back: true
        });
        assert.deepEqual(errors, [], 'renderer errors');
        console.log('PASS instant Classic glow: ' + edition);
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
