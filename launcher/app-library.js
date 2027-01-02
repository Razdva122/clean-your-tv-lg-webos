/* Persistent screen layout, independent of the TV's installed-app inventory. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.AppLibrary = factory();
})(this, function () {
  'use strict';
  var KEY = 'tvhome.layout';
  var CATALOG_LIMIT = 200;
  var internal = [
    'com.gathin.tvhome',
    'com.gathin.tvhome.ribbon',
    'com.local.nativehome',
    'com.cleanyourtv.root.preview',
    'com.cleanyourtv.updater',
    'io.github.razdva122.cytvinstaller'
  ];
  var pickerExcluded = [
    'com.sdk.ares.hostedapp',
    'com.cleanyourtv.root.updater'
  ];
  function idSet(ids) {
    var set = Object.create(null);
    ids.forEach(function (id) {
      set[id] = true;
    });
    return set;
  }
  function indexApps(apps) {
    var byId = Object.create(null);
    apps.forEach(function (app) {
      if (!byId[app.id]) byId[app.id] = app;
    });
    return byId;
  }
  function unique(ids) {
    var seen = idSet(internal);
    return ids.filter(function (id) {
      if (typeof id !== 'string' || seen[id]) return false;
      seen[id] = true;
      return true;
    });
  }
  function clean(apps) {
    var seen = Object.create(null);
    return apps
      .filter(function (a) {
        // Apply the same visibility rule to raw, service-normalized and saved catalogs.
        // LG may mark its installed tuner hidden; never synthesize a missing tuner.
        if (
          !a ||
          typeof a.id !== 'string' ||
          !a.id ||
          typeof a.title !== 'string' ||
          (a.id !== 'com.webos.app.livetv' &&
            (a.hidden || a.visible === false)) ||
          internal.indexOf(a.id) >= 0 ||
          seen[a.id]
        )
          return false;
        seen[a.id] = true;
        return true;
      })
      .slice(0, CATALOG_LIMIT)
      .map(function (a) {
        return {
          id: a.id,
          title: a.title.slice(0, 256),
          icon: typeof a.icon === 'string' ? a.icon : '',
          iconColor: a.iconColor || a.bgColor || ''
        };
      });
  }
  function confirmedIds(ids, apps) {
    if (!Array.isArray(ids) || ids.length > 300) return null;
    var seen = Object.create(null);
    for (var i = 0; i < ids.length; i++) {
      var id = ids[i];
      if (typeof id !== 'string' || !id || id.length > 256 || seen[id])
        return null;
      seen[id] = true;
    }
    return apps.every(function (app) {
      return app && typeof app.id === 'string' && seen[app.id];
    })
      ? seen
      : null;
  }
  // A full page of discoveries is not proof that older tiles were removed.
  // Keep the latest metadata, reserving room for saved choices before truncation.
  function mergeCatalog(fresh, prior, positions, hidden, installed) {
    var updated = indexApps(fresh);
    var merged = fresh.concat(
      prior.filter(function (app) {
        return !updated[app.id] && (!installed || installed[app.id]);
      })
    );
    if (merged.length <= CATALOG_LIMIT) return merged;
    var pinned = idSet(positions),
      concealed = idSet(hidden);
    var visible = [],
      restorable = [],
      other = [];
    merged.forEach(function (app) {
      if (concealed[app.id]) restorable.push(app);
      else if (pinned[app.id]) visible.push(app);
      else other.push(app);
    });
    return visible.concat(restorable, other).slice(0, CATALOG_LIMIT);
  }
  function inputId(id) {
    return /^input:[A-Za-z0-9_.-]{1,250}$/.test(id);
  }
  function replaceFallbackIcons(apps, packaged, fallbackIcon) {
    if (!fallbackIcon) return;
    var icons = Object.create(null);
    packaged.forEach(function (app) {
      if (app.icon && app.icon !== fallbackIcon) icons[app.id] = app.icon;
    });
    apps.forEach(function (app) {
      if ((!app.icon || app.icon === fallbackIcon) && icons[app.id])
        app.icon = icons[app.id];
    });
  }
  var usageKey = 'tvhome.usage.v1';
  function readUsage(storage) {
    var usage;
    try {
      usage = JSON.parse(storage.getItem(usageKey));
    } catch (_) {}
    return {
      enabled: !!usage && usage.enabled === true,
      counts:
        usage &&
        usage.counts &&
        typeof usage.counts === 'object' &&
        !Array.isArray(usage.counts)
          ? usage.counts
          : {}
    };
  }
  function writeUsage(storage, enabled, counts) {
    var value = JSON.stringify({ enabled: enabled, counts: counts });
    storage.setItem(usageKey, value);
    if (storage.getItem(usageKey) !== value)
      throw Error('Usage preference not saved');
  }
  function initialPositions(first, apps) {
    var sorted = apps.slice().sort(function (a, b) {
      return a.title.localeCompare(b.title);
    });
    return unique(
      first.concat(
        sorted.map(function (app) {
          return app.id;
        })
      )
    );
  }
  function parseLayout(raw) {
    var saved = JSON.parse(raw);
    if (
      !saved ||
      saved.version !== 1 ||
      !Array.isArray(saved.ids) ||
      !Array.isArray(saved.hidden) ||
      !Array.isArray(saved.catalog)
    )
      throw Error('Invalid saved layout');
    return saved;
  }
  function create(storage, inventory, config, readInputs, packaged) {
    var catalog = clean(inventory),
      hidden = unique(config.hiddenApps || []),
      ids,
      saved,
      showAddApp = true,
      catalogConfirmed = false;
    var usage = readUsage(storage),
      usageSorted = usage.enabled,
      counts = Object.create(null);
    try {
      var raw = storage.getItem(KEY);
      saved = raw === null ? null : parseLayout(raw);
    } catch (_) {
      saved = null;
    }
    if (saved) {
      showAddApp = saved.showAddApp !== false;
      catalogConfirmed = saved.catalogConfirmed === true;
      hidden = unique(saved.hidden);
      ids = unique(saved.ids);
      var prior = clean(saved.catalog);
      catalog = catalogConfirmed
        ? prior
        : mergeCatalog(catalog, prior, ids, hidden);
    } else {
      var legacy;
      try {
        legacy = JSON.parse(storage.getItem('tvhome.order'));
      } catch (_) {}
      var first =
        legacy &&
        legacy.dock === (config.dockApps || []).join(',') &&
        Array.isArray(legacy.ids)
          ? legacy.ids
          : (config.dockApps || []).slice(0, config.columns || 4);
      ids = initialPositions(first, catalog);
    }
    var awaitingFirstCatalog = !saved && !legacy && !catalog.length,
      packagedDefaults = !saved && !legacy && catalog.length > 0;
    if (packaged && packaged.fallbackIcon)
      replaceFallbackIcons(
        catalog,
        clean(packaged.apps),
        packaged.fallbackIcon
      );
    catalog.forEach(function (app) {
      var count = usage.counts[app.id];
      if (Number.isSafeInteger(count) && count > 0) counts[app.id] = count;
    });
    function saveUsage(enabled, launchedId) {
      var next = Object.create(null);
      catalog.forEach(function (app) {
        var count = counts[app.id] || 0;
        if (app.id === launchedId && count < Number.MAX_SAFE_INTEGER) count++;
        if (count) next[app.id] = count;
      });
      writeUsage(storage, enabled, next);
      counts = next;
      usageSorted = enabled;
    }
    function inputTiles() {
      return (readInputs ? readInputs() : [])
        .filter(function (input) {
          return input.source && inputId('input:' + input.appId);
        })
        .map(function (input) {
          return {
            id: 'input:' + input.appId,
            title: input.label,
            input: input
          };
        });
    }
    function find(items, id) {
      for (var i = 0; i < items.length; i++) {
        if (items[i].id === id) return items[i];
      }
    }
    function visibleIds(byId) {
      var concealed = idSet(hidden);
      return ids.filter(function (id) {
        return byId[id] && !concealed[id];
      });
    }
    function visible() {
      var byId = indexApps(catalog.concat(inputTiles()));
      return visibleIds(byId).map(function (id) {
        return byId[id];
      });
    }
    function addMany(selection) {
      var byId = indexApps(catalog.concat(inputTiles()));
      if (
        !Array.isArray(selection) ||
        !selection.length ||
        selection.some(function (id) {
          return (
            typeof id !== 'string' ||
            !byId[id] ||
            pickerExcluded.indexOf(id) >= 0
          );
        })
      )
        throw Error('app-unavailable');
      var added = idSet(selection);
      save(
        visibleIds(byId).concat(selection),
        hidden.filter(function (id) {
          return !added[id];
        })
      );
    }
    function ordered(dockSize) {
      var apps = visible();
      if (!usageSorted) return apps;
      var rank = [];
      for (var i = dockSize; i < apps.length; i++) {
        if (!apps[i].input) rank.push(i);
      }
      var sorted = rank
        .slice()
        .sort(function (a, b) {
          return (counts[apps[b].id] || 0) - (counts[apps[a].id] || 0) || a - b;
        })
        .map(function (i) {
          return apps[i];
        });
      rank.forEach(function (position, i) {
        apps[position] = sorted[i];
      });
      return apps;
    }
    function commit(nextIds, nextHidden, options) {
      nextIds = unique(nextIds);
      nextHidden = unique(nextHidden);
      // An EIM snapshot can be unavailable during a layout edit. Retain any
      // pinned input that was not rendered and therefore could not be edited.
      ids.forEach(function (id, index) {
        if (
          inputId(id) &&
          nextIds.indexOf(id) < 0 &&
          nextHidden.indexOf(id) < 0
        )
          nextIds.splice(index, 0, id);
      });
      if (
        (nextIds.length > CATALOG_LIMIT && nextIds.some(inputId)) ||
        (nextHidden.length > CATALOG_LIMIT && nextHidden.some(inputId))
      )
        throw Error('invalid-layout-size');
      var state = {
        version: 1,
        ids: nextIds,
        hidden: nextHidden,
        catalog: options.catalog,
        showAddApp: options.showAddApp
      };
      if (options.confirmed) state.catalogConfirmed = true;
      // Keep damaged data available for recovery, including if it changed after startup.
      var raw = storage.getItem(KEY);
      if (raw !== null) parseLayout(raw);
      var serialized = JSON.stringify(state);
      if (serialized !== raw) {
        storage.setItem(KEY, serialized);
        if (storage.getItem(KEY) !== serialized)
          throw Error('Layout not saved');
      }
      // Commit memory only after the layout is confirmed in storage.
      awaitingFirstCatalog = false;
      packagedDefaults = false;
      ids = state.ids;
      hidden = state.hidden;
      showAddApp = state.showAddApp;
      catalog = state.catalog;
      catalogConfirmed = options.confirmed;
    }
    function save(nextIds, nextHidden, nextShowAddApp) {
      commit(nextIds, nextHidden, {
        showAddApp: nextShowAddApp === undefined ? showAddApp : nextShowAddApp,
        catalog: catalog,
        confirmed: catalogConfirmed
      });
    }
    return {
      visible: visible,
      ordered: ordered,
      usageSorted: function () {
        return usageSorted;
      },
      setUsageSort: function (enabled) {
        saveUsage(enabled === true);
      },
      recordLaunch: function (id) {
        if (usageSorted) saveUsage(true, id);
      },
      firstInput: function () {
        for (var i = 0; i < ids.length; i++) {
          var id = ids[i];
          if (hidden.indexOf(id) >= 0) continue;
          if (inputId(id)) return id;
          if (find(catalog, id)) return null;
        }
        return null;
      },
      input: function (id) {
        var tile = find(inputTiles(), id);
        return tile && tile.input;
      },
      showAddApp: function () {
        return showAddApp;
      },
      setShowAddApp: function (value) {
        if (typeof value !== 'boolean')
          throw Error('invalid-add-app-visibility');
        save(ids, hidden, value);
      },
      hidden: function () {
        return hidden.slice();
      },
      available: function () {
        var items = catalog.concat(inputTiles());
        var shown = idSet(visibleIds(indexApps(items)));
        return items
          .filter(function (a) {
            return !shown[a.id] && pickerExcluded.indexOf(a.id) < 0;
          })
          .sort(function (a, b) {
            return a.title.localeCompare(b.title);
          });
      },
      save: save,
      addMany: addMany,
      add: function (id) {
        addMany([id]);
      },
      refresh: function (apps, installedIds, initializeFromTV) {
        // TV queries can return only part of the installed inventory. Absence
        // from a response must not erase saved tiles or apps hidden from Home.
        // Preserve packaged/embedded icons, but refresh expiring remote URLs.
        var previous = indexApps(catalog);
        var embedded =
          /^data:image\/(?:png|jpeg|webp);base64,[A-Za-z0-9+/]+={0,2}$/;
        var updates = clean(apps).map(function (a) {
          var old = previous[a.id];
          if (
            old &&
            old.icon &&
            (!a.icon ||
              (!/^https?:\/\//i.test(old.icon) && !embedded.test(a.icon)))
          )
            a.icon = old.icon;
          return a;
        });
        var authoritative = confirmedIds(installedIds, apps);
        // A Chooser snapshot can populate an untouched grid in memory. It
        // cannot confirm removals, persist a partial list or replace edits.
        if (
          typeof window !== 'undefined' &&
          window.CYTVChooser &&
          awaitingFirstCatalog &&
          updates.length &&
          storage.getItem(KEY) === null
        ) {
          ids = initialPositions(ids, updates);
          awaitingFirstCatalog = false;
        }
        function retained(id) {
          return inputId(id) || authoritative[id];
        }
        // An untouched packaged grid may belong to a different inventory.
        // Seed it once if the first complete TV reply removes every position.
        var initialize =
          initializeFromTV &&
          (awaitingFirstCatalog ||
            (packagedDefaults && authoritative && !ids.some(retained)));
        if (initialize) {
          // An empty observation must not become a saved, intentionally empty layout.
          if (
            !authoritative ||
            !updates.length ||
            storage.getItem(KEY) !== null
          )
            return;
        }
        var positions = initialize ? initialPositions(ids, updates) : ids;
        var next = mergeCatalog(
          updates,
          catalog,
          positions,
          hidden,
          authoritative
        );
        if (!authoritative) {
          catalog = next;
          return;
        }
        commit(positions.filter(retained), hidden.filter(retained), {
          showAddApp: showAddApp,
          catalog: next,
          confirmed: true
        });
      }
    };
  }
  // Interpret service data independently of bridge lifetime, deadlines and retries.
  function inventoryReply(raw, root, catalogToken) {
    var result;
    try {
      result = JSON.parse(raw);
    } catch (_) {
      return null;
    }
    if (!result) return null;
    if (
      result.returnValue === false &&
      result.errorText === 'Home Helper did not respond' &&
      result.diagnostic &&
      result.diagnostic.component === 'home' &&
      ['ENOENT', 'TIMEOUT'].indexOf(result.diagnostic.code) >= 0
    )
      return { helperUnavailable: true };
    if (result.returnValue !== true) return null;
    var token =
      root &&
      typeof result.catalogToken === 'string' &&
      /^[a-f0-9]{64}$/.test(result.catalogToken)
        ? result.catalogToken
        : undefined;
    if (token && token === catalogToken && result.unchanged === true)
      return { apps: null, token: token };
    if (!Array.isArray(result.apps)) return null;
    // Confirm against the raw page before filtering utilities and hidden apps.
    return {
      apps: clean(result.apps),
      installedIds: confirmedIds(result.installedIds, result.apps)
        ? result.installedIds
        : undefined,
      token: token
    };
  }
  function installed(callback, priorityIds, catalogToken) {
    var bridge,
      timer,
      done = false,
      generation = 0;
    var root = !!document.querySelector('script[src="root-settings.js"]');
    function cancel() {
      clearTimeout(timer);
      if (bridge)
        try {
          bridge.cancel();
        } catch (_) {}
    }
    function finish(apps, installedIds, token) {
      if (done) return;
      done = true;
      cancel();
      callback(apps, installedIds, token);
    }
    function read(fallback, retried) {
      var request = ++generation;
      cancel();
      function failed() {
        if (done || request !== generation) return;
        if (!root && !fallback) read(true);
        else finish(null);
      }
      timer = setTimeout(failed, fallback ? 6000 : 12000);
      try {
        bridge = new PalmServiceBridge();
        bridge.onservicecallback = function (raw) {
          if (done || request !== generation) return;
          var reply = inventoryReply(raw, root, catalogToken);
          if (!reply) failed();
          else if (!reply.helperUnavailable)
            finish(reply.apps, reply.installedIds, reply.token);
          else if (fallback && !retried) read(true, true);
          else failed();
        };
        // A cross-package LS2 refusal need not block the existing native reader.
        var service = root
          ? 'com.cleanyourtv.root.preview.service'
          : fallback
            ? 'com.gathin.tvhome.renewal'
            : 'com.local.nativehome.service';
        var payload = {};
        if (root && priorityIds) payload.priorityIds = priorityIds;
        if (root && catalogToken) payload.catalogToken = catalogToken;
        bridge.call('luna://' + service + '/listApps', JSON.stringify(payload));
      } catch (_) {
        failed();
      }
    }
    if (root && typeof window !== 'undefined' && window.CYTVChooser) {
      window.CYTVChooser.apps(clean, priorityIds || [], finish);
      return;
    }
    read(false);
  }
  return {
    create: create,
    installed: installed,
    key: KEY,
    replaceFallbackIcons: replaceFallbackIcons,
    setUsageSort: function (storage, enabled) {
      writeUsage(storage, enabled, readUsage(storage).counts);
    }
  };
});
