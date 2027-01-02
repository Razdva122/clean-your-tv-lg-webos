"""Private host QA admission. No signers, TV or browser profiles required."""
from contextlib import nullcontext, redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
QA = runpy.run_path(str(ROOT / 'scripts/pair-candidate-qa.py'))
STAGE = '/tmp/cytv-system-updater-' + 'a' * 32


class PairCandidateQA(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.pin = dict(release='v1.2.3', run_id=12, attempt=3, source='b' * 40,
                        versions=dict(home='1.0.2', helper='1.0.3', root='1.0.0'),
                        artifact=dict(sha256='f' * 64))
        self.files = {}
        self.notes = QA['FEEDS']['system_notes'](self.pin)
        self.catalog = dict(schema=2, engine=self.asset('engine'), releases={})
        for edition, keys in [('root', ['root', 'root-infrastructure']), ('no-root', ['home', 'helper'])]:
            for suffix in ('', '-720p'):
                components = [dict(self.asset(key + suffix), name=key, application='click.cytv.' + key,
                                   version=self.pin['versions'].get(key, '1.0.0')) for key in keys]
                self.catalog['releases'][edition + suffix] = dict(edition=edition, notes=self.notes,
                    release=self.pin['release'], components=components)
        self.metadata = dict(self.pin, files=self.files)
        self.asset('system-bootstrap-manifest.json', self.catalog)
        self.asset('system-manifests.json', self.catalog['releases'])
        (self.folder / 'PROVENANCE.json').write_bytes(json.dumps(self.metadata).encode())
        (self.folder / QA['ENVELOPE']).write_bytes(b'{}')
        self.installer = Mock()
        self.installer.installed_apps.return_value = [
            {'id': app} for app in ('click.cytv.home', 'click.cytv.helper', 'click.cytv.system.updater')]
        self.remote = self.installer.remote

    def asset(self, name, value=None):
        data = name.encode() if value is None else json.dumps(value).encode()
        (self.folder / name).write_bytes(data)
        self.files[name] = QA['digest'](data)
        return dict(url='https://example.invalid/' + name, size=len(data), sha256=self.files[name])

    def test_unsigned_artifact_stops_before_github_or_tv(self):
        with patch.dict(QA['FEEDS'], inspect_build=Mock(side_effect=AssertionError)):
            with self.assertRaises(subprocess.CalledProcessError):
                QA['verify_artifact'](self.folder, ROOT)

    def test_dry_run_never_connects_and_failures_are_redacted(self):
        main = QA['main']
        device = Mock()
        verify = Mock(return_value=(b'{}', self.catalog, self.pin))
        with patch.dict(main.__globals__, trusted_tools=lambda: nullcontext(ROOT),
                        verify_artifact=verify, operate=device), redirect_stdout(io.StringIO()) as out, \
                redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main([str(self.folder)]), 0)
            self.assertIn('Dry run', out.getvalue())
            verify.side_effect = ValueError('private diagnostic')
            self.assertEqual(main([str(self.folder), '--stage', '--host', 'tv.local']), 1)
            self.assertNotIn('private diagnostic', err.getvalue())
            device.assert_not_called()

    def test_triple_and_pair_transition_require_matching_companions(self):
        verify = QA['verify_files']
        for suffix in ('', '-720p'):
            target = self.catalog['releases']['no-root' + suffix]
            target['supervisor'] = 4
            target['components'].insert(0, dict(self.asset('overlay' + suffix), name='overlay',
                application='click.cytv.overlay', version=self.pin['versions']['home']))
        self.asset('system-bootstrap-manifest.json', self.catalog)
        self.asset('system-manifests.json', self.catalog['releases'])
        verify(self.folder, self.metadata, self.catalog)
        target['supervisor'] = 1
        with self.assertRaisesRegex(ValueError, 'graphics variants'):
            verify(self.folder, self.metadata, self.catalog)
        target['supervisor'] = 4
        target['components'].reverse()
        self.asset('system-bootstrap-manifest.json', self.catalog)
        self.asset('system-manifests.json', self.catalog['releases'])
        with self.assertRaisesRegex(ValueError, 'migration order'):
            verify(self.folder, self.metadata, self.catalog)
        target['components'].reverse()
        check = QA['check_device']
        with patch('cytv.single_tile_setup.app_metadata', side_effect=self.info):
            self.assertIs(check(self.installer, self.catalog, cancelling=False), target)
            self.installer.installed_apps.return_value.append({'id': 'click.cytv.overlay'})
            with self.assertRaisesRegex(ValueError, 'Incomplete Overlay'):
                check(self.installer, self.catalog, cancelling=False)
        def split(_, app):
            info = dict(id=app, cytvTripleOTA=1, cytvSplitOverlay=1, resolution='1280x720', version='1.0.1')
            if app.endswith('.overlay'):
                return dict(info, visible=False, defaultWindowType='overlay', transparent=True)
            return dict(info, cytvTwoPackage=True, defaultWindowType='card', transparent=False)
        with patch('cytv.single_tile_setup.app_metadata', side_effect=split):
            self.assertIs(check(self.installer, self.catalog, cancelling=False), target)
            target['supervisor'] = 1
            with self.assertRaisesRegex(ValueError, 'pair offer'):
                check(self.installer, self.catalog, cancelling=False)

    def test_artifact_inventory_and_all_variant_hashes(self):
        verify = QA['verify_files']
        verify(self.folder, self.metadata, self.catalog)
        (self.folder / 'root-720p').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError, 'asset changed'):
            verify(self.folder, self.metadata, self.catalog)
        self.asset('root-720p')
        with self.assertRaisesRegex(ValueError, 'identify this build'):
            verify(self.folder, dict(self.metadata, attempt=5), self.catalog)
        (self.folder / 'extra').write_bytes(b'unknown')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            verify(self.folder, self.metadata, self.catalog)

    @staticmethod
    def info(_, app):
        return dict(id=app, cytvTwoPackage=True, cytvPairOTA=1, resolution='1280x720', version='1.0.1')

    @patch('cytv.single_tile_setup.app_metadata')
    def test_admission_rejects_mixed_installation_and_same_or_lower_versions(self, metadata):
        metadata.side_effect = self.info
        check = QA['check_device']
        self.installer.installed_apps.return_value.append({'id': 'com.local.nativehome'})
        with self.assertRaisesRegex(ValueError, 'new pair'):
            check(self.installer, self.catalog, cancelling=False)
        self.installer.installed_apps.return_value.pop()
        self.assertIs(check(self.installer, self.catalog, cancelling=False), self.catalog['releases']['no-root-720p'])
        for versions in [('1.0.1', '1.0.1'), ('1.0.0', '1.0.3')]:
            for component, version in zip(self.catalog['releases']['no-root-720p']['components'], versions):
                component['version'] = version
            with self.assertRaisesRegex(ValueError, 'newer offer'):
                check(self.installer, self.catalog, cancelling=False)

    @patch('cytv.root_staging.create', return_value=STAGE)
    @patch('cytv.single_tile_setup.app_metadata')
    def test_stage_uses_installed_resolution_and_never_issues_install(self, metadata, create):
        metadata.side_effect = self.info
        self.remote.run.return_value = json.dumps(dict(returnValue=True, result=dict(
            state='ready', edition='no-root', release='v1.2.3', expiresIn=300)))
        with redirect_stdout(io.StringIO()):
            QA['transfer'](self.installer, self.folder, b'{}', self.catalog, None)
        self.assertEqual([call.args[1].name for call in self.remote.upload_file.call_args_list],
                         ['engine', 'home-720p', 'helper-720p'])
        for call in self.remote.upload_file.call_args_list:
            self.assertEqual(call.kwargs['expected_digest'], self.files[call.args[1].name])
        self.remote.upload.assert_called_once_with(STAGE + '/catalog.json', b'{}')
        self.remote.run.assert_called_once()
        self.assertTrue(self.remote.run.call_args.args[0].endswith(' qa-stage'))
        self.assertEqual(json.loads(self.remote.run.call_args.kwargs['data']),
                         dict(edition='no-root', release='v1.2.3', stage=STAGE, catalogSha256=QA['digest'](b'{}')))

    @patch('cytv.root_staging.create', return_value=STAGE)
    @patch('cytv.single_tile_setup.app_metadata')
    def test_stage_triple_requires_four_distinct_assets_before_upload(self, metadata, create):
        metadata.side_effect = self.info
        target = self.catalog['releases']['no-root-720p']
        target['supervisor'] = 4
        overlay = dict(self.asset('overlay-720p'), name='overlay', application='click.cytv.overlay',
                       version=self.pin['versions']['home'])
        target['components'].insert(0, overlay)
        self.remote.run.return_value = json.dumps(dict(returnValue=True, result=dict(
            state='ready', edition='no-root', release='v1.2.3', expiresIn=300)))
        with patch.dict(overlay, sha256=self.catalog['engine']['sha256']):
            with self.assertRaisesRegex(ValueError, 'distinct signed assets'):
                QA['transfer'](self.installer, self.folder, b'{}', self.catalog, None)
        create.assert_not_called()
        self.remote.upload_file.assert_not_called()
        with redirect_stdout(io.StringIO()):
            QA['transfer'](self.installer, self.folder, b'{}', self.catalog, None)
        self.assertEqual([call.args[1].name for call in self.remote.upload_file.call_args_list],
                         ['engine', 'overlay-720p', 'home-720p', 'helper-720p'])
        self.remote.upload.assert_called_once_with(STAGE + '/catalog.json', b'{}')
        self.assertTrue(self.remote.run.call_args.args[0].endswith(' qa-stage'))

    @patch('cytv.root_staging.retire')
    @patch('cytv.single_tile_setup.app_metadata')
    def test_cancel_keeps_unconfirmed_transfer(self, metadata, retire):
        metadata.side_effect = self.info
        self.remote.run.return_value = '{"returnValue":false}'
        with self.assertRaisesRegex(ValueError, 'did not confirm'):
            QA['transfer'](self.installer, self.folder, b'{}', self.catalog, STAGE)
        retire.assert_not_called()
        self.assertTrue(self.remote.run.call_args.args[0].endswith(' qa-cancel'))
        self.assertEqual(json.loads(self.remote.run.call_args.kwargs['data']), {'stage': STAGE})


class OriginalCandidateQA(unittest.TestCase):
    def fixture(self, edition):
        ids = QA['ORIGINAL'][edition]
        installer = Mock()
        installer.installed_apps.return_value = [{'id': app} for app in ids.values() if app]
        installer.installed_apps.return_value.append({'id': QA['ORIGINAL_SYSTEM']})
        catalog = dict(schema=1, releases={}, engine=dict(sha256='a'*64, size=1, url='https://invalid/engine'))
        for suffix in ('', '-720p'):
            catalog['releases'][edition+suffix] = dict(
                edition=edition, release='v2.0.0', components=[
                    dict(name=name, application=app, version='2.0.0', sha256=str(i)*64,
                         url='https://invalid/'+name+suffix, size=1)
                    for i,(name,app) in enumerate(ids.items())])
        return installer, catalog

    @staticmethod
    def info(_, app):
        return dict(id=app, resolution='1280x720', version='1.0.0')

    @patch('cytv.root_staging.create', return_value=STAGE)
    @patch('cytv.single_tile_setup.app_metadata')
    def test_selects_only_the_requested_original_edition(self, metadata, create):
        metadata.side_effect = self.info
        for edition, ids in QA['ORIGINAL'].items():
            with self.subTest(edition=edition):
                installer, catalog = self.fixture(edition)
                installer.remote.run.return_value = json.dumps(dict(returnValue=True, result=dict(
                    state='ready', edition=edition, release='v2.0.0', expiresIn=300)))
                with redirect_stdout(io.StringIO()):
                    QA['transfer'](installer, ROOT, b'{}', catalog, None, edition)
                remote = installer.remote
                self.assertEqual([x.args[1].name for x in remote.upload_file.call_args_list],
                                 ['engine']+[name+'-720p' for name in ids])
                remote.run.assert_called_once()
                self.assertTrue(remote.run.call_args.args[0].endswith(' qa-stage'))
                self.assertEqual(json.loads(remote.run.call_args.kwargs['data'])['edition'],edition)

    @patch('cytv.single_tile_setup.app_metadata')
    def test_rejects_mixed_incomplete_and_non_advancing(self, metadata):
        metadata.side_effect = self.info
        for edition in QA['ORIGINAL']:
            for change in ('mixed','missing','equal','downgrade','wrong-channel'):
                installer, catalog = self.fixture(edition)
                items = catalog['releases'][edition+'-720p']['components']
                if change == 'mixed':
                    installer.installed_apps.return_value.append({'id':'click.cytv.overlay'})
                elif change == 'missing':
                    installer.installed_apps.return_value.pop()
                elif change == 'equal':
                    for c in items:
                        c['version']='1.0.0'
                elif change == 'downgrade':
                    items[0]['version']='0.9.9'
                else:
                    catalog['schema']=2
                with self.subTest(edition=edition,change=change), self.assertRaises(ValueError):
                    QA['transfer'](installer, ROOT, b'{}', catalog, None, edition)
                installer.remote.upload_file.assert_not_called()
