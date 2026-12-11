const assert = require('assert'),
  fs = require('fs'),
  vm = require('vm');
const profile = {
  schema: 1,
  inventory: {
    apps: [{ id: 'app.one', title: 'One', icon: 'data:image/png;base64,YQ==' }],
    inputs: []
  },
  config: { columns: 5, dockApps: [], hiddenApps: [] },
  settings: { 'tvhome.order': '{"dock":"","ids":["app.one"]}' }
};
const tick = () => new Promise((resolve) => setImmediate(resolve));
function harness(
  edition,
  {
    generation,
    connection,
    unavailable = false,
    corrupt = false,
    versionMismatch = false,
    noBackup = false,
    corruptProfile = false,
    snapshotProfile = profile,
    phase = 'verifying',
    systemRpc,
    initialSystemProfile,
    schedule = setTimeout,
    storage,
    packagedInventory = { apps: [{ id: 'packaged' }], inputs: [] },
    packagedFallback,
    tiles = ['app.one']
  } = {}
) {
  const calls = [],
    scripts = [],
    memory = storage || new Map(),
    errors = [];
  const data = require(
    edition === 'root'
      ? '../../root-edition/ui/root-profile-data'
      : '../../launcher/user-data'
  );
  const restored = {
    profile: corruptProfile ? {} : snapshotProfile,
    transaction: 'a'.repeat(32),
    version: versionMismatch ? '9.9.9' : '1.2.3',
    phase: phase
  };
  const window = {
    CYTVProductGeneration: generation,
    CYTVNoRootConnection: connection,
    NoRootInitialSystemProfile: initialSystemProfile,
    ROOT_VERSION: '1.2.3',
    CONFIG: profile.config,
    TV_APPS: packagedInventory,
    CYTVPackagedIconFallback: packagedFallback,
    HomeData: data,
    RootProfileData: data,
    AppLibrary: require('../../launcher/app-library'),
    SystemUpdates: {
      open: (o) => errors.push(o),
      rpc: async (method, payload) => {
        calls.push([method, payload]);
        if (systemRpc) return systemRpc(method, payload, restored);
        if (unavailable)
          throw Object.assign(Error('absent'), { unavailable: true });
        if (corrupt) throw Error('corrupt journal');
        return method === 'restoreProfile' ? (noBackup ? null : restored) : {};
      }
    },
    RootUpdates: {
      rpc: async (method) => {
        calls.push(['legacy', method]);
        return null;
      },
      open: (o) => errors.push(o)
    }
  };
  const document = {
    addEventListener() {},
    removeEventListener() {},
    createElement: () => ({}),
    body: { appendChild: (s) => scripts.push(s) },
    querySelector: () => (tiles.length ? {} : null),
    querySelectorAll: () => tiles.map((id) => ({ getAttribute: () => id }))
  };
  const ctx = {
    window,
    document,
    localStorage: {
      getItem: (k) => (memory.has(k) ? memory.get(k) : null),
      setItem: (k, v) => memory.set(k, v),
      removeItem: (k) => memory.delete(k)
    },
    setTimeout: schedule,
    clearTimeout,
    Promise,
    PalmServiceBridge: class {
      call(uri) {
        if (uri.startsWith('luna://com.cleanyourtv.updater.service/'))
          calls.push(['legacy', uri]);
        this.onservicecallback(
          JSON.stringify({ returnValue: true, state: { enabled: false } })
        );
      }
      cancel() {}
    },
    XMLHttpRequest: class {
      open() {}
      send() {
        this.status = 200;
        this.responseText = JSON.stringify({
          id: 'com.gathin.tvhome',
          version: '1.2.3'
        });
        this.onload();
      }
    }
  };
  Object.assign(ctx, window);
  window.location = {
    reload() {
      errors.push('reload');
    }
  };
  vm.runInNewContext(
    fs.readFileSync(
      edition === 'root'
        ? 'root-edition/ui/root-profile.js'
        : 'launcher/profile-bootstrap.js',
      'utf8'
    ),
    ctx
  );
  return { window, ctx, calls, scripts, memory, errors };
}
async function startAppearance(h) {
  const context = {
    Promise,
    setTimeout,
    clearTimeout,
    Date,
    CustomEvent: function () {},
    requestAnimationFrame: (fn) => fn(),
    document: { dispatchEvent() {} },
    localStorage: h.ctx.localStorage,
    ThemeRuntime: { reset() {}, apply() {} },
    ThemeStore: { get: async () => null },
    ThemeData: {
      request: async (url) =>
        url === 'appinfo.json'
          ? { version: '1.6.1' }
          : {
              schemaVersion: 1,
              themes: [
                {
                  id: 'builtin:alpine',
                  title: 'Alpine',
                  version: '1.0.0',
                  url: 'themes/alpine/cytv-theme.json',
                  digest: 'b'.repeat(64)
                }
              ]
            },
      decode: JSON.stringify,
      load: async () => ({ id: 'builtin:alpine' }),
      prepare: async (pack) => ({
        manifest: { id: pack.id },
        assetHandles: {}
      }),
      dispose() {}
    }
  };
  vm.runInNewContext(
    fs.readFileSync('launcher/theme-manager.js', 'utf8'),
    context
  );
  await context.ThemeManager.start();
  return context.ThemeManager.current();
}
(async () => {
  for (const edition of ['root', 'no-root']) {
    const data = require(
      edition === 'root'
        ? '../../root-edition/ui/root-profile-data'
        : '../../launcher/user-data'
    );
    for (const connection of edition === 'root'
      ? [null]
      : ['developer-mode', 'root-ssh']) {
      for (const unavailable of [false, true]) {
        const stored = new Map([
          [data.key, JSON.stringify(profile)],
          ['tvhome.order', 'my-new-order'],
          ['tvhome.theme.choice.v1', 'my-theme']
        ]);
        const before = [...stored.entries()];
        const h = harness(edition, {
          generation: 2,
          connection,
          storage: stored,
          unavailable,
          noBackup: true
        });
        await tick();
        assert.equal(h.scripts.length, 1);
        assert.equal(h.window.TV_APPS.apps[0].id, 'app.one');
        h.scripts[0].onload();
        await tick();
        assert.deepEqual([...stored.entries()], before);
        assert.equal(
          h.calls.some(
            ([method]) => method === 'legacy' || method === 'healthy'
          ),
          false
        );
        if (connection === 'developer-mode') assert.equal(h.calls.length, 0);
        assert.deepEqual(h.errors, []);
      }
    }
  }
  for (const unavailable of [false, true]) {
    const initialSystemProfile = unavailable
      ? Promise.reject(
          Object.assign(Error('updater starting'), { unavailable: true })
        )
      : Promise.resolve(null);
    const early = harness('no-root', { initialSystemProfile });
    await tick();
    assert.deepEqual(
      early.calls.map(([method]) => method),
      ['restoreProfile']
    );
    assert.equal(early.window.TV_APPS.apps[0].id, 'app.one');
    assert.deepEqual(early.errors, []);
  }
  const idle = harness('no-root', {
    initialSystemProfile: Promise.resolve({ startupState: null }),
    systemRpc: () => {
      throw Error('A combined idle read must not be repeated');
    },
    generation: 2,
    connection: 'root-ssh'
  });
  await tick();
  assert.deepEqual(idle.calls, []);
  assert.equal(idle.scripts.length, 1);
  assert.deepEqual(idle.errors, []);

  const retry = [];
  const pending = harness('no-root', {
    initialSystemProfile: Promise.resolve({
      startupState: {
        id: 'a'.repeat(32),
        edition: 'no-root',
        phase: 'installing'
      }
    }),
    schedule: (callback) => retry.push(callback)
  });
  await tick();
  assert.equal(
    pending.scripts.length,
    0,
    'pending System install owns startup'
  );
  assert.equal(retry.length, 1);
  retry.shift()();
  await tick();
  assert.equal(pending.scripts.length, 1);
  assert.equal(pending.window.TV_APPS.apps[0].id, 'app.one');
  for (const [phase, result] of [
    ['recovery-required', null],
    ['installing', { startupState: null }],
    ['installing', { transaction: 'b'.repeat(32) }]
  ]) {
    const callbacks = [];
    const blocked = harness('no-root', {
      initialSystemProfile: Promise.resolve({
        startupState: { id: 'a'.repeat(32), edition: 'no-root', phase }
      }),
      schedule: (callback) => callbacks.push(callback),
      systemRpc: () => result
    });
    await tick();
    if (callbacks.length) callbacks.shift()();
    await tick();
    assert.equal(
      blocked.scripts.length,
      0,
      'unknown update state cannot display stale cards'
    );
    assert.equal(blocked.errors.length, 1);
  }
  const capture = harness('no-root');
  const liveInventory = {
    apps: [
      { ...profile.inventory.apps[0], iconColor: '' },
      { ...profile.inventory.apps[0], id: 'app.two', iconColor: '#00aabb' }
    ],
    inputs: []
  };
  capture.window.TV_APPS = liveInventory;
  const snapshot = await new Promise((resolve, reject) =>
    capture.window.HomeProfile.capture((error, value) =>
      error ? reject(error) : resolve(value)
    )
  );
  assert.equal(Object.hasOwn(snapshot.inventory.apps[0], 'iconColor'), false);
  assert.equal(snapshot.inventory.apps[1].iconColor, '#00aabb');
  assert.equal(liveInventory.apps[0].iconColor, '');
  const fallback = profile.inventory.apps[0].icon;
  const recovered = 'data:image/png;base64,Yg==';
  const packagedInventory = {
    apps: [
      { id: 'app.one', title: 'One', icon: recovered },
      { id: 'app.two', title: 'Two', icon: recovered },
      { id: 'gone', title: 'Gone', icon: recovered }
    ],
    inputs: []
  };
  const saved = new Map([
    ['tvhome.profile.v1', JSON.stringify(profile)],
    [
      'tvhome.layout',
      JSON.stringify({
        version: 1,
        catalogConfirmed: true,
        ids: ['app.one', 'app.two'],
        hidden: [],
        catalog: [
          profile.inventory.apps[0],
          { id: 'app.two', title: 'Two', icon: fallback }
        ]
      })
    ]
  ]);
  const personalized = harness('no-root', {
    noBackup: true,
    storage: saved,
    packagedInventory,
    packagedFallback: fallback
  });
  await tick();
  assert.equal(personalized.window.TV_APPS.apps[0].icon, recovered);
  assert.deepEqual(Object.keys(personalized.window.TV_APPS).sort(), [
    'apps',
    'inputs'
  ]);
  const { TV_APPS, HomePackagedInventory, AppLibrary, CONFIG } =
    personalized.window;
  const catalog = AppLibrary.create(
    personalized.ctx.localStorage,
    TV_APPS.apps,
    CONFIG,
    null,
    HomePackagedInventory
  );
  assert.deepEqual(
    Array.from(catalog.visible(), (app) => [app.id, app.icon]),
    [
      ['app.one', recovered],
      ['app.two', recovered]
    ]
  );
  assert.deepEqual(catalog.available(), []);
  for (const edition of ['no-root', 'root']) {
    if (edition === 'root') {
      const named = harness(edition, {
        storage: new Map([['tvhome.name', 'Aashiyaan']])
      });
      await tick();
      assert.equal(named.memory.get('tvhome.name'), 'Aashiyaan');
      named.window.RootLauncherRendered = true;
      for (const options of [undefined, { system: true }]) {
        const profile = await named.window.RootProfile.capture(options);
        assert.equal(profile.settings['tvhome.name'], undefined);
      }
    }
    let h = harness(edition);
    await tick();
    assert.equal(
      h.calls[0] && h.calls[0][0],
      'restoreProfile',
      edition + ' must query independent backup before rendering'
    );
    assert.equal(h.scripts.length, 1);
    assert.equal(h.window.TV_APPS.apps[0].id, 'app.one');
    assert.equal(
      h.memory.get('tvhome.order'),
      profile.settings['tvhome.order']
    );
    h.window.RootLauncherRendered = true;
    h.scripts[0].onload();
    await tick();
    const receipt = h.calls.find((c) => c[0] === 'healthy');
    assert(receipt, edition + ' must report health to transaction owner');
    assert.deepEqual(JSON.parse(JSON.stringify(receipt[1])), {
      edition,
      transaction: 'a'.repeat(32),
      version: '1.2.3'
    });
    const data = require(
      edition === 'root'
        ? '../../root-edition/ui/root-profile-data'
        : '../../launcher/user-data'
    );
    h = harness(edition, { storage: new Map([[data.key, '{broken']]) });
    await tick();
    assert.equal(
      h.scripts.length,
      1,
      edition + ' valid independent snapshot must repair corrupt local storage'
    );
    assert.equal(
      JSON.parse(h.memory.get(data.key)).inventory.apps[0].id,
      'app.one'
    );
    h = harness(edition, {
      corruptProfile: true,
      storage: new Map([[data.key, '{broken']])
    });
    await tick();
    assert.equal(
      h.scripts.length,
      0,
      'corrupt local data cannot make an invalid independent snapshot usable'
    );
    h = harness(edition, { storage: new Map([['tvhome.language', 'ru']]) });
    await tick();
    assert.equal(
      h.memory.has('tvhome.language'),
      false,
      edition + ' restoration must clear settings absent from the snapshot'
    );
    h.memory.set('tvhome.language', 'de');
    h = harness(edition, { storage: h.memory });
    await tick();
    assert.equal(
      h.memory.get('tvhome.language'),
      'de',
      edition +
        ' must restore a transaction only once and preserve later user settings'
    );
    const wallpaperPrefs =
      '[{"id":"builtin:liquid-glass","quality":"auto","dim":0.4}]';
    h = harness(edition, {
      storage: new Map([['tvhome.wallpaper.preferences.v1', wallpaperPrefs]])
    });
    await tick();
    assert.equal(
      h.memory.get('tvhome.wallpaper.preferences.v1'),
      wallpaperPrefs,
      edition +
        ' system restore preserves existing app-origin wallpaper preferences'
    );
    h = harness(edition, {
      storage: new Map([['tvhome.columns.v1', '{"version":1,"columns":8}']])
    });
    await tick();
    assert.equal(
      h.memory.get('tvhome.columns.v1'),
      '{"version":1,"columns":8}',
      edition +
        ' System snapshot does not encode or replace the live Columns preference'
    );
    h.memory.set('tvhome.columns.v1', '{"version":1,"columns":2}');
    h = harness(edition, { storage: h.memory });
    await tick();
    assert.equal(
      h.memory.get('tvhome.columns.v1'),
      '{"version":1,"columns":2}',
      edition + ' repeated startup preserves a post-restore column choice'
    );
    h = harness(edition, { noBackup: true });
    await tick();
    assert.equal(
      h.scripts.length,
      1,
      edition + ' null independent snapshot must retain legacy startup'
    );
    assert.equal(
      h.window.TV_APPS.apps[0].id,
      'packaged',
      'null snapshot must not apply unrelated inventory'
    );
    assert(!h.calls.some((c) => c[0] === 'healthy'));
    h = harness(edition, { phase: 'complete' });
    await tick();
    h.memory.set('tvhome.order', '{"dock":"","ids":[]}');
    h = harness(edition, { phase: 'verifying-rollback', storage: h.memory });
    await tick();
    assert.equal(
      h.memory.get('tvhome.order'),
      profile.settings['tvhome.order'],
      edition +
        ' rollback must restore settings even when the launcher version is unchanged'
    );
    h = harness(edition, { tiles: ['wrong'] });
    await tick();
    h.window.RootLauncherRendered = true;
    h.scripts[0].onload();
    await tick();
    assert(
      !h.calls.some((c) => c[0] === 'healthy'),
      'wrong rendered inventory must not confirm startup'
    );
    h = harness(edition, { versionMismatch: true });
    await tick();
    assert.equal(
      h.scripts.length,
      0,
      'a stale snapshot cannot start the wrong Home version'
    );
    h = harness(edition, { corrupt: true });
    await tick();
    assert.equal(
      h.scripts.length,
      0,
      'a corrupt independent transaction must not fall through to legacy backup'
    );
    h = harness(edition, { unavailable: true });
    await tick();
    assert.equal(
      h.scripts.length,
      1,
      'installations without supervisor retain legacy boot'
    );
    const accepted = JSON.stringify({
      id: 'builtin:alpine',
      title: 'Alpine',
      digest: null
    });
    const effectiveEight = {
      ...profile,
      config: { ...profile.config, columns: 8 }
    };
    for (const phase of ['verifying', 'verifying-rollback'])
      for (const columns of [null, 4, 8]) {
        const preference = JSON.stringify({ version: 1, columns });
        h = harness(edition, {
          phase,
          snapshotProfile: effectiveEight,
          storage: new Map([
            ['tvhome.theme.choice.v1', accepted],
            ['tvhome.columns.v1', preference]
          ])
        });
        await tick();
        assert.equal(
          h.memory.get('tvhome.theme.choice.v1'),
          accepted,
          edition + ' System restore preserves accepted Alpine'
        );
        assert.equal(
          h.memory.get('tvhome.columns.v1'),
          preference,
          edition + ' System restore preserves exact Columns mode'
        );
        const layout = require('../../launcher/home-layout').create(
          h.ctx.localStorage,
          h.window.CONFIG
        );
        layout.setThemeLayout({
          preset: 'channel-list',
          columns: 1,
          spacingScale: 1,
          textScale: 1,
          focusScale: 1.1
        });
        assert.equal(
          layout.state().columns,
          columns === null ? 1 : columns,
          edition +
            ' By theme and explicit columns remain distinct after profile restore'
        );
        assert.equal(
          (await startAppearance(h)).id,
          'builtin:alpine',
          edition +
            ' next actual theme-manager startup restores accepted appearance'
        );
      }
    for (const columns of [4, 8]) {
      h = harness(edition, {
        snapshotProfile: { ...profile, config: { ...profile.config, columns } },
        storage: new Map([
          [
            'tvhome.theme.choice.v1',
            JSON.stringify({ id: 'builtin:classic', title: 'Classic' })
          ]
        ])
      });
      await tick();
      const layout = require('../../launcher/home-layout').create(
        h.ctx.localStorage,
        h.window.CONFIG
      );
      assert.equal(
        layout.state().override,
        columns,
        edition +
          ' missing modern key cannot erase genuine legacy Classic columns'
      );
    }
    for (const [choice, trial] of [
      [accepted, '{"kind":"trial","id":"builtin:alpine"}'],
      ['{broken', null],
      [
        JSON.stringify({
          id: 'github:owner/repo:missing',
          title: 'Missing',
          digest: 'b'.repeat(64)
        }),
        null
      ]
    ]) {
      const memory = new Map([['tvhome.theme.choice.v1', choice]]);
      if (trial) memory.set('tvhome.theme.trial.v1', trial);
      h = harness(edition, { storage: memory });
      await tick();
      if (trial)
        assert.equal(
          h.memory.get('tvhome.theme.trial.v1'),
          trial,
          'bootstrap must not hide an interrupted-trial marker'
        );
      assert.equal(
        (await startAppearance(h)).id,
        'builtin:classic',
        edition +
          ' interrupted/invalid/missing-cache appearance still fails safe'
      );
      assert.equal(
        h.memory.has('tvhome.theme.trial.v1'),
        false,
        'theme manager consumes recovery marker'
      );
    }
  }
  // An early CARD launch must not consume the one-shot restoration before the
  // supervisor enters verification. Removing the pending-start wait breaks this.
  for (const finalPhase of ['verifying', 'verifying-rollback']) {
    let phase = 'installing';
    const timers = [];
    const h = harness('root', {
      phase: finalPhase,
      schedule: (fn) => timers.push(fn),
      systemRpc: async (method, payload, restored) => {
        if (method === 'status')
          return { id: 'a'.repeat(32), edition: 'root', phase };
        if (method === 'restoreProfile')
          return phase === 'installing' ? null : restored;
        return {};
      }
    });
    await tick();
    assert.equal(
      h.scripts.length,
      0,
      'early launch must wait instead of rendering an unverified packaged profile'
    );
    assert.equal(
      h.calls.some((c) => c[0] === 'healthy'),
      false
    );
    assert.equal(
      timers.length,
      1,
      'pending startup schedules one bounded retry without needing a relaunch event'
    );
    phase = finalPhase;
    timers.shift()();
    await tick();
    assert.equal(h.scripts.length, 1);
    assert.equal(
      h.window.TV_APPS.apps[0].id,
      'app.one',
      'snapshot must be applied before app.js'
    );
    let presented;
    h.window.HomeUIReady = new Promise((resolve) => (presented = resolve));
    h.scripts[0].onload();
    await tick();
    assert(!h.calls.some((c) => c[0] === 'healthy'));
    h.window.RootLauncherRendered = true;
    presented();
    await tick();
    assert.equal(
      h.calls.filter((c) => c[0] === 'healthy').length,
      1,
      'genuine render confirms the correct verification leg'
    );
    assert.equal(h.errors.length, 0);
  }
  // The installed supervisor can reject reads while package replacement repairs
  // its legacy permission registrations. A rejected read must not consume boot.
  const permissionError =
    'Legacy updater permissions changed; computer recovery required';
  for (const failedRead of ['initial-profile', 'pending-profile', 'status']) {
    let stage = failedRead === 'initial-profile' ? 'permission' : 'installing';
    const timers = [];
    const h = harness('root', {
      schedule: (fn) => timers.push(fn),
      systemRpc: async (method, payload, restored) => {
        if (
          stage === 'permission' &&
          (method === 'restoreProfile'
            ? failedRead !== 'status'
            : method === 'status')
        )
          throw Error(permissionError);
        if (method === 'restoreProfile')
          return stage === 'verifying' ? restored : null;
        if (method === 'status')
          return { id: 'a'.repeat(32), edition: 'root', phase: 'installing' };
        return {};
      }
    });
    await tick();
    if (stage === 'installing') {
      stage = 'permission';
      timers.shift()();
      await tick();
    }
    assert.equal(h.scripts.length, 0, 'permission refusal cannot render');
    assert.equal(h.errors.length, 0, 'transient refusal must not consume boot');
    assert.equal(timers.length, 1, 'permission refusal shares bounded polling');
    stage = 'verifying';
    timers.shift()();
    await tick();
    assert.equal(h.scripts.length, 1);
    assert.equal(h.window.TV_APPS.apps[0].id, 'app.one');
    let presented;
    h.window.HomeUIReady = new Promise((resolve) => (presented = resolve));
    h.scripts[0].onload();
    await tick();
    assert(!h.calls.some((c) => c[0] === 'healthy'));
    h.window.RootLauncherRendered = true;
    presented();
    await tick();
    assert.equal(h.calls.filter((c) => c[0] === 'healthy').length, 1);
    assert.equal(h.errors.length, 0);
  }
  for (const failure of [permissionError, 'corrupt journal']) {
    const timers = [];
    const h = harness('root', {
      schedule: (fn) => timers.push(fn),
      systemRpc: async () => {
        throw Error(failure);
      }
    });
    await tick();
    let retries = 0;
    while (timers.length && retries < 121) {
      timers.shift()();
      retries++;
      await tick();
    }
    assert.equal(retries, failure === permissionError ? 120 : 0);
    assert.equal(timers.length, 0);
    assert.equal(h.scripts.length, 0, 'permanent refusal stays fail-closed');
    assert(!h.calls.some((c) => c[0] === 'healthy'));
    assert.equal(h.errors.length, 1);
  }
  for (const outcome of ['service-lost', 'changed-profile', 'changed-status']) {
    let stage = 'installing';
    const timers = [];
    const h = harness('root', {
      schedule: (fn) => timers.push(fn),
      systemRpc: async (method, payload, restored) => {
        if (stage === 'permission') throw Error(permissionError);
        if (stage === 'after' && outcome === 'service-lost')
          throw Object.assign(Error('service not found'), {
            unavailable: true
          });
        if (method === 'restoreProfile')
          return stage === 'after' && outcome === 'changed-profile'
            ? { ...restored, transaction: 'b'.repeat(32) }
            : null;
        return {
          id: stage === 'after' ? 'b'.repeat(32) : 'a'.repeat(32),
          edition: 'root',
          phase: 'installing'
        };
      }
    });
    await tick();
    stage = 'permission';
    timers.shift()();
    await tick();
    assert.equal(h.errors.length, 0);
    stage = 'after';
    timers.shift()();
    await tick();
    assert.equal(h.scripts.length, 0, outcome + ' remains fail-closed');
    assert.equal(h.errors.length, 1);
    assert.equal(timers.length, 0);
    assert(!h.calls.some((c) => c[0] === 'healthy'));
  }
  {
    const timers = [];
    let reads = 0;
    const h = harness('root', {
      schedule: (fn) => timers.push(fn),
      systemRpc: async () => {
        if (reads++ === 0) throw Error(permissionError);
        throw Object.assign(Error('service not found'), { unavailable: true });
      }
    });
    await tick();
    timers.shift()();
    await tick();
    assert.equal(
      h.scripts.length,
      0,
      'known supervisor cannot fall back to legacy'
    );
    assert.equal(h.errors.length, 1);
  }
  {
    const timers = [];
    let reads = 0;
    const h = harness('root', {
      schedule: (fn) => timers.push(fn),
      systemRpc: async (method) => {
        if (method === 'restoreProfile') {
          if (reads++ % 2) throw Error(permissionError);
          return null;
        }
        return { id: 'a'.repeat(32), edition: 'root', phase: 'installing' };
      }
    });
    await tick();
    for (let retry = 0; retry < 120; retry++) {
      assert.equal(timers.length, 1);
      timers.shift()();
      await tick();
    }
    assert.equal(
      timers.length,
      0,
      'permission retries cannot reset startup budget'
    );
    assert.equal(h.errors.length, 1);
    assert.equal(h.scripts.length, 0);
  }
  for (const outcome of [
    'changed-status',
    'changed-profile',
    'unavailable',
    'recovery-required',
    'aborted',
    'timeout'
  ]) {
    let next = false;
    const timers = [];
    const h = harness('root', {
      schedule: (fn) => timers.push(fn),
      systemRpc: async (method, payload, restored) => {
        if (next && outcome === 'unavailable')
          throw Object.assign(Error('service not found'), {
            unavailable: true
          });
        if (method === 'restoreProfile')
          return next && outcome === 'changed-profile'
            ? { ...restored, transaction: 'b'.repeat(32) }
            : null;
        if (method === 'status')
          return {
            id:
              next && outcome === 'changed-status'
                ? 'b'.repeat(32)
                : 'a'.repeat(32),
            edition: 'root',
            phase:
              next && ['recovery-required', 'aborted'].includes(outcome)
                ? outcome
                : 'installing'
          };
        throw Error('Unexpected RPC: ' + method);
      }
    });
    await tick();
    next = true;
    for (let attempt = 0; attempt < 121 && timers.length; attempt++) {
      timers.shift()();
      await tick();
    }
    assert.equal(timers.length, 0, 'startup retries must stop: ' + outcome);
    assert.equal(
      h.calls.some((c) => c[0] === 'healthy'),
      false,
      'pending/failed transaction cannot report health'
    );
    assert.equal(
      h.scripts.length,
      outcome === 'aborted' ? 1 : 0,
      'only an aborted unchanged update can release ordinary startup: ' +
        outcome
    );
    assert.equal(
      h.errors.length,
      outcome === 'aborted' ? 0 : 1,
      'unsafe or expired pending startup enters Recovery: ' + outcome
    );
  }
  for (const state of [
    null,
    { id: 'a'.repeat(32), edition: 'no-root', phase: 'installing' },
    { id: 'a'.repeat(32), edition: 'root', phase: 'aborted' }
  ]) {
    const h = harness('root', {
      systemRpc: async (method) => (method === 'status' ? state : null)
    });
    await tick();
    assert.equal(
      h.scripts.length,
      1,
      'absent/other-edition/aborted transaction retains ordinary startup'
    );
    assert.equal(h.errors.length, 0);
  }
  // The null read can race the transition itself: retry even if status already
  // sees verification/completion, rather than silently falling back to legacy.
  for (const phase of ['verifying', 'complete', 'rolled-back']) {
    let reads = 0;
    const timers = [];
    const h = harness('root', {
      phase,
      schedule: (fn) => timers.push(fn),
      systemRpc: async (method, payload, restored) =>
        method === 'status'
          ? { id: 'a'.repeat(32), edition: 'root', phase }
          : method === 'restoreProfile'
            ? reads++
              ? restored
              : null
            : {}
    });
    await tick();
    assert.equal(h.scripts.length, 0);
    timers.shift()();
    await tick();
    assert.equal(h.scripts.length, 1);
    assert.equal(h.window.TV_APPS.apps[0].id, 'app.one');
  }
  const layout = JSON.stringify({
    version: 1,
    ids: ['app.one'],
    hidden: [],
    catalog: profile.inventory.apps
  });
  let root = harness('root', { storage: new Map([['tvhome.layout', layout]]) });
  await tick();
  assert.equal(
    root.memory.has('tvhome.layout'),
    false,
    'authoritative system snapshot clears absent Root layout'
  );
  root.memory.set('tvhome.layout', layout);
  root.window.RootLauncherRendered = true;
  assert.equal(
    (await root.window.RootProfile.capture({ system: true })).settings[
      'tvhome.layout'
    ],
    layout,
    'system capture includes the live Root layout'
  );
  assert.equal(
    (await root.window.RootProfile.capture()).settings['tvhome.layout'],
    undefined,
    'legacy capture remains compatible with pinned older Root updater'
  );
  const layoutProfile = {
    ...profile,
    settings: { ...profile.settings, 'tvhome.layout': layout }
  };
  root = harness('root', {
    snapshotProfile: layoutProfile,
    storage: new Map([['tvhome.layout', '{broken']])
  });
  await tick();
  assert.equal(
    root.memory.get('tvhome.layout'),
    layout,
    'system restore replaces layout before rendering'
  );
  const rootData = require('../../root-edition/ui/root-profile-data');
  assert.throws(() =>
    rootData.validate({ ...profile, settings: { 'tvhome.layout': '{broken' } })
  );
  assert.throws(() =>
    rootData.validate({
      ...profile,
      settings: {
        'tvhome.layout': JSON.stringify({
          version: 1,
          ids: ['same', 'same'],
          hidden: [],
          catalog: []
        })
      }
    })
  );
  console.log(
    'PASS independent profile restoration, exact startup health and legacy fallback'
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
