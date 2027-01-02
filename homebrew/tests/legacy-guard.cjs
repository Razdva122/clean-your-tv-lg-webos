const assert = require('node:assert/strict');
const check = require('../legacy-guard');
const stopped = {
  returnValue: true,
  state: { enabled: false },
  blocked: true,
  running: null
};
for (const [presence, status, expected] of [
  [null, null, false],
  [false, null, true],
  [true, null, false],
  [true, stopped, true],
  [true, { ...stopped, running: true }, false],
  [true, { ...stopped, state: { enabled: true } }, false],
  [true, { ...stopped, blocked: false }, true]
]) {
  let result;
  check(
    (uri, args, reply) => {
      if (uri.endsWith('/getAppLoadStatus')) {
        assert.equal(args.appId, 'com.local.nativehome');
        reply({ returnValue: true, exist: presence });
      } else {
        assert.equal(uri, 'com.local.nativehome.service/status');
        reply(status);
      }
    },
    (value) => (result = value)
  );
  assert.equal(result, expected);
}

// Exercise the same concatenated guard as the unified Helper IPK.
const fs = require('node:fs');
const vm = require('node:vm');
const source = ['legacy-guard.js', 'transition/peer-guard.js']
  .map((file) => fs.readFileSync(require.resolve('../' + file), 'utf8'))
  .join('\n');
const missing = {
  returnValue: false,
  errorCode: -1,
  errorText: 'Unknown method "getAppLoadStatus" for category "/"'
};
const apps = ['click.cytv.home', 'click.cytv.helper', 'com.webos.app.home'].map(
  (id) => ({ id })
);
const clean = { returnValue: true, apps };
const desktop = {
  returnValue: true,
  apps: apps.concat({ id: 'com.local.nativehome' })
};
for (const [list, status, expected] of [
  [clean, null, true],
  [desktop, stopped, true],
  [desktop, { ...stopped, running: true }, false],
  [
    { ...clean, apps: apps.concat({ id: 'io.github.razdva122.cytvhelper' }) },
    null,
    false
  ],
  [null, null, false],
  [{ ...clean, returnValue: false }, null, false],
  [{ ...clean, apps: apps.slice(1) }, null, false],
  [{ ...clean, apps: apps.concat({}) }, null, false],
  [{ ...clean, more: true }, null, false]
]) {
  const mod = {};
  vm.runInNewContext(source, { module: mod });
  let result,
    lists = 0;
  mod.exports(
    (uri, args, reply) => {
      if (uri.endsWith('/getAppLoadStatus')) return reply(missing);
      if (uri.endsWith('/listApps')) {
        lists++;
        return reply(list);
      }
      assert.equal(uri, 'com.local.nativehome.service/status');
      reply(status);
    },
    (v) => (result = v)
  );
  assert.equal(result, expected);
  assert.equal(lists, 1);
}

// A failed preflight must remain silent on boot. A manual request reports
// failure after Home dismisses, including a denied inventory fallback.
for (const language of [undefined, 'en', 'ru']) {
  for (const response of [
    null,
    { returnValue: false, errorText: 'Permission denied' },
    missing
  ]) {
    const mod = {},
      calls = [];
    let exit;
    vm.runInNewContext(source, {
      module: mod,
      process: { exit: (code) => (exit = code) },
      require(name) {
        assert.equal(name, 'child_process');
        return {
          execFile(file, args, options, cb) {
            const uri = args[2];
            calls.push(uri);
            if (uri.endsWith('/createToast')) {
              assert.match(
                JSON.parse(args[3]).message,
                language === 'ru' ? /Сопряжение/ : /Pairing stopped/
              );
            }
            cb(
              null,
              JSON.stringify(
                uri.endsWith('/getAppLoadStatus') ? response : null
              )
            );
          }
        };
      }
    });
    mod.exports.run(() => assert.fail('unverified start'), language);
    assert.equal(exit, 1);
    assert.equal(
      calls.some((uri) => uri.endsWith('/listApps')),
      response === missing
    );
    assert.equal(
      calls.some((uri) => uri.endsWith('/createToast')),
      !!language
    );
  }
}
