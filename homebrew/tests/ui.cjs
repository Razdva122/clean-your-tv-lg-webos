'use strict';
require('./tile.cjs');
require('./diagnostics.cjs');
const assert = require('assert'),
  fs = require('fs'),
  path = require('path');
const { chromium } = require('playwright');
const vm = require('vm');
const SOURCE_APP = path.resolve(__dirname, '../app'),
  APP = process.env.CYTV_INSTALLER_APP || SOURCE_APP,
  ID = 'a'.repeat(32),
  LEASE = 'c'.repeat(32),
  SHA = 'b'.repeat(64);
(async () => {
  assert(
    fs.existsSync(path.join(APP, 'index.html')),
    'TV installer interface is required'
  );
  if (path.resolve(APP) !== SOURCE_APP) {
    const metadata = { window: {} };
    vm.runInNewContext(
      fs.readFileSync(path.join(APP, 'candidate.js'), 'utf8'),
      metadata
    );
    const versions = metadata.window.InstallerCandidate;
    for (const key of ['root', 'root-updater', 'supervisor']) {
      assert.match(
        versions[key],
        /^\d+\.\d+\.\d+$/,
        'packaged version for ' + key
      );
    }
  }
  const catalog = fs.readFileSync(path.join(APP, 'i18n.js'), 'utf8'),
    sandbox = {
      window: {
        localStorage: {
          getItem() {
            return 'en';
          },
          setItem() {}
        },
        navigator: { language: 'en' },
        document: { documentElement: {} }
      }
    };
  vm.runInNewContext(catalog, sandbox);
  for (const [tag, selected] of [
    ['cs', 'cs'],
    ['cs-CZ', 'cs'],
    ['CS_cz', 'cs'],
    ['zh', 'zh-Hans'],
    ['zh-CN', 'zh-Hans'],
    ['zh-SG', 'zh-Hans'],
    ['zh-TW', 'zh-Hant'],
    ['zh-HK', 'zh-Hant'],
    ['zh-MO', 'zh-Hant'],
    ['zh-Hant-CN', 'zh-Hant'],
    ['zh-Hans-TW', 'zh-Hans'],
    ['ZH_hAnT_sG', 'zh-Hant'],
    ['zh-Hans-HK', 'zh-Hans']
  ]) {
    const test = {
      window: {
        localStorage: {
          getItem() {
            return null;
          }
        },
        navigator: { language: tag },
        document: { documentElement: {} }
      }
    };
    vm.runInNewContext(catalog, test);
    assert.equal(test.window.document.documentElement.lang, selected, tag);
  }
  assert.equal(Object.keys(sandbox.window.InstallerI18n.names).length, 13);
  const keys = vm.runInNewContext(
    catalog.match(/var keys\s*=\s*(\[[\s\S]*?\]);/)[1]
  );
  keys.push(
    'continueOriginal',
    'resumeConfirm',
    'homebrewDeniedTitle',
    'homebrewDeniedBody',
    'existingSetup',
    'readyHome',
    'removeProductConfirm',
    'cleanKeepInstaller',
    'cleanRestoring',
    'cleanPackages',
    'cleanFiles',
    'cleanVerified',
    'cleanContinue',
    'removeInstaller',
    'removeInstallerConfirm',
    'cleanRequestNotSaved',
    'setupNotSaved',
    'cleanTileUnverified',
    'cleanContinueAfterRestart'
  );
  for (const locale of Object.keys(sandbox.window.InstallerI18n.names)) {
    sandbox.window.InstallerI18n.set(locale);
    for (const key of keys) {
      const text = sandbox.window.InstallerI18n.t(key);
      assert.equal(typeof text, 'string', locale + ': ' + key);
      assert(text.trim(), locale + ': ' + key);
      assert.notEqual(text, key, locale + ': translated ' + key);
    }
  }
  const czech = sandbox.window.InstallerI18n;
  sandbox.window.InstallerI18n.set('en');
  const english = keys.map((key) => czech.t(key));
  czech.set('cs');
  assert.equal(czech.names.cs, 'Čeština');
  for (const [index, key] of keys.entries())
    if (key !== 'components')
      assert.notEqual(
        czech.t(key),
        english[index],
        'Czech must not fall back to English: ' + key
      );
  let stored = 'cs';
  const persisted = {
    window: {
      localStorage: {
        getItem() {
          return stored;
        },
        setItem(key, value) {
          stored = value;
        }
      },
      navigator: { language: 'en' },
      document: { documentElement: {} }
    }
  };
  vm.runInNewContext(catalog, persisted);
  assert.equal(
    persisted.window.document.documentElement.lang,
    'cs',
    'saved Czech wins over device English'
  );
  persisted.window.InstallerI18n.set('en');
  assert.equal(stored, 'en');
  persisted.window.InstallerI18n.set('cs');
  assert.equal(stored, 'cs');
  vm.runInNewContext(catalog, persisted);
  assert.equal(
    persisted.window.document.documentElement.lang,
    'cs',
    'manual choice survives reload'
  );
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  async function fixture(
    state,
    locale = 'en',
    size = { width: 1280, height: 720 }
  ) {
    const context = await browser.newContext({ viewport: size, locale });
    // file: localStorage persistence is browser-dependent; use a stable test origin.
    await context.route('https://cytv.test/**', async (route) => {
      const name = decodeURIComponent(
        new URL(route.request().url()).pathname
      ).replace(/^\//, '');
      const base = path.resolve(APP) + path.sep;
      const vendorQr = APP === SOURCE_APP && name === 'wallpaper-qr.js';
      const file = vendorQr
        ? path.join(__dirname, '../../launcher/wallpaper-qr.js')
        : path.resolve(APP, name);
      if ((!vendorQr && !file.startsWith(base)) || !fs.existsSync(file)) {
        await route.fulfill({ status: 404, body: '' });
        return;
      }
      await route.fulfill({ path: file });
    });
    await context.addInitScript(
      ({ state, ID, LEASE, SHA, locale }) => {
        if (!localStorage.getItem('cytv.installer.language'))
          localStorage.setItem('cytv.installer.language', locale);
        window.calls = [];
        window.cleanRequests = [];
        window.model = state;
        if (state.holdPoll) {
          const schedule = window.setTimeout;
          window.setTimeout = function (fn, ms, ...args) {
            if (ms === 4000 || ms === 8000) {
              window.pollNow = () => fn(...args);
              return 0;
            }
            return schedule(fn, ms, ...args);
          };
        }
        if (state.chooserRequired) window.CYTVHomeChooserRequired = true;
        if (state.candidate) window.InstallerCandidate = state.candidate;
        window.saved = ID;
        if (
          state.savedOperation &&
          !(state.seedOnce && localStorage.getItem('cytv.test.seeded'))
        ) {
          if (state.seedOnce) localStorage.setItem('cytv.test.seeded', '1');
          localStorage.setItem('cytv.installer.operation', ID);
          if (state.edition === 'no-root' || state.savedEdition === 'no-root')
            localStorage.setItem(
              'cytv.installer.operation.edition',
              state.savedEdition || state.edition
            );
        }
        if (state.noHbc) return;
        window.PalmServiceBridge = function () {
          this.cancel = function () {};
          this.call = function (uri, raw) {
            if (uri === 'luna://com.webos.applicationManager/launch') {
              window.openedChooser = JSON.parse(raw).id;
              this.onservicecallback(
                JSON.stringify({ returnValue: !window.model.chooserDenied })
              );
              return;
            }
            if (uri === 'luna://com.webos.applicationManager/getAppInfo') {
              window.versionQueries = (window.versionQueries || []).concat([
                JSON.parse(raw)
              ]);
              this.onservicecallback(
                JSON.stringify(
                  window.model.channelReply || { returnValue: false }
                )
              );
              return;
            }
            const command = JSON.parse(raw).command;
            window.calls.push(command);
            if (command.includes(' inspect-progress ')) {
              this.onservicecallback(
                JSON.stringify({
                  returnValue: true,
                  stdoutString: JSON.stringify({
                    state: 'checking',
                    completed: window.model.count
                  })
                })
              );
              return;
            }
            if (window.model.count && command.includes(' inspect ')) {
              window.finishCheck = () =>
                this.onservicecallback(
                  JSON.stringify({
                    returnValue: true,
                    stdoutString: JSON.stringify({
                      state: 'no_root_ready',
                      edition: 'no-root',
                      candidate_sha256: SHA
                    })
                  })
                );
              return;
            }
            let reply;
            if (
              window.model.execDenied ||
              (window.model.denyStatus && command.includes(' status '))
            ) {
              this.onservicecallback(
                JSON.stringify({
                  returnValue: false,
                  errorCode: -1,
                  errorText: 'Denied method call \"exec\" for category \"/\"'
                })
              );
              return;
            }
            const clean = command.match(
              / (homebrew-remove(?:-status|-tile)?) --operation ([a-f0-9]{32})(?: |$)/
            );
            if (clean) {
              window.cleanRequests.push({
                action: clean[1],
                operation: clean[2],
                saved: localStorage.getItem('cytv.installer.clean-removal')
              });
              if (
                clean[1] === 'homebrew-remove' &&
                window.model.loseCleanReply
              ) {
                this.onservicecallback(JSON.stringify({ returnValue: false }));
                return;
              }
              reply = (clean[1] === 'homebrew-remove-tile'
                ? window.model.tileRemoval
                : window.model.cleanStatus) || {
                action: 'remove',
                state: 'pending',
                stage: 'requested',
                current: false,
                restart_required: false,
                can_resume: false
              };
            } else if (command.includes(' no-root-resume ')) {
              if (window.model.loseReply) {
                this.onservicecallback(JSON.stringify({ returnValue: false }));
                return;
              }
              reply = window.model.noRootStatus;
            } else if (command.includes(' no-root-start ')) {
              const operation = command.match(/--operation ([a-f0-9]+)/)[1];
              reply = {
                state: 'pending',
                edition: 'no-root',
                operation,
                stage: 'inventory'
              };
            } else if (command.includes(' no-root-status '))
              reply = window.model.noRootStatus;
            else if (command.includes(' status '))
              reply = window.model.status || {
                state: 'pending',
                stage: 'root-deploy',
                operation: command.match(/--operation ([a-f0-9]+)/)[1],
                action: 'install',
                lease: LEASE
              };
            else if (command.endsWith('prepare-runtime')) {
              if (window.model.runtimeFailure) {
                setTimeout(
                  () =>
                    this.onservicecallback(
                      JSON.stringify({
                        returnValue: true,
                        stdoutString: JSON.stringify({ state: 'unsupported' })
                      })
                    ),
                  75
                );
                return;
              }
              window.model = window.model.afterPrepare || {
                state: 'fresh',
                pin: window.model.pin
              };
              reply = { state: 'runtime_ready' };
            } else if (
              command.includes(' install ') ||
              command.includes(' remove ')
            ) {
              if (window.model.loseReply) {
                this.onservicecallback(JSON.stringify({ returnValue: false }));
                return;
              }
              reply = {
                state: 'pending',
                stage: 'submitted',
                operation: command.match(/--operation ([a-f0-9]+)/)[1],
                action: command.includes(' remove ') ? 'remove' : 'install'
              };
            } else if (command.endsWith('activate'))
              reply = { state: 'complete', code: 'activated' };
            else if (command.endsWith('restore'))
              reply = { state: 'complete', code: 'restored' };
            else
              reply = {
                state: window.model.state,
                edition: window.model.edition,
                operation:
                  window.model.noRootStatus &&
                  window.model.noRootStatus.operation,
                code: window.model.code,
                reason: window.model.reason,
                checks: window.model.checks,
                failure: window.model.failure,
                installation: {
                  state: window.model.state,
                  tile_protocol: window.model.legacy ? undefined : 1,
                  can_install: window.model.state === 'fresh',
                  can_maintain: window.model.state === 'installed',
                  migrate_available:
                    window.model.state === 'fresh'
                      ? Object.hasOwn(window.model, 'migrateAvailable')
                        ? window.model.migrateAvailable
                        : false
                      : undefined,
                  versions: window.model.versions
                },
                candidate_sha256: SHA,
                payload_sha256: window.model.pin,
                superseded_no_root_operation: window.model.superseded,
                active_operation: window.model.active || null,
                runtime: window.model.runtime,
                home_chooser: Object.hasOwn(window.model, 'homeChooser')
                  ? window.model.homeChooser
                  : {
                      installed: false,
                      launcher_active: false,
                      external_home: false
                    }
              };
            this.onservicecallback(
              JSON.stringify({
                returnValue: true,
                stdoutString: JSON.stringify(reply)
              })
            );
          };
        };
      },
      { state, ID, LEASE, SHA, locale }
    );
    const page = await context.newPage();
    await page.goto('https://cytv.test/setup.html');
    await page.waitForSelector('[data-screen]');
    return { context, page };
  }
  try {
    await require('./interrupted.cjs')(fixture, ID);
    const blockedSetup = await fixture(
      {
        state: 'no_root_unavailable',
        edition: 'no-root',
        code: 'existing-installation'
      },
      'ru'
    );
    await blockedSetup.page
      .getByText(/Новая установка не началась/)
      .waitFor({ timeout: 5000 });
    await blockedSetup.context.close();
    const watching = await fixture({ state: 'fresh', count: 3 });
    await watching.page
      .locator('[data-check=installer-payload][data-status=running]')
      .waitFor({ timeout: 5000 });
    assert.equal(await watching.page.locator('[data-status=pass]').count(), 3);
    await watching.page.evaluate(() => {
      window.model.count = 6;
    });
    await watching.page
      .locator('[data-check=product-state][data-status=running]')
      .waitFor({ timeout: 5000 });
    assert.equal(await watching.page.locator('#install').count(), 0);
    await watching.page.evaluate(() => window.finishCheck());
    await watching.page.locator('#install').waitFor();
    await watching.context.close();
    const fallback = await fixture({
      state: 'no_root_ready',
      edition: 'no-root'
    });
    await fallback.page.locator('[data-screen=no-root-review]').waitFor();
    await fallback.page.locator('#install').click();
    await fallback.page
      .locator('[data-confirm-action=no-root-install]')
      .waitFor();
    assert.match(
      await fallback.page.locator('#content').innerText(),
      /No network pairing is required/
    );
    await fallback.page.locator('#cancel').click();
    assert.equal(
      await fallback.page.evaluate(
        () =>
          window.calls.filter((command) => command.includes(' no-root-start '))
            .length
      ),
      0
    );
    await fallback.page.locator('#install').click();
    await fallback.page.locator('#confirm').click();
    await fallback.page.locator('[data-screen=no-root-progress]').waitFor();
    assert.equal(
      await fallback.page.locator('#setup-checklist-title').innerText(),
      'Install No-root'
    );
    for (const [key, label] of [
      ['no-root-pairing', 'Read TV data locally'],
      ['no-root-install', 'Install No-root components'],
      ['activate-home', 'Start Home Helper']
    ]) {
      assert.equal(
        await fallback.page
          .locator('[data-check=' + key + '] .check-name')
          .textContent(),
        label
      );
    }
    const request = await fallback.page.evaluate(() => {
      const saved = localStorage.getItem('cytv.installer.operation');
      window.model.state = 'pending';
      window.model.noRootStatus = {
        state: 'complete',
        current: true,
        edition: 'no-root',
        operation: saved
      };
      return saved;
    });
    assert.match(request, /^[a-f0-9]{32}$/);
    await fallback.page.locator('#refresh').click();
    await fallback.page.locator('[data-screen=no-root-installed]').waitFor();
    assert.equal(
      await fallback.page.evaluate(() =>
        localStorage.getItem('cytv.tile.home')
      ),
      'no-root'
    );
    assert.equal(
      await fallback.page.evaluate(
        () =>
          window.calls.filter((command) => command.includes(' no-root-start '))
            .length
      ),
      1
    );
    // C3 makes setup visible and starts a status read before sending relaunch.
    await fallback.page.evaluate(() => {
      window.InstallerBridge.inspect = function () {
        window.visibilityRefreshStarted = true;
        return new Promise(() => {});
      };
      document.dispatchEvent(new Event('visibilitychange'));
      if (window.visibilityRefreshStarted !== true)
        throw new Error('Visibility did not start a status read');
      document.dispatchEvent(
        new CustomEvent('webOSRelaunch', {
          detail: { params: { cytvMaintenance: true } }
        })
      );
    });
    assert.equal(new URL(fallback.page.url()).pathname, '/setup.html');
    await Promise.all([
      fallback.page.waitForRequest(
        (request) => new URL(request.url()).pathname === '/index.html',
        { timeout: 3000 }
      ),
      fallback.page.evaluate(() =>
        document.dispatchEvent(new Event('webOSRelaunch'))
      )
    ]);
    await fallback.context.close();

    for (const superseded of [ID, undefined]) {
      const reopened = await fixture({
        state: 'fresh',
        savedEdition: 'no-root',
        checks: { 'homebrew-access': 'pass' },
        savedOperation: true,
        superseded,
        noRootStatus: {
          state: 'recovery_required',
          edition: 'no-root',
          operation: ID,
          stage: 'complete',
          code: 'current-state-unverified'
        }
      });
      const page = reopened.page;
      await page
        .locator(
          superseded ? '[data-screen=review]' : '[data-screen=no-root-recovery]'
        )
        .waitFor();
      assert.equal(
        await page.evaluate(() =>
          localStorage.getItem('cytv.installer.operation')
        ),
        superseded ? null : ID
      );
      assert(
        !(await page.evaluate(() => window.calls)).some((command) =>
          command.includes(' install ')
        )
      );
      if (!superseded) {
        await page.locator('#save-report').click();
        const report = JSON.parse(
          await page.locator('#diagnostic-json').textContent()
        );
        assert.equal(report.checks['homebrew-access'], 'pass');
        assert.equal(report.checks['activate-home'], 'unknown');
      }
      await reopened.context.close();
    }

    const russianFallback = await fixture(
      {
        state: 'pending',
        edition: 'no-root',
        savedOperation: true,
        noRootStatus: {
          state: 'pending',
          edition: 'no-root',
          operation: ID,
          stage: 'inventory'
        }
      },
      'ru',
      { width: 1920, height: 1080 }
    );
    await russianFallback.page
      .locator('[data-screen=no-root-progress]')
      .waitFor();
    assert(
      (await russianFallback.page.evaluate(() => window.calls[0])).includes(
        ' no-root-status ' + '--operation ' + ID
      )
    );
    assert.equal(
      await russianFallback.page
        .locator('[data-check=homebrew-access]')
        .count(),
      0
    );

    assert.equal(
      await russianFallback.page.locator('#setup-checklist-title').innerText(),
      'Установка No-root'
    );
    for (const [key, label] of [
      ['no-root-pairing', 'Чтение данных телевизора'],
      ['no-root-install', 'Установка компонентов No-root'],
      ['activate-home', 'Запуск Home Helper']
    ]) {
      const row = russianFallback.page.locator(
        '[data-check=' + key + '] .check-name'
      );
      assert.equal(await row.textContent(), label);
      assert(await row.isVisible());
    }
    await russianFallback.context.close();

    let f = await fixture({
        state: 'fresh',
        checks: {
          'homebrew-access': 'pass',
          'python-runtime': 'pass',
          'home-compatibility': 'pass'
        }
      }),
      p = f.page;
    await p.waitForSelector('[data-screen="review"]');
    assert.equal(
      await p
        .locator('[data-check="python-runtime"]')
        .getAttribute('data-status'),
      'pass'
    );
    assert.equal(
      await p.locator('[data-check="root-user"]').getAttribute('data-status'),
      'pending'
    );
    await p.locator('#install').focus();
    assert(
      (await p.evaluate(() => calls)).every((c) =>
        / inspect --prepare-supervisor( --progress [a-f0-9]{32})?$/.test(c)
      ),
      'opening reviews the full installation'
    );
    assert.equal(
      await p.locator('#supervisor,#migrate,input[type=checkbox]').count(),
      0
    );
    assert.equal(await p.evaluate(() => document.activeElement.id), 'install');
    assert(!(await p.locator('#content').innerText()).includes('Updater'));
    await p.locator('#language').click();
    for (const [code, font] of [
      ['zh-Hans', 'CYTVChineseSC'],
      ['zh-Hant', 'CYTVChineseTC']
    ]) {
      const choice = p.locator('#lang-' + code);
      assert.equal(await choice.getAttribute('lang'), code);
      assert(
        (
          await choice.evaluate((el) => getComputedStyle(el).fontFamily)
        ).includes(font),
        'Chinese picker labels need their packaged script font before selection'
      );
    }
    await p.locator('#back').click();
    await p.waitForSelector('[data-screen="review"]');
    await p.locator('#language').click();
    await p.locator('#lang-cs').click();
    await p.waitForSelector('[data-screen="review"]');
    assert.equal(await p.locator('html').getAttribute('lang'), 'cs');
    assert.equal(
      await p.locator('#install').textContent(),
      'Nainstalovat a aktivovat'
    );
    await p.reload();
    await p.waitForSelector('[data-screen="review"]');
    assert.equal(await p.locator('html').getAttribute('lang'), 'cs');

    await p.locator('#install').focus();
    await p.keyboard.press('ArrowDown');
    assert.notEqual(
      await p.evaluate(() => document.activeElement.id),
      'install'
    );
    await p.locator('#install').focus();
    await p.keyboard.press('Enter');
    await p.waitForSelector('[data-screen="confirm"]');
    await p.keyboard.press('Escape');
    await p.waitForSelector('[data-screen="review"]');
    assert.equal(await p.evaluate(() => document.activeElement.id), 'install');
    assert(
      (await p.evaluate(() => calls)).every((c) => c.includes(' inspect')),
      'cancel never submits'
    );
    await p.locator('#install').click();
    await p.locator('#confirm').click();
    await p.waitForSelector('[data-screen="progress"]');
    assert.equal(
      (await p.evaluate(() => calls)).filter((c) => c.includes(' install '))
        .length,
      1
    );
    const original = await p.evaluate(() =>
      localStorage.getItem('cytv.installer.operation')
    );
    assert(
      (await p.evaluate(() => calls)).some(
        (call) =>
          call.includes(' install ') &&
          call.includes('--prepare-supervisor') &&
          !call.includes('--migrate-packaged-home') &&
          call.includes('--activate-after-install')
      ),
      'one confirmed fresh setup authorizes package installation and Home activation'
    );
    assert(
      /^[a-f0-9]{32}$/.test(original),
      'submission saves the original request'
    );
    await p.reload();
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.installer.operation')),
      original,
      'reload preserves the original request'
    );
    await p.waitForSelector('[data-screen="progress"]');
    assert(
      (await p.evaluate(() => calls)).some((c) =>
        c.includes(' status --operation ' + original)
      ),
      'reopening polls the original request'
    );
    assert(
      (await p.evaluate(() => calls)).every(
        (c) => c.includes(' inspect') || c.includes(' status ')
      ),
      'reopening never resubmits'
    );
    await f.context.close();
    for (const existing of [
      { state: 'fresh', migrateAvailable: true },
      { state: 'installed', legacy: true }
    ]) {
      f = await fixture(existing, 'ru');
      await f.page.waitForSelector('[data-screen="existing-installation"]');
      assert.equal(
        await f.page.locator('#install,#remove,#activate').count(),
        0
      );
      assert(
        (await f.page.evaluate(() => calls)).every((call) =>
          call.includes(' inspect')
        )
      );
      await f.context.close();
    }
    for (const [state, code, textKey] of [
      ['external_setup', 'root_setup_on_computer', 'externalRootSetup'],
      ['external_setup', 'legacy_node_on_computer', 'legacyNodeSetup'],
      ['external_setup', 'no_root_setup_on_computer', 'noRootHandoff'],
      [
        'edition_unconfirmed',
        'home_interfaces_unconfirmed',
        'editionUnconfirmed'
      ]
    ]) {
      const preflight = await fixture({ state, code });
      await preflight.page.waitForSelector('[data-screen="edition-advice"]');
      assert(
        await preflight.page.evaluate(
          (key) =>
            document
              .getElementById('content')
              .innerText.includes(InstallerI18n.t(key)),
          textKey
        )
      );
      assert.equal(
        await preflight.page
          .locator('#install,#activate,#resume,#restore')
          .count(),
        0
      );
      await preflight.context.close();
    }
    for (const [state, current, expectedScreen, textKey] of [
      ['pending', true, 'progress', 'activationPending'],
      ['unverified', true, 'recovery', 'activationUnverified'],
      ['cancelled', true, 'installed', 'activationCancelled'],
      ['finished', false, 'installed', 'readyHome'],
      ['superseded', false, 'review', 'reviewBody'],
      ['active', false, 'recovery', 'activationUnverified'],
      ['active', true, 'installed', 'activationDone']
    ]) {
      const restored = await fixture({
        state: state === 'superseded' ? 'fresh' : 'installed',
        savedOperation: true,
        status: {
          state: 'complete',
          action: 'install',
          operation: ID,
          current,
          activation: { state }
        }
      });
      await restored.page.waitForSelector(
        '[data-screen="' + expectedScreen + '"]'
      );
      assert.equal(
        await restored.page.evaluate(() =>
          Boolean(localStorage.getItem('cytv.installer.operation'))
        ),
        expectedScreen === 'progress' || expectedScreen === 'recovery'
      );
      assert(
        await restored.page.evaluate(
          (key) =>
            document
              .getElementById('content')
              .innerText.includes(InstallerI18n.t(key)),
          textKey
        )
      );
      assert(
        (await restored.page.evaluate(() => calls)).every(
          (call) => call.includes(' inspect') || call.includes(' status ')
        )
      );
      await restored.context.close();
    }
    f = await fixture({
      state: 'recovery_required',
      active: {
        operation: ID,
        lease: LEASE,
        state: 'pending',
        action: 'remove'
      }
    });
    p = f.page;
    await p.waitForSelector('[data-screen="progress"]');
    assert(
      (await p.evaluate(() => calls)).some((c) =>
        c.includes('--operation ' + ID)
      )
    );
    assert(
      !(await p.evaluate(() => calls)).some((c) =>
        c.includes('--operation ' + LEASE)
      )
    );
    await f.context.close();
    f = await fixture({
      state: 'prerequisites',
      runtime: { privateRuntimeRequired: true, requiredSpace: 335544320 }
    });
    p = f.page;
    await p.waitForSelector('[data-screen="prerequisites"]');
    assert(
      !(await p.evaluate(() => calls)).some((c) =>
        c.includes('prepare-runtime')
      )
    );
    await p.locator('#prepare').click();
    await p.locator('#confirm').click();
    await p.waitForSelector('[data-screen="review"]');
    assert.equal(
      (await p.evaluate(() => calls)).filter((c) =>
        c.endsWith('prepare-runtime')
      ).length,
      1
    );
    await f.context.close();
    for (const [afterPrepare, screen, submits] of [
      [{ state: 'fresh', pin: SHA }, 'progress', 1],
      [
        {
          state: 'fresh',
          pin: SHA,
          homeChooser: {
            installed: false,
            launcher_active: false,
            external_home: false
          }
        },
        'progress',
        1
      ],
      [{ state: 'fresh', pin: SHA, homeChooser: null }, 'review', 0],
      // Stop after preparation when ownership changes or cannot be verified.
      [
        {
          state: 'fresh',
          pin: SHA,
          homeChooser: { installed: true, launcher_active: false }
        },
        'review',
        0
      ],
      [
        { state: 'fresh', pin: SHA, migrateAvailable: true },
        'existing-installation',
        0
      ],
      [{ state: 'fresh', pin: SHA, migrateAvailable: null }, 'recovery', 0],
      [{ state: 'fresh', pin: 'd'.repeat(64) }, 'review', 0],
      [{ state: 'installed', pin: SHA }, 'installed', 0],
      [
        {
          state: 'external_setup',
          code: 'no_root_setup_on_computer',
          pin: SHA
        },
        'edition-advice',
        0
      ]
    ]) {
      const prepared = await fixture({
        state: 'prerequisites',
        pin: SHA,
        afterPrepare
      });
      const page = prepared.page;
      await page.waitForSelector('#install');
      assert.equal(await page.locator('[role=radio]').count(), 0);
      await page.locator('#install').click();
      assert(
        (await page.evaluate(() => calls)).every((call) =>
          call.includes(' inspect')
        )
      );
      await page.locator('#confirm').click();
      await page.waitForFunction(
        (expected) =>
          window.calls.some((c) => c.includes(' install ')) ||
          document.querySelector('[data-screen="' + expected + '"]'),
        screen
      );
      const calls = await page.evaluate(() => window.calls);
      assert.equal(
        calls.filter((call) => call.endsWith('prepare-runtime')).length,
        1
      );
      const installs = calls.filter((call) => call.includes(' install '));
      assert.equal(installs.length, submits);
      await page.waitForSelector('[data-screen="' + screen + '"]');
      if (submits) {
        assert(installs[0].includes('--prepare-supervisor'));
        assert(installs[0].includes('--activate-after-install'));
        assert.equal(
          installs[0].includes('--migrate-packaged-home'),
          afterPrepare.migrateAvailable === true
        );
      }
      await prepared.context.close();
    }
    // Without Chooser, only direct activation is available.
    f = await fixture({
      state: 'fresh',
      pin: SHA,
      homeChooser: {
        installed: false,
        launcher_active: false,
        external_home: false
      }
    });
    await f.page.waitForSelector('#install');
    assert.equal(await f.page.locator('#install-home-chooser').count(), 0);
    assert.equal(await f.page.locator('[role=radio]').count(), 0);
    assert.equal(
      (await f.page.textContent('#install')).trim(),
      'Install and activate'
    );
    await f.context.close();
    f = await fixture({
      state: 'fresh',
      pin: SHA,
      homeChooser: {
        installed: true,
        launcher_active: false,
        external_home: false
      }
    });
    p = f.page;
    await p.waitForSelector('#install-home-chooser');
    assert.equal(await p.locator('[role=radio],#install').count(), 0);
    await p.locator('#install-home-chooser').click();
    await p.locator('#confirm').click();
    await p.waitForFunction(() =>
      window.calls.some((c) => c.includes(' install '))
    );
    const submitted = (await p.evaluate(() => calls)).filter((c) =>
      c.includes(' install ')
    );
    assert.equal(submitted.length, 1);
    assert(submitted[0].endsWith('--home-chooser'));
    assert(!submitted[0].includes('--activate-after-install'));
    await f.context.close();
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3' },
      homeChooser: {
        installed: true,
        launcher_active: false,
        external_home: false,
        cytv_selected: true
      }
    });
    await f.page.waitForSelector('[data-screen="installed"]');
    assert.equal(
      await f.page.locator('#activate').count(),
      0,
      'an old manual selection cannot reclaim Home'
    );
    await f.context.close();
    for (const homeChooser of [
      null,
      {},
      { installed: false, launcher_active: null },
      { installed: true, launcher_active: null }
    ]) {
      f = await fixture({ state: 'fresh', pin: SHA, homeChooser });
      p = f.page;
      await p.waitForSelector('[data-screen="review"]');
      assert.equal(
        await p.locator('#install,#install-home-chooser').count(),
        0
      );
      assert.equal(
        await p.evaluate(() => document.activeElement.id),
        'refresh'
      );
      await p.keyboard.press('Enter');
      await p.waitForFunction(
        () => window.calls.filter((c) => c.includes(' inspect')).length >= 2
      );
      assert(
        !(await p.evaluate(() => calls)).some((c) => c.includes(' install '))
      );
      await f.context.close();
    }
    for (const homeChooser of [
      null,
      { installed: true, launcher_active: false, external_home: false }
    ]) {
      f = await fixture({
        state: 'installed',
        versions: { root: '1.2.3' },
        homeChooser
      });
      await f.page.waitForSelector('[data-screen="installed"]');
      assert.equal(await f.page.locator('#activate').count(), 0);
      await f.context.close();
    }
    f = await fixture({
      state: 'fresh',
      pin: SHA,
      chooserRequired: true,
      homeChooser: {
        installed: false,
        launcher_active: false,
        external_home: false
      }
    });
    await f.page.waitForSelector('[data-screen="review"]');
    assert.equal(
      await f.page.locator('#install,#install-home-chooser').count(),
      0
    );
    assert(
      (await f.page.textContent('main')).includes(
        'Install and open Home Chooser'
      )
    );
    await f.context.close();
    f = await fixture({
      state: 'fresh',
      pin: SHA,
      homeChooser: {
        installed: true,
        launcher_active: true,
        external_home: false
      }
    });
    p = f.page;
    await p.waitForSelector('#open-chooser');
    assert.equal(await p.locator('#refresh').count(), 0);
    assert.equal(
      await p.evaluate(() => document.activeElement.id),
      'open-chooser'
    );
    assert.equal(
      await p.locator('#open-chooser').innerText(),
      'Open Home Chooser'
    );
    assert.equal(await p.locator('[role=radio]').count(), 0);
    assert.equal(await p.locator('#install').count(), 0);
    await p.locator('#open-chooser').click();
    assert.equal(
      await p.evaluate(() => window.openedChooser),
      'org.webosbrew.homechooser'
    );
    await p.evaluate(() => {
      window.model.homeChooser.launcher_active = false;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await p.waitForSelector('#install-home-chooser');
    assert.equal(await p.locator('#install').count(), 0);
    assert(
      !(await p.evaluate(() => calls)).some((c) => c.includes(' install '))
    );
    await f.context.close();
    // Returning from Chooser offers installation only after LG Home is selected.
    f = await fixture({
      state: 'chooser_setup',
      pin: SHA,
      homeChooser: { installed: true, launcher_active: true }
    });
    p = f.page;
    await p.waitForSelector('[data-screen="review"]');
    assert.equal(
      await p.locator('#install,#install-home-chooser,#refresh').count(),
      0
    );
    assert((await p.textContent('main')).includes('select LG Home'));
    await p.evaluate(() => {
      window.model.state = 'fresh';
      window.model.homeChooser = {
        installed: true,
        launcher_active: false,
        external_home: false
      };
    });
    await p.evaluate(() =>
      document.dispatchEvent(new Event('visibilitychange'))
    );
    await p.waitForSelector('#install-home-chooser');
    assert.equal(await p.locator('#install').count(), 0);
    assert.equal(
      await p.evaluate(() => document.activeElement.id),
      'install-home-chooser'
    );
    await p.keyboard.press('Enter');
    await p.waitForSelector('[data-screen="confirm"]');
    await p.locator('#confirm').click();
    await p.waitForFunction(() =>
      window.calls.some((c) => c.includes(' install '))
    );
    const chooserInstall = (await p.evaluate(() => calls)).find((c) =>
      c.includes(' install ')
    );
    assert(chooserInstall.endsWith(' --prepare-supervisor --home-chooser'));
    assert(!chooserInstall.includes('--activate-after-install'));
    await f.context.close();
    // A verified Home Chooser install has no activation to finish: its
    // completion retires the saved request and remembers Root (#997).
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3' },
      savedOperation: true,
      seedOnce: true,
      homeChooser: {
        installed: true,
        launcher_active: false,
        external_home: true
      },
      status: {
        operation: ID,
        action: 'install',
        stage: 'complete',
        state: 'complete',
        code: 'verified',
        home_manager: 'home-chooser',
        result: { external_home: 'home-chooser', home_changed: false }
      }
    });
    p = f.page;
    await p.waitForSelector('[data-screen="installed"]');
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.installer.operation')),
      null
    );
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.tile.home')),
      'root'
    );
    assert.equal(await p.locator('#open-chooser').count(), 1);
    assert.equal(await p.locator('#refresh').count(), 0);
    // Reopening with the same local storage stays on the installed Root tile.
    await p.reload();
    await p.waitForSelector('[data-screen="installed"]');
    assert(
      !(await p.evaluate(() => calls)).some((c) => c.includes(' status ')),
      'no saved request is read again'
    );
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.tile.home')),
      'root'
    );
    await f.context.close();
    // The receipt can outlive Root, for example after removal from a computer.
    // Without Root, both openings of the tile lead to setup, never to launch.
    f = await fixture({
      state: 'fresh',
      pin: SHA,
      savedOperation: true,
      seedOnce: true,
      homeChooser: { installed: true, launcher_active: false },
      status: {
        operation: ID,
        action: 'install',
        stage: 'complete',
        state: 'complete',
        code: 'verified',
        current: false,
        home_manager: 'home-chooser',
        result: { external_home: 'home-chooser', home_changed: false }
      }
    });
    p = f.page;
    for (const opening of ['first', 'second']) {
      if (opening === 'second') await p.goto('https://cytv.test/index.html');
      await p.waitForURL(/\/setup\.html/);
      await p.waitForSelector('#install-home-chooser');
      assert.deepStrictEqual(
        await p.evaluate(() => [
          localStorage.getItem('cytv.installer.operation'),
          localStorage.getItem('cytv.tile.home')
        ]),
        [null, null],
        opening + ' opening'
      );
    }
    await f.context.close();
    // Root can also be removed from a computer after the tile has already
    // remembered it. Returning from Chooser must clear that launch target without a receipt.
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3' },
      homeChooser: {
        installed: true,
        launcher_active: true,
        external_home: true
      }
    });
    p = f.page;
    await p.waitForSelector('#open-chooser');
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.tile.home')),
      'root'
    );
    await p.evaluate((pin) => {
      window.model = {
        state: 'fresh',
        pin,
        homeChooser: { installed: true, launcher_active: false }
      };
    }, SHA);
    await p.evaluate(() =>
      document.dispatchEvent(new Event('visibilitychange'))
    );
    await p.waitForSelector('#install-home-chooser');
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.tile.home')),
      null
    );
    await f.context.close();
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3' },
      homeChooser: {
        installed: true,
        launcher_active: false,
        external_home: true
      }
    });
    await f.page.waitForSelector('[data-screen="installed"]');
    await f.page.evaluate(() => {
      window.model.chooserDenied = true;
    });
    await f.page.locator('#open-chooser').click();
    assert.equal(
      await f.page.locator('#hint').textContent(),
      'Open Home Chooser manually.'
    );
    assert.equal(await f.page.locator('#activate').count(), 0);
    assert(
      (await f.page.textContent('main')).includes(
        'Home Chooser manages the Home button'
      )
    );
    await f.context.close();
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3' },
      homeChooser: {
        installed: true,
        launcher_active: true,
        external_home: true
      }
    });
    await f.page.waitForSelector('[data-screen="installed"]');
    p = f.page;
    assert.equal(await p.locator('#refresh,#restore,#activate').count(), 0);
    assert(!(await p.textContent('main')).includes('Another launcher'));
    await p.evaluate(() => {
      window.model.homeChooser.root_selected = false;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await p.waitForFunction(() =>
      document.body.innerText.includes('Another launcher')
    );
    assert((await p.textContent('main')).includes('Clean Your TV Home'));
    assert.equal(
      await p.evaluate(() => document.activeElement.id),
      'open-chooser'
    );
    await p.keyboard.press('Enter');
    assert.equal(
      await p.evaluate(() => window.openedChooser),
      'org.webosbrew.homechooser'
    );
    await p.evaluate(() => {
      window.model.homeChooser.root_selected = true;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await p.waitForFunction(() =>
      document.body.innerText.includes('Clean Your TV Home is selected')
    );
    assert.equal(await p.locator('#activate,#restore,#refresh').count(), 0);
    assert(!(await p.textContent('main')).includes('Another launcher'));
    assert(
      (await p.evaluate(() => calls)).every((c) => c.includes(' inspect'))
    );
    await p.evaluate(() => {
      window.model.homeChooser.launcher_active = false;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await p.waitForSelector('#restore');
    assert.equal(await p.locator('#refresh').count(), 0);
    await p.reload();
    await p.waitForSelector('#open-chooser');
    await f.page.locator('#remove').click();
    await f.page.waitForSelector('[data-screen="confirm"]');
    assert(
      (await f.page.textContent('main')).includes(
        'Select LG Home in Home Chooser before removing Clean Your TV'
      )
    );
    await f.context.close();
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3', 'root-updater': '2.3.4' }
    });
    p = f.page;
    await p.waitForSelector('[data-screen="installed"]');
    assert((await p.locator('#versions').textContent()).includes('1.2.3'));
    assert(
      !(await p.locator('#versions').textContent()).includes('System Updater')
    );
    assert.equal(await p.locator('#install').count(), 0);
    await p.locator('#remove').click();
    await p.waitForSelector('[data-screen="confirm"]');
    assert(
      !(await p.evaluate(() => calls)).some((c) => c.includes(' remove '))
    );
    await p.keyboard.press('Escape');
    assert.equal(await p.evaluate(() => document.activeElement.id), 'remove');
    await f.context.close();
    f = await fixture({
      state: 'installed',
      checks: { 'homebrew-access': 'pass' },
      loseCleanReply: true
    });
    p = f.page;
    await p.locator('#remove').click();
    await p.locator('#confirm').click();
    const removal = p.locator('[data-screen="clean-removal"]');
    await removal.locator('#save-report').waitFor();
    const cleanId = await p.evaluate(() =>
      localStorage.getItem('cytv.installer.clean-removal')
    );
    assert.match(cleanId, /^[a-f0-9]{32}$/);
    assert.deepEqual(await p.evaluate(() => cleanRequests), [
      { action: 'homebrew-remove', operation: cleanId, saved: cleanId }
    ]);
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.installer.operation')),
      null
    );
    assert.equal(
      await p.locator('#continue-removal,#remove-installer').count(),
      0
    );
    await p.locator('#save-report').click();
    await p.locator('#diagnostic-json').waitFor();
    assert.equal(
      JSON.parse(await p.locator('#diagnostic-json').textContent()).action,
      'uninstall'
    );
    await p.locator('#back').click();
    // Access can change after inspection while a removal receipt is retained.
    await p.evaluate(() => (model.execDenied = true));
    await p.locator('#refresh').click();
    await removal.locator('#save-report').waitFor();
    assert.match(await removal.textContent(), /0\.8\.0/);
    assert.equal(
      await removal.locator('#continue-removal,#remove-installer').count(),
      0
    );
    await p.locator('#save-report').click();
    const deniedRemoval = JSON.parse(
      await p.locator('#diagnostic-json').textContent()
    );
    assert.equal(deniedRemoval.action, 'uninstall');
    assert.equal(deniedRemoval.phase, 'homebrew-access');
    assert.equal(deniedRemoval.reason_code, 'homebrew_exec_denied');
    assert.equal(deniedRemoval.checks['homebrew-access'], 'fail');
    await p.locator('#back').click();
    await p.locator('#refresh').click();
    assert.deepEqual(
      (await p.evaluate(() => calls))
        .slice(1)
        .map((cmd) => cmd.split('bootstrap.js ')[1]),
      [
        'homebrew-remove --operation ' + cleanId,
        'homebrew-remove-status --operation ' + cleanId,
        'homebrew-remove-status --operation ' + cleanId
      ]
    );
    await p.reload();
    await p.waitForSelector('[data-clean-stage="requested"]');
    assert.deepEqual(await p.evaluate(() => cleanRequests), [
      { action: 'homebrew-remove-status', operation: cleanId, saved: cleanId }
    ]);
    for (const [status, selector] of [
      [
        {
          state: 'unknown',
          stage: 'unknown',
          code: 'unknown-operation',
          can_resume: false
        },
        '#continue-removal'
      ],
      [
        {
          state: 'pending',
          stage: 'restart-required',
          restart_required: true,
          can_resume: true
        },
        '[data-clean-stage="restart-required"]'
      ],
      [
        {
          state: 'recovery_required',
          stage: 'restart-required',
          can_resume: true
        },
        '#continue-removal'
      ]
    ]) {
      await p.evaluate((status) => {
        model.cleanStatus = { action: 'remove', current: false, ...status };
      }, status);
      await p.locator('#refresh').click();
      await p.locator(selector).waitFor();
      assert.equal(await p.locator('#remove-installer').count(), 0);
      if (status.restart_required)
        assert.equal(
          await p.locator('#continue-removal').textContent(),
          'Continue after restarting'
        );
    }
    assert(
      (await p.evaluate(() => cleanRequests)).every(
        (request) => request.action === 'homebrew-remove-status'
      )
    );
    await p.evaluate(() => {
      model.loseCleanReply = false;
      model.cleanStatus = {
        action: 'remove',
        state: 'unknown',
        can_resume: false
      };
    });
    await p.locator('#continue-removal').click();
    await p.waitForSelector('[data-clean-state="unknown"]');
    assert.deepEqual((await p.evaluate(() => cleanRequests)).at(-1), {
      action: 'homebrew-remove',
      operation: cleanId,
      saved: cleanId
    });
    for (const current of [false, true]) {
      await p.evaluate((current) => {
        model.cleanStatus = {
          action: 'remove',
          state: 'complete',
          stage: 'verified-clean',
          current
        };
      }, current);
      await p.locator('#refresh').click();
      await p.waitForSelector(
        `[data-clean-state="${current ? 'complete' : 'unknown'}"]`
      );
      assert.equal(
        await p.locator('#remove-installer').count(),
        Number(current)
      );
    }
    assert.equal(
      (await p.evaluate(() => cleanRequests)).filter(
        (request) => request.action === 'homebrew-remove-tile'
      ).length,
      0
    );
    await p.evaluate(() => {
      model.tileRemoval = {
        action: 'remove',
        state: 'complete',
        stage: 'verified-clean',
        code: 'installer-removed',
        current: true
      };
    });
    await p.locator('#remove-installer').click();
    await p.waitForSelector('[data-confirm-action="remove-installer"]');
    await p.evaluate(() => (model.execDenied = true));
    await p.locator('#confirm').click();
    await removal.locator('#save-report').waitFor();
    assert.match(await removal.textContent(), /0\.8\.0/);
    assert.equal(await p.locator('#remove-installer').count(), 0);
    await p.evaluate(() => (model.execDenied = false));
    await p.locator('#refresh').click();
    await p.locator('#remove-installer').waitFor();
    assert.deepEqual((await p.evaluate(() => cleanRequests)).at(-1), {
      action: 'homebrew-remove-status',
      operation: cleanId,
      saved: cleanId
    });
    await p.locator('#remove-installer').click();
    await p.locator('#confirm').click();
    await p.waitForFunction(
      () => cleanRequests.at(-1).action === 'homebrew-remove-tile'
    );
    assert.deepEqual((await p.evaluate(() => cleanRequests)).at(-1), {
      action: 'homebrew-remove-tile',
      operation: cleanId,
      saved: cleanId
    });
    await p.waitForSelector('[data-clean-state="complete"]');
    assert.equal(await p.locator('#remove-installer,#refresh').count(), 0);
    await f.context.close();
    f = await fixture({ state: 'fresh', loseReply: true });
    p = f.page;
    await p.waitForSelector('#install');
    await p.locator('#install').click();
    await p.locator('#confirm').click();
    await p.waitForSelector('[data-screen="progress"]');
    assert.equal(
      (await p.evaluate(() => calls)).filter((c) => c.includes(' install '))
        .length,
      1
    );
    assert.equal(await p.locator('#install').count(), 0);
    await p.locator('#refresh').click();
    assert.equal(
      (await p.evaluate(() => calls)).filter((c) => c.includes(' install '))
        .length,
      1
    );
    await f.context.close();
    f = await fixture(
      {
        state: 'recovery_required',
        active: {
          operation: ID,
          state: 'recovery_required',
          action: 'install'
        },
        status: {
          operation: ID,
          state: 'recovery_required',
          action: 'install',
          can_resume: true
        }
      },
      'cs'
    );
    p = f.page;
    await p.waitForSelector('#resume');
    assert.equal(
      await p.locator('#resume').textContent(),
      'Pokračovat v původní operaci · Instalovat'
    );
    await p.locator('#resume').click();
    assert(
      (await p.locator('#content').textContent()).includes(
        'Odesílání neznámých balíčků zůstane zablokováno.'
      )
    );
    assert(
      !(await p.evaluate(() => calls)).some((c) => c.includes('--resume'))
    );
    await p.locator('#confirm').click();
    await p.waitForSelector('[data-screen="progress"]');
    assert(
      (await p.evaluate(() => calls)).some((c) =>
        c.endsWith('install --operation ' + 'a'.repeat(32) + ' --resume')
      )
    );
    await f.context.close();
    f = await fixture(
      {
        state: 'recovery_required',
        code: 'operation_requires_recovery',
        reason: 'restart-required',
        failure: {
          inspect_check: 'live_original_worker',
          errorText: 'secret 10.1.2.3'
        }
      },
      'ru'
    );
    p = f.page;
    await p.waitForSelector('#save-report');
    assert.match(
      await p.locator('#diagnostic-reason').textContent(),
      /нужен перезапуск/
    );
    assert.match(
      await p.locator('#diagnostic-next').textContent(),
      /Проверить статус/
    );
    await p.locator('#save-report').focus();
    await p.keyboard.press('Enter');
    await p.waitForSelector('[data-screen="diagnostic-report"]');
    assert.match(
      await p.locator('#diagnostic-storage').textContent(),
      /Отчёт сохранён/
    );
    const reportText = await p.locator('#diagnostic-json').textContent();
    const report = JSON.parse(reportText);
    assert.equal(report.homebrew.detail, 'live_original_worker');
    assert.equal(report.frontend, 'homebrew');
    assert.equal(report.schema, 1);
    assert(!reportText.includes('10.1.2.3') && !reportText.includes('secret'));
    const qr = await p.locator('#diagnostic-qr').evaluate((canvas) => {
      const { width, height } = canvas;
      const pixels = canvas.getContext('2d').getImageData(0, 0, width, height);
      return { width, height, pixels: Array.from(pixels.data) };
    });
    const decoded = require('jsqr')(
      Uint8ClampedArray.from(qr.pixels),
      qr.width,
      qr.height
    );
    assert.ok(decoded, 'the production QR is decodable');
    const reportUrl = new URL(decoded.data);
    assert.equal(reportUrl.origin, 'https://cytv.click');
    assert.equal(reportUrl.pathname, '/support/homebrew/');
    assert.equal(reportUrl.search, '');
    assert.deepEqual(
      require('../app/report-format.js').decode(reportUrl.hash),
      report
    );
    await p.keyboard.press('Escape');
    assert.equal(
      await p.evaluate(() => document.activeElement.id),
      'save-report'
    );
    await p.reload();
    await p.locator('#open-report').click();
    assert.equal(await p.locator('#diagnostic-json').textContent(), reportText);
    await p.locator('#back').click();
    await p.evaluate(() => {
      Storage.prototype.setItem = function () {
        throw new Error('storage not available');
      };
    });
    await p.locator('#save-report').click();
    assert.match(
      await p.locator('#diagnostic-storage').textContent(),
      /не смог сохранить/
    );
    const latestReport = JSON.parse(
      await p.locator('#diagnostic-json').textContent()
    );
    assert.deepEqual(
      { ...latestReport, timestamp_utc: report.timestamp_utc },
      report
    );
    await f.context.close();
    f = await fixture({ state: 'fresh' });
    p = f.page;
    await p.waitForSelector('[data-screen="review"]');
    await p.evaluate(() =>
      document.dispatchEvent(
        new CustomEvent('webOSRelaunch', {
          detail: { params: { cytvDebloat: true } }
        })
      )
    );
    await p.waitForURL('**/debloat.html');
    await p.waitForFunction(() => window.CYTVDebloatPage === true);
    await f.context.close();
    f = await fixture(
      {
        state: 'prerequisites',
        pin: SHA,
        runtimeFailure: true,
        checks: { 'homebrew-access': 'pass', 'python-runtime': 'pending' }
      },
      'ru',
      { width: 1280, height: 720 }
    );
    p = f.page;
    await p.locator('#install').click();
    await p.locator('#confirm').click();
    await p
      .locator(
        '[data-screen="checking"] [data-check="python-runtime"][data-status="running"]'
      )
      .waitFor();
    await p
      .locator('[data-check="python-runtime"][data-status="fail"]')
      .waitFor();
    await p.evaluate(() => document.fonts.ready);
    assert(
      await p
        .locator('#save-report')
        .evaluate((el) => el.getBoundingClientRect().bottom <= innerHeight),
      'the TV offers a visible report action on the failing step at 720p'
    );
    await p.locator('#save-report').click();
    const runtimeReport = JSON.parse(
      await p.locator('#diagnostic-json').textContent()
    );
    assert.equal(runtimeReport.phase, 'python-runtime');
    assert.equal(runtimeReport.reason_code, 'runtime_unconfirmed');
    await f.context.close();
    for (const savedOperation of [false, true]) {
      f = await fixture({
        execDenied: true,
        savedOperation,
        channelReply: savedOperation
          ? { returnValue: false }
          : {
              returnValue: true,
              appInfo: {
                id: 'org.webosbrew.hbchannel',
                version: '0.7.3',
                title: 'private-title'
              }
            }
      });
      p = f.page;
      await p.waitForSelector('[data-screen="homebrew-access"]');
      assert((await p.locator('#content').textContent()).includes('0.8.0'));
      assert.equal(await p.locator('#diagnostic-next').count(), 0);
      assert((await p.locator('#content').textContent()).includes('Android'));
      assert.equal(
        await p
          .locator('#install,#activate,#remove,#restore,#prepare,#resume')
          .count(),
        0
      );
      assert.equal(
        await p.evaluate(() =>
          localStorage.getItem('cytv.installer.operation')
        ),
        savedOperation ? ID : null
      );
      assert.equal(
        (await p.evaluate(() => calls)).length,
        1,
        'denied inspect does not start runtime/status/mutation'
      );
      await p.locator('#refresh').focus();
      await p.keyboard.press('ArrowDown');
      assert.equal(
        await p.evaluate(() => document.activeElement.id),
        'save-report',
        'the first recovery action after retry is reachable with the remote'
      );
      assert.equal(await p.evaluate(() => window.versionQueries), undefined);
      await p.locator('#save-report').click();
      const saved = await p.locator('#diagnostic-json').textContent();
      const report = JSON.parse(saved);
      assert.equal(report.reason_code, 'homebrew_exec_denied');
      assert.equal(
        report.homebrew.versions.homebrew,
        savedOperation ? undefined : '0.7.3'
      );
      assert(!saved.includes('private-title'));
      assert.deepEqual(await p.evaluate(() => window.versionQueries), [
        { id: 'org.webosbrew.hbchannel' }
      ]);
      await p.locator('#back').click();
      await p.locator('#refresh').click();
      assert(
        (await p.evaluate(() => calls)).every((c) =>
          / inspect --prepare-supervisor( --progress [a-f0-9]{32})?$/.test(c)
        ),
        'retry only inspects'
      );
      await p.evaluate(() => {
        model = {
          state: 'fresh',
          status: { state: 'unknown', operation: window.saved }
        };
      });
      await p.locator('#refresh').click();
      await p.waitForSelector(
        savedOperation ? '[data-screen="recovery"]' : '[data-screen="review"]'
      );
      assert(
        !(await p.evaluate(() => calls)).some((c) => c.includes(' install ')),
        'recovery never resubmits'
      );
      await f.context.close();
    }
    f = await fixture({ state: 'fresh' });
    p = f.page;
    await p.waitForSelector('#install');
    await p.locator('#install').click();
    await p.evaluate(() => {
      model.execDenied = true;
    });
    await p.locator('#confirm').click();
    await p.waitForSelector('[data-screen="homebrew-access"]');
    assert(
      /^[a-f0-9]{32}$/.test(
        await p.evaluate(() => localStorage.getItem('cytv.installer.operation'))
      )
    );
    assert.equal(
      (await p.evaluate(() => calls)).filter((c) => c.includes(' install '))
        .length,
      1
    );
    assert.equal(await p.locator('#restore,#resume,#install').count(), 0);
    await f.context.close();
    f = await fixture({
      state: 'fresh',
      savedOperation: true,
      denyStatus: true
    });
    p = f.page;
    await p.waitForSelector('[data-screen="homebrew-access"]');
    assert.deepEqual(
      (await p.evaluate(() => calls)).map((c) =>
        c.includes(' status ') ? 'status' : 'inspect'
      ),
      ['inspect', 'status']
    );
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.installer.operation')),
      ID
    );
    assert.equal(await p.locator('#restore,#resume').count(), 0);
    await p.evaluate(() => {
      model.denyStatus = false;
      model.status = { state: 'unknown', operation: window.saved };
    });
    await p.locator('#refresh').click();
    await p.waitForSelector('[data-screen="recovery"]');
    await f.context.close();
    f = await fixture({ state: 'fresh', savedOperation: true });
    p = f.page;
    await p.waitForSelector('[data-screen="progress"]');
    await p.evaluate(() => {
      model.denyStatus = true;
    });
    await p.waitForSelector('[data-screen="homebrew-access"]', {
      timeout: 12000
    });
    assert.equal(
      (await p.evaluate(() => calls)).filter((c) => c.includes(' status '))
        .length,
      2,
      'poll denial stops the polling screen'
    );
    assert.equal(
      await p.evaluate(() => localStorage.getItem('cytv.installer.operation')),
      ID
    );
    assert.equal(await p.locator('#restore,#resume').count(), 0);
    await f.context.close();
    f = await fixture({ state: 'fresh', noHbc: true });
    p = f.page;
    await p.waitForSelector('[data-screen="unsupported"]');
    assert.equal(await p.locator('#install').count(), 0);
    await f.context.close();
    f = await fixture({
      state: 'installed',
      versions: { root: '1.2.3', 'root-updater': '2.3.4' },
      status: {
        state: 'complete',
        current: false,
        action: 'install',
        operation: ID
      }
    });
    p = f.page;
    await p.waitForSelector('#activate');
    await p.evaluate(
      (id) => localStorage.setItem('cytv.installer.operation', id),
      ID
    );
    await p.reload();
    await p.waitForSelector('[data-screen="installed"]');
    assert.equal(await p.locator('#install').count(), 0);
    await f.context.close();
    for (const locale of [
      'en',
      'de',
      'es',
      'pt-BR',
      'fr',
      'it',
      'ko',
      'hi',
      'pl',
      'ru',
      'cs',
      'zh-Hans',
      'zh-Hant'
    ])
      for (const size of [
        { width: 1280, height: 720 },
        { width: 1920, height: 1080 }
      ]) {
        f = await fixture(
          {
            state: 'installed',
            versions: { root: '1.2.3', 'root-updater': '2.3.4' }
          },
          locale,
          size
        );
        p = f.page;
        await p.waitForSelector('[data-screen="installed"]');
        await p.evaluate(() => document.fonts.ready);
        const metrics = await p.evaluate(() => ({
          width: innerWidth,
          scroll: document.documentElement.scrollWidth,
          font: parseFloat(
            getComputedStyle(document.querySelector('#content p')).fontSize
          ),
          lang: document.documentElement.lang
        }));
        assert(metrics.scroll <= metrics.width, JSON.stringify(metrics));
        assert(metrics.font >= 24);
        assert.equal(metrics.lang, locale);
        await p.locator('#remove').focus();
        await p.keyboard.press('ArrowDown');
        const rect = await p.evaluate(() => {
          const r = document.activeElement.getBoundingClientRect();
          return { top: r.top, bottom: r.bottom };
        });
        assert(
          rect.top >= 0 && rect.bottom <= size.height,
          'remote focus remains visible'
        );
        if (
          process.env.CYTV_SCREENSHOTS &&
          ['de', 'hi', 'ko'].includes(locale)
        ) {
          const dest = path.join(
            process.env.CYTV_SCREENSHOTS,
            locale + '-' + size.width + '.png'
          );
          await p.screenshot({ path: dest });
          console.log('SCREENSHOT', dest, JSON.stringify(metrics));
        }
        await p.evaluate(() => {
          model.homeChooser = {
            installed: true,
            external_home: true,
            launcher_active: true,
            root_selected: false
          };
          document.dispatchEvent(new Event('visibilitychange'));
        });
        await p.waitForSelector('#open-chooser');
        assert.equal(await p.locator('#refresh,#activate,#restore').count(), 0);
        const box = await p.locator('#open-chooser').boundingBox();
        assert(
          box.x >= 0 &&
            box.x + box.width <= size.width &&
            box.y >= 0 &&
            box.y + box.height <= size.height,
          locale + ' Home Chooser action visible'
        );
        if (locale === 'ru') {
          assert.equal(
            await p.locator('#open-chooser').innerText(),
            'Открыть Home Chooser'
          );
          assert(
            (await p.textContent('main')).includes(
              'Сейчас выбран другой лаунчер.'
            )
          );
        }
        await p.evaluate(() => {
          model.execDenied = true;
          document.dispatchEvent(new Event('visibilitychange'));
        });
        await p.waitForSelector('[data-screen="homebrew-access"]');
        assert.equal(await p.locator('#install,#restore,#prepare').count(), 0);
        assert(
          (await p.locator('#content').textContent()).includes('0.8.0'),
          locale + ' localized prerequisite'
        );
        await p.locator('#refresh').focus();
        await p.keyboard.press('ArrowDown');
        const denialRect = await p.locator('#close').boundingBox();
        assert(
          denialRect.y >= 0 && denialRect.y + denialRect.height <= size.height,
          locale + ' denial focus visible'
        );
        if (process.env.CYTV_SCREENSHOTS && ['de', 'hi', 'ko'].includes(locale))
          await p.screenshot({
            path: path.join(
              process.env.CYTV_SCREENSHOTS,
              'denied-' + locale + '-' + size.width + '.png'
            )
          });
        await f.context.close();
      }
    console.log(
      'PASS TV UI: exact exec denial at inspect/submit/status/poll, retained-request recovery, inspect-only reopen, durable foreign request, explicit runtime, cancellation, one submission/lost reply, installed versions, D-pad/Back/focus, thirteen locales at 720p/1080p'
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
