/* Private C1 compositor filter. Every uncertain lease leaves Home with LG.
 * genericTimer uses the compositor clock; wall-clock adjustments cannot renew it.
 * No file access, configd writes or stock Home process changes belong here. */
var cytvC1Generation = 0;
var cytvC1LeaseGeneration = 0;
var cytvC1Healthy = false;
var cytvC1Failed = true;
var cytvC1EverArmed = false;
var cytvC1Embedded = false;
var cytvC1Token = '';
var cytvC1Sequence = 0;
var cytvC1Down = false;
var cytvC1Captured = false;
var cytvC1HomePending = false;
var cytvC1FallbackPending = null;
var cytvC1HomeGeneration = 0;
var cytvC1RibbonGesture = 0;
var cytvC1RibbonSubscription = 0;
var cytvC1UsesRibbon =
  typeof cytvC1Ribbon !== 'undefined' && cytvC1Ribbon === true;

function cytvC1RibbonAllowed() {
  return (
    access.keyFilter.home === true &&
    access.keyAction.launchApp === true &&
    modalAlert.visible === false &&
    bootManager.bootFirstUse === false &&
    systemPropertyService.powerOnlyMode === false
  );
}

function cytvC1Revoke() {
  cytvC1Healthy = false;
  cytvC1Failed = true;
  cytvC1LeaseGeneration++;
  if (cytvC1RibbonSubscription) {
    var subscription = cytvC1RibbonSubscription;
    cytvC1RibbonSubscription = 0;
    try {
      lunaCall.unsubscribe(subscription);
    } catch (_) {}
  }
}

function cytvC1Retry(generation, remaining) {
  if (generation !== cytvC1Generation || cytvC1Failed || !cytvC1Token) return;
  cytvC1Healthy = false;
  if (cytvC1Embedded || !remaining) {
    cytvC1Revoke();
    return;
  }
  // Finish the stock fallback for any captured press before fencing callbacks.
  if (cytvC1FallbackPending) cytvC1FallbackPending();
  // Keep key-down ownership until the paired release.
  cytvC1HomeGeneration++;
  cytvC1RibbonGesture++;
  cytvC1HomePending = false;
  cytvC1Subscribe(++cytvC1Generation, remaining - 1, cytvC1Token);
}

function init(embedded) {
  cytvC1Embedded = embedded === true || cytvC1UsesRibbon;
  var generation = ++cytvC1Generation;
  cytvC1HomeGeneration++;
  cytvC1HomePending = false;
  cytvC1FallbackPending = null;
  cytvC1Revoke();
  cytvC1Token = '';
  cytvC1Sequence = 0;
  cytvC1Failed = false;
  cytvC1EverArmed = false;
  try {
    // configd may retain a JS chain after the compositor changed. Establish no
    // lease unless the live loader supplies every API used by this filter.
    if (
      typeof Qt === 'undefined' ||
      typeof Qt.Key_Super_L !== 'number' ||
      !isFinite(Qt.Key_Super_L) ||
      typeof KeyPolicy === 'undefined' ||
      typeof KeyPolicy.NextPolicy !== 'number' ||
      typeof KeyPolicy.Accepted !== 'number' ||
      KeyPolicy.NextPolicy === KeyPolicy.Accepted ||
      typeof genericTimer === 'undefined' ||
      typeof genericTimer.set !== 'function' ||
      typeof applicationManager === 'undefined' ||
      typeof applicationManager.launch !== 'function' ||
      typeof lunaCall === 'undefined' ||
      typeof lunaCall.subscribe !== 'function' ||
      typeof lunaCall.send !== 'function' ||
      (cytvC1UsesRibbon &&
        (typeof global === 'undefined' ||
          typeof global.prepareToGoHome !== 'function' ||
          typeof global.goHome !== 'function' ||
          typeof access === 'undefined' ||
          !access.keyFilter ||
          !access.keyAction ||
          typeof modalAlert === 'undefined' ||
          typeof bootManager === 'undefined' ||
          typeof systemPropertyService === 'undefined' ||
          typeof lunaCall.unsubscribe !== 'function'))
    ) {
      cytvC1Revoke();
      return;
    }
    cytvC1Subscribe(generation, 4, '');
  } catch (_) {
    cytvC1Revoke();
  }
}

function cytvC1Subscribe(generation, retries, reconnectToken) {
  cytvC1Sequence = 0;
  var streamFailed = false;
  try {
    // A new subscription must acknowledge before this attempt can regain Home.
    var initial = ++cytvC1LeaseGeneration;
    if (reconnectToken) {
      genericTimer.set(1500, function () {
        if (initial === cytvC1LeaseGeneration) cytvC1Retry(generation, retries);
      });
    }
    var subscription = lunaCall.subscribe(
      'com.webos.cleanyourtv.root.lease',
      '/c1Lease',
      JSON.stringify(
        cytvC1UsesRibbon
          ? { subscribe: true, adapter: 'embedded-keyfilter-v1' }
          : reconnectToken
            ? { subscribe: true, reconnect: reconnectToken }
            : { subscribe: true }
      ),
      function (payload) {
        if (generation !== cytvC1Generation || cytvC1Failed || streamFailed)
          return;
        try {
          var reply =
            typeof payload === 'string' ? JSON.parse(payload) : payload;
          if (
            cytvC1EverArmed &&
            reply &&
            typeof reply === 'object' &&
            !Array.isArray(reply) &&
            reply.returnValue === false
          ) {
            cytvC1Healthy = false;
            streamFailed = true;
            return; // The outstanding deadline can request a fresh stream.
          }
          var reconnecting = reply && reply.reconnecting === true;
          var keys = reconnecting
            ? 'backend,healthy,reconnecting,returnValue,routing,sequence,subscribed,token'
            : 'backend,healthy,returnValue,routing,sequence,subscribed,token';
          if (
            !reply ||
            typeof reply !== 'object' ||
            Array.isArray(reply) ||
            Object.keys(reply).sort().join(',') !== keys ||
            reply.returnValue !== true ||
            reply.subscribed !== true ||
            reply.backend !== 'c1-native-gate' ||
            reply.routing !== 'compositor-keyfilter-v1' ||
            typeof reply.healthy !== 'boolean' ||
            (reconnecting && reply.healthy) ||
            (cytvC1EverArmed && !reply.healthy && !reconnecting) ||
            typeof reply.token !== 'string' ||
            !/^[a-f0-9]{32}$/.test(reply.token) ||
            typeof reply.sequence !== 'number' ||
            !isFinite(reply.sequence) ||
            Math.floor(reply.sequence) !== reply.sequence ||
            reply.sequence <= cytvC1Sequence ||
            reply.sequence > 9007199254740991 ||
            (cytvC1Token && reply.token !== cytvC1Token)
          ) {
            cytvC1Revoke();
            return;
          }
          cytvC1Token = reply.token;
          cytvC1Sequence = reply.sequence;
          var leaseGeneration = ++cytvC1LeaseGeneration;
          // Schedule before granting; missing/broken timers must fail open.
          var leaseTimer = genericTimer.set(1500, function () {
            if (
              generation === cytvC1Generation &&
              leaseGeneration === cytvC1LeaseGeneration
            )
              cytvC1Retry(generation, reply.healthy ? 4 : retries);
          });
          if (cytvC1UsesRibbon && !(leaseTimer > 0)) {
            cytvC1Revoke();
            return;
          }
          cytvC1Healthy = reply.healthy;
          if (reply.healthy) cytvC1EverArmed = true;
        } catch (_) {
          cytvC1Revoke();
        }
      },
      true
    );
    if (cytvC1UsesRibbon) {
      if (typeof subscription !== 'number' || subscription <= 0) {
        cytvC1Revoke();
      } else {
        cytvC1RibbonSubscription = subscription;
        if (cytvC1Failed) cytvC1Revoke();
      }
    }
  } catch (_) {
    cytvC1Revoke();
  }
}

// Cached health may expire between a physical key and a stop. Only the native
// token/stop barrier may launch Root; the compositor can only recover LG Home.
function cytvC1DispatchHome() {
  if (cytvC1HomePending) return true;
  if (typeof lunaCall.send !== 'function') return false;
  var generation = cytvC1Generation;
  var request = ++cytvC1HomeGeneration;
  var token = cytvC1Token;
  var completed = false;
  function finish(ok, reconnecting) {
    if (
      completed ||
      generation !== cytvC1Generation ||
      request !== cytvC1HomeGeneration ||
      token !== cytvC1Token
    )
      return;
    completed = true;
    cytvC1HomePending = false;
    cytvC1FallbackPending = null;
    if (!ok) {
      if (reconnecting) cytvC1Healthy = false;
      else cytvC1Revoke();
      try {
        if (!cytvC1UsesRibbon) {
          applicationManager.launch('com.webos.app.home', '{}');
        }
      } catch (_) {}
    }
    return true;
  }
  try {
    var launchTimer = genericTimer.set(3000, function () {
      finish(false);
    });
    if (cytvC1UsesRibbon && !(launchTimer > 0)) {
      cytvC1Revoke();
      return false;
    }
    cytvC1HomePending = true;
    cytvC1FallbackPending = function () {
      finish(false, true);
    };
    lunaCall.send(
      'com.webos.cleanyourtv.root.lease',
      '/c1Home',
      JSON.stringify({ token: token }),
      function (payload) {
        try {
          var reply =
            typeof payload === 'string' ? JSON.parse(payload) : payload;
          if (
            !cytvC1Embedded &&
            reply &&
            reply.returnValue === false &&
            reply.errorCode === -1
          ) {
            // A dispatch transport failure does not revoke guardian authority.
            // Fall back to LG and require a new authenticated subscription.
            if (finish(false, true)) cytvC1Retry(generation, 4);
            return;
          }
          var reconnecting = reply && reply.reconnecting === true;
          var keys = reconnecting
            ? 'backend,reconnecting,returnValue,routing,token'
            : 'backend,returnValue,routing,token';
          var valid =
            !!reply &&
            typeof reply === 'object' &&
            !Array.isArray(reply) &&
            Object.keys(reply).sort().join(',') === keys &&
            reply.returnValue === !reconnecting &&
            reply.backend === 'c1-native-gate' &&
            reply.routing === 'compositor-keyfilter-v1' &&
            reply.token === token;
          finish(valid && !reconnecting, valid && reconnecting);
        } catch (_) {
          finish(false);
        }
      }
    );
    return true;
  } catch (_) {
    completed = true;
    cytvC1HomePending = false;
    cytvC1FallbackPending = null;
    cytvC1Revoke();
    return false;
  }
}

function cytvC1OpenFromRibbon() {
  // W18H exposes the stock action but not all of its policy flags. Only its
  // transition callback proves the real ribbon accepted this Home gesture.
  var gesture = cytvC1RibbonGesture;
  var allowRoot = cytvC1Healthy && cytvC1RibbonAllowed();
  try {
    if (
      allowRoot &&
      !(
        genericTimer.set(1500, function () {
          allowRoot = false;
        }) > 0
      )
    )
      throw Error('Ribbon transition deadline unavailable');
  } catch (_) {
    allowRoot = false;
    cytvC1Revoke();
  }
  try {
    global.prepareToGoHome();
    global.goHome(function () {
      if (
        !allowRoot ||
        gesture !== cytvC1RibbonGesture ||
        !cytvC1Healthy ||
        !cytvC1RibbonAllowed()
      )
        return;
      allowRoot = false;
      // LG is already visible. A denied/timed-out Root launch leaves it open.
      cytvC1DispatchHome();
    });
  } catch (_) {
    cytvC1Revoke();
  }
}

function cytvC1HomeKey(key, pressed, autoRepeat) {
  try {
    if (key !== Qt.Key_Super_L) return KeyPolicy.NextPolicy;
    if (!pressed) {
      var captured = cytvC1Captured;
      if (cytvC1UsesRibbon && autoRepeat)
        return captured ? KeyPolicy.Accepted : KeyPolicy.NextPolicy;
      cytvC1Down = false;
      cytvC1Captured = false;
      if (cytvC1UsesRibbon && captured) cytvC1OpenFromRibbon();
      return captured ? KeyPolicy.Accepted : KeyPolicy.NextPolicy;
    }
    if (cytvC1Down)
      return cytvC1Captured ? KeyPolicy.Accepted : KeyPolicy.NextPolicy;
    cytvC1Down = true;
    if (cytvC1UsesRibbon) cytvC1RibbonGesture++;
    // An isolated repeat has no owned press and must stay with LG.
    if (
      !cytvC1Healthy ||
      autoRepeat ||
      (cytvC1UsesRibbon && !cytvC1RibbonAllowed())
    )
      return KeyPolicy.NextPolicy;
    if (!cytvC1UsesRibbon && !cytvC1DispatchHome()) return KeyPolicy.NextPolicy;
    cytvC1Captured = true;
    return KeyPolicy.Accepted;
  } catch (_) {
    return KeyPolicy.NextPolicy;
  }
}
