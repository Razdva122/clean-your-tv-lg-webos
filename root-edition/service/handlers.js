'use strict';
module.exports = function (execute, audio, startup, presentation) {
  var busy = false;
  function presentationError(error) {
    if (
      error &&
      (error.message === 'presentation-owner-lost' ||
        error.message === 'presentation-retiring')
    )
      return { returnValue: false, errorCode: error.message };
  }
  function valid(payload, boot) {
    if (!payload || typeof payload !== 'object' || Array.isArray(payload))
      return false;
    if (
      Object.keys(payload).some(function (key) {
        return key !== '$activity' && !(boot && key === 'reason');
      })
    )
      return false;
    return (
      !boot ||
      (payload.reason === 'activity' &&
        payload.$activity &&
        Number.isInteger(payload.$activity.activityId) &&
        payload.$activity.activityId > 0)
    );
  }
  function handler(command) {
    return async function (payload) {
      if (
        presentation &&
        payload &&
        typeof payload === 'object' &&
        !Array.isArray(payload) &&
        Object.prototype.hasOwnProperty.call(payload, 'presentation')
      ) {
        var fields = Object.keys(payload).length;
        var owned = Number.isSafeInteger(payload.epoch) && payload.epoch > 0;
        if (
          command === 'status' &&
          payload.presentation === 'context' &&
          (fields === 1 || (fields === 2 && owned))
        ) {
          try {
            return {
              returnValue: true,
              result: await presentation(payload.epoch)
            };
          } catch (error) {
            return (
              presentationError(error) || {
                returnValue: true,
                result: { content: null }
              }
            );
          }
        }
        if (
          command === 'enable' &&
          payload.presentation === 'retire' &&
          fields === 3 &&
          owned &&
          typeof payload.source === 'string' &&
          /^[a-f0-9]{32}$/.test(payload.source)
        ) {
          try {
            return {
              returnValue: true,
              result: await presentation.retire(payload.epoch, payload.source)
            };
          } catch (error) {
            return (
              presentationError(error) || {
                returnValue: false,
                errorText: 'Ribbon retirement unavailable'
              }
            );
          }
        }
        return {
          returnValue: false,
          errorText: 'Invalid presentation request'
        };
      }
      if (
        audio &&
        payload &&
        typeof payload === 'object' &&
        !Array.isArray(payload)
      ) {
        var keys = Object.keys(payload);
        if (
          command === 'status' &&
          keys.length === 1 &&
          payload.audio === 'status'
        )
          return audio.audioRecoveryStatus({});
        if (command === 'enable' && keys.length === 2) {
          if (payload.audio === 'configure' && keys.indexOf('enabled') >= 0)
            return audio.setAudioRecoveryEnabled({ enabled: payload.enabled });
          if (payload.audio === 'recover' && keys.indexOf('operation') >= 0)
            return audio.recoverAudio({ operation: payload.operation });
        }
      }
      if (
        startup &&
        payload &&
        typeof payload === 'object' &&
        !Array.isArray(payload)
      ) {
        var startupKeys = Object.keys(payload),
          operation = null;
        if (
          command === 'status' &&
          startupKeys.length === 1 &&
          payload.startup === 'status'
        )
          operation = 'status';
        if (
          command === 'enable' &&
          startupKeys.length === 1 &&
          startupKeys[0] === 'startup' &&
          (payload.startup === 'card-on' || payload.startup === 'card-off')
        )
          operation = payload.startup;
        if (
          command === 'enable' &&
          startupKeys.length === 2 &&
          payload.startup === 'configure' &&
          startupKeys.indexOf('sources') >= 0 &&
          payload.sources &&
          !Array.isArray(payload.sources) &&
          typeof payload.sources === 'object' &&
          Object.keys(payload.sources).sort().join(',') === 'tv,youtube' &&
          Object.keys(payload.sources).every(function (key) {
            return typeof payload.sources[key] === 'boolean';
          })
        )
          operation = 'configure';
        if (operation) {
          if (busy) return { returnValue: false, errorText: 'Recovery busy' };
          busy = operation === 'status' ? 'read' : true;
          try {
            return {
              returnValue: true,
              result: await startup(operation, payload.sources)
            };
          } catch (_) {
            return {
              returnValue: false,
              errorText:
                'Startup choices are unavailable. Check status before retrying.'
            };
          } finally {
            busy = false;
          }
        }
      }
      if (
        payload &&
        typeof payload === 'object' &&
        !Array.isArray(payload) &&
        Object.keys(payload).length === 1 &&
        ((command === 'status' && payload.domainBlocking === 'status') ||
          (command === 'enable' &&
            (payload.domainBlocking === 'on' ||
              payload.domainBlocking === 'off')))
      ) {
        if (busy) return { returnValue: false, errorText: 'Recovery busy' };
        busy = true;
        try {
          return {
            returnValue: true,
            result: await execute('domain-blocking', payload.domainBlocking)
          };
        } catch (_) {
          return {
            returnValue: false,
            errorText: 'Domain blocking unavailable'
          };
        } finally {
          busy = false;
        }
      }
      var confirmation = command === 'confirm';
      var allowed = confirmation
        ? payload &&
          Object.keys(payload).length === 1 &&
          typeof payload.transaction === 'string' &&
          /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(
            payload.transaction
          )
        : valid(payload, command === 'boot');
      if (!allowed)
        return { returnValue: false, errorText: 'Invalid recovery request' };
      var statusRead = command === 'status' && !Object.keys(payload).length;
      if (statusRead && busy === 'read')
        return {
          returnValue: false,
          errorText: 'Recovery busy',
          errorCode: 'concurrent-status-read'
        };
      if (busy) return { returnValue: false, errorText: 'Recovery busy' };
      if (command === 'restore' && presentation && presentation.stop)
        presentation.stop();
      busy = statusRead ? 'read' : true;
      try {
        return {
          returnValue: true,
          result: await execute(
            command,
            confirmation ? payload.transaction : undefined
          )
        };
      } catch (error) {
        return { returnValue: false, errorText: error.message };
      } finally {
        busy = false;
      }
    };
  }
  return {
    boot: handler('boot'),
    status: handler('status'),
    restore: handler('restore'),
    enable: handler('enable'),
    confirm: handler('confirm')
  };
};

module.exports.audio = function (uid, execute) {
  var busy = false;
  function valid(payload, key, values) {
    if (!payload || typeof payload !== 'object' || Array.isArray(payload))
      return false;
    var keys = Object.keys(payload);
    return key
      ? keys.length === 1 &&
          keys[0] === key &&
          values.indexOf(payload[key]) >= 0
      : keys.length === 0;
  }
  function handler(key, values, command) {
    return async function (payload) {
      if (uid() !== 0 || !valid(payload, key, values))
        return { returnValue: false, errorCode: 'invalid' };
      // Disabling policy and status must remain available during a reset.
      var mutating = command === 'recover';
      if (mutating && busy) return { returnValue: false, errorCode: 'busy' };
      if (mutating) busy = true;
      try {
        return await execute(
          command === 'recover'
            ? payload.operation
            : command === 'configure'
              ? payload.enabled
                ? 'enable'
                : 'disable'
              : 'status'
        );
      } catch (_) {
        return { returnValue: false, errorCode: 'unavailable' };
      } finally {
        if (mutating) busy = false;
      }
    };
  }
  return {
    audioRecoveryStatus: handler(null, null, 'status'),
    setAudioRecoveryEnabled: handler('enabled', [true, false], 'configure'),
    recoverAudio: handler(
      'operation',
      ['restart-earc', 'restore-hdmi', 'restore-setting'],
      'recover'
    )
  };
};
