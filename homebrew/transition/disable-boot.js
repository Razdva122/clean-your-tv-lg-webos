'use strict';
// The controller owns the activity. The service owns the persistent boot flag.
// Wait for both replies before releasing the singleton.
module.exports = function disableBoot(service, log, done) {
  var pending = 2;
  function request(uri, args, event) {
    var received = false;
    function finish(message) {
      if (received) return;
      received = true;
      var reply = message && message.payload;
      log({
        event: event,
        result: !!reply && reply.returnValue === true,
        errorCode:
          reply && typeof reply.errorCode === 'number' ? reply.errorCode : null
      });
      if (--pending === 0) done();
    }
    try {
      service.call(uri, args, finish);
    } catch (e) {
      finish(null);
    }
  }
  request(
    'luna://com.local.nativehome.service/disable',
    {},
    'boot-start-disabled'
  );
  request(
    'luna://com.palm.activitymanager/cancel',
    { activityName: 'com.local.nativehome.boot' },
    'boot-activity-cancelled'
  );
};
