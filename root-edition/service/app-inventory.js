'use strict';
// Diagnostic categories only; never expose raw bus replies or child output.
function failure(message, reason, reply) {
  var error = Error(message),
    detail = { reason: reason };
  if (reply && reply.returnValue === false) {
    var text =
      typeof reply.errorText === 'string'
        ? reply.errorText.slice(0, 1024).toLowerCase()
        : '';
    if (/denied method|permission denied|access denied/.test(text))
      detail.reason = 'permission-denied';
    else if (/service does not exist|service is not registered/.test(text))
      detail.reason = 'service-missing';
    else if (/unknown method|method does not exist/.test(text))
      detail.reason = 'method-missing';
    var code = reply.errorCode;
    if (
      typeof code === 'number' &&
      Math.floor(code) === code &&
      code >= -2147483648 &&
      code <= 2147483647
    )
      detail.error_code = code;
  }
  error.inventory = detail;
  return error;
}

function clientReason(error) {
  if (error.code === 'ENOENT' || error.code === 'EACCES')
    return 'client-start-failed';
  if (
    error.code === 'ERR_CHILD_PROCESS_STDIO_MAXBUFFER' ||
    /^(stdout|stderr) maxBuffer/.test(error.message || '')
  )
    return 'oversized-reply';
  if (
    error.code === 'ETIMEDOUT' ||
    (error.killed === true && error.signal === 'SIGTERM')
  )
    return 'timeout';
  return 'client-error';
}

var allowed =
  /^\/(usr\/palm|media\/(developer|cryptofs|system)\/apps\/usr\/palm|mnt\/otncabi\/usr\/palm)\/applications\//;
var variants = [
  'extraLargeIcon',
  'largeIcon',
  'mediumLargeIcon',
  'icon',
  'miniicon',
  'favicon'
];

function iconUrl(data) {
  var ext =
    data.length >= 8 && data.slice(0, 8).toString('hex') === '89504e470d0a1a0a'
      ? 'png'
      : data.length >= 3 &&
          data[0] === 255 &&
          data[1] === 216 &&
          data[2] === 255
        ? 'jpeg'
        : data.length >= 12 &&
            data.slice(0, 4).toString() === 'RIFF' &&
            data.slice(8, 12).toString() === 'WEBP'
          ? 'webp'
          : '';
  return ext ? 'data:image/' + ext + ';base64,' + data.toString('base64') : '';
}

function statTime(stat, key) {
  return stat[key + 'Ms'] === undefined ? Number(stat[key]) : stat[key + 'Ms'];
}

function catalogReply(result, priorityIds, details) {
  var fs = require('fs'),
    path = require('path'),
    reliable = true,
    now = Date.now(),
    candidates = [];
  var apps = result.apps.slice(0, 200).map(function (a) {
    var hidden =
      a.id !== 'com.webos.app.livetv' &&
      (a.visible === false || a.hidden === true);
    var folder = typeof a.folderPath === 'string' ? a.folderPath : '';
    var icons = [];
    if (!hidden)
      variants.forEach(function (variant) {
        var candidate = a[variant];
        if (
          typeof candidate !== 'string' ||
          (!folder && candidate.charAt(0) !== '/')
        )
          return;
        var file = path.resolve(folder, candidate);
        if (!allowed.test(file) || !/\.(png|jpe?g|webp)$/i.test(file)) return;
        try {
          var real = fs.realpathSync(file);
          if (!allowed.test(real)) return;
          var stat = fs.statSync(real);
          if (!stat.isFile() || stat.size <= 0 || stat.size > 32768) return;
          // Old Node exposes Date timestamps, sometimes only to the second.
          // Changes within the current timestamp bucket need a later full read.
          var mtime = statTime(stat, 'mtime'),
            ctime = statTime(stat, 'ctime');
          if (!(
            stat.dev >= 0 &&
            stat.ino > 0 &&
            mtime > 0 &&
            ctime > 0 &&
            mtime < now - 1000 &&
            ctime < now - 1000
          ))
            reliable = false;
          icons.push({
            real: real,
            size: stat.size,
            dev: stat.dev,
            ino: stat.ino,
            mode: stat.mode,
            mtime: mtime,
            ctime: ctime
          });
        } catch (error) {
          if (error.code !== 'ENOENT' && error.code !== 'ENOTDIR')
            reliable = false;
        }
      });
    candidates.push(icons);
    return {
      id: a.id,
      title: a.title,
      icon: '',
      iconColor: a.iconColor || a.bgColor || '',
      hidden: hidden
    };
  });
  var response = { apps: apps };
  if (details) {
    var ids = result.apps.map(function (a) {
      return a && a.id;
    });
    if (
      ids.length <= 300 &&
      ids.every(function (id, i) {
        return (
          typeof id === 'string' &&
          id.length > 0 &&
          id.length <= 256 &&
          ids.indexOf(id) === i
        );
      })
    )
      response.installedIds = ids;
  }
  // The token covers every selectable variant, including higher-priority
  // alternatives that were missing or over budget in the previous reply.
  var token =
    details &&
    reliable &&
    require('crypto')
      .createHash('sha256')
      .update(
        JSON.stringify(['root-icons-v1', priorityIds, response, candidates]),
        'utf8'
      )
      .digest('hex');
  var loaded = false;
  return function (knownToken) {
    if (token && token === knownToken)
      return { unchanged: true, catalogToken: token };
    if (!loaded) {
      var budget = 512 * 1024;
      apps
        .map(function (app, index) {
          var rank = priorityIds.indexOf(app.id);
          return { index: index, rank: rank < 0 ? 200 : rank };
        })
        .sort(function (a, b) {
          return a.rank - b.rank || a.index - b.index;
        })
        .forEach(function (entry) {
          candidates[entry.index].some(function (icon) {
            if (icon.size > budget) return false;
            try {
              if (fs.realpathSync(icon.real) !== icon.real) {
                token = null;
                return false;
              }
              var current = fs.statSync(icon.real);
              if (!current.isFile() || current.size !== icon.size) {
                token = null;
                return false;
              }
              if (
                current.ino !== icon.ino ||
                current.dev !== icon.dev ||
                current.mode !== icon.mode ||
                statTime(current, 'mtime') !== icon.mtime ||
                statTime(current, 'ctime') !== icon.ctime
              )
                token = null;
              var data = fs.readFileSync(icon.real);
              if (data.length !== icon.size) {
                token = null;
                return false;
              }
              var url = iconUrl(data);
              if (!url) return false;
              apps[entry.index].icon = url;
              budget -= data.length;
              return true;
            } catch (_) {
              // A transient read failure must be retried on the next poll.
              token = null;
              return false;
            }
          });
        });
      loaded = true;
      if (token) response.catalogToken = token;
    }
    return details ? response : apps;
  };
}

// Fixed read-only query. No caller-supplied commands, paths or launch parameters.
module.exports = function (execFile, getuid, priorityIds, details, deferIcons) {
  return new Promise(function (resolve, reject) {
    if (priorityIds === undefined) priorityIds = [];
    if (
      !Array.isArray(priorityIds) ||
      priorityIds.length > 200 ||
      priorityIds.some(function (id) {
        return typeof id !== 'string' || !id || id.length > 256;
      })
    ) {
      reject(Error('invalid-icon-priority'));
      return;
    }
    if ((getuid || process.getuid)() !== 0) {
      reject(failure('Root service required', 'root-required'));
      return;
    }
    (execFile || require('child_process').execFile)(
      '/usr/bin/luna-send',
      ['-n', '1', 'luna://com.webos.applicationManager/listApps', '{}'],
      { timeout: 8000, maxBuffer: 1024 * 1024 },
      function (error, stdout) {
        if (error) {
          reject(failure('inventory-unavailable', clientReason(error)));
          return;
        }
        try {
          var result = JSON.parse(stdout);
          if (result && result.returnValue === false)
            throw failure('inventory-unavailable', 'negative-reply', result);
          if (
            !result ||
            result.returnValue !== true ||
            !Array.isArray(result.apps)
          )
            throw Error('invalid-inventory');
          var reply = catalogReply(result, priorityIds, details);
          resolve(deferIcons ? reply : reply());
        } catch (error) {
          reject(
            error && error.inventory
              ? error
              : failure('invalid-inventory', 'malformed-reply')
          );
        }
      }
    );
  });
};

// EIM denies the Root web/service identities on some firmware. Read once through
// the existing root CLI boundary; never accept a caller's URI or arguments.
module.exports.inputs = function (execFile, getuid) {
  return new Promise(function (resolve, reject) {
    if ((getuid || process.getuid)() !== 0) {
      reject(failure('input-status-unavailable', 'root-required'));
      return;
    }
    (execFile || require('child_process').execFile)(
      '/usr/bin/luna-send',
      ['-n', '1', 'luna://com.webos.service.eim/getAllInputStatus', '{}'],
      { timeout: 8000, maxBuffer: 256 * 1024 },
      function (error, stdout) {
        if (error) {
          reject(failure('input-status-unavailable', clientReason(error)));
          return;
        }
        try {
          var result = JSON.parse(stdout);
          if (result && result.returnValue === false)
            throw failure('input-status-unavailable', 'negative-reply', result);
          if (
            !result ||
            result.returnValue !== true ||
            !Array.isArray(result.devices)
          )
            throw Error('invalid-input-status');
          var fields = [
            'appId',
            'id',
            'label',
            'deviceName',
            'spdProductDescription'
          ];
          var devices = result.devices.slice(0, 100).map(function (device) {
            if (!device || typeof device !== 'object' || Array.isArray(device))
              throw Error('invalid-input-status');
            var clean = {};
            fields.forEach(function (key) {
              if (typeof device[key] === 'string')
                clean[key] = device[key].slice(0, 256);
            });
            clean.connected =
              typeof device.connected === 'boolean' ? device.connected : null;
            return clean;
          });
          resolve({ returnValue: true, devices: devices });
        } catch (error) {
          reject(
            error && error.inventory
              ? error
              : failure('input-status-unavailable', 'malformed-reply')
          );
        }
      }
    );
  });
};

// LG's HDMI input numbers need not match the receiver indices in procfs.
var HDMI_INPUT_MAP = 'inputMap.videoInputMapIndexInfo0';

function readHdmiMap(run, next) {
  run(
    '/usr/bin/luna-send',
    [
      '-n',
      '1',
      'luna://com.webos.service.config/getConfigs',
      JSON.stringify({ configNames: [HDMI_INPUT_MAP] })
    ],
    // The existing EIM read takes up to 8 s, within the launcher's 10 s budget.
    { timeout: 1200, maxBuffer: 16 * 1024 },
    function (error, stdout) {
      if (error) return next();
      var reply;
      try {
        reply = JSON.parse(stdout);
      } catch (_) {
        return next();
      }
      if (!reply || reply.returnValue !== true) return next();
      var table = reply.configs && reply.configs[HDMI_INPUT_MAP],
        assignment = Array.isArray(table) && table[0] && table[0].assignment,
        ports = ['1', '2', '3', '4'].map(function (input) {
          var port = assignment && assignment['hdmi' + input];
          return (typeof port === 'number' || typeof port === 'string') &&
            /^[0-3]$/.test(port)
            ? String(port)
            : null;
        });
      var unique = ports.map(function (port) {
        return ports.indexOf(port) === ports.lastIndexOf(port) ? port : null;
      });
      // Only a usable map is cached. Later snapshots can recover from an
      // unavailable config service without scheduling any extra reads.
      next(
        unique.some(function (port) {
          return port !== null;
        })
          ? unique
          : null
      );
    }
  );
}

function readReceiver(path) {
  var fs = require('fs'),
    fd = fs.openSync(path, 'r');
  try {
    var buf = Buffer.alloc(8192);
    return buf.toString('utf8', 0, fs.readSync(fd, buf, 0, buf.length, null));
  } finally {
    fs.closeSync(fd);
  }
}

// Explicit +5V and unlocked PHY indicate a powered source with no picture.
// Older drivers omit these fields. Cable presence and stale timing alone are
// insufficient: https://github.com/rorygallagher2024/glasshouse/pull/1974
function poweredWithoutSignal(port, read) {
  var raw;
  try {
    raw = read('/proc/lg/hdmi20/port' + port + '/status');
  } catch (_) {}
  if (raw)
    return (
      /\bis5Vconnected\[1\]/i.test(raw) &&
      /\bPHY\s+Lock\[0\]/i.test(raw) &&
      !/\bPHY\s+Lock\[1\]/i.test(raw)
    );
  try {
    raw = read('/proc/lgtv-driver/hdmi_status/hdmi.p' + port);
  } catch (_) {}
  return (
    /^[\t ]*link_hdmi_5v[\t ]*:[\t ]*1\s*$/m.test(raw) &&
    /^[\t ]*phy_lock_status[\t ]*:[\t ]*0\s*$/m.test(raw) &&
    !/^[\t ]*phy_lock_status[\t ]*:[\t ]*1\s*$/m.test(raw)
  );
}

module.exports.inputHandler = function (execFile, getuid, readStatus) {
  var pending = null,
    receiverMap;
  function withHdmiStatus(result) {
    var hdmi = result.devices.filter(function (device) {
      return (
        device.connected === true &&
        /^com\.webos\.app\.hdmi[1-4]$/.test(device.appId)
      );
    });
    if (!hdmi.length) return result;
    return new Promise(function (resolve) {
      function finish(map) {
        if (map) {
          receiverMap = map;
          var seen = Object.create(null);
          hdmi.forEach(function (device) {
            var port = map[Number(device.appId.slice(-1)) - 1];
            if (port === null) return;
            if (seen[port] === undefined)
              seen[port] = poweredWithoutSignal(
                port,
                readStatus || readReceiver
              );
            if (seen[port]) device.noSignal = true;
          });
        }
        resolve(result);
      }
      if (receiverMap) finish(receiverMap);
      else readHdmiMap(execFile || require('child_process').execFile, finish);
    });
  }
  return function (message) {
    function fail() {
      message.respond({
        returnValue: false,
        errorText: 'Input status unavailable'
      });
    }
    try {
      var caller = message.ls2Message.applicationID(),
        payload = message.payload;
      if (
        typeof caller !== 'string' ||
        caller.split(' ')[0] !== 'com.cleanyourtv.root.preview' ||
        !payload ||
        typeof payload !== 'object' ||
        Array.isArray(payload) ||
        Object.keys(payload).join(',') !== 'inputs' ||
        payload.inputs !== true ||
        (getuid || process.getuid)() !== 0
      ) {
        fail();
        return;
      }
    } catch (_) {
      fail();
      return;
    }
    if (!pending)
      pending = module.exports.inputs(execFile, getuid).then(withHdmiStatus);
    var request = pending;
    request.then(
      function (result) {
        if (pending === request) pending = null;
        message.respond(result);
      },
      function () {
        if (pending === request) pending = null;
        fail();
      }
    );
  };
};
