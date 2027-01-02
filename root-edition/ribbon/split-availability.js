// The installed companion is optional for every theme except Ribbon.
// Never infer its presence from a previous launch, a preference or a package ID alone.
window.installSplitAvailability = function (call, version, repair, notify) {
  'use strict';
  var id = 'click.cytv.root.overlay';
  var expected = { id: id, version: version, defaultWindowType: 'overlay' };
  var latest = 0,
    available = null,
    refreshing = false,
    pending;
  function mismatch(info) {
    return (
      info.transparent === false ||
      Object.keys(expected).some(function (key) {
        return info[key] !== undefined && info[key] !== expected[key];
      })
    );
  }
  function complete(info) {
    return Object.keys(expected).every(function (key) {
      return info[key] !== undefined;
    });
  }
  function verify(saved) {
    refreshing = saved === true;
    var ticket = ++latest;
    if (pending) pending.finish(null);
    return new Promise(function (resolve, reject) {
      var timer;
      function finish(info) {
        clearTimeout(timer);
        if (pending && pending.finish === finish) pending = null;
        if (ticket !== latest) return reject(Error('Cancelled'));
        refreshing = false;
        available = !!info && complete(info) && !mismatch(info);
        if (available) return resolve();
        var error = Error(
          window.HomeI18n.t(
            'Ribbon needs a compatible Overlay. Install or update {app}, then try again.',
            { app: repair }
          )
        );
        error.overlayUnavailable = true;
        reject(error);
      }
      call(
        'luna://com.webos.applicationManager/getAppInfo',
        { id: id },
        function (reply) {
          if (ticket !== latest) return finish(null);
          var info = reply && reply.returnValue === true && reply.appInfo;
          // A public SAM caller can get a denial, timeout or limited metadata.
          // Never override a concrete mismatch or an explicit missing package.
          if (info && (mismatch(info) || complete(info))) return finish(info);
          if (
            (reply && reply.errorCode === 1) ||
            !window.crypto ||
            !window.crypto.getRandomValues
          )
            return finish(null);
          // A cold Overlay can miss the first relaunch. Only a lost reply
          // during saved-theme restoration gets one new challenge.
          function probe(retry) {
            var nonce = window.splitToken();
            pending = { nonce: nonce, finish: finish };
            timer = setTimeout(function () {
              if (!pending || pending.nonce !== nonce) return;
              if (retry && ticket === latest && !document.hidden)
                return probe(false);
              finish(null);
            }, 5000);
            call(
              'luna://com.webos.applicationManager/launch',
              {
                id: id,
                // SAM acknowledges a repeated full preload without forwarding
                // its parameters. Deliver a normal relaunch with no layout.
                params: {
                  ribbonUpdate: true,
                  ribbonProbe: nonce
                }
              },
              function (result) {
                if (
                  pending &&
                  pending.nonce === nonce &&
                  result &&
                  result.returnValue === false &&
                  !result.bridgeTimeout
                )
                  finish(null);
              },
              5000
            );
          }
          probe(saved === true);
        },
        3000
      );
    });
  }
  window.SplitAvailability = {
    receive: function (detail) {
      if (pending && detail.ribbonProbeReply === pending.nonce)
        pending.finish(detail);
    },
    verify: verify,
    available: function () {
      return available;
    },
    refresh: function (done) {
      if (refreshing) return;
      available = null;
      verify(true).then(done, function (error) {
        if (!error.overlayUnavailable) return;
        done();
        var theme = window.ThemeManager.current();
        if (theme && theme.id === 'builtin:ribbon' && !document.hidden)
          notify(error.message, 8000);
      });
    }
  };
};
