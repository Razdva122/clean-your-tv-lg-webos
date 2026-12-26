'use strict';
// The tile is informational. Only boot callbacks and an explicit UI action start
// the controller; opening Helper must never clear an emergency-stop latch.
var root = '/media/developer/apps/usr/palm/applications/com.local.nativehome';
var params;
try {
  params = JSON.parse(process.argv[2] || '{}');
} catch (_) {
  params = {};
}
if (
  params.nativeHomePairingScreen === true &&
  !params.nativeHomeAuto &&
  !params.nativeHomeStart &&
  !params.nativeHomeSetup
) {
  require('./open-pair-screen')(root, params.nativeHomeLanguage);
} else if (
  params.nativeHomeAuto === true ||
  params.nativeHomeStart === true ||
  (typeof params.nativeHomeSetup === 'string' &&
    /^[IS][a-f0-9]{32}$/.test(params.nativeHomeSetup))
) {
  var start = { nativeHomeAuto: params.nativeHomeAuto === true };
  if (start.nativeHomeAuto && params.nativeHomeBoot === true)
    start.nativeHomeBoot = true;
  if (typeof params.nativeHomeSetup === 'string')
    start.nativeHomeSetup = params.nativeHomeSetup;
  else if (!start.nativeHomeAuto && params.nativeHomeStart === true) {
    start.nativeHomeStart = true;
    if (params.nativeHomePanel === true) start.nativeHomePanel = true;
  }
  var child = require('child_process').spawn(
    root + '/detach',
    [JSON.stringify(start), '--controller'],
    { detached: true, stdio: 'ignore' }
  );
  child.on('error', function () {
    process.exit(1);
  });
  child.unref();
} else {
  // Only a UI hint. The native start still requires explicit confirmation
  // and enforces the current stop generation.
  var panel = { showHelper: true };
  if (typeof CYTV_TWO_PACKAGE !== 'undefined' && CYTV_TWO_PACKAGE === true)
    panel.helperStopped = require('fs').existsSync(root + '/state/blocked');
  // Anonymous public-bus caller: the controller already owns the app LS2 name.
  require('child_process').execFile(
    '/usr/bin/luna-send-pub',
    [
      '-n',
      '1',
      'luna://com.webos.applicationManager/launch',
      JSON.stringify({ id: 'com.gathin.tvhome', params: panel })
    ],
    { timeout: 5000 },
    function (error, stdout) {
      if (
        typeof CYTV_TWO_PACKAGE !== 'undefined' &&
        CYTV_TWO_PACKAGE === true
      ) {
        var launched = false;
        try {
          launched = !error && JSON.parse(stdout).returnValue === true;
        } catch (_) {}
        if (!launched) {
          var text = /^ru/i.test(process.env.LANG || process.env.LANGUAGE || '')
            ? 'Установите 1. Home в Homebrew Channel и откройте его.'
            : 'Install 1. Home in Homebrew Channel and open it.';
          require('child_process').execFile(
            '/usr/bin/luna-send-pub',
            [
              '-n',
              '1',
              'luna://com.webos.notification/createToast',
              JSON.stringify({ message: text })
            ],
            { timeout: 3000 },
            function () {
              process.exit(1);
            }
          );
          return;
        }
      }
      process.exit(error ? 1 : 0);
    }
  );
}
