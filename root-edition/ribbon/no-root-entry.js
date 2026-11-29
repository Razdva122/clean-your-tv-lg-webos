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
    call(
      'luna://com.gathin.tvhome.renewal/presentationContext',
      {},
      function (reply) {
        var state = window.HomePresentation.nativeContext(
          reply,
          params.cytvHome.generation,
          Date.now() - start
        );
        done(!!(state && state.eligible && state.content));
      },
      1900
    );
  }
};
