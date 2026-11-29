"""Opt-in Root Home entry. The release builder uses this only for a Ribbon trial."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
READY = b'window.RootLauncherRendered = true;'


def add_ready_event(files):
    if files['app.js'].count(READY) != 1:
        raise ValueError('Root renderer readiness marker changed')
    files['app.js'] = files['app.js'].replace(
        READY, READY + b"\n    document.dispatchEvent(new Event('ribbon-rendered'));")


def configure_card(files, *, isolated=False):
    manifest = json.loads(files['appinfo.json'])
    manifest.update(handlesRelaunch=True, keepAlive=True)
    files['appinfo.json'] = json.dumps(manifest, indent=2).encode()
    files['ribbon-home-entry.js'] = (HERE / 'home-entry.js').read_bytes()
    files['ribbon-card.js'] = (HERE / 'card.js').read_bytes()
    scripts = ['ribbon-home-entry.js', 'ribbon-card.js']
    reader = b'null'
    if isolated:
        # Only the isolated QA identity accepts a one-shot context sample from
        # the paired host. The normal Root identity always asks its own service.
        files['ribbon-qa-context.js'] = (HERE / 'qa-context.js').read_bytes()
        scripts.append('ribbon-qa-context.js')
        reader = b'window.ribbonTestEvent'
    tags = ''.join('<script src="' + name + '"></script>' for name in scripts).encode()
    if files['index.html'].count(b'</head>') != 1:
        raise ValueError('Unexpected Home document')
    files['index.html'] = files['index.html'].replace(b'</head>', tags + b'</head>')
    entry = b'window.HomePresentationController = null;'
    if files['app.js'].count(entry) != 1:
        raise ValueError('Root Home entry marker changed')
    files['app.js'] = files['app.js'].replace(
        entry, entry + b'\n  window.installRibbonHomeEntry(callLuna,' + reader + b');')
    add_ready_event(files)
