'use strict';

// Ambient glow clock: style rotation every 15 minutes and night dimming from
// 23:00 to 06:00. Uses the inline (#cytv-inline) renderer so a fake clock can
// skip hours without the popup heartbeat closing the session.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const { chromium } = require('playwright');
const root = path.resolve(__dirname, '../screensaver');

const host = `<!doctype html><html><body style="margin:0">
<iframe id="saver" src="index.html#cytv-inline"
  style="border:0;width:100vw;height:100vh;display:block"></iframe>
<script>
  window.saverClosed = 0;
  addEventListener('message', (event) => {
    if (event.data === 'cytv-screensaver-closed') window.saverClosed += 1;
  });
  document.getElementById('saver').onload = function () {
    this.contentWindow.postMessage(
      { type: 'cytv-screensaver-start', content: window.saverContent },
      '*'
    );
  };
</script></body></html>`;

(async () => {
  const server = http.createServer((req, res) => {
    if (req.url === '/host.html') {
      res.setHeader('Content-Type', 'text/html');
      return res.end(host);
    }
    const file = path.join(root, req.url.split('#')[0].slice(1));
    if (!file.startsWith(root + path.sep) || !fs.existsSync(file))
      return res.writeHead(404).end();
    res.setHeader(
      'Content-Type',
      {
        '.html': 'text/html',
        '.js': 'application/javascript',
        '.css': 'text/css'
      }[path.extname(file)] || 'application/octet-stream'
    );
    res.end(fs.readFileSync(file));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL || 'chrome'
  });
  const errors = [];

  async function saverFor(start, clock) {
    const page = await browser.newPage({
      viewport: { width: 1920, height: 1080 }
    });
    page.on('pageerror', (error) => errors.push(error.message));
    await page.clock.install({ time: start });
    await page.addInitScript(
      (content) => {
        window.saverContent = content;
      },
      { mode: 'ambient', clockOverlay: true, clock }
    );
    await page.goto(origin + '/host.html');
    const frame = page.frameLocator('#saver');
    await frame.locator('#clock').waitFor({ state: 'visible' });
    return { page, frame };
  }

  async function state(frame) {
    return frame.locator('body').evaluate(() => {
      const clock = document.getElementById('clock');
      const shown = (id) =>
        getComputedStyle(document.getElementById(id)).display !== 'none' &&
        !document.getElementById(id).hidden;
      const box = clock.getBoundingClientRect();
      return {
        clock: clock.className,
        ambient: document.getElementById('ambient').className,
        dial: shown('clockDial'),
        stack: shown('clockStack'),
        time: shown('clockTime'),
        date: shown('clockDate'),
        text: document.getElementById('clockTime').textContent,
        hours: document.getElementById('clockHours').textContent,
        minutes: document.getElementById('clockMinutes').textContent,
        hour: document.getElementById('clockHour').getAttribute('transform'),
        minute: document
          .getElementById('clockMinute')
          .getAttribute('transform'),
        ticks: document.querySelectorAll('#clockTicks line').length,
        majors: document.querySelectorAll('#clockTicks line.major').length,
        inside:
          box.left >= 0 &&
          box.top >= 0 &&
          box.right <= innerWidth &&
          box.bottom <= innerHeight,
        ambientOpacity: getComputedStyle(document.getElementById('ambient'))
          .opacity,
        clockOpacity: getComputedStyle(clock).opacity
      };
    });
  }

  try {
    // 22:50 on a 24-hour TV: four styles, then back to digital, through night.
    const { page, frame } = await saverFor(new Date(2026, 11, 10, 22, 50, 0), {
      locale: 'en-GB',
      hour12: false
    });
    let s = await state(frame);
    assert.match(s.clock, /\bambient-clock\b/);
    assert.match(s.clock, /\bambient-digital\b/, 'the clock starts digital');
    assert.doesNotMatch(s.clock, /ambient-night/, '22:50 is not dimmed');
    assert.equal(s.ambient, '');
    assert.deepEqual(
      [s.time, s.date, s.dial, s.stack],
      [true, true, false, false]
    );
    assert.equal(s.text, '22:50');
    assert.equal(s.ticks, 12, 'the dial has twelve hour marks');
    assert.equal(s.majors, 4, 'the quarter marks are longer');
    assert.ok(s.inside, 'the digital clock stays on screen');

    await page.clock.runFor('15:00');
    s = await state(frame);
    assert.match(s.clock, /\bambient-analog\b/, 'analog after 15 minutes');
    assert.deepEqual(
      [s.dial, s.time, s.stack, s.date],
      [true, false, false, true]
    );
    assert.match(s.clock, /\bambient-night\b/, '23:05 is dimmed');
    assert.equal(s.ambient, 'ambient-night');
    assert.equal(s.ambientOpacity, '0.45');
    assert.equal(s.clockOpacity, '0.5');
    // 23:05:00 → hour hand (11 + 5/60) * 30 = 332.5°, minute hand 30°.
    assert.match(s.hour, /^rotate\(332\.5\d* 100 100\)$/);
    assert.match(s.minute, /^rotate\(30(\.\d+)? 100 100\)$/);
    assert.ok(s.inside, 'the analog clock stays on screen');

    await page.clock.runFor('15:00');
    s = await state(frame);
    assert.match(s.clock, /\bambient-stacked\b/, 'stacked after 30 minutes');
    assert.deepEqual(
      [s.stack, s.time, s.dial, s.date],
      [true, false, false, true]
    );
    assert.equal(s.hours, '23');
    assert.equal(s.minutes, '20');
    assert.ok(s.inside, 'the stacked clock stays on screen');

    await page.clock.runFor('15:00');
    s = await state(frame);
    assert.match(s.clock, /\bambient-minimal\b/, 'minimal after 45 minutes');
    assert.deepEqual(
      [s.time, s.date, s.dial, s.stack],
      [true, false, false, false]
    );
    assert.equal(s.text, '23:35');
    assert.ok(s.inside, 'the minimal clock stays on screen');

    await page.clock.runFor('15:00');
    s = await state(frame);
    assert.match(s.clock, /\bambient-digital\b/, 'the rotation repeats');
    assert.match(s.clock, /\bambient-night\b/);

    // 23:50 + 6 h 14 min + 1 min = 06:05: dimming has ended.
    await page.clock.fastForward('06:14:00');
    await page.clock.runFor('01:00');
    s = await state(frame);
    assert.doesNotMatch(s.clock, /ambient-night/, '06:05 is not dimmed');
    assert.equal(s.ambient, '');
    assert.equal(s.ambientOpacity, '1');
    assert.equal(s.clockOpacity, '1');
    assert.equal(await page.evaluate(() => window.saverClosed), 0);
    await page.close();

    // A 12-hour TV shows 12-hour stacked digits.
    const twelve = await saverFor(new Date(2026, 11, 10, 13, 59, 30), {
      locale: 'en-US',
      hour12: true
    });
    await twelve.page.clock.runFor('30:00');
    s = await state(twelve.frame);
    assert.match(s.clock, /\bambient-stacked\b/);
    assert.equal(s.hours, '2');
    assert.equal(s.minutes, '29');
    await twelve.page.close();

    assert.deepEqual(errors, []);
    console.log(
      'screensaver clock styles: rotation, analog hands, stacked digits, night dimming and on-screen bounds passed'
    );
  } finally {
    await browser.close();
    server.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
