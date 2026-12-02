'use strict';
var Service = require('webos-service');
var name = require('./package.json').name;
var service = new Service(name);
service.register('ready', function (message) {
  var caller = message.ls2Message.applicationID();
  var app = name.slice(0, -'.service'.length);
  message.respond({
    returnValue: typeof caller === 'string' && caller.split(' ')[0] === app
  });
});
