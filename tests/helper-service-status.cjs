// webos-service changes process.title; live detection must survive that rename
// while rejecting stale PIDs pointing at a different process.
const fs = require('fs'),
  vm = require('vm'),
  assert = require('node:assert/strict');
let cmdline = 'com.local.nativehome\0\0',
  pid = '4321',
  stateDirectory = 'visible',
  inaccessible = null,
  startup = JSON.stringify({ enabled: true, schema: 3, boot: 'previous' });
const methods = {};
const fakefs = {
  lstatSync(path) {
    assert.equal(
      path,
      '/media/developer/apps/usr/palm/applications/com.local.nativehome/state'
    );
    if (stateDirectory === 'ENOENT' || stateDirectory === 'EACCES')
      throw Object.assign(Error('unavailable'), { code: stateDirectory });
    return { isDirectory: () => stateDirectory === 'visible' };
  },
  readFileSync(p) {
    if (inaccessible && p.endsWith(inaccessible.path))
      throw Object.assign(Error('unavailable'), { code: inaccessible.code });
    if (p === '/service/state/startup-state.json') return startup;
    if (p.endsWith('/controller.pid')) return pid;
    if (p === '/proc/4321/cmdline') return cmdline;
    throw Object.assign(Error('missing'), { code: 'ENOENT' });
  },
  statSync() {
    throw Object.assign(Error('missing'), { code: 'ENOENT' });
  }
};
vm.runInNewContext(fs.readFileSync('native/service/service.js', 'utf8'), {
  console,
  __dirname: '/service',
  require(n) {
    if (n === 'fs') return fakefs;
    if (n === 'webos-service')
      return class {
        constructor() {
          this.register = (n, f) => (methods[n] = f);
        }
      };
    if (n === './boot-state') return { identity: () => ({}), claim() {} };
    if (n === './state-permissions')
      return require('./storage-fixture.cjs').create(fakefs);
    throw Error(n);
  }
});
// Status also reads boot files; keep those fixtures separate from process identity.
const read = fakefs.readFileSync;
fakefs.readFileSync = (p) =>
  p === '/proc/sys/kernel/random/boot_id'
    ? 'test-boot'
    : p === '/proc/stat'
      ? 'btime 1'
      : read(p);
function status() {
  let reply;
  methods.status({ respond: (r) => (reply = r) });
  assert.equal(reply.returnValue, true);
  return reply;
}
assert.equal(status().state.enabled, true, 'service reads saved startup data');
startup = '{broken';
assert.equal(
  status().state.enabled,
  false,
  'malformed startup data cannot enable boot'
);
startup = JSON.stringify({ enabled: false });
assert.equal(status().state.enabled, false, 'explicit startup off remains off');
assert.equal(status().running, true, 'renamed live controller is running');
for (const path of ['/controller.pid', '/cmdline']) {
  for (const code of ['EACCES', 'EPERM', 'EIO']) {
    inaccessible = { path, code };
    const reply = status();
    assert.equal(
      reply.running,
      null,
      'an unreadable controller is not a verified stop'
    );
    assert.equal(reply.blocked, false);
  }
}
inaccessible = { path: '/controller.pid', code: 'ENOENT' };
assert.equal(status().running, false, 'visible directory with no saved PID');
for (stateDirectory of ['ENOENT', 'EACCES', 'not a directory']) {
  const reply = status();
  assert.equal(
    reply.running,
    null,
    'the service cannot inspect the state directory'
  );
  assert.equal(reply.blocked, null, 'hidden marker directory is unknown');
}
stateDirectory = 'visible';
assert.equal(
  status().running,
  false,
  'visibility can return independently of the PID'
);
inaccessible = { path: '/cmdline', code: 'ENOENT' };
assert.equal(
  status().running,
  null,
  'a saved PID can be hidden from the service'
);
inaccessible = null;
assert.equal(status().running, true, 'retry observes the live controller');
cmdline = '';
assert.equal(
  status().running,
  null,
  'an empty process read cannot identify a different program'
);
cmdline = 'unrelated-process\0';
assert.equal(status().running, false, 'stale PID is not running Helper');
cmdline =
  'node\0/media/developer/apps/usr/palm/applications/com.local.nativehome/native.js\0';
assert.equal(
  status().running,
  true,
  'recognize startup before process title changes'
);
pid = '../bad';
assert.equal(status().running, false, 'reject invalid PID before reading proc');
console.log(
  'PASS Helper status after process rename, startup, stale PID and invalid PID'
);

// A watchdog orphan must suppress automatic boot just like an emergency stop.
for (const name of ['blocked', 'watchdog']) {
  fakefs.statSync = (p) => {
    if (p.endsWith('/' + name)) return {};
    throw Object.assign(Error('missing'), { code: 'ENOENT' });
  };
  assert.equal(
    status().blocked,
    true,
    name + ' latch visible to boot/status service'
  );
  pid = '4321';
  inaccessible = { path: '/cmdline', code: 'EACCES' };
  const unknown = status();
  assert.equal(unknown.running, null);
  assert.equal(
    unknown.blocked,
    true,
    'unknown process state cannot clear a stop'
  );
  inaccessible = null;
}

fakefs.statSync = () => {
  throw Object.assign(Error('denied'), { code: 'EACCES' });
};
assert.equal(status().blocked, null, 'access denial is not a confirmed Stop');
