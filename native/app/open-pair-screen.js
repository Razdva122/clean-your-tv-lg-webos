'use strict';
var cp = require('child_process');
var readline = require('readline');
module.exports = function (root, language) {
  var child = cp.spawn(
    root + '/pair-screen',
    [
      language === 'ru' ||
      (language !== 'en' &&
        /^ru/i.test(process.env.LANG || process.env.LANGUAGE || ''))
        ? 'ru'
        : 'en'
    ],
    { cwd: root, stdio: ['pipe', 'pipe', 'ignore'] }
  );
  var alive = true,
    action = function () {};
  var states = {
    checking: 'c',
    ready: 'r',
    waiting: 'w',
    declined: 'd',
    unavailable: 'f'
  };
  var storage = require('./state-permissions');
  function log(state, proof, error) {
    var event = { event: 'manual-pair-screen', state: state };
    if (typeof proof === 'string' && /^[a-f0-9]{64}$/.test(proof))
      event.canarySha256 = proof;
    if (
      error &&
      typeof error.code === 'string' &&
      /^storage-[a-zA-Z-]+(?::-?[0-9]{1,9})?$/.test(error.code)
    )
      event.storageIssue = error.code;
    try {
      storage.appendLog(root + '/state', JSON.stringify(event));
    } catch (_) {}
  }
  function close() {
    if (!alive) return;
    alive = false;
    child.stdin.end();
  }
  child.on('error', function () {
    log('window-error');
    close();
  });
  child.on('exit', function (code) {
    if (code) log('window-error');
    close();
    process.exit(code === 0 ? 0 : 1);
  });
  child.stdin.on('error', close);
  var input = readline.createInterface({ input: child.stdout });
  input.on('line', function (line) {
    if (line === 'pair' || line === 'visible') action(line);
  });
  var bus = new (require('/usr/lib/node_modules/webos-service'))(
    'com.local.nativehome'
  );
  // webos-service exits after about five idle seconds once the storage calls
  // finish. Hold one foreground activity for this process while its window is open.
  bus.activityManager.create('manual-home-helper-setup', function () {});
  var enrollment = require('./tv-enrollment')(bus, root);
  var view = {
    active: function () {
      return alive;
    },
    onAction: function (f) {
      action = f;
    },
    show: function (state) {
      if (alive && states[state]) child.stdin.write(states[state]);
    }
  };
  function launch(id, params) {
    return new Promise(function (resolve, reject) {
      var timer = setTimeout(function () {
        reject(Error('launch-unconfirmed'));
      }, 5000);
      bus.call(
        'luna://com.webos.applicationManager/launch',
        { id: id, params: params },
        function (r) {
          clearTimeout(timer);
          if (r && r.payload && r.payload.returnValue === true) resolve();
          else reject(Error('launch-denied'));
        }
      );
    });
  }
  require('./manual-screen')(view, {
    log: log,
    probe: function () {
      return enrollment.perform('pairingProbe', view.active);
    },
    pair: function () {
      return enrollment.perform('pairWithTV', view.active);
    },
    startController: function (generation) {
      var detached = cp.spawn(
        root + '/detach',
        [JSON.stringify({ nativeHomeSetup: generation }), '--after-manual'],
        { detached: true, stdio: ['pipe', 'ignore', 'ignore'] }
      );
      detached.on('error', function () {
        log('start-unavailable');
      });
      detached.unref();
    },
    openHome: function () {
      var stopped =
        typeof CYTV_TWO_PACKAGE !== 'undefined' &&
        CYTV_TWO_PACKAGE === true &&
        require('fs').existsSync(root + '/state/blocked');
      return launch(
        'com.gathin.tvhome',
        stopped
          ? { showHelper: true, helperStopped: true, helperPaired: true }
          : {}
      );
    },
    finish: function () {
      log('paired');
      if (alive) child.stdin.write('x');
    }
  }).catch(function () {
    log('window-error');
    close();
  });
};
