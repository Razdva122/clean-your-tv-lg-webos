'use strict';
// An external Stop publishes a new S generation before writing control.json.
// The exiting singleton must drain its own input without publishing a second
// generation or clearing the latch. An installer pause (I) is not a Stop.
module.exports = function externalStop(storage, data, started, input, disable) {
  if (!input || !started) return;
  var current;
  try {
    current = storage.stopGeneration(data);
  } catch (_) {
    return;
  }
  if (current === started || !/^S[a-f0-9]{32}$/.test(current)) return;
  disable();
  input.set(false);
};
