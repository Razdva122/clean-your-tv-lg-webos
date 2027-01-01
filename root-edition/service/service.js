'use strict';
var Service = require('webos-service');
var execFile = require('child_process').execFile;
var recordStartup =
  process.getuid() === 0 ? require('./startup-diagnostics') : function () {};
function pythonCommand() {
  return require('/var/lib/clean-your-tv-root/python_boot.js').command(
    '/var/lib/clean-your-tv-root'
  );
}
var runtime = '/var/lib/clean-your-tv-root/runtime/cli.py';
// LS2 snapshots provided groups at connection/category registration. Attach our
// fixed APIs first; an optional grant failure must never disable recovery.
if (process.getuid() === 0) {
  try {
    require('child_process').execFileSync(
      pythonCommand(),
      [runtime, 'provision-wallpaper-access'],
      { timeout: 30000, maxBuffer: 16384 }
    );
  } catch (_) {}
}
// The vendor ActivityManager reads this option while constructing the service.
// Keep request bookkeeping local without changing the launcher or LS2 grants.
var launcherArgs = process.argv;
var service;
try {
  if (
    process.getuid() === 0 &&
    launcherArgs.indexOf('--disable-activity-creation') === -1
  )
    process.argv = launcherArgs.concat('--disable-activity-creation');
  service = new Service('com.cleanyourtv.root.preview.service');
} finally {
  process.argv = launcherArgs;
}

// W17M denies bus-side adopt/complete. Only the primary service's verified
// boot request gets a local lifetime. The compositor shares the real manager.
// Keep the original payload for handlers.boot and let Message.respond release
// the vendor-created local hold, never the persistent activity's numeric ID.
var vendorDispatch = service._dispatch;
if (typeof vendorDispatch === 'function')
  service._dispatch = function (handle, message) {
    if (process.getuid() !== 0 || !palmRecoveryRequest(message))
      return vendorDispatch.apply(this, arguments);
    var manager = this.activityManager;
    var request = Object.create(this);
    var hold;
    function acquire(callback) {
      manager.create('boot', function (local) {
        hold = local;
        callback(local);
      });
    }
    request.activityManager = {
      adopt: function (activity, callback) {
        acquire(function () {
          callback({ payload: { returnValue: true, adopted: true } });
        });
      },
      // Some vendor versions use create for continuous activities.
      create: function (method, callback) {
        acquire(callback);
      },
      complete: function (activity, callback) {
        if (!hold) return;
        var local = hold;
        hold = null;
        return manager.complete(local, callback);
      }
    };
    return vendorDispatch.apply(request, arguments);
  };

function palmRecoveryRequest(message) {
  try {
    if (
      message.method() !== 'boot' ||
      message.category() !== '/' ||
      message.isSubscription() ||
      message.senderServiceName() !== 'com.palm.activitymanager'
    )
      return false;
    var payload = JSON.parse(message.payload());
    var id = payload.$activity && payload.$activity.activityId;
    if (
      payload.reason !== 'activity' ||
      Object.keys(payload).length !== 2 ||
      !Number.isSafeInteger(id) ||
      id <= 0
    )
      return false;
    var receipt = JSON.parse(
      require('fs').readFileSync(
        '/var/lib/clean-your-tv-root/activity-registration.json',
        'utf8'
      )
    );
    var spec = receipt.activity;
    return (
      receipt.creator === 'com.palm.lunasend' &&
      spec.name === 'com.cleanyourtv.root.preview.service.recovery' &&
      spec.callback.method ===
        'luna://com.cleanyourtv.root.preview.service/boot' &&
      spec.callback.params.reason === 'activity' &&
      Object.keys(spec.callback.params).length === 1 &&
      (payload.$activity.name === undefined ||
        payload.$activity.name === spec.name)
    );
  } catch (_) {
    return false;
  }
}

// Independent subscription lane: a serialized recovery operation cannot delay
// lease revocation, and normal Root never spawns this C1-only helper.
require('./compositor-home-lease')(service, {
  createService: function (id, activityManager, options) {
    return new Service(id, activityManager, options);
  }
});

// Audio recovery has a separate process-wide transaction lock and never runs on service load.
var audio = require('./handlers').audio(
  function () {
    return process.getuid();
  },
  function (command) {
    return new Promise(function (resolve, reject) {
      var executable = pythonCommand();
      execFile(
        executable,
        [runtime, 'audio', command],
        { timeout: 45000, maxBuffer: 16384 },
        function (error, stdout) {
          if (error) return reject(new Error('Audio recovery unavailable'));
          try {
            resolve(JSON.parse(stdout));
          } catch (_) {
            reject(new Error('Invalid audio response'));
          }
        }
      );
    });
  }
);

var handlers = require('./handlers')(
  function (command, transaction) {
    return new Promise(function (resolve, reject) {
      if (process.getuid() !== 0)
        return reject(new Error('Root recovery service required'));
      if (
        [
          'boot',
          'status',
          'restore',
          'enable',
          'confirm',
          'domain-blocking'
        ].indexOf(command) === -1
      )
        return reject(new Error('Unknown operation'));
      var selected = pythonCommand();
      var executable = command === 'boot' ? '/bin/sh' : selected;
      var args =
        command === 'boot'
          ? [__dirname + '/boot-recover.sh']
          : [runtime, command];
      if (command === 'confirm' || command === 'domain-blocking')
        args.push(transaction);
      // Allow the guarded trial and its recovery to report a final result.
      execFile(
        executable,
        args,
        {
          timeout:
            command === 'restore'
              ? 600000
              : command === 'boot'
                ? 120000
                : command === 'enable'
                  ? 90000
                  : 30000,
          maxBuffer: 65536
        },
        function (error, stdout) {
          if (error)
            return reject(
              new Error('Recovery operation failed; inspect runtime status')
            );
          try {
            resolve(JSON.parse(stdout));
          } catch (_) {
            reject(new Error('Invalid runtime response'));
          }
        }
      );
    });
  },
  audio,
  function (command, sources) {
    return new Promise(function (resolve, reject) {
      if (
        process.getuid() !== 0 ||
        ['status', 'configure', 'card-on', 'card-off'].indexOf(command) < 0
      )
        return reject(Error('Root startup settings unavailable'));
      var child = execFile(
        pythonCommand(),
        [runtime, 'startup', command],
        { timeout: 10000, maxBuffer: 16384 },
        function (error, stdout) {
          if (error) return reject(Error('Root startup settings unavailable'));
          try {
            resolve(JSON.parse(stdout));
          } catch (_) {
            reject(Error('Invalid startup response'));
          }
        }
      );
      child.stdin.end(command === 'configure' ? JSON.stringify(sources) : '');
    });
  },
  require('./presentation-context')(
    execFile,
    function () {
      return process.getuid();
    },
    pythonCommand,
    runtime
  )
);
// Route changes share the private Home ACL, never the activation handler.
var routing = false;
function publishRoute(message, method, payload) {
  function refuse() {
    message.respond({ returnValue: false, errorCode: 'route-unavailable' });
  }
  if (
    method !== 'enable' ||
    Array.isArray(payload) ||
    Object.keys(payload).length !== 1 ||
    typeof payload.splitRoute !== 'boolean' ||
    routing ||
    process.getuid() !== 0 ||
    require('./package.json').nativeSplitOverlay !== true
  )
    return refuse();
  routing = true;
  try {
    execFile(
      pythonCommand(),
      [runtime, 'split-route', payload.splitRoute ? 'ribbon' : 'card'],
      { timeout: 10000, maxBuffer: 4096 },
      function (error, stdout) {
        routing = false;
        if (error) return refuse();
        var reply;
        try {
          reply = JSON.parse(stdout);
        } catch (_) {
          return refuse();
        }
        if (
          !reply ||
          reply.returnValue !== true ||
          !reply.result ||
          reply.result.ribbon !== payload.splitRoute
        )
          return refuse();
        message.respond({ returnValue: true });
      }
    );
  } catch (_) {
    routing = false;
    refuse();
  }
}
Object.keys(handlers).forEach(function (method) {
  var status = method === 'status';
  service.register(method, function (message) {
    var payload = message.payload;
    var route =
      payload && Object.prototype.hasOwnProperty.call(payload, 'splitRoute');
    if (
      route ||
      (payload &&
        payload.presentation &&
        (payload.epoch !== undefined || method === 'enable'))
    ) {
      var caller;
      try {
        caller = message.ls2Message.applicationID();
      } catch (_) {}
      if (
        typeof caller !== 'string' ||
        caller.split(' ')[0] !== 'com.cleanyourtv.root.preview'
      )
        return message.respond({
          returnValue: false,
          errorCode: 'caller-not-authorized'
        });
    }
    if (route) return publishRoute(message, method, payload);
    if (status) recordStartup('status-requested');
    handlers[method](message.payload).then(function (result) {
      result.root = process.getuid() === 0;
      message.respond(result);
      if (status) recordStartup('status-response-returned');
    });
  });
  if (status) recordStartup('status-registered');
});
// Activity registration belongs to the root installer, not the web service.

var inventoryPending = null,
  inventoryPriority = null,
  inputStatus = require('./app-inventory').inputHandler();
service.register('listApps', function (message) {
  if (
    message.payload &&
    Object.prototype.hasOwnProperty.call(message.payload, 'inputs')
  )
    return inputStatus(message);
  var priorityIds = message.payload ? message.payload.priorityIds : undefined;
  if (priorityIds === undefined) priorityIds = [];
  if (
    !Array.isArray(priorityIds) ||
    priorityIds.length > 200 ||
    priorityIds.some(function (id) {
      return typeof id !== 'string' || !id || id.length > 256;
    })
  ) {
    message.respond({ returnValue: false, errorText: 'Invalid icon priority' });
    return;
  }
  var knownToken = message.payload && message.payload.catalogToken;
  var priority = JSON.stringify(priorityIds);
  if (!inventoryPending || inventoryPriority !== priority) {
    inventoryPending = require('./app-inventory')(
      undefined,
      undefined,
      priorityIds,
      true,
      true
    );
    inventoryPriority = priority;
  }
  var request = inventoryPending;
  request.then(
    function (apps) {
      if (inventoryPending === request) inventoryPending = null;
      // A conditional poll and a full caller can share the same live SAM read.
      if (typeof apps === 'function') apps = apps(knownToken);
      if (apps.unchanged) {
        message.respond({
          returnValue: true,
          unchanged: true,
          catalogToken: knownToken
        });
        return;
      }
      message.respond(
        Array.isArray(apps)
          ? { returnValue: true, apps: apps }
          : {
              returnValue: true,
              apps: apps.apps,
              installedIds: apps.installedIds,
              catalogToken: apps.catalogToken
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

// This HTTP receiver never exposes recovery or root runtime operations.
var themeReceiver = require('./theme-receiver');
themeReceiver(service, { appId: 'com.cleanyourtv.root.preview' });
require('./weather')(service, {
  appId: 'com.cleanyourtv.root.preview',
  hold: themeReceiver.activityHold(service, 'weatherForecast')
});

// Optional local screensaver APIs never delay the existing recovery handlers.
// New bundles supply these private modules and an explicit screensaver-v1 ACL;
// retained installations without that capability keep their previous service.
try {
  if (require('./package.json').screensaverProtocol === 1)
    require('./screensaver-register')(service, {
      createAdapter: require('./screensaver'),
      controller: require('./screensaver-runtime/controller'),
      createLG: require('./screensaver-lg'),
      settings: require('./screensaver-runtime/settings'),
      hold: themeReceiver.activityHold(service, 'screensaver'),
      execute: function (command, payload) {
        return new Promise(function (resolve, reject) {
          if (
            process.getuid() !== 0 ||
            ['status', 'configure'].indexOf(command) < 0
          )
            return reject(Error('Screensaver owner unavailable'));
          var child = execFile(
            pythonCommand(),
            [runtime, 'screensaver', command],
            { timeout: 2000, maxBuffer: 8192 },
            function (error, stdout) {
              if (error) return reject(Error('Screensaver owner unavailable'));
              try {
                var response = JSON.parse(stdout);
                if (response.returnValue !== true || !response.result)
                  throw Error('Unavailable');
                resolve(response.result);
              } catch (_) {
                reject(Error('Screensaver owner unavailable'));
              }
            }
          );
          child.stdin.end(
            command === 'configure' ? JSON.stringify(payload) : ''
          );
        });
      }
    }).resume();
} catch (_) {}
