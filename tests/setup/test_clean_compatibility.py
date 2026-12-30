"""Neither legacy pin nor preliminary tests authorize a clean release."""
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

from homebrew.transition import compatibility as gate
from cytv import package_identity as ids


class PairApproval(TestCase):
    def test_preflight_separate_from_signed_result(self):
        record = json.loads(gate.RECORD.read_bytes())
        self.assertEqual((record['home_id'], record['helper_id']), (ids.HOME, ids.HELPER))
        with self.assertRaises((ValueError, KeyError)):
            gate.check_preflight({'release': '0.0.0'}, b'', record)

    def test_update_and_rollback_must_name_all_exact_inputs(self):
        sha = lambda raw: hashlib.sha256(raw).hexdigest()
        versions = dict(release='2.0.0', home='1.0.0', helper='1.0.0')
        files = {ids.HOME + '_1.0.0_all.ipk': b'home', ids.HELPER + '_1.0.0_arm.ipk': b'helper'}
        build = dict(tag='v2.0.0', versions=versions, product_schema=2, build_source_commit='a'*40,
                     acceptance_build='25:2')
        result = dict(build='25:2', helper_sha256=sha(b'helper'), home_sha256=sha(b'home'),
                      rollback_home_sha256=sha(b'old'), rollback_helper_sha256=sha(b'prior'),
                      signed_update=True, rollback=True, layout_preserved=True, preferences_preserved=True,
                      pairing_preserved=True, home_after_update=True, home_after_rollback=True)
        record = dict(rollback_sha256=sha(b'old'),prior_helper_sha256=sha(b'prior'))
        plan = dict(version='2.0.0', acceptance_build='25:2', build=dict(run_id=25, attempt=2, source='a'*40))
        def verify(evidence, candidate=build):
            data = [json.dumps(record).encode(), json.dumps(dict(plan,clean_pair_acceptance=evidence)).encode()]
            with patch.object(gate, 'check_preflight'), patch.object(gate.Path, 'read_bytes', side_effect=data):
                gate.verify_approval(candidate, files)
        verify(result)
        for key in result:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(dict(result, **{key: False}))
        with self.assertRaises(ValueError):
            verify(result, dict(build, acceptance_build='25:1'))
