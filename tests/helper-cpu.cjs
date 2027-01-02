'use strict';
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const probe = fs.readFileSync('scripts/helper-cpu.js', 'utf8');

// Run the actual stdin program with only a synthetic filesystem and clock.
function replay(source) {
  var assert = require('assert');
  var vm = require('vm');
  var home = '/media/developer/apps/usr/palm/applications/click.cytv.helper';
  var state = home + '/state';
  var marker = state + '/controller.pid';
  var base = '/proc/123/';
  var files, output, timers;
  function stat(user, kernel, start) {
    return (
      '123 (private ) name) S 4 5 6 7 8 9 10 11 12 13 ' +
      user +
      ' ' +
      kernel +
      ' 16 17 18 19 20 21 ' +
      start +
      ' 23\n'
    );
  }
  function status(vol, invol) {
    return (
      'Name:\tprivate\nnonvoluntary_ctxt_switches:\t' +
      invol +
      '\nvoluntary_ctxt_switches:\t' +
      vol +
      '\n'
    );
  }
  function initial() {
    files = {};
    files[marker] = '123\n';
    files[base + 'cmdline'] = 'click.cytv.helper\0private\0';
    files[base + 'stat'] = stat(20, 3, 500);
    files[base + 'status'] = status(100, 200);
  }
  var fake = {
    lstatSync: function (path) {
      return {
        isDirectory: function () {
          return path === home || path === state;
        }
      };
    },
    openSync: function (path, flags) {
      var c = require('constants');
      assert.strictEqual(flags, c.O_RDONLY | c.O_NOFOLLOW | c.O_NONBLOCK);
      if (!(path in files)) throw { code: 'ENOENT' };
      return { data: files[path], offset: 0 };
    },
    fstatSync: function () {
      return {
        isFile: function () {
          return true;
        }
      };
    },
    readSync: function (fd, buf, offset, length) {
      var n = buf.write(
        fd.data.slice(fd.offset, fd.offset + 7),
        offset,
        Math.min(length, 7),
        'utf8'
      );
      fd.offset += n;
      return n;
    },
    closeSync: function () {}
  };
  function run(expected, before, after) {
    initial();
    if (before) before();
    output = [];
    timers = [];
    vm.runInNewContext(source, {
      require: function (name) {
        return name === 'fs'
          ? fake
          : name === 'constants'
            ? require(name)
            : null;
      },
      Buffer: Buffer,
      process: {
        hrtime: function (t) {
          assert.strictEqual(arguments.length, t ? 1 : 0);
          return t ? [15, 17000000] : [1, 0];
        }
      },
      console: {
        log: function (line) {
          output.push(line);
        }
      },
      setTimeout: function (fn, ms) {
        timers.push(ms);
        if (after) after();
        fn();
      }
    });
    assert.deepEqual(timers, after ? [15000] : []);
    assert.deepEqual(output, [
      JSON.stringify(
        typeof expected === 'string' ? { status: expected } : expected
      )
    ]);
  }
  run(
    {
      status: 'sampled',
      elapsedMs: 15017,
      userTicks: 21,
      kernelTicks: 1,
      voluntary: 12,
      involuntary: 34
    },
    null,
    function () {
      files[base + 'stat'] = stat(41, 4, 500);
      files[base + 'status'] = status(112, 234);
    }
  );
  run(
    {
      status: 'sampled',
      elapsedMs: 15017,
      userTicks: 0,
      kernelTicks: 0,
      voluntary: 0,
      involuntary: 0
    },
    function () {
      files[base + 'cmdline'] =
        '/usr/bin/node\0' + home + '/native.js\0--home-off\0';
    },
    function () {}
  );
  run('stopped', function () {
    delete files[marker];
  });
  run('changed', null, function () {
    files[marker] = '456';
  });
  run('changed', null, function () {
    delete files[marker];
  });
  run('changed', null, function () {
    files[base + 'stat'] = stat(30, 4, 501);
  });
  run('unavailable', function () {
    files[marker] = '../123';
  });
  run('unavailable', function () {
    files[base + 'cmdline'] = 'node\0other\0' + home + '/native.js\0';
  });
  run('unavailable', function () {
    delete files[base + 'stat'];
  });
  run('unavailable', function () {
    files[base + 'stat'] = stat('bad', 0, 500);
  });
  run('unavailable', null, function () {
    files[base + 'status'] = 'nonvoluntary_ctxt_switches: 120\n';
  });
  run('unavailable', null, function () {
    files[base + 'status'] = status(99, 205);
  });
  run('unavailable', null, function () {
    delete files[base + 'cmdline'];
  });
  run('unavailable', null, function () {
    files[base + 'stat'] = stat(1, 5, 500);
  });
  console.log('Helper CPU replay passed on ' + process.version);
}

for (const runtime of [
  process.execPath,
  process.env.NODE010,
  process.env.NODE01025,
  process.env.NODE012
].filter(Boolean)) {
  execFileSync(runtime, [], {
    input: '(' + replay.toString() + ')(' + JSON.stringify(probe) + ');',
    stdio: ['pipe', 'inherit', 'inherit'],
    timeout: 10000
  });
}
