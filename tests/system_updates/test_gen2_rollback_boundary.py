"""Reproduce the original gen2 boot and ownership boundary after a product rollback."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_core import IO, Store, single_tile_profile
import installation
import package_identity
import startup_guard
from system_updater import bootstrap
from system_updater.core import Manager


class Gen2RollbackBoundaryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.uid = os.getuid()
        self.runtime = bootstrap.Bootstrap(self.root / 'system', uid=self.uid)
        self.owner = installation.Ownership(Store(self.root / 'owner', uid=self.uid))
        self.system = package_identity.SYSTEM
        self.installed = self.root / 'installed'
        self.published = self.metadata('1.2.12')
        self.app = 'usr/palm/applications/' + self.system + '/appinfo.json'
        self.package = 'usr/palm/packages/' + self.system + '/packageinfo.json'
        self.stage_a = 'a' * 32

    def metadata(self, version):
        return {'id': self.system, 'app': self.system, 'type': 'web', 'version': version}

    def write_installed(self, version):
        for name in (self.app, self.package):
            path = self.installed / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(self.metadata(version)))

    def engine_transition(self, phase):
        with self.owner.operation('system-engine', 'transaction.json') as lease:
            self.runtime.store.write('transaction', dict(
                schema=1, id=self.stage_a, lease=lease['id'], edition='no-root',
                profile='profile-' + self.stage_a, profileDigest='0' * 64,
                phase=phase, engineOnly=True, previousTransaction=None))
            self.owner.stage(lease, phase, terminal=phase == 'complete')

    def terminal_product_rollback(self):
        self.engine_transition('complete')
        store = self.runtime.product
        device = IO()
        for manifest in (device.current, device.candidate):
            manifest.update(schema=2, components=manifest['components'][:2])
        device.candidate.update(supervisor=3, minimumSupervisorVersion='1.2.12')
        store.write('baseline', device.current)
        store.write('bootstrap', {'phase': 'complete', 'edition': 'no-root'})
        store.write('bootstrap-bundle', {'bundle': {'product_schema': 2}})
        manager = Manager(store, device)

        def advance(phase):
            for _ in range(40):
                tx = manager.run()
                if tx['phase'] == phase:
                    return tx
            self.fail(manager.status())

        with self.owner.operation('system-update', 'transaction.json') as lease:
            tx = manager.install('no-root', 'v1.1.0', single_tile_profile())
            advance('verifying')
            manager.healthy('no-root', tx['id'], '1.1.0')
            advance('complete')
            manager.rollback()
            advance('verifying-rollback')
            manager.healthy('no-root', tx['id'], '1.0.0')
            tx = advance('rolled-back')
            self.assertTrue(all(c['rollbackEvidence']['terminal']['success'] for c in tx['components']))
            self.assertEqual(store.read('current-no-root'), store.read('baseline'))
            tx.update(homeResume=device.finish(tx), homeResumePhase=tx['phase'])
            store.write('transaction', tx)
            self.owner.stage(lease, 'rolled-back', terminal=True)

    def boot(self):
        # The independent own-package reader authenticates the published inventory.
        # Use its result here, then read and hash the actual installed fixture files.
        digest = hashlib.sha256(json.dumps(self.published).encode()).hexdigest()
        inventory = {self.app: digest, self.package: digest}
        states = {self.system: self.runtime.state}
        original = package_identity.identity

        def identity(owner, **kwargs):
            return original(owner, states=states, uid=self.uid, **kwargs)

        def allowed(state, **kwargs):
            return bootstrap.engine_recovery_allowed(state)

        with patch.object(package_identity, 'inventory', return_value=inventory), \
             patch.object(bootstrap, 'pinned_integrity'), \
             patch.object(bootstrap, 'Bootstrap', return_value=self.runtime), \
             patch.object(installation, 'Ownership', return_value=self.owner), \
             patch.object(package_identity, 'system_recovery_allowed', side_effect=allowed), \
             patch.object(startup_guard, 'system_recovery_allowed', side_effect=allowed), \
             patch.object(startup_guard, 'identity', side_effect=identity), \
             patch.object(startup_guard, 'OWNERS', states), \
             patch.object(startup_guard, 'INSTALLED', self.installed), \
             patch.object(startup_guard.subprocess, 'Popen') as spawn:
            admitted = startup_guard.start(self.system)
            self.assertEqual(spawn.call_count, int(admitted))
            return admitted

    def test_original_nonterminal_engine_owner_can_resume_a_package_gap(self):
        self.engine_transition('migrating')
        self.write_installed('1.2.11')
        self.assertTrue(self.boot())

    def test_product_rollback_cannot_resume_interrupted_supervisor_restoration(self):
        self.terminal_product_rollback()
        owner = self.owner.status()
        before = self.runtime.transaction()
        self.write_installed('1.2.12')
        self.assertTrue(self.boot())
        # Simulate power loss after the SDK restored the old IPK and before
        # the generation receipt and service registration could be published.
        self.write_installed('1.2.11')
        self.assertFalse(self.boot())
        # Publishing the old receipt first merely reverses the same mismatch.
        self.published = self.metadata('1.2.11')
        self.write_installed('1.2.12')
        self.assertFalse(self.boot())
        self.assertEqual(self.owner.status(), owner)
        self.assertEqual(self.runtime.transaction(), before)

    def test_terminal_product_evidence_cannot_reopen_the_original_engine_owner(self):
        self.terminal_product_rollback()
        with patch.object(installation, 'Ownership', return_value=self.owner):
            self.assertIsNone(self.runtime.active_transition())
            self.assertFalse(self.runtime.reconcile_terminal())
            with self.assertRaisesRegex(ValueError, 'Original engine ownership required'):
                self.runtime.recover(abort=True)
        result = self.runtime.product.read('transaction')
        with patch.object(self.runtime.slots, 'active', return_value=self.root / 'slot'), \
             patch.object(self.runtime, 'call', return_value=result) as call:
            request = {'edition': 'no-root', 'transaction': result['id']}
            self.assertEqual(self.runtime.handle('rollback', request), result)
            call.assert_called_once_with(self.root / 'slot', 'rollback', request)

    def test_byte_identical_supervisor_leaves_recovery_with_the_selected_engine(self):
        self.terminal_product_rollback()
        self.published = self.metadata('1.2.11')
        self.write_installed('1.2.11')
        self.assertTrue(self.boot())
        tx = self.runtime.product.read('transaction')
        request = {'edition': 'no-root', 'transaction': tx['id']}
        for phase in ('before-engine-switch', 'after-engine-switch'):
            with self.subTest(phase=phase):
                slot = self.root / phase
                with patch.object(self.runtime.slots, 'active', return_value=slot), \
                     patch.object(self.runtime, 'call', return_value=tx) as call, \
                     patch.object(installation, 'Ownership', return_value=self.owner), \
                     patch.object(bootstrap.os, 'execv', side_effect=SystemExit) as execv:
                    self.assertEqual(self.runtime.handle('reconcile', request), tx)
                    call.assert_called_once_with(slot, 'reconcile', request)
                    with self.assertRaises(SystemExit):
                        self.runtime.worker()
                    self.assertEqual(execv.call_args.args[1][-2:], [str(slot / 'engine-entry.py'), 'worker'])
