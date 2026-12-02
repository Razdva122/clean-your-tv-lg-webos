// Keep the canonical Home behind an external CARD when Ribbon handles Home.
window.installRibbonHomeEntry = function (
  callLuna,
  labEvent,
  snapshot,
  edit,
  focusTile,
  saveOrder,
  hideTile
) {
  'use strict';
  var native = window.webOSSystem || window.PalmSystem;
  if (!native || typeof native.activate !== 'function') return;
  var noRoot = window.NoRootRibbon;
  var popup = noRoot ? noRoot.popupId : 'com.cleanyourtv.root.ribbon.popup';
  var launcher = 'luna://com.webos.applicationManager/launch';
  var preloaded = false;
  var delegated = false,
    revision = Date.now(),
    handoff = null;
  var activeShow = 0,
    activeSource = null,
    ownerEpoch = 0,
    permitUntil = 0,
    underlayTimer;
  // A new CARD can outlive or be recreated independently of a resident popup.
  // Persist only the command counter, including across a backwards clock change.
  var counterKey = 'tvhome.root.ribbon.sequence.v1';
  var previous = 0;
  var canOrder = true;
  try {
    if (!noRoot && window.localStorage) {
      previous = Number(window.localStorage.getItem(counterKey));
      if (Number.isSafeInteger(previous) && previous > 0) {
        revision = Math.max(revision, previous + 1);
        var nav = window.performance && window.performance.timing;
        permitUntil =
          Math.min(Date.now(), (nav && nav.navigationStart) || Date.now()) +
          2000;
      }
    }
  } catch (_) {
    canOrder = false;
  }
  function nextCommand() {
    var value = ++revision;
    try {
      if (window.localStorage)
        window.localStorage.setItem(counterKey, String(value));
    } catch (_) {
      canOrder = false;
    }
    return value;
  }
  function delegate(value) {
    delegated = value;
    var surface = document.getElementById('homeSurface');
    if (surface) {
      if (value) surface.setAttribute('data-root-ribbon-delegated', '');
      else surface.removeAttribute('data-root-ribbon-delegated');
    }
  }
  function context(done, epoch) {
    if (labEvent)
      return done({ content: labEvent.content, ribbonVisible: false });
    callLuna(
      'luna://com.cleanyourtv.root.preview.service/status',
      epoch
        ? { presentation: 'context', epoch: epoch }
        : { presentation: 'context' },
      function (reply) {
        if (reply && reply.returnValue === true && reply.result)
          done(reply.result);
        else done({ unavailable: true, errorCode: reply && reply.errorCode });
      },
      // A new physical Home can arrive while the prior owned window is closing.
      epoch ? 12000 : 1800
    );
  }
  function showFull() {
    if (pending && typeof pending.ribbonEdit === 'string' && ribbon())
      focusTile(pending.ribbonEdit, pending.ribbonSlot);
    native.activate();
    openAction();
  }
  function verifyRetired(transfer) {
    if (handoff !== transfer || transfer.checking) return;
    clearTimeout(transfer.timer);
    transfer.checking = true;
    context(function (state) {
      if (handoff !== transfer) return;
      transfer.checking = false;
      var remaining = permitUntil - Date.now();
      if (
        state.ribbonVisible === false &&
        (transfer.ack || remaining <= 0 || remaining > 2000)
      ) {
        handoff = null;
        delegate(false);
        if (
          transfer.activate &&
          (!transfer.source || state.source === transfer.source)
        )
          showFull();
        return;
      }
      // A transport loss must not leave the full strip permanently hidden.
      // Retry the same idempotent retirement; a SAM reply alone cannot release it.
      transfer.timer = setTimeout(function () {
        sendRetirement(transfer);
      }, transfer.delay);
      transfer.delay = Math.min(3000, transfer.delay * 2);
    });
  }
  function sendRetirement(transfer) {
    if (handoff !== transfer) return;
    callLuna(
      launcher,
      { id: popup, params: { ribbonDismiss: transfer.ticket } },
      function () {
        verifyRetired(transfer);
      },
      2500
    );
  }
  function retire(activate, source) {
    clearTimeout(underlayTimer);
    activeShow = 0;
    if (handoff) {
      if (activate && (!handoff.activate || !source)) handoff.source = source;
      handoff.activate = handoff.activate || activate;
      return;
    }
    handoff = {
      ticket: nextCommand(),
      activate: activate,
      source: source,
      delay: 250
    };
    sendRetirement(handoff);
  }
  function failedShow(ticket) {
    if (!activeShow || activeShow !== ticket || handoff) return;
    context(function (state) {
      if (activeShow !== ticket || handoff) return;
      var same =
        activeSource && state.source === activeSource && state.content === true;
      retire(!!same && state.ribbonVisible === false, activeSource);
    });
  }
  function watchUnderlay(epoch, delay) {
    function current() {
      return (
        epoch && epoch === ownerEpoch && activeShow && activeSource && !handoff
      );
    }
    if (!current()) return;
    clearTimeout(underlayTimer);
    underlayTimer = setTimeout(function () {
      if (!current()) return;
      context(function (state) {
        if (!current()) return;
        if (typeof state.ribbonVisible !== 'boolean') {
          return watchUnderlay(epoch, Math.min(5000, (delay || 750) * 2));
        }
        if (state.ribbonVisible === true) {
          if (
            state.content === false ||
            (state.content === true && state.source !== activeSource)
          ) {
            callLuna(
              'luna://com.cleanyourtv.root.preview.service/enable',
              { presentation: 'retire', epoch: epoch, source: activeSource },
              function (reply) {
                if (!current()) return;
                if (reply && reply.errorCode === 'presentation-owner-lost') {
                  ownerEpoch = 0;
                  return;
                }
                watchUnderlay(epoch);
              },
              10000
            );
            return;
          }
        } else {
          var remaining = permitUntil - Date.now();
          if (remaining <= 0 || remaining > 2000) {
            // A stopped popup must not be relaunched to dismiss it.
            activeShow = 0;
            delegate(false);
            return;
          }
        }
        watchUnderlay(epoch);
      });
    }, delay || 750);
  }
  function readyToShow(ticket) {
    if (!activeShow || activeShow !== ticket || handoff) return;
    var current = revision;
    context(function (state) {
      if (current !== revision || activeShow !== ticket || handoff) return;
      if (
        !ribbon() ||
        state.content !== true ||
        (activeSource && state.source !== activeSource)
      ) {
        failedShow(ticket);
        return;
      }
      // The renderer is ready. This short permit bounds only the final SAM
      // delivery, never localization, theme loading or cold renderer startup.
      permitUntil = Date.now() + 2000;
      var epoch = ownerEpoch;
      callLuna(
        launcher,
        { id: popup, params: { ribbonPresent: ticket, expires: permitUntil } },
        function () {
          watchUnderlay(epoch);
        },
        2000
      );
    });
  }
  function ribbon() {
    var theme = window.ThemeManager && ThemeManager.current();
    return (
      window.RootLauncherRendered &&
      theme &&
      !theme.trial &&
      theme.id === 'builtin:ribbon'
    );
  }
  function params(detail) {
    if (typeof detail === 'string') {
      try {
        detail = JSON.parse(detail);
      } catch (_) {
        return null;
      }
    }
    return detail == null
      ? {}
      : typeof detail === 'object' && !Array.isArray(detail)
        ? detail
        : null;
  }
  // Only the latest displayed popup may replace its exact visible order.
  var session = null;
  function layoutForPopup(undo) {
    var layout = snapshot();
    session = null;
    if (window.crypto && window.crypto.getRandomValues) {
      var bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      var token = Array.prototype.map
        .call(bytes, function (b) {
          return ('0' + b.toString(16)).slice(-2);
        })
        .join('');
      session = { token: token, ids: cardIds(layout), undo: undo };
      layout.token = token;
    }
    return layout;
  }
  function cardIds(layout) {
    return layout.cards.map(function (card) {
      return card[0];
    });
  }
  function receiveOrder(request) {
    if (!session || !request || request.token !== session.token) return;
    var previous = session;
    session = null;
    var ids = request.ids;
    var accepted = false;
    var undo;
    if (
      ribbon() &&
      Object.keys(request).length === 2 &&
      JSON.stringify(previous.ids) === JSON.stringify(cardIds(snapshot()))
    ) {
      if (previous.ids.indexOf(request.hide) >= 0) {
        undo = hideTile(request.hide);
        accepted = typeof undo === 'function';
      } else if (request.undo === true && previous.undo) {
        accepted = previous.undo();
        if (!accepted) undo = previous.undo;
      } else if (
        Array.isArray(ids) &&
        ids.length === previous.ids.length &&
        ids.every(function (id) {
          return typeof id === 'string';
        }) &&
        JSON.stringify(ids.slice().sort()) ===
          JSON.stringify(previous.ids.slice().sort())
      ) {
        accepted = saveOrder(ids);
      }
    }
    callLuna(
      launcher,
      {
        id: popup,
        params: {
          ribbonSaved: previous.token,
          accepted: accepted,
          ribbonLayout: layoutForPopup(undo)
        }
      },
      function () {},
      2500
    );
  }
  var relaunch = window.createRibbonHomeEntry({
    eligible: function () {
      return ribbon();
    },
    homeRequest: noRoot && noRoot.homeRequest,
    context: function (callback, detail, fallback) {
      if (noRoot) return noRoot.context(callLuna, callback, detail, fallback);
      if (labEvent) return callback(labEvent.content);
      var current = nextCommand();
      ownerEpoch = current;
      context(function (state) {
        if (revision !== current) return;
        if (
          state.errorCode === 'presentation-retiring' ||
          state.errorCode === 'presentation-owner-lost' ||
          (state.unavailable && activeShow)
        )
          return;
        if (state.ribbonVisible) {
          delegate(true);
          if (state.content === true && activeShow) {
            activeSource = state.source;
            watchUnderlay(current);
          }
        }
        callback(
          state.content === true,
          null,
          state.source,
          null,
          state.ribbonVisible
        );
      }, current);
    },
    launch: function (callback, session, source, params) {
      if (!noRoot) {
        activeSource = source;
        activeShow = nextCommand();
        if (!canOrder) {
          activeShow = 0;
          return callback(false);
        }
        delegate(true);
      }
      var detail = { ribbonLayout: layoutForPopup() };
      if (!noRoot) detail.ribbonSequence = activeShow;
      if (noRoot) {
        var token = detail.ribbonLayout.token;
        if (!token || !Number.isSafeInteger(source)) return callback(false);
        var expires = Date.now() + 4500;
        detail.ribbonSession = session;
        detail.ribbonDisplay = { token: token, expires: expires };
        var settled = false;
        callLuna(
          'luna://com.gathin.tvhome.renewal/waitRibbonDisplay',
          {
            token: token,
            expires: expires,
            session: session,
            source: source,
            generation: params.cytvHome.generation
          },
          function (result) {
            settled = true;
            callback(result.returnValue === true && result.shown === true);
          },
          5000
        );
        if (settled) return;
      }
      callLuna(
        launcher,
        { id: popup, params: detail },
        function (reply) {
          if (!noRoot) {
            if (reply.returnValue !== true && source)
              failedShow(detail.ribbonSequence);
            else callback(reply.returnValue === true);
          }
        },
        2500
      );
    },
    activate: function () {
      session = null;
      if (!noRoot && delegated) {
        var fullRibbon = ribbon();
        retire(fullRibbon);
        if (!fullRibbon) showFull();
      } else showFull();
    }
  });
  function requestedAction(detail) {
    if (!detail) return null;
    var count = Object.keys(detail).length;
    if (
      count === 2 &&
      typeof detail.ribbonEdit === 'string' &&
      detail.ribbonEdit.length <= 256 &&
      typeof detail.ribbonSlot === 'number' &&
      Math.floor(detail.ribbonSlot) === detail.ribbonSlot &&
      detail.ribbonSlot >= 0 &&
      detail.ribbonSlot < 400
    )
      return detail;
    if (count !== 1) return null;
    if (
      detail.ribbonSettings === true ||
      detail.ribbonEdit === null ||
      (typeof detail.ribbonEdit === 'string' && detail.ribbonEdit.length <= 256)
    )
      return detail;
    return null;
  }
  var pending = requestedAction(params(native.launchParams));
  function openAction() {
    if (handoff || !pending || document.hidden || !window.RootLauncherRendered)
      return;
    var action = pending;
    // Let visibility/relaunch handlers finish restoring normal focus first.
    setTimeout(function () {
      if (handoff || pending !== action || document.hidden) return;
      pending = null;
      if (!ribbon()) return;
      if (action.ribbonSettings) window.RenewalPanel.open(false);
      else edit(action.ribbonEdit, action.ribbonSlot);
    }, 0);
  }
  document.addEventListener(
    'webOSRelaunch',
    function (event) {
      var detail = params(event.detail);
      if (
        detail &&
        Object.prototype.hasOwnProperty.call(detail, 'ribbonSave')
      ) {
        event.stopImmediatePropagation();
        receiveOrder(detail.ribbonSave);
        return;
      }
      if (
        !noRoot &&
        detail &&
        Object.prototype.hasOwnProperty.call(detail, 'ribbonDismissed')
      ) {
        event.stopImmediatePropagation();
        if (handoff && handoff.ticket === detail.ribbonDismissed) {
          handoff.ack = true;
          verifyRetired(handoff);
        }
        return;
      }
      if (
        !noRoot &&
        detail &&
        Object.prototype.hasOwnProperty.call(detail, 'ribbonFailed')
      ) {
        event.stopImmediatePropagation();
        failedShow(detail.ribbonFailed);
        return;
      }
      if (
        !noRoot &&
        detail &&
        Object.prototype.hasOwnProperty.call(detail, 'ribbonReady')
      ) {
        event.stopImmediatePropagation();
        readyToShow(detail.ribbonReady);
        return;
      }
      if (!noRoot && detail && (detail.ribbonPreload || detail.preload)) return;
      if (handoff) clearTimeout(handoff.timer);
      handoff = null;
      ownerEpoch = 0;
      clearTimeout(underlayTimer);
      ++revision;
      if (noRoot) session = null;
      pending = requestedAction(detail);
      relaunch(labEvent ? labEvent.read(detail) : detail);
      openAction();
    },
    true
  );
  function preload() {
    if (preloaded || document.hidden || !ribbon()) return;
    preloaded = true;
    function send(session) {
      var detail = { ribbonPreload: true, ribbonLayout: snapshot() };
      if (noRoot) detail.ribbonSession = session;
      callLuna(
        launcher,
        {
          id: popup,
          preload: 'full',
          params: detail
        },
        function (reply) {
          if (reply.returnValue !== true) preloaded = false;
        },
        2500
      );
    }
    if (noRoot) {
      callLuna(
        'luna://com.gathin.tvhome.renewal/ribbonPresentationContext',
        {},
        function (reply) {
          if (
            !reply ||
            reply.returnValue !== true ||
            typeof reply.session !== 'string' ||
            !/^[a-f0-9]{32}$/.test(reply.session) ||
            document.hidden ||
            !ribbon()
          ) {
            preloaded = false;
            return;
          }
          send(reply.session);
        },
        2500
      );
    } else send();
  }
  document.addEventListener('home-theme-change', preload);
  function resume() {
    openAction();
    preload();
  }
  function checkUnderlay() {
    if (noRoot || !delegated || document.hidden) return;
    if (handoff) {
      verifyRetired(handoff);
      return;
    }
    var current = revision;
    context(function (state) {
      if (revision === current && delegated && state.homeCard) retire(false);
    });
  }
  if (!noRoot) {
    document.addEventListener('visibilitychange', checkUnderlay);
    if (window.addEventListener)
      window.addEventListener('focus', checkUnderlay);
  }
  if (!noRoot && !labEvent) {
    // Mask synchronously, before the first full Ribbon render. A surviving
    // popup must relinquish the strip even if this CARD has just been recreated.
    delegate(true);
    var initialRevision = revision;
    context(function (state) {
      if (initialRevision !== revision) return;
      if (
        state.ribbonVisible ||
        (previous > 0 && state.ribbonVisible !== false)
      )
        retire(false);
      else if (previous > 0) {
        if (permitUntil > Date.now() && permitUntil <= Date.now() + 2000)
          retire(false);
        else delegate(false);
      } else delegate(false);
    });
  }
  document.addEventListener('visibilitychange', resume);
  document.addEventListener('ribbon-rendered', resume);
};
