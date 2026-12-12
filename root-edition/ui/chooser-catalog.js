/* Home Chooser launcher API. Never interpret paths supplied by another app. */
(function (root) {
  'use strict';
  function call(method, args, callback) {
    var bridge, timer;
    function finish(reply) {
      if (!callback) return;
      var receive = callback;
      callback = null;
      clearTimeout(timer);
      try {
        bridge.cancel();
      } catch (_) {}
      receive(reply && reply.returnValue === true ? reply : null);
    }
    timer = setTimeout(function () {
      finish(null);
    }, 8000);
    try {
      var Bridge = root.WebOSServiceBridge || root.PalmServiceBridge;
      bridge = new Bridge();
      bridge.onservicecallback = function (raw) {
        var reply;
        try {
          reply = JSON.parse(raw);
        } catch (_) {}
        finish(reply);
      };
      bridge.call(
        'luna://org.webosbrew.homechooser.service/' + method,
        JSON.stringify(args)
      );
    } catch (error) {
      if (!callback) throw error;
      finish(null);
    }
  }

  function available(next) {
    call('getInfo', {}, function (info) {
      // Read access is also valid before the owner selects this launcher.
      next(
        info &&
          info.root === true &&
          info.permitted === true &&
          typeof info.apiVersion === 'number' &&
          info.apiVersion >= 2
      );
    });
  }

  function icons(queue, done) {
    var deadline = Date.now() + 10000,
      remaining = 1500000; // Leave room for saved layout and other preferences.
    function batch(items) {
      if (!items.length || !remaining || Date.now() >= deadline) return done();
      call(
        'getIcons',
        {
          items: items.map(function (app) {
            return { id: app.id, size: 'icon' };
          })
        },
        function (reply) {
          if (
            !reply ||
            !Array.isArray(reply.icons) ||
            reply.icons.length !== items.length
          )
            return done();
          var retry = [];
          reply.icons.forEach(function (item, i) {
            if (!item) return;
            if (item.errorCode === 'overBudget' && items.length > 1)
              retry.push(items[i]);
            var data = item.dataUrl;
            if (
              typeof data === 'string' &&
              data.length <= remaining &&
              /^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/]+={0,2}$/.test(
                data
              )
            ) {
              items[i].icon = data;
              remaining -= data.length;
            }
          });
          if (retry.length) {
            queue = retry.concat(queue);
            batch(queue.splice(0, Math.ceil(items.length / 2)));
          } else batch(queue.splice(0, 64));
        }
      );
    }
    batch(queue.splice(0, 64));
  }

  function apps(clean, priority, finish) {
    available(function (ok) {
      if (!ok) return finish(null);
      call('listApps', {}, function (reply) {
        if (!reply || !Array.isArray(reply.apps) || !reply.apps.length)
          return finish(null);
        var seen = Object.create(null);
        if (
          !reply.apps.every(function (app) {
            if (
              !app ||
              typeof app.id !== 'string' ||
              !app.id ||
              app.id.length > 256 ||
              seen[app.id]
            )
              return false;
            seen[app.id] = true;
            return true;
          })
        )
          return finish(null);
        var rows = clean(reply.apps);
        if (!rows.length) return finish(null);
        rows.forEach(function (app) {
          app.icon = '';
        });
        function rank(app) {
          var index = priority.indexOf(app.id);
          return index < 0 ? priority.length : index;
        }
        icons(
          rows.slice().sort(function (a, b) {
            return rank(a) - rank(b);
          }),
          function () {
            // A chooser snapshot is display data, never authority to prune saved layout.
            finish(rows);
          }
        );
      });
    });
  }
  function inputs(receive) {
    available(function (ok) {
      if (!ok) return receive(null);
      call('listInputs', {}, function (reply) {
        if (!reply || !Array.isArray(reply.inputs)) return receive(null);
        receive({
          devices: reply.inputs.map(function (item) {
            return (
              item && {
                appId: item.id,
                id: item.inputId,
                label: item.label,
                connected: item.connected,
                noSignal: item.signal === false
              }
            );
          })
        });
      });
    });
  }
  // The launcher can start before the service has elevated, or after it was removed.
  var recovery = {
    en: 'Open Home Chooser, then reopen Home. If access is denied, reinstall Home.',
    ro: 'Deschide Home Chooser, apoi redeschide Home. Dacă accesul este refuzat, reinstalează Home.',
    ru: 'Откройте Home Chooser, затем снова Home. Если доступ запрещён, переустановите Home.',
    cs: 'Otevřete Home Chooser a pak znovu Home. Při zamítnutí přístupu přeinstalujte Home.',
    de: 'Home Chooser öffnen, dann Home erneut öffnen. Bei verweigertem Zugriff Home neu installieren.',
    es: 'Abre Home Chooser y vuelve a abrir Home. Si se deniega el acceso, reinstala Home.',
    'pt-BR':
      'Abra o Home Chooser e reabra o Home. Se o acesso for negado, reinstale o Home.',
    fr: 'Ouvrez Home Chooser, puis rouvrez Home. Si l’accès est refusé, réinstallez Home.',
    it: 'Apri Home Chooser e riapri Home. Se l’accesso è negato, reinstalla Home.',
    ko: 'Home Chooser를 연 후 Home을 다시 여세요. 접근이 거부되면 Home을 다시 설치하세요.',
    hi: 'Home Chooser खोलें, फिर Home फिर से खोलें। अनुमति न मिले तो Home फिर से इंस्टॉल करें।',
    pl: 'Otwórz Home Chooser i ponownie otwórz Home. W razie odmowy dostępu zainstaluj Home ponownie.',
    'zh-Hans':
      '请打开 Home Chooser，然后重新打开 Home。若访问被拒绝，请重新安装 Home。',
    'zh-Hant':
      '請開啟 Home Chooser，然後重新開啟 Home。若存取遭拒，請重新安裝 Home。'
  };
  root.CYTVChooser = {
    apps: apps,
    inputs: inputs,
    recovery: function () {
      return recovery[root.HomeI18n && root.HomeI18n.language()] || recovery.en;
    }
  };
})(window);
