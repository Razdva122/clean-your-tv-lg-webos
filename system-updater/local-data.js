'use strict';
// Homebrew No-root only. Never accept a URI, command, file name or app ID.
const fs = require('fs');
const { spawn } = require('child_process');
const catalog = require('./local-catalog');
const base = '/var/lib/clean-your-tv-system-updater/';
const receipt = '/var/lib/clean-your-tv-homebrew-no-root/current.json';
const foreground = 'com.webos.applicationManager/getForegroundAppInfo';
const reads = {
  localForeground: foreground,
  localWindows: foreground,
  localPower: 'com.webos.service.tvpower/power/getPowerState'
};

function owner(message) {
  const source = message.ls2Message;
  const sender = source.senderServiceName();
  if (process.getuid() !== 0 || sender !== 'com.local.nativehome') return false;
  const read = (path) => JSON.parse(fs.readFileSync(path, 'utf8'));
  const setup = read(receipt);
  const state = read(base + 'bootstrap.json');
  const binding = read(base + 'bootstrap-bundle.json');
  return (
    state.phase === 'complete' &&
    state.edition === 'no-root' &&
    setup.stage === 'complete' &&
    setup.result &&
    setup.result.provider === 'local-v1' &&
    !setup.removal &&
    binding.request &&
    /^[a-f0-9]{32}$/.test(setup.supervisor_id) &&
    binding.request.id === setup.supervisor_id
  );
}

function fields(data, keys) {
  const result = {};
  keys.forEach((key) => {
    const value = data[key];
    if (
      typeof value === 'boolean' ||
      Number.isSafeInteger(value) ||
      (typeof value === 'string' && value.length <= 256)
    )
      result[key] = value;
  });
  return result;
}
function project(method, data) {
  if (!data || data.returnValue !== true || data.subscribed === false)
    throw Error('unavailable');
  if (method === 'localPower') {
    if (typeof data.state !== 'string') throw Error('missing-state');
    return fields(data, ['state', 'processing', 'onOff']);
  }
  const result = fields(data, ['appId']);
  if (method === 'localWindows') {
    const windows = data.foregroundAppInfo;
    if (!Array.isArray(windows) || windows.length > 16)
      throw Error('missing-windows');
    result.foregroundAppInfo = windows.map((item) => {
      const row = fields(item, [
        'appId',
        'windowType',
        'displayId',
        'hidden',
        'visible',
        'obscured',
        'pip',
        'multiview',
        'viewType'
      ]);
      if (
        row.appId === 'com.gathin.tvhome' &&
        item.params &&
        item.params.cytvHome
      ) {
        const generation = item.params.cytvHome.generation;
        if (!Number.isSafeInteger(generation) || generation < 0)
          throw Error('invalid-generation');
        row.params = { cytvHome: { generation } };
      }
      return row;
    });
  } else if (typeof result.appId !== 'string') throw Error('missing-app');
  return result;
}

module.exports = function register(service) {
  const streams = new Map();
  let active = 0;
  function deny(message) {
    try {
      message.respond({
        returnValue: false,
        errorText: 'local-data-unavailable'
      });
    } catch (_) {}
  }
  function handle(method, message) {
    const args = message.payload || {};
    const subscribe = message.isSubscription === true;
    const token = message.uniqueToken;
    if (
      !owner(message) ||
      typeof args !== 'object' ||
      Array.isArray(args) ||
      Object.keys(args).some(
        (key) => key !== 'subscribe' || !subscribe || args.subscribe !== true
      ) ||
      active >= 16 ||
      (subscribe && (!reads[method] || !token || streams.has(token)))
    )
      return deny(message);
    if (!reads[method]) {
      active++;
      const work =
        method === 'localApps'
          ? catalog(null, null, [], true)
          : catalog.inputs();
      work
        .then(
          (result) => {
            active--;
            message.respond({ returnValue: true, result });
          },
          () => {
            active--;
            deny(message);
          }
        )
        .catch(() => {});
      return;
    }
    const params = {};
    if (subscribe) params.subscribe = true;
    if (method === 'localWindows') params.extraInfo = true;
    const child = spawn(
      '/usr/bin/luna-send',
      [
        ...(subscribe ? ['-i'] : ['-n', '1']),
        'luna://' + reads[method],
        JSON.stringify(params)
      ],
      { stdio: ['pipe', 'pipe', 'ignore'] }
    );
    active++;
    let closed = false,
      buffer = '';
    const timeout = setTimeout(fail, 6000);
    function stop() {
      if (closed) return;
      closed = true;
      active--;
      clearTimeout(timeout);
      if (subscribe) streams.delete(token);
      child.kill();
    }
    function fail() {
      if (closed) return;
      stop();
      deny(message);
    }
    if (subscribe) streams.set(token, stop);
    child.once('error', fail);
    child.once('close', fail);
    child.stdout.setEncoding('utf8');
    child.stdout.on('data', (chunk) => {
      if (closed) return;
      buffer += chunk;
      if (buffer.length > 65536) return fail();
      let end;
      while (!closed && (end = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, end).trim();
        buffer = buffer.slice(end + 1);
        if (!line) continue;
        try {
          const result = project(method, JSON.parse(line));
          clearTimeout(timeout);
          if (!subscribe) stop();
          message.respond({ returnValue: true, subscribed: subscribe, result });
        } catch (_) {
          fail();
        }
      }
    });
  }
  Object.keys(reads)
    .concat(['localApps', 'localInputs'])
    .forEach((method) => {
      service.register(
        method,
        (message) => {
          try {
            handle(method, message);
          } catch (_) {
            deny(message);
          }
        },
        (message) => {
          const stop = streams.get(message.uniqueToken);
          if (stop) stop();
        }
      );
    });
};
