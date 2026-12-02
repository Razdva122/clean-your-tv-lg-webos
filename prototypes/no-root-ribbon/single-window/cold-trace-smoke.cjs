'use strict';
// Offline CDP check against the unmodified compiled scripts from the IPK.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const { createHash } = require('node:crypto');
const origin = 'http://127.0.0.1:49100';
const marker = 'CYTV-ColdHome-04';

// Embedded verbatim in a CDP condition. Keep this function self-contained
// and compatible with the target browser.
function sampleCard(tag, label) {
  var element = document.querySelector('#tiles .item .card');
  var rect = element && element.getBoundingClientRect();
  console.debug(
    tag,
    label,
    Math.round(performance.now()),
    rect ? Math.round(rect.left) : null,
    rect ? Math.round(rect.top) : null,
    rect ? Math.round(rect.width) : null,
    rect ? Math.round(rect.height) : null,
    !!(element && getComputedStyle(element).visibility === 'visible')
  );
}

// Expressions return false even when the observation cannot be made. They have
// no payload/localStorage/LS2 reads. Only fixed labels, elapsed time and numeric
// bounds of the first anonymous card reach the console. Layout sampling itself
// can force a style/layout pass, so timing here is diagnostic, not a benchmark.
function condition(point) {
  const label = JSON.stringify(point.label);
  const tag = JSON.stringify(marker);
  const log = `console.debug(${tag},${label},Math.round(performance.now()))`;
  const geometry = `(${sampleCard.toString()})`;
  let body = log;
  if (point.label === 'card-geometry') body = `${geometry}(${tag},${label})`;
  if (point.label === 'window-present')
    body =
      log +
      `;requestAnimationFrame(function(){requestAnimationFrame(function(){${geometry}(${tag},'presented-frame')})})`;
  if (point.label === 'updater-send' || point.label === 'updater-reply')
    body = `if(method==='restoreProfile'){${log}}`;
  return `(function(){try{${body}}catch(_){}return false})()`;
}

async function run(browser, dir, points, rejected) {
  const page = await browser.newPage({
    viewport: { width: 1920, height: 1080 }
  });
  const cdp = await page.context().newCDPSession(page);
  const scripts = new Map(),
    locations = new Map(),
    ids = new Map(),
    events = [],
    pauses = [];
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url());
    const filename = path.resolve(dir, '.' + decodeURIComponent(url.pathname));
    if (url.origin !== origin || !filename.startsWith(dir + path.sep))
      return route.abort();
    if (!fs.existsSync(filename) || !fs.statSync(filename).isFile())
      return route.fulfill({ status: 404 });
    return route.fulfill({
      path: filename,
      contentType:
        {
          '.js': 'application/javascript',
          '.css': 'text/css',
          '.json': 'application/json',
          '.html': 'text/html',
          '.png': 'image/png',
          '.jpg': 'image/jpeg'
        }[path.extname(filename)] || 'application/octet-stream'
    });
  });
  await page.addInitScript(() => {
    window.webOSSystem = window.PalmSystem = {
      launchParams: '{"reason":"startup"}',
      activate() {},
      hide() {}
    };
    window.PalmServiceBridge = class {
      cancel() {}
      call(uri, raw) {
        const reply = (value) => this.onservicecallback(JSON.stringify(value));
        if (
          uri === 'luna://com.webos.settingsservice/getSystemSettings' &&
          JSON.parse(raw).key === 'localeInfo'
        ) {
          window.releaseLocale = () =>
            reply({
              returnValue: true,
              settings: { localeInfo: { locales: { UI: 'en-US' } } }
            });
        } else if (uri.endsWith('/restoreProfile')) {
          window.releaseRestore = (rejected) =>
            reply(
              rejected
                ? { returnValue: false, errorText: 'Service not registered' }
                : { returnValue: true, result: null }
            );
        } else
          setTimeout(
            () =>
              reply({
                returnValue: false,
                errorText: 'Service not registered'
              }),
            0
          );
      }
    };
  });
  cdp.on('Debugger.scriptParsed', (e) => scripts.set(e.scriptId, e.url));
  cdp.on('Debugger.breakpointResolved', (e) =>
    locations.set(e.breakpointId, e.location)
  );
  cdp.on('Debugger.paused', () => {
    pauses.push(true);
    void cdp.send('Debugger.resume');
  });
  cdp.on('Runtime.consoleAPICalled', (e) => {
    if (e.type === 'debug' && e.args[0]?.value === marker)
      events.push(e.args.slice(1).map((a) => a.value));
  });
  try {
    await cdp.send('Runtime.enable');
    await cdp.send('Debugger.enable');
    for (const point of points) {
      const { breakpointId } = await cdp.send('Debugger.setBreakpointByUrl', {
        url: origin + '/' + point.file,
        lineNumber: point.line - 1,
        columnNumber: point.column,
        condition: condition(point)
      });
      ids.set(point.label, breakpointId);
    }
    await page.goto(origin + '/index.html', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(
      () => typeof window.releaseLocale === 'function'
    );
    await page.evaluate(() => window.releaseLocale());
    await page.waitForFunction(
      () => typeof window.releaseRestore === 'function'
    );
    await page.evaluate(
      (rejected) => window.releaseRestore(rejected),
      rejected
    );
    await page.waitForFunction(
      () =>
        window.RootLauncherRendered === true &&
        document.body.dataset.homePresentation === 'full'
    );
    await page.evaluate(
      () =>
        new Promise((r) =>
          requestAnimationFrame(() =>
            requestAnimationFrame(() => requestAnimationFrame(r))
          )
        )
    );
    assert.deepEqual(pauses, [], 'no Debugger.paused events are permitted');
    const seen = new Set(events.map((e) => e[0]));
    for (const point of points) {
      const loc = locations.get(ids.get(point.label));
      assert(
        loc && scripts.get(loc.scriptId) === origin + '/' + point.file,
        point.label + ' is unresolved'
      );
      assert.equal(
        loc.lineNumber + 1,
        point.line,
        point.label + ' resolved to a different source line'
      );
      assert.equal(
        loc.columnNumber,
        point.column,
        point.label + ' resolved to a different source column'
      );
      if (!['restore-rejected', 'restore-result'].includes(point.label))
        assert(seen.has(point.label), point.label + ' did not execute');
    }
    for (const file of new Set(points.map((p) => p.file))) {
      const [id] = [...scripts].find(([, url]) => url === origin + '/' + file);
      const { scriptSource } = await cdp.send('Debugger.getScriptSource', {
        scriptId: id
      });
      const sha = (bytes) => createHash('sha256').update(bytes).digest('hex');
      assert.equal(
        sha(scriptSource),
        sha(fs.readFileSync(path.join(dir, file))),
        file + ' differs from the IPK'
      );
    }
    assert.equal(seen.has('restore-result'), !rejected);
    assert.equal(seen.has('restore-rejected'), rejected);
    for (const label of ['card-geometry', 'presented-frame']) {
      const sample = events.find((e) => e[0] === label);
      assert(
        sample &&
          sample.length === 7 &&
          sample.slice(1, 6).every(Number.isFinite) &&
          sample[4] > 0 &&
          sample[5] > 0,
        label + ' lacks card bounds'
      );
      if (label === 'presented-frame') assert.equal(sample[6], true);
    }
    const labels = events.map((e) => e[0]);
    const order = [
      'i18n-wait',
      'i18n-ready',
      'restore-enter',
      'updater-send',
      'updater-reply',
      rejected ? 'restore-rejected' : 'restore-result',
      'ordinary-home',
      'app-request',
      'app-enter',
      'tiles-start',
      'tiles-built',
      'card-geometry',
      'wallpaper-start',
      'theme-start',
      'appearance-ready',
      'surface-reveal',
      'renderer-ready',
      'window-present',
      'presented-frame'
    ];
    for (let i = 1; i < order.length; i++)
      assert(
        labels.indexOf(order[i - 1]) < labels.indexOf(order[i]),
        order[i - 1] + ' must precede ' + order[i]
      );
    console.log(
      JSON.stringify({
        profileReply: rejected ? 'unavailable' : 'empty',
        pauses: pauses.length,
        resolvedPoints: ids.size,
        events
      })
    );
  } finally {
    await page.close();
  }
}
async function main() {
  const arg = process.argv.slice(2),
    dir = path.resolve(arg[0]),
    points = JSON.parse(fs.readFileSync(arg[1])).points;
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || 'chrome',
    headless: true
  });
  try {
    await run(browser, dir, points, false);
    await run(browser, dir, points, true);
  } finally {
    await browser.close();
  }
}
if (require.main === module)
  main().catch((e) => {
    console.error(e.message);
    process.exitCode = 1;
  });
module.exports = { condition };
