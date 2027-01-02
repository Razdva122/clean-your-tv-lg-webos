"""Prepare unsigned package digests and verify independent release evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy

from cytv import package, package_identity as ids

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'native/clean-pair-compatibility.json'


def check_preflight(versions, helper, record):
    tools = runpy.run_path(str(ROOT / 'scripts/prepare-release.py'))
    app = json.loads(package.data_files(helper)['usr/palm/applications/' + ids.HELPER + '/appinfo.json'])
    from cytv.unified_no_root import split_component
    split = 'cytvSplitOverlay' in app or 'cytvTripleOTA' in app
    if split != ('overlay_id' in record) or split and (not split_component(ids.HELPER, app)
            or record.get('overlay_id') != ids.HOME_OVERLAY):
        raise ValueError('A reviewed triple rollback baseline is required')
    if (record.get('schema') != 2 or record.get('release') != versions['release']
            or (record['home_id'], record['helper_id']) != (ids.HOME, ids.HELPER)
            or record['to_helper'] != versions['helper'] or app['id'] != ids.HELPER
            or app['version'] != record['to_helper'] or app.get('cytvTwoPackage') is not True
            or not split and (type(app.get('cytvPairOTA')) is not int or app['cytvPairOTA'] != 1)
            or tools['version'](versions['home']) <= tools['version'](record['rollback_home'])
            or tools['version'](versions['helper']) <= tools['version'](record['from_helper'])
            or tools['helper_archive_digest'](helper) != record['candidate_archive_sha256']
            or not isinstance(record['acceptance'], str) or not record['acceptance'].strip()):
        raise ValueError('Unverified clean Helper compatibility')


def verify_baseline(versions, home, previous, helper):
    record = json.loads(RECORD.read_bytes())
    check_preflight(versions, helper, record)
    for raw, app, key in ((home, ids.HOME, 'rollback'), (previous, ids.HELPER, 'prior_helper')):
        info = json.loads(package.data_files(raw)['usr/palm/applications/' + app + '/appinfo.json'])
        if (info['id'] != app or info['version'] != record['rollback_home' if app == ids.HOME else 'from_helper']
                or hashlib.sha256(raw).hexdigest() != record[key + '_sha256']):
            raise ValueError('Wrong clean rollback baseline')


def candidate_hashes(versions, files, split):
    """Hash the actual bytes after checking both graphics variants."""
    items = [('home', ids.HOME, '_all.ipk', 'launcher.ipk'),
             ('helper', ids.HELPER, '_arm.ipk', 'helper.ipk')]
    if split:
        from cytv.unified_no_root import verify_split_package
        items += [('home_720p', ids.HOME, '_720p_all.ipk', 'launcher-720p.ipk'),
                  ('overlay', ids.HOME_OVERLAY, '_all.ipk', 'overlay.ipk'),
                  ('overlay_720p', ids.HOME_OVERLAY, '_720p_all.ipk', 'overlay-720p.ipk')]
    result = {}
    for key, app, suffix, slot in items:
        version = versions['helper' if app == ids.HELPER else 'home']
        name = app + '_' + version + suffix
        if name not in files:
            raise ValueError('Missing candidate package: ' + name)
        raw = files[name]
        if split and verify_split_package(slot, raw) != (app, version):
            raise ValueError('Candidate version mismatch: ' + name)
        result[key + '_sha256'] = hashlib.sha256(raw).hexdigest()
    return result


def verify_approval(build, files):
    versions = build['versions']
    record = json.loads(RECORD.read_bytes())
    helper = files[ids.HELPER + '_' + versions['helper'] + '_arm.ipk']
    check_preflight(versions, helper, record)
    plan = json.loads((ROOT / 'release-plan.json').read_bytes())
    pin = plan['build']
    accepted = str(pin['run_id']) + ':' + str(pin['attempt'])
    evidence = plan.get('clean_pair_acceptance', {})
    expected = candidate_hashes(versions, files, 'overlay_id' in record)
    if any(evidence.get(key) != digest for key, digest in expected.items()):
        raise ValueError('Exact candidate package acceptance evidence required')
    if (build['tag'] != 'v' + versions['release'] or plan['version'] != versions['release']
            or build['product_schema'] != 2 or pin['source'] != build['build_source_commit']
            or plan.get('acceptance_build') != accepted or build.get('acceptance_build') != accepted
            or evidence.get('build') != accepted
            or evidence.get('rollback_home_sha256') != record['rollback_sha256']
            or evidence.get('rollback_helper_sha256') != record['prior_helper_sha256']
            or not all(evidence.get(key) is True for key in
                       ('signed_update', 'rollback', 'layout_preserved', 'preferences_preserved',
                        'pairing_preserved', 'home_after_update', 'home_after_rollback'))):
        raise ValueError('Signed update and rollback evidence required for this exact clean candidate')


def prepare_review(directory, catalog=None):
    """Read local artifacts only. Never infer test results or write approval files."""
    from homebrew.transition.archives import zip_paths
    from homebrew.transition.release import pinned_catalog, verify_bundle
    from cytv.unified_no_root import split_manifest
    versions = json.loads((ROOT / 'release-versions.json').read_bytes())
    files, hashes = {}, {}
    for name, relative in zip_paths(versions).items():
        slot = Path(relative).name
        raw = package._payload_file(directory, slot).read_bytes()
        if name == 'manifest.json':
            manifest = json.loads(raw)
        else:
            files[name] = raw
            hashes[slot] = hashlib.sha256(raw).hexdigest()
    if manifest != split_manifest(hashes):
        raise ValueError('Candidate manifest differs from the five local packages')
    helper = files[ids.HELPER + '_' + versions['helper'] + '_arm.ipk']
    tools = runpy.run_path(str(ROOT / 'scripts/prepare-release.py'))
    result = dict(release=versions['release'], overlay_id=ids.HOME_OVERLAY,
                  candidate_archive_sha256=tools['helper_archive_digest'](helper),
                  candidate_hashes=candidate_hashes(versions, files, True))
    if catalog:
        meta = json.loads(package._payload_file(catalog, 'build.json').read_bytes())
        sums = {p.relative_to(catalog).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in catalog.rglob('*') if p.is_file() and p.parent != catalog}
        tag = 'v' + versions['release']
        pin = pinned_catalog(dict(schema=1, release=tag, sha256=sums), tag)
        verify_bundle(catalog, pin, meta['source'])
        for name, raw in files.items():
            if not name.endswith('_720p_all.ipk') and sums.get('packages/' + name) != hashlib.sha256(raw).hexdigest():
                raise ValueError('Homebrew differs from the Desktop candidate: ' + name)
        result.update(catalog_candidate=pin, catalog_source=meta['source'])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unified_no_root', type=Path, help='Directory with both graphics variants and manifest.json')
    parser.add_argument('--catalog', type=Path, help='Optional staged homebrew-catalogs directory')
    args = parser.parse_args()
    print(json.dumps(prepare_review(args.unified_no_root, args.catalog), sort_keys=True, indent=2))
