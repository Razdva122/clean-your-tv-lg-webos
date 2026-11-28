(function () {
  'use strict';
  const en = /^en/i.test(navigator.language);
  const words = {
    pair: ['Сопрячь Helper с телевизором', 'Pair Helper with this TV'],
    consent: [
      'При первом согласии Helper запросит автозапуск. После «Остановить» повторное согласие сохранит ваш выбор.',
      'First approval requests automatic startup. Pairing again preserves Stop.'
    ],
    waiting: ['Ожидаем ответ телевизора…', 'Waiting for the TV…'],
    pairDenied: [
      'Телевизор не разрешает этой плитке настроить Helper. В этой сборке для сопряжения используйте установщик для ПК.',
      'This TV denied access to Helper from this tile. Use the desktop installer to pair this build.'
    ],
    pairFailed: [
      'Сопряжение не завершено. Проверьте, установлен ли совместимый Home Helper, и повторите попытку.',
      'Pairing did not complete. Check that a compatible Home Helper is installed and try again.'
    ],
    pairDeclined: [
      'Вы отклонили сопряжение. Можно попробовать снова.',
      'You declined pairing. You can try again.'
    ],
    paired: [
      'Helper сопряжён. Открываем Home…',
      'Helper is paired. Opening Home…'
    ],
    heading: ['Установка компонентов', 'Install components'],
    ready: [
      'Homebrew установит те же пакеты, что установщик для ПК. Сопряжение Helper выполняется отдельно.',
      'Homebrew will install the desktop packages. Helper pairing is a separate step.'
    ],
    install: ['Установить', 'Install'],
    working: ['Устанавливается', 'Installing'],
    done: [
      'Все три пакета установлены. Для настройки Helper этой версии требуется установщик для ПК.',
      'All three packages are installed. Use the desktop installer to configure this version of Helper.'
    ],
    existing: [
      'На ТВ уже есть компоненты Clean Your TV. Продолжите через установщик для ПК, чтобы сохранить их настройки.',
      'Clean Your TV components are already installed. Continue in the desktop installer to preserve their settings.'
    ],
    catalog: ['Открыть каталог Homebrew', 'Open in Homebrew Channel'],
    denied: [
      'Homebrew не разрешил установку из этой плитки.',
      'Homebrew denied installation from this tile.'
    ],
    unconfirmed: [
      'Homebrew не подтвердил установку. Проверьте состояние в Homebrew Channel перед продолжением.',
      'Homebrew did not confirm the install. Check its status in Homebrew Channel before continuing.'
    ],
    unavailable: [
      'Не удалось проверить установленные приложения. Откройте Homebrew Channel.',
      'Could not check installed apps. Open Homebrew Channel.'
    ]
  };
  function t(key) {
    return words[key][en ? 1 : 0];
  }
  const button = document.getElementById('install');
  const message = document.getElementById('message');
  const sam = 'luna://com.webos.applicationManager/getAppLoadStatus';
  const hbc = 'luna://org.webosbrew.hbchannel.service/install';
  function request(uri, args, installing, timeout) {
    return new Promise(function (resolve, reject) {
      let bus,
        settled = false;
      const timer = setTimeout(
        () => finish(null),
        timeout || (installing ? 180000 : 8000)
      );
      function finish(reply) {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        if (bus) {
          try {
            bus.cancel();
          } catch (_) {}
        }
        if (
          reply &&
          reply.returnValue === true &&
          !reply.errorCode &&
          (!installing || reply.finished === true)
        )
          return resolve(reply);
        const denied =
          reply &&
          /denied|not permitted|permission/i.test(
            String(reply.errorText || reply.errorCode || '')
          );
        if (!installing && reply && reply.errorCode === 'pairing-declined')
          return reject(Error('pairing-declined'));
        if (!installing && denied) return reject(Error('denied'));
        reject(
          Error(
            installing ? (denied ? 'denied' : 'unconfirmed') : 'unavailable'
          )
        );
      }
      try {
        bus = new PalmServiceBridge();
        bus.onservicecallback = function (raw) {
          let reply;
          try {
            reply = JSON.parse(raw);
          } catch (_) {
            return finish(null);
          }
          if (
            !installing ||
            !reply ||
            reply.returnValue === false ||
            reply.errorCode ||
            reply.finished === true
          ) {
            finish(reply);
          }
        };
        bus.call(uri, JSON.stringify(args));
      } catch (_) {
        finish(null);
      }
    });
  }
  const receiptKey = (c) => 'desktop-install.' + c.id + '.' + c.hash;
  const api = {
    exists: async function (id) {
      const r = await request(sam, { appId: id }, false);
      if (typeof r.exist !== 'boolean') throw Error('unavailable');
      return r.exist;
    },
    get: (c) => localStorage.getItem(receiptKey(c)),
    set: (c, value) => localStorage.setItem(receiptKey(c), value),
    progress: (c) => {
      message.textContent = t('working') + ' ' + c.title + '…';
    },
    install: (c) =>
      request(
        hbc,
        { id: c.id, ipkUrl: c.url, ipkHash: c.hash, subscribe: true },
        true
      )
  };
  document.documentElement.lang = en ? 'en' : 'ru';
  document.getElementById('heading').textContent = t('heading');
  document.getElementById('components').textContent = window.desktopComponents
    .map((c) => c.title + ' ' + c.version)
    .join(' · ');
  message.textContent = t('ready');
  button.textContent = t('install');
  button.focus();
  const catalog = document.getElementById('catalog');
  catalog.textContent = t('catalog');
  catalog.onclick = async function () {
    try {
      await request(
        'luna://com.webos.applicationManager/launch',
        {
          id: 'org.webosbrew.hbchannel',
          params: { launchMode: 'addRepository', url: window.desktopFeed }
        },
        false
      );
    } catch (_) {
      message.textContent = t('unavailable');
    }
  };
  const pair = document.getElementById('pair');
  const helper = window.desktopComponents.find(
    (c) => c.id === 'com.local.nativehome'
  );
  function supportsPairing(version) {
    const [major, minor, patch] = version.split('.').map(Number);
    return major > 0 || minor > 11 || (minor === 11 && patch >= 3);
  }
  const supportsPair = helper && supportsPairing(helper.version);
  async function offerPair() {
    if (!supportsPair || pair.disabled) return;
    try {
      for (const c of window.desktopComponents)
        if (!(await api.exists(c.id))) return;
      pair.hidden = false;
      pair.textContent = t('pair');
      button.hidden = true;
      message.textContent = t('consent');
      pair.focus();
    } catch (_) {
      /* A fresh setup can still open the component catalog. */
    }
  }
  function helperCall(method, args, delay) {
    return request(
      'luna://com.local.nativehome.service/' + method,
      args,
      false,
      delay
    );
  }
  pair.onclick = async function () {
    if (pair.disabled) return;
    pair.disabled = true;
    message.textContent = t('waiting');
    try {
      await helperCall('pairingProbe', {}, 18000);
      const result = await helperCall('pairWithTV', { confirm: true }, 80000);
      if (result.paired !== true) throw Error('pairFailed');
      message.textContent = t('paired');
      await request(
        'luna://com.webos.applicationManager/launch',
        { id: 'com.gathin.tvhome' },
        false
      );
    } catch (e) {
      message.textContent = t(
        e.message === 'denied'
          ? 'pairDenied'
          : e.message === 'pairing-declined'
            ? 'pairDeclined'
            : 'pairFailed'
      );
    } finally {
      pair.disabled = false;
    }
  };
  offerPair();
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) offerPair();
  });
  button.onclick = async function () {
    if (button.disabled) return;
    button.disabled = true;
    try {
      await installDesktopComponents(window.desktopComponents, api);
      message.textContent = t('done');
      await offerPair();
    } catch (e) {
      const code = Object.prototype.hasOwnProperty.call(words, e.message)
        ? e.message
        : 'unavailable';
      message.textContent = t(code);
      if (code === 'denied' || code === 'unavailable') {
        catalog.hidden = false;
        catalog.focus();
      }
    }
  };
})();
