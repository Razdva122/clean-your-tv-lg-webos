"""Run Chromium acceptance against a supplied, locally built canonical No-root Home IPK."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from cytv import package


def run(ipk, fullscreen=False):
    app = 'com.gathin.tvhome'
    raw = ipk.read_bytes()
    prefix = 'usr/palm/applications/' + app + '/'
    # Use ordinary installer personalization with synthetic apps. Keep every other
    # byte of the selected product, including its entry page and compiled runtime.
    inventory = {'apps': [{'id': 'test.window.' + name.lower(), 'title': name}
                          for name in ('Music', 'Cinema', 'Photos', 'Games', 'Books', 'News')],
                 'inputs': []}
    _, files = package.personalize(raw, app, inventory,
                                   no_root_connection='developer-mode' if fullscreen else 'root-ssh',
                                   home_window='fullscreen' if fullscreen else 'popup')
    info = json.loads(files[prefix + 'appinfo.json'])
    assert info['id'] == app and info['main'] == 'index.html' and info['type'] == 'web'
    assert info['defaultWindowType'] == ('card' if fullscreen else 'popup')
    assert info['transparent'] is not fullscreen and info['handlesRelaunch'] is True
    assert prefix + 'no-root-window.js' in files
    with tempfile.TemporaryDirectory(prefix='cytv-window-browser-') as name:
        directory = Path(name)
        for path, data in files.items():
            if path.startswith(prefix):
                file = directory / package.safe_name(path[len(prefix):])
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
        if info.get('cytvPreparesHome'):
            _, developer = package.personalize(raw, app, inventory, no_root_connection='developer-mode')
            (directory / 'fixture-developer.js').write_bytes(developer[prefix + 'apps.js'])
            (directory / 'fixture-generic.js').write_bytes(package.data_files(raw)[prefix + 'apps.js'])
        print(f"Testing {info['id']} {info['version']} {info['resolution']} sha256={hashlib.sha256(raw).hexdigest()}", flush=True)
        subprocess.run(['node', 'tests/no-root-window-ui.cjs', str(directory)], cwd=PROJECT, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ipk', required=True, action='append', type=Path)
    for ipk in parser.parse_args().ipk:
        run(ipk)
        run(ipk, fullscreen=True)
