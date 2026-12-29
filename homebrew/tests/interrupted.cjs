'use strict';
const assert = require('node:assert/strict');

module.exports = async function interrupted(fixture, ID) {
  const saved = (page) =>
    page.evaluate(() => localStorage.getItem('cytv.installer.operation'));
  const commands = (page) => page.evaluate(() => window.calls);
  const noRoot = { state: 'no_root_ready', edition: 'no-root' };
  const pending = {
    state: 'pending',
    operation: ID,
    edition: 'no-root',
    stage: 'packages'
  };
  const interrupted = {
    ...pending,
    state: 'recovery_required',
    can_resume: true
  };
  const reopen = {
    savedOperation: true,
    seedOnce: true,
    savedEdition: 'no-root'
  };
  const failures = [];
  async function check(name, state, run) {
    const { page, context } = await fixture(state);
    page.setDefaultTimeout(2500);
    const errors = [];
    page.on('pageerror', (err) => errors.push(err.message));
    try {
      await run(page);
      assert.deepEqual(errors, []);
      console.log('PASS', name);
    } catch (error) {
      failures.push(name + ': ' + error.message + ' ' + errors.join(','));
    } finally {
      await context.close();
    }
  }
  async function confirm(page, action) {
    await page.locator('#' + action).click();
    await page.locator('#confirm').click();
  }
  await check(
    'Root lost reply before reload',
    { state: 'fresh', loseReply: true },
    async (page) => {
      await confirm(page, 'install');
      const original = await saved(page);
      assert.match(original, /^[a-f0-9]{32}$/);
      assert.equal(
        (await commands(page)).filter((c) => c.includes(' install ')).length,
        1
      );
      await page.reload();
      await page.waitForSelector('[data-screen=progress]');
      assert.equal(await saved(page), original);
      assert(
        (await commands(page)).some((c) =>
          c.includes(' status --operation ' + original)
        )
      );
      assert(!(await commands(page)).some((c) => c.includes(' install ')));
    }
  );
  await check(
    'Chooser completion during poll',
    { state: 'fresh', savedOperation: true, holdPoll: true },
    async (page) => {
      await page.waitForSelector('[data-screen=progress]');
      await page.evaluate((id) => {
        model.state = 'installed';
        model.homeChooser = {
          installed: true,
          launcher_active: false,
          external_home: true
        };
        model.status = {
          operation: id,
          state: 'complete',
          action: 'install',
          home_manager: 'home-chooser',
          result: { external_home: 'home-chooser', home_changed: false }
        };
        window.pollNow();
      }, ID);
      await page.waitForSelector('#open-chooser');
      assert.equal(await saved(page), null);
      assert.equal(await page.locator('#activate,#resume,#install').count(), 0);
      assert(
        (await commands(page)).every(
          (c) => c.includes(' inspect') || c.includes(' status ')
        )
      );
    }
  );
  await check(
    'Retire stale Root Setup only after verified Chooser installation',
    { state: 'fresh', savedOperation: true, holdPoll: true },
    async (page) => {
      await page.waitForSelector('[data-screen=progress]');
      await page.evaluate((id) => {
        window.CYTVFreshRecovery = true;
        window.close = () => {
          window.retired = true;
        };
        if (window.openedChooser) throw Error('premature handoff');
        model.state = 'installed';
        model.homeChooser = {
          installed: true,
          launcher_active: false,
          external_home: true
        };
        model.status = {
          operation: id,
          state: 'complete',
          action: 'install',
          home_manager: 'home-chooser',
          result: { external_home: 'home-chooser', home_changed: false }
        };
        window.pollNow();
      }, ID);
      await page.waitForFunction(() => window.retired);
      assert.equal(
        await page.evaluate(() => window.openedChooser),
        'org.webosbrew.homechooser'
      );
      assert.equal(
        await page.evaluate(() => localStorage.getItem('cytv.tile.home')),
        'root'
      );
      assert.equal(await saved(page), null);
      assert.equal(await page.locator('#activate,#resume,#install').count(), 0);
      assert(
        (await commands(page)).every(
          (c) => c.includes(' inspect') || c.includes(' status ')
        )
      );
    }
  );
  for (const [state, suffix] of [
    [{ state: 'fresh' }, ''],
    [noRoot, '.edition']
  ]) {
    await check(
      'Dropped request storage ' + state.state,
      state,
      async (page) => {
        await page.evaluate((s) => {
          const set = Storage.prototype.setItem;
          Storage.prototype.setItem = function (k, v) {
            if (k !== 'cytv.installer.operation' + s) set.call(this, k, v);
          };
        }, suffix);
        await confirm(page, 'install');
        assert(
          !(await commands(page)).some((c) =>
            / (install|no-root-start) /.test(c)
          )
        );
        assert.equal(await saved(page), null);
        await page.waitForSelector('#refresh');
        assert(
          (await page.textContent('main')).includes(
            'Installation did not start'
          )
        );
        await page.locator('#refresh').click();
        await page.waitForSelector('#install');
      }
    );
  }
  await check(
    'No-root lost Resume reply',
    { ...reopen, noRootStatus: interrupted, loseReply: true },
    async (page) => {
      await confirm(page, 'resume');
      assert.equal(await page.locator('#resume,#install').count(), 0);
      assert.equal(await saved(page), ID);
      await page.locator('#refresh').click();
      await page.waitForSelector('#resume');
      assert.equal(
        (await commands(page)).filter((c) =>
          c.includes(' no-root-resume --operation ' + ID)
        ).length,
        1
      );
      await page.evaluate((id) => {
        model.loseReply = false;
        model.noRootStatus = {
          state: 'pending',
          stage: 'packages',
          edition: 'no-root',
          operation: id
        };
      }, ID);
      await confirm(page, 'resume');
      await page.waitForSelector('[data-screen=no-root-progress]');
      await page.evaluate(() => {
        Object.assign(model.noRootStatus, { state: 'complete', current: true });
      });
      await page.locator('#refresh').click();
      await page.waitForSelector('[data-screen=no-root-installed]');
      assert.equal(await saved(page), null);
      assert(
        (await commands(page)).every(
          (c) =>
            c.includes(' no-root-status --operation ' + ID) ||
            c.includes(' no-root-resume --operation ' + ID)
        )
      );
    }
  );
  await check(
    'No-root status unavailable after reload',
    { ...reopen, noRootStatus: { edition: 'no-root', state: 'unavailable' } },
    async (page) => {
      await page.waitForSelector('[data-screen=no-root-recovery]');
      assert.equal(await saved(page), ID);
      assert.equal(await page.locator('#install,#resume').count(), 0);
      await page.evaluate((s) => {
        model.noRootStatus = s;
      }, interrupted);
      await page.locator('#refresh').click();
      await page.waitForSelector('#resume');
      assert(
        (await commands(page)).every((c) =>
          c.includes(' no-root-status --operation ' + ID)
        )
      );
    }
  );
  for (const operation of ['c'.repeat(32), undefined]) {
    await check(
      'No-root unbound completion ' + String(operation),
      {
        ...reopen,
        noRootStatus: {
          ...pending,
          state: 'complete',
          current: true,
          operation
        }
      },
      async (page) => {
        await page.waitForFunction(() =>
          window.calls.some((c) => c.includes(' no-root-status '))
        );
        assert.equal(await saved(page), ID);
        assert.equal(
          await page.locator('#open-home,#resume,#install').count(),
          0
        );
        assert.equal(
          await page.evaluate(() => localStorage.getItem('cytv.tile.home')),
          null
        );
        await page.waitForSelector('#refresh');
      }
    );
  }
  await check(
    'No-root unknown during polling',
    { ...noRoot, holdPoll: true },
    async (page) => {
      await confirm(page, 'install');
      const original = await saved(page);
      await page.evaluate(() => {
        model.noRootStatus = {
          state: 'unknown',
          edition: 'no-root',
          code: 'no-root-operation-unknown'
        };
        window.pollNow();
      });
      await page.waitForFunction(() =>
        window.calls.some((c) => c.includes(' no-root-status '))
      );
      assert.equal(await saved(page), original);
      assert.equal(await page.locator('#install,#resume').count(), 0);
      assert.equal(
        (await commands(page)).filter((c) => c.includes(' no-root-start '))
          .length,
        1
      );
      await page.evaluate(() => {
        model.execDenied = true;
      });
      await page.locator('#refresh').click();
      await page.waitForSelector('[data-screen=homebrew-access]');
      assert.equal(await saved(page), original);
      await page.evaluate(() => {
        model.execDenied = false;
      });
      await page.locator('#refresh').click();
      await page.waitForSelector('#install');
      assert.equal(await saved(page), null);
      assert.equal(
        (await commands(page)).filter((c) => c.includes(' no-root-start '))
          .length,
        1
      );
    }
  );
  await check(
    'Root foreign activation',
    {
      state: 'installed',
      savedOperation: true,
      status: {
        state: 'complete',
        action: 'install',
        operation: 'd'.repeat(32),
        current: true,
        activation: { state: 'active' }
      }
    },
    async (page) => {
      await page.waitForFunction(() =>
        window.calls.some((c) => c.includes(' status '))
      );
      assert.equal(await saved(page), ID);
      assert.equal(await page.locator('#install,#activate,#resume').count(), 0);
      assert.equal(
        await page.evaluate(() => localStorage.getItem('cytv.tile.home')),
        null
      );
    }
  );
  if (failures.length) throw Error(failures.join('\n'));
};
