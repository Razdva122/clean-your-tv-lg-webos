#!/usr/bin/env python3
"""Project OLED55C3RLA only. Simulate three Magic Home taps and leave Helper stopped."""
import json
import logging
from pathlib import Path
import runpy
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
QA = runpy.run_path(str(HERE / 'c3-helper-qa.py'))
PLAYER = 'com.webos.app.mediadiscovery'
STOCK = 'com.webos.app.home'
# No configurable device, key, sequence or shell input. Use the same input name
# and Home code as native/prototype/relay.c and filter.c. Never read key events.
TAPS = r"""/usr/bin/node <<'JS'
var fs = require('fs'), assert = require('assert');
assert.equal(process.arch, 'arm');
function source() {
  var ids = fs.readdirSync('/sys/class/input').filter(function (id) {
    return /^event[0-9]+$/.test(id) &&
      fs.readFileSync('/sys/class/input/' + id + '/device/name', 'utf8').trim() ===
      'LGE M-RCU - Builtin [0]';
  });
  assert.equal(ids.length, 1);
  return '/dev/input/' + ids[0];
}
var path = source();
assert(fs.lstatSync(path).isCharacterDevice());
var fd = fs.openSync(path, 'r+');
assert.equal(source(), path);
assert.equal(fs.fstatSync(fd).rdev, fs.statSync(path).rdev);
function home(value) {
  // 32-bit ARM input_event, followed by SYN_REPORT.
  var b = Buffer.alloc ? Buffer.alloc(32) : new Buffer(32);
  b.fill(0);
  b.writeUInt16LE(1, 8);
  b.writeUInt16LE(773, 10);
  b.writeInt32LE(value, 12);
  assert.equal(fs.writeSync(fd, b, 0, 32, null), 32);
}
var start = Date.now(), count = 0, down = false;
process.on('exit', function () {
  if (down) home(0);
  fs.closeSync(fd);
});
function tap() {
  assert(Date.now() - start < 1500);
  down = true;
  home(1);
  setTimeout(function () {
    home(0);
    down = false;
    if (++count < 3) setTimeout(tap, 160);
    else console.log(Date.now() - start);
  }, 110);
}
tap();
JS"""


def require_state(installer, running):
    state = QA['sample'](installer)
    if (state['installer'] != ['running' if running else 'stopped'] * 2
            or state['pid_file'] != running or state['stop'] == running or state['watchdog']
            or state['marker_disagreement'] or state['false_stop']):
        raise ValueError('Helper state not confirmed')


def exercise(installer):
    remote = installer.remote
    info = remote.luna('com.webos.service.tv.systemproperty/getSystemInfo', {'keys': ['modelName']})
    if info.get('modelName') != 'OLED55C3RLA':
        raise ValueError('Wrong TV')
    require_state(installer, True)
    foreground = 'com.webos.applicationManager/getForegroundAppInfo'
    layers = remote.luna(foreground, {'extraInfo': True}).get('foregroundAppInfo', [])
    visible = [x for x in layers if x.get('visible') is not False and not x.get('hidden')]
    if (len(visible) != 1 or visible[0].get('appId') != PLAYER
            or visible[0].get('windowType') != '_WEBOS_WINDOW_TYPE_CARD'
            or remote.luna(foreground, {}).get('appId') != PLAYER):
        raise ValueError('Start from Media Player alone')
    elapsed = int(remote.run(TAPS, timeout=6).strip())
    if not 120 <= elapsed <= 2000:
        raise ValueError('Invalid tap interval')
    time.sleep(4)
    require_state(installer, False)
    if remote.luna(foreground, {}).get('appId') != STOCK:
        raise ValueError('Expected LG Home')
    return elapsed


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    result = dict(status='blocked', input='synthetic Magic Home', release_acceptance=False)
    try:
        if sys.platform != 'darwin' or sys.argv[1:] != ['--simulate']:
            raise ValueError()
        with QA['checked_installer']() as installer:
            result['elapsed_ms'] = exercise(installer)
            result['helper'] = 'stopped'
        check = subprocess.run([sys.executable, str(HERE / 'tv-qa.py'), 'home', '--stock'],
                               capture_output=True, timeout=50, check=True)
        if json.loads(check.stdout)['status'] == 'pass':
            result['status'] = 'pass'
    except Exception as error:
        result['error'] = type(error).__name__
    print(json.dumps(result))
    sys.exit(0 if result['status'] == 'pass' else 1)
