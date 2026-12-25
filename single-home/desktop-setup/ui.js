(function () {
  'use strict';
  const en = !/^ru/i.test(navigator.language);
  const words = {
    heading: ['1. Установите компоненты', '1. Install components'],
    next: ['2. Настройте Home Helper', '2. Set up Home Helper'],
    managed: [
      'Установка уже управляется Clean Your TV',
      'Managed by Clean Your TV'
    ],
    managedHint: [
      'Откройте основную плитку Clean Your TV. Не устанавливайте компоненты повторно.',
      'Open the main Clean Your TV tile. Leave the existing components in place.'
    ],
    checking: ['Проверяем приложения…', 'Checking applications…'],
    refresh: ['Проверить снова', 'Check again'],
    installed: ['Установлено', 'Installed'],
    missing: ['Нужно установить', 'Install'],
    unknown: ['Нет данных', 'Unknown'],
    version: ['В каталоге', 'Catalog'],
    first: ['Начните с', 'Start with'],
    help: [
      'В Homebrew подтвердите добавление каталога и установите отмеченные компоненты по одному. Затем вернитесь сюда.',
      'Confirm the catalog in Homebrew and install each missing component. Then return here.'
    ],
    catalog: [
      'Открыть каталог в Homebrew Channel',
      'Open catalog in Homebrew Channel'
    ],
    catalogFailed: [
      'Не удалось открыть Homebrew Channel. Добавьте в нём адрес каталога вручную:',
      'Could not open Homebrew Channel. Add this catalog URL in its settings:'
    ],
    pair: ['Открыть настройку Helper', 'Open Helper setup'],
    consent: [
      'Проверьте в Homebrew, что версия Helper не ниже 0.11.4. Откройте Helper и подтвердите сопряжение на ТВ. При первой настройке Helper также запросит автозапуск.',
      'Check in Homebrew that Helper is 0.11.4 or newer. Open Helper and approve pairing on the TV. First setup also requests automatic startup.'
    ],
    older: [
      'Для настройки Helper из этого каталога воспользуйтесь установщиком для компьютера.',
      'Use the desktop installer to set up the Helper from this catalog.'
    ],
    unavailable: [
      'Не удалось проверить компоненты. Проверьте их в Homebrew Channel.',
      'Could not check installed components. Check them in Homebrew Channel.'
    ],
    pairFailed: [
      'Не удалось открыть настройку Helper. Проверьте установленную версию в Homebrew Channel.',
      'Could not open Helper setup. Check the installed version in Homebrew Channel.'
    ]
  };
  function t(key) {
    return words[key][en ? 1 : 0];
  }
  function request(method, args) {
    return new Promise(function (resolve, reject) {
      let bus,
        settled = false;
      const timer = setTimeout(() => finish(null), 8000);
      function finish(reply) {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        if (bus) {
          try {
            bus.cancel();
          } catch (_) {}
        }
        if (reply && reply.returnValue === true && !reply.errorCode)
          resolve(reply);
        else reject(Error('unavailable'));
      }
      try {
        bus = new PalmServiceBridge();
        bus.onservicecallback = function (raw) {
          try {
            finish(JSON.parse(raw));
          } catch (_) {
            finish(null);
          }
        };
        bus.call(
          'luna://com.webos.applicationManager/' + method,
          JSON.stringify(args)
        );
      } catch (_) {
        finish(null);
      }
    });
  }
  const message = document.getElementById('message');
  const catalog = document.getElementById('catalog');
  const pair = document.getElementById('pair');
  const components = window.desktopComponents;
  const helper = components.find((c) => c.id === 'com.local.nativehome');
  function supportsPairing(version) {
    const [major, minor, patch] = version.split('.').map(Number);
    return major > 0 || minor > 11 || (minor === 11 && patch >= 4);
  }
  let generation = 0,
    opening = false;
  const heading = document.getElementById('heading');
  const retry = document.getElementById('refresh');
  const list = document.getElementById('components');
  const count = document.getElementById('count');
  const owners = [
    'com.cleanyourtv.root.preview',
    'com.cleanyourtv.system.updater',
    'io.github.razdva122.cytvinstaller'
  ];
  async function presence(id) {
    try {
      const reply = await request('getAppLoadStatus', { appId: id });
      return typeof reply.exist === 'boolean' ? reply.exist : null;
    } catch (_) {
      return null;
    }
  }
  function draw(statuses) {
    list.textContent = '';
    count.textContent =
      statuses.filter((s) => s === true).length + ' / ' + components.length;
    components.forEach((c, i) => {
      const row = document.createElement('li'),
        name = document.createElement('strong'),
        version = document.createElement('span'),
        status = document.createElement('span');
      const code =
        statuses[i] === true
          ? 'installed'
          : statuses[i] === false
            ? 'missing'
            : statuses[i] === null
              ? 'unknown'
              : 'checking';
      row.setAttribute('data-state', code);
      name.textContent = c.title;
      version.textContent = t('version') + ' ' + c.version;
      status.textContent = (code === 'installed' ? '✓  ' : '') + t(code);
      row.appendChild(name);
      row.appendChild(version);
      row.appendChild(status);
      list.appendChild(row);
    });
  }
  async function refresh() {
    const current = ++generation;
    if (document.activeElement !== retry) retry.focus();
    pair.hidden = catalog.hidden = true;
    heading.textContent = t('heading');
    message.textContent = t('checking');
    const statuses = [];
    draw(statuses);
    const managed = await Promise.all(owners.map(presence));
    if (current !== generation) return;
    for (const c of components) {
      const value = await presence(c.id);
      if (current !== generation) return;
      statuses.push(value);
      draw(statuses);
    }
    if (managed.includes(true)) {
      heading.textContent = t('managed');
      message.textContent = t('managedHint');
      return;
    }
    if (managed.includes(null)) {
      message.textContent = t('unavailable');
      return;
    }
    catalog.hidden = false;
    catalog.focus();
    if (statuses.includes(null)) {
      message.textContent = t('unavailable');
      return;
    }
    const missing = components.find((c, i) => !statuses[i]);
    if (missing) {
      message.textContent =
        t('first') + ' «' + missing.title + '». ' + t('help');
      return;
    }
    if (!helper || !supportsPairing(helper.version)) {
      message.textContent = t('older');
      return;
    }
    heading.textContent = t('next');
    pair.hidden = false;
    message.textContent = t('consent');
    pair.focus();
  }
  async function launch(id, params, failure) {
    if (opening) return;
    opening = true;
    const current = ++generation;
    try {
      await request('launch', { id, params });
    } catch (_) {
      if (current === generation) message.textContent = failure;
    } finally {
      opening = false;
    }
  }
  document.documentElement.lang = en ? 'en' : 'ru';
  retry.textContent = t('refresh');
  retry.onclick = refresh;
  catalog.textContent = t('catalog');
  pair.textContent = t('pair');
  catalog.onclick = () =>
    launch(
      'org.webosbrew.hbchannel',
      { launchMode: 'addRepository', url: window.desktopFeed },
      t('catalogFailed') + ' ' + window.desktopFeed
    );
  pair.onclick = () => {
    if (!pair.hidden)
      launch(
        helper.id,
        { nativeHomePairingScreen: true, nativeHomeLanguage: en ? 'en' : 'ru' },
        t('pairFailed')
      );
  };
  document.addEventListener('keydown', (e) => {
    const active = document.activeElement;
    const buttons = [catalog, pair, retry].filter((b) => !b.hidden);
    if (e.keyCode === 13 && buttons.includes(active)) {
      e.preventDefault();
      if (!e.repeat) active.click();
    } else if ([37, 38, 39, 40].includes(e.keyCode)) {
      e.preventDefault();
      const direction = e.keyCode === 39 || e.keyCode === 40 ? 1 : -1;
      buttons[
        Math.max(
          0,
          Math.min(buttons.length - 1, buttons.indexOf(active) + direction)
        )
      ].focus();
    }
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refresh();
  });
  document.addEventListener('webOSRelaunch', refresh);
  refresh();
})();
