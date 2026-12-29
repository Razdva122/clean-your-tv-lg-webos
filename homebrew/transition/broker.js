'use strict';
// Temporary transfer between two specific WAM origins. No user data on disk.
module.exports = function register(service, control, hold) {
  const old = 'io.github.razdva122.cytvhome';
  let active;
  function clear(s) {
    if (active !== s) return;
    active = null;
    clearTimeout(s.timer);
    s.release();
  }
  function method(name, caller, action) {
    service.register('transition' + name, async function (m) {
      let result;
      try {
        const raw = m.ls2Message;
        let id = raw.applicationID().split(' ')[0];
        if (!id && caller === 'click.cytv.helper') id = raw.senderServiceName();
        if (id !== caller) throw Error();
        result = await action(m.payload, active);
      } catch (_) {}
      m.respond(
        result
          ? Object.assign({ returnValue: true }, result)
          : { returnValue: false }
      );
    });
  }
  method('Begin', old, ({ count }, s) => {
    if (
      !hold ||
      !Number.isInteger(count) ||
      count < 1 ||
      count > 384 ||
      (s && s.committing)
    )
      return;
    if (s) clear(s);
    const id = require('crypto').randomBytes(16).toString('hex');
    const next = { id, count, parts: [], release: hold() };
    active = next;
    next.timer = setTimeout(() => clear(next), 180000);
    return { id };
  });
  method('Write', old, ({ id, index, part }, s) => {
    if (
      !s ||
      s.id !== id ||
      index !== s.parts.length ||
      index >= s.count ||
      typeof part !== 'string' ||
      !part.length ||
      part.length > 24576
    )
      return;
    s.parts.push(part);
    return {};
  });
  method('Read', 'click.cytv.home', ({ id, index }, s) => {
    if (
      !s ||
      s.id !== id ||
      s.parts.length !== s.count ||
      !Number.isInteger(index) ||
      index < 0 ||
      index >= s.count
    )
      return;
    return { part: s.parts[index], count: s.count };
  });
  method('Verified', 'click.cytv.home', ({ id }, s) => {
    if (!s || s.id !== id || s.parts.length !== s.count) return;
    s.parts = [];
    s.verified = true;
    return {};
  });
  method('Prepare', 'click.cytv.helper', async ({ id }, s) => {
    if (!s || s.id !== id || !s.verified || s.committing) return;
    const r = await control('homeStatus', {});
    if (
      active !== s ||
      r.returnValue !== true ||
      typeof r.enabled !== 'boolean' ||
      typeof r.keepSource !== 'boolean'
    )
      return;
    const screen = await control('screensaverStatus', {});
    if (active !== s || screen.returnValue !== true || !screen.state) return;
    s.route = {
      enabled: r.enabled,
      keepSource: r.keepSource,
      screen: screen.state
    };
    return s.route;
  });
  method('Commit', 'click.cytv.helper', async ({ id }, s) => {
    if (!s || s.id !== id || !s.route || s.committing) return;
    s.committing = true;
    try {
      const r = await control('homeStatus', {});
      if (
        active !== s ||
        r.returnValue !== true ||
        r.enabled !== s.route.enabled ||
        r.keepSource !== s.route.keepSource
      )
        return;
      const screen = await control('screensaverStatus', {});
      if (
        active !== s ||
        screen.returnValue !== true ||
        JSON.stringify(screen.state) !== JSON.stringify(s.route.screen)
      )
        return;
      const stopped = await control('transitionStop', {});
      if (stopped.returnValue === true && stopped.released === true)
        return { released: true };
    } finally {
      clear(s);
    }
  });
};
