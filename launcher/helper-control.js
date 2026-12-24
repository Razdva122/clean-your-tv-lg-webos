/* Manual Helper entry shares Home's TV UI; boot launches never open this panel. */
(window.HomeI18n
  ? window.HomeI18n.ready
  : function (f) {
      f();
    })(function () {
  (function () {
    'use strict';
    var panel,
      buttons,
      status,
      details,
      diagnostic,
      startRequest,
      previous,
      index = 0,
      busy = false,
      generation = 0;
    function t(s) {
      return window.HomeI18n ? window.HomeI18n.t(s) : s;
    }
    function rpc(uri, p, cb) {
      var bridge,
        done = false,
        timer = setTimeout(function () {
          finish(null, 'timeout');
        }, 6000);
      function finish(r, outcome) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (bridge)
          try {
            bridge.cancel();
          } catch (_) {}
        cb(r, outcome);
      }
      try {
        bridge = new PalmServiceBridge();
        bridge.onservicecallback = function (raw) {
          var r;
          try {
            r = JSON.parse(raw);
          } catch (_) {
            finish(null, 'invalid-json');
            return;
          }
          finish(
            r,
            !r ||
              typeof r !== 'object' ||
              Array.isArray(r) ||
              typeof r.returnValue !== 'boolean'
              ? 'invalid-response'
              : r.returnValue
                ? 'success'
                : 'rejected'
          );
        };
        bridge.call(uri, JSON.stringify(p));
      } catch (_) {
        finish(null, 'transport-error');
      }
    }
    // This allowlist describes only replies observed by this panel's existing calls.
    function safeStatus(r, outcome, home) {
      var result = { outcome: outcome, errorCode: null, returnValue: null };
      if (
        r &&
        typeof r.errorCode === 'number' &&
        isFinite(r.errorCode) &&
        Math.floor(r.errorCode) === r.errorCode &&
        Math.abs(r.errorCode) <= 2147483647
      )
        result.errorCode = r.errorCode;
      ['returnValue']
        .concat(home ? ['enabled'] : ['running', 'blocked'])
        .forEach(function (key) {
          result[key] = r && typeof r[key] === 'boolean' ? r[key] : null;
        });
      var detail = r && r.diagnostic;
      if (
        home &&
        outcome === 'rejected' &&
        detail &&
        detail.component === 'home' &&
        [
          'read',
          'parse',
          'write',
          'chmod',
          'rename',
          'wait',
          'authorize'
        ].indexOf(detail.operation) >= 0 &&
        [
          'INVALID_STATE',
          'ENOENT',
          'EACCES',
          'EPERM',
          'TIMEOUT',
          'BUSY',
          'CALLER_DENIED'
        ].indexOf(detail.code) >= 0
      ) {
        result.diagnostic = { operation: detail.operation, code: detail.code };
        if (
          detail.code === 'INVALID_STATE' &&
          typeof r.channelMode === 'number' &&
          r.channelMode >= 0 &&
          r.channelMode <= 4095 &&
          Math.floor(r.channelMode) === r.channelMode
        )
          result.diagnostic.channelMode = r.channelMode.toString(8);
      }
      return result;
    }
    function renderDiagnostics() {
      var home = window.NoRootHomeWindow;
      var history = home && home.focusHistory && home.focusHistory();
      if (history && history.length) diagnostic.home_focus = history;
      details.textContent = JSON.stringify(diagnostic, null, 2);
    }
    function showDiagnostics(show) {
      details.hidden = !show;
      buttons[4].textContent = t(
        show ? 'Hide diagnostics' : 'Show diagnostics'
      );
      buttons[4].setAttribute('aria-expanded', String(show));
      if (show) {
        renderDiagnostics();
        details.focus();
      } else focus(4);
    }
    function focus(i) {
      for (var n = 0; n < buttons.length; n++) {
        index = (i + n + buttons.length) % buttons.length;
        if (!buttons[index].hidden && !buttons[index].disabled) {
          buttons[index].focus();
          return;
        }
      }
    }
    function close() {
      generation++;
      busy = false;
      startRequest = null;
      panel.hidden = true;
      if (previous && previous.focus) previous.focus();
    }
    // While Home control is being checked only diagnostics stay available; Back/Exit still closes the panel.
    function checking(on) {
      [0, 2, 3].forEach(function (i) {
        buttons[i].disabled = on;
      });
      if (!on && document.activeElement !== details) focus(index);
    }
    function refresh(retried, afterRejectedStart) {
      var request = ++generation,
        startAccepted = startRequest && startRequest.outcome === 'success';
      checking(true);
      buttons[2].hidden = true;
      if (index === 2) index = 0;
      buttons[1].disabled = true;
      status.textContent = t('Checking Home control…');
      diagnostic = {
        schema: 1,
        source: 'home-helper-panel',
        helper_status: safeStatus(null, 'pending', false),
        home_status: safeStatus(null, null, true)
      };
      if (startRequest) diagnostic.start_request = startRequest;
      renderDiagnostics();
      function retry() {
        setTimeout(function () {
          if (request === generation && !panel.hidden)
            refresh(true, afterRejectedStart);
        }, 1000);
      }
      rpc(
        'luna://com.local.nativehome.service/status',
        {},
        function (r, outcome) {
          if (request !== generation || panel.hidden) return;
          diagnostic.helper_status = safeStatus(r, outcome, false);
          renderDiagnostics();
          if (outcome === 'success' && r.blocked === true) {
            if (startAccepted && !retried) return retry();
            status.textContent = t(
              'Helper was stopped for safety. Start it only when you are ready to use Home control again.'
            );
            buttons[2].hidden = false;
            checking(false);
            return;
          }
          var helperKnown =
            outcome === 'success' &&
            (r.running === undefined || typeof r.running === 'boolean');
          // The independent Home broker can answer even when Helper status is
          // unavailable or a jailed Helper service reports running:false.
          diagnostic.home_status = safeStatus(null, 'pending', true);
          renderDiagnostics();
          rpc(
            'luna://com.gathin.tvhome.renewal/homeStatus',
            {},
            function (s, homeOutcome) {
              if (request !== generation || panel.hidden) return;
              diagnostic.home_status = safeStatus(s, homeOutcome, true);
              renderDiagnostics();
              var failure = s && s.diagnostic;
              var homeBusy =
                homeOutcome === 'rejected' &&
                failure &&
                failure.component === 'home' &&
                failure.code === 'BUSY';
              var homeKnown =
                homeOutcome === 'success' && typeof s.enabled === 'boolean';
              var stopped =
                helperKnown &&
                r.running === false &&
                homeOutcome === 'rejected' &&
                !homeBusy;
              if (!retried && !homeKnown && (!stopped || startAccepted))
                return retry();
              buttons[1].disabled = !homeKnown;
              if (homeKnown) {
                status.textContent = t(
                  s.enabled
                    ? 'Home and return from apps open Clean Your TV.'
                    : 'Home and return from apps open LG Home.'
                );
              } else if (helperKnown && r.running === true) {
                status.textContent = t(
                  'Helper is running. Home control status is unavailable.'
                );
              } else if (startAccepted) {
                status.textContent = t(
                  'Start request accepted. Helper status could not be verified.'
                );
              } else if (afterRejectedStart) {
                status.textContent = t(
                  'Helper is unavailable. Reinstall the complete Home package from your computer.'
                );
                buttons[2].hidden = false;
              } else {
                status.textContent = t('Status is unavailable.');
                buttons[2].hidden =
                  helperKnown && !stopped && !(homeBusy && r.running === false);
              }
              checking(false);
            }
          );
        }
      );
    }
    function checkStopped(callback) {
      rpc('luna://com.local.nativehome.service/status', {}, function (reply) {
        // Some firmware rejects this endpoint even with Helper installed.
        if (
          !reply ||
          reply.returnValue !== true ||
          typeof reply.blocked !== 'boolean' ||
          typeof reply.running !== 'boolean'
        ) {
          callback(null);
          return;
        }
        callback(reply.blocked && !reply.running, reply.running);
      });
    }
    function confirmStart(onStart, onReply) {
      var singleTile = window.CYTVProductGeneration === 2;
      window.HomeI18n.confirm(
        {
          title: singleTile ? 'Resume Home control' : 'Start Helper?',
          message: singleTile
            ? 'Use your saved Home button setting again?'
            : 'Start Helper to use Home control again. Your saved Home screen choice will be used.',
          action: singleTile ? 'Resume Home control' : 'Start Helper'
        },
        function () {
          if (onStart() === false) return;
          rpc(
            'luna://com.webos.applicationManager/launch',
            {
              id: 'com.local.nativehome',
              params: { nativeHomeStart: true, nativeHomePanel: true }
            },
            function (reply, outcome) {
              var accepted = outcome === 'success';
              onReply(accepted, outcome);
              if (accepted) {
                var event = document.createEvent('Event');
                event.initEvent('home-helper-start-requested', false, false);
                document.dispatchEvent(event);
              }
            }
          );
        }
      );
    }
    function build() {
      panel = document.createElement('section');
      panel.className = 'root-settings helper-panel';
      panel.hidden = true;
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.setAttribute('aria-label', t('Home Helper'));
      var card = document.createElement('div');
      card.className = 'root-settings-card';
      panel.appendChild(card);
      var title = document.createElement('h1');
      title.textContent = t('Home Helper');
      card.appendChild(title);
      var intro = document.createElement('p');
      intro.textContent = t(
        'Helper opens Home with your remote and helps you return to Home after turning on the TV.'
      );
      card.appendChild(intro);
      status = document.createElement('p');
      status.className = 'settings-status';
      status.setAttribute('aria-live', 'polite');
      card.appendChild(status);
      var actions = document.createElement('div');
      actions.className = 'renewal-actions';
      card.appendChild(actions);
      buttons = [
        'Open Home',
        'Home button settings',
        window.CYTVProductGeneration === 2
          ? 'Resume Home control'
          : 'Start Helper',
        'Refresh status',
        'Show diagnostics'
      ].map(function (label, i) {
        var b = document.createElement('button');
        b.textContent = t(label);
        b.onfocus = function () {
          index = i;
        };
        b.onclick = function () {
          if (i === 4) return showDiagnostics(details.hidden);
          if (busy) return;
          if (i === 0) return close();
          if (i === 1) {
            close();
            window.RenewalPanel.open();
            return;
          }
          if (i === 3) return refresh();
          var request = generation;
          confirmStart(
            function () {
              if (panel.hidden || busy || request !== generation) return false;
              request = ++generation;
              busy = true;
              buttons[2].disabled = true;
              status.textContent = t('Starting Helper…');
            },
            function (accepted, outcome) {
              if (request !== generation || panel.hidden) return;
              busy = false;
              startRequest = { outcome: outcome };
              diagnostic.start_request = startRequest;
              renderDiagnostics();
              buttons[2].disabled = false;
              if (outcome === 'rejected') return refresh(false, true);
              if (!accepted) {
                status.textContent = t(
                  'Helper is unavailable. Reinstall the complete Home package from your computer.'
                );
                return;
              }
              buttons[2].hidden = true;
              if (index === 2 && document.activeElement !== details) focus(0);
              setTimeout(function () {
                if (request === generation && !panel.hidden) refresh();
              }, 1500);
            }
          );
        };
        actions.appendChild(b);
        return b;
      });
      buttons[4].setAttribute('aria-expanded', 'false');
      buttons[4].setAttribute('aria-controls', 'helperPanelDiagnostics');
      details = document.createElement('pre');
      details.id = 'helperPanelDiagnostics';
      details.className = 'helper-panel-diagnostics';
      details.hidden = true;
      details.setAttribute('tabindex', '0');
      details.setAttribute('aria-label', t('Show diagnostics'));
      card.appendChild(details);
      document.body.appendChild(panel);
      document.addEventListener(
        'keydown',
        function (e) {
          if (
            panel.hidden ||
            [9, 13, 27, 37, 38, 39, 40, 461].indexOf(e.keyCode) < 0
          )
            return;
          e.preventDefault();
          e.stopImmediatePropagation();
          if (document.activeElement === details) {
            if (e.keyCode === 38 || e.keyCode === 40) {
              details.scrollTop += e.keyCode === 38 ? -80 : 80;
              return;
            }
            if (e.keyCode === 27 || e.keyCode === 461 || e.keyCode === 13)
              return showDiagnostics(false);
            focus(4);
            return;
          }
          if (e.keyCode === 27 || e.keyCode === 461) return close();
          if (e.keyCode === 13) {
            if (!e.repeat && !buttons[index].hidden && !buttons[index].disabled)
              buttons[index].click();
            return;
          }
          var step =
            e.keyCode === 37 ||
            e.keyCode === 38 ||
            (e.keyCode === 9 && e.shiftKey)
              ? -1
              : 1;
          for (var n = 1; n <= buttons.length; n++) {
            var next = (index + step * n + buttons.length) % buttons.length;
            if (!buttons[next].hidden && !buttons[next].disabled) {
              focus(next);
              break;
            }
          }
        },
        true
      );
    }
    function open() {
      if (!panel) build();
      if (panel.hidden) previous = document.activeElement;
      panel.hidden = false;
      showDiagnostics(false);
      focus(0);
      if (!busy) refresh();
    }
    function launchParams(event) {
      try {
        var raw = event && event.detail;
        if (raw && raw.params) raw = raw.params;
        var params = typeof raw === 'string' ? JSON.parse(raw) : raw;
        if (params && typeof params.showHelper === 'boolean')
          return params.showHelper;
        raw = window.PalmSystem && window.PalmSystem.launchParams;
        params = typeof raw === 'string' ? JSON.parse(raw) : raw;
        return params && params.showHelper === true;
      } catch (_) {
        return false;
      }
    }
    document.addEventListener('webOSRelaunch', function (e) {
      if (launchParams(e)) open();
    });
    window.HomeHelper = {
      open: open,
      checkStopped: checkStopped,
      confirmStart: confirmStart
    };
    if (launchParams()) open();
  })();
});
