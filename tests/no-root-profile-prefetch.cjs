// Run against the exact Home IPK and its ordinary installer-generated apps.js.
const assert = require('node:assert/strict');
const path = require('node:path');

module.exports = async function (browser, origin, directory, version) {
  for (const scenario of [
    'pending',
    'error',
    'malformed',
    'unavailable',
    'restore',
    'developer',
    'generic-developer',
    'generic-root'
  ]) {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.setDefaultTimeout(7500);
    try {
      if (scenario.includes('developer') || scenario.startsWith('generic-')) {
        const variant = scenario === 'developer' ? 'developer' : 'generic';
        await page.route('**/apps.js', (route) =>
          route.fulfill({
            path: path.join(directory, 'fixture-' + variant + '.js')
          })
        );
      }
      await page.addInitScript(
        ({ scenario, version }) => {
          const key = 'tvhome.no-root-connection.v1';
          if (scenario === 'generic-root')
            localStorage.setItem(key, 'root-ssh');
          if (scenario === 'generic-developer')
            localStorage.setItem(key, 'developer-mode');
          if (scenario === 'developer') localStorage.setItem(key, 'root-ssh'); // packaged marker wins
          const doc = Number(sessionStorage.documents || 0) + 1;
          sessionStorage.documents = doc;
          window.webOSSystem = window.PalmSystem = {
            launchParams:
              scenario === 'pending'
                ? JSON.stringify({
                    cytvPrepareHome: true,
                    cytvPrepareGeneration: 1
                  })
                : '{}',
            hide() {},
            activate() {
              window.shows = (window.shows || 0) + 1;
            }
          };
          window.PalmServiceBridge = class {
            call(uri, raw) {
              const method = uri.split('/').pop();
              const payload = JSON.parse(raw);
              const reply = (result) =>
                this.onservicecallback(JSON.stringify(result));
              if (uri.includes('com.cleanyourtv.system.updater.service/')) {
                const calls = JSON.parse(sessionStorage.systemCalls || '[]');
                calls.push({
                  method,
                  payload,
                  doc,
                  early:
                    !document.body &&
                    !document.querySelector('link[rel=stylesheet]'),
                  rendered: !!window.RootLauncherRendered
                });
                sessionStorage.systemCalls = JSON.stringify(calls);
                if (method === 'restoreProfile') {
                  if (scenario === 'pending' && !window.profileReleased) {
                    window.finishProfile = () => {
                      window.profileReleased = true;
                      reply({
                        returnValue: true,
                        result: payload.startup ? { startupState: null } : null
                      });
                    };
                    return;
                  }
                  if (scenario === 'error')
                    return reply({
                      returnValue: false,
                      errorText: 'Profile temporarily locked'
                    });
                  if (scenario === 'unavailable')
                    return reply({
                      returnValue: false,
                      errorText: 'Service not registered'
                    });
                  if (scenario === 'malformed')
                    return reply({
                      returnValue: true,
                      result: { transaction: 'x' }
                    });
                  if (scenario === 'restore')
                    return reply({
                      returnValue: true,
                      result: {
                        transaction: 'a'.repeat(32),
                        version,
                        phase: 'verifying',
                        profile: {
                          schema: 1,
                          inventory: {
                            apps: [
                              {
                                id: 'test.restored',
                                title: 'Restored',
                                icon: 'data:image/png;base64,YQ=='
                              }
                            ],
                            inputs: []
                          },
                          config: { columns: 5, dockApps: [], hiddenApps: [] },
                          settings: { 'tvhome.language': 'de' },
                          browserState: {
                            schema: 1,
                            local: {
                              'tvhome.language': 'de',
                              'tvhome.no-root-connection.v1': 'root-ssh'
                            },
                            themes: [],
                            wallpapers: []
                          }
                        }
                      }
                    });
                }
                return reply({
                  returnValue: true,
                  result:
                    method === 'restoreProfile' && payload.startup
                      ? { startupState: null }
                      : null
                });
              }
              if (method === 'ribbonPresentationContext')
                return reply({
                  returnValue: true,
                  generation: 1,
                  session: 'b'.repeat(32),
                  observedAgeMs: 1,
                  sourceRevision: 1,
                  eligible: true,
                  content: true
                });
              setTimeout(
                () =>
                  reply({
                    returnValue: false,
                    errorText: 'Service not registered'
                  }),
                0
              );
            }
            cancel() {}
          };
        },
        { scenario, version }
      );
      await page.goto(origin + '/index.html', { waitUntil: 'commit' });
      if (scenario === 'pending') {
        await page.waitForFunction(
          () => window.HomeData && document.readyState === 'complete'
        );
        assert.equal(
          await page.evaluate(
            () =>
              !!window.NoRootHomeWindow ||
              !!window.RootLauncherRendered ||
              !!window.shows
          ),
          false,
          'pending restore gates renderer and activation'
        );
        await page.evaluate(() => finishProfile());
      }
      if (scenario === 'error' || scenario === 'malformed') {
        await page.waitForFunction(
          (message) =>
            document
              .querySelector('#systemUpdateStatus')
              ?.textContent.includes(message),
          scenario === 'error'
            ? 'Profile temporarily locked'
            : 'Invalid system update backup'
        );
        assert.equal(
          await page.evaluate(() => !!window.RootLauncherRendered),
          false
        );
      } else {
        await page.waitForFunction(() => window.RootLauncherRendered === true);
        if (scenario === 'pending') {
          assert.deepEqual(
            await page.evaluate(() => [
              document.body.dataset.homePresentation,
              window.shows || 0
            ]),
            ['closed', 0]
          );
        } else if (scenario === 'restore') {
          await page.waitForFunction(() =>
            JSON.parse(sessionStorage.systemCalls).some(
              (call) => call.method === 'healthy'
            )
          );
          assert.deepEqual(
            await page.evaluate(() => [
              localStorage.getItem('tvhome.language'),
              document.querySelector('#tiles .item[data-app-id]').dataset.appId
            ]),
            ['de', 'test.restored']
          );
        }
      }
      const calls = await page.evaluate(() =>
        JSON.parse(sessionStorage.systemCalls || '[]')
      );
      if (scenario.includes('developer')) assert.deepEqual(calls, [], scenario);
      else {
        const restores = calls.filter(
          (call) => call.method === 'restoreProfile'
        );
        const startup = restores[0]?.payload.startup === true;
        const retry =
          scenario === 'unavailable' ||
          (!startup && ['pending', 'generic-root'].includes(scenario));
        const documents =
          scenario === 'restore' ? [1, 2] : retry ? [1, 1] : [1];
        assert.deepEqual(
          restores.map((call) => call.doc),
          documents,
          scenario
        );
        assert.deepEqual(
          restores.map((call) => call.early),
          retry ? [true, false] : documents.map(() => true),
          scenario
        );
        for (const call of restores) {
          assert(!call.rendered, scenario);
          const expected = { edition: 'no-root' };
          if (startup) expected.startup = true;
          if (scenario === 'restore' && call.doc === 2)
            expected.applied =
              'browser1:system:' + 'a'.repeat(32) + ':' + version + ':install';
          assert.deepEqual(call.payload, expected);
        }
        if (scenario === 'restore')
          assert(calls.find((call) => call.method === 'healthy').rendered);
      }
      assert.deepEqual(errors, [], scenario);
    } catch (error) {
      const state = await page.evaluate(() => ({
        documents: sessionStorage.documents,
        calls: JSON.parse(sessionStorage.systemCalls || '[]').map(
          (call) => call.method
        ),
        status: document.querySelector('#systemUpdateStatus')?.textContent,
        presentation: document.body?.dataset.homePresentation,
        installed: !!window.NoRootHomeWindow,
        rendered: !!window.RootLauncherRendered
      }));
      throw new Error(scenario + ' ' + JSON.stringify({ state, errors }), {
        cause: error
      });
    } finally {
      await page.close();
    }
  }
  console.log(
    'Profile request passed pending, early error, malformed backup, service unavailable, durable restore/reload, and connection mode checks'
  );
};
