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
  context: function (call, done, params, fallback) {
    var start = Date.now();
    // A timed-out popup lookup can occupy the shared service channel for 5s.
    // Wait for admission, then require a fresh answer to this particular query.
    var deadline = start + (fallback ? 5500 : 1900);
    function request() {
      var sent = Date.now(),
        remaining = deadline - sent;
      if (sent < start || remaining <= 0) {
        done(false, null, null, false);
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
              (fallback
                ? reply &&
                  reply.returnValue === true &&
                  reply.ribbonForeground === true &&
                  reply.generation === params.cytvHome.generation &&
                  Date.now() >= sent &&
                  Date.now() - sent <= 1900 &&
                  Date.now() <= deadline
                : state && state.eligible && state.content) &&
              typeof session === 'string' &&
              /^[a-f0-9]{32}$/.test(session)
            ),
            session,
            reply && reply.sourceRevision,
            !!(
              state &&
              typeof session === 'string' &&
              /^[a-f0-9]{32}$/.test(session) &&
              Date.now() <= deadline
            )
          );
        },
        Math.min(remaining, 1900)
      );
    }
    request();
  }
};
