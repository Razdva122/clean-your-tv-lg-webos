'use strict';
const assert = require('node:assert/strict');
const fs = require('fs');
const vm = require('vm');
const { EventEmitter } = require('events');
const { PassThrough } = require('stream');
const local = require('../../native/app/local-data');
const state = require('../../native/app/state-permissions');
const helper = 'com.local.nativehome';
const handlers = {},
  clients = [];
const setup = {
  stage: 'complete',
  result: { provider: 'local-v1' },
  supervisor_id: 'a'.repeat(32)
};
const contents = (path) =>
  JSON.stringify(
    path.endsWith('/current.json')
      ? setup
      : path.endsWith('bootstrap.json')
        ? { phase: 'complete', edition: 'no-root' }
        : { request: { id: 'a'.repeat(32) } }
  );
const catalog = async () => ({ apps: [{ id: 'one' }] });
catalog.inputs = async () => ({ devices: [{ appId: 'input' }] });
const exportsObject = {};
vm.runInNewContext(
  fs.readFileSync(require.resolve('../../system-updater/local-data'), 'utf8'),
  {
    module: exportsObject,
    process: { getuid: () => 0 },
    setTimeout,
    clearTimeout,
    require(name) {
      if (name === 'fs') return { readFileSync: contents };
      if (name === './local-catalog') return catalog;
      assert.equal(name, 'child_process');
      return {
        spawn(file, args) {
          assert.equal(file, '/usr/bin/luna-send');
          const child = Object.assign(new EventEmitter(), {
            stdout: new PassThrough(),
            args,
            kill() {
              this.killed = true;
            }
          });
          clients.push(child);
          return child;
        }
      };
    }
  }
);
exportsObject.exports({
  register(method, start, stop) {
    handlers[method] = { start, stop };
  }
});
let serial = 0;
function send(method, payload, respond, sender = helper) {
  const m = {
    payload,
    respond,
    ls2Message: { senderServiceName: () => sender },
    isSubscription: !!payload.subscribe,
    uniqueToken: String(++serial)
  };
  handlers[method].start(m);
  return () => handlers[method].stop(m);
}
const bus = {
  call(uri, params, cb) {
    send(uri.split('/').pop(), params, (p) => cb({ payload: p }));
  },
  subscribe(uri, params) {
    const sub = new EventEmitter();
    sub.cancel = send(uri.split('/').pop(), params, (p) =>
      sub.emit('response', { payload: p })
    );
    return sub;
  }
};
(async () => {
  assert(state.isLocal({ provider: 'local-v1' }));
  assert(!state.isLocal({ provider: 'local-v1', key: 'test' }));
  assert(!state.isLocal({ key: 'test' }));
  assert(!state.isLocal({ provider: 'future' }));
  const reject = (p) => assert.equal(p.returnValue, false);
  send('localApps', {}, reject, 'foreign');
  send('localApps', { uri: 'other' }, reject);
  setup.removal = 'b'.repeat(32);
  send('localForeground', {}, reject);
  delete setup.removal;
  assert.equal(clients.length, 0);
  assert.equal((await local.inventory(bus, {}))[0].id, 'one');
  assert.equal(
    (await local.inventory(bus, { inputs: true }))[0].appId,
    'input'
  );
  const monitor = local.monitor(bus),
    messages = [];
  monitor.on('message', (raw) => messages.push(JSON.parse(raw)));
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(messages[0].type, 'registered');
  function read(id, uri, extraInfo = false) {
    monitor.send(
      JSON.stringify({
        type: 'subscribe',
        id,
        uri: 'ssap://' + uri,
        payload: { extraInfo }
      })
    );
  }
  read('app', 'com.webos.applicationManager/getForegroundAppInfo');
  read('power', 'com.webos.service.tvpower/power/getPowerState');
  read('windows', 'com.webos.applicationManager/getForegroundAppInfo', true);
  assert.equal(clients.length, 3);
  assert.throws(() => read('other', 'arbitrary'));
  function answer(index, result) {
    clients[index].stdout.write(
      JSON.stringify({ returnValue: true, ...result }) + '\n'
    );
  }
  answer(0, { appId: 'one', params: { private: 'data' } });
  answer(1, { state: 'Active' });
  answer(2, {
    foregroundAppInfo: [
      { appId: 'one', windowType: 'card', params: { private: true } }
    ]
  });
  assert.deepEqual(messages[1].payload, { appId: 'one' });
  assert.deepEqual(messages[2].payload, { state: 'Active' });
  assert.equal(messages[3].payload.foregroundAppInfo[0].params, undefined);
  monitor.send(JSON.stringify({ type: 'unsubscribe', id: 'windows' }));
  assert(clients[2].killed);
  clients[0].emit('close');
  assert(clients.every((c) => c.killed));
  answer(1, { state: 'Standby' });
  assert.equal(messages.length, 4);
  const entry =
    require.cache[require.resolve('../../native/app/state-permissions')];
  const seen = [];
  entry.exports = Object.assign(() => true, {
    isLocal: state.isLocal,
    readConfiguration: () => JSON.stringify({ provider: 'local-v1' })
  });
  const watch = require('../../native/app/screen-watch')(
    '',
    () => {},
    (id) => seen.push(id),
    () => {},
    (p) => seen.push(p.state),
    () => assert.fail('Unexpected pairing'),
    bus
  );
  try {
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(clients.length, 6);
    answer(3, { appId: 'player' });
    answer(4, { state: 'Active' });
    answer(5, { foregroundAppInfo: [] });
    assert.deepEqual(seen, ['player', 'Active']);
    clients[3].emit('close');
    assert(clients.every((c) => c.killed));
  } finally {
    watch.close();
    entry.exports = state;
  }
  console.log('Local Homebrew data contract passed');
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
