'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
test('an installed Helper behind a denied bus call gets an actionable message before LG pairing', async () => {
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
    call(uri) {
      calls.push(uri);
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
      { id: 'com.local.nativehome', version: '0.11.3', title: 'Helper' }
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
  assert.match(elements.message.textContent, /не разрешает этой плитке/);
  assert.equal(
    calls.some((uri) => uri.endsWith('/pairWithTV')),
    false
  );
});
