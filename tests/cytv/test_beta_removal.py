"""One installer, two separate identities. No live TV or real SSH."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import beta_removal, cli, root_no_root_handoff, state
from cytv.errors import UserError
from cytv.operations import Installer
from cytv.root_clean_tail import gate_bytes


class BetaRemoval(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.payload = Path(tmp.name).resolve()
        self.store = state.Store(self.payload / 'store')
        self.root = state.target('192.0.2.55', 'root', root_variant='node012-beta')
        self.pair = state.target('192.0.2.55', 'no-root', 22, connection='root-ssh')
        for profile in (self.root, self.pair):
            self.store.save(profile)
            (self.store.device_dir(profile) / 'known_hosts').write_bytes(b'pin')
        self.remote = Mock(root=True)
        self.remote.luna.return_value = dict(apps=[{'id': beta_removal.OLD_ROOT}])
        self.observed = dict(status='read', deployment_stage='install-submitting', deploy_lease='open')
        def run(command, **kwargs):
            if 'CYTV_NODE_VERSION' in command:
                return 'CYTV_NODE_VERSION v0.12.2'
            if command.endswith('/usr/bin/node'):
                self.assertIn(beta_removal.OLD_ROOT.encode(), kwargs['data'])
                return json.dumps(self.observed)
            raise AssertionError(command)
        self.remote.run.side_effect = run
        self.manifest = dict(canonical_root=True, unified_no_root=True, beta_removal=1, files={})
        def put(name, data):
            path = self.payload / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.manifest['files'][name] = hashlib.sha256(data).hexdigest()
            return self.manifest['files'][name]
        put('installer-support/lifecycle-gate', b'gate')
        release = dict(application_id=beta_removal.OLD_ROOT, runtime_variant='node012-beta',
                       home_backend='c1-native-gate', experimental=True)
        for folder, files in {
            'root-c1': {'release.json':json.dumps(release).encode(), 'runtime/c1-keyfilter-guard':b'guard',
                        'runtime/embedded_home.py':b'home'},
            'root-updater': {'install_device.py':b'device', 'install_driver.py':b'driver',
                             'cleanup_tail.js':b'legacy tail', 'provision.py':b'LEGACY_NODE_BETA = True'}
        }.items():
            prefix = 'beta-removal/' + folder + '/'
            inventory = {name: put(prefix + name, data) for name, data in files.items()}
            put(prefix + 'bundle.json', json.dumps(dict(files=inventory)).encode())
        (self.payload/'payload.json').write_text(json.dumps(self.manifest))

    def prepare(self, interactive=True):
        return beta_removal.prepare(self.remote, self.store, self.pair, self.payload,
                                    self.manifest, Mock(), Mock(), 'install', interactive)

    def test_explicit_removal_defers_goal_until_matching_evidence(self):
        def remove():
            return cli.main(['uninstall', '--edition', 'root', '--yes', '--data-dir', str(self.store.root)],
                            write=lambda _: None, connect=lambda *_: self.remote, payload_root=self.payload)
        with patch.object(Installer, '_continue_clean_removal', return_value=dict(restart_required=True)) as cleanup:
            with patch.dict(self.observed, deployment_stage='install-accepted'):
                self.assertNotEqual(remove(), 0)
                cleanup.assert_not_called()
                self.assertIsNone(self.store.pending(self.root))
            self.assertEqual(remove(), 0)
            cleanup.assert_called_once()
            self.assertTrue(self.store.pending(self.root)['full_project'])
            self.assertNotIn('beta_switch', self.store.pending(self.root))

    def test_selection_does_not_enable_legacy_setup(self):
        with self.assertRaises(UserError):
            Installer(self.remote, self.store, self.root, self.payload, self.manifest)
        with patch('cytv.prompts.confirm', return_value=True):
            adapter = self.prepare()
        self.assertEqual(adapter.profile, self.root)
        self.assertEqual(adapter.payload, self.payload/'beta-removal')
        self.assertEqual(gate_bytes(adapter)[0], b'gate')
        pair = Installer(self.remote, self.store, self.pair, self.payload, self.manifest,
                         tv_info={'node_version':'0.12.2'})
        self.assertEqual(root_no_root_handoff.support(pair), ('legacy tail', b'gate'))

    def test_retry_after_descriptor_retirement_uses_only_original_coordinator(self):
        with patch('cytv.prompts.confirm', return_value=True):
            adapter = self.prepare()
        adapter.native_root_present = Mock(return_value=False)
        adapter.upload_product = Mock(return_value='/tmp/cytv-product-' + 'e'*32)
        adapter.product_action = Mock(side_effect=[
            dict(target_operation='a'*32, target_lease='b'*32),
            dict(stage='restart-required', result=dict(restart_required=True))
        ])
        with patch('cytv.root_clean_tail.resume', return_value=None):
            self.assertTrue(adapter.uninstall_project()['restart_required'])
        adapter.upload_product.assert_called_once_with(self.payload/'beta-removal/root-c1', clean_removal=True)
        self.assertEqual([call.args[0] for call in adapter.product_action.call_args_list],
                         ['clean-target', 'clean-remove'])

    def test_wrong_pin_mixed_identity_and_decline_leave_no_goal(self):
        pin = self.store.device_dir(self.root)/'known_hosts'
        pin.write_bytes(b'other')
        with self.assertRaises(UserError):
            self.prepare()
        pin.write_bytes(b'pin')
        self.remote.luna.return_value['apps'].append({'id':'click.cytv.home'})
        with self.assertRaises(UserError):
            self.prepare()
        self.remote.luna.return_value['apps'].clear()
        with patch('cytv.prompts.confirm', return_value=False), self.assertRaises(UserError):
            self.prepare()
        with self.assertRaises(UserError):
            self.prepare(False)
        self.assertIsNone(self.store.pending(self.root))
        self.assertIsNone(self.store.pending(self.pair))
        self.remote.upload.assert_not_called()

    def test_unknown_lease_and_changed_inventory_never_start_removal(self):
        with patch.dict(self.observed, deploy_lease='other'):
            self.assertIsNone(self.prepare())
        with patch.dict(self.observed, deployment_stage='install-accepted'):
            self.assertIsNone(self.prepare())
        self.manifest['files']['beta-removal/root-updater/install_driver.py'] = '0'*64
        with self.assertRaises(ValueError):
            self.prepare()

    def test_switch_waits_for_restart_then_reuses_goal_and_enters_normal_admission(self):
        ids = []
        def cleanup(adapter, pending, **kwargs):
            ids.append(pending['removal_operation'])
            if len(ids) == 1:
                return dict(removed=False, verified_clean=False, restart_required=True)
            self.remote.luna.return_value['apps'].clear()
            result = dict(removed=True, verified_clean=True, private_cleanup_verified=True)
            adapter.store.checkpoint(adapter.profile, stage='verified-clean', result=result)
            adapter.store.finish_clean_removal(adapter.profile)
            return result
        with patch.object(Installer, '_continue_clean_removal', cleanup), \
                patch('cytv.diagnostic_context.collect_metadata'), \
                patch('cytv.prompts.confirm', return_value=True) as confirm, \
                patch('cytv.unified_no_root.install', return_value=False) as install:
            def attempt():
                lines = []
                code = cli.main(['install', '--edition', 'no-root', '--connection', 'root-ssh',
                                 '--data-dir', str(self.store.root), '--yes', '--host', self.root['host']],
                                connect=lambda *_: self.remote, write=lines.append, payload_root=self.payload)
                return code, lines
            code, lines = attempt()
            self.assertEqual(code, 0, lines)
            install.assert_not_called()
            self.assertIsNotNone(self.store.pending(self.root))
            self.observed.clear()
            code, lines = attempt()
            self.assertEqual(code, 130, lines)
            self.assertEqual(ids, [ids[0]]*2)
            self.assertIsNone(self.store.pending(self.root))
            self.assertEqual(confirm.call_count, 1)
            self.assertEqual(install.call_args.args[0].profile, self.pair)
