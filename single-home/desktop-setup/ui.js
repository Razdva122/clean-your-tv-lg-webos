(function () {
  'use strict';
  const en = /^en/i.test(navigator.language);
  const words = {
    heading: ['Компоненты Clean Your TV', 'Clean Your TV components'],
    catalog: [
      'Открыть каталог в Homebrew Channel',
      'Open catalog in Homebrew Channel'
    ],
    ready: [
      'Откройте каталог и установите или обновите нужные компоненты в Homebrew Channel. Затем вернитесь сюда.',
      'Open the catalog and install or update the components in Homebrew Channel. Then return here.'
    ],
    catalogFailed: [
      'Не удалось открыть Homebrew Channel. Добавьте в нём адрес каталога вручную:',
      'Could not open Homebrew Channel. Add this catalog URL in its settings:'
    ],
    pair: ['Открыть настройку Helper', 'Open Helper setup'],
    consent: [
      'Проверьте в Homebrew Channel, что установлен Helper версии 0.11.4 или новее. При первом согласии в Helper также запрашивается автозапуск. После остановки повторное сопряжение сохранит ваш выбор.',
      'Check in Homebrew Channel that the installed Helper is 0.11.4 or newer. First approval in Helper also requests automatic startup. Pairing again preserves Stop.'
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
  async function refresh() {
    const current = ++generation;
    if (document.activeElement === pair) catalog.focus();
    pair.hidden = true;
    message.textContent = t('ready');
    if (!helper || !supportsPairing(helper.version)) {
      message.textContent += ' ' + t('older');
      return;
    }
    try {
      for (const component of components) {
        const reply = await request('getAppLoadStatus', {
          appId: component.id
        });
        if (current !== generation || reply.exist === false) return;
        if (reply.exist !== true) throw Error('unavailable');
      }
      pair.hidden = false;
      message.textContent = t('consent');
    } catch (_) {
      if (current === generation) message.textContent = t('unavailable');
    }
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
  document.getElementById('heading').textContent = t('heading');
  document.getElementById('components').textContent = components
    .map((c) => c.title + ' ' + c.version)
    .join(' · ');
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
    if (
      e.keyCode === 13 &&
      (active === catalog || (active === pair && !pair.hidden))
    ) {
      e.preventDefault();
      if (!e.repeat) active.click();
    } else if ([37, 38, 39, 40].includes(e.keyCode)) {
      e.preventDefault();
      if (!pair.hidden && (e.keyCode === 39 || e.keyCode === 40)) pair.focus();
      else catalog.focus();
    }
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refresh();
  });
  document.addEventListener('webOSRelaunch', refresh);
  catalog.focus();
  refresh();
})();
