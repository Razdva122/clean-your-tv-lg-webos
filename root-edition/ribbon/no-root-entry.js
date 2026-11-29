// No-root Helper associates physical Home with its authenticated foreground sample.
window.NoRootRibbon = {
  popupId: 'com.gathin.tvhome.ribbon',
  homeRequest: function (params) {
    var hint = params && params.cytvHome;
    return !!(
      hint &&
      Object.keys(params).length === 1 &&
      hint.reason === 'home' &&
      Number.isSafeInteger(hint.generation) &&
      hint.generation >= 0
    );
  },
  context: function (call, done, params) {
    var start = Date.now();
    var deadline = start + 1900;
    function request() {
      var remaining = deadline - Date.now();
      if (remaining <= 0) {
        done(false);
        return;
      }
      call(
        'luna://com.gathin.tvhome.renewal/ribbonPresentationContext',
        {},
        function (reply) {
          // The bridge returns busy before admitting a foreground lookup.
          if (
            reply &&
            reply.returnValue === false &&
            reply.errorText === 'Home control busy' &&
            Date.now() + 120 < deadline
          ) {
            setTimeout(request, 120);
            return;
          }
          var state = window.HomePresentation.nativeContext(
            reply,
            params.cytvHome.generation,
            Date.now() - start
          );
          var session = reply && reply.session;
          done(
            !!(
              state &&
              state.eligible &&
              state.content &&
              typeof session === 'string' &&
              /^[a-f0-9]{32}$/.test(session)
            ),
            session
          );
        },
        remaining
      );
    }
    request();
  }
};
