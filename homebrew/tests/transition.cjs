'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
const vm = require('node:vm');
const fs = require('node:fs');
const dir = process.argv[2];
const old = 'io.github.razdva122.cytvhome';
const home = 'click.cytv.home';
const helper = 'click.cytv.helper';
const app = (id, file) => path.join(dir, 'applications', id, file);
const register = require(
  path.join(dir, 'services', old + '.renewal', 'transition.js')
);
const handoff = require(app(helper, 'handoff.js'));
const handlers = {};
let stops = 0,
  route = { enabled: false, keepSource: true };
register(
  { register: (method, f) => (handlers[method] = f) },
  async (method) => {
    if (method === 'screensaverStatus')
      return {
        returnValue: true,
        state: require('../../screensaver/settings').normalize({
          mode: 'clock',
          enabled: true
        })
      };
    if (method === 'transitionStop') {
      stops++;
      return { returnValue: true, released: true };
    }
    return { returnValue: true, ...route };
  },
  () => () => {}
);
function call(caller, name, payload) {
  return new Promise((res) =>
    handlers['transition' + name]({
      ls2Message: { applicationID: () => caller + ' 123' },
      payload,
      respond: res
    })
  );
}
async function test() {
  assert.equal((await call(home, 'Begin', { count: 1 })).returnValue, false);
  assert.equal((await call(old, 'Begin', { count: 999 })).returnValue, false);
  const { id } = await call(old, 'Begin', { count: 1 });
  assert.equal(
    (await call(old, 'Write', { id, index: 1, part: 'x' })).returnValue,
    false
  );
  assert.equal((await call(helper, 'Commit', { id })).returnValue, false);
  assert.equal(
    (await call(old, 'Write', { id, index: 0, part: 'x' })).returnValue,
    true
  );
  assert.equal(
    (await call('other', 'Read', { id, index: 0 })).returnValue,
    false
  );
  assert.equal((await call(home, 'Read', { id, index: 0 })).part, 'x');
  assert.equal((await call(helper, 'Prepare', { id })).returnValue, false);
  let launch;
  const source = {
    'tvhome.layout': 'а'.repeat(30123),
    'tvhome.language': 'ru',
    'tvhome.clockFormat': '12',
    'secret': 'never'
  };
  const dest = {};
  async function browser(caller, store, params) {
    let confirm;
    const context = {
      navigator: { language: 'en' },
      document: {
        documentElement: { setAttribute() {} },
        addEventListener() {},
        createElement() {
          return {};
        },
        body: { appendChild() {} }
      },
      webOSSystem: { launchParams: JSON.stringify(params) },
      HomeI18n: {
        ready: (f) => f(),
        confirm: (o, f) => {
          confirm = f;
        }
      },
      HomeData: { key: 'tvhome.profile.v1' },
      localStorage: {
        getItem: (k) => store[k] ?? null,
        setItem: (k, v) => (store[k] = v),
        removeItem: (k) => delete store[k]
      },
      ThemeStore: {
        readProfileRecords: async () => {},
        replaceProfileRecords: async () => {}
      },
      PersonalWallpaper: {
        readProfileRecords: async () => {},
        replaceProfileRecords: async () => {},
        validateProfileRecords() {}
      },
      setTimeout,
      clearTimeout,
      PalmServiceBridge: class {
        async call(uri, raw) {
          const p = JSON.parse(raw);
          if (uri.endsWith('/launch')) {
            launch = p;
            this.onservicecallback('{"returnValue":true}');
          } else
            this.onservicecallback(
              JSON.stringify(await call(caller, uri.split('/transition')[1], p))
            );
        }
      }
    };
    context.window = context;
    vm.createContext(context);
    for (const file of ['browser-profile.js', 'transition.js'])
      vm.runInContext(fs.readFileSync(app(caller, file), 'utf8'), context);
    if (caller === old) await confirm();
    await new Promise((resolve) => setImmediate(resolve));
  }
  await browser(old, source, { cytvTransfer: true });
  assert.equal(launch.id, home);
  const params = launch.params;
  launch = null;
  const existing = { 'tvhome.language': 'en' };
  await browser(home, existing, params);
  assert.deepEqual(existing, { 'tvhome.language': 'en' });
  assert.equal(launch, null);
  await browser(home, dest, params);
  assert.equal(dest['tvhome.layout'], source['tvhome.layout']);
  assert.equal(dest.secret, undefined);
  assert.equal(launch.id, helper);
  const token = launch.params.cytvImport;
  let generation = 'I' + 'a'.repeat(32),
    preference = {};
  const storage = {
    stopGeneration: () => generation,
    atomicRecord: (d, k, v) => {
      preference[k] = v;
    },
    readRecord: (d, k) => preference[k]
  };
  for (const [appId, peer] of [
    [helper, 'io.github.razdva122.cytvhelper'],
    ['io.github.razdva122.cytvhelper', helper]
  ]) {
    const guard = require(app(appId, 'legacy-guard.js'));
    assert.equal(typeof guard.run, 'function');
    for (const enabled of [false, true]) {
      const allowed = await new Promise((resolve) =>
        guard((uri, p, reply) => {
          if (uri.endsWith('/getAppLoadStatus'))
            reply({ returnValue: true, exist: p.appId === peer });
          else
            reply({ returnValue: true, running: enabled, state: { enabled } });
        }, resolve)
      );
      assert.equal(allowed, !enabled);
    }
  }
  let desktop = false;
  const bus = {
    async call(uri, p, cb) {
      if (uri.endsWith('/getAppLoadStatus'))
        return cb({ payload: { returnValue: true, exist: desktop } });
      cb({
        payload: uri.endsWith('/status')
          ? {
              returnValue: true,
              blocked: false,
              state: { enabled: !stops },
              running: !stops
            }
          : await call(helper, uri.split('/transition')[1], p)
      });
    }
  };
  const transfer = (enroll) =>
    handoff(bus, '/fixture', token, () => true, enroll, storage);
  desktop = true;
  await assert.rejects(
    transfer(async () => {}),
    /desktop-conflict/
  );
  desktop = false;
  await assert.rejects(
    transfer(async () => {
      throw Error('declined');
    })
  );
  await assert.rejects(
    transfer(async () => {
      generation = 'S' + 'b'.repeat(32);
    })
  );
  assert.equal(stops, 0);
  generation = 'I' + 'b'.repeat(32);
  assert.deepEqual(await transfer(async () => {}), { generation });
  assert.deepEqual(JSON.parse(preference['home-preference']), route);
  assert.equal(JSON.parse(preference['screensaver-preference']).mode, 'clock');
  assert.equal(stops, 1);
  assert.equal(
    (await call(helper, 'Commit', { id: token })).returnValue,
    false
  );
  assert.equal(stops, 1);
  console.log(
    'PASS profile roundtrip, caller isolation, occupied target, pairing denial, Stop, route, replay'
  );
}
test().then(
  () => process.exit(0),
  (e) => {
    console.error(e);
    process.exit(1);
  }
);
