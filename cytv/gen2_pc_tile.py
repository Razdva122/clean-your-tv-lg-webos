"""Retire the archived gen2 light entry under its original cleanup fence."""
import json

from . import package


HANDLER = r'''
  if (input.command === 'gen2-source-tile') {
    var migration = input.request;
    if (!object(migration) || binding || original.operation !== migration.operation ||
        original.removal !== migration.operation || record.final_fence !== lease.id ||
        record.final_original_lease !== migration.lease || record.lease !== migration.lease ||
        !object(record.original) || !object(record.original.lease) ||
        record.original.lease.id !== migration.lease ||
        record.original.lease.owner !== 'system-bootstrap' ||
        record.original.lease.journal !== 'bootstrap.json' ||
        record.original.lease.terminal !== true || record.original.lease.stage !== 'complete' ||
        ['check', 'remove', 'terminal'].indexOf(migration.action) === -1) fail();
    verify();
    // The desktop migration supports exactly the archived No-root light tile.
    // Its package and application directories have no writable state.
    var tile = 'io.github.razdva122.cytvinstaller';
    var journal = 'gen2-tile-' + original.operation + '.json';
    var claim = {operation: original.operation, lease: migration.lease, fence: original.lease, app: tile};
    var previous = null;
    try { previous = read(dir, journal); }
    catch (error) { if (error.code !== 'ENOENT') throw error; }
    if (migration.action === 'terminal' || (migration.action === 'remove' && previous !== null)) {
      if (!object(previous) || previous.state !== 'terminal' || canonical(previous.claim) !== canonical(claim)) fail();
      process.stdout.write(JSON.stringify(original));
      return;
    }
    if (previous !== null) fail();
    var sdk = '/media/developer/apps', files = Object.create(null), count = 0;
    function collect(relative, depth) {
      if (depth > 12 || ++count > 128) fail();
      var path = sdk + '/' + relative, info = fs.lstatSync(path);
      if (info.isDirectory()) {
        fs.readdirSync(path).forEach(function (name) { collect(relative + '/' + name, depth + 1); });
      } else {
        if (!info.isFile() || info.nlink !== 1 || info.size > 16 * 1024 * 1024) fail();
        var descriptor = fs.openSync(path, C.O_RDONLY | C.O_NOFOLLOW | C.O_NONBLOCK);
        try {
          if (!same(info, fs.fstatSync(descriptor))) fail();
          files[relative] = sha(bytes(descriptor, info.size));
        } finally { fs.closeSync(descriptor); }
      }
      if (!same(info, fs.lstatSync(path))) fail();
    }
    try {
      fs.lstatSync(sdk + '/usr/palm/services/' + tile + '.service');
      fail();
    } catch (error) { if (error.code !== 'ENOENT') throw error; }
    ['applications', 'packages'].forEach(function (kind) {
      var base = 'usr/palm/' + kind;
      for (var parent = sdk + '/' + base; parent !== '/'; parent = require('path').dirname(parent)) {
        if (!fs.lstatSync(parent).isDirectory()) fail();
      }
      collect(base + '/' + tile, 0);
    });
    if (sha(canonical(files)) !== 'ORIGINAL_TILE_SHA') fail();
    if (migration.action === 'check') {
      process.stdout.write(JSON.stringify(original));
      return;
    }
    write(dir, journal, {claim: claim, state: 'submitted'});
    // Keep stdin and both native locks open until the terminal reply is durable.
    var sender = cp.spawn('/usr/bin/luna-send', [
      '-i', 'luna://com.webos.appInstallService/dev/remove', JSON.stringify({id: tile, subscribe: true})
    ], {stdio: ['pipe', 'pipe', 'ignore']});
    var ended = false, total = 0, buffer = '';
    function finish(success) {
      if (ended) return;
      ended = true;
      clearTimeout(deadline);
      try {
        if (!success) fail();
        write(dir, journal, {claim: claim, state: 'terminal'});
        process.stdout.write(JSON.stringify(original));
      } catch (error) { process.exitCode = 1; }
      sender.stdin.end();
      sender.kill();
    }
    function event(line) {
      var value = JSON.parse(line), detail = value.details || {};
      if (!object(value) || !object(detail) || value.returnValue === false ||
          'errorCode' in value || 'errorCode' in detail) fail();
      if (('id' in value && value.id !== tile) || ('id' in detail && detail.id !== tile)) fail();
      var state = String(detail.state || '').toLowerCase();
      if (/fail|error/.test(state)) fail();
      if (state === 'removed' || state === 'success') finish(true);
    }
    var deadline = setTimeout(function () { finish(false); }, 120000);
    sender.stdout.setEncoding('utf8');
    sender.stdout.on('data', function (chunk) {
      if (ended) return;
      try {
        total += Buffer.byteLength(chunk);
        if (total > 1048576) fail();
        buffer += chunk;
        while (!ended && buffer.trim()) {
          buffer = buffer.trimLeft();
          if (buffer[0] !== '{') fail();
          var quoted = false, escape = false, depth = 0, index = 0;
          for (; index < buffer.length; index++) {
            var c = buffer[index];
            if (quoted) {
              if (escape) escape = false;
              else if (c === '\\') escape = true;
              else if (c === '"') quoted = false;
            } else if (c === '"') quoted = true;
            else if (c === '{' || c === '[') depth++;
            else if ((c === '}' || c === ']') && --depth === 0) break;
          }
          if (index > 65536) fail();
          if (index === buffer.length) break;
          event(buffer.slice(0, index + 1));
          buffer = buffer.slice(index + 1);
        }
      } catch (error) { finish(false); }
    });
    sender.stdin.on('error', function () { finish(false); });
    sender.on('error', function () { finish(false); });
    sender.on('close', function () { finish(false); });
    return;
  }
'''


def removal_program(program):
    from .gen2_pc_device import ORIGINAL_TREES
    return program.replace('/* Archived gen2 tile removal */', HANDLER.replace('ORIGINAL_TILE_SHA', ORIGINAL_TREES[package.TILE_APP]))


def tile_action(installer, operation, lease, action):
    from . import root_no_root_handoff as handoff
    from .gen2_pc_device import refuse
    request = dict(operation=operation, lease=lease, action=action)
    raw = handoff.call(installer.remote, handoff.support(installer), 'gen2-source-tile', request=request)
    stamp = handoff.validate(json.loads(raw))
    if stamp['operation'] != operation or stamp['removal'] != operation:
        refuse()


def finish_original_tile(installer, operation, lease):
    from .gen2_pc_device import refuse
    pending = installer.store.pending(installer.profile)
    status = pending.get('tile_removal')
    if (pending.get('gen2_original_lease') != lease or pending.get('removal_operation') != operation
            or status not in (None, 'submitted', 'terminal')):
        refuse()
    if status is None:
        tile_action(installer, operation, lease, 'check')
        installer.store.checkpoint(installer.profile, tile_removal='submitted')
    if status != 'terminal':
        # The device lock and durable claim distinguish a lost host intent
        # before dispatch from a vendor request with an unknown result.
        tile_action(installer, operation, lease, 'remove')
    tile_action(installer, operation, lease, 'terminal')
    tile = package.TILE_APP
    if any(row['id'] == tile for row in installer.installed_apps()):
        refuse()
    installer.verify_absent(tile)
    if status != 'terminal':
        installer.store.checkpoint(installer.profile, tile_removal='terminal')
