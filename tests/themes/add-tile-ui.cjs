// Catches inaccessible app management, stale focus and last-tile edit bounds without +.
const { assert, chromium, stage, open } = require('./browser.cjs');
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
        const prefixedVisibility = edition === 'launcher';
        if (prefixedVisibility) {
          await page.addInitScript(() => {
            Object.defineProperty(document, 'hidden', { value: undefined });
            Object.defineProperty(document, 'webkitHidden', {
              configurable: true,
              value: false
            });
          });
          await page.reload();
          await page.waitForFunction(
            () => window.RootLauncherRendered === true
          );
        }
        const ids = () =>
          page
            .locator('#tiles [data-app-id]')
            .evaluateAll((items) => items.map((el) => el.dataset.appId));
        const original = await ids();
        assert.equal(await page.locator('.add-app').count(), 1);
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=appearance]').click();
        assert.equal(
          await page.locator('#homeShowAddApp').count(),
          1,
          'visibility switch is available'
        );
        await page.locator('#homeShowAddApp').focus();
        await page.keyboard.press('Enter');
        assert.equal(
          await page.locator('#homeShowAddApp').getAttribute('aria-checked'),
          'false'
        );
        assert.equal(
          await page
            .locator('#homeShowAddApp')
            .evaluate((el) => getComputedStyle(el).position),
          'relative',
          'switch thumb is positioned inside its own row'
        );
        assert.equal(await page.locator('.add-app').count(), 0);
        assert.deepEqual(await ids(), original);
        await page.screenshot({
          path: 'build/tests/add-tile-' + edition + '.png'
        });
        await page.waitForFunction(
          () =>
            !Array.from(document.querySelectorAll('#homeThemePanel p')).some(
              (el) => el.textContent === 'Loading themes…'
            )
        );
        assert.equal(
          await page.evaluate(() => document.activeElement.id),
          'homeShowAddApp',
          'late theme load failures must preserve focus on the visibility switch'
        );
        // A failed persistent save must neither flip the switch nor change the grid.
        await page.evaluate(() => {
          window.originalSet = Storage.prototype.setItem;
          Storage.prototype.setItem = function (k, v) {
            if (k === 'tvhome.layout') throw Error('quota');
            return window.originalSet.call(this, k, v);
          };
        });
        await page.keyboard.press('Enter');
        assert.equal(
          await page.locator('#homeShowAddApp').getAttribute('aria-checked'),
          'false'
        );
        assert(await page.locator('#homeAppsError').textContent());
        await page.evaluate(
          () => (Storage.prototype.setItem = window.originalSet)
        );
        await page.keyboard.press('Escape');
        await page.keyboard.press('Escape');
        await page.reload();
        await page.locator('#tiles .focused').waitFor();
        assert.equal(
          await page.locator('.add-app').count(),
          0,
          'choice survives startup'
        );
        // Keep only two apps to exercise the former implicit + sentinel at the end.
        await page.evaluate(() => {
          const s = JSON.parse(localStorage.getItem('tvhome.layout'));
          s.hidden = s.ids.slice(2);
          s.ids = s.ids.slice(0, 2);
          localStorage.setItem('tvhome.layout', JSON.stringify(s));
        });
        await page.reload();
        await page.locator('#tiles .focused').waitFor();
        const pair = await ids();
        assert.equal(pair.length, 2);
        const editTiles = page.getByRole('button', { name: 'Edit tiles' });
        async function openTileEditor() {
          await page.locator('#btnSettings').click();
          await page.locator('[data-category=appearance]').click();
          await page.keyboard.press('ArrowRight');
          for (let step = 0; step < 6; step++) {
            if (
              await page.evaluate(
                () => document.activeElement.id === 'homeEditTiles'
              )
            )
              break;
            await page.keyboard.press('ArrowDown');
          }
          assert(
            await editTiles.evaluate((el) => el === document.activeElement)
          );
          await page.keyboard.press('Enter');
        }
        await openTileEditor();
        const hint = page.locator('#editHint');
        assert.match(await hint.textContent(), /OK Pick up/);
        assert(await hint.isVisible());
        assert.equal(await page.locator('#tiles .moving').count(), 0);
        await page.keyboard.press('Enter');
        assert.equal(await page.locator('#tiles .moving').count(), 1);
        await page.keyboard.press('ArrowRight');
        assert.deepEqual(await ids(), [pair[1], pair[0]]);
        await page.keyboard.down('Escape');
        await page.keyboard.down('Escape');
        await page.keyboard.up('Escape');
        assert.deepEqual(await ids(), pair, 'Back cancels the current move');
        assert(
          await hint.isVisible(),
          'holding Back does not also exit selection'
        );
        assert.match(await hint.textContent(), /OK Pick up/);
        await page.keyboard.press('Enter');
        await page.keyboard.press('ArrowRight');
        await page.keyboard.press('Enter');
        assert.deepEqual(await ids(), [pair[1], pair[0]]);
        assert.match(await hint.textContent(), /OK Pick up/);
        await page.keyboard.press('Escape');
        assert.equal(
          await hint.isVisible(),
          false,
          'Back exits tile selection'
        );
        await page.reload();
        await page.locator('#tiles .focused').waitFor();
        assert.deepEqual(
          await ids(),
          [pair[1], pair[0]],
          'short OK saves order'
        );
        await openTileEditor();
        await page.keyboard.press('Enter');
        await page.keyboard.press('ArrowDown');
        await page.keyboard.press('Enter');
        assert.deepEqual(
          await ids(),
          [pair[0]],
          'short OK hides the selected app'
        );
        assert.equal(await hint.isVisible(), false, 'Undo owns OK and Back');
        await page.keyboard.press('Enter');
        assert.deepEqual(
          await ids(),
          [pair[1], pair[0]],
          'short OK undoes hiding'
        );
        await page.keyboard.press('Escape');
        assert.equal(await hint.isVisible(), false);
        await openTileEditor();
        await page.locator('#tiles [data-app-id]').first().click();
        assert.equal(await page.locator('#tiles .moving').count(), 1);
        const destination = await page
          .locator('#tiles [data-app-id]')
          .last()
          .boundingBox();
        await page.mouse.move(
          destination.x + destination.width / 2,
          destination.y + destination.height / 2
        );
        await page.locator('#tiles .moving').click();
        assert.deepEqual(
          await ids(),
          pair,
          'short pointer clicks place a tile'
        );
        assert.equal(await page.locator('#tiles .moving').count(), 0);
        const backPrevented = await page.evaluate(
          () =>
            !document.dispatchEvent(
              new KeyboardEvent('keydown', {
                keyCode: 461,
                bubbles: true,
                cancelable: true
              })
            )
        );
        assert(backPrevented, 'webOS Back is handled in tile selection');
        assert.equal(await hint.isVisible(), false);
        for (const preset of [
          'dock-grid',
          'icon-grid',
          'side-grid',
          'channel-list',
          'scenic-grid'
        ]) {
          await page.evaluate(
            (preset) =>
              HomeLayoutState.setThemeLayout({
                preset,
                columns: 5,
                allowColumnOverride: true,
                spacingScale: 1,
                textScale: 1,
                focusScale: 1.1
              }),
            preset
          );
          // This is an intentional pointer action, not layout-generated mouseover.
          await page.mouse.move(0, 0);
          await page.locator('#tiles [data-app-id]').first().hover();
          assert(
            await page
              .locator('#tiles [data-app-id]')
              .first()
              .evaluate((el) => el.classList.contains('focused')),
            preset + ': pointer selects the first move source'
          );
          const before = await ids();
          await page.keyboard.down('Enter');
          await page.waitForTimeout(700);
          await page.keyboard.up('Enter');
          await page.keyboard.press('ArrowRight');
          await page.keyboard.press('Enter');
          assert.deepEqual(
            await ids(),
            [before[1], before[0]],
            preset + ': last app remains a valid move destination'
          );
        }
        await page.evaluate(() => ThemeRuntime.reset());
        // Undoing a hide of the final app must restore the editor.
        await openTileEditor();
        for (let i = 0; i < 2; i++) {
          await page.keyboard.press('Enter');
          await page.keyboard.press('ArrowDown');
          await page.keyboard.press('Enter');
          if (i === 0) await page.keyboard.press('Escape');
        }
        assert.equal((await ids()).length, 0);
        await page.keyboard.press('Enter');
        assert.equal((await ids()).length, 1);
        assert(
          await hint.isVisible(),
          'Undo restores selection with the last app'
        );
        await page.keyboard.press('Enter');
        assert.equal(await page.locator('#tiles .moving').count(), 1);
        await page.keyboard.press('ArrowDown');
        await page.keyboard.press('Enter');
        await page.keyboard.press('Escape');
        assert.equal(await hint.isVisible(), false);
        assert.equal((await ids()).length, 0);
        assert.equal(
          await page
            .locator('#glass')
            .evaluate((el) => Number(el.style.opacity)),
          0,
          'empty Home clears the old tile focus frame'
        );
        await page.reload();
        await page.waitForFunction(() => window.RootLauncherRendered === true);
        await page.keyboard.press('ArrowRight');
        assert.equal(
          await page.locator('#btnWifi.focused').count(),
          1,
          'empty startup retains remote navigation'
        );
        await page.evaluate(() =>
          document.dispatchEvent(new Event('webOSRelaunch'))
        );
        assert.equal(await page.locator('#btnWifi.focused').count(), 1);
        await page.keyboard.press('ArrowRight');
        assert.equal(await page.locator('#btnSettings.focused').count(), 1);
        // App management remains reachable through Settings even with an empty Home.
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=appearance]').click();
        assert.equal(
          await editTiles.isDisabled(),
          true,
          'empty Home has no tiles to edit'
        );
        const addFromSettings = page.locator('#homeAddApp');
        const appPicker = page.locator('#appPicker');
        const firstChoice = appPicker.locator('.app-choice').first();
        await addFromSettings.click();
        await firstChoice.waitFor();
        await page.evaluate(() =>
          document.dispatchEvent(new Event('webOSRelaunch'))
        );
        assert(
          await appPicker.isVisible(),
          'visible relaunch keeps Add app open'
        );
        const visibility = (hidden) =>
          page.evaluate(
            ({ hidden, prefixedVisibility }) => {
              const property = prefixedVisibility ? 'webkitHidden' : 'hidden';
              const event = prefixedVisibility
                ? 'webkitvisibilitychange'
                : 'visibilitychange';
              Object.defineProperty(document, property, {
                configurable: true,
                value: hidden
              });
              document.dispatchEvent(new Event(event));
            },
            { hidden, prefixedVisibility }
          );
        await visibility(true);
        await page.evaluate(() =>
          document.dispatchEvent(new Event('webOSRelaunch'))
        );
        assert(
          await appPicker.isVisible(),
          'a relaunch while still hidden leaves Add app open until Home returns'
        );
        await visibility(false);
        assert.equal(
          await appPicker.isVisible(),
          false,
          'returning from the background closes Add app'
        );
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=appearance]').click();
        await addFromSettings.click();
        await firstChoice.click();
        assert.equal((await ids()).length, 1);
        assert.equal(await page.locator('.add-app').count(), 0);
        await page.locator('#btnSettings').click();
        await page.locator('[data-category=appearance]').click();
        await page.locator('#homeShowAddApp').click();
        assert.equal(await page.locator('.add-app').count(), 1);
        await page.keyboard.press('Escape');
        await page.keyboard.press('Escape');
        await checkPicker(page, edition);
        assert.deepEqual(errors, []);
        console.log(
          'PASS Add app settings, editing, empty recovery and picker: ' +
            edition
        );
      } finally {
        await page.close();
      }
      const sorted = await open(browser, site, edition, 2);
      try {
        const page = sorted.page;
        const ids = () =>
          page
            .locator('#tiles [data-app-id]')
            .evaluateAll((items) => items.map((el) => el.dataset.appId));
        const manual = await ids();
        const target = manual[3];
        const settings = async () => {
          await page.locator('#btnSettings').dispatchEvent('click');
          await page.locator('[data-category=appearance]').click();
        };
        await settings();
        const sort = page.locator('#homeUsageSort');
        assert.equal(await sort.count(), 1, 'usage sorting is available');
        assert.equal(
          await sort.evaluate(
            (el) => el.parentElement.querySelector('button').id
          ),
          'homeUsageSort'
        );
        assert.equal(
          await sort.evaluate((el) => el.previousElementSibling.id),
          'homeUsageSortHint'
        );
        assert(await sort.getAttribute('aria-describedby'));
        assert.equal(await sort.getAttribute('aria-checked'), 'false');
        await sort.focus();
        await page.keyboard.press('Enter');
        assert.equal(await sort.getAttribute('aria-checked'), 'true');
        await page.keyboard.press('Escape');
        await page.keyboard.press('Escape');
        await page.locator(`#tiles [data-app-id="${target}"]`).click();
        await page.waitForFunction(
          () =>
            Object.keys(
              JSON.parse(localStorage.getItem('tvhome.usage.v1')).counts
            ).length
        );
        await page.evaluate(() =>
          document.dispatchEvent(new Event('webOSRelaunch'))
        );
        const ranked = [
          manual[0],
          manual[1],
          target,
          manual[2],
          ...manual.slice(4)
        ];
        assert.deepEqual(await ids(), ranked);
        await settings();
        await page.locator('#homeEditTiles').click();
        assert.deepEqual(
          await ids(),
          manual,
          'explicit editing uses manual order'
        );
        await page.keyboard.press('Escape');
        assert.deepEqual(
          await ids(),
          ranked,
          'leaving editing restores ranked order'
        );
        await page.keyboard.down('Enter');
        await page.waitForTimeout(700);
        await page.keyboard.up('Enter');
        assert.deepEqual(await ids(), manual);
        assert.equal(
          await page.locator('#tiles .moving').getAttribute('data-app-id'),
          target
        );
        for (let i = 0; i < Math.ceil(manual.length / 2); i++)
          await page.keyboard.press('ArrowDown');
        await page.keyboard.press('Enter');
        assert.deepEqual(
          await ids(),
          manual.filter((id) => id !== target)
        );
        await page.keyboard.press('Enter'); // Undo the hide.
        assert.deepEqual(await ids(), ranked);
        await page.reload();
        await page.waitForFunction(() => window.RootLauncherRendered === true);
        assert.deepEqual(await ids(), ranked, 'sorting survives a fresh Home');
        await settings();
        assert.equal(await sort.getAttribute('aria-checked'), 'true');
        await sort.click();
        assert.deepEqual(await ids(), manual);
        assert.deepEqual(sorted.errors, []);
        console.log('PASS usage sorting, dock, hide and undo: ' + edition);
      } finally {
        await sorted.page.close();
      }
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});

// The preceding recovery restored one tile. Other apps are hidden or newly
// available and the preview reports four HDMI ports via EIM.
async function checkPicker(page, edition) {
  const key = (name) => page.keyboard.press(name);
  const add = page.locator('.add-app');
  const dialog = page.locator('#appPicker');
  const rows = dialog.locator('.app-choice');
  const filters = page.locator('#appPickerFilters button');
  const action = page.locator('#appPickerAction');
  const status = page.locator('#appPickerStatus');
  const choices = () =>
    rows.evaluateAll((items) => items.map((el) => el.dataset.appId));
  const layout = () =>
    page.evaluate(() => JSON.parse(localStorage.getItem('tvhome.layout')));
  const before = await layout();
  await page.setViewportSize({ width: 1280, height: 720 });
  await add.click();
  await rows.first().waitFor();
  assert.equal(await page.locator('#toast').isVisible(), false);
  const all = await choices();
  assert(all.length > 8 && !all.includes(before.ids[0]));
  assert.equal(
    await rows.first().evaluate((el) => el === document.activeElement),
    true
  );
  await key('ArrowLeft');
  await key('ArrowRight');
  assert.equal(await filters.nth(1).getAttribute('aria-pressed'), 'true');
  assert.deepEqual((await choices()).sort(), before.hidden.slice().sort());
  assert.equal(
    await rows.first().locator('.app-choice-detail').textContent(),
    'Hidden from Home'
  );
  await key('ArrowDown');
  for (let i = 0; i < 5; i++) await key('ArrowDown');
  const hidden = (await choices())[5];
  await key('ArrowRight');
  assert.equal(await action.textContent(), 'Select multiple');
  await key('Enter');
  assert.equal(await action.isDisabled(), true);
  await key('Enter');
  assert.equal(
    await dialog.locator('.app-choice:focus').getAttribute('data-app-id'),
    hidden
  );
  assert.equal(await action.textContent(), 'Add (1)');
  await key('ArrowLeft');
  await key('ArrowRight');
  const inputs = await choices();
  assert.deepEqual(
    inputs,
    [1, 2, 3, 4].map((number) => 'input:preview.hdmi' + number)
  );
  await key('ArrowDown');
  await key('Space');
  await key('ArrowLeft');
  await key('ArrowRight');
  await key('ArrowLeft');
  assert.deepEqual(await choices(), inputs);
  assert.equal(await rows.first().getAttribute('aria-pressed'), 'true');
  await key('ArrowLeft');
  await key('ArrowDown');
  assert.equal(
    await dialog.locator('.app-choice:focus').getAttribute('data-app-id'),
    hidden,
    'return to the same hidden item'
  );
  await key('Enter');
  assert.equal(await action.textContent(), 'Add (1)');
  await key('Enter');
  await filters.first().click();
  assert.deepEqual(await choices(), all);
  await rows.nth(7).focus();
  assert.equal(
    await page.locator('#appPickerPosition').textContent(),
    '8 / ' + all.length
  );
  assert.equal(
    await dialog.evaluate((el) => {
      const list = el.querySelector('#appPickerList').getBoundingClientRect();
      const row = el.querySelector('.app-choice:focus').getBoundingClientRect();
      const card = el.querySelector('.app-picker-card').getBoundingClientRect();
      return (
        row.top >= list.top &&
        row.bottom <= list.bottom &&
        card.top >= 0 &&
        card.bottom <= innerHeight &&
        card.left >= 0 &&
        card.right <= innerWidth
      );
    }),
    true,
    'focused row and entire panel stay in view at 720p'
  );
  await page.screenshot({ path: 'build/tests/app-picker-' + edition + '.png' });
  await key('ArrowRight');
  await key('Tab');
  assert.equal(
    await filters.first().evaluate((el) => el === document.activeElement),
    true
  );
  await key('Shift+Tab');
  assert.equal(
    await action.evaluate((el) => el === document.activeElement),
    true
  );
  await page.evaluate(() =>
    document.dispatchEvent(
      new KeyboardEvent('keydown', { keyCode: 461, bubbles: true })
    )
  );
  assert.equal(await dialog.isVisible(), false);
  assert.deepEqual(await layout(), before, 'Back cancels the entire selection');

  await add.click();
  await rows.first().waitFor();
  assert.equal(
    await action.textContent(),
    'Select multiple',
    'no marks on reopen'
  );
  await action.click();
  await filters.nth(1).click();
  await rows.nth(5).hover();
  assert.equal(
    await dialog.locator('.app-choice:focus').getAttribute('data-app-id'),
    hidden
  );
  await rows.nth(5).click();
  await filters.nth(2).click();
  await rows.first().click();
  assert.equal(await action.textContent(), 'Add (2)');
  await page.evaluate(() => {
    window.writes = 0;
    window.failWrite = true;
    const set = Storage.prototype.setItem;
    Storage.prototype.setItem = function (k, v) {
      if (k === 'tvhome.layout') {
        if (failWrite) throw Error('quota');
        writes++;
      }
      return set.call(this, k, v);
    };
  });
  await action.click();
  assert.match(await status.textContent(), /Couldn't save/);
  assert.deepEqual(await layout(), before);
  assert.equal(await action.textContent(), 'Add (2)');
  await page.evaluate(() => (window.failWrite = false));
  await key('Enter');
  assert.equal(await dialog.isVisible(), false);
  assert.equal(
    await page.evaluate(() => writes),
    1,
    'one write for the whole selection'
  );
  assert.deepEqual((await layout()).ids, before.ids.concat(hidden, inputs[0]));
  assert.equal(
    await page.locator('#tiles .focused').getAttribute('data-app-id'),
    hidden
  );
  await add.click();
  await rows.first().waitFor();
  assert.deepEqual(
    await choices(),
    all.filter((id) => id !== hidden && id !== inputs[0])
  );
  await key('Escape');
  console.log(
    'PASS picker filters, cross-filter selection, cancellation and atomic retry: ' +
      edition
  );
}
