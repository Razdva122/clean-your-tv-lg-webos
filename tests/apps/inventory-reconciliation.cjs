const { test } = require('node:test');
const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const { create } = require('../../launcher/app-library');
const query = require('../../native/service/app-inventory');
function model(fail = false) {
  const values = new Map();
  const storage = {
    getItem: (k) => values.get(k) ?? null,
    setItem(k, v) {
      if (fail) throw Error('quota');
      values.set(k, v);
    }
  };
  return {
    storage,
    library: create(
      storage,
      [
        { id: 'gone', title: 'Gone' },
        { id: 'hidden', title: 'Hidden' },
        { id: 'kept', title: 'Kept', icon: 'data:image/png;base64,b2xk' }
      ],
      { dockApps: ['gone', 'kept'], hiddenApps: ['hidden'] }
    )
  };
}
test('confirmed installed IDs prune removed apps and persist without adding discoveries', () => {
  const { library, storage } = model();
  library.refresh([{ id: 'new', title: 'New' }], ['kept', 'hidden', 'new']);
  assert.deepEqual(
    library.visible().map((a) => a.id),
    ['kept']
  );
  assert.deepEqual(
    library.available().map((a) => a.id),
    ['hidden', 'new']
  );
  assert.deepEqual(library.hidden(), ['hidden']);
  const restarted = create(
    storage,
    [{ id: 'gone', title: 'Packaged stale' }],
    {}
  );

  assert.deepEqual(
    restarted.visible().map((a) => a.id),
    ['kept']
  );
  assert(!restarted.available().some((a) => a.id === 'gone'));
});
test('identical confirmed refreshes skip the layout write, including after reload', () => {
  const { storage, library } = model();
  const write = storage.setItem;
  let writes = 0;
  storage.setItem = (key, value) => {
    writes++;
    write(key, value);
  };
  const ids = ['kept', 'hidden'];
  const apps = [{ id: 'kept', title: 'Kept' }];
  library.refresh(apps, ids);
  assert.equal(writes, 1);
  library.refresh(apps, ids);
  create(storage, [], {}).refresh(apps, ids);
  assert.equal(writes, 1);

  library.refresh([{ id: 'kept', title: 'Updated' }], ids);
  assert.equal(writes, 2);
  assert.equal(create(storage, [], {}).visible()[0].title, 'Updated');
});
test('first live inventory initializes fresh Home in desktop order only once', () => {
  const { storage } = model();
  const config = { dockApps: ['video'], hiddenApps: ['hidden'] };
  const items = [
    { id: 'music', title: 'Music' },
    { id: 'hidden', title: 'Hidden' },
    { id: 'video', title: 'Video' }
  ];
  const fresh = create(storage, [], config);
  const desktop = create(storage, items, config);
  fresh.refresh([], [], true);
  fresh.refresh(
    items,
    items.map((item) => item.id),
    true
  );
  assert.deepEqual(fresh.visible(), desktop.visible());
  const reopened = create(storage, [], config);
  assert.deepEqual(reopened.visible(), desktop.visible());

  const layout = JSON.parse(storage.getItem('tvhome.layout'));
  for (const ids of [[], ['music'], ['music', 'video']]) {
    storage.setItem('tvhome.layout', JSON.stringify({ ...layout, ids }));
    const saved = create(storage, [], config);
    saved.refresh(
      items,
      items.map((item) => item.id),
      true
    );
    assert.deepEqual(
      saved.visible().map((item) => item.id),
      ids
    );
  }
});

test('catalog refresh and layout edits preserve an unreadable saved layout', () => {
  const apps = [
    { id: 'a', title: 'A' },
    { id: 'b', title: 'B' }
  ];
  const valid = JSON.stringify({
    version: 1,
    ids: ['b'],
    hidden: ['a'],
    catalog: apps
  });
  const { storage } = model();
  for (const damaged of [valid + ',', '{}', '']) {
    storage.setItem('tvhome.layout', damaged);
    const library = create(storage, apps, { dockApps: ['a'] });
    assert.throws(() => library.refresh(apps, ['a', 'b']));
    assert.throws(() => library.setShowAddApp(false));
    assert.equal(storage.getItem('tvhome.layout'), damaged);
    storage.setItem('tvhome.layout', valid);
    const recovered = create(storage, apps, {});
    recovered.refresh(apps, ['a', 'b']);
    assert.deepEqual(
      recovered.visible().map((app) => app.id),
      ['b']
    );
    assert.deepEqual(recovered.hidden(), ['a']);
  }
  const open = create(storage, apps, {});
  storage.setItem('tvhome.layout', valid + ',');
  assert.throws(() => open.refresh(apps, ['a', 'b']));
  assert.equal(storage.getItem('tvhome.layout'), valid + ',');
});

test('legacy, partial, malformed and contradictory authority never erase saved apps', () => {
  for (const ids of [
    undefined,
    null,
    ['kept', 'kept'],
    [null],
    Array(301).fill('kept'),
    []
  ]) {
    const { library } = model();
    library.refresh([{ id: 'kept', title: 'Kept' }], ids);
    assert(library.visible().some((a) => a.id === 'gone'));
  }
  const { library } = model();
  library.refresh([], []);
  assert.deepEqual(library.visible(), []);
  assert.deepEqual(library.available(), []);
  assert.deepEqual(library.hidden(), []);
});
test('failed reconciliation storage commit preserves the complete previous model', () => {
  const { library } = model(true);
  assert.throws(
    () => library.refresh([{ id: 'kept', title: 'Changed' }], ['kept']),
    /quota/
  );
  assert(library.visible().some((a) => a.id === 'gone'));
  assert.equal(library.visible().find((a) => a.id === 'kept').title, 'Kept');
});
test('a new packaged icon replaces an old placeholder without restoring removed apps', () => {
  const fallback = 'data:image/png;base64,ZmFsbGJhY2s=';
  const resized = 'data:image/png;base64,cmVzaXplZA==';
  const live = 'data:image/png;base64,bGl2ZQ==';
  const state = {
    version: 1,
    catalogConfirmed: true,
    ids: ['kept', 'live'],
    hidden: [],
    catalog: [
      { id: 'kept', title: 'Kept', icon: fallback },
      { id: 'live', title: 'Live', icon: live }
    ]
  };
  const apps = [
    { id: 'kept', title: 'Kept', icon: resized },
    { id: 'live', title: 'Live', icon: resized },
    { id: 'gone', title: 'Gone', icon: resized }
  ];
  const library = create(
    { getItem: () => JSON.stringify(state) },
    [],
    {},
    null,
    { apps, fallbackIcon: fallback }
  );
  assert.deepEqual(
    library.visible().map((a) => a.icon),
    [resized, live]
  );
  assert.deepEqual(library.available(), []);
});

function read(installed, extra = {}) {
  class WS extends EventEmitter {
    constructor() {
      super();
      queueMicrotask(() => this.emit('open'));
    }
    terminate() {}
    send(raw) {
      const m = JSON.parse(raw);
      if (extra.requests) extra.requests.push(m.uri);
      if (extra.capture) extra.capture(this);
      if (m.id === 'apps' && extra.primary) {
        if (extra.primary !== 'silent')
          queueMicrotask(() =>
            this.emit('message', JSON.stringify({ id: m.id, ...extra.primary }))
          );
        return;
      }
      if (m.id === 'tuner' && installed === 'silent') return;
      queueMicrotask(() =>
        this.emit(
          'message',
          JSON.stringify(
            m.type === 'register'
              ? { type: 'registered' }
              : {
                  id: m.id,
                  payload:
                    m.id === 'apps'
                      ? {
                          returnValue: true,
                          launchPoints: [
                            { id: 'kept', title: 'Kept', ...extra.app },
                            {
                              id: 'com.webos.app.livetv',
                              title: 'TV',
                              ...extra.tuner
                            }
                          ]
                        }
                      : installed
                }
          )
        )
      );
    }
  }
  return query({
    details: true,
    WebSocket: WS,
    readKey: () => ({ key: 'fixture' }),
    interfaces: () => ({
      eth: [{ internal: false, family: 'IPv4', address: '192.0.2.1' }]
    }),
    timeout: 100,
    ...extra
  });
}
test('No-root confirms installed IDs even when launch points already contain tuner', async () => {
  const result = await read({
    returnValue: true,
    apps: [
      { id: 'kept', title: 'Kept' },
      { id: 'com.webos.app.livetv', title: 'TV' },
      { id: 'hidden', title: 'Hidden', visible: false }
    ]
  });
  assert.deepEqual(result.installedIds, [
    'kept',
    'com.webos.app.livetv',
    'hidden'
  ]);
  assert.deepEqual(
    result.apps.map((a) => a.id),
    ['com.webos.app.livetv', 'kept']
  );
});
test('denied, truncated, malformed or contradictory confirmation remains non-destructive', async () => {
  for (const reply of [
    { returnValue: false },
    { returnValue: true, apps: [] },
    { returnValue: true, apps: [null] },
    { returnValue: true, apps: Array(301).fill({ id: 'x', title: 'X' }) }
  ]) {
    const result = await read(reply);
    assert.equal(result.installedIds, undefined);
    assert(result.apps.some((a) => a.id === 'kept'));
  }
});
function get(responses, calls) {
  return (options, callback) => {
    const req = new EventEmitter();
    req.abort = () => {
      req.aborted = true;
    };
    calls.push(options);
    queueMicrotask(() => {
      const r = new EventEmitter();
      r.statusCode = responses[options.path]?.status || 200;
      r.resume = () => {};
      r.destroy = () => {};
      callback(r);
      for (const chunk of responses[options.path]?.chunks || [
        Buffer.from('bad')
      ])
        r.emit('data', chunk);
      r.emit('end');
    });
    return req;
  };
}
const png = Buffer.from('\x89PNG\r\n\x1a\nfixture', 'binary');
test('No-root embeds largeIcon and falls back from invalid images without remote URLs', async () => {
  const calls = [];
  const apps = await query.icons(
    [
      {
        id: 'new',
        title: 'New',
        extraLargeIcon: 'https://192.0.2.1:3001/bad',
        largeIcon: 'https://192.0.2.1:3001/good'
      }
    ],
    '192.0.2.1',
    { get: get({ '/good': { chunks: [png] } }, calls) },
    Date.now() + 500
  );
  assert.equal(apps[0].icon, 'data:image/png;base64,' + png.toString('base64'));
  assert.equal(calls.length, 2);
  assert.equal(calls[0].rejectUnauthorized, false);
});
test('icon fetching rejects foreign hosts, credentials, ports, redirects and oversized content', async () => {
  const calls = [];
  const apps = await query.icons(
    [
      { id: 'foreign', title: 'Foreign', icon: 'https://example.com/x' },
      { id: 'auth', title: 'Auth', icon: 'https://user@192.0.2.1/x' },
      { id: 'port', title: 'Port', icon: 'https://192.0.2.1:9000/x' },
      { id: 'local', title: 'Local', icon: 'file:///etc/passwd' },
      { id: 'redirect', title: 'Redirect', icon: 'https://192.0.2.1/redirect' },
      { id: 'large', title: 'Large', icon: 'https://192.0.2.1/large' }
    ],
    '192.0.2.1',
    {
      get: get(
        {
          '/redirect': { status: 302 },
          '/large': { chunks: [Buffer.alloc(256 * 1024 + 1)] }
        },
        calls
      )
    },
    Date.now() + 500
  );
  assert.equal(calls.length, 2);
  assert(apps.every((a) => a.icon === ''));
});

test('Root confirmation includes installed apps beyond the visible 200 entry limit', async () => {
  const root = require('../../root-edition/service/app-inventory');
  const result = await root(
    (file, args, options, cb) =>
      cb(
        null,
        JSON.stringify({
          returnValue: true,
          apps: Array.from({ length: 201 }, (_, i) => ({
            id: 'app' + i,
            title: 'App',
            visible: false
          }))
        })
      ),
    () => 0,
    [],
    true
  );
  assert.equal(result.apps.length, 200);
  assert.equal(result.installedIds.length, 201);
  assert(result.installedIds.includes('app200'));
});
test('icon refresh enforces a total byte budget and cancels stalled requests at the deadline', async (t) => {
  const big = Buffer.alloc(120 * 1024);
  png.copy(big);
  const calls = [];
  const apps = Array.from({ length: 12 }, (_, i) => ({
    id: 'app' + i,
    title: 'App',
    icon: 'https://192.0.2.1/big'
  }));
  const result = await query.icons(
    apps,
    '192.0.2.1',
    { get: get({ '/big': { chunks: [big] } }, calls) },
    Date.now() + 500
  );
  const embedded = result.filter((a) => a.icon);
  assert.equal(embedded.length, 4);
  assert(
    embedded.reduce(
      (n, a) => n + Buffer.from(a.icon.split(',')[1], 'base64').length,
      0
    ) <=
      512 * 1024
  );
  const stalled = [];
  t.mock.timers.enable({ apis: ['setTimeout', 'Date'] });
  const start = Date.now();
  const timed = query.icons(
    apps,
    '192.0.2.1',
    {
      get() {
        const r = new EventEmitter();
        r.abort = () => {
          r.aborted = true;
        };
        stalled.push(r);
        return r;
      }
    },
    start + 30
  );
  assert.equal(stalled.length, 4);
  t.mock.timers.tick(29);
  assert(stalled.every((r) => !r.aborted));
  t.mock.timers.tick(1);
  const catalog = await timed;
  assert.equal(stalled.length, 4);
  assert(stalled.every((r) => r.aborted));
  assert(catalog.every((a) => a.icon === ''));
});

test('a silent optional confirmation leaves time to fetch a new icon', async (t) => {
  t.mock.timers.enable({ apis: ['Date', 'setTimeout'] });
  const calls = [];
  const pending = read('silent', {
    app: { largeIcon: 'https://192.0.2.1/good' },
    get: get({ '/good': { chunks: [png] } }, calls)
  });
  // Deliver the queued WebSocket replies before advancing the inventory clock.
  await new Promise(setImmediate);
  assert.equal(calls.length, 0);
  t.mock.timers.tick(50);
  assert.equal(calls.length, 1);
  const result = await pending;
  assert.equal(result.installedIds, undefined);
  assert.equal(
    result.apps.find((a) => a.id === 'kept').icon,
    'data:image/png;base64,' + png.toString('base64')
  );
});

test('No-root tries installed-app icons and retains tuner launch-point icons', async () => {
  const resource = '/resources/' + 'a'.repeat(40) + '/smart.png';
  const calls = [];
  const result = await read(
    {
      returnValue: true,
      apps: [
        { id: 'kept', title: 'SmartTwitchTV', icon: resource },
        {
          id: 'com.webos.app.livetv',
          title: 'Canali',
          icon: 'icon.png',
          hidden: true
        },
        {
          id: 'hidden',
          title: 'Hidden',
          icon: 'http://192.0.2.1:3000/unrelated'
        }
      ]
    },
    {
      app: { icon: 'http://192.0.2.1:3000/old' },
      tuner: { icon: 'http://192.0.2.1:3000/tuner' },
      get: get(
        {
          '/old': { status: 404 },
          '/tuner': { chunks: [png] },
          [resource]: { chunks: [png] }
        },
        calls
      )
    }
  );
  assert.deepEqual(
    result.apps.map((a) => a.id),
    ['com.webos.app.livetv', 'kept']
  );
  assert(
    result.apps.every(
      (a) => a.icon === 'data:image/png;base64,' + png.toString('base64')
    )
  );
  assert(
    calls.some(
      (c) =>
        c.path === resource && c.port === '3001' && c.hostname === '192.0.2.1'
    )
  );
  assert(!calls.some((c) => c.path === '/unrelated'));
});

test('fresh Home replaces a completely stale packaged grid from a confirmed TV catalog once', () => {
  const { storage } = model();
  const packaged = [{ id: 'old', title: 'Old' }];
  const config = { dockApps: ['old'], hiddenApps: ['hidden'] };
  const items = ['video', 'music', 'hidden'].map((id) => ({ id, title: id }));
  const ids = items.map((app) => app.id);
  const library = create(storage, packaged, config);
  library.refresh(items, null, true);
  assert.deepEqual(
    library.visible().map((app) => app.id),
    ['old']
  );
  library.refresh([], [], true);
  assert.equal(storage.getItem('tvhome.layout'), null);
  library.refresh(items, ids, true);
  assert.deepEqual(
    library.visible().map((app) => app.id),
    ['music', 'video']
  );
  assert.deepEqual(library.hidden(), ['hidden']);
  assert.deepEqual(
    create(storage, packaged, config).visible(),
    library.visible()
  );
  library.refresh(
    [...items, { id: 'new', title: 'New' }],
    [...ids, 'new'],
    true
  );
  assert.deepEqual(
    library.visible().map((app) => app.id),
    ['music', 'video']
  );
});

test('a live catalog never fills an edited, saved or legacy grid or adds to surviving tiles', () => {
  const items = [{ id: 'new', title: 'New' }];
  for (const mode of ['edit', 'saved', 'legacy', 'survivor']) {
    const { storage, library } = model();
    const packaged = [{ id: 'old', title: 'Old' }];
    if (mode === 'legacy')
      storage.setItem(
        'tvhome.order',
        JSON.stringify({ dock: '', ids: ['old'] })
      );
    if (mode === 'saved') library.save([], []);
    const fresh = create(storage, packaged, {});
    if (mode === 'edit') fresh.save([], []);
    fresh.refresh(items, mode === 'survivor' ? ['new', 'old'] : ['new'], true);
    assert.deepEqual(
      fresh.visible().map((a) => a.id),
      mode === 'survivor' ? ['old'] : [],
      mode
    );
  }
});

test('No-root recovers visible apps without pruning when launch points fail', async () => {
  for (const primary of [
    { type: 'error' },
    { payload: { returnValue: false } },
    { payload: { launchPoints: {} } },
    'silent'
  ]) {
    const requests = [];
    const result = await read(
      {
        returnValue: true,
        apps: [
          { id: 'video', title: 'Video', visible: true },
          { id: 'video', title: 'Duplicate', visible: true },
          { id: 'internal', title: 'Internal', visible: false },
          { id: 'unknown', title: 'Unknown' },
          { id: 'hidden', title: 'Hidden', visible: true, hidden: true },
          { id: 'bad id', title: 'Invalid', visible: true },
          { id: 'com.webos.app.livetv', title: 'Live TV', visible: false }
        ]
      },
      { primary, requests }
    );
    assert.deepEqual(requests, [
      undefined,
      'ssap://com.webos.applicationManager/listLaunchPoints',
      'ssap://com.webos.applicationManager/listApps'
    ]);
    assert.deepEqual(
      result.apps.map((a) => a.id),
      ['video', 'com.webos.app.livetv']
    );
    assert.equal(result.installedIds, undefined);
    const { library } = model();
    library.refresh(result.apps, result.installedIds);
    assert(library.visible().some((a) => a.id === 'gone'));
  }
});
test('failed launch points and unusable installed list keep the saved-list warning', async () => {
  for (const apps of [
    [],
    [null],
    [{ id: 'sys', title: 'System', visible: false }],
    Array(301).fill({ id: 'a', title: 'A', visible: true })
  ]) {
    await assert.rejects(
      read({ returnValue: true, apps }, { primary: { type: 'error' } }),
      /inventory-denied/
    );
  }
  const requests = [];
  await assert.rejects(
    read(
      { returnValue: true, apps: [] },
      { requests, primary: { payload: { pairingType: 'PROMPT' } } }
    ),
    /pairing-required/
  );
  assert.equal(requests.length, 2);
});

test('slow launch points can still win after an unusable fallback within the original deadline', async (t) => {
  t.mock.timers.enable({ apis: ['Date', 'setTimeout'] });
  let socket;
  const requests = [];
  const pending = read(
    { returnValue: false },
    {
      primary: 'silent',
      requests,
      capture: (s) => {
        socket = s;
      }
    }
  );
  await new Promise(setImmediate);
  t.mock.timers.tick(75);
  await new Promise(setImmediate);
  assert.equal(requests.length, 3);
  socket.emit(
    'message',
    JSON.stringify({
      id: 'apps',
      payload: { launchPoints: [{ id: 'late', title: 'Late' }] }
    })
  );
  assert.equal((await pending).apps[0].id, 'late');
  assert.equal(requests.length, 3);

  const silent = read('silent', { primary: 'silent' });
  await new Promise(setImmediate);
  t.mock.timers.tick(100);
  await assert.rejects(silent, /inventory-timeout/);
});
