'use strict';
// Host-bundled restart evidence. Never require an installed TV copy.
var fs = require('fs'),
  path = require('path'),
  c = require('constants');
var UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
function fail(reason) {
  throw Error(reason || 'unsafe-path');
}
function same(a, b) {
  return a.dev === b.dev && a.ino === b.ino;
}
function exists(name) {
  try {
    return fs.lstatSync(name);
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    throw error;
  }
}
function readKernel() {
  var kernel = fs
    .readFileSync('/proc/sys/kernel/random/boot_id', 'utf8')
    .trim();
  if (!UUID.test(kernel)) fail('invalid-boot-identity');
  return kernel;
}
function readUptime() {
  // Time namespaces can change /proc/uptime independently of a reboot.
  try {
    var offsets = fs.readFileSync('/proc/self/timens_offsets', 'utf8');
    if (!/^boottime[ \t]+0[ \t]+0[ \t]*$/m.test(offsets)) return null;
  } catch (error) {
    // Older kernels do not expose time namespaces.
    if (error.code !== 'ENOENT') return null;
  }
  try {
    var value = fs.readFileSync('/proc/uptime', 'utf8').trim();
    var match = /^([0-9]{1,12})\.([0-9]{2})[ \t]+[0-9]+\.[0-9]{2}$/.exec(value);
    return match ? Number(match[1] + match[2]) : null;
  } catch (error) {
    return null;
  }
}
function uptimeProof(proof, uptime) {
  return {
    schema: 3,
    kind: 'kernel-uptime',
    goal: proof.goal,
    kernel: proof.kernel,
    uptime_cs: uptime
  };
}
function ancestry(name, uid) {
  for (;;) {
    var s = fs.lstatSync(name);
    if (
      !s.isDirectory() ||
      s.isSymbolicLink() ||
      [0, uid, 5999].indexOf(s.uid) < 0 ||
      (s.mode & 2 && !(s.uid === 0 && s.mode & 512))
    )
      fail();
    if (path.dirname(name) === name) return;
    name = path.dirname(name);
  }
}
function at(name, expected, fn) {
  var before = fs.lstatSync(name),
    fd = fs.openSync(name, c.O_RDONLY | c.O_DIRECTORY | c.O_NOFOLLOW);
  var prior = process.cwd(),
    priorStat = fs.statSync('.');
  try {
    if (
      !before.isDirectory() ||
      !same(before, fs.fstatSync(fd)) ||
      !same(before, expected)
    )
      fail();
    process.chdir(name);
    if (!same(before, fs.statSync('.'))) fail();
    return fn(fd);
  } finally {
    fs.closeSync(fd);
    process.chdir(prior);
    if (!same(priorStat, fs.statSync('.'))) fail();
  }
}
function validProof(proof, goal, schema) {
  var markerless = schema !== 1;
  var withUptime = schema === 3;
  var keys = withUptime
    ? 'goal,kernel,kind,schema,uptime_cs'
    : markerless
      ? 'goal,kernel,kind,schema'
      : 'dev,goal,ino,kernel,schema';
  if (
    !proof ||
    Object.keys(proof).sort().join(',') !== keys ||
    proof.schema !== schema ||
    proof.goal !== goal ||
    typeof proof.kernel !== 'string' ||
    !UUID.test(proof.kernel)
  )
    fail();
  if (markerless) {
    if (withUptime) {
      if (
        proof.kind !== 'kernel-uptime' ||
        typeof proof.uptime_cs !== 'number' ||
        proof.uptime_cs < 0 ||
        proof.uptime_cs > 99999999999999 ||
        Math.floor(proof.uptime_cs) !== proof.uptime_cs
      )
        fail();
    } else if (proof.kind !== 'kernel-only') fail();
  } else if (
    [proof.dev, proof.ino].some(function (n) {
      return (
        typeof n !== 'number' ||
        n < 0 ||
        n > 9007199254740991 ||
        Math.floor(n) !== n
      );
    })
  )
    fail();
}
function run(input, context) {
  context = context || function () {};
  var uid = process.getuid(),
    kernel = readKernel(),
    bootRoot = '/tmp';
  var reply = { boot_id: kernel },
    proof = input.proof;
  context('boot-root');
  var parent = fs.lstatSync(bootRoot);
  context('boot-root', parent);
  if (
    !parent.isDirectory() ||
    parent.uid !== 0 ||
    typeof input.removal !== 'string' ||
    !/^[a-f0-9]{32}$/.test(input.removal) ||
    ['boot-create', 'boot-probe', 'boot-retire', 'boot-release'].indexOf(
      input.action
    ) < 0
  )
    fail();
  // An inaccessible schema-1 marker cannot be replaced with a markerless proof.
  var markerless = proof && (proof.schema === 2 || proof.schema === 3);
  var markerUnavailable =
    input.connection === 'root-ssh'
      ? uid === 0 && (parent.mode & 4095) === 511
      : (parent.mode & 4095) === 73;
  var useUptime =
    input.allow_uptime === true && !input.connection && markerUnavailable;
  var uptime;
  if (input.action === 'boot-create' && !proof && markerUnavailable) {
    reply.boot_proof = {
      schema: 2,
      kind: 'kernel-only',
      goal: input.removal,
      kernel: kernel
    };
    if (useUptime && (uptime = readUptime()) !== null)
      reply.boot_proof = uptimeProof(reply.boot_proof, uptime);
    return reply;
  }
  if (markerless) {
    context('boot-proof', parent);
    validProof(proof, input.removal, proof.schema);
    if (
      (input.connection === 'root-ssh' && (uid !== 0 || proof.schema === 3)) ||
      input.action === 'boot-create'
    )
      fail();
    reply.boot_restarted = proof.kernel !== kernel;
    if (
      input.action === 'boot-probe' &&
      !reply.boot_restarted &&
      useUptime &&
      (uptime = readUptime()) !== null
    ) {
      if (proof.schema === 2) reply.boot_proof = uptimeProof(proof, uptime);
      else if (uptime < proof.uptime_cs) reply.uptime_reset = true;
    }
    if (input.action === 'boot-retire' && !reply.boot_restarted)
      fail('kernel-boot-unchanged');
    return reply;
  }
  var marker = 'cytv-removal-' + input.removal + '.boot';
  if (
    input.connection === 'root-ssh' &&
    markerUnavailable &&
    proof &&
    input.action !== 'boot-create'
  ) {
    // Older firmware can recreate /tmp without the sticky bit on boot.
    // Keep both pieces of evidence when the original marker is now absent.
    // Never open or remove a marker in this directory.
    context('boot-proof', parent);
    validProof(proof, input.removal, false);
    at(bootRoot, parent, function () {
      context('boot-read', parent);
      if (exists(marker)) fail();
    });
    reply.boot_restarted = proof.kernel !== kernel;
    if (input.action === 'boot-retire' && !reply.boot_restarted)
      fail('kernel-boot-unchanged');
    return reply;
  }
  ancestry(bootRoot, uid);
  if ((parent.mode & 4095) !== 1023) fail();
  var prefix = 'cytv-removal-v1:' + input.removal + ':';
  function markerStat(s) {
    if (
      !s.isFile() ||
      s.isSymbolicLink() ||
      s.uid !== uid ||
      (s.mode & 4095) !== 384 ||
      s.nlink !== 1 ||
      s.size !== prefix.length + 37
    )
      fail();
  }
  function markerRead(expected) {
    context('boot-read', parent);
    var s = exists(marker);
    if (!s) return null;
    markerStat(s);
    var fd = fs.openSync(marker, c.O_RDONLY | c.O_NOFOLLOW | c.O_NONBLOCK),
      b = new Buffer(s.size),
      offset = 0;
    try {
      var opened = fs.fstatSync(fd);
      markerStat(opened);
      if (!same(s, opened)) fail();
      while (offset < b.length) {
        var n = fs.readSync(fd, b, offset, b.length - offset, offset);
        if (n <= 0) fail();
        offset += n;
      }
      var after = fs.lstatSync(marker);
      markerStat(after);
      if (!same(s, after)) fail();
    } finally {
      fs.closeSync(fd);
    }
    var text = b.toString(),
      value = text.slice(prefix.length, -1);
    if (text !== prefix + value + '\n' || !UUID.test(value)) fail();
    if (expected && (!same(s, expected) || value !== expected.kernel)) fail();
    return { stat: s, kernel: value };
  }
  at(bootRoot, parent, function (directory) {
    function remove(item) {
      if (!same(item.stat, fs.lstatSync(marker))) fail();
      fs.unlinkSync(marker);
      fs.fsyncSync(directory);
    }
    context('boot-proof', parent);
    if (input.action !== 'boot-create') validProof(proof, input.removal, 1);
    var item = markerRead(input.action === 'boot-create' ? null : proof);
    if (input.action === 'boot-create') {
      context('boot-create', parent);
      if (item && item.kernel !== kernel) {
        remove(item);
        item = null;
      }
      if (!item) {
        var out = fs.openSync(
            marker,
            c.O_WRONLY | c.O_CREAT | c.O_EXCL | c.O_NOFOLLOW,
            384
          ),
          bytes = new Buffer(prefix + kernel + '\n');
        try {
          var offset = 0;
          while (offset < bytes.length) {
            var n = fs.writeSync(
              out,
              bytes,
              offset,
              bytes.length - offset,
              offset
            );
            if (n <= 0) fail();
            offset += n;
          }
          fs.fsyncSync(out);
        } finally {
          fs.closeSync(out);
        }
        fs.fsyncSync(directory);
        item = markerRead(null);
      }
      reply.boot_proof = {
        schema: 1,
        goal: input.removal,
        kernel: item.kernel,
        dev: item.stat.dev,
        ino: item.stat.ino
      };
    } else {
      context(input.action, parent);
      reply.boot_restarted = !item || proof.kernel !== kernel;
      if (input.action === 'boot-retire') {
        if (!reply.boot_restarted) fail();
        if (item) remove(item);
      }
      if (input.action === 'boot-release' && item) remove(item);
    }
  });
  return reply;
}
exports.readKernel = readKernel;
exports.run = run;
