"""Read the current compositor mode for a Developer Mode Home and Overlay."""

# webOS supplies Node and libwayland, but no wayland-info utility. Use only
# wl_display.get_registry/sync and wl_registry.bind(wl_output v2). No surface,
# input, screenshot or persistent object. See docs/development/HOME-GRAPHICS-RESOLUTION.md.
PROGRAM = r'''
(function () {
    'use strict';
    if (!Buffer.alloc) return;
    var socket = require('net').connect('/tmp/xdg/wayland-0');
    var timeout = setTimeout(finish, 1000);
    var buffer = Buffer.alloc(0), received = 0, outputs = [], enumerated = false;
    function finish(mode) {
        clearTimeout(timeout);
        socket.destroy();
        if (mode === '1920x1080' || mode === '1280x720') process.stdout.write(mode);
    }
    function send(id, opcode, args) {
        var size = 8 + args.length * 4, packet = Buffer.alloc(size);
        packet.writeUInt32LE(id, 0);
        packet.writeUInt32LE((size << 16) | opcode, 4);
        args.forEach(function (value, i) { packet.writeUInt32LE(value, 8 + i * 4); });
        socket.write(packet);
    }
    socket.on('error', finish);
    socket.on('end', finish);
    socket.on('connect', function () {
        send(1, 1, [2]); // registry
        send(1, 0, [3]); // sync after initial globals
    });
    // Wayland strings are length-prefixed, NUL-terminated and padded to words.
    function skipString(msg, start) {
        if (start < 0 || start + 4 > msg.length) return -1;
        var length = msg.readUInt32LE(start), end = start + 4 + length;
        if (!length || end > msg.length || msg[end - 1] !== 0) return -1;
        return (end + 3) & ~3;
    }
    function event(id, opcode, msg) {
        if (id === 1) {
            if (opcode !== 1 || msg.length !== 12 || msg.readUInt32LE(8) !== 3)
                finish(); // only deletion of the sync callback is expected
            return;
        }
        if (id === 2) {
            if (opcode !== 0 || enumerated || msg.length < 24 ||
                skipString(msg, 12) !== msg.length - 4) return finish();
            if (msg.readUInt32LE(12) !== 10 || msg.toString('latin1', 16, 26) !== 'wl_output\0') return;
            if (msg.length !== 32 || msg.readUInt32LE(28) < 2 || outputs.length >= 4) return finish();
            // wl_output v2 defaults to 1 when no scale event precedes done
            // (including the Qt 5.12.4 initial output sequence on webOS).
            outputs.push({ scale: 1 });
            // Reuse the advertised interface name including NUL and zero padding.
            send(2, 0, [msg.readUInt32LE(8), 10, msg.readUInt32LE(16),
                msg.readUInt32LE(20), msg.readUInt32LE(24), 2, outputs.length + 3]);
            return;
        }
        if (id === 3) {
            if (opcode !== 0 || msg.length !== 12 || enumerated || !outputs.length) return finish();
            enumerated = true;
            return;
        }
        var output = outputs[id - 4];
        if (!enumerated || !output || output.done) return finish();
        if (opcode === 0 && msg.length >= 48) { // geometry
            if (skipString(msg, skipString(msg, 28)) !== msg.length - 4) return finish();
            output.origin = msg.readInt32LE(8) === 0 && msg.readInt32LE(12) === 0;
            output.normal = msg.readInt32LE(msg.length - 4) === 0;
        } else if (opcode === 1 && msg.length === 24) { // mode
            var flags = msg.readUInt32LE(8);
            if (flags & ~3) return finish();
            if (flags & 1) { // CURRENT, independent of PREFERRED
                output.width = msg.readInt32LE(12);
                output.height = msg.readInt32LE(16);
            }
        } else if (opcode === 3 && msg.length === 12) {
            output.scale = msg.readInt32LE(8);
        } else if (opcode === 2 && msg.length === 8) { // done
            if (!(output.width > 0 && output.height > 0 && output.normal && output.scale === 1))
                return finish();
            output.done = true;
            if (outputs.every(function (o) { return o.done; })) {
                // webOS may also advertise a narrow auxiliary portrait output.
                var main = outputs.filter(function (o) { return o.width > o.height; });
                if (main.length !== 1 || !main[0].origin) return finish();
                finish(main[0].width + 'x' + main[0].height);
            }
        } else finish();
    }
    socket.on('data', function (chunk) {
        received += chunk.length;
        if (received > 65536) return finish();
        buffer = Buffer.concat([buffer, chunk]);
        while (buffer.length >= 8 && !socket.destroyed) {
            var size = buffer.readUInt16LE(6);
            if (size < 8 || size % 4 || size > 4096) return finish();
            if (buffer.length < size) return;
            event(buffer.readUInt32LE(0), buffer.readUInt16LE(4), buffer.slice(0, size));
            buffer = buffer.slice(size);
        }
    });
}());
'''


def probe(remote):
    """Report only a confirmed supported mode, never raw compositor data."""
    try:
        mode = remote.run('unset NODE_OPTIONS NODE_PATH && /usr/bin/node',
                          data=PROGRAM.encode(), timeout=4)
    except (OSError, EOFError, RuntimeError, UnicodeError):
        return 'unavailable'
    return mode if mode in ('1280x720', '1920x1080') else 'unavailable'
