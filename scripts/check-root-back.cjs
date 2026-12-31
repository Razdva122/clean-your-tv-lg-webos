// Exercise the packaged Back action against the service's real frame classifier.
'use strict';
const assert = require('node:assert/strict');
const vm = require('node:vm');
const test = require('node:test');
const { execFileSync } = require('node:child_process');
const handlers = require('../root-edition/service/handlers');
const code = JSON.parse(
  execFileSync(
    process.env.PYTHON || 'python3',
    [
      '-c',
      `
import json, runpy
from pathlib import Path
from homebrew.transition.components import bind_text
files = {name: (Path('launcher') / name).read_bytes() for name in ('app.js', 'appinfo.json', 'index.html')}
runpy.run_path('root-edition/ribbon/package_home.py')['configure_root_window'](files)
service = 'root-edition/service/presentation-context.js'
print(json.dumps(dict(app=files['app.js'].decode(), window=files['root-window.js'].decode(),
                      service=bind_text(service, Path(service).read_text()))))
`
    ],
    { encoding: 'utf8' }
  )
);
const action = code.app.match(
  /if \(!event\.repeat\) window\.RootHomeWindow\.\w+\(\);/g
);
assert.equal(action?.length, 1, 'Expected one packaged Back action');
const service = { exports: {} };
vm.runInNewContext(code.service, { module: service, require, process });
const surface = (appId, type) => ({
  appId,
  displayId: 0,
  windowType: '_WEBOS_WINDOW_TYPE_' + type
});
const popup = surface('click.cytv.root.home', 'POPUP');
const cover = surface('com.webos.app.cpcover', 'COVERUI');
const player = surface('com.webos.app.mediadiscovery', 'CARD');

async function replay(wake, underlying, accepted = true) {
  const events = {},
    calls = [],
    pending = [];
  let launch;
  const query = service.exports(
    (file, args, options, done) => {
      assert.equal(
        args[2],
        'luna://com.webos.surfacemanager/getForegroundAppInfo'
      );
      done(
        null,
        JSON.stringify({
          returnValue: true,
          foregroundAppInfo: [popup, ...underlying]
        })
      );
    },
    () => 0
  );
  const api = handlers(null, null, null, query);
  const document = {
    addEventListener(name, callback) {
      events[name] = callback;
    },
    documentElement: { setAttribute() {} }
  };
  const window = {
    addEventListener() {},
    webOSSystem: {
      launchParams: '{}',
      activate() {},
      hide() {
        calls.push('hide');
      }
    },
    ThemeManager: { current: () => ({ id: 'builtin:ribbon' }) }
  };
  const view = vm.createContext({
    window,
    document,
    clearTimeout,
    setTimeout,
    event: { repeat: false }
  });
  vm.runInContext(code.window, view);
  window.RootHomeWindow = window.installRootWindow((uri, payload, callback) => {
    if (uri.endsWith('/status')) {
      pending.push(api.status({ ...payload }).then(callback));
    } else {
      assert.equal(uri, 'luna://com.webos.applicationManager/launch');
      assert.deepEqual({ ...payload }, { id: 'com.webos.app.home' });
      calls.push('launch');
      launch = callback;
    }
  });
  events.webOSLaunch({ detail: {} });
  events['ribbon-rendered']();
  if (wake === 'webOSRelaunch') {
    // Resume a resident window that was hidden before standby.
    assert.ok(window.RootHomeWindow.dismiss());
    assert.deepEqual(calls.splice(0), ['hide']);
    events.webOSRelaunch({ detail: {} });
  }
  assert.ok(window.RootHomeWindow.acceptsInput());
  vm.runInContext(action[0], view);
  view.event.repeat = true;
  vm.runInContext(action[0], view);
  await Promise.all(pending);
  if (underlying.length === 1 && underlying[0] === cover) {
    assert.deepEqual(
      calls,
      ['launch'],
      wake + ' Back exposed the loading cover'
    );
    launch({ returnValue: accepted });
    assert.deepEqual(calls, accepted ? ['launch', 'hide'] : ['launch']);
    assert.equal(window.RootHomeWindow.acceptsInput(), !accepted);
  } else {
    assert.deepEqual(
      calls,
      ['hide'],
      'Do not replace an existing CARD with LG Home'
    );
  }
}
for (const wake of ['webOSLaunch', 'webOSRelaunch']) {
  test(wake + ' first Back recovers a loading cover', () =>
    replay(wake, [cover])
  );
  test(wake + ' refused recovery keeps CYTV visible', () =>
    replay(wake, [cover], false)
  );
  test(wake + ' Back preserves the player', () => replay(wake, [player]));
  test(wake + ' a CARD behind the cover prevents fallback', () =>
    replay(wake, [cover, player])
  );
}
