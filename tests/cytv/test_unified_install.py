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
