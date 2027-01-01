(window.HomeI18n
  ? HomeI18n.ready
  : function (callback) {
      callback();
    })(function () {
  (function () {
    'use strict';
    var booted = false,
      profileError = false,
      systemRestore = null,
      restoreMarker = 'tvhome.rollback.restored.v1';
    function rpc(method, payload, cb, service) {
      var b,
        done = false;
      var timer = setTimeout(function () {
        finish(null);
      }, 2000);
      function finish(r, ok) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (b)
          try {
            b.cancel();
          } catch (_) {}
        cb(r, ok === true);
      }
      try {
        b = new PalmServiceBridge();
        b.onservicecallback = function (raw) {
          try {
            var r = JSON.parse(raw);
            finish(
              r.returnValue === true
                ? r.result === undefined
                  ? r.state
                  : r.result
                : null,
              r.returnValue === true
            );
          } catch (_) {
            finish(null);
          }
        };
        b.call(
          (service || 'luna://com.cleanyourtv.updater.service/') + method,
          JSON.stringify(payload || {})
        );
      } catch (_) {
        finish(null);
      }
    }
    function boot() {
      if (booted) return;
      booted = true;
      var s = document.createElement('script');
      s.src = 'app.js';
      s.onload = function () {
        function rendered() {
          if (window.CYTVProductGeneration === 2 && !systemRestore) return;
          if (
            systemRestore &&
            ['complete', 'rolled-back'].indexOf(systemRestore.phase) >= 0
          )
            return;
          // A rendered grid (including an intentionally empty Home) is a startup signal.
          if (
            !systemRestore &&
            !document.querySelector('#tiles .item[data-app-id]')
          ) {
            if (!window.AppLibrary || window.RootLauncherRendered !== true)
              return;
            var library = window.AppLibrary.create(
              localStorage,
              window.TV_APPS.apps,
              window.CONFIG
            );
            if (library.showAddApp() || library.visible().length) return;
          }
          var manifest = new XMLHttpRequest();
          manifest.open('GET', 'appinfo.json', true);
          manifest.timeout = 5000;
          manifest.onload = function () {
            try {
              if (manifest.status !== 0 && manifest.status !== 200) return;
              var info = JSON.parse(manifest.responseText);
              if (
                info.id === 'com.gathin.tvhome' &&
                typeof info.version === 'string' &&
                /^\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(info.version)
              ) {
                if (systemRestore) {
                  if (
                    info.version !== systemRestore.version ||
                    !window.AppLibrary ||
                    window.RootLauncherRendered !== true
                  )
                    return;
                  var expected = window.AppLibrary.create(
                    localStorage,
                    window.TV_APPS.apps,
                    window.CONFIG
                  )
                    .visible()
                    .map(function (a) {
                      return a.id;
                    })
                    .sort();
                  var actual = Array.prototype.map
                    .call(
                      document.querySelectorAll('#tiles .item[data-app-id]'),
                      function (el) {
                        return el.getAttribute('data-app-id');
                      }
                    )
                    .sort();
                  if (JSON.stringify(expected) !== JSON.stringify(actual))
                    return;
                  window.SystemUpdates.rpc('healthy', {
                    edition: 'no-root',
                    transaction: systemRestore.transaction,
                    version: info.version
                  }).catch(function () {});
                } else
                  rpc('healthy', { version: info.version }, function () {});
              }
            } catch (_) {}
          };
          manifest.onerror = manifest.ontimeout = function () {};
          manifest.send();
        }
        function ready() {
          if (systemRestore && window.SplitCard)
            window.SplitCard.afterRestore(rendered);
          else rendered();
        }
        if (window.HomeUIReady)
          window.HomeUIReady.then(ready, function (error) {
            if (window.SystemUpdates) systemError(error);
          });
        else ready();
      };
      document.body.appendChild(s);
    }
    function use(s, restore, identity, system) {
      s = HomeData.validate(s);
      HomeData.save(localStorage, s);
      if (restore) {
        if (!system) {
          localStorage.removeItem('tvhome.columns.v1');
          localStorage.removeItem('tvhome.theme.choice.v1');
          localStorage.removeItem('tvhome.theme.trial.v1');
          localStorage.removeItem('tvhome.wallpaper.preferences.v1');
        }
        var previousLanguage = window.HomeI18n && HomeI18n.preference();
        ['tvhome.order', 'tvhome.layout', 'tvhome.language'].forEach(
          function (key) {
            if (s.settings[key] === undefined) localStorage.removeItem(key);
          }
        );
        HomeData.apply(localStorage, s);
        if (identity) localStorage.setItem(restoreMarker, identity);
        if (
          window.HomeI18n &&
          (HomeI18n.refresh(), HomeI18n.preference()) !== previousLanguage
        ) {
          abortAppearance();
          window.location.reload();
        }
      }
      publishProfile(s);
    }
    function publishProfile(s) {
      window.TV_APPS = s.inventory;
      window.CONFIG = s.config;
      if (s.renewal)
        rpc(
          'restoreHistory',
          { state: s.renewal },
          function () {},
          'luna://com.gathin.tvhome.renewal/'
        );
    }
    function icon(url, cb) {
      if (/^data:image\/(png|jpeg|webp);base64,/.test(url)) {
        cb(null, url);
        return;
      }
      // Only packaged relative icon paths; never turn arbitrary remote content into a profile.
      if (
        typeof url !== 'string' ||
        url.indexOf('..') >= 0 ||
        /^([a-z]+:|\/)/i.test(url)
      ) {
        cb(Error('icon-path'));
        return;
      }
      var x = new XMLHttpRequest();
      x.open('GET', url, true);
      x.responseType = 'blob';
      x.timeout = 5000;
      x.onload = function () {
        if (
          (x.status !== 0 && x.status !== 200) ||
          !x.response ||
          x.response.size > 256 * 1024
        ) {
          cb(Error('icon'));
          return;
        }
        var f = new FileReader();
        f.onload = function () {
          cb(null, f.result);
        };
        f.onerror = function () {
          cb(Error('icon'));
        };
        f.readAsDataURL(x.response);
      };
      x.onerror = x.ontimeout = function () {
        cb(Error('icon'));
      };
      x.send();
    }
    window.HomeProfile = {
      capture: function (cb) {
        if (profileError) {
          cb(Error('stored-profile-unreadable'));
          return;
        }
        var inventory = JSON.parse(
          JSON.stringify(window.TV_APPS || { apps: [], inputs: [] })
        );
        inventory.apps.forEach(function (app) {
          if (
            typeof app.iconColor !== 'string' ||
            !/^#[0-9a-fA-F]{6}$/.test(app.iconColor)
          )
            delete app.iconColor;
        });
        var s = {
          schema: 1,
          inventory: inventory,
          config: JSON.parse(JSON.stringify(CONFIG)),
          settings: {}
        };
        try {
          ['tvhome.order', 'tvhome.layout', 'tvhome.language'].forEach(
            function (key) {
              var value = localStorage.getItem(key);
              if (value !== null) s.settings[key] = value;
            }
          );
        } catch (e) {
          cb(e);
          return;
        }
        var index = 0;
        function next(error, value) {
          if (error) {
            cb(error);
            return;
          }
          if (index > 0) inventory.apps[index - 1].icon = value;
          if (index < inventory.apps.length) {
            icon(inventory.apps[index++].icon, next);
            return;
          }
          rpc(
            'status',
            {},
            function (state) {
              if (!state || typeof state.enabled !== 'boolean') {
                cb(Error('renewal-state-unavailable'));
                return;
              }
              s.renewal = { enabled: false };
              ['last', 'lastRenewedAt', 'error'].forEach(function (k) {
                if (state[k] !== undefined) s.renewal[k] = state[k];
              });
              try {
                HomeData.save(localStorage, s);
                cb(null, s);
              } catch (e) {
                cb(e);
              }
            },
            'luna://com.gathin.tvhome.renewal/'
          );
        }
        next();
      }
    };
    function ordinaryHome() {
      var packaged = window.TV_APPS;
      if (packaged && window.CYTVPackagedIconFallback) {
        window.HomePackagedInventory = {
          apps: packaged.apps,
          fallbackIcon: window.CYTVPackagedIconFallback
        };
      }
      var saved;
      try {
        saved = HomeData.load(localStorage);
      } catch (_) {
        profileError = true;
        boot();
        return;
      }
      if (window.CYTVProductGeneration === 2) {
        if (saved) {
          window.TV_APPS = saved.inventory;
          window.CONFIG = saved.config;
          if (window.HomePackagedInventory)
            AppLibrary.replaceFallbackIcons(
              saved.inventory.apps,
              packaged.apps,
              window.CYTVPackagedIconFallback
            );
        }
        boot();
        return;
      }
      // Personalized packages render immediately; generic upgrades may restore from
      // the independent updater's backup before constructing the tile grid.
      if (!saved && window.TV_APPS && TV_APPS.apps && TV_APPS.apps.length) {
        boot();
        return;
      }
      rpc('restore', { withTransaction: true }, function (value, ok) {
        var tx = value && value.transaction,
          snapshot =
            value && Object.prototype.hasOwnProperty.call(value, 'transaction')
              ? value.profile
              : value;
        function finish(restore, identity) {
          try {
            if (restore && snapshot) {
              window.HomePackagedInventory = null;
              use(snapshot, true, identity);
            } else if (saved) {
              use(saved);
              if (window.HomePackagedInventory)
                AppLibrary.replaceFallbackIcons(
                  window.TV_APPS.apps,
                  packaged.apps,
                  window.CYTVPackagedIconFallback
                );
            }
          } catch (_) {
            profileError = true;
          }
          boot();
        }
        if (!ok && !saved) profileError = true;
        if (
          tx &&
          ['rolling-back', 'rolled-back'].indexOf(tx.status) >= 0 &&
          tx.prior &&
          snapshot
        ) {
          var identity = tx.id + ':' + tx.prior.home;
          if (localStorage.getItem(restoreMarker) !== identity) {
            var manifest = new XMLHttpRequest();
            manifest.open('GET', 'appinfo.json', true);
            manifest.timeout = 5000;
            manifest.onload = function () {
              try {
                var info = JSON.parse(manifest.responseText);
                finish(
                  (manifest.status === 0 || manifest.status === 200) &&
                    info.id === 'com.gathin.tvhome' &&
                    info.version === tx.prior.home,
                  identity
                );
              } catch (_) {
                finish(false);
              }
            };
            manifest.onerror = manifest.ontimeout = function () {
              finish(false);
            };
            manifest.send();
            return;
          }
        }
        finish(!saved);
      });
    }
    function abortAppearance() {
      if (window.ThemeManager && window.ThemeManager.abortBundledAppearance)
        window.ThemeManager.abortBundledAppearance();
      if (window.PersonalWallpaper && window.PersonalWallpaper.abortPrefetch)
        window.PersonalWallpaper.abortPrefetch();
    }
    function systemError(error) {
      profileError = true;
      abortAppearance();
      window.SystemUpdates.open({
        edition: 'no-root',
        recovery: true,
        error: error.message
      });
    }
    if (
      window.SystemUpdates &&
      !(
        window.CYTVProductGeneration === 2 &&
        window.CYTVNoRootConnection === 'developer-mode'
      )
    ) {
      var installedHome = new Promise(function (resolve, reject) {
        var manifest = new XMLHttpRequest();
        manifest.open('GET', 'appinfo.json', true);
        manifest.timeout = 5000;
        manifest.onload = function () {
          try {
            var info = JSON.parse(manifest.responseText);
            if (
              (manifest.status !== 0 && manifest.status !== 200) ||
              info.id !== 'com.gathin.tvhome'
            )
              throw Error('Installed Home version unavailable');
            resolve(info);
          } catch (error) {
            reject(error);
          }
        };
        manifest.onerror = manifest.ontimeout = function () {
          reject(Error('Installed Home version unavailable'));
        };
        manifest.send();
      });
      installedHome.catch(function () {});
      var initial = window.NoRootInitialSystemProfile;
      delete window.NoRootInitialSystemProfile;
      var sawSystemProfile = false;
      var startupTransaction = null;
      var startupDeadline = null;
      function currentRequest() {
        return window.SystemUpdates.restoreStartupProfile
          ? window.SystemUpdates.restoreStartupProfile('no-root', true)
          : window.SystemUpdates.rpc('restoreProfile', { edition: 'no-root' });
      }
      function waitForStartupProfile(value) {
        if (
          !value ||
          !Object.prototype.hasOwnProperty.call(value, 'startupState')
        ) {
          if (
            startupTransaction &&
            (!value || value.transaction !== startupTransaction)
          )
            throw Error('System update transaction changed during startup');
          return value;
        }
        var state = value.startupState;
        if (state === null && !startupTransaction) return null;
        if (
          !state ||
          state.edition !== 'no-root' ||
          !/^[a-f0-9]{32}$/.test(state.id) ||
          (startupTransaction && startupTransaction !== state.id)
        )
          throw Error('System update transaction changed during startup');
        if (state.phase === 'aborted') return null;
        if (state.phase === 'recovery-required')
          throw Error('System update requires recovery');
        if (
          [
            'preparing',
            'downloading',
            'backed-up',
            'suspending',
            'installing',
            'rolling-back'
          ].indexOf(state.phase) < 0
        )
          throw Error('Invalid system update backup');
        startupTransaction = state.id;
        if (startupDeadline === null) startupDeadline = Date.now() + 120000;
        if (Date.now() >= startupDeadline)
          throw Error('System update did not finish in time. Open Recovery.');
        return new Promise(function (resolve) {
          setTimeout(resolve, 1000);
        })
          .then(currentRequest)
          .then(waitForStartupProfile);
      }
      function savedProfile() {
        try {
          return HomeData.load(localStorage);
        } catch (_) {
          return null;
        }
      }
      function accept(restored, mayRetry) {
        if (!restored && !sawSystemProfile) {
          ordinaryHome();
          return;
        }
        sawSystemProfile = true;
        if (
          !restored ||
          !restored.transaction ||
          !restored.version ||
          (!restored.profile && !restored.applied)
        )
          throw Error('Invalid system update backup');
        return installedHome.then(function (info) {
          if (info.version !== restored.version)
            throw Error('Backup version does not match installed Home');
          var identity =
            'system:' +
            restored.transaction +
            ':' +
            restored.version +
            ':' +
            (['verifying-rollback', 'rolled-back'].indexOf(restored.phase) >= 0
              ? 'rollback'
              : 'install');
          var singleTile =
            window.CYTVProductGeneration === 2 || window.CYTVStandalonePair;
          var localIdentity = singleTile ? 'browser1:' + identity : identity;
          var saved = savedProfile();
          function present(profile, apply) {
            if (restored.applied) publishProfile(profile);
            else use(profile, apply, identity, true);
            systemRestore = restored;
            window.RootLauncherRendered = false;
            boot();
          }
          if (restored.applied) {
            if (
              !saved ||
              restored.applied !== localIdentity ||
              localStorage.getItem(restoreMarker) !== localIdentity ||
              ['complete', 'rolled-back'].indexOf(restored.phase) < 0
            ) {
              if (mayRetry)
                return window.SystemUpdates.rpc('restoreProfile', {
                  edition: 'no-root'
                }).then(function (full) {
                  return accept(full, false);
                });
              throw Error('Invalid system update backup');
            }
            present(saved, false);
            return;
          }
          if (singleTile)
            return window.HomeBrowserProfile.resume(
              restored,
              localIdentity,
              restoreMarker,
              HomeData,
              saved
            ).then(function (profile) {
              if (profile) present(profile, false);
              else abortAppearance();
            });
          var already =
            saved && localStorage.getItem(restoreMarker) === identity;
          present(already ? saved : restored.profile, !already);
        });
      }
      (initial
        ? initial.then(
            function (value) {
              return value || currentRequest();
            },
            function (error) {
              if (error.unavailable === true) return currentRequest();
              throw error;
            }
          )
        : currentRequest()
      )
        .then(waitForStartupProfile)
        .then(function (restored) {
          return accept(restored, true);
        })
        .catch(function (error) {
          if (
            !startupTransaction &&
            !sawSystemProfile &&
            error.unavailable === true
          )
            ordinaryHome();
          else systemError(error);
        });
    } else ordinaryHome();
  })();
});
