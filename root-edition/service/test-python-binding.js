'use strict';
const assert = require('assert'),
  vm = require('vm'),
  fs = require('fs'),
  crypto = require('crypto'),
  path = require('path'),
  os = require('os');
const state = '/var/lib/clean-your-tv-root',
  pin = '4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea';
const executable = '/var/lib/clean-your-tv-python/' + pin + '/bin/python3.13',
  slot = path.dirname(path.dirname(executable));
const digest = (raw) => crypto.createHash('sha256').update(raw).digest('hex');
let files = {},
  metadata = {},
  spawns = 0,
  invoke,
  allowSpawn = false,
  lastOptions;
const fakeFs = {
  lstatSync(name) {
    if (
      (name === state + '/python-launcher' ||
        name === state + '/python-runtime.json') &&
      !files[name]
    ) {
      let e = Error();
      e.code = 'ENOENT';
      throw e;
    }
    const file = Object.prototype.hasOwnProperty.call(files, name),
      meta = metadata[name] || {};
    return {
      uid: meta.uid === undefined ? 0 : meta.uid,
      mode: meta.mode === undefined ? (file ? 0o100700 : 0o40755) : meta.mode,
      nlink: 1,
      size: file ? Buffer.byteLength(files[name]) : 0,
      isSymbolicLink: () => !!meta.link,
      isFile: () => file,
      isDirectory: () => !file
    };
  },
  readFileSync(name, encoding) {
    return encoding ? files[name] : Buffer.from(files[name]);
  },
  existsSync(name) {
    return Object.prototype.hasOwnProperty.call(files, name);
  }
};
const marker = path.join(
  fs.mkdtempSync(path.join(os.tmpdir(), 'root-binding-')),
  'executed'
);
const child = {
  execFile(command, args, options, callback) {
    spawns++;
    if (!allowSpawn) throw Error('unexpected service spawn');
    lastOptions = options;
    callback(null, '{"returnValue":true}');
    return {};
  },
  spawnSync(command) {
    spawns++;
    if (files[command] && files[command].indexOf('touch ') !== -1)
      require('child_process').execFileSync('/bin/sh', ['-c', files[command]]);
    return { status: 0 };
  }
};
const helperModule = { exports: {} };
vm.runInNewContext(fs.readFileSync(__dirname + '/../python_boot.js', 'utf8'), {
  module: helperModule,
  require(name) {
    if (name === 'fs') return fakeFs;
    if (name === 'child_process') return child;
    return require(name);
  }
});
const helper = helperModule.exports;
const bootstrapArgs = [
  'node',
  'bootstrap-node.js',
  '--',
  'pid',
  'roles',
  'service'
];
const serviceProcess = { getuid: () => 0, argv: bootstrapArgs };
let vendorAdopts = [];
const vendorManager = {
  activities: {},
  timerStopped: 0,
  _add(id, activity) {
    this.timerStopped++;
    this.activities[id] = activity;
  },
  adopt(activity, callback) {
    vendorAdopts.push(activity);
    if (callback) callback({ payload: { returnValue: false } });
  }
};
vm.runInNewContext(fs.readFileSync(__dirname + '/service.js', 'utf8'), {
  require(name) {
    if (name === 'webos-service')
      return function () {
        assert.deepEqual(Array.from(serviceProcess.argv), [
          ...bootstrapArgs,
          '--disable-activity-creation'
        ]);
        this.register = function () {};
        this.activityManager = vendorManager;
      };
    if (name === './handlers') {
      const handlers = (fn) => {
        invoke = fn;
        return {};
      };
      handlers.audio = require('./handlers').audio;
      return handlers;
    }
    if (name === 'child_process') return child;
    if (name === 'fs') return fakeFs;
    if (name === state + '/python_boot.js') return helper;
    return require(name);
  },
  __dirname,
  process: serviceProcess
});
assert.strictEqual(serviceProcess.argv, bootstrapArgs);
(async () => {
  assert.equal(helper.command(state), '/usr/bin/python3');
  files[executable] = 'verified-python';
  files[slot + '/.cytv-runtime.json'] = JSON.stringify({
    schema: 1,
    archive_sha256: pin,
    files: { 'bin/python3.13': digest(files[executable]) }
  });
  const receipt = JSON.stringify({
    schema: 1,
    executable,
    archive_sha256: pin,
    inventory_sha256: digest(files[slot + '/.cytv-runtime.json'])
  });
  const launcher =
    '#!/bin/sh\nunset PYTHONHOME PYTHONPATH\nexport PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\nexec ' +
    executable +
    ' "$@"\n';
  function restore() {
    metadata = {};
    files[state + '/python-runtime.json'] = receipt;
    files[state + '/python-launcher'] = launcher;
    files[executable] = 'verified-python';
  }
  restore();
  assert.equal(helper.command(state), state + '/python-launcher');
  assert.equal(helper.run(state, state + '/runtime/cli.py', ['boot']), 0);
  assert.equal(spawns, 1);
  spawns = 0;
  const faults = [
    () => {
      files[state + '/python-launcher'] = '#!/bin/sh\ntouch ' + marker + '\n';
    },
    () => {
      delete files[state + '/python-runtime.json'];
    },
    () => {
      files[state + '/python-runtime.json'] = receipt.replace(
        pin,
        'a'.repeat(64)
      );
    },
    () => {
      metadata[state + '/python-launcher'] = { link: true };
    },
    () => {
      metadata[state + '/python-launcher'] = { mode: 0o100777 };
    },
    () => {
      metadata[state] = { mode: 0o40777 };
    },
    () => {
      metadata[state + '/python-runtime.json'] = { uid: 1 };
    },
    () => {
      files[executable] = 'changed-python';
    }
  ];
  for (const fault of faults) {
    restore();
    fault();
    assert.throws(() => helper.run(state, state + '/runtime/cli.py', ['boot']));
    await assert.rejects(() => invoke('boot'));
    assert.equal(spawns, 0, 'boot spawned before binding verification');
    assert.equal(fs.existsSync(marker), false, 'altered launcher executed');
  }
  restore();
  allowSpawn = true;
  await invoke('enable');
  assert.equal(
    lastOptions.timeout,
    90000,
    'ordinary enable must outlive the 60-second guarded trial'
  );
  files[state + '/home-backend.json'] = 'experimental';
  await invoke('enable');
  assert.equal(
    lastOptions.timeout,
    90000,
    'gate permits delayed stock close and idle handoff'
  );
  await invoke('status');
  assert.equal(
    lastOptions.timeout,
    30000,
    'descriptor does not extend other operations'
  );
  // W17M: the Palm-created recovery activity is adopted locally; the vendor
  // adoption (and its bus-side complete) stays for every other registration.
  const receiptPath = state + '/activity-registration.json',
    palmReceipt = JSON.stringify({
      creator: 'com.palm.lunasend',
      activity: {
        name: 'com.cleanyourtv.root.preview.service.recovery',
        callback: {
          method: 'luna://com.cleanyourtv.root.preview.service/boot',
          params: { reason: 'activity' }
        }
      }
    });
  function adopt(activity) {
    const replies = [];
    vendorManager.adopt(activity, (reply) => replies.push(reply));
    return replies;
  }
  const foreign = { activityId: 7 };
  assert.deepEqual(adopt(foreign), [{ payload: { returnValue: false } }]);
  assert.deepEqual(vendorAdopts, [foreign]);
  assert.equal(foreign.isDummyActivity, undefined);
  files[receiptPath] = palmReceipt;
  const palm = { activityId: 42 };
  assert.deepEqual(adopt(palm), [
    { payload: { returnValue: true, adopted: true } }
  ]);
  assert.deepEqual(vendorAdopts, [foreign], 'Palm activity reached the bus');
  assert.equal(palm.isDummyActivity, true);
  assert.equal(vendorManager.timerStopped, 1);
  assert.equal(typeof vendorManager.activities[42].cancel, 'function');
  for (const receipt of [
    palmReceipt.replace(
      'com.palm.lunasend',
      'com.webos.lunasend-cytvrootrecovery'
    ),
    palmReceipt.replace('/boot', '/status'),
    'not json'
  ]) {
    files[receiptPath] = receipt;
    const other = { activityId: 43 };
    assert.deepEqual(adopt(other), [{ payload: { returnValue: false } }]);
    assert.equal(other.isDummyActivity, undefined);
  }
  files[receiptPath] = palmReceipt;
  assert.deepEqual(adopt({ activityId: '44' }), [
    { payload: { returnValue: false } }
  ]);
  assert.equal(vendorAdopts.length, 5);
  serviceProcess.getuid = () => 1000;
  assert.deepEqual(adopt({ activityId: 45 }), [
    { payload: { returnValue: false } }
  ]);
  serviceProcess.getuid = () => 0;
  assert.equal(vendorManager.timerStopped, 1);
  console.log(
    'Root service and boot reject invalid Python bindings before execution'
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
