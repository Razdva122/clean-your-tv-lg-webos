// The installed companion is optional for every theme except Ribbon.
// Never infer its presence from a previous launch, a preference or a package ID alone.
window.installSplitAvailability = function (call, version, repair, notify) {
  'use strict';
  var id = 'click.cytv.root.overlay';
  var latest = 0,
    available = null;
  function verify() {
    var ticket = ++latest;
    return new Promise(function (resolve, reject) {
      call(
        'luna://com.webos.applicationManager/getAppInfo',
        { id: id },
        function (reply) {
          if (ticket !== latest) return reject(Error('Cancelled'));
          var info = reply && reply.returnValue === true && reply.appInfo;
          available = !!(
            info &&
            info.id === id &&
            info.version === version &&
            info.defaultWindowType === 'overlay' &&
            info.transparent !== false
          );
          if (available) return resolve();
          var error = Error(
            window.HomeI18n.t(
              'Ribbon needs a compatible Overlay. Install or update {app}, then try again.',
              { app: repair }
            )
          );
          error.overlayUnavailable = true;
          reject(error);
        },
        3000
      );
    });
  }
  window.SplitAvailability = {
    verify: verify,
    available: function () {
      return available;
    },
    refresh: function (done) {
      available = null;
      verify().then(done, function (error) {
        if (!error.overlayUnavailable) return;
        done();
        var theme = window.ThemeManager.current();
        if (theme && theme.id === 'builtin:ribbon' && !document.hidden)
          notify(error.message, 8000);
      });
    }
  };
};
