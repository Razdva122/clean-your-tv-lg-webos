'use strict';
// The shared channel accepts one preference, never an app ID or launch parameters.
var field = 'split-route-request';
exports.register = function (service, storage, channel, authorized) {
  service.register('setSplitRoute', function (m) {
    var p = m.payload;
    if (
      !authorized(m, 'com.gathin.tvhome') ||
      !p ||
      Object.keys(p).length !== 1 ||
      typeof p.ribbon !== 'boolean'
    )
      return m.respond({ returnValue: false });
    var stored = false;
    try {
      stored = storage.atomicRecord(
        channel,
        field,
        JSON.stringify({ schema: 1, ribbon: p.ribbon })
      );
    } catch (ignore) {}
    m.respond({ returnValue: !!stored });
  });
};
exports.ribbon = function (storage, channel) {
  try {
    var p = JSON.parse(storage.readChannelRecord(channel, field));
    return (
      !!p && Object.keys(p).length === 2 && p.schema === 1 && p.ribbon === true
    );
  } catch (ignore) {
    return false;
  }
};
exports.dispatch = function (
  reason,
  storage,
  channel,
  live,
  launch,
  done,
  params,
  timeout
) {
  var card = 'com.gathin.tvhome';
  if (reason !== 'home' || !exports.ribbon(storage, channel))
    return launch(card, done, params, timeout);
  if (!live()) return done(true, true);
  launch(
    'click.cytv.overlay',
    function (ok, known) {
      // SAM may still open an accepted or timed-out overlay. Retry only a known
      // refusal, and only while this same press still owns the relay.
      if (!ok && known && live()) return launch(card, done, params, timeout);
      done(ok, known);
    },
    params,
    timeout
  );
};
