const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
let browser;
(async () => {
  browser = await chromium.launch({
    headless: true,
    channel: process.env.BROWSER_CHANNEL,
    executablePath:
      process.env.CYTV_CHROME ||
      (process.platform === 'darwin'
        ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
        : undefined)
  });
  const page = await browser.newPage({
    locale: 'ru-RU',
    viewport: { width: 412, height: 892 }
  });
  await page.addInitScript(() => {
    window.CYTV = {
      snapshot: () => '[]',
      hasKey: () => false,
      inspect: () => {},
      start: () => {},
      answer: () => {}
    };
  });
  await page.goto(
    'file://' + path.resolve(__dirname, '../app/src/main/assets/ui/index.html')
  );
  assert.equal(await page.getByRole('radio').count(), 0);
  await page.locator('#host').fill('192.168.1.50');
  await page.getByRole('button', { name: 'Обои', exact: true }).click();
  assert.match(await page.locator('main').innerText(), /1920×1080/);
  await page.getByRole('button', { name: 'Назад', exact: true }).click();
  assert.equal(await page.locator('#host').inputValue(), '192.168.1.50');
  await page.getByRole('button', { name: 'Обслуживание', exact: true }).click();
  assert.equal(await page.locator('.tool').count(), 5);
  await page.getByRole('button', { name: 'Назад', exact: true }).click();
  await page.locator('#host').fill('');
  await page
    .getByRole('button', { name: 'Настроить телевизор', exact: true })
    .click();
  assert.equal(
    await page.locator('#host').getAttribute('aria-invalid'),
    'true'
  );
  const inspect = page.getByRole('button', {
    name: 'Настроить телевизор',
    exact: true
  });
  for (const kind of ['inspection-error', 'inspection']) {
    await page.locator('#host').fill('192.168.1.50');
    await inspect.click();
    await page.locator('#host').fill('192.168.1.51');
    await page.getByRole('button', { name: 'Обои', exact: true }).click();
    await page.getByRole('button', { name: 'Назад', exact: true }).click();
    await page.evaluate(
      (kind) =>
        receiveNative({
          kind,
          host: '192.168.1.50',
          root_ssh: true,
          developer_ssh: false
        }),
      kind
    );
    assert.equal(await page.locator('#host').inputValue(), '192.168.1.51');
    assert.equal(await page.getByRole('radio').count(), 0);
    assert.equal(await page.getByRole('dialog').count(), 0);
    assert.equal(
      await page.locator('[data-action=inspect]').isEnabled(),
      true,
      'an outdated ' +
        kind +
        ' result must unlock inspection of the new address'
    );
  }
  await page.locator('#host').fill('192.168.1.50');
  await page
    .getByRole('button', { name: 'Настроить телевизор', exact: true })
    .click();
  await page.evaluate(() =>
    receiveNative({ kind: 'inspection-error', host: '192.168.1.50' })
  );
  await page.getByRole('dialog').waitFor({ timeout: 3000 });
  assert.match(
    await page.getByRole('dialog').innerText(),
    /Не удалось запустить проверку подключения/
  );
  assert.equal(await page.getByRole('radio').count(), 0);
  await page.getByRole('button', { name: 'OK', exact: true }).click();
  for (const [r, d, selected] of [
    [true, false, 'Root'],
    [false, true, 'No-root'],
    [true, true, null],
    [false, false, null]
  ]) {
    await inspect.click();
    await page.evaluate(
      ([r, d]) =>
        receiveNative({
          kind: 'inspection',
          host: '192.168.1.50',
          root_ssh: r,
          developer_ssh: d,
          root_port: 22
        }),
      [r, d]
    );
    const checked = page.locator('[role=radio][aria-checked=true]');
    assert.equal(await checked.count(), selected ? 1 : 0);
    if (selected) assert((await checked.innerText()).startsWith(selected));
    if (!r && !d) {
      assert.match(
        await page.getByRole('status').innerText(),
        /Доступ не определён/
      );
      assert.equal(await page.getByRole('dialog').count(), 0);
    }
    if (r || d)
      await page.getByRole('button', { name: 'Назад', exact: true }).click();
  }
  await page.getByRole('radio', { name: /Root Уже есть root/ }).click();
  await page.getByRole('button', { name: 'Продолжить', exact: true }).click();
  assert.equal(await page.locator('#host').inputValue(), '192.168.1.50');
  assert.equal(await page.locator('#port').inputValue(), '22');
  await page.getByRole('button', { name: 'Назад', exact: true }).click();
  assert.equal(await page.getByRole('radio').count(), 2);
  // Discovery must be user initiated and stale responses cannot choose a TV.
  await page.addInitScript(() => {
    window.searches = [];
    window.requests = [];
    window.CYTV = {
      hasKey: () => false,
      snapshot: () => sessionStorage.getItem('snapshot') || '[]',
      discover: (id) => searches.push(id),
      inspect: (raw) =>
        receiveNative({
          kind: 'inspection',
          host: JSON.parse(raw).host,
          developer_ssh: true
        }),
      start: (raw) => requests.push(JSON.parse(raw))
    };
  });
  await page.reload();
  const tap = (action) => page.locator('[data-action=' + action + ']').click();
  assert.equal(await page.evaluate(() => searches.length), 0);
  await tap('discover');
  const firstSearch = await page.evaluate(() => searches[0]);
  assert.match(firstSearch, /^[a-zA-Z0-9_-]{1,64}$/);
  await tap('tools');
  await tap('back');
  await tap('discover');
  await page.evaluate(
    (requestId) =>
      receiveNative({
        kind: 'discovery',
        requestId,
        devices: [{ name: 'Previous TV', host: '192.0.2.1' }]
      }),
    firstSearch
  );
  assert.equal(await page.locator('[data-action=select-tv]').count(), 0);
  await page.evaluate(() =>
    receiveNative({
      kind: 'discovery',
      requestId: searches.at(-1),
      devices: [],
      failed: false
    })
  );
  assert.match(
    await page.locator('.discovery-status').innerText(),
    /не найдены/
  );
  await tap('discover');
  await page.evaluate(() =>
    receiveNative({
      kind: 'discovery',
      requestId: searches.at(-1),
      devices: [],
      failed: true
    })
  );
  assert.match(
    await page.locator('.discovery-status').innerText(),
    /Не удалось/
  );
  assert.equal(await page.locator('#host').isEditable(), true);
  await tap('discover');
  await page.locator('#host').fill('192.0.2.9');
  await page.evaluate(() =>
    receiveNative({
      kind: 'discovery',
      requestId: searches.at(-1),
      failed: false,
      devices: [
        { name: '<b>Living room</b>', host: '192.0.2.20' },
        { name: 'Wrong', host: '127.0.0.1' }
      ]
    })
  );
  assert.equal(await page.locator('#host').inputValue(), '192.0.2.9');
  assert.match(
    await page.locator('[data-action=select-tv]').innerText(),
    /<b>Living room<\/b>/
  );
  assert.equal(await page.locator('.discovered-tv b').count(), 0);
  await tap('select-tv');
  await tap('connect');
  assert.equal(await page.locator('h1').innerText(), 'Developer Mode');
  assert.equal(await page.locator('[data-action=start]').count(), 0);
  await tap('prep-next');
  await page.setViewportSize({ width: 740, height: 320 });
  await page.reload();
  assert.equal(await page.locator('h1').innerText(), 'LG Developer');
  const guide = page.locator('.guide-example img');
  assert.equal(await guide.getAttribute('src'), 'guide/sign-in.png');
  await tap('prep-next');
  assert.equal(await guide.getAttribute('src'), 'guide/dev-mode.png');
  await tap('prep-next');
  assert.equal(await guide.getAttribute('src'), 'guide/key-server.png');
  await tap('prep-next');
  assert.match(await page.locator('.step-label').innerText(), /3 \/ 3/);
  assert.match(
    await page.locator('.connection-summary').innerText(),
    /192\.0\.2\.20:9922/
  );
  assert.equal(await page.locator('#port').isVisible(), false);
  await tap('back');
  await tap('back');
  await page.locator('#host').fill('192.0.2.21');
  await tap('inspect');
  await tap('connect');
  assert.equal(
    await page.locator('h1').innerText(),
    'Developer Mode',
    'guide is scoped to the selected TV'
  );
  await tap('prep-ready');
  await page.locator('.connection-editor summary').click();
  await page.locator('#port').fill('2222');
  assert.match(
    await page.locator('.connection-summary').innerText(),
    /192\.0\.2\.21:2222/
  );
  await page.reload();
  assert.match(
    await page.locator('.connection-summary').innerText(),
    /192\.0\.2\.21:2222/
  );
  await page.setViewportSize({ width: 360, height: 740 });
  await page.evaluate(() => {
    window.scrollTo(0, 0);
  });
  const buttonBox = await page.locator('[data-action=start]').boundingBox();
  assert(
    buttonBox.y + buttonBox.height <= 740,
    'review action fits the initial portrait viewport'
  );
  await page.locator('.connection-editor summary').click();
  await page.locator('#host').fill('192.0.2.22');
  await page.reload();
  assert.equal(await page.locator('h1').innerText(), 'Developer Mode');
  assert.match(
    await page.locator('.preparation .target').innerText(),
    /192\.0\.2\.22/
  );
  await tap('prep-ready');
  assert.match(
    await page.locator('.connection-summary').innerText(),
    /192\.0\.2\.22:2222/
  );
  await page.locator('.connection-editor summary').click();
  await page.locator('#host').fill('192.0.2.23');
  await tap('back');
  await tap('connect');
  assert.match(
    await page.locator('.preparation .target').innerText(),
    /192\.0\.2\.23/
  );
  await tap('prep-ready');
  await tap('start');
  assert.equal(await page.evaluate(() => requests.at(-1).port), 2222);
  assert.equal(
    await page.evaluate(() => localStorage.getItem('cytv-no-root-preparation')),
    null
  );
  const meter = page.getByRole('progressbar');
  assert.equal(await meter.getAttribute('aria-valuenow'), '1');
  await page.evaluate(() => receiveNative({ kind: 'stage', stage: 2 }));
  assert.equal(await meter.getAttribute('aria-valuenow'), '3');
  assert.match(await meter.getAttribute('aria-valuetext'), /3 \/ 4/);
  console.log(
    'Connection first, validated IP, conditional recommendation for both environments, manual choice when ambiguous and Back passed.'
  );
  await browser.close();
})().catch(async (e) => {
  console.error(e);
  if (browser) await browser.close();
  process.exitCode = 1;
});
