"""Archived source admission and the normal No-root installer recovery adapters."""
import copy
import json
import os
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import gen2_pc_device as migration, operations, package, state
from cytv.errors import UserError


def receipt(resolution='1920x1080'):
    app = operations.SYSTEM_UPDATER_APP
    return {'lease': {'schema': 1, 'id': 'a'*32, 'owner': 'system-bootstrap', 'journal': 'bootstrap.json',
                      'stage': 'complete', 'terminal': True},
            'terminal': {'completed': True, 'event': {'id': app, 'statusValue': 30, 'details': {
                'client': 'com.webos.lunasend-14', 'packageId': app,
                'ipkFile': '/var/lib/clean-your-tv-installer/cytv-root-install-stage/package.ipk'}}},
            'baseline': {'edition': 'no-root', 'release': 'v0.0.0', 'components': [
                {'name': 'home', 'version': '1.22.0'}, {'name': 'helper', 'version': '0.11.0'}]},
            'trees': {**migration.ORIGINAL_TREES, operations.HOME: migration.ORIGINAL_HOME[resolution]},
            'personalized': '1'*64}


class AdmissionTests(unittest.TestCase):
    def test_original_source_requires_exact_bytes_baseline_and_shared_terminal(self):
        for resolution in migration.ORIGINAL_HOME:
            valid = receipt(resolution)
            actual = migration.original_receipt(valid, resolution)
            self.assertEqual((actual['edition'], actual['generation'], actual['resolution'], actual['engine']),
                             ('no-root', 2, resolution, '2.0.0'))
            for section, key, value in [('trees', operations.HOME, 'f'*64), ('lease', 'terminal', False),
                                        ('baseline', 'release', 'v1.0.0'), ('terminal', 'completed', False),
                                        ('trees', package.RIBBON_APP, 'f'*64)]:
                changed = copy.deepcopy(valid)
                changed[section][key] = value
                with self.assertRaises(UserError):
                    migration.original_receipt(changed, resolution)

    def test_development_home_or_separate_popup_refused_before_profile_access(self):
        installer = Mock()
        device = migration.Device(installer)
        for extra in ({operations.HOME: '1.23.4'}, {package.RIBBON_APP: '1.23.4'}):
            apps = dict(migration.ORIGINAL_VERSIONS, **extra)
            installer.installed_apps.return_value = [{'id': app, 'version': version} for app, version in apps.items()]
            with patch.object(device, 'identity'), self.assertRaises(UserError):
                device.source()
        installer.system_updater_cleanup.assert_not_called()
        installer.remote.run.assert_not_called()
        installer.continue_clean_removal.assert_not_called()

    def test_owner_stop_prevents_admission_before_removal(self):
        installer = Mock(tv_info={'graphics_resolution': '1920x1080'})
        installer.installed_apps.return_value = [{'id': k, 'version': v} for k, v in migration.ORIGINAL_VERSIONS.items()]
        installer.system_updater_cleanup.return_value = dict(
            present=True, bootstrap_complete=True, ownership_verified=True, disabled=False, edition='no-root',
            product_schema=2, bootstrap_digest=migration.ORIGINAL_BUNDLE)
        installer.remote.run.return_value = 'CYTV_STOP_RETAINED'
        device = migration.Device(installer)
        with patch.object(device, 'identity'), patch.object(device, '_bootstrap_receipt', return_value=receipt()), \
                patch('cytv.gen2_pc_reboot.preflight'), self.assertRaises(UserError):
            device.source()
        installer.continue_clean_removal.assert_not_called()

    def test_resume_inputs_reauthenticates_the_saved_key_and_uses_original_order(self):
        with tempfile.TemporaryDirectory() as root:
            store = state.Store(Path(root)/'private')
            profile = state.target('test-tv', 'no-root', connection='root-ssh')
            directory = store.device_dir(profile)
            state.private_write(directory/'ssap.json', b'{"key":"paired-fixture"}')
            (Path(root)/'fallback.png').write_bytes(b'icon')
            installer = Mock(store=store, profile=profile, payload=Path(root))
            device = migration.Device(installer)
            with patch.object(device, 'identity', return_value='5'*64), patch.object(migration, 'SSAP') as ssap:
                tv = ssap.return_value.__enter__.return_value
                tv.key = 'paired-fixture'
                tv.inventory.return_value = {'apps': [{'title': 'Test', 'id': 'fixture'}], 'inputs': []}
                pin = device.prepare_install_inputs()
                private = directory/('gen2-inputs-'+pin+'.json')
                if os.name != 'nt':
                    self.assertEqual(private.stat().st_mode & 0o777, 0o600)
                self.assertNotIn(tv.key, private.read_text())
                self.assertEqual(device.prepare_install_inputs(pin), pin)
                self.assertEqual(tv.inventory.call_count, 1)
                self.assertTrue(all(c.kwargs['reuse_only'] for c in ssap.call_args_list))
                state.private_write(private, b'{"apps":[{"id":"fixture","title":"Test"}],"inputs":[]}')
                with self.assertRaises(UserError):
                    device.prepare_install_inputs(pin)

    def test_removal_binds_shared_cleaner_to_original_source_across_reconnect(self):
        value = receipt()
        source = migration.original_receipt(value, '1920x1080')
        with tempfile.TemporaryDirectory() as root:
            store = state.Store(Path(root)/'private')
            profile = state.target('test-tv', 'no-root', connection='root-ssh')
            store.save(profile)
            pending = store.request_clean_removal(profile)
            installer = Mock(store=store, profile=profile)
            dev = migration.Device(installer)
            with patch.object(dev, '_apps', return_value=migration.ORIGINAL_VERSIONS), \
                    patch.object(dev, '_bootstrap_receipt', return_value=value) as read:
                with self.assertRaises(UserError):
                    dev.remove(pending, dict(source, sha256='0'*64))
                installer._continue_root_clean_removal.assert_not_called()
                dev.remove(pending, source)
                saved = store.pending(profile)
                installer._continue_root_clean_removal.assert_called_once_with(saved, gen2_original_lease='a'*32)
                read.reset_mock()
                dev.remove(saved, source)
                read.assert_not_called()
                store.checkpoint(profile, gen2_original_lease='b'*32)
                with self.assertRaises(UserError):
                    dev.remove(store.pending(profile), source)
                self.assertEqual(installer._continue_root_clean_removal.call_count, 2)
            with self.assertRaises(UserError):
                operations.Installer._continue_clean_removal(installer, store.pending(profile))
            installer.continue_clean_removal.assert_not_called()

    def test_missing_tile_terminal_does_not_repeat_vendor_request(self):
        from cytv import root_no_root_handoff as handoff
        from cytv.gen2_pc_tile import finish_original_tile
        with tempfile.TemporaryDirectory() as root:
            store = state.Store(Path(root)/'private')
            profile = state.target('test-tv', 'no-root', connection='root-ssh')
            store.save(profile)
            op, lease = '3'*32, 'a'*32
            store.request_clean_removal(profile, removal_operation=op)
            store.checkpoint(profile, gen2_original_lease=lease)
            installer = Mock(store=store, profile=profile)
            stamp = json.dumps(dict(operation=op, removal=op, lease='b'*32))
            with patch.object(handoff, 'support'), patch.object(handoff, 'call', side_effect=[stamp, ConnectionError(), UserError('unconfirmed')]) as send:
                with self.assertRaises(ConnectionError):
                    finish_original_tile(installer, op, lease)
                self.assertEqual(store.pending(profile)['tile_removal'], 'submitted')
                with self.assertRaises(UserError):
                    finish_original_tile(installer, op, lease)
                self.assertEqual([c.kwargs['request']['action'] for c in send.call_args_list], ['check', 'remove', 'remove'])

    def test_changed_pending_receipt_is_rejected_before_reconciliation(self):
        installer = Mock()
        device = migration.Device(installer)
        child = dict(gen2_pc_parent='f'*32, action='enable-system-updates', stage='setup')
        installer.store.pending.return_value = dict(child, gen2_pc_parent='a'*32)
        with self.assertRaises(UserError):
            device.resume_install(child)
        installer.enable_system_updates.assert_not_called()

    def test_post_install_provision_requires_absent_service_and_exact_products(self):
        installer = Mock()
        installer.store.pending.return_value = None
        dev = migration.Device(installer)
        operation = 'a'*32
        with patch.object(dev, '_products', return_value=False) as products, patch('cytv.root_no_root_handoff.probe') as probe:
            with self.assertRaises(UserError):
                dev.resume_provision(operation)
            probe.assert_not_called()
            products.return_value = True
            probe.return_value = dict(operation='b'*32, removal=operation)
            with self.assertRaises(UserError):
                dev.resume_provision(operation)
            installer.enable_system_updates.assert_not_called()
            probe.return_value = dict(operation=operation, removal=operation)
            dev.resume_provision(operation)
            installer.verify_absent.assert_called_with(operations.SYSTEM_UPDATER_APP)
            installer.enable_system_updates.assert_called_once_with()

    def test_completed_setup_is_bound_to_the_original_child_and_running_engine(self):
        installer = Mock(manifest={'home_version': '1.23.1', 'helper_version': '0.11.0'})
        dev = migration.Device(installer)
        metadata, child = {'engine_version': '2.0.1'}, '3'*32
        status = dict(present=True, bootstrap_complete=True, ownership_verified=True, disabled=False,
                      edition='no-root', product_schema=2, bootstrap_digest=migration.digest(migration.encoded(metadata)),
                      setup_id='4'*32)
        installer.system_updater_cleanup.return_value = status
        record = receipt()
        record['baseline']['components'][0]['version'] = '1.23.1'
        with patch.object(dev, '_metadata', return_value=metadata), patch.object(dev, '_products', return_value=True) as products, \
                patch.object(dev, '_bootstrap_receipt', return_value=record):
            self.assertFalse(dev.installed_readback(child))
            products.assert_not_called()
            status['setup_id'] = child
            self.assertTrue(dev.installed_readback(child))
            record['lease']['terminal'] = False
            with self.assertRaises(UserError):
                dev.installed_readback(child)

    def test_supplied_bootstrap_request_must_own_terminal_lease(self):
        import contextlib
        import io
        from types import SimpleNamespace
        before, body = migration.SOURCE_READ.split("state = Path(", 1)
        checked = {}
        exec(before, checked)
        data = receipt()
        records = {'baseline': data['baseline'], 'current-no-root': data['baseline'],
                   'installed-terminal': data['terminal'], 'bootstrap-bundle': {'request': {
                       'id': '3'*32, 'lease': data['lease']['id']}}, 'operation': data['lease']}
        with tempfile.TemporaryDirectory() as empty:
            checked.update(file=lambda path, *args: json.dumps(records[path.stem]).encode(),
                           sys=SimpleNamespace(argv=['-', 'installed']))
            script = ("state = Path("+body).replace(
                repr('/var/lib/clean-your-tv-system-updater'), repr(empty), 1)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                exec(script, checked)
            self.assertEqual(json.loads(output.getvalue())['lease'], data['lease'])
            records['bootstrap-bundle']['request']['lease'] = '1'*32
            with self.assertRaisesRegex(ValueError, 'Different original setup lease'):
                exec(script, checked)

    def test_cached_home_inventory_must_be_the_original_host_generated_script(self):
        app = operations.HOME
        name = 'usr/palm/applications/'+app+'/apps.js'
        scope = {}
        exec(migration.SOURCE_READ.split("state = Path(", 1)[0], scope)
        def check(raw):
            sha = migration.digest(raw)
            scope.update(state=Path('/fixture'), file=lambda path, limit, protected: raw)
            return scope['cached_home_inventory']({'components': [{'name': 'home', 'sha256': sha, 'size': len(raw)}]})
        raw = package.ipk(app, '1.22.0', {name: b''})
        inventory = {'apps': [{'id': 'fixture'}], 'inputs': [], 'fallbackIcon': 'fixture'}
        original, files = package.personalize(raw, app, inventory, no_root_connection='root-ssh')
        self.assertEqual(check(original), migration.digest(files[name]))
        files[name] = files[name].replace(b'window.TV_APPS = ', b'window.TV_APPS = run();')
        with self.assertRaises(ValueError):
            check(package.ipk(app, '1.22.0', files))

    def test_interrupted_supervisor_upload_uses_original_stage_and_sdk_operation(self):
        from test_system_updates import Remote, SystemBootstrapTests
        fixture = SystemBootstrapTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        remote = Remote()
        profile = state.target('localhost', 'no-root', connection='root-ssh')
        installer = operations.Installer(remote, fixture.store, profile, fixture.payload, {'single_tile': True},
                                         progress=lambda _: None)
        metadata = fixture.payload/'system-updater/bundle.json'
        bundle = json.loads(metadata.read_text())
        bundle['product_schema'] = 2
        metadata.write_text(json.dumps(bundle))
        stage = '/tmp/cytv-system-updater-'+'4'*32
        fixture.store.begin(profile, 'enable-system-updates', gen2_pc_parent='f'*32, stage='upload',
                            support_upload=stage, bootstrap_digest=migration.digest(migration.encoded(bundle)))
        pending = fixture.store.pending(profile)
        setup = pending['diagnostic_id']
        original = remote.run
        submitted = []
        def run(command, **options):
            if 'setup-system-updater.py' not in command:
                return original(command, **options)
            args = shlex.split(command)
            submitted.append(args)
            self.assertEqual(args[args.index('--bundle')+1], stage)
            self.assertEqual(args[args.index('--setup-id')+1], setup)
            self.assertEqual(fixture.store.pending(profile)['gen2_pc_parent'], pending['gen2_pc_parent'])
            return json.dumps({'installed': True, 'edition': 'no-root', 'setup_id': setup})
        remote.run = run
        dev = migration.Device(installer)
        with self.assertRaises(UserError):
            installer.enable_system_updates()
        with self.assertRaises(UserError):
            installer.enable_system_updates(original_migration_upload=dict(pending, gen2_pc_parent='e'*32))
        self.assertEqual(remote.calls, [])
        with patch('cytv.system_bootstrap.retained_stage', return_value=stage) as retained:
            self.assertEqual(dev.resume_install(pending)['setup_id'], setup)
            self.assertTrue(retained.call_args.kwargs['allow_partial'])
        self.assertEqual(len(submitted), 1)
        self.assertIsNone(fixture.store.pending(profile))

    @unittest.skipIf(os.name == 'nt', 'The TV observer requires a POSIX process fixture')
    def test_root_ssh_interrupted_popup_continues_only_original_observer(self):
        from test_no_root_integration import OriginalOperationIntegration
        fixture = OriginalOperationIntegration()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.use_root_ssh_observer()
        popup = fixture.include_ribbon_companion()
        dev = migration.Device(fixture.installer)
        dev.inputs = fixture.inventory, 'paired-fixture'
        child_parent = 'e'*32
        begin = fixture.store.begin
        def bound(profile, action, **details):
            return begin(profile, action, gen2_pc_parent=child_parent, **details)
        fixture.remote.cut_slot = 2
        fixture.remote.cut = True
        with patch.object(fixture.store, 'begin', side_effect=bound), self.assertRaises(RuntimeError):
            dev.install()
        pending = fixture.store.pending(fixture.profile)
        self.assertEqual(pending['recovery_protocol'], migration.no_root_observer.PROTOCOL)
        with self.assertRaises(UserError):
            dev.resume_install(dict(pending, observer_operation='d'*32))
        before = (fixture.root/'requests').read_text().splitlines()
        self.assertEqual(before, [*migration.no_root_observer.APPS, popup])
        dev.resume_install(pending)
        self.assertEqual((fixture.root/'requests').read_text().splitlines(), before)
        self.assertIsNone(fixture.store.pending(fixture.profile))
