'use strict';
var assert = require('assert'),
  crypto = require('crypto'),
  fs = require('fs');
var install = fs.existsSync(__dirname + '/compositor-home-lease.js')
  ? require('./compositor-home-lease')
  : null;
assert.strictEqual(
  typeof install,
  'function',
  'C1 broker must register the private method'
);
var ROOT = '/var/lib/clean-your-tv-root',
  binary = Buffer.from('native helper fixture');
function fixture(uid, initialChange, diskDirectory) {
  var callbacks = [],
    timers = [],
    cancel,
    handler,
    homeHandler,
    adapterStatusHandler,
    clock = 0,
    calls = [],
    files = {},
    metadata = {},
    replies = [];
  var admission = {
    model: 'OLED55C1PUB',
    firmware: '03.50.10',
    webos: '6.4.0',
    target_sha256: 'b'.repeat(64),
    target: { dev: 1, ino: 2, size: 52, mtime_ns: 123 }
  };
  var marker = {
    schema: 2,
    backend: 'c1-native-gate',
    experimental: true,
    routing: 'compositor-keyfilter-v1',
    native_sha256: crypto.createHash('sha256').update(binary).digest('hex'),
    admission: admission
  };
  files[ROOT + '/home-backend.json'] = Buffer.from(JSON.stringify(marker));
  files[ROOT + '/runtime/c1-keyfilter-guard'] = binary;
  function stat(path) {
    if (metadata[path] instanceof Error) throw metadata[path];
    var isfile = !!files[path];
    return Object.assign(
      {
        uid: 0,
        mode: isfile ? (path.endsWith('.json') ? 0o600 : 0o700) : 0o700,
        nlink: 1,
        size: isfile ? files[path].length : 0,
        ino: 1,
        dev: 1,
        isDirectory: function () {
          return !isfile;
        },
        isFile: function () {
          return isfile;
        }
      },
      metadata[path] || {}
    );
  }
  var realFds = {},
    fileIndex = 0,
    positions = {};
  var fakefs = {
    constants: require('fs').constants,
    lstatSync: stat,
    openSync: function (p, flags) {
      if (!files[p]) throw Error('missing');
      positions[p] = 0;
      if (diskDirectory) {
        var file = diskDirectory + '/lease-' + ++fileIndex;
        fs.writeFileSync(file, files[p]);
        var fd = fs.openSync(file, flags);
        realFds[fd] = p;
        return fd;
      }
      return p;
    },
    fstatSync: function (fd) {
      return stat(realFds[fd] || fd);
    },
    readFileSync: function (p) {
      if (typeof p === 'number') return fs.readFileSync(p);
      return files[p];
    },
    readSync: function (fd, buffer, offset, length, position) {
      if (typeof fd === 'number')
        return fs.readSync(fd, buffer, offset, length, position);
      var start = positions[fd] || 0;
      var size = files[fd].copy(
        buffer,
        offset,
        start,
        start + Math.min(length, 17)
      );
      positions[fd] = start + size;
      return size;
    },
    closeSync: function (fd) {
      if (typeof fd === 'number') fs.closeSync(fd);
    }
  };
  var opts = {
    now: function () {
      return clock;
    },
    fs: fakefs,
    getuid: function () {
      return uid === undefined ? 0 : uid;
    },
    setTimeout: function (fn, ms) {
      var t = { fn: fn, ms: ms, clear: false };
      timers.push(t);
      return t;
    },
    clearTimeout: function (t) {
      t.clear = true;
    },
    execFile: function (path, args, options, cb) {
      var call = { path: path, args: args, options: options, killed: false };
      calls.push(call);
      callbacks.push(cb);
      return {
        kill: function () {
          call.killed = true;
        }
      };
    }
  };
  var service = { activityManager: { shared: true } },
    aliasCount = 0;
  opts.createService = function (name, manager, settings) {
    assert.strictEqual(name, 'com.webos.cleanyourtv.root.lease');
    assert.strictEqual(
      manager,
      service.activityManager,
      'alias must share primary activity manager'
    );
    assert.strictEqual(settings.noBuiltinMethods, true);
    aliasCount++;
    return {
      register: function (name, fn, onCancel) {
        assert(['c1Lease', 'c1Home', 'c1AdapterStatus'].includes(name));
        if (name === 'c1AdapterStatus') {
          adapterStatusHandler = fn;
          assert.strictEqual(onCancel, undefined);
          return;
        }
        if (name === 'c1Home') {
          homeHandler = fn;
          assert.strictEqual(onCancel, undefined);
        } else {
          handler = fn;
          cancel = onCancel;
        }
      }
    };
  };
  if (initialChange) initialChange(files, metadata);
  install(service, opts);
  function message(
    token,
    caller = 'com.webos.surfacemanager',
    applicationID = ''
  ) {
    return {
      uniqueToken: token || 'one',
      isSubscription: true,
      payload: { subscribe: true },
      ls2Message: {
        applicationID: function () {
          return applicationID;
        },
        senderServiceName: function () {
          return caller;
        }
      },
      respond: function (v) {
        replies.push(v);
      }
    };
  }
  return {
    opts: opts,
    files: files,
    metadata: metadata,
    calls: calls,
    callbacks: callbacks,
    timers: timers,
    replies: replies,
    advance: function (ms) {
      clock += ms;
    },
    home: function (payload, caller, response, applicationID) {
      var m = message('home', caller, applicationID);
      m.isSubscription = false;
      m.payload = payload || { token: 'a'.repeat(32) };
      if (response) m.respond = response;
      homeHandler(m);
    },
    aliasCount: aliasCount,
    adapterStatus: function (caller, payload, subscription) {
      var m = message('status', caller || 'com.webos.lunasend-test');
      m.isSubscription = subscription === true;
      m.payload = payload === undefined ? {} : payload;
      assert.strictEqual(typeof adapterStatusHandler, 'function');
      adapterStatusHandler(m);
    },
    subscribe: function (m) {
      if (handler) handler(m || message());
    },
    message: message,
    cancel: function (m) {
      cancel(m);
    },
    tick: function (ms) {
      var t = timers.find(function (t) {
        return !t.clear && t.ms === ms;
      });
      assert(t, 'missing timer ' + ms);
      t.clear = true;
      t.fn();
    },
    reply: function (v, idx) {
      callbacks[idx === undefined ? callbacks.length - 1 : idx](
        null,
        JSON.stringify(v)
      );
    }
  };
}
function native(token) {
  return {
    returnValue: true,
    backend: 'c1-native-gate',
    routing: 'compositor-keyfilter-v1',
    state: 'armed',
    mounted: false,
    healthy: true,
    stock_verified: false,
    stopped: false,
    token: token || 'a'.repeat(32),
    guardian_pid: 99,
    reason: '',
    profiles: null
  };
}
if (process.argv[2] === '--warm-policy') {
  const { service, role, api } = JSON.parse(fs.readFileSync(0, 'utf8'));
  assert(role.allowedNames.includes(service));
  const inbound = role.permissions.find(
    (entry) => entry.service === service
  ).inbound;
  // Group membership was cached before CYTV scanned its policy. Model the
  // factory exact-name inbound check and method group intersection.
  function dispatch(caller, groups, method, handler) {
    if (
      !inbound.includes(caller) ||
      !groups.some((group) =>
        (api[group] || []).includes(service + '/' + method)
      )
    )
      return false;
    handler();
    return true;
  }
  ['com.webos.surfacemanager', 'com.webos.starfish.keyfilters'].forEach(
    (caller) => {
      const groups = [
        'all',
        'luna.internal.public',
        'signals.all',
        'signals.register'
      ];
      if (caller === 'com.webos.surfacemanager') groups.push('private');
      const a = fixture();
      assert(
        dispatch(caller, groups, 'c1Lease', () =>
          a.subscribe(a.message('warm', caller))
        ),
        caller + ' must reach c1Lease with cached factory groups'
      );
      assert.strictEqual(a.calls.at(-1).args.length, 1);
      assert.strictEqual(a.calls.at(-1).args[0], '--lease');
      a.reply(native());
      assert.strictEqual(a.replies.at(-1).healthy, true);
      assert(
        dispatch(caller, groups, 'c1Home', () => a.home(undefined, caller)),
        caller + ' must reach c1Home with cached factory groups'
      );
      assert.strictEqual(a.calls.at(-1).args.length, 2);
      assert.strictEqual(a.calls.at(-1).args[0], '--home');
      assert.strictEqual(a.calls.at(-1).args[1], 'a'.repeat(32));
      a.reply(native());
      assert.strictEqual(a.replies.at(-1).returnValue, true);
      function rejected() {
        assert.fail('ungranted method reached the broker');
      }
      for (const method of ['c1Lease', 'c1Home'])
        assert.strictEqual(
          dispatch('com.foreign.client', ['all'], method, rejected),
          false
        );
      assert.strictEqual(dispatch(caller, groups, 'status', rejected), false);
    }
  );
  process.exit(0);
}
var f = fixture();
if (process.argv[2]) {
  var disk = fixture(undefined, undefined, process.argv[2]);
  assert.strictEqual(
    disk.aliasCount,
    1,
    'real descriptor reads must establish lease authority'
  );
  disk.subscribe();
  assert.strictEqual(disk.calls.length, 1);
  disk.reply(native());
  assert.strictEqual(disk.replies.at(-1).healthy, true);
}
var retry = fixture();
var predecessor = retry.message('predecessor');
var cancelled = false;
predecessor.cancel = function () {
  cancelled = true;
  retry.cancel(predecessor);
};
retry.subscribe(predecessor);
retry.reply(native());
var next = retry.message('replacement');
next.payload = { subscribe: true, reconnect: 'b'.repeat(32) };
retry.subscribe(next);
assert.strictEqual(
  retry.calls.length,
  1,
  'wrong attempt cannot replace stream'
);
assert.strictEqual(cancelled, false);
retry.home();
var pendingDispatch = retry.calls.at(-1);
next.payload.reconnect = 'a'.repeat(32);
retry.subscribe(next);
assert.strictEqual(cancelled, true);
assert.strictEqual(pendingDispatch.killed, false);
assert.strictEqual(retry.replies.at(-1).reconnecting, true);
var reconnectArgs = retry.calls.at(-1).args;
assert.strictEqual(reconnectArgs.length, 2);
assert.strictEqual(reconnectArgs[0], '--lease-reconnect');
assert.strictEqual(reconnectArgs[1], 'a'.repeat(32));
retry.reply(
  Object.assign(native(), {
    state: 'reconnecting',
    healthy: false,
    reason: 'none'
  })
);
assert.strictEqual(retry.replies.at(-1).reconnecting, true);
retry.tick(400);
retry.reply(native());
assert.strictEqual(retry.replies.at(-1).healthy, true);

// #923: a wake-time lease timeout can race an already authorized Home.
[
  'timer',
  'late',
  'killed',
  'embedded',
  'changed',
  'invalid',
  'home-timeout'
].forEach(function (scenario) {
  var wake = fixture(
    undefined,
    scenario === 'embedded' ? embeddedMarker : undefined
  );
  var stream = wake.message();
  stream.cancel = function () {
    wake.cancel(stream);
  };
  wake.subscribe(stream);
  wake.reply(native());
  var results = [];
  wake.home(undefined, undefined, function (result) {
    results.push(result);
  });
  var dispatch = wake.calls[1];
  wake.tick(400);
  if (scenario === 'changed') delete wake.files[ROOT + '/home-backend.json'];
  if (scenario === 'killed') {
    wake.advance(350);
    wake.callbacks[2]({ killed: true });
  } else if (scenario === 'late') {
    wake.advance(351);
    wake.reply(native());
  } else if (scenario === 'invalid') wake.reply({ stopped: true });
  else if (scenario === 'home-timeout') wake.tick(2500);
  else wake.tick(350);
  var recover =
    scenario === 'timer' || scenario === 'late' || scenario === 'killed';
  assert.strictEqual(dispatch.killed, !recover, scenario);
  assert.strictEqual(results.length, 1);
  assert.strictEqual(results[0].returnValue, false);
  assert.strictEqual(results[0].reconnecting, recover ? true : undefined);
  assert.strictEqual(wake.replies.at(-1).healthy, false);
  var count = wake.replies.length;
  wake.reply(native(), 1);
  wake.reply(native(), 2);
  assert.strictEqual(results.length, 1);
  assert.strictEqual(wake.replies.length, count);
});

assert.strictEqual(f.calls.length, 0, 'module load never starts native');
f.subscribe();
assert.strictEqual(f.calls.length, 1);
assert.strictEqual(f.calls[0].args.length, 1);
assert.strictEqual(f.calls[0].args[0], '--lease');
assert.strictEqual(f.calls[0].path, ROOT + '/runtime/c1-keyfilter-guard');
assert(f.calls[0].options.timeout <= 1000);
f.reply(native());
assert.strictEqual(f.replies.at(-1).healthy, true);
assert.strictEqual(f.replies.at(-1).sequence, 1);
f.tick(400);
f.reply(native());
assert.strictEqual(f.replies.at(-1).sequence, 2);
f.cancel(f.message());
var count = f.calls.length;
f.timers
  .filter(function (t) {
    return !t.clear;
  })
  .forEach(function (t) {
    t.fn();
  });
assert.strictEqual(f.calls.length, count, 'no pulses after cancel');
f = fixture();
f.subscribe(f.message('bad', 'com.attacker'));
assert.strictEqual(f.calls.length, 0);
assert.strictEqual(f.replies.at(-1).returnValue, false);
f = fixture();
var bad = f.message();
bad.payload.command = '--restore';
f.subscribe(bad);
assert.strictEqual(f.calls.length, 0);
[
  function (f) {
    delete f.files[ROOT + '/home-backend.json'];
  },
  function (f) {
    f.files[ROOT + '/runtime/c1-keyfilter-guard'] = Buffer.from('tampered');
  },
  function (f) {
    f.metadata[ROOT + '/runtime'] = { mode: 0o777 };
  },
  function (f) {
    f.metadata[ROOT + '/home-backend.json'] = { uid: 1000 };
  },
  function (f) {
    var path = ROOT + '/home-backend.json';
    f.metadata[path] = { size: f.files[path].length - 1 };
  },
  function (f) {
    var path = ROOT + '/home-backend.json';
    f.metadata[path] = { size: f.files[path].length + 1 };
  },
  function (f) {
    f.metadata[ROOT + '/c1-keyfilter'] = { mode: 0o755 };
  },
  function (f) {
    var m = JSON.parse(f.files[ROOT + '/home-backend.json']);
    m.schema = 1;
    f.files[ROOT + '/home-backend.json'] = Buffer.from(JSON.stringify(m));
  }
].forEach(function (change) {
  var a = fixture();
  change(a);
  a.subscribe();
  assert.strictEqual(a.calls.length, 0);
  assert.strictEqual(a.replies.at(-1).healthy, false);
});
f = fixture();
f.subscribe();
f.reply(native());
f.metadata[ROOT + '/runtime/c1-keyfilter-guard'] = { uid: 1 };
f.tick(400);
assert.strictEqual(f.calls.length, 1);
assert.strictEqual(
  f.replies.at(-1).healthy,
  false,
  'lost root authority revokes'
);
f = fixture();
f.subscribe();
f.tick(350);
assert.strictEqual(f.replies.at(-1).healthy, false);
var length = f.replies.length;
f.reply(native());
assert.strictEqual(
  f.replies.length,
  length,
  'late child cannot revive timed out lease'
);
[
  Object.assign(native(), { mounted: true }),
  Object.assign(native(), { stopped: true }),
  Object.assign(native(), { guardian_pid: 0 }),
  Object.assign(native(), { routing: 'legacy' }),
  Object.assign(native(), { state: 'stopped' })
].forEach(function (value) {
  var a = fixture();
  a.subscribe();
  a.reply(value);
  assert.strictEqual(a.replies.at(-1).healthy, false);
});
f = fixture();
f.subscribe();
f.reply(native());
f.tick(400);
f.reply(native('b'.repeat(32)));
assert.strictEqual(
  f.replies.at(-1).healthy,
  false,
  'attempt changes revoke subscription'
);
f = fixture();
f.subscribe();
f.cancel(f.message());
f.subscribe(f.message('two'));
f.reply(native(), 0);
assert.strictEqual(
  f.replies.length,
  0,
  'old child cannot publish into new subscriber generation'
);
f.reply(native(), 1);
assert.strictEqual(f.replies.at(-1).healthy, true);
f = fixture();
f.subscribe();
f.reply(
  Object.assign(native(), {
    state: 'stock',
    healthy: false,
    stock_verified: true,
    guardian_pid: 0
  })
);
assert.strictEqual(f.replies.at(-1).returnValue, true);
assert.strictEqual(f.replies.at(-1).healthy, false);
f.tick(400);
f.reply(native());
assert.strictEqual(
  f.replies.at(-1).healthy,
  true,
  'pending bootstrap must reach ready'
);
f.tick(400);
f.reply(
  Object.assign(native(), {
    state: 'stock',
    healthy: false,
    stock_verified: true,
    guardian_pid: 0
  })
);
assert.strictEqual(
  f.replies.at(-1).returnValue,
  false,
  'postarmed readiness loss ends stream'
);
f = fixture(1000);
f.subscribe();
assert.strictEqual(f.calls.length, 0, 'nonroot cannot start lease');
f = fixture();
f.subscribe();
f.subscribe(f.message('two'));
f.subscribe(f.message('three'));
assert.strictEqual(
  f.replies.at(-1).returnValue,
  false,
  'subscriber count bounded'
);
f.cancel(f.message());
f.reply(native());
assert.strictEqual(
  f.replies.at(-1).healthy,
  true,
  'remaining subscriber retains live pulse'
);
f.cancel(f.message('two'));
var pending = f.timers.filter(function (t) {
  return !t.clear;
});
assert.strictEqual(pending.length, 0);
f = fixture();
var broken = f.message();
broken.respond = function () {
  throw Error('subscriber gone');
};
f.subscribe(broken);
f.reply(native());
assert.strictEqual(
  f.timers.filter(function (t) {
    return !t.clear;
  }).length,
  0,
  'failed delivery stops pulses'
);
f = fixture();
f.subscribe();
f.reply(Object.assign(native(), { unexpected: true }));
assert.strictEqual(
  f.replies.at(-1).healthy,
  false,
  'unknown native fields rejected'
);
f = fixture();
var silent = f.message();
silent.respond = function () {
  return false;
};
f.subscribe(silent);
f.reply(native());
assert.strictEqual(
  f.timers.filter(function (t) {
    return !t.clear;
  }).length,
  0,
  'LS2 respond false must stop pulses'
);
[null, undefined, 'com.webos.surfacemanager'].forEach(function (applicationID) {
  var a = fixture();
  var nativeMessage = a.message();
  nativeMessage.ls2Message.applicationID = function () {
    return applicationID;
  };
  a.subscribe(nativeMessage);
  assert.strictEqual(
    a.calls.length,
    1,
    'authenticated senderServiceName is authoritative regardless of applicationID'
  );
});
assert.strictEqual(
  fixture(1000).aliasCount,
  0,
  'nonroot service does not register alias'
);
assert.strictEqual(
  fixture(undefined, function (files) {
    delete files[ROOT + '/home-backend.json'];
  }).aliasCount,
  0,
  'normal Root does not register alias'
);
f = fixture();
f.subscribe();
f.advance(351);
f.reply(native());
assert.strictEqual(
  f.replies.at(-1).healthy,
  false,
  'elapsed deadline rejects late callback before timer dispatch'
);
f = fixture();
f.subscribe();
f.reply(native());
f.home();
assert.strictEqual(f.calls.at(-1).args.length, 2);
assert.strictEqual(f.calls.at(-1).args[0], '--home');
assert.strictEqual(f.calls.at(-1).args[1], 'a'.repeat(32));
assert(f.calls.at(-1).options.timeout >= 2300);
var beforeHome = f.calls.length;
f.tick(400);
assert.strictEqual(
  f.calls.length,
  beforeHome + 1,
  'lease polls continue during independent Home barrier'
);
f.reply(native(), 1);
assert.strictEqual(f.replies.at(-1).returnValue, true);
assert.strictEqual(f.replies.at(-1).token, 'a'.repeat(32));
f = fixture();
f.subscribe();
f.reply(native());
f.home();
var reconnectingNative = Object.assign(native(), {
  state: 'reconnecting',
  healthy: false,
  reason: 'none'
});
f.callbacks.at(-1)(
  { code: 1 },
  JSON.stringify(
    Object.assign({}, reconnectingNative, {
      returnValue: false,
      reason: 'home_refused'
    })
  )
);
assert.strictEqual(f.replies.at(-1).reconnecting, true);
assert.strictEqual(f.replies.at(-1).returnValue, false);
f.tick(400);
f.reply(reconnectingNative);
assert.strictEqual(f.replies.at(-1).reconnecting, true);
f.tick(400);
f.reply(native());
assert.strictEqual(f.replies.at(-1).healthy, true);
assert.strictEqual(f.replies.at(-1).reconnecting, undefined);
f = fixture();
f.subscribe();
f.reply(native());
f.home({ token: 'a'.repeat(32), command: '--restore' });
assert.strictEqual(f.calls.length, 1, 'home has no arbitrary args');
f.home(undefined, 'com.attacker');
assert.strictEqual(f.calls.length, 1);
f.home({ token: 'b'.repeat(32) });
assert.strictEqual(f.calls.length, 1, 'token must match current stream');
f = fixture();
f.subscribe();
f.reply(native());
f.home();
f.callbacks.at(-1)(
  null,
  JSON.stringify(
    Object.assign(native(), {
      returnValue: false,
      healthy: false,
      stopped: true,
      state: 'stopped'
    })
  )
);
assert.strictEqual(
  f.replies.at(-1).returnValue,
  false,
  'native stopped Home failure reaches Qt'
);
assert.strictEqual(
  f.timers.filter(function (t) {
    return !t.clear;
  }).length,
  0,
  'failed Home revokes leases'
);
f = fixture();
f.subscribe();
f.reply(native());
f.home();
f.tick(2500);
assert.strictEqual(f.replies.at(-1).returnValue, false);
var afterTimeout = f.replies.length;
f.reply(native(), 1);
assert.strictEqual(
  f.replies.length,
  afterTimeout,
  'late Home cannot complete retired request'
);
f = fixture();
f.subscribe();
f.reply(native());
f.home();
f.advance(2501);
f.reply(native(), 1);
assert.strictEqual(
  f.replies.at(-1).returnValue,
  false,
  'monotonic deadline rejects late Home callback before timer'
);
f = fixture();
f.subscribe();
f.reply(native());
f.home(undefined, undefined, function () {
  return false;
});
f.reply(native());
assert.strictEqual(
  f.replies.at(-1).healthy,
  false,
  'lost Home response revokes routing'
);
assert.strictEqual(
  f.timers.filter(function (t) {
    return !t.clear;
  }).length,
  0
);
var registered = {},
  serviceManagers = [];
require('vm').runInNewContext(
  fs.readFileSync(__dirname + '/service.js', 'utf8'),
  {
    process: process,
    __dirname: __dirname,
    require: function (name) {
      if (name === 'webos-service')
        return function () {
          this.activityManager = {};
          this.register = function (n, f) {
            registered[n] = f;
          };
        };
      if (name === './compositor-home-lease')
        return function (main, options) {
          assert.strictEqual(typeof options.createService, 'function');
          options.createService(
            'com.webos.cleanyourtv.root.lease',
            main.activityManager,
            { noBuiltinMethods: true }
          );
          serviceManagers.push(main.activityManager);
        };
      if (name === './handlers') {
        var h = function () {
          return {};
        };
        h.audio = function () {};
        return h;
      }
      return require(name);
    }
  }
);
assert.strictEqual(
  registered.c1Lease,
  undefined,
  'main service must not expose lease method'
);
assert.strictEqual(
  serviceManagers.length,
  1,
  'real service supplies alias factory independently of recovery handlers'
);
function schema3(files, model, sdk) {
  var m = JSON.parse(files[ROOT + '/home-backend.json']);
  m.schema = 3;
  m.admission.model = model;
  m.admission.webos = sdk;
  m.admission.firmware = '23.25.55';
  files[ROOT + '/home-backend.json'] = Buffer.from(JSON.stringify(m));
}
[
  undefined,
  function (files) {
    schema3(files, 'OLED55C37LA', '9.2.2');
  },
  embeddedMarker
].forEach(function (setup) {
  var trusted = ['com.webos.surfacemanager', 'com.webos.starfish.keyfilters'];
  trusted.forEach(function (caller) {
    var a = fixture(undefined, setup);
    a.subscribe(a.message('one', caller));
    assert.strictEqual(a.calls.length, 1, caller + ' can subscribe to c1Lease');
    a.reply(native());
    assert.strictEqual(a.replies.at(-1).healthy, true);
    a.home(undefined, caller);
    assert.strictEqual(a.calls.length, 2, caller + ' can call c1Home');
    assert.strictEqual(a.calls.at(-1).args.length, 2);
    assert.strictEqual(a.calls.at(-1).args[0], '--home');
    assert.strictEqual(a.calls.at(-1).args[1], 'a'.repeat(32));
    a.reply(native());
    assert.strictEqual(a.replies.at(-1).returnValue, true);
  });
  var a = fixture(undefined, setup);
  a.subscribe();
  a.reply(native());
  [
    '',
    'com.foreign.client',
    ...trusted.map((name) => name + '.foreign')
  ].forEach(function (caller) {
    trusted.forEach(function (forgedID) {
      a.subscribe(a.message('forged', caller, forgedID));
      assert.strictEqual(a.replies.at(-1).returnValue, false);
      a.home(undefined, caller, undefined, forgedID);
      assert.strictEqual(a.replies.at(-1).returnValue, false);
      assert.strictEqual(
        a.calls.length,
        1,
        'foreign sender cannot invoke native'
      );
    });
  });
});
['55NANO77SRA', 'OLED55C37LA', '55UP7000PUA', '60UJ6050-UA'].forEach(
  function (model) {
    var a = fixture(undefined, function (files) {
      schema3(files, model, '9.2.2');
    });
    a.subscribe();
    assert.strictEqual(a.calls.length, 1, 'schema3 is model-independent');
    a.reply(native());
    assert.strictEqual(a.replies.at(-1).healthy, true);
  }
);
['3.9.0', '4.4.3', '5.6.2', '10.3.1', '12.0.0'].forEach(function (sdk) {
  var a = fixture(undefined, function (files) {
    schema3(files, 'capability-admitted', sdk);
  });
  a.subscribe();
  assert.strictEqual(
    a.calls.length,
    1,
    'recorded SDK must not substitute for capability admission'
  );
  a.reply(native());
  assert.strictEqual(a.replies.at(-1).healthy, true);
});
var unsupported = fixture(undefined, function (files) {
  schema3(files, '55NANO77SRA', 'invalid');
});
assert.strictEqual(
  unsupported.aliasCount,
  0,
  'malformed observation is not admitted'
);
var disguised = fixture(undefined, function (files) {
  schema3(files, '55NANO77SRA', '9.2.2');
  var m = JSON.parse(files[ROOT + '/home-backend.json']);
  m.schema = 2;
  files[ROOT + '/home-backend.json'] = Buffer.from(JSON.stringify(m));
});
assert.strictEqual(
  disguised.aliasCount,
  0,
  'schema2 retains C1-only admission'
);
console.log('C1 and experimental compositor lease broker tests passed');

function embeddedMarker(files) {
  var m = JSON.parse(files[ROOT + '/home-backend.json']);
  m.schema = 4;
  m.admission.model = 'capability-admitted';
  m.admission.firmware = '99.0.1';
  m.admission.webos = '3.9.0';
  files[ROOT + '/home-backend.json'] = Buffer.from(JSON.stringify(m));
}
var embedded = fixture(undefined, embeddedMarker);
var ribbon = fixture(undefined, function (files) {
  embeddedMarker(files);
  var path = ROOT + '/home-backend.json';
  var marker = JSON.parse(files[path]);
  marker.schema = 5;
  files[path] = Buffer.from(JSON.stringify(marker));
});
var keyfilters = 'com.webos.starfish.keyfilters';
var ribbonSubscription = ribbon.message('ribbon', keyfilters);
ribbonSubscription.payload.adapter = 'embedded-keyfilter-v1';
ribbon.subscribe(ribbonSubscription);
assert.strictEqual(
  ribbon.calls.length,
  1,
  'W18H attaches to the guarded lease'
);
ribbon.reply(native());
ribbon.adapterStatus();
var ribbonStatus = ribbon.replies.at(-1);
assert.deepEqual(Object.keys(ribbonStatus).sort(), [
  'adapter',
  'attached',
  'returnValue'
]);
assert.strictEqual(ribbonStatus.adapter, 'embedded-keyfilter-v1');
assert.strictEqual(ribbonStatus.attached, true);
assert.strictEqual(ribbonStatus.returnValue, true);
ribbon.home({ token: 'a'.repeat(32), subscribe: true }, keyfilters);
ribbon.home(
  { token: 'a'.repeat(32), subscribe: false },
  'com.webos.surfacemanager'
);
assert.strictEqual(
  ribbon.calls.length,
  1,
  'alternate callers and subscriptions cannot launch'
);
ribbon.home({ token: 'a'.repeat(32), subscribe: false }, keyfilters);
assert.strictEqual(
  ribbon.calls.length,
  2,
  'stock W18H send requests a guarded Home launch'
);
assert.strictEqual(ribbon.calls.at(-1).args[0], '--home');

assert.strictEqual(
  embedded.aliasCount,
  1,
  'embedded adapter uses the C1 lease broker'
);
embedded.adapterStatus();
var adapterStatus = embedded.replies.at(-1);
assert.deepEqual(Object.keys(adapterStatus).sort(), [
  'adapter',
  'attached',
  'returnValue'
]);
assert.strictEqual(adapterStatus.returnValue, true);
assert.strictEqual(adapterStatus.adapter, 'embedded-qml-v1');
assert.strictEqual(adapterStatus.attached, false);
var wrapper = embedded.message('wrapper');
wrapper.payload.adapter = 'embedded-qml-v1';
embedded.subscribe(wrapper);
assert.strictEqual(embedded.calls.length, 1);
embedded.adapterStatus();
assert.strictEqual(embedded.replies.at(-1).attached, true);
embedded.reply(native());
embedded.cancel(wrapper);
embedded.adapterStatus();
assert.strictEqual(embedded.replies.at(-1).attached, false);
assert.strictEqual(
  embedded.calls.length,
  1,
  'status and cancel do not execute a helper'
);

embedded = fixture(undefined, embeddedMarker);
embedded.subscribe();
embedded.adapterStatus();
assert.strictEqual(
  embedded.replies.at(-1).attached,
  false,
  'ordinary subscriber is not wrapper proof'
);
wrapper = embedded.message('wrapper');
wrapper.payload.adapter = 'embedded-qml-v1';
embedded.subscribe(wrapper);
embedded.callbacks[0](new Error('guard unavailable'));
embedded.adapterStatus();
assert.strictEqual(
  embedded.replies.at(-1).attached,
  false,
  'revocation retires wrapper proof'
);

[
  undefined,
  function (files) {
    schema3(files, 'capability-admitted', '9.2.2');
  }
].forEach(function (setup) {
  var old = fixture(undefined, setup);
  var tagged = old.message('tagged');
  tagged.payload.adapter = 'embedded-qml-v1';
  old.subscribe(tagged);
  assert.strictEqual(
    old.replies.at(-1).returnValue,
    false,
    'old adapters reject tagged subscriptions'
  );
  assert.strictEqual(old.calls.length, 0);
  old.adapterStatus();
  assert.strictEqual(old.replies.at(-1).returnValue, false);
});

[
  'com.webos.surfacemanager',
  'com.attacker',
  'com.palm.lunasend-bogus',
  'com.webos.lunasend',
  'com.webos.lunasend-',
  'com.webos.lunasend-test/forged',
  ''
].forEach(function (caller) {
  var locked = fixture(undefined, embeddedMarker);
  locked.adapterStatus(caller || 'com.attacker');
  assert.strictEqual(
    locked.replies.at(-1).returnValue,
    false,
    'adapter status caller rejected: ' + caller
  );
  assert.strictEqual(locked.calls.length, 0);
});
var palmProbe = fixture(undefined, embeddedMarker);
palmProbe.adapterStatus('com.palm.lunasend');
assert.strictEqual(palmProbe.replies.at(-1).returnValue, true);
[{ subscribe: true }, { command: '--home' }, null, []].forEach(
  function (payload) {
    var locked = fixture(undefined, embeddedMarker);
    locked.adapterStatus(undefined, payload);
    assert.strictEqual(locked.replies.at(-1).returnValue, false);
  }
);
embedded = fixture(undefined, embeddedMarker);
embedded.adapterStatus(undefined, {}, true);
assert.strictEqual(embedded.replies.at(-1).returnValue, false);
embedded.files[ROOT + '/runtime/c1-keyfilter-guard'] =
  Buffer.from('changed helper');
embedded.adapterStatus();
assert.strictEqual(
  embedded.replies.at(-1).returnValue,
  false,
  'status rechecks authority'
);

['other-adapter', null, true].forEach(function (adapter) {
  var locked = fixture(undefined, embeddedMarker);
  var tagged = locked.message('tagged');
  tagged.payload.adapter = adapter;
  locked.subscribe(tagged);
  assert.strictEqual(locked.replies.at(-1).returnValue, false);
  assert.strictEqual(locked.calls.length, 0);
});
embedded = fixture(undefined, embeddedMarker);
wrapper = embedded.message('wrapper');
wrapper.payload.adapter = 'embedded-qml-v1';
wrapper.respond = function () {
  return false;
};
embedded.subscribe(wrapper);
embedded.reply(native());
embedded.adapterStatus();
assert.strictEqual(
  embedded.replies.at(-1).attached,
  false,
  'failed delivery retires wrapper proof'
);

console.log('Embedded compositor adapter broker tests passed');
