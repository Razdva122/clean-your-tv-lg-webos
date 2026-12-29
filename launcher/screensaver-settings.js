/* Shared settings and local Home-only inactivity. Edition services own authority. */
(function (root) {
  'use strict';
  var doc = root.document;
  var config = root.CYTVScreensaverSettings;
  if (!config) return;
  var state = config.normalize();
  var known = false;
  var available = false;
  var popupUnavailable = false;
  var previewBlocked = false;
  var inlineFrame = null;
  var inlinePower = null;
  var inlineKeys = {};
  var lastPointer = null;
  var inlinePointerOrigin = null;
  var busy = false;
  var requestEpoch = 0;
  var statusPending = false;
  var statusRetry = null;
  var statusRetries = 0;
  var helperStarting = false;
  var helperStopped = false;
  var statusUnconfirmed = false;
  var helperLaunchFailed = false;
  var host = null;
  var started = false;
  var localFocused = true;
  var contextActive = false;
  var stopped = false;
  var handoff = null;
  var previewFocusPending = false;
  var actionPending = null;
  var activityTimer = null;
  var activityBusy = false;
  var activityAcknowledged = null;
  var idle = null;
  var idleDelay = null;
  var pendingOffer = null;
  var handoffTimer = null;
  var observer = null;
  var activeMedia = null;
  var pendingMedia = null;
  var wallpaperHeld = null;
  var mediaRelease = Promise.resolve();
  var settingsActive = false;
  var mediaPreview = null;
  var mediaPreviewKey = '';
  var mediaPreviewEpoch = 0;
  var qualitySummary;
  var clearGalleryFocus;
  var selectGallery;
  var receiver = null;
  var receiverSignal = null;
  var receiverTimer = null;
  var receiverEpoch = 0;
  var clockPreferencesReady = false;
  var clockSyncQueued = false;
  var delays = [30000, 60000, 300000, 900000, 1800000];
  var delayLabels = [
    '30 seconds',
    '1 minute',
    '5 minutes',
    '15 minutes',
    '30 minutes'
  ];

  if (root.HomeI18n && root.HomeI18n.add)
    root.HomeI18n.add({
      ru: {
        'Screensaver': 'Заставка',
        'Full screen': 'На весь экран',
        'Built-in backgrounds': 'Встроенные фоны',
        'Saved media': 'Общая медиатека',
        'Background quality': 'Качество фона',
        'Video': 'Видео',
        'Enable screensaver': 'Включить заставку',
        'On': 'Вкл.',
        'Off': 'Выкл.',
        'Personal backgrounds appear only on CYTV Home.':
          'Личные фоны показываются только на главном экране CYTV.',
        'Automatic start is off. Turn on the screensaver to edit its settings.':
          'Автозапуск выключен. Включите заставку, чтобы изменить настройки.',
        'Starts on Home after {delay} of inactivity.':
          'На главном экране заставка запускается по таймеру бездействия ({delay}).',
        '{seconds} seconds': '{seconds} сек.',
        'In supported apps, webOS decides when it starts.':
          'В совместимых приложениях время запуска определяет webOS.',
        'Auto-start is off on HDMI.': 'На HDMI автозапуск отключён.',
        'Other apps use the LG screensaver.':
          'В других приложениях работает заставка LG.',
        'Choose an available background to start the screensaver.':
          'Выберите доступный фон, чтобы заставка могла запуститься.',
        'Show clock and date': 'Показывать часы и дату',
        'Use the standard screensaver': 'Выбрать стандартную заставку',
        'Preview screensaver': 'Предпросмотр заставки',
        'Home idle time': 'Задержка на главном экране',
        'Background': 'Фон',
        'Clock only': 'Только часы',
        'Press Back to return here.': 'Нажмите «Назад» на пульте для выхода.',
        'Ambient glow': 'Мягкое свечение',
        'Photo': 'Фото',
        '4K video': 'Видео 4K',
        'Scene': 'Сюжет',
        'My photo': 'Моё фото',
        'My video': 'Моё видео',
        'Add photo': 'Добавить фото',
        'Replace photo': 'Заменить фото',
        'Add video': 'Добавить видео',
        'Replace video': 'Заменить видео',
        'Send a prepared photo or video from Clean Your TV on your computer.':
          'Отправьте подготовленное фото или видео из Clean Your TV на компьютере.',
        'Waiting for upload…': 'Ожидание загрузки…',
        'Cancel import': 'Отменить загрузку',
        'Could not import screensaver media.':
          'Не удалось загрузить фон заставки.',
        'Alpine lake': 'Альпийское озеро',
        'Alpine lake (still)': 'Альпийское озеро (статично)',
        'Ribbon': 'Лента',
        '30 seconds': '30 секунд',
        '30 sec': '30 сек.',
        '1 minute': '1 минута',
        '5 minutes': '5 минут',
        '15 minutes': '15 минут',
        '30 minutes': '30 минут',
        '1 min': '1 мин.',
        '5 min': '5 мин.',
        '15 min': '15 мин.',
        '30 min': '30 мин.',
        'Checking screensaver availability…': 'Проверка доступности заставки…',
        'Screensaver is unavailable on this TV.':
          'Заставка недоступна на этом телевизоре.',
        'Could not save screensaver settings.':
          'Не удалось сохранить настройки заставки.',
        'Opening preview…': 'Открываем предпросмотр…',
        'Screensaver preview is unavailable right now.':
          'Предпросмотр заставки сейчас недоступен.',
        'For a preview, open one app full screen, then reopen Home.':
          'Для предпросмотра откройте одно приложение на весь экран и снова вызовите Home.'
      },
      cs: { 'Preview screensaver': 'Náhled spořiče obrazovky' },
      de: { 'Preview screensaver': 'Bildschirmschoner-Vorschau' },
      es: { 'Preview screensaver': 'Vista previa del protector de pantalla' },
      'pt-BR': { 'Preview screensaver': 'Prévia do protetor de tela' },
      fr: { 'Preview screensaver': 'Aperçu de l’économiseur d’écran' },
      it: { 'Preview screensaver': 'Anteprima salvaschermo' },
      ko: { 'Preview screensaver': '화면 보호기 미리보기' },
      hi: { 'Preview screensaver': 'स्क्रीनसेवर का पूर्वावलोकन' },
      pl: { 'Preview screensaver': 'Podgląd wygaszacza ekranu' },
      ro: { 'Preview screensaver': 'Previzualizare economizor de ecran' },
      'zh-Hans': { 'Preview screensaver': '预览屏幕保护程序' },
      'zh-Hant': { 'Preview screensaver': '預覽螢幕保護程式' }
    });
  function t(value) {
    return root.HomeI18n ? root.HomeI18n.t(value) : value;
  }
  function now() {
    return root.performance.now();
  }
  function rootEdition() {
    return (
      root.ROOT_VERSION || doc.querySelector('script[src="root-settings.js"]')
    );
  }
  function service() {
    return (
      'luna://' +
      (rootEdition()
        ? 'com.cleanyourtv.root.preview.service'
        : 'com.gathin.tvhome.renewal') +
      '/'
    );
  }
  function rpc(method, payload, callback) {
    var deadline = now() + 5000;
    function request() {
      var bridge,
        done = false;
      var timer = root.setTimeout(
        function () {
          finish(null);
        },
        Math.max(0, deadline - now())
      );
      function finish(reply) {
        if (done) return;
        done = true;
        root.clearTimeout(timer);
        if (bridge)
          try {
            bridge.cancel();
          } catch (_) {}
        var channelBusy = !!(
          reply &&
          reply.returnValue === false &&
          reply.errorText === 'Home control busy'
        );
        // BUSY is returned before the Helper channel accepts the request.
        // An unanswered request may already have reached the Helper.
        if (
          channelBusy &&
          (method === 'screensaverStatus' ||
            method === 'screensaverConfigure') &&
          now() + 200 < deadline
        ) {
          root.setTimeout(request, 200);
          return;
        }
        var popupDenied =
          method === 'screensaverActivity' &&
          !rootEdition() &&
          reply &&
          reply.returnValue === false &&
          reply.available === false &&
          reply.reason === 'popup-unavailable';
        callback(
          reply && (reply.returnValue === true || popupDenied) ? reply : null,
          channelBusy
        );
      }
      try {
        bridge = new root.PalmServiceBridge();
        bridge.onservicecallback = function (raw) {
          try {
            if (typeof raw !== 'string' || raw.length > 16384)
              return finish(null);
            finish(JSON.parse(raw));
          } catch (_) {
            finish(null);
          }
        };
        bridge.call(service() + method, JSON.stringify(payload || {}));
      } catch (_) {
        finish(null);
      }
    }
    request();
  }
  function supportedChoice() {
    return (
      state.mode === 'ambient' ||
      state.mode === 'clock' ||
      !!config.background(state.mode, state.assetId) ||
      (config.personal(state.mode, state.assetId) && personal()[state.mode])
    );
  }
  function personal() {
    return root.ScreensaverPersonal ? root.ScreensaverPersonal.state() : {};
  }
  function clearMediaPreview() {
    mediaPreviewEpoch++;
    if (mediaPreview && mediaPreview.url)
      root.URL.revokeObjectURL(mediaPreview.url);
    mediaPreview = null;
    mediaPreviewKey = '';
  }
  function refreshMediaPreview() {
    var key =
      settingsActive && state.assetId === 'personal-' + state.mode
        ? state.assetId
        : '';
    if (key === mediaPreviewKey) return;
    clearMediaPreview();
    if (!key || !root.ScreensaverPersonal || !root.ScreensaverPersonal.preview)
      return;
    mediaPreviewKey = key;
    var epoch = mediaPreviewEpoch;
    root.ScreensaverPersonal.preview(state.mode).then(
      function (value) {
        if (epoch !== mediaPreviewEpoch) {
          if (value) root.URL.revokeObjectURL(value.url);
          return;
        }
        mediaPreview = value;
        renderQuality();
      },
      function () {}
    );
  }
  function wallpaperUhd() {
    var wallpaper =
      root.HomeWallpaper &&
      root.HomeWallpaper.state &&
      root.HomeWallpaper.state();
    return wallpaper && wallpaper.capabilities && wallpaper.capabilities.uhd;
  }
  function renderQuality() {
    if (!qualitySummary) return;
    refreshMediaPreview();
    var asset = config.background(state.mode, state.assetId);
    var media = mediaPreview;
    var personal = state.assetId === 'personal-' + state.mode;
    var url = asset
      ? 'wallpapers/' + asset.id.split('-')[0] + '-preview.jpg'
      : media && media.url;
    var qualities =
      asset && asset.mode === 'video'
        ? asset.file === asset.hdFile
          ? ['1080p']
          : ['4k', '1080p']
        : media
          ? media.qualities
          : [];
    var portrait = qualitySummary.image;
    if (url) {
      if (portrait.getAttribute('src') !== url) portrait.src = url;
    } else portrait.removeAttribute('src');
    portrait.hidden = !url;
    var ambient = state.mode === 'ambient';
    var clockOnly = state.mode === 'clock';
    qualitySummary.frame.hidden = !url && !ambient && !clockOnly;
    qualitySummary.frame.classList.toggle('screensaver-glow', ambient);
    qualitySummary.clock.classList.toggle(
      'screensaver-clock-over-media',
      !!url
    );
    var showClock = clockOnly || state.clockOverlay;
    qualitySummary.clock.hidden = !showClock;
    var time = new Date();
    var locale = root.HomeI18n;
    var timeText =
      locale && locale.formatTime
        ? locale.formatTime(time)
        : ('0' + time.getHours()).slice(-2) +
          ':' +
          ('0' + time.getMinutes()).slice(-2);
    qualitySummary.time.textContent = timeText;
    host.querySelector('#screensaverClockFace').textContent = timeText;
    if (showClock)
      qualitySummary.date.textContent =
        locale && locale.formatDate
          ? locale.formatDate(time)
          : time.toLocaleDateString(doc.documentElement.lang || undefined, {
              weekday: 'long',
              month: 'long',
              day: 'numeric'
            });
    qualitySummary.heading.textContent = t(
      asset
        ? asset.label
        : personal
          ? state.mode === 'video'
            ? 'My video'
            : 'My photo'
          : ambient
            ? 'Ambient glow'
            : 'Clock only'
    );
    if (root.HomeWallpaperPanel) {
      root.HomeWallpaperPanel.renderBadges(
        qualitySummary.badges,
        (asset || personal) && state.mode,
        qualities,
        asset ? 3840 : media && media.width,
        asset ? 2160 : media && media.height
      );
    }
    qualitySummary.controls.hidden = ambient || state.mode === 'clock';
    var uhd = wallpaperUhd();
    qualitySummary.buttons.forEach(function (choice, i) {
      var quality = config.qualities[i];
      choice.disabled =
        !canEdit() ||
        !url ||
        (quality === '4k' && uhd === false) ||
        (quality !== 'auto' &&
          quality !== 'image' &&
          qualities.indexOf(quality) < 0);
      if (quality === 'image')
        choice.textContent =
          state.mode === 'video' && root.HomeWallpaperPanel
            ? root.HomeWallpaperPanel.t('Still frame')
            : root.HomeWallpaperPanel
              ? root.HomeWallpaperPanel.qualityLabel(quality)
              : t('Image');
      choice.setAttribute('aria-pressed', String(state.quality === quality));
    });
  }
  function refreshMedia() {
    if (!root.ScreensaverPersonal) return;
    root.ScreensaverPersonal.start().then(
      function () {
        render();
        if (settingsActive && host && root.HomeWallpaperPanel) {
          ['photo', 'video'].forEach(function (mode) {
            var card = host.querySelector('#screensaverPersonal-' + mode);
            if (personal()[mode])
              root.HomeWallpaperPanel.savedCard(
                card,
                t(mode === 'photo' ? 'My photo' : 'My video'),
                mode
              );
            else root.HomeWallpaperPanel.releaseCard(card);
          });
        }
        tick();
      },
      function () {}
    );
  }
  function releaseMedia() {
    if (inlinePower) {
      inlinePower.stop();
      inlinePower = null;
    }
    if (inlineFrame) {
      inlineFrame.parentNode.removeChild(inlineFrame);
      inlineFrame = null;
      inlineKeys = {};
      inlinePointerOrigin = null;
    }
    var old = activeMedia,
      pending = pendingMedia,
      wallpaper = wallpaperHeld;
    activeMedia = null;
    pendingMedia = null;
    wallpaperHeld = null;
    mediaRelease = mediaRelease
      .catch(function () {})
      .then(function () {
        return pending
          ? pending.then(
              function (lease) {
                return lease ? lease.dispose() : null;
              },
              function () {}
            )
          : null;
      })
      .catch(function () {})
      .then(function () {
        return old ? old.dispose() : null;
      })
      .catch(function () {})
      .then(function () {
        if (!wallpaper) return;
        return Promise.resolve(wallpaper.release)
          .catch(function () {})
          .then(function () {
            wallpaper.owner.resume('screensaver');
          });
      })
      .catch(function () {});
    return mediaRelease;
  }
  function canSuspendWallpaper() {
    return (
      root.HomeWallpaper &&
      typeof root.HomeWallpaper.suspend === 'function' &&
      typeof root.HomeWallpaper.resume === 'function'
    );
  }
  function canEdit() {
    return known && (available || popupUnavailable) && state.enabled;
  }
  function running() {
    return canEdit() && supportedChoice();
  }
  function status(message) {
    if (!host) return;
    var output = host.querySelector('.screensaver-status');
    var translated = t(message);
    if (output.textContent !== translated) output.textContent = translated;
  }
  function automaticStartStatus() {
    if (!state.enabled)
      return t(
        'Automatic start is off. Turn on the screensaver to edit its settings.'
      );
    if (!supportedChoice())
      return t('Choose an available background to start the screensaver.');
    var delayIndex = delays.indexOf(state.idleTimeoutMs);
    var delay =
      delayIndex >= 0
        ? t(delayLabels[delayIndex])
        : t('{seconds} seconds').replace(
            '{seconds}',
            Math.round(state.idleTimeoutMs / 1000)
          );
    var home = t('Starts on Home after {delay} of inactivity.').replace(
      '{delay}',
      delay
    );
    if (popupUnavailable && !available)
      return home + ' ' + t('Other apps use the LG screensaver.');
    if (config.personal(state.mode, state.assetId))
      return home + ' ' + t('Personal backgrounds appear only on CYTV Home.');
    return (
      home +
      ' ' +
      t('In supported apps, webOS decides when it starts.') +
      (rootEdition() ? ' ' + t('Auto-start is off on HDMI.') : '')
    );
  }
  function renderPreviewHint() {
    if (!host) return;
    var hint = host.querySelector('#screensaverPreviewHint');
    hint.hidden = !running();
    hint.textContent = t(
      previewBlocked
        ? 'For a preview, open one app full screen, then reopen Home.'
        : rootEdition() && handoff && handoff.preview
          ? 'Opening preview…'
          : 'Press Back to return here.'
    );
    return hint;
  }
  function render() {
    if (!host) return;
    var focused = doc.activeElement;
    var enabled = host.querySelector('#screensaverEnabled');
    var editable = canEdit();
    var startHelper = host.querySelector('#screensaverStartHelper');
    var retry = host.querySelector('#screensaverStatusRetry');
    startHelper.hidden =
      rootEdition() ||
      available ||
      !(
        helperStopped === true ||
        (statusUnconfirmed && helperStopped === null)
      );
    startHelper.disabled = startHelper.hidden || helperStarting;
    retry.hidden =
      rootEdition() ||
      !statusUnconfirmed ||
      available ||
      helperStopped ||
      helperStarting;
    retry.disabled = retry.hidden;
    retry.parentNode.hidden = startHelper.hidden && retry.hidden;
    enabled.hidden = !known || statusUnconfirmed;
    enabled.disabled = enabled.hidden || !(available || popupUnavailable);
    enabled.setAttribute('aria-checked', String(state.enabled));
    enabled.textContent =
      t('Screensaver') + ': ' + t(state.enabled ? 'On' : 'Off');
    if (!editable && receiverSignal) stopReceiver();
    var libraryControls = host.querySelectorAll(
      '[data-background-tab],[data-background-upload],#screensaverReceiverCancel'
    );
    for (var b = 0; b < libraryControls.length; b++)
      libraryControls[b].disabled = !editable;
    var overlay = host.querySelector('#screensaverClockOverlay');
    overlay.hidden = state.mode === 'clock';
    overlay.disabled = !editable || overlay.hidden;
    overlay.setAttribute('aria-checked', String(state.clockOverlay));
    var defaults = host.querySelector('#screensaverLocal');
    defaults.hidden = supportedChoice();
    defaults.disabled = !editable;
    var formats = host.querySelector('.background-formats');
    formats.hidden = !config.background(state.mode, state.assetId);
    var modes = formats.querySelectorAll('[data-background-mode]');
    for (var j = 0; j < modes.length; j++) {
      modes[j].setAttribute(
        'aria-pressed',
        String(modes[j].getAttribute('data-background-mode') === state.mode)
      );
      modes[j].disabled = !editable;
    }
    var scenes = host.querySelectorAll('[data-background-scene]');
    for (var k = 0; k < scenes.length; k++) {
      scenes[k].disabled = !editable;
      scenes[k].setAttribute(
        'aria-pressed',
        String(
          scenes[k].getAttribute('data-background-scene') ===
            state.assetId.split('-')[0]
        )
      );
    }
    host.querySelector('#screensaverAmbientCard').disabled = !editable;
    host
      .querySelector('#screensaverAmbientCard')
      .setAttribute('aria-pressed', String(state.mode === 'ambient'));
    var clockCard = host.querySelector('#screensaverClockCard');
    clockCard.disabled = !editable;
    clockCard.setAttribute('aria-pressed', String(state.mode === 'clock'));
    host.querySelector('#screensaverSavedEmpty').hidden = !!(
      personal().photo || personal().video
    );
    ['photo', 'video'].forEach(function (mode) {
      var choice = host.querySelector('#screensaverPersonal-' + mode);
      choice.hidden = !personal()[mode];
      choice.disabled = !editable;
      choice.setAttribute(
        'aria-pressed',
        String(state.assetId === 'personal-' + mode)
      );
      var add = host.querySelector('#screensaverImport-' + mode);
      add.textContent = t((personal()[mode] ? 'Replace ' : 'Add ') + mode);
      add.disabled =
        !editable || !root.ScreensaverPersonal || !root.ThemeReceiver;
    });
    var choices = host.querySelectorAll('[data-screensaver-delay]');
    for (var i = 0; i < choices.length; i++) {
      choices[i].setAttribute(
        'aria-pressed',
        String(state.idleTimeoutMs === delays[i])
      );
      choices[i].disabled = !editable;
    }
    renderQuality();
    var preview = host.querySelector('#screensaverPreview');
    preview.disabled = busy || !running() || previewBlocked;
    var hint = renderPreviewHint();
    host.setAttribute('aria-busy', String(busy));
    status(
      !known
        ? 'Checking screensaver availability…'
        : !available
          ? helperStarting
            ? 'Starting Helper…'
            : helperLaunchFailed
              ? 'Could not start Home Helper.'
              : helperStopped
                ? root.CYTVProductGeneration === 2
                  ? 'Home control is paused.'
                  : 'Home Helper is stopped.'
                : statusUnconfirmed && !rootEdition()
                  ? 'Could not check screensaver availability.'
                  : popupUnavailable
                    ? automaticStartStatus()
                    : previewBlocked && state.enabled
                      ? hint.textContent
                      : 'Screensaver is unavailable on this TV.'
          : automaticStartStatus()
    );
    if (
      settingsActive &&
      host.contains(focused) &&
      (focused.disabled || focused.hidden)
    ) {
      if (clearGalleryFocus) clearGalleryFocus();
      if (focused === preview && previewBlocked)
        (hint.hidden
          ? host.querySelector('.screensaver-status')
          : hint
        ).focus();
      else if (!enabled.disabled) enabled.focus();
      else if (!startHelper.hidden && !startHelper.disabled)
        startHelper.focus();
      else if (!retry.hidden) retry.focus();
      else host.querySelector('.screensaver-status').focus();
    }
  }
  function accepted(reply) {
    if (
      !reply ||
      typeof reply.available !== 'boolean' ||
      !reply.state ||
      typeof reply.state !== 'object' ||
      Array.isArray(reply.state)
    )
      return false;
    state = config.normalize(reply.state);
    known = true;
    available = reply.available;
    previewBlocked = !!rootEdition() && reply.previewBlocked === 'foreground';
    popupUnavailable =
      !rootEdition() &&
      ((!available && reply.reason === 'popup-unavailable') ||
        (root.CYTVTwoPackage && available));
    return true;
  }
  function retryStatus(recheck) {
    if (
      (!rootEdition() && !helperStarting) ||
      !settingsActive ||
      statusRetry !== null ||
      statusRetries >= 3 ||
      doc.hidden ||
      !visible(host)
    )
      return;
    statusRetries++;
    statusRetry = root.setTimeout(function () {
      statusRetry = null;
      if (
        settingsActive &&
        (recheck || !available) &&
        !doc.hidden &&
        visible(host)
      )
        refresh();
    }, 1000);
  }
  function refresh() {
    if (busy || statusPending) return;
    var epoch = ++requestEpoch;
    statusPending = true;
    rpc('screensaverStatus', {}, function (reply, channelBusy) {
      statusPending = false;
      if (epoch !== requestEpoch) return;
      var confirmed = accepted(reply);
      if (!confirmed && channelBusy && known && !helperStarting) return;
      statusUnconfirmed = !confirmed;
      if (statusUnconfirmed) {
        known = true;
        previewBlocked = false;
        available = popupUnavailable = false;
      }
      if (available) {
        statusRetries = 0;
        helperStarting = helperStopped = helperLaunchFailed = false;
      } else {
        retryStatus();
        if (helperStarting && statusRetry === null) helperStarting = false;
        if (
          !rootEdition() &&
          !helperStarting &&
          settingsActive &&
          root.HomeHelper
        ) {
          root.HomeHelper.checkStopped(function (stopped) {
            if (epoch !== requestEpoch || !settingsActive) return;
            helperStopped = stopped;
            render();
          });
        }
      }
      render();
      tick();
      syncClock();
    });
  }
  function clockPresentation() {
    var locale = root.HomeI18n;
    return clockPreferencesReady && locale && locale.clockPresentation
      ? locale.clockPresentation()
      : null;
  }
  function syncClock() {
    var clock = clockPresentation();
    if (!clock || !known || !available) return;
    // Configuring the clock would stop a preview or idle activation in progress.
    if (busy || handoff || statusPending) {
      clockSyncQueued = true;
      return;
    }
    clockSyncQueued = false;
    if (
      state.clock &&
      state.clock.locale === clock.locale &&
      state.clock.hour12 === clock.hour12
    )
      return;
    configure({}, true);
  }
  function configure(changes, clockSync) {
    if (
      busy ||
      !known ||
      !(available || popupUnavailable) ||
      (!clockSync && !canEdit() && typeof changes.enabled !== 'boolean')
    )
      return;
    var desired = config.normalize(state);
    Object.keys(changes).forEach(function (key) {
      desired[key] = changes[key];
    });
    desired = config.normalize(desired);
    var clock = clockPresentation();
    if (clock) desired.clock = clock;
    var epoch = ++requestEpoch;
    busy = true;
    render();
    rpc('screensaverConfigure', desired, function (reply) {
      if (epoch !== requestEpoch) return;
      busy = false;
      var ok = accepted(reply);
      handoff = null;
      actionPending = null;
      render();
      if (!ok && !clockSync) status('Could not save screensaver settings.');
      if (!ok || !available) retryStatus(true);
      contextActive = false;
      releaseMedia();
      if (idle) idle.destroy();
      idle = null;
      tick();
    });
  }
  function visible(element) {
    return !!element && element.getClientRects().length > 0;
  }
  function localContext(allowSettings) {
    if (
      !started ||
      doc.hidden ||
      !localFocused ||
      !doc.hasFocus() ||
      doc.body.classList.contains('editing')
    )
      return false;
    var dialogs = doc.querySelectorAll('[role="dialog"],[role="alertdialog"]');
    for (var i = 0; i < dialogs.length; i++) {
      if (!visible(dialogs[i])) continue;
      if (
        allowSettings &&
        (dialogs[i].id === 'renewalPanel' ||
          dialogs[i].classList.contains('root-settings'))
      )
        continue;
      return false;
    }
    var previews = doc.querySelectorAll('.ctv-input-preview,.input-preview');
    for (var j = 0; j < previews.length; j++)
      if (visible(previews[j])) return false;
    // Do not infer paused playback from Home's foreground ID. Until an owned
    // media adapter explicitly grants eligibility, any playing video blocks it.
    var media = doc.querySelectorAll('video,audio');
    for (var k = 0; k < media.length; k++)
      if (
        !media[k].paused &&
        !media[k].ended &&
        !(media[k].id === 'ctvWallpaperVideo' && canSuspendWallpaper())
      )
        return false;
    return true;
  }
  function stopLocal() {
    contextActive = false;
    root.clearTimeout(activityTimer);
    activityTimer = null;
    root.clearTimeout(pendingOffer);
    pendingOffer = null;
    activityAcknowledged = null;
    if (stopped || handoff || !known || !state.enabled) return;
    stopped = true;
    releaseMedia();
    if (state.scope !== 'global') rpc('screensaverStop', {}, function () {});
  }
  function activity() {
    if (!running() || !localContext(false) || handoff) return;
    stopped = false;
    activityAcknowledged = null;
    root.clearTimeout(pendingOffer);
    pendingOffer = null;
    if (popupUnavailable) return;
    if (activityTimer !== null || activityBusy) return;
    activityTimer = root.setTimeout(function () {
      activityTimer = null;
      if (!idle || !running() || !localContext(false) || handoff) return;
      var current = idle,
        epoch = current.status().epoch,
        statusEpoch = requestEpoch;
      function send(retried) {
        activityTimer = null;
        if (!idle || !running() || !localContext(false) || handoff) return;
        if (idle !== current || current.status().epoch !== epoch)
          return activity();
        activityBusy = true;
        rpc('screensaverActivity', {}, function (reply) {
          activityBusy = false;
          if (!idle || !running() || !localContext(false) || handoff) return;
          // A settings refresh can replace the watcher while its RPC is busy.
          if (idle !== current || current.status().epoch !== epoch)
            return activity();
          if (!reply) {
            // Re-arming only postpones idle. Leave time for the previous
            // popup's two-second close deadline within this input epoch.
            if (rootEdition() && !retried)
              activityTimer = root.setTimeout(function () {
                send(true);
              }, 2200);
            return;
          }
          if (reply.returnValue === true) {
            activityAcknowledged = now();
            return;
          }
          if (statusEpoch !== requestEpoch || !accepted(reply)) return;
          statusUnconfirmed = false;
          render();
          tick();
        });
      }
      send(false);
    }, 100);
  }
  function becameIdle(event) {
    if (!idle || (!popupUnavailable && activityAcknowledged === null)) return;
    var current = idle;
    // The service measures idle from receipt. Start only after a complete
    // interval since its last acknowledgement, including transport latency.
    var wait = popupUnavailable
      ? 0
      : Math.max(0, activityAcknowledged + state.idleTimeoutMs - now()) + 20;
    pendingOffer = root.setTimeout(function () {
      pendingOffer = null;
      if (idle === current && current.status().epoch === event.epoch)
        offer(false);
    }, wait);
  }
  function activationSettings() {
    var settings = Object.assign({}, state);
    delete settings.clock;
    return JSON.stringify(settings);
  }
  // The inline renderer has no popup owner. Use Home's own public tvpower
  // subscription for exactly the lifetime of the visible, responsive frame.
  function watchInlinePower(frame) {
    var uri = 'luna://com.webos.service.tvpower/power/';
    var name = 'com.gathin.tvhome.inline';
    var subscription = null;
    var response = null;
    var deadline, responseTimer;
    var lastPaint,
      retryAt = 0;
    function cancel(bridge) {
      try {
        if (bridge) bridge.cancel();
      } catch (_) {}
    }
    function stop() {
      var oldSubscription = subscription,
        oldResponse = response;
      subscription = response = null;
      root.clearTimeout(deadline);
      root.clearTimeout(responseTimer);
      cancel(oldSubscription);
      cancel(oldResponse);
    }
    function pulse() {
      lastPaint = now();
      root.clearTimeout(deadline);
      deadline = root.setTimeout(stop, 3000);
      if (subscription || lastPaint < retryAt) return;
      retryAt = lastPaint + 5000;
      try {
        var bridge = new root.PalmServiceBridge();
        subscription = bridge;
        bridge.onservicecallback = function (raw) {
          if (bridge !== subscription) return;
          try {
            var request = JSON.parse(raw);
            if (request.returnValue !== true) return stop();
            if (request.timestamp === undefined) return;
            if (
              (typeof request.timestamp !== 'string' &&
                !Number.isSafeInteger(request.timestamp)) ||
              !/^[0-9]{1,32}$/.test(String(request.timestamp)) ||
              response
            )
              return stop();
            var elapsed = now() - lastPaint;
            var defer =
              request.state === 'Active' &&
              inlineFrame === frame &&
              !doc.hidden &&
              localFocused &&
              doc.hasFocus() &&
              visible(frame) &&
              elapsed >= 0 &&
              elapsed < 3000;
            var reply = new root.PalmServiceBridge();
            response = reply;
            responseTimer = root.setTimeout(stop, 1000);
            reply.onservicecallback = function (rawReply) {
              if (response !== reply) return;
              try {
                if (JSON.parse(rawReply).returnValue !== true) return stop();
              } catch (_) {
                return stop();
              }
              response = null;
              root.clearTimeout(responseTimer);
              cancel(reply);
            };
            reply.call(
              uri + 'responseScreenSaverRequest',
              JSON.stringify({
                clientName: name,
                timestamp: request.timestamp,
                ack: !defer
              })
            );
          } catch (_) {
            stop();
          }
        };
        bridge.call(
          uri + 'registerScreenSaverRequest',
          JSON.stringify({ clientName: name, subscribe: true })
        );
      } catch (_) {
        stop();
      }
    }
    return { pulse: pulse, stop: stop };
  }
  function restorePreviewFocus() {
    if (!previewFocusPending || !localFocused || doc.hidden || !doc.hasFocus())
      return;
    previewFocusPending = false;
    var preview =
      settingsActive && host && host.querySelector('#screensaverPreview');
    if (visible(preview) && !preview.disabled) preview.focus();
  }
  function dismissInline(returnFocus) {
    if (!inlineFrame) return;
    if (returnFocus === true && handoff && handoff.preview)
      previewFocusPending = true;
    handoff = actionPending = null;
    root.clearTimeout(handoffTimer);
    releaseMedia();
    contextActive = false;
    if (idle) idle.refresh();
    restorePreviewFocus();
  }
  function openInline(content, canMount, failed) {
    function mount(assets) {
      if (!canMount()) return failed();
      content.assets = assets;
      var frame = doc.createElement('iframe');
      frame.className = 'screensaver-inline';
      frame.tabIndex = -1;
      frame.setAttribute('aria-hidden', 'true');
      frame.onload = function () {
        if (inlineFrame === frame)
          frame.contentWindow.postMessage(
            { type: 'cytv-screensaver-start', content: content },
            '*'
          );
      };
      frame.src = 'screensaver-companion/files/index.html#cytv-inline';
      inlinePointerOrigin = lastPointer;
      inlineFrame = frame;
      doc.body.appendChild(frame);
    }
    var background = config.background(content.mode, content.assetId);
    if (!background) return mount({});
    var request = new root.XMLHttpRequest();
    request.open('GET', 'screensaver-companion/manifest.json', true);
    request.timeout = 3000;
    request.onerror = request.ontimeout = failed;
    request.onload = function () {
      var assets = {};
      try {
        var files = JSON.parse(request.responseText).files;
        [background.file, background.hdFile].forEach(function (key) {
          if (!key) return;
          var prefix = 'usr/palm/applications/com.gathin.tvhome/';
          var path = files[key];
          if (typeof path !== 'string' || path.indexOf(prefix) !== 0)
            throw Error('Missing screensaver asset');
          path = path.slice(prefix.length);
          if (
            !/^(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_.-]+$/.test(path) ||
            path === '.' ||
            path === '..'
          )
            throw Error('Invalid screensaver asset path');
          assets[key] = '../../' + path;
        });
      } catch (_) {
        return failed();
      }
      mount(assets);
    };
    try {
      request.send();
    } catch (_) {
      failed();
    }
  }
  function offer(preview) {
    if (actionPending || handoff || !running() || !localContext(preview))
      return;
    var attempt = {
        config: activationSettings(),
        preparing: true,
        preview: preview,
        idleEpoch: !preview && idle ? idle.status().epoch : null
      },
      selected = state.mode;
    var previewEpoch = requestEpoch;
    handoff = attempt;
    actionPending = attempt;
    if (preview && rootEdition()) renderPreviewHint();
    function current() {
      return handoff === attempt;
    }
    function failed() {
      if (!current()) return;
      handoff = null;
      actionPending = null;
      root.clearTimeout(handoffTimer);
      releaseMedia();
      if (preview) {
        if (rootEdition()) renderPreviewHint();
        status('Screensaver preview is unavailable right now.');
      }
    }
    function expired() {
      if (!current() || !localContext(preview)) return;
      failed();
      stopped = true;
      if (!popupUnavailable) rpc('screensaverStop', {}, function () {});
    }
    root.clearTimeout(handoffTimer);
    handoffTimer = root.setTimeout(expired, 120000);
    var prepare = mediaRelease
      .then(function () {
        if (!current()) throw Error('Cancelled');
        if (!canSuspendWallpaper()) return;
        wallpaperHeld = { owner: root.HomeWallpaper, release: null };
        wallpaperHeld.release = root.HomeWallpaper.suspend('screensaver');
        return wallpaperHeld.release;
      })
      .then(function () {
        if (!current()) throw Error('Cancelled');
        return state.assetId === 'personal-' + selected
          ? root.ScreensaverPersonal.prepare(
              selected,
              function () {
                return !current();
              },
              state.quality,
              wallpaperUhd()
            )
          : null;
      });
    pendingMedia = prepare;
    prepare.then(
      function (lease) {
        if (pendingMedia === prepare) pendingMedia = null;
        if (
          !current() ||
          !running() ||
          !localContext(preview) ||
          attempt.config !== activationSettings()
        ) {
          if (lease) lease.dispose();
          failed();
          return;
        }
        activeMedia = lease;
        root.clearTimeout(handoffTimer);
        if (popupUnavailable) {
          // Allow the manifest read and both supported video render attempts.
          handoffTimer = root.setTimeout(failed, 22000);
          var content = config.normalize(state);
          var clock = clockPresentation();
          if (clock) content.clock = clock;
          if (lease) {
            content.mode = /\.mp4$/.test(lease.mediaUrl) ? 'video' : 'photo';
            content.cacheUrl = lease.mediaUrl;
          } else if (content.mode === 'video' && content.quality === 'image') {
            content.mode = 'photo';
            content.assetId = content.assetId.replace(/-video$/, '-photo');
          }
          openInline(
            content,
            function () {
              if (
                !current() ||
                !running() ||
                !popupUnavailable ||
                !localContext(preview) ||
                attempt.config !== activationSettings()
              )
                return false;
              attempt.preparing = false;
              return true;
            },
            failed
          );
          return;
        }
        attempt.preparing = false;
        handoffTimer = root.setTimeout(expired, 10000);
        rpc(
          preview ? 'screensaverPreview' : 'screensaverEligible',
          lease ? { mediaUrl: lease.mediaUrl } : {},
          function (reply) {
            if (!current()) return;
            actionPending = null;
            if (!reply || reply.started !== true) {
              failed();
              if (
                preview &&
                rootEdition() &&
                reply &&
                reply.previewBlocked === 'foreground' &&
                previewEpoch === requestEpoch &&
                !busy
              ) {
                // Discard any older status still in flight. A fresh focus or
                // Settings entry reads the surface again without replaying OK.
                requestEpoch++;
                previewBlocked = true;
                render();
                return;
              }
              if (
                !rootEdition() &&
                reply &&
                reply.reason === 'popup-unavailable' &&
                accepted(reply)
              ) {
                statusUnconfirmed = false;
                render();
                if (
                  attempt.idleEpoch !== null &&
                  idle &&
                  idle.status().epoch === attempt.idleEpoch &&
                  attempt.config === activationSettings()
                )
                  offer(false);
              }
            }
          }
        );
      },
      function () {
        if (pendingMedia === prepare) pendingMedia = null;
        failed();
      }
    );
  }
  function tick() {
    if (!started) return;
    if (clockSyncQueued && !busy && !handoff) syncClock();
    if (receiverSignal && (!settingsActive || !visible(host))) stopReceiver();
    if (!root.CYTVScreensaverIdle) return;
    if (!running()) {
      if (idle) idle.destroy();
      idle = null;
      return stopLocal();
    }
    if (!idle || idleDelay !== state.idleTimeoutMs) {
      if (idle) idle.destroy();
      idleDelay = state.idleTimeoutMs;
      idle = root.CYTVScreensaverIdle({
        window: root,
        document: doc,
        idleMs: idleDelay,
        isEligible: function () {
          return running() && !handoff && localContext(false);
        },
        onActivity: activity,
        onInput: function () {
          if (
            !handoff ||
            !handoff.preparing ||
            handoff.preview ||
            !localContext(false)
          )
            return;
          handoff = null;
          actionPending = null;
          root.clearTimeout(handoffTimer);
          releaseMedia();
        },
        onIdle: becameIdle
      });
      idle.enable();
    }
    if (!localContext(false)) {
      if (contextActive) idle.refresh();
      return stopLocal();
    }
    if (handoff) return;
    if (!contextActive) {
      contextActive = true;
      idle.refresh();
    }
  }
  function focus() {
    localFocused = true;
    if (handoff && handoff.preview && !handoff.preparing && !inlineFrame)
      previewFocusPending = true;
    releaseMedia();
    handoff = null;
    actionPending = null;
    root.clearTimeout(handoffTimer);
    contextActive = false;
    if (idle) idle.refresh();
    if (rootEdition()) renderPreviewHint();
    restorePreviewFocus();
    refresh();
  }
  function cancelPreparing() {
    if (!handoff || !handoff.preparing) return;
    handoff = null;
    actionPending = null;
    root.clearTimeout(handoffTimer);
    releaseMedia();
  }
  function start() {
    if (started) return;
    started = true;
    function inlineReply(event) {
      if (!inlineFrame || event.source !== inlineFrame.contentWindow) return;
      if (event.data === 'cytv-screensaver-rendered') {
        root.clearTimeout(handoffTimer);
        actionPending = null;
        inlineFrame.classList.add('visible');
        if (!inlinePower) inlinePower = watchInlinePower(inlineFrame);
        inlinePower.pulse();
      } else if (event.data === 'cytv-screensaver-alive' && inlinePower) {
        inlinePower.pulse();
      } else if (event.data === 'cytv-screensaver-closed') dismissInline();
    }
    function inlineKey(event) {
      if (!inlineFrame) return;
      var code = event.keyCode;
      var navigation =
        code === 8 ||
        code === 13 ||
        code === 27 ||
        code === 461 ||
        (code >= 37 && code <= 40) ||
        (code >= 48 && code <= 57) ||
        (code >= 403 && code <= 406);
      if (navigation) {
        event.preventDefault();
        event.stopImmediatePropagation();
        if (event.type === 'keydown') {
          if (!event.repeat) inlineKeys[code] = true;
          return;
        }
        // Settings activates Preview on OK-down, before the frame exists.
        if (!inlineKeys[code]) return;
      }
      dismissInline(navigation);
    }
    function inlinePointer(event) {
      var move = event.type === 'pointermove' || event.type === 'mousemove';
      var point = { x: event.clientX, y: event.clientY };
      if (!inlineFrame) {
        if (move || (event.type === 'click' && event.detail > 0))
          lastPointer = point;
        return;
      }
      event.preventDefault();
      event.stopImmediatePropagation();
      if (move) {
        // Magic Remote still sends small pointer shifts after a click.
        if (!inlinePointerOrigin) inlinePointerOrigin = point;
        var dx = point.x - inlinePointerOrigin.x;
        var dy = point.y - inlinePointerOrigin.y;
        if (dx * dx + dy * dy < 12 * 12) return;
        lastPointer = point;
      }
      // Hold the overlay through a press so its click cannot select a tile.
      if (event.type !== 'pointerdown' && event.type !== 'mousedown')
        dismissInline();
    }
    var pointerEvents = [
      'click',
      'pointerdown',
      'pointermove',
      'mousedown',
      'mousemove',
      'touchstart',
      'wheel'
    ];
    root.addEventListener('message', inlineReply);
    // Capture outside the document so settings cannot handle a dismissal key.
    root.addEventListener('keydown', inlineKey, true);
    root.addEventListener('keyup', inlineKey, true);
    doc.addEventListener('webOSRelaunch', dismissInline);
    pointerEvents.forEach(function (type) {
      doc.addEventListener(type, inlinePointer, {
        capture: true,
        passive: false
      });
    });
    root.addEventListener('blur', function () {
      localFocused = false;
      dismissInline();
      stopReceiver();
      cancelPreparing();
      stopLocal();
    });
    root.addEventListener('focus', focus);
    doc.addEventListener('visibilitychange', function () {
      if (doc.hidden) {
        dismissInline();
        stopReceiver();
        cancelPreparing();
        stopLocal();
      } else focus();
    });
    root.addEventListener('pagehide', function () {
      root.removeEventListener('message', inlineReply);
      root.removeEventListener('keydown', inlineKey, true);
      root.removeEventListener('keyup', inlineKey, true);
      doc.removeEventListener('webOSRelaunch', dismissInline);
      pointerEvents.forEach(function (type) {
        doc.removeEventListener(type, inlinePointer, true);
      });
      handoff = null;
      previewFocusPending = false;
      clearMediaPreview();
      stopReceiver();
      releaseMedia();
      stopLocal();
      root.clearInterval(observer);
      root.clearTimeout(handoffTimer);
      if (idle) idle.destroy();
      idle = null;
      started = false;
    });
    observer = root.setInterval(tick, 1000);
    var locale = root.HomeI18n;
    function preferencesReady() {
      clockPreferencesReady = true;
      syncClock();
    }
    if (locale && locale.ready) locale.ready(preferencesReady);
    else preferencesReady();
    doc.addEventListener('home-helper-start-requested', function () {
      if (rootEdition() || !settingsActive) return;
      helperStarting = true;
      helperLaunchFailed = false;
      statusRetries = 0;
      refresh();
    });
    doc.addEventListener('home-clock-format-change', function () {
      renderQuality();
      syncClock();
    });
    doc.addEventListener('home-wallpaper-change', refreshMedia);
    doc.addEventListener('home-screensaver-media-change', function () {
      clearMediaPreview();
      refreshMedia();
    });
    refreshMedia();
    refresh();
  }
  function stopReceiver() {
    receiverEpoch++;
    root.clearTimeout(receiverTimer);
    receiverTimer = null;
    if (receiverSignal) receiverSignal.cancelled = true;
    receiverSignal = null;
    var old = receiver;
    receiver = null;
    if (old) root.ThemeReceiver.stop(old.sessionId);
    if (host) {
      host.querySelector('#screensaverReceiver').hidden = true;
      host.querySelector('#screensaverReceiverPin').textContent = '';
      host.querySelector('#screensaverReceiverAddress').textContent = '';
    }
  }
  function receive(mode) {
    if (
      !canEdit() ||
      !settingsActive ||
      !root.ScreensaverPersonal ||
      !root.ThemeReceiver
    )
      return;
    stopReceiver();
    var epoch = receiverEpoch,
      signal = { cancelled: false };
    receiverSignal = signal;
    status('Waiting for upload…');
    function live() {
      return (
        canEdit() &&
        settingsActive &&
        visible(host) &&
        !doc.hidden &&
        !signal.cancelled &&
        epoch === receiverEpoch
      );
    }
    function fail(error) {
      if (!live()) return;
      stopReceiver();
      status(
        error && error.code === 'storage-full'
          ? error.message
          : 'Could not import screensaver media.'
      );
    }
    function poll() {
      if (!live() || !receiver) return;
      if (Date.now() >= receiver.expiresAt) return fail();
      root.ThemeReceiver.status(receiver.sessionId, signal)
        .then(function (reply) {
          if (!live()) return;
          if (reply.state !== 'received') {
            receiverTimer = root.setTimeout(poll, 500);
            return;
          }
          return root.ThemeReceiver.read(receiver.sessionId, reply.size, signal)
            .then(function (envelope) {
              if (!live()) throw Error('Cancelled');
              return root.ScreensaverPersonal.receive(
                mode,
                envelope,
                function () {
                  return !live();
                }
              );
            })
            .then(function () {
              if (!live()) return;
              stopReceiver();
              if (selectGallery) selectGallery(1);
              configure({
                mode: mode,
                assetId: 'personal-' + mode
              });
              render();
            });
        })
        .catch(fail);
    }
    root.ThemeReceiver.start(signal, 'wallpaper').then(function (session) {
      if (!live()) {
        root.ThemeReceiver.stop(session.sessionId);
        return;
      }
      receiver = session;
      host.querySelector('#screensaverReceiver').hidden = false;
      host.querySelector('#screensaverReceiverPin').textContent =
        'PIN: ' + session.pin;
      host.querySelector('#screensaverReceiverAddress').textContent =
        session.addresses.join(' · ');
      poll();
    }, fail);
  }
  function button(parent, id, label) {
    var value = doc.createElement('button');
    value.type = 'button';
    value.id = id;
    value.textContent = t(label);
    parent.appendChild(value);
    return value;
  }
  function mountSettings(panel, card, groups) {
    host = doc.createElement('div');
    host.className = 'screensaver-settings';
    var panelUi = root.HomeWallpaperPanel;
    var header = doc.createElement('div');
    header.className = 'screensaver-header';
    host.appendChild(header);
    var toggle = button(header, 'screensaverEnabled', 'Enable screensaver');
    toggle.setAttribute('role', 'switch');
    toggle.setAttribute('aria-label', t('Screensaver'));
    toggle.onclick = function () {
      configure({ enabled: !state.enabled });
    };
    var overlay = button(
      header,
      'screensaverClockOverlay',
      'Show clock and date'
    );
    overlay.setAttribute('role', 'switch');
    overlay.onclick = function () {
      configure({ clockOverlay: !state.clockOverlay });
    };

    var fallback = button(
      header,
      'screensaverLocal',
      'Use the standard screensaver'
    );
    fallback.onclick = function () {
      configure({ mode: 'ambient', assetId: '' });
    };

    var output = doc.createElement('p');
    output.id = 'screensaverStatus';
    output.className = 'screensaver-status';
    output.setAttribute('role', 'status');
    output.tabIndex = -1;
    toggle.setAttribute('aria-describedby', output.id);
    host.appendChild(output);
    var recovery = doc.createElement('div');
    recovery.className = 'renewal-actions';
    recovery.hidden = true;
    host.appendChild(recovery);
    var startHelper = button(
      recovery,
      'screensaverStartHelper',
      root.CYTVProductGeneration === 2 ? 'Resume Home control' : 'Start Helper'
    );
    startHelper.onclick = function () {
      root.HomeHelper.confirmStart(
        function () {
          if (!settingsActive || helperStarting) return false;
          helperStarting = true;
          helperLaunchFailed = false;
          render();
        },
        function (accepted) {
          if (accepted) return;
          helperStarting = false;
          helperLaunchFailed = true;
          render();
        }
      );
    };
    var retry = button(recovery, 'screensaverStatusRetry', 'Try again');
    retry.onclick = refresh;

    var layout = panelUi.backgroundLayout(host);
    var options = doc.createElement('div');
    options.className = 'screensaver-options';

    var summary = doc.createElement('div');
    summary.className = 'wallpaper-summary';
    var frame = doc.createElement('div');
    frame.className = 'wallpaper-preview-image screensaver-preview-frame';
    summary.appendChild(frame);
    var picture = doc.createElement('img');
    picture.className = 'wallpaper-preview-image screensaver-preview-photo';
    picture.alt = '';
    picture.hidden = true;
    frame.appendChild(picture);
    var clock = doc.createElement('div');
    clock.className = 'screensaver-clock-preview';
    clock.hidden = true;
    var time = doc.createElement('span');
    var date = doc.createElement('span');
    date.className = 'screensaver-preview-date';
    clock.appendChild(time);
    clock.appendChild(date);
    frame.appendChild(clock);
    var info = doc.createElement('div');
    info.className = 'wallpaper-info';
    var heading = doc.createElement('h4');
    var badges = doc.createElement('div');
    badges.className = 'wallpaper-media-badges';
    info.appendChild(heading);
    info.appendChild(badges);
    summary.appendChild(info);
    layout.left.appendChild(summary);
    var qualityControls = doc.createElement('div');
    qualityControls.className = 'wallpaper-quality';
    qualityControls.setAttribute('role', 'group');
    qualityControls.setAttribute('aria-label', t('Background quality'));
    var qualityLabels = ['Auto', '4K', '1080p', 'Image'];
    qualitySummary = {
      frame: frame,
      image: picture,
      clock: clock,
      time: time,
      date: date,
      heading: heading,
      badges: badges,
      controls: qualityControls,
      buttons: config.qualities.map(function (quality, i) {
        var item = button(
          qualityControls,
          'screensaverQuality-' + quality,
          qualityLabels[i]
        );
        if (root.HomeWallpaperPanel)
          item.textContent = root.HomeWallpaperPanel.qualityLabel(quality);
        item.onclick = function () {
          if (state.quality !== quality) configure({ quality: quality });
        };
        return item;
      })
    };
    layout.left.appendChild(qualityControls);

    var formats = doc.createElement('div');
    formats.className = 'background-formats wallpaper-quality';
    formats.setAttribute('role', 'group');
    formats.setAttribute('aria-label', t('Background'));
    [
      ['photo', 'Photo'],
      ['video', 'Video']
    ].forEach(function (format) {
      var mode = format[0];
      var choice = button(formats, 'screensaverBackground-' + mode, format[1]);
      choice.setAttribute('data-background-mode', mode);
      choice.onclick = function () {
        var next = config.background(
          mode,
          state.assetId.split('-')[0] + '-' + mode
        );
        if (next) configure({ mode: mode, assetId: next.id });
      };
    });
    layout.left.insertBefore(formats, qualityControls);
    var builtinPane = doc.createElement('div');
    var saved = doc.createElement('div');
    saved.id = 'screensaverSaved';
    selectGallery = panelUi.libraryTabs(layout.right, builtinPane, saved);
    var scenes = doc.createElement('div');
    scenes.id = 'screensaverScenes';
    scenes.className = 'wallpaper-media-gallery';
    scenes.setAttribute('role', 'group');
    scenes.setAttribute('aria-label', t('Built-in backgrounds'));
    var ambientCard = button(scenes, 'screensaverAmbientCard', 'Ambient glow');
    panelUi.mediaCard(ambientCard, t('Ambient glow'), '');
    var glow = doc.createElement('span');
    glow.setAttribute('aria-hidden', 'true');
    glow.className = 'screensaver-glow-thumbnail screensaver-glow';
    ambientCard.insertBefore(glow, ambientCard.firstChild);
    ambientCard.onclick = function () {
      configure({ mode: 'ambient', assetId: '' });
    };
    var clockCard = button(scenes, 'screensaverClockCard', 'Clock only');
    panelUi.mediaCard(clockCard, t('Clock only'), '');
    var clockFace = doc.createElement('span');
    clockFace.id = 'screensaverClockFace';
    clockFace.className = 'background-clock-face screensaver-clock-face';
    clockFace.setAttribute('aria-hidden', 'true');
    clockCard.insertBefore(clockFace, clockCard.firstChild);
    clockCard.onclick = function () {
      if (state.mode !== 'clock') configure({ mode: 'clock', assetId: '' });
    };
    config.backgrounds.forEach(function (asset) {
      if (asset.mode !== 'photo') return;
      var scene = asset.id.split('-')[0];
      var choice = button(scenes, 'screensaverScene-' + scene, asset.label);
      choice.setAttribute('data-background-scene', scene);
      panelUi.mediaCard(choice, t(asset.label), '', {
        url: 'wallpapers/' + scene + '-preview.jpg',
        qualities: []
      });
      choice.onclick = function () {
        var mode = state.mode === 'photo' ? 'photo' : 'video';
        configure({ mode: mode, assetId: scene + '-' + mode });
      };
    });
    builtinPane.appendChild(scenes);
    var empty = doc.createElement('p');
    empty.id = 'screensaverSavedEmpty';
    empty.className = 'background-empty';
    empty.textContent = panelUi.t('No saved files');
    saved.appendChild(empty);
    var savedCards = doc.createElement('div');
    savedCards.className = 'wallpaper-media-gallery';
    saved.appendChild(savedCards);
    ['photo', 'video'].forEach(function (mode) {
      var label = mode === 'photo' ? 'My photo' : 'My video';
      var choice = button(savedCards, 'screensaverPersonal-' + mode, label);
      if (root.HomeWallpaperPanel)
        root.HomeWallpaperPanel.mediaCard(choice, t(label), mode);
      choice.onclick = function () {
        if (personal()[mode])
          configure({ mode: mode, assetId: 'personal-' + mode });
      };
    });
    clearGalleryFocus = panelUi.focusPreview(layout.right, summary);
    layout.right.addEventListener('click', clearGalleryFocus);

    var imports = doc.createElement('div');
    imports.className = 'screensaver-choices';
    ['photo', 'video'].forEach(function (mode) {
      button(imports, 'screensaverImport-' + mode, 'Add ' + mode).onclick =
        function () {
          receive(mode);
        };
    });

    var connection = doc.createElement('div');
    connection.id = 'screensaverReceiver';
    connection.className = 'screensaver-receiver';
    connection.hidden = true;
    ['screensaverReceiverPin', 'screensaverReceiverAddress'].forEach(
      function (id) {
        var line = doc.createElement('p');
        line.id = id;
        connection.appendChild(line);
      }
    );
    var instructions = doc.createElement('p');
    instructions.textContent = t(
      'Send a prepared photo or video from Clean Your TV on your computer.'
    );
    connection.appendChild(instructions);
    button(connection, 'screensaverReceiverCancel', 'Cancel import').onclick =
      function () {
        stopReceiver();
        render();
      };
    imports.appendChild(connection);
    panelUi.disclosure(layout.right, imports, 'Add a file');

    var timing = doc.createElement('div');
    timing.className = 'screensaver-timing';
    var label = doc.createElement('p');
    label.id = 'screensaverDelay';
    label.textContent = t('Home idle time');
    timing.appendChild(label);
    var choices = doc.createElement('div');
    choices.className = 'screensaver-choices screensaver-delay-choices';
    choices.setAttribute('role', 'group');
    choices.setAttribute('aria-labelledby', label.id);
    delayLabels.forEach(function (name, i) {
      var short = ['30 sec', '1 min', '5 min', '15 min', '30 min'][i];
      var choice = button(choices, 'screensaverDelay-' + delays[i], short);
      choice.setAttribute('aria-label', t(name));
      choice.setAttribute('data-screensaver-delay', '');
      choice.onclick = function () {
        if (state.idleTimeoutMs !== delays[i])
          configure({ idleTimeoutMs: delays[i] });
      };
    });
    timing.appendChild(choices);
    options.appendChild(timing);

    var previewAction = button(
      layout.left,
      'screensaverPreview',
      'Preview screensaver'
    );
    previewAction.onclick = function () {
      if (!busy) offer(true);
    };
    var previewActions = doc.createElement('div');
    previewActions.className = 'background-preview-actions';
    layout.left.insertBefore(previewActions, formats);
    previewActions.appendChild(previewAction);
    previewActions.appendChild(formats);
    var previewHint = doc.createElement('p');
    previewHint.id = 'screensaverPreviewHint';
    previewHint.tabIndex = -1;
    previewHint.className = 'screensaver-preview-hint';
    previewAction.setAttribute('aria-describedby', previewHint.id);
    layout.left.insertBefore(previewHint, qualityControls);
    layout.left.appendChild(options);
    var wallpapers = groups.findIndex(function (group) {
      return group.id === 'wallpapers';
    });
    groups.splice(wallpapers < 0 ? groups.length : wallpapers + 1, 0, {
      id: 'screensaver',
      label: t('Screensaver'),
      elements: [host]
    });
    render();
  }
  root.HomeScreensaver = {
    start: start,
    mountSettings: mountSettings,
    activate: function (active) {
      if (active && !settingsActive) statusRetries = 0;
      settingsActive = active;
      if (active) {
        refreshMedia();
        refresh();
      } else {
        if (statusRetry !== null) root.clearTimeout(statusRetry);
        statusRetry = null;
        helperStarting = false;
        previewFocusPending = false;
        clearMediaPreview();
        if (clearGalleryFocus) clearGalleryFocus();
        if (host && root.HomeWallpaperPanel) {
          root.HomeWallpaperPanel.releaseCard(
            host.querySelector('#screensaverPersonal-photo')
          );
          root.HomeWallpaperPanel.releaseCard(
            host.querySelector('#screensaverPersonal-video')
          );
        }
        stopReceiver();
      }
    }
  };
})(window);
