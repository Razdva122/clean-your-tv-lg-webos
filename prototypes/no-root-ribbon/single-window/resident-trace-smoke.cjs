'use strict';
// Non-pausing trace for one already resident FHD Home 1.23.6 -07 document.
// The on-device runner can require condition(point) without starting Chromium.
const tag = 'CYTV-ResidentHome-07';
const labels = [
  'relaunch',
  'context-send',
  'context-reply',
  'paint-mode',
  'native-activate',
  'after-activate'
];
function condition(point) {
  if (!labels.includes(point.label))
    throw new Error('Unexpected resident trace point');
  const log = (label, mode = '') =>
    'console.debug(' +
    JSON.stringify(tag) +
    ',' +
    JSON.stringify(label) +
    ',performance.now()' +
    mode +
    ')';
  let action = log(point.label);
  if (point.label === 'paint-mode')
    action = log(
      point.label,
      ",next==='overlay'?'overlay':next==='full'?'full':'other'"
    );
  if (point.label === 'after-activate')
    action +=
      ';requestAnimationFrame(function(){' +
      log('frame-1') +
      ';requestAnimationFrame(function(){' +
      log('frame-2') +
      '})})';
  return '(function(){try{' + action + '}catch(_){}return false})()';
}
module.exports = { condition };

async function smoke(directory, points) {
  const assert = require('node:assert/strict');
  const fs = require('node:fs'),
    path = require('node:path');
  const { chromium } = require('playwright');
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
    headless: true
  });
  try {
    const origin = 'https://resident-home.test';
    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 }
    });
    await page.route('**/*', (route) => {
      const url = new URL(route.request().url()),
        file = path.resolve(directory, '.' + decodeURIComponent(url.pathname));
      if (
        url.origin !== origin ||
        !file.startsWith(directory + path.sep) ||
        !fs.existsSync(file) ||
        !fs.statSync(file).isFile()
      )
        return route.abort();
      const types = {
        '.js': 'application/javascript',
        '.css': 'text/css',
        '.json': 'application/json',
        '.html': 'text/html',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.svg': 'image/svg+xml',
        '.ttf': 'font/ttf'
      };
      return route.fulfill({
        path: file,
        contentType: types[path.extname(file)] || 'application/octet-stream'
      });
    });
    await page.addInitScript(() => {
      // The local fixture selects the bundled Ribbon before passive preparation.
      localStorage.setItem(
        'tvhome.theme.choice.v1',
        JSON.stringify({ id: 'builtin:ribbon', title: 'Ribbon' })
      );
      let generation = 10;
      const ctx = () => ({
        returnValue: true,
        eligible: true,
        content: true,
        generation,
        session: 'a'.repeat(32),
        observedAgeMs: 1,
        sourceRevision: 1
      });
      window.relaunchFixture = () => {
        ++generation;
        const params = { cytvHome: { reason: 'home', generation } };
        webOSSystem.launchParams = JSON.stringify(params);
        document.dispatchEvent(
          new CustomEvent('webOSRelaunch', { detail: params })
        );
      };
      window.PalmSystem = window.webOSSystem = {
        launchParams: JSON.stringify({
          cytvPrepareHome: true,
          cytvPrepareGeneration: generation
        }),
        activate() {},
        hide() {}
      };
      window.PalmServiceBridge = class {
        cancel() {}
        call(uri) {
          const value = uri.endsWith('/ribbonPresentationContext')
            ? ctx()
            : uri.endsWith('/restoreProfile')
              ? { returnValue: true, result: null }
              : { returnValue: false, errorText: 'Service not registered' };
          setTimeout(() => this.onservicecallback(JSON.stringify(value)), 0);
        }
      };
    });
    await page.goto(origin + '/index.html');
    await page.waitForFunction(
      () =>
        window.RootLauncherRendered === true &&
        document.body.dataset.homePresentation === 'closed'
    );
    // Attach after boot as on a resident TV. Private preload checks do not hit
    // these sites: context-send/reply belong to the actual physical Home route.
    const cdp = await page.context().newCDPSession(page),
      scripts = new Map(),
      events = [];
    let pauses = 0,
      done;
    cdp.on('Debugger.scriptParsed', (e) => scripts.set(e.url, e.scriptId));
    cdp.on('Debugger.paused', () => {
      ++pauses;
      void cdp.send('Debugger.resume');
    });
    cdp.on('Runtime.consoleAPICalled', (e) => {
      if (e.type === 'debug' && e.args[0]?.value === tag) {
        const values = e.args.slice(1).map((a) => a.value);
        events.push(values);
        if (values[0] === 'frame-2') done();
      }
    });
    await cdp.send('Runtime.enable');
    await cdp.send('Debugger.enable');
    const scriptId = scripts.get(origin + '/no-root-window.js');
    assert(scriptId, 'resident script is missing');
    const { scriptSource } = await cdp.send('Debugger.getScriptSource', {
      scriptId
    });
    assert.equal(
      scriptSource,
      fs.readFileSync(path.join(directory, 'no-root-window.js'), 'utf8')
    );
    for (const point of points) {
      const { locations } = await cdp.send('Debugger.setBreakpointByUrl', {
        url: origin + '/' + point.file,
        lineNumber: point.line - 1,
        columnNumber: point.column,
        condition: condition(point)
      });
      assert.deepEqual(
        locations,
        [{ scriptId, lineNumber: point.line - 1, columnNumber: point.column }],
        point.label
      );
    }
    let timer;
    try {
      const frames = new Promise((resolve, reject) => {
        done = resolve;
        timer = setTimeout(
          () => reject(Error('Missing resident frame marker')),
          5000
        );
      });
      await Promise.all([frames, page.evaluate(() => relaunchFixture())]);
    } finally {
      clearTimeout(timer);
    }
    assert.deepEqual(
      events.map((values) => values[0]),
      [...labels, 'frame-1', 'frame-2']
    );
    assert.equal(
      events.find((values) => values[0] === 'paint-mode')[2],
      'overlay'
    );
    assert(
      events.every(
        (e, i) =>
          Number.isFinite(e[1]) &&
          (!i || e[1] >= events[i - 1][1]) &&
          e.length === (e[0] === 'paint-mode' ? 3 : 2)
      )
    );
    assert.equal(pauses, 0);
    assert.equal(
      await page.evaluate(() => document.body.dataset.homePresentation),
      'overlay'
    );
    console.log(JSON.stringify({ resolved: points.length, pauses, events }));
  } finally {
    await browser.close();
  }
}
if (require.main === module) {
  const fs = require('node:fs'),
    path = require('node:path');
  smoke(
    path.resolve(process.argv[2]),
    JSON.parse(fs.readFileSync(process.argv[3])).points
  ).catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}
