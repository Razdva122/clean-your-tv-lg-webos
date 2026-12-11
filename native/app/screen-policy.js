'use strict';
function isStockHome(id) {
  return id === 'com.webos.app.home' || id === 'com.webos.app.fullhome';
}
module.exports = function (apps) {
  var previous = null,
    gapSince = null,
    backSince = null,
    backUntil = 0,
    backConsumed = false;
  function clearBack() {
    backSince = null;
    backUntil = 0;
    backConsumed = false;
  }
  return {
    reset: function () {
      previous = null;
      gapSince = null;
      clearBack();
    },
    clearBack: clearBack,
    back: function (down, now) {
      if (down) {
        if (backSince === null) {
          backSince = now;
          backUntil = 0;
          backConsumed = false;
        }
        return false;
      }
      if (backSince === null) return false;
      var elapsed = now - backSince;
      if (!backConsumed && elapsed >= 700 && elapsed <= 10000)
        backUntil = now + 2500;
      backSince = null;
      return elapsed >= 0 && elapsed < 700;
    },
    next: function (id, now, onUnknownExit) {
      // webOS briefly reports no foreground app between app exit and LG Home.
      // Keep that origin only for a bounded gap; any real intermediate app resets it.
      if (id === '') {
        if (gapSince === null) gapSince = now;
        return false;
      }
      if (id === 'com.gathin.tvhome') clearBack();
      var intentionalHome =
        isStockHome(id) &&
        !backConsumed &&
        ((backSince !== null &&
          now - backSince >= 700 &&
          now - backSince <= 10000) ||
          (backUntil > 0 && now <= backUntil));
      if (intentionalHome) {
        backConsumed = true;
        backUntil = 0;
      }
      var source = previous,
        exited =
          !intentionalHome &&
          isStockHome(id) &&
          typeof source === 'string' &&
          source !== '' &&
          !isStockHome(source) &&
          (gapSince === null || now - gapSince <= 2500);
      previous = id;
      gapSince = null;
      if (!exited) return false;
      if (apps.indexOf(source) !== -1) return true;
      if (onUnknownExit) onUnknownExit(source);
      return false;
    }
  };
};
module.exports.isStockHome = isStockHome;
