'use strict';
// Raw ES5: this exact host-owned source also runs on legacy TV Node.
var TYPES = [
  'null',
  'boolean',
  'number',
  'string',
  'array',
  'object',
  'undefined',
  'function',
  'unknown'
];
var CATEGORIES = [
  'unknown',
  'missing',
  'invalid',
  'unsafe',
  'unavailable',
  'mismatch',
  'oversized',
  'unexpected',
  'valid',
  'present',
  'absent',
  'denied',
  'busy',
  'stale'
];
var DECISIONS = ['refuse', 'wait', 'retry', 'retain', 'ignore', 'complete'];
var MAX = 2147483647;
function object(value) {
  return (
    value !== null &&
    typeof value === 'object' &&
    Object.getPrototypeOf(value) === Object.prototype
  );
}
function integer(value, low, high) {
  return (
    typeof value === 'number' &&
    isFinite(value) &&
    Math.floor(value) === value &&
    value >= low &&
    value <= high
  );
}
function describe(value) {
  try {
    if (value === null) return { type: 'null' };
    var type = typeof value;
    if (type === 'string') return { type: type, length: value.length };
    if (
      type === 'boolean' ||
      type === 'number' ||
      type === 'undefined' ||
      type === 'function'
    )
      return { type: type };
    if (
      Array.isArray(value) &&
      Object.getPrototypeOf(value) === Array.prototype
    )
      return { type: 'array', length: value.length };
    if (object(value))
      return { type: 'object', length: Object.keys(value).length };
  } catch (ignore) {}
  return { type: 'unknown' };
}
function normalize(event) {
  try {
    if (!object(event) || event.schema !== 1) return null;
    var result = { schema: 1 },
      keys = ['component', 'operation', 'phase', 'field', 'expected'],
      i,
      key,
      value;
    for (i = 0; i < keys.length; i++) {
      key = keys[i];
      value = event[key];
      if (
        typeof value !== 'string' ||
        value.length > (key === 'field' ? 64 : 32) ||
        !/^[A-Za-z][A-Za-z0-9_.-]*$/.test(value)
      )
        return null;
      result[key] = value;
    }
    var decision = event.decision;
    if (DECISIONS.indexOf(decision) < 0) return null;
    var safe = {},
      actual = event.actual;
    keys = [
      'type',
      'length',
      'uid',
      'gid',
      'mode',
      'size',
      'limit',
      'code',
      'errno',
      'os_code',
      'reported_code',
      'category'
    ];
    if (object(actual))
      for (i = 0; i < keys.length; i++) {
        key = keys[i];
        value = actual[key];
        if (key === 'type' || key === 'category') {
          if ((key === 'type' ? TYPES : CATEGORIES).indexOf(value) >= 0)
            safe[key] = value;
        } else if (
          integer(
            value,
            ['code', 'os_code', 'reported_code'].indexOf(key) >= 0
              ? -2147483648
              : 0,
            ['mode', 'errno'].indexOf(key) >= 0
              ? 4095
              : ['length', 'size', 'limit'].indexOf(key) >= 0
                ? 9007199254740991
                : MAX
          )
        )
          safe[key] = value;
      }
    result.actual = safe;
    result.decision = decision;
    value = event.count;
    result.count = integer(value, 1, MAX) ? value : 1;
    keys = ['first', 'last'];
    for (i = 0; i < keys.length; i++) {
      key = keys[i];
      value = event[key];
      if (integer(value, 0, 9007199254740991)) result[key] = value;
    }
    var count = result.count;
    result.count = MAX;
    if (JSON.stringify(result).length > 512) delete result.last;
    if (JSON.stringify(result).length > 512) delete result.first;
    var fits = JSON.stringify(result).length <= 512;
    result.count = count;
    return fits ? result : null;
  } catch (ignore) {
    return null;
  }
}
function safeEvents(envelope) {
  try {
    var values = Array.isArray(envelope)
      ? envelope
      : object(envelope) && envelope.schema === 1
        ? envelope.events
        : null;
    if (!Array.isArray(values)) return [];
    var result = [],
      i,
      clean;
    for (i = 0; i < Math.min(values.length, 32); i++) {
      clean = normalize(values[i]);
      if (clean) result.push(clean);
    }
    while (JSON.stringify(result).length > 16200) result.splice(1, 1);
    return result;
  } catch (ignore) {
    return [];
  }
}
function identity(event) {
  var copy = normalize(event);
  delete copy.count;
  delete copy.first;
  delete copy.last;
  return JSON.stringify(copy);
}
function create(emit, context) {
  var events = [],
    dropped = 0,
    suppressed = 0;
  return {
    record: function (event) {
      try {
        var merged = {},
          key,
          clean,
          i,
          keys = [
            'schema',
            'component',
            'operation',
            'phase',
            'field',
            'expected',
            'actual',
            'decision',
            'count',
            'first',
            'last'
          ];
        for (i = 0; i < keys.length; i++) {
          key = keys[i];
          if (
            object(context) &&
            Object.prototype.hasOwnProperty.call(context, key)
          )
            merged[key] = context[key];
          if (object(event) && Object.prototype.hasOwnProperty.call(event, key))
            merged[key] = event[key];
        }
        clean = normalize(merged);
        if (!clean) {
          suppressed = Math.min(MAX, suppressed + 1);
          return;
        }
        for (i = 0; i < events.length; i++)
          if (identity(events[i]) === identity(clean)) {
            events[i].count = Math.min(MAX, events[i].count + clean.count);
            if (clean.last !== undefined) events[i].last = clean.last;
            return;
          }
        if (events.length === 32) {
          events.splice(1, 1);
          dropped = Math.min(MAX, dropped + 1);
        }
        events.push(clean);
        while (JSON.stringify(events).length > 16200) {
          events.splice(1, 1);
          dropped = Math.min(MAX, dropped + 1);
        }
        if (typeof emit === 'function') emit(normalize(clean));
      } catch (ignore) {}
    },
    snapshot: function () {
      return {
        schema: 1,
        events: safeEvents(events),
        dropped: dropped,
        suppressed: suppressed
      };
    }
  };
}
// Concrete remote/persisted producer vocabulary; normalize remains a local API.
var producers = {
  'storage': [
    ['inspect', 'prepare', 'stop', 'record', 'read', 'logger', 'collect'],
    ['validate', 'read', 'write', 'chmod', 'rename', 'stage'],
    [
      'directory',
      'key',
      'apps',
      'control',
      'blocked',
      'staging',
      'logger',
      'logger-previous',
      'pid',
      'home-preference',
      'screensaver-preference',
      'startup-state',
      'home-request',
      'home-response',
      'input-request',
      'input-response',
      'catalog-request',
      'catalog-response',
      'ribbon-request',
      'ribbon-response'
    ],
    [
      'safe-storage',
      'absolute-directory',
      'nofollow-supported',
      'directory-type',
      'trusted-owner',
      'shared-group',
      'safe-mode',
      'stable-inode',
      'single-regular-file',
      'bounded-file',
      'complete-io',
      'private-key',
      'authenticated-key',
      'valid-key',
      'storage-io',
      'fixed-record'
    ]
  ],
  'power': [
    ['observe'],
    ['normalize'],
    ['payload', 'state', 'onOff', 'processing'],
    ['power-object', 'power-state', 'power-on-off', 'firmware-processing']
  ],
  'runtime': [
    ['relay-exit', 'cleanup'],
    ['classify'],
    ['exit', 'signal'],
    ['tracked-relay-exit', 'relay-signal', 'cleanup-exit']
  ],
  'recovery': [
    ['recover'],
    ['assessment'],
    [
      'observation',
      'device',
      'device.product',
      'device.observer',
      'can_resume_root_setup',
      'no_root_ready'
    ],
    [
      'observation-object',
      'device-object',
      'proof-object',
      'readiness-boolean',
      'setup-product-current-complete'
    ]
  ],
  'transport': [['read'], ['validate'], ['envelope'], ['contract-envelope']]
};
function exportEvents(values) {
  var clean = safeEvents(values),
    result = [],
    keys = ['operation', 'phase', 'field', 'expected'];
  clean.forEach(function (event) {
    var vocabulary = producers[event.component];
    if (!vocabulary) return;
    for (var i = 0; i < keys.length; i++)
      if (vocabulary[i].indexOf(event[keys[i]]) < 0) return;
    result.push(event);
  });
  return result;
}
function runtimeOutcome(code, reported, signal, cleanup) {
  var actual = {
      os_code: code,
      reported_code: reported,
      category: 'unexpected'
    },
    signals = { SIGKILL: 9, SIGTERM: 15, SIGINT: 2, SIGHUP: 1 };
  if (
    typeof signal === 'string' &&
    Object.prototype.hasOwnProperty.call(signals, signal)
  )
    actual.code = signals[signal];
  return normalize({
    schema: 1,
    component: 'runtime',
    operation: cleanup ? 'cleanup' : 'relay-exit',
    phase: 'classify',
    field: 'exit',
    expected: cleanup ? 'cleanup-exit' : 'tracked-relay-exit',
    actual: actual,
    decision: 'retain'
  });
}
// Same fixed vocabulary at both ends of the private Home observation channel.
// The correlation token is checked locally and never returned as event data.
function presentationProgress(report) {
  if (
    !report ||
    typeof report !== 'object' ||
    Object.keys(report).length !== 6 ||
    typeof report.trace !== 'string' ||
    !/^[a-f0-9]{32}$/.test(report.trace) ||
    ['initial', 'launch', 'relaunch'].indexOf(report.launchEntry) < 0 ||
    ['received', 'status', 'context'].indexOf(report.windowStage) < 0 ||
    typeof report.rendererReady !== 'boolean' ||
    !integer(
      report.contextTimeouts,
      0,
      report.windowStage === 'context' ? 2 : 0
    ) ||
    [null, 'blur', 'hidden', 'pagehide'].indexOf(report.cancelledBy) < 0
  )
    return null;
  return {
    launchEntry: report.launchEntry,
    windowStage: report.windowStage,
    rendererReady: report.rendererReady,
    contextTimeouts: report.contextTimeouts,
    cancelledBy: report.cancelledBy
  };
}
// Shared by the renewal service and Helper. Keep the existing 256-byte
// outcome slot bounded and never forward the correlation token to diagnostics.
function presentationRecord(value) {
  if (
    !value ||
    typeof value !== 'object' ||
    Array.isArray(value) ||
    typeof value.trace !== 'string' ||
    !/^[a-f0-9]{32}$/.test(value.trace)
  )
    return null;
  var legacy = [
    'full',
    'overlay',
    'timeout',
    'busy',
    'superseded',
    'invalid',
    'late'
  ];
  var record = { outcome: value.outcome };
  var keys = Object.keys(value);
  if (keys.length === 2 && legacy.indexOf(value.outcome) >= 0) return record;
  if (
    legacy
      .concat([
        'received',
        'ready',
        'blur',
        'hidden',
        'pagehide',
        'back',
        'frame',
        'startup-timeout',
        'activation-error'
      ])
      .indexOf(value.outcome) < 0 ||
    ['overlay', 'card'].indexOf(value.host) < 0 ||
    ['initial', 'launch', 'relaunch'].indexOf(value.entry) < 0 ||
    !integer(value.elapsedMs, 0, 60000) ||
    typeof value.visible !== 'boolean' ||
    typeof value.focused !== 'boolean'
  )
    return null;
  record.host = value.host;
  record.entry = value.entry;
  record.elapsedMs = value.elapsedMs;
  record.visible = value.visible;
  record.focused = value.focused;
  if (value.readyMs !== undefined) {
    if (!integer(value.readyMs, 0, value.elapsedMs)) return null;
    record.readyMs = value.readyMs;
  }
  if (value.outcome === 'frame') {
    if (['full', 'overlay'].indexOf(value.mode) < 0) return null;
    record.mode = value.mode;
  }
  return keys.length === Object.keys(record).length + 1 ? record : null;
}
module.exports = {
  presentationRecord: presentationRecord,
  presentationProgress: presentationProgress,
  runtimeOutcome: runtimeOutcome,
  exportEvents: exportEvents,
  describe: describe,
  normalize: normalize,
  safeEvents: safeEvents,
  create: create
};
