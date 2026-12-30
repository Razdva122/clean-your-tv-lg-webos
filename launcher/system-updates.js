(window.HomeI18n && window.HomeI18n.ready
  ? window.HomeI18n.ready
  : function (callback) {
      callback();
    })(function () {
  (function () {
    'use strict';
    var URI = 'luna://com.cleanyourtv.system.updater.service/';
    var panel,
      reading,
      versions,
      message,
      notes,
      notesHeading,
      editionLabel,
      buttons;
    var options = {},
      offer = null,
      transaction = null,
      unconfirmedRollback = null,
      previous,
      timer,
      generation = 0;
    var busy = false,
      polling = false,
      pendingAction = null,
      statusFailed = false,
      statusRevision = 0,
      recovery = false,
      selected = 0,
      errorText = '',
      stickyError = '',
      checkError = '';
    var terminal = ['complete', 'rolled-back', 'aborted'];
    function t(source, params) {
      return window.HomeI18n
        ? window.HomeI18n.t(source, params)
        : String(source).replace(/\{(\w+)\}/g, function (match, key) {
            return params && params[key] !== undefined ? params[key] : match;
          });
    }
    function rpc(method, payload) {
      return new Promise(function (resolve, reject) {
        var bridge,
          done = false,
          timeout;
        function finish(error, result) {
          if (done) return;
          done = true;
          clearTimeout(timeout);
          if (bridge)
            try {
              bridge.cancel();
            } catch (_) {}
          if (error) reject(error);
          else resolve(result);
        }
        function failed(text) {
          var error = Error(
            text || 'System updater operation failed. Open Recovery.'
          );
          error.unavailable =
            /(?:service|bus)[^\n]*(?:does not exist|not found|not registered|not running)|unknown service/i.test(
              text || ''
            );
          finish(error);
        }
        timeout = setTimeout(
          function () {
            finish(
              Error(
                'Updater response timed out. Open Recovery to check status.'
              )
            );
          },
          method === 'check' ? 65000 : 15000
        );
        try {
          bridge = new PalmServiceBridge();
          bridge.onservicecallback = function (raw) {
            try {
              var reply = JSON.parse(raw);
              if (reply.returnValue !== true) return failed(reply.errorText);
              finish(null, reply.result);
            } catch (_) {
              finish(Error('Invalid updater response. Open Recovery.'));
            }
          };
          bridge.call(URI + method, JSON.stringify(payload || {}));
        } catch (error) {
          if (typeof PalmServiceBridge === 'undefined') {
            error.unavailable = true;
          }
          finish(error);
        }
      });
    }
    function restoreStartupProfile(edition, includeState) {
      var payload = { edition: edition };
      try {
        var marker = window.localStorage.getItem(
          edition === 'root'
            ? 'tvhome.root.restored.v1'
            : 'tvhome.rollback.restored.v1'
        );
        if (
          /^(?:browser1:)?system:[a-f0-9]{32}:(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}:(?:install|rollback)$/.test(
            marker
          )
        )
          payload.applied = marker;
      } catch (_) {}
      if (includeState) payload.startup = true;
      function request() {
        return rpc('restoreProfile', payload).catch(function (error) {
          if (
            !/^(?:invalid-request|Invalid bootstrap request|Invalid system updater request)$/.test(
              error.message
            )
          )
            throw error;
          if (payload.startup) {
            delete payload.startup;
            return request();
          }
          if (payload.applied)
            return rpc('restoreProfile', { edition: edition });
          throw error;
        });
      }
      return request();
    }
    function visible() {
      return !!panel && !panel.hidden;
    }
    function active() {
      return transaction && terminal.indexOf(transaction.phase) < 0;
    }
    function profileAvailable() {
      return (
        !options.standalone &&
        !!(options.edition === 'root' ? window.RootProfile : window.HomeProfile)
      );
    }
    function otherEdition() {
      if (!transaction) return false;
      if (tileRecovery())
        return transaction.edition !== options.edition || !transaction.id;
      return transaction.edition && transaction.edition !== options.edition;
    }
    function tileRecovery() {
      return options.standalone === true && options.singleTile === true;
    }
    function singleTile() {
      return (
        window.CYTVProductGeneration === 2 ||
        window.CYTVStandalonePair ||
        options.singleTile === true
      );
    }
    function readStatus() {
      return rpc('status', tileRecovery() ? { edition: options.edition } : {});
    }
    function restoring(state) {
      return (
        state &&
        (state.phase === 'rolling-back' || state.phase === 'verifying-rollback')
      );
    }
    function rollbackProgress(state, expected) {
      return (
        state &&
        expected &&
        !state.engineUpdate &&
        state.id === expected.id &&
        state.edition === expected.edition &&
        (restoring(state) ||
          state.phase === 'rolled-back' ||
          state.phase === 'aborted' ||
          (state.phase === 'recovery-required' &&
            state.phase !== expected.phase))
      );
    }
    // The transport can disappear during replacement. On an ambiguous
    // result make one status read, never a second mutating request.
    function submitRollback(payload, expected) {
      unconfirmedRollback = expected;
      return rpc('rollback', payload)
        .then(function (reply) {
          if (!rollbackProgress(reply, expected))
            throw Error('Invalid updater response. Open Recovery.');
          return reply;
        })
        .catch(function (error) {
          var scope =
            payload && payload.edition ? { edition: payload.edition } : {};
          return rpc('status', scope).then(
            function (state) {
              if (!rollbackProgress(state, expected)) throw error;
              return state;
            },
            function () {
              throw error;
            }
          );
        });
    }
    // A direct Home RPC has no panel transaction or status poll. Bind it
    // to the current product offer before sending the one rollback.
    function publicRpc(method, payload) {
      if (method !== 'rollback') return rpc(method, payload);
      var scope =
        payload && payload.edition ? { edition: payload.edition } : {};
      return rpc('status', scope).then(function (before) {
        if (
          !before ||
          (payload &&
            payload.transaction &&
            payload.transaction !== before.id) ||
          (scope.edition && scope.edition !== before.edition)
        )
          throw Error('System updater operation failed. Open Recovery.');
        if (unconfirmedRollback) {
          if (rollbackProgress(before, unconfirmedRollback)) {
            unconfirmedRollback = null;
            return before;
          }
          throw Error(
            'Updater response timed out. Open Recovery to check status.'
          );
        }
        if (before.engineUpdate) return rpc(method, payload);
        if (
          !before.id ||
          !before.edition ||
          before.canRollback !== true ||
          restoring(before)
        )
          throw Error('System updater operation failed. Open Recovery.');
        return submitRollback(payload, before).then(function (state) {
          if (unconfirmedRollback === before) unconfirmedRollback = null;
          return state;
        });
      });
    }
    function acceptStatus(state) {
      if (unconfirmedRollback) {
        // A delayed worker may still expose the pre-rollback offer. Only
        // progress on the requested transaction can confirm this request.
        if (
          options.edition !== unconfirmedRollback.edition ||
          !rollbackProgress(state, unconfirmedRollback)
        )
          return;
        unconfirmedRollback = null;
      }
      // A confirmation may outlive several polls, including one that failed
      // or briefly showed another transaction before the old state returned.
      if (
        !!transaction !== !!state ||
        (transaction &&
          state &&
          (transaction.id !== state.id ||
            transaction.edition !== state.edition ||
            transaction.phase !== state.phase ||
            transaction.release !== state.release ||
            !!transaction.engineUpdate !== !!state.engineUpdate))
      )
        statusRevision++;
      transaction = state;
      errorText = '';
    }
    function enabled() {
      return buttons.filter(function (button) {
        return !button.hidden && !button.disabled;
      });
    }
    function focus(index) {
      var list = enabled();
      if (!list.length) return;
      selected = (index + list.length) % list.length;
      list[selected].focus();
    }
    function close() {
      generation++;
      clearTimeout(timer);
      panel.hidden = true;
      busy = polling = false;
      pendingAction = null;
      if (window.ThemeRuntime) window.ThemeRuntime.resume('system-updates');
      var callback = options.onClose;
      if (callback) callback();
      else if (previous && previous.focus) previous.focus();
    }
    function render(preserveFocus) {
      if (!panel) return;
      var focused = document.activeElement;
      editionLabel.textContent =
        options.edition === 'root' ? 'Root' : 'No-root';
      editionLabel.hidden = singleTile();
      var rows = (offer && offer.components) || [];
      versions.textContent = rows
        .map(function (component) {
          var labels = {
            home: 'Home',
            helper: 'Home Helper',
            updater: 'Home Updater',
            root: 'Root Home',
            'root-updater': 'Root Updater',
            'root-infrastructure': 'Home control runtime'
          };
          return (
            t(labels[component.name] || component.name) +
            ': ' +
            t('Installed: {version}', {
              version: component.installed || t('unknown')
            }) +
            (component.version == null
              ? ''
              : '  →  ' +
                t('Available: {version}', { version: component.version }))
          );
        })
        .join('\n');
      if (singleTile()) {
        var productVersions = [];
        if (offer && offer.installedRelease)
          productVersions.push(
            t('Installed: {version}', { version: offer.installedRelease })
          );
        if (offer && offer.release && offer.canInstall)
          productVersions.push(
            t('Available: {version}', { version: offer.release })
          );
        versions.textContent = productVersions.join('  →  ');
      }
      var descriptions = {
        complete: 'Update complete. Your apps and settings are preserved.',
        'rolled-back': 'Previous version and profile restored.',
        aborted:
          'Update stopped before replacement. Check status before trying again.',
        'recovery-required':
          'Recovery required. Refresh status before trying again. Rollback is blocked until the installer has definitely stopped.',
        verifying: 'Checking the updated launcher and restored settings…',
        'verifying-rollback':
          'Checking the restored launcher and saved profile…',
        'rolling-back': 'Restoring previous components and saved profile…'
      };
      var phase = transaction && transaction.phase;
      var displayError =
        stickyError || errorText || (!recovery && !phase && checkError);
      message.textContent = displayError
        ? t(displayError)
        : phase
          ? t(
              descriptions[phase] ||
                'Update state: {status}. Keep the TV powered on.',
              { status: phase }
            )
          : busy
            ? t('Checking for updates…')
            : recovery
              ? t('No previous update is saved for rollback yet.')
              : offer && offer.canInstall
                ? t('A signed system update is available.')
                : t('Your apps and settings stay saved.');
      if (unconfirmedRollback)
        message.textContent =
          (displayError ? t(displayError) + '\n' : '') +
          t('Keep the TV powered on. Status will refresh automatically.');
      if (!recovery && phase && checkError)
        message.textContent += '\n' + t(checkError);
      if (
        !recovery &&
        !displayError &&
        offer &&
        !offer.canInstall &&
        offer.reason &&
        !phase
      ) {
        var reasons = {
          'Infrastructure inventory changed; computer migration required':
            'This update requires a computer migration. Keep recovery records.',
          'feed-unavailable':
            'Update information is not available yet. Try again later.',
          'connection-error':
            'Could not connect to check for updates. Check your connection and try again.',
          current: 'All components are up to date.',
          'root-required':
            'Update available. Without root, install it from a computer using the guide.',
          'missing-rollback':
            'A verified recovery package for this version is missing. Run the one-time computer setup.',
          'missing-baseline':
            'A verified recovery package for this version is missing. Run the one-time computer setup.'
        };
        message.textContent +=
          '\n' +
          t(reasons[offer.reason] || 'Update unavailable: {reason}', {
            reason: offer.reason
          });
      }
      if (!profileAvailable() && !recovery)
        message.textContent +=
          '\n' + t('For regular updates, open Home settings.');
      if (
        transaction &&
        transaction.homeResume &&
        transaction.homeResume.status === 'failed'
      )
        message.textContent +=
          '\n' +
          t(
            'Home control could not be restored automatically. Open Home settings.'
          );
      if (transaction && transaction.error)
        message.textContent +=
          '\n' + String(transaction.error.message || transaction.error);
      if (otherEdition())
        message.textContent +=
          '\n' + t('Recovery belongs to the other installed edition.');
      window.HomeReleaseNotes.render(
        notes,
        (!recovery && offer && offer.notes) || ''
      );
      notesHeading.hidden = notes.hidden = recovery || !offer || !offer.notes;
      buttons[0].hidden = recovery;
      buttons[0].disabled = busy || polling;
      buttons[1].hidden = recovery && !(offer && offer.selfUpdate);
      buttons[1].textContent = t(
        recovery
          ? singleTile()
            ? 'Repair updates'
            : 'Reinstall System Updater'
          : singleTile()
            ? 'Update Clean Your TV'
            : 'Update all'
      );
      buttons[1].disabled =
        statusFailed ||
        busy ||
        polling ||
        !!unconfirmedRollback ||
        !!active() ||
        otherEdition() ||
        !profileAvailable() ||
        !offer ||
        !(recovery ? offer.canRepair : offer.canInstall);
      buttons[2].textContent = t(recovery ? 'Refresh status' : 'Recovery');
      buttons[2].disabled = busy || polling;
      buttons[3].hidden = !recovery;
      buttons[3].textContent = t(
        transaction && transaction.engineUpdate
          ? 'Cancel updater operation'
          : 'Roll back'
      );
      buttons[3].disabled =
        statusFailed ||
        busy ||
        polling ||
        !!unconfirmedRollback ||
        !!restoring(transaction) ||
        otherEdition() ||
        !transaction ||
        transaction.canRollback !== true;
      buttons[4].textContent = t(
        options.standalone && !tileRecovery() ? 'Open Home' : 'Back'
      );
      if (visible()) {
        if (preserveFocus && enabled().indexOf(focused) >= 0)
          selected = enabled().indexOf(focused);
        else focus(selected);
      }
    }
    function schedule() {
      clearTimeout(timer);
      if (visible())
        timer = setTimeout(function () {
          refresh(false, true);
        }, 1500);
    }
    function readOffer(edition) {
      return rpc('check', { edition: edition }).then(function (value) {
        // Older supervisors compare release tags only. New engines can update independently.
        if (
          value &&
          !value.selfUpdate &&
          value.canInstall &&
          value.components &&
          value.components.length &&
          value.components.every(function (component) {
            return (
              typeof component.installed === 'string' &&
              component.installed === component.version
            );
          })
        ) {
          value.canInstall = false;
          value.reason = 'current';
        }
        return value;
      });
    }
    function check(edition, fallback) {
      return rpc('status', {}).then(
        function () {
          return readOffer(edition);
        },
        function (error) {
          if (error.unavailable && fallback) return fallback();
          throw error;
        }
      );
    }
    function checkOffer(request) {
      return readOffer(options.edition)
        .then(function (value) {
          if (request === generation) {
            offer = value;
            checkError = '';
          }
        })
        .catch(function () {
          if (request !== generation) return;
          checkError = 'Update information could not be verified.';
          if (offer) offer.canInstall = offer.canRepair = false;
        });
    }
    function checkAgain() {
      refresh(true);
    }
    // A background status read leaves the current controls interactive.
    // Keep at most one action until the same panel has rendered fresh state.
    function afterPoll(action) {
      if (busy || !visible()) return;
      if (!polling) return action();
      pendingAction = action;
      busy = true;
      message.textContent = t('Checking for updates…');
    }
    function refresh(check, background) {
      if (busy || polling || !visible()) return Promise.resolve();
      var request = generation;
      if (background) polling = true;
      else {
        busy = true;
        render(true);
      }
      return readStatus()
        .then(function (state) {
          if (request !== generation) return;
          statusFailed = false;
          acceptStatus(state);
          if (check && !unconfirmedRollback) return checkOffer(request);
        })
        .catch(function (error) {
          if (request !== generation) return;
          statusFailed = true;
          statusRevision++;
          errorText = error.message;
        })
        .then(function () {
          if (request !== generation) return;
          var action = pendingAction;
          pendingAction = null;
          busy = polling = false;
          render(true);
          schedule();
          // An explicit check starts with a fresh read even if the poll failed.
          if (action && (!statusFailed || action === checkAgain) && visible())
            action();
        });
    }
    function operation(method, payload) {
      if (
        busy ||
        polling ||
        unconfirmedRollback ||
        !visible() ||
        otherEdition()
      )
        return;
      var request = generation,
        rollbackId =
          method === 'rollback' &&
          transaction &&
          !transaction.engineUpdate &&
          transaction.id;
      // Back can close the panel before the transport settles. Keep the
      // receipt guard in the renderer until the same operation progresses.
      if (tileRecovery()) {
        payload = { edition: options.edition, transaction: transaction.id };
      }
      busy = true;
      errorText = '';
      clearTimeout(timer);
      var result = rollbackId
        ? submitRollback(payload, {
            id: rollbackId,
            edition: options.edition,
            phase: transaction.phase
          })
        : rpc(method, payload);
      render(true);
      result
        .then(function (state) {
          if (request !== generation) return;
          if (state && state.phase) acceptStatus(state);
        })
        .catch(function (error) {
          if (request !== generation) return;
          errorText = error.message;
        })
        .then(function () {
          if (request !== generation) return;
          busy = false;
          render(true);
          schedule();
        });
    }
    function confirm(settings, callback) {
      var request = generation,
        revision = statusRevision;
      if (window.HomeI18n && window.HomeI18n.confirm)
        window.HomeI18n.confirm(settings, function () {
          if (request !== generation || !callback) return;
          var action = callback;
          callback = null;
          afterPoll(function () {
            if (!statusFailed && revision === statusRevision) action();
          });
        });
    }
    function install() {
      if (busy || buttons[1].disabled || !visible()) return;
      var repair = recovery;
      var request = generation,
        release = offer.release;
      confirm(
        {
          title: repair
            ? singleTile()
              ? 'Repair updates'
              : 'Reinstall System Updater?'
            : 'Install system update?',
          message: repair
            ? t(
                singleTile()
                  ? 'Keep the TV powered on. Status will refresh automatically.'
                  : 'Reinstall only System Updater. Home and your settings will stay unchanged. Keep the TV powered on.'
              )
            : t('Available: {version}', { version: release }) +
              '\n' +
              t(
                'Home will close during installation. Your apps and settings will be saved.'
              ),
          action: repair
            ? singleTile()
              ? 'Repair updates'
              : 'Reinstall System Updater'
            : 'Install update'
        },
        function () {
          if (
            request !== generation ||
            buttons[1].disabled ||
            !visible() ||
            recovery !== repair ||
            offer.release !== release
          )
            return;
          busy = true;
          clearTimeout(timer);
          render(true);
          var capture =
            options.edition === 'root'
              ? Promise.resolve().then(function () {
                  return window.RootProfile.capture({ system: true });
                })
              : new Promise(function (resolve, reject) {
                  window.HomeProfile.capture(function (error, profile) {
                    if (error) reject(error);
                    else resolve(profile);
                  });
                });
          if (!repair && singleTile()) {
            capture = capture.then(function (profile) {
              if (!profile)
                throw Error(
                  'Could not save your complete profile. Nothing was installed.'
                );
              return window.HomeBrowserProfile.capture().then(function (state) {
                profile.browserState = state;
                return profile;
              });
            });
          }
          capture
            .then(function (profile) {
              if (request !== generation || !visible()) return;
              if (!profile)
                throw Error(
                  'Could not save your complete profile. Nothing was installed.'
                );
              var payload = {
                edition: options.edition,
                profile: profile
              };
              if (!repair) payload.release = release;
              if (
                profile.browserState &&
                unescape(encodeURIComponent(JSON.stringify(payload))).length >
                  4 * 1024 * 1024 -
                    1024 +
                    (profile.browserState.themes
                      ? unescape(
                          encodeURIComponent(
                            JSON.stringify(profile.browserState.themes)
                          )
                        ).length - 2
                      : 0)
              )
                throw Error(
                  'The backup is too large. To update, remove a downloaded theme or personal wallpaper you no longer need.'
                );
              return rpc(repair ? 'repair' : 'install', payload);
            })
            .then(function (state) {
              if (request === generation && state) transaction = state;
            })
            .catch(function (error) {
              if (request === generation) errorText = error.message;
            })
            .then(function () {
              if (request !== generation) return;
              busy = false;
              render(true);
              schedule();
            });
        }
      );
    }
    function build() {
      function element(tag, parent, id, className, text) {
        var node = document.createElement(tag);
        if (id) node.id = id;
        if (className) node.className = className;
        if (text) node.textContent = t(text);
        parent.appendChild(node);
        return node;
      }
      panel = element(
        'section',
        document.body,
        'systemUpdates',
        'root-settings root-updates'
      );
      panel.hidden = true;
      panel.setAttribute('role', 'dialog');
      panel.setAttribute('aria-modal', 'true');
      panel.setAttribute('aria-label', t('Software updates'));
      var card = element('div', panel, null, 'root-settings-card');
      var heading = element('div', card, null, 'settings-heading');
      element('h1', heading, null, null, 'Software updates');
      editionLabel = element('span', heading, null, 'settings-edition');
      reading = element('div', card, 'systemUpdateReading', 'update-notes');
      reading.setAttribute('role', 'region');
      reading.setAttribute('aria-label', t('Software updates'));
      versions = element(
        'p',
        reading,
        'systemUpdateVersions',
        'root-update-details'
      );
      message = element(
        'p',
        reading,
        'systemUpdateStatus',
        'root-update-status'
      );
      message.setAttribute('aria-live', 'polite');
      notesHeading = element(
        'h2',
        reading,
        null,
        'update-notes-heading',
        'Release notes'
      );
      notes = element('div', reading, null, 'release-notes-content');
      var actions = element(
        'div',
        card,
        null,
        'renewal-actions update-actions'
      );
      buttons = [
        'Try again',
        'Update all',
        'Recovery',
        'Roll back',
        'Back'
      ].map(function (label, index) {
        var ids = [
          'systemUpdateCheck',
          'systemUpdateInstall',
          'systemUpdateRecovery',
          'systemUpdateRollback',
          'systemUpdateBack'
        ];
        var button = element('button', actions, ids[index], null, label);
        button.onfocus = function () {
          selected = enabled().indexOf(button);
        };
        button.onmouseover = function () {
          button.focus();
        };
        return button;
      });
      buttons[0].onclick = function () {
        stickyError = '';
        afterPoll(checkAgain);
      };
      buttons[1].onclick = install;
      buttons[2].onclick = function () {
        if (busy) return;
        if (!recovery) {
          recovery = true;
          render(true);
          afterPoll(checkAgain);
        } else {
          stickyError = '';
          var id = transaction && transaction.id;
          afterPoll(function () {
            if (
              unconfirmedRollback ||
              otherEdition() ||
              id !== (transaction && transaction.id) ||
              (tileRecovery() && !id)
            )
              refresh(false);
            else operation('reconcile', {});
          });
        }
      };
      buttons[3].onclick = function () {
        if (busy || buttons[3].disabled) return;
        var request = generation,
          expected = transaction;
        confirm(
          {
            title: transaction.engineUpdate
              ? 'Cancel updater operation?'
              : 'Restore previous system?',
            message: transaction.engineUpdate
              ? t(
                  'Cancel this updater operation and keep Home and your settings unchanged.'
                )
              : t(
                  'Restore all previous components and pre-update settings. Settings changed after the update will be lost. Keep the TV powered on.'
                ),
            action: transaction.engineUpdate
              ? 'Cancel updater operation'
              : 'Restore previous system'
          },
          function () {
            if (
              request === generation &&
              transaction &&
              recovery &&
              transaction.id === expected.id &&
              transaction.edition === expected.edition &&
              transaction.phase === expected.phase &&
              !!transaction.engineUpdate === !!expected.engineUpdate &&
              !buttons[3].disabled
            )
              operation('rollback', {});
          }
        );
      };
      buttons[4].onclick = function () {
        pendingAction = null;
        if (recovery && !options.recovery && !options.standalone) {
          recovery = false;
          render();
          refresh(true);
        } else close();
      };
      element(
        'p',
        card,
        null,
        'update-hint',
        '↑ ↓ Read notes · ← → Choose action · Back Close'
      );
      document.addEventListener(
        'keydown',
        function (event) {
          if (
            !visible() ||
            [9, 13, 27, 37, 38, 39, 40, 461].indexOf(event.keyCode) < 0
          )
            return;
          event.preventDefault();
          event.stopImmediatePropagation();
          if (event.keyCode === 27 || event.keyCode === 461) {
            buttons[4].click();
            return;
          }
          if (event.keyCode === 38 || event.keyCode === 40) {
            window.HomeReleaseNotes.scroll(
              reading,
              event.keyCode === 38 ? -1 : 1
            );
            return;
          }
          if (event.keyCode === 13) {
            var list = enabled();
            if (!event.repeat && list.length)
              list[selected % list.length].click();
            return;
          }
          focus(
            selected +
              (event.keyCode === 37 || (event.keyCode === 9 && event.shiftKey)
                ? -1
                : 1)
          );
        },
        true
      );
    }
    function open(value) {
      if (window.ThemeRuntime) window.ThemeRuntime.suspend('system-updates');
      var request = ++generation,
        supervisorSeen = false;
      clearTimeout(timer);
      options = value || {};
      options.edition = options.edition === 'root' ? 'root' : 'no-root';
      if (!panel) build();
      if (panel.hidden) previous = document.activeElement;
      busy = true;
      polling = statusFailed = false;
      pendingAction = null;
      transaction = offer = null;
      stickyError = options.error || '';
      errorText = checkError = '';
      recovery = options.recovery === true;
      selected = 0;
      if (options.external) {
        busy = false;
        panel.hidden = false;
        render();
        versions.textContent = '';
        message.textContent = t(
          'Continue in Clean Your TV on your computer or Android phone.'
        );
        notesHeading.hidden = notes.hidden = true;
        buttons.slice(0, 4).forEach(function (button) {
          button.hidden = true;
        });
        focus(0);
        return Promise.resolve();
      }
      return readStatus()
        .then(function (state) {
          if (request !== generation) return;
          supervisorSeen = true;
          acceptStatus(state);
          panel.hidden = false;
          render();
          if (!recovery && !unconfirmedRollback) return checkOffer(request);
        })
        .catch(function (error) {
          if (request !== generation) return;
          if (
            !supervisorSeen &&
            !unconfirmedRollback &&
            error.unavailable &&
            options.fallback
          ) {
            panel.hidden = true;
            if (window.ThemeRuntime)
              window.ThemeRuntime.resume('system-updates');
            options.fallback();
            return;
          }
          errorText = error.message;
          panel.hidden = false;
        })
        .then(function () {
          if (request !== generation) return;
          busy = false;
          render();
          schedule();
        });
    }
    window.SystemUpdates = {
      open: open,
      openExternal: function (value) {
        return open({
          edition: value.edition,
          onClose: value.onClose,
          external: true
        });
      },
      rpc: publicRpc,
      restoreStartupProfile: restoreStartupProfile,
      check: check,
      isOpen: visible
    };
  })();
});
