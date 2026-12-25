// Manual launch must explain Helper without changing emergency state or starting input capture.
const assert = require('node:assert/strict'),
  fs = require('fs'),
  vm = require('vm');
function run(params, pair = false) {
  const calls = [],
    spawns = [],
    screens = [];
  let exit;
  const context = {
    CYTV_TWO_PACKAGE: pair,
    require(name) {
      if (pair && name === 'fs')
        return { existsSync: (file) => file.endsWith('/state/blocked') };
      if (name === './open-pair-screen') return (...args) => screens.push(args);
      if (name === 'child_process')
        return {
          execFile: (file, args, options, cb) => {
            assert.equal(file, '/usr/bin/luna-send-pub');
            assert.equal(options.timeout, 5000);
            calls.push({ uri: args[2], p: JSON.parse(args[3]) });
            cb(null, JSON.stringify({ returnValue: true }));
          },
          spawn: (...args) => {
            spawns.push(args);
            return { unref() {}, on() {} };
          }
        };
      if (name === '/usr/lib/node_modules/webos-service')
        throw Error(
          'manual entry must not register the running controller LS2 name'
        );
      throw Error(name);
    },
    process: {
      argv: ['node', 'entry', JSON.stringify(params)],
      exit: (c) => (exit = c)
    },
    setTimeout() {
      return 1;
    },
    clearTimeout() {}
  };
  vm.runInNewContext(
    fs.readFileSync('native/app/helper-entry.js', 'utf8'),
    context
  );
  return { calls, spawns, screens, exit };
}
const paused = run({}, true);
assert.equal(paused.calls[0].p.params.helperStopped, true);
assert.equal(paused.spawns.length, 0);
let r = run({});
assert.equal(r.spawns.length, 0);
assert.equal(r.calls[0].p.id, 'com.gathin.tvhome');
assert.equal(r.calls[0].p.params.showHelper, true);
r = run({ nativeHomeAuto: true });
assert.equal(r.calls.length, 0);
assert.equal(r.spawns.length, 1);
assert.equal(JSON.parse(r.spawns[0][1][0]).nativeHomeAuto, true);
assert.equal(r.spawns[0][1].length, 2);
r = run({ nativeHomeAuto: true, nativeHomeBoot: true });
assert.equal(JSON.parse(r.spawns[0][1][0]).nativeHomeBoot, true);
r = run({ nativeHomeBoot: true });
assert.equal(r.spawns.length, 0);
r = run({ nativeHomeStart: true });
assert.equal(r.calls.length, 0);
assert.equal(JSON.parse(r.spawns[0][1][0]).nativeHomeAuto, false);
assert.equal(JSON.parse(r.spawns[0][1][0]).nativeHomeStart, true);
assert.equal(r.spawns[0][1].length, 2);
r = run({ nativeHomeStart: true, nativeHomePanel: true });
assert.equal(JSON.parse(r.spawns[0][1][0]).nativeHomePanel, true);
r = run({ nativeHomeAuto: 'true' });
assert.equal(r.spawns.length, 0, 'only a boolean allows unattended start');
r = run({ nativeHomeSetup: 'S' + 'a'.repeat(32) });
assert.equal(
  JSON.parse(r.spawns[0][1][0]).nativeHomeSetup,
  'S' + 'a'.repeat(32)
);
r = run({ nativeHomeSetup: 'invalid' });
assert.equal(
  r.spawns.length,
  0,
  'malformed setup token cannot start a controller'
);
console.log(
  'PASS Helper manual explanation, silent background launch and explicit restart'
);

r = run({ nativeHomePairingScreen: true, nativeHomeLanguage: 'ru' });
assert.equal(r.screens.length, 1);
assert.equal(r.spawns.length, 0);
assert.equal(r.screens[0][1], 'ru');
for (const mode of [
  { nativeHomeAuto: true, nativeHomeBoot: true },
  { nativeHomeStart: true },
  { nativeHomeSetup: 'I' + 'a'.repeat(32) }
]) {
  r = run({ ...mode, nativeHomePairingScreen: true });
  assert.equal(r.screens.length, 0);
  assert.equal(r.spawns.length, 1);
}
