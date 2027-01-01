"""Fresh click.cytv delivery must not enter the managed pairing path."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import no_root_observer as observer, unified_no_root as unified
from cytv.errors import UserError
from tests.cytv.test_unified_packages import member


class UnifiedDelivery(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.i = Mock(payload=self.root, profile={'edition':'no-root'}, tv_info={}, _root_handoff=None)
        self.i.store.pending.return_value = None
        self.i.installed_apps.return_value = []
        self.i.continue_no_root.return_value = {'maintained':'no-root'}
        directory = self.root/'unified-no-root'
        directory.mkdir()
        ids = unified.ids
        files = {name:member(resolution) for resolution, name in ids.GRAPHICS.items()}
        files['helper.ipk'] = member()
        manifest = dict(schema=1, home=ids.HOME, helper=ids.HELPER, graphics=ids.GRAPHICS,
                        home_version=ids.HOME_VERSION, helper_version=ids.HELPER_VERSION,
                        files={k:hashlib.sha256(v).hexdigest() for k,v in files.items()})
        files['manifest.json'] = json.dumps(manifest).encode()
        for name, raw in files.items():
            (directory/name).write_bytes(raw)
        self.i.manifest = dict(unified_no_root=True, files={
            'unified-no-root/'+k:hashlib.sha256(v).hexdigest() for k,v in files.items()})

    def test_conflict_precedes_package_submission(self):
        for app in unified.CONFLICTS:
            self.i.installed_apps.return_value = [{'id':app}]
            with self.subTest(app=app), self.assertRaises(UserError):
                unified.install(self.i, Mock(), Mock(), True)
        self.i.preflight.assert_not_called()
        self.i.outcome.begin.assert_not_called()

    def test_unchanged_shared_bytes_and_no_host_credentials(self):
        for root in (False, True):
            if root:
                self.i.profile['connection'] = 'root-ssh'
                self.i._read_root_handoff.return_value = None
            for resolution, filename in unified.ids.GRAPHICS.items():
                with self.subTest(root=root, resolution=resolution), patch.object(unified.graphics, 'probe', return_value=resolution), \
                        patch.object(unified.graphics, 'popup_resolution', return_value=resolution), \
                        patch.object(unified.storage, 'install', return_value=False), patch.object(observer, 'begin') as begin:
                    self.assertTrue(unified.install(self.i, Mock(), Mock(), True))
                    args = begin.call_args.args
                    self.assertEqual(args[2]['launcher.ipk'], (self.root/'unified-no-root'/filename).read_bytes())
                    self.assertEqual(args[5], {})
                    plan = observer.make_plan('a'*32, 'b'*32, 'install', args[2], args[3],
                                              root_ssh=root, maintenance=begin.call_args.kwargs['maintenance'])
                    self.assertEqual(tuple(s['app'] for s in plan['slots']), unified.PAIR)
                    source = observer._source_for_plan(plan, root)
                    self.assertIn('var configSteps=[];', source)
                    self.assertEqual(hashlib.sha256(source.encode()).hexdigest(), plan['source_sha256'])

    def test_recheck_after_confirmation_and_refuse_changed_bytes(self):
        self.i.installed_apps.side_effect = [[], [{'id':unified.ids.HELPER}]]
        with patch.object(unified.graphics, 'probe', return_value='1920x1080'), \
                patch.object(unified.storage,'install',return_value=False), self.assertRaises(UserError):
            unified.install(self.i, Mock(), Mock(), True)
        self.i.outcome.begin.assert_not_called()
        (self.root/'unified-no-root/helper.ipk').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            unified.packages(self.i,'1920x1080')


def split_fixture(app, resolution=None, *, extra=None, **changes):
    from cytv import package, package_identity as ids
    helper, overlay = app == ids.HELPER, app == ids.HOME_OVERLAY
    service = None if overlay else ids.HELPER_SERVICE if helper else ids.HOME_SERVICE
    version = ids.HELPER_VERSION if helper else ids.HOME_VERSION
    base = 'usr/palm/applications/' + app + '/'
    info = dict(id=app, version=version, cytvTripleOTA=1, cytvSplitOverlay=1)
    if not overlay:
        info['cytvTwoPackage'] = True
    content = {}
    if service:
        folder = 'usr/palm/services/' + service + '/'
        content[folder + 'services.json'] = json.dumps(dict(id=service)).encode()
        content[folder + 'package.json'] = json.dumps(dict(name=service, main='service.js', version=version)).encode()
        content[folder + 'service.js'] = b'fixture'
    if not helper:
        info.update(transparent=overlay, resolution=resolution, visible=not overlay,
                    defaultWindowType='overlay' if overlay else 'card')
        content[base + 'apps.js'] = b'window.TV_APPS = {apps:[],inputs:[]};\n'
        content[base + ('split-overlay.js' if overlay else 'split-card.js')] = b'fixture'
    info.update(changes)
    content[base + 'appinfo.json'] = json.dumps(info).encode()
    content['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(dict(
        id=app, app=app, services=[service] if service else [], version=version)).encode()
    content.update(extra or {})
    return package.ipk(app, version, content, architecture='arm' if helper else 'all')


class SplitDesktop(unittest.TestCase):
    def setUp(self):
        import runpy
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.i = Mock(payload=self.root, profile={'edition':'no-root'}, tv_info={}, _root_handoff=None)
        self.i.store.pending.return_value = None
        self.i.installed_apps.return_value = []
        self.i.continue_no_root.return_value = {'maintained':'no-root'}
        ids = unified.ids
        files = {name:split_fixture(app, resolution)
                 for app, graphics in [(ids.HOME, ids.GRAPHICS), (ids.HOME_OVERLAY, ids.OVERLAY_GRAPHICS)]
                 for resolution, name in graphics.items()}
        files['helper.ipk'] = split_fixture(ids.HELPER)
        stage = runpy.run_path(str(Path(__file__).resolve().parents[2]/'scripts/build-cytv.py'))['stage_unified_no_root_packages']
        with patch('homebrew.split_no_root.unified_packages', return_value=files.items()):
            directory = stage(self.root, split=True)
        self.i.manifest = dict(unified_no_root=True, files={
            'unified-no-root/'+p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()})
        self.enterContext(patch.object(unified.graphics, 'probe', return_value='1920x1080'))
        self.enterContext(patch.object(unified.graphics, 'popup_resolution', side_effect=lambda r,*args:r))
        self.enterContext(patch.object(unified.storage, 'install', return_value=False))
        self.begin = self.enterContext(patch.object(observer, 'begin'))

    def test_split_plan_is_ordered_with_no_activation_or_private_state(self):
        for resolution in unified.ids.GRAPHICS:
            for root in (False, True):
                self.i.profile['connection'] = 'root-ssh' if root else 'developer-mode'
                self.i._read_root_handoff.return_value = None
                unified.graphics.probe.return_value = resolution
                self.assertTrue(unified.install(self.i, Mock(), Mock(), True))
                bundles, versions, expected, config = self.begin.call_args.args[2:]
                self.assertEqual(list(bundles), unified.TRIPLE_FILES)
                self.assertEqual(tuple(versions), unified.TRIPLE)
                self.assertFalse(any('/state/' in p for p in expected))
                self.assertEqual(config, {})
                plan = observer.make_plan('a'*32, 'b'*32, 'install', bundles, versions, root_ssh=root,
                                          maintenance=self.begin.call_args.kwargs['maintenance'])
                self.assertEqual(tuple(s['app'] for s in plan['slots']), unified.TRIPLE)
                self.assertIn('var configSteps=[];', observer._source_for_plan(plan, root))
                self.assertEqual(bundles['overlay.ipk'], (self.root/'unified-no-root'/unified.ids.OVERLAY_GRAPHICS[resolution]).read_bytes())

    def test_split_archive_must_be_unpersonalized_compatible_and_service_free(self):
        app = unified.ids.HOME_OVERLAY
        base = 'usr/palm/applications/' + app + '/'
        for changes in (dict(defaultWindowType='popup'), dict(visible=True), dict(cytvTripleOTA=True),
                        dict(cytvPairOTA=1), dict(extra={base+'apps.js':b'private'}),
                        dict(extra={'usr/palm/services/foreign/service.js':b'bad'})):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                unified.verify_split_package('overlay.ipk', split_fixture(app, '1920x1080', **changes))

    @patch('cytv.single_tile_setup.app_metadata')
    @patch.object(observer, 'files_match')
    def test_only_exact_split_can_repair_missing_panel(self, files_match, metadata):
        ids = unified.ids
        self.i.installed_apps.return_value = [dict(id=app) for app in unified.PAIR]
        markers = {}
        for app, bundle in zip(unified.TRIPLE, unified.packages(self.i,'1920x1080')[0].values()):
            markers[app] = json.loads(unified.package.data_files(bundle)['usr/palm/applications/'+app+'/appinfo.json'])
        metadata.side_effect = lambda _,app:markers[app]
        with patch.dict(markers[ids.HOME],cytvPairOTA=1), self.assertRaises(UserError):
            unified.install(self.i, Mock(), Mock(), True)
        with patch.object(observer, 'files_match', side_effect=UserError('source changed')), self.assertRaises(UserError):
            unified.install(self.i, Mock(), Mock(), True)
        self.begin.assert_not_called()
        self.assertTrue(unified.install(self.i, Mock(), Mock(), True))
        self.assertEqual(self.begin.call_args.kwargs['maintenance'], ['overlay.ipk'])
        self.assertEqual(set(self.begin.call_args.args[2]), {'overlay.ipk'})
        self.assertEqual(set(self.begin.call_args.args[3]), {ids.HOME_OVERLAY})
        self.assertEqual(files_match.call_count,4)
        self.assertTrue(self.i.tv_info['overlay_repaired'])
        self.i.profile['connection'] = 'root-ssh'
        with self.assertRaises(UserError):
            unified.require_pair_updates(self.i)
        self.i.installed_apps.return_value.append(dict(id=ids.HOME_OVERLAY))
        unified.require_pair_updates(self.i)
        with patch.dict(markers[ids.HOME_OVERLAY],resolution='1280x720'), self.assertRaises(UserError):
            unified.require_pair_updates(self.i)
