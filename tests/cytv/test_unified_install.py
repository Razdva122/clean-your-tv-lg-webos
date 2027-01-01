"""Fresh click.cytv delivery must not enter the managed pairing path."""
import hashlib
import os
import shutil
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


@unittest.skipUnless(os.name == 'posix' and shutil.which('node'), 'POSIX TV filesystem')
class RetainedPair(unittest.TestCase):
    def setUp(self):
        import subprocess
        from cytv import no_root_cleanup as cleanup, operations, state
        from homebrew.transition.identity import bind_current
        from tests.cytv.test_no_root_simple_removal import Remote

        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.base = root / 'developer/apps/usr/palm'
        self.helper = self.base / 'applications' / unified.ids.HELPER / 'state'
        self.service = self.base / 'services' / unified.ids.HOME_SERVICE
        self.helper.mkdir(parents=True)
        self.service.mkdir(parents=True)
        self.enterContext(patch.object(cleanup, 'APPS', (*reversed(unified.PAIR), *cleanup.APPS[2:])))
        self.enterContext(patch.object(cleanup, 'PRIVATE_CLEANUP_PROGRAM',
                                       bind_current(cleanup.PRIVATE_CLEANUP_PROGRAM.encode()).decode()))
        self.i = operations.Installer.__new__(operations.Installer)
        self.i.store = state.Store(root / 'host')
        self.i.profile = state.target('tv.local', 'no-root')
        self.i.remote = Remote(root)
        self.i._check_root_routing = Mock()
        self.i.installed_apps = Mock(return_value=[])
        node = self.i.remote.run

        def run(command, **kwargs):
            if command == '/usr/bin/node':
                return node(command, **kwargs)
            return subprocess.check_output(['sh', '-c', command.replace(operations.BASE, str(self.base))], text=True)
        self.i.remote.run = run

    def complete(self, terminals=unified.PAIR):
        store, profile = self.i.store, self.i.profile
        store.request_clean_removal(profile)
        store.checkpoint(profile, stage='verified-clean', removals=dict.fromkeys(terminals, 'terminal'),
                         result=dict(removed=True, verified_clean=True, empty_helper_dirs_retained=True,
                                     empty_service_dirs_retained=True))
        store.finish_clean_removal(profile)

    def test_requires_receipt_and_rechecks_after_confirmation(self):
        with self.assertRaises(UserError):
            unified.require_clean(self.i)
        self.complete()
        unified.require_clean(self.i)
        self.i._check_root_routing.assert_called_once()
        (self.helper / 'late').touch()
        with self.assertRaises(UserError):
            unified.require_clean(self.i)
        self.assertTrue((self.helper / 'late').exists())

    def test_symlink_and_registered_app_still_block(self):
        self.complete()
        (self.service / 'link').symlink_to(self.helper)
        with self.assertRaises(UserError):
            unified.require_clean(self.i)
        (self.service / 'link').unlink()
        app = unified.ids.HELPER
        self.i.remote.sam[app] = dict(returnValue=True, appInfo=dict(
            id=app, folderPath='/media/developer/apps/usr/palm/applications/' + app))
        with self.assertRaises(UserError):
            unified.require_clean(self.i)

    def test_each_retained_slot_requires_its_own_terminal(self):
        self.complete([unified.ids.HELPER])
        with self.assertRaises(UserError):
            unified.require_clean(self.i)
        self.service.rmdir()
        unified.require_clean(self.i)

    def test_no_new_category_or_other_package(self):
        self.complete()
        package = self.base / 'packages' / unified.ids.HOME
        package.mkdir(parents=True)
        with self.assertRaises(UserError):
            unified.require_clean(self.i)
        package.rmdir()
        (self.base / 'applications' / unified.ids.ROOT_HOME).mkdir()
        with self.assertRaises(UserError):
            unified.require_clean(self.i)
