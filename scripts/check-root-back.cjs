// Exercise the Overlay Back path without a TV or a browser in the RC preflight.
'use strict';
const assert = require('node:assert/strict');
const vm = require('node:vm');
const test = require('node:test');
const fs = require('node:fs');
const source = fs.readFileSync(
  require.resolve('../root-edition/ribbon/split-overlay.js'),
  'utf8'
);
function element() {
  return {
    children: [],
    style: {},
    classList: { toggle() {} },
    setAttribute() {},
    appendChild(child) {
      this.children.push(child);
    }
  };
}
for (const keyCode of [461, 27])
  test(
    'Back closes Overlay once without launching another app, key ' + keyCode,
    () => {
      const handlers = {};
      const elements = {
        homeSurface: element(),
        tiles: element(),
        topButtons: element()
      };
      elements.topButtons.children = [element(), element(), element()];
      const detail = {
        ribbonToken: 'a'.repeat(32),
        ribbonLayout: { cards: [['app.test', 'Player']], showAddApp: true }
      };
      let closed = 0,
        prevented = 0,
        launches = 0;
      const window = {
        webOSSystem: {
          launchParams: JSON.stringify({ ...detail, ribbonPreload: true })
        },
        addEventListener() {},
        close() {
          closed++;
        }
      };
      const document = {
        getElementById(id) {
          return elements[id];
        },
        createElement: element,
        addEventListener(name, fn) {
          handlers[name] = fn;
        }
      };
      vm.runInNewContext(source, {
        window,
        document,
        innerWidth: 1920,
        requestAnimationFrame() {},
        PalmServiceBridge: function () {
          launches++;
        },
        clearTimeout
      });
      const back = () =>
        handlers.keydown({
          keyCode,
          preventDefault() {
            prevented++;
          }
        });
      back();
      assert.equal(closed, 0);
      handlers.webOSRelaunch({ detail });
      assert.equal(elements.homeSurface.style.visibility, 'visible');
      back();
      back();
      assert.equal(elements.homeSurface.style.visibility, 'hidden');
      assert.equal(closed, 1);
      assert.equal(prevented, 1);
      assert.equal(launches, 0);
    }
  );
