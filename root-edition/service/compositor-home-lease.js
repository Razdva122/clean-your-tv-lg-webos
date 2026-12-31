'use strict';
// The compositor receives only a short in-memory lease. This broker never writes
// recovery state and never runs a helper for an ordinary Root installation.
var ROOT = '/var/lib/clean-your-tv-root';
var BACKEND = 'c1-native-gate';
var ROUTING = 'compositor-keyfilter-v1';
var ALIAS = 'com.webos.cleanyourtv.root.lease';
var KEYFILTERS = 'com.webos.starfish.keyfilters';
var crypto = require('crypto');

function adapterName(schema) {
  if (schema === 4) return 'embedded-qml-v1';
  if (schema === 5) return 'embedded-keyfilter-v1';
  return '';
}

function keys(value, expected) {
  return (
    !!value &&
    typeof value === 'object' &&
    !Array.isArray(value) &&
    Object.keys(value).sort().join(',') === expected.split(',').sort().join(',')
  );
}
function integer(value, min, max) {
  return (
    typeof value === 'number' &&
    isFinite(value) &&
    Math.floor(value) === value &&
    value >= min &&
    value < max
  );
}
function digest(value) {
  return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);
}
function admission(value, schema) {
  var version = /^\d{1,3}\.\d{1,3}\.\d{1,3}(?:-[A-Za-z0-9.]+)?$/;
  return (
    keys(value, 'model,firmware,webos,target_sha256,target') &&
    typeof value.model === 'string' &&
    (schema === 2
      ? /^OLED(?:48|55|65|77|83)C1[A-Z0-9]{2,12}$/
      : /^[A-Za-z0-9._-]{1,128}$/
    ).test(value.model) &&
    typeof value.firmware === 'string' &&
    version.test(value.firmware) &&
    typeof value.webos === 'string' &&
    version.test(value.webos) &&
    (schema !== 2 || value.webos.indexOf('6.') === 0) &&
    digest(value.target_sha256) &&
    keys(value.target, 'dev,ino,size,mtime_ns') &&
    integer(value.target.dev, 0, Math.pow(2, 63)) &&
    integer(value.target.ino, 1, Math.pow(2, 63)) &&
    integer(value.target.size, 52, Math.pow(2, 63)) &&
    integer(value.target.mtime_ns, 0, Math.pow(2, 63))
  );
}
function validNative(value, reconnectingRefusal) {
  return (
    keys(
      value,
      'returnValue,backend,routing,state,mounted,healthy,stock_verified,stopped,token,guardian_pid,reason,profiles'
    ) &&
    value.returnValue === !reconnectingRefusal &&
    value.backend === BACKEND &&
    value.routing === ROUTING &&
    value.mounted === false &&
    value.stopped === false &&
    ((value.state === 'armed' &&
      value.healthy === true &&
      value.stock_verified === false &&
      value.guardian_pid > 0) ||
      (value.state === 'stock' &&
        value.healthy === false &&
        typeof value.stock_verified === 'boolean') ||
      (value.state === 'reconnecting' &&
        value.healthy === false &&
        value.stock_verified === false &&
        value.guardian_pid > 1 &&
        value.reason === (reconnectingRefusal ? 'home_refused' : 'none'))) &&
    value.profiles === null &&
    typeof value.reason === 'string' &&
    typeof value.token === 'string' &&
    /^[a-f0-9]{32}$/.test(value.token) &&
    integer(value.guardian_pid, 0, 2147483648)
  );
}

module.exports = function (service, options) {
  var opts = options || {};
  var fs = opts.fs || require('fs');
  var constants = fs.constants || require('constants');
  var execFile = opts.execFile || require('child_process').execFile;
  var getuid =
    opts.getuid ||
    function () {
      return process.getuid();
    };
  var later = opts.setTimeout || setTimeout;
  var clear = opts.clearTimeout || clearTimeout;
  var now =
    opts.now ||
    function () {
      var value = process.hrtime();
      return value[0] * 1000 + value[1] / 1000000;
    };
  var subscribers = Object.create(null),
    adapterSubscribers = Object.create(null),
    generation = 0,
    sequence = 0,
    token = '',
    everArmed = false;
  var pollTimer = null,
    deadline = null,
    child = null,
    homePending = null;

  function directory(path, privatePath) {
    var info = fs.lstatSync(path);
    if (
      !info.isDirectory() ||
      info.uid !== 0 ||
      info.mode & (privatePath ? 63 : 18)
    )
      throw Error('Unsafe lease directory');
  }
  function read(path, limit, executable) {
    var before = fs.lstatSync(path);
    var fd = fs.openSync(
      path,
      constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK
    );
    try {
      var info = fs.fstatSync(fd);
      if (
        !before.isFile() ||
        !info.isFile() ||
        before.ino !== info.ino ||
        before.dev !== info.dev ||
        info.uid !== 0 ||
        info.nlink !== 1 ||
        info.mode & 63 ||
        info.size > limit ||
        (executable && !(info.mode & 64))
      )
        throw Error('Unsafe lease file');
      // Node 0.12 cannot readFileSync(fd). Keep the authenticated descriptor
      // and bound reads to the verified size plus one byte to detect growth.
      var data = Buffer.alloc(info.size + 1);
      var offset = 0;
      while (offset < data.length) {
        var count = fs.readSync(fd, data, offset, data.length - offset, null);
        if (!count) break;
        offset += count;
      }
      if (offset !== info.size) throw Error('Lease file changed while reading');
      return data.slice(0, offset);
    } finally {
      fs.closeSync(fd);
    }
  }
  function authority() {
    if (getuid() !== 0) throw Error('Root lease broker required');
    ['/', '/var', '/var/lib', ROOT, ROOT + '/runtime'].forEach(function (path) {
      directory(path, false);
    });
    directory(ROOT + '/c1-keyfilter', true);
    var marker = JSON.parse(
      read(ROOT + '/home-backend.json', 8192, false).toString('utf8')
    );
    if (
      !keys(
        marker,
        'schema,backend,experimental,native_sha256,admission,routing'
      ) ||
      (marker.schema !== 2 &&
        marker.schema !== 3 &&
        !adapterName(marker.schema)) ||
      marker.backend !== BACKEND ||
      marker.routing !== ROUTING ||
      marker.experimental !== true ||
      !digest(marker.native_sha256) ||
      !admission(marker.admission, marker.schema)
    )
      throw Error('Unselected lease backend');
    var binary = read(ROOT + '/runtime/c1-keyfilter-guard', 16777216, true);
    if (
      crypto.createHash('sha256').update(binary).digest('hex') !==
      marker.native_sha256
    )
      throw Error('Changed lease helper');
    return marker;
  }
  function stop(reconnecting) {
    generation++;
    finishHome(false, reconnecting);
    if (pollTimer !== null) clear(pollTimer);
    if (deadline !== null) clear(deadline);
    pollTimer = null;
    deadline = null;
    var previous = child;
    child = null;
    if (previous) {
      try {
        previous.kill();
      } catch (_) {}
    }
    token = '';
    everArmed = false;
  }
  function respond(message, value) {
    try {
      return message.respond(value) !== false;
    } catch (_) {
      return false;
    }
  }
  function failed(message) {
    return respond(message, {
      returnValue: false,
      subscribed: false,
      backend: BACKEND,
      routing: ROUTING,
      healthy: false,
      token: token,
      sequence: sequence,
      errorText: 'C1 compositor lease unavailable'
    });
  }
  function revoke() {
    var previous = subscribers;
    subscribers = Object.create(null);
    adapterSubscribers = Object.create(null);
    Object.keys(previous).forEach(function (key) {
      failed(previous[key]);
      try {
        if (previous[key].cancel) previous[key].cancel();
      } catch (_) {}
    });
    stop();
  }
  function callerName(message) {
    try {
      return message.ls2Message.senderServiceName();
    } catch (_) {
      return '';
    }
  }
  function currentCaller(message) {
    var sender = callerName(message);
    return sender === 'com.webos.surfacemanager' || sender === KEYFILTERS;
  }
  function fresh(start, limit) {
    var elapsed = now() - start;
    return (
      typeof elapsed === 'number' &&
      isFinite(elapsed) &&
      elapsed >= 0 &&
      elapsed < limit
    );
  }
  function finishHome(ok, reconnecting) {
    if (!homePending) return;
    var pending = homePending;
    homePending = null;
    clear(pending.timer);
    if (!ok && !reconnecting && pending.child) {
      try {
        pending.child.kill();
      } catch (_) {}
    }
    var result = {
      returnValue: ok,
      backend: BACKEND,
      routing: ROUTING,
      token: pending.token
    };
    if (reconnecting) result.reconnecting = true;
    return respond(pending.message, result);
  }
  function poll(reconnectToken) {
    if (!Object.keys(subscribers).length) return stop();
    var current = generation;
    try {
      var marker = authority();
    } catch (_) {
      revoke();
      return;
    }
    function expirePoll() {
      // As on subscription replacement, SIGTERM during --home can latch
      // home_failed. Return Home to LG before cancellation can call stop().
      // The bounded child still checks the native stop and effect barriers.
      if (homePending && !adapterName(marker.schema)) {
        try {
          if (
            JSON.stringify(authority()) === JSON.stringify(marker) &&
            fresh(homePending.started, 2500)
          )
            finishHome(false, true);
        } catch (_) {
          // Lost authority requires ordinary revocation.
        }
      }
      revoke();
    }
    var completed = false,
      started = now();
    deadline = later(function () {
      if (current !== generation || completed) return;
      completed = true;
      expirePoll();
    }, 350);
    // Fixed cadence and no overlapping children: the earlier deadline retires a
    // slow invocation before the next native broker pulse can start.
    pollTimer = later(function () {
      if (current === generation) poll();
    }, 400);
    try {
      child = execFile(
        ROOT + '/runtime/c1-keyfilter-guard',
        reconnectToken ? ['--lease-reconnect', reconnectToken] : ['--lease'],
        { timeout: 350, maxBuffer: 8192 },
        function (error, stdout) {
          if (current !== generation || completed) return;
          completed = true;
          child = null;
          clear(deadline);
          deadline = null;
          var result;
          try {
            if (error && error.killed && !fresh(started, 350))
              return expirePoll();
            if (error) throw Error('Failed native lease');
            result = JSON.parse(stdout);
            if (
              !validNative(result) ||
              (everArmed &&
                !result.healthy &&
                result.state !== 'reconnecting') ||
              (token && token !== result.token)
            )
              throw Error('Invalid native lease');
            // Recheck after the child: authority lost during execution cannot
            // produce a healthy reply from a once-authenticated executable.
            authority();
            if (!fresh(started, 350)) return expirePoll();
          } catch (_) {
            revoke();
            return;
          }
          token = result.token;
          if (result.healthy) everArmed = true;
          sequence++;
          var update = {
            returnValue: true,
            subscribed: true,
            backend: BACKEND,
            routing: ROUTING,
            healthy: result.healthy,
            token: token,
            sequence: sequence
          };
          if (result.state === 'reconnecting') update.reconnecting = true;
          Object.keys(subscribers).forEach(function (key) {
            if (!respond(subscribers[key], update)) {
              delete subscribers[key];
              delete adapterSubscribers[key];
            }
          });
          if (!Object.keys(subscribers).length) stop();
        }
      );
    } catch (_) {
      revoke();
    }
  }
  var leaseService;
  try {
    authority();
    // Service's documented second argument shares request activities and idle
    // lifetime with the primary service. The alias needs no activity grant.
    leaseService = opts.createService(ALIAS, service.activityManager, {
      noBuiltinMethods: true
    });
  } catch (_) {
    return false;
  }
  leaseService.register(
    'c1Lease',
    function (message) {
      var adapter =
        keys(message.payload, 'subscribe,adapter') &&
        (message.payload.adapter === 'embedded-qml-v1' ||
          message.payload.adapter === 'embedded-keyfilter-v1')
          ? message.payload.adapter
          : '';
      var reconnect =
        keys(message.payload, 'subscribe,reconnect') &&
        typeof message.payload.reconnect === 'string' &&
        /^[a-f0-9]{32}$/.test(message.payload.reconnect);
      // The hub-authenticated service name is independent of application metadata.
      if (
        !currentCaller(message) ||
        !message.isSubscription ||
        (!keys(message.payload, 'subscribe') && !adapter && !reconnect) ||
        message.payload.subscribe !== true ||
        typeof message.uniqueToken !== 'string' ||
        !message.uniqueToken ||
        (!reconnect && Object.keys(subscribers).length >= 2) ||
        subscribers[message.uniqueToken]
      ) {
        failed(message);
        return;
      }
      try {
        var schema = authority().schema;
        if (
          (adapter && adapter !== adapterName(schema)) ||
          (schema === 5 && (!adapter || callerName(message) !== KEYFILTERS))
        )
          throw Error('Adapter not selected');
      } catch (_) {
        failed(message);
        return;
      }
      if (reconnect) {
        try {
          if (
            adapterName(schema) ||
            (token && token !== message.payload.reconnect)
          )
            throw Error('Reconnect attempt changed');
          var prior = Object.keys(subscribers);
          if (
            prior.some(function (key) {
              return adapterSubscribers[key];
            })
          )
            throw Error('Adapter owns subscription');
          var previous = subscribers;
          subscribers = Object.create(null);
          // Let the bounded native dispatch finish. Killing it here would
          // convert a transport retry into a durable native launch fault.
          stop(true);
          prior.forEach(function (key) {
            try {
              if (previous[key].cancel) previous[key].cancel();
            } catch (_) {}
          });
        } catch (_) {
          failed(message);
          return;
        }
      }
      if (adapter) {
        adapterSubscribers[message.uniqueToken] = true;
      }
      var first = !Object.keys(subscribers).length;
      subscribers[message.uniqueToken] = message;
      if (first) {
        generation++;
        token = '';
        poll(reconnect ? message.payload.reconnect : undefined);
      }
    },
    function (message) {
      delete subscribers[message.uniqueToken];
      delete adapterSubscribers[message.uniqueToken];
      if (!Object.keys(subscribers).length) stop();
    }
  );
  leaseService.register('c1AdapterStatus', function (message) {
    var sender;
    try {
      sender = message.ls2Message.senderServiceName();
    } catch (_) {}
    if (
      typeof sender !== 'string' ||
      (sender !== 'com.palm.lunasend' &&
        !/^com\.webos\.lunasend-[A-Za-z0-9._-]+$/.test(sender)) ||
      message.isSubscription ||
      !keys(message.payload, '')
    ) {
      respond(message, { returnValue: false });
      return;
    }
    try {
      var adapter = adapterName(authority().schema);
      if (
        !adapter ||
        (sender === 'com.palm.lunasend' && adapter !== 'embedded-qml-v1')
      )
        throw Error('Adapter not selected');
      respond(message, {
        returnValue: true,
        adapter: adapter,
        attached: Object.keys(adapterSubscribers).some(function (key) {
          return !!subscribers[key];
        })
      });
    } catch (_) {
      respond(message, { returnValue: false });
    }
  });
  leaseService.register('c1Home', function (message) {
    // W18H's stock lunaCall.send adds this exact field to one-shot requests.
    var ribbonRequest =
      keys(message.payload, 'token,subscribe') &&
      message.payload.subscribe === false &&
      callerName(message) === KEYFILTERS;
    if (
      !currentCaller(message) ||
      message.isSubscription ||
      (!keys(message.payload, 'token') && !ribbonRequest) ||
      typeof message.payload.token !== 'string' ||
      !/^[a-f0-9]{32}$/.test(message.payload.token) ||
      !everArmed ||
      message.payload.token !== token ||
      homePending
    ) {
      respond(message, {
        returnValue: false,
        backend: BACKEND,
        routing: ROUTING,
        token: ''
      });
      return;
    }
    try {
      if ((authority().schema === 5) !== ribbonRequest) {
        failed(message);
        return;
      }
    } catch (_) {
      failed(message);
      revoke();
      return;
    }
    var pending = {
      message: message,
      token: token,
      generation: generation,
      started: now(),
      child: null,
      timer: null
    };
    homePending = pending;
    pending.timer = later(function () {
      if (homePending !== pending) return;
      finishHome(false);
      revoke();
    }, 2500);
    try {
      pending.child = execFile(
        ROOT + '/runtime/c1-keyfilter-guard',
        ['--home', pending.token],
        { timeout: 2400, maxBuffer: 8192 },
        function (error, stdout) {
          if (homePending !== pending) return;
          var reconnecting = false;
          try {
            if (
              pending.generation !== generation ||
              pending.token !== token ||
              !fresh(pending.started, 2500)
            )
              throw Error('Expired Home dispatch');
            var result = JSON.parse(stdout);
            reconnecting =
              !!error &&
              error.code === 1 &&
              !error.killed &&
              result.state === 'reconnecting' &&
              result.reason === 'home_refused';
            if (
              !validNative(result, reconnecting) ||
              (!reconnecting && (error || !result.healthy)) ||
              result.token !== pending.token
            )
              throw Error('Home dispatch failed');
            authority();
            if (!fresh(pending.started, 2500))
              throw Error('Expired Home dispatch verification');
          } catch (_) {
            finishHome(false);
            revoke();
            return;
          }
          if (!finishHome(!reconnecting, reconnecting)) revoke();
        }
      );
    } catch (_) {
      finishHome(false);
      revoke();
    }
  });
};
