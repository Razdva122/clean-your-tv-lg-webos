const assert = require('node:assert/strict'),
  fs = require('fs'),
  os = require('os'),
  path = require('path');
const storage = require('../native/app/state-permissions');
const create = require('./storage-fixture.cjs').load(
  path.resolve('renewal-service/home-control.js'),
  storage
);
const dir = fs.realpathSync(
  fs.mkdtempSync(path.join(os.tmpdir(), 'cytv-control-'))
);
fs.chmodSync(dir, 0o2770);
if ((fs.statSync(dir).mode & 0o7777) !== 0o2770) {
  const inode = fs.statSync(dir).ino;
  for (const method of ['lstatSync', 'fstatSync', 'statSync']) {
    const original = fs[method];
    fs[method] = function (...args) {
      const stat = original.apply(fs, args);
      if (stat.ino === inode) stat.mode |= 0o2000;
      return stat;
    };
  }
}
(async () => {
  try {
    // One checked session per idle poll, independent of the four requests.
    const open = fs.openSync;
    let opens = 0;
    fs.openSync = function (file, ...args) {
      if (file === dir) opens++;
      return open.call(fs, file, ...args);
    };
    try {
      assert.deepEqual(storage.channelRequestHints(dir), {});
      assert.equal(opens, 1);
    } finally {
      fs.openSync = open;
    }
    for (const prefix of ['home', 'input', 'catalog', 'ribbon']) {
      const file = path.join(dir, prefix + '-request.json');
      fs.writeFileSync(file, '{}');
      assert.deepEqual(storage.channelRequestHints(dir), { [prefix]: true });
      fs.unlinkSync(file);
      assert.deepEqual(storage.channelRequestHints(dir), {});
    }
    const progress = JSON.stringify({
      trace: 'b'.repeat(32),
      launchEntry: 'launch',
      windowStage: 'context',
      rendererReady: true,
      contextTimeouts: 2,
      cancelledBy: null
    });
    storage.atomicRecord(dir, 'presentation-progress', progress);
    assert.equal(
      storage.readChannelRecord(dir, 'presentation-progress'),
      progress
    );
    assert.deepEqual(storage.channelRequestHints(dir), {});
    const progressPath = path.join(dir, 'presentation-progress.json');
    assert.equal(fs.statSync(progressPath).mode & 0o777, 0o660);
    fs.writeFileSync(progressPath, 'x'.repeat(257));
    assert.throws(() =>
      storage.readChannelRecord(dir, 'presentation-progress')
    );
    fs.unlinkSync(progressPath);
    const outcome = JSON.stringify({
      trace: 'a'.repeat(32),
      outcome: 'timeout'
    });
    storage.atomicRecord(dir, 'presentation-outcome', outcome);
    assert.equal(
      storage.readChannelRecord(dir, 'presentation-outcome'),
      outcome
    );
    assert.deepEqual(storage.channelRequestHints(dir), {});
    const file = path.join(dir, 'presentation-outcome.json');
    assert.equal(fs.statSync(file).mode & 0o777, 0o660);
    fs.writeFileSync(file, 'x'.repeat(257));
    assert.throws(() => storage.readChannelRecord(dir, 'presentation-outcome'));
    fs.unlinkSync(file);
    // The checked channel may live below the service directory. Watch the
    // directory used for atomic replacement, not the original file inode.
    for (const mode of [0o2770, 0o775]) {
      fs.chmodSync(dir, mode);
      for (const kind of ['presentation-handoff', 'ribbon-request']) {
        if (mode === 0o775) storage.atomicRecord(dir, 'ribbon-request', '{}');
        storage.atomicRecord(dir, kind, '{}');
        let watcher;
        let timer;
        try {
          await new Promise((resolve, reject) => {
            timer = setTimeout(() => reject(Error('missed ' + kind)), 2000);
            watcher = storage.watchChannelRecord(dir, kind, () => {
              if (storage.readChannelRecord(dir, kind) === '{"test":1}')
                resolve();
            });
            watcher.on('error', reject);
            storage.atomicRecord(dir, kind, '{"test":1}');
          });
        } finally {
          clearTimeout(timer);
          if (watcher) watcher.close();
        }
        if (kind === 'ribbon-request') {
          continue;
        }
        storage.atomicRecord(dir, kind, 'x'.repeat(257));
        assert.throws(() => storage.readChannelRecord(dir, kind));
      }
    }
    fs.chmodSync(dir, 0o2770);
    assert.throws(() => storage.watchChannelRecord(dir, 'pid', () => {}));
    const seen = {};
    let reads = 0;
    for (const prefix of ['home', 'input', 'catalog', 'ribbon']) {
      storage.atomicRecord(dir, prefix + '-request', '{}');
      storage.readChannelRecord(dir, prefix + '-request', seen);
    }
    for (let tick = 0; tick < 15; tick++) {
      const hints = storage.channelRequestHints(dir, seen);
      for (const prefix of Object.keys(hints)) {
        storage.readChannelRecord(dir, prefix + '-request', seen);
        reads++;
      }
    }
    assert.equal(
      reads,
      8,
      'two full rechecks per channel in fifteen quiet ticks'
    );
    storage.atomicRecord(dir, 'catalog-request', '[]');
    assert.deepEqual(storage.channelRequestHints(dir, seen), { catalog: true });
    assert.equal(storage.readChannelRecord(dir, 'catalog-request', seen), '[]');
    for (const shift of [-3600000, 3600000]) {
      let ticks = 0,
        wall = 5000000,
        next,
        serial = 0;
      const request = create(fs, dir, {
        now: () => wall,
        monotonic: () => ticks,
        later: (fn) => {
          next = fn;
        },
        nonce: () => String(++serial).padStart(32, 'a')
      });
      const first = request('homeStatus', {});
      wall += shift;
      ticks = shift < 0 ? 5000 : 100;
      next();
      assert.equal((await first).returnValue, false);
      fs.writeFileSync(
        path.join(dir, 'home-response.json'),
        JSON.stringify({
          id: '1'.padStart(32, 'a'),
          returnValue: true,
          enabled: true
        })
      );
      const second = request('setHomeControl', { enabled: false });
      fs.writeFileSync(
        path.join(dir, 'home-response.json'),
        JSON.stringify({
          id: '2'.padStart(32, 'a'),
          returnValue: true,
          enabled: false
        })
      );
      next();
      assert.equal((await second).enabled, false);
    }
    let now = 0,
      queue = [],
      seq = 0;
    const send = create(fs, dir, {
      now: () => now,
      later: (f) => queue.push(f),
      nonce: () => String(++seq).padStart(32, '0')
    });
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: 'old', returnValue: true, enabled: false })
    );
    let pending = send('setHomeControl', { enabled: false });
    let req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(
      (await send('presentationDismissed', { generation: 42 })).returnValue,
      false
    );
    assert.equal(req.enabled, false);
    assert.equal(req.method, 'setHomeControl');
    assert.equal(
      (await send('openLGHome', {})).returnValue,
      false,
      'serialize commands'
    );
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: req.id, returnValue: true, enabled: false })
    );
    queue.shift()();
    assert.equal((await pending).enabled, false);
    pending = send('openLGHome', {});
    now = 5001;
    queue.shift()();
    assert.equal(
      (await pending).returnValue,
      false,
      'stale responses cannot confirm a new command'
    );
    assert.equal(
      (await send('setHomeControl', { enabled: 'false' })).returnValue,
      false
    );
    pending = send('setKeepSource', { enabled: true });
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(req.method, 'setKeepSource');
    assert.equal(req.enabled, true);
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({
        id: req.id,
        returnValue: true,
        enabled: true,
        keepSource: true
      })
    );
    queue.shift()();
    assert.equal((await pending).keepSource, true);
    for (const payload of [{}, { enabled: 'true' }, { enabled: 1 }])
      assert.equal(
        (await send('setKeepSource', payload)).returnValue,
        false,
        'Stay on input at power-on accepts only a boolean'
      );
    assert.equal((await send('shell', { command: 'noop' })).returnValue, false);
    const settings = {
      enabled: true,
      scope: 'cytv',
      mode: 'clock',
      assetId: '',
      idleTimeoutMs: 60000,
      clock: { locale: 'ru', hour12: true }
    };
    assert.equal(
      (
        await send('screensaverConfigure', {
          ...settings,
          path: '/tmp/example'
        })
      ).returnValue,
      false
    );
    assert.equal(
      (await send('screensaverPreview', { id: 'foreign' })).returnValue,
      false
    );
    assert.equal(
      (
        await send('screensaverConfigure', {
          ...settings,
          clock: { locale: 'ru', hour12: 'true' }
        })
      ).returnValue,
      false
    );
    pending = send('screensaverConfigure', settings);
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(req.method, 'screensaverConfigure');
    assert.deepEqual(req.settings, settings);
    storage.atomicRecord(
      dir,
      'home-response',
      JSON.stringify({
        id: req.id,
        returnValue: true,
        available: true,
        state: settings
      })
    );
    queue.shift()();
    assert.deepEqual(
      JSON.parse(JSON.stringify((await pending).state)),
      settings
    );
    const input = create(fs, dir, {
      inputs: true,
      now: () => now,
      later: (f) => queue.push(f),
      nonce: () => String(++seq).padStart(32, '0')
    });
    pending = input('inputStatus', {});
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'input-request.json'), 'utf8')
    );
    const catalog = create(fs, dir, {
      catalog: true,
      now: () => now,
      later: (f) => queue.push(f),
      nonce: () => String(++seq).padStart(32, '0')
    });
    const catalogPending = catalog('listApps', {}),
      catalogReq = JSON.parse(
        fs.readFileSync(path.join(dir, 'catalog-request.json'), 'utf8')
      );
    const pickerPending = catalog('listApps', {});
    assert.equal(catalogReq.method, 'listApps');
    assert.equal(
      JSON.parse(
        fs.readFileSync(path.join(dir, 'catalog-request.json'), 'utf8')
      ).id,
      catalogReq.id,
      'startup and picker refresh share the original controller request'
    );
    assert.equal(
      (await catalog('listApps', { uri: 'PRIVATE' })).returnValue,
      false,
      'invalid callers cannot join an in-flight catalog read'
    );
    storage.atomicRecord(
      dir,
      'catalog-response',
      JSON.stringify({
        id: catalogReq.id,
        returnValue: true,
        apps: [{ id: 'org.example', title: 'Example' }]
      })
    );
    queue.pop()();
    assert.equal((await catalogPending).apps[0].id, 'org.example');
    const pickerReply = await pickerPending;
    assert.equal(
      pickerReply.returnValue,
      true,
      'the picker receives the live catalog'
    );
    assert.equal(pickerReply.apps[0].id, 'org.example');
    for (const name of ['catalog-request.json', 'catalog-response.json']) {
      const stat = fs.statSync(path.join(dir, name));
      assert.equal(stat.mode & 0o7777, 0o660);
      assert.equal(stat.gid, fs.statSync(dir).gid);
    }
    for (const method of [
      'homeStatus',
      'setHomeControl',
      'setKeepSource',
      'inputStatus'
    ])
      assert.equal(
        (await catalog(method, {})).returnValue,
        false,
        'catalog channel is read-only'
      );
    assert.equal(
      (await catalog('listApps', { uri: 'PRIVATE' })).returnValue,
      false,
      'catalog query accepts no caller-selected arguments'
    );
    const failingRefresh = catalog('listApps', {});
    const joinedRefresh = catalog('listApps', {});
    const failedRequest = JSON.parse(
      fs.readFileSync(path.join(dir, 'catalog-request.json'), 'utf8')
    );
    assert.notEqual(failedRequest.id, catalogReq.id);
    storage.atomicRecord(
      dir,
      'catalog-response',
      JSON.stringify({ id: failedRequest.id, returnValue: false })
    );
    queue.pop()();
    assert.equal((await failingRefresh).returnValue, false);
    assert.equal((await joinedRefresh).returnValue, false);
    const retriedRefresh = catalog('listApps', {});
    const retriedRequest = JSON.parse(
      fs.readFileSync(path.join(dir, 'catalog-request.json'), 'utf8')
    );
    assert.notEqual(retriedRequest.id, failedRequest.id);
    storage.atomicRecord(
      dir,
      'catalog-response',
      JSON.stringify({ id: retriedRequest.id, returnValue: true, apps: [] })
    );
    queue.pop()();
    assert.equal((await retriedRefresh).returnValue, true);
    const homePending = send('homeStatus', {}),
      homeReq = JSON.parse(
        fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
      );
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: homeReq.id, returnValue: true, enabled: true })
    );
    queue.pop()();
    assert.equal(
      (await homePending).enabled,
      true,
      'metadata cannot occupy Home settings channel'
    );
    assert.equal(
      req.method,
      'inputStatus',
      'paired input reads must use the existing same-package channel'
    );
    assert(!('uri' in req));
    fs.writeFileSync(
      path.join(dir, 'input-response.json'),
      JSON.stringify({
        id: req.id,
        returnValue: true,
        devices: [{ appId: 'com.webos.app.hdmi3', connected: true }]
      })
    );
    queue.shift()();
    assert.equal((await pending).devices[0].connected, true);
    assert.equal(
      (await input('inputStatus', { uri: 'PRIVATE' })).returnValue,
      false,
      'input reads cannot choose a target or add payload fields'
    );
    for (const method of ['setHomeControl', 'setKeepSource'])
      assert.equal(
        (await input(method, { enabled: false })).returnValue,
        false,
        'metadata channel cannot mutate Home'
      );
    pending = send('presentationContext', {});
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(
      req.method,
      'presentationContext',
      'presentation context uses the existing HOME channel'
    );
    assert.equal(req.expires, now + 5000);
    assert.deepEqual(Object.keys(req).sort(), ['expires', 'id', 'method']);
    const contextId = req.id;
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({
        id: req.id,
        returnValue: true,
        eligible: false,
        content: false,
        generation: 7,
        observedAgeMs: 0
      })
    );
    queue.shift()();
    assert.equal((await pending).content, false);
    pending = send('presentationDismissed', { generation: 7 });
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(req.method, 'presentationDismissed');
    assert.equal(req.generation, 7);
    assert.deepEqual(Object.keys(req).sort(), [
      'expires',
      'generation',
      'id',
      'method'
    ]);
    let completed = false;
    pending.then(() => {
      completed = true;
    });
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: contextId, returnValue: true, dismissed: true })
    );
    queue.shift()();
    await Promise.resolve();
    assert.equal(
      completed,
      false,
      'old context response cannot confirm dismissal'
    );
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: req.id, returnValue: true, dismissed: true })
    );
    queue.shift()();
    assert.equal((await pending).dismissed, true);
    // On C3 the idle status read can still own the channel when Back arrives.
    const status = send('screensaverStatus', {});
    assert.equal((await send('openLGHome', {})).returnValue, false);
    pending = send('presentationDismissed', {
      generation: 42,
      directBack: true
    });
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(req.method, 'presentationDismissed');
    assert.equal(req.generation, 42);
    assert.equal(req.directBack, true);
    queue.shift()();
    assert.equal((await status).superseded, true);
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: req.id, returnValue: true, dismissed: true })
    );
    queue.shift()();
    assert.equal((await pending).dismissed, true);
    const before = fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8');
    for (const payload of [undefined, null, [], 1, '', { extra: true }])
      assert.equal(
        (await send('presentationContext', payload)).returnValue,
        false,
        'context requires exactly an empty object'
      );
    for (const generation of [
      undefined,
      null,
      true,
      -1,
      1.5,
      NaN,
      Infinity,
      Number.MAX_SAFE_INTEGER + 1,
      '7',
      {},
      []
    ])
      assert.equal(
        (await send('presentationDismissed', { generation })).returnValue,
        false,
        'dismissal generation must be a safe nonnegative integer'
      );
    for (const payload of [{}, { generation: 0, extra: true }, null, []])
      assert.equal(
        (await send('presentationDismissed', payload)).returnValue,
        false,
        'dismissal has exactly one key'
      );
    for (const method of ['presentationContext', 'presentationDismissed'])
      assert.equal(
        (
          await input(
            method,
            method === 'presentationContext' ? {} : { generation: 0 }
          )
        ).returnValue,
        false,
        'input metadata cannot issue presentation commands'
      );
    assert.equal(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8'),
      before,
      'invalid or input-channel commands perform no HOME writes'
    );
    const mutable = { generation: 0 },
      snapshot = create(fs, dir, {
        now: () => now,
        later: (f) => queue.push(f),
        nonce: () => {
          mutable.generation = 99;
          return String(++seq).padStart(32, '0');
        }
      });
    pending = snapshot('presentationDismissed', mutable);
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(
      req.generation,
      0,
      'capture validated generation before nonce or later mutation'
    );
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: req.id, returnValue: true, dismissed: true })
    );
    queue.shift()();
    assert.equal((await pending).dismissed, true);
    pending = send('presentationDismissed', {
      generation: Number.MAX_SAFE_INTEGER
    });
    req = JSON.parse(
      fs.readFileSync(path.join(dir, 'home-request.json'), 'utf8')
    );
    assert.equal(req.generation, Number.MAX_SAFE_INTEGER);
    assert.equal(req.expires, now + 5000);
    fs.writeFileSync(
      path.join(dir, 'home-response.json'),
      JSON.stringify({ id: req.id, returnValue: true, dismissed: true })
    );
    queue.shift()();
    assert.equal((await pending).dismissed, true);
    const missing = await create(fs, path.join(dir, 'missing'))(
      'homeStatus',
      {}
    );
    assert.equal(missing.diagnostic.code, 'ENOENT');
    assert.equal(missing.channelMode, undefined);
    // Exercise both requests on a shared directory whose original mode
    // cannot be restored by either unprivileged runtime.
    const drifted = fs.mkdtempSync(
      path.join(path.dirname(dir), 'cytv-drifted-')
    );
    const privateDir = path.join(drifted, '.private');
    const originalChmod = fs.fchmodSync;
    const stats = ['lstatSync', 'fstatSync', 'statSync'].map((method) => [
      method,
      fs[method]
    ]);
    let privateInode;
    let retainSetgid = false;
    try {
      fs.chmodSync(drifted, 0o775);
      // Renewal has not published its first request yet. No checked reads
      // should be scheduled for a private channel that does not exist.
      const stale = { 'home-request': { skips: 1 } };
      assert.deepEqual(storage.channelRequestHints(drifted, stale), {});
      assert.deepEqual(stale, {});
      assert.deepEqual(fs.readdirSync(drifted), []);
      assert.throws(() => storage.readChannelRecord(drifted, 'home-request'));
      fs.symlinkSync(dir, privateDir);
      assert.throws(() => storage.channelRequestHints(drifted));
      fs.unlinkSync(privateDir);
      fs.mkdirSync(privateDir);
      fs.chmodSync(privateDir, 0o775);
      const oldRequest = path.join(privateDir, 'home-request.json');
      fs.writeFileSync(oldRequest, 'untrusted');
      stale['home-request'] = { skips: 2 };
      for (let tick = 0; tick < 3; tick++)
        assert.deepEqual(storage.channelRequestHints(drifted, stale), {});
      assert.deepEqual(stale, {});
      assert.throws(
        () => storage.readChannelRecord(drifted, 'home-request'),
        /unsafe-storage/
      );
      assert.equal(fs.statSync(privateDir).mode & 0o7777, 0o775);
      assert.equal(fs.readFileSync(oldRequest, 'utf8'), 'untrusted');
      fs.chmodSync(privateDir, 0o777);
      assert.throws(() => storage.channelRequestHints(drifted));
      fs.unlinkSync(oldRequest);
      fs.rmdirSync(privateDir);
      for (const [method, original] of stats) {
        fs[method] = function (...args) {
          const stat = original.apply(fs, args);
          if (stat.ino === privateInode && retainSetgid) stat.mode |= 0o2000;
          return stat;
        };
      }
      fs.fchmodSync = function (fd, mode) {
        assert.equal(
          fs.fstatSync(fd).ino,
          fs.statSync(privateDir).ino,
          'only chmod the private child'
        );
        assert.equal(mode, 0o2770);
        // Model a filesystem that does not retain setgid on chmod.
        originalChmod(fd, mode & ~0o2000);
      };
      assert.throws(
        () => storage.atomicRecord(drifted, 'input-request', '{}'),
        /unsafe-storage/
      );
      assert.deepEqual(fs.readdirSync(privateDir), []);
      fs.chmodSync(privateDir, 0o700);
      fs.fchmodSync = function (fd, mode) {
        const stat = fs.fstatSync(fd);
        if (!stat.isDirectory()) return originalChmod(fd, mode);
        assert.equal(
          stat.ino,
          fs.statSync(privateDir).ino,
          'only chmod the private child'
        );
        assert.equal(mode, 0o2770);
        originalChmod(fd, mode);
        privateInode = stat.ino;
        retainSetgid = true;
      };
      fs.writeFileSync(
        path.join(drifted, 'home-request.json'),
        '{"stale":true}'
      );
      assert.throws(
        () => storage.readChannelRecord(drifted, 'home-request'),
        /unsafe-storage/
      );
      for (const method of ['homeStatus', 'listApps']) {
        const catalog = method === 'listApps';
        const prefix = catalog ? 'catalog' : 'home';
        const call = create(fs, drifted, {
          catalog,
          now: () => 1,
          later: (fn) => queue.push(fn)
        });
        const reply = call(method, {});
        assert.equal(fs.statSync(drifted).mode & 0o7777, 0o775);
        assert.equal(fs.statSync(privateDir).mode & 0o7777, 0o2770);
        const hints = storage.channelRequestHints(drifted);
        assert.equal(hints[prefix], true);
        const request = JSON.parse(
          storage.readChannelRecord(drifted, prefix + '-request')
        );
        assert.equal(request.method, method);
        storage.atomicRecord(
          drifted,
          prefix + '-response',
          JSON.stringify({
            id: request.id,
            returnValue: true,
            enabled: true,
            apps: [{ id: 'new' }]
          })
        );
        queue.pop()();
        assert.equal((await reply).returnValue, true);
      }
      assert.deepEqual(
        JSON.parse(fs.readFileSync(path.join(drifted, 'home-request.json'))),
        { stale: true }
      );
      assert.equal(
        fs.existsSync(path.join(drifted, 'catalog-request.json')),
        false
      );
      fs.rmSync(privateDir, { recursive: true });
      fs.symlinkSync(dir, privateDir);
      assert.throws(
        () => storage.atomicRecord(drifted, 'catalog-request', '{}'),
        /unsafe-storage/
      );
      assert.throws(
        () => storage.readChannelRecord(drifted, 'catalog-request'),
        /unsafe-storage/
      );
    } finally {
      fs.fchmodSync = originalChmod;
      for (const [method, original] of stats) fs[method] = original;
      fs.rmSync(drifted, { recursive: true });
    }
    const rejected = fs.mkdtempSync(
      path.join(path.dirname(dir), 'cytv-rejected-')
    );
    try {
      for (const mode of [0o770, 0o777]) {
        fs.chmodSync(rejected, mode);
        for (const method of ['homeStatus', 'listApps']) {
          const call = create(fs, rejected, { catalog: method === 'listApps' });
          const reply = await call(method, {});
          assert.equal(reply.returnValue, false);
          assert.equal(reply.diagnostic.code, 'INVALID_STATE');
          assert.equal(reply.diagnostic.operation, 'write');
          assert.equal(reply.channelMode, mode === 0o770 ? mode : undefined);
          assert.deepEqual(fs.readdirSync(rejected), []);
        }
      }
    } finally {
      fs.rmSync(rejected, { recursive: true });
    }
    // Replay the four distinct Helper waits from the warm IR controller
    // fixture. Leave the previous response in place to exercise nonce checks.
    async function responseWait(
      readyAt,
      method = 'presentationContext',
      ribbon = true
    ) {
      let time = 0;
      const id = String(++seq).padStart(32, '0');
      const call = create(fs, dir, {
        ribbon,
        nonce: () => id,
        now: () => time,
        later: (poll, delay) => {
          time += delay;
          if (time >= readyAt) {
            fs.writeFileSync(
              path.join(dir, (ribbon ? 'ribbon' : 'home') + '-response.json'),
              JSON.stringify({ id, returnValue: true })
            );
          }
          poll();
        }
      });
      const reply = await call(method, {});
      assert.equal(reply.returnValue, true);
      assert.equal(reply.id, id);
      return time;
    }
    const waits = [];
    for (const readyAt of [9, 19, 29, 39])
      waits.push(await responseWait(readyAt));
    assert.deepEqual(waits, [25, 25, 50, 50]);
    assert.equal(
      await responseWait(101),
      200,
      'restore normal polling after 100 ms'
    );
    assert.equal(await responseWait(9, 'ribbonSession'), 100);
    assert.equal(await responseWait(9, 'presentationContext', false), 100);

    console.log(
      'PASS same-package Home broker: fixed commands, serialization, correlated response, timeout and validation'
    );
  } finally {
    fs.rmSync(dir, { recursive: true });
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
