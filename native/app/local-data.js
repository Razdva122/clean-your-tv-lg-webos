'use strict';
// Translate the controller's existing observation requests into fixed LS2
// reads. No network registration, credentials or command forwarding.
var base = 'luna://com.cleanyourtv.system.updater.service/';
function inventory(bus, options) {
  return new Promise(function (resolve, reject) {
    var timer = setTimeout(function () {
      reject(Error('inventory-timeout'));
    }, options.timeout || 8000);
    bus.call(
      base + (options.inputs ? 'localInputs' : 'localApps'),
      {},
      function (message) {
        clearTimeout(timer);
        var p = message && message.payload,
          result = p && p.returnValue === true && p.result;
        if (
          !result ||
          !Array.isArray(options.inputs ? result.devices : result.apps)
        )
          return reject(Error('inventory-unavailable'));
        resolve(
          options.inputs
            ? result.devices
            : options.details
              ? result
              : result.apps
        );
      }
    );
  });
}
function monitor(bus) {
  var events = new (require('events').EventEmitter)(),
    closed = false,
    streams = Object.create(null);
  function cancel(id) {
    var sub = streams[id];
    delete streams[id];
    if (sub)
      try {
        sub.cancel();
      } catch (_) {}
  }
  events.terminate = function () {
    if (closed) return;
    closed = true;
    Object.keys(streams).forEach(cancel);
    events.emit('close', 1000);
  };
  events.ping = function () {
    if (!closed) events.emit('pong');
  };
  events.send = function (raw) {
    if (closed) throw Error('closed');
    var r = JSON.parse(raw),
      id = r.id;
    if (r.type === 'unsubscribe') return cancel(id);
    var method;
    if (r.uri === 'ssap://com.webos.applicationManager/getForegroundAppInfo')
      method =
        r.payload && r.payload.extraInfo ? 'localWindows' : 'localForeground';
    else if (r.uri === 'ssap://com.webos.service.tvpower/power/getPowerState')
      method = 'localPower';
    else throw Error('unsupported-local-operation');
    var stream = r.type === 'subscribe',
      sub;
    function receive(message) {
      if (closed || (stream && streams[id] !== sub)) return;
      var p = message && message.payload;
      var ok =
        p &&
        p.returnValue === true &&
        p.result &&
        (!stream || p.subscribed === true);
      if (!ok && stream) {
        cancel(id);
        if (method !== 'localWindows') return events.terminate();
      }
      events.emit(
        'message',
        JSON.stringify({
          id: id,
          type: ok ? 'response' : 'error',
          payload: ok ? p.result : { returnValue: false }
        })
      );
    }
    if (!stream) return bus.call(base + method, {}, receive);
    cancel(id);
    try {
      sub = bus.subscribe(base + method, { subscribe: true });
      streams[id] = sub;
      sub.on('response', receive);
      sub.on('cancel', function () {
        receive(null);
      });
      sub.on('error', function () {
        receive(null);
      });
    } catch (_) {
      process.nextTick(function () {
        receive(null);
      });
    }
  };
  process.nextTick(function () {
    if (!closed) events.emit('message', JSON.stringify({ type: 'registered' }));
  });
  return events;
}
module.exports = { inventory: inventory, monitor: monitor };
