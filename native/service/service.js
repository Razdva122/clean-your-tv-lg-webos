'use strict';
var fs = require('fs'),
  Service = require('webos-service'),
  claim = require('./boot-state').claim;
var service = new Service('com.local.nativehome.service');
var secureState = require('./state-permissions');
secureState(__dirname + '/state', function (x) {
  console.error(JSON.stringify(x));
});
secureState(
  '/media/developer/apps/usr/palm/applications/com.local.nativehome/state',
  function (x) {
    console.error(JSON.stringify(x));
  }
);
var name = 'com.local.nativehome.boot';
function read() {
  try {
    return JSON.parse(
      secureState.readRecord(__dirname + '/state', 'startup-state')
    );
  } catch (e) {
    return { enabled: false };
  }
}
function save(state) {
  secureState.atomicRecord(
    __dirname + '/state',
    'startup-state',
    JSON.stringify(state)
  );
}
function boot() {
  return require('./boot-state').identity(
    fs.readFileSync('/proc/sys/kernel/random/boot_id', 'utf8').trim(),
    fs.readFileSync('/proc/stat', 'utf8')
  );
}
function call(uri, args, cb) {
  service.call(uri, args, function (m) {
    cb(m.payload);
  });
}
function complete(message, result) {
  fs.writeFileSync(
    '/tmp/nativehome-boot-callback.json',
    JSON.stringify({
      time: Date.now(),
      result: result,
      activity: message.payload.$activity
    })
  );
  if (message.payload.$activity && message.activity)
    service.activityManager.complete(
      message.activity,
      { restart: true },
      function (a) {
        fs.writeFileSync(
          '/tmp/nativehome-boot-complete.json',
          JSON.stringify({ time: Date.now(), activity: a })
        );
        message.respond({ returnValue: true, result: result });
      }
    );
  else message.respond({ returnValue: true, result: result });
}
service.register('status', function (m) {
  try {
    m.respond({
      returnValue: true,
      state: read(),
      boot: boot(),
      blocked: blocked(),
      running: running(),
      callback: readDebug('/tmp/nativehome-boot-callback.json'),
      complete: readDebug('/tmp/nativehome-boot-complete.json')
    });
  } catch (e) {
    m.respond({ returnValue: false, errorText: String(e) });
  }
});
service.register('disable', function (m) {
  try {
    save({ enabled: false });
    call(
      'luna://com.palm.activitymanager/cancel',
      { activityName: name },
      function (r) {
        m.respond({ returnValue: true, cancel: r });
      }
    );
  } catch (e) {
    m.respond({ returnValue: false, errorText: String(e) });
  }
});
service.register('enable', function (m) {
  try {
    save({ enabled: true, boot: boot(), schema: 3 });
    m.respond({ returnValue: true });
  } catch (e) {
    m.respond({ returnValue: false, errorText: String(e) });
  }
});
service.register('tick', function (m) {
  try {
    if (blocked()) {
      complete(m, { blocked: true });
      return;
    }
    var state = read(),
      next = claim(state, boot(), blocked()),
      activity = m.payload && m.payload.$activity,
      verifiedInterval =
        m.activity &&
        activity &&
        typeof activity.activityId === 'number' &&
        activity.activityId > 0 &&
        m.activity.activityId === activity.activityId &&
        (activity.name === undefined || activity.name === name) &&
        (m.sender === 'com.palm.activitymanager' ||
          m.sender === 'com.webos.service.activitymanager' ||
          m.sender === 'com.local.nativehome') &&
        m.payload.intervalSeconds === 30;
    if (!next) {
      // The first real callback confirms the replacement without rearming boot.
      if (
        verifiedInterval &&
        state.enabled === true &&
        state.schema === 3 &&
        state.intervalSeconds !== 30
      ) {
        state.intervalSeconds = 30;
        save(state);
      }
      complete(m, { skipped: true });
      return;
    }
    // Persist before launching: a crash or watchdog exit must never create a restart loop.
    next.schema = 3;
    if (verifiedInterval || state.intervalSeconds === 30)
      next.intervalSeconds = 30;
    next.claimedAt = Date.now();
    save(next);
    call(
      'luna://com.webos.applicationManager/launch',
      {
        id: 'com.local.nativehome',
        params: { nativeHomeAuto: true, nativeHomeBoot: true }
      },
      function (r) {
        var current = read();
        // Keep a schedule update or Stop that arrived during the launch.
        if (
          current.enabled === true &&
          current.schema === next.schema &&
          current.boot === next.boot &&
          current.claimedAt === next.claimedAt
        ) {
          current.launch = r;
          save(current);
        }
        complete(m, r);
      }
    );
  } catch (e) {
    complete(m, { returnValue: false, errorText: String(e) });
  }
});

function readDebug(p) {
  try {
    return JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (e) {
    return null;
  }
}

function blocked() {
  return ['blocked', 'watchdog'].some(function (name) {
    try {
      fs.statSync(
        '/media/developer/apps/usr/palm/applications/com.local.nativehome/state/' +
          name
      );
      return true;
    } catch (e) {
      return e.code !== 'ENOENT';
    }
  });
}

var inventoryPending = null;
service.register('listApps', function (message) {
  if (!inventoryPending)
    inventoryPending = require('./app-inventory')({ details: true });
  var request = inventoryPending;
  request.then(
    function (apps) {
      if (inventoryPending === request) inventoryPending = null;
      message.respond(
        Array.isArray(apps)
          ? { returnValue: true, apps: apps }
          : {
              returnValue: true,
              apps: apps.apps,
              installedIds: apps.installedIds
            }
      );
    },
    function () {
      if (inventoryPending === request) inventoryPending = null;
      message.respond({
        returnValue: false,
        errorText: 'App inventory unavailable'
      });
    }
  );
});

// Check the controller identity as well as its PID; stale state is not running.
function running() {
  var pid;
  try {
    pid = fs
      .readFileSync(
        '/media/developer/apps/usr/palm/applications/com.local.nativehome/state/controller.pid',
        'utf8'
      )
      .trim();
    if (!/^[1-9][0-9]*$/.test(pid)) return false;
    var args = fs.readFileSync('/proc/' + pid + '/cmdline', 'utf8').split('\0');
    return (
      args[0] === 'com.local.nativehome' ||
      args.indexOf(
        '/media/developer/apps/usr/palm/applications/com.local.nativehome/native.js'
      ) >= 0
    );
  } catch (error) {
    // The service can see the saved PID while its jail hides the process.
    // An unreadable identity does not establish that the controller exited.
    return !pid && error.code === 'ENOENT' ? false : null;
  }
}
