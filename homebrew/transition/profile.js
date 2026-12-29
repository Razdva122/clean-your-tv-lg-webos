(function (root) {
  'use strict';
  const service = 'luna://io.github.razdva122.cytvhome.renewal/transition';
  const launch = 'luna://com.webos.applicationManager/launch';
  const marker = 'cytv.idMigration.v1';
  const ru = /^ru/i.test(navigator.language);
  let busy = false,
    started = false;
  function rpc(uri, payload) {
    return new Promise((resolve, reject) => {
      const bridge = new PalmServiceBridge();
      const timer = setTimeout(() => {
        reject(Error());
        bridge.cancel();
      }, 12000);
      bridge.onservicecallback = (raw) => {
        clearTimeout(timer);
        try {
          const r = JSON.parse(raw);
          if (r.returnValue !== true) throw Error();
          resolve(r);
        } catch (_) {
          reject(Error());
        }
      };
      bridge.call(uri, JSON.stringify(payload));
    });
  }
  function params(e) {
    try {
      let p =
        (e && e.detail) ||
        (root.webOSSystem || root.PalmSystem || {}).launchParams;
      if (typeof p === 'string') p = JSON.parse(p);
      return p.params || p;
    } catch (_) {
      return {};
    }
  }
  function error() {
    busy = false;
    if (!started) {
      document.documentElement.setAttribute('data-home-presentation', 'full');
      const system = root.webOSSystem || root.PalmSystem;
      if (system && system.activate) system.activate();
    }
    root.HomeI18n.confirm(
      {
        title: 'CYTV',
        message: ru
          ? 'Перенос не завершён. Откройте прежний Home и проверьте Helper.'
          : 'Transfer incomplete. Open the previous Home and check Helper.',
        action: 'OK'
      },
      () => {
        if (!started) {
          const system = root.webOSSystem || root.PalmSystem;
          if (system && system.hide) system.hide();
          root.close();
        }
      }
    );
  }
  async function send() {
    if (busy) return;
    busy = true;
    try {
      const data = JSON.stringify(await root.HomeBrowserProfile.capture());
      const count = Math.ceil(data.length / 24576);
      const { id } = await rpc(service + 'Begin', { count });
      for (let index = 0; index < count; index++) {
        await rpc(service + 'Write', {
          id,
          index,
          part: data.slice(index * 24576, (index + 1) * 24576)
        });
      }
      await rpc(launch, { id: 'click.cytv.home', params: { cytvImport: id } });
      if (root.NoRootHomeWindow) root.NoRootHomeWindow.dismiss();
      busy = false;
    } catch (_) {
      error();
    }
  }
  function offer(e) {
    if (params(e).cytvTransfer !== true || busy) return;
    root.HomeI18n.confirm(
      {
        title: 'CYTV',
        message: ru
          ? 'Скопировать настройки, темы и обои в новый Home? После сопряжения новый Helper заменит прежний.'
          : 'Copy preferences, themes and wallpapers to the new Home? After pairing, the new Helper will take over.',
        action: ru ? 'Перенести' : 'Transfer'
      },
      send
    );
  }
  async function receive(id) {
    if (busy) return;
    busy = true;
    try {
      let data = '',
        count = 1;
      for (let index = 0; index < count; index++) {
        const r = await rpc(service + 'Read', { id, index });
        if (
          !Number.isInteger(r.count) ||
          r.count < 1 ||
          r.count > 384 ||
          (index && count !== r.count) ||
          typeof r.part !== 'string' ||
          r.part.length > 24576
        )
          throw Error();
        count = r.count;
        data += r.part;
      }
      const state = JSON.parse(data);
      const saved = await root.HomeBrowserProfile.capture();
      const prior = localStorage.getItem(marker);
      if (
        !prior &&
        (Object.keys(saved.local).length ||
          saved.themes.length ||
          saved.wallpapers.length ||
          localStorage.getItem(root.HomeData.key))
      )
        throw Error();
      if (prior && prior !== 'copied' && prior !== 'importing') throw Error();
      if (prior === 'copied' && JSON.stringify(saved) !== JSON.stringify(state))
        throw Error();
      localStorage.setItem(marker, 'importing');
      try {
        await root.HomeBrowserProfile.restore(state);
      } catch (e) {
        await root.HomeBrowserProfile.restore(saved);
        if (!prior) localStorage.removeItem(marker);
        throw e;
      }
      localStorage.setItem(marker, 'copied');
      if (localStorage.getItem(marker) !== 'copied') throw Error();
      await rpc(service + 'Verified', { id });
      await rpc(launch, {
        id: 'click.cytv.helper',
        params: {
          nativeHomePairingScreen: true,
          cytvImport: id,
          nativeHomeLanguage: ru ? 'ru' : 'en'
        }
      });
      busy = false;
    } catch (_) {
      error();
    }
  }
  function start() {
    if (started) return;
    started = true;
    const script = document.createElement('script');
    script.src = 'profile-bootstrap.js';
    document.body.appendChild(script);
  }
  function incoming(e) {
    const id = params(e).cytvImport;
    if (typeof id === 'string' && /^[a-f0-9]{32}$/.test(id)) {
      receive(id);
      return true;
    }
    return false;
  }
  if (root.CYTVTransferSource) {
    document.addEventListener('webOSRelaunch', offer);
    root.HomeI18n.ready(() => offer());
    start();
  } else {
    document.addEventListener('webOSRelaunch', (e) => {
      if (
        !incoming(e) &&
        !busy &&
        !started &&
        localStorage.getItem(marker) === 'copied'
      ) {
        localStorage.setItem(marker, 'done');
        root.location.reload();
      }
    });
    if (localStorage.getItem(marker) === 'done' || !incoming()) {
      if (localStorage.getItem(marker) === 'copied')
        localStorage.setItem(marker, 'done');
      start();
    }
  }
})(window);
