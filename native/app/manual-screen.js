'use strict';
module.exports = async function manualScreen(view, io) {
  var ready = false,
    busy = false;
  view.onAction(async function (event) {
    if (event === 'visible') {
      io.log('visible');
      return;
    }
    if (event !== 'pair' || !ready || busy || !view.active()) return;
    busy = true;
    view.show('waiting');
    try {
      var result = await io.pair();
      if (!view.active()) return;
      await io.finish(result.generation);
    } catch (_) {
      if (view.active()) {
        view.show('declined');
        io.log('declined');
      }
    } finally {
      busy = false;
    }
  });
  view.show('checking');
  try {
    var result = await io.probe();
    if (!view.active()) return;
    ready = true;
    io.log('ready', result.proof);
    view.show('ready');
  } catch (error) {
    io.log('unavailable', null, error);
    if (view.active()) view.show('unavailable');
  }
};
