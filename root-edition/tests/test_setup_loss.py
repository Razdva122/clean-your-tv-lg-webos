"""Simulate deletion of the visible Homebrew tile with both private owners still installed."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime'))
import installation
import startup_guard as guard
import startup_hook as hooks
import package_identity as packages
from updater.store import Store


class SetupLoss(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.uid = os.getuid()
        self.states = {owner: base / owner for owner in packages.STATES}
        self.root, self.system = self.states[packages.ROOT], self.states[packages.SYSTEM]
        self.sdk = base / 'apps'
        self.init = base / 'init.d'
        self.init.mkdir()
        self.tile = 'click.cytv.installer'
        for folder in ('applications', 'packages'):
            (self.sdk / 'usr/palm' / folder).mkdir(parents=True)
        self.tile_dir = self.sdk / 'usr/palm/applications' / self.tile
        self.store = Store(self.system, uid=self.uid)
        self.store.write('baseline', {'schema': 2, 'edition': 'root'})
        self.bind(self.tile)
        self.root.mkdir(mode=0o700)
        (self.root / packages.SINGLE_TILE_ORIGINAL).touch()
        self.operation = base / 'operation'
        self.lock = installation.Ownership(Store(self.operation, uid=self.uid))
        with self.lock.operation('product', 'install.json') as record:
            self.lock.stage(record, 'complete', terminal=True)
        self.ids = [packages.ROOT, packages.SYSTEM]
        self.links = []
        for owner, name in zip(self.ids, ['50-clean-your-tv-root', '52-clean-your-tv-system-updater']):
            state = self.states[owner]
            link = self.init / name
            receipt = hooks.guarded_receipt(state, link, owner)
            Store(state, uid=self.uid).write('startup-hook', receipt)
            hooks.publish_guard(Path(receipt['target']), owner)
            link.symlink_to(receipt['target'])
            self.links.append(link)
        for obj, name, value in (
                (installation, 'JOURNALS', {}),
                (guard, 'OWNERS', self.states), (guard, 'INSTALLED', self.sdk),
                (guard, 'INSTALLATION', self.operation), (hooks, 'EXPECTED_UID', self.uid),
                (hooks, 'HOOK', self.links[0]), (hooks, 'trusted_directory', lambda path: None)):
            p = patch.object(obj, name, value)
            p.start()
            self.addCleanup(p.stop)

    def bind(self, tile):
        service = packages.SYSTEM + '.service'
        path = '/var/luna-service2-dev/client-permissions.d/' + service + '.service.json'
        clients = {key: [service + '.recovery'] for key in (tile, tile + '-*')}
        self.store.write('registration', {'files': {path: {'installed': json.dumps(clients)}}})

    def start(self, owner):
        with patch.object(guard, 'present', return_value=True), \
                patch.object(guard, 'registered_apps', return_value=self.ids), \
                patch.object(guard.subprocess, 'run') as mark, patch.object(guard.subprocess, 'Popen') as spawn:
            result = guard.start(owner)
            self.assertEqual(mark.called or spawn.called, result)
            return result

    def test_removed_tile_suppresses_home_and_retires_both_verified_hooks(self):
        self.assertFalse(self.start(packages.ROOT))
        self.assertFalse(self.start(packages.SYSTEM))
        for link in self.links:
            self.assertFalse(os.path.lexists(link))
        for state in (self.root, self.system):
            self.assertTrue((state / 'startup-hook.json').exists())
            self.assertFalse((state / 'startup-private.sh').exists())
        self.assertTrue((self.root / packages.SINGLE_TILE_ORIGINAL).exists())

    def test_retains_links_on_ambiguous_catalog_or_partial_removal(self):
        for ids in ([], [packages.ROOT], self.ids + [self.tile]):
            with patch.object(self, 'ids', ids):
                self.assertFalse(self.start(packages.SYSTEM))
            self.assertTrue(all(link.exists() for link in self.links))
        self.tile_dir.mkdir()
        self.assertFalse(self.start(packages.SYSTEM))
        self.assertTrue(all(link.exists() for link in self.links))

    def test_setup_present_and_desktop_are_unchanged(self):
        self.tile_dir.mkdir()
        (self.tile_dir / 'appinfo.json').write_text('{}')
        self.assertTrue(self.start(packages.ROOT))
        self.assertTrue(self.start(packages.SYSTEM))
        (self.tile_dir / 'appinfo.json').unlink()
        self.bind('io.github.razdva122.cytvinstaller')
        self.assertTrue(self.start(packages.ROOT))
        self.assertTrue(self.start(packages.SYSTEM))

    def test_foreign_link_prevents_partial_cleanup(self):
        self.links[1].unlink()
        self.links[1].symlink_to(self.operation)
        self.assertFalse(self.start(packages.SYSTEM))
        self.assertTrue(all(link.exists() for link in self.links))

    def test_pending_recovery_keeps_updater_and_both_links(self):
        with self.lock.operation('system-update', 'transaction.json'):
            pass
        self.assertTrue(self.start(packages.SYSTEM))
        self.assertTrue(all(link.exists() for link in self.links))

    def test_running_home_detects_loss_with_hidden_home_intact(self):
        import device_adapter as device
        with patch.object(device, 'APPLICATIONS', self.sdk/'usr/palm/applications'), \
                patch.object(device, 'EXPECTED_UID', self.uid), patch.object(packages, 'STATES', self.states), \
                patch.object(packages, 'identity', return_value={'id': packages.ROOT, 'type': 'web'}):
            self.assertFalse(device.home_present(purpose='live'))
            self.bind('io.github.razdva122.cytvinstaller')
            self.assertTrue(device.home_present(purpose='live'))

    def test_setup_returns_during_readback(self):
        def replace():
            self.tile_dir.mkdir()
            return self.ids
        with patch.object(guard, 'registered_apps', side_effect=replace):
            self.assertFalse(guard.setup_worker_needed())
        self.assertTrue(all(link.exists() for link in self.links))

    def test_lost_reply_and_corrupt_target_do_not_remove_links(self):
        with patch.object(guard, 'registered_apps', side_effect=TimeoutError):
            self.assertFalse(guard.setup_worker_needed())
        self.assertTrue(all(link.exists() for link in self.links))
        self.links[1].resolve().write_bytes(b'changed')
        self.assertFalse(self.start(packages.SYSTEM))
        self.assertTrue(all(link.exists() for link in self.links))

    def test_restart_after_partial_unlink_preserves_receipts(self):
        self.links[0].unlink()
        self.assertFalse(self.start(packages.SYSTEM))
        self.assertFalse(os.path.lexists(self.links[1]))
        self.assertFalse((self.root/'startup-private.sh').exists())
        hooks.remove_link(Path.read_bytes, self.root, self.links[0], packages.ROOT)
        hooks.remove_link(Path.read_bytes, self.system, self.links[1], packages.SYSTEM)

    def test_unknown_registration_blocks_start_without_removing_anything(self):
        self.store.write('registration', {'files': {}})
        self.assertFalse(self.start(packages.SYSTEM))
        self.assertFalse(self.start(packages.ROOT))
        self.assertTrue(all(link.exists() for link in self.links))

    def test_system_recovery_can_finish_after_pending_journal(self):
        check = installation.pending_journals
        with patch.object(installation, 'JOURNALS', {'system-update': (
                self.system/'transaction.json', 'phase', {'complete'})}), \
                patch.object(installation, 'pending_journals', wraps=lambda owner:
                    check(owner, read=lambda path: self.store.read(path.name))):
            self.store.write('transaction', {'phase': 'installing'})
            self.assertTrue(self.start(packages.SYSTEM))
            self.assertTrue(all(link.exists() for link in self.links))

    def test_external_tile_loss_restores_saved_home_route(self):
        from test_persistent_recovery import IntegrationFixture
        recovery = IntegrationFixture()
        recovery.setUp()
        self.addCleanup(recovery.tearDown)
        with patch.object(packages, 'STATES', self.states):
            result = recovery.c.boot(recovery.intent, 'boot-a', 'attempt-b', False)
        self.assertEqual(result['effect'], 'none')
        self.assertFalse(recovery.store.read()['enabled'])
        self.assertEqual(recovery.read(), recovery.baseline)

    def test_clean_removal_fence_does_not_start_a_worker(self):
        with self.lock.operation('product', 'clean-removal.json'):
            pass
        self.assertFalse(self.start(packages.SYSTEM))
        self.assertTrue(all(link.exists() for link in self.links))
