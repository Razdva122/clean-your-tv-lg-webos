'use strict';
var fs = require('fs'),
  Service = require('webos-service'),
  diagnostics = require('./diagnostics');
var service = new Service('com.gathin.tvhome.renewal');
var dir = __dirname + '/state',
  activityName = 'com.gathin.tvhome.renewal.hourly';
var manager, worker, requestLG;
function activityCall(uri, payload, diagnosticOperation) {
  return new Promise(function (resolve) {
    var ended = false,
      request,
      timer = setTimeout(function () {
        finish({ returnValue: false }, 'TIMEOUT');
      }, 10000);
    function finish(r, code) {
      if (ended) return;
      ended = true;
      clearTimeout(timer);
      if (request && request.cancel) {
        try {
          request.cancel();
        } catch (_) {
          // Request cleanup must not replace the outcome of the call.
        }
      }
      if (diagnosticOperation && (!r || r.returnValue !== true)) {
        r = {
          returnValue: false,
          diagnostic: {
            component: 'renewal',
            operation: diagnosticOperation,
            code: code || 'REJECTED',
            errorCode: r && r.errorCode
          }
        };
      }
      resolve(r);
    }
    try {
      request = service.call(uri, payload, function (m) {
        finish(m && m.payload);
      });
    } catch (_) {
      finish({ returnValue: false }, 'CALL_EXCEPTION');
    }
  });
}
function readConfig() {
  var text;
  try {
    text = fs.readFileSync(dir + '/settings.json', 'utf8');
  } catch (e) {
    if (e.code === 'ENOENT') return { enabled: false };
    throw diagnostics.storage('settings', 'read', e);
  }
  try {
    var value = JSON.parse(text);
    if (!value || typeof value !== 'object' || Array.isArray(value))
      throw { code: 'INVALID_STATE' };
    return value;
  } catch (e) {
    throw diagnostics.storage('settings', 'parse', e);
  }
}
function saveConfig(s) {
  try {
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { mode: 448 });
  } catch (e) {
    throw diagnostics.storage('settings', 'mkdir', e);
  }
  try {
    fs.writeFileSync(dir + '/settings.tmp', JSON.stringify(s), { mode: 384 });
  } catch (e) {
    throw diagnostics.storage('settings', 'write', e);
  }
  try {
    fs.renameSync(dir + '/settings.tmp', dir + '/settings.json');
  } catch (e) {
    throw diagnostics.storage('settings', 'rename', e);
  }
}
var io = require('./local-io').createLocalIO({
  stateFile: dir + '/renewal.json',
  request: async function (op, token) {
    if (!manager.allowed()) throw new Error('disabled');
    if (!requestLG) requestLG = require('./transport').createRequest();
    return requestLG(op, token);
  }
});
var readToken = io.readToken;
io.readToken = async function () {
  if (!manager.allowed()) return '';
  return readToken();
};
worker = require('./renewal').createRenewal(io, { enabled: true });
manager = require('./manager')({
  load: readConfig,
  save: saveConfig,
  now: Date.now,
  run: function () {
    return worker.run();
  },
  schedule: function () {
    return activityCall(
      'luna://com.palm.activitymanager/create',
      {
        activity: {
          name: activityName,
          description: 'Opt-in Developer Mode renewal',
          type: { foreground: true, persist: true },
          schedule: { interval: '1h' },
          callback: {
            method: 'luna://com.gathin.tvhome.renewal/tick',
            params: {}
          }
        },
        start: true,
        replace: true,
        subscribe: false
      },
      'schedule'
    );
  },
  cancel: function () {
    return activityCall('luna://com.palm.activitymanager/cancel', {
      activityName: activityName
    });
  }
});
function respond(m, state) {
  m.respond({
    returnValue: true,
    version: require('./package.json').version,
    state: state
  });
}
service.register('status', function (m) {
  respond(m, manager.status());
});
service.register('enable', function (m) {
  manager.enable().then(function (s) {
    respond(m, s);
  });
});
service.register('disable', function (m) {
  manager.disable().then(function (s) {
    respond(m, s);
  });
});
service.register('check', function (m) {
  manager.check().then(function (s) {
    respond(m, s);
  });
});
service.register('tick', function (m) {
  manager.check().then(function (s) {
    if (m.activity)
      service.activityManager.complete(
        m.activity,
        { restart: manager.allowed() },
        function () {
          respond(m, s);
        }
      );
    else respond(m, s);
  });
});

service.register('restoreHistory', function (m) {
  var raw = m.ls2Message,
    id = raw && raw.applicationID && raw.applicationID();
  if (typeof id !== 'string' || id.split(' ')[0] !== 'com.gathin.tvhome') {
    m.respond({ returnValue: false });
    return;
  }
  manager.restoreHistory(m.payload.state).then(function (s) {
    respond(m, s);
  });
});

// Only the independent updater may manage a transactional pause. A web app
// cannot impersonate it with a JSON field or a supplied application identity.
function fromUpdater(m) {
  try {
    var raw = m.ls2Message;
    return (
      raw.applicationID() === '' &&
      raw.senderServiceName() === 'com.cleanyourtv.updater.service'
    );
  } catch (_) {
    return false;
  }
}
['pauseForUpdate', 'resumeAfterUpdate', 'importUpdatePause'].forEach(
  function (method) {
    service.register(method, function (m) {
      if (!fromUpdater(m)) {
        m.respond({ returnValue: false, errorText: 'caller-not-authorized' });
        return;
      }
      manager[method](
        method === 'importUpdatePause'
          ? (m.payload || {}).receipt
          : (m.payload || {}).id
      ).then(function (s) {
        respond(m, s);
      });
    });
  }
);

var homeControl = require('./home-control')(fs, dir + '/home-control');
var ribbonControl = require('./home-control')(fs, dir + '/home-control', {
  ribbon: true
});
var inputControl = require('./home-control')(fs, dir + '/home-control', {
  inputs: true
});
var catalogControl = require('./home-control')(fs, dir + '/home-control', {
  catalog: true
});
function authorizedCaller(message, caller) {
  var raw = message.ls2Message,
    id = raw && raw.applicationID && raw.applicationID();
  return typeof id === 'string' && id.split(' ')[0] === caller;
}
// One visible canonical popup. Only changes to the checked channel record
// matter; an idle Home never polls Helper or the foreground app.
var handoff;
function rejectHandoff(message) {
  var refused = { returnValue: false, subscribed: false };
  try {
    if (message.isSubscription && typeof message.cancel === 'function')
      message.cancel(refused);
    else message.respond(refused);
  } catch (_) {
    // The WAM client may already be gone.
  }
}
function stopHandoff(cancelled) {
  var owner = handoff;
  handoff = null;
  if (!owner) return;
  if (owner.watcher) owner.watcher.close();
  if (!cancelled) rejectHandoff(owner.message);
}
service.register(
  'presentationHandoff',
  function (message) {
    var p = message.payload;
    function validLease(value) {
      return (
        typeof value.session === 'string' &&
        /^[a-f0-9]{32}$/.test(value.session) &&
        Number.isSafeInteger(value.generation) &&
        value.generation >= 0
      );
    }
    if (
      !authorizedCaller(message, 'com.gathin.tvhome') ||
      !message.isSubscription ||
      typeof message.uniqueToken !== 'string' ||
      !message.uniqueToken ||
      !p ||
      p.subscribe !== true ||
      (Object.keys(p).length !== 1 &&
        !(Object.keys(p).length === 3 && validLease(p)))
    )
      return rejectHandoff(message);
    stopHandoff();
    var owner = (handoff = { message: message });
    var since = Date.now();
    function failed() {
      if (handoff !== owner) return;
      stopHandoff();
    }
    function listen(lease) {
      if (handoff !== owner) return;
      if (!lease || !validLease(lease)) return failed();
      var channel = dir + '/home-control';
      var storage = require('./state-permissions');
      function notify(observedAt) {
        var result = {
          returnValue: true,
          subscribed: true,
          session: lease.session,
          generation: lease.generation
        };
        if (observedAt !== undefined) result.observedAt = observedAt;
        try {
          if (message.respond(result) === false) failed();
        } catch (_) {
          failed();
        }
      }
      function changed() {
        if (handoff !== owner) return;
        var event;
        try {
          event = JSON.parse(
            storage.readChannelRecord(channel, 'presentation-handoff')
          );
        } catch (_) {
          return;
        }
        var now = Date.now();
        if (
          !event ||
          event.session !== lease.session ||
          event.generation !== lease.generation ||
          !Number.isSafeInteger(event.observedAt) ||
          event.observedAt <= since ||
          event.observedAt > now ||
          now - event.observedAt > 1500
        )
          return;
        since = event.observedAt;
        notify(since);
      }
      try {
        owner.watcher = storage.watchChannelRecord(
          channel,
          'presentation-handoff',
          changed
        );
        owner.watcher.on('error', failed);
        owner.watcher.on('close', failed);
      } catch (_) {
        return failed();
      }
      notify();
      changed(); // Include a transition that raced subscription setup.
    }
    if (p.session) return listen(p);
    // Ordinary startup has no physical launch hint. Ask for the live owner
    // without consuming a concurrent Home press's presentation or Pause intent.
    ribbonControl('handoffSession', {}).then(function (reply) {
      if (
        !reply ||
        reply.returnValue !== true ||
        reply.handoffSupported !== true
      )
        return failed();
      listen(reply);
    }, failed);
  },
  function (message) {
    if (handoff && message.uniqueToken === handoff.message.uniqueToken)
      stopHandoff(true);
  }
);
// One bounded physical-Home attempt. The popup receives only a yes/no permit.
var ribbonDisplay = null;
function finishDisplay(attempt, shown) {
  if (ribbonDisplay !== attempt) return;
  ribbonDisplay = null;
  clearTimeout(attempt.timer);
  attempt.message.respond({ returnValue: true, shown: shown });
}
function displayRequest(method, message) {
  var p = message.payload,
    now = Date.now();
  if (!p || typeof p.token !== 'string' || !/^[a-f0-9]{32}$/.test(p.token))
    return message.respond({ returnValue: false });
  if (method === 'waitRibbonDisplay') {
    if (
      Object.keys(p).length !== 5 ||
      typeof p.session !== 'string' ||
      !/^[a-f0-9]{32}$/.test(p.session) ||
      !Number.isSafeInteger(p.expires) ||
      p.expires <= now ||
      p.expires > now + 4500 ||
      !Number.isSafeInteger(p.generation) ||
      p.generation < 0 ||
      !Number.isSafeInteger(p.source) ||
      p.source < 0
    )
      return message.respond({ returnValue: false });
    if (ribbonDisplay) finishDisplay(ribbonDisplay, false);
    var next = (ribbonDisplay = { params: p, message: message, start: now });
    next.timer = setTimeout(function () {
      finishDisplay(next, false);
    }, p.expires - now);
    return;
  }
  var attempt = ribbonDisplay;
  function current() {
    return (
      attempt &&
      ribbonDisplay === attempt &&
      p.token === attempt.params.token &&
      Date.now() >= attempt.start &&
      Date.now() < attempt.params.expires
    );
  }
  if (!current()) return message.respond({ returnValue: false });
  if (method === 'ribbonDisplayResult') {
    if (
      Object.keys(p).length !== 2 ||
      typeof p.shown !== 'boolean' ||
      (p.shown && !attempt.permitted)
    )
      return message.respond({ returnValue: false });
    finishDisplay(attempt, p.shown);
    return message.respond({ returnValue: true });
  }
  if (Object.keys(p).length !== 1 || attempt.checking)
    return message.respond({ returnValue: false });
  attempt.checking = true;
  ribbonControl('presentationContext', {}).then(function (reply) {
    var expected = attempt.params;
    var permitted = !!(
      current() &&
      reply.returnValue === true &&
      reply.ribbonForeground === true &&
      reply.session === expected.session &&
      reply.generation === expected.generation &&
      reply.sourceRevision === expected.source
    );
    attempt.permitted = permitted;
    if (!permitted) finishDisplay(attempt, false);
    message.respond({ returnValue: permitted });
  });
}
[
  'homeStatus',
  'setHomeControl',
  'setKeepSource',
  'openLGHome',
  'inputStatus',
  'listApps',
  'presentationContext',
  'ribbonPresentationContext',
  'fullscreenHomeContext',
  'browserPresentation',
  'ribbonSession',
  'waitRibbonDisplay',
  'ribbonDisplayPermit',
  'ribbonDisplayResult',
  'presentationDismissed',
  'presentationOutcome',
  'presentationProgress',
  'screensaverStatus',
  'screensaverConfigure',
  'screensaverPreview',
  'screensaverActivity',
  'screensaverEligible',
  'screensaverStop'
].forEach(function (method) {
  service.register(method, function (m) {
    var caller =
      method === 'ribbonSession' ||
      method === 'ribbonDisplayPermit' ||
      method === 'ribbonDisplayResult'
        ? 'com.gathin.tvhome.ribbon'
        : 'com.gathin.tvhome';
    if (!authorizedCaller(m, caller)) {
      m.respond({
        returnValue: false,
        errorText: 'caller-not-authorized',
        diagnostic: diagnostics.describe('home', 'authorize', {
          code: 'CALLER_DENIED'
        })
      });
      return;
    }
    if (
      method === 'waitRibbonDisplay' ||
      method === 'ribbonDisplayPermit' ||
      method === 'ribbonDisplayResult'
    )
      return displayRequest(method, m);
    if (method === 'browserPresentation') {
      var choice = m.payload,
        stored = false;
      if (
        choice &&
        Object.keys(choice).length === 1 &&
        typeof choice.fullscreen === 'boolean'
      ) {
        try {
          stored = require('./state-permissions').atomicRecord(
            dir + '/home-control',
            'browser-presentation',
            JSON.stringify({ fullscreen: choice.fullscreen, at: Date.now() })
          );
        } catch (ignore) {}
      }
      return m.respond({ returnValue: !!stored });
    }
    if (method === 'presentationProgress') {
      var progress = require('./contract-events').presentationProgress(
        m.payload
      );
      var recorded = false;
      if (progress) {
        progress.trace = m.payload.trace;
        try {
          recorded = require('./state-permissions').atomicRecord(
            dir + '/home-control',
            'presentation-progress',
            JSON.stringify(progress)
          );
        } catch (ignore) {}
      }
      return m.respond({ returnValue: !!recorded });
    }
    if (method === 'presentationOutcome') {
      // One best-effort diagnostic record, independent of the control queues.
      var report = m.payload;
      var saved = false;
      if (
        report &&
        Object.keys(report).length === 2 &&
        typeof report.trace === 'string' &&
        /^[a-f0-9]{32}$/.test(report.trace) &&
        [
          'full',
          'overlay',
          'timeout',
          'busy',
          'superseded',
          'invalid',
          'late'
        ].indexOf(report.outcome) >= 0
      ) {
        try {
          saved = require('./state-permissions').atomicRecord(
            dir + '/home-control',
            'presentation-outcome',
            JSON.stringify({ trace: report.trace, outcome: report.outcome })
          );
        } catch (ignore) {}
      }
      m.respond({ returnValue: !!saved });
      return;
    }
    if (method === 'fullscreenHomeContext') {
      ribbonControl(method, m.payload).then(function (reply) {
        m.respond(reply);
      });
      return;
    }
    if (method === 'ribbonPresentationContext' || method === 'ribbonSession') {
      ribbonControl(
        method === 'ribbonSession' ? method : 'presentationContext',
        m.payload
      ).then(function (reply) {
        if (method !== 'ribbonSession') return m.respond(reply);
        if (reply.errorText === 'Home control busy')
          return m.respond({ returnValue: false, busy: true });
        var live =
          reply.returnValue === true &&
          typeof reply.session === 'string' &&
          /^[a-f0-9]{32}$/.test(reply.session);
        m.respond({ returnValue: live, session: live ? reply.session : null });
      });
      return;
    }
    (method === 'listApps'
      ? catalogControl
      : method === 'inputStatus'
        ? inputControl
        : homeControl)(method, m.payload).then(function (r) {
      m.respond(r);
    });
  });
});

// Explicit, temporary theme reception; independent of renewal enablement.
var themeReceiver = require('./theme-receiver');
themeReceiver(service, { appId: 'com.gathin.tvhome' });
require('./weather')(service, {
  appId: 'com.gathin.tvhome',
  hold: themeReceiver.activityHold(service, 'weatherForecast')
});
