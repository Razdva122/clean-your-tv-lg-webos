// Standalone stdin probe for Diagnostics → Run SSH command. Keep Node 0.10 syntax.
(function () {
  'use strict';
  var fs = require('fs');
  var flags = require('constants');
  var id = 'click.cytv.helper';
  var root = '/media/developer/apps/usr/palm/applications/' + id;
  var state = root + '/state';

  function check(ok) {
    if (!ok) throw Error();
  }

  // Never wait on a FIFO or follow a replaced PID marker. Proc files report size zero.
  function read(path, limit) {
    var fd = fs.openSync(
      path,
      flags.O_RDONLY | flags.O_NONBLOCK | flags.O_NOFOLLOW
    );
    try {
      check(fs.fstatSync(fd).isFile());
      var bytes = Buffer.alloc
        ? Buffer.alloc(limit + 1)
        : new Buffer(limit + 1);
      var used = 0;
      while (used <= limit) {
        var n = fs.readSync(fd, bytes, used, bytes.length - used, null);
        if (!n) return bytes.toString('utf8', 0, used);
        used += n;
      }
      throw Error();
    } finally {
      fs.closeSync(fd);
    }
  }

  function controller() {
    check(
      fs.lstatSync(root).isDirectory() && fs.lstatSync(state).isDirectory()
    );
    var pid;
    try {
      pid = read(state + '/controller.pid', 128).trim();
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
      check(fs.lstatSync(state).isDirectory());
      return null;
    }
    check(/^[1-9][0-9]{0,8}$/.test(pid));
    return pid;
  }

  function counter(value) {
    check(/^[0-9]+$/.test(value) && Number(value) <= 9007199254740991);
    return Number(value);
  }

  function stat(pid) {
    var line = read('/proc/' + pid + '/stat', 4096);
    // comm can contain spaces and closing parentheses. Field 3 is the state.
    var end = line.lastIndexOf(') ');
    check(line.indexOf(pid + ' (') === 0 && end > 0);
    var fields = line
      .slice(end + 2)
      .trim()
      .split(/\s+/);
    check(/^[A-Za-z]$/.test(fields[0]) && !/^[ZXx]$/.test(fields[0]));
    return {
      start: counter(fields[19]),
      userTicks: counter(fields[11]),
      kernelTicks: counter(fields[12])
    };
  }

  function snapshot(pid, start) {
    var result = stat(pid);
    result.time = start ? process.hrtime(start) : process.hrtime();
    var base = '/proc/' + pid + '/';
    var args = read(base + 'cmdline', 4096).split('\0');
    check(
      args[0] === id ||
        (/(^|\/)node(js)?$/.test(args[0]) && args[1] === root + '/native.js')
    );
    var status = read(base + 'status', 16384);
    function switches(key) {
      var match = status.match(
        new RegExp('^' + key + '_ctxt_switches:[ \\t]*([0-9]+)$', 'm')
      );
      check(match);
      return counter(match[1]);
    }
    result.voluntary = switches('voluntary');
    result.involuntary = switches('nonvoluntary');
    if (controller() !== pid || stat(pid).start !== result.start) return null;
    return result;
  }

  function report(status) {
    console.log(JSON.stringify({ status: status }));
  }

  try {
    var pid = controller();
    if (!pid) return report('stopped');
    var first = snapshot(pid);
    if (!first) return report('changed');
    setTimeout(function () {
      try {
        if (controller() !== pid) return report('changed');
        var last = snapshot(pid, first.time);
        if (!last || first.start !== last.start) return report('changed');
        var elapsed = last.time;
        var ms = Math.round(elapsed[0] * 1000 + elapsed[1] / 1e6);
        check(ms > 0);
        var result = { status: 'sampled', elapsedMs: ms };
        ['userTicks', 'kernelTicks', 'voluntary', 'involuntary'].forEach(
          function (key) {
            check(last[key] >= first[key]);
            result[key] = last[key] - first[key];
          }
        );
        console.log(JSON.stringify(result));
      } catch (_) {
        report('unavailable');
      }
    }, 15000);
  } catch (_) {
    report('unavailable');
  }
})();
