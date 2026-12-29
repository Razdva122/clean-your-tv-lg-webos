"""Materialize the first reviewed Pages tree only after public release checks."""
import json
import re
from pathlib import Path
import tempfile

from cytv import package
from homebrew import pages


# The first reviewed Pages snapshot must stay reproducible across candidate bumps.
FIRST_NO_ROOT_SETUP = '1.0.1'


def download(meta, folder, tag):
    name = meta['ipkUrl'].rsplit('/', 1)[-1]
    package.safe_name(name)
    pages.require('/' not in name and name.endswith('.ipk') and
                  meta['ipkUrl'] == pages.RELEASES + tag + '/' + name, 'Unexpected package URL')
    pages.require(0 < meta['ipkSize'] < 300 * 1024 * 1024, 'Invalid package size')
    raw = pages.fetch(meta['ipkUrl'], meta['ipkSize'])
    pages.require(len(raw) == meta['ipkSize'] and pages.digest(raw) == meta['ipkHash']['sha256'],
                  'Published package mismatch')
    folder.mkdir()
    (folder / name).write_bytes(raw)


def promote(catalog=pages.CATALOG):
    pending = json.loads((catalog / 'pending.json').read_bytes())
    record = catalog / 'pages-approval.json'
    target = catalog / 'published'
    pages.require(not record.exists() and not target.exists(), 'Refusing to overwrite an existing catalog')
    approval = pending['approval']
    root_release = json.loads((catalog.parent / 'release.json').read_bytes())
    tag = root_release['release']
    pages.require(re.fullmatch(r'v[0-9]+[.][0-9]+[.][0-9]+', tag), 'Invalid release tag')
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve() / 'root'
        feed = root.parent / 'feed'
        meta = pages.fetch(pages.RELEASES + tag + '/homebrew-manifest.json', 65536)
        pages.require(pages.digest(meta) == root_release['manifest_sha256'], 'Unexpected Root manifest')
        download(json.loads(meta), root, tag)
        (root / 'homebrew-manifest.json').write_bytes(meta)
        (feed / 'components').mkdir(parents=True)
        cards = []
        for app in (pages.SETUP, pages.HOME, pages.HELPER):
            data = pending['packages'][app]
            key = data['ipkHash']['sha256']
            pages.require(re.fullmatch('[a-f0-9]{64}', key), 'Invalid component digest')
            download(data, feed / key, 'homebrew-no-root-' + FIRST_NO_ROOT_SETUP)
            (feed / key / 'manifest.json').write_bytes(pages.encode(data))
            cards.append({'id': app, 'manifestUrl': pages.BASE + '/' + key + '/manifest.json'})
        (feed / 'apps.json').write_bytes(pages.encode({'packages': cards[:1]}))
        (feed / 'components/apps.json').write_bytes(pages.encode({'packages': cards[1:]}))
        files = pages.generate(root, feed, accepted=True, setup_version=FIRST_NO_ROOT_SETUP)
        pages.approved(files, approval)
        pages.write(target, files)
        record.write_bytes(pages.encode(approval))


if __name__ == '__main__':
    promote()
