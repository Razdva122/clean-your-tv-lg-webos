/* HBC exec uses returnValue + stdoutString (service src/service.ts, 2026-10-25).
 * spawn currently emits event while README says type; no streaming assumption. */
(function (root) {
  'use strict';
  var FIXED =
    '/usr/bin/node /media/developer/apps/usr/palm/applications/io.github.razdva122.cytvinstaller/bootstrap.js';
  function failure(code) {
    var error = new Error(
      code === 'homebrew_exec_denied' ? code : 'installer_unavailable'
    );
    error.diagnosticCode = code;
    return error;
  }
  function fail() {
    throw failure('installer_unavailable');
  }
  function id(value) {
    if (typeof value !== 'string' || !/^[a-f0-9]{32}$/.test(value)) fail();
    return value;
  }
  function options(value, allowed) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) fail();
    Object.keys(value).forEach(function (k) {
      if (allowed.indexOf(k) < 0) fail();
    });
    var snapshot = {};
    allowed.forEach(function (k) {
      snapshot[k] = value[k];
    });
    return snapshot;
  }
  var grammar = {
    inspect: /^(--prepare-supervisor( --progress [a-f0-9]{32})?)?$/,
    'inspect-progress': /^[a-f0-9]{32}$/,
    'prepare-runtime': /^$/,
    'no-root-start': /^--operation [a-f0-9]{32} --candidate [a-f0-9]{64}$/,
    'no-root-status': /^--operation [a-f0-9]{32}$/,
    'no-root-resume': /^--operation [a-f0-9]{32}$/,
    restore: /^$/,
    activate: /^$/,
    status: /^--operation [a-f0-9]{32} --verify-current$/,
    'homebrew-remove': /^--operation [a-f0-9]{32}$/,
    'homebrew-remove-status': /^--operation [a-f0-9]{32}$/,
    'homebrew-remove-tile': /^--operation [a-f0-9]{32}$/,
    install:
      /^--operation [a-f0-9]{32} (--resume|--candidate [a-f0-9]{64}( --prepare-supervisor)?( --migrate-packaged-home)?( --activate-after-install| --home-chooser)?)$/,
    remove: /^--operation [a-f0-9]{32} (--resume|--candidate [a-f0-9]{64})$/
  };
  function call(action, tokens) {
    return Promise.resolve().then(function () {
      if (
        typeof action !== 'string' ||
        !Object.prototype.hasOwnProperty.call(grammar, action) ||
        !Array.isArray(tokens) ||
        tokens.some(function (token) {
          return typeof token !== 'string';
        })
      )
        fail();
      var argumentsText = tokens.join(' ');
      if (!grammar[action].test(argumentsText)) fail();
      var command =
        FIXED + ' ' + action + (argumentsText ? ' ' + argumentsText : '');
      if (typeof root.PalmServiceBridge !== 'function')
        throw failure('homebrew_unreachable');
      return new Promise(function (resolve, reject) {
        var bridge = new root.PalmServiceBridge(),
          done = false,
          timer;
        function finish(error, value) {
          if (done) return;
          done = true;
          clearTimeout(timer);
          try {
            bridge.cancel();
          } catch (_) {}
          if (error) reject(failure(error));
          else resolve(value);
        }
        timer = setTimeout(function () {
          finish('homebrew_timeout');
          // Bootstrap can perform several checks before invoking the installer.
          // Leave time for its shared execution deadline and private stage cleanup.
        }, 180000);
        bridge.onservicecallback = function (raw) {
          try {
            var reply = JSON.parse(raw);
            if (
              reply.returnValue === false &&
              typeof reply.errorText === 'string' &&
              /^Denied method call "exec" for category "\/"\.?$/.test(
                reply.errorText
              )
            ) {
              finish('homebrew_exec_denied');
              return;
            }
            if (
              reply.returnValue === false &&
              typeof reply.errorText === 'string' &&
              /^(?:Service does not exist|Service not available|No such service)[:.]?(?: org\.webosbrew\.hbchannel\.service)?[.]?$/.test(
                reply.errorText
              )
            ) {
              finish('homebrew_unreachable');
              return;
            }
            if (reply.returnValue === false) {
              finish(
                action === 'status' ||
                  action === 'homebrew-remove-status' ||
                  action === 'no-root-status'
                  ? 'status_unavailable'
                  : 'installer_unavailable'
              );
              return;
            }
            if (
              reply.returnValue !== true ||
              typeof reply.stdoutString !== 'string' ||
              reply.stdoutString.length > 65536
            )
              fail();
            var value = JSON.parse(reply.stdoutString);
            if (!value || typeof value.state !== 'string') fail();
            // Only a reply for the original request can complete or resume it.
            // No-root may report a missing or unreadable record without an ID.
            var noRoot = action.indexOf('no-root-') === 0;
            if (
              noRoot ||
              action === 'status' ||
              action === 'install' ||
              action === 'remove'
            ) {
              var unboundError =
                noRoot &&
                value.operation === undefined &&
                (value.state === 'unavailable' ||
                  (value.state === 'unknown' &&
                    value.code === 'no-root-operation-unknown'));
              if (
                (value.operation !== tokens[1] && !unboundError) ||
                (value.edition === 'no-root') !== noRoot
              )
                fail();
            }
            finish(false, value);
          } catch (_) {
            finish('homebrew_invalid_reply');
          }
        };
        try {
          bridge.call(
            'luna://org.webosbrew.hbchannel.service/exec',
            JSON.stringify({ command: command })
          );
        } catch (_) {
          finish('homebrew_unreachable');
        }
      });
    });
  }
  function submission(action, value) {
    return Promise.resolve().then(function () {
      value = options(
        value,
        action === 'install'
          ? [
              'operation',
              'candidate',
              'prepareSupervisor',
              'migrate',
              'activateAfterInstall',
              'homeChooser'
            ]
          : ['operation', 'candidate']
      );
      var args = ['--operation', id(value.operation)];
      if (
        typeof value.candidate !== 'string' ||
        !/^[a-f0-9]{64}$/.test(value.candidate)
      )
        fail();
      args.push('--candidate', value.candidate);
      [
        'prepareSupervisor',
        'migrate',
        'activateAfterInstall',
        'homeChooser'
      ].forEach(function (k) {
        if (value[k] !== undefined && typeof value[k] !== 'boolean') fail();
      });
      if (value.prepareSupervisor) args.push('--prepare-supervisor');
      if (value.migrate) args.push('--migrate-packaged-home');
      if (value.activateAfterInstall && value.homeChooser) fail();
      if (value.activateAfterInstall) args.push('--activate-after-install');
      // Home Chooser mode (#997): never combined with activation.
      if (value.homeChooser) args.push('--home-chooser');
      return call(action, args);
    });
  }
  function cleanup(action, operation) {
    return Promise.resolve().then(function () {
      return call(action, ['--operation', id(operation)]);
    });
  }
  var api = {
    watchInspection: function (token, update) {
      token = id(token);
      var timer,
        stopped = false;
      function stop() {
        stopped = true;
        clearTimeout(timer);
      }
      function poll() {
        call('inspect-progress', [token]).then(function (value) {
          if (stopped) return;
          var n = value.completed;
          if (
            value.state === 'checking' &&
            typeof n === 'number' &&
            n > 0 &&
            n <= 7 &&
            n === Math.floor(n)
          )
            update(n);
          if (!stopped) timer = setTimeout(poll, 700);
        }, stop);
      }
      timer = setTimeout(poll, 500);
      return call('inspect', [
        '--prepare-supervisor',
        '--progress',
        token
      ]).then(
        function (value) {
          stop();
          return value;
        },
        function (error) {
          stop();
          throw error;
        }
      );
    },
    inspect: function (value) {
      return Promise.resolve().then(function () {
        value = options(value || {}, ['prepareSupervisor']);
        if (
          value.prepareSupervisor !== undefined &&
          typeof value.prepareSupervisor !== 'boolean'
        )
          fail();
        return call(
          'inspect',
          value.prepareSupervisor ? ['--prepare-supervisor'] : []
        );
      });
    },
    start: function (value) {
      return submission('install', value);
    },
    startNoRoot: function (value) {
      return submission('no-root-start', value);
    },
    noRootStatus: function (operation) {
      return cleanup('no-root-status', operation);
    },
    resumeNoRoot: function (operation) {
      return cleanup('no-root-resume', operation);
    },
    status: function (operation) {
      return Promise.resolve().then(function () {
        return call('status', [
          '--operation',
          id(operation),
          '--verify-current'
        ]);
      });
    },
    restore: function (operation) {
      return Promise.resolve().then(function () {
        if (operation !== undefined) id(operation);
        return call('restore', []);
      });
    },
    remove: function (value) {
      return submission('remove', value);
    },
    cleanRemove: function (operation) {
      return cleanup('homebrew-remove', operation);
    },
    cleanStatus: function (operation) {
      return cleanup('homebrew-remove-status', operation);
    },
    removeInstaller: function (operation) {
      return cleanup('homebrew-remove-tile', operation);
    },
    prepareRuntime: function () {
      return call('prepare-runtime', []);
    },
    activate: function () {
      return call('activate', []);
    },
    resume: function (operation, action) {
      return Promise.resolve().then(function () {
        if (action !== 'install' && action !== 'remove') fail();
        return call(action, ['--operation', id(operation), '--resume']);
      });
    }
  };
  root.InstallerBridge = api;
  if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : this);
