// Feed the installed Node probe a fragmented wl_registry / wl_output stream.
// The fake endpoint accepts only read-only registry and output operations.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { EventEmitter } = require('node:events');
const vm = require('node:vm');
const script = new vm.Script(fs.readFileSync(0, 'utf8'));

function words(...values) {
  const bytes = Buffer.alloc(4 * values.length);
  values.forEach((v, i) => bytes.writeInt32LE(v, 4 * i));
  return bytes;
}
function string(value) {
  const data = Buffer.alloc(Math.ceil((value.length + 1) / 4) * 4);
  data.write(value);
  return Buffer.concat([words(value.length + 1), data]);
}
function message(id, opcode, ...args) {
  const body = Buffer.concat(args);
  return Buffer.concat([words(id, ((body.length + 8) << 16) | opcode), body]);
}
function probe(outputs, extra = Buffer.alloc(0)) {
  const socket = new EventEmitter(),
    requests = [];
  let result = '',
    expire;
  socket.destroy = () => {
    socket.destroyed = true;
  };
  socket.write = (data) => requests.push(data);
  script.runInNewContext({
    Buffer,
    require(name) {
      assert.equal(name, 'net');
      return {
        connect(path) {
          assert.equal(path, '/tmp/xdg/wayland-0');
          return socket;
        }
      };
    },
    process: {
      stdout: {
        write: (value) => {
          result += value;
        }
      }
    },
    setTimeout(fn, ms) {
      assert.ok(ms <= 1000);
      expire = fn;
      return 1;
    },
    clearTimeout() {
      expire = null;
    }
  });
  socket.emit('connect');
  assert.deepEqual(requests, [
    message(1, 1, words(2)),
    message(1, 0, words(3))
  ]);
  const globals = [message(2, 0, words(5), string('wl_compositor'), words(4))],
    events = [];
  for (const [i, output] of outputs.entries()) {
    const {
      width = 1920,
      height = 1080,
      scale = 1,
      transform = 0,
      x = 0,
      current = 1,
      version = 3,
      done = true
    } = output;
    const id = 4 + i;
    globals.push(
      message(2, 0, words(10 + i), string('wl_output'), words(version))
    );
    events.push(
      message(
        id,
        0,
        words(x, 0, 500, 300, 0),
        string('LG'),
        string('TV'),
        words(transform)
      ),
      message(id, 1, words(2, 1920, 1080, 60000)), // preferred, not current
      message(id, 1, words(current, width, height, 60000))
    );
    if (scale !== null) events.push(message(id, 3, words(scale)));
    if (done) events.push(message(id, 2));
  }
  const stream = Buffer.concat([
    extra,
    ...globals,
    message(3, 0, words(123)),
    message(1, 1, words(3)),
    ...events
  ]);
  for (let i = 0; i < stream.length && !socket.destroyed; i += 7)
    socket.emit('data', stream.subarray(i, i + 7));
  if (expire) expire();
  assert.equal(socket.destroyed, true);
  for (const [i, request] of requests.slice(2).entries())
    assert.deepEqual(
      request,
      message(2, 0, words(10 + i), string('wl_output'), words(2, 4 + i))
    );
  return result;
}
assert.equal(probe([{}]), '1920x1080');
// Qt Wayland 5.12.4 on W22L sends geometry, modes and done without scale.
assert.equal(probe([{ version: 2, scale: null }]), '1920x1080');
assert.equal(probe([{ version: 2, scale: null, done: false }]), '');
assert.equal(probe([{ width: 1280, height: 720 }]), '1280x720');
assert.equal(probe([{ width: 512, height: 2160 }, {}]), '1920x1080');
for (const outputs of [
  [],
  [{}, {}],
  [{ width: 1280, height: 720 }, {}],
  [{ version: 1 }],
  [{ current: 0 }],
  [{ current: 5 }],
  [{ transform: 1 }],
  [{ scale: 2 }],
  [{ scale: 0 }],
  [{ x: 42 }],
  [{ width: 3840, height: 2160 }],
  [{ done: false }],
  [{}, { done: false }],
  [{ width: -1 }]
])
  assert.equal(probe(outputs), '', JSON.stringify(outputs));
for (const invalid of [
  words(2, 0),
  words(2, 9 << 16),
  message(1, 0),
  message(2, 1, words(10)),
  message(2, 0, words(10, 200, 1, 2)),
  Buffer.alloc(65537)
])
  assert.equal(probe([{}], invalid), '');
