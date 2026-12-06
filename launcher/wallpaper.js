/* Trusted wallpaper plane. ThemeRuntime owns URLs; detach before it revokes them. */
(function (root) {
  'use strict';
  var doc = root.document,
    key = 'tvhome.wallpaper.preferences.v1',
    preferences = [],
    input = null,
    themeInput = null,
    personalInput = null,
    personalEnabled = false;
  var owners = Object.create(null),
    video = null,
    plane = null,
    shade = null,
    style = null,
    stream = null,
    themePreview = false;
  var generation = 0,
    timer = null,
    actual = 'image',
    quality = 'auto',
    autoFallbackToFhd = false,
    dim = 0,
    notice = '';
  var capabilities = { uhd: null },
    bridge = null;
  function emit() {
    doc.dispatchEvent(new root.CustomEvent('home-wallpaper-change'));
  }
  function blocked() {
    return root.HomePageVisibility.isHidden() || Object.keys(owners).length > 0;
  }
  function usesPersonal() {
    return !themePreview && personalEnabled && !!personalInput;
  }
  function available() {
    var result = [],
      handles = (input && input.videoHandles) || {};
    ['4k', '1080p'].forEach(function (q) {
      if (
        input &&
        input.manifest.wallpaperVideo &&
        input.manifest.wallpaperVideo.variants.some(function (v) {
          return v.quality === q;
        }) &&
        (typeof handles[q] === 'string' || input.videoLease)
      )
        result.push(q);
    });
    result.push('image');
    return result;
  }
  function poster() {
    var m = input && input.manifest,
      id = m && m.defaults.wallpaperAssetId;
    return (
      m &&
      m.assets.filter(function (asset) {
        return asset.id === id;
      })[0]
    );
  }
  function state() {
    var asset = poster(),
      m = input && input.manifest,
      credit = root.WallpaperLibrary && root.WallpaperLibrary.creditFor(m);
    return {
      source: usesPersonal()
        ? personalInput.origin === 'builtin'
          ? 'builtin'
          : 'personal'
        : 'theme',
      origin: usesPersonal() ? personalInput.origin : null,
      themeId: m ? m.id : 'builtin:classic',
      title: m ? m.title : 'Classic',
      author:
        (input && input.wallpaperAuthor) || (credit && credit.author) || '',
      license:
        (input && input.wallpaperLicense) || (credit && credit.license) || '',
      posterURL:
        (asset && input.assetHandles && input.assetHandles[asset.id]) || '',
      posterWidth: (asset && asset.width) || 0,
      posterHeight: (asset && asset.height) || 0,
      available: available(),
      paused: blocked() && available().length > 1 && quality !== 'image',
      actualQuality: actual,
      preferenceQuality: quality,
      dim: dim,
      notice: notice,
      capabilities: { uhd: capabilities.uhd }
    };
  }
  function classes(playing) {
    var surface = doc.getElementById('homeSurface'),
      method = playing ? 'add' : 'remove';
    if (surface) {
      surface.classList.remove('ctv-wallpaper-preparing');
      surface.classList[method]('ctv-wallpaper-playing');
    }
    doc.documentElement.classList[method]('ctv-wallpaper-playing');
    doc.body.classList[method]('ctv-wallpaper-playing');
    if (plane) plane.style.display = playing ? 'block' : 'none';
  }
  function detach() {
    generation++;
    if (timer !== null) root.clearTimeout(timer);
    timer = null;
    classes(false);
    actual = 'image';
    if (stream) {
      stream.dispose();
      stream = null;
    }
    if (video) {
      var old = video;
      video = null;
      if (
        old._wallpaperFrameCallback !== undefined &&
        typeof old.cancelVideoFrameCallback === 'function'
      ) {
        try {
          old.cancelVideoFrameCallback(old._wallpaperFrameCallback);
        } catch (_) {}
      }
      delete old._wallpaperFrameCallback;
      ['playing', 'error', 'stalled', 'waiting', 'timeupdate'].forEach(
        function (event) {
          old.removeEventListener(event, old._wallpaperListeners[event]);
        }
      );
      try {
        old.pause();
        old.removeAttribute('src');
        old.load();
      } catch (_) {}
      if (old.parentNode) old.parentNode.removeChild(old);
    }
  }
  function ensure() {
    if (plane) return;
    plane = doc.createElement('div');
    plane.id = 'ctvWallpaper';
    plane.setAttribute('aria-hidden', 'true');
    shade = doc.createElement('div');
    shade.id = 'ctvWallpaperDim';
    plane.appendChild(shade);
    doc.body.appendChild(plane);
    style = doc.createElement('style');
    style.id = 'ctvWallpaperImage';
    doc.body.appendChild(style);
  }
  function paintDim() {
    ensure();
    shade.style.backgroundColor = 'rgba(0,0,0,' + dim + ')';
    var url = state().posterURL;
    var surface = doc.getElementById('homeSurface');
    if (surface)
      surface.classList[url ? 'add' : 'remove']('ctv-wallpaper-active');
    var posterVisible =
      !root.HomePageVisibility.isHidden() &&
      Object.keys(owners).every(function (owner) {
        return owner === 'input-preview' || owner === 'decoder-context';
      });
    style.textContent =
      posterVisible && url
        ? '#homeSurface.ctv-home{background-image:linear-gradient(rgba(0,0,0,' +
          dim +
          '),rgba(0,0,0,' +
          dim +
          ')),url("' +
          url
            .replace(/\\/g, '\\\\')
            .replace(/"/g, '\\"')
            .replace(/[\r\n]/g, '') +
          '")!important;}'
        : '';
  }
  function choose() {
    var choices = available();
    if (quality === 'image') return 'image';
    if (
      quality === '4k' &&
      capabilities.uhd !== false &&
      choices.indexOf('4k') >= 0
    )
      return '4k';
    if (quality === '4k')
      notice = '4K is unavailable. Using a compatible wallpaper.';
    if (
      quality === 'auto' &&
      capabilities.uhd === true &&
      choices.indexOf('4k') >= 0
    ) {
      if (!autoFallbackToFhd || choices.indexOf('1080p') < 0) return '4k';
      notice = '4K playback failed. Using 1080p.';
    }
    return choices.indexOf('1080p') >= 0 ? '1080p' : 'image';
  }
  function releaseLease() {
    if (input && input.videoLease && input.videoLease.release) {
      input.videoHandles = {};
      try {
        var pending = input.videoLease.release();
        input.wallpaperRelease = Promise.resolve(pending).catch(function () {});
      } catch (_) {}
    }
    return input && input.wallpaperRelease;
  }
  function rootPackagedStream(q) {
    if (
      !(
        root.CYTV_HOME_HOST === 'card' ||
        (typeof root.ROOT_VERSION === 'string' && root.ROOT_VERSION)
      ) ||
      q !== '4k' ||
      !input ||
      !root.WallpaperLibrary ||
      !input.manifest.wallpaperVideo
    )
      return false;
    var id = input.manifest.id;
    if (
      id !== 'builtin:ribbon' &&
      !(input.origin === 'builtin' && id === 'builtin:black-hole')
    )
      return false;
    var variant = input.manifest.wallpaperVideo.variants.filter(function (v) {
      return v.quality === q;
    })[0];
    return root.WallpaperLibrary.streamFor(variant);
  }
  function play(q, packagedOnly, rememberFhd) {
    detach();
    paintDim();
    if (!input || blocked() || q === 'image') {
      releaseLease();
      emit();
      return;
    }
    var token = generation,
      current = doc.createElement('video'),
      lastTime = -1,
      decodedProgress = 0,
      validated = false,
      presenting = false;
    video = current;
    current.poster = state().posterURL;
    current.id = 'ctvWallpaperVideo';
    current.muted = true;
    current.defaultMuted = true;
    current.volume = 0;
    current.loop = true;
    current.autoplay = true;
    current.setAttribute('muted', '');
    current.setAttribute('playsinline', '');
    current.preload = 'auto';
    function valid() {
      return generation === token && video === current;
    }
    function failed(reason) {
      if (!valid()) return;
      if (q === '1080p') autoFallbackToFhd = false;
      var next =
        !packagedOnly && q === '4k' && available().indexOf('1080p') >= 0
          ? '1080p'
          : 'image';
      notice =
        q === '4k'
          ? '4K playback failed. Using ' +
            (next === 'image' ? 'the image.' : '1080p.')
          : 'Video playback failed. Using the image.';
      if (reason === 'dimensions')
        notice = 'Video dimensions do not match the theme. ' + notice;
      play(
        next,
        false,
        reason === 'decode-error' &&
          q === '4k' &&
          quality === 'auto' &&
          next === '1080p'
      );
    }
    function watchdog() {
      if (timer !== null) root.clearTimeout(timer);
      timer = root.setTimeout(failed, 10000);
    }
    function reveal() {
      if (!valid()) return;
      if (
        current._wallpaperFrameCallback !== undefined &&
        typeof current.cancelVideoFrameCallback === 'function'
      ) {
        try {
          current.cancelVideoFrameCallback(current._wallpaperFrameCallback);
        } catch (_) {}
      }
      delete current._wallpaperFrameCallback;
      actual = q;
      if (rememberFhd) autoFallbackToFhd = true;
      classes(true);
      watchdog();
      emit();
    }
    function present() {
      if (!valid() || presenting) return;
      presenting = true;
      if (typeof root.requestAnimationFrame === 'function')
        root.requestAnimationFrame(function () {
          if (valid()) root.requestAnimationFrame(reveal);
        });
      else reveal();
    }
    current._wallpaperListeners = {
      playing: function () {
        if (!valid()) return;
        var expected = input.manifest.wallpaperVideo.variants.filter(
          function (v) {
            return v.quality === q;
          }
        )[0];
        if (
          !expected ||
          current.videoWidth <= 0 ||
          current.videoHeight <= 0 ||
          current.videoWidth !== expected.width ||
          current.videoHeight !== expected.height
        ) {
          failed('dimensions');
          return;
        }
        validated = true;
        var surface = doc.getElementById('homeSurface');
        if (surface) surface.classList.add('ctv-wallpaper-preparing');
        plane.style.display = 'block';
        if (typeof current.requestVideoFrameCallback === 'function') {
          if (current._wallpaperFrameCallback !== undefined) return;
          try {
            current._wallpaperFrameCallback = current.requestVideoFrameCallback(
              function () {
                delete current._wallpaperFrameCallback;
                if (valid()) present();
              }
            );
            return;
          } catch (_) {
            delete current._wallpaperFrameCallback;
          }
        }
        present();
      },
      error: function () {
        failed(
          current.error && current.error.code === 3 ? 'decode-error' : null
        );
      },
      stalled: function () {
        if (valid() && timer === null) watchdog();
      },
      waiting: function () {
        if (valid() && timer === null) watchdog();
      },
      timeupdate: function () {
        if (!valid() || current.currentTime === lastTime) return;
        if (
          validated &&
          current.readyState >= 2 &&
          current.currentTime > 0 &&
          lastTime >= 0 &&
          current.currentTime > lastTime
        )
          decodedProgress++;
        lastTime = current.currentTime;
        // Some hardware compositors suppress presented-frame callbacks behind the opaque poster.
        if (validated && decodedProgress >= 1) present();
        if (actual === q) watchdog();
      }
    };
    Object.keys(current._wallpaperListeners).forEach(function (event) {
      current.addEventListener(event, current._wallpaperListeners[event]);
    });
    plane.appendChild(current);
    var variant = input.manifest.wallpaperVideo.variants.filter(function (v) {
      return v.quality === q;
    })[0];
    try {
      if (root.WallpaperStream)
        stream = root.WallpaperStream.create(current, variant, failed);
    } catch (error) {
      if (packagedOnly) {
        failed();
        return;
      }
      throw error;
    }
    if (packagedOnly && !stream) {
      failed();
      return;
    }
    current.src = stream ? stream.url : input.videoHandles[q];
    watchdog();
    try {
      var pending = current.play();
      if (pending && pending.then) pending.then(function () {}, failed);
    } catch (_) {
      failed();
    }
    emit();
  }
  function restart() {
    notice = '';
    var q = choose();
    // A pinned packaged stream verifies its own bytes and does not need a cache
    // lease. Unsupported MSE still uses the normal validated native-cache path.
    var packaged =
      input && !blocked() && q !== 'image' && rootPackagedStream(q);
    if (packaged) {
      try {
        if (
          root.MediaSource &&
          root.MediaSource.isTypeSupported(packaged.mime)
        ) {
          detach();
          releaseLease();
          play(q, true);
          return state();
        }
      } catch (_) {
        notice = '4K playback failed. Using the image.';
        play('image');
        return state();
      }
      if (
        !input.videoLease &&
        (!input.videoHandles || typeof input.videoHandles[q] !== 'string')
      ) {
        notice = 'Video cache is unavailable. Using the image.';
        play('image');
        return state();
      }
    }
    if (!input || !input.videoLease || blocked() || q === 'image') {
      play(q);
      return state();
    }
    detach();
    paintDim();
    emit();
    var token = generation,
      active = input;
    function failed(error) {
      if (token !== generation || active !== input) return;
      if (q === '1080p') autoFallbackToFhd = false;
      notice =
        error &&
        (error.code === 'storage-full' || error.code === 'video-storage-full')
          ? error.message
          : 'Video cache is unavailable. Using the image.';
      play('image');
    }
    try {
      input.videoLease.acquire().then(function (handles) {
        if (token !== generation || active !== input || blocked()) return;
        input.videoHandles = handles;
        if (!handles || typeof handles[q] !== 'string') {
          failed();
          return;
        }
        play(q);
      }, failed);
    } catch (_) {
      failed();
    }
    return state();
  }
  function read() {
    preferences = [];
    try {
      var saved = JSON.parse(root.localStorage.getItem(key));
      if (Array.isArray(saved))
        preferences = saved.slice(-32).filter(function (p) {
          return (
            p &&
            typeof p.id === 'string' &&
            p.id.length <= 200 &&
            ['auto', '4k', '1080p', 'image'].indexOf(p.quality) >= 0 &&
            typeof p.dim === 'number' &&
            isFinite(p.dim) &&
            p.dim >= 0 &&
            p.dim <= 0.85
          );
        });
    } catch (_) {}
  }
  function save(remove) {
    if (!input) return;
    var id = input.manifest.id;
    preferences = preferences.filter(function (p) {
      return p.id !== id;
    });
    if (!remove) preferences.push({ id: id, quality: quality, dim: dim });
    preferences = preferences.slice(-32);
    try {
      root.localStorage.setItem(key, JSON.stringify(preferences));
    } catch (_) {
      notice = 'Wallpaper preferences could not be saved.';
    }
  }
  function activate(next) {
    detach();
    releaseLease();
    if (input !== next) autoFallbackToFhd = false;
    input = next;
    read();
    quality = 'auto';
    dim = input ? input.manifest.defaults.dim : 0;
    preferences.forEach(function (p) {
      if (input && p.id === input.manifest.id) {
        quality = p.quality;
        dim = p.dim;
      }
    });
    return restart();
  }
  function configure(next) {
    themeInput = next;
    if (usesPersonal()) return state();
    return activate(next);
  }
  function reset() {
    themeInput = null;
    if (usesPersonal()) return state();
    return activate(null);
  }
  function setPersonal(next, enabled) {
    personalInput = next;
    personalEnabled = !!enabled && !!next;
    return activate(usesPersonal() ? personalInput : themeInput);
  }
  // A trial borrows the candidate's wallpaper without changing the saved source.
  function setThemePreview(enabled) {
    var previous = usesPersonal();
    themePreview = !!enabled;
    return previous === usesPersonal()
      ? state()
      : activate(usesPersonal() ? personalInput : themeInput);
  }
  function suspend(owner) {
    owners[owner || 'manual'] = true;
    detach();
    var released = releaseLease();
    paintDim();
    emit();
    return released;
  }
  function resume(owner) {
    var held = owners[owner || 'manual'];
    delete owners[owner || 'manual'];
    if (held) {
      if (!blocked()) restart();
      else paintDim();
    }
  }
  function metadata(result) {
    var value = result && (result.uhd === undefined ? result.UHD : result.uhd),
      previous = capabilities.uhd;
    capabilities.uhd =
      value === true || value === 'true'
        ? true
        : value === false || value === 'false'
          ? false
          : null;
    if (input && quality === 'auto' && previous !== capabilities.uhd) restart();
    else emit();
  }
  root.HomeWallpaper = {
    setThemePreview: setThemePreview,
    setPersonal: setPersonal,
    configure: configure,
    reset: reset,
    suspend: suspend,
    resume: resume,
    state: state,
    setQuality: function (q) {
      if (['auto', '4k', '1080p', 'image'].indexOf(q) < 0)
        throw Error('Invalid wallpaper quality');
      autoFallbackToFhd = false;
      quality = q;
      restart();
      save(false);
      emit();
      return state();
    },
    setDim: function (value) {
      if (
        typeof value !== 'number' ||
        !isFinite(value) ||
        value < 0 ||
        value > 0.85
      )
        throw Error('Invalid wallpaper dim');
      dim = value;
      paintDim();
      save(false);
      emit();
      return state();
    },
    resetPreferences: function () {
      save(true);
      autoFallbackToFhd = false;
      quality = 'auto';
      dim = input ? input.manifest.defaults.dim : 0;
      return restart();
    }
  };
  if (root.HomePageVisibility.isHidden()) owners.visibility = true;
  root.HomePageVisibility.onChange(function () {
    if (root.HomePageVisibility.isHidden()) suspend('visibility');
    else resume('visibility');
  });
  root.addEventListener &&
    root.addEventListener('blur', function () {
      suspend('window-focus');
    });
  root.addEventListener &&
    root.addEventListener('focus', function () {
      resume('window-focus');
    });
  root.addEventListener &&
    root.addEventListener('pagehide', function () {
      suspend('pagehide');
    });
  root.addEventListener &&
    root.addEventListener('pageshow', function () {
      resume('pagehide');
    });
  try {
    if (root.webOS && root.webOS.deviceInfo) root.webOS.deviceInfo(metadata);
    else if (root.PalmServiceBridge) {
      bridge = new root.PalmServiceBridge();
      bridge.onservicecallback = function (text) {
        try {
          metadata(JSON.parse(text));
        } catch (_) {}
        bridge = null;
      };
      bridge.call(
        'luna://com.webos.service.tv.systemproperty/getSystemInfo',
        JSON.stringify({ keys: ['UHD'] })
      );
    }
  } catch (_) {}
})(this);
