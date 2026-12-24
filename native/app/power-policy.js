'use strict';
var events = require('./contract-events');
module.exports = function () {
  var asleep = false,
    poweringOff = false;
  function observe(p) {
    var diagnostics = [];
    function unknown(field, value, rule) {
      var actual = events.describe(value);
      actual.category = 'unknown';
      diagnostics.push(
        events.normalize({
          schema: 1,
          component: 'power',
          operation: 'observe',
          phase: 'normalize',
          field: field,
          expected: rule,
          actual: actual,
          decision: 'retain'
        })
      );
    }
    if (!p || typeof p !== 'object' || Array.isArray(p)) {
      unknown('payload', p, 'power-object');
      p = {};
    }
    var sleeping =
      ['Active Standby', 'Standby', 'Suspend', 'Power Off'].indexOf(p.state) !==
      -1;
    var preparing = [
      'Request Power Off',
      'Request Active Standby',
      'Prepare Active Standby',
      'Request Suspend',
      'Prepare Power Off'
    ];
    var states = [
      'Active',
      'Screen Saver',
      'Screen Off',
      'Screen On',
      'Prepare Power On',
      'Request Power On'
    ];
    var preparingOff = preparing.indexOf(p.state) !== -1;
    var knownState = sleeping || preparingOff || states.indexOf(p.state) !== -1;
    if (p.state !== undefined && !knownState)
      unknown('state', p.state, 'power-state');
    if (p.onOff !== undefined && p.onOff !== 'on' && p.onOff !== 'off')
      unknown('onOff', p.onOff, 'power-on-off');
    if (
      p.processing !== undefined &&
      typeof p.processing !== 'boolean' &&
      preparing.indexOf(p.processing) < 0 &&
      ['Screen On', 'Prepare Power On', 'LastInput Ready'].indexOf(
        p.processing
      ) < 0
    )
      unknown('processing', p.processing, 'firmware-processing');
    poweringOff = p.onOff === 'off' || sleeping || preparingOff;
    var settledActive =
      p.state === 'Active' &&
      (p.onOff === undefined || p.onOff === 'on') &&
      !p.processing;
    var resumed = false;
    if (sleeping) asleep = true;
    else if (settledActive) {
      resumed = asleep;
      asleep = false;
    }
    return {
      knownState: knownState,
      settledActive: settledActive,
      resumed: resumed,
      cancelPresentation: p.onOff === 'off' || sleeping,
      diagnostics: diagnostics
    };
  }
  return {
    observe: observe,
    inputLost: function () {
      if (poweringOff) asleep = true;
    },
    next: function (p) {
      return observe(p).resumed;
    }
  };
};
