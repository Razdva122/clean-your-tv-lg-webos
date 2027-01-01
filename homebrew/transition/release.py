"""Pin both short catalogs and their public assets to one reviewed build."""
import hashlib
import json
from pathlib import Path
import re
import tempfile

RECORD = 'homebrew/catalog-release.json'
CANDIDATE = 'homebrew/catalog-candidate.json'
APPS = {'installer': 'get/root', 'setup': 'get/no-root', 'home': 'ipk/home', 'helper': 'ipk/helper'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def selected(record, tag):
    if record['release'] != tag:
        return None
    if record['schema'] != 1 or not all(isinstance(record[k], str) and record[k].strip()
                                        for k in ('human_review', 'hardware_acceptance')):
        raise ValueError('Missing catalog acceptance')
    return checked_inventory(record)


def checked_inventory(record):
    hashes = record['sha256']
    expected = {'get/apps.json', 'ipk/apps.json'}
    apps = dict(APPS)
    if 'ipk/overlay.json' in hashes:
        apps['overlay'] = 'ipk/overlay'
    for app, path in apps.items():
        expected.update({path + '.json', path + '.png'})
        arch = 'arm' if app == 'helper' else 'all'
        pattern = rf'packages/click\.cytv\.{app}_(?!0\.0\.0_)\d+\.\d+\.\d+_{arch}\.ipk'
        name, = [n for n in hashes if re.fullmatch(pattern, n)]
        expected.add(name)
    if set(hashes) != expected or not all(re.fullmatch('[a-f0-9]{64}', h) for h in hashes.values()):
        raise ValueError('Invalid reviewed catalog inventory')
    if 'overlay' in apps:
        home, = [name for name in hashes if name.startswith('packages/click.cytv.home_')]
        overlay = home.replace('click.cytv.home_', 'click.cytv.overlay_')
        if overlay not in hashes or hashes[overlay] == hashes[home]:
            raise ValueError('Overlay must be distinct and match the Home version')
    return record


def pinned_catalog(candidate, tag):
    if (set(candidate) != {'schema', 'release', 'sha256'} or candidate['schema'] != 1
            or candidate['release'] != tag):
        raise ValueError('Missing pre-dispatch Homebrew pin')
    return checked_inventory(candidate)


def approved_catalog(candidate, plan, build):
    """The build source owns every digest. Only acceptance comes from the plan."""
    pin = pinned_catalog(candidate, build['tag'])
    selected_build = plan['build']
    attempt = str(selected_build['run_id']) + ':' + str(selected_build['attempt'])
    decision = plan.get('homebrew_acceptance', {})
    if ('v' + plan['version'] != build['tag'] or build['build_source_commit'] != selected_build['source']
            or plan.get('acceptance_build') != attempt or build.get('acceptance_build') != attempt
            or decision.get('build') != attempt or decision.get('approved') is not True
            or decision.get('sha256') != pin['sha256']
            or decision.get('root_setup') is not True or decision.get('no_root_setup') is not True):
        raise ValueError('Homebrew requires C3 acceptance and human approval of the exact pinned build')
    return selected(dict(pin, human_review=decision.get('human_review'),
                         hardware_acceptance=decision.get('hardware_acceptance')), build['tag'])


def packages(record):
    return {k.split('/')[1]: v for k, v in record['sha256'].items() if k.startswith('packages/')} if record else {}


def verify_public(build, committed, names, read, checksums):
    record = selected(committed, build['tag']) if committed else None
    if record != build.get('homebrew_catalogs'):
        raise ValueError('Catalog approval differs from source')
    accepted = packages(record)
    if build.get('product_schema') == 2:
        from cytv import package_identity as ids
        manifests = json.loads(read('system-manifests.json'))
        if set(manifests) != {'root', 'no-root', 'root-720p', 'no-root-720p'}:
            raise ValueError('Missing clean release variant')
        split = 'ipk/overlay.json' in (record or {}).get('sha256', {})
        if any((m.get('supervisor') == 4) != split for m in manifests.values()):
            raise ValueError('Homebrew and System packages disagree on Overlay support')
        for variant, manifest in manifests.items():
            edition = variant.removesuffix('-720p')
            expected = {'home': ids.HOME, 'helper': ids.HELPER} if edition == 'no-root' else {
                'root': ids.ROOT_HOME, 'root-infrastructure': None}
            if edition == 'no-root' and manifest.get('supervisor') == 4:
                expected['overlay'] = ids.HOME_OVERLAY
            if (manifest['schema'] != 2 or manifest['release'] != build['tag'] or manifest['edition'] != edition
                    or len(manifest['components']) != len(expected)
                    or {c['name']: c.get('application') for c in manifest['components']} != expected):
                raise ValueError('Unexpected public system component')
            for item in manifest['components']:
                if item['name'] == 'root-infrastructure':
                    continue
                version = build['versions']['home' if item['name'] == 'overlay' else item['name']]
                suffix = '_arm.ipk' if item['name'] == 'helper' else (
                    '_720p_all.ipk' if variant.endswith('-720p') else '_all.ipk')
                name = item['application'] + '_' + version + suffix
                if (item['kind'] != 'ipk' or item['version'] != version
                        or item['url'] != 'https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/'
                        + build['tag'] + '/' + name
                        or accepted.setdefault(name, item['sha256']) != item['sha256']):
                    raise ValueError('Conflicting public system package')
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


def _compare_clean_reference(reference, ipk, stable):
    """Match the independent generation 2 build to Setup and the shared Desktop bytes."""
    from cytv import package, package_identity as ids
    from homebrew.payload import checked_bundle, inventory, read_file
    from homebrew.transition.components import verify_ipk
    from homebrew.transition.root import ROOT, VERSION, catalog_reader

    versions = json.loads((ROOT / 'release-versions.json').read_bytes())
    desktop = json.loads(stable['payload.json'])
    if (desktop.get('canonical_root') is not True or desktop.get('unified_no_root') is not True
            or desktop.get('home_version') != ids.HOME_VERSION or desktop.get('helper_version') != ids.HELPER_VERSION):
        raise ValueError('Canonical Desktop payload required')
    hashes = inventory(reference)
    del hashes['manifest.json']
    if json.loads(read_file(reference / 'manifest.json')) != {
            'schema': 1, 'files': {name: entry['sha256'] for name, entry in hashes.items()}}:
        raise ValueError('Independent catalog reference inventory mismatch')

    def match_desktop(name, raw):
        if desktop['files'].get(name) != digest(raw) or stable.get(name) != raw:
            raise ValueError('Unexpected Desktop component: ' + name)

    for name in (*ids.GRAPHICS.values(), *ids.OVERLAY_GRAPHICS.values(), 'helper.ipk'):
        match_desktop('unified-no-root/' + name, read_file(reference / name))
    if desktop.get('pair_catalog') is True:
        expected = set()
        for folder, resolution in [('root', '1920x1080'), ('root-720p', '1280x720')]:
            source = reference / folder
            bundle = checked_bundle(source)
            for name in bundle:
                member = 'pair-catalog/' + folder + '/' + name
                expected.add(member)
                match_desktop(member, read_file(source / name))
            filename = package.safe_name(json.loads(read_file(source / 'bundle.json'))['package'])
            if filename not in bundle:
                raise ValueError('Missing catalog Root IPK')
            raw = read_file(source / filename)
            version = verify_ipk(raw, ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution, split=True)
            info = json.loads(package.data_files(raw)['usr/palm/applications/' + ids.ROOT_HOME + '/appinfo.json'])
            if version != versions['root'] or info.get('cytvProductGeneration') != 2 or info.get('visible') is not False:
                raise ValueError('Wrong Homebrew Root generation: ' + folder)
        for entries in (desktop['files'], stable):
            if {n for n in entries if n.startswith('pair-catalog/')} != expected:
                raise ValueError('Unexpected Desktop catalog Root inventory')
    with catalog_reader() as (_, builder):
        raw = read_file(ipk)
        if builder['installer_metadata'](raw)['version'] != VERSION:
            raise ValueError('Unexpected Root Setup version')
        contents = builder['installer_files'](raw)
        prefix = builder['APP_PREFIX'] + 'payload/'
        if (prefix + 'edition/no_root.py' in contents
                or any(name.startswith(prefix + 'no-root/') for name in contents)):
            raise ValueError('Root Setup contains a second No-root installer')
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp).resolve()
            for name, data in contents.items():
                if name.startswith(prefix):
                    path = payload / package.safe_name(name[len(prefix):])
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
            manifest = builder['verify_offline'](payload)

    folders = {'root':'root', 'root-updater':'root-updater', 'supervisor':'system-updater'}
    if set(manifest['packages']) != folders.keys() or set(manifest['components']) != folders.keys():
        raise ValueError('Unexpected Root Setup components')
    for key, folder in folders.items():
        bundle = checked_bundle(reference / folder)
        if manifest['components'][key] != bundle:
            raise ValueError('Root Setup bundle differs from reference: ' + folder)
        for name in bundle:
            data = read_file(reference / folder / name)
            if contents[prefix + key + '/' + name] != data:
                raise ValueError('Root Setup differs from reference: ' + folder + '/' + name)
            if key == 'supervisor':
                match_desktop('pair-system-updater/' + name, data)
        filename = package.safe_name(manifest['packages'][key])
        data = read_file(reference / folder / filename)
        app = builder['IDENTITIES'][key]
        version = verify_ipk(data, app, app + '.service', '1920x1080' if key == 'root' else None, split=key == 'root')
        if (manifest['versions'][key] != version or key == 'root' and version != versions['root']
                or key == 'root-updater' and version != versions['updater']):
            raise ValueError('Unexpected Root Setup component version: ' + key)
        if key != 'root':
            match_desktop(folder + '/' + filename, data)
    baseline = json.loads(contents[prefix + 'baseline/baseline.json'])
    home, = [item for item in baseline['components'] if item['name'] == 'root']
    expected = contents[prefix + 'root/' + manifest['packages']['root']]
    if (home['application'] != ids.ROOT_HOME or home['sha256'] != digest(expected)
            or contents[prefix + 'baseline/cache/' + digest(expected)] != expected):
        raise ValueError('Root Setup rollback package mismatch')


def compare_reference(reference, ipk, stable):
    if (reference / 'manifest.json').exists() or json.loads(stable['payload.json']).get('canonical_root'):
        return _compare_clean_reference(reference, ipk, stable)
    # Historical single-tile reference and managed pair.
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
    if build.get('product_schema') == 2:
        record = approved_catalog(json.loads((root / CANDIDATE).read_bytes()),
                                  json.loads((root / 'release-plan.json').read_bytes()), build)
    else:
        record = selected(json.loads(path.read_bytes()), build['tag']) if path.exists() else None
    if record is None:
        return
    folder = artifacts / 'homebrew-catalogs'
    verify_bundle(folder, record, build['build_source_commit'])
    name, = [n for n in packages(record) if n.startswith('click.cytv.installer_')]
    reference = artifacts / 'cytv-catalog-reference'
    compare_reference(reference, folder / 'packages' / name, stable)
    if (reference / 'manifest.json').exists():
        from cytv import package_identity as ids
        for app, member in [(ids.HOME, 'launcher.ipk'), (ids.HOME_OVERLAY, 'overlay.ipk'), (ids.HELPER, 'helper.ipk')]:
            asset, = [name for name in packages(record) if name.startswith(app + '_')]
            if (folder / 'packages' / asset).read_bytes() != (reference / member).read_bytes():
                raise ValueError('Catalog differs from independent Desktop reference: ' + app)
    for name in packages(record):
        (output / name).write_bytes((folder / 'packages' / name).read_bytes())
    build['homebrew_catalogs'] = record
