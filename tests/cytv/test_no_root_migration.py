"""Public old archives and private on-TV migration state are independent proofs."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import no_root_migration as migration, no_root_observer as observer, package, package_identity as ids
from cytv.errors import UserError


def archive(app, version):
    home = app == ids.HOME
    service = ids.HOME_SERVICE if home else ids.HELPER_SERVICE
    info = dict(id=app, version=version, main='index.html' if home else 'detach', cytvTwoPackage=True, cytvPairOTA=1)
    prefix = 'usr/palm/applications/' + app + '/'
    if home:
        info.update(resolution='1920x1080')
        scripts = ['user-data.js', 'browser-profile.js', 'profile-bootstrap.js', 'index.html', 'app.js']
    else:
        scripts = ['detach', 'native.js', 'relay', 'file-pair.js', 'pair-store.js']
    files = {prefix + item: b'fixture' for item in scripts}
    sp = 'usr/palm/services/' + service + '/'
    files[sp + 'services.json'] = json.dumps(dict(id=service)).encode()
    files[sp + 'package.json'] = json.dumps(dict(name=service, main='service.js', version=version)).encode()
    files[sp + 'service.js'] = b'fixture'
    if home:
        files[prefix + 'apps.js'] = b'window.TV_APPS = {apps:[],inputs:[]};\n'
    files[prefix + 'appinfo.json'] = json.dumps(info).encode()
    files['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(dict(
        id=app, app=app, services=[service], version=version)).encode()
    return package.ipk(app, version, files, architecture='all' if home else 'arm')


class OldPair(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        files = {'launcher.ipk': archive(ids.HOME, '1.29.0'), 'helper.ipk': archive(ids.HELPER, '0.11.31'),
                 'launcher-720p.ipk': b'unused'}
        manifest = dict(schema=1, home=ids.HOME, helper=ids.HELPER, graphics=ids.GRAPHICS,
                        home_version='1.29.0', helper_version='0.11.31',
                        files={k:migration.sha(v) for k,v in files.items()})
        for name, raw in files.items():
            (self.root/name).write_bytes(raw)
        (self.root/'manifest.json').write_text(json.dumps(manifest))
        self.versions = {ids.HOME:ids.HOME_VERSION, ids.HOME_OVERLAY:ids.HOME_VERSION, ids.HELPER:ids.HELPER_VERSION}

    def test_baseline_requires_matching_versions_resolution_and_digest(self):
        source = migration.baseline(self.root, '1920x1080', self.versions)
        self.assertEqual(tuple(source), migration.PAIR)
        with self.assertRaises(UserError):
            migration.baseline(self.root, '1920x1080', {**self.versions,ids.HELPER:'0.11.31'})
        with self.assertRaises(UserError):
            migration.baseline(self.root, '1280x720', self.versions)
        (self.root/'helper.ipk').write_bytes(b'tampered')
        with self.assertRaises(UserError):
            migration.baseline(self.root, '1920x1080', self.versions)

    def test_explicit_migration_uses_bound_baseline_and_no_activation(self):
        i = Mock(profile={'edition':'no-root'}, tv_info={'graphics_resolution':'1920x1080'})
        i.remote.run.return_value = 'CYTV_EXACT_TREE'
        i.store.saved_profile.return_value = i.profile
        i.store.pending.return_value = None
        i.installed_apps.return_value = [dict(id=app) for app in migration.PAIR]
        i.read_eim.return_value = False
        i.helper_state.return_value = 'stopped'
        i.continue_no_root.return_value = {'maintained':'no-root'}
        bundles = {name:name.encode() for name in migration.ORDER}
        versions = {ids.HOME:'1.29.0', ids.HELPER:'0.11.31'}
        self.enterContext(patch('cytv.single_tile_setup.app_metadata', side_effect=lambda i,a,*,migration_catalog:dict(version=versions[a])))
        self.enterContext(patch.object(migration, 'selected_packages', return_value=(bundles,self.versions,{})))
        budget = self.enterContext(patch.object(migration.storage, 'install', return_value=False))
        self.enterContext(patch.object(migration, 'mutable', return_value='b'*64))
        self.enterContext(patch.object(migration.prompts, 'confirm', return_value=True))
        capture = self.enterContext(patch.object(migration, 'capture', return_value={'home':{},'browser':{}}))
        begin = self.enterContext(patch.object(observer,'begin'))
        with patch.object(observer, 'files_match', side_effect=UserError('source changed')), self.assertRaises(UserError):
            migration.start(i, self.root, Mock(), Mock())
        begin.assert_not_called()
        capture.assert_not_called()
        with patch.object(observer, 'files_match') as verify:
            self.assertTrue(migration.start(i, self.root, Mock(), Mock()))
            self.assertEqual(verify.call_count,4)
        args, kwargs = begin.call_args
        self.assertEqual(budget.call_args.args[1], {**bundles,'prior-home.ipk':(self.root/'launcher.ipk').read_bytes()})
        self.assertEqual(args[5],{})
        self.assertEqual(kwargs['maintenance'],['overlay.ipk','launcher.ipk','helper.ipk'])
        self.assertEqual(kwargs['migration']['snapshot'],capture.return_value)
        self.assertEqual(set(kwargs['migration']['prior']),set(migration.PAIR))
        for digest,root in ((None,False),('a'*64,True)):
            with self.assertRaises(UserError):
                observer.make_plan('a'*32,'b'*32,'install',bundles,self.versions,maintenance=migration.ORDER,
                                   migration_sha256=digest,root_ssh=root)

    def test_changed_profile_prevents_home_submission(self):
        i = Mock(profile={'edition':'no-root'})
        i.installed_apps.return_value = [dict(id=app) for app in migration.TRIPLE]
        i.read_eim.return_value = False
        i.helper_state.return_value = 'stale'
        m = dict(prior={ids.HOME:dict(version='1.29.0')},snapshot={'home':{}},mutable='d'*64)
        with patch.object(migration,'verify_original'), patch.object(migration,'capture',return_value={}), \
                patch.object(migration,'mutable') as state, self.assertRaises(UserError):
            migration.before_slot(i,dict(migration=m,plan={}),1)
        state.assert_not_called()


@unittest.skipIf(os.name=='nt' or os.getuid()==0,'Developer Mode requires POSIX non-root ownership')
class MutableState(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.temp = self.root/'private'/'operations'/('a'*32)
        self.temp.mkdir(parents=True, mode=0o700)
        palm = self.root/'apps/usr/palm'
        self.helper = palm/'applications'/ids.HELPER/'state'
        service = palm/'services'/ids.HELPER_SERVICE/'state'
        renewal = palm/'services'/ids.HOME_SERVICE/'state'
        for directory in (self.helper,service,renewal):
            directory.mkdir(parents=True)
        self.key = self.helper/'standalone-pair.json'
        self.key.write_text(json.dumps(dict(id='a'*64,key='private-fixture')))
        self.key.chmod(0o600)
        (self.helper/'controller.log').write_text(json.dumps(dict(
            event='manual-pair-screen',state='ready',canarySha256='a'*64)))
        (self.helper/'blocked').write_text('stopped')
        self.gen = self.helper/'stop-generation'
        self.gen.write_text('S'+'d'*32)
        (service/'startup-state.json').write_text('{"enabled":false}')
        self.i = Mock()
        self.i.remote.run.side_effect = self.run_node
        self.op = 'a'*32

    def run_node(self, command, *, data, timeout):
        self.assertEqual(command,'/usr/bin/node')
        proc = subprocess.run(['node'],input=data.replace(b'/media/developer',os.fsencode(self.root)).replace(
            observer.ROOT.encode(), os.fsencode(self.root/'private')),
                              capture_output=True,timeout=timeout)
        self.assertNotIn(b'private-fixture',proc.stdout+proc.stderr)
        proc.check_returncode()
        return proc.stdout.decode()

    def test_local_restore_survives_interruption_and_respects_new_stop(self):
        key = self.key.read_bytes()
        token = migration.mutable(self.i,'inspect')
        for action in ('save','save','ensure'):
            migration.mutable(self.i,action,self.op,token)
        self.key.unlink()
        self.gen.write_text('S'+'e'*32)
        with self.assertRaises(UserError):
            migration.mutable(self.i,'restore',self.op,token)
        self.assertFalse(self.key.exists())
        self.assertEqual(self.gen.read_text(),'S'+'e'*32)
        self.gen.write_text('S'+'d'*32)
        migration.mutable(self.i,'restore',self.op,token)
        self.assertEqual(self.key.read_bytes(),key)
        self.assertEqual(self.key.stat().st_mode & 0o777,0o600)
        migration.mutable(self.i,'retire',self.op,token)
        migration.mutable(self.i,'retire',self.op,token)
        self.assertEqual(list(self.temp.iterdir()),[])
        with self.assertRaises(UserError):
            migration.mutable(self.i,'ensure',self.op,token)

    def test_insecure_key_or_missing_proof_cannot_start(self):
        self.key.chmod(0o644)
        with self.assertRaises(UserError):
            migration.mutable(self.i,'inspect')
        self.key.unlink()
        with self.assertRaises(UserError):
            migration.mutable(self.i,'inspect')


class MigrationSafety(unittest.TestCase):
    def test_cli_must_resolve_pinned_profile_before_ssh(self):
        from cytv import state
        from tests.cytv.test_cli import CLITests
        with tempfile.TemporaryDirectory() as tmp, patch(
             'cytv.cli.package.verify_payload', return_value=dict(canonical_root=True,unified_no_root=True)), \
                patch('cytv.cli.payload_dir',return_value=Path(tmp)), patch('cytv.no_root_migration.start', return_value=False) as start:
            args=['install','--host','tv.local','--edition','no-root','--data-dir',tmp,
                  '--migrate-no-root-from',tmp]
            cli = CLITests()
            profile = state.target('tv.local','no-root')
            store = state.Store(tmp)
            for extra in (['--yes'],[]):
                code,output,calls = cli.run_cli(args+extra,['y']*4)
                self.assertEqual(code,2,output)
                self.assertEqual(calls,[])
            store.save(profile)
            code,output,calls = cli.run_cli(args,['y']*4)
            self.assertEqual(code,2,output)
            self.assertEqual(calls,[])
            (store.device_path(profile)/'known_hosts').write_text('fixture')
            (store.device_path(profile)/'known_hosts').chmod(0o600)
            with patch.object(state.Store,'check_capsule_storage'):
                code,output,calls = cli.run_cli(args,['y']*4,remote=Mock())
            self.assertEqual(code,130,output)
            self.assertEqual(calls[0][0],profile)
            self.assertFalse(calls[0][3]('new-host-key'))
            start.assert_called_once()

    def test_empty_packaged_inventory_is_supported(self):
        profile=dict(home=dict(schema=1,inventory=dict(apps=[],inputs=[])),browser=dict(schema=1))
        with patch('cytv.root_profile_inspector._call_home_function',return_value=profile):
            self.assertEqual(migration.profile_api(Mock(),'capture','1.29.0'),profile)
            profile['home']['inventory']['apps'] = None
            with self.assertRaises(UserError):
                migration.profile_api(Mock(),'capture','1.29.0')

    def test_recovery_verifies_without_rewriting_later_edits(self):
        i=Mock(profile={'edition':'no-root'})
        i.read_eim.return_value=False
        i.helper_state.return_value='stopped'
        op='a'*32
        i.store.pending.return_value=dict(observer_operation=op,migration_profile_claimed=True)
        value=dict(migration=dict(snapshot={'home':{}},mutable='b'*64),
                   plan=dict(operation=op,slots=[{},dict(version='1.30.0')]))
        with patch.object(migration,'mutable') as state, patch.object(migration,'home'), \
                patch.object(migration,'profile_api',return_value={'home':{'changed':True}}) as api, \
                self.assertRaises(UserError):
            migration.finish(i,value)
        api.assert_called_once_with(i,'verify','1.30.0')
        self.assertEqual(state.call_count,1)
        self.assertEqual(state.call_args.args[1],'restore')

    def test_exact_immutable_tree_refuses_unlisted_service(self):
        with tempfile.TemporaryDirectory() as temp:
            dirs = [Path(temp).resolve()/name for name in ('app','service','metadata')]
            paths=[]
            for directory in dirs:
                directory.mkdir()
                (directory/'main').write_text('fixture')
                paths.append((directory/'main').as_posix())
            args = dict(roots=[d.as_posix() for d in dirs],paths=paths)
            def run():
                return subprocess.run(['node'],input='var args='+json.dumps(args)+';\n'+migration.TREE,
                                      capture_output=True,text=True,timeout=10)
            valid = run()
            self.assertEqual(valid.returncode, 0, valid.stderr)
            self.assertEqual(valid.stdout,'CYTV_EXACT_TREE')
            (dirs[1]/'unexpected.js').write_text('extra')
            invalid = run()
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn('migration-tree', invalid.stderr)


class MigrationMetadata(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.multiple('cytv.operations', HOME=ids.HOME, HELPER=ids.HELPER))
        self.i = Mock(profile={'edition': 'no-root'})
        self.rows = [dict(id=app, version=v, folderPath='/media/developer/apps/usr/palm/applications/' + app)
                     for app, v in zip(migration.PAIR, ('1.30.0', '0.11.32'))]
        self.i.installed_apps.return_value = self.rows
        self.i.remote.luna.side_effect = AssertionError('unexpected getAppInfo')

        def manifest(command):
            row = next(r for r in self.rows if r['id'] + '/appinfo.json' in command)
            return json.dumps(dict(id=row['id'], version=row['version'], cytvTwoPackage=True, cytvPairOTA=1))
        self.i.remote.run.side_effect = manifest

    def test_exact_developer_catalog_still_reads_both_manifests(self):
        from cytv.operations import Installer
        self.rows[1]['folderPath'] += '/'
        self.i.installed_apps.side_effect = lambda: Installer.installed_apps(self.i)
        self.i.remote.luna.side_effect = None
        self.i.remote.luna.return_value = dict(returnValue=True, apps=self.rows)
        with patch.object(migration, 'saved_connection', return_value=(self.i.profile, 'pin')):
            ask = Mock(return_value='3')
            self.assertFalse(migration.assisted(self.i, 'pin', ask, Mock()))
            ask.assert_called_once()
        self.assertEqual(self.i.remote.run.call_count, 2)
        self.i.remote.luna.assert_called_once_with('com.webos.applicationManager/dev/listApps', {}, timeout=30)

    def test_malformed_catalog_cannot_prompt_or_read_files(self):
        from cytv.operations import Installer
        self.i.installed_apps.side_effect = lambda: Installer.installed_apps(self.i)
        self.i.remote.luna.side_effect = None
        self.i.remote.luna.return_value = dict(returnValue=True, apps=self.rows + [{}])
        ask = Mock()
        with self.assertRaises(UserError) as err:
            migration.assisted(self.i, 'pin', ask, Mock())
        self.assertEqual(err.exception.reason_code, 'inventory-unavailable')
        self.i.remote.run.assert_not_called()
        ask.assert_not_called()

    def test_catalog_conflicts_cannot_fall_back_to_get_app_info(self):
        from cytv.single_tile_setup import app_metadata
        home = self.rows[0]
        for changes in (dict(appId=ids.HELPER), dict(folderPath=home['folderPath'] + '/..'),
                        dict(folderPath=None), dict(version=''), dict(version='1.29.0')):
            with self.subTest(changes=changes), self.assertRaises(UserError):
                app_metadata(self.i, ids.HOME, migration_catalog=[{**home, **changes}])
        for rows in ([], self.rows * 2, self.rows[1:]):
            with self.subTest(rows=rows), self.assertRaises(UserError):
                app_metadata(self.i, ids.HOME, migration_catalog=rows)
        self.i.remote.luna.assert_not_called()

    def test_partial_catalog_requires_an_independent_verified_path(self):
        from cytv.single_tile_setup import app_metadata
        home = self.rows[0]
        self.i.remote.luna.side_effect = None
        self.i.remote.luna.return_value = dict(returnValue=True, appInfo=home)
        for omitted in ('folderPath', 'version'):
            row = {k: v for k, v in home.items() if k != omitted}
            self.assertEqual(app_metadata(self.i, ids.HOME, migration_catalog=[row])['version'], home['version'])
        self.assertEqual(self.i.remote.luna.call_count, 2)
        self.i.remote.luna.return_value = dict(returnValue=True, appInfo=dict(id=ids.HOME))
        with self.assertRaises(UserError):
            app_metadata(self.i, ids.HOME, migration_catalog=[dict(id=ids.HOME, version=home['version'])])
        self.assertEqual(self.i.remote.run.call_count, 2)

    def test_catalog_does_not_authorize_root_ssh_or_other_workflows(self):
        from cytv.single_tile_setup import app_metadata
        self.i.profile['connection'] = 'root-ssh'
        with self.assertRaises(UserError):
            app_metadata(self.i, ids.HOME, migration_catalog=self.rows)
        self.i.remote.luna.side_effect = None
        self.i.remote.luna.return_value = {}
        with self.assertRaises(UserError):
            app_metadata(self.i, ids.HOME)
        self.i.remote.luna.assert_called_once_with('com.webos.applicationManager/getAppInfo',
                                                   {'id': ids.HOME}, timeout=5)
        self.i.remote.run.assert_not_called()

    def test_slot_rechecks_catalog_before_mutable_state(self):
        prior = {r['id']: dict(version=r['version'], files={}) for r in self.rows}
        self.i.helper_state.return_value = 'stopped'
        self.i.read_eim.return_value = False
        state = dict(migration=dict(prior=prior, mutable='token'), plan={'operation': 'op'})
        self.rows[1]['folderPath'] += '.other'
        with patch.object(migration, 'verify_tree'), patch.object(observer, 'files_match'), \
                patch.object(migration, 'mutable') as mutable, self.assertRaises(UserError) as err:
            migration.before_slot(self.i, state, 0)
        self.assertEqual(err.exception.reason_code, 'migration-helper-location')
        mutable.assert_not_called()

    def test_rollback_rechecks_overlay_and_both_original_packages(self):
        from cytv import no_root_rollback as rollback
        prior = {r['id']: dict(version=r['version'], files={}) for r in self.rows}
        self.rows.append(dict(id=ids.HOME_OVERLAY, version='1.31.0',
                              folderPath='/media/developer/apps/usr/palm/applications/' + ids.HOME_OVERLAY))
        self.i.helper_state.return_value = 'stopped'
        self.i.read_eim.return_value = False
        value = dict(migration=dict(prior=prior), plan=dict(slots=[dict(version='1.31.0')]), expected={})
        reverse = [dict(terminal='success'), dict(terminal='none')]
        with patch.object(migration, 'verify_tree') as tree, patch.object(observer, 'files_match') as hashes, \
                patch.object(observer, 'readback') as read:
            rollback.verify_state(self.i, value, 2, reverse)
            self.assertEqual((tree.call_count, hashes.call_count), (3, 2))
            self.rows[-1]['folderPath'] += '.other'
            with self.assertRaises(UserError) as err:
                rollback.verify_state(self.i, value, 2, reverse)
            self.assertEqual(err.exception.reason_code, 'migration-overlay-location')
            read.assert_called_once_with(self.i, value, 0)

    def test_verified_catalog_cannot_replace_the_manifest_or_file_checks(self):
        prior = {r['id']: dict(version=r['version'], files={}) for r in self.rows}
        with patch.object(migration, 'verify_tree') as tree, patch.object(observer, 'files_match') as hashes:
            migration.verify_original(self.i, prior, migration.PAIR, catalog=self.rows)
            self.assertEqual((tree.call_count, hashes.call_count), (2, 2))
            self.i.remote.run.side_effect = None
            self.i.remote.run.return_value = json.dumps(dict(id=ids.HELPER, version='1.30.0'))
            with self.assertRaises(UserError):
                migration.verify_original(self.i, prior, migration.PAIR, catalog=self.rows)
            self.assertEqual(tree.call_count, 2)

    def test_cleanup_still_requires_exact_location(self):
        from cytv.no_root_cleanup import _exact_developer_app

        installer = Mock()
        info = {'id': ids.HOME}
        installer.remote.luna.return_value = {'returnValue': True, 'appInfo': info}
        self.assertFalse(_exact_developer_app(installer, ids.HOME))
        info['folderPath'] = '/media/developer/apps/usr/palm/applications/' + ids.HOME
        self.assertTrue(_exact_developer_app(installer, ids.HOME))
        info['folderPath'] += '.other'
        with self.assertRaises(UserError) as failure:
            _exact_developer_app(installer, ids.HOME)
        self.assertEqual(failure.exception.reason_code, 'cleanup-check-failed')

    def test_refusal_identifies_component_and_check_without_starting_migration(self):
        from cytv import diagnostics
        from cytv.errors import TVRejected

        store = Mock(diagnostic_pending=None, root=Path(self.enterContext(tempfile.TemporaryDirectory())))
        for app, component in zip(migration.PAIR, ('home', 'helper')):
            for cause, reply in (
                ('rejected', TVRejected('PRIVATE')),
                ('invalid', ValueError('PRIVATE')),
                ('timeout', UserError('PRIVATE', reason_code='operation-timeout')),
                ('unconfirmed', UserError('TV command ended without a confirmed result. Run cytv status.')),
                ('incomplete', {'returnValue': True, 'appInfo': {'id': app}}),
                ('location', {'returnValue': True, 'appInfo': {'id': app, 'folderPath': 'PRIVATE'}}),
                ('manifest', None),
            ):
                with self.subTest(component=component, cause=cause), patch.object(migration, 'start') as start:
                    installer = Mock(profile={'edition': 'no-root'})
                    installer.installed_apps.return_value = [{'id': a} for a in migration.PAIR]

                    def lookup(uri, params, timeout):
                        current = params['id']
                        if current == app and reply is not None:
                            if isinstance(reply, Exception):
                                raise reply
                            return reply
                        return {'returnValue': True, 'appInfo': {
                            'id': current, 'folderPath': '/media/developer/apps/usr/palm/applications/' + current}}

                    installer.remote.luna.side_effect = lookup
                    installer.remote.run.side_effect = [
                        json.dumps({'id': 'PRIVATE' if a == app else a}) for a in migration.PAIR]
                    ask = Mock()
                    with self.assertRaises(UserError) as failure:
                        migration.assisted(installer, 'pin', ask, Mock())
                    path = diagnostics.create_report(store, 'install', installer.profile,
                                                     'install-packages', failure.exception)
                    report = json.loads(path.read_bytes())
                    self.assertEqual(report['reason_code'], f'migration-{component}-{cause}')
                    self.assertNotIn('PRIVATE', json.dumps(report))
                    self.assertEqual(installer.remote.run.call_count,
                                     migration.PAIR.index(app) + int(cause == 'manifest'))
                    ask.assert_not_called()
                    start.assert_not_called()


class GuidedMigration(unittest.TestCase):
    def setUp(self):
        self.i = Mock(profile={'edition':'no-root'})
        self.i.installed_apps.return_value = [dict(id=a) for a in migration.PAIR]
        self.infos = {a:dict(id=a,cytvPairOTA=1,cytvTwoPackage=True,resolution='1920x1080',version=v)
                      for a,v in zip(migration.PAIR,migration.HBC_VERSIONS)}
        self.enterContext(patch('cytv.single_tile_setup.app_metadata',side_effect=lambda _,a,*,migration_catalog:self.infos[a]))
        self.pin = self.enterContext(patch.object(migration,'saved_connection',return_value=(self.i.profile,'pin')))
        self.start = self.enterContext(patch.object(migration,'start',return_value=True))

    def test_exact_published_pair_prompts_before_fetch_or_install(self):
        from cytv.desktop import DesktopConsole
        write = DesktopConsole(Mock())
        self.assertFalse(migration.assisted(self.i,'pin',Mock(return_value='3'),write))
        self.start.assert_not_called()
        self.assertEqual(write.options[0][0],'3')
        ask = Mock(return_value='1')
        self.assertTrue(migration.assisted(self.i,'pin',ask,write))
        self.start.assert_called_once_with(self.i,migration.DOWNLOAD,ask,write)

    def test_no_download_for_hd_or_changed_saved_key(self):
        self.infos[ids.HOME]['resolution'] = '1280x720'
        self.assertFalse(migration.assisted(self.i,'pin',Mock(return_value='1'),Mock()))
        self.start.assert_not_called()
        self.pin.side_effect=[(self.i.profile,'pin'),(self.i.profile,'changed')]
        with self.assertRaises(UserError):
            migration.assisted(self.i,'pin',Mock(side_effect=['2','/original']),Mock())
        self.start.assert_not_called()

    def test_pre_protocol_and_split_pair_cannot_take_migration_path(self):
        self.infos[ids.HOME]['cytvPairOTA'] = True
        with self.assertRaises(UserError):
            migration.assisted(self.i,'pin',Mock(),Mock())
        self.infos[ids.HOME]['cytvSplitOverlay'] = 1
        self.assertIsNone(migration.assisted(self.i,'pin',Mock(),Mock()))
        self.start.assert_not_called()

    def test_public_download_and_local_originals_share_pins_and_archive_validation(self):
        pins = {}
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, app, version in zip(('launcher.ipk','helper.ipk'),migration.PAIR,migration.HBC_VERSIONS):
            raw = archive(app,version)
            filename = migration.HBC[name][0]
            pins[name] = (filename, migration.sha(raw))
            (root/filename).write_bytes(raw)
        versions = {ids.HOME:ids.HOME_VERSION, ids.HELPER:ids.HELPER_VERSION}
        with patch.object(migration,'HBC',pins), patch('urllib.request.urlopen') as get:
            local = migration.baseline(root,'1920x1080',versions)
            get.assert_not_called()
            response = get.return_value.__enter__.return_value
            response.url = 'https://release-assets.githubusercontent.com/asset'
            response.status = 200
            response.read.side_effect = [(root/filename).read_bytes() for filename,digest in pins.values()] + [b'tampered']
            self.assertEqual(migration.baseline(migration.DOWNLOAD,'1920x1080',versions),local)
            self.assertEqual(get.call_count,2)
            with self.assertRaises(UserError):
                migration.baseline(migration.DOWNLOAD,'1920x1080',versions)
            (root/pins['launcher.ipk'][0]).write_bytes(b'tampered')
            with self.assertRaises(UserError):
                migration.baseline(root,'1920x1080',versions)

    def test_ordinary_install_uses_guided_path_without_fresh_fallback(self):
        from cytv import state
        from tests.cytv.test_cli import CLITests
        self.pin.side_effect=None
        with tempfile.TemporaryDirectory() as tmp, patch(
             'cytv.cli.package.verify_payload', return_value=dict(canonical_root=True,unified_no_root=True)), \
                patch('cytv.cli.payload_dir',return_value=Path(tmp)), patch.object(state.Store,'check_capsule_storage'), \
                patch('cytv.unified_no_root.install') as fresh, patch.object(migration,'assisted',return_value=False) as guide:
            profile = state.target('tv.local','no-root')
            store = state.Store(tmp)
            store.save(profile)
            (store.device_path(profile)/'known_hosts').write_text('fixture')
            pin = migration.sha(b'fixture')
            self.pin.return_value=(profile,pin)
            args=['install','--host','tv.local','--edition','no-root','--data-dir',tmp]
            code,output,calls = CLITests().run_cli(args,['y']*4,remote=Mock())
            self.assertEqual(code,130,output)
            self.assertEqual(guide.call_args.args[1],pin)
            fresh.assert_not_called()
