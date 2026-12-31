'use strict';
function isStockHome(id) {
  return id === 'com.webos.app.home' || id === 'com.webos.app.fullhome';
}
module.exports = function (apps, canTap) {
  var previous = null,
    gapSince = null,
    backSince = null,
    backSource = null,
    tap = null,
    backUntil = 0,
    backConsumed = false;
  function clearBack() {
    backSince = null;
    backSource = tap = null;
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
    recentTap: function (now) {
      return tap && now <= tap.until ? tap : null;
    },
    back: function (down, now) {
      if (down) {
        if (backSince === null) {
          backSince = now;
          backSource = previous;
          tap = null;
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
      if (elapsed < 0 || elapsed >= 700 || !backSource) return false;
      if (canTap && canTap(backSource))
        tap = { app: backSource, until: now + 2500 };
      backSource = null;
      return true;
    },
    next: function (id, now, onUnknownExit) {
      // webOS briefly reports no foreground app between app exit and LG Home.
      // Keep that origin only for a bounded gap; any real intermediate app resets it.
      // A watched tuner can also pass through the LG transition cover.
      // Share the first gap's deadline even when blank and cover alternate.
      if (
        id === '' ||
        (id === 'com.webos.app.cpcover' &&
          previous === 'com.webos.app.livetv' &&
          apps.indexOf(previous) !== -1)
      ) {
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
      // LG can replace the app before key-up. Wait for the gesture's
      // duration, even if dismissal protection expires in the meantime.
      var waitForRelease =
        exited &&
        backSince !== null &&
        now - backSince < 700 &&
        backSource === source &&
        canTap &&
        canTap(source);
      if (id !== previous) {
        tap = null;
        if (!waitForRelease && !(isStockHome(previous) && isStockHome(id)))
          backSource = null;
      }
      previous = id;
      gapSince = null;
      // This Home already accounts for the gesture if it becomes a hold.
      if (waitForRelease) backConsumed = true;
      if (!exited || waitForRelease) return false;
      if (apps.indexOf(source) !== -1) return true;
      if (onUnknownExit) onUnknownExit(source);
      return false;
    }
  };
};
module.exports.isStockHome = isStockHome;
