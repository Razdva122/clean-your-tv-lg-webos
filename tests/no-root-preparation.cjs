'use strict';
// The personalized Home, theme store and card layout come from the supplied IPK.
// Hold animation frames to reproduce a hidden WAM window, and control LS2 replies
// independently of the real browser's storage and keyboard event delivery.
const assert = require('node:assert/strict');

const preparation = { cytvPrepareHome: true, cytvPrepareGeneration: 19 };
const physical = { cytvHome: { reason: 'home', generation: 20 } };
const liquid = 'builtin:liquid-glass';
const previousTrial = {
  kind: 'trial',
  id: 'builtin:ribbon',
  previous: { id: liquid, title: 'Liquid Glass' }
};
const denied = { returnValue: false };
function permit(generation) {
  return {
    returnValue: true,
    eligible: true,
    content: true,
    generation,
    observedAgeMs: 1,
    session: 'a'.repeat(32),
    sourceRevision: 1
  };
}

function wait(page, fn, arg) {
  return page.waitForFunction(fn, arg, { polling: 20, timeout: 7500 });
}
async function load(
  context,
  origin,
  launch,
  trial = null,
  holdWallpaper = false
) {
  const page = await context.newPage();
  await page.addInitScript(
    ({ launch, trial, liquid, holdWallpaper }) => {
      const f = (window.preparationFixture = {
        shows: 0,
        hides: 0,
        closes: 0,
        requests: []
      });
      if (holdWallpaper) {
        const open = IDBFactory.prototype.open;
        IDBFactory.prototype.open = function (...args) {
          const request = open.apply(this, args);
          if (args[0] === 'ctv-personal-wallpaper-v1') {
            // Complete the real DB operation and defer only its notification.
            request.addEventListener(
              'success',
              (event) => {
                event.stopImmediatePropagation();
                f.resumeWallpaper = () => request.onsuccess(event);
              },
              true
            );
          }
          return request;
        };
      }
      window.PalmSystem = window.webOSSystem = {
        launchParams: JSON.stringify(launch),
        activate() {
          f.shows++;
        },
        hide() {
          f.hides++;
        }
      };
      window.close = () => f.closes++;
      const frame = window.requestAnimationFrame.bind(window);
      const cancel = window.cancelAnimationFrame.bind(window);
      const held = new Map();
      let next = 0;
      window.requestAnimationFrame = (cb) => {
        held.set(++next, cb);
        return next;
      };
      window.cancelAnimationFrame = (id) => held.delete(id);
      f.resumeFrames = () => {
        window.requestAnimationFrame = frame;
        window.cancelAnimationFrame = cancel;
        for (const cb of held.values()) frame(cb);
        held.clear();
      };
      window.PalmServiceBridge = class {
        cancel() {}
        call(uri, raw) {
          const send = (value) => this.onservicecallback(JSON.stringify(value));
          if (uri.endsWith('/ribbonPresentationContext')) f.requests.push(send);
          else if (uri.endsWith('/restoreProfile')) {
            const finish = () =>
              send({
                returnValue: true,
                result: JSON.parse(raw).startup ? { startupState: null } : null
              });
            if (f.restored) setTimeout(finish, 0);
            else
              f.restore = () => {
                f.restored = true;
                finish();
              };
          } else
            setTimeout(
              () =>
                send({
                  returnValue: false,
                  errorText: 'Service not registered'
                }),
              0
            );
        }
      };
      if (!localStorage.getItem('fixture.preparation.seeded')) {
        localStorage.setItem('fixture.preparation.seeded', '1');
        localStorage.setItem(
          'tvhome.theme.choice.v1',
          JSON.stringify({ id: liquid, title: 'Liquid Glass' })
        );
        if (trial)
          localStorage.setItem('tvhome.theme.trial.v1', JSON.stringify(trial));
      }
    },
    { launch, trial, liquid, holdWallpaper }
  );
  await page.goto(origin + '/index.html', { waitUntil: 'domcontentloaded' });
  return page;
}
async function relaunch(page, params) {
  await page.evaluate((params) => {
    webOSSystem.launchParams = JSON.stringify(params);
    document.dispatchEvent(
      new CustomEvent('webOSRelaunch', { detail: params })
    );
  }, params);
}
async function answer(page, index, reply) {
  await wait(page, (i) => preparationFixture.requests.length > i, index);
  await page.evaluate(
    ([i, value]) => preparationFixture.requests[i](value),
    [index, reply]
  );
}
async function restore(page) {
  await wait(page, () => !!preparationFixture.restore);
  await page.evaluate(() => preparationFixture.restore());
}
async function cards(page) {
  await wait(page, () => {
    const items = [
      ...document.querySelectorAll('#tiles .item.shown[data-app-id]')
    ];
    return (
      items.length === 6 &&
      !document
        .querySelector('#homeSurface')
        .classList.contains('ctv-starting') &&
      items.every((item) => {
        const box = item.querySelector('.card')?.getBoundingClientRect();
        return box && box.width > 20 && box.height > 20;
      })
    );
  });
}
function read(page) {
  return page.evaluate(() => ({
    mode: document.body.dataset.homePresentation,
    choice:
      JSON.parse(localStorage.getItem('tvhome.theme.choice.v1'))?.id ?? null,
    marker: JSON.parse(localStorage.getItem('tvhome.theme.trial.v1')),
    theme: window.ThemeManager.current().id,
    shows: preparationFixture.shows,
    hides: preparationFixture.hides,
    closes: preparationFixture.closes
  }));
}
async function prepared(c, origin) {
  const page = await load(c, origin, preparation);
  await answer(page, 0, permit(19));
  await restore(page);
  await cards(page);
  const state = await read(page);
  assert.deepEqual(
    [state.mode, state.shows, state.theme, state.marker],
    ['closed', 0, liquid, null]
  );
  return page;
}

async function backWhilePending(c, origin) {
  const page = await prepared(c, origin);
  await relaunch(page, physical);
  await wait(page, () => preparationFixture.requests.length === 2);
  await page.keyboard.press('Escape');
  await answer(page, 1, permit(20));
  const state = await read(page);
  assert.deepEqual([state.mode, state.shows, state.hides], ['closed', 0, 1]);
}
async function dismissAndEvict(c, origin) {
  const page = await prepared(c, origin);
  await relaunch(page, {});
  await wait(page, () => preparationFixture.shows === 1);
  assert.deepEqual((await read(page)).marker, { kind: 'boot', id: liquid });
  await page.keyboard.press('Escape');
  const hidden = await read(page);
  assert.deepEqual(
    [hidden.mode, hidden.marker, hidden.choice],
    ['closed', null, liquid]
  );
  await page.close();
  // Same app origin and durable store, fresh document as after WAM eviction.
  const next = await load(c, origin, { reason: 'startup' });
  await restore(next);
  await cards(next);
  await next.evaluate(() => preparationFixture.resumeFrames());
  await wait(next, () => window.RootLauncherRendered === true);
  const state = await read(next);
  assert.deepEqual(
    [state.mode, state.choice, state.theme],
    ['full', liquid, liquid]
  );
}
async function existingPreview(c, origin) {
  const page = await load(c, origin, preparation, previousTrial);
  await answer(page, 0, permit(19));
  await restore(page);
  await wait(page, () => !!window.HomeUIReady);
  // A denied physical request forces the controller to finish reading this
  // launch; its response synchronizes the assertion with real boot routing.
  await relaunch(page, physical);
  await answer(page, 1, denied);
  await wait(page, () => preparationFixture.hides === 1);
  const hidden = await read(page);
  assert.deepEqual(
    [hidden.mode, hidden.shows, hidden.choice, hidden.marker],
    ['closed', 0, liquid, previousTrial]
  );
  await relaunch(page, {});
  await cards(page);
  await wait(page, () => preparationFixture.shows === 1);
  const state = await read(page);
  assert.deepEqual(
    [state.theme, state.choice, state.marker],
    ['builtin:classic', null, null]
  );
}
async function backDuringThemeRecovery(c, origin) {
  const page = await load(c, origin, preparation, previousTrial, true);
  await answer(page, 0, permit(19));
  await restore(page);
  await wait(
    page,
    () => !!window.HomeUIReady && !!preparationFixture.resumeWallpaper
  );
  await relaunch(page, physical);
  await answer(page, 1, permit(20));
  await wait(
    page,
    () => localStorage.getItem('tvhome.theme.trial.v1') === null
  );
  await page.keyboard.press('Escape');
  await page.evaluate(() => preparationFixture.resumeWallpaper());
  await cards(page);
  // A cancelled request must not be refreshed and activated after recovery.
  const calls = await page.evaluate(() => preparationFixture.requests.length);
  assert.equal(calls, 2);
  const state = await read(page);
  assert.deepEqual([state.mode, state.shows, state.hides], ['closed', 0, 1]);
}
async function immediateLaunch(c, origin) {
  const page = await load(c, origin, preparation);
  await wait(
    page,
    () =>
      preparationFixture.requests.length === 1 && !!preparationFixture.restore
  );
  await relaunch(page, {});
  await answer(page, 0, denied);
  assert.deepEqual(
    await page.evaluate(() => [
      preparationFixture.shows,
      preparationFixture.closes
    ]),
    [0, 0]
  );
  await restore(page);
  await cards(page);
  await wait(page, () => preparationFixture.shows === 1);
  await relaunch(page, preparation);
  const state = await read(page);
  assert.deepEqual([state.mode, state.shows, state.closes], ['full', 1, 0]);
}

module.exports = async function (browser, origin, viewport) {
  for (const scenario of [
    backWhilePending,
    dismissAndEvict,
    existingPreview,
    backDuringThemeRecovery,
    immediateLaunch
  ]) {
    const context = await browser.newContext({ viewport });
    try {
      await context.route('**/*', (route) =>
        new URL(route.request().url()).origin === origin
          ? route.continue()
          : route.abort()
      );
      await scenario(context, origin);
      console.log('PASS prepared Home ' + scenario.name);
    } finally {
      await context.close();
    }
  }
};
