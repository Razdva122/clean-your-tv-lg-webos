/* Accepted appearance, offline cache and durable trial/boot recovery. */
(function (root) {
  'use strict';
  var data = root.ThemeData,
    choiceKey = 'tvhome.theme.choice.v1',
    trialKey = 'tvhome.theme.trial.v1',
    active = { id: 'builtin:classic', title: 'Classic' },
    trial = null,
    ready,
    homeVersion,
    environmentRead,
    prefetchedAppearance,
    notice = '',
    builtin,
    generation = 0,
    rollback = null,
    browserPreview = null,
    confirmationQueue = Promise.resolve();
  function emit() {
    document.dispatchEvent(new CustomEvent('home-theme-change'));
  }
  function themeWallpaperPreview(enabled) {
    if (root.HomeWallpaper && root.HomeWallpaper.setThemePreview)
      root.HomeWallpaper.setThemePreview(enabled);
  }
  function current() {
    return {
      id: active.id,
      title: active.title,
      version: active.version || null,
      digest: active.digest || null,
      notice: notice,
      trial: !!trial
    };
  }
  function classic() {
    root.ThemeRuntime.reset();
    active = { id: 'builtin:classic', title: 'Classic' };
  }
  function persist(choice) {
    localStorage.setItem(choiceKey, JSON.stringify(choice));
    if (localStorage.getItem(choiceKey) !== JSON.stringify(choice))
      throw Error('Could not save theme selection');
  }
  function recover(error) {
    generation++;
    if (trial) clearTimeout(trial.timer);
    trial = null;
    rollback = null;
    browserPreview = null;
    themeWallpaperPreview(false);
    classic();
    try {
      localStorage.removeItem(choiceKey);
      localStorage.removeItem(trialKey);
    } catch (_) {}
    notice = error || 'Theme recovery: Classic restored';
    emit();
  }
  function selection() {
    var raw = localStorage.getItem(choiceKey);
    if (raw === null) return { id: 'builtin:classic', title: 'Classic' };
    var s = JSON.parse(raw);
    if (
      !s ||
      typeof s.id !== 'string' ||
      typeof s.title !== 'string' ||
      s.title.length > 100 ||
      (!/^builtin:[a-z0-9][a-z0-9-]{0,63}$/.test(s.id) &&
        !/^github:/.test(s.id)) ||
      (s.id.indexOf('github:') === 0 && !/^[a-f0-9]{64}$/.test(s.digest))
    )
      throw Error('Invalid saved theme selection');
    return s;
  }
  // The caller exposes Home only after validated appearance (or bounded Classic recovery).
  function start(present) {
    if (ready) return ready;
    var prefetched = prefetchedAppearance;
    prefetchedAppearance = null;
    if (root.CYTV_THEME_AUTHOR_PREVIEW) {
      discardPrefetch(prefetched);
      ready = Promise.resolve().then(function () {
        if (present) return present();
      });
      return ready;
    }
    ready = new Promise(function (resolve, reject) {
      var token = generation,
        marker = null,
        finished = false,
        timer = setTimeout(function () {
          finish(Error('Theme startup timed out. Classic restored'));
        }, 8000);
      function finish(error) {
        if (finished) return;
        finished = true;
        clearTimeout(timer);
        discardPrefetch(prefetched);
        try {
          if (error && token === generation) recover(error.message);
        } catch (e) {
          reject(e);
          return;
        }
        Promise.resolve()
          .then(function () {
            if (present) return present();
          })
          .then(function () {
            requestAnimationFrame(function () {
              requestAnimationFrame(function () {
                if (marker)
                  try {
                    if (localStorage.getItem(trialKey) === marker)
                      localStorage.removeItem(trialKey);
                  } catch (_) {}
                emit();
                resolve();
              });
            });
          }, reject);
      }
      Promise.resolve()
        .then(function () {
          var saved;
          if (localStorage.getItem(trialKey) !== null) {
            recover('An interrupted theme preview was reset to Classic');
            return;
          }
          saved = selection();
          if (saved.id === 'builtin:classic') return;
          marker = JSON.stringify({ kind: 'boot', id: saved.id });
          localStorage.setItem(trialKey, marker);
          if (localStorage.getItem(trialKey) !== marker)
            throw Error('Could not save theme recovery marker');
          function loadAppearance() {
            if (finished) return;
            return payload(saved, true).then(function (pack) {
              return apply(pack, saved, token, true);
            });
          }
          return environment().then(function () {
            if (prefetched && prefetched.id === saved.id)
              return prefetched.prepared.then(function (result) {
                if (finished) return;
                if (!result) return loadAppearance();
                prefetched.used = true;
                applyPrepared(result.input, result.digest, saved, token);
              });
            discardPrefetch(prefetched);
            return loadAppearance();
          });
        })
        .then(function () {
          finish();
        }, finish);
    });
    return ready;
  }
  function bundled(id) {
    return (
      builtin &&
      builtin.themes.filter(function (entry) {
        return entry.id === id;
      })[0]
    );
  }
  function registry() {
    if (builtin) return Promise.resolve();
    return data
      .request('builtin-themes.json', 65536, true)
      .then(function (bytes) {
        var catalog = JSON.parse(data.decode(bytes)),
          seen = Object.create(null);
        if (
          !catalog ||
          catalog.schemaVersion !== 1 ||
          !Array.isArray(catalog.themes) ||
          catalog.themes.length > 32
        )
          throw Error('Built-in theme catalog is invalid');
        catalog.themes.forEach(function (entry) {
          if (
            !entry ||
            typeof entry.id !== 'string' ||
            !/^builtin:[a-z0-9][a-z0-9-]{0,63}$/.test(entry.id) ||
            entry.id === 'builtin:classic' ||
            seen[entry.id] ||
            typeof entry.title !== 'string' ||
            !entry.title ||
            entry.title.length > 100 ||
            /[\u0000-\u001f\u007f]/.test(entry.title) ||
            typeof entry.version !== 'string' ||
            entry.version.length > 64 ||
            !/^\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?$/.test(entry.version) ||
            typeof entry.url !== 'string' ||
            !/^themes\/[a-z0-9][a-z0-9-]{0,63}\/cytv-theme\.json$/.test(
              entry.url
            ) ||
            typeof entry.digest !== 'string' ||
            !/^[a-f0-9]{64}$/.test(entry.digest)
          )
            throw Error('Built-in theme catalog entry is invalid');
          seen[entry.id] = true;
        });
        builtin = catalog;
      });
  }
  function environment() {
    if (homeVersion && builtin) return Promise.resolve();
    if (environmentRead) return environmentRead;
    var version = data.request('appinfo.json', 65536, true).then(function (a) {
      var info = JSON.parse(data.decode(a)),
        engine =
          info.themeEngineVersion === undefined
            ? info.version
            : info.themeEngineVersion;
      if (
        typeof engine !== 'string' ||
        engine.length > 32 ||
        !/^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/.test(engine)
      )
        throw Error('Home version unavailable');
      return engine;
    });
    environmentRead = Promise.all([version, registry()]).then(
      function (results) {
        homeVersion = results[0];
        environmentRead = null;
      },
      function (error) {
        environmentRead = null;
        throw error;
      }
    );
    return environmentRead;
  }
  function preloadBundledAppearance() {
    var metadata = environment(),
      hint;
    discardPrefetch(prefetchedAppearance);
    prefetchedAppearance = null;
    try {
      if (localStorage.getItem(trialKey) !== null) return metadata;
      hint = selection();
    } catch (_) {
      return metadata;
    }
    if (hint.id !== 'builtin:classic' && hint.id.indexOf('builtin:') === 0) {
      var early = { id: hint.id, cancelled: false, used: false },
        token = generation;
      function cancelled() {
        return early.cancelled || token !== generation;
      }
      early.prepared = metadata
        .then(function () {
          if (!cancelled()) return payload(hint, true);
        })
        .then(function (pack) {
          if (!pack || cancelled()) return null;
          return data
            .prepare(pack, homeVersion, cancelled, true)
            .then(function (input) {
              return { input: input, digest: pack.digest };
            });
        })
        .catch(function () {
          return null;
        });
      prefetchedAppearance = early;
    }
    return metadata;
  }
  function discardPrefetch(early) {
    if (!early || early.used || early.cancelled) return;
    early.cancelled = true;
    early.prepared
      .then(function (result) {
        if (result) releaseAppearance(result.input);
      })
      .catch(function () {});
  }
  function abortBundledAppearance() {
    discardPrefetch(prefetchedAppearance);
    prefetchedAppearance = null;
  }
  function payload(s, appearanceOnly) {
    if (s.id.indexOf('builtin:') === 0) {
      var entry = bundled(s.id);
      if (!entry) return Promise.reject(Error('Unknown built-in theme'));
      return data.load(entry, homeVersion, null, null, true, appearanceOnly);
    }
    if (
      browserPreview &&
      browserPreview.choice.id === s.id &&
      browserPreview.choice.digest === s.digest
    )
      return Promise.resolve(browserPreview.pack);
    return root.ThemeStore.get(s.digest).then(function (pack) {
      if (!pack) throw Error('Saved theme files are missing');
      var parsed = data.verify(pack, homeVersion, appearanceOnly);
      if (parsed.manifest.id !== s.id)
        throw Error('Saved theme identity mismatch');
      return pack;
    });
  }
  function apply(pack, s, token, appearanceOnly) {
    return data
      .prepare(
        pack,
        homeVersion,
        function () {
          return token !== undefined && token !== generation;
        },
        appearanceOnly
      )
      .then(function (input) {
        applyPrepared(input, pack.digest, s, token);
      });
  }
  function releaseAppearance(input) {
    data.dispose(input.assetHandles, input.videoHandles, input.videoLease);
  }
  function applyPrepared(input, digest, selection, token) {
    try {
      if (token !== undefined && token !== generation) throw Error('Cancelled');
      root.ThemeRuntime.apply(input);
      active = {
        id: selection.id,
        title: input.manifest.title,
        version: input.manifest.themeVersion,
        digest: digest
      };
      emit();
    } catch (error) {
      releaseAppearance(input);
      throw error;
    }
  }
  // Carry only the verified preview bytes from this listing until its row consumes them.
  var previews = typeof WeakMap === 'function' ? new WeakMap() : null;
  function previewBlob(pack, manifest) {
    var asset = manifest.assets.filter(function (a) {
      return a.id === manifest.previewAssetId;
    })[0];
    if (!asset) throw Error('Installed preview asset is missing');
    return new root.Blob([pack.files[asset.path]], { type: asset.mediaType });
  }
  function previewLease(blob) {
    var url = root.URL.createObjectURL(blob),
      disposed = false;
    return {
      url: url,
      dispose: function () {
        if (!disposed) {
          disposed = true;
          root.URL.revokeObjectURL(url);
        }
      }
    };
  }
  function list(includePreviews) {
    return start()
      .then(environment)
      .then(function () {
        return root.ThemeStore.list().catch(function (e) {
          notice = e.message;
          return [];
        });
      })
      .then(function (packages) {
        var items = [
          { id: 'builtin:classic', title: 'Classic', builtin: true }
        ];
        builtin.themes.forEach(function (entry) {
          items.push({
            id: entry.id,
            title: entry.title,
            builtin: true,
            version: entry.version,
            digest: entry.digest
          });
        });
        packages.forEach(function (record, index) {
          try {
            var pack = record.pack,
              parsed = data.verify(pack, homeVersion);
            if (
              record.key !== pack.digest ||
              parsed.manifest.id.indexOf('github:') !== 0
            )
              throw Error('Invalid external identity');
            items.push({
              id: parsed.manifest.id,
              title: parsed.manifest.title,
              digest: pack.digest,
              version: parsed.manifest.themeVersion,
              license: parsed.manifest.license.identifier,
              author: parsed.manifest.author.name,
              packageSize: parsed.size,
              has4k: parsed.has4k === true,
              hasVideo: false
            });
            if (includePreviews === true && previews) {
              var item = items[items.length - 1];
              try {
                previews.set(item, {
                  id: item.id,
                  digest: item.digest,
                  blob: previewBlob(pack, parsed.manifest)
                });
              } catch (_) {
                // A failed thumbnail must not hide an installed theme.
              }
            }
          } catch (_) {
            var reference =
              typeof record.key === 'string' &&
              /^[a-f0-9]{64}$/.test(record.key)
                ? record.key.slice(0, 12)
                : '';
            if (
              !reference ||
              items.some(function (item) {
                return item.reference === reference;
              })
            )
              reference = '#' + (index + 1);
            items.push({
              title: 'Unavailable downloaded theme',
              reference: reference,
              storageKey: record.key,
              unavailable: true
            });
          }
        });
        return items;
      });
  }
  function preview(item) {
    if (
      !item ||
      item.unavailable ||
      typeof item.id !== 'string' ||
      item.id.indexOf('github:') !== 0 ||
      !/^[a-f0-9]{64}$/.test(item.digest)
    )
      return Promise.reject(Error('Invalid installed preview'));
    var cached = previews && previews.get(item);
    if (cached) {
      previews.delete(item);
      if (cached.id === item.id && cached.digest === item.digest)
        return Promise.resolve().then(function () {
          return previewLease(cached.blob);
        });
    }
    return environment()
      .then(function () {
        return root.ThemeStore.get(item.digest);
      })
      .then(function (pack) {
        if (!pack) throw Error('Installed theme files are missing');
        if (pack.digest !== item.digest)
          throw Error('Installed preview digest mismatch');
        var parsed = data.verify(pack, homeVersion),
          m = parsed.manifest;
        if (m.id !== item.id)
          throw Error('Installed preview identity mismatch');
        return previewLease(previewBlob(pack, m));
      });
  }

  function checkCompanion(s) {
    if (s && s.id === 'builtin:ribbon' && root.SplitAvailability)
      return root.SplitAvailability.verify();
  }

  function begin(s, immediate, browserPack) {
    if (s && s.unavailable)
      return Promise.reject(Error('Theme is not installed'));
    if (trial)
      return Promise.reject(Error('Finish the current theme preview first'));
    var token = ++generation;
    return start()
      .then(environment)
      .then(function () {
        if (token !== generation) throw Error('Cancelled');
        return checkCompanion(s);
      })
      .then(function () {
        if (token !== generation) throw Error('Cancelled');
        var saved = selection();
        if (!browserPack)
          localStorage.setItem(
            trialKey,
            JSON.stringify({ kind: 'trial', id: s.id, previous: saved })
          );
        trial = {
          previous: browserPreview ? browserPreview.choice : saved,
          saved: saved,
          choice: s,
          browserPack: browserPack,
          expires: Date.now() + 20000,
          timer: null
        };
        themeWallpaperPreview(true);
        return (
          s.id === 'builtin:classic'
            ? Promise.resolve().then(classic)
            : (browserPack ? Promise.resolve(browserPack) : payload(s)).then(
                function (pack) {
                  return apply(pack, s, token);
                }
              )
        ).then(
          function () {
            if (token !== generation) throw Error('Cancelled');
            trial.expires = Date.now() + 20000;
            if (!immediate) trial.timer = setTimeout(cancel, 20000);
            emit();
          },
          function (e) {
            if (token !== generation) throw e;
            return cancel().then(function () {
              throw e;
            });
          }
        );
      });
  }
  function selectInstalled(s) {
    if (trial)
      return Promise.reject(Error('Finish the current theme preview first'));
    var token = ++generation;
    return list().then(function (items) {
      if (token !== generation) throw Error('Cancelled');
      var installed = items.filter(function (item) {
        return (
          s &&
          !item.unavailable &&
          item.id === s.id &&
          (item.builtin === true || item.digest === s.digest)
        );
      })[0];
      if (!installed) throw Error('Theme is not installed');
      return begin(installed, true).then(confirm);
    });
  }

  function cancel() {
    var token = ++generation;
    if (!trial && !rollback) return Promise.resolve();
    var state = { previous: trial ? trial.previous : rollback.previous };
    if (trial) clearTimeout(trial.timer);
    trial = null;
    rollback = state;
    var restore =
      state.previous.id === 'builtin:classic'
        ? Promise.resolve().then(function () {
            if (token === generation) classic();
          })
        : payload(state.previous).then(function (pack) {
            return apply(pack, state.previous, token);
          });
    return restore
      .catch(function (e) {
        if (token === generation) recover(e.message);
      })
      .then(function () {
        if (rollback === state) rollback = null;
        if (token !== generation) return;
        themeWallpaperPreview(false);
        try {
          localStorage.removeItem(trialKey);
        } catch (e) {
          recover(e.message);
        }
        emit();
      });
  }

  function confirm() {
    if (!trial) return Promise.reject(Error('No theme preview to keep'));
    if (trial.confirmation) return trial.confirmation;
    var state = trial;
    // Wallpaper persistence and its compensation must finish before a newer Keep can commit.
    state.confirmation = confirmationQueue.then(function () {
      if (trial !== state) throw Error('Cancelled');
      var wallpaper = root.PersonalWallpaper,
        previousWallpaper = null,
        changed = false;
      if (wallpaper) {
        var value = wallpaper.state();
        previousWallpaper =
          value.source === 'builtin' ? value.builtinId : value.source;
      }
      return Promise.resolve(checkCompanion(state.choice))
        .then(function () {
          if (trial !== state) throw Error('Cancelled');
          if (wallpaper && state.previous.id !== active.id)
            return wallpaper.select('theme').then(function () {
              changed = true;
            });
        })
        .then(function () {
          if (trial !== state) throw Error('Cancelled');
          if (state.browserPack) {
            browserPreview = { choice: state.choice, pack: state.browserPack };
          } else {
            persist({
              id: active.id,
              title: active.title,
              digest: active.digest || null
            });
            localStorage.removeItem(trialKey);
            browserPreview = null;
          }
          clearTimeout(state.timer);
          trial = null;
          rollback = null;
          themeWallpaperPreview(false);
          notice = '';
          emit();
        })
        .catch(function (error) {
          var restore =
            changed && previousWallpaper
              ? wallpaper.select(previousWallpaper)
              : Promise.resolve();
          return restore
            .catch(function () {})
            .then(function () {
              if (trial !== state) throw error;
              try {
                if (!state.browserPack && !error.overlayUnavailable)
                  persist(state.saved);
              } catch (_) {
                recover(error.message);
                throw error;
              }
              return cancel().then(function () {
                throw error;
              });
            });
        });
    });
    confirmationQueue = state.confirmation.catch(function () {});
    return state.confirmation;
  }

  function savePackage(pack, signal) {
    return data
      .prepare(pack, homeVersion, function () {
        return signal && signal.cancelled;
      })
      .then(function (input) {
        data.dispose(input.assetHandles, input.videoHandles, input.videoLease);
        if (signal && signal.cancelled) throw Error('Cancelled');
        var parsed = data.verify(pack, homeVersion),
          storageBudget;
        return root.ThemeStore.put(pack, parsed.size, signal, function (value) {
          storageBudget = value;
        }).then(function () {
          emit();
          return {
            storageBudget: storageBudget,
            id: parsed.manifest.id,
            title: parsed.manifest.title,
            digest: pack.digest,
            version: parsed.manifest.themeVersion,
            author: parsed.manifest.author.name,
            license: parsed.manifest.license.identifier,
            packageSize: parsed.size,
            has4k: parsed.has4k === true,
            hasVideo: false
          };
        });
      });
  }
  function install(entry, signal, progress) {
    return start()
      .then(environment)
      .then(function () {
        return data.load(entry, homeVersion, signal, progress, false);
      })
      .then(function (pack) {
        return savePackage(pack, signal);
      });
  }

  function installEnvelope(envelope, signal) {
    return start()
      .then(environment)
      .then(function () {
        if (signal && signal.cancelled) throw Error('Cancelled');
        return savePackage(data.unpackEnvelope(envelope, homeVersion), signal);
      });
  }
  function catalogEntries(bytes) {
    var catalog = JSON.parse(data.decode(bytes));
    if (
      !catalog ||
      catalog.schemaVersion !== 1 ||
      !Array.isArray(catalog.themes) ||
      catalog.themes.length > 64
    )
      throw Error('Invalid theme catalog');
    var seen = Object.create(null);
    var entries = [];
    catalog.themes.forEach(function (item) {
      if (
        !item ||
        typeof item.id !== 'string' ||
        typeof item.title !== 'string' ||
        !item.title ||
        item.title.length > 100 ||
        seen[item.id]
      )
        throw Error('Invalid theme catalog entry');
      seen[item.id] = true;
      if (
        item.builtin === true &&
        item.id !== 'builtin:classic' &&
        !bundled(item.id)
      )
        return;
      data.path(item.preview);
      if (
        !/^(theme-catalog|themes\/[a-z0-9][a-z0-9-]{0,63})\//.test(item.preview)
      )
        throw Error('Invalid theme preview');
      if (item.builtin !== true) {
        var origin = data.source(item.url),
          identity =
            /^github:([a-z0-9][a-z0-9-]*)\/([a-z0-9][a-z0-9._-]*):([a-z0-9][a-z0-9-]{0,63})$/.exec(
              item.id
            );
        if (
          item.builtin !== undefined ||
          !origin.commit ||
          !identity ||
          identity[1] !== origin.owner ||
          identity[2] !== origin.repo ||
          !/^[a-f0-9]{64}$/.test(item.digest)
        )
          throw Error('Invalid theme catalog source');
        ['version', 'author', 'license', 'description'].forEach(function (key) {
          if (
            typeof item[key] !== 'string' ||
            !item[key] ||
            item[key].length > (key === 'description' ? 2000 : 200)
          )
            throw Error('Invalid theme catalog details');
        });
      }
      if (
        item.packageSize !== undefined &&
        (typeof item.packageSize !== 'number' ||
          item.packageSize % 1 !== 0 ||
          item.packageSize < 0 ||
          item.packageSize > 25165824)
      )
        throw Error('Invalid theme package size');
      ['has4k', 'hasVideo'].forEach(function (key) {
        if (item[key] !== undefined && typeof item[key] !== 'boolean')
          throw Error('Invalid theme media metadata');
      });
      entries.push(item);
    });
    return entries;
  }
  function catalog(signal, onLocal) {
    var local,
      project =
        'https://raw.githubusercontent.com/Razdva122/clean-your-tv-lg-webos/';
    function cancelled() {
      if (signal && signal.cancelled) throw Error('Cancelled');
    }
    return Promise.resolve()
      .then(function () {
        cancelled();
        return registry();
      })
      .then(function () {
        cancelled();
        return data.request('theme-catalog.json', 65536, true, signal);
      })
      .then(function (bytes) {
        cancelled();
        var bundled = catalogEntries(bytes);
        if (onLocal) onLocal(bundled);
        local = bundled;
        return data.request(
          'https://api.github.com/repos/Razdva122/clean-your-tv-lg-webos/git/ref/heads/main',
          65536,
          false,
          signal
        );
      })
      .then(function (bytes) {
        cancelled();
        var ref = JSON.parse(data.decode(bytes)),
          commit = ref && ref.object;
        if (
          !ref ||
          ref.ref !== 'refs/heads/main' ||
          !commit ||
          commit.type !== 'commit' ||
          !/^[a-f0-9]{40}$/.test(commit.sha)
        )
          throw Error('Invalid theme catalog commit');
        var base = project + commit.sha + '/launcher/';
        return data
          .request(base + 'theme-catalog.json', 65536, false, signal)
          .then(function (bytes) {
            cancelled();
            var remote = catalogEntries(bytes),
              items = local.filter(function (item) {
                return item.builtin === true;
              });
            remote.forEach(function (item) {
              if (item.builtin !== true) {
                var prior = local.filter(function (entry) {
                  return entry.id === item.id && entry.digest === item.digest;
                })[0];
                if (prior)
                  ['packageSize', 'has4k', 'hasVideo'].forEach(function (key) {
                    if (item[key] === undefined && prior[key] !== undefined)
                      item[key] = prior[key];
                  });
                item.preview = base + item.preview;
                items.push(item);
              }
            });
            return items;
          });
      })
      .catch(function (error) {
        cancelled();
        if (error.message === 'Cancelled' || !local) throw error;
        local.notice =
          'Showing bundled themes. Live catalogue could not be refreshed.';
        return local;
      });
  }

  function remove(s) {
    var key = s.unavailable ? s.storageKey : s.digest;
    if (trial || active.digest === key)
      return Promise.reject(
        Error('Switch to another theme before removing this version')
      );
    return root.ThemeStore.remove(key).then(emit);
  }
  root.ThemeManager = {
    start: start,
    preloadBundledAppearance: preloadBundledAppearance,
    abortBundledAppearance: abortBundledAppearance,
    list: list,
    preview: preview,
    current: current,
    begin: function (item, immediate) {
      return begin(item, immediate);
    },
    selectInstalled: selectInstalled,
    cancel: cancel,
    confirm: confirm,
    install: install,
    installEnvelope: installEnvelope,
    catalog: catalog,
    remove: remove,
    resolve: function (url, signal) {
      return start()
        .then(environment)
        .then(function () {
          return data.resolve(url, signal);
        });
    },
    remaining: function () {
      return trial
        ? Math.max(0, Math.ceil((trial.expires - Date.now()) / 1000))
        : 0;
    },
    reset: function () {
      generation++;
      if (trial) clearTimeout(trial.timer);
      trial = null;
      recover('Classic restored');
    },
    choiceKey: choiceKey,
    trialKey: trialKey
  };
  // The website keeps its gallery choice outside the installed theme library.
  if (root.CYTV_BROWSER_PREVIEW === true)
    root.ThemeManager.showBrowserPreview = function (item, envelope) {
      return start()
        .then(environment)
        .then(function () {
          var pack = data.unpackEnvelope(envelope, homeVersion);
          if (
            pack.digest !== item.digest ||
            data.verify(pack, homeVersion).manifest.id !== item.id
          )
            throw Error('Reviewed theme identity does not match.');
          return begin(item, true, pack).then(confirm);
        });
    };
})(this);
