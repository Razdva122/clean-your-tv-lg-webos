'use strict';
// Only the native setup window can call enrollment after a focused owner action.
module.exports = async function perform(method, io, current) {
  current =
    current ||
    function () {
      return true;
    };
  if (method === 'pairingProbe') return { proof: await io.probe() };
  if (method !== 'pairWithTV') throw Error('invalid-request');

  if (io.legacy()) return { generation: null };
  await io.probe();
  var state = await io.read();
  var generation = io.generation();
  var first = !state.key && /^I[a-f0-9]{32}$/.test(generation);
  var profile = await io.pair(current);
  if (!current()) throw Error('cancelled');
  if (io.legacy()) return { generation: null };
  await io.write(Object.assign({}, state, { key: profile.key }));
  var start = current() && first && io.generation() === generation;
  return { generation: start ? generation : null };
};
