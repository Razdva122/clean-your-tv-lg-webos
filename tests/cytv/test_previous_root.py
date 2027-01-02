"""Desktop bound IDs, original signed System updates, no destructive fallback."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import cli, package, package_identity as ids, previous_root as old
from cytv import root_pc_update as pc, root_profile_inspector, state, unified_no_root
from cytv.errors import UserError


class PreviousRoot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = tmp.name
        self.store = state.Store(tmp.name)
        self.profile = state.target('192.0.2.55', 'root')
        self.store.save(self.profile)
        self.folder = self.store.device_path(self.profile)
        (self.folder / 'known_hosts').write_text('external connector pin')
        self.apps = [{'id': name} for name in old.REQUIRED]
        self.remote = Mock()
        self.remote.luna.side_effect = self.luna
        self.snapshot = dict(schema=1, config={}, inventory={'apps': [], 'inputs': []},
                             settings={'tvhome.language':'ru', 'tvhome.layout':'PRIVATE'})
        self.source = '0.32.0'
        self.offer = dict(edition='root', release='v1.41.0', canInstall=True,
                          components=[dict(name='root', installed=self.source, version='0.35.0')])
        self.tx = dict(id='a'*32, edition='root', release='v1.41.0', phase='complete',
                       homeResumePhase='complete', homeResume={'status':'restored'})
        self.status = Mock(side_effect=self.reply)
        self.lines = []
        self.pending = self.store.request_clean_removal(self.profile)
        self.old = (self.folder / 'operation.json').read_bytes()

    def luna(self, name, args, **kwargs):
        if name.endswith('/listApps'):
            return dict(returnValue=True, apps=self.apps)
        if name.endswith('/status'):
            return dict(returnValue=True, status={'apps':[]})
        if name.endswith('/getAppInfo'):
            self.assertEqual(args, dict(id=old.HOME))
            return dict(returnValue=True, appInfo=dict(id=old.HOME, type='web', main='index.html',
                        systemUpdateProtocol=1, version=self.source,
                        folderPath=pc.BASE + '/applications/' + old.HOME))
        if name.endswith('/launch'):
            self.assertEqual(args, dict(id=old.HOME))
            return dict(returnValue=True)
        self.fail(name)

    def reply(self, installer, method, data=None):
        self.assertEqual(pc._app(installer), old.HOME)
        if method == 'status':
            return None
        if method == 'check':
            return self.offer
        self.assertEqual(method, 'install')
        self.assertEqual(data, dict(edition='root', release=self.offer['release'], profile=self.snapshot))
        self.assertIsNone(self.store.pending(self.profile))
        self.source = '0.35.0'
        return self.tx

    def execute(self, answers=(), *, noninteractive=False):
        replies = iter(answers)
        with (patch.object(package, 'ROOT_APP', ids.ROOT_HOME),
              patch.object(package, 'verify_payload', return_value=dict(canonical_root=True, files={})),
              patch.object(cli.Installer, 'native_root_present', return_value=False),
              patch.object(pc, '_supervisor_present', return_value=True),
              patch.object(pc, '_status_call', self.status),
              patch.object(root_profile_inspector, '_call_home_function', return_value=self.snapshot)):
            args = ['update-root', '--edition', 'root', '--data-dir', self.directory, '--language', 'en']
            if noninteractive:
                args.extend(['--yes', '--non-interactive'])
            code = cli.main(args, write=self.lines.append, ask=lambda _: next(replies),
                            connect=Mock(return_value=self.remote))
        self.assertNotIn('PRIVATE', str(self.lines))
        return code

    def test_explicit_update_archives_only_the_unstarted_request(self):
        self.assertEqual(self.execute(['y','y']), 0, self.lines)
        self.assertEqual([x.args[1] for x in self.status.call_args_list], ['status','check','install'])
        self.assertEqual(next(self.folder.glob('cancelled-request-*.json')).read_bytes(), self.old)
        self.assertFalse((self.folder / 'clean-removal.json').exists())

    def test_declined_update_keeps_original_request(self):
        self.assertEqual(self.execute(['y','n']), 130, self.lines)
        self.assertEqual((self.folder / 'operation.json').read_bytes(), self.old)
        self.assertEqual([x.args[1] for x in self.status.call_args_list], ['status','check'])

    def test_yes_cannot_cancel_removal(self):
        self.assertNotEqual(self.execute(noninteractive=True), 0)
        self.assertEqual((self.folder / 'operation.json').read_bytes(), self.old)
        self.assertNotIn('install', [x.args[1] for x in self.status.call_args_list])

    def test_inherited_or_started_cleanup_is_never_an_update(self):
        for extra in (dict(previous={}), dict(product_payload='/tmp/old'), dict(connection_pending=True),
                      dict(stage='removing'), dict(product_operation='b'*32), dict(root_reinstall_payload='a'*64)):
            self.assertFalse(old.unstarted(dict(self.pending, **extra)))
        self.store.checkpoint(self.profile, stage='removing')
        self.assertEqual(self.execute(), 2)
        self.status.assert_not_called()

    def test_unavailable_offer_preserves_request(self):
        self.offer['canInstall'] = False
        self.assertEqual(self.execute(), 2)
        self.assertEqual((self.folder / 'operation.json').read_bytes(), self.old)

    def test_mixed_or_duplicate_inventory_refused(self):
        for name in (old.HOME, ids.ROOT_HOME, ids.HOME, 'com.local.nativehome', 'click.cytv.unknown'):
            self.assertFalse(old.own_set(self.apps + [{'id':name}]))
        self.assertFalse(old.own_set(self.apps[:-1]))
        setup = [a for a in self.apps if a['id'] != old.OLD[ids.SYSTEM_UPDATER]]
        self.assertTrue(old.own_set(setup, setup=True))
        self.assertFalse(old.own_set(self.apps, setup=True))
        installer = Mock(tv_info={}, profile=self.profile)
        installer.installed_apps.return_value = self.apps
        for command in ('uninstall','install','restore','recover','enable-system-updates'):
            with self.assertRaises(UserError):
                unified_no_root.require_current_owner(installer,command)
