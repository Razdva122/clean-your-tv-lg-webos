// Exercise the real controller with asynchronous Luna replies and a virtual clock.
const test = require('node:test'),
  assert = require('node:assert/strict'),
  fs = require('fs'),
  vm = require('vm'),
  E = require('events');
const HOME = 'com.gathin.tvhome',
  LG = 'com.webos.app.home',
  LIVE_TV = 'com.webos.app.livetv',
  COVER = 'com.webos.app.cpcover';
function controller({
  watchChannelRecord,
  twoPackage = false,
  automatic = true,
  blocked = false,
  initialControl = null,
  keepSource = false,
  startedAt = 1000,
  pid = 1,
  startupForeground = (done) => done(LG),
  homeManifest,
  foregroundRead,
  homePopup,
  pausePlayback,
  apps = ['com.example.video'],
  bound = false,
  deferStartup = false
} = {}) {
  let now = startedAt,
    seq = 0,
    worker,
    watch,
    receiveWindows,
    popupObserver,
    requestId = 0,
    currentForeground;
  const timers = new Map(),
    files = new Map(),
    calls = [],
    endpoints = [],
    logs = [];
  const dir =
    '/media/developer/apps/usr/palm/applications/com.local.nativehome/state/';
  if (keepSource)
    files.set(dir + 'home-control.json', JSON.stringify({ keepSource }));
  if (homeManifest)
    files.set(
      '/media/developer/apps/usr/palm/applications/com.gathin.tvhome/appinfo.json',
      JSON.stringify(homeManifest)
    );
  if (bound) files.set(dir + 'stop-generation', 'I' + '1'.repeat(32));
  if (blocked) files.set(dir + 'blocked', 'stopped');
  files.set(dir + 'apps.json', JSON.stringify(apps));
  function schedule(fn, ms, repeat) {
    const id = ++seq;
    timers.set(id, { fn, at: now + ms, repeat });
    return id;
  }
  function advance(ms) {
    const end = now + ms;
    while (true) {
      let found;
      for (const entry of timers)
        if (entry[1].at <= end && (!found || entry[1].at < found[1].at))
          found = entry;
      if (!found) break;
      const [id, t] = found;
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
    renameSync: (a, b) => {
      files.set(b, files.get(a));
      files.delete(a);
    },
    chmodSync() {},
    unlinkSync: (p) => files.delete(p),
    appendFileSync: (p, s) => logs.push(JSON.parse(s)),
    readFileSync(p) {
      if (files.has(p)) return files.get(p);
      const e = Error('missing');
      e.code = 'ENOENT';
      throw e;
    }
  };
  function Service() {
    this.activityManager = { create() {} };
    this.call = (uri, p, cb) => {
      endpoints.push(uri);
      if (uri.endsWith('/launch')) {
        calls.push({
          id: p.id,
          at: now,
          request: JSON.parse(JSON.stringify(p)),
          reply: (ok = true) => cb({ payload: { returnValue: ok } })
        });
        return;
      }
      cb({
        payload: { returnValue: true, state: { enabled: true, schema: 3 } }
      });
    };
  }
  const context = {
    Buffer,
    Date: { now: () => now },
    require(n) {
      if (n === './startup-input')
        return {
          open: () => ({
            set: (enabled) =>
              logs.push({ event: 'startup-input-intent', enabled }),
            drain: (done) => done()
          })
        };
      if (n === './home-control')
        return require('./storage-fixture.cjs').homeControl(fakefs);
      if (n === './state-permissions')
        return Object.assign(
          require('./storage-fixture.cjs').create(
            fakefs,
            (d, log, initialize) => {
              if (initialize)
                files.set(dir + 'control.json', initialControl || '{}');
              return true;
            }
          ),
          { watchChannelRecord }
        );
      if (n === 'fs') return fakefs;
      if (n === 'crypto') return require('node:crypto');
      if (n === 'child_process')
        return {
          spawn() {
            worker = new E();
            worker.stdout = new E();
            worker.stderr = new E();
            worker.stdin = new E();
            worker.stdin.write = (c) => {
              if (c === 'P') worker.stdout.emit('data', Buffer.from('P\n'));
            };
            worker.stdin.end = () => {};
            worker.kill = () => {
              throw Error('unexpected watchdog');
            };
            return worker;
          }
        };
      if (n === '/usr/lib/node_modules/webos-service') return Service;
      if (n === './screen-watch')
        return (d, l, fg, reset, power) => {
          watch = {
            fg(id, popup) {
              currentForeground = id;
              fg(id, popup);
            },
            reset() {
              currentForeground = null;
              reset();
            },
            power,
            log: l
          };
          return {
            close: reset,
            homePopup,
            pausePlayback,
            foreground(done) {
              if (currentForeground === undefined) startupForeground(done);
              else if (foregroundRead) foregroundRead(done);
              else done(currentForeground);
            },
            setForegroundDiagnostics(callback) {
              receiveWindows = callback;
            },
            setPopupObserver(callback) {
              popupObserver = callback;
            }
          };
        };
      return require('../native/app/' + n.slice(2));
    },
    process: {
      argv: ['node', 'app', JSON.stringify({ nativeHomeAuto: automatic })],
      pid: pid,
      getuid: () => 5431,
      hrtime: () => [Math.floor(now / 1000), (now % 1000) * 1e6],
      on() {},
      exit(code) {
        throw { exit: code };
      }
    },
    setTimeout: (fn, ms) => schedule(fn, ms, 0),
    clearTimeout: (id) => timers.delete(id),
    setInterval: (fn, ms) => schedule(fn, ms, ms),
    clearInterval: (id) => timers.delete(id)
  };
  try {
    context.CYTV_TWO_PACKAGE = twoPackage;
    vm.runInNewContext(
      fs.readFileSync('native/app/native.js', 'utf8'),
      context
    );
  } catch (e) {
    if (e.exit === 0) return { calls, files, dir, blockedExit: true };
    throw e;
  }
  advance(automatic ? 0 : 1000);
  if (!deferStartup) {
    if (calls[0]) calls[0].reply();
    worker.stdout.emit('data', Buffer.from('READY\n'));
  }
  function resume() {
    watch.power({ state: 'Suspend' });
    watch.fg(COVER);
    watch.power({ state: 'Active' });
    // The current foreground query sees the source as the cover clears.
    // The subscription can still lag behind that query.
    currentForeground = 'com.webos.app.hdmi1';
    advance(400);
  }
  function rpc(method, enabled) {
    files.set(
      dir + 'home-request.json',
      JSON.stringify({
        id: (++requestId).toString(16).padStart(32, '0'),
        method,
        enabled,
        expires: now + 5000
      })
    );
    advance(400);
  }
  return {
    calls,
    endpoints,
    ribbonControl(method, request = {}) {
      const prefix =
        '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/ribbon-';
      const id = (++requestId).toString(16).padStart(32, '0');
      files.set(
        prefix + 'request.json',
        JSON.stringify({ id, method, expires: now + 5000, ...request })
      );
      advance(400);
      const reply = JSON.parse(files.get(prefix + 'response.json') || 'null');
      return reply && reply.id === id ? reply : null;
    },
    logs,
    files,
    dir,
    advance,
    delayTimers(ms) {
      now += ms;
      for (const timer of timers.values()) timer.at += ms;
    },
    resume,
    rpc,
    fg: (id, popup) => watch.fg(id, popup),
    io: fakefs,
    clock: {
      Date: context.Date,
      setTimeout: context.setTimeout,
      clearTimeout: context.clearTimeout
    },
    watchLog: (x) => watch.log(x),
    receiveWindows: () => receiveWindows,
    popupObserver: () => popupObserver,
    command(cmd, options = {}) {
      files.set(
        dir + 'control.json',
        JSON.stringify({
          cmd,
          nonce: (++requestId).toString(16).padStart(32, '0'),
          ...options
        })
      );
      advance(400);
    },
    power: (p) => watch.power(p),
    reset: () => watch.reset(),
    worker: () => worker,
    homeCalls: () => calls.filter((c) => c.id === HOME)
  };
}
test('standby teardown of an app cannot start an app-exit launch before settled Active', () => {
  const c = controller();
  c.fg('com.example.video');
  c.power({ state: 'Active Standby' });
  c.fg(LG);
  c.advance(6000);
  c.power({ state: 'Active', processing: true });
  c.advance(800);
  assert.equal(c.homeCalls().length, 1, 'startup only');
  c.power({ state: 'Active' });
  c.advance(1200);
  assert.equal(c.homeCalls().length, 1, 'fresh LG Home dwell after wake');
  c.advance(400);
  assert.equal(c.homeCalls()[1].request.params.reason, 'wake');
});

test('a restored popup over LG Home also suppresses the first wake launch', () => {
  for (const result of [true, 'other', false, null]) {
    let checks = 0;
    const c = controller({
      homePopup(done) {
        checks++;
        done(result);
      }
    });
    c.power({ state: 'Standby' });
    c.fg(LG);
    c.power({ state: 'Active' });
    c.advance(1200);
    assert.equal(checks, 0, 'wait for stable LG Home');
    c.advance(400);
    assert.equal(checks, 1);
    if (result === false || result === null) {
      assert.equal(c.homeCalls()[1].request.params.reason, 'wake');
    } else {
      c.advance(30000);
      assert.equal(c.homeCalls().length, 1);
      assert.equal(checks, 1, 'no polling after a positive observation');
    }
  }
});

test('first wake window check cannot outlive the observed screen', () => {
  for (const change of ['app', 'back', 'off', 'standby', 'timeout', 'reset']) {
    let reply;
    const c = controller({
      homePopup(done) {
        reply = done;
      }
    });
    c.power({ state: 'Power Off' });
    c.fg(LG);
    c.power({ state: 'Active' });
    c.advance(1600);
    assert.equal(typeof reply, 'function');
    if (change === 'app') c.fg('fixture.video');
    if (change === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (change === 'off') c.rpc('setHomeControl', false);
    if (change === 'standby') c.power({ state: 'Suspend' });
    if (change === 'timeout') c.advance(10000);
    if (change === 'reset') c.reset();
    reply(false);
    assert.equal(c.homeCalls().length, 1, change);
  }
});

test('wake retry leaves a new app alone when the LG subscription lags', () => {
  for (const windows of ['other', null]) {
    let active = LIVE_TV;
    const c = controller({
      homePopup: (done) => done(windows),
      foregroundRead: (done) => done(active)
    });
    c.resume();
    c.homeCalls()[1].reply();
    c.fg(LG);
    active = 'youtube.leanback.v4';
    c.advance(6000);
    active = LG;
    c.fg(LG);
    c.advance(30000);
    assert.equal(c.homeCalls().length, 2, 'new app cancels the wake guard');
  }
});

test('an accepted Magic Remote Home supersedes the wake retry guard', () => {
  const c = controller();
  c.resume();
  c.homeCalls()[1].reply();
  c.fg(LG);
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.homeCalls()[2].reply();
  c.advance(30000);
  assert.equal(c.homeCalls().length, 3);
});

test('wake retry ignores obsolete window and fallback reads', () => {
  for (const phase of ['windows', 'fallback']) {
    for (const action of [
      'sleep',
      'back',
      'off',
      'app',
      'reset',
      'new dwell',
      'late'
    ]) {
      let reply;
      const c = controller({
        homePopup(done) {
          if (phase === 'windows') reply = () => done(false);
          else done(null);
        },
        foregroundRead(done) {
          if (!c.homeCalls()[1]) done(LIVE_TV);
          else reply = () => done(LG);
        }
      });
      c.resume();
      c.homeCalls()[1].reply();
      c.fg(LG);
      c.advance(5200);
      const stale = reply;
      assert.equal(typeof stale, 'function');
      if (action === 'sleep') c.power({ state: 'Suspend' });
      if (action === 'back')
        c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
      if (action === 'off') c.rpc('setHomeControl', false);
      if (action === 'app') c.fg('com.example.video');
      if (action === 'reset') c.reset();
      if (action === 'new dwell') {
        c.fg(HOME);
        c.fg(LG);
        c.advance(1600);
      }
      if (action === 'late') c.advance(25000);
      stale();
      assert.equal(c.homeCalls().length, 2, phase + ' after ' + action);
    }
  }
});

test('a failed fallback read cannot retry wake over an unconfirmed screen', () => {
  let active = LIVE_TV;
  const c = controller({
    homePopup: (done) => done(null),
    foregroundRead: (done) => done(active)
  });
  c.resume();
  c.homeCalls()[1].reply();
  c.fg(LG);
  active = null;
  c.advance(6000);
  assert.equal(c.homeCalls().length, 2);
  active = LG;
  c.fg(LG);
  c.advance(1200);
  assert.equal(c.homeCalls().length, 2, 'restart the LG dwell');
  c.advance(400);
  assert.equal(c.homeCalls().length, 3);
});

test('LG Home arriving while resume launch is in flight is retried without another foreground event', () => {
  const c = controller();
  c.resume();
  c.advance(400);
  c.fg(LG);
  c.advance(800);
  assert.equal(c.homeCalls().length, 2, 'do not launch concurrently');
  c.calls[1].reply();
  c.advance(4800);
  assert.equal(c.homeCalls().length, 2, 'wait five seconds after reply');
  c.advance(400);
  assert.equal(c.homeCalls().length, 3);
  c.calls[2].reply();
  c.advance(5200);
  assert.equal(c.homeCalls().length, 4);
  c.calls[3].reply();
  c.advance(40000);
  assert.equal(c.homeCalls().length, 4, 'at most two retries');
});
test('LG Home must remain foreground for 1.5 seconds, including duplicate reports', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.advance(5200);
  c.fg(LG);
  c.advance(800);
  c.fg(LG);
  c.advance(400);
  assert.equal(c.homeCalls().length, 2);
  c.advance(400);
  assert.equal(c.homeCalls().length, 3);
});
test('blank and cpcover break continuous LG Home dwell', () => {
  for (const gap of ['', COVER]) {
    const c = controller();
    c.resume();
    c.calls[1].reply();
    c.advance(5200);
    c.fg(LG);
    c.advance(1200);
    c.fg(gap);
    c.advance(400);
    c.fg(LG);
    c.advance(1200);
    assert.equal(c.homeCalls().length, 2);
    c.advance(400);
    assert.equal(c.homeCalls().length, 3);
  }
});
test('successful return to Home suppresses retries but late LG takeover is recovered', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.fg(HOME);
  c.advance(6000);
  assert.equal(c.homeCalls().length, 2);
  c.fg(LG);
  c.advance(1600);
  assert.equal(c.homeCalls().length, 3);
});
test('a real app cancels recovery even if LG Home appears later', () => {
  const c = controller();
  c.resume();
  c.fg('netflix');
  c.calls[1].reply();
  c.fg(LG);
  c.advance(20000);
  assert.equal(c.homeCalls().length, 2);
});
test('a real app before the first resume tick cancels the pending launch', () => {
  const c = controller();
  c.power({ state: 'Suspend' });
  c.fg(COVER);
  c.power({ state: 'Active' });
  c.fg('netflix');
  c.advance(400);
  assert.equal(c.homeCalls().length, 1);
});
test('power off cancels recovery', () => {
  for (const p of [
    { onOff: 'off', state: 'Active' },
    { state: 'Suspend' },
    { state: 'Active Standby' }
  ]) {
    const c = controller();
    c.resume();
    c.calls[1].reply();
    c.fg(LG);
    c.power(p);
    c.advance(20000);
    assert.equal(c.homeCalls().length, 2);
  }
});
test('disabling Home control cancels recovery even after re-enabling it', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.fg(LG);
  c.rpc('setHomeControl', false);
  c.rpc('setHomeControl', true);
  c.advance(20000);
  assert.equal(c.homeCalls().length, 2);
});
test('a physical Back hold does not launch LG Home through the Helper', () => {
  const c = controller();
  c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\nLGHOME\nBACK_UP\n'));
  assert.equal(c.calls.filter((call) => call.id === LG).length, 0);
});

test('a stock foreground transition during held Back stays with webOS', () => {
  const c = controller();
  c.fg('com.example.video');
  const launchCount = c.homeCalls().length;
  c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
  c.advance(1200);
  c.fg(LG);
  c.worker().stdout.emit('data', Buffer.from('BACK_UP\n'));
  c.advance(12000);
  assert.equal(c.homeCalls().length, launchCount);
});

test('the explicit LG Home action still cancels resume recovery', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.rpc('openLGHome');
  assert.equal(c.calls.at(-1).id, LG);
  c.calls.at(-1).reply();
  c.fg(LG);
  c.advance(20000);
  assert.equal(c.homeCalls().length, 2);
});

test('guard expires after 30 seconds; duplicate Active does not extend it', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.advance(28000);
  c.power({ state: 'Active' });
  c.advance(2000);
  c.fg(LG);
  c.advance(8000);
  assert.equal(c.homeCalls().length, 2);
});
test('timeout settles a launch and late reply cannot bypass retry cooldown', () => {
  const c = controller();
  c.resume();
  c.fg(LG);
  c.advance(3200);
  c.calls[1].reply();
  c.advance(4400);
  assert.equal(c.homeCalls().length, 2);
  c.advance(400);
  assert.equal(c.homeCalls().length, 3);
});
test('screen watcher reset prevents retrying stale foreground data', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.fg(LG);
  c.reset();
  c.advance(6000);
  assert.equal(c.homeCalls().length, 2);
  c.fg(LG);
  c.advance(1200);
  assert.equal(c.homeCalls().length, 2);
  c.advance(400);
  assert.equal(c.homeCalls().length, 3);
});
test('new standby cycle gets a fresh bounded recovery window', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply();
  c.advance(32000);
  c.resume();
  c.calls[2].reply();
  c.fg(LG);
  c.advance(5200);
  assert.equal(c.homeCalls().length, 4);
});
test('automatic helper respects blocked marker; manual Home Helper still recovers', () => {
  const stopped = controller({ blocked: true });
  assert.equal(stopped.blockedExit, true);
  assert.equal(stopped.calls.length, 0);
  const manual = controller({ automatic: false, blocked: true });
  assert.equal(manual.files.has(manual.dir + 'blocked'), false);
  assert.equal(manual.calls[0].id, HOME);
});
test('restored Home skips the initial launch but still recovers a late LG takeover', () => {
  const c = controller();
  c.power({ state: 'Suspend' });
  c.fg(HOME);
  c.power({ state: 'Active' });
  c.advance(6000);
  assert.equal(c.homeCalls().length, 1);
  c.fg(LG);
  c.advance(1600);
  assert.equal(c.homeCalls().length, 2);
});
test('failed launch replies retain bounded recovery', () => {
  const c = controller();
  c.resume();
  c.calls[1].reply(false);
  c.fg(LG);
  c.advance(5200);
  assert.equal(c.homeCalls().length, 3);
  c.calls[2].reply(false);
  c.advance(5200);
  assert.equal(c.homeCalls().length, 4);
  c.calls[3].reply(false);
  c.advance(10000);
  assert.equal(c.homeCalls().length, 4);
});
test('disabled Home routing never arms recovery on resume', () => {
  const c = controller();
  c.rpc('setHomeControl', false);
  c.resume();
  c.fg(LG);
  c.advance(20000);
  assert.equal(c.homeCalls().length, 1);
});

test('app exit retries a confirmed late LG takeover without the cold-launch wait', () => {
  const c = controller();
  c.fg('com.example.video');
  c.fg(LG);
  assert.equal(c.homeCalls().length, 2);
  c.advance(80);
  c.calls[1].reply();
  c.advance(520);
  c.fg(HOME);
  c.advance(640);
  c.fg(LG);
  c.advance(599);
  assert.equal(c.homeCalls().length, 2);
  c.advance(401);
  assert.equal(
    c.homeCalls().length,
    3,
    'an observed Home → LG transition retries within one second'
  );
  c.calls[2].reply();
  c.advance(4800);
  assert.equal(
    c.homeCalls().length,
    3,
    'fallback still gives an unconfirmed retry time to start'
  );
  c.advance(600);
  assert.equal(c.homeCalls().length, 4);
  c.calls[3].reply();
  c.advance(40000);
  assert.equal(c.homeCalls().length, 4);
});
test('new Back input cancels app-exit recovery so an intentional LG visit stays open', () => {
  const c = controller();
  c.fg('com.example.video');
  c.fg(LG);
  c.calls[1].reply();
  c.fg(HOME);
  c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
  c.advance(800);
  c.fg(LG);
  c.worker().stdout.emit('data', Buffer.from('BACK_UP\n'));
  c.advance(12000);
  assert.equal(c.homeCalls().length, 2);
});

test('diagnostics captures Home, launch acknowledgement and foreground without changing routing', () => {
  const c = controller();
  c.fg(HOME);
  c.advance(2000);
  assert.equal(
    c.logs.some((x) => x.event === 'home-diagnostic'),
    false
  );
  c.command('diagnostics-start');
  assert.equal(c.logs.at(-1).event, 'home-diagnostic');
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.calls.at(-1).reply();
  c.fg(LG);
  c.advance(2000);
  const records = c.logs.filter((x) => x.event === 'home-diagnostic');
  assert.match(records[0].session, /^[a-f0-9]{32}$/);
  assert(records.every((x) => x.session === records[0].session));
  assert(records.some((x) => x.trigger === 'home' && x.homeSequence === 1));
  assert(records.some((x) => x.trigger === 'launch-request' && x.id === HOME));
  assert(
    records.some((x) => x.trigger === 'launch-result' && x.returnValue === true)
  );
  assert(
    records.some((x) => x.trigger === 'foreground' && x.foreground === LG)
  );
  assert(
    records.some(
      (x) =>
        x.trigger === 'sample' && x.foreground === LG && x.foregroundAgeMs > 0
    )
  );
  assert.equal(
    c.homeCalls().length,
    2,
    'diagnostics must not add launches or recovery'
  );
  c.advance(60000);
  assert(
    c.logs.some((x) => x.event === 'home-diagnostic' && x.trigger === 'expired')
  );
  const count = c.logs.filter((x) => x.event === 'home-diagnostic').length;
  c.advance(10000);
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.calls.at(-1).reply();
  assert.equal(
    c.logs.filter((x) => x.event === 'home-diagnostic').length,
    count
  );
});
test('diagnostics reports unavailable monitoring, clears stale foreground, stops and restarts', () => {
  const c = controller();
  c.fg(HOME);
  c.reset();
  c.watchLog({
    event: 'screen-watch-unavailable',
    reason: 'state-permissions'
  });
  c.command('diagnostics-start');
  let last = c.logs.at(-1);
  assert.equal(last.foreground, null);
  assert.equal(last.foregroundAgeMs, null);
  assert.equal(last.monitor, 'screen-watch-unavailable');
  assert.equal(last.monitorReason, 'state-permissions');
  c.command('diagnostics-stop');
  assert.equal(c.logs.at(-1).trigger, 'stopped');
  const count = c.logs.length;
  c.advance(2000);
  assert.equal(c.logs.length, count);
  c.command('diagnostics-start');
  assert.equal(c.logs.at(-1).trigger, 'started');
  c.watchLog({ event: 'screen-watch-connected' });
  c.fg(HOME);
  assert.equal(c.logs.at(-1).monitorReason, null);
  assert.equal(c.logs.at(-1).foreground, HOME);
});

test('the original diagnostic session records standby wake and the next app', () => {
  const c = controller();
  c.fg(HOME);
  c.command('diagnostics-start');
  c.power({ state: 'Suspend' });
  c.advance(12000);
  c.fg(COVER);
  c.power({ state: 'Active' });
  c.fg(LG);
  c.advance(1600);
  c.homeCalls().at(-1).reply();
  c.fg(HOME);
  c.fg('youtube.leanback.v4');
  c.advance(60000);

  const records = c.logs.filter((record) => record.event === 'home-diagnostic');
  assert.equal(records[0].trigger, 'started');
  assert.equal(records.at(-1).trigger, 'expired');
  assert(records.every((record) => record.session === records[0].session));
  assert(
    records.some(
      (record) => record.trigger === 'launch-request' && record.id === HOME
    )
  );
  assert(
    records.some(
      (record) =>
        record.trigger === 'foreground' &&
        record.foreground === 'youtube.leanback.v4'
    )
  );
});

test('restored recording observes startup before the first Home activation', () => {
  const request = {
    cmd: 'diagnostics-start',
    nonce: 'a'.repeat(32),
    expires: 180000
  };
  const c = controller({ initialControl: JSON.stringify(request) });
  const records = c.logs.filter((record) => record.event === 'home-diagnostic');
  assert.equal(records[0].trigger, 'resumed');
  assert(
    records.some(
      (record) => record.trigger === 'launch-request' && record.id === HOME
    )
  );
  assert(records.every((record) => record.session === request.nonce));
  c.fg('youtube.leanback.v4');
  c.advance(62000);
  assert(c.logs.some((record) => record.trigger === 'expired'));
});

test('standby longer than one minute keeps the wake recording bounded', () => {
  const c = controller({
    initialControl: JSON.stringify({
      cmd: 'diagnostics-start',
      nonce: 'b'.repeat(32),
      expires: 180000
    })
  });
  c.power({ state: 'Suspend' });
  c.advance(80000);
  assert.equal(
    c.logs.some((record) => record.trigger === 'expired'),
    false
  );
  c.power({ state: 'Active' });
  c.advance(400);
  c.homeCalls().at(-1).reply();
  c.fg('youtube.leanback.v4');
  c.advance(61000);
  const records = c.logs.filter((record) => record.event === 'home-diagnostic');
  assert(
    records.some(
      (record) => record.trigger === 'power' && record.powerState === 'Active'
    )
  );
  assert(records.some((record) => record.foreground === 'youtube.leanback.v4'));
  assert.equal(records.at(-1).trigger, 'expired');
});

test('one diagnostic request spans two Helper processes and expires once', () => {
  const request = {
    cmd: 'diagnostics-start',
    nonce: 'c'.repeat(32),
    expires: 180000
  };
  const before = controller({
    initialControl: JSON.stringify(request),
    pid: 11
  });
  before.fg(HOME);
  before.power({ state: 'Suspend' });
  before.reset();
  before.watchLog({ event: 'screen-watch-disconnected' });
  before.advance(4000);

  const after = controller({
    initialControl: before.files.get(before.dir + 'control.json'),
    startedAt: 85000,
    pid: 22
  });
  after.fg(HOME);
  after.fg('youtube.leanback.v4');
  after.advance(61000);
  const records = before.logs
    .concat(after.logs)
    .filter((record) => record.event === 'home-diagnostic');
  assert(records.every((record) => record.session === request.nonce));
  assert.deepEqual(
    [...new Set(records.map((record) => record.controllerPid))],
    [11, 22]
  );
  assert(
    records.some(
      (record) =>
        record.trigger === 'launch-request' && record.controllerPid === 22
    )
  );
  assert(
    records.some(
      (record) =>
        record.foreground === 'youtube.leanback.v4' &&
        record.controllerPid === 22
    )
  );
  assert.equal(
    records.filter((record) => record.trigger === 'expired').length,
    1
  );
});

test('an expired restored request never reopens diagnostic recording', () => {
  const c = controller({
    initialControl: JSON.stringify({
      cmd: 'diagnostics-start',
      nonce: 'd'.repeat(32),
      expires: 999
    })
  });
  c.advance(1000);
  assert.equal(
    c.logs.some((record) => record.event === 'home-diagnostic'),
    false
  );
});

test('installer TTL is converted to a TV-clock deadline once before acknowledgement', () => {
  const c = controller({ startedAt: 10000000 });
  c.command('diagnostics-start', { durationMs: 180000 });
  const request = JSON.parse(c.files.get(c.dir + 'control.json'));
  assert.equal(request.durationMs, undefined);
  assert.equal(request.expires, 10180400);
  const records = c.logs.filter((record) => record.event === 'home-diagnostic');
  assert.equal(records[0].trigger, 'started');
  c.advance(2000);
  assert.equal(
    c.logs.filter((record) => record.trigger === 'started').length,
    1
  );
});

test('#1182 late Home keeps the delayed window sample and only extends the capture once', () => {
  const c = controller();
  c.command('diagnostics-start', { durationMs: 180000 });
  c.advance(56093);
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.homeCalls().at(-1).reply();
  c.advance(6500);
  assert.equal(c.logs.filter((x) => x.trigger === 'home-window').length, 3);
  c.fg(LIVE_TV);
  assert(
    c.logs.some((x) => x.trigger === 'foreground' && x.sinceHomeMs === 6500)
  );
  c.advance(7500);
  assert(!c.logs.some((x) => x.trigger === 'expired'));
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.advance(2500);
  assert.equal(c.logs.filter((x) => x.trigger === 'expired').length, 1);
  assert.deepEqual(JSON.parse(c.files.get(c.dir + 'control.json')), {});
});

test('#1182 late Home respects legacy and restored recording deadlines', () => {
  for (const restored of [false, true]) {
    const c = controller(
      restored
        ? {
            initialControl: JSON.stringify({
              cmd: 'diagnostics-start',
              nonce: 'a'.repeat(32),
              expires: 61000
            })
          }
        : {}
    );
    if (!restored) c.command('diagnostics-start');
    c.advance(56093);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    c.advance(5500);
    assert(c.logs.some((x) => x.trigger === 'home'));
    assert.equal(c.logs.filter((x) => x.trigger === 'expired').length, 1);
  }
});

test('monitor loss retains wake capture when the power subscription disconnects first', () => {
  const c = controller();
  c.command('diagnostics-start', { durationMs: 180000 });
  c.reset();
  c.watchLog({ event: 'screen-watch-disconnected' });
  c.advance(80000);
  assert.equal(
    c.logs.some((record) => record.trigger === 'expired'),
    false
  );
  c.fg('youtube.leanback.v4');
  c.advance(61000);
  assert(
    c.logs.some(
      (record) =>
        record.trigger === 'foreground' &&
        record.foreground === 'youtube.leanback.v4'
    )
  );
  assert.equal(
    c.logs.filter((record) => record.trigger === 'expired').length,
    1
  );
});

test('completed capture does not resume after Helper restarts without SSH', () => {
  const before = controller({ pid: 11 });
  before.command('diagnostics-start', { durationMs: 180000 });
  before.advance(61000);
  assert(before.logs.some((record) => record.trigger === 'expired'));

  const after = controller({
    initialControl: before.files.get(before.dir + 'control.json'),
    startedAt: 85000,
    pid: 22
  });
  assert.equal(
    after.logs.some((record) => record.event === 'home-diagnostic'),
    false
  );
});

test('late automatic Helper startup preserves YouTube despite stale Home subscription', () => {
  const c = controller({
    startupForeground: (done) => done('youtube.leanback.v4')
  });
  assert.equal(c.homeCalls().length, 0);
  c.advance(12000);
  assert.equal(c.homeCalls().length, 0);
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(c.homeCalls().length, 1);
});

test('startup keeps autolaunch for LG Home and cpcover and retains an already visible Home', () => {
  for (const [id, expected] of [
    [LG, 1],
    [COVER, 1],
    [HOME, 0]
  ]) {
    const c = controller({ startupForeground: (done) => done(id) });
    assert.equal(c.homeCalls().length, expected, id);
    assert(c.worker(), 'input worker starts');
  }
});

test('startup waits for a fresh reply when the paired screen connection is not ready', () => {
  let query = 0;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => done(++query < 3 ? null : LG)
  });
  assert.equal(c.homeCalls().length, 0);
  c.advance(1000);
  assert.equal(c.homeCalls().length, 1);
});

test('startup stops waiting after a bounded unknown foreground without stealing an app', () => {
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => done(null)
  });
  c.advance(13000);
  assert.equal(c.homeCalls().length, 0);
  assert(c.worker(), 'Home input stays available');
});

test('Stop during the startup query prevents a late automatic launch', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    }
  });
  c.files.set(c.dir + 'control.json', JSON.stringify({ cmd: 'stop' }));
  c.advance(400);
  reply(LG);
  assert.equal(c.homeCalls().length, 0);
});

test('a new foreground app during a delayed startup reply wins over the old reply', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    }
  });
  c.fg('youtube.leanback.v4');
  reply(LG);
  assert.equal(c.homeCalls().length, 0);
});

test('a stale Home subscription during startup cannot override a fresh YouTube reply', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    }
  });
  c.fg(LG);
  reply('youtube.leanback.v4');
  assert.equal(c.homeCalls().length, 0);
});

test('explicit manual startup keeps its requested Home launch without an automatic query', () => {
  let queries = 0;
  const c = controller({
    automatic: false,
    startupForeground: () => {
      queries++;
    }
  });
  assert.equal(c.homeCalls().length, 1);
  assert.equal(queries, 0);
});

test('monitor reset during an automatic query retires its old launch', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    }
  });
  c.reset();
  reply(LG);
  assert.equal(c.homeCalls().length, 0);
  assert(c.worker(), 'Home input stays available after monitor reset');
});

test('foreground windows are timestamped and limited to the diagnostic session', () => {
  const c = controller();
  assert.equal(c.receiveWindows(), undefined);
  c.command('diagnostics-start');
  const receive = c.receiveWindows();
  const windows = [
    { appId: 'youtube.leanback.v4', windowType: '_WEBOS_WINDOW_TYPE_CARD' },
    { appId: 'com.webos.app.fullhome', windowType: '_WEBOS_WINDOW_TYPE_HOME' }
  ];
  receive([
    { ...windows[0], windowId: 'not-exported' },
    windows[1],
    { appId: '192.0.2.5 / invalid', windowType: '_WEBOS_WINDOW_TYPE_CARD' }
  ]);
  const record = c.logs.at(-1);
  assert.equal(record.trigger, 'foreground-windows');
  assert.equal(record.time, c.logs.find((x) => x.trigger === 'started').time);
  assert.deepEqual(record.windows, windows);
  assert.equal(c.homeCalls().length, 1);
  c.advance(61000);
  assert.equal(c.receiveWindows(), null);
  receive(windows);
  assert.equal(c.logs.at(-1).trigger, 'expired');

  const restored = controller({
    initialControl: JSON.stringify({
      cmd: 'diagnostics-start',
      nonce: 'b'.repeat(32),
      expires: 180000
    }),
    startedAt: 85000
  });
  restored.receiveWindows()(windows);
  assert.equal(restored.logs.at(-1).trigger, 'foreground-windows');
  assert.equal(restored.logs.at(-1).session, 'b'.repeat(32));
  restored.command('diagnostics-stop');
  assert.equal(restored.receiveWindows(), null);
});

function irPress(c) {
  c.worker().stdout.emit('data', Buffer.from('IRHOME\n'));
}
test('IR Home starts immediately when LG Home arrives during the delay', () => {
  const c = controller();
  c.fg('com.example.video');
  irPress(c);
  c.advance(300);
  c.fg(LG);
  assert.equal(c.homeCalls().length, 2);
  c.homeCalls()[1].reply();
  c.fg(HOME);
  c.advance(500);
  assert.equal(c.homeCalls().length, 2, 'cancel the original delay');
});
test('#1182: a late refusal cannot disconnect a Live TV Home already received by this fullscreen window', () => {
  for (const mode of [
    'delivered',
    'stale',
    'unbound',
    'missing',
    'reset',
    'write failed',
    'other source',
    'expired'
  ]) {
    const c = controller({ apps: [LIVE_TV] });
    let ended = false;
    c.worker().stdin.end = () => {
      ended = true;
    };
    c.fg(mode === 'other source' ? 'com.example.video' : LIVE_TV);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    const generation = launch.request.params.cytvHome.generation;
    if (mode === 'write failed') {
      const rename = c.io.renameSync;
      c.io.renameSync = (from, to) => {
        if (to.endsWith('ribbon-response.json')) throw Error('unavailable');
        rename(from, to);
      };
    }
    if (mode !== 'missing') {
      const grant = c.ribbonControl(
        'presentationContext',
        mode === 'unbound'
          ? {}
          : {
              browserPauseGeneration:
                mode === 'stale' ? generation - 1 : generation,
              pauseUntil: c.clock.Date.now() + (mode === 'expired' ? 100 : 1500)
            }
      );
      if (mode === 'delivered') assert.equal(grant.generation, generation);
      if (mode === 'write failed') assert.equal(grant, null);
    }
    if (mode === 'reset') c.reset();
    c.advance(5000);
    launch.reply(false);
    assert.equal(ended, mode !== 'delivered', mode);
    if (!ended) {
      c.advance(3000);
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      assert.equal(c.homeCalls().length, 3);
    }
  }
});

test('#1182: a tuner exit before the refusal needs a fresh matching popup', () => {
  for (const mode of ['visible', 'absent', 'unknown', 'other', 'stale']) {
    let finish,
      ended = false;
    const c = controller({
      apps: [LIVE_TV],
      homePopup(done) {
        finish = done;
      }
    });
    c.worker().stdin.end = () => {
      ended = true;
    };
    c.fg(LIVE_TV);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const first = c.homeCalls()[1];
    const generation = first.request.params.cytvHome.generation;
    c.ribbonControl('presentationContext', {
      browserPauseGeneration: generation,
      pauseUntil: c.clock.Date.now() + 1500
    });
    c.advance(5000);
    c.fg(LG);
    first.reply(false);
    assert.equal(ended, false, 'check whether the previous popup survived');
    if (mode === 'stale') c.fg('com.example.other');
    finish(
      mode === 'unknown' ? null : mode === 'other' ? 'other' : mode !== 'absent'
    );
    assert.equal(ended, mode !== 'visible', mode);
    assert.equal(c.homeCalls().length, 2);
  }
});

test('#1182: delayed tuner exit must not relaunch over a delivered fullscreen Home', () => {
  for (const mode of [
    'visible',
    'absent',
    'other',
    'Back',
    'reset',
    'new app',
    'new press',
    'off'
  ]) {
    let finish;
    const c = controller({
      apps: [LIVE_TV],
      homePopup(done) {
        finish = done;
      }
    });
    c.fg(LIVE_TV);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const first = c.homeCalls()[1];
    first.reply();
    const generation = first.request.params.cytvHome.generation;
    const grant = c.ribbonControl('presentationContext', {
      browserPauseGeneration: generation,
      pauseUntil: c.clock.Date.now() + 1500
    });
    assert.equal(grant.generation, generation);
    c.advance(6500);
    c.fg(LG);
    assert.equal(c.homeCalls().length, 2, 'wait for popup visibility');
    if (mode === 'Back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (mode === 'reset') c.reset();
    if (mode === 'new app') c.fg('com.example.other');
    if (mode === 'new press')
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    if (mode === 'off') c.rpc('setHomeControl', false);
    finish(mode === 'other' ? 'other' : mode === 'visible');
    assert.equal(
      c.homeCalls().length,
      ['absent', 'new press'].includes(mode) ? 3 : 2,
      mode
    );
    if (mode === 'absent')
      assert.equal(c.homeCalls()[2].request.params.reason, 'return');
    if (mode === 'visible') {
      c.advance(6000);
      assert.equal(c.homeCalls().length, 2);
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      assert.equal(c.homeCalls().length, 3);
    }
  }
});

test('#1182: physical Home from Live TV survives a late LG takeover before the context read', () => {
  for (const transition of [
    'direct',
    'gap',
    'cover',
    'cover-back',
    'gap-cover',
    'cover-gap',
    'gap-cover-expired',
    'other',
    'late',
    'back',
    'reset'
  ]) {
    const c = controller();
    c.fg(LIVE_TV);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    if (transition === 'gap') c.fg('');
    if (transition.startsWith('gap-cover')) {
      c.fg('');
      c.advance(2300);
      c.fg(COVER);
      if (transition === 'gap-cover-expired') c.advance(200);
    }
    if (transition === 'cover-gap') {
      c.fg(COVER);
      c.fg('');
    }
    if (transition === 'cover' || transition === 'cover-back') c.fg(COVER);
    if (transition === 'other') c.fg('youtube.leanback.v4');
    if (transition === 'back' || transition === 'cover-back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (transition === 'reset') c.reset();
    c.advance(transition === 'late' ? 2600 : 150);
    c.fg(LG);
    const reply = c.ribbonControl('presentationContext');
    assert.equal(
      reply.generation === launch.request.params.cytvHome.generation,
      ['direct', 'gap', 'cover', 'gap-cover', 'cover-gap'].includes(transition),
      transition
    );
    assert.equal(reply.eligible, false);
    assert.equal(c.homeCalls().length, 2);
  }
});
test('#1182: a Magic Home received during a tuner transition still owns the first popup', () => {
  for (const gap of ['', COVER]) {
    for (const before of [true, false]) {
      const c = controller({ apps: [LIVE_TV] });
      c.fg(LIVE_TV);
      c.advance(7000);
      if (before) c.fg(gap);
      c.advance(150);
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      const launch = c.homeCalls()[1];
      launch.reply();
      c.advance(150);
      c.fg(LG);
      if (!before) c.fg(gap);
      c.advance(150);
      c.fg(LIVE_TV);
      const reply = c.ribbonControl('presentationContext');
      assert.equal(
        reply.generation,
        launch.request.params.cytvHome.generation,
        (before ? 'before press ' : 'after LG ') + gap
      );
      assert.equal(
        reply.eligible,
        true,
        'the watched tuner still supplies content'
      );
      assert.equal(c.homeCalls().length, 2);
    }
  }
});

test('#1182: an old or unrelated gap cannot grant Live TV routing', () => {
  for (const reason of [
    'expired',
    'original timeout',
    'other',
    'reset',
    'Back',
    'after LG expired',
    'after LG Back'
  ]) {
    const c = controller();
    c.fg(reason === 'other' ? 'com.example.video' : LIVE_TV);
    if (!reason.startsWith('after LG')) c.fg(COVER);
    if (reason === 'expired') {
      c.advance(2000);
      c.fg('');
      c.advance(500);
    }
    if (reason === 'reset') {
      c.reset();
      c.fg(COVER);
    }
    if (reason === 'original timeout') c.advance(2300);
    if (reason === 'Back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    if (reason === 'original timeout') c.advance(200);
    c.fg(LG);
    if (reason.startsWith('after LG')) {
      c.advance(2300);
      c.fg(COVER);
      if (reason === 'after LG Back')
        c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
      else c.advance(200);
      c.fg(LIVE_TV);
    }
    assert.notEqual(
      c.ribbonControl('presentationContext').generation,
      launch.request.params.cytvHome.generation,
      reason
    );
    assert.equal(c.homeCalls().length, 2);
  }
});

test('#1079: Helper distinguishes matching, stale and untagged contexts', () => {
  for (const match of [true, false, undefined]) {
    const c = controller();
    c.fg(LIVE_TV);
    c.command('diagnostics-start');
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    const generation = launch.request.params.cytvHome.generation;
    c.ribbonControl(
      'presentationContext',
      match === undefined
        ? {}
        : {
            pauseGeneration: generation + (match ? 0 : 1),
            pauseUntil: c.clock.Date.now() + 1400
          }
    );
    const request = c.logs.find((r) => r.trigger === 'launch-request');
    const contexts = c.logs.filter((r) => r.trigger === 'presentation-context');
    assert.equal(contexts[0].contextState, 'requested');
    assert.ok(
      contexts.every(
        (r) =>
          r.generationMatched === match &&
          r.launchSequence === request.launchSequence &&
          r.homeSequence === request.homeSequence
      )
    );
  }
});

test('#1229: one Live TV Home survives a brief LG and tuner transition', () => {
  for (const watched of [false, true]) {
    for (const gap of [null, '', COVER]) {
      let pauses = 0;
      const c = controller({
        apps: watched ? [LIVE_TV] : [],
        pausePlayback() {
          pauses++;
        }
      });
      c.fg(LIVE_TV);
      c.advance(7000);
      c.command('diagnostics-start');
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      const launch = c.homeCalls()[1];
      launch.reply();
      const generation = launch.request.params.cytvHome.generation;
      if (gap !== null) c.fg(gap);
      c.advance(150);
      c.fg(LG);
      c.fg(LG);
      c.advance(150);
      c.fg(LIVE_TV);
      const reply = c.ribbonControl('presentationContext', {
        pauseGeneration: generation,
        pauseUntil: c.clock.Date.now() + 1400
      });
      assert.equal(reply.generation, generation);
      assert.equal(pauses, 0);
      c.advance(12000);
      assert.equal(c.homeCalls().length, 2, 'no competing exit launch');
      const record = c.logs.find(
        (r) => r.trigger === 'foreground' && r.foreground === LG
      );
      assert.equal(record.openingKept, true);
      assert.equal(record.watchedExit, watched);
    }
  }
});
test('#1229: a brief tuner cover preserves one watched exit without a relay key', () => {
  for (const gap of [[COVER], ['', COVER], [COVER, '', COVER]]) {
    const c = controller({ apps: [LIVE_TV] });
    c.fg(LIVE_TV);
    c.advance(37000);
    c.command('diagnostics-start');
    for (const id of gap) {
      c.fg(id);
      c.advance(150);
    }
    assert.equal(c.homeCalls().length, 1, 'cover alone does not launch');
    c.fg(LG);
    const launch = c.homeCalls()[1];
    assert.equal(launch?.request.params.reason, 'return');
    launch.reply();
    c.fg(LG);
    c.advance(150);
    c.fg(LIVE_TV);
    c.advance(12000);
    assert.equal(c.homeCalls().length, 2);
    assert.equal(c.logs.filter((r) => r.watchedExit).length, 1);
  }
});

test('#1229: a tuner cover cannot extend the exit window or override LG selection', () => {
  for (const mode of [
    'expired',
    'other app',
    'reset',
    'long Back',
    'unwatched',
    'video',
    'no LG'
  ]) {
    const c = controller({
      apps: mode === 'unwatched' ? [] : [LIVE_TV, 'com.example.video']
    });
    c.fg(mode === 'video' ? 'com.example.video' : LIVE_TV);
    c.advance(7000);
    if (mode === 'long Back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    c.fg(COVER);
    c.advance(1000);
    if (mode === 'long Back')
      c.worker().stdout.emit('data', Buffer.from('BACK_UP\n'));
    if (mode === 'expired') {
      c.fg('');
      c.advance(1501);
      c.fg(COVER);
    }
    if (mode === 'other app') c.fg('other.app');
    if (mode === 'reset') c.reset();
    if (mode !== 'no LG') c.fg(LG);
    c.fg(LIVE_TV);
    c.advance(12000);
    assert.equal(c.homeCalls().length, 1, mode);
  }
});

test('#1229: LG and tuner cards cannot create or renew an opening', () => {
  for (const reason of [
    'no key',
    'Back',
    'reset',
    'changed',
    'expired',
    'consumed',
    'second bounce'
  ]) {
    const c = controller();
    c.fg(LIVE_TV);
    if (reason !== 'no key')
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    if (launch) launch.reply();
    c.advance(1600);
    c.fg(LG);
    if (reason === 'Back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (reason === 'reset') c.reset();
    if (reason === 'changed') c.fg('other.app');
    if (reason === 'expired') c.advance(900);
    if (reason === 'consumed') c.ribbonControl('presentationContext');
    if (reason === 'second bounce') {
      c.fg(LIVE_TV);
      c.fg(LG);
    }
    c.fg(LIVE_TV);
    if (launch)
      assert.notEqual(
        c.ribbonControl('presentationContext').generation,
        launch.request.params.cytvHome.generation,
        reason
      );
    assert.equal(c.homeCalls().length, launch ? 2 : 1, reason);
  }
  const c = controller({ apps: [LIVE_TV] });
  c.fg(LIVE_TV);
  c.advance(7000);
  c.fg(LG);
  assert.equal(
    c.homeCalls()[1].request.params.reason,
    'return',
    'ordinary watched exit remains available'
  );
});

test('#1182: a forwarded Magic panel key releases only the subscribed popup even without SSAP params', () => {
  for (const ordinary of [false, true]) {
    const c = controller();
    c.command('diagnostics-start');
    const grant = ordinary
      ? c.ribbonControl('handoffSession')
      : physicalPopup(c);
    observedCard(c, LG, undefined);
    assert(!c.files.has(handoffPath));
    c.advance(500);
    const down = c.clock.Date.now();
    c.advance(75);
    c.worker().stdout.emit('data', Buffer.from('PANEL ' + down + '\n'));
    const expected = {
      session: grant.session,
      generation: grant.generation,
      observedAt: down
    };
    assert.deepEqual(JSON.parse(c.files.get(handoffPath)), expected);
    assert.equal(c.popupObserver(), null);
    assert.equal(c.logs.at(-1).handoffState, 'published');
    c.worker().stdout.emit('data', Buffer.from('PANEL ' + (down + 1) + '\n'));
    assert.deepEqual(JSON.parse(c.files.get(handoffPath)), expected);
    assert.equal(c.calls.length, ordinary ? 1 : 2);
    assert(!JSON.stringify(c.logs).includes('PANEL '));
  }
});

test('#1182: stale or unowned panel keys cannot dismiss Home', () => {
  for (const mode of [
    'none',
    'expired',
    'future',
    'reopen',
    'dismiss',
    'reset',
    'blocked',
    'exit',
    'wait',
    'off'
  ]) {
    const c = controller();
    const grant = mode === 'none' ? null : physicalPopup(c);
    c.advance(500);
    const down = c.clock.Date.now();
    if (mode === 'reopen') physicalPopup(c);
    if (mode === 'dismiss') {
      c.files.set(
        handoffPath.replace('presentation-handoff', 'home-request'),
        JSON.stringify({
          id: 'f'.repeat(32),
          method: 'presentationDismissed',
          generation: grant.generation,
          expires: down + 5000
        })
      );
      c.advance(400);
      assert.equal(c.popupObserver(), null);
    }
    if (mode === 'reset') c.reset();
    if (mode === 'blocked') c.files.set(c.dir + 'blocked', 'stop');
    if (mode === 'exit')
      c.worker().stdout.emit('data', Buffer.from('EXIT 27\n'));
    if (mode === 'wait')
      c.worker().stdout.emit('data', Buffer.from('INPUT_WAIT\n'));
    if (mode === 'off') c.rpc('setHomeControl', false);
    c.advance(mode === 'expired' ? 1501 : 100);
    const at = mode === 'future' ? down + 101 : down;
    c.worker().stdout.emit('data', Buffer.from('PANEL ' + at + '\n'));
    assert(!c.files.has(handoffPath), mode);
  }
});

test('#1182: a confirmed Home Hub or AirPlay card uncovers only a new destination on the same display', () => {
  for (const id of ['airplay', 'com.webos.app.homeconnect']) {
    for (const mode of [
      'ordinary',
      'physical',
      'initial',
      'display',
      'wrong',
      'unbound',
      'unchanged'
    ]) {
      const c = controller();
      const grant =
        mode === 'ordinary'
          ? c.ribbonControl('handoffSession')
          : physicalPopup(c);
      const generation = ['ordinary', 'unbound'].includes(mode)
        ? undefined
        : grant.generation;
      if (mode !== 'initial')
        observedCard(c, mode === 'unchanged' ? id : LG, generation);
      c.popupObserver()({
        appId: id,
        generation: mode === 'wrong' ? generation + 1 : generation,
        displayId: mode === 'display' ? 1 : undefined,
        observedAt: c.clock.Date.now()
      });
      assert.equal(
        c.files.has(handoffPath),
        mode === 'ordinary' || mode === 'physical',
        id + ' ' + mode
      );
    }
  }
});

test('#1182: a verified settings overlay releases only the matching popup over its original card', () => {
  for (const mode of [
    'physical',
    'ordinary',
    'stale',
    'different',
    'initial',
    'display'
  ]) {
    const c = controller();
    const ordinary = mode === 'ordinary';
    const reply = ordinary
      ? c.ribbonControl('handoffSession')
      : physicalPopup(c);
    const generation = ordinary ? undefined : reply.generation;
    if (mode !== 'initial') observedCard(c, LG, generation);
    c.popupObserver()({
      appId: mode === 'different' ? LIVE_TV : LG,
      generation: mode === 'stale' ? generation + 1 : generation,
      displayId: mode === 'display' ? 1 : undefined,
      panelOverlay: 'com.palm.app.settings',
      observedAt: c.clock.Date.now()
    });
    assert.equal(
      c.files.has(handoffPath),
      ordinary || mode === 'physical',
      mode
    );
  }
});

test('IR Home from Live TV waits for the reported late LG foreground', () => {
  const c = controller();
  c.fg(LIVE_TV);
  irPress(c);
  c.advance(1200);
  assert.equal(c.homeCalls().length, 1, 'no early CYTV launch in #818');
  c.fg(COVER);
  c.advance(1100);
  assert.equal(c.homeCalls().length, 1, 'the transition cover is not LG Home');
  c.fg(LG);
  assert.equal(c.homeCalls().length, 2, 'launch immediately on LG Home');
  c.homeCalls()[1].reply();
  c.fg(HOME);
  c.advance(11000);
  assert.equal(c.homeCalls().length, 2, 'only one launch for this transition');
});
test('IR Home from Live TV falls back when LG Home is never reported', () => {
  const c = controller();
  c.fg(LIVE_TV);
  irPress(c);
  c.advance(2999);
  assert.equal(c.homeCalls().length, 1);
  c.advance(1);
  assert.equal(c.homeCalls().length, 2);
});
test('an embedded LG launcher can leave Live TV as the first or returning foreground', () => {
  for (const gap of [null, '', COVER]) {
    const c = controller();
    if (gap !== null) c.fg(LIVE_TV);
    irPress(c);
    if (gap !== null) c.fg(gap);
    c.fg(LIVE_TV);
    c.advance(3000);
    assert.equal(
      c.homeCalls().length,
      2,
      'one launch after the fallback delay'
    );
  }
});
test('leaving Live TV cancels a pending IR Home launch', () => {
  const c = controller();
  c.fg(LIVE_TV);
  irPress(c);
  c.advance(1200);
  c.fg('com.example.other');
  c.advance(3000);
  assert.equal(c.homeCalls().length, 1);
});
test('switching to Live TV through a cover cancels a different source’s IR Home', () => {
  const c = controller();
  c.fg('com.example.video');
  irPress(c);
  c.fg(COVER);
  c.fg(LIVE_TV);
  c.advance(3000);
  assert.equal(c.homeCalls().length, 1);
});
test('#687: retry once only for a persistent LG ribbon over the original YouTube card', () => {
  const source = 'youtube.leanback.v4';
  for (const twoPackage of [false, true])
    for (const scenario of [
      'persistent',
      'context',
      'missing',
      'disappeared',
      'navigate',
      'back',
      'late'
    ]) {
      const reads = [];
      const c = controller({
        twoPackage,
        homePopup(done, generation, origin) {
          assert.equal(origin, source);
          reads.push(c.clock.Date.now() - start);
          if (reads.length === 1 && scenario === 'missing') return done(null);
          if (reads.length === 2) {
            if (scenario === 'disappeared') return done(false);
            if (scenario === 'navigate') c.fg('com.example.other');
            if (scenario === 'back')
              c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
            if (scenario === 'late')
              return c.clock.setTimeout(() => done('ribbon'), 4000);
          }
          done('ribbon');
        }
      });
      c.fg(source);
      const start = c.clock.Date.now();
      irPress(c);
      // LG HOME appears at +488 ms without a scalar foreground change.
      c.advance(1022);
      assert.equal(c.homeCalls()[1].at - start, 700);
      c.homeCalls()[1].reply();
      c.advance(2500);
      if (scenario === 'context') c.ribbonControl('presentationContext');
      c.advance(7500);
      assert.equal(
        c.homeCalls().length,
        scenario === 'persistent' ? 3 : 2,
        scenario
      );
      if (scenario === 'persistent') {
        assert.equal(reads.length, 2);
        assert.ok(reads[1] >= 6700 && reads[1] < 10000);
        assert.ok(reads[1] - reads[0] >= 600);
      }
    }
});

test('IR Home recovers the reported late LG takeover with bounded retries', () => {
  const c = controller();
  c.fg('youtube.leanback.v4');
  irPress(c);
  c.advance(802);
  c.advance(725);
  c.homeCalls()[1].reply();
  c.advance(1509);
  c.fg(HOME);
  c.advance(2118);
  c.fg(LG);
  c.advance(599);
  assert.equal(c.homeCalls().length, 2);
  c.advance(401);
  assert.equal(c.homeCalls().length, 3);
  c.homeCalls()[2].reply();
  c.fg(HOME);
  c.advance(400);
  c.fg(LG);
  c.advance(1000);
  assert.equal(c.homeCalls().length, 4, 'at most two guard retries');
  c.homeCalls()[3].reply();
  c.advance(20000);
  assert.equal(c.homeCalls().length, 4);
});
test('IR Home waits for a cold launch and accepts a delayed successful reply', () => {
  const c = controller();
  c.fg('youtube.leanback.v4');
  irPress(c);
  c.advance(700);
  c.fg(LG);
  c.advance(7000);
  assert.equal(c.homeCalls().length, 2, 'no concurrent relaunch');
  assert(!c.logs.some((x) => x.event === 'launch-timeout'));
  c.homeCalls()[1].reply();
  c.fg(HOME);
  c.advance(20000);
  assert.equal(c.homeCalls().length, 2);
});
test('manual Home timeout keeps the worker alive and allows a new press', () => {
  const c = controller();
  let ended = false;
  c.worker().stdin.end = () => {
    ended = true;
  };
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.advance(15100);
  assert.equal(ended, false);
  assert(c.logs.some((x) => x.event === 'home-launch-failed'));
  c.homeCalls()[1].reply();
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(c.homeCalls().length, 3);
});
test('IR guard cancels on user navigation, lifecycle changes and explicit stock Home', () => {
  for (const action of [
    (c) => c.fg('com.example.other'),
    (c) => c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n')),
    (c) => c.rpc('openLGHome'),
    (c) => {
      c.rpc('setHomeControl', false);
      c.rpc('setHomeControl', true);
    },
    (c) => c.power({ state: 'Suspend' }),
    (c) => c.reset(),
    (c) => c.worker().stdout.emit('data', Buffer.from('IR_LOST\n'))
  ]) {
    const c = controller();
    c.fg('youtube.leanback.v4');
    irPress(c);
    c.advance(700);
    c.homeCalls()[1].reply();
    c.fg(HOME);
    action(c);
    c.fg(LG);
    c.advance(12000);
    assert.equal(c.homeCalls().length, 2, action.toString());
  }
});
test('Magic Home does not arm the IR recovery guard', () => {
  const c = controller();
  c.fg('youtube.leanback.v4');
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  c.homeCalls()[1].reply();
  c.fg(HOME);
  c.fg(LG);
  c.advance(12000);
  assert.equal(c.homeCalls().length, 2);
});
test('IR cold-load retry waits six seconds after request and expires at ten seconds', () => {
  const c = controller();
  c.fg('youtube.leanback.v4');
  irPress(c);
  c.advance(700);
  c.homeCalls()[1].reply();
  c.fg(LG);
  c.advance(5900);
  assert.equal(c.homeCalls().length, 2);
  c.advance(500);
  assert.equal(c.homeCalls().length, 3);
  c.homeCalls()[2].reply();
  c.advance(15000);
  assert.equal(c.homeCalls().length, 3, 'expiry prevents another cold retry');
});
test('IR recovery cancels when an in-flight request outlives emergency release', () => {
  const c = controller();
  c.fg('youtube.leanback.v4');
  irPress(c);
  c.advance(700);
  c.worker().stdout.emit('data', Buffer.from('EXIT 27\n'));
  c.homeCalls()[1].reply();
  c.fg(LG);
  c.advance(12000);
  assert.equal(c.homeCalls().length, 2);
});

const handoffPath =
  '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/presentation-handoff.json';
function physicalPopup(c, source = LG) {
  c.fg(source);
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  const launch = c.homeCalls().at(-1);
  launch.reply();
  const result = c.ribbonControl('presentationContext');
  assert.equal(result.generation, launch.request.params.cytvHome.generation);
  return result;
}
function observedCard(c, appId, generation) {
  c.popupObserver()({ appId, generation, observedAt: c.clock.Date.now() });
}
test('#1136: opt-in popup evidence distinguishes missing generation and an unknown player without granting either', () => {
  const c = controller();
  const states = () =>
    c.logs
      .filter((x) => x.trigger === 'popup-handoff')
      .map((x) => x.handoffState);
  physicalPopup(c);
  observedCard(c, 'youtube.leanback.v4', undefined);
  assert.deepEqual(states(), []);
  c.advance(1000);
  c.command('diagnostics-start');
  const { generation } = physicalPopup(c, 'stremio');
  const old = c.popupObserver();
  for (let i = 0; i < 30; i++)
    observedCard(c, 'youtube.leanback.v4', undefined);
  observedCard(c, 'stremio', generation);
  observedCard(c, 'com.example.privateplayer', generation);
  assert(!c.files.has(handoffPath));
  assert.deepEqual(states(), [
    'missing-generation',
    'baseline',
    'unsupported-player'
  ]);
  assert(!JSON.stringify(c.logs).includes('com.example.privateplayer'));
  assert(
    c.logs
      .filter((x) => x.trigger === 'popup-handoff')
      .every((x) => x.foreground === null)
  );
  c.advance(1000);
  const next = physicalPopup(c, 'stremio');
  old({ appId: 'youtube.leanback.v4', generation });
  observedCard(c, 'youtube.leanback.v4', generation);
  observedCard(c, 'stremio', next.generation);
  assert(!c.files.has(handoffPath));
  observedCard(c, 'youtube.leanback.v4', next.generation);
  assert.equal(
    JSON.parse(c.files.get(handoffPath)).generation,
    next.generation
  );
  assert.deepEqual(states().slice(3), [
    'wrong-generation',
    'baseline',
    'published'
  ]);
});
test('#1136: only the private observer reports a confirmed unbound card change', () => {
  const c = controller();
  const player = 'youtube.leanback.v4';
  const changes = () =>
    c.logs.filter((x) => x.handoffState === 'missing-generation-card-changed');
  physicalPopup(c);
  observedCard(c, 'com.example.private', undefined);
  observedCard(c, player, undefined);
  assert.equal(changes().length, 0);
  c.advance(1000);
  c.command('diagnostics-start');
  const { generation } = physicalPopup(c);
  const old = c.popupObserver();
  const overlay = { panelOverlay: 'com.palm.app.settings' };
  old({ ...overlay, appId: 'com.example.private' });
  observedCard(c, player, undefined);
  assert.equal(changes().length, 0);
  observedCard(c, 'com.example.private', undefined);
  old({ ...overlay, appId: player });
  assert.equal(changes().length, 0);
  assert(!c.files.has(handoffPath));
  c.fg(player);
  observedCard(c, 'com.example.private', undefined);
  old({ appId: player, displayId: 1 });
  assert.equal(changes().length, 0);
  for (let i = 0; i < 3; i++) observedCard(c, player, undefined);
  assert.equal(changes().length, 1);
  assert.equal(changes()[0].foreground, null);
  assert(!JSON.stringify(c.logs).includes('com.example.private'));
  observedCard(c, player, generation);
  assert.equal(c.logs.at(-1).handoffState, 'baseline');
  assert(!c.files.has(handoffPath));
  c.advance(1000);
  physicalPopup(c);
  old({ appId: player });
  observedCard(c, player, undefined);
  assert.equal(changes().length, 1);
  observedCard(c, 'com.example.private', undefined);
  c.command('diagnostics-stop');
  c.command('diagnostics-start');
  observedCard(c, player, undefined);
  assert.equal(changes().length, 1);
  assert(!c.files.has(handoffPath));
});
test('#1136: a delayed observation cannot enter a replacement recording', () => {
  const c = controller();
  c.command('diagnostics-start');
  const { generation } = physicalPopup(c);
  c.command('diagnostics-stop');
  c.command('diagnostics-start');
  observedCard(c, 'stremio', generation);
  assert(!c.logs.some((x) => x.trigger === 'popup-handoff'));
});
test('#1136: only a new streaming foreground hands off the current Home popup once', () => {
  for (const id of [
    'youtube.leanback.v4',
    'netflix',
    'amazon',
    'lovefilm.de'
  ]) {
    const c = controller();
    const reply = physicalPopup(c);
    assert.equal(reply.handoffSupported, true);
    c.fg(LG);
    c.fg(HOME);
    c.fg('');
    assert(!c.files.has(handoffPath));
    c.fg(id);
    assert(
      !c.files.has(handoffPath),
      'scalar foreground has no popup identity'
    );
    observedCard(c, LG, reply.generation);
    observedCard(c, id, reply.generation);
    const expected = {
      session: reply.session,
      generation: reply.generation,
      observedAt: c.clock.Date.now()
    };
    assert.deepEqual(JSON.parse(c.files.get(handoffPath)), expected);
    c.advance(500);
    c.fg('netflix');
    assert.deepEqual(JSON.parse(c.files.get(handoffPath)), expected);
    assert.equal(c.homeCalls().length, 2);
    assert(!JSON.stringify(c.logs).includes(reply.session));
  }
});
test('#1136: an ordinary launch gets a fresh grant without a physical Home press', () => {
  const c = controller();
  c.fg(LG);
  const first = c.ribbonControl('handoffSession');
  const second = c.ribbonControl('handoffSession');
  assert.equal(second.handoffSupported, true);
  assert.notEqual(first.session, second.session);
  observedCard(c, LG);
  observedCard(c, 'netflix');
  assert.equal(JSON.parse(c.files.get(handoffPath)).session, second.session);
});
test('#1136: ordinary cold Home may request a handoff before the input relay is ready', () => {
  const c = controller({ deferStartup: true });
  c.homeCalls()[0].reply();
  c.fg(LG);
  assert.equal(c.ribbonControl('handoffSession'), null);
  c.worker().stdout.emit('data', Buffer.from('READY\n'));
  c.advance(400);
  observedCard(c, LG);
  observedCard(c, 'amazon');
  assert(c.files.has(handoffPath));
});
test('#1136: foregrounding the popup before the context reply preserves its original player', () => {
  for (const mode of ['ordinary', 'physical', 'windows']) {
    const c = controller();
    c.fg('netflix');
    let generation;
    if (mode !== 'ordinary') {
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      const launch = c.homeCalls().at(-1);
      generation = launch.request.params.cytvHome.generation;
      launch.reply();
    }
    if (mode === 'windows') c.fg(null, { appId: 'netflix', generation });
    else c.fg(HOME);
    const reply = c.ribbonControl(
      mode === 'ordinary' ? 'handoffSession' : 'presentationContext'
    );
    if (generation !== undefined) assert.equal(reply.generation, generation);
    c.fg(null, { appId: 'netflix', generation });
    assert(!c.files.has(handoffPath), mode);
    observedCard(c, 'netflix', generation);
    assert(!c.files.has(handoffPath), mode);
    observedCard(c, 'amazon', generation);
    assert(c.files.has(handoffPath), mode);
  }
});
test('#1136: the original player and unverified foreground cannot dismiss Home', () => {
  for (const id of [
    'netflix',
    LG,
    LIVE_TV,
    COVER,
    'com.webos.app.hdmi2',
    'com.webos.app.settings',
    null
  ]) {
    const c = controller();
    physicalPopup(c, 'netflix');
    c.fg(HOME);
    c.fg(id);
    assert(!c.files.has(handoffPath), id);
  }
});
test('#1136: a verified card underneath the same popup is independent of Home routing', () => {
  const c = controller();
  const reply = physicalPopup(c);
  c.fg(null, { appId: 'amazon', generation: reply.generation + 1 });
  assert(!c.files.has(handoffPath));
  observedCard(c, LG, reply.generation);
  observedCard(c, 'amazon');
  observedCard(c, 'amazon', reply.generation + 1);
  c.popupObserver()({
    appId: 'amazon',
    generation: reply.generation,
    displayId: 1,
    observedAt: c.clock.Date.now()
  });
  c.fg(null, { appId: 'amazon', generation: reply.generation });
  assert(!c.files.has(handoffPath));
  observedCard(c, 'amazon', reply.generation);
  assert.equal(
    JSON.parse(c.files.get(handoffPath)).generation,
    reply.generation
  );
});
test('#1136: late LG foreground leaves the popup watching for its next shortcut', () => {
  const c = controller();
  const { generation } = physicalPopup(c, 'netflix');
  c.fg(HOME);
  const observe = c.popupObserver();
  observe({ appId: 'netflix', generation });
  c.fg(LG);
  assert.equal(c.popupObserver(), observe);
  observedCard(c, 'amazon', generation);
  assert.equal(c.popupObserver(), null);
  assert.equal(JSON.parse(c.files.get(handoffPath)).generation, generation);
});
test('#1136: a reopened Home ignores delayed scalar, old observer and first snapshot', () => {
  const c = controller();
  const first = physicalPopup(c);
  const old = c.popupObserver();
  observedCard(c, LG, first.generation);
  c.advance(1000);
  const { generation } = physicalPopup(c);
  assert.notEqual(generation, first.generation);
  old({
    appId: 'netflix',
    generation: first.generation,
    observedAt: c.clock.Date.now()
  });
  c.fg('netflix');
  observedCard(c, 'netflix', generation);
  assert(!c.files.has(handoffPath));
  c.fg('com.webos.app.settings');
  observedCard(c, 'netflix', generation);
  assert(!c.files.has(handoffPath));
  observedCard(c, 'amazon', generation);
  assert.equal(JSON.parse(c.files.get(handoffPath)).generation, generation);
});
test('#1136: revoked presentations never signal an external launch', () => {
  for (const stop of [
    (c) => c.reset(),
    (c) => c.power({ state: 'Suspend' }),
    (c) => c.rpc('setHomeControl', false),
    (c) => c.worker().stdout.emit('data', Buffer.from('INPUT_WAIT\n')),
    (c) => c.worker().stdout.emit('data', Buffer.from('HOME\n')),
    (c) => c.files.set(c.dir + 'blocked', 'stopped')
  ]) {
    const c = controller();
    const { generation } = physicalPopup(c);
    const old = c.popupObserver();
    observedCard(c, LG, generation);
    stop(c);
    old({ appId: 'netflix', generation, observedAt: c.clock.Date.now() });
    c.fg('netflix');
    assert(!c.files.has(handoffPath));
  }
});
const preservedSource = 'youtube.leanback.v4';
const capable = {
  id: HOME,
  type: 'web',
  defaultWindowType: 'popup',
  handlesRelaunch: true,
  transparent: true,
  cytvPreparesHome: true
};

function prepareController({
  source = preservedSource,
  bound = true,
  info = capable,
  ...options
} = {}) {
  return controller({
    bound,
    homeManifest: info,
    startupForeground: (done) => done(source),
    ...options
  });
}
test('after READY Helper issues one ordinary SAM preload for an opt-in Home over any preserved external app', () => {
  for (const source of [
    preservedSource,
    'com.webos.app.hdmi2',
    'com.example.video'
  ]) {
    const c = prepareController({ source, deferStartup: true });
    assert.deepEqual(c.homeCalls(), []);
    c.fg(source);
    c.worker().stdout.emit('data', Buffer.from('READY\nREADY\n'));
    const requests = c.homeCalls().map((call) => call.request);
    assert.equal(requests.length, 1);
    const generation = requests[0].params.cytvPrepareGeneration;
    assert.ok(Number.isSafeInteger(generation));
    assert.deepEqual(requests[0], {
      id: HOME,
      preload: 'full',
      params: { cytvPrepareHome: true, cytvPrepareGeneration: generation }
    });
    assert.ok(
      !c.endpoints.some(
        (uri) =>
          uri.includes('/dev/') ||
          uri.endsWith('/running') ||
          uri.endsWith('/closeByAppId')
      )
    );
    const context = c.ribbonControl('presentationContext');
    assert.equal(context.generation, generation);
    assert.match(context.session, /^[a-f0-9]{32}$/);
    assert.equal(
      c.ribbonControl('ribbonSession').returnValue,
      false,
      'legacy companion cannot acquire the preparation session'
    );
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    assert.equal(c.homeCalls()[1].request.params.cytvHome.reason, 'home');
    assert.equal(c.homeCalls()[1].request.preload, undefined);
    assert.notEqual(
      c.ribbonControl('presentationContext').session,
      context.session
    );
  }
});
test('Home preparation requires a bound relay, external foreground and opt-in popup, retaining ordinary cold Home', () => {
  for (const options of [
    { bound: false },
    { source: HOME },
    { source: 'com.local.nativehome' },
    { source: 'com.cleanyourtv.screensaver' },
    { info: null },
    { info: { ...capable, cytvPreparesHome: false } },
    { info: { ...capable, type: 'native' } },
    { info: { ...capable, id: 'another.app' } }
  ]) {
    const c = prepareController(options);
    assert.equal(c.homeCalls().length, 0);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    assert.equal(c.homeCalls().length, 1);
    assert.equal(c.homeCalls()[0].request.preload, undefined);
  }
});
test('a late source confirmation after Stop, Home, owner switch, disable, source switch or timeout cannot preload', () => {
  for (const interrupt of [
    'Stop',
    'Home',
    'source',
    'timeout',
    'generation',
    'owner',
    'disable'
  ]) {
    let count = 0,
      deliver;
    const c = prepareController({
      startupForeground: (done) => {
        if (++count === 1) done(preservedSource);
        else deliver = done;
      }
    });
    assert.equal(typeof deliver, 'function');
    if (interrupt === 'Stop')
      c.files.set(c.dir + 'control.json', JSON.stringify({ cmd: 'stop' }));
    if (interrupt === 'Home')
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    if (interrupt === 'source') c.fg('com.example.other');
    if (interrupt === 'timeout') c.advance(5000);
    if (interrupt === 'generation')
      c.files.set(c.dir + 'stop-generation', 'S' + '2'.repeat(32));
    if (interrupt === 'owner') c.files.set(c.dir + 'controller.pid', '999');
    if (interrupt === 'disable') c.rpc('setHomeControl', false);
    deliver(preservedSource);
    assert.equal(
      c.homeCalls().filter((x) => x.request.preload).length,
      0,
      interrupt
    );
  }
});
test('Stop or visit LG revokes a passive window without sending a cancellation launch or claiming a legacy popup', () => {
  for (const timing of ['pending', 'accepted', 'timed-out']) {
    for (const action of ['Stop', 'visitLG', 'generation', 'disable']) {
      const c = prepareController();
      const preload = c.homeCalls()[0];
      const initial = c.ribbonControl('presentationContext');
      assert.match(initial.session, /^[a-f0-9]{32}$/);
      if (timing === 'accepted') preload.reply();
      if (timing === 'timed-out') c.advance(3200);
      if (action === 'Stop') c.command('stop');
      if (action === 'visitLG') {
        c.rpc('openLGHome');
        c.calls.find((call) => call.id === LG).reply();
      }
      if (action === 'disable') c.rpc('setHomeControl', false);
      if (action === 'generation')
        c.files.set(c.dir + 'stop-generation', 'S' + '2'.repeat(32));
      const later = c.ribbonControl('presentationContext');
      preload.reply();
      assert.ok(!later || later.session !== initial.session, action);
      const final = c.ribbonControl('presentationContext');
      assert.ok(!final || final.session !== initial.session, action);
      assert.equal(c.homeCalls().length, 1, action);
      assert.ok(
        !c.endpoints.some(
          (uri) => uri.includes('/dev/') || uri.endsWith('/running')
        )
      );
      if (action === 'Stop')
        assert.ok(!c.endpoints.some((uri) => uri.endsWith('/closeByAppId')));
    }
  }
});
test('SAM refusal retires the passive grant, ordinary physical activation still works', () => {
  const c = prepareController();
  const generation = c.homeCalls()[0].request.params.cytvPrepareGeneration;
  c.homeCalls()[0].reply(false);
  assert.notEqual(
    c.ribbonControl('presentationContext').generation,
    generation
  );
  c.worker().stdout.emit('data', Buffer.from('HOME\n'));
  assert.equal(c.homeCalls()[1].request.params.cytvHome.reason, 'home');
});

test('expired preparation cannot mint an old companion grant or close another popup on a later Stop', () => {
  const c = prepareController();
  c.advance(3100);
  assert.equal(c.ribbonControl('presentationContext').session, null);
  assert.equal(c.ribbonControl('ribbonSession').returnValue, false);
  c.command('stop');
  assert.ok(!c.endpoints.some((uri) => uri.endsWith('/closeByAppId')));
});

function popupPress(homePopup) {
  const c = controller({ homePopup });
  c.fg('youtube.leanback.v4');
  irPress(c);
  c.advance(83);
  c.fg(LG);
  c.advance(180);
  c.homeCalls()[1].reply();
  return c;
}

test('C6: visible popup over LG vetoes retries without diagnostics or fast recovery', () => {
  let queries = 0;
  const c = popupPress((done) => {
    queries++;
    done(true);
  });
  c.advance(5700);
  assert(queries > 0 && queries <= 7, 'bounded early popup checks');
  c.advance(5000);
  assert.equal(c.homeCalls().length, 2, 'only startup and physical press');
  assert(queries <= 10, 'stay within the previous steady popup query budget');
  const total = queries;
  c.advance(20000);
  assert.equal(queries, total);
});
test('LG takes over after a popup veto without changing the primary app id', () => {
  let visible = true;
  const c = popupPress((done) => done(visible));
  c.advance(6500);
  assert.equal(c.homeCalls().length, 2);
  visible = false;
  c.advance(1800);
  assert.equal(c.homeCalls().length, 3);
  c.homeCalls()[2].reply();
  c.advance(15000);
  assert.equal(c.homeCalls().length, 3);
});
test('unavailable window info retains bounded IR recovery', () => {
  const c = popupPress((done) => done(null));
  c.advance(6500);
  assert.equal(c.homeCalls().length, 3);
});
for (const cancel of [
  'reset',
  'navigation',
  'expiry',
  'new press',
  'superseded foreground'
]) {
  test('late popup reply after ' + cancel + ' cannot retry Home', () => {
    let resolve;
    const c = popupPress((done) => {
      resolve = done;
    });
    c.advance(6200);
    assert.equal(typeof resolve, 'function');
    if (cancel === 'reset') c.reset();
    if (cancel === 'navigation') c.fg('other.app');
    if (cancel === 'expiry') c.advance(4000);
    if (cancel === 'new press') irPress(c);
    if (cancel === 'superseded foreground') {
      c.fg(HOME);
      c.fg(LG);
    }
    resolve(false);
    assert.equal(c.homeCalls().length, 2);
  });
}

const irChannel =
  '/media/developer/apps/usr/palm/services/com.gathin.tvhome.renewal/state/home-control/ribbon-';
function requestIrContext(c, id = 'a'.repeat(32)) {
  c.files.set(
    irChannel + 'request.json',
    JSON.stringify({
      id,
      method: 'presentationContext',
      expires: 6000
    })
  );
  c.files.delete(irChannel + 'response.json');
}
test('#1079: one pause for the same watched app, never after Back, Stop, a stale launch or a source switch', () => {
  for (const outcome of [
    'app',
    'stale',
    'back',
    'switch',
    'stop',
    'expired',
    'ribbon',
    'hdmi',
    'live',
    'unknown',
    'reset',
    'refused'
  ]) {
    let pauses = 0;
    const c = controller({
      apps: ['com.example.video', LIVE_TV],
      pausePlayback() {
        pauses++;
        return outcome !== 'refused';
      }
    });
    const id =
      {
        hdmi: 'com.webos.app.hdmi1',
        live: LIVE_TV,
        unknown: 'com.other.unknown'
      }[outcome] || 'com.example.video';
    c.fg(id);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    const generation = launch.request.params.cytvHome.generation;
    if (outcome === 'switch') c.fg('com.other.video');
    if (outcome === 'reset') c.reset();
    if (outcome === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (outcome === 'stop')
      c.worker().stdout.emit('data', Buffer.from('EXIT 27\n'));
    const request =
      outcome === 'ribbon'
        ? {}
        : {
            pauseGeneration: generation + (outcome === 'stale' ? 1 : 0),
            pauseUntil: outcome === 'expired' ? 1001 : 2400
          };
    const first = c.ribbonControl('presentationContext', request);
    c.ribbonControl('presentationContext', request);
    if (outcome === 'app' || outcome === 'refused')
      assert.equal(first.eligible, true);
    assert.equal(pauses, ['app', 'refused'].includes(outcome) ? 1 : 0, outcome);
  }
});

test('#1228: only the same watched LG browser receives a single early Pause', () => {
  const browser = 'com.webos.app.browser';
  for (const mode of [
    'browser',
    'other',
    'unwatched',
    'live',
    'hdmi',
    'switch',
    'back',
    'expired',
    'stale',
    'mixed',
    'reset',
    'stop'
  ]) {
    let pauses = 0;
    const c = controller({
      apps:
        mode === 'unwatched'
          ? ['other.app']
          : [browser, 'other.app', LIVE_TV, 'com.webos.app.hdmi1'],
      pausePlayback() {
        pauses++;
        return true;
      }
    });
    c.fg(
      { other: 'other.app', live: LIVE_TV, hdmi: 'com.webos.app.hdmi1' }[
        mode
      ] || browser
    );
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    const generation = launch.request.params.cytvHome.generation;
    if (mode === 'switch') c.fg('other.app');
    if (mode === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (mode === 'stop')
      c.worker().stdout.emit('data', Buffer.from('EXIT 27\n'));
    if (mode === 'reset') c.reset();
    const request = {
      browserPauseGeneration: generation,
      pauseUntil: mode === 'expired' ? 1001 : 2400
    };
    if (mode === 'mixed') request.pauseGeneration = generation;
    if (mode === 'stale') request.browserPauseGeneration++;
    const result = c.ribbonControl('presentationContext', request);
    if (mode === 'stale' || mode === 'mixed')
      assert.equal(result.superseded, true, mode);
    if (mode === 'other')
      assert.equal(
        result.eligible,
        true,
        'ordinary presentation still allowed'
      );
    c.ribbonControl('presentationContext', request);
    assert.equal(pauses, mode === 'browser' ? 1 : 0, mode);
  }
});

test('#1121: late browser-only reads preserve a pending YouTube Home without pausing', () => {
  for (const [gap, firstAck, nextAck] of [
    [13431, 78, 102],
    [12608, 102, 68]
  ]) {
    let pauses = 0;
    const player = 'youtube.leanback.v4';
    const c = controller({
      apps: [player],
      pausePlayback() {
        pauses++;
        return true;
      }
    });
    c.fg(player);
    function press(delay) {
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      const launch = c.homeCalls().at(-1);
      c.advance(delay);
      launch.reply();
      return launch.request.params.cytvHome.generation;
    }
    const first = press(firstAck);
    c.advance(gap - firstAck);
    const second = press(nextAck);
    assert.ok(second > first);
    // Model WAM finishing cold startup after the next press.
    const read = (id, extra = {}) =>
      c.ribbonControl('presentationContext', {
        browserPauseGeneration: id,
        pauseUntil: c.clock.Date.now() + 1500,
        ...extra
      });
    assert.equal(
      read(first, { pauseGeneration: first }).pendingGeneration,
      undefined
    );
    const stale = read(first);
    assert.equal(stale.superseded, true);
    assert.equal(stale.returnValue, false);
    assert.equal(stale.session, undefined);
    assert.equal(stale.pendingGeneration, second);
    assert.equal(read(second).generation, second);
    assert.equal(read(first).pendingGeneration, undefined);
    assert.equal(pauses, 0);
  }
});

test('#1079: a delayed fullscreen lookup leaves one Pause for the next physical Home', () => {
  let pauses = 0;
  const c = controller({
    pausePlayback() {
      pauses++;
      return true;
    }
  });
  c.fg('com.example.video');
  function press() {
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls().at(-1);
    c.advance(144);
    launch.reply();
    return {
      pauseGeneration: launch.request.params.cytvHome.generation,
      pauseUntil: c.clock.Date.now() + 1500
    };
  }
  // Both launches were accepted before Helper read the first window request.
  const first = press();
  const second = press();
  const stale = c.ribbonControl('presentationContext', first);
  assert.equal(pauses, 0);
  const current = c.ribbonControl('presentationContext', second);
  assert.equal(current.generation, second.pauseGeneration);
  assert.equal(pauses, 1);
  assert.equal(stale.superseded, true);
  assert.equal(stale.session, undefined);
  assert.equal(stale.pendingGeneration, second.pauseGeneration);
  c.ribbonControl('presentationContext', second);
  assert.equal(pauses, 1);
});

test('#1079: a Live TV foreground read may finish during the next Home launch', () => {
  for (const action of ['pending', 'expired', 'refused']) {
    let finish;
    const c = controller({
      foregroundRead(done) {
        finish = done;
      }
    });
    c.fg(LIVE_TV);
    function press(ok) {
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
      const launch = c.homeCalls().at(-1);
      c.advance(139);
      launch.reply(ok);
      return launch.request.params.cytvHome.generation;
    }
    const first = press(true);
    assert.equal(
      c.ribbonControl('presentationContext', {
        pauseGeneration: first,
        pauseUntil: c.clock.Date.now() + 1500
      }),
      null
    );
    const second = press(action !== 'refused');
    assert.ok(second > first);
    if (action === 'expired') c.advance(2600);
    finish(LIVE_TV);
    const reply = JSON.parse(c.files.get(irChannel + 'response.json'));
    assert.equal(reply.superseded, true);
    assert.equal(reply.session, undefined);
    assert.equal(
      reply.pendingGeneration,
      action === 'pending' ? second : undefined,
      action
    );
  }
});

test('#1079: a late Pause reply keeps the original press and launch in the capture', () => {
  const replies = [];
  const c = controller({
    pausePlayback(done) {
      replies.push(done);
      return true;
    }
  });
  c.command('diagnostics-start');
  c.fg('com.example.video');
  const times = [];
  for (let i = 0; i < 2; i++) {
    times.push(c.clock.Date.now());
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls().at(-1);
    launch.reply();
    c.ribbonControl('presentationContext', {
      pauseGeneration: launch.request.params.cytvHome.generation,
      pauseUntil: c.clock.Date.now() + 1500
    });
    c.advance(2000);
  }
  assert.equal(replies.length, 2);
  const sent = c.logs.filter((r) => r.pauseState === 'sent');
  assert.notEqual(sent[0].launchSequence, sent[1].launchSequence);
  for (const i of [1, 0]) {
    replies[i](i ? 'acknowledged' : 'refused');
    const end = c.logs.at(-1);
    assert.deepEqual(
      [end.homeSequence, end.launchSequence, end.sinceHomeMs],
      [
        sent[i].homeSequence,
        sent[i].launchSequence,
        c.clock.Date.now() - times[i]
      ]
    );
  }
});

test('#1079: a brief empty foreground during cold Home does not revoke the physical press', () => {
  for (const next of [
    HOME,
    'com.example.video',
    'another.app',
    'late',
    'reset',
    'back',
    'gap back'
  ]) {
    const c = controller();
    c.fg('com.example.video');
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    if (next === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    c.fg('');
    if (next === 'reset') c.reset();
    if (next === 'gap back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    c.advance(next === 'late' ? 2600 : 150);
    if (next !== 'gap back')
      c.fg(
        ['back', 'late', 'reset'].includes(next) ? 'com.example.video' : next
      );
    const reply = c.ribbonControl('presentationContext');
    assert.equal(
      reply.generation === launch.request.params.cytvHome.generation,
      next === HOME || next === 'com.example.video',
      next
    );
    assert.equal(reply.eligible, next === 'com.example.video', next);
    assert.equal(c.homeCalls().length, 2);
  }
});
test('#1277: a slow full-screen Magic Home survives only its own empty transition', () => {
  const video = 'youtube.leanback.v4';
  const card = {
    id: HOME,
    type: 'web',
    defaultWindowType: 'card',
    cytvHomeWindow: 'fullscreen',
    transparent: false,
    handlesRelaunch: true
  };
  for (const mode of [
    'recording',
    'delayed-cutoff',
    'delayed-event',
    'delayed-expired',
    'delayed-popup',
    'late-home',
    'expired',
    'other',
    'source',
    'lg',
    'cover',
    'back',
    'reset',
    'sleep',
    'input',
    'new-press',
    'stale',
    'generic',
    'expired-request',
    'unaccepted',
    'ir',
    'popup',
    'unknown',
    'stock',
    'stop',
    'off',
    'late-ack',
    'duplicate',
    'tuner',
    'hdmi',
    'conflicting-read',
    'null-subscription',
    'late-timer',
    'late-event'
  ]) {
    let pauses = 0;
    const c = controller({
      homeManifest:
        mode === 'popup' || mode === 'delayed-popup'
          ? { ...card, defaultWindowType: 'popup' }
          : mode === 'unknown'
            ? null
            : card,
      apps: [video],
      pausePlayback() {
        pauses++;
        return true;
      },
      // Empty scalar reads become null in screen-watch. They never establish
      // playback or decoder availability.
      foregroundRead: (done) =>
        done(mode === 'conflicting-read' ? 'other.app' : null)
    });
    const send = (key) =>
      c.worker().stdout.emit('data', Buffer.from(key + '\n'));
    c.fg(
      { stock: LG, tuner: LIVE_TV, hdmi: 'com.webos.app.hdmi1' }[mode] || video
    );
    send(mode === 'ir' ? 'IRHOME' : 'HOME');
    if (mode === 'ir') c.advance(700);
    const launch = c.homeCalls()[1];
    const generation = launch.request.params.cytvHome.generation;
    const at = (ms) => c.advance(launch.at + ms - 43 - c.clock.Date.now());
    at(1743);
    c.fg(mode === 'null-subscription' ? null : '');
    at(2065);
    if (mode !== 'unaccepted' && mode !== 'late-ack') launch.reply();
    // The WAM lookup or a subscription callback can run before the first
    // overdue gap timer after a stall. Keep the original dispatch deadline.
    if (mode.startsWith('delayed-')) {
      c.delayTimers(2650 - 2065);
      if (mode !== 'delayed-cutoff') c.fg('');
    } else at(3300);
    if (mode === 'late-ack') launch.reply();
    if (mode === 'stop') send('EXIT 27 triple-home');
    if (mode === 'off') c.rpc('setHomeControl', false);
    if (mode === 'duplicate') c.fg('');
    if (mode === 'back') send('BACK_DOWN');
    if (mode === 'reset') c.reset();
    if (mode === 'sleep') c.power({ state: 'Suspend' });
    if (mode === 'input') send('INPUT_WAIT');
    if (mode === 'new-press') send('HOME');
    if (mode === 'other') c.fg('other.app');
    if (mode === 'source') c.fg(video);
    if (mode === 'lg') c.fg(LG);
    if (mode === 'cover') c.fg(COVER);
    if (mode === 'late-home') c.fg(HOME);
    if (mode === 'delayed-expired') at(10200);
    else if (mode !== 'delayed-cutoff')
      at(mode === 'expired' || mode === 'duplicate' ? 10613 : 8461);
    function lookup() {
      return c.ribbonControl(
        'presentationContext',
        mode === 'generic'
          ? {}
          : {
              browserPauseGeneration: generation + (mode === 'stale' ? 1 : 0),
              pauseUntil:
                c.clock.Date.now() + (mode === 'expired-request' ? -1 : 1500)
            }
      );
    }
    if (mode === 'late-timer' || mode === 'late-event') c.delayTimers(1700);
    if (mode === 'late-event') c.fg(HOME);
    const reply = lookup();
    if (
      ['delayed-event', 'delayed-cutoff', 'recording', 'late-home'].includes(
        mode
      )
    ) {
      assert.equal(reply.generation, generation, mode);
      assert.match(reply.session, /^[a-f0-9]{32}$/);
      assert.equal(reply.content, null);
      assert.equal(reply.eligible, false);
      at(8908);
      assert.equal(lookup().generation, generation);
      assert.equal(c.homeCalls().length, 2);
    } else {
      assert.notEqual(reply && reply.generation, generation, mode);
    }
    assert.equal(pauses, 0, mode);
  }
});

test('#1179: a fresh physical press survives the reply to a superseded launch', () => {
  for (const key of ['HOME', 'IRHOME']) {
    const c = controller();
    c.fg('com.example.video');
    const press = () => c.worker().stdout.emit('data', Buffer.from(key + '\n'));
    press();
    c.advance(750);
    const previous = c.homeCalls()[1];
    c.fg('com.example.other');
    press();
    c.advance(750);
    assert.equal(c.homeCalls().length, 2, 'serialize SAM requests');
    previous.reply();
    assert.equal(c.homeCalls().length, 3, key);
    const next = c.homeCalls()[2];
    assert.notEqual(
      next.request.params.cytvHome.generation,
      previous.request.params.cytvHome.generation
    );
    next.reply();
    c.advance(3000);
    assert.equal(c.homeCalls().length, 3);
  }
});

test('#1179: delayed Home belongs only to the same live relay and foreground', () => {
  for (const action of [
    'back',
    'sleep',
    'input',
    'emergency',
    'reset',
    'app',
    'visible',
    'off',
    'expired',
    'timeout',
    'same'
  ]) {
    const c = controller();
    const send = (line) =>
      c.worker().stdout.emit('data', Buffer.from(line + '\n'));
    c.fg('com.example.video');
    send('HOME');
    if (action !== 'same') c.fg('com.example.other');
    send('HOME');
    if (action === 'back') send('BACK_DOWN');
    if (action === 'sleep') c.power({ state: 'Suspend' });
    if (action === 'input') send('INPUT_WAIT');
    if (action === 'emergency') send('EXIT 27 triple-home');
    if (action === 'reset') c.reset();
    if (action === 'app') c.fg('com.example.third');
    if (action === 'visible') c.fg(HOME);
    if (action === 'off') {
      c.rpc('setHomeControl', false);
      c.rpc('setHomeControl', true);
    }
    if (action === 'expired') c.advance(2501);
    if (action === 'timeout') c.advance(15100);
    c.homeCalls()[1].reply();
    c.advance(800);
    assert.equal(c.homeCalls().length, 2, action);
  }
});

test('#1179: a repeated press cannot disconnect the live Magic context watch', () => {
  let notify;
  const c = controller({
    watchChannelRecord(dir, kind, changed) {
      notify = changed;
      const watch = new E();
      watch.close = () => {};
      return watch;
    }
  });
  c.fg(LG);
  c.worker().stdout.emit('data', Buffer.from('HOME\nHOME\n'));
  requestIrContext(c);
  notify();
  assert(c.files.has(irChannel + 'response.json'));
  c.homeCalls()[1].reply();
  assert.equal(c.homeCalls().length, 2);
});

test('#1179: a press on the same screen supersedes only an explicitly rejected wake', () => {
  for (const outcome of ['rejected', 'accepted', 'timeout', 'stop', 'popup']) {
    const c = controller();
    c.power({ state: 'Standby' });
    c.fg(LG);
    c.power({ state: 'Active' });
    c.advance(1600);
    assert.equal(c.homeCalls()[1].request.params.reason, 'wake');
    c.advance(2000);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    if (outcome === 'stop')
      c.files.set(c.dir + 'control.json', '{"cmd":"stop"}');
    if (outcome === 'popup') c.fg(LG, { appId: LG });
    if (outcome === 'timeout') c.advance(1100);
    c.homeCalls()[1].reply(outcome === 'accepted');
    if (outcome !== 'rejected') {
      assert.equal(c.homeCalls().length, 2, outcome);
      continue;
    }
    assert.equal(c.homeCalls().length, 3);
    assert.equal(c.homeCalls()[2].request.params.cytvHome.reason, 'home');
    c.homeCalls()[2].reply();
    c.advance(30000);
    assert.equal(c.homeCalls().length, 3);
  }
});

test('#1179: confirmed wake takeover retries once without the five-second cold wait', () => {
  for (const visible of [false, null, true, 'other']) {
    const c = controller({ homePopup: (done) => done(visible) });
    c.resume();
    c.homeCalls()[1].reply();
    c.fg(HOME);
    c.advance(100);
    c.fg(LG);
    c.advance(1499);
    assert.equal(c.homeCalls().length, 2);
    c.advance(401);
    if (visible === true || visible === 'other') {
      c.advance(30000);
      assert.equal(c.homeCalls().length, 2);
      continue;
    }
    assert.equal(c.homeCalls().length, 3, 'confirmed LG takeover');
    c.homeCalls()[2].reply();
    c.advance(4800);
    assert.equal(c.homeCalls().length, 3, 'subsequent cold retry still waits');
  }
});

test('#1179: a brief empty boot snapshot between cover and LG Home needs a fresh startup decision', () => {
  for (const target of [LG, 'com.example.video', 'sleep', 'reset']) {
    let reply;
    const c = controller({
      deferStartup: true,
      startupForeground: (done) => {
        reply = done;
      }
    });
    c.fg(COVER);
    c.fg('');
    if (target === 'sleep') c.power({ state: 'Standby' });
    if (target === 'reset') c.reset();
    c.fg(LG);
    reply(target === 'com.example.video' ? target : LG);
    assert.equal(c.homeCalls().length, target === LG ? 1 : 0, target);
  }
});

test('#1179: an empty boot snapshot cannot authorize an older launch reply', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    },
    foregroundRead: (done) => done('com.example.video')
  });
  c.fg(COVER);
  c.fg('');
  reply(LG);
  assert.equal(c.homeCalls().length, 0);
  c.advance(200);
  assert(c.worker(), 'fresh app stays in front while the relay starts');
  assert.equal(c.homeCalls().length, 0);
});

test('#1179: a blank subscription cannot discard a fresh player at boot', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    }
  });
  c.fg(COVER);
  c.fg('');
  reply('com.example.video');
  assert(c.worker(), 'do not delay Home input while a player is known');
  c.fg(LG);
  c.advance(400);
  assert.equal(c.homeCalls().length, 0);
});

test('#1179: Magic Home handles atomic request before heartbeat with polling fallback', () => {
  for (const mode of ['notify', 'error', 'timeout', 'unsupported', 'stop']) {
    let notify,
      closed = 0;
    const watch = new E();
    watch.close = () => closed++;
    const c = controller({
      watchChannelRecord(dir, kind, changed) {
        if (mode === 'unsupported') throw Error('unavailable');
        assert.equal(kind, 'ribbon-request');
        notify = changed;
        return watch;
      }
    });
    c.fg('youtube.leanback.v4');
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    if (mode === 'error') watch.emit('error', Error('lost'));
    if (mode === 'timeout') c.advance(3801);
    if (mode === 'stop') c.reset();
    requestIrContext(c);
    if (notify) notify();
    const response = () => c.files.get(irChannel + 'response.json');
    if (mode !== 'notify') {
      assert(!response());
      if (mode === 'stop') continue;
      c.advance(400);
    }
    assert.equal(
      JSON.parse(response()).generation,
      launch.request.params.cytvHome.generation
    );
    assert.equal(closed, mode === 'unsupported' ? 0 : 1);
    assert.equal(c.homeCalls().length, 2);
  }
});

test('#1179: duplicate stock snapshots do not starve a wake window read', () => {
  for (const change of ['same', 'app', 'gap', 'reset', 'popup']) {
    let finish;
    const c = controller({
      homePopup(done) {
        finish = done;
      }
    });
    c.power({ state: 'Standby' });
    c.fg(LG);
    c.power({ state: 'Active' });
    c.advance(1600);
    if (change === 'app') c.fg('youtube.leanback.v4');
    if (change === 'gap') c.fg('');
    if (change === 'reset') c.reset();
    if (change === 'popup') c.fg(null, { appId: LG });
    c.fg(LG);
    finish(false);
    assert.equal(c.homeCalls().length, change === 'same' ? 2 : 1, change);
  }
});
test('#1179: repeated foreground snapshots avoid synchronous log writes but keep transitions', () => {
  const c = controller();
  const app = 'youtube.leanback.v4';
  for (let i = 0; i < 100; i++) c.fg(app);
  c.fg(LG);
  c.fg(app);
  assert.deepEqual(
    c.logs.filter((x) => x.event === 'foreground').map((x) => x.id),
    [app, LG, app]
  );
});
test('#1179: physical Home from LG survives a brief empty foreground only', () => {
  for (const next of [LG, HOME, 'youtube.leanback.v4', 'late']) {
    const c = controller();
    c.fg(LG);
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    c.fg('');
    c.advance(next === 'late' ? 2600 : 100);
    c.fg(next === 'late' ? LG : next);
    const reply = c.ribbonControl('presentationContext');
    assert.equal(
      reply.generation === launch.request.params.cytvHome.generation,
      next === LG || next === HOME,
      next
    );
    assert.equal(reply.eligible, false);
  }
});

test('#1179: Magic watch survives passive IR loss and retires on invalidation or a failed optional probe', () => {
  for (const mode of ['ir-loss', 'switch', 'io-error', 'stop']) {
    let notify,
      closed = 0;
    const watch = new E();
    watch.close = () => closed++;
    const c = controller({
      bound: true,
      watchChannelRecord(dir, kind, changed) {
        notify = changed;
        return watch;
      }
    });
    c.fg('youtube.leanback.v4');
    c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    const launch = c.homeCalls()[1];
    launch.reply();
    if (mode === 'ir-loss')
      c.worker().stdout.emit('data', Buffer.from('IR_LOST\n'));
    if (mode === 'switch') c.fg('netflix');
    if (mode === 'stop')
      c.files.set(c.dir + 'control.json', JSON.stringify({ cmd: 'stop' }));
    if (mode === 'io-error')
      c.files.set(c.dir + 'stop-generation', 'malformed');
    assert.equal(closed, mode === 'switch' ? 1 : 0, mode);
    requestIrContext(c);
    notify();
    assert.equal(closed, 1, mode);
    assert.equal(
      c.files.has(irChannel + 'response.json'),
      mode === 'ir-loss',
      mode
    );
  }
});

test('warm IR window gets a validated reply within 40 ms at every sampled phase', () => {
  let total = 0;
  for (let phase = 1; phase < 400; phase += 10) {
    const c = controller();
    c.fg('youtube.leanback.v4');
    irPress(c);
    c.fg(LG);
    c.advance(phase);
    requestIrContext(c);
    let wait = 0;
    while (!c.files.has(irChannel + 'response.json') && wait < 400) {
      c.advance(1);
      wait++;
    }
    const response = JSON.parse(c.files.get(irChannel + 'response.json'));
    assert.equal(
      response.generation,
      c.homeCalls()[1].request.params.cytvHome.generation
    );
    assert.equal(response.returnValue, true);
    assert(wait <= 40, 'phase ' + phase + ' waited ' + wait + ' ms');
    total += wait;
  }
  assert.equal(total / 40, 24);
});
for (const event of ['reply', 'cancel', 'deadline', 'magic']) {
  test('no extra context reads after ' + event, () => {
    const c = controller();
    c.fg('youtube.leanback.v4');
    if (event === 'magic')
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    else {
      irPress(c);
      c.fg(LG);
    }
    if (event === 'cancel') c.reset();
    if (event === 'reply') {
      requestIrContext(c);
      c.advance(40);
      assert(c.files.has(irChannel + 'response.json'));
    }
    if (event === 'deadline') c.advance(400);
    requestIrContext(c, 'b'.repeat(32));
    c.advance(100);
    assert(!c.files.has(irChannel + 'response.json'));
  });
}

test('missing SSAP observations after a visible popup do not prove a takeover', () => {
  let visible = true;
  const c = popupPress((done) => done(visible));
  c.advance(6400);
  visible = null;
  c.advance(1600);
  visible = true;
  c.advance(2000);
  assert.equal(c.homeCalls().length, 2);
});
test('a real primary CYTV to LG transition still recovers if extraInfo stops working', () => {
  let visible = true;
  const c = popupPress((done) => done(visible));
  c.advance(6400);
  c.fg(HOME);
  visible = null;
  c.fg(LG);
  c.advance(1100);
  assert.equal(c.homeCalls().length, 3);
});

test('#1084: repeated LG Home snapshots cannot exhaust the first IR recovery window', () => {
  for (const result of ['lost', 'visible', 'other']) {
    let start,
      switched = false;
    const c = controller({
      homePopup(done) {
        if (!switched) c.clock.setTimeout(() => c.fg(LG), 50);
        c.clock.setTimeout(() => {
          const elapsed = c.clock.Date.now() - start;
          if (elapsed < 3588) return done(false);
          if (elapsed < 7492 || result === 'visible') return done(true);
          if (result === 'other' && !switched) {
            switched = true;
            return done('other');
          }
          done(false);
        }, 110);
      }
    });
    c.fg('com.example.video');
    start = c.clock.Date.now();
    irPress(c);
    // The later recording shows LG at +2319 ms and the first popup
    // listed at +3588, absent at +7492. Duplicate notices are simulated.
    c.advance(1431);
    c.homeCalls()[1].reply();
    c.advance(2319 - 1431);
    c.fg(LG);
    c.advance(10000 - 2319);
    assert.equal(c.homeCalls().length, result === 'lost' ? 3 : 2, result);
    if (result !== 'lost') continue;
    const retry = c.homeCalls()[2];
    assert.ok(retry.at - start >= 7492 + 600, 'confirm sustained loss');
    assert.ok(retry.at - start < 10000, 'stay within the original guard');
    retry.reply();
    c.advance(10000);
    assert.equal(c.homeCalls().length, 3);
  }
});

test('#1084: recheck IR popup loss when the first context reply overtakes the window read', () => {
  for (const result of ['visible', 'lost', 'other', 'back']) {
    let start,
      staleRead = false;
    const c = controller({
      twoPackage: true,
      foregroundRead(done) {
        c.clock.setTimeout(() => done(LG), 117);
      },
      homePopup(done) {
        const elapsed = c.clock.Date.now() - start;
        if (elapsed < 2787) return done(false);
        if (elapsed < 6947) return done(true);
        if (elapsed < 8800) return done(false);
        // Model the recorded 24 ms gap between the first context reply
        // and the retry. SSAP read start times were not recorded.
        if (elapsed === 8800) {
          staleRead = true;
          return c.clock.setTimeout(
            () => done(result === 'other' ? 'other' : false),
            141
          );
        }
        done(result === 'visible');
      }
    });
    c.fg('com.example.video');
    start = c.clock.Date.now();
    irPress(c);
    c.advance(1260);
    const first = c.homeCalls()[1];
    first.reply();
    c.advance(1542 - 1260);
    c.fg(LG);
    c.advance(8799 - 1542);
    const reply = c.ribbonControl('presentationContext');
    assert.equal(reply.generation, first.request.params.cytvHome.generation);
    assert.ok(reply.session);
    assert.ok(staleRead, 'window read overlaps the context reply');
    assert.equal(c.homeCalls().length, 2, result + ': discard stale absence');
    if (result === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    c.advance(1300);
    assert.equal(c.homeCalls().length, result === 'lost' ? 3 : 2, result);
  }
});

test('#1084: sustained early popup loss recovers before the cold retry', () => {
  let visible = false;
  const c = controller({ homePopup: (done) => done(visible) });
  c.fg('fixture.player');
  irPress(c);
  c.advance(380);
  c.fg(LG);
  c.advance(186);
  c.homeCalls()[1].reply();
  c.advance(241);
  visible = true;
  c.advance(2073);
  visible = false;
  c.advance(599);
  assert.equal(c.homeCalls().length, 2, 'debounce the disappearance');
  c.advance(1400);
  assert.equal(c.homeCalls().length, 3, 'recover while LG is still in front');
  c.homeCalls()[2].reply();
  visible = true;
  c.advance(12000);
  assert.equal(c.homeCalls().length, 3);
});

test('#1084: a confirmed wake can outlast the monitor reconnect delay', () => {
  const c = controller();
  c.power({ state: 'Active Standby' });
  c.power({ state: 'Active' });
  c.reset();
  c.advance(10400);
  assert.equal(c.homeCalls().length, 1, 'no blind launch');
  c.fg(LG);
  c.power({ state: 'Active' });
  c.advance(1400);
  assert.equal(c.homeCalls().length, 1, 'wait for stable Home');
  c.advance(600);
  assert.equal(c.homeCalls().length, 2);
  assert.equal(c.homeCalls()[1].request.params.reason, 'wake');
});

test('#1084: automatic startup can finish when the boot cover clears to LG Home', () => {
  let reply;
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => {
      reply = done;
    }
  });
  c.fg(COVER);
  c.fg(LG);
  reply(LG);
  assert.equal(c.homeCalls().length, 1);
  assert.equal(c.homeCalls()[0].request.params.reason, 'startup');
});

test('#1084: startup survives cover clearance between foreground reads', () => {
  const c = controller({
    deferStartup: true,
    startupForeground: (done) => done(null)
  });
  c.fg(COVER);
  c.fg(LG);
  c.advance(500);
  assert.equal(c.homeCalls().length, 1);
});

test('#1084: a boot transition cannot overrule a fresh app or revive a cancelled launch', () => {
  for (const action of ['fresh app', 'navigation', 'reset', 'sleep']) {
    let reply;
    const c = controller({
      deferStartup: true,
      startupForeground: (done) => {
        reply = done;
      }
    });
    c.fg(COVER);
    if (action === 'navigation') c.fg('fixture.video');
    if (action === 'reset') c.reset();
    if (action === 'sleep') c.power({ state: 'Suspend' });
    c.fg(LG);
    reply(action === 'fresh app' ? 'fixture.video' : LG);
    c.worker().stdout.emit('data', Buffer.from('READY\n'));
    c.advance(14000);
    assert.equal(c.homeCalls().length, 0, action);
  }
});

test('#1084: an early probe cannot turn a missing or flickering popup into a cold retry', () => {
  for (const result of [null, false, true]) {
    let visible = result;
    const c = popupPress((done) => done(visible));
    c.advance(1600);
    visible = false;
    c.advance(550);
    visible = result === true ? null : result;
    c.advance(1200);
    visible = true;
    c.advance(9000);
    assert.equal(c.homeCalls().length, 2, String(result));
  }
});

test('#1084: early loss cannot revive a dismissed or superseded IR launch', () => {
  for (const action of [
    'back',
    'navigation',
    'reset',
    'sleep',
    'off',
    'other'
  ]) {
    let visible = true;
    const c = popupPress((done) => done(visible));
    c.advance(1600);
    visible = false;
    c.advance(800);
    if (action === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (action === 'navigation') c.fg('fixture.other');
    if (action === 'reset') c.reset();
    if (action === 'sleep') c.power({ state: 'Suspend' });
    if (action === 'off') c.rpc('setHomeControl', false);
    if (action === 'other') visible = 'other';
    c.advance(11000);
    assert.equal(c.homeCalls().length, 2, action);
  }
});

test('#1084: monitor reconnect needs a proven wake, fresh Active and stable LG Home', () => {
  for (const action of [
    'initial',
    'no power',
    'processing',
    'input',
    'app',
    'back',
    'off',
    'sleep',
    'late'
  ]) {
    const c = controller();
    if (action !== 'initial') c.power({ state: 'Suspend' });
    c.power({ state: 'Active' });
    c.reset();
    c.advance(action === 'late' ? 30100 : 10500);
    if (action !== 'no power')
      c.power({ state: 'Active', processing: action === 'processing' });
    c.fg(LG);
    c.advance(800);
    if (action === 'input') c.fg('com.webos.app.hdmi1');
    if (action === 'app') c.fg('fixture.video');
    if (action === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (action === 'off') c.rpc('setHomeControl', false);
    if (action === 'sleep') c.power({ state: 'Active Standby' });
    c.fg(LG);
    c.advance(32000);
    assert.equal(c.homeCalls().length, 1, action);
  }
});

// Exercise the real Helper, renewal broker and WAM renderer together. Only the
// TV clock, file system, SSAP replies and native window APIs are simulated.
for (const timing of ['before', 'after'])
  test(
    '#1084: obsolete preload reply ' +
      timing +
      ' relaunch cannot starve the first physical Home',
    async (t) => {
      const events = [];
      let delayed,
        pressedAt,
        activatedAt,
        handoff,
        oldReply,
        cStarted = false;
      const c = prepareController({
        initialControl: JSON.stringify({
          cmd: 'diagnostics-start',
          nonce: 'd'.repeat(32),
          expires: 180000
        }),
        homePopup: (done) => done(events.at(-1) === 'show'),
        startupForeground(done) {
          // The first two reads authorize startup and background preparation.
          if (cStarted) delayed = done;
          else done(preservedSource);
        }
      });
      cStarted = true;
      const { clock, io } = c;
      const storage = require('./storage-fixture.cjs');
      const broker = storage.load(
        require.resolve('../renewal-service/home-control'),
        storage.create(io)
      )(io, irChannel.slice(0, irChannel.lastIndexOf('/')), {
        ribbon: true,
        now: clock.Date.now,
        monotonic: clock.Date.now,
        later: clock.setTimeout
      });
      const doc = new EventTarget();
      let mode;
      doc.documentElement = doc.body = {
        setAttribute: (_, v) => {
          mode = v;
        }
      };
      c.homeCalls()[0].reply();
      const win = Object.assign(new EventTarget(), {
        document: doc,
        HomePresentation: require('../launcher/home-presentation'),
        ThemeManager: { current: () => ({ id: 'builtin:classic' }) },
        localStorage: { getItem: () => null },
        close: () => events.push('close'),
        webOSSystem: {
          launchParams: c.homeCalls()[0].request.params,
          activate() {
            events.push('show');
            activatedAt = clock.Date.now();
          },
          hide: () => events.push('hide')
        },
        PalmServiceBridge: class {
          call(uri, raw) {
            if (uri.endsWith('/presentationHandoff')) {
              handoff = this;
              this.lease = JSON.parse(raw);
              assert.equal(this.lease.subscribe, true);
              this.onservicecallback(
                JSON.stringify({
                  returnValue: true,
                  subscribed: true,
                  session: this.lease.session,
                  generation: this.lease.generation
                })
              );
              return;
            }
            assert.ok(uri.endsWith('/ribbonPresentationContext'));
            broker('presentationContext', {}).then((reply) => {
              oldReply = reply;
              if (!this.cancelled)
                this.onservicecallback(JSON.stringify(reply));
            });
          }
          cancel() {
            this.cancelled = true;
          }
        }
      });
      for (const file of ['page-visibility', 'no-root-window']) {
        vm.runInNewContext(
          fs.readFileSync(require.resolve('../launcher/' + file), 'utf8'),
          { ...clock, window: win, document: doc }
        );
      }
      win.installNoRootWindow((uri, payload, callback) => {
        if (uri.endsWith('/presentationDismissed')) {
          assert.equal(payload.generation, handoff.lease.generation);
          return;
        }
        assert.ok(uri.endsWith('/ribbonPresentationContext'));
        broker('presentationContext', payload).then(callback);
      });
      doc.dispatchEvent(new Event('ribbon-rendered'));
      // Place a background read across the launch. The issue's offsets
      // anchor the LG transition, SAM reply and assumed WAM delivery.
      c.advance(40);
      pressedAt = clock.Date.now();
      irPress(c);
      c.advance(380);
      assert.equal(typeof delayed, 'function');
      c.fg(LG);
      c.advance(186);
      c.homeCalls()[1].reply();
      if (timing === 'before') delayed(preservedSource);
      c.advance(241);
      await new Promise((resolve) => setImmediate(resolve));
      doc.dispatchEvent(
        Object.assign(new Event('webOSRelaunch'), {
          detail: c.homeCalls()[1].request.params
        })
      );
      if (timing === 'after') delayed(preservedSource);
      // Let Promise continuations run between timer turns.
      for (let ms = 0; ms < 4000; ms += 5) {
        await new Promise((resolve) => setImmediate(resolve));
        c.advance(5);
      }
      c.advance(6000); // Include the remaining IR fallback window.
      assert.deepEqual(events, ['show']);
      t.diagnostic(
        'activation after ' + (activatedAt - pressedAt) + ' virtual ms'
      );
      assert.ok(activatedAt - pressedAt < 1800);
      assert.deepEqual(Object.keys(oldReply).sort(), [
        'id',
        'returnValue',
        'superseded'
      ]);
      assert.equal(oldReply.returnValue, false);
      assert.equal(oldReply.superseded, true);
      const trace = c.logs.filter(
        (event) => event.trigger === 'presentation-context'
      );
      assert.deepEqual(
        trace.map((event) => [event.launchSequence, event.contextState]),
        [
          [0, 'requested'],
          [0, 'superseded'],
          [1, 'requested'],
          [1, 'replied']
        ]
      );
      assert.equal(mode, 'full');
      assert.equal(c.homeCalls().length, 2, 'one preload and one launch only');
      // The next shortcut is an independent operation on the same popup.
      observedCard(c, LG, handoff.lease.generation);
      observedCard(c, 'netflix', handoff.lease.generation);
      const event = JSON.parse(c.files.get(handoffPath));
      assert.equal(event.session, handoff.lease.session);
      assert.equal(event.generation, handoff.lease.generation);
      handoff.onservicecallback(
        JSON.stringify({ returnValue: true, subscribed: true, ...event })
      );
      assert.deepEqual(events, ['show', 'hide']);
      assert.equal(handoff.cancelled, true);
    }
  );

test('#1084: a superseded context must never overwrite a newer response', () => {
  let delayed,
    started = false;
  const c = prepareController({
    startupForeground: (done) => {
      if (started) delayed = done;
      else done(preservedSource);
    }
  });
  started = true;
  requestIrContext(c);
  c.advance(400);
  assert.equal(typeof delayed, 'function');
  irPress(c);
  c.fg(LG);
  c.homeCalls()[1].reply();
  requestIrContext(c, 'b'.repeat(32));
  c.advance(80);
  const latest = c.files.get(irChannel + 'response.json');
  assert.equal(JSON.parse(latest).id, 'b'.repeat(32));
  delayed(preservedSource);
  assert.equal(c.files.get(irChannel + 'response.json'), latest);
});

// The standard IR remote also starts LG Home. Vary only the subscription
// timing around the 700 ms fallback. SAM acknowledgement and WAM delivery
// use offsets from the original recording as simulation inputs.
for (const arrival of [380, 701, 940]) {
  test('#1084: first IR window survives LG Home at +' + arrival + ' ms', () => {
    let visible = false;
    const c = controller({ homePopup: (done) => done(visible) });
    c.fg('com.example.video');
    const start = c.clock.Date.now();
    irPress(c);
    c.clock.setTimeout(() => c.fg(LG), arrival);
    c.advance(Math.min(700, arrival));
    const first = c.homeCalls()[1];
    assert.equal(first.at - start, Math.min(700, arrival));
    c.advance(186);
    first.reply();
    c.advance(241);
    const reply = c.ribbonControl('presentationContext');
    const fact = require('../launcher/home-presentation').nativeContext(
      reply,
      first.request.params.cytvHome.generation,
      400
    );
    visible = !!(fact && reply.session);
    c.advance(10500);
    assert.ok(visible, 'renderer must accept the first grant');
    assert.equal(fact.eligible, false, 'no player under LG Home');
    assert.equal(c.homeCalls().length, 2, 'startup and one physical launch');
  });
}

test('#1084: late LG Home settles only the current IR app handoff', () => {
  for (const action of [
    'gap',
    'fullhome',
    'magic',
    'back',
    'lost',
    'new press',
    'other app',
    'timeout',
    'consumed',
    'rejected',
    'takeover'
  ]) {
    const c = controller();
    c.fg('com.example.video');
    if (action === 'magic')
      c.worker().stdout.emit('data', Buffer.from('HOME\n'));
    else irPress(c);
    c.advance(700);
    const first = c.homeCalls()[1];
    const generation = first.request.params.cytvHome.generation;
    first.reply(action !== 'rejected');
    if (action === 'gap') c.fg('');
    if (action === 'back')
      c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
    if (action === 'lost')
      c.worker().stdout.emit('data', Buffer.from('IR_LOST\n'));
    if (action === 'new press') irPress(c);
    if (action === 'other app') c.fg('another.app');
    if (action === 'takeover') c.fg(HOME);
    if (action === 'consumed') c.ribbonControl('presentationContext');
    c.advance(action === 'timeout' ? 2500 : 80);
    c.fg(action === 'fullhome' ? 'com.webos.app.fullhome' : LG);
    const reply = c.ribbonControl('presentationContext');
    assert.equal(
      reply.generation === generation,
      action === 'gap' || action === 'fullhome',
      action
    );
    assert.equal(reply.eligible, false, action);
  }
});

test('#1084: LG Home overtaking a pending foreground read cannot pause the old player', () => {
  let complete;
  const c = controller({
    foregroundRead(done) {
      complete = done;
    },
    pausePlayback() {
      assert.fail('stale player Pause');
    }
  });
  const app = 'com.example.video';
  c.fg(app);
  irPress(c);
  c.advance(700);
  const first = c.homeCalls()[1];
  first.reply();
  const generation = first.request.params.cytvHome.generation;
  assert.equal(
    c.ribbonControl('presentationContext', {
      pauseGeneration: generation,
      pauseUntil: c.clock.Date.now() + 1500
    }),
    null
  );
  c.fg(LG);
  complete(app);
  const reply = JSON.parse(c.files.get(irChannel + 'response.json'));
  assert.equal(reply.generation, generation);
  assert.ok(reply.returnValue && reply.session);
  assert.equal(reply.eligible, false);
  assert.equal(reply.content, null);
});

test('automatic start waits for the screen when webOS boots while suspended', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Suspend' });
  c.calls[0].reply(false);
  assert.equal(c.worker(), undefined);
  assert.equal(c.files.has(c.dir + 'blocked'), false);
  c.advance(60000);
  assert.equal(c.homeCalls().length, 1, 'no launch while suspended');
  c.power({ state: 'Active' });
  c.advance(1000);
  c.power({ state: 'Active', processing: 'Prepare Suspend', onOff: 'off' });
  c.advance(5000);
  assert.equal(c.homeCalls().length, 1, 'power-off cancels a pending start');
  c.power({ state: 'Active' });
  c.advance(1500);
  assert.equal(c.homeCalls().length, 2);
  c.homeCalls()[1].reply();
  assert(c.worker(), 'relay starts after the accepted launch');
  assert.equal(c.files.has(c.dir + 'blocked'), false);
});

test('automatic start retries a rejected launch before the power state is known', () => {
  const c = controller({ deferStartup: true });
  c.calls[0].reply(false);
  assert.equal(c.files.has(c.dir + 'blocked'), false);
  c.advance(3000);
  assert.equal(c.homeCalls().length, 2);
  c.homeCalls()[1].reply();
  assert(c.worker());
});

test('Stop ends a start that is waiting for the screen', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Suspend' });
  c.calls[0].reply(false);
  assert.throws(
    () => {
      c.command('stop');
      c.advance(10000);
    },
    (e) => e.exit === 0
  );
  assert.equal(c.files.has(c.dir + 'blocked'), true);
  assert.equal(c.homeCalls().length, 1);
});

test('automatic start still latches Helper off after bounded rejected launches', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Active' });
  assert.throws(
    () => {
      for (let i = 0; i < 5; i++) {
        c.homeCalls()[i].reply(false);
        c.advance(3000);
      }
    },
    (e) => e.exit === 3
  );
  assert.equal(c.homeCalls().length, 5);
  assert.equal(c.files.has(c.dir + 'blocked'), true);
});

test('Suspend cancels an already scheduled retry without spending its budget', () => {
  const c = controller({ deferStartup: true });
  c.calls[0].reply(false);
  c.advance(2900);
  c.power({ state: 'Suspend' });
  c.advance(5000);
  assert.equal(c.homeCalls().length, 1);
  c.power({ state: 'Active' });
  c.advance(1500);
  assert.equal(c.homeCalls().length, 2);
  for (let i = 1; i < 4; i++) {
    c.homeCalls()[i].reply(false);
    c.advance(3000);
  }
  c.homeCalls()[4].reply();
  assert(c.worker());
});

test('duplicate Active observations do not postpone startup', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Suspend' });
  c.calls[0].reply(false);
  c.power({ state: 'Active' });
  c.advance(1000);
  c.power({ state: 'Active' });
  c.advance(500);
  assert.equal(c.homeCalls().length, 2);
});

test('a monitor reset retires stale Suspend even without a new power subscription', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Suspend' });
  c.calls[0].reply(false);
  c.reset();
  c.fg(LG);
  c.advance(3000);
  assert.equal(c.homeCalls().length, 2);
  c.calls[1].reply();
  assert(c.worker());
});

test('an unrecognized power state uses bounded retry instead of waiting forever', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Unknown' });
  c.calls[0].reply(false);
  c.advance(3000);
  assert.equal(c.homeCalls().length, 2);
});

test('a timed-out launch cannot retry and arm a relay with unresolved Home ownership', () => {
  const c = controller({ deferStartup: true });
  assert.throws(
    () => c.advance(3000),
    (e) => e.exit === 3
  );
  assert(c.files.has(c.dir + 'blocked'));
  c.calls[0].reply();
  assert.equal(c.worker(), undefined);
  assert.equal(c.homeCalls().length, 1);
});

test('triple Home still requests LG Home after a confirmed rejection and successful retry', () => {
  const c = controller({ deferStartup: true });
  c.calls[0].reply(false);
  c.advance(3000);
  c.calls[1].reply();
  const worker = c.worker();
  worker.stdout.emit('data', Buffer.from('READY\nEXIT 27 triple-home\n'));
  worker.emit('exit', 27, null);
  worker.emit('close', 27, null);
  assert.equal(
    c.worker(),
    worker,
    'cleanup must wait for the close callback to return'
  );
  c.advance(1);
  assert.notEqual(c.worker(), worker);
  c.worker().emit('close', 0, null);
  assert.equal(c.calls.at(-1).id, LG);
  c.calls.at(-1).reply();
  assert.throws(
    () => c.advance(300),
    (e) => e.exit === 27
  );
  assert(c.files.has(c.dir + 'blocked'));
});

test('Stop just before the retry deadline prevents a second launch', () => {
  const c = controller({ deferStartup: true });
  c.calls[0].reply(false);
  c.advance(2999);
  c.command('stop');
  assert.equal(c.calls.at(-1).id, LG);
  c.calls.at(-1).reply();
  assert.throws(
    () => c.advance(300),
    (e) => e.exit === 0
  );
  assert.equal(c.homeCalls().length, 1);
  assert(c.files.has(c.dir + 'blocked'));
});

test('startup checks the foreground again after wake and preserves a restored app', () => {
  const c = controller({ deferStartup: true });
  c.power({ state: 'Suspend' });
  c.calls[0].reply(false);
  c.power({ state: 'Active' });
  c.fg('com.example.video');
  c.advance(1500);
  assert.equal(c.homeCalls().length, 1);
  assert(c.worker());
});

test('two-package wake does not wait on LG after settled Active with default source policy', () => {
  const c = controller({ twoPackage: true });
  c.power({ state: 'Standby' });
  c.fg(LG);
  c.power({ state: 'Active', processing: true });
  c.advance(600);
  assert.equal(c.homeCalls().length, 1);
  c.power({ state: 'Active' });
  c.advance(0);
  assert.equal(c.homeCalls().length, 2);
});

for (const twoPackage of [true, false]) {
  test(
    (twoPackage ? 'Homebrew: ' : 'desktop: ') +
      'repeated Home retains the frame over the same card only',
    () => {
      const c = controller({ twoPackage });
      const first = physicalPopup(c, 'com.example.video');
      c.advance(3000);
      const next = physicalPopup(c, 'com.example.video');
      assert.equal(first.generation === next.generation, twoPackage);
      assert.equal(
        c.homeCalls().at(-1).request.params.cytvHome.previousFrame,
        twoPackage ? undefined : first.generation
      );
      c.advance(3000);
      const changed = physicalPopup(c, 'youtube.leanback.v4');
      assert.notEqual(changed.generation, next.generation);
      assert.equal(
        c.homeCalls().at(-1).request.params.cytvHome.previousFrame,
        undefined
      );
    }
  );
}

test('only the two-package Helper owns startup input while routing and source preferences allow it', () => {
  for (const twoPackage of [true, false]) {
    const c = controller({ twoPackage });
    c.rpc('setKeepSource', true);
    c.rpc('setKeepSource', false);
    c.rpc('setHomeControl', false);
    c.rpc('setHomeControl', true);
    const worker = c.worker();
    worker.stdout.emit('data', Buffer.from('EXIT 27 triple-home\n'));
    worker.emit('exit', 27, null);
    worker.emit('close', 27, null);
    c.advance(1);
    assert.deepEqual(
      c.logs
        .filter((e) => e.event === 'startup-input-intent')
        .map((e) => e.enabled),
      twoPackage ? [true, false, true, false, true, false] : []
    );
  }
});
test('browser Pause precedes SAM only on a fresh fullscreen choice and same live card', () => {
  const browser = 'com.webos.app.browser';
  for (const mode of [
    'full',
    'ribbon',
    'stale',
    'unknown',
    'other',
    'timeout',
    'back',
    'stop'
  ]) {
    let reply,
      count = 0;
    const c = controller({
      apps: [browser],
      foregroundRead(fn) {
        reply = fn;
      },
      pausePlayback() {
        count++;
        assert.equal(c.homeCalls().length, 1);
        return true;
      }
    });
    c.fg(browser);
    if (mode !== 'unknown')
      c.files.set(
        handoffPath.replace('presentation-handoff', 'browser-presentation'),
        JSON.stringify({
          fullscreen: mode !== 'ribbon',
          at: c.clock.Date.now() - (mode === 'stale' ? 7200001 : 0)
        })
      );
    const send = (line) =>
      c.worker().stdout.emit('data', Buffer.from(line + '\n'));
    send('HOME');
    if (mode === 'timeout') c.advance(125);
    if (mode === 'back') send('BACK_DOWN');
    if (mode === 'stop') send('EXIT 27');
    if (reply) reply(mode === 'other' ? LG : browser);
    assert.equal(count, mode === 'full' ? 1 : 0, mode);
    if (mode === 'stop' || mode === 'back') continue;
    const launch = c.homeCalls()[1];
    assert(launch, mode);
    launch.reply();
    if (mode === 'full') {
      const id = launch.request.params.cytvHome.generation;
      c.ribbonControl('presentationContext', {
        browserPauseGeneration: id,
        pauseUntil: c.clock.Date.now() + 1400
      });
      reply(browser);
      assert.equal(count, 1);
    }
  }
});

test('#1084: retain a late renderer outcome before a retry replaces it', () => {
  for (const scenario of [
    'timeout',
    'wrong trace',
    'stop',
    'restart',
    'already read'
  ]) {
    let visible = true;
    const c = controller({ homePopup: (done) => done(visible) });
    c.fg('com.example.video');
    c.command('diagnostics-start');
    irPress(c);
    c.advance(700);
    const first = c.homeCalls()[1];
    first.reply();
    c.fg(LG);
    const path = handoffPath.replace(
      'presentation-handoff',
      'presentation-outcome'
    );
    const trace = first.request.params.cytvHome.trace;
    const write = (trace, outcome) =>
      c.files.set(path, JSON.stringify({ trace, outcome }));
    if (scenario === 'already read') write(trace, 'timeout');
    c.advance(6500);
    assert.equal(c.homeCalls().length, 2);
    if (scenario === 'stop' || scenario === 'restart')
      c.command('diagnostics-stop');
    if (scenario === 'restart') c.command('diagnostics-start');
    write(scenario === 'wrong trace' ? 'unrelated' : trace, 'timeout');
    visible = false;
    c.advance(2400);
    assert.equal(c.homeCalls().length, 3, scenario);
    const retry = c.homeCalls()[2];
    retry.reply();
    write(retry.request.params.cytvHome.trace, 'full');
    c.advance(4500);
    const results = c.logs.filter(
      (row) => row.trigger === 'presentation-outcome'
    );
    const launches = c.logs.filter((row) => row.trigger === 'launch-request');
    const expected = [];
    if (scenario === 'timeout' || scenario === 'already read')
      expected.push([launches[0].launchSequence, 'timeout']);
    if (scenario !== 'stop')
      expected.push([launches[1].launchSequence, 'full']);
    assert.deepEqual(
      results.map((row) => [row.launchSequence, row.outcome]),
      expected,
      scenario
    );
    assert.ok(!JSON.stringify(results).includes(trace));
  }
});

test('#1179: refusing a retired physical launch preserves only a fresh press on the new card', () => {
  for (const key of ['HOME', 'IRHOME']) {
    for (const action of [
      'fresh',
      'same',
      'back',
      'sleep',
      'reset',
      'expired',
      'stop',
      'popup',
      'unknown'
    ]) {
      const c = controller({ twoPackage: true });
      let ends = 0;
      c.worker().stdin.end = () => ends++;
      const press = () =>
        c.worker().stdout.emit('data', Buffer.from(key + '\n'));
      c.fg('com.example.video');
      press();
      c.advance(750);
      const old = c.homeCalls()[1];
      if (action !== 'same') c.fg('com.example.other');
      press();
      c.advance(750);
      if (action === 'back')
        c.worker().stdout.emit('data', Buffer.from('BACK_DOWN\n'));
      if (action === 'sleep') c.power({ state: 'Suspend' });
      if (action === 'reset') c.reset();
      if (action === 'expired') c.advance(2501);
      if (action === 'stop')
        c.files.set(c.dir + 'control.json', '{"cmd":"stop"}');
      if (action === 'popup')
        c.fg('com.example.other', { appId: 'com.example.other' });
      assert.equal(c.homeCalls().length, 2);
      old.reply(action === 'unknown' ? null : false);
      if (action !== 'fresh') {
        assert.equal(c.homeCalls().length, 2, key + action);
        if (action === 'same' || action === 'expired') assert.equal(ends, 1);
        continue;
      }
      assert.equal(ends, 0, key);
      assert.equal(c.homeCalls().length, 3);
      const next = c.homeCalls()[2];
      assert.notEqual(
        next.request.params.cytvHome.generation,
        old.request.params.cytvHome.generation
      );
      next.reply(false);
      assert.equal(ends, 1, 'a current refusal still releases the relay');
      assert.equal(c.homeCalls().length, 3);
    }
  }
});

test('#1179: a late wake acknowledgement waits for settlement after a confirmed takeover', () => {
  const c = controller({ homePopup: (done) => done(false) });
  c.resume();
  c.fg(HOME);
  c.advance(100);
  c.fg(LG);
  c.advance(2000);
  assert.equal(c.homeCalls().length, 2);
  c.homeCalls()[1].reply();
  c.advance(1499);
  assert.equal(c.homeCalls().length, 2);
  c.advance(401);
  assert.equal(c.homeCalls().length, 3);
});

test('#1182: a G6 two-card baseline authorizes only a subsequent matching AirPlay card', () => {
  for (const mode of [
    'ordinary',
    'physical',
    'missing',
    'other',
    'display',
    'stale',
    'repeat'
  ]) {
    let pauses = 0;
    const c = controller({
      apps: [LIVE_TV],
      pausePlayback() {
        pauses++;
      }
    });
    const ordinary = mode === 'ordinary';
    const grant = ordinary
      ? c.ribbonControl('handoffSession')
      : physicalPopup(c, LIVE_TV);
    const generation = ordinary ? undefined : grant.generation;
    const pair = {
      tunerPair: true,
      generation: mode === 'missing' ? undefined : generation,
      observedAt: c.clock.Date.now()
    };
    c.popupObserver()(pair);
    c.advance(mode === 'physical' ? 65000 : 500);
    assert.equal(pauses, 0);
    c.popupObserver()(
      mode === 'repeat'
        ? pair
        : {
            appId: mode === 'other' ? 'netflix' : 'airplay',
            displayId: mode === 'display' ? 1 : undefined,
            generation: mode === 'stale' ? generation + 1 : generation,
            observedAt: c.clock.Date.now()
          }
    );
    assert.equal(
      c.files.has(handoffPath),
      ordinary || mode === 'physical',
      mode
    );
  }
});

test('early popup Back cancels the matching automatic retry over LG only', () => {
  for (const reason of ['wake', 'return'])
    for (const twoPackage of [false, true])
      for (const stale of [false, true]) {
        const c = controller({ twoPackage, homePopup: (done) => done(false) });
        c.fg('com.example.video');
        if (reason === 'wake') c.power({ state: 'Active Standby' });
        c.fg(LG);
        if (reason === 'wake') {
          c.power({ state: 'Active' });
          c.advance(1600);
        }
        const launch = c.homeCalls()[1];
        const generation = launch.request.params.cytvDismissGeneration;
        assert.equal(launch.request.params.reason, reason);
        assert.ok(Number.isSafeInteger(generation));
        launch.reply();
        c.advance(1700);
        c.files.set(
          handoffPath.replace('presentation-handoff', 'home-request'),
          JSON.stringify({
            id: 'f'.repeat(32),
            method: 'presentationDismissed',
            generation: stale ? generation - 1 : generation,
            expires: c.clock.Date.now() + 5000
          })
        );
        c.advance(400);
        const reply = JSON.parse(
          c.files.get(
            handoffPath.replace('presentation-handoff', 'home-response')
          )
        );
        assert.equal(reply.dismissed, !stale);
        c.advance(6000);
        assert.equal(c.homeCalls().length, stale ? 3 : 2);
      }
});

test('#1264: LG Home during startup backoff prompts one immediate fresh read', () => {
  for (const twoPackage of [false, true]) {
    for (const target of [LG, LIVE_TV, 'stop', 'sleep', 'input']) {
      const reads = [];
      const c = controller({
        twoPackage,
        deferStartup: true,
        startupForeground: (done) => done(null),
        foregroundRead: (done) => reads.push(done)
      });
      c.advance(625);
      c.fg(LG);
      assert.equal(reads.length, 1, target);
      assert.equal(c.homeCalls().length, 0);
      c.fg(LG);
      c.advance(200);
      assert.equal(reads.length, 1, 'no competing timer or duplicate read');
      if (target === 'stop') {
        c.files.set(c.dir + 'control.json', JSON.stringify({ cmd: 'stop' }));
        c.advance(400);
      }
      if (target === 'sleep') c.power({ state: 'Standby' });
      if (target === 'input') c.fg('com.webos.app.hdmi1');
      reads[0](target === LIVE_TV ? LIVE_TV : LG);
      assert.equal(c.homeCalls().length, target === LG ? 1 : 0, target);
      if (target === LG) {
        c.homeCalls()[0].reply();
        assert(c.worker());
      }
    }
  }
});

test('#1264: repeated LG snapshots cannot spin retries on an unavailable screen', () => {
  let reads = 0;
  const c = controller({
    twoPackage: true,
    deferStartup: true,
    startupForeground: (done) => done(null),
    foregroundRead(done) {
      reads++;
      done(reads === 1 ? null : LG);
    }
  });
  c.advance(25);
  c.fg(LG);
  c.fg(LG);
  assert.equal(reads, 1);
  c.advance(199);
  assert.equal(reads, 1);
  c.advance(1);
  assert.equal(c.homeCalls().length, 1);
});

test('#1264: stay on input retains the normal retry while DTV is restored', () => {
  const c = controller({
    twoPackage: true,
    keepSource: true,
    deferStartup: true,
    startupForeground: (done) => done(null)
  });
  c.fg(LG);
  c.advance(100);
  c.fg(LIVE_TV);
  c.advance(200);
  assert.equal(c.homeCalls().length, 0);
  assert(c.worker());
});

test('#1179: a retired refusal during the next IR delay leaves the original timer in charge', () => {
  for (const first of ['HOME', 'IRHOME']) {
    for (const action of [
      'fresh',
      'same',
      'back',
      'sleep',
      'input',
      'lost',
      'stop',
      'popup',
      'app',
      'reset',
      'emergency'
    ]) {
      const c = controller({ twoPackage: true });
      let ends = 0;
      c.worker().stdin.end = () => ends++;
      const send = (key) =>
        c.worker().stdout.emit('data', Buffer.from(key + '\n'));
      c.fg('com.example.video');
      send(first);
      c.advance(750);
      const old = c.homeCalls()[1];
      if (action !== 'same') c.fg('com.example.other');
      irPress(c);
      c.advance(350);
      if (action === 'back') send('BACK_DOWN');
      if (action === 'sleep') c.power({ state: 'Suspend' });
      if (action === 'input') send('INPUT_WAIT');
      if (action === 'lost') send('IR_LOST');
      if (action === 'popup')
        c.fg('com.example.other', { appId: 'com.example.other' });
      if (action === 'stop')
        c.files.set(c.dir + 'control.json', '{"cmd":"stop"}');
      if (action === 'app') c.fg('com.example.third');
      if (action === 'reset') c.reset();
      if (action === 'emergency') send('EXIT 27 triple-home');
      old.reply(false);
      c.advance(349);
      assert.equal(c.homeCalls().length, 2, action);
      c.advance(1);
      if (action !== 'fresh') {
        assert.equal(c.homeCalls().length, 2, action);
        if (action === 'same') assert.equal(ends, 1);
        continue;
      }
      assert.equal(c.homeCalls().length, 3, first);
      assert.equal(ends, 0);
      const next = c.homeCalls()[2];
      assert.notEqual(
        next.request.params.cytvHome.generation,
        old.request.params.cytvHome.generation
      );
      next.reply(false);
      assert.equal(ends, 1);
      c.advance(3000);
      assert.equal(c.homeCalls().length, 3);
    }
  }
});
