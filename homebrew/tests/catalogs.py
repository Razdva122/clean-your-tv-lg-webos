"""Read back the final full-build artifact without touching the live feeds."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from cytv import package
from homebrew.component_catalog import SOURCE

EXPECTED = {
    'get': [('root', 'click.cytv.installer'), ('no-root', 'click.cytv.setup')],
    'ipk': [('home', 'click.cytv.home'), ('overlay', 'click.cytv.overlay'), ('helper', 'click.cytv.helper')],
}


def check(bundle):
    info = json.loads((bundle / 'build.json').read_bytes())
    assert info['source'] == subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    assert info['release'] == json.loads(Path('release-versions.json').read_bytes())['release']
    sums = {}
    for line in (bundle / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split('  ')
        assert name not in sums
        sums[name] = digest
    expected = {'build.json'}
    for route, entries in EXPECTED.items():
        path = route + '/apps.json'
        expected.add(path)
        cards = json.loads((bundle / path).read_bytes())['packages']
        for card, (slug, app) in zip(cards, entries, strict=True):
            assert card['requirements'] == {'webosRelease': '>=5.0' if slug == 'root' else '>=4.0'}
            base = f'{route}/{slug}'
            expected.update([base + '.json', base + '.png'])
            url = 'https://cytv.click/' + base
            assert card['manifestUrl'] == url + '.json'
            meta = json.loads((bundle / (base + '.json')).read_bytes())
            assert card['id'] == meta['id'] == app
            assert card['title'] == meta['title']
            assert card['shortDescription'].startswith('<p>') and meta['appDescription'].strip()
            assert card['iconUri'] == meta['iconUri'] == url + '.png'
            assert (bundle / (base + '.png')).read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
            assert meta['rootRequired'] is (slug == 'root')
            arch = 'arm' if slug == 'helper' else 'all'
            name = f"{app}_{meta['version']}_{arch}.ipk"
            expected.add('packages/' + name)
            assert meta['ipkUrl'] == SOURCE + '/releases/download/v' + info['release'] + '/' + name
            ipk = bundle / 'packages' / name
            assert ipk.stat().st_size == meta['ipkSize']
            assert meta['ipkHash']['sha256'] == sums['packages/' + name]
            if slug == 'overlay':
                files = package.data_files(ipk.read_bytes())
                prefix = 'usr/palm/applications/' + app + '/'
                manifest = json.loads(files[prefix + 'appinfo.json'])
                icon = files[prefix + manifest['icon']]
                assert icon == (bundle / 'ipk/overlay.png').read_bytes()
                assert icon == Path('assets/icons/overlay.png').read_bytes()
                assert icon != (bundle / 'ipk/home.png').read_bytes()
            if slug == 'no-root':
                script = package.data_files(ipk.read_bytes())['usr/palm/applications/' + app + '/components.js']
                assert b'https://cytv.click/ipk/apps.json' in script
    assert set(sums) == expected
    assert {f.relative_to(bundle).as_posix() for f in bundle.rglob('*') if f.is_file()} == expected | {'SHA256SUMS'}
    for name in expected:
        assert hashlib.sha256((bundle / name).read_bytes()).hexdigest() == sums[name], name
    from homebrew.transition.release import CANDIDATE, RECORD, pinned_catalog, selected, verify_bundle
    tag = 'v' + info['release']
    approval = selected(json.loads(Path(RECORD).read_bytes()), tag)
    if Path(CANDIDATE).is_file():
        pin = json.loads(Path(CANDIDATE).read_bytes())
        if pin['release'] == tag:
            verify_bundle(bundle, pinned_catalog(pin, tag), info['source'])
    if approval:
        verify_bundle(bundle, approval, info['source'])
    print('Verified both Homebrew catalogs, five packages and source', info['source'])


if __name__ == '__main__':
    check(Path(sys.argv[1]))
