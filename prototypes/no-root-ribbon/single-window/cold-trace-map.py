"""Generate fixed CDP coordinates from the pinned cold or resident FHD Home IPK."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cytv.package import data_files, personalize, safe_name

IPK_SHA256 = 'df822c28dc7f4e182125bd3c6e2df3b1cdb0e6fc18c0074e25d9aca4d131ef29'
RESIDENT_IPK_SHA256 = '21b2ba3a1e16c33cb295311065282515bc0114be9fa4c05e348c43d8cc03e8fc'
RESIDENT_POINTS = {
    'no-root-window.js': [
        (134, 'relaunch', 'coldReceived = true'),
        (280, 'context-send', 'call('),
        (284, 'context-reply', 'if (current !== revision)'),
        (219, 'paint-mode', 'paint(next)'),
        (220, 'native-activate', "if (native && typeof native.activate"),
        (221, 'after-activate', 'if (boot)'),
    ]
}
APP_PREFIX = 'usr/palm/applications/com.gathin.tvhome/'
# Coordinates are for the shipped JavaScript, including packaging prefixes and
# compilation. Select statement text explicitly so the manifest cannot drift.
POINTS = {
    'i18n.js': [(417, 'i18n-request', 'bridge.call'), (392, 'i18n-settled', 'pending = false')],
    'profile-bootstrap.js': [
        (2, 'i18n-wait', '(window.HomeI18n'), (294, 'i18n-ready', 'if (window.SystemUpdates'),
        (295, 'restore-enter', 'window.SystemUpdates.rpc'), (298, 'restore-result', 'if (!restored)'),
        (336, 'restore-rejected', 'if (error.unavailable'), (212, 'ordinary-home', 'var packaged'),
        (91, 'app-request', 'document.body.appendChild')],
    'system-updates.js': [(85, 'updater-send', 'bridge.call'), (78, 'updater-reply', 'var reply = JSON.parse')],
    'app.js': [
        (19, 'app-enter', 'window.RootLauncherRendered = false'), (2981, 'tiles-start', 'initializeApps()'),
        (2982, 'tiles-built', 'layoutTiles()'), (2983, 'card-geometry', 'renderShelf()'),
        (3032, 'appearance-wait', 'return personalAppearance.then'), (3033, 'appearance-ready', 'tiles.forEach'),
        (3036, 'surface-reveal', "getElement('homeSurface').classList.remove"),
        (3060, 'renderer-ready', "document.dispatchEvent(new Event('ribbon-rendered'))")],
    'theme-manager.js': [(73, 'theme-start', 'if (ready)'), (89, 'theme-settled', 'finished = true'),
                         (109, 'theme-frame', 'emit()')],
    'personal-wallpaper.js': [(787, 'wallpaper-start', 'if (started)'), (794, 'wallpaper-read', 'if (!saved')],
    'no-root-window.js': [(109, 'window-present', 'if (native && typeof native.activate')],
}
# Three statements resolve inside an expression. Use their proven breakable
# columns so the coordinator can reject unexpectedly relocated instrumentation.
EXPRESSION_COLUMNS = {'restore-rejected': 18, 'ordinary-home': 21, 'updater-reply': 26}


def trace_map(raw, resident=False):
    if resident and hashlib.sha256(raw).hexdigest() != RESIDENT_IPK_SHA256:
        raise ValueError('The resident trace requires the exact FHD 1.23.6 -07 Home IPK.')
    if not resident and hashlib.sha256(raw).hexdigest() != IPK_SHA256:
        raise ValueError('This trace map requires the exact FHD 1.23.5 -04 Home IPK.')
    files = data_files(raw)
    points = []
    for name, entries in (RESIDENT_POINTS if resident else POINTS).items():
        lines = files[APP_PREFIX + name].decode('utf-8').splitlines()
        for number, label, prefix in entries:
            line = lines[number - 1]
            if not line.lstrip().startswith(prefix):
                raise ValueError('Unexpected packaged statement at ' + label)
            column = EXPRESSION_COLUMNS.get(label, len(line) - len(line.lstrip()))
            points.append(dict(label=label, file=name, line=number, column=column))
    return {'points': points}


def smoke(raw, trace, resident=False):
    _, files = personalize(raw, 'com.gathin.tvhome', {
        'apps': [{'id': 'trace.music', 'title': 'Music'}, {'id': 'trace.video', 'title': 'Video'}],
        'inputs': []}, no_root_connection='root-ssh')
    with tempfile.TemporaryDirectory(prefix='cytv-cold-trace-') as name:
        directory = Path(name)
        document = directory / 'document'
        for key, value in files.items():
            if key.startswith(APP_PREFIX):
                path = document / safe_name(key[len(APP_PREFIX):])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)
        mapping = directory / 'points.json'
        mapping.write_text(json.dumps(trace), encoding='utf-8')
        runner = 'resident-trace-smoke.cjs' if resident else 'cold-trace-smoke.cjs'
        subprocess.run(['node', str(Path(__file__).with_name(runner)),
                        str(document), str(mapping)], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ipk', required=True, type=Path)
    parser.add_argument('--resident', action='store_true', help='Trace one resident FHD 1.23.6 -07 relaunch')
    parser.add_argument('--smoke', action='store_true', help='Exercise the fixed map in local Chromium')
    args = parser.parse_args()
    raw = args.ipk.read_bytes()
    trace = trace_map(raw, args.resident)
    if args.smoke:
        smoke(raw, trace, args.resident)
    else:
        print(json.dumps(trace, indent=2))
