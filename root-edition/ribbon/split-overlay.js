// Service-free companion. Only the canonical CARD edits the layout.
(function () {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  var card = 'click.cytv.root.home',
    selfId = 'click.cytv.root.overlay';
  var key = 'cytv.split.layout.v2',
    catalog = Object.create(null);
  var surface = document.getElementById('homeSurface'),
    row = document.getElementById('tiles'),
    buttons = document.getElementById('topButtons');
  var token,
    generation = 0,
    active = false,
    paintDeadline,
    items = [],
    index = 0,
    start = 0,
    pending,
    calls = [];
  var inventory = window.TV_APPS || {};
  var apps = (inventory.apps || []).filter(function (app) {
    return app.id !== card && app.id !== selfId;
  });
  apps.forEach(function (app) {
    catalog[app.id] = app;
  });
  var inputs = (inventory.inputs || [])
    .filter(function (input) {
      return input.appId && input.appId !== card && input.appId !== selfId;
    })
    .map(function (input) {
      return ['input:' + input.appId, input.label || input.appId];
    });
  var primary, prepared;
  if (!inputs.length) buttons.children[0].hidden = true;
  // Same skew allowance as HomeLayout.geometry for builtin:ribbon.
  var left = 256 + Math.tan((13 * Math.PI) / 180) * 216,
    width = (1920 - 84 - left - (left - 256)) / 8;
  buttons.style.width = left + 'px';
  function scale() {
    surface.style.transform = 'scale(' + innerWidth / 1920 + ')';
  }
  scale();
  window.addEventListener('resize', scale);
  function parse(raw) {
    try {
      return (typeof raw === 'string' ? JSON.parse(raw) : raw) || {};
    } catch (_) {
      return {};
    }
  }
  function allowed(id) {
    return (
      typeof id === 'string' &&
      /^(input:)?[a-zA-Z0-9_.-]{1,250}$/.test(id) &&
      !/^(input:)?click\.cytv\./.test(id) &&
      id !== card &&
      id !== selfId
    );
  }
  function validExtras(value) {
    var budget = 96000;
    return (
      (value.inputs === undefined ||
        (Array.isArray(value.inputs) &&
          value.inputs.length <= 100 &&
          value.inputs.every(function (entry) {
            return (
              Array.isArray(entry) &&
              entry.length === 2 &&
              allowed(entry[0]) &&
              /^input:/.test(entry[0]) &&
              typeof entry[1] === 'string' &&
              entry[1].length <= 256
            );
          }))) &&
      (value.icons === undefined ||
        (Array.isArray(value.icons) &&
          value.icons.length <= 200 &&
          value.icons.every(function (entry) {
            if (
              !Array.isArray(entry) ||
              entry.length !== 2 ||
              !allowed(entry[0]) ||
              typeof entry[1] !== 'string'
            )
              return false;
            budget -= entry[1].length;
            return (
              budget >= 0 &&
              /^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/]+={0,2}$/.test(
                entry[1]
              )
            );
          })))
    );
  }
  function valid(value) {
    return (
      value &&
      typeof value.showAddApp === 'boolean' &&
      validExtras(value) &&
      Array.isArray(value.cards) &&
      value.cards.length <= 400 &&
      value.cards.every(function (entry) {
        return (
          Array.isArray(entry) &&
          entry.length >= 2 &&
          entry.length <= 3 &&
          allowed(entry[0]) &&
          typeof entry[1] === 'string' &&
          entry[1].length <= 256 &&
          (entry.length === 2 ||
            (/^input:/.test(entry[0]) && /^ext:\/\/hdmi:[1-9]$/.test(entry[2])))
        );
      })
    );
  }
  function cached() {
    try {
      var value = parse(localStorage.getItem(key));
      if (valid(value)) return value;
    } catch (_) {}
    if (!apps.length) return null;
    var library = window.AppLibrary.create(null, apps, window.CONFIG || {});
    return {
      cards: library.visible().map(function (app) {
        return [app.id, app.title];
      }),
      showAddApp: library.showAddApp()
    };
  }
  function launch(body, close, refused) {
    if (close && pending) return;
    var call = new PalmServiceBridge(),
      epoch = generation;
    calls.push(call);
    if (close) pending = call;
    var timer = setTimeout(function () {
      finish({});
    }, 5000);
    function finish(raw) {
      var i = calls.indexOf(call);
      if (i < 0) return;
      clearTimeout(timer);
      calls.splice(i, 1);
      if (pending === call) pending = null;
      if (!close || generation !== epoch) return;
      var result = parse(raw);
      if (result.returnValue === true) dismiss();
      else if (refused && result.returnValue === false && !result.bridgeTimeout)
        refused();
      else if (!active) dismiss();
    }
    call.onservicecallback = finish;
    try {
      call.call(
        'luna://com.webos.applicationManager/launch',
        JSON.stringify(body)
      );
    } catch (_) {
      finish({});
    }
  }
  function home(params, close) {
    if (token) params.ribbonToken = token;
    launch({ id: card, params: params }, close);
  }
  function dismiss() {
    cancelPress();
    active = false;
    generation++;
    surface.style.visibility = 'hidden';
    window.close();
  }
  function edit() {
    if (index < 0 || primary) return;
    home({ ribbonEdit: items[index][0], ribbonSlot: index - start }, true);
  }
  function run() {
    if (index === -1) return home({ ribbonSettings: true }, true);
    if (index === -2)
      return launch(
        { id: 'com.webos.app.firstuse-overlay', params: { target: 'network' } },
        true,
        function () {
          launch(
            { id: 'com.palm.app.settings', params: { target: 'network' } },
            true,
            function () {
              launch({ id: 'com.palm.app.settings', params: {} }, true);
            }
          );
        }
      );
    if (index === -3) return showInputs(!primary);
    var id = items[index][0];
    if (!id) return edit();
    launch({ id: id.replace(/^input:/, '') }, true);
  }
  function showInputs(open) {
    if (open) {
      primary = items;
      items = inputs;
    } else {
      items = primary;
      primary = null;
    }
    start = 0;
    index = open ? 0 : -3;
    render();
  }
  function select(next) {
    if (index !== next) cancelPress();
    index = next;
    for (var i = 0; i < 3; i++)
      buttons.children[i].classList.toggle('focused', index === i - 3);
    for (var j = 0; j < row.children.length; j++)
      row.children[j].classList.toggle('focused', index === start + j);
  }
  function bind(el, pos) {
    el.onmousemove = function () {
      if (active && pos !== index) select(pos);
    };
    el.onclick = function () {
      if (active) {
        select(pos);
        run();
      }
    };
  }
  for (var i = 0; i < 3; i++) bind(buttons.children[i], i - 3);
  function element(parent, cls) {
    var el = document.createElement('div');
    el.className = cls;
    parent.appendChild(el);
    return el;
  }
  function tile(item, slot) {
    var el = element(row, 'item shown'),
      face = element(el, 'card'),
      app = catalog[item[0]],
      title = item[1];
    el.setAttribute('data-ribbon-slot', slot);
    el.style.left = left + slot * width + 'px';
    el.style.width = width + 'px';
    element(el, 'name').textContent = title;
    if (slot < 8) bind(el, start + slot);
    else el.style.pointerEvents = 'none';
    function fallback() {
      element(face, 'ctv-icon').textContent = item[0] ? title : '+';
    }
    if (!app || !app.icon) return fallback();
    var img = document.createElement('img');
    img.className = 'ctv-icon';
    face.style.backgroundColor = app.iconColor || app.bgColor || '#2c2c2e';
    img.onerror = function () {
      face.removeChild(img);
      fallback();
    };
    img.onload = function () {
      try {
        var canvas = document.createElement('canvas');
        canvas.width = canvas.height = 1;
        var ctx = canvas.getContext('2d');
        ctx.drawImage(img, 2, 2, 1, 1, 0, 0, 1, 1);
        var rgb = ctx.getImageData(0, 0, 1, 1).data;
        if (rgb[3] > 200)
          face.style.backgroundColor =
            'rgb(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ')';
      } catch (_) {}
    };
    face.appendChild(img);
    img.src = app.icon;
  }
  function render() {
    row.textContent = '';
    // Match the partially visible, non-interactive ninth tile of the CARD.
    items.slice(start, start + 9).forEach(tile);
    select(index);
  }
  function step(direction) {
    var next = Math.max(inputs.length ? -3 : -2, index + direction);
    if (next >= items.length) next = 0;
    if (next >= 0 && (next < start || next >= start + 8)) {
      start = Math.max(0, next - 7);
      index = next;
      render();
    } else select(next);
  }
  var hold,
    lastWheel = -Infinity;
  document.addEventListener(
    'wheel',
    function (e) {
      if (!active || pending || hold) return;
      var delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
      if (!delta) return;
      e.preventDefault();
      if (e.timeStamp - lastWheel < 140) return;
      lastWheel = e.timeStamp;
      step(delta > 0 ? 1 : -1);
    },
    { passive: false }
  );
  function cancelPress() {
    clearTimeout(hold);
    hold = null;
  }
  window.addEventListener('blur', cancelPress);
  document.addEventListener('keyup', function (e) {
    if (!active || e.keyCode !== 13 || !hold) return;
    cancelPress();
    run();
    e.preventDefault();
  });
  document.addEventListener('keydown', function (e) {
    if (!active) return;
    var code = e.keyCode;
    if (code !== 13) cancelPress();
    if (code === 461 || code === 27) {
      if (primary) showInputs(false);
      else dismiss();
    } else if (code === 13) {
      if (!e.repeat && !hold) {
        if (index < 0 || primary || !items[index][0]) run();
        else
          hold = setTimeout(function () {
            cancelPress();
            edit();
          }, 600);
      }
    } else if (code === 38 && !e.repeat) edit();
    else if (code === 37 || code === 39) {
      step(code === 37 ? -1 : 1);
    } else return;
    e.preventDefault();
  });
  // A SAM success does not establish that the overlay has content. Wait for
  // loaded images (or their text replacements), a visible row and a paint turn.
  function acknowledge(epoch) {
    if (epoch !== generation || !active || !token) return;
    if (Date.now() >= paintDeadline) return dismiss();
    var visible = !document.hidden && row.children.length > 0;
    for (var i = 0; visible && i < Math.min(8, row.children.length); i++) {
      var el = row.children[i],
        img = el.querySelector('img'),
        rect = el.getBoundingClientRect();
      visible =
        rect.width > 0 &&
        rect.height > 0 &&
        rect.top < innerHeight &&
        rect.bottom > 0 &&
        rect.left < innerWidth &&
        rect.right > 0 &&
        getComputedStyle(el).visibility === 'visible' &&
        (!img || (img.complete && img.naturalWidth > 0));
    }
    if (
      visible &&
      window.PerformanceObserver &&
      PerformanceObserver.supportedEntryTypes &&
      PerformanceObserver.supportedEntryTypes.indexOf('paint') >= 0
    )
      visible =
        performance.getEntriesByName('first-contentful-paint').length > 0;
    requestAnimationFrame(function () {
      if (epoch !== generation || !active) return;
      if (!visible || document.hidden) return acknowledge(epoch);
      home({ ribbonPainted: true }, false);
    });
  }
  // Read only this package's own manifest. A probe must never restore a
  // cached layout, activate the surface or replace a live editing token.
  var lastProbe;
  function answerProbe(nonce) {
    if (
      typeof nonce !== 'string' ||
      !/^[a-f0-9]{32}$/.test(nonce) ||
      nonce === lastProbe
    )
      return;
    lastProbe = nonce;
    // This small local manifest is read before another relaunch can change
    // ownership of the window. Never leave an invisible input layer behind.
    var info;
    try {
      var request = new XMLHttpRequest();
      request.open('GET', 'appinfo.json', false);
      request.send();
      if (request.status === 0 || request.status === 200)
        info = parse(request.responseText);
    } catch (ignore) {}
    if (
      !info ||
      info.id !== selfId ||
      info.transparent !== true ||
      info.defaultWindowType !== 'overlay'
    ) {
      if (!active) dismiss();
      return;
    }
    launch(
      {
        id: card,
        params: {
          ribbonProbeReply: nonce,
          id: selfId,
          version: info.version,
          defaultWindowType: info.defaultWindowType,
          transparent: info.transparent
        }
      },
      !active
    );
  }
  function receive(raw, relaunch) {
    var p = parse(raw),
      preload = p.ribbonPreload || p.preload;
    if (p.ribbonProbe) return answerProbe(p.ribbonProbe);
    if (preload && active) return;
    if (relaunch && active && !preload && !p.ribbonToken) {
      if (native && native.activate) native.activate();
      return;
    }
    var next = p.ribbonToken;
    if (next && (!/^[a-f0-9]{32}$/.test(next) || !valid(p.ribbonLayout)))
      return;
    if (p.ribbonUpdate && (!active || !token || next !== token)) {
      if (!active && !relaunch && !token) dismiss();
      return;
    }
    if (next && token === next && active && !p.ribbonUpdate) return;
    if (!next && !relaunch && token) return;
    var layout = next ? p.ribbonLayout : cached();
    if (!layout) {
      // Only CARD has access to a generic installation's profile and catalog.
      // A tokened snapshot (even an intentionally empty one) never redirects.
      if (!pending) home({ ribbonRestore: true }, true);
      return;
    }
    var serialized = JSON.stringify({
      icons: layout.icons,
      inputs: layout.inputs,
      cards: layout.cards,
      showAddApp: layout.showAddApp
    });
    var reuse = next && next === token && prepared === serialized;
    prepared = preload ? serialized : null;
    if (next && !reuse)
      try {
        localStorage.setItem(key, serialized);
      } catch (_) {}
    if (layout.inputs) {
      inputs = layout.inputs;
      buttons.children[0].hidden = !inputs.length;
    }
    (layout.icons || []).forEach(function (item) {
      catalog[item[0]] = { icon: item[1] };
    });
    if (p.ribbonUpdate && (primary || pending || hold)) return;
    if (p.ribbonUpdate && p.ribbonArtwork) {
      // Preserve the current scrolled row, shortcuts and pointer selection.
      for (var j = 0; j < row.children.length; j++) {
        var entry = items[start + j];
        if (
          entry &&
          catalog[entry[0]] &&
          !row.children[j].querySelector('img')
        ) {
          render();
          break;
        }
      }
      return;
    }
    var focused = p.ribbonUpdate && items[index];
    var shortcut = p.ribbonUpdate && index < 0 ? index : 0;
    var previousSlot = index - start;
    cancelPress();
    generation++;
    pending = null;
    token = next;
    primary = null;
    items = layout.cards.slice();
    if (layout.showAddApp || !items.length) items.push([null, '+']);
    start = index = 0;
    if (shortcut) {
      index = Math.max(inputs.length ? -3 : -2, shortcut);
    } else if (focused) {
      // The Add tile has a null ID. Preserve it and the visible slot just
      // like an application when discovery finishes after navigation.
      for (var n = 0; n < items.length; n++) {
        if (items[n][0] === focused[0]) {
          index = n;
          start = Math.max(0, index - previousSlot);
          break;
        }
      }
    }
    if (!reuse) render();
    else select(0);
    active = !preload;
    surface.style.visibility = active ? 'visible' : 'hidden';
    if (p.ribbonUpdate) return;
    if (active && relaunch && native && native.activate) native.activate();
    if (active && token) {
      paintDeadline = Date.now() + 6000;
      var epoch = generation;
      requestAnimationFrame(function () {
        acknowledge(epoch);
      });
    }
  }
  document.addEventListener('webOSLaunch', function (e) {
    receive(e.detail, false);
  });
  document.addEventListener('webOSRelaunch', function (e) {
    receive(e.detail, true);
  });
  receive(native && native.launchParams, false);
})();
