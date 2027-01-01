(function () {
  'use strict';
  const en = !/^ru/i.test(navigator.language);
  const guided = window.pairSetup === true;
  const words = {
    stopOld: [
      'Остановите прежний Helper. Нажмите Home трижды за две секунды, затем снова откройте Setup. Старые приложения оставьте до проверки новых.',
      'Stop the previous Helper. Press Home three times in two seconds and reopen Setup. Keep the old apps until the new pair is verified.'
    ],
    oldUnavailable: [
      'Проверить прежний Helper не удалось. Убедитесь, что он остановлен, и выберите «Проверить снова».',
      'Could not check the previous Helper. Make sure it is stopped and select Check again.'
    ],
    step: ['Шаг', 'Step'],
    install: ['Установить', 'Install'],
    browse: ['Открыть Homebrew', 'Open Homebrew'],
    addAgain: ['Добавить каталог снова', 'Add catalog again'],
    resumeCatalog: [
      'Откройте Homebrew и установите приложение, выделенное выше. Если карточки нет, выберите «Добавить каталог снова». После установки вернитесь в Setup.',
      'Open Homebrew and install the highlighted app. If its card is missing, choose Add catalog again. Return to Setup after installation.'
    ],
    versions: ['Версии в Homebrew', 'Versions in Homebrew'],
    splitReady: [
      'CYTV Home, Overlay и Helper установлены',
      'CYTV Home, Overlay and Helper are installed'
    ],
    previousPair: [
      'Уже установлены Home и Helper',
      'Home and Helper are already installed'
    ],
    migration: [
      'Сохраните Home и Helper. Не добавляйте Overlay вручную. Вернитесь в LG Home и удалите только Setup. На компьютере выберите «Установить» для сохранённого подключения Developer Mode. Установщик проверит возможность переноса.',
      'Keep Home and Helper. Do not add Overlay manually. Return to LG Home and remove only Setup. In the desktop installer, select Install on your saved Developer Mode connection to check whether migration is available.'
    ],
    restricted: [
      'Телевизор скрывает версии. Сверьте установленные версии в Homebrew со списком выше. Только при совпадении установите недостающие компоненты по порядку и откройте Helper из LG Home.',
      'This TV hides versions. Compare installed versions in Homebrew with the list above. Only if they match, install missing components in order and open Helper from LG Home.'
    ],
    uncertainPair: [
      'Телевизор скрывает версии Home и Helper. Если обе версии совпадают со списком, восстановите Overlay в Homebrew. Для старой пары используйте установщик на компьютере. Если версии неизвестны, остановитесь.',
      'This TV hides Home and Helper versions. Restore Overlay in Homebrew only if both versions match the list. Use the desktop installer for an older pair. Stop if unsure.'
    ],
    mismatch: [
      'Компоненты из разных комплектов. Сохраните установку и обновите её через исходный установщик.',
      'The components do not match. Keep the installation intact and use the original installer to update it.'
    ],
    ready: [
      'CYTV Home и CYTV Helper установлены',
      'CYTV Home and CYTV Helper are installed'
    ],
    openHome: ['Открыть CYTV Home', 'Open CYTV Home'],
    finish: ['Открыть CYTV Helper', 'Open CYTV Helper'],
    guidedHelp: [
      'Подтвердите добавление каталога. Если открыта карточка Setup, нажмите «Назад» до списка. Установите указанное приложение и снова откройте Setup.',
      'Accept the catalog if prompted. On the Setup card, press Back to reach the list. Install the indicated app and reopen Setup.'
    ],
    last: [
      'Первая установка — откройте CYTV Helper и подтвердите сопряжение LG. Если обновили Helper, полностью перезагрузите телевизор.',
      'First install — open CYTV Helper and approve LG pairing. If you updated Helper, fully restart the TV.'
    ],
    checkVersions: [
      'Для проверки версий в Homebrew нажмите «Назад» из карточки Setup.',
      'To check versions in Homebrew, press Back on the Setup card.'
    ],
    conflict: [
      'Обнаружена другая установка CYTV. Проверьте её в исходном установщике перед переходом.',
      'Another CYTV installation was detected. Check the original installer before switching.'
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
        else
          reject(
            Object.assign(Error('unavailable'), {
              code: reply && reply.errorCode
            })
          );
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
  versions.hidden = true;
  if (guided) {
    versions.textContent = t('versions');
    pair.parentNode.insertBefore(versions, pair.nextSibling);
  }
  const components = window.desktopComponents;
  const split = guided && components.length === 3;
  const helper = guided
    ? components[components.length - 1]
    : components.find((c) => c.id === 'com.local.nativehome');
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
    ...(guided
      ? [
          'com.gathin.tvhome.ribbon',
          'com.cleanyourtv.screensaver',
          'com.cleanyourtv.root.updater'
        ]
      : ['io.github.razdva122.cytvinstaller'])
  ];
  // The standalone Installer tile can remain after complete removal.
  // Active editions and legacy companion IDs still block installation.
  let target = null;
  // Homebrew offers no result for its confirmation dialog. Remember only
  // that this URL was requested. Progress always comes from app presence.
  const requestKey = 'cytv.requestedCatalog';
  let catalogRequested = false;
  if (guided) {
    try {
      catalogRequested =
        localStorage.getItem(requestKey) === window.desktopFeed;
    } catch (ignore) {}
  }
  function rememberRequest(value) {
    catalogRequested = value;
    try {
      if (value) localStorage.setItem(requestKey, window.desktopFeed);
      else localStorage.removeItem(requestKey);
    } catch (ignore) {}
  }
  function showStep(statuses) {
    const index = statuses.indexOf(false);
    const missing = components[index];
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
      if (catalogRequested) {
        message.textContent = t('resumeCatalog');
        catalog.textContent = t('browse');
        versions.textContent = t('addAgain');
        versions.hidden = false;
      }
      catalog.hidden = false;
      catalog.focus();
      return;
    }
    versions.textContent = t('versions');
    heading.textContent = t(split ? 'splitReady' : 'ready');
    message.textContent = t('last') + ' ' + t('checkVersions');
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
    versions.hidden = pair.hidden = catalog.hidden = true;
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
      if (current !== generation) return;
      const previous = await presence('com.local.nativehome');
      if (current !== generation) return;
      if (statuses.includes(null) || previous === null) {
        message.textContent = t('unavailable');
        return;
      }
      if (previous) {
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
        // Match the standalone Helper's legacy-guard.js before offering installation.
        if (
          !old ||
          (old.running !== false && old.running !== null) ||
          !old.state ||
          old.state.enabled !== false
        ) {
          message.textContent = t('oldUnavailable');
          return;
        }
      }
      if (split) {
        const metadata = [];
        const restricted = new Set();
        for (const [i, component] of components.entries()) {
          if (!statuses[i]) continue;
          let info;
          try {
            info = (await request('getAppInfo', { id: component.id })).appInfo;
          } catch (error) {
            if (error.code === -1) restricted.add(i);
          }
          if (current !== generation) return;
          if (restricted.has(i)) continue;
          if (!info) {
            message.textContent = t('unavailable');
            return;
          }
          metadata[i] = info;
        }
        if (
          statuses[0] &&
          !statuses[1] &&
          statuses[2] &&
          !restricted.size &&
          [0, 2].every((i) => {
            const info = metadata[i];
            return (
              info.id === components[i].id &&
              info.cytvTwoPackage === true &&
              info.cytvPairOTA === 1 &&
              !('cytvSplitOverlay' in info) &&
              !('cytvTripleOTA' in info) &&
              !('cytvProductGeneration' in info)
            );
          })
        ) {
          heading.textContent = t('previousPair');
          message.textContent = t('migration');
          list.children[1].lastChild.textContent = '—';
          return;
        }
        for (const [i, component] of components.entries()) {
          if (!statuses[i] || restricted.has(i)) continue;
          const info = metadata[i];
          if (
            info.id !== component.id ||
            info.version !== component.version ||
            info.cytvSplitOverlay !== 1 ||
            info.cytvTripleOTA !== 1 ||
            'cytvPairOTA' in info ||
            (i < 2 &&
              (info.defaultWindowType !== (i === 0 ? 'card' : 'overlay') ||
                info.resolution !== window.splitResolution))
          ) {
            message.textContent = t('mismatch');
            return;
          }
        }
        if (restricted.size) {
          // Presence is insufficient for pairing or an automatic repair.
          message.textContent = t(
            statuses[0] && !statuses[1] && statuses[2]
              ? 'uncertainPair'
              : 'restricted'
          );
          versions.textContent = t('versions');
          versions.hidden = false;
          versions.focus();
          return;
        }
      }
      showStep(statuses);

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
        if (guided && params.launchMode === 'addRepository')
          rememberRequest(false);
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
    refresh();
  };
  catalog.textContent = t('catalog');
  pair.textContent = t('pair');
  function openCatalog(retryAdd) {
    if (opening) return;
    const add = !guided || !catalogRequested || retryAdd;
    if (guided && add) rememberRequest(true);
    launch(
      'org.webosbrew.hbchannel',
      add ? { launchMode: 'addRepository', url: window.desktopFeed } : {},
      t('catalogFailed') + ' ' + window.desktopFeed
    );
  }
  versions.onclick = () => {
    if (!versions.hidden) openCatalog(!!target);
  };
  catalog.onclick = () => {
    if (catalog.hidden || opening) return;
    if (guided && !target) return launch(components[0].id, {}, t('failed'));
    openCatalog();
  };
  pair.onclick = () => {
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
    const buttons = [catalog, pair, versions, retry].filter((b) => !b.hidden);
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
