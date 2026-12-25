(function () {
  'use strict';
  const en = !/^ru/i.test(navigator.language);
  const guided = window.pairSetup === true;
  const words = {
    migrate: ['Перенести раскладку', 'Move layout'],
    migrateHint: [
      'Если прежний Helper ещё работает, трижды нажмите Home за две секунды. Перед сопряжением можно перенести раскладку.',
      'If the previous Helper is running, press Home three times in two seconds. You can move the layout before pairing.'
    ],
    guide: [
      'Обновите прежний Home через CYTV Layout Transfer в Homebrew. Вернитесь сюда и выберите «Начать перенос». Для возврата выберите «Проверить снова».',
      'Update the old Home using CYTV Layout Transfer in Homebrew. Come back here and select Start transfer. Choose Check again to go back.'
    ],
    updateOld: ['Обновить старый Home', 'Update old Home'],
    startMove: ['Начать перенос', 'Start transfer'],
    stopOld: [
      'Остановите прежний Helper. Нажмите Home трижды за две секунды, затем снова откройте Setup. Старые приложения оставьте до проверки новых.',
      'Stop the previous Helper. Press Home three times in two seconds and reopen Setup. Keep the old apps until the new pair is verified.'
    ],
    step: ['Шаг', 'Step'],
    install: ['Установить', 'Install'],
    versions: ['Версии в Homebrew', 'Versions in Homebrew'],
    ready: ['Home и Helper установлены', 'Home and Helper are installed'],
    openHome: ['Открыть Home', 'Open Home'],
    finish: ['Открыть Home Helper', 'Open Home Helper'],
    guidedHelp: [
      'Подтвердите добавление каталога. Если открыта карточка Setup, нажмите «Назад» до списка. Установите указанное приложение и снова откройте Setup.',
      'Accept the catalog if prompted. On the Setup card, press Back to reach the list. Install the indicated app and reopen Setup.'
    ],
    last: [
      'После обновления Helper полностью перезагрузите ТВ. Откройте Helper и подтвердите запрос LG, если появится.',
      'After updating Helper, fully restart the TV. Open Helper and approve the LG prompt if asked.'
    ],
    checkVersions: [
      'В Homebrew нажмите «Назад» из карточки Setup, чтобы увидеть версии.',
      'In Homebrew, press Back from the Setup card to see versions.'
    ],
    conflict: [
      'Обнаружена другая установка CYTV. Проверьте её в исходном установщике перед переходом на два приложения.',
      'Another CYTV installation was detected. Check the original installer before switching to two apps.'
    ],
    failed: [
      'Не удалось открыть приложение. Проверьте его установку в Homebrew Channel.',
      'Could not open the app. Check its installation in Homebrew Channel.'
    ],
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
  function request(method, args, service) {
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
          (service || 'luna://com.webos.applicationManager/') + method,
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
  const versions = document.createElement('button');
  const migrate = document.createElement('button');
  migrate.hidden = versions.hidden = true;
  if (guided) {
    migrate.textContent = t('migrate');
    pair.parentNode.insertBefore(migrate, pair);
    versions.textContent = t('versions');
    pair.parentNode.insertBefore(versions, pair.nextSibling);
  }
  const components = window.desktopComponents;
  const helper = guided
    ? components[1]
    : components.find((c) => c.id === 'com.local.nativehome');
  function supportsPairing(version) {
    const [major, minor, patch] = version.split('.').map(Number);
    return major > 0 || minor > 11 || (minor === 11 && patch >= 4);
  }
  let moving = false;
  let generation = 0,
    opening = false;
  const heading = document.getElementById('heading');
  const retry = document.getElementById('refresh');
  const list = document.getElementById('components');
  const count = document.getElementById('count');
  const owners = [
    'com.cleanyourtv.root.preview',
    'com.cleanyourtv.system.updater',
    ...(guided
      ? [
          'com.gathin.tvhome.ribbon',
          'com.cleanyourtv.screensaver',
          'com.cleanyourtv.root.updater'
        ]
      : ['io.github.razdva122.cytvinstaller'])
  ];
  // The standalone Installer tile can remain after complete removal.
  // Active editions and legacy companion IDs still block this migration.
  let target = null;
  let previousMissing = null;
  let catalogAdded = false;
  function showStep(statuses) {
    const index = statuses.indexOf(false);
    const missing = components[index];
    if (
      previousMissing &&
      statuses[components.indexOf(previousMissing)] === true
    ) {
      catalogAdded = true;
      previousMissing = null;
    }
    if (missing) {
      target = missing;
      heading.textContent =
        t('step') +
        ' ' +
        (index + 1) +
        ' · ' +
        missing.title.replace(/^\d+\. /, '');
      message.textContent = t('guidedHelp');
      list.children[index].setAttribute('data-state', 'current');
      catalog.textContent =
        t('install') +
        ' ' +
        missing.title.replace(/^\d+\. /, '') +
        ' · Homebrew';
      catalog.hidden = false;
      catalog.focus();
      return;
    }
    heading.textContent = t('ready');
    message.textContent = t('checkVersions') + ' ' + t('last');
    catalog.textContent = t('openHome');
    pair.textContent = t('finish');
    versions.hidden = catalog.hidden = pair.hidden = false;
    pair.focus();
  }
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
    target = null;
    if (document.activeElement !== retry) retry.focus();
    migrate.hidden = versions.hidden = pair.hidden = catalog.hidden = true;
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
      message.textContent = t(guided ? 'conflict' : 'managedHint');
      return;
    }
    if (managed.includes(null)) {
      message.textContent = t('unavailable');
      return;
    }
    if (guided) {
      const legacy = await Promise.all(
        ['com.gathin.tvhome', 'com.local.nativehome'].map(presence)
      );
      if (current !== generation) return;
      if (statuses.includes(null) || legacy.includes(null)) {
        message.textContent = t('unavailable');
        return;
      }
      if (legacy[1]) {
        let old;
        try {
          old = await request(
            'status',
            {},
            'luna://com.local.nativehome.service/'
          );
        } catch (ignore) {}
        if (current !== generation) return;
        if (
          old &&
          (old.running === true || (old.state && old.state.enabled === true))
        ) {
          message.textContent = t('stopOld');
          return;
        }
      }
      if (!legacy[0] || !statuses.every(Boolean)) moving = false;
      showStep(statuses);
      if (legacy[0] && statuses.every(Boolean)) {
        migrate.hidden = false;
        message.textContent = t('migrateHint');
        if (moving) transferMenu();
      }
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
      if (current === generation) {
        message.textContent = failure;
        previousMissing = null;
        catalogAdded = false;
      }
    } finally {
      opening = false;
    }
  }
  document.documentElement.lang = en ? 'en' : 'ru';
  if (guided) {
    document.body.className = 'guided';
    document.querySelector('.brand h1 span').textContent = 'No-root Setup';
    pair.className = 'primary';
  }
  retry.textContent = t('refresh');
  retry.onclick = () => {
    moving = false;
    refresh();
  };
  catalog.textContent = t('catalog');
  pair.textContent = t('pair');
  function openCatalog() {
    launch(
      'org.webosbrew.hbchannel',
      guided && catalogAdded
        ? {}
        : { launchMode: 'addRepository', url: window.desktopFeed },
      t('catalogFailed') + ' ' + window.desktopFeed
    );
  }
  function transferMenu() {
    if (migrate.hidden) return;
    moving = true;
    migrate.hidden = versions.hidden = true;
    heading.textContent = t('migrate');
    message.textContent = t('guide');
    catalog.textContent = t('updateOld');
    pair.textContent = t('startMove');
    catalog.focus();
  }
  migrate.onclick = transferMenu;
  function updateOld() {
    const url = window.desktopFeed.replace(
      '/components/apps.json',
      '/migration/apps.json'
    );
    launch(
      'org.webosbrew.hbchannel',
      { launchMode: 'addRepository', url },
      t('catalogFailed') + ' ' + url
    );
  }
  versions.onclick = () => {
    if (!versions.hidden) openCatalog();
  };
  catalog.onclick = () => {
    if (catalog.hidden || opening) return;
    if (guided && moving && !target) return updateOld();
    if (guided && !target) return launch(components[0].id, {}, t('failed'));
    previousMissing = target;
    openCatalog();
  };
  pair.onclick = () => {
    if (guided && moving && !pair.hidden) {
      moving = false;
      return launch(
        'com.gathin.tvhome',
        { cytvExportLayout: true },
        t('failed')
      );
    }
    if (guided && !pair.hidden) return launch(helper.id, {}, t('failed'));
    if (!pair.hidden)
      launch(
        helper.id,
        { nativeHomePairingScreen: true, nativeHomeLanguage: en ? 'en' : 'ru' },
        t('pairFailed')
      );
  };
  document.addEventListener('keydown', (e) => {
    const active = document.activeElement;
    const buttons = [catalog, migrate, pair, versions, retry].filter(
      (b) => !b.hidden
    );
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
  function visibility() {
    if (!document.hidden && !document.webkitHidden) refresh();
    else ++generation;
  }
  document.addEventListener('visibilitychange', visibility);
  if (guided) {
    document.addEventListener('webkitvisibilitychange', visibility);
    window.addEventListener('pageshow', (e) => {
      if (e.persisted) visibility();
    });
  }
  document.addEventListener('webOSRelaunch', () => {
    const system = window.webOSSystem || window.PalmSystem;
    if (guided && system && typeof system.activate === 'function') {
      try {
        system.activate();
      } catch (_) {
        // Still refresh on firmware without a usable activation bridge.
      }
    }
    refresh();
  });
  refresh();
})();
