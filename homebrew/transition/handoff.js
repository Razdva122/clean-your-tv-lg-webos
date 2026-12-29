'use strict';
// Runs only in the foreground LG pairing process, after explicit owner approval.
module.exports = async function handoff(
  bus,
  root,
  id,
  current,
  enroll,
  storage
) {
  function request(uri, payload) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(Error('timeout')), 8000);
      bus.call('luna://' + uri, payload, (m) => {
        clearTimeout(timer);
        if (!m || !m.payload || m.payload.returnValue !== true)
          return reject(Error('unconfirmed'));
        resolve(m.payload);
      });
    });
  }
  const service = 'io.github.razdva122.cytvhome.renewal/transition';
  const data = root + '/state';
  async function checkOwners() {
    const desktop = await request(
      'com.webos.applicationManager/getAppLoadStatus',
      { appId: 'com.local.nativehome' }
    );
    if (desktop.exist !== false) throw Error('desktop-conflict');
  }
  await checkOwners();
  const route = await request(service + 'Prepare', { id });
  if (
    typeof route.enabled !== 'boolean' ||
    typeof route.keepSource !== 'boolean' ||
    !current()
  )
    throw Error('invalid-transfer');
  const screen = require('./screensaver/settings').normalize(route.screen);
  if (JSON.stringify(screen) !== JSON.stringify(route.screen))
    throw Error('invalid-screensaver');
  const before = storage.stopGeneration(data, 'setup');
  function ready() {
    return (
      current() &&
      /^I[a-f0-9]{32}$/.test(before) &&
      storage.stopGeneration(data, 'setup') === before
    );
  }
  if (!ready()) throw Error('stopped');
  await enroll();
  if (!ready()) throw Error('cancelled');
  storage.atomicRecord(
    data,
    'home-preference',
    JSON.stringify({ enabled: route.enabled, keepSource: route.keepSource })
  );
  const saved = JSON.parse(storage.readRecord(data, 'home-preference'));
  if (
    saved.enabled !== route.enabled ||
    saved.keepSource !== route.keepSource ||
    !ready()
  )
    throw Error('storage');
  storage.atomicRecord(data, 'screensaver-preference', JSON.stringify(screen));
  if (
    storage.readRecord(data, 'screensaver-preference').toString() !==
      JSON.stringify(screen) ||
    !ready()
  )
    throw Error('storage');
  await checkOwners();
  if (!ready()) throw Error('cancelled');
  // Only the old native owner can attest to relay shutdown. On C3 the
  // service jail cannot distinguish running and stopped controller PIDs.
  const result = await request(service + 'Commit', { id });
  if (result.released !== true || !ready())
    throw Error('previous-helper-unconfirmed');
  return { generation: before };
};
