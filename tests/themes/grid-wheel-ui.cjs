// Home wheel gestures keep their scroll anchor until deliberate pointer handoff.
const { assert, chromium, stage, open } = require('./browser.cjs');

(async () => {
  const site = stage();
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
    headless: true
  });
  try {
    for (const edition of ['launcher', 'root-launcher']) {
      for (const reducedMotion of ['no-preference', 'reduce']) {
        const { page, errors } = await open(browser, site, edition);
        await page.emulateMedia({ reducedMotion });
        await page.evaluate(() => {
          // Keep the gesture window deterministic even on a busy CI host.
          // CSS transitions still run; advance this clock only after settling.
          window.wheelTestNow = Date.now();
          Date.now = () => window.wheelTestNow;
          for (const style of document.querySelectorAll('style')) {
            if (style.textContent.startsWith('* { transition: none'))
              style.remove();
          }
          HomeLayoutState.setThemeLayout({
            preset: 'dock-grid',
            columns: 5,
            spacingScale: 1,
            textScale: 1,
            focusScale: 1.1,
            inputs: 'menu'
          });
        });
        const tiles = page.locator('#tiles > .item');
        const focusIndex = (index) =>
          page.waitForFunction(
            (index) =>
              document
                .querySelectorAll('#tiles > .item')
                [index].classList.contains('focused'),
            index
          );
        const waitForHeaderOpacity = (opacity) =>
          page.waitForFunction(
            (expected) =>
              getComputedStyle(document.querySelector('header')).opacity ===
              expected,
            opacity,
            { timeout: 5000 }
          );
        const offset = () =>
          page.locator('#stage').evaluate((el) => el.style.transform);
        const wheel = (deltaY) =>
          page.locator('#viewport').dispatchEvent('wheel', {
            deltaY,
            clientX: 400,
            clientY: 500,
            bubbles: true,
            cancelable: true
          });
        const hover = (index, clientX, clientY) =>
          tiles.nth(index).dispatchEvent('mousemove', {
            clientX,
            clientY,
            bubbles: true
          });

        await focusIndex(0);
        await wheel(120);
        await focusIndex(5);
        const firstOffset = await offset();
        assert.notEqual(firstOffset, 'translateY(0px)');
        const motion = await page
          .locator('#stage')
          .evaluate((el) => getComputedStyle(el).transitionDuration);
        assert.equal(motion, reducedMotion === 'reduce' ? '0s' : '0.22s');
        await page.evaluate(() => (window.wheelTestNow += 80));
        await hover(2, 820, 500);
        await focusIndex(2);
        assert.equal(await offset(), firstOffset);
        await wheel(120);
        await page.evaluate(() => new Promise(requestAnimationFrame));
        assert.equal(
          await tiles.evaluateAll((items) =>
            items.findIndex((tile) => tile.classList.contains('focused'))
          ),
          reducedMotion === 'reduce' ? 7 : 10,
          'wheel follows the pointer after the stage stops moving'
        );
        await page.waitForTimeout(280);
        await page.evaluate(() => (window.wheelTestNow += 280));
        assert.equal(
          await page
            .locator('#homeSurface')
            .evaluate((el) => el.classList.contains('ctv-wheel-scroll')),
          false,
          'wheel scroll state clears after settle'
        );
        await hover(5, 650, 510);
        await focusIndex(5);
        await wheel(-120);
        await focusIndex(0);
        assert.equal(await offset(), 'translateY(0px)');

        await wheel(120);
        await focusIndex(5);
        await page.waitForTimeout(280);
        await page.evaluate(() => (window.wheelTestNow += 280));
        // After one row the title still clears the clock. After two, only
        // the title reaches the header while the dock itself stays below it.
        await waitForHeaderOpacity('1');
        await wheel(120);
        await focusIndex(10);
        await page.waitForTimeout(280);
        await page.evaluate(() => (window.wheelTestNow += 280));
        await hover(2, 800, 380);
        await focusIndex(2);
        await page.waitForFunction(() => {
          const title = document.querySelector('#hero');
          return (
            title.textContent ===
              document.querySelector('#tiles .focused .name').textContent &&
            getComputedStyle(title).opacity === '1' &&
            title.getBoundingClientRect().bottom <=
              document.querySelector('#dockBand').getBoundingClientRect().top
          );
        });
        await waitForHeaderOpacity('0');
        assert.notEqual(await offset(), 'translateY(0px)');
        await wheel(-120);
        await page.evaluate(() => new Promise(requestAnimationFrame));
        await focusIndex(2);
        assert.equal(
          await offset(),
          'translateY(0px)',
          'upward wheel at the dock restores the top of the grid'
        );
        await waitForHeaderOpacity('1');
        await wheel(120);
        await focusIndex(7);
        await page.waitForFunction(
          () =>
            getComputedStyle(document.querySelector('#hero')).opacity === '0'
        );

        await page.keyboard.press('ArrowUp');
        await focusIndex(2);
        await page.keyboard.press('ArrowRight');
        await page.keyboard.press('ArrowDown');
        await focusIndex(8);
        await page.waitForFunction(
          () =>
            getComputedStyle(document.querySelector('#hero')).opacity === '0'
        );
        await page.keyboard.press('ArrowUp');
        await focusIndex(3);
        const settings = page.locator(
          edition === 'launcher' ? '#renewalPanel' : '.root-settings'
        );
        await page.locator('#btnSettings').click();
        await settings.waitFor({ state: 'visible' });
        assert.equal(
          await page.locator('#viewport').evaluate((el) => {
            const event = new WheelEvent('wheel', {
              deltaY: 120,
              clientX: 400,
              clientY: 500,
              bubbles: true,
              cancelable: true
            });
            el.dispatchEvent(event);
            return event.defaultPrevented;
          }),
          false,
          'Settings owns wheel input'
        );
        await page.keyboard.press('Escape');
        await settings.waitFor({ state: 'hidden' });
        await page.keyboard.press('ArrowDown');
        await focusIndex(3);
        assert.deepEqual(errors, []);
        console.log('PASS wheel, dock and D-pad:', edition, reducedMotion);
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
