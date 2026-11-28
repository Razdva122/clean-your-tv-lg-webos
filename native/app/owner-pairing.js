'use strict';
// Called only after the packaged service authenticates the UI and the native process claims its one-use request.
module.exports = async function perform(method, io) {
  if (method === 'pairingProbe') return { proof: await io.probe() };
  if (method !== 'pairWithTV') throw Error('invalid-request');

  if (io.legacy()) return { generation: null };
  await io.probe();
  var state = await io.read();
  var generation = io.generation();
  var first = !state.key && /^I[a-f0-9]{32}$/.test(generation);
  var profile = await io.pair();
  if (io.legacy()) return { generation: null };
  await io.write(Object.assign({}, state, { key: profile.key }));
  var start = first && io.generation() === generation;
  return { generation: start ? generation : null };
};
