(function (root) {
  'use strict';

  var document = root.document;
  // Older webOS WebKit exposes only the prefixed Page Visibility API.
  var prefixed =
    typeof document.hidden === 'undefined' &&
    typeof document.webkitHidden !== 'undefined';
  var property = prefixed ? 'webkitHidden' : 'hidden';
  var event = prefixed ? 'webkitvisibilitychange' : 'visibilitychange';

  root.HomePageVisibility = {
    isHidden: function () {
      return !!document[property];
    },
    onChange: function (listener) {
      document.addEventListener(event, listener);
    }
  };
})(window);
