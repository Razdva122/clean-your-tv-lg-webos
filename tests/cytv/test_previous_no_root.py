"""Original-ID managed No-root may prepare System without replacing Home."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import operations, package, package_identity as ids, previous_no_root as old
from cytv import single_tile_setup, state, unified_no_root
from cytv.errors import UserError


class PreviousNoRoot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.store = state.Store(self.base / 'state')
        self.profile = state.target('192.0.2.7', 'no-root', connection='root-ssh')
        self.store.save(self.profile)
        (self.store.device_path(self.profile) / 'known_hosts').write_text('external connector pin')
        app = old.OLD[ids.SYSTEM_UPDATER]
        info = json.dumps(dict(id=app, version='1.0.0')).encode()
        files = {'setup-system-updater.py': b'# setup', 'system_updater/bootstrap.py': b'# bootstrap',
                 'system-updater.ipk': package.ipk(app, '1.0.0', {'usr/palm/applications/'+app+'/appinfo.json':info})}
        files['bundle.json'] = json.dumps(dict(schema=1, supervisor=1, files={
            key:hashlib.sha256(raw).hexdigest() for key, raw in files.items()})).encode()
        manifest = dict(canonical_root=True, unified_no_root=True, files={})
        for name, raw in files.items():
            path = self.base / 'original-updater' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            manifest['files']['original-updater/'+name] = hashlib.sha256(raw).hexdigest()
        self.apps = [dict(id=app, version='1.0.0') for app in sorted(old.REQUIRED)]
        self.marker = 'root-ssh'
        self.remote = Mock()
        self.remote.luna.side_effect = self.luna
        self.remote.run.side_effect = self.run_tv
        self.installer = operations.Installer(self.remote, self.store, self.profile, self.base, manifest, lambda _: None)
        self.installer._python = Mock(return_value='/usr/bin/python3')

    def luna(self, name, args, **kwargs):
        if name.endswith('/listApps'):
            return dict(apps=self.apps, returnValue=True)
        if name.endswith('/status'):
            return dict(returnValue=True, status={'apps':[]})
        if name.endswith('/getAppInfo'):
            return dict(returnValue=True, appInfo=dict(id=args['id'], folderPath=operations.BASE+'/applications/'+args['id']))
        self.fail(name)

    def run_tv(self, command, **kwargs):
        if '/apps.js' in command:
            self.assertIn('/applications/'+old.HOME+'/apps.js', command)
            return self.marker
        if 'CYTV_FRESH_ROOT' in command:
            return 'CYTV_FRESH_ROOT'
        if 'printf absent' in command:
            return 'absent'
        if 'CYTV_SYSTEM_ROOT_READY' in command:
            return 'CYTV_SYSTEM_ROOT_READY'
        if 'CYTV_PYTHON_READY' in command:
            return 'CYTV_PYTHON_READY'
        if 'setup-system-updater.py' in command:
            self.assertIn('no-root', command)
            self.assertNotIn('--setup-id', command)
            return json.dumps({'installed': True})
        return ''

    def test_prepare_original_supervisor_only(self):
        with (patch.object(operations, 'HOME', ids.HOME), patch.object(package, 'ROOT_APP', ids.ROOT_HOME),
              patch('cytv.storage.install'), patch('cytv.root_staging.create', return_value='/tmp/cytv-system-updater-'+'a'*32),
              patch('cytv.root_staging.create_parents'), patch('cytv.root_staging.retire')):
            self.assertTrue(unified_no_root.require_current_owner(self.installer, 'enable-system-updates'))
            result = self.installer.enable_system_updates(previous_no_root=True)
        self.assertTrue(result['installed'])
        self.assertIsNone(self.store.pending(self.profile))
        sent = [call.args[0].split('/')[-1] for call in self.remote.upload.call_args_list]
        self.assertEqual([name for name in sent if name.endswith('.ipk')], ['system-updater.ipk'])

    def test_unrelated_or_incomplete_families_blocked(self):
        for other in (ids.HOME, old.HOME, 'com.cleanyourtv.root.preview', 'io.github.razdva122.cytvhome',
                      'com.cleanyourtv.system.updater', 'click.cytv.future'):
            self.assertFalse(old.admit(self.installer, self.apps+[dict(id=other, version='1.0.0')]))
        for row in self.apps:
            self.assertFalse(old.admit(self.installer, [app for app in self.apps if app != row]))
        self.installer.profile = state.target('192.0.2.7', 'no-root')
        self.assertFalse(old.admit(self.installer, self.apps))

    def test_transport_marker_cannot_open_an_old_catalog(self):
        with patch.object(operations, 'HOME', ids.HOME):
            with self.assertRaises(ValueError):
                single_tile_setup.read_app_file(self.installer, old.HOME, 'apps.js', inventory=True)
            for marker in ('developer-mode', 'unknown', ''):
                self.marker = marker
                with self.assertRaises(UserError):
                    self.installer.enable_system_updates(previous_no_root=True)
        self.remote.upload.assert_not_called()
        self.assertIsNone(self.store.pending(self.profile))

    def test_existing_recovery_or_changed_inventory_never_uploads(self):
        with patch.object(self.installer, 'installed_apps', side_effect=[self.apps, self.apps[:-1]]):
            with self.assertRaises(UserError):
                self.installer.enable_system_updates(previous_no_root=True)
        before = self.store.request_clean_removal(self.profile)
        with self.assertRaises(UserError):
            self.installer.enable_system_updates(previous_no_root=True)
        self.assertEqual(self.store.pending(self.profile), before)
        self.remote.upload.assert_not_called()
