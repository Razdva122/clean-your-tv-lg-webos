'use strict';
var Service = require('webos-service');
var name = require('./package.json').name;
var app = name.slice(0, -'.service'.length);
var service = new Service(name);
// This service has no outgoing calls, filesystem access or mutable device state.
var replies = {
  ribbonPresentationContext: {
    returnValue: true, eligible: true, content: true, generation: 17,
    observedAgeMs: 0, session: '1234567890abcdef1234567890abcdef', sourceRevision: 1
  },
  presentationDismissed: {returnValue: true},
  restoreProfile: {returnValue: true, result: null}
};
Object.keys(replies).forEach(function (method) {
  service.register(method, function (message) {
    var caller = message.ls2Message.applicationID();
    message.respond(typeof caller === 'string' && caller.split(' ')[0] === app
      ? replies[method] : {returnValue: false});
  });
});
