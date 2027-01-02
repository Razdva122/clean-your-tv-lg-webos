"""The unsigned production path must stop before any release signing."""
import copy
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from homebrew.transition import archives, public


ROOT = Path(__file__).resolve().parents[2]
release = runpy.run_path(str(ROOT / 'scripts/prepare-release.py'))
versions = json.loads((ROOT / 'release-versions.json').read_bytes())


class PublicPair(unittest.TestCase):
    def setUp(self):
        self.prior = {'tag': 'v1.38.3', 'versions': {'release': '1.38.3'}}
        self.engine = b'engine data'
        self.build = {'tag': 'v' + versions['release'], 'versions': versions, 'product_schema': 2,
                      'graphics': public.GRAPHICS,
                      'system_engine': {'bootstrap': 2, 'version': '2.0.2',
                                        'size': len(self.engine), 'sha256': archives.digest(self.engine)}}
        self.system = {key: {'components': [{'name': 'helper', 'kind': 'ipk', 'version': '1.0.1',
                                              'sha256': 'b' * 64}]} for key in public.VARIANTS}
        self.files = {
            'system-engine_2.0.2.tar.gz': self.engine,
            'system-manifests.json': json.dumps(self.system).encode(),
            'system-bootstrap-manifest.json': json.dumps({'schema': 2, 'engine': self.build['system_engine'],
                                                           'releases': self.system}).encode()}
        names = ['BUILD-INFO.json', 'SHA256SUMS', 'RELEASE-INVENTORY.json', 'RELEASE-NOTES.md',
                 'cytv-windows-x64.exe', 'cytv-windows-x64-desktop.zip', 'cytv-linux-x64',
                 'cytv-linux-x64.deb', 'cytv-android-arm64.apk', 'cytv-android-arm64.build.json',
                 'cytv-macos-arm64', 'cytv-macos-arm64.zip', 'cytv-macos-x64', 'cytv-macos-x64.zip',
                 *self.files, *archives.archive_names(versions)]
        self.meta = {'assets': [{'name': n, 'digest': 'sha256:' + 'c' * 64, 'size': 1} for n in names]}
        self.approve = Mock()
        self.downloads = dict(self.files)

    def prepare(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(archives, 'verify_archives', return_value=self.files), \
                patch.dict(sys.modules, {'homebrew.transition.compatibility': SimpleNamespace(verify_approval=self.approve)}):
            def download(name):
                raw = self.downloads.get(name, b'archive')
                (Path(tmp) / name).write_bytes(raw)
                return raw
            return public.prepare(self.meta, self.build, self.prior, Path(tmp), download,
                                  version=release['version'], verify_engine_transition=release['verify_engine_transition'])

    def test_v1_is_not_a_rollback_and_approval_is_mandatory(self):
        result = self.prepare()
        self.approve.assert_called_once_with(self.build, self.files)
        self.assertEqual(set(result), {'productSchema', 'graphics', 'system', 'bootstrap'})
        self.approve.side_effect = ValueError('Missing approval')
        with self.assertRaisesRegex(ValueError, 'Missing approval'):
            self.prepare()

    def test_draft_bytes_and_legacy_feeds_rejected(self):
        self.downloads['system-engine_2.0.2.tar.gz'] = b'different'
        with self.assertRaisesRegex(ValueError, 'differs from the verified archives'):
            self.prepare()
        self.meta['assets'].append(dict(self.meta['assets'][0], name='system-bootstrap-v1.json'))
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.prepare()
        self.approve.assert_not_called()

    def test_prior_schema_2_unchanged_version_requires_identical_content(self):
        prior = copy.deepcopy(self.build)
        prior.update(self.prior)
        with tempfile.TemporaryDirectory() as tmp:
            for key in self.system:
                (Path(tmp) / public.feed_name(key)).write_bytes(key.encode())
            public.record(prior, {'system': copy.deepcopy(self.system)}, Path(tmp))
        self.assertIsNone(prior['no_root_ota'])
        self.assertIsNone(prior['root_ota'])
        self.assertIsNone(prior['no_root_ota_720p'])
        self.assertNotIn('legacy_update_notice', prior)
        self.prior = prior
        self.prepare()
        prior['system_ota']['no-root-720p']['components'][0]['sha256'] = 'a' * 64
        with self.assertRaisesRegex(ValueError, 'version bump'):
            self.prepare()

    def test_original_channel_checks_its_own_previous_bytes_and_ids(self):
        component = dict(application='com.cleanyourtv.root.preview', version='0.32.0',
                         name='root', kind='ipk', sha256='d' * 64)
        prior = dict(root=dict(release='v1.38.0', components=[component], feed_sha256='e' * 64))
        def check(**updates):
            public.check_components(prior, 'v1.38.0', dict(root=dict(components=[dict(component, **updates)])),
                                    release['version'])
        check()
        check(version='0.35.0', sha256='f' * 64)
        for changes in (dict(version='0.31.0'), dict(sha256='f' * 64), dict(application='click.cytv.root.home')):
            with self.assertRaises(ValueError):
                check(**changes)

    def test_pair_can_add_only_the_matching_overlay_with_both_versions_advanced(self):
        def app(name, version):
            return dict(name=name, application='click.cytv.' + name, version=version, kind='ipk')
        previous = [app('home', '1.0.0'), app('helper', '1.0.0')]
        prior = dict(self.prior, product_schema=2, graphics=public.GRAPHICS,
                     system_engine={'bootstrap':2}, system_ota={key:dict(
                         release=self.prior['tag'], feed_sha256='a'*64, components=previous)
                         for key in public.VARIANTS})
        components = [app(n,'1.0.1') for n in ('overlay','home','helper')]
        system = {'no-root':dict(supervisor=4, components=components)}
        public.check_transition(self.build, prior, system, release['version'])
        for index, field, value in [(0,'application','other'),(0,'version','1.0.2'),
                                    (2,'version','1.0.0'),(1,'application','other')]:
            invalid = copy.deepcopy(system)
            invalid['no-root']['components'][index][field] = value
            with self.assertRaises(ValueError):
                public.check_transition(self.build, prior, invalid, release['version'])

    def test_git_and_build_environment_does_not_inherit_signing_or_github_credentials(self):
        names = {*public.SIGNING_ENV, 'GH_TOKEN', 'GITHUB_TOKEN', 'NODE_OPTIONS', 'PYTHONPATH'}
        with patch.dict(os.environ, {k: 'fixture' for k in names}):
            self.assertTrue(names.isdisjoint(archives.tool_env()))
