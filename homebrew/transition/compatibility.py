"""First clean-pair baseline. Never apply this proof to a legacy Home-only update."""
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
    if split and (not split_component(ids.HELPER, app) or record.get('overlay_id') != ids.HOME_OVERLAY):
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


def verify_approval(build, files):
    versions = build['versions']
    record = json.loads(RECORD.read_bytes())
    helper = files[ids.HELPER + '_' + versions['helper'] + '_arm.ipk']
    check_preflight(versions, helper, record)
    plan = json.loads((ROOT / 'release-plan.json').read_bytes())
    pin = plan['build']
    accepted = str(pin['run_id']) + ':' + str(pin['attempt'])
    evidence = plan.get('clean_pair_acceptance', {})
    if record.get('overlay_id'):
        for suffix, key in [('_all.ipk', 'overlay_sha256'), ('_720p_all.ipk', 'overlay_720p_sha256')]:
            raw = files[ids.HOME_OVERLAY + '_' + versions['home'] + suffix]
            if evidence.get(key) != hashlib.sha256(raw).hexdigest():
                raise ValueError('Exact Overlay acceptance evidence required')
    if (build['tag'] != 'v' + versions['release'] or plan['version'] != versions['release']
            or build['product_schema'] != 2 or pin['source'] != build['build_source_commit']
            or plan.get('acceptance_build') != accepted or build.get('acceptance_build') != accepted
            or evidence.get('build') != accepted or evidence.get('helper_sha256') != hashlib.sha256(helper).hexdigest()
            or evidence.get('home_sha256') != hashlib.sha256(files[ids.HOME + '_' + versions['home'] + '_all.ipk']).hexdigest()
            or evidence.get('rollback_home_sha256') != record['rollback_sha256']
            or evidence.get('rollback_helper_sha256') != record['prior_helper_sha256']
            or not all(evidence.get(key) is True for key in
                       ('signed_update', 'rollback', 'layout_preserved', 'preferences_preserved',
                        'pairing_preserved', 'home_after_update', 'home_after_rollback'))):
        raise ValueError('Signed update and rollback evidence required for this exact clean candidate')
