(window.HomeI18n && window.HomeI18n.ready
  ? window.HomeI18n.ready
  : function (callback) {
      callback();
    })(function () {
  (function () {
    'use strict';
    function t(source, params) {
      if (window.HomeI18n) return window.HomeI18n.t(source, params);
      return String(source).replace(/\{(\w+)\}/g, function (_, key) {
        return params && params[key] !== undefined
          ? params[key]
          : '{' + key + '}';
      });
    }
    var HOME_CHOOSER = 'org.webosbrew.homechooser';
    var panel,
      message,
      buttons,
      visitHint,
      chooserHint,
      selected = 0,
      busy = false,
      okDown = false,
      previous,
      rootStatus = null;
    var inUpdates = false,
      checkingUpdates = false,
      categories,
      statusGeneration = 0,
      statusTimer,
      windowGeneration = 0,
      refreshTail = Promise.resolve();
    var sourceGroup,
      sourceHint,
      sourceStatus = null,
      sourceUnavailable = false,
      sourceKeys = ['tv', 'youtube'];
    var sources = { tv: true, youtube: false };
    // Keep the last verified manager across refreshes so unavailable controls
    // stay hidden while the new status is pending.
    var externalHome = null;
    // Until the first status reply, the Home manager is unknown. Launching LG
    // Home then would only restart Clean Your TV in Home Chooser mode.
    var homeManagerChecked = false;
    function homeChooserManaged() {
      return externalHome === 'home-chooser';
    }
    function cardStartupAvailable() {
      return !!(
        homeChooserManaged() &&
        rootStatus &&
        rootStatus.intent === null &&
        typeof rootStatus.card_startup === 'boolean'
      );
    }
    function renderSources() {
      var managed = !homeManagerChecked || homeChooserManaged();
      sourceGroup.hidden = managed;
      sourceKeys.forEach(function (key, index) {
        buttons[15 + index].hidden = managed;
      });
      var enabled =
        !managed &&
        !busy &&
        !!sourceStatus &&
        sourceStatus.active === true &&
        !!rootStatus &&
        rootStatus.intent &&
        rootStatus.intent.phase === 'active';
      sourceGroup.setAttribute('aria-disabled', String(!enabled));
      sourceHint.textContent = t(
        rootStatus &&
          rootStatus.intent &&
          rootStatus.intent.phase === 'disabled'
          ? 'Available when Change Home is on.'
          : sourceUnavailable
            ? 'Startup sources unavailable. Reopen Settings to check again.'
            : !sourceStatus
              ? 'Checking startup sources…'
              : sourceStatus.active
                ? 'Choose which previous sources open Clean Your TV first.'
                : 'Available when Change Home is on.'
      );
      sourceKeys.forEach(function (key, index) {
        buttons[15 + index].disabled = !enabled;
        buttons[15 + index].setAttribute('aria-checked', String(sources[key]));
      });
      if (
        !enabled &&
        !busy &&
        selected >= 15 &&
        document.activeElement === buttons[selected]
      )
        focus(1);
    }
    function readSources(status) {
      if (
        !status ||
        typeof status.active !== 'boolean' ||
        !status.sources ||
        Object.keys(status.sources).sort().join(',') !== 'tv,youtube' ||
        sourceKeys.some(function (key) {
          return typeof status.sources[key] !== 'boolean';
        })
      )
        throw new Error('Invalid service response');
      sourceStatus = status;
      sources = status.sources;
      renderSources();
    }
    function refreshSources(generation) {
      return control('status', { startup: 'status' })
        .then(function (status) {
          if (
            generation !== statusGeneration ||
            panel.hidden ||
            document.hidden
          )
            return;
          readSources(status);
          if (
            selected >= 15 &&
            buttons[selected].disabled &&
            (!categories || document.activeElement === buttons[selected])
          )
            move(1);
        })
        .catch(function () {
          if (
            generation !== statusGeneration ||
            panel.hidden ||
            document.hidden
          )
            return;
          sourceStatus = null;
          sourceUnavailable = true;
          renderSources();
        });
    }
    function changeSource(index) {
      if (!sourceStatus || buttons[index].disabled || busy) return;
      var next = { tv: sources.tv, youtube: sources.youtube };
      next[sourceKeys[index - 15]] = !next[sourceKeys[index - 15]];
      stopModePoll();
      busy = true;
      buttons.forEach(function (button) {
        button.disabled = true;
      });
      renderSources();
      var generation = statusGeneration,
        error;
      control('enable', { startup: 'configure', sources: next })
        .then(function (status) {
          if (
            generation === statusGeneration &&
            !panel.hidden &&
            !document.hidden
          )
            readSources(status);
        })
        .catch(function (e) {
          error = e.message;
        })
        .then(function () {
          busy = false;
          buttons.forEach(function (button) {
            button.disabled = false;
          });
          refreshMode().then(function () {
            if (!panel.hidden && !buttons[index].disabled) focus(index);
            if (error) message.textContent = t(error);
          });
        });
    }
    function checkUpdates() {
      if (window.CYTVRootRecoveryOnly) return;
      if (checkingUpdates || !window.RootUpdates || !window.RootUpdates.rpc)
        return;
      checkingUpdates = true;
      function badge(available) {
        buttons[4].setAttribute('data-update-available', String(available));
        if (categories) categories.setUpdateAvailable(available);
        buttons[4].setAttribute(
          'aria-label',
          t(
            available
              ? 'Open update center. Update available.'
              : 'Open update center'
          )
        );
      }
      function legacy() {
        if (window.CYTVProductGeneration === 2) return Promise.resolve();
        return window.RootUpdates.rpc('check', {}).then(function (offer) {
          if (offer)
            badge(
              offer.canInstall === true || offer.reason === 'missing-rollback'
            );
        });
      }
      var check = window.SystemUpdates
        ? window.SystemUpdates.check('root', legacy).then(function (offer) {
            if (offer) badge(offer.canInstall === true);
          })
        : legacy();
      check
        .catch(function () {})
        .then(function () {
          checkingUpdates = false;
        });
    }

    function request(uri, payload, timeout) {
      return new Promise(function (resolve, reject) {
        var bridge,
          timer,
          done = false;
        function finish(error, reply) {
          if (done) return;
          done = true;
          clearTimeout(timer);
          if (bridge)
            try {
              bridge.cancel();
            } catch (_) {}
          if (error) reject(error);
          else resolve(reply);
        }
        timer = setTimeout(function () {
          finish(
            new Error('Response timed out. Check status before retrying.')
          );
        }, timeout);
        try {
          bridge = new PalmServiceBridge();
          bridge.onservicecallback = function (raw) {
            try {
              finish(null, JSON.parse(raw));
            } catch (_) {
              finish(new Error('Invalid service response'));
            }
          };
          bridge.call(uri, JSON.stringify(payload));
        } catch (error) {
          finish(error);
        }
      });
    }
    function launch(id, failure) {
      return request(
        'luna://com.webos.applicationManager/launch',
        { id: id },
        10000
      ).then(function (r) {
        if (r.returnValue !== true)
          throw new Error(failure || 'Could not open LG Home. Try again.');
      });
    }
    // Home Chooser is a side panel. This window stays open behind it: without a
    // foreground app the TV starts the selected Home again and closes the panel.
    function openHomeChooser() {
      return launch(HOME_CHOOSER, 'Could not open Home Chooser. Try again.');
    }
    function leaveHome() {
      var ticket = windowGeneration;
      return launch('com.webos.app.home').then(function () {
        // A newer relaunch/window owner must not be closed by this old reply.
        if (windowGeneration === ticket) window.close();
      });
    }
    var exit = createRootExit(function (method) {
      return request(
        'luna://com.cleanyourtv.root.preview.service/' + method,
        {},
        method === 'restore' ? 620000 : 15000
      );
    }, leaveHome);
    function control(method, payload) {
      return request(
        'luna://com.cleanyourtv.root.preview.service/' + method,
        payload || {},
        method === 'enable' ? 100000 : 30000
      ).then(function (reply) {
        if (
          !reply ||
          reply.returnValue !== true ||
          !reply.result ||
          reply.result.returnValue !== true
        ) {
          var response = reply && (reply.errorText ? reply : reply.result);
          var locked =
            response && response.errorCode === 'concurrent-status-read';
          var error = new Error(
            locked
              ? 'Response timed out. Check status before retrying.'
              : (response && response.errorText === 'Recovery busy'
                  ? response.errorText
                  : reply && reply.errorText) ||
                  'Root control did not confirm success. Check status before retrying.'
          );
          error.recoveryBusy = locked;
          throw error;
        }
        return reply.result.result;
      });
    }
    function stopModePoll() {
      clearTimeout(statusTimer);
      statusTimer = null;
    }
    function standbyResumePending(status) {
      return !!(
        status.intent &&
        ((status.intent.phase === 'input-reconnecting' &&
          status.intent.enabled === true &&
          status.effective &&
          status.effective.backend === 'c1-native-gate' &&
          status.effective.state === 'reconnecting') ||
          (status.intent.phase === 'stopping' &&
            status.journal &&
            status.journal.state === 'restored' &&
            status.effective &&
            status.effective.sam_home === 'com.webos.app.home'))
      );
    }
    function showHomeChoice(state, active) {
      var button = buttons[3];
      button.setAttribute('data-home-state', state);
      if (state === 'known') {
        button.setAttribute('role', 'switch');
        button.setAttribute('aria-checked', String(active));
      } else {
        button.removeAttribute('role');
        button.removeAttribute('aria-checked');
      }
    }
    function visitRestoresHome() {
      return !!(
        rootStatus &&
        rootStatus.effective &&
        rootStatus.effective.backend === 'c1-native-gate'
      );
    }
    function setRoutingStatus(status) {
      rootStatus = status;
      if (status)
        externalHome =
          status.external_home ||
          (status.home_chooser_detected === true ? 'home-chooser' : null);
      buttons[1].disabled = !homeManagerChecked;
      var managed = homeChooserManaged();
      var restore = !managed && visitRestoresHome();
      buttons[1].textContent = t(
        managed
          ? 'Restore LG Home in Home Chooser'
          : !status
            ? 'Open LG Home'
            : restore
              ? 'Restore LG Home'
              : 'Open LG Home once'
      );
      buttons[3].hidden =
        !homeManagerChecked || (managed && !cardStartupAvailable());
      buttons[3].textContent = t(
        cardStartupAvailable() ? 'Open Clean Your TV first' : 'Change Home'
      );
      visitHint.hidden = !restore;
      chooserHint.hidden = !managed;
      if (restore) buttons[1].setAttribute('aria-describedby', visitHint.id);
      else if (managed)
        buttons[1].setAttribute('aria-describedby', chooserHint.id);
      else buttons[1].removeAttribute('aria-describedby');
    }
    function invalidateMode() {
      stopModePoll();
      statusGeneration++;
      setRoutingStatus(null);
      sourceStatus = null;
      sourceUnavailable = false;
      renderSources();
      buttons[3].disabled = true;
      showHomeChoice('checking');
      buttons[12].hidden = true;
      buttons[12].disabled = true;
    }
    function refreshMode() {
      invalidateMode();
      var generation = statusGeneration,
        remainingPolls = 10,
        busyRetries = 12;

      message.textContent = t('Checking Home control…');
      function read() {
        if (
          generation !== statusGeneration ||
          panel.hidden ||
          document.hidden ||
          busy
        )
          return;
        return control('status')
          .then(function (status) {
            if (
              generation !== statusGeneration ||
              panel.hidden ||
              document.hidden ||
              busy
            )
              return;
            if (
              !status ||
              typeof status !== 'object' ||
              !('intent' in status) ||
              'external_home' in status
            )
              return status;
            return refreshSources(generation).then(function () {
              return status;
            });
          })
          .then(function (status) {
            if (
              generation !== statusGeneration ||
              panel.hidden ||
              document.hidden ||
              busy
            )
              return;
            if (
              !status ||
              typeof status !== 'object' ||
              !('intent' in status) ||
              (status.intent !== null &&
                (!status.intent || typeof status.intent.phase !== 'string'))
            )
              throw new Error('Invalid service response');
            externalHome = status.external_home;
            homeManagerChecked =
              !('external_home' in status) || externalHome === 'home-chooser';
            setRoutingStatus(status);
            renderSources();
            var phase = status.intent && status.intent.phase,
              active = phase === 'active',
              pendingResume = standbyResumePending(status),
              effective = status.effective,
              needsStockRestore =
                phase === 'recovering' &&
                effective &&
                effective.backend === 'c1-native-gate' &&
                effective.stopped === true &&
                effective.filter_installed === true &&
                effective.routing_active === false;
            var changing =
              !!phase &&
              phase !== 'active' &&
              phase !== 'disabled' &&
              !pendingResume;
            buttons[3].disabled =
              (homeChooserManaged() && !cardStartupAvailable()) || changing;
            showHomeChoice(
              changing ? 'checking' : 'known',
              cardStartupAvailable()
                ? status.card_startup
                : active || pendingResume
            );
            message.textContent = t(
              homeChooserManaged() && (!phase || phase === 'disabled')
                ? 'Home opens the launcher selected in Home Chooser.'
                : active
                  ? 'Home and return from apps open Clean Your TV.'
                  : needsStockRestore
                    ? 'Open LG Home to finish Home control recovery.'
                    : changing
                      ? 'Changing Home control…'
                      : 'Home and return from apps open LG Home.'
            );
            if (needsStockRestore) {
              buttons[12].hidden = false;
              buttons[12].disabled = false;
            } else if (changing || phase === 'input-reconnecting') {
              if (!remainingPolls--) {
                if (phase === 'input-reconnecting') return;
                throw new Error(
                  'Response timed out. Check status before retrying.'
                );
              }
              // Do not hold refreshTail (or a completed UI action) during the wait.
              statusTimer = setTimeout(function () {
                if (
                  generation !== statusGeneration ||
                  panel.hidden ||
                  document.hidden ||
                  busy
                )
                  return;
                statusTimer = null;
                refreshTail = refreshTail.then(read, read);
              }, 1000);
            }
            if (
              !panel.hidden &&
              buttons[selected].disabled &&
              (!categories || document.activeElement === buttons[selected])
            )
              move(1);
          })
          .catch(function (e) {
            if (
              generation !== statusGeneration ||
              panel.hidden ||
              document.hidden ||
              busy
            )
              return;
            // Another Settings window may still own the service lock.
            if (e.recoveryBusy && busyRetries-- > 0) {
              statusTimer = setTimeout(function () {
                statusTimer = null;
                refreshTail = refreshTail.then(read, read);
              }, 500);
              return;
            }
            setRoutingStatus(null);
            sourceStatus = null;
            renderSources();
            buttons[3].disabled = true;
            showHomeChoice('unknown');
            message.textContent = t(e.message);
            buttons[12].hidden = false;
            buttons[12].disabled = false;
            if (!categories || document.activeElement === buttons[selected])
              focus(12);
          });
      }
      // Serialize lifecycle reads; queued stale generations do no service work.
      refreshTail = refreshTail.then(read, read);
      return refreshTail;
    }
    function resumeMode() {
      if (!panel) return;
      invalidateMode();
      if (!panel.hidden && !document.hidden && !busy) refreshMode();
    }
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) windowGeneration++;
      resumeMode();
    });
    document.addEventListener('webOSRelaunch', function () {
      windowGeneration++;
      resumeMode();
    });
    function changeMode() {
      if (!rootStatus || buttons[3].disabled || busy) return;
      var startup = cardStartupAvailable();
      var turnOff =
        (startup && rootStatus.card_startup) ||
        (rootStatus.intent && rootStatus.intent.phase === 'active') ||
        standbyResumePending(rootStatus);
      if (homeChooserManaged() && !startup && !turnOff) {
        // Never request enable; the runtime refuses it as well.
        message.textContent = t('Home button is managed by Home Chooser.');
        return;
      }
      stopModePoll();
      busy = true;
      buttons.forEach(function (b) {
        b.disabled = true;
      });
      message.textContent = t(
        startup
          ? 'Checking startup sources…'
          : turnOff
            ? 'Turning off Home control…'
            : 'Turning on Home control…'
      );
      (startup
        ? control('enable', { startup: turnOff ? 'card-off' : 'card-on' })
        : turnOff
          ? refreshTail.then(exit, exit)
          : control('enable')
      )
        .then(function (value) {
          if (
            startup &&
            (!value || value.native_input !== (turnOff ? 'disabled' : 'active'))
          )
            throw new Error(
              'Startup choices are unavailable. Check status before retrying.'
            );
          busy = false;
          buttons.forEach(function (b) {
            b.disabled = false;
          });
          return refreshMode().then(function () {
            if (!panel.hidden) focus(3);
          });
        })
        .catch(function (e) {
          busy = false;
          buttons.forEach(function (b) {
            b.disabled = false;
          });
          var error = e.message;
          refreshMode().then(function () {
            message.textContent = t(error);
          });
        });
    }
    var order = [
      3, 1, 12, 15, 16, 9, 8, 10, 11, 18, 14, 5, 4, 20, 0, 17, 7, 21, 6, 2
    ];
    function focus(index) {
      selected = index;
      if (!buttons[selected].disabled && !buttons[selected].hidden)
        buttons[selected].focus();
    }
    function allowOk(event) {
      if (okDown || event.repeat) return false;
      okDown = true;
      return true;
    }
    // A subview opened by OK can consume its release during document capture.
    window.addEventListener(
      'keyup',
      function (event) {
        if (event.keyCode === 13) okDown = false;
      },
      true
    );
    function move(direction) {
      var index = order.indexOf(selected);
      for (var count = 0; count < order.length; count++) {
        index = (index + direction + order.length) % order.length;
        if (!buttons[order[index]].disabled && !buttons[order[index]].hidden)
          return focus(order[index]);
      }
    }
    function close() {
      if (busy) return;
      if (window.HomeWallpaperPanel) HomeWallpaperPanel.unmount();
      if (window.HomeThemePanel) HomeThemePanel.unmount();
      invalidateMode();
      panel.hidden = true;
      if (window.ThemeRuntime) window.ThemeRuntime.resume('settings');
      if (previous && previous.focus) previous.focus();
    }
    function activate(index) {
      if (busy || buttons[index].disabled || buttons[index].hidden) return;
      if (index === 2) return close();
      if (index === 20 && window.RootPostInstall) {
        close();
        window.RootPostInstall.open();
        return;
      }
      if (index === 21) {
        if (window.HomeAppControls)
          HomeAppControls.launch(
            'io.github.razdva122.cytvinstaller',
            t('Clean Your TV recovery'),
            { cytvMaintenance: true }
          );
        return;
      }
      if (index === 12) {
        refreshMode();
        focus(1);
        return;
      }
      if (index === 5) {
        if (window.HomeI18n) window.HomeI18n.openLanguagePicker();
        return;
      }
      if (index === 9) {
        if (window.HomeThemePanel) window.HomeThemePanel.open();
        return;
      }
      if (index === 8) {
        if (window.HomeLayoutPanel) window.HomeLayoutPanel.open();
        return;
      }
      if (index === 10 || index === 19) {
        if (window.HomeAppControls) HomeAppControls.toggle(index === 19);
        return;
      }
      if (index === 14) {
        if (window.HomeInputShelf) HomeInputShelf.togglePreview();
        return;
      }
      if (index === 11 || index === 18) {
        if (window.HomeAppControls) {
          close();
          if (index === 18) HomeAppControls.edit();
          else HomeAppControls.add();
        }
        return;
      }
      if (index === 3) return changeMode();
      if (index >= 15 && index <= 16) return changeSource(index);
      if (index === 7) {
        if (!window.RootAudio) return;
        invalidateMode();
        panel.hidden = true;
        window.RootAudio.open(request, function () {
          panel.hidden = false;
          refreshMode();
          focus(7);
        });
        return;
      }
      if (index === 6) {
        if (!window.RootFirmware) return;
        invalidateMode();
        panel.hidden = true;
        window.RootFirmware.open(request, function () {
          panel.hidden = false;
          refreshMode();
          focus(6);
        });
        return;
      }
      if (index === 4) {
        if (!window.RootUpdates) {
          message.textContent = t(
            'Software updates require the one-time computer setup.'
          );
          return;
        }
        invalidateMode();
        inUpdates = true;
        panel.hidden = true;
        window.RootUpdates.open({
          onClose: function () {
            panel.hidden = false;
            inUpdates = false;
            focus(4);
            refreshMode();
            checkUpdates();
          }
        });
        return;
      }
      if (index === 17) {
        if (!window.HomeAppControls) return;
        close();
        HomeAppControls.launch(
          'com.webos.app.notificationcenter',
          t('LG Notifications')
        );
        return;
      }
      if (index === 0) {
        launch('com.palm.app.settings').catch(function (e) {
          message.textContent = t(e.message);
        });
        return;
      }
      stopModePoll();
      busy = true;
      var disabledBeforeLaunch = buttons.map(function (b) {
        var disabled = b.disabled;
        b.disabled = true;
        return disabled;
      });
      var managed = homeChooserManaged(),
        launchGeneration = statusGeneration,
        failure = '';
      message.textContent = t(
        managed ? 'Opening Home Chooser…' : 'Opening LG Home…'
      );
      (managed ? openHomeChooser() : visitRestoresHome() ? exit() : leaveHome())
        .then(function () {
          busy = false;
          if (!managed) close();
        })
        .catch(function (e) {
          busy = false;
          failure = e.message;
          message.textContent = t(failure);
        })
        .finally(function () {
          var keepStatus =
            managed &&
            launchGeneration === statusGeneration &&
            rootStatus &&
            (!rootStatus.intent || rootStatus.intent.phase === 'disabled');
          buttons.forEach(function (b, index) {
            b.disabled = keepStatus ? disabledBeforeLaunch[index] : false;
          });
          if (!panel.hidden) {
            if (keepStatus) {
              focus(1);
              if (!failure) {
                statusTimer = setTimeout(function () {
                  statusTimer = null;
                  if (launchGeneration === statusGeneration && !busy)
                    message.textContent = t(
                      'Home opens the launcher selected in Home Chooser.'
                    );
                }, 1500);
              }
              return;
            }
            var refreshed = refreshMode(),
              generation = statusGeneration;
            refreshed.then(function () {
              // The refreshed status must not hide why nothing opened.
              if (failure && generation === statusGeneration)
                message.textContent = t(failure);
            });
            focus(1);
          }
        });
    }
    function build() {
      panel = document.createElement('section');
      panel.className = 'root-settings';
      panel.hidden = true;
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.setAttribute('aria-label', t('Home settings'));
      var card = document.createElement('div');
      card.className = 'root-settings-card settings-main';
      panel.appendChild(card);
      function text(parent, tag, value, className) {
        var element = document.createElement(tag);
        element.textContent = t(value);
        if (className) element.className = className;
        parent.appendChild(element);
        return element;
      }
      var heading = document.createElement('div');
      heading.className = 'settings-heading';
      card.appendChild(heading);
      text(heading, 'h1', 'Home settings');
      text(heading, 'span', 'Root Edition', 'settings-edition');
      var home = document.createElement('section');
      home.className = 'settings-home';
      card.appendChild(home);
      text(home, 'h2', 'Home button');
      message = text(home, 'p', '', 'settings-status');
      message.setAttribute('aria-live', 'polite');
      var homeActions = document.createElement('div');
      homeActions.className = 'renewal-actions home-routing-actions';
      home.appendChild(homeActions);
      visitHint = text(
        home,
        'p',
        'After recovery, pressing Home or exiting an app opens LG Home.',
        'home-visit-hint'
      );
      visitHint.id = 'rootHomeVisitHint';
      visitHint.hidden = true;
      chooserHint = text(
        home,
        'p',
        'Select LG Home in Home Chooser.',
        'home-visit-hint'
      );
      chooserHint.id = 'rootHomeChooserHint';
      chooserHint.hidden = true;
      sourceGroup = document.createElement('section');
      sourceGroup.className = 'startup-sources';
      sourceGroup.setAttribute('aria-label', t('Open Clean Your TV first'));
      home.appendChild(sourceGroup);
      text(sourceGroup, 'h3', 'Open Clean Your TV first');
      var sourceActions = document.createElement('div');
      sourceActions.className = 'renewal-actions startup-source-actions';
      sourceGroup.appendChild(sourceActions);
      sourceHint = text(
        sourceGroup,
        'p',
        'Available when Change Home is on.',
        'home-visit-hint'
      );
      sourceHint.id = 'rootStartupHint';
      var more = document.createElement('section');
      more.className = 'settings-section';
      card.appendChild(more);
      var themes = document.createElement('div');
      themes.className = 'renewal-actions settings-layout';
      more.appendChild(themes);
      var layout = document.createElement('div');
      layout.className = 'renewal-actions settings-layout';
      more.appendChild(layout);
      var apps = document.createElement('div');
      apps.id = 'homeAppSettings';
      apps.className = 'renewal-actions settings-layout';
      more.appendChild(apps);
      var links = document.createElement('div');
      links.className = 'renewal-actions settings-links';
      more.appendChild(links);
      var firmware = document.createElement('div');
      firmware.className = 'renewal-actions settings-firmware';
      more.appendChild(firmware);
      var firmwareHeading = text(
        firmware,
        'h4',
        'LG firmware',
        'settings-subheading'
      );
      var footer = document.createElement('div');
      footer.className = 'settings-footer';
      card.appendChild(footer);
      var back = document.createElement('div');
      back.className = 'renewal-actions';
      footer.appendChild(back);
      buttons = [];
      [
        3, 1, 9, 8, 19, 10, 11, 18, 14, 5, 4, 20, 0, 17, 7, 21, 6, 2, 12, 15, 16
      ].forEach(function (i) {
        var labels = [
          'TV settings',
          'Open LG Home',
          'Back to Home',
          'Change Home',
          window.CYTVRootRecoveryOnly ? 'Recovery' : 'Open update center',
          'Language',
          'Block LG firmware updates',
          'HDMI sound',
          'Columns on screen',
          'Themes',
          'Show Add app tile',
          'Add app',
          'Check status',
          'Show inputs on Home',
          'Preview inputs on focus',
          'LG Channels / Live TV',
          'YouTube',
          'LG Notifications',
          'Edit tiles',
          'Sort by most used',
          'Set up your TV',
          'Clean Your TV recovery'
        ];
        var b = document.createElement('button');
        b.textContent = t(labels[i]);
        if (i === 20) {
          b.id = 'rootPostInstallSettings';
          b.hidden =
            !window.RootPostInstall || !window.RootPostInstall.available();
          b.disabled = b.hidden;
        }
        if (i === 21) {
          b.id = 'rootInstallerMaintenance';
          b.hidden = window.CYTVProductGeneration !== 2;
        }
        if (i === 12) {
          b.hidden = true;
          b.disabled = true;
        }
        if (i === 3) b.className = 'home-routing-switch';
        var target =
          i === 15 || i === 16
            ? sourceActions
            : i === 10 || i === 11 || i === 14 || i === 18 || i === 19
              ? apps
              : i === 9
                ? themes
                : i === 8
                  ? layout
                  : i === 6 || i === 7
                    ? firmware
                    : i === 3 || i === 12 || i === 1
                      ? homeActions
                      : i === 4 ||
                          i === 0 ||
                          i === 5 ||
                          i === 17 ||
                          i === 20 ||
                          i === 21
                        ? links
                        : back;
        if (i === 10 || i === 19) {
          b.id = i === 10 ? 'homeShowAddApp' : 'homeUsageSort';
          b.className = 'home-routing-switch';
          b.setAttribute('role', 'switch');
          b.setAttribute('aria-checked', String(i === 10));
        }
        if (i === 14) {
          b.id = 'homePreviewInputs';
          b.className = 'home-routing-switch';
          b.setAttribute('role', 'switch');
          b.setAttribute('aria-checked', 'true');
        }
        if (i === 15 || i === 16) {
          b.className = 'home-routing-switch';
          b.setAttribute('role', 'switch');
          b.setAttribute('aria-checked', String(sources[sourceKeys[i - 15]]));
          b.setAttribute('aria-describedby', 'rootStartupHint');
          b.disabled = true;
        }
        if (i === 11) b.id = 'homeAddApp';
        if (i === 18) b.id = 'homeEditTiles';
        if (i === 9) {
          b.hidden = true;
          b.disabled = true;
        }
        if (i === 8) b.id = 'homeColumns';
        if (i === 1) b.className = 'home-visit-button';
        b.onclick = function () {
          selected = i;
          activate(i);
        };
        b.onfocus = function () {
          selected = i;
        };
        if (i === 4) {
          var dot = document.createElement('span');
          dot.className = 'settings-update-dot';
          dot.setAttribute('aria-hidden', 'true');
          b.appendChild(dot);
        }
        if (i === 4 || i === 0 || i === 5 || i === 17 || i === 20 || i === 21) {
          var arrow = document.createElement('span');
          arrow.className = 'settings-chevron';
          arrow.setAttribute('aria-hidden', 'true');
          b.appendChild(arrow);
        }
        target.appendChild(b);
        buttons[i] = b;
      });
      themes.id = 'homeThemeHost';
      if (window.HomeThemePanel) HomeThemePanel.mount(themes);
      var appsError = text(apps, 'p', '');
      appsError.id = 'homeAppsError';
      appsError.setAttribute('role', 'alert');
      var wallpapers = document.createElement('div');
      if (window.HomeWallpaperPanel) HomeWallpaperPanel.mount(wallpapers);
      if (window.SettingsCategories)
        categories = SettingsCategories.attach(
          panel,
          card,
          [
            { id: 'home', label: 'Home button', elements: [home] },
            {
              id: 'appearance',
              label: 'Tiles and grid',
              elements: [layout, apps]
            },
            { id: 'themes', label: 'Themes', elements: [themes] },
            { id: 'wallpapers', label: 'Wallpapers', elements: [wallpapers] },
            { id: 'language', label: 'Language', elements: [buttons[5]] },
            {
              id: 'updates',
              label: 'Software updates',
              elements: [buttons[4], firmwareHeading, buttons[6]]
            },
            {
              id: 'advanced',
              label: 'Advanced',
              icons: ['tv', 'notifications', 'sound'],
              elements: [
                buttons[20],
                buttons[0],
                buttons[17],
                buttons[7],
                buttons[21]
              ]
            }
          ],
          allowOk
        );
      document.body.appendChild(panel);
      document.addEventListener(
        'keydown',
        function (e) {
          if (
            panel.hidden ||
            (window.HomeThemePanel && HomeThemePanel.handlesKey(e))
          )
            return;
          if ([9, 13, 27, 37, 38, 39, 40, 461].indexOf(e.keyCode) === -1)
            return;
          e.preventDefault();
          e.stopImmediatePropagation();
          if (busy) return;
          if (e.keyCode === 461 || e.keyCode === 27) return close();
          if (e.keyCode === 13) {
            if (allowOk(e)) activate(selected);
            return;
          }
          move(
            e.keyCode === 37 ||
              e.keyCode === 38 ||
              (e.keyCode === 9 && e.shiftKey)
              ? -1
              : 1
          );
        },
        true
      );
    }
    document.addEventListener('home-layout-change', function (event) {
      if (
        panel &&
        !panel.hidden &&
        buttons[selected].hidden &&
        event.homeColumnsFocus === buttons[selected]
      )
        move(1);
    });
    window.RenewalPanel = {
      isOpen: function () {
        return inUpdates || (!!panel && !panel.hidden);
      },
      open: function (okHeld) {
        if (!panel) build();
        if (!panel.hidden) return;
        // The press that opened Settings belongs to the launcher until release.
        okDown = okHeld === true;
        if (window.HomeAppControls) HomeAppControls.refresh();
        if (window.HomeInputShelf) HomeInputShelf.refresh();
        if (window.HomeLayoutPanel) HomeLayoutPanel.refreshAvailability();
        if (window.ThemeRuntime) window.ThemeRuntime.suspend('settings');
        previous = document.activeElement;
        buttons[20].hidden =
          !window.RootPostInstall || !window.RootPostInstall.available();
        buttons[20].disabled = buttons[20].hidden;
        message.textContent = t('Checking whether Home control is on…');
        panel.hidden = false;
        selected = 3;
        refreshMode().then(function () {
          if (!categories && !panel.hidden && selected === 3) focus(3);
        });
        if (categories) categories.open();
        checkUpdates();
      }
    };
  })();
});
