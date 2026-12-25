// The old and new Home have separate origins. Only the optional migration
// update sends a portable layout, and only to the fixed new application.
(function () {
  'use strict';
  var source = window.CYTVLegacyExport === true;
  var ru = /^ru/i.test(navigator.language);
  var native = window.webOSSystem || window.PalmSystem;
  var key = 'tvhome.layout',
    theme = 'tvhome.theme.choice.v1',
    lang = 'tvhome.language';
  var panel, bus;
  function text(a, b) {
    return ru ? a : b;
  }
  function ids(items) {
    if (
      !Array.isArray(items) ||
      items.length > 200 ||
      !items.every(function (id) {
        return (
          typeof id === 'string' &&
          /^(?:input:)?[a-zA-Z0-9._-]{1,250}$/.test(id)
        );
      })
    )
      throw Error('layout');
    return items;
  }
  function clean(raw) {
    if (!raw || !raw.layout || raw.layout.version !== 1) throw Error('layout');
    var layout = raw.layout;
    var result = {
      layout: {
        version: 1,
        ids: ids(layout.ids),
        hidden: ids(layout.hidden),
        showAddApp: layout.showAddApp !== false,
        catalog: []
      }
    };
    if (
      typeof raw.language === 'string' &&
      /^(auto|en|cs|de|es|pt-BR|fr|hu|it|ko|hi|pl|ro|ru|zh-Hans|zh-Hant)$/.test(
        raw.language
      )
    )
      result.language = raw.language;
    if (
      raw.theme &&
      typeof raw.theme.id === 'string' &&
      /^builtin:[a-z0-9-]{1,64}$/.test(raw.theme.id)
    )
      result.theme = { id: raw.theme.id, title: raw.theme.id.slice(8) };
    if (JSON.stringify(result).length > 24000) throw Error('size');
    return result;
  }
  function close() {
    if (panel) panel.parentNode.removeChild(panel);
    panel = null;
  }
  function show(payload) {
    if (panel) return;
    var msg = document.createElement('p'),
      accept = document.createElement('button'),
      cancel = document.createElement('button');
    panel = document.createElement('section');
    panel.style.cssText =
      'position:fixed;inset:0;top:0;left:0;width:100%;height:100%;box-sizing:border-box;z-index:2147483647;background:#101719;color:white;padding:13vh 12vw;text-align:center;font:2.2vw sans-serif';
    msg.textContent = source
      ? text(
          'Перенести порядок плиток, скрытые приложения, язык и встроенную тему в CYTV Home? Старые настройки сохранятся.',
          'Copy the tile order, hidden apps, language and built-in theme to CYTV Home? Old settings will stay intact.'
        )
      : text(
          'Принять раскладку из прежнего Home? Сопряжение LG потребуется заново.',
          'Import the previous Home layout? You will need to pair with LG again.'
        );
    panel.appendChild(msg);
    var selected = cancel;
    function select(b) {
      selected = b;
      [cancel, accept].forEach(function (btn) {
        btn.style.cssText =
          'display:inline-block;position:static;width:auto;height:auto;opacity:1;padding:1.2vw 2vw;margin:2vw;border:0;border-radius:1vw;font:2vw sans-serif;background:' +
          (btn === b ? '#cef6de;color:#14211e' : '#334040;color:#fff');
      });
      b.focus();
    }
    cancel.textContent = text('Отмена', 'Cancel');
    accept.textContent = source
      ? text('Перенести', 'Transfer')
      : text('Принять', 'Import');
    panel.appendChild(cancel);
    panel.appendChild(accept);
    document.body.appendChild(panel);
    select(cancel);
    cancel.onclick = close;
    function failed() {
      msg.textContent = text(
        'Нет доступной раскладки или CYTV Home уже настроен. Проверьте установку.',
        'No layout available or CYTV Home is already configured. Check installation.'
      );
      select(cancel);
    }
    accept.onclick = function () {
      try {
        if (source) {
          var data = clean({
            layout: JSON.parse(localStorage.getItem(key)),
            language: localStorage.getItem(lang),
            theme: JSON.parse(localStorage.getItem(theme))
          });
          bus = new PalmServiceBridge();
          bus.onservicecallback = function (raw) {
            try {
              if (JSON.parse(raw).returnValue === true) {
                close();
                if (window.NoRootHomeWindow) window.NoRootHomeWindow.dismiss();
                return;
              }
            } catch (ignore) {}
            failed();
          };
          bus.call(
            'luna://com.webos.applicationManager/launch',
            JSON.stringify({
              id: 'io.github.razdva122.cytvhome',
              params: { cytvLayoutTransfer: data }
            })
          );
        } else {
          var value = clean(payload);
          if (localStorage.getItem(key) !== null) throw Error('occupied');
          var writes = {};
          writes[key] = JSON.stringify(value.layout);
          if (value.language && localStorage.getItem(lang) === null)
            writes[lang] = value.language;
          if (value.theme && localStorage.getItem(theme) === null)
            writes[theme] = JSON.stringify(value.theme);
          var done = [];
          try {
            Object.keys(writes).forEach(function (k) {
              localStorage.setItem(k, writes[k]);
              done.push(k);
            });
          } catch (e) {
            done.forEach(function (k) {
              localStorage.removeItem(k);
            });
            throw e;
          }
          close();
          window.location.reload();
        }
      } catch (ignore) {
        failed();
      }
    };
    panel.choose = function (code) {
      if (code === 37 || code === 38) select(cancel);
      if (code === 39 || code === 40) select(accept);
      if (code === 13) selected.click();
      if (code === 461 || code === 27) close();
    };
  }
  window.addEventListener(
    'keydown',
    function (e) {
      if (!panel) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (!e.repeat) panel.choose(e.keyCode);
    },
    true
  );
  function check(raw) {
    try {
      var request = typeof raw === 'string' ? JSON.parse(raw) : raw;
      request = request && (request.params || request);
      if (source) {
        if (
          !localStorage.getItem('cytv.export.offered') ||
          (request && request.cytvExportLayout === true)
        ) {
          localStorage.setItem('cytv.export.offered', '1');
          show(null);
        }
      } else if (
        request &&
        request.cytvLayoutTransfer &&
        localStorage.getItem(key) === null
      )
        show(clean(request.cytvLayoutTransfer));
    } catch (ignore) {}
  }
  if (native) {
    check(native.launchParams);
    ['webOSLaunch', 'webOSRelaunch'].forEach(function (type) {
      document.addEventListener(
        type,
        function (e) {
          check(e.detail || native.launchParams);
        },
        true
      );
    });
  }
})();
