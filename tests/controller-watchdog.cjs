// Real controller/policies with virtual time; only TV hardware, filesystem and Luna are substituted.
const test = require('node:test'),
  assert = require('node:assert/strict'),
  fs = require('node:fs'),
  vm = require('node:vm'),
  E = require('node:events'),
  path = require('node:path');
const source = path.resolve(process.env.HELPER_CONTROLLER_ROOT || 'native/app');
const dir =
  '/media/developer/apps/usr/palm/applications/com.local.nativehome/state/';
function controller({
  blocked = false,
  watchdog = false,
  automatic = true,
  bootCallback = false,
  recoverySpawnMs = 0,
  explicitStart = false,
  panelStart = explicitStart,
  setupGeneration,
  retainedGeneration = setupGeneration,
  homeInitiallyOff = false,
  deferStart = false,
  inputQuery,
  appsConfig = '[]',
  tvNode,
  luna,
  foreground,
  ssap
} = {}) {
  let now = 1000,
    synchronousMs = 0,
    seq = 0,
    watch,
    exit,
    stopReads = 0,
    startupQuery = true;
  const timers = new Map(),
    files = new Map(),
    workers = [],
    cleanups = [],
    logs = [],
    launches = [],
    methods = {},
    processHandlers = {};
  files.set(dir + 'apps.json', appsConfig);
  files.set(dir + 'ssap-key.json', JSON.stringify({ key: 'fixture' }));
  if (blocked) files.set(dir + 'blocked', 'stopped');
  if (watchdog) files.set(dir + 'watchdog', 'stopped');
  if (retainedGeneration)
    files.set(dir + 'stop-generation', retainedGeneration);
  if (homeInitiallyOff)
    files.set(dir + 'home-control.json', '{"enabled":false}');
  const schedule = (fn, ms, repeat = 0) => {
    const id = ++seq;
    timers.set(id, { fn, at: now + ms, repeat });
    return id;
  };
  function advance(ms) {
    const end = now + ms;
    while (true) {
      let next;
      for (const x of timers)
        if (x[1].at <= end && (!next || x[1].at < next[1].at)) next = x;
      if (!next) break;
      const [id, t] = next;
      now = t.at;
      if (t.repeat) t.at += t.repeat;
      else timers.delete(id);
      t.fn();
    }
    now = end;
  }
  const fakefs = {
    existsSync: (p) => files.has(p),
    writeFileSync: (p, s) => files.set(p, s),
    unlinkSync: (p) => files.delete(p),
    chmodSync() {},
    renameSync: (a, b) => {
      files.set(b, files.get(a));
      files.delete(a);
    },
    appendFileSync: (p, s) => logs.push(JSON.parse(s)),
    readFileSync(p) {
      if (p === dir + 'control.json') stopReads++;
      if (files.has(p)) return files.get(p);
      throw Object.assign(Error('absent'), { code: 'ENOENT' });
    }
  };
  function Service() {
    this.activityManager = { create() {} };
    this.register = (name, handler) => (methods[name] = handler);
    this.call = (uri, p, cb) => {
      if (uri.endsWith('/launch')) launches.push(p.id);
      if (luna && luna(uri, p, cb)) return;
      cb({
        payload: { returnValue: true, state: { enabled: true, schema: 3 } }
      });
    };
  }
  const cp = {
    spawn(file, args, options) {
      assert(file.endsWith('/relay'));
      if (args[0] !== 'cleanup' && workers.length)
        synchronousMs += recoverySpawnMs;
      const c = new E();
      c.stdout = new E();
      c.stderr = new E();
      c.stdin = new E();
      c.writes = [];
      c.kills = [];
      c.ack = true;
      c.args = args;
      c.env = options.env;
      c.stdin.write = (b) => {
        c.writes.push(b);
        if (b === 'P' && c.ack) c.stdout.emit('data', Buffer.from('P\n'));
      };
      c.stdin.end = () => {};
      c.kill = (s) => {
        c.kills.push(s);
        return true;
      };
      (args[0] === 'cleanup' ? cleanups : workers).push(c);
      return c;
    }
  };
  const exitSignal = {};
  let loading = true;
  const context = {
    Buffer,
    console,
    Date: { now: () => now },
    require(n) {
      if (n === 'crypto') return require(n);
      if (n === 'fs') return fakefs;
      if (n === 'child_process') return cp;
      if (n === '/usr/lib/node_modules/webos-service') return Service;
      if (n === './home-control')
        return require('./storage-fixture.cjs').homeControl(fakefs);
      if (n === './state-permissions')
        return require('./storage-fixture.cjs').create(fakefs, (d, l, init) => {
          if (init) files.set(dir + 'control.json', '{}');
          return true;
        });
      if (n === './tv-enrollment') {
        const mod = { exports: {} };
        const code = fs.readFileSync(
          path.join(source, 'tv-enrollment.js'),
          'utf8'
        );
        vm.runInNewContext(code, { module: mod, require: context.require });
        return mod.exports;
      }
      if (n === './app-inventory')
        return (
          inputQuery ||
          (() => {
            throw Error('unexpected inventory query');
          })
        );
      if (n === './screen-watch' && ssap) {
        const mod = { exports: {} };
        vm.runInNewContext(
          fs.readFileSync(path.join(source, 'screen-watch.js'), 'utf8'),
          {
            ...context,
            module: mod,
            require(name) {
              if (name === './websocket') return ssap.Socket;
              if (name === 'os')
                return {
                  networkInterfaces: () => ({
                    tv: [
                      { internal: false, family: 'IPv4', address: '192.0.2.1' }
                    ]
                  })
                };
              return context.require(name);
            }
          }
        );
        return mod.exports;
      }
      if (n === './screen-watch')
        return (d, l, fg, reset, power) => {
          watch = { fg, reset, power };
          return {
            close: reset,
            foreground: function (done) {
              if (startupQuery) {
                startupQuery = false;
                done('com.webos.app.home');
              } else if (foreground) foreground(done);
              else done(null);
            }
          };
        };
      return require(path.join(source, n));
    },
    process: {
      versions: { node: tvNode },
      argv: [
        'node',
        'native.js',
        JSON.stringify({
          nativeHomeAuto: automatic,
          nativeHomeBoot: bootCallback,
          nativeHomeStart: explicitStart,
          nativeHomePanel: panelStart,
          nativeHomeSetup: setupGeneration
        })
      ],
      pid: 1,
      getuid: () => 5431,
      hrtime() {
        const elapsed = now + synchronousMs;
        return [Math.floor(elapsed / 1000), (elapsed % 1000) * 1e6];
      },
      on(name, handler) {
        processHandlers[name] = handler;
      },
      exit(c) {
        exit = c;
        if (loading) throw exitSignal;
      }
    },
    setTimeout: (f, ms) => schedule(f, ms),
    clearTimeout: (id) => timers.delete(id),
    setInterval: (f, ms) => schedule(f, ms, ms),
    clearInterval: (id) => timers.delete(id)
  };
  try {
    vm.runInNewContext(
      fs.readFileSync(path.join(source, 'native.js'), 'utf8'),
      context
    );
  } catch (error) {
    if (error !== exitSignal) throw error;
  } finally {
    loading = false;
  }
  if (exit === undefined && !deferStart) {
    advance(automatic && !setupGeneration ? 0 : 1000);
    workers[0].stdout.emit('data', Buffer.from('READY\n'));
  }
  function emitClose(
    code = 20,
    signal = null,
    worker = workers.at(-1),
    reason = code
  ) {
    if (reason !== null)
      worker.stdout.emit('data', Buffer.from('EXIT ' + reason + '\n'));
    if (code === 20) files.set(dir + 'watchdog', 'stopped');
    worker.emit('exit', code, signal);
    worker.emit('close', code, signal);
  }
  function command(cmd) {
    files.set(dir + 'control.json', JSON.stringify({ cmd }));
  }
  function cleanup(code = 0, signal = null) {
    const c = cleanups.at(-1);
    assert(c, 'cleanup must precede recovery');
    c.emit('exit', code, signal);
    c.emit('close', code, signal);
  }
  return {
    advance,
    stall(ms) {
      synchronousMs += ms;
    },
    files,
    workers,
    cleanups,
    logs,
    launches,
    methods,
    emitClose,
    close(...args) {
      emitClose(...args);
      advance(1); // Let the controller leave the relay close callback.
    },
    cleanup,
    command,
    homeRequest(method, params = {}) {
      let result;
      context.handleHomeRequest(
        { directory: 'service' },
        { method, expires: now + 5000, ...params },
        (reply) => (result = reply)
      );
      return result;
    },
    ribbonContext(method = 'presentationContext') {
      let result;
      context.handleHomeRequest(
        { ribbonOnly: true, directory: 'service' },
        {
          method,
          expires: Date.now() + 5000
        },
        (reply) => (result = reply)
      );
      return result;
    },
    foreground: (id) => watch.fg(id),
    reset: () => watch.reset(),
    power: (p) => watch.power(p),
    crash: (error) => processHandlers.uncaughtException(error),
    get exit() {
      return exit;
    },
    get stopReads() {
      return stopReads;
    }
  };
}
const blocked = (c) => c.files.has(dir + 'blocked');
test('explicit Start after triple Home does not depend on relaunching Home', () => {
  const c = controller({
    automatic: false,
    blocked: true,
    explicitStart: true
  });
  assert.equal(c.workers.length, 1);
  assert.equal(blocked(c), false);
  assert.deepEqual(c.launches, []);
});
test('#1182: a recording distinguishes a terminal relay exit from a watchdog retry', () => {
  for (const code of [24, 27, 20]) {
    const c = controller();
    const nonce = 'b'.repeat(32);
    c.files.set(
      dir + 'control.json',
      JSON.stringify({ cmd: 'diagnostics-start', nonce })
    );
    c.advance(400);
    c.close(code, null, c.workers[0], code === 27 ? '27 sync-dropped' : code);
    const record = c.logs.find((r) => r.trigger === 'relay-exit');
    assert.equal(record.session, nonce);
    assert.equal(record.relayCode, code);
    assert.equal(record.retry, code === 20);
    assert.equal(record.release, code === 27 ? 'sync-dropped' : undefined);
  }
  const ordinary = controller();
  ordinary.close(24);
  assert(!ordinary.logs.some((r) => r.trigger === 'relay-exit'));
});

test('confirmed panel restart after Stop waits for the Magic Remote to return', () => {
  const generation = 'S' + '1'.repeat(32);
  const c = controller({
    automatic: false,
    explicitStart: true,
    blocked: true,
    retainedGeneration: generation,
    deferStart: true
  });
  c.advance(1000);
  const worker = c.workers[0];
  assert.deepEqual(Array.from(worker.args), ['boot', generation]);
  worker.stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
  c.advance(12000);
  assert.equal(worker.kills.length, 0);
  assert.equal(blocked(c), false);
  worker.stdout.emit('data', Buffer.from('READY\n'));
  assert(worker.writes.includes('E'));
  assert.deepEqual(c.launches, []);
});

test('first Start, installer setup and a cleared Stop retain ordinary input discovery', () => {
  const stopped = 'S' + '1'.repeat(32);
  for (const options of [
    { retainedGeneration: 'I' + '2'.repeat(32), blocked: true },
    { retainedGeneration: stopped, blocked: false },
    { retainedGeneration: stopped, blocked: true, panelStart: false },
    { setupGeneration: stopped, blocked: true }
  ]) {
    const c = controller({ automatic: false, explicitStart: true, ...options });
    assert.equal(c.workers[0].args[0], 'setup');
  }
});

test('legacy explicit installer launch opens the configured Home', () => {
  const c = controller({
    automatic: false,
    explicitStart: true,
    panelStart: false
  });
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  assert.equal(c.workers.length, 1);
});
test('unavailable apps configuration uses fresh TV catalog without adopting installer data', async () => {
  let reads = 0;
  const c = controller({
    appsConfig: '{"invalid":"configuration"}',
    inputQuery: () => {
      reads++;
      return Promise.resolve({
        apps: [{ id: 'test.app' }],
        installedIds: ['test.app']
      });
    }
  });
  c.reset();
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1);
  c.foreground('test.app');
  c.foreground('com.webos.app.home');
  assert(c.logs.some((entry) => entry.event === 'return-after-exit'));
  assert.equal(c.files.get(dir + 'apps.json'), '{"invalid":"configuration"}');
});
test('boot catalog failure retries without resetting a healthy foreground subscription', async () => {
  let reads = 0;
  const c = controller({
    appsConfig: 'invalid',
    inputQuery: () =>
      ++reads === 1
        ? Promise.reject(Error('not ready'))
        : Promise.resolve({
            apps: [{ id: 'test.app' }],
            installedIds: ['test.app']
          })
  });
  c.reset();
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1);
  c.advance(10000);
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 2);
  c.foreground('test.app');
  c.foreground('com.webos.app.home');
  assert(c.logs.some((entry) => entry.event === 'return-after-exit'));
});
test('repeated catalog failures log once while retries and relay pulses continue', async () => {
  let reads = 0;
  const c = controller({
    appsConfig: 'invalid',
    homeInitiallyOff: true,
    inputQuery: () => {
      reads++;
      return Promise.reject(Error('not ready'));
    }
  });
  c.reset();
  for (let i = 0; i < 3; i++) {
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(reads, i + 1);
    if (i < 2) c.advance(10000);
  }
  assert.equal(
    c.logs.filter((x) => x.event === 'app-watch-catalog-unavailable').length,
    1
  );
  assert.equal(c.workers[0].writes.filter((x) => x === 'P').length, 50);
});
test('boot-started Helper keeps the installer pause generation when it shuts down', () => {
  const before = 'I' + '1'.repeat(32);
  const pause = 'S' + '2'.repeat(32);
  const c = controller({ automatic: true, retainedGeneration: before });
  const worker = c.workers[0];
  assert.deepEqual(Array.from(worker.args), ['setup', before]);
  c.files.set(dir + 'blocked', 'stopped');
  c.files.set(dir + 'stop-generation', pause);
  c.files.set(dir + 'control.json', '{"cmd":"stop"}');
  c.advance(1000);
  worker.stdout.emit('data', Buffer.from('EXIT 29\n'));
  worker.emit('close', 29);
  assert.equal(c.files.get(dir + 'stop-generation'), pause);
  assert.equal(c.files.get(dir + 'blocked'), 'stopped');
  assert.equal(c.workers.length, 1);
});

test('setup launch retains a watchdog latch that appeared after the host check', () => {
  const token = 'S' + '1'.repeat(32);
  const c = controller({
    setupGeneration: token,
    blocked: true,
    watchdog: true
  });
  assert.equal(c.files.get(dir + 'stop-generation'), token);
  assert.equal(c.files.get(dir + 'watchdog'), 'stopped');
  assert.equal(c.files.get(dir + 'blocked'), 'stopped');
  assert.equal(c.workers.length, 0);
});

test('setup enables Home and preserves its bound generation across a guarded relay retry', () => {
  const token = 'I' + '1'.repeat(32);
  const c = controller({ setupGeneration: token, homeInitiallyOff: true });
  assert.equal(
    JSON.parse(c.files.get(dir + 'home-control.json')).enabled,
    true
  );
  assert.deepEqual(Array.from(c.workers[0].args), ['setup', token]);
  c.close(20); // The real C relay writes only a transient watchdog fence.
  c.cleanup();
  c.advance(1500);
  assert.equal(c.workers.length, 2);
  c.workers[1].stdout.emit('data', Buffer.from('READY\n'));
  assert.equal(c.files.get(dir + 'stop-generation'), token);
  assert(c.workers[1].writes.includes('E'));
  const cancelled = 'S' + '2'.repeat(32);
  c.files.set(dir + 'stop-generation', cancelled);
  const launches = c.launches.length;
  c.workers[1].stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(
    c.launches.length,
    launches,
    'changed generation must fence post-READY Home'
  );
  c.advance(400);
  assert(c.workers[1].writes.includes('Q'));
  c.close(29);
  c.cleanup();
  assert.equal(c.files.get(dir + 'stop-generation'), cancelled);
  assert(blocked(c));
});
test('previously enabled boot callback waits with its retained Stop generation', () => {
  const retainedGeneration = 'I' + '3'.repeat(32);
  const c = controller({ bootCallback: true, retainedGeneration });
  assert.deepEqual(Array.from(c.workers[0].args), ['boot', retainedGeneration]);
});

test('previously enabled boot passes the saved Home Off setting into the first grab', () => {
  const c = controller({ bootCallback: true, homeInitiallyOff: true });
  assert.deepEqual(Array.from(c.workers[0].args), ['boot', '--home-off']);
  assert.deepEqual(c.launches, []);
});

test('setup generation survives confirmed power-removal wake without becoming a Stop', () => {
  const token = 'I' + '3'.repeat(32),
    c = controller({ setupGeneration: token });
  c.power({ state: 'Prepare Power Off' });
  c.workers[0].stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
  c.power({ state: 'Active', processing: false, onOff: 'on' });
  c.advance(1500);
  assert.equal(c.workers.length, 1);
  c.workers[0].stdout.emit('data', Buffer.from('READY\n'));
  assert.equal(c.files.get(dir + 'stop-generation'), token);
  assert(!blocked(c));
});
test('setup generation survives controller-owned watchdog SIGKILL and bounded retry', () => {
  const token = 'I' + '4'.repeat(32),
    c = controller({ setupGeneration: token });
  const w = c.workers[0];
  w.ack = false;
  c.advance(2800);
  assert.deepEqual(w.kills, ['SIGKILL']);
  assert.equal(c.files.get(dir + 'stop-generation'), token);
  c.close(null, 'SIGKILL', w, null);
  c.cleanup();
  c.advance(1500);
  assert.equal(c.workers.length, 2);
  c.workers[1].stdout.emit('data', Buffer.from('READY\n'));
  assert.equal(c.files.get(dir + 'stop-generation'), token);
  assert(!blocked(c));
});
test('setup retry exhaustion publishes a permanent Stop instead of reusing its generation', () => {
  const token = 'I' + '5'.repeat(32),
    c = controller({ setupGeneration: token });
  for (let i = 0; i < 5; i++) {
    c.close(20);
    c.cleanup();
    c.advance(1500);
    c.workers.at(-1).stdout.emit('data', Buffer.from('READY\n'));
    assert.equal(c.files.get(dir + 'stop-generation'), token);
  }
  c.close(20);
  c.cleanup();
  c.advance(3000);
  assert.equal(c.workers.length, 6);
  assert.match(c.files.get(dir + 'stop-generation'), /^S[a-f0-9]{32}$/);
  assert.notEqual(c.files.get(dir + 'stop-generation'), token);
  assert(blocked(c));
});
test('triple Home closes the Home surface after relay cleanup before launching LG', () => {
  let reply;
  const c = controller({
    luna(uri, p, cb) {
      if (!uri.endsWith('/closeByAppId')) return;
      assert.equal(p.id, 'com.gathin.tvhome');
      reply = cb;
      return true;
    }
  });
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.foreground('test.window.music');
  c.close(27);
  assert.equal(reply, undefined);
  c.cleanup();
  assert(blocked(c));
  assert(!c.launches.includes('com.webos.app.home'));
  reply({ payload: { returnValue: true } });
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
  c.advance(300);
  assert.equal(c.exit, 27);
  assert(
    c.logs.some(
      (x) =>
        x.event === 'terminal-ui-requested' &&
        x.homeClosed === true &&
        x.lgLaunchAccepted === true
    )
  );
});
test('#1231: Stop can ask only its bound Home surface to dismiss after input cleanup', () => {
  const record =
    '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/presentation-handoff.json';
  for (const reason of [
    'emergency',
    'stop',
    'ordinary',
    'stale',
    'reset',
    'replacement',
    'cleanup',
    'unknown',
    'no grant',
    'write error'
  ]) {
    const c = controller({
      luna(uri, p, reply) {
        if (!uri.endsWith('/closeByAppId')) return;
        reply({ payload: { returnValue: false, errorText: 'private denial' } });
        return true;
      }
    });
    c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
    const grant =
      reason === 'no grant'
        ? null
        : c.ribbonContext(
            reason === 'ordinary' ? 'handoffSession' : 'presentationContext'
          );
    if (grant) assert.equal(grant.handoffSupported, true);
    c.advance(500);
    if (reason === 'stale') {
      c.foreground('first.app');
      c.foreground('other.app');
    }
    if (reason === 'reset') c.reset();
    if (reason === 'stop') c.command('stop');
    c.close(reason === 'stop' ? 22 : 27);
    assert(!c.files.has(record), 'no UI writes before input cleanup');
    if (reason === 'replacement') c.files.set(dir + 'controller.pid', '42');
    if (reason === 'unknown') c.files.delete(dir + 'controller.pid');
    if (reason === 'write error') {
      const store = c.files.set.bind(c.files);
      c.files.set = (path, value) => {
        if (path === record) throw Error('private denial');
        return store(path, value);
      };
    }
    c.cleanup(reason === 'cleanup' ? 1 : 0);
    const sent = ['emergency', 'stop', 'ordinary'].includes(reason);
    assert.equal(c.files.has(record), sent, reason);
    if (sent)
      assert.deepEqual(JSON.parse(c.files.get(record)), {
        session: grant.session,
        generation: grant.generation,
        observedAt: 1501 // 500 ms after startup plus the cleanup dispatch turn.
      });
    assert(blocked(c));
    if (reason !== 'cleanup') {
      assert.equal(c.launches.at(-1), 'com.webos.app.home');
      const observed = c.logs.find((r) => r.event === 'terminal-ui-requested');
      assert.equal(observed.handoffRequested, sent);
      assert.equal(
        observed.homeClosed,
        false,
        'publishing a handoff cannot prove overlay closure'
      );
    }
    assert(!JSON.stringify(c.logs).includes('private denial'));
    if (grant) assert(!JSON.stringify(c.logs).includes(grant.session));
    c.advance(300);
    assert.equal(c.exit, reason === 'stop' ? 0 : 27);
  }
});

test('#1231: late normal close replies cannot settle the Developer Mode request', () => {
  const callbacks = [];
  const c = controller({
    luna(uri, payload, callback) {
      if (!uri.endsWith('/closeByAppId')) return;
      callbacks.push(callback);
      return true;
    }
  });
  c.close(27);
  c.cleanup();
  c.advance(500);
  callbacks[0]({ payload: { returnValue: false } });
  callbacks[0]({ payload: { returnValue: true } });
  c.advance(2499);
  assert.equal(c.launches.includes('com.webos.app.home'), false);
  c.advance(1);
  callbacks[1]({ payload: { returnValue: true } });
  assert.equal(
    c.launches.filter((id) => id === 'com.webos.app.home').length,
    1
  );
  const failure = c.logs.find((r) => r.event === 'presentation-close-failed');
  assert.equal(failure.normal, 'refused');
  assert.equal(failure.developer, 'timeout');
  assert.equal(failure.elapsedMs, 3000);
  assert.equal(
    c.logs.find((r) => r.event === 'terminal-ui-requested').homeClosed,
    false
  );
});
test('Stop can release a Developer Mode Home after ordinary close is refused', () => {
  const calls = [];
  const c = controller({
    luna(uri, p, cb) {
      if (!uri.endsWith('/closeByAppId')) return;
      calls.push([uri, p.id]);
      cb({ payload: { returnValue: uri.endsWith('/dev/closeByAppId') } });
      return true;
    }
  });
  c.close(27);
  c.cleanup();
  const base = 'luna://com.webos.applicationManager/';
  assert.deepEqual(calls, [
    [base + 'closeByAppId', 'com.gathin.tvhome'],
    [base + 'dev/closeByAppId', 'com.gathin.tvhome']
  ]);
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
  assert(blocked(c));
});
test('ordinary CARD Home does not wait for overlay foreground context', () => {
  let queries = 0;
  const c = controller({ foreground: () => queries++ }),
    before = c.launches.length;
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(
    queries,
    0,
    'CARD presentation does not depend on SSAP underlay context'
  );
  assert.equal(c.launches.length, before + 1);
  assert.equal(c.launches.at(-1), 'com.gathin.tvhome');
});
test('standby leaves Home resident until emergency Stop', () => {
  let closes = 0;
  const c = controller({
    luna: (uri) => {
      if (uri.endsWith('/closeByAppId')) closes++;
    }
  });
  c.foreground('com.gathin.tvhome');
  c.foreground('com.webos.app.hdmi3');
  c.reset();
  c.power({ onOff: 'off', state: 'Suspend' });
  assert.equal(
    closes,
    0,
    'the platform owns CARD background/standby visibility'
  );
  c.close(27);
  c.cleanup();
  assert.equal(closes, 1, 'Stop releases the Home surface');
  c.advance(300);
  assert.equal(c.exit, 27);
});
test('emergency waits for relay cleanup and LG acknowledgement before exiting', () => {
  let lg;
  const c = controller({
    luna: (uri, p, cb) => {
      if (uri.endsWith('/launch') && p.id === 'com.webos.app.home') {
        lg = cb;
        return true;
      }
    }
  });
  c.close(27);
  assert(
    !c.launches.includes('com.webos.app.home'),
    'LG must wait for input cleanup'
  );
  c.cleanup();
  assert(blocked(c));
  assert.equal(c.exit, undefined, 'pending LG request must settle');
  lg({ payload: { returnValue: true } });
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
  c.advance(300);
  assert.equal(c.exit, 27);
  assert.equal(c.workers.length, 1);
});
for (const tag of ['triple-home', 'sync-dropped']) {
  test(
    'release detail preserves the terminal fence and cleanup for ' + tag,
    () => {
      const c = controller(),
        w = c.workers[0],
        before = c.launches.length;
      assert.equal(w.env.CYTV_RELAY_RELEASE_V1, '1');
      w.stdout.emit('data', Buffer.from('EXIT 27 ' + tag + '\nHOME\nREADY\n'));
      assert.equal(c.launches.length, before);
      c.close(27, null, w, null);
      assert.equal(c.logs.find((x) => x.event === 'worker-exit').release, tag);
      assert.equal(c.launches.length, before);
      c.cleanup();
      assert(blocked(c));
      assert.equal(c.launches.at(-1), 'com.webos.app.home');
      assert.equal(c.workers.length, 1);
    }
  );
}
test('a mismatched worker exit cannot inherit a release category', () => {
  const c = controller();
  c.close(31, null, c.workers[0], '27 sync-dropped');
  assert.equal(
    c.logs.find((x) => x.event === 'worker-exit').release,
    undefined
  );
});
test('terminal EXIT fences buffered Home before worker close', () => {
  const c = controller(),
    w = c.workers[0],
    before = c.launches.length;
  w.stdout.emit('data', Buffer.from('EXIT 27\nHOME\nREADY\n'));
  w.stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(
    c.launches.length,
    before,
    'terminal relay output cannot launch another owned Home'
  );
});
test('terminal EXIT fences a legacy presentation RPC reply arriving before worker close', () => {
  let reply;
  const c = controller({ foreground: (done) => (reply = done) }),
    w = c.workers[0];
  const channel =
    '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/';
  c.files.set(
    channel + 'home-request.json',
    JSON.stringify({
      id: 'a'.repeat(32),
      expires: 6000,
      method: 'presentationContext'
    })
  );
  c.advance(400);
  const count = c.launches.length;
  w.stdout.emit('data', Buffer.from('EXIT 27\n'));
  reply('com.webos.app.hdmi3');
  assert.equal(
    c.launches.length,
    count,
    'a legacy context query cannot launch after terminal EXIT'
  );
  assert(
    !c.files.has(channel + 'home-response.json'),
    'terminal context reply cannot escape'
  );
});
test('late CARD launch acknowledgement after a foreground change does not close Home', () => {
  let held,
    hold = false,
    closes = 0;
  const c = controller({
    luna: (uri, p, cb) => {
      if (hold && uri.endsWith('/launch') && p.id === 'com.gathin.tvhome') {
        held = cb;
        return true;
      }
      if (uri.endsWith('/closeByAppId')) closes++;
    }
  });
  hold = true;
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.foreground('com.gathin.tvhome');
  c.foreground('com.webos.app.hdmi3');
  held({ payload: { returnValue: true } });
  assert.equal(closes, 0);
  assert.equal(c.exit, undefined);
});
test('emergency drains an in-flight Home launch before normally activating LG', () => {
  let held,
    hold = false;
  const calls = [];
  const c = controller({
    luna: (uri, p, cb) => {
      if (uri.endsWith('/launch')) calls.push(p.id);
      if (uri.endsWith('/closeByAppId')) calls.push('close');
      if (hold && uri.endsWith('/launch') && p.id === 'com.gathin.tvhome') {
        held = cb;
        return true;
      }
    }
  });
  hold = true;
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.close(27);
  c.cleanup();
  assert.equal(c.exit, undefined);
  assert(!c.launches.includes('com.webos.app.home'));
  held({ payload: { returnValue: true } });
  c.advance(50);
  assert.equal(calls.at(-1), 'com.webos.app.home');
  assert.deepEqual(calls.slice(-2), ['close', 'com.webos.app.home']);
  c.advance(300);
  assert.equal(c.exit, 27);
});
test('Stop drains an initial Home launch before any relay exists', () => {
  let held;
  const order = [];
  const c = controller({
    deferStart: true,
    luna: (uri, p, cb) => {
      if (uri.endsWith('/launch') && p.id === 'com.gathin.tvhome') {
        held = cb;
        return true;
      }
      if (uri.endsWith('/closeByAppId')) order.push('close');
      if (uri.endsWith('/launch') && p.id === 'com.webos.app.home')
        order.push('LG');
    }
  });
  c.advance(0);
  c.command('stop');
  c.advance(400);
  assert.equal(c.exit, undefined);
  assert.deepEqual(order, [], 'close/LG must not race initial launch');
  held({ payload: { returnValue: true } });
  c.advance(50);
  assert.deepEqual(order, ['close', 'LG']);
  c.advance(300);
  assert.equal(c.exit, 0);
  assert.equal(c.workers.length, 0);
  assert(blocked(c));
});
for (const reply of [false, null, 'timeout'])
  test(
    'emergency still launches LG after unconfirmed overlay close ' + reply,
    () => {
      let closes = 0;
      const c = controller({
        luna: (uri, p, cb) => {
          if (uri.endsWith('/closeByAppId')) {
            closes++;
            if (reply !== 'timeout')
              cb({ payload: reply === null ? {} : { returnValue: reply } });
            return true;
          }
        }
      });
      c.close(27);
      c.cleanup();
      c.advance(10000);
      assert.equal(c.exit, 27);
      assert(blocked(c));
      assert.equal(closes, reply === false ? 2 : 1);
      const failure = c.logs.find(
        (x) => x.event === 'presentation-close-failed'
      );
      assert.equal(
        failure.normal,
        reply === false ? 'refused' : reply === null ? 'invalid' : 'timeout'
      );
      assert.equal(failure.developer, reply === false ? 'refused' : 'untried');
      assert.equal(failure.elapsedMs, reply === 'timeout' ? 3000 : 0);
      assert(!c.logs.some((x) => x.event === 'terminal-ui-failed'));
      assert(c.launches.includes('com.webos.app.home'));
      assert(
        c.logs.some(
          (x) => x.event === 'terminal-ui-requested' && x.homeClosed === false
        )
      );
    }
  );
test('timed-out Home launch cannot race a final LG launch or replay after a late reply', () => {
  let late,
    hold = false;
  const c = controller({
    luna: (uri, p, cb) => {
      if (hold && uri.endsWith('/launch') && p.id === 'com.gathin.tvhome') {
        late = cb;
        return true;
      }
    }
  });
  hold = true;
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.close(27);
  c.cleanup();
  c.advance(10000);
  assert.equal(c.exit, 27);
  assert(!c.launches.includes('com.webos.app.home'));
  const count = c.launches.length;
  late({ payload: { returnValue: true } });
  c.advance(1000);
  assert.equal(c.launches.length, count);
  assert(c.logs.some((x) => x.event === 'terminal-ui-failed'));
  assert(blocked(c));
});
test('a later accepted Home launch does not erase an older unresolved SAM request', () => {
  let hold = false,
    late;
  const c = controller({
    luna: (uri, p, cb) => {
      if (hold && uri.endsWith('/launch') && p.id === 'com.gathin.tvhome') {
        hold = false;
        late = cb;
        return true;
      }
    }
  });
  hold = true;
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.advance(3000);
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.close(27);
  c.cleanup();
  c.advance(10000);
  assert.equal(c.exit, 27);
  assert(
    !c.launches.includes('com.webos.app.home'),
    'an earlier unknown SAM outcome remains a terminal race'
  );
  const count = c.launches.length;
  late({ payload: { returnValue: true } });
  assert.equal(c.launches.length, count);
  assert(blocked(c));
});
test('explicit Stop waits for LG acknowledgement with the latch retained', () => {
  let lg;
  const c = controller({
    luna: (uri, p, cb) => {
      if (uri.endsWith('/launch') && p.id === 'com.webos.app.home') {
        lg = cb;
        return true;
      }
    }
  });
  c.command('stop');
  c.advance(400);
  c.close(0);
  c.cleanup();
  assert.equal(c.exit, undefined);
  assert(blocked(c));
  lg({ payload: { returnValue: true } });
  c.advance(300);
  assert.equal(c.exit, 0);
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
});
test('explicit Stop launches the observed Full Home and keeps the latch', () => {
  const c = controller();
  c.foreground('com.webos.app.fullhome');
  c.command('stop');
  c.advance(400);
  c.close(0);
  c.cleanup();
  c.advance(300);
  assert.equal(c.exit, 0);
  assert(blocked(c));
  assert.equal(c.launches.at(-1), 'com.webos.app.fullhome');
});
test('relay Stop code 22 cleans input and closes Home before LG activation', () => {
  let closes = 0;
  const c = controller({
    luna: (uri) => {
      if (uri.endsWith('/closeByAppId')) closes++;
    }
  });
  c.close(22);
  assert(!c.launches.includes('com.webos.app.home'));
  c.cleanup();
  c.advance(300);
  assert.equal(c.exit, 0);
  assert(blocked(c));
  assert.equal(closes, 1);
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
});
for (const reply of [false, null, 'timeout'])
  test(
    'terminal LG launch ' +
      reply +
      ' is bounded without claiming accepted restoration',
    () => {
      const c = controller({
        luna: (uri, p, cb) => {
          if (uri.endsWith('/launch') && p.id === 'com.webos.app.home') {
            if (reply !== 'timeout')
              cb({ payload: reply === null ? {} : { returnValue: reply } });
            return true;
          }
        }
      });
      c.close(27);
      c.cleanup();
      c.advance(10000);
      assert.equal(c.exit, 27);
      assert(blocked(c));
      assert(c.logs.some((x) => x.event === 'terminal-ui-failed'));
      assert(!c.logs.some((x) => x.event === 'terminal-ui-requested'));
    }
  );
test('cleanup failure during emergency never restarts input and remains recorded', () => {
  const c = controller();
  c.close(27);
  c.cleanup(11);
  c.advance(10000);
  assert.equal(c.exit, 27);
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
  assert(c.logs.some((x) => x.event === 'cleanup' && x.code === 11));
  assert(!c.launches.includes('com.webos.app.home'));
  assert(!c.logs.some((x) => x.event === 'terminal-ui-requested'));
  assert(
    c.logs.some(
      (x) =>
        x.event === 'terminal-ui-failed' && x.reason === 'input-cleanup-failed'
    )
  );
});
test('#1167: a queued watchdog exit leaves the close callback before cleanup', () => {
  const c = controller({
    automatic: false,
    blocked: true,
    explicitStart: true,
    retainedGeneration: 'S' + '1'.repeat(32),
    deferStart: true
  });
  c.advance(1000);
  c.workers[0].stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
  c.emitClose(20);
  assert.equal(c.cleanups.length, 0, 'nested spawn can abort on TV Node 8.12');
  assert(c.files.has(dir + 'watchdog'));
  c.advance(1);
  assert.equal(c.cleanups.length, 1);
  assert.equal(c.workers.length, 1);
  c.cleanup();
  c.advance(1500);
  assert.equal(c.workers.length, 2);
  c.workers[1].stdout.emit('data', Buffer.from('READY\nHOME\n'));
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  assert(!blocked(c));
});

test('#1167: a stalled loop cannot start cleanup after its deadline', () => {
  const c = controller();
  c.emitClose(20);
  c.stall(2500);
  c.advance(5000);
  assert.equal(c.cleanups.length, 0);
  assert.equal(c.workers.length, 1);
  assert(blocked(c));
  assert.equal(c.exit, 11);
});

test('#1167: deferred dispatch counts toward the cleanup time limit', () => {
  const c = controller();
  c.emitClose(20);
  c.advance(2499);
  assert.deepEqual(c.cleanups[0].kills, []);
  c.advance(1);
  assert.deepEqual(c.cleanups[0].kills, ['SIGKILL']);
  assert(blocked(c));
  c.cleanup();
  c.advance(1500);
  assert.equal(c.workers.length, 1, 'a late close cannot recover input');
});

test('#1167: a pending cleanup still releases input if Stop arrives before dispatch', () => {
  const c = controller();
  c.emitClose(20);
  c.command('stop');
  c.advance(1);
  assert.equal(c.cleanups.length, 1);
  c.cleanup();
  c.advance(3000);
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});

test('watchdog timeout cleans input, waits, restarts and routes Home without clearing an emergency latch', () => {
  const c = controller(),
    old = c.workers[0];
  c.power({ state: 'Suspend' });
  c.close();
  assert.equal(c.exit, undefined);
  assert(!blocked(c));
  assert.equal(c.workers.length, 1);
  c.advance(2000);
  assert.equal(c.workers.length, 1, 'wait for cleanup');
  c.cleanup();
  c.advance(1499);
  assert.equal(c.workers.length, 1);
  c.advance(1);
  assert.equal(c.workers.length, 2);
  assert(c.files.has(dir + 'watchdog'), 'latch stays until READY');
  const w = c.workers[1];
  w.stdout.emit('data', Buffer.from('READY\n'));
  assert(!c.files.has(dir + 'watchdog'));
  assert(w.writes.includes('E'));
  const n = c.launches.length;
  old.stdout.emit('data', Buffer.from('HOME\n'));
  old.emit('close', 20, null);
  assert.equal(c.launches.length, n, 'late events from old relay ignored');
  w.stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(c.launches.at(-1), 'com.gathin.tvhome');
});
test('a recovered relay can reach READY after the reported 2.5–2.6 s startup', () => {
  for (const startupMs of [2500, 2600]) {
    const c = controller();
    c.advance(100); // Put a watchdog tick at the 2.6 s boundary.
    c.advance(3600);
    c.close(20);
    c.advance(1400);
    c.advance(400); // Cleanup completion is separate from its log entry.
    c.cleanup();
    c.advance(1500);
    const w = c.workers[1];
    w.ack = false;
    c.advance(startupMs);
    assert.deepEqual(w.kills, []);
    w.stdout.emit('data', Buffer.from('READY\n'));
    assert(!c.files.has(dir + 'watchdog'), 'live READY clears the old latch');
    const launches = c.launches.length;
    w.stdout.emit('data', Buffer.from('HOME\n'));
    assert.equal(c.launches.length, launches + 1);
    c.advance(2400);
    assert.deepEqual(w.kills, []);
    c.advance(500);
    assert.deepEqual(
      w.kills,
      ['SIGKILL'],
      'the 2.5 s heartbeat watchdog resumes'
    );
  }
});

test('recovered relay gets its readiness window after synchronous spawn', () => {
  const c = controller({ recoverySpawnMs: 1600 });
  c.power({ state: 'Suspend' });
  c.close(20);
  c.cleanup();
  c.advance(1500);
  const w = c.workers[1];
  w.ack = false;
  c.advance(6900);
  w.stdout.emit('data', Buffer.from('DEVICE /dev/input/event1 LGE RCU\n'));
  assert.deepEqual(w.kills, []);
  assert(c.files.has(dir + 'watchdog'));
  w.stdout.emit('data', Buffer.from('READY\n'));
  assert(!c.files.has(dir + 'watchdog'));
  c.advance(2800);
  assert.deepEqual(w.kills, ['SIGKILL']);
});

test('late device discovery followed by a destination keystate failure is terminal', () => {
  const c = controller();
  c.close(20);
  c.cleanup();
  c.advance(1500);
  c.advance(6900);
  c.workers[1].stdout.emit(
    'data',
    Buffer.from('DEVICE /dev/input/event1 LGE RCU\n')
  );
  c.close(15);
  c.advance(600000);
  assert.equal(c.exit, 15);
  assert(c.files.has(dir + 'watchdog'));
  assert.equal(c.workers.length, 2);
});

test('startup without READY is bounded even when the relay answers heartbeats', () => {
  const c = controller({ automatic: false, deferStart: true });
  c.advance(1000);
  const w = c.workers[0];
  c.advance(7999);
  assert.deepEqual(w.kills, []);
  c.advance(400);
  assert.deepEqual(w.kills, ['SIGKILL']);
  assert(c.logs.some((event) => event.event === 'worker-startup-timeout'));
  assert(c.files.has(dir + 'watchdog'));
});

test('Stop during cleanup cancels recovery and latches stop', () => {
  const c = controller();
  c.close();
  c.command('stop');
  c.advance(400);
  c.cleanup();
  c.advance(3000);
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
  assert.notEqual(c.exit, undefined);
});
test('Stop just before retry is read before spawning, even between polling ticks', () => {
  const c = controller();
  c.close();
  c.cleanup();
  c.advance(1400);
  c.command('stop');
  c.advance(100);
  assert.equal(c.workers.length, 1);
  assert(blocked(c));
});
test('Stop before the initial launch cancels startup', () => {
  const c = controller({ automatic: false, deferStart: true });
  c.command('stop');
  c.advance(3000);
  assert.equal(c.workers.length, 0);
  assert(blocked(c));
});
test('only five watchdog recoveries are allowed per ten minutes', () => {
  const c = controller();
  for (let i = 0; i < 5; i++) {
    c.close();
    c.cleanup();
    c.advance(1500);
    c.workers.at(-1).stdout.emit('data', Buffer.from('READY\n'));
  }
  c.close();
  if (c.cleanups.length > 5) c.cleanup();
  c.advance(3000);
  assert.equal(c.workers.length, 6);
  assert(blocked(c));
  assert.notEqual(c.exit, undefined);
});
test('old recoveries expire from the rolling window', () => {
  const c = controller();
  for (let i = 0; i < 5; i++) {
    c.close();
    c.cleanup();
    c.advance(1500);
    c.workers.at(-1).stdout.emit('data', Buffer.from('READY\n'));
  }
  c.advance(600000);
  c.close();
  c.cleanup();
  c.advance(1500);
  assert.equal(c.workers.length, 7);
  assert(!blocked(c));
});
test('watchdog SIGKILL is retried only after the actual child closes', () => {
  const c = controller(),
    w = c.workers[0];
  w.ack = false;
  c.advance(2800);
  assert.deepEqual(w.kills, ['SIGKILL']);
  assert(c.files.has(dir + 'watchdog'));
  w.emit('exit', null, 'SIGKILL');
  c.advance(800);
  assert.equal(c.cleanups.length, 0);
  w.emit('close', null, 'SIGKILL');
  c.advance(1);
  c.cleanup();
  c.advance(1500);
  assert.equal(c.workers.length, 2);
});
test('Stop waits for a pending Ribbon close before the final LG launch', () => {
  let finishClose;
  const c = controller({
    luna(uri, args, callback) {
      if (
        uri.endsWith('/closeByAppId') &&
        args.id === 'com.gathin.tvhome.ribbon'
      ) {
        finishClose = callback;
        return true;
      }
    }
  });
  assert.match(c.ribbonContext().session, /^[a-f0-9]{32}$/);
  c.command('stop');
  c.close(27);
  c.cleanup();
  assert.equal(typeof finishClose, 'function');
  c.advance(200);
  assert.equal(c.exit, undefined);
  assert.ok(!c.launches.includes('com.webos.app.home'));
  finishClose({ payload: { returnValue: true } });
  c.advance(400);
  assert.ok(c.launches.includes('com.webos.app.home'));
  assert.equal(c.exit, 27);
});
for (const outcome of ['refusal', 'timeout']) {
  test(
    'Ribbon close ' + outcome + ' retains Stop and records unverified close',
    () => {
      const closes = [];
      const c = controller({
        luna(uri, args, callback) {
          if (
            uri.endsWith('/closeByAppId') &&
            args.id === 'com.gathin.tvhome.ribbon'
          ) {
            closes.push(uri);
            if (outcome === 'refusal')
              callback({ payload: { returnValue: false } });
            return true;
          }
        }
      });
      assert.match(c.ribbonContext().session, /^[a-f0-9]{32}$/);
      c.command('stop');
      c.close(27);
      c.cleanup();
      c.advance(5000);
      assert.ok(blocked(c));
      assert.ok(!c.ribbonContext()?.session);
      assert.equal(closes.length, outcome === 'refusal' ? 2 : 1);
      assert.ok(
        c.logs.some(
          (entry) => entry.event === 'ribbon-overlay-close-unverified'
        )
      );
      assert.equal(c.exit, 27);
    }
  );
}
for (const reason of ['stop', 'watchdog']) {
  test(
    reason + ' retires the issued Ribbon session and closes the owned surfaces',
    () => {
      const closes = [];
      const c = controller({
        luna(uri, args) {
          if (uri.endsWith('/closeByAppId')) closes.push(args.id);
        }
      });
      assert.match(c.ribbonContext().session, /^[a-f0-9]{32}$/);
      if (reason === 'stop') {
        c.command('stop');
        c.close(27);
        c.cleanup();
      } else {
        c.workers[0].ack = false;
        c.advance(2800);
      }
      assert.deepEqual(
        closes,
        reason === 'stop'
          ? ['com.gathin.tvhome.ribbon', 'com.gathin.tvhome']
          : ['com.gathin.tvhome.ribbon']
      );
      assert.ok(!c.ribbonContext()?.session);
    }
  );
}
for (const [code, signal] of [
  [0, null],
  [23, null],
  [24, null],
  [27, null],
  [28, null],
  [30, null],
  [31, null],
  [null, 'SIGTERM'],
  [null, 'SIGKILL']
])
  test('non-watchdog exit ' + code + '/' + signal + ' remains blocked', () => {
    const c = controller();
    c.close(code, signal);
    if (c.cleanups.length) c.cleanup();
    c.advance(3000);
    assert(blocked(c));
    assert.equal(c.workers.length, 1);
  });
test('triple Home wins a race with a watchdog kill', () => {
  const c = controller();
  c.workers[0].ack = false;
  c.advance(2800);
  c.files.set(dir + 'blocked', 'stopped');
  c.close(27);
  if (c.cleanups.length) c.cleanup();
  c.advance(3000);
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});
test('a terminal EXIT 27 survives signaled close and awaits cleanup, owned launch and LG', () => {
  let owned,
    lg,
    hold = false;
  const c = controller({
      luna: (uri, p, cb) => {
        if (hold && uri.endsWith('/launch') && p.id === 'com.gathin.tvhome') {
          owned = cb;
          return true;
        }
        if (uri.endsWith('/launch') && p.id === 'com.webos.app.home') {
          lg = cb;
          return true;
        }
      }
    }),
    w = c.workers[0];
  hold = true;
  w.stdout.emit('data', Buffer.from('HOME\n'));
  w.ack = false;
  w.stdout.emit('data', Buffer.from('EXIT 27\n'));
  c.advance(2800);
  assert.deepEqual(w.kills, []);
  c.close(null, 'SIGKILL', w, null);
  assert.equal(c.cleanups.length, 1, 'signal still requires relay cleanup');
  assert.equal(c.exit, undefined);
  c.cleanup();
  assert.equal(
    c.exit,
    undefined,
    'signaled exit cannot skip owned launch acknowledgement'
  );
  assert(!c.launches.includes('com.webos.app.home'));
  owned({ payload: { returnValue: true } });
  c.advance(50);
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
  assert.equal(c.exit, undefined, 'LG request also must settle');
  lg({ payload: { returnValue: true } });
  c.advance(300);
  assert.equal(c.exit, 27);
  assert(
    c.logs.some(
      (x) =>
        x.event === 'worker-exit' && x.code === null && x.signal === 'SIGKILL'
    ),
    'actual OS outcome remains diagnostic evidence'
  );
  assert.equal(c.workers.length, 1);
  assert(blocked(c));
});
for (const cleanupCode of [0, 11])
  test(
    'reported emergency with signaled close and cleanup ' +
      cleanupCode +
      ' remains bounded on pending slow owned launch',
    () => {
      let hold = false;
      const c = controller({
        luna: (uri, p) =>
          hold && uri.endsWith('/launch') && p.id === 'com.gathin.tvhome'
      });
      hold = true;
      c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
      c.close(null, 'SIGKILL', c.workers[0], 27);
      c.cleanup(cleanupCode);
      assert.equal(c.exit, undefined);
      c.advance(10000);
      assert.equal(c.exit, 27);
      assert(blocked(c));
      assert.equal(c.workers.length, 1);
      assert(!c.launches.includes('com.webos.app.home'));
      assert(!c.logs.some((x) => x.event === 'terminal-ui-requested'));
      assert(
        c.logs.some(
          (x) =>
            x.event === 'terminal-ui-failed' &&
            x.reason === 'home-launch-pending'
        )
      );
    }
  );
for (const exitCode of [0, 20, 25])
  test(
    'reported emergency retains its latch when OS exit code becomes ' +
      exitCode,
    () => {
      const c = controller();
      c.close(exitCode, null, c.workers[0], 27);
      assert(
        blocked(c),
        'reported emergency must stay blocked independently of OS code'
      );
      c.cleanup();
      c.advance(10000);
      assert.equal(c.exit, 27);
      assert.equal(c.workers.length, 1);
      assert.equal(c.launches.at(-1), 'com.webos.app.home');
    }
  );
test('Stop racing with watchdog exit cannot recover', () => {
  const c = controller();
  c.command('stop');
  c.close();
  if (c.cleanups.length) c.cleanup();
  c.advance(3000);
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});
test('emergency marker during recovery is never removed', () => {
  const c = controller();
  c.close();
  c.cleanup();
  c.files.set(dir + 'blocked', 'stopped');
  c.advance(1500);
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});
for (const result of ['failure', 'error', 'timeout'])
  test(
    'cleanup ' + result + ' stops and blocks instead of grabbing input again',
    () => {
      const c = controller();
      c.close();
      assert(c.cleanups.length);
      if (result === 'failure') c.cleanup(11);
      if (result === 'error') c.cleanups[0].emit('error', Error('spawn'));
      c.advance(5000);
      assert(blocked(c));
      assert.equal(c.workers.length, 1);
      assert.notEqual(c.exit, undefined);
    }
  );
for (const latch of ['blocked', 'watchdog'])
  test(
    'automatic launch respects ' + latch + '; explicit manual launch clears it',
    () => {
      const c = controller({ [latch]: true });
      assert.equal(c.workers.length, 0);
      assert.equal(c.exit, 0);
      const m = controller({ [latch]: true, automatic: false });
      assert(!m.files.has(dir + latch));
      assert.equal(m.workers.length, 1);
    }
  );
test('disabled Home remains disabled after recovery', () => {
  const c = controller();
  c.files.set(
    dir + 'home-request.json',
    JSON.stringify({
      id: 'a'.repeat(32),
      method: 'setHomeControl',
      enabled: false,
      expires: 6000
    })
  );
  c.advance(400);
  c.close();
  c.cleanup();
  c.advance(1500);
  const w = c.workers.at(-1);
  w.stdout.emit('data', Buffer.from('READY\n'));
  assert(w.writes.includes('D'));
  const n = c.launches.length;
  w.stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(c.launches.length, n);
});
for (const phase of ['kill', 'exit'])
  test(
    'buffered READY/Home after ' +
      phase +
      ' cannot clear orphan latch or route Home',
    () => {
      const c = controller();
      c.close();
      c.cleanup();
      c.advance(1500);
      const w = c.workers.at(-1);
      w.ack = false;
      if (phase === 'kill') {
        c.advance(8400);
        assert.deepEqual(w.kills, ['SIGKILL']);
      } else w.emit('exit', 20, null);
      const n = c.launches.length;
      w.stdout.emit('data', Buffer.from('READY\nHOME\n'));
      assert(c.files.has(dir + 'watchdog'));
      assert.equal(c.launches.length, n);
      if (phase === 'exit') {
        c.advance(2800);
        assert.deepEqual(w.kills, [], 'exited child is never killed');
      }
    }
  );
test('Stop after killing a relay before READY still releases its potentially held keys', () => {
  const c = controller();
  c.close();
  c.cleanup();
  c.advance(1500);
  const w = c.workers.at(-1);
  w.ack = false;
  c.advance(8400);
  assert.deepEqual(w.kills, ['SIGKILL']);
  c.command('stop');
  c.close(null, 'SIGKILL', w, null);
  assert.equal(
    c.cleanups.length,
    2,
    'forced exit always needs cleanup, even without READY'
  );
  assert.equal(c.exit, undefined);
  c.cleanup();
  assert(blocked(c));
  assert.equal(c.workers.length, 2);
  assert.equal(c.launches.at(-1), 'com.webos.app.home');
  assert.equal(c.exit, undefined, 'accepted LG launch settles before exit');
  c.advance(300);
  assert.notEqual(c.exit, undefined);
});
test('exhausted retries still clean a killed replacement before READY', () => {
  const c = controller();
  for (let i = 0; i < 5; i++) {
    c.close();
    c.cleanup();
    c.advance(1500);
    if (i < 4) c.workers.at(-1).stdout.emit('data', Buffer.from('READY\n'));
  }
  const w = c.workers.at(-1);
  w.ack = false;
  c.advance(8400);
  assert.deepEqual(w.kills, ['SIGKILL']);
  c.close(null, 'SIGKILL', w, null);
  assert.equal(c.cleanups.length, 6);
  assert.equal(c.exit, undefined);
  c.cleanup();
  assert.equal(c.exit, 20);
  assert(blocked(c));
  assert.equal(c.workers.length, 6);
});

test('paired metadata channel coalesces reads, leaves Home independent and ignores replies after Stop', async () => {
  let resolve,
    reads = 0;
  const c = controller({
    inputQuery: (options) => {
      if (options.details) return Promise.resolve({ apps: [] });
      reads++;
      assert.deepEqual(JSON.parse(JSON.stringify(options)), {
        inputs: true,
        timeout: 3000
      });
      return new Promise((r) => (resolve = r));
    }
  });
  const own =
    '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/';
  const request = (id, method = 'inputStatus') =>
    c.files.set(
      own + 'input-request.json',
      JSON.stringify({ id: id.repeat(32), method, expires: 6000 })
    );
  request('a');
  c.advance(400);
  await new Promise((r) => setImmediate(r));
  request('b');
  c.advance(400);
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1, 'concurrent read requests share one paired socket');
  c.files.set(
    own + 'home-request.json',
    JSON.stringify({ id: 'd'.repeat(32), method: 'homeStatus', expires: 6000 })
  );
  c.advance(400);
  assert.equal(
    JSON.parse(c.files.get(own + 'home-response.json')).enabled,
    true,
    'Home settings must work while metadata is pending'
  );
  const n = c.launches.length;
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(c.launches.length, n + 1, 'metadata cannot block physical Home');
  resolve([{ appId: 'com.webos.app.hdmi3', connected: true }]);
  await new Promise((r) => setImmediate(r));
  assert.equal(
    JSON.parse(c.files.get(own + 'input-response.json')).devices[0].connected,
    true
  );
  assert.equal(
    JSON.parse(c.files.get(own + 'input-response.json')).id,
    'b'.repeat(32)
  );
  request('e', 'setHomeControl');
  c.advance(400);
  assert.equal(reads, 1, 'metadata channel cannot mutate Home');
  request('c');
  c.advance(400);
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 2, 'responses are not cached');
  const previous = c.files.get(own + 'input-response.json');
  c.command('stop');
  c.advance(400);
  assert(blocked(c));
  resolve([{ appId: 'com.webos.app.hdmi3', connected: false }]);
  await new Promise((r) => setImmediate(r));
  assert.equal(
    c.files.get(own + 'input-response.json'),
    previous,
    'late metadata cannot publish after Stop'
  );
  assert(blocked(c));
});
test('input read rejection returns a generic failure and releases the read slot', async () => {
  let reads = 0;
  const c = controller({
    inputQuery: (options) => {
      if (options.details) return Promise.resolve({ apps: [] });
      reads++;
      return Promise.reject(Error('PRIVATE pairing path'));
    }
  });
  for (const id of ['a', 'b']) {
    c.files.set(
      '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/input-request.json',
      JSON.stringify({
        id: id.repeat(32),
        method: 'inputStatus',
        expires: 6000
      })
    );
    c.advance(400);
    await new Promise((r) => setImmediate(r));
    const response = JSON.parse(
      c.files.get(
        '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/input-response.json'
      )
    );
    assert.equal(response.returnValue, false);
    assert(!JSON.stringify(response).includes('PRIVATE'));
  }
  assert.equal(reads, 2);
  assert(!blocked(c));
});

test('catalog broker reads through the unprivileged controller independently of inputs and Home', async () => {
  let resolve,
    reads = 0;
  const c = controller({
    inputQuery: (options) => {
      reads++;
      assert.deepEqual(JSON.parse(JSON.stringify(options)), {
        timeout: 3000,
        details: true
      });
      return new Promise((r) => (resolve = r));
    }
  });
  const own =
    '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/';
  function request(id, extra = {}) {
    c.files.set(
      own + 'catalog-request.json',
      JSON.stringify({
        id: id.repeat(32),
        method: 'listApps',
        expires: 6000,
        ...extra
      })
    );
    c.advance(400);
  }
  request('a');
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1);
  request('b');
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1, 'in-flight catalog reads coalesce');
  c.files.set(
    own + 'home-request.json',
    JSON.stringify({ id: 'd'.repeat(32), method: 'homeStatus', expires: 6000 })
  );
  c.advance(400);
  assert.equal(
    JSON.parse(c.files.get(own + 'home-response.json')).enabled,
    true
  );
  resolve({
    apps: [{ id: 'org.example', title: 'Example' }],
    installedIds: ['org.example']
  });
  await new Promise((r) => setImmediate(r));
  assert.equal(
    JSON.parse(c.files.get(own + 'catalog-response.json')).apps[0].id,
    'org.example'
  );
  assert.deepEqual(
    JSON.parse(c.files.get(own + 'catalog-response.json')).installedIds,
    ['org.example']
  );
  assert.equal(
    JSON.parse(c.files.get(own + 'catalog-response.json')).id,
    'b'.repeat(32)
  );
  request('c', { method: 'setHomeControl', enabled: false });
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1, 'catalog channel cannot mutate Home');
  request('e');
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 2);
  const previous = c.files.get(own + 'catalog-response.json');
  c.command('stop');
  c.advance(400);
  resolve([{ id: 'late', title: 'Late' }]);
  await new Promise((r) => setImmediate(r));
  assert.equal(c.files.get(own + 'catalog-response.json'), previous);
  assert(blocked(c));
});
test('catalog broker denial stays generic, releases its slot and never starts Helper', async () => {
  let reads = 0;
  const c = controller({
    inputQuery: () => {
      reads++;
      return Promise.reject(
        Error(reads === 1 ? 'inventory-denied' : 'PRIVATE key path')
      );
    }
  });
  const own =
    '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/';
  for (const id of ['a', 'b']) {
    c.files.set(
      own + 'catalog-request.json',
      JSON.stringify({ id: id.repeat(32), method: 'listApps', expires: 6000 })
    );
    c.advance(400);
    await new Promise((r) => setImmediate(r));
    const r = JSON.parse(c.files.get(own + 'catalog-response.json'));
    assert.equal(r.returnValue, false);
    assert(!JSON.stringify(r).includes('PRIVATE'));
  }
  assert.deepEqual(
    c.logs
      .filter((x) => x.event === 'app-catalog-unavailable')
      .map((x) => x.reason),
    ['inventory-denied', 'unknown']
  );
  assert.equal(reads, 2);
  assert.equal(c.workers.length, 1);
  assert(!blocked(c));
});

for (const terminal of ['EXIT 27\n', 'EXIT 30\n'])
  test(
    'catalog reply cannot escape terminal relay output ' + terminal.trim(),
    async () => {
      let resolve,
        reads = 0;
      const c = controller({
        inputQuery: () => {
          reads++;
          return new Promise((r) => (resolve = r));
        }
      });
      const own =
        '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/';
      c.files.set(
        own + 'catalog-request.json',
        JSON.stringify({
          id: 'a'.repeat(32),
          method: 'listApps',
          expires: 6000
        })
      );
      c.advance(400);
      await new Promise((r) => setImmediate(r));
      assert.equal(reads, 1);
      c.workers[0].stdout.emit('data', Buffer.from(terminal));
      resolve([{ id: 'late', title: 'Late' }]);
      await new Promise((r) => setImmediate(r));
      assert(!c.files.has(own + 'catalog-response.json'));
      c.files.set(
        own + 'catalog-request.json',
        JSON.stringify({
          id: 'b'.repeat(32),
          method: 'listApps',
          expires: 6000
        })
      );
      c.advance(400);
      await new Promise((r) => setImmediate(r));
      assert.equal(
        reads,
        1,
        'terminal relay must not begin another catalog query'
      );
    }
  );

for (const powerTiming of ['no hint', 'wake before loss', 'wake during loss']) {
  test('input recovery preserves live Home routing with ' + powerTiming, () => {
    const c = controller();
    const worker = c.workers[0];
    const send = (lines) => worker.stdout.emit('data', Buffer.from(lines));
    if (powerTiming !== 'no hint') c.power({ state: 'Suspend' });
    if (powerTiming === 'wake before loss') c.power({ state: 'Active' });
    c.launches.length = 0;
    send('IRHOME\nINPUT_WAIT\n');
    c.advance(65000);
    assert.equal(c.launches.length, 0, 'stale IR press cannot open Home');
    assert.equal(c.workers.length, 1);
    assert.equal(c.cleanups.length, 0);
    assert.equal(c.exit, undefined);
    assert(!blocked(c));
    assert.equal(c.files.has(dir + 'watchdog'), false);
    if (powerTiming === 'wake during loss') c.power({ state: 'Active' });
    send('READY\nHOME\n');
    assert.deepEqual(c.launches, ['com.gathin.tvhome']);
    assert.equal(c.workers.length, 1);
  });
}

test('preparing power off followed by input loss still restores Home on wake', () => {
  const c = controller({ foreground: (done) => done('com.webos.app.home') });
  const w = c.workers[0];
  c.power({ state: 'Prepare Power Off' });
  w.stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
  c.launches.length = 0;
  c.power({ state: 'Active' });
  w.stdout.emit('data', Buffer.from('READY\n'));
  c.advance(2000);
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
});

test('Home Off survives waiting and reacquisition on the same relay', () => {
  const c = controller();
  c.files.set(
    dir + 'home-request.json',
    JSON.stringify({
      id: 'a'.repeat(32),
      method: 'setHomeControl',
      enabled: false,
      expires: 6000
    })
  );
  c.advance(400);
  c.launches.length = 0;
  const w = c.workers[0];
  c.power({ state: 'Suspend' });
  w.stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
  c.power({ state: 'Active' });
  c.advance(1500);
  w.stdout.emit('data', Buffer.from('READY\nHOME\n'));
  c.advance(400);
  assert(w.writes.includes('D'));
  assert.equal(c.files.get(dir + 'home-control.json'), '{"enabled":false}');
  assert.equal(c.launches.length, 0);
  assert(!blocked(c));
});

for (const guard of ['stop', 'blocked', 'watchdog', 'generation']) {
  test('waiting relay observes ' + guard + ' before reacquiring input', () => {
    const c = controller({ retainedGeneration: 'I' + '1'.repeat(32) });
    const w = c.workers[0];
    w.stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
    if (guard === 'stop') c.command('stop');
    if (guard === 'generation')
      c.files.set(dir + 'stop-generation', 'S' + '2'.repeat(32));
    if (guard === 'blocked' || guard === 'watchdog')
      c.files.set(dir + guard, 'stopped');
    c.advance(400);
    assert(w.writes.includes('Q'));
    c.launches.length = 0;
    w.stdout.emit('data', Buffer.from('READY\nHOME\n'));
    assert.deepEqual(c.launches, []);
    c.close(29);
    assert.equal(c.workers.length, 1);
    assert.equal(
      c.cleanups.length,
      0,
      'waiting relay already released all input'
    );
  });
}

test('unresponsive relay still triggers watchdog during discovery', () => {
  const c = controller();
  const w = c.workers[0];
  w.stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
  w.ack = false;
  c.advance(3200);
  assert.deepEqual(w.kills, ['SIGKILL']);
  assert(c.files.has(dir + 'watchdog'));
});

test('ordinary cleanup failure remains blocked even during power-off', () => {
  const c = controller();
  c.power({ state: 'Prepare Power Off' });
  c.close(31);
  c.cleanup();
  assert(blocked(c));
});

test('mismatched relay exit logs safe original numeric facts before terminal cleanup', () => {
  const c = controller();
  c.close(99, null, c.workers[0], 20);
  const snapshot = c.logs.find((x) => x.event === 'contract-snapshot');
  const e = snapshot && { contract: snapshot.contract.events[0] };
  assert(e, 'unexpected lifecycle needs canonical diagnostic evidence');
  assert.equal(e.contract.actual.os_code, 99);
  assert.equal(e.contract.actual.reported_code, 20);
  c.cleanup();
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});
test('unknown power processing delays wake presentation and emits metadata only', () => {
  const c = controller();
  c.power({ state: 'Suspend' });
  c.launches.length = 0;
  c.power({
    state: 'Active',
    processing: 'private-processing-marker',
    onOff: 'on'
  });
  c.advance(2000);
  assert.deepEqual(c.launches, []);
  const snapshot = c.logs.find((x) => x.event === 'contract-snapshot');
  const e = snapshot && { contract: snapshot.contract.events[0] };
  assert(e, 'unknown firmware value needs safe metadata');
  assert.equal(e.contract.field, 'processing');
  assert.equal(e.contract.actual.type, 'string');
  assert.equal(e.contract.actual.length, 25);
  assert(!JSON.stringify(e).includes('private-processing-marker'));
});

test('known terminal relay faults retain numeric outcome and cleanup failure safely', () => {
  const c = controller();
  c.close(31, null, c.workers[0], 31);
  let snapshots = c.logs.filter((x) => x.event === 'contract-snapshot');
  let events = snapshots[snapshots.length - 1].contract.events;
  assert(
    events.some((e) => e.actual.os_code === 31 && e.actual.reported_code === 31)
  );
  c.cleanup(11);
  snapshots = c.logs.filter((x) => x.event === 'contract-snapshot');
  events = snapshots[snapshots.length - 1].contract.events;
  assert(
    events.some((e) => e.operation === 'cleanup' && e.actual.os_code === 11)
  );
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});
test('failed diagnostic emitter cannot prevent terminal input cleanup', () => {
  const c = controller();
  c.logs.push = function () {
    throw Error('PRIVATE');
  };
  c.close(31, null, c.workers[0], 31);
  c.cleanup();
  assert(blocked(c));
  assert.equal(c.workers.length, 1);
});

test('legacy boot activity upgrades without resetting its boot claim', () => {
  let schedule;
  let enables = 0;
  controller({
    tvNode: '8.12.0',
    luna(uri, params, respond) {
      if (uri.endsWith('/enable')) enables++;
      if (uri.endsWith('/create')) {
        schedule = params.activity.schedule;
        respond({ payload: { returnValue: true } });
        return true;
      }
    }
  });
  assert.equal(enables, 0);
  assert.equal(schedule && schedule.interval, '30s');
});

function modeledTV() {
  const sent = [];
  let socket;
  return {
    Socket: class extends E {
      constructor() {
        super();
        socket = this;
      }
      send(raw) {
        sent.push(JSON.parse(raw));
      }
      ping() {
        this.emit('pong');
      }
    },
    sent,
    reply(id, payload) {
      socket.emit('message', JSON.stringify({ type: 'response', id, payload }));
    },
    register() {
      socket.emit('open');
      assert.equal(sent[0].payload['client-key'], 'fixture');
      socket.emit('message', JSON.stringify({ type: 'registered' }));
    }
  };
}
const app = 'fixture.player',
  stock = 'com.webos.app.home',
  full = 'com.webos.app.fullhome';
const homeWindow = (id) => ({
  appId: id,
  windowType: '_WEBOS_WINDOW_TYPE_HOME'
});
const card = { appId: app, windowType: '_WEBOS_WINDOW_TYPE_CARD' };
const youtube = 'youtube.leanback.v4',
  cytv = 'com.gathin.tvhome',
  stockCard = { ...card, appId: stock },
  videoCard = { ...card, appId: youtube };

// Model the overlay dismissal sent when a CYTV tile launch succeeds.
function youtubeExit(dwell = 8000) {
  const tv = modeledTV();
  let generation;
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    appsConfig: JSON.stringify([youtube, 'another.player']),
    luna(uri, params) {
      if (params.params?.cytvHome)
        generation = params.params.cytvHome.generation;
    }
  });
  const input = (line) =>
    c.workers[0].stdout.emit('data', Buffer.from(line + '\n'));
  const fg = (appId) => tv.reply('foreground', { appId });
  const reads = () =>
    tv.sent.filter((m) => m.type === 'request' && m.payload.extraInfo);
  const back = (ms = 80) => {
    input('BACK_DOWN');
    c.advance(ms);
    input('BACK_UP');
  };
  tv.register();
  fg(stock);
  tv.reply(reads().at(-1).id, { foregroundAppInfo: [stockCard] });
  input('HOME');
  fg(cytv);
  assert.equal(
    c.homeRequest('presentationDismissed', { generation }).dismissed,
    true
  );
  fg(youtube);
  c.advance(dwell);
  assert.deepEqual(c.launches, [cytv]);
  return { c, tv, fg, input, back, reads };
}

for (const dwell of [323, 1000]) {
  test('direct Back over LG permits a new player exit after ' + dwell, () => {
    const tv = modeledTV();
    let generation;
    const c = controller({
      ssap: tv,
      automatic: false,
      explicitStart: true,
      appsConfig: JSON.stringify([app]),
      luna(uri, params) {
        if (params.params?.cytvHome)
          generation = params.params.cytvHome.generation;
      }
    });
    tv.register();
    const fg = (appId) => tv.reply('foreground', { appId });
    fg(stock);
    c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
    assert.equal(
      c.homeRequest('presentationDismissed', { generation, directBack: true })
        .dismissed,
      true
    );
    fg(stock);
    assert.deepEqual(c.launches, [cytv], 'no bounce');
    fg(app);
    c.advance(dwell);
    fg(stock);
    assert.deepEqual(c.launches, [cytv, cytv]);
  });
}

test('#1034: a new watched app can exit by short Back during overlay dismissal protection', () => {
  const { c, fg, back } = youtubeExit(1200);
  back();
  fg('');
  c.advance(200);
  fg(stock);
  fg(full);
  fg(cytv);
  c.advance(32000);
  assert.deepEqual(c.launches, [cytv, cytv]);
});

for (const dwell of [1200, 6920, 8000]) {
  test(
    '#1034: LG before Back release at ' + dwell + ' ms waits for a tap',
    () => {
      for (const change of [
        'tap',
        'hold',
        'different',
        'switch',
        'stop',
        'missing'
      ]) {
        const { c, fg, input } = youtubeExit(dwell);
        input('BACK_DOWN');
        c.advance(50);
        fg(stock);
        assert.deepEqual(c.launches, [cytv]);
        if (change === 'different') fg('another.player');
        if (change === 'switch') fg(full);
        if (change === 'stop') input('EXIT 27 triple-home');
        c.advance(change === 'hold' ? 800 : 50);
        if (change !== 'missing') input('BACK_UP');
        c.advance(32000);
        assert.deepEqual(
          c.launches,
          change === 'tap' || change === 'switch' ? [cytv, cytv] : [cytv],
          change
        );
      }
    }
  );
}

for (const window of [stockCard, homeWindow(full)]) {
  test(
    '#1034: a later short Back can confirm a missing exit to ' + window.appId,
    () => {
      const { c, tv, fg, back, reads } = youtubeExit();
      back();
      c.advance(400);
      const first = reads().at(-1);
      tv.reply(first.id, { foregroundAppInfo: [videoCard] });
      assert.deepEqual(c.launches, [cytv], 'in-app navigation');
      back();
      c.advance(400);
      const last = reads().at(-1);
      tv.reply(first.id, { foregroundAppInfo: [window] });
      assert.deepEqual(c.launches, [cytv], 'late reply to an earlier tap');
      tv.reply(last.id, { foregroundAppInfo: [window] });
      assert.deepEqual(c.launches, [cytv, cytv]);
      fg(window.appId);
      fg(stock);
      fg(cytv);
      c.advance(32000);
      assert.deepEqual(
        c.launches,
        [cytv, cytv],
        'late scalar and duplicate Home'
      );
    }
  );
}

test('#1034: no exit from an ambiguous, unrelated or non-primary window', () => {
  for (const payload of [
    { returnValue: false },
    { appId: stock },
    { appId: youtube, foregroundAppInfo: [stockCard] },
    { foregroundAppInfo: [videoCard, homeWindow(full)] },
    {
      foregroundAppInfo: [
        stockCard,
        {
          appId: 'click.cytv.overlay',
          windowType: '_WEBOS_WINDOW_TYPE_OVERLAY'
        }
      ]
    },
    ...[
      { hidden: true },
      { visible: false },
      { obscured: true },
      { displayId: 1 },
      { pip: true },
      { multiview: true },
      { viewType: 'mvpip' }
    ].map((flags) => ({ foregroundAppInfo: [{ ...stockCard, ...flags }] }))
  ]) {
    const { c, tv, back, reads } = youtubeExit();
    back();
    c.advance(400);
    assert.equal(reads().length, 2);
    tv.reply(reads().at(-1).id, payload);
    assert.deepEqual(c.launches, [cytv], JSON.stringify(payload));
  }
});

test('#1034: Back bursts settle once and silence never proves an exit', () => {
  const { c, back, reads } = youtubeExit();
  const before = reads().length;
  for (let i = 0; i < 6; i++) back();
  c.advance(32000);
  assert.equal(reads().length, before + 1);
  assert.deepEqual(c.launches, [cytv]);
});

test('#1034: a tile dismissal stays protected without a fresh tap in that app', () => {
  for (const action of ['silent', 'held', 'expired', 'visit']) {
    const { c, fg, back } = youtubeExit(1200);
    if (action === 'held') back(800);
    if (action === 'expired') {
      back();
      c.advance(2501);
    }
    if (action === 'visit') {
      c.homeRequest('openLGHome');
      fg(youtube);
      back();
    }
    fg(stock);
    c.advance(32000);
    assert.deepEqual(
      c.launches,
      action === 'visit' ? [cytv, stock] : [cytv],
      action
    );
  }
});

test('#1034: a delayed LG event cannot return after emergency release', () => {
  const { c, fg, input, back } = youtubeExit();
  back();
  input('EXIT 27 triple-home');
  fg(stock);
  c.advance(32000);
  assert.deepEqual(c.launches, [cytv]);
});

test('#1034: a Back begun in YouTube cannot exit the next app', () => {
  const { c, tv, fg, input, reads } = youtubeExit();
  input('BACK_DOWN');
  fg('another.player');
  input('BACK_UP');
  c.advance(400);
  tv.reply(reads().at(-1).id, { foregroundAppInfo: [homeWindow(full)] });
  assert.deepEqual(c.launches, [cytv]);
});

test('#1034: new input or foreground revokes a pending Back observation', () => {
  for (const change of [
    'hold',
    'app',
    'same',
    'empty',
    'off',
    'visit',
    'power',
    'stop',
    'expired'
  ]) {
    const { c, tv, fg, input, back, reads } = youtubeExit();
    back();
    c.advance(400);
    const probe = reads().at(-1);
    if (change === 'hold') input('BACK_DOWN');
    if (change === 'app') fg('another.player');
    if (change === 'same') fg(youtube);
    if (change === 'empty') fg('');
    if (change === 'off') c.homeRequest('setHomeControl', { enabled: false });
    if (change === 'visit') c.homeRequest('openLGHome');
    if (change === 'power') tv.reply('power', { state: 'Suspend' });
    if (change === 'stop') input('EXIT 27 triple-home');
    if (change === 'expired') c.advance(1100);
    tv.reply(probe.id, { foregroundAppInfo: [homeWindow(full)] });
    if (change === 'hold') {
      c.advance(900);
      input('BACK_UP');
      fg(full);
    }
    c.advance(32000);
    assert.deepEqual(
      c.launches,
      change === 'visit' ? [cytv, stock] : [cytv],
      change
    );
  }
});

test('a visible app in front of resident fullhome vetoes a stale LG wake retry', () => {
  const tv = modeledTV();
  const c = controller({ ssap: tv, automatic: false, explicitStart: true });
  tv.register();
  tv.reply('power', { state: 'Suspend' });
  tv.reply('foreground', { appId: 'com.webos.app.livetv' });
  tv.reply('power', { state: 'Active' });
  c.advance(400);
  tv.reply(tv.sent.at(-1).id, { appId: 'com.webos.app.livetv' });
  tv.reply('foreground', { appId: full });
  c.advance(5200);
  const probe = tv.sent.at(-1);
  assert.equal(probe.payload.extraInfo, true);
  tv.reply(probe.id, {
    appId: full,
    foregroundAppInfo: [homeWindow(full), card]
  });
  c.advance(30000);
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  assert.equal(tv.sent.at(-1), probe);
});
test('wake retry preserves the overlay over an LG card and recovers a later takeover', () => {
  const tv = modeledTV();
  const c = controller({ ssap: tv, automatic: false, explicitStart: true });
  const home = 'com.gathin.tvhome';
  const lgCard = { ...card, appId: stock };
  const overlay = {
    appId: 'click.cytv.overlay',
    windowType: '_WEBOS_WINDOW_TYPE_OVERLAY'
  };
  tv.register();
  tv.reply('power', { state: 'Active Standby' });
  tv.reply('foreground', { appId: 'com.webos.app.livetv' });
  tv.reply('power', { state: 'Active' });
  c.advance(400);
  tv.reply(tv.sent.at(-1).id, { appId: 'com.webos.app.livetv' });
  assert.deepEqual(c.launches, [home]);
  tv.reply('foreground', { appId: stock });
  c.advance(5200);
  const probe = tv.sent.at(-1);
  assert.equal(probe.payload.extraInfo, true);
  tv.reply(probe.id, { appId: stock, foregroundAppInfo: [lgCard, overlay] });
  c.advance(6000);
  assert.deepEqual(c.launches, [home], 'the wake launch succeeded');
  assert.equal(tv.sent.at(-1), probe, 'no polling after seeing the overlay');
  tv.reply('foreground', { appId: home });
  tv.reply('foreground', { appId: stock });
  c.advance(1800);
  assert.notEqual(tv.sent.at(-1), probe);
  tv.reply(tv.sent.at(-1).id, { appId: stock, foregroundAppInfo: [lgCard] });
  assert.deepEqual(c.launches, [home, home]);
});
for (const id of [stock, full]) {
  test('scalar watched exit to ' + id, () => {
    const tv = modeledTV();
    const c = controller({
      ssap: tv,
      automatic: false,
      explicitStart: true,
      appsConfig: JSON.stringify([app])
    });
    tv.register();
    tv.reply('foreground', { appId: app });
    tv.reply('foreground', { appId: id });
    tv.reply('foreground', { appId: id });
    assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  });
}
test('a Full Home transition completes the pending IR Home from an unwatched app', () => {
  const tv = modeledTV();
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    appsConfig: '["fixture.old"]'
  });
  tv.register();
  const probe = tv.sent.find(
    (m) => m.type === 'request' && m.payload.extraInfo
  );
  const resident = { foregroundAppInfo: [card, homeWindow(full)] };
  tv.reply(probe.id, resident);
  const stream = tv.sent.find(
    (m) => m.type === 'subscribe' && m.payload.extraInfo
  );
  tv.reply(stream.id, resident);
  c.workers[0].stdout.emit('data', Buffer.from('IRHOME\n'));
  c.advance(300);
  tv.reply(stream.id, { foregroundAppInfo: [homeWindow(full)] });
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  assert(c.logs.some((entry) => entry.event === 'ir-home-on-lg'));
});
test('a resident fullhome stays behind the CARD until the extended stream reports Home alone', () => {
  const tv = modeledTV();
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    appsConfig: JSON.stringify([app])
  });
  tv.register();
  const probe = tv.sent.find(
    (m) => m.type === 'request' && m.payload.extraInfo
  );
  assert.ok(probe);
  const resident = { foregroundAppInfo: [card, homeWindow(full)] };
  tv.reply(probe.id, resident);
  tv.reply(probe.id, resident);
  const streams = tv.sent.filter(
    (m) => m.type === 'subscribe' && m.payload.extraInfo
  );
  assert.equal(streams.length, 1);
  const stream = streams[0].id;
  tv.reply('foreground', { appId: app });
  tv.reply(stream, { foregroundAppInfo: [homeWindow(full)] });
  assert.deepEqual(c.launches, [], 'a new subscription starts with a snapshot');
  tv.reply(stream, resident);
  tv.reply(stream, { foregroundAppInfo: [card, card] });
  tv.reply(stream, { foregroundAppInfo: [homeWindow(full)] });
  assert.deepEqual(
    c.launches,
    [],
    'an ambiguous layout breaks the exit origin'
  );
  tv.reply(stream, resident);
  c.workers[0].stdout.emit('data', Buffer.from('BACK_DOWN\n'));
  c.advance(800);
  c.workers[0].stdout.emit('data', Buffer.from('BACK_UP\n'));
  tv.reply(stream, { foregroundAppInfo: [homeWindow(full)] });
  assert.deepEqual(c.launches, [], 'held Back intentionally stays on LG Home');
  tv.reply(stream, resident);
  tv.reply('foreground', { appId: stock });
  assert.deepEqual(c.launches, []);
  tv.reply(stream, { foregroundAppInfo: [homeWindow(full)] });
  tv.reply(stream, { foregroundAppInfo: [homeWindow(full)] });
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
});
for (const dwell of [323, 1000]) {
  test(
    'first Media Player Home before catalog availability at ' + dwell,
    () => {
      const tv = modeledTV();
      const c = controller({
        ssap: tv,
        automatic: false,
        explicitStart: true,
        appsConfig: '[]',
        inputQuery: () => new Promise(() => {})
      });
      tv.register();
      tv.reply('foreground', { appId: 'com.webos.app.mediadiscovery' });
      c.advance(dwell);
      tv.reply('foreground', { appId: stock });
      tv.reply('foreground', { appId: stock });
      assert.deepEqual(c.launches, [cytv]);
    }
  );
}

test('a valid stale saved list refreshes once and recognizes a later-installed player', async () => {
  const tv = modeledTV();
  let reads = 0;
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    appsConfig: '["fixture.old"]',
    inputQuery: () => {
      reads++;
      return Promise.resolve({ apps: [{ id: app }], installedIds: [app] });
    }
  });
  tv.register();
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 0, 'saved routing hints do not need a startup read');
  tv.reply('foreground', { appId: app });
  await new Promise((r) => setImmediate(r));
  assert.equal(reads, 1, 'a newly seen app can refresh the catalog');
  tv.reply('foreground', { appId: stock });
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  assert.equal(c.files.get(dir + 'apps.json'), '["fixture.old"]');
});

test('routing inventory does not fetch icons or discard saved input hints', async () => {
  const tv = modeledTV();
  const queries = [];
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    appsConfig: JSON.stringify([app]),
    inputQuery: (opts) => {
      queries.push(opts.details);
      return Promise.resolve({ apps: [], installedIds: [] });
    }
  });
  tv.register();
  tv.reply('foreground', { appId: 'fixture.unlisted' });
  await new Promise((resolve) => setImmediate(resolve));
  tv.reply('foreground', { appId: app });
  tv.reply('foreground', { appId: full });
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  assert.ok(queries.length);
  assert.ok(queries.every((details) => details !== true));
});

test('#1034: fullhome before a new app is confirmed still waits for Back release', async () => {
  for (const change of ['tap', 'hold', 'pending', 'switch']) {
    const tv = modeledTV();
    let confirm;
    const c = controller({
      ssap: tv,
      automatic: false,
      explicitStart: true,
      appsConfig: '["fixture.old"]',
      inputQuery: () => new Promise((resolve) => (confirm = resolve))
    });
    const key = (name) =>
      c.workers[0].stdout.emit('data', Buffer.from(name + '\n'));
    tv.register();
    tv.reply('foreground', { appId: app });
    await new Promise((r) => setImmediate(r));
    key('BACK_DOWN');
    tv.reply('foreground', { appId: full });
    if (change !== 'pending') confirm([{ id: app }]);
    await new Promise((r) => setImmediate(r));
    assert.deepEqual(c.launches, [], 'Back still down');
    if (change === 'switch') tv.reply('foreground', { appId: youtube });
    c.advance(change === 'hold' ? 800 : 50);
    key('BACK_UP');
    if (change === 'pending') confirm([{ id: app }]);
    await new Promise((r) => setImmediate(r));
    assert.deepEqual(
      c.launches,
      ['tap', 'pending'].includes(change) ? [cytv] : [],
      change
    );
  }
});

test('a fast Back can wait for positive catalog confirmation of a new app', async () => {
  const tv = modeledTV();
  let confirm;
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    appsConfig: '["fixture.old"]',
    inputQuery: () => new Promise((resolve) => (confirm = resolve))
  });
  tv.register();
  tv.reply('foreground', { appId: app });
  await new Promise((resolve) => setImmediate(resolve));
  c.workers[0].stdout.emit('data', Buffer.from('BACK_DOWN\nBACK_UP\n'));
  tv.reply('foreground', { appId: full });
  assert.deepEqual(c.launches, []);
  confirm([{ id: app }]);
  await new Promise((resolve) => setImmediate(resolve));
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
});

test('accepted IR launches with no visible Home report one bounded outcome', () => {
  for (const observation of ['none', 'context', 'visible', 'navigation']) {
    const replies = [];
    const c = controller({
      automatic: false,
      explicitStart: true,
      luna(uri, params, reply) {
        if (uri.endsWith('/launch') && params.id === 'com.gathin.tvhome') {
          replies.push(reply);
          return true;
        }
      }
    });
    c.foreground('com.webos.app.livetv');
    c.workers[0].stdout.emit('data', Buffer.from('IRHOME\n'));
    c.advance(1100);
    c.foreground('com.webos.app.home');
    c.advance(2000);
    replies[0]({ payload: { returnValue: true } });
    if (observation === 'context') c.ribbonContext();
    if (observation === 'visible') c.foreground('com.gathin.tvhome');
    if (observation === 'navigation') c.foreground('fixture.other');
    c.advance(4400);
    if (replies[1]) replies[1]({ payload: { returnValue: true } });
    c.advance(31300);
    const outcomes = c.logs.filter(
      ({ event }) => event === 'ir-home-unconfirmed'
    );
    if (observation === 'visible' || observation === 'navigation') {
      assert.equal(outcomes.length, 0);
      continue;
    }
    assert.equal(
      c.launches.length,
      2,
      'the existing bounded retry is unchanged'
    );
    assert.equal(outcomes.length, 1);
    assert.equal(outcomes[0].acceptedLaunches, 2);
    assert.equal(
      outcomes[0].presentationContextRequested,
      observation === 'context'
    );
    assert.equal(outcomes[0].surface, 'lg-home');
  }
});

// A stop must also turn off the power-on start. On some TVs the service cannot
// stat the Helper state directory (ENOENT), so its tick cannot see the Stop latch
// and would still launch a stopped Helper at every power-on.
const DISABLE = 'luna://com.local.nativehome.service/disable';
function stopRecorder(reply = 'now') {
  const calls = [];
  let pending = null;
  return {
    calls,
    answer() {
      pending({ payload: { returnValue: true } });
    },
    luna(uri, p, cb) {
      if (uri !== DISABLE) return;
      calls.push(uri);
      if (reply === 'now') cb({ payload: { returnValue: true } });
      else pending = cb;
      return true;
    }
  };
}
test('triple Home Stop also turns off the power-on start', () => {
  const r = stopRecorder();
  const c = controller({ luna: r.luna });
  c.close(22);
  c.cleanup();
  c.advance(300);
  assert.equal(c.exit, 0);
  assert(blocked(c));
  assert.equal(r.calls.length, 1);
  assert(c.logs.some((x) => x.event === 'boot-start-disabled' && x.result));
});
test('Stop waits up to 10 s for a cold service to turn off the power-on start', () => {
  const r = stopRecorder('never');
  const c = controller({ luna: r.luna });
  c.close(22);
  c.cleanup();
  c.advance(9500);
  assert.equal(c.exit, undefined, 'still waiting for the service');
  c.advance(600);
  assert.equal(c.exit, 0);
  assert(c.logs.some((x) => x.event === 'boot-start-disable-timeout'));
});
test('Stop exits as soon as a slow service confirms the power-on start is off', () => {
  const r = stopRecorder('later');
  const c = controller({ luna: r.luna });
  c.close(22);
  c.cleanup();
  c.advance(3000);
  assert.equal(c.exit, undefined);
  r.answer();
  c.advance(50);
  assert.equal(c.exit, 0);
});
test('a recovered watchdog exit keeps the power-on start', () => {
  const r = stopRecorder();
  const c = controller({ luna: r.luna });
  c.close();
  c.cleanup();
  c.advance(1500);
  c.workers.at(-1).stdout.emit('data', Buffer.from('READY\n'));
  assert.equal(c.workers.length, 2);
  assert.equal(r.calls.length, 0);
});
test('watchdog retry exhaustion turns off the power-on start', () => {
  const r = stopRecorder();
  const c = controller({ luna: r.luna });
  for (let i = 0; i < 5; i++) {
    c.close();
    c.cleanup();
    c.advance(1500);
    c.workers.at(-1).stdout.emit('data', Buffer.from('READY\n'));
  }
  c.close();
  if (c.cleanups.length > 5) c.cleanup();
  c.advance(3000);
  assert(blocked(c));
  assert.equal(r.calls.length, 1);
});
test('a controller crash turns off the power-on start before exiting', () => {
  const r = stopRecorder('later');
  const c = controller({ luna: r.luna });
  c.crash(Error('fixture'));
  assert(blocked(c));
  assert.equal(r.calls.length, 1);
  c.advance(3000);
  assert.equal(
    c.exit,
    undefined,
    'waits for the service after the 2.5 s relay grace'
  );
  r.answer();
  c.advance(10);
  assert.equal(c.exit, 2);
});

const outcomeFile =
  '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/presentation-outcome.json';
function recordedHomePress() {
  const tv = modeledTV();
  let hint;
  const c = controller({
    ssap: tv,
    automatic: false,
    explicitStart: true,
    luna(uri, params) {
      if (uri.endsWith('/launch')) hint = params.params.cytvHome;
    }
  });
  const samples = () =>
    tv.sent.filter(
      (m) => m.type === 'request' && m.id.startsWith('cytv-foreground-windows-')
    );
  const records = () => c.logs.filter((m) => m.trigger === 'home-window');
  tv.register();
  tv.reply('foreground', { appId: app });
  c.advance(1000);
  assert.equal(samples().length, 0);
  c.files.set(
    dir + 'control.json',
    JSON.stringify({ cmd: 'diagnostics-start', nonce: 'b'.repeat(32) })
  );
  c.advance(500);
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  return { c, tv, hint, samples, records };
}

test('#1167: separate no observation, early cancellations and timeouts with a lost final outcome', () => {
  for (const scenario of [
    'absent',
    'blur',
    'hidden',
    'timeouts',
    'wrong trace',
    'bad data',
    'stop'
  ]) {
    const { c, hint } = recordedHomePress();
    const progress = {
      trace: hint.trace,
      launchEntry: 'launch',
      windowStage: 'received',
      rendererReady: false,
      contextTimeouts: 0,
      cancelledBy: null
    };
    const save = (patch) =>
      c.files.set(
        outcomeFile.replace('outcome', 'progress'),
        JSON.stringify({ ...progress, ...patch })
      );
    if (scenario === 'blur' || scenario === 'hidden')
      save({ cancelledBy: scenario });
    if (scenario === 'wrong trace') save({ trace: '1'.repeat(32) });
    if (scenario === 'bad data') save({ cancelledBy: 'PRIVATE' });
    if (scenario === 'stop') {
      c.command('diagnostics-stop');
      save({});
    }
    if (scenario === 'timeouts') {
      save({ windowStage: 'context', rendererReady: true });
      c.advance(1900);
      save({ windowStage: 'context', rendererReady: true, contextTimeouts: 1 });
      c.advance(1900);
      save({ windowStage: 'context', rendererReady: true, contextTimeouts: 2 });
    }
    c.advance(11000);
    const observed = c.logs.filter(
      (x) => x.trigger === 'presentation-progress'
    );
    const expected =
      scenario === 'timeouts'
        ? [
            ['context', true, 0, null],
            ['context', true, 1, null],
            ['context', true, 2, null]
          ]
        : scenario === 'blur' || scenario === 'hidden'
          ? [['received', false, 0, scenario]]
          : scenario === 'stop'
            ? []
            : [['unobserved', undefined, undefined, undefined]];
    assert.deepEqual(
      observed.map((x) => [
        x.windowStage,
        x.rendererReady,
        x.contextTimeouts,
        x.cancelledBy
      ]),
      expected,
      scenario
    );
    for (const r of observed) {
      assert.equal(
        r.launchSequence,
        c.logs.find((x) => x.trigger === 'launch-request').launchSequence
      );
      assert.equal(
        r.launchEntry,
        r.windowStage === 'unobserved' ? undefined : 'launch'
      );
      assert.ok(!JSON.stringify(r).includes(hint.trace));
    }
    assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  }
});

test('#1167: late progress from the first press cannot be attributed to a newer Home', () => {
  const { c, hint } = recordedHomePress();
  c.advance(2000);
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.files.set(
    outcomeFile.replace('outcome', 'progress'),
    JSON.stringify({
      trace: hint.trace,
      launchEntry: 'initial',
      windowStage: 'received',
      rendererReady: false,
      contextTimeouts: 0,
      cancelledBy: 'hidden'
    })
  );
  c.advance(11000);
  const launches = c.logs.filter((r) => r.trigger === 'launch-request');
  assert.equal(launches.length, 2);
  assert.deepEqual(
    c.logs
      .filter((r) => r.trigger === 'presentation-progress')
      .map((r) => [r.launchSequence, r.windowStage]),
    [[launches[1].launchSequence, 'unobserved']]
  );
});

test('#1121: sample overlay over a cached player without changing routing', () => {
  const { c, tv, hint, samples, records } = recordedHomePress();
  c.advance(900);
  assert.equal(samples().length, 1);
  const overlay = {
    appId: 'click.cytv.overlay',
    windowType: '_WEBOS_WINDOW_TYPE_OVERLAY',
    params: 'PRIVATE'
  };
  tv.reply(samples()[0].id, { appId: app, foregroundAppInfo: [card, overlay] });
  assert.match(hint.trace, /^[a-f0-9]{32}$/);
  c.files.set(
    outcomeFile,
    JSON.stringify({ trace: hint.trace, outcome: 'timeout' })
  );
  c.advance(1400);
  tv.reply(samples()[1].id, { foregroundAppInfo: [card] });
  c.advance(2450);
  tv.reply(samples()[2].id, { foregroundAppInfo: [overlay] });
  assert.deepEqual(
    records().map((r) => r.windowState),
    ['overlay', 'not-listed', 'unavailable']
  );
  const outcomes = c.logs.filter((m) => m.trigger === 'presentation-outcome');
  assert.equal(outcomes.length, 1);
  assert.equal(outcomes[0].outcome, 'timeout');
  assert.equal(outcomes[0].launchSequence, records()[0].launchSequence);
  assert.ok(!JSON.stringify([...records(), ...outcomes]).includes(hint.trace));
  assert.deepEqual(c.launches, ['com.gathin.tvhome']);
  c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
  c.advance(900);
  c.command('diagnostics-stop');
  c.advance(5000);
  assert.equal(samples().length, 4);
  assert.equal(
    c.logs.filter((m) => m.trigger === 'presentation-outcome').length,
    1
  );
});

test('#1121: record a late renderer decision even when no sample listed Home', () => {
  for (const scenario of [
    'full',
    'timeout',
    'absent',
    'wrong trace',
    'stop',
    'new press',
    'expired'
  ]) {
    const { c, tv, hint, samples, records } = recordedHomePress();
    for (const delay of [900, 1400, 2000]) {
      c.advance(delay);
      tv.reply(samples().at(-1).id, { foregroundAppInfo: [card] });
    }
    assert.deepEqual(
      records().map((r) => r.windowState),
      Array(3).fill('not-listed')
    );
    const launch = c.logs.find((r) => r.trigger === 'launch-result');
    assert.equal(launch.returnValue, true);
    c.advance(2950); // Renderer finishes at +7250 ms, after the three window samples.
    if (scenario === 'stop') c.command('diagnostics-stop');
    if (scenario === 'new press')
      c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
    if (scenario === 'expired') c.advance(3000);
    if (scenario !== 'absent')
      c.files.set(
        outcomeFile,
        JSON.stringify({
          trace: scenario === 'wrong trace' ? 'another-launch' : hint.trace,
          outcome: scenario === 'timeout' ? 'timeout' : 'full'
        })
      );
    c.advance(11000);
    const outcomes = c.logs.filter((r) => r.trigger === 'presentation-outcome');
    assert.deepEqual(
      outcomes.map((r) => [r.launchSequence, r.outcome]),
      ['full', 'timeout'].includes(scenario)
        ? [[launch.launchSequence, scenario]]
        : [],
      scenario
    );
    assert.ok(!JSON.stringify(outcomes).includes(hint.trace));
    if (scenario !== 'new press') {
      assert.equal(samples().length, 3);
      assert.equal(c.launches.length, 1);
    }
  }
});

test('#1274: correlate a slow renderer with the same press and stop at its frame', () => {
  const { c, hint } = recordedHomePress();
  const report = {
    trace: hint.trace,
    host: 'card',
    entry: 'launch',
    outcome: 'received',
    elapsedMs: 0,
    visible: true,
    focused: false
  };
  c.files.set(outcomeFile, JSON.stringify(report));
  c.advance(25000);
  c.files.set(
    outcomeFile,
    JSON.stringify({
      ...report,
      outcome: 'frame',
      mode: 'full',
      elapsedMs: 25500,
      readyMs: 24800
    })
  );
  c.advance(14000);
  const records = c.logs.filter((r) => r.trigger === 'presentation-outcome');
  assert.deepEqual(
    records.map((r) => r.outcome),
    ['received', 'frame']
  );
  assert.equal(records[1].host, 'card');
  assert.equal(records[1].readyMs, 24800);
  assert.ok(!JSON.stringify(records).includes(hint.trace));
  assert.equal(c.launches.length, 1);
});

test('#1274: no renderer signal belongs only to an uninterrupted recording and press', () => {
  for (const action of ['silent', 'stop', 'new press']) {
    const { c, samples } = recordedHomePress();
    c.advance(20000);
    if (action === 'stop') c.command('diagnostics-stop');
    if (action === 'new press')
      c.workers[0].stdout.emit('data', Buffer.from('HOME\n'));
    c.advance(24000);
    assert.deepEqual(
      c.logs
        .filter((r) => r.trigger === 'presentation-outcome')
        .map((r) => r.outcome),
      action === 'silent' ? ['no-signal'] : []
    );
    if (action === 'silent') assert.equal(samples().length, 3);
  }
});

// Connect the production C relay's protocol to the production JS controller.
// Only the evdev, storage, clock and webOS service boundaries are simulated.
if (process.env.CYTV_REPLAY_MAGIC === '1') {
  for (const scenario of [
    'home',
    'hold',
    'off',
    'back',
    'navigation',
    'interrupted',
    'triple'
  ]) {
    test('Magic replay through relay and controller: ' + scenario, () => {
      const c = controller({ homeInitiallyOff: scenario === 'off' });
      const worker = c.workers[0];
      const output = require('node:child_process').execFileSync(
        'build/tests/test-relay-ir',
        ['replay', scenario],
        { env: worker.env, encoding: 'utf8', timeout: 5000 }
      );
      // The fixture already acknowledged READY during controller startup.
      const [, stream] = output.split('READY\n');
      assert.ok(stream);
      const emergency = scenario === 'triple';
      assert.ok(
        stream.endsWith(emergency ? 'EXIT 27 triple-home\n' : 'EXIT 0\n')
      );
      if (scenario === 'back')
        assert.match(stream, /BACK_DOWN\n[\s\S]*BACK_UP\n/);
      const before = c.launches.length;
      for (const line of stream.trimEnd().split('\n')) {
        worker.stdout.emit('data', Buffer.from(line + '\n'));
      }
      const opened = c.launches.slice(before);
      if (['off', 'back', 'navigation'].includes(scenario))
        assert.deepEqual(opened, []);
      else {
        assert.equal(opened[0], 'com.gathin.tvhome');
        if (['home', 'hold'].includes(scenario)) assert.equal(opened.length, 1);
      }
      assert.ok(!opened.includes('com.webos.app.home'));
      if (emergency) {
        c.close(27, null, worker, null);
        assert.equal(
          c.logs.find((x) => x.event === 'worker-exit').release,
          'triple-home'
        );
        assert.ok(!c.launches.includes('com.webos.app.home'));
        c.cleanup();
        assert.ok(blocked(c));
        assert.equal(c.launches.at(-1), 'com.webos.app.home');
        assert.equal(c.workers.length, 1);
      }
    });
  }
}
