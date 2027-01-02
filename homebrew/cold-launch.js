// Inline before external scripts. WAM can dispatch the cold event while
// Home is still loading its visibility, presentation and screensaver code.
(function () {
  'use strict';
  if (
    !/\bWeb0S\b.*\bChrome\/53\..*\bWebAppManager\b/.test(
      window.navigator.userAgent
    ) ||
    document.documentElement.getAttribute('data-cytv-window') !== 'popup'
  )
    return;
  var launch;
  function capture(event) {
    if (!launch) launch = event;
  }
  document.addEventListener('webOSLaunch', capture, true);
  window.takeColdHomeLaunch = function () {
    document.removeEventListener('webOSLaunch', capture, true);
    delete window.takeColdHomeLaunch;
    return launch;
  };
})();
