'use strict';
const assert = require('assert/strict'),
  fs = require('fs'),
  vm = require('vm');
function load(navigator, indexedDB, language) {
  const context = {
    navigator,
    indexedDB,
    HomeI18n: { language: () => language },
    Promise,
    setTimeout,
    clearTimeout,
    Math,
    isFinite,
    document: { dispatchEvent() {} },
    CustomEvent: function () {}
  };
  context.window = context;
  vm.runInNewContext(
    fs.readFileSync('launcher/wallpaper-locales.js', 'utf8'),
    context
  );
  vm.runInNewContext(
    fs.readFileSync('launcher/theme-store.js', 'utf8'),
    context
  );
  return context;
}
function api(navigator) {
  return load(navigator).StorageBudget;
}
function rejectingDatabase() {
  const store = {
    openCursor() {
      const cursor = { result: null };
      queueMicrotask(() => cursor.onsuccess());
      return cursor;
    },
    put() {
      queueMicrotask(() => {
        tx.error = { name: 'QuotaExceededError' };
        tx.onabort();
      });
    }
  };
  const tx = { objectStore: () => store };
  const db = { transaction: () => tx };
  return {
    open() {
      const request = { result: db };
      queueMicrotask(() => request.onsuccess());
      return request;
    }
  };
}
(async () => {
  let storage = api({
    storage: {
      estimate: () =>
        Promise.resolve({ usage: 8 * 1048576, quota: 10 * 1048576 })
    }
  });
  await assert.rejects(
    storage.check(3 * 1048576),
    (error) =>
      error.code === 'storage-full' &&
      error.budget.required === 3 * 1048576 &&
      error.budget.available === 2 * 1048576 &&
      error.budget.shortfall === 1048576
  );
  const result = await storage.check(1048576);
  assert.equal(result.shortfall, 0);
  assert.match(
    storage.format(result),
    /required 1.0 MiB; available 2.0 MiB; shortfall 0.0 MiB/
  );
  storage = api({
    webkitTemporaryStorage: { queryUsageAndQuota: (ok) => ok(2, 10) }
  });
  assert.equal((await storage.check(8)).available, 8);
  storage = api({});
  assert.equal((await storage.check(100)).available, null);
  assert.match(
    storage.format(await storage.check(100)),
    /could not be determined/
  );
  storage = api({
    storage: { estimate: () => Promise.resolve({ quota: NaN, usage: 1 }) }
  });
  assert.equal((await storage.check(100)).available, null);
  await assert.rejects(
    storage.quotaFailure({ name: 'QuotaExceededError' }, 100),
    (error) => error.code === 'storage-full' && error.budget.required === 100
  );
  const mib = 1048576;
  const pack = { digest: 'theme' };
  const unknown = load({}, rejectingDatabase(), 'ru');
  await assert.rejects(unknown.ThemeStore.put(pack, mib), {
    code: 'storage-full',
    message:
      'Не удалось сохранить тему. Требуется около 3.0 МиБ. Доступную квоту приложения определить не удалось.'
  });

  const estimates = [5 * mib, 2 * mib];
  const short = load(
    {
      storage: {
        estimate: () => Promise.resolve({ usage: 0, quota: estimates.shift() })
      }
    },
    rejectingDatabase()
  );
  await assert.rejects(short.ThemeStore.put(pack, mib), {
    code: 'storage-full',
    message:
      'Could not save the theme. Storage estimate (TV app storage): required 3.0 MiB; available 2.0 MiB; shortfall 1.0 MiB.'
  });
  const adequate = load(
    {
      storage: { estimate: () => Promise.resolve({ usage: 0, quota: 5 * mib }) }
    },
    rejectingDatabase()
  );
  await assert.rejects(adequate.ThemeStore.put(pack, mib), {
    code: 'storage-full',
    message: 'Could not save the theme.'
  });
  const preflight = load({
    storage: { estimate: () => Promise.resolve({ usage: 0, quota: 2 * mib }) }
  });
  await assert.rejects(preflight.ThemeStore.put(pack, mib), {
    code: 'storage-full',
    message:
      'Could not save the theme. Storage estimate (TV app storage): required 3.0 MiB; available 2.0 MiB; shortfall 1.0 MiB.'
  });

  console.log(
    'PASS storage budgets, shortfall, legacy quota and honest unknown capacity'
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
