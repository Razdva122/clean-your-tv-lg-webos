import copy
import json
from pathlib import Path
import tempfile
import unittest

from homebrew.transition import release


class CatalogTests(unittest.TestCase):
    def setUp(self):
        record = json.loads((Path(__file__).resolve().parents[2] / release.RECORD).read_bytes())
        self.record = record
        self.build = dict(tag=record['release'], homebrew_catalogs=copy.deepcopy(record))
        self.files = {name: name.encode() for name in record['sha256']}
        for item in (record, self.build['homebrew_catalogs']):
            item['sha256'] = {name: release.digest(data) for name, data in self.files.items()}
        self.names = list(release.packages(record))
        self.sums = ''.join(f'{sha}  {name}\n' for name, sha in release.packages(record).items())

    def check_assets(self):
        release.verify_public(self.build, self.record, self.names,
                              lambda n: self.files['packages/' + n], self.sums)

    def test_candidate_pin_and_human_acceptance_are_separate(self):
        pin = json.loads((Path(__file__).resolve().parents[2] / release.CANDIDATE).read_bytes())
        build = dict(tag=pin['release'], build_source_commit='a'*40, acceptance_build='21:3')
        plan = dict(version=pin['release'][1:], build=dict(source='a'*40, run_id=21, attempt=3),
                    acceptance_build='21:3')
        expected = 17 if 'ipk/overlay.json' in pin['sha256'] else 14
        self.assertEqual(len(release.pinned_catalog(pin, build['tag'])['sha256']), expected)
        with self.assertRaises(ValueError):
            release.approved_catalog(pin, plan, build)
        result = dict(build='21:3', approved=True, root_setup=True, no_root_setup=True,
                      human_review='fixture review', hardware_acceptance='fixture device',
                      sha256=pin['sha256'])
        def approval(**changes):
            return release.approved_catalog(pin, dict(plan, homebrew_acceptance=dict(result, **changes)), build)
        self.assertEqual(approval()['sha256'], pin['sha256'])
        for key in result:
            with self.subTest(key=key), self.assertRaises(ValueError):
                approval(**{key: False})
        with self.assertRaises(ValueError):
            approval(sha256={**pin['sha256'], 'ipk/apps.json': '0'*64})

    def test_exact_inventory(self):
        self.check_assets()
        self.names.append('click.cytv.extra_1.0.0_all.ipk')
        with self.assertRaises(ValueError):
            self.check_assets()
        self.names = self.names[:-2]
        with self.assertRaises(ValueError):
            self.check_assets()

    def test_mismatch(self):
        self.files['packages/' + self.names[0]] = b'changed'
        with self.assertRaises(ValueError):
            self.check_assets()

    def test_approval(self):
        self.build['homebrew_catalogs']['human_review'] = 'edited'
        with self.assertRaises(ValueError):
            self.check_assets()
        self.record['human_review'] = ''
        with self.assertRaises(ValueError):
            release.selected(self.record, self.build['tag'])

    def test_sums(self):
        self.sums += self.sums
        with self.assertRaises(ValueError):
            self.check_assets()

    def test_other_release(self):
        release.verify_public(dict(tag='v0.0.0'), self.record, [], None, '')
        with self.assertRaises(ValueError):
            release.verify_public(dict(tag='v0.0.0'), self.record, self.names, None, '')

    def test_source_and_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.files['build.json'] = json.dumps(dict(source='a'*40, release=self.build['tag'][1:])).encode()
            for name, data in self.files.items():
                (root / name).parent.mkdir(exist_ok=True)
                (root / name).write_bytes(data)
            (root / 'SHA256SUMS').write_text(''.join(
                f'{release.digest(self.files[n])}  {n}\n' for n in sorted(self.files)))
            release.verify_bundle(root, self.record, 'a'*40)
            with self.assertRaises(ValueError):
                release.verify_bundle(root, self.record, 'b'*40)
            (root / 'get/apps.json').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                release.verify_bundle(root, self.record, 'a'*40)

    def test_split_catalog_requires_same_version_distinct_overlay_and_both_cards(self):
        pin = copy.deepcopy(self.record)
        hashes = pin['sha256']
        home, = [name for name in hashes if name.startswith('packages/click.cytv.home_')]
        overlay = home.replace('.home_', '.overlay_')
        hashes.update({'ipk/overlay.json': '1'*64, 'ipk/overlay.png': '2'*64, overlay:'3'*64})
        release.checked_inventory(pin)
        for key in (overlay, 'ipk/overlay.png', 'ipk/overlay.json'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                release.checked_inventory(dict(pin, sha256={k:v for k,v in hashes.items() if k != key}))
        with self.assertRaisesRegex(ValueError, 'distinct'):
            release.checked_inventory(dict(pin, sha256={**hashes, overlay:hashes[home]}))
        hashes['packages/click.cytv.overlay_0.0.1_all.ipk'] = hashes.pop(overlay)
        with self.assertRaisesRegex(ValueError, 'match'):
            release.checked_inventory(pin)
