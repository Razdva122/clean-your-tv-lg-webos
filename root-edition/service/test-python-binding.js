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
let routeSpawn;
const serviceMetadata = {};
const child = {
  execFile(command, args, options, callback) {
    if (routeSpawn) return routeSpawn(command, args, options, callback);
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
let primary,
  nextId = 0;
const active = new Set(),
  vendorAdopts = [];
const vendorManager = {
  create(method, callback) {
    assert.equal(method, 'boot');
    const local = { activityId: 'local-' + ++nextId };
    active.add(local);
    callback(local);
  },
  complete(activity, callback) {
    assert.ok(
      active.delete(activity),
      'only release the request-local hold once'
    );
    callback(activity);
  },
  adopt(activity) {
    vendorAdopts.push(activity);
  }
};
function dispatch(handle, raw) {
  const manager = this.activityManager;
  const payload = JSON.parse(raw.payload());
  const activity = payload.$activity;
  const deliver = () =>
    this.methods[raw.method()]({
      payload,
      respond(result) {
        raw.respond(JSON.stringify(result));
        manager.complete(activity, () => {});
      }
    });
  if (activity.type && activity.type.continuous)
    manager.create(raw.method(), deliver);
  else
    manager.adopt(activity, (reply) => {
      if (reply.payload.returnValue) deliver();
    });
}
vm.runInNewContext(fs.readFileSync(__dirname + '/service.js', 'utf8'), {
  require(name) {
    if (name === 'webos-service')
      return function () {
        assert.deepEqual(Array.from(serviceProcess.argv), [
          ...bootstrapArgs,
          '--disable-activity-creation'
        ]);
        primary = this;
        this.methods = {};
        this.register = (method, fn) => {
          this.methods[method] = fn;
        };
        this._dispatch = dispatch;
        this.activityManager = vendorManager;
      };
    if (name === './package.json') return serviceMetadata;
    if (name === './handlers') {
      const handlers = (fn) => {
        invoke = fn;
        return require('./handlers')(fn);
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
      activity: require('./activity.json')
    });
  const activity = { activityId: 42 };
  const payload = { reason: 'activity', $activity: activity };
  const replies = [];
  function send(overrides = {}, body = payload) {
    primary._dispatch(
      {},
      {
        method: () => 'boot',
        category: () => '/',
        isSubscription: () => false,
        senderServiceName: () => 'com.palm.activitymanager',
        payload: () => JSON.stringify(body),
        respond: (value) => replies.push(JSON.parse(value)),
        ...overrides
      }
    );
  }
  function delegated(overrides, body) {
    const before = vendorAdopts.length;
    send(overrides, body);
    assert.equal(vendorAdopts.length, before + 1);
    assert.equal(active.size, 0);
  }
  delegated();
  for (const invalid of [
    palmReceipt.replace(
      'com.palm.lunasend',
      'com.webos.lunasend-cytvrootrecovery'
    ),
    palmReceipt.replace('/boot', '/status'),
    palmReceipt.replace('.recovery', '.other'),
    'not json'
  ]) {
    files[receiptPath] = invalid;
    delegated();
  }
  files[receiptPath] = palmReceipt;
  for (const id of [0, -1, 1.5, '44', null, Number.MAX_SAFE_INTEGER + 1])
    delegated({}, { ...payload, $activity: { activityId: id } });
  delegated({}, { ...payload, $activity: { activityId: 43, name: 'other' } });
  delegated({ method: () => 'restore' });
  delegated({ category: () => '/other' });
  delegated({ senderServiceName: () => 'com.palm.lunasend' });
  delegated({ isSubscription: () => true });
  delegated({}, { ...payload, reason: 'other' });
  delegated({}, { ...payload, extra: true });
  serviceProcess.getuid = () => 1000;
  delegated();
  serviceProcess.getuid = () => 0;

  const home = 'com.cleanyourtv.root.preview';
  let pending;
  let routeReply;
  function route(splitRoute, caller = home, extra = {}, method = 'enable') {
    routeReply = undefined;
    primary.methods[method]({
      payload: { splitRoute, ...extra },
      ls2Message: { applicationID: () => caller },
      respond: (r) => {
        routeReply = r.returnValue;
      }
    });
    return routeReply;
  }
  routeSpawn = (command, args, options, callback) => {
    pending = { command, args: Array.from(args), options, callback };
  };
  assert.equal(route(true), false);
  serviceMetadata.nativeSplitOverlay = true;
  assert.equal(route(true, home + '.other'), false);
  assert.equal(route(false, null), false);
  assert.equal(route('true'), false);
  assert.equal(route(true, home, { presentation: 'ribbon' }), false);
  assert.equal(route(true, home, {}, 'status'), false);
  serviceProcess.getuid = () => 1000;
  assert.equal(route(true), false);
  serviceProcess.getuid = () => 0;
  assert.equal(pending, undefined);
  for (const [requested, observed, success] of [
    [true, false, false],
    [true, true, true],
    [false, false, true]
  ]) {
    assert.equal(route(requested, home + ' 123'), undefined);
    assert.deepEqual(pending.args, [
      state + '/runtime/cli.py',
      'split-route',
      requested ? 'ribbon' : 'card'
    ]);
    assert.equal(pending.options.timeout, 10000);
    assert.equal(route(!requested), false);
    pending.callback(
      null,
      JSON.stringify({ returnValue: true, result: { ribbon: observed } })
    );
    assert.equal(routeReply, success);
  }
  route(true);
  pending.callback(Error('timeout'));
  assert.equal(routeReply, false);
  route(false);
  pending.callback(null, 'invalid');
  assert.equal(routeReply, false);
  routeSpawn = undefined;
  const before = vendorAdopts.length;
  assert.equal(nextId, 0);
  const settle = () => new Promise((resolve) => setImmediate(resolve));
  for (const extra of [{}, {}, { type: { continuous: true } }]) {
    const previous = spawns;
    send({}, { ...payload, $activity: { ...activity, ...extra } });
    assert.equal(active.size, 1);
    await settle();
    assert.equal(spawns, previous + 1);
    assert.equal(lastOptions.timeout, 120000);
    assert.deepEqual(replies.shift(), {
      root: true,
      returnValue: true,
      result: { returnValue: true }
    });
    assert.equal(active.size, 0);
  }
  send();
  send();
  assert.equal(active.size, 2);
  await settle();
  assert.equal(
    replies.filter((r) => r.errorText === 'Recovery busy').length,
    1
  );
  assert.equal(replies.filter((r) => r.returnValue).length, 1);
  assert.equal(active.size, 0);
  assert.equal(vendorAdopts.length, before);
  assert.strictEqual(primary.activityManager, vendorManager);
  console.log(
    'Root service and boot reject invalid Python bindings before execution'
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
