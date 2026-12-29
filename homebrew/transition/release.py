"""Pin both short catalogs and four public assets to one reviewed build."""
import hashlib
import json
from pathlib import Path
import re
import tempfile

RECORD = 'homebrew/catalog-release.json'
APPS = {'installer': 'get/root', 'setup': 'get/no-root', 'home': 'ipk/home', 'helper': 'ipk/helper'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def selected(record, tag):
    if record['release'] != tag:
        return None
    if record['schema'] != 1 or not all(isinstance(record[k], str) and record[k].strip()
                                        for k in ('human_review', 'hardware_acceptance')):
        raise ValueError('Missing catalog acceptance')
    hashes = record['sha256']
    expected = {'get/apps.json', 'ipk/apps.json'}
    for app, path in APPS.items():
        expected.update({path + '.json', path + '.png'})
        arch = 'arm' if app == 'helper' else 'all'
        pattern = rf'packages/click\.cytv\.{app}_(?!0\.0\.0_)\d+\.\d+\.\d+_{arch}\.ipk'
        name, = [n for n in hashes if re.fullmatch(pattern, n)]
        expected.add(name)
    if set(hashes) != expected or not all(re.fullmatch('[a-f0-9]{64}', h) for h in hashes.values()):
        raise ValueError('Invalid reviewed catalog inventory')
    return record


def packages(record):
    return {k.split('/')[1]: v for k, v in record['sha256'].items() if k.startswith('packages/')} if record else {}


def verify_public(build, committed, names, read, checksums):
    record = selected(committed, build['tag']) if committed else None
    if record != build.get('homebrew_catalogs'):
        raise ValueError('Catalog approval differs from source')
    accepted = packages(record)
    if sorted(n for n in names if n.startswith('click.cytv.')) != sorted(accepted):
        raise ValueError('Missing or unapproved public catalog package')
    for name, sha in accepted.items():
        if ([s for s in checksums.splitlines() if s.endswith('  ' + name)] != [sha + '  ' + name]
                or digest(read(name)) != sha):
            raise ValueError('Catalog package mismatch: ' + name)


def verify_bundle(folder, record, source):
    meta = (folder / 'build.json').read_bytes()
    if json.loads(meta) != {'release': record['release'][1:], 'source': source}:
        raise ValueError('Homebrew build provenance mismatch')
    expected = dict(record['sha256'], **{'build.json': digest(meta)})
    sums = ''.join(f'{expected[n]}  {n}\n' for n in sorted(expected))
    if (folder / 'SHA256SUMS').read_bytes() != sums.encode():
        raise ValueError('Unreviewed catalog checksums')
    if {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()} != set(expected) | {'SHA256SUMS'}:
        raise ValueError('Unexpected catalog inventory')
    for name, sha in expected.items():
        if digest((folder / name).read_bytes()) != sha:
            raise ValueError('Catalog hash mismatch: ' + name)


def compare_reference(reference, ipk, stable):
    # The supervisor permits one exact caller. Use the same isolated binding
    # as the release IPK for the existing desktop parity and tile checks.
    from homebrew.transition.root import isolated, run_tree
    from homebrew.build import desktop_component_hashes
    with isolated() as tree, tempfile.TemporaryDirectory() as tmp:
        for name in ['payload.json', *desktop_component_hashes(stable)]:
            (Path(tmp) / name).write_bytes(stable[name])
        run_tree(tree, '-c', """
import json, runpy, sys
from pathlib import Path
from homebrew.build import desktop_components, installer_files
reference, ipk, stable = map(Path, sys.argv[1:])
verify = runpy.run_path('scripts/assemble-release.py')['verify_homebrew_reference']
verify(reference, json.loads(Path('release-versions.json').read_bytes()),
       desktop_components(stable), installer_files(ipk.read_bytes()))
""", str(reference.resolve()), str(ipk.resolve()), str(Path(tmp).resolve()))


def assemble(root, artifacts, output, build, stable):
    path = root / RECORD
    record = selected(json.loads(path.read_bytes()), build['tag']) if path.exists() else None
    if record is None:
        return
    folder = artifacts / 'homebrew-catalogs'
    verify_bundle(folder, record, build['build_source_commit'])
    name, = [n for n in packages(record) if n.startswith('click.cytv.installer_')]
    compare_reference(artifacts / 'cytv-catalog-reference', folder / 'packages' / name, stable)
    for name in packages(record):
        (output / name).write_bytes((folder / 'packages' / name).read_bytes())
    build['homebrew_catalogs'] = record
