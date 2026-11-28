'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
test('setup only opens the foreground Helper and never requests pairing across packages', async () => {
  const elements = {},
    calls = [];
  const document = {
    documentElement: {},
    addEventListener() {},
    getElementById(id) {
      return (
        elements[id] || (elements[id] = { focus() {}, hidden: id === 'pair' })
      );
    }
  };
  class Bridge {
    call(uri, args) {
      calls.push([uri, JSON.parse(args)]);
      this.onservicecallback(
        JSON.stringify(
          uri.endsWith('/getAppLoadStatus')
            ? { returnValue: true, exist: true }
            : {
                returnValue: false,
                errorCode: -1,
                errorText: 'Denied method call'
              }
        )
      );
    }
    cancel() {}
  }
  const window = {
    desktopComponents: [
      { id: 'com.local.nativehome', version: '0.11.4', title: 'Helper' }
    ]
  };
  vm.runInNewContext(
    fs.readFileSync(require.resolve('../desktop-setup/ui.js'), 'utf8'),
    {
      window,
      document,
      PalmServiceBridge: Bridge,
      navigator: { language: 'ru' },
      setTimeout,
      clearTimeout
    }
  );
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(elements.pair.hidden, false);
  await elements.pair.onclick();
  assert.deepEqual(calls.at(-1), [
    'luna://com.webos.applicationManager/launch',
    {
      id: 'com.local.nativehome',
      params: { nativeHomePairingScreen: true, nativeHomeLanguage: 'ru' }
    }
  ]);
  assert.equal(
    calls.some(
      ([uri]) => uri.includes('/pairWithTV') || uri.includes('/pairingProbe')
    ),
    false
  );
});
