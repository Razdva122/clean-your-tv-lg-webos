"""Read back the Setup-only feed and exercise its packaged UI with a simulated TV."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from cytv import package
from homebrew.two_package import HOME, HELPER


def verify(feed):
    setup, = json.loads((feed / 'apps.json').read_bytes())['packages']
    assert setup['id'] == 'io.github.razdva122.cytvdesktopsetup'
    base = setup['manifestUrl'].rsplit('/', 2)[0]
    cards = json.loads((feed / 'components/apps.json').read_bytes())['packages']
    assert [card['id'] for card in cards] == [HOME, HELPER]
    for card in [*cards, setup]:
        digest = card['manifestUrl'].split('/')[-2]
        assert card['manifestUrl'] == f'{base}/{digest}/manifest.json'
        directory = feed / package.safe_name(digest)
        meta = json.loads((directory / 'manifest.json').read_bytes())
        assert meta['id'] == card['id'] and meta['rootRequired'] is False
        raw = (directory / package.safe_name(meta['ipkUrl'].split('/')[-1])).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest == meta['ipkHash']['sha256']
        print(card['id'], meta['version'], digest)
    files = package.data_files(raw)
    prefix = 'usr/palm/applications/' + setup['id'] + '/'
    info = json.loads(files[prefix + 'appinfo.json'])
    registration = json.loads(files[f"usr/palm/packages/{setup['id']}/packageinfo.json"])
    assert registration == {'id': setup['id'], 'app': setup['id'], 'version': meta['version']}
    assert info['id'] == setup['id'] and info['version'] == meta['version']
    assert setup['title'] == meta['title'] == info['title'] == 'CYTV No-root Setup'
    assert files[prefix + 'icon.png'] == (Path(__file__).resolve().parents[2] / 'assets/icons/setup-no-root.png').read_bytes()
    assert info['handlesRelaunch'] and set(info['requiredACG']) == {'application.query', 'application.launcher'}
    assert not any('/services/' in key for key in files)
    with tempfile.TemporaryDirectory() as name:
        for key, data in files.items():
            if key.startswith(prefix):
                (Path(name) / package.safe_name(key[len(prefix):])).write_bytes(data)
        subprocess.run(['node', 'homebrew/tests/setup-ui.cjs', name, base + '/components/apps.json', *sys.argv[2:]], check=True)


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
