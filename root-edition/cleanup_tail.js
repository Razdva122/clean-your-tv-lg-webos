'use strict';
// Current verified Node 8 support; runs under the ORIGINAL Ownership flock.
// Python must never rewrite completion after this process starts retirement.
var fs = require('fs'),
  nodeCrypto = require('crypto'),
  nodePath = require('path'),
  cp = require('child_process');
var C = fs.constants,
  uid = process.getuid(),
  mode = process.argv[2],
  id = process.argv[3],
  removal = process.argv[9];
var state = '/var/lib/clean-your-tv-installation',
  bootRoot = '/tmp/clean-your-tv-root-boot';
var runtime =
  '/var/lib/clean-your-tv-python/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea';
var apps = [
  'com.cleanyourtv.root.preview',
  'com.cleanyourtv.root.updater',
  'com.cleanyourtv.system.updater',
  'com.cleanyourtv.updater',
  'com.local.nativehome',
  'com.gathin.tvhome',
  'com.cleanyourtv.screensaver',
  'com.cleanyourtv.root.ribbon.popup',
  'com.gathin.tvhome.ribbon'
];
if (apps[0] === 'click.cytv.root.home') apps.push('click.cytv.root.overlay');
var opened = [],
  directory,
  record,
  lease;
// Filled with the current shared cleaner by build_updater; no retained code.
var privateCleanupSource = null;
function at(fd, name) {
  return '/proc/self/fd/' + fd + (name ? '/' + name : '');
}
function identity(a, b) {
  return a.dev === b.dev && a.ino === b.ino;
}
function owned(info, dir) {
  if (
    info.uid !== uid ||
    info.mode & 18 ||
    (dir ? !info.isDirectory() : !info.isFile() || info.nlink !== 1)
  )
    throw Error('unsafe-cleanup-member');
}
function openDir(path, parent) {
  var fd = fs.openSync('/', C.O_RDONLY | C.O_DIRECTORY | C.O_NOFOLLOW);
  opened.push(fd);
  path
    .split('/')
    .filter(Boolean)
    .forEach(function (name) {
      fd = fs.openSync(at(fd, name), C.O_RDONLY | C.O_DIRECTORY | C.O_NOFOLLOW);
      opened.push(fd);
      var info = fs.fstatSync(fd);
      if (
        !info.isDirectory() ||
        (info.uid !== 0 && info.uid !== uid) ||
        (info.mode & 18 && !(info.mode & 512))
      )
        throw Error('unsafe-cleanup-directory');
    });
  var info = fs.fstatSync(fd);
  if (!(
    parent &&
    path === '/tmp' &&
    info.uid === 0 &&
    (info.mode & 4095) === 1023
  ))
    owned(info, true);
  return fd;
}
function read(fd, name) {
  var file = fs.openSync(
    at(fd, name),
    C.O_RDONLY | C.O_NOFOLLOW | C.O_NONBLOCK
  );
  try {
    var info = fs.fstatSync(file);
    owned(info, false);
    if (info.size > 4194304) throw Error('oversized-cleanup-record');
    var raw = Buffer.alloc(info.size),
      offset = 0;
    while (offset < raw.length) {
      var count = fs.readSync(file, raw, offset, raw.length - offset, offset);
      if (count <= 0) throw Error('cleanup-member-changed');
      offset += count;
    }
    if (fs.fstatSync(file).size !== info.size)
      throw Error('cleanup-member-changed');
    return raw;
  } finally {
    fs.closeSync(file);
  }
}
function json(fd, name) {
  return JSON.parse(read(fd, name).toString());
}
function write(fd, name, value) {
  var temp = '.clean-tail-' + nodeCrypto.randomBytes(16).toString('hex'),
    file = fs.openSync(
      at(fd, temp),
      C.O_WRONLY | C.O_CREAT | C.O_EXCL | C.O_NOFOLLOW,
      384
    );
  try {
    var raw = Buffer.from(JSON.stringify(value)),
      offset = 0;
    while (offset < raw.length) {
      var count = fs.writeSync(file, raw, offset, raw.length - offset, null);
      if (count <= 0) throw Error('cleanup-member-changed');
      offset += count;
    }
    fs.fsyncSync(file);
  } finally {
    fs.closeSync(file);
  }
  fs.renameSync(at(fd, temp), at(fd, name));
  fs.fsyncSync(fd);
}
function exists(path) {
  try {
    fs.lstatSync(path);
    return true;
  } catch (e) {
    if (e.code === 'ENOENT') return false;
    throw e;
  }
}
function inheritedLock(value, path) {
  var fd = Number(value);
  if (!Number.isInteger(fd) || fd < 3) throw Error('original-lock-required');
  var info = fs.fstatSync(fd);
  owned(info, false);
  if (!identity(info, fs.lstatSync(path))) throw Error('original-lock-changed');
}
function object(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}
function packageReceipts() {
  if (!object(record.packages)) throw Error('incomplete-removal-receipts');
  var keys = Object.keys(record.packages).sort();
  var compatible = [];
  if (record.root_layout === 'popup') compatible.push(apps.slice(0, 9));
  else if (record.root_layout === 'expanded') compatible.push(apps);
  else if (!Object.prototype.hasOwnProperty.call(record, 'root_layout')) {
    for (var size = 6; size <= apps.length; size++)
      compatible.push(apps.slice(0, size));
  }
  if (
    !compatible.some(function (ids) {
      return ids.slice().sort().join(',') === keys.join(',');
    })
  )
    throw Error('incomplete-removal-receipts');
  // Older receipts predate the companion. absent() still checks every app.
  keys.forEach(function (app) {
    var item = record.packages[app];
    if (
      !object(item) ||
      item.state !== 'absent' ||
      !object(item.readback) ||
      item.readback.app !== app ||
      item.readback.absent !== true
    )
      throw Error('package-absence-unverified');
  });
  function format(value) {
    if (typeof value !== 'string') return null;
    var found =
      /^([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})(:session-[a-f0-9]{32})?$/.exec(
        value
      );
    return found &&
      found[0] === value &&
      found[1] !== '00000000-0000-0000-0000-000000000000'
      ? found[2]
        ? 'session'
        : 'kernel'
      : null;
  }
  var baseline = record.cleanup_boot_id,
    verified = record.cleanup_verified_boot_id;
  if (
    record.cleanup_without_restart !== true &&
    (!format(baseline) ||
      format(baseline) !== format(verified) ||
      baseline === verified)
  )
    throw Error('restart-required');
}
var cleanupMethods = {
  'apps-dev': 'com.webos.applicationManager/dev/listApps',
  'apps': 'com.webos.applicationManager/listApps',
  'home-settings': 'com.webos.settingsservice/getSystemSettings',
  'home-profiles': 'com.webos.service.systemprofile/getProfiles',
  'key-filters': 'com.webos.service.config/getConfigs',
  'activities-list': 'com.palm.activitymanager/list',
  'activities-info': 'com.palm.activitymanager/getActivityInfo',
  'inputs-list': 'com.webos.service.eim/getAllInputStatus',
  'installer-remove': 'com.webos.appInstallService/dev/remove'
};
function unavailable(check, reason) {
  var error = Error('cleanup-readback-unavailable');
  error.cleanup_readback = { check: check, reason: reason };
  return error;
}
// Spawn from the timer phase. Stock webOS 6 Node 8/libuv aborts when
// setImmediate runs the spawn. Keep Luna stdin open until the child exits.
function childRead(command, args, timeout, check) {
  return new Promise(function (resolve, reject) {
    setTimeout(function () {
      var child,
        timer,
        chunks = [],
        size = 0,
        failure;
      try {
        child = cp.spawn(command, args, { stdio: ['pipe', 'pipe', 'pipe'] });
      } catch (_) {
        reject(unavailable(check, 'client-start-failed'));
        return;
      }
      function stop(error) {
        if (!failure) failure = error;
        child.kill('SIGKILL');
      }
      timer = setTimeout(function () {
        stop(unavailable(check, 'timeout'));
      }, timeout);
      child.on('error', function () {
        if (!failure) failure = unavailable(check, 'client-start-failed');
      });
      child.stdin.on('error', function () {
        if (!failure) failure = unavailable(check, 'client-stdin-error');
      });
      child.stdout.on('data', function (chunk) {
        size += chunk.length;
        if (size > 2097152) {
          stop(Error('cleanup-readback-malformed'));
          return;
        }
        if (!failure) chunks.push(chunk);
      });
      child.stderr.on('data', function (chunk) {
        size += chunk.length;
        if (size > 2097152) stop(Error('cleanup-readback-malformed'));
      });
      child.on('close', function (code, signal) {
        clearTimeout(timer);
        if (failure) return reject(failure);
        if (signal) return reject(unavailable(check, 'client-signal'));
        if (code !== 0) {
          var error = unavailable(check, 'client-exit');
          if (Number.isInteger(code) && code >= 0 && code <= 255)
            error.cleanup_readback.exit_status = code;
          return reject(error);
        }
        resolve(Buffer.concat(chunks).toString());
      });
    }, 0);
  });
}
async function rpc(check, payload) {
  var raw = await childRead(
    '/usr/bin/luna-send',
    ['-n', '1', 'luna://' + cleanupMethods[check], JSON.stringify(payload)],
    15000,
    check
  );
  var value;
  try {
    value = JSON.parse(raw);
  } catch (_) {
    throw Error('cleanup-readback-malformed');
  }
  if (!object(value) || typeof value.returnValue !== 'boolean')
    throw Error('cleanup-readback-malformed');
  if (value.returnValue !== true) {
    var text =
      typeof value.errorText === 'string'
        ? value.errorText.slice(0, 1024).toLowerCase()
        : '';
    var reason = 'negative-reply';
    if (/permission denied|access denied|denied method/.test(text))
      reason = 'permission-denied';
    else if (/service does not exist|service is not registered/.test(text))
      reason = 'service-missing';
    else if (/unknown method|method does not exist/.test(text))
      reason = 'method-missing';
    var error = unavailable(check, reason);
    if (
      Number.isInteger(value.errorCode) &&
      value.errorCode >= -2147483648 &&
      value.errorCode <= 2147483647
    )
      error.cleanup_readback.error_code = value.errorCode;
    error.system_setting_not_found =
      check === 'home-settings' &&
      value.errorCode == null &&
      value.errorText === 'There is no matched result from DB';
    error.systemprofile_missing =
      check === 'home-profiles' &&
      value.errorCode === -1 &&
      value.errorText ===
        'Service does not exist: com.webos.service.systemprofile.';
    throw error;
  }
  return value;
}
async function readDefaultApps(allowMissing) {
  try {
    var settings = await rpc('home-settings', {
      category: 'general',
      keys: ['defaultApps']
    });
  } catch (error) {
    if (allowMissing && error.system_setting_not_found === true) return null;
    throw error;
  }
  if (!object(settings.settings) || !object(settings.settings.defaultApps))
    throw Error('cleanup-readback-malformed');
  return settings.settings.defaultApps;
}
function unownedRouting(allowNative, ribbon, qml) {
  var evidence = [
    'profile-trial.json',
    'persistent-intent.json',
    'persistent-binding.json',
    'boot-continuation.json',
    'profile-candidate.stage',
    'home-backend.json',
    'c1-gate',
    'c1-keyfilter'
  ];
  var backup = json(directory, 'routing-backup-' + id + '.json');
  if (!object(backup)) return false;
  var nativeNames = [],
    raw = backup['home-backend.json'];
  if (
    allowNative === true &&
    typeof raw === 'string' &&
    typeof record.native_restored_sha256 === 'string' &&
    /^[a-f0-9]{64}$/.test(record.native_restored_sha256) &&
    nodeCrypto.createHash('sha256').update(raw).digest('hex') ===
      record.native_restored_sha256
  ) {
    var selection;
    try {
      selection = JSON.parse(raw);
    } catch (_) {
      return false;
    }
    if (
      !object(selection) ||
      (qml
        ? selection.schema !== 4 ||
          selection.routing !== 'compositor-keyfilter-v1' ||
          !object(selection.admission) ||
          selection.admission.target_sha256 !== record.routes.target_sha256 ||
          !object(selection.admission.target) ||
          !object(record.routes.target) ||
          ['dev', 'ino', 'size'].some(function (key) {
            return (
              selection.admission.target[key] !== record.routes.target[key]
            );
          })
        : ribbon
          ? selection.schema !== 5
          : [1, 2, 3].indexOf(selection.schema) === -1) ||
      selection.backend !== 'c1-native-gate' ||
      selection.experimental !== true
    )
      return false;
    nativeNames = ['home-backend.json'].concat(
      selection.schema === 1
        ? ['c1-gate/active']
        : ['c1-keyfilter/ownership.json', 'c1-keyfilter/pending.json']
    );
  } else if (qml || ribbon || record.profileless_cleanup_eligible !== true)
    return false;
  return (
    !Object.keys(backup).some(function (name) {
      return (
        evidence.indexOf(name.split('/')[0]) !== -1 &&
        nativeNames.indexOf(name) === -1
      );
    }) &&
    !evidence.some(function (name) {
      return exists('/var/lib/clean-your-tv-root/' + name);
    }) &&
    !exists('/var/webos-profile/override/clean-your-tv-root.json')
  );
}
function stockProfileOwner(lease) {
  if (!object(lease)) return false;
  if (lease.owner === 'clean-removal') return true;
  var identifier = /^[a-f0-9]{32}$/,
    digest = /^[a-f0-9]{64}$/,
    successor = /^no-root-([a-f0-9]{32})\.json$/.exec(lease.journal);
  if (
    lease.owner !== 'no-root' ||
    lease.id !== record.lease ||
    lease.stage !== 'reserved' ||
    lease.terminal !== false ||
    !successor
  )
    return false;
  var binding = json(directory, lease.journal);
  if (
    !object(binding) ||
    binding.schema !== 1 ||
    binding.protocol !== 'no-root-root-handoff-v1' ||
    binding.operation !== successor[1] ||
    binding.lease !== lease.id ||
    binding.effects_started !== true ||
    binding.completed !== true ||
    (binding.revoked !== undefined && binding.revoked !== false) ||
    typeof binding.plan_sha256 !== 'string' ||
    !digest.test(binding.plan_sha256) ||
    typeof binding.source_sha256 !== 'string' ||
    !digest.test(binding.source_sha256)
  )
    return false;
  var previous = binding.predecessor;
  if (
    !object(previous) ||
    Object.keys(previous).sort().join(',') !== 'lease,operation,removal' ||
    !Object.keys(previous).every(function (key) {
      return (
        typeof previous[key] === 'string' && identifier.test(previous[key])
      );
    }) ||
    previous.lease === lease.id
  )
    return false;
  var clean = json(directory, 'clean-removal-' + previous.operation + '.json');
  return (
    object(clean) &&
    clean.schema === 1 &&
    clean.protocol === 'clean-removal-v1' &&
    clean.operation === previous.operation &&
    clean.removal === previous.removal &&
    clean.final_fence === previous.lease &&
    clean.lease !== previous.lease &&
    typeof clean.lease === 'string' &&
    identifier.test(clean.lease) &&
    clean.final_original_lease === clean.lease &&
    clean.stage === 'verified-clean' &&
    clean.state === 'complete' &&
    clean.current === true &&
    object(clean.result) &&
    clean.result.verified_clean === true &&
    clean.result.private_cleanup_verified === true
  );
}
function chooserStockEligible() {
  if (
    !fs
      .lstatSync(
        '/media/developer/apps/usr/palm/applications/org.webosbrew.homechooser'
      )
      .isDirectory() ||
    exists('/var/lib/webosbrew/homechooser/home')
  )
    return false;
  var mounts = fs.readFileSync('/proc/self/mountinfo', 'utf8');
  return mounts
    .trim()
    .split('\n')
    .every(function (line) {
      var fields = line.split(/\s+/);
      return (
        fields.length >= 10 &&
        fields.indexOf('-') >= 6 &&
        fields[4] !== '/usr/bin/com.webos.app.home'
      );
    });
}
function cancelledDeploy(value) {
  return (
    object(value) &&
    Object.keys(value).sort().join(',') === 'app,stage,version' &&
    value.version === 1 &&
    value.app === apps[0] &&
    value.stage === 'cancellation-admitted'
  );
}
// Only a read-only recheck may recognize SAM's empty representation of a
// previously verified explicit LG destination. Never change the saved routes.
function verifiedStockChooser(home) {
  if (
    mode !== 'verify' ||
    record.stage !== 'verified-clean' ||
    (home !== null && home !== '') ||
    !Array.isArray(record.routes) ||
    record.routes.length !== 3 ||
    !record.routes.every(function (route) {
      return route === 'com.webos.app.home';
    })
  )
    return false;
  var root = '/var/lib/clean-your-tv-root';
  return (
    !exists(root + '/external-home.json') &&
    (!exists(root) ||
      (exists(root + '/deploy.json') &&
        cancelledDeploy(json(openDir(root), 'deploy.json'))))
  );
}
function stockProfilesEligible() {
  var original = record.original;
  if (!object(original) || !object(original.lease)) return false;
  var lease = original.lease,
    updated = lease.owner === 'system-update',
    supervisor =
      object(record.routes) &&
      record.routes.mode === 'chooser-profiles' &&
      lease.id === record.lease &&
      lease.schema === 1 &&
      lease.terminal === true &&
      Object.keys(lease).length === 6 &&
      (updated
        ? lease.journal === 'transaction.json' &&
          (lease.stage === 'complete' || lease.stage === 'rolled-back')
        : lease.owner === 'system-bootstrap' &&
          lease.stage === 'complete' &&
          lease.journal === 'bootstrap.json');
  if (!supervisor && !stockProfileOwner(lease)) return false;
  var noRoot = original.lease.owner === 'no-root',
    journals = [
      'deploy',
      'root-bootstrap',
      'root-update',
      'system-bootstrap',
      'system-update'
    ],
    fences = [
      ['deploy', 'root', 'deploy.json', ['provision.lock']],
      [
        'root-bootstrap',
        'root-updater',
        'bootstrap.json',
        ['daemon.lock', 'worker.lock']
      ],
      [
        'system-bootstrap',
        'system-updater',
        'bootstrap.json',
        ['daemon.lock', 'worker.lock']
      ]
    ];
  function cancelled(key, value) {
    if (supervisor && key === 'system-bootstrap')
      return (
        object(value) &&
        Object.keys(value).length === 1 &&
        value.phase === 'cancellation-admitted'
      );
    if (!noRoot || !object(value)) return false;
    if (key === 'deploy') return cancelledDeploy(value);
    return (
      (key === 'root-bootstrap' || key === 'system-bootstrap') &&
      Object.keys(value).length === 1 &&
      value.phase === 'cancellation-admitted'
    );
  }
  function inertJournals(value) {
    return (
      object(value) &&
      Object.keys(value).length ===
        journals.length +
          (updated || value['system-engine'] === null ? 1 : 0) &&
      journals.every(function (key) {
        if (supervisor) {
          var entry = value[key];
          if (updated && key === 'system-update') {
            var engine = value['system-engine'];
            return (
              object(engine) &&
              Object.keys(engine).length === 2 &&
              engine.phase === 'complete' &&
              engine.edition === 'no-root' &&
              object(entry) &&
              Object.keys(entry).length === 3 &&
              entry.edition === 'no-root' &&
              entry.phase === lease.stage &&
              entry.homeResumePhase === lease.stage
            );
          }
          if (key !== 'system-bootstrap') return entry === null;
          return (
            (updated || value['system-engine'] === null) &&
            object(entry) &&
            Object.keys(entry).length === 3 &&
            entry.phase === 'complete' &&
            entry.edition === 'no-root' &&
            entry.hardware_validated === false
          );
        }
        return value[key] === null || cancelled(key, value[key]);
      })
    );
  }
  var backup = json(directory, 'routing-backup-' + id + '.json');
  return (
    record.profileless_cleanup_eligible === true &&
    original.request === null &&
    original.submission === null &&
    original.removal === null &&
    inertJournals(original.components) &&
    inertJournals(record.fenced_components) &&
    object(backup) &&
    (supervisor
      ? Object.keys(backup).length === 3 &&
        ['legacy-lockdown', 'registration', 'startup-hook'].every(
          function (name) {
            return (
              typeof backup['system-updater/' + name + '.json'] === 'string'
            );
          }
        )
      : Object.keys(backup).length === 0) &&
    fences.every(function (fence) {
      var path = '/var/lib/clean-your-tv-' + fence[1];
      if (!exists(path)) return true;
      if (!noRoot && !(supervisor && fence[0] === 'system-bootstrap'))
        return false;
      var fd = openDir(path);
      return (
        fs.readdirSync(at(fd)).every(function (name) {
          if (name !== fence[2] && fence[3].indexOf(name) === -1) return false;
          owned(fs.lstatSync(at(fd, name)), false);
          return true;
        }) && cancelled(fence[0], json(fd, fence[2]))
      );
    })
  );
}
function routingUntouched() {
  var deploy = record.fenced_components && record.fenced_components.deploy;
  if (
    record.routing_never_applied !== true ||
    record.profileless_cleanup_eligible !== true ||
    !object(deploy) ||
    !(
      [
        'prepared',
        'install-submitting',
        'install-accepted',
        'install-observed',
        'payload-verified',
        'personalization-complete'
      ].indexOf(deploy.stage) !== -1 ||
      /^provision-(?:apply|resume_pending|refresh|finalize)-(?:starting|complete)$/.test(
        deploy.stage
      )
    )
  )
    return false;
  return unownedRouting();
}
function readOnlyMount(options) {
  return options.indexOf('ro') !== -1 && options.indexOf('rw') === -1;
}
function mmcImageDevice(mount) {
  var mmc = /^179:([0-9]+)$/.exec(mount.fields[2]);
  if (
    mount.fields[3] !== '/' ||
    !mmc ||
    Number(mmc[1]) >= 256 ||
    mount.filesystem !== 'squashfs' ||
    !readOnlyMount(mount.fields[5].split(',')) ||
    !readOnlyMount(mount.options)
  )
    return null;
  return 179 * 256 + Number(mmc[1]);
}
function coversMount(target, path) {
  return target === '/' || target === path || path.indexOf(target + '/') === 0;
}
function stockBspOverlay(mounts, overlay, homeDevice, appDevice, homeName) {
  var bsp = '/overlay/bsppart/bsp/usr',
    bspHome = bsp + '/bin/' + homeName,
    lower = 'lowerdir=' + bsp + ':/usr',
    overlayDevice = /^0:([0-9]+)$/.exec(overlay.fields[2]),
    layers = overlay.options.filter(function (option) {
      return /^(lowerdir|datadir|upperdir|workdir)/.test(option);
    });
  if (
    overlay.fields[3] !== '/' ||
    !overlayDevice ||
    Number(overlayDevice[1]) >= 1048576 ||
    !readOnlyMount(overlay.options) ||
    layers.length !== 1 ||
    layers[0] !== lower
  )
    return false;

  var images = {};
  var valid = mounts.every(function (mount) {
    if (!coversMount(mount.target, bspHome)) return true;
    if (
      (mount.target !== '/' && mount.target !== '/overlay/bsppart') ||
      images[mount.target] !== undefined
    )
      return false;
    var device = mmcImageDevice(mount);
    if (device === null) return false;
    images[mount.target] = device;
    return true;
  });
  if (
    !valid ||
    images['/'] === undefined ||
    images['/overlay/bsppart'] === undefined ||
    images['/overlay/bsppart'] === images['/']
  )
    return false;

  // Linux dev_t encodes the low eight minor bits directly and shifts the rest.
  var minor = Number(overlayDevice[1]);
  var overlayDev = (minor % 256) + Math.floor(minor / 256) * 1048576;
  if (
    (appDevice !== null && appDevice !== overlayDev) ||
    fs.fstatSync(openDir(bsp)).dev !== images['/overlay/bsppart']
  )
    return false;
  if (homeDevice === images['/']) return true;
  // Major zero, with the same Linux dev_t encoding as the overlay above.
  if (
    homeDevice <= 0 ||
    homeDevice >= 1099511627776 ||
    homeDevice % 1048576 >= 256 ||
    homeDevice === overlayDev
  )
    return false;
  try {
    var bin = openDir(bsp + '/bin');
    fs.lstatSync(at(bin, homeName));
  } catch (error) {
    if (error.code === 'ENOENT') return true;
    throw error;
  }
  return false;
}
// Schema 4 runs LG Home inside the compositor. There is no separate Home
// executable or configd filter chain to attest. Repeat the runtime's live
// entry-file check here, even after private Python and the guardian are gone.
async function stockQml() {
  function status() {
    return childRead(
      '/sbin/initctl',
      ['status', 'surface-manager'],
      5000,
      'home-profiles'
    );
  }
  var job = await status(),
    match = /^surface-manager start\/running, process ([1-9][0-9]*)$/.exec(
      job.trim()
    );
  if (!match) throw Error('route-changed');
  var proc = '/proc/' + match[1];
  function start() {
    if (fs.readlinkSync(proc + '/exe') !== '/usr/bin/surface-manager-starfish')
      throw Error('route-changed');
    var stat = fs.readFileSync(proc + '/stat', 'utf8'),
      ticks = stat.slice(stat.lastIndexOf(')') + 2).split(/\s+/)[19];
    if (!/^[0-9]+$/.test(ticks)) throw Error('route-changed');
    return ticks;
  }
  var before = start(),
    raw = fs.readFileSync(proc + '/environ'),
    overrides = raw
      .toString()
      .split('\0')
      .filter(function (item) {
        return item.indexOf('LSM_MAIN_QML=') === 0;
      });
  if (
    raw.length > 65536 ||
    overrides.length > 1 ||
    (overrides.length &&
      !/^LSM_MAIN_QML=(?:qrc:\/\/\/main\.qml)?$/.test(overrides[0])) ||
    (await status()) !== job ||
    start() !== before
  )
    throw Error('route-changed');
}
async function compositorStock(capture) {
  var conflicts = [];
  var lookupError;
  [
    '/media/developer/cleanyourtv',
    '/var/lib/luma-home',
    '/var/lib/webosbrew/homechooser'
  ].forEach(function (path) {
    try {
      if (exists(path)) conflicts.push(path);
    } catch (error) {
      lookupError = error;
    }
  });
  if (conflicts.length) {
    var error = Error('route-changed');
    error.home_conflict_paths = conflicts;
    throw error;
  }
  if (lookupError) throw lookupError;
  var bindingRoot = '/home/root/.config/lginputhook';
  if (exists(bindingRoot + '/keybinds.json')) {
    var bindingsRaw = read(openDir(bindingRoot), 'keybinds.json');
    var bindings = JSON.parse(bindingsRaw.toString());
    if (
      bindingsRaw.length > 65536 ||
      !object(bindings) ||
      Object.prototype.hasOwnProperty.call(bindings, '773')
    )
      throw Error('route-changed');
  }
  var proof = record.routes,
    qml = !capture && proof.embedded_qml === true,
    ribbon =
      !capture &&
      proof.target_sha256 ===
        '5b1ff581d4d3ed82630b8eed784739fbc23bbc68eaf71e219fcdd4b49e0e0d07',
    embedded = qml || ribbon,
    homeName = embedded ? 'surface-manager-starfish' : 'com.webos.app.home',
    home = '/usr/bin/' + homeName,
    app = '/usr/palm/applications/com.webos.app.home';
  if (
    (qml && ribbon) ||
    !unownedRouting(!capture, ribbon, qml) ||
    (!capture && !object(proof.target))
  )
    throw Error('route-changed');
  if (embedded && exists('/usr/bin/com.webos.app.home'))
    throw Error('route-changed');
  if (capture || proof.settings_absent === true) {
    if (!stockProfilesEligible()) throw Error('route-changed');
    var defaults = await readDefaultApps(true);
    // Selecting LG Home in Home Chooser can turn an absent setting into an
    // explicit stock destination after removal. Keep the original proof intact.
    if (
      defaults !== null &&
      (capture ||
        ribbon ||
        record.stage !== 'verified-clean' ||
        record.state !== 'complete' ||
        record.current !== true ||
        Object.keys(defaults).length !== 1 ||
        defaults.home !== 'com.webos.app.home')
    )
      throw Error('route-changed');
  }
  var before = fs.lstatSync(home),
    raw = read(openDir('/usr/bin'), homeName),
    digest = nodeCrypto.createHash('sha256').update(raw).digest('hex');
  if (capture)
    proof = {
      mode: 'stock-compositor',
      settings_absent: true,
      target: { dev: before.dev, ino: before.ino, size: before.size },
      target_sha256: digest
    };
  if (
    !before.isFile() ||
    !(before.mode & 73) ||
    before.dev !== proof.target.dev ||
    before.ino !== proof.target.ino ||
    before.size !== proof.target.size ||
    raw.length < 52 ||
    raw.slice(0, 7).toString('hex') !== '7f454c46010101' ||
    raw[18] !== 40 ||
    raw[19] !== 0 ||
    digest !== proof.target_sha256 ||
    !identity(before, fs.lstatSync(home))
  )
    throw Error('route-changed');
  if (!embedded) {
    var manifest = JSON.parse(read(openDir(app), 'appinfo.json').toString());
    if (
      manifest.id !== 'com.webos.app.home' ||
      manifest.type !== 'native' ||
      [home, 'file://' + home].indexOf(manifest.main) === -1
    )
      throw Error('route-changed');
  }
  var mountinfo = fs.readFileSync('/proc/self/mountinfo', 'utf8'),
    systemImage = false;
  if (!mountinfo || mountinfo.length > 1048576) throw Error('route-changed');
  var mounts = mountinfo
    .trim()
    .split('\n')
    .map(function (line) {
      var fields = line.split(/\s+/),
        separator = fields.indexOf('-');
      if (separator < 6 || fields.length !== separator + 4)
        throw Error('route-changed');
      return {
        fields: fields,
        target: fields[4].replace(/\\([0-7]{3})/g, function (_, octal) {
          return String.fromCharCode(parseInt(octal, 8));
        }),
        filesystem: fields[separator + 1],
        source: fields[separator + 2],
        options: fields[separator + 3].split(',')
      };
    });
  mounts.forEach(function (mount) {
    if (
      mount.target === '/' ||
      (!coversMount(mount.target, home) &&
        (embedded || !coversMount(mount.target, app)))
    )
      return;
    if (mount.target !== '/usr' || systemImage) throw Error('route-changed');
    var appDevice = embedded ? null : fs.lstatSync(app).dev;
    var stock =
      mount.filesystem === 'overlay'
        ? stockBspOverlay(mounts, mount, before.dev, appDevice, homeName)
        : /^\/dev\/mmcblk[0-9]+p[0-9]+$/.test(mount.source) &&
          mmcImageDevice(mount) === before.dev &&
          (embedded || appDevice === before.dev);
    if (!stock) throw Error('route-changed');
    systemImage = true;
  });
  try {
    await rpc('home-profiles', {
      names: ['defaultApps', 'idleApp'],
      subscribe: false
    });
    throw Error('route-changed');
  } catch (error) {
    if (error.systemprofile_missing !== true) throw error;
  }
  if (qml) {
    await stockQml();
    return proof;
  }
  var chain = (
    await rpc('key-filters', {
      configNames: ['com.webos.surfacemanager.keyFilters']
    })
  ).configs;
  chain = chain && chain['com.webos.surfacemanager.keyFilters'];
  var vendorFilter =
      /^\/usr\/lib\/(?:qt5\/)?qml\/KeyFilters\/[A-Za-z0-9_-]+\.js$/,
    privateFilter =
      /^\/var\/lib\/clean-your-tv-(?:root(?:-updater)?|system-updater|python)(?:\/|$)/;
  if (
    !Array.isArray(chain) ||
    chain.length > 128 ||
    Buffer.byteLength(JSON.stringify(chain)) > 16384
  )
    throw Error('route-changed');
  var vendor = chain.filter(function (entry) {
    if (
      !object(entry) ||
      typeof entry.file !== 'string' ||
      entry.file.charAt(0) !== '/' ||
      entry.file.length > 1024 ||
      typeof entry.handler !== 'string' ||
      !/^[A-Za-z_$][A-Za-z0-9_$]{0,127}$/.test(entry.handler) ||
      entry.handler === 'cytvC1HomeKey'
    )
      throw Error('route-changed');
    var path = nodePath.posix.normalize(entry.file),
      packagePath =
        /^\/media\/developer\/apps\/usr\/palm\/(applications|services)\/([^/]+)(?:\/|$)/.exec(
          path
        );
    if (
      privateFilter.test(path) ||
      (packagePath &&
        apps.some(function (app) {
          return (
            packagePath[2] ===
            (packagePath[1] === 'applications'
              ? app
              : app + (app === 'com.gathin.tvhome' ? '.renewal' : '.service'))
          );
        }))
    )
      throw Error('route-changed');
    return vendorFilter.test(entry.file);
  });
  if (
    ((ribbon || proof.settings_absent === true) &&
      vendor.length !== chain.length) ||
    vendor.filter(function (entry) {
      return (
        /\/systemUi\.js$/.test(entry.file) &&
        entry.handler === 'handleSystemKeys'
      );
    }).length !== 1
  )
    throw Error('route-changed');
  vendor.forEach(function (entry) {
    var path = fs.realpathSync(entry.file),
      slash = path.lastIndexOf('/');
    if (
      !vendorFilter.test(path) ||
      path.slice(slash + 1) !==
        entry.file.slice(entry.file.lastIndexOf('/') + 1)
    )
      throw Error('route-changed');
    var script = read(openDir(path.slice(0, slash)), path.slice(slash + 1));
    if (
      script.length > 262144 ||
      (ribbon &&
        entry.handler === 'handleSystemKeys' &&
        nodeCrypto.createHash('sha256').update(script).digest('hex') !==
          'a28d9fee1256258b56727dd3827c3925c07badbb51349a8c1a8189fdfbbb1279') ||
      (/\/systemUi\.js$/.test(path) &&
        (script.toString().indexOf('Qt.Key_Super_L') === -1 ||
          !/function\s+handleSystemKeys\s*\(/.test(script.toString())))
    )
      throw Error('route-changed');
  });
  return proof;
}
async function installedApps() {
  var inventory;
  try {
    inventory = (await rpc('apps-dev', {})).apps;
  } catch (error) {
    if (error.message !== 'cleanup-readback-unavailable') throw error;
    inventory = (await rpc('apps', {})).apps;
  }
  return inventory;
}
async function absent() {
  if (exists(bootRoot)) throw Error('boot-session-remains');
  var inventory = await installedApps();
  var checkedApps =
    apps[0] === 'click.cytv.root.home'
      ? apps.concat(['click.cytv.overlay'])
      : apps;
  if (
    !Array.isArray(inventory) ||
    inventory.some(function (a) {
      return (
        !object(a) ||
        typeof a.id !== 'string' ||
        !a.id ||
        checkedApps.indexOf(a.id) !== -1
      );
    })
  )
    throw Error('package-remains');
  checkedApps.forEach(function (app) {
    var paths = ['applications/' + app, 'packages/' + app];
    if (
      checkedApps.indexOf(app) < apps.indexOf('com.cleanyourtv.screensaver') ||
      app === 'click.cytv.overlay'
    )
      paths.push(
        'services/' +
          app +
          (app === 'com.gathin.tvhome' ? '.renewal' : '.service')
      );
    paths.forEach(function (name) {
      if (exists('/media/developer/apps/usr/palm/' + name))
        throw Error('package-remains');
    });
  });
  [
    '50-clean-your-tv-root',
    '51-clean-your-tv-root-updater',
    '52-clean-your-tv-system-updater'
  ].forEach(function (name) {
    if (exists('/var/lib/webosbrew/init.d/' + name))
      throw Error('startup-remains');
  });
  [
    '/var/luna-service2/manifests.d/com.cleanyourtv.root.preview.recovery.json',
    '/var/webos-profile/override/clean-your-tv-root.json',
    '/media/developer/.cytv-installer'
  ].forEach(function (path) {
    if (exists(path)) throw Error('owned-private-registration-remains');
  });
  if (privateCleanupSource) {
    var inspected;
    try {
      inspected = await childRead(
        '/usr/bin/node',
        [
          '-e',
          privateCleanupSource,
          JSON.stringify({
            action: 'inventory',
            staging_ids: record.cleanup_staging_ids || []
          })
        ],
        90000
      );
    } catch (_) {
      throw Error('no-root-private-readback-unavailable');
    }
    var privateState = JSON.parse(inspected);
    if (
      privateState.schema !== 1 ||
      !Array.isArray(privateState.present) ||
      !Array.isArray(privateState.blocked) ||
      privateState.present.length ||
      privateState.blocked.length
    )
      throw Error('no-root-private-cleanup-required');
  }
  // No Home consumer setting is required when the fenced original operation
  // never reached routing and both original inverse and current paths agree.
  if (object(record.routes) && record.routes.mode === 'stock-compositor') {
    await compositorStock();
  } else if (!(
    object(record.routes) &&
    record.routes.mode === 'never-applied' &&
    Object.keys(record.routes).length === 1 &&
    routingUntouched()
  )) {
    var chooserProfiles =
        object(record.routes) && record.routes.mode === 'chooser-profiles',
      chooserStock =
        chooserProfiles ||
        (object(record.routes) && record.routes.mode === 'chooser-stock'),
      stockProfiles =
        object(record.routes) && record.routes.mode === 'stock-profiles',
      defaultApps = (await readDefaultApps(stockProfiles)) || {},
      home = defaultApps.home,
      verifiedChooser = verifiedStockChooser(home),
      stockOnly =
        record.profileless_cleanup_eligible === true &&
        object(record.routes) &&
        record.routes.mode === 'stock-settings' &&
        record.routes.home === 'com.webos.app.home' &&
        home === record.routes.home,
      profiles,
      never =
        record.routing_never_applied === true &&
        record.routes &&
        record.routes.mode === 'never-applied';
    if (verifiedChooser) chooserStock = true;
    if (chooserStock) {
      if (
        (home !== null && home !== '') ||
        record.profileless_cleanup_eligible !== true ||
        (!verifiedChooser && Object.keys(record.routes).length !== 1) ||
        !chooserStockEligible() ||
        (chooserProfiles && !stockProfilesEligible())
      )
        throw Error('route-changed');
    } else if (stockProfiles) {
      if (
        !object(defaultApps) ||
        Object.keys(record.routes).length !== 1 ||
        (Object.prototype.hasOwnProperty.call(defaultApps, 'home') &&
          home !== 'com.webos.app.home') ||
        !stockProfilesEligible()
      )
        throw Error('route-changed');
    } else if (typeof home !== 'string' || !home || apps.indexOf(home) !== -1) {
      throw Error('owned-route-remains');
    }
    try {
      profiles = (
        await rpc('home-profiles', {
          names: ['defaultApps', 'idleApp'],
          subscribe: false
        })
      ).profiles;
      if (!object(profiles)) throw Error('cleanup-readback-malformed');
    } catch (error) {
      if (
        chooserStock ||
        stockProfiles ||
        (!never && !(stockOnly && error.systemprofile_missing === true))
      )
        throw error;
    }
    if (chooserStock || stockProfiles) {
      if (
        profiles.defaultApps.categories.home !== 'com.webos.app.home' ||
        profiles.idleApp.appId !== 'com.webos.app.home' ||
        (verifiedChooser && profiles.idleApp.support !== true)
      )
        throw Error('route-changed');
    } else if (profiles) {
      if (stockOnly) throw Error('route-changed');
      var routes = [
        home,
        profiles.defaultApps.categories.home,
        profiles.idleApp.appId
      ];
      if (
        routes.some(function (route) {
          return (
            typeof route !== 'string' || !route || apps.indexOf(route) !== -1
          );
        })
      )
        throw Error('owned-route-remains');
      if (!never && JSON.stringify(routes) !== JSON.stringify(record.routes))
        throw Error('route-changed');
    }
    if (never && home !== record.routes.home) throw Error('route-changed');
  }
  [
    'services.d',
    'roles.d',
    'client-permissions.d',
    'api-permissions.d',
    'manifests.d',
    'groups.d'
  ].forEach(function (folder) {
    var path = '/var/luna-service2-dev/' + folder;
    if (!exists(path)) return;
    var fd = openDir(path);
    if (
      fs.readdirSync(at(fd)).some(function (name) {
        return apps.some(function (app) {
          return name.indexOf(app + '.') === 0;
        });
      })
    )
      throw Error('owned-registration-remains');
  });
  ['root', 'root-updater', 'system-updater'].forEach(
    function (component, index) {
      var path = '/var/lib/clean-your-tv-' + component;
      if (!exists(path)) return;
      var fd = openDir(path),
        keep =
          index === 0
            ? ['deploy.json', 'provision.lock']
            : ['bootstrap.json', 'daemon.lock', 'worker.lock'];
      if (
        fs.readdirSync(at(fd)).some(function (name) {
          return keep.indexOf(name) === -1;
        })
      )
        throw Error('private-member-remains');
    }
  );
  var activityRequest = {
    details: true,
    subscribers: true,
    current: false,
    internal: false
  };
  var activityReply;
  try {
    activityReply = await rpc('activities-list', activityRequest);
  } catch (error) {
    if (error.message !== 'cleanup-readback-unavailable') throw error;
    activityReply = await rpc('activities-info', activityRequest);
  }
  var activities = activityReply.activities;
  if (
    !Array.isArray(activities) ||
    activities.some(function (item) {
      return (
        !object(item) ||
        (item.callback !== undefined && !object(item.callback)) ||
        item.name === 'com.cleanyourtv.root.preview.service.recovery' ||
        apps.some(function (app) {
          return (
            String((item.callback || {}).method || '').indexOf(
              'luna://' +
                app +
                (app === 'com.gathin.tvhome' ? '.renewal/' : '.service/')
            ) === 0
          );
        })
      );
    })
  )
    throw Error('owned-activity-remains');
  var inputs = (await rpc('inputs-list', {})).devices;
  if (
    !Array.isArray(inputs) ||
    inputs.some(function (item) {
      return (
        !object(item) ||
        [apps[0], 'com.gathin.tvhome'].some(function (home) {
          return (
            item.id === home ||
            item.id === 'MVPD_IP-' + home ||
            item.appId === home
          );
        })
      );
    })
  )
    throw Error('owned-input-remains');
  requireIdle();
}
var privateTemp = '/var/lib/clean-your-tv-root-staging';
function supportPath(path, kind) {
  return new RegExp(
    '^(?:/tmp|/var/lib/clean-your-tv-root-staging)/cytv-' +
      kind +
      '-[a-f0-9]{32}$'
  ).test(path);
}
function supportDirectories() {
  var pattern =
    /^cytv-(?:product|coordinator|system-updater|c1-root|root-tail)-[a-f0-9]{32}$/;
  var result = fs
    .readdirSync('/tmp')
    .filter(function (name) {
      return pattern.test(name);
    })
    .map(function (name) {
      return '/tmp/' + name + '/';
    });
  if (exists(privateTemp)) {
    var directory = openDir(privateTemp),
      info = fs.fstatSync(directory);
    if (info.uid !== uid || (info.mode & 511) !== 448)
      throw Error('unsafe-private-support-directory');
    fs.readdirSync(at(directory)).forEach(function (name) {
      if (!pattern.test(name)) throw Error('unclassified-private-support');
      var path = privateTemp + '/' + name;
      openDir(path);
      result.push(path + '/');
    });
  }
  return result;
}
function processGuard(check) {
  var error = Error('owned-process-still-used');
  error.process_guard = check;
  return error;
}
function requireIdle() {
  var temporarySupport = supportDirectories();
  fs.readdirSync('/proc')
    .filter(function (n) {
      return (
        /^[0-9]+$/.test(n) &&
        Number(n) !== process.pid &&
        !(
          process.argv[4] === '-' &&
          record.runtime_cleanup.parent_pid === process.ppid &&
          Number(n) === process.ppid
        )
      );
    })
    .forEach(function (pid) {
      var args;
      try {
        args = fs
          .readFileSync('/proc/' + pid + '/cmdline')
          .toString()
          .split('\0');
      } catch (e) {
        if (e.code === 'ENOENT') {
          if (record.cleanup_without_restart === true && exists('/proc/' + pid))
            throw processGuard('cmdline-unavailable');
          return;
        }
        throw e;
      }
      try {
        args.push(fs.readlinkSync('/proc/' + pid + '/exe'));
      } catch (e) {
        if (e.code !== 'ENOENT') throw e;
      }
      if (record.cleanup_without_restart === true) {
        var argv = args.filter(Boolean),
          script = 1;
        if (
          argv.some(function (arg) {
            return apps.some(function (app) {
              return (
                arg === app ||
                arg === app + '.service' ||
                arg === app + '.renewal'
              );
            });
          })
        )
          throw processGuard('app-identity');
        if (
          argv.some(function (arg) {
            return /(^|\/)(node|python[0-9.]*)$/.test(arg);
          })
        ) {
          while (['-B', '-I', '-u'].indexOf(argv[script]) >= 0) script++;
          if (!/^\/.*\.(js|cjs|mjs|py|pyc)$/.test(argv[script] || ''))
            throw processGuard('interpreter-script-unverified');
        }
        try {
          args.push(fs.readlinkSync('/proc/' + pid + '/cwd'));
        } catch (e) {
          if (e.code !== 'ENOENT') throw e;
        }
      }
      args = args.map(function (arg) {
        return arg.replace(/ \(deleted\)$/, '');
      });
      var prefixes = [
        runtime + '/',
        '/var/lib/clean-your-tv-root/',
        '/var/lib/clean-your-tv-root-updater/',
        '/var/lib/clean-your-tv-system-updater/',
        '/tmp/clean-your-tv-root-gate/'
      ];
      apps.forEach(function (app) {
        prefixes.push(
          '/media/developer/apps/usr/palm/applications/' + app + '/'
        );
        prefixes.push(
          '/media/developer/apps/usr/palm/services/' +
            app +
            (app === 'com.gathin.tvhome' ? '.renewal/' : '.service/')
        );
      });
      (record.archives || []).forEach(function (item) {
        prefixes.push(item.path + '/');
      });
      prefixes = prefixes.concat(temporarySupport);
      if (
        record.cleanup_without_restart === true &&
        /(^|\/)(sh|ash|bash|dash|zsh|ksh)$/.test(args[0] || '') &&
        args.some(function (arg) {
          return (
            prefixes.some(function (prefix) {
              return arg.indexOf(prefix.slice(0, -1)) >= 0;
            }) ||
            apps.some(function (app) {
              return arg.indexOf(app) >= 0;
            })
          );
        })
      )
        throw processGuard('shell-reference');
      if (
        args.some(function (arg) {
          return prefixes.some(function (prefix) {
            return arg === prefix.slice(0, -1) || arg.indexOf(prefix) === 0;
          });
        })
      )
        throw processGuard('owned-path');
    });
}
function planRetirement(path, inventory, pin, scratch) {
  if (scratch && !supportPath(path, 'root-tail'))
    throw Error('invalid-tail-stage');
  if (!exists(path)) return;
  var root = openDir(path),
    info = fs.fstatSync(root),
    plan = [];
  if (pin && (info.dev !== pin.dev || info.ino !== pin.ino))
    throw Error('cleanup-root-changed');
  // The retired runtime is never executed. Only cache paths derived from
  // sources in its saved inventory may be absent from that inventory.
  var cacheDirectories = Object.create(null),
    cacheFiles = Object.create(null);
  Object.keys(inventory || {}).forEach(function (source) {
    if (!source.endsWith('.py')) return;
    var separator = source.lastIndexOf('/') + 1,
      directory = source.slice(0, separator) + '__pycache__',
      stem = directory + '/' + source.slice(separator, -3) + '.cpython-313';
    cacheDirectories[directory] = true;
    ['', '.opt-1', '.opt-2'].forEach(function (optimization) {
      cacheFiles[stem + optimization + '.pyc'] = true;
    });
  });
  function scan(fd, prefix) {
    fs.readdirSync(at(fd))
      .sort()
      .forEach(function (name) {
        var relative = prefix + name,
          full = at(fd, name),
          info = fs.lstatSync(full);
        if (info.isSymbolicLink()) {
          if (
            path === bootRoot ||
            info.uid !== uid ||
            (!scratch &&
              (!inventory ||
                !Object.prototype.hasOwnProperty.call(inventory, relative)))
          )
            throw Error('unsafe-cleanup-member');
          plan.push({ fd: fd, name: name, info: info, dir: false });
          return;
        }
        owned(info, info.isDirectory());
        if (info.isDirectory()) {
          if (
            inventory &&
            !cacheDirectories[relative] &&
            !Object.keys(inventory).some(function (n) {
              return n.indexOf(relative + '/') === 0;
            })
          )
            throw Error('unknown-runtime-directory');
          if (
            !inventory &&
            !scratch &&
            !prefix &&
            ['root', 'root-updater'].indexOf(name) === -1
          )
            throw Error('unknown-support-directory');
          var child = fs.openSync(
            full,
            C.O_RDONLY | C.O_DIRECTORY | C.O_NOFOLLOW
          );
          opened.push(child);
          if (!identity(info, fs.fstatSync(child)))
            throw Error('cleanup-member-changed');
          scan(child, relative + '/');
          plan.push({ fd: fd, name: name, info: info, dir: true });
        } else {
          if (!inventory && !scratch && !prefix)
            throw Error('unknown-support-member');
          if (inventory) {
            if (
              !Object.prototype.hasOwnProperty.call(inventory, relative) &&
              !cacheFiles[relative]
            )
              throw Error('unknown-runtime-member');
            var file = fs.openSync(
              full,
              C.O_RDONLY | C.O_NOFOLLOW | C.O_NONBLOCK
            );
            try {
              if (!identity(info, fs.fstatSync(file)))
                throw Error('runtime-member-changed');
            } finally {
              // Hold the three possible session files across retirement so
              // an unlinked inode cannot be reused by a replacement.
              if (path === bootRoot && !pin) opened.push(file);
              else fs.closeSync(file);
            }
          }
          plan.push({ fd: fd, name: name, info: info, dir: false });
        }
      });
  }
  scan(root, '');
  plan.forEach(function (item) {
    if (!identity(item.info, fs.lstatSync(at(item.fd, item.name))))
      throw Error('cleanup-member-changed');
  });
  if (path === bootRoot && pin) {
    if (
      plan.length !== pin.items.length ||
      plan.some(function (item, index) {
        var before = pin.items[index];
        return item.name !== before.name || !identity(item.info, before.info);
      })
    )
      throw Error('cleanup-member-changed');
  }
  return { root: root, dev: info.dev, ino: info.ino, items: plan };
}
function retirementParent(path, root) {
  var slash = path.lastIndexOf('/'),
    parent = openDir(path.slice(0, slash), true),
    name = path.slice(slash + 1);
  if (!identity(fs.fstatSync(root), fs.lstatSync(at(parent, name))))
    throw Error('cleanup-root-changed');
  return { fd: parent, name: name };
}
function preflightGate(entry) {
  var start = opened.length;
  try {
    var gate = planRetirement(entry.path, null, entry, true);
    if (gate) retirementParent(entry.path, gate.root);
  } finally {
    while (opened.length > start) fs.closeSync(opened.pop());
  }
}
function retire(path, inventory, pin, removeRoot, scratch) {
  var checked = planRetirement(path, inventory, pin, scratch);
  if (!checked) {
    if (path === bootRoot && pin) throw Error('cleanup-root-changed');
    return;
  }
  // Validate the runtime parent before the first unlink as well as before
  // rmdir. A sticky ancestor does not qualify as a private runtime parent.
  if (path === runtime) retirementParent(path, checked.root);
  checked.items.forEach(function (item) {
    var path = at(item.fd, item.name);
    if (!identity(item.info, fs.lstatSync(path)))
      throw Error('cleanup-member-changed');
    (item.dir ? fs.rmdirSync : fs.unlinkSync)(path);
    fs.fsyncSync(item.fd);
  });
  if (removeRoot) {
    var parent = retirementParent(path, checked.root);
    fs.rmdirSync(at(parent.fd, parent.name));
    fs.fsyncSync(parent.fd);
  }
}
function finalizeFence() {
  var final = record.final_fence || nodeCrypto.randomBytes(16).toString('hex');
  if (!/^[a-f0-9]{32}$/.test(final) || final === record.lease)
    throw Error('unknown-ownership-receipt');
  record.final_fence = final;
  record.final_original_lease = record.lease;
  record.stage = 'private-cleanup';
  record.state = 'recovery_required';
  record.current = false;
  write(directory, 'clean-removal-' + id + '.json', record);
  lease.id = final;
  lease.stage = 'final-fence-pending';
  write(directory, 'operation.json', lease);
  record.stage = 'verified-clean';
  record.state = 'complete';
  record.current = true;
  record.reason = 'removal-verified';
  write(directory, 'clean-removal-' + id + '.json', record);
  lease.stage = 'verified-clean';
  write(directory, 'operation.json', lease);
}
// The saved host goal names whole private scratch directories, not file states.
// Their contents are inert; confinement and ownership, not filenames, gate cleanup.
function retireHostStages() {
  supportDirectories();
  var stages = process.argv[4] === '-' ? [] : process.argv[4].split(',');
  if (
    stages.length > 128 ||
    stages.some(function (stage) {
      return !supportPath(stage, 'root-tail');
    })
  )
    throw Error('invalid-tail-stages');
  stages.forEach(function (stage) {
    retire(stage, null, null, true, true);
  });
}
async function removeInstallerTile() {
  const tile = 'io.github.razdva122.cytvinstaller';
  const prefix = '/media/developer/apps/usr/palm/';
  async function tileAbsent() {
    const inventory = await installedApps();
    if (
      !Array.isArray(inventory) ||
      inventory.some(function (app) {
        return !object(app) || typeof app.id !== 'string';
      })
    )
      throw Error('cleanup-readback-malformed');
    return (
      !inventory.some(function (app) {
        return app.id === tile;
      }) &&
      !exists(prefix + 'applications/' + tile) &&
      !exists(prefix + 'packages/' + tile)
    );
  }
  if (await tileAbsent()) return;
  await rpc('installer-remove', {
    id: tile,
    subscribe: false
  });
  const deadline = Date.now() + 45000;
  while (!(await tileAbsent())) {
    if (Date.now() >= deadline) throw Error('package-absence-unverified');
    await new Promise(function (resolve) {
      setTimeout(resolve, 500);
    });
  }
}
function completion() {
  return {
    operation: id,
    removal: removal,
    state: 'complete',
    stage: 'verified-clean',
    current: true,
    reason: 'removal-verified',
    result: record.result
  };
}
function canRecheckBoot() {
  var cleanup = record && record.runtime_cleanup;
  // An older tail retired the managed runtime before removing the boot marker.
  return (
    !!cleanup &&
    ['private-cleanup', 'package-removal', 'restart-required'].indexOf(
      record.stage
    ) !== -1 &&
    !record.final_fence &&
    record.cleanup_without_restart === true &&
    ((cleanup.boot_retirement_started === false &&
      (Object.keys(cleanup.files || {}).length === 0 || exists(runtime))) ||
      (cleanup.boot_retirement_started === undefined && exists(runtime)))
  );
}
(async function main() {
  try {
    if (!/^[a-f0-9]{32}$/.test(id)) throw Error('invalid-cleanup-selector');
    directory = openDir(state);
    try {
      record = json(directory, 'clean-removal-' + id + '.json');
    } catch (e) {
      if (e.code !== 'ENOENT') throw e;
    }
    if (
      typeof removal !== 'string' ||
      !/^[a-f0-9]{32}$/.test(removal) ||
      (record && record.removal !== removal)
    )
      throw Error('different-removal-intent');
    if (mode === 'inspect') {
      var runtimeCleanup = record && record.runtime_cleanup;
      // The coordinator already completed the package checks under lock.
      // Running it again would create a new boot marker on each reconnect.
      // A missing marker authorizes only the ordinary locked tail readback.
      var waiting =
        runtimeCleanup &&
        runtimeCleanup.wait_for_volatile_boot === true &&
        record.stage === 'private-cleanup' &&
        !record.final_fence;
      process.stdout.write(
        JSON.stringify({
          operation: id,
          removal: removal,
          state: waiting
            ? exists(bootRoot)
              ? 'restart-required'
              : 'tail-ready'
            : canRecheckBoot()
              ? 'coordinator-ready'
              : runtimeCleanup
                ? 'tail-ready'
                : 'not-ready'
        })
      );
    } else if (mode === 'stock-proof' || mode === 'capture-stock-proof') {
      // Read-only helper for the coordinator while it owns the original mutex.
      // It grants no deletion/lease authority and cannot turn an install into success.
      var capture = mode === 'capture-stock-proof';
      if (
        !record ||
        record.schema !== 1 ||
        record.operation !== id ||
        record.protocol !== 'clean-removal-v1' ||
        (capture
          ? record.stage !== 'original-writers-fenced' || record.routes != null
          : !object(record.routes) || record.routes.mode !== 'stock-compositor')
      )
        throw Error('original-removal-required');
      process.stdout.write(
        JSON.stringify({ routes: await compositorStock(capture) })
      );
    } else {
      var lock = Number(process.argv[5]);
      if (!Number.isInteger(lock) || lock < 3)
        throw Error('original-lock-required');
      var info = fs.fstatSync(lock);
      owned(info, false);
      if (!identity(info, fs.lstatSync(at(directory, 'ownership.lock'))))
        throw Error('original-lock-changed');
      if (exists('/var/lib/clean-your-tv-python'))
        inheritedLock(
          process.argv[6],
          '/var/lib/clean-your-tv-python/.install.lock'
        );
      else if (Number(process.argv[6]) !== -1 && Number(process.argv[6]) !== 4)
        throw Error('unexpected-promotion-lock');
      inheritedLock(process.argv[7], at(directory, 'worker.lock'));
      lease = json(directory, 'operation.json');
      var predecessor =
        lease.owner === 'clean-removal' &&
        lease.journal === 'product-' + id + '.json';
      if (
        mode === 'verify' &&
        lease.owner === 'no-root' &&
        /^no-root-[a-f0-9]{32}\.json$/.test(lease.journal) &&
        lease.stage === 'reserved'
      ) {
        var successor = json(directory, lease.journal);
        predecessor =
          successor &&
          successor.schema === 1 &&
          successor.protocol === 'no-root-root-handoff-v1' &&
          successor.lease === lease.id &&
          successor.predecessor &&
          successor.predecessor.operation === id &&
          successor.predecessor.removal === removal &&
          successor.predecessor.lease ===
            (record.final_fence || record.lease) &&
          successor.predecessor.lease !== lease.id;
      }
      if (
        !lease ||
        Object.keys(lease).sort().join(',') !==
          'id,journal,owner,schema,stage,terminal' ||
        lease.schema !== 1 ||
        typeof lease.id !== 'string' ||
        !/^[a-f0-9]{32}$/.test(lease.id) ||
        (['private-cleanup', 'verified-clean', 'final-fence-pending'].indexOf(
          lease.stage
        ) === -1 &&
          !(mode === 'verify' && predecessor && lease.stage === 'reserved')) ||
        lease.terminal !== false
      )
        throw Error('unknown-ownership-receipt');
      if (
        !record ||
        record.schema !== 1 ||
        record.protocol !== 'clean-removal-v1' ||
        record.operation !== id ||
        (record.final_fence &&
          (record.final_original_lease !== record.lease ||
            !/^[a-f0-9]{32}$/.test(record.final_fence) ||
            record.final_fence === record.lease)) ||
        (record.lease !== lease.id &&
          record.final_fence !== lease.id &&
          !(mode === 'verify' && predecessor && lease.owner === 'no-root')) ||
        typeof record.removal !== 'string' ||
        !/^[a-f0-9]{32}$/.test(record.removal) ||
        !predecessor ||
        ['private-cleanup', 'verified-clean'].indexOf(record.stage) === -1 ||
        record.state !==
          (record.stage === 'verified-clean'
            ? 'complete'
            : 'recovery_required') ||
        !Array.isArray(record.done) ||
        [
          'original-writers-fenced',
          'controls-restored',
          'package-removal',
          'private-cleanup'
        ].some(function (stage) {
          return record.done.indexOf(stage) === -1;
        }) ||
        !record.result ||
        record.result.removed !== true ||
        record.result.applications_services_startup_removed !== true ||
        typeof record.result.private_cleanup_verified !== 'boolean'
      )
        throw Error('original-removal-required');
      packageReceipts();
      if (
        mode === 'verify' ||
        mode === 'remove-installer' ||
        mode === 'finalize' ||
        record.final_fence === lease.id ||
        record.stage === 'verified-clean'
      ) {
        var pendingFinal =
          mode === 'finish' &&
          record.final_fence === lease.id &&
          lease.stage === 'final-fence-pending';
        if (
          (!pendingFinal &&
            lease.stage !== 'verified-clean' &&
            lease.owner !== 'no-root') ||
          (!pendingFinal && record.stage !== 'verified-clean') ||
          (!pendingFinal && record.current !== true) ||
          record.result.private_cleanup_verified !== true ||
          record.result.verified_clean !== true ||
          !record.runtime_cleanup ||
          Object.keys(record.runtime_cleanup.files || {}).length ||
          exists(runtime)
        )
          throw Error('original-removal-required');
        // Admission is a current readback, never another cleanup attempt.
        // Keep all original lock inodes and receipts untouched.
        retireHostStages();
        await absent();
        if (mode === 'remove-installer') await removeInstallerTile();
        if (
          pendingFinal ||
          ((mode === 'finalize' || mode === 'finish') && !record.final_fence)
        )
          finalizeFence();
        process.stdout.write(
          JSON.stringify(
            mode === 'finish'
              ? completion()
              : {
                  operation: id,
                  removal: removal,
                  lease: record.final_fence || record.lease,
                  state: 'verified-clean'
                }
          )
        );
      } else {
        var cleanup = record.runtime_cleanup;
        if (
          !cleanup ||
          cleanup.root !== runtime ||
          !cleanup.files ||
          typeof cleanup.files !== 'object' ||
          Array.isArray(cleanup.files)
        )
          throw Error('runtime-cleanup-proof-required');
        Object.keys(cleanup.files).forEach(function (name) {
          if (
            !/^(?:[a-zA-Z0-9_.+-]+\/)*[a-zA-Z0-9_.+-]+$/.test(name) ||
            name.split('/').some(function (p) {
              return p === '.' || p === '..';
            }) ||
            !/^[a-f0-9]{64}$/.test(cleanup.files[name])
          )
            throw Error('invalid-runtime-inventory');
        });
        if (
          cleanup.promotion_required === true &&
          !exists('/var/lib/clean-your-tv-python/.install.lock')
        )
          throw Error('original-promotion-lock-missing');
        var gates = record.tail_stages || [];
        if (!Array.isArray(gates)) throw Error('invalid-tail-stages');
        (process.argv[4] === '-' ? [] : process.argv[4].split(',')).forEach(
          function (path) {
            if (!supportPath(path, 'root-tail'))
              throw Error('invalid-tail-stage');
            if (
              !exists(path) ||
              gates.some(function (entry) {
                return entry.path === path;
              })
            )
              return;
            var fd = openDir(path),
              info = fs.fstatSync(fd);
            gates.push({ path: path, dev: info.dev, ino: info.ino });
          }
        );
        record.tail_stages = gates;
        write(directory, 'clean-removal-' + id + '.json', record);
        // The parent is allowed to wait for its own child tail with the same flock.
        // Other users of this private runtime prevent retirement.
        requireIdle();
        // Refuse known blockers before losing the coordinator or recording
        // boot retirement. Keep the original session pinned, then recheck
        // each tree at retirement. A new session must fail final readback.
        var bootFiles = {
          'session.lock': true,
          'session.json': true,
          'normal.json': true
        };
        var boot = planRetirement(bootRoot, bootFiles, null, false);
        if (boot) retirementParent(bootRoot, boot.root);
        gates.forEach(preflightGate);
        (record.support_stages || []).forEach(function (stage) {
          if (!supportPath(stage.path, 'product'))
            throw Error('invalid-support-stage');
          retire(
            stage.path,
            null,
            stage,
            stage.path.indexOf(privateTemp + '/') === 0
          );
        });
        if (
          record.cleanup_without_restart === true &&
          cleanup.boot_retirement_started !== true
        ) {
          cleanup.boot_retirement_started = true;
          write(directory, 'clean-removal-' + id + '.json', record);
        }
        retire(runtime, cleanup.files, null, true);
        if (boot) retire(bootRoot, bootFiles, boot, true);
        gates.forEach(function (entry) {
          retire(entry.path, null, entry, true, true);
        });
        await absent();
        record.result.private_cleanup_verified = true;
        record.result.verified_clean = true;
        cleanup.files = {};
        delete cleanup.parent_pid;
        finalizeFence();
        process.stdout.write(JSON.stringify(completion()));
      }
    }
  } catch (error) {
    if (mode === 'inspect' && error.code === 'ENOENT')
      process.stdout.write(
        JSON.stringify({ operation: id, removal: removal, state: 'not-ready' })
      );
    else {
      var known =
        'boot-session-remains cleanup-member-changed cleanup-readback-malformed cleanup-readback-unavailable cleanup-root-changed different-removal-intent incomplete-removal-receipts invalid-cleanup-selector invalid-runtime-inventory invalid-support-stage invalid-tail-stage invalid-tail-stages no-root-private-cleanup-required no-root-private-readback-unavailable original-lock-changed original-lock-required original-promotion-lock-missing original-removal-required oversized-cleanup-record owned-activity-remains owned-input-remains owned-private-registration-remains owned-process-still-used owned-registration-remains owned-route-remains package-absence-unverified package-remains private-member-remains restart-required route-changed runtime-cleanup-proof-required runtime-member-changed startup-remains unexpected-promotion-lock unknown-ownership-receipt unknown-runtime-directory unknown-runtime-member unknown-support-directory unknown-support-member unknown-tail-stage unsafe-cleanup-directory unsafe-cleanup-member'.split(
          ' '
        );
      var diagnostic =
        known.indexOf(error.message) !== -1
          ? error.message
          : 'cleanup-guard-failed';
      if (mode === 'inspect' && diagnostic === 'cleanup-guard-failed') {
        if (error instanceof SyntaxError)
          diagnostic = 'malformed-cleanup-record';
        else if (error.code === 'EACCES' || error.code === 'EPERM')
          diagnostic = 'cleanup-read-permission-denied';
        else if (error.code === 'ELOOP' || error.code === 'ENOTDIR')
          diagnostic = 'unsafe-cleanup-path';
      }
      process.stderr.write('CYTV_CLEAN_TAIL: ' + diagnostic + '\n');
      var failure = {
        operation: id,
        removal: removal,
        state: 'recovery_required',
        stage: 'private-cleanup',
        current: false,
        reason: 'private-cleanup-incomplete',
        cleanup_error: diagnostic
      };
      if (diagnostic === 'cleanup-readback-unavailable')
        failure.cleanup_readback = error.cleanup_readback;
      if (diagnostic === 'route-changed' && error.home_conflict_paths)
        failure.home_conflict_paths = error.home_conflict_paths;
      if (diagnostic === 'owned-process-still-used') {
        failure.process_guard = error.process_guard;
        failure.restart_required = mode === 'finish' && canRecheckBoot();
      }
      process.stdout.write(JSON.stringify(failure));
      process.exitCode = 1;
    }
  } finally {
    opened.reverse().forEach(function (fd) {
      try {
        fs.closeSync(fd);
      } catch (e) {}
    });
  }
})();
