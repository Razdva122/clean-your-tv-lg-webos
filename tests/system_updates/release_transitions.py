"""Offline gate for the clean identity checkout produced by check-pair-workspace.sh."""
from functools import partial
import inspect
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_gen2_public_reservation import PublicReservationTests, ROOT, installation, load, package
from cytv import unified_no_root

sys.path.insert(0, str(ROOT / 'root-edition/tests'))
from test_install_driver import Device as RootDevice
from test_clean_removal import Device as RemovalDevice
from install_driver import Coordinator


class VerifiedRemoval(RemovalDevice):
    def clean_remove(self, record, save, *, resume=False):
        result = super().clean_remove(record, save, resume=resume)
        return dict(result, verified_clean=True)


class ReleaseTransitions(PublicReservationTests):
    def store(self, path):
        return installation.Store(path, uid=os.getuid())

    def read(self, path):
        return self.store(path.parent).read(path.stem) if path.is_file() else None

    def owner(self):
        return installation.Ownership(self.store(self.work / 'installation'))

    def expect(self, owner, stage, terminal):
        lease = self.owner().status()
        self.assertEqual((lease['owner'], lease['stage'], lease['terminal']), (owner, stage, terminal))
        return lease

    def install_root(self, identifier, predecessor=None):
        device = RootDevice()
        device.single_tile = True
        prepared = []
        device.prepare_clean_install = prepared.append
        device.verify_clean = lambda record: record == predecessor and not self.apps
        result = Coordinator(device, self.owner(), self.read).install(identifier, self.work)
        self.assertEqual(result['state'], 'complete')
        self.assertEqual(prepared, [predecessor] if predecessor else [])
        self.expect('product', 'complete', True)

    def remove(self, identifier):
        device = VerifiedRemoval()

        def run():
            return Coordinator(device, self.owner(), self.read).clean_remove(identifier)

        device.fail = 'private-cleanup'
        self.assertEqual(run()['state'], 'recovery_required')
        held = self.owner().status()
        self.assertFalse(held['terminal'])
        with self.assertRaises(installation.Busy):
            with installation.device_operation('system-bootstrap', ownership=self.owner(), read=self.read):
                self.fail('Incomplete removal admitted')
        self.assertEqual(self.owner().status(), held)
        device.fail = None
        record = run()
        self.assertEqual(device.calls.count('package-removal'), 1)
        lease = self.expect('clean-removal', 'verified-clean', False)
        self.assertEqual(record['final_fence'], lease['id'])
        self.apps.clear()
        return record

    def bootstrap(self):
        # Replay older candidates through their original admission path too.
        start = self.setup.bootstrap_operation
        options = {'pair_setup': True} if 'pair_setup' in inspect.signature(start).parameters else {}
        return start('no-root', False, self.check_pair, self.owner(), self.read, **options)

    def check_pair(self):
        installer = SimpleNamespace(profile={'connection': 'root-ssh'},
                                    installed_apps=lambda: list(self.apps.values()))
        with patch('cytv.single_tile_setup.app_metadata', lambda _, app: self.apps[app]):
            unified_no_root.require_pair_updates(installer)

    def test_round_trip(self):
        self.setup = load('setup')
        journals = {}
        for name, (path, field, finished) in installation.JOURNALS.items():
            directory = 'journal' if name in ('system-bootstrap', 'system-update') else name
            journals[name] = self.work / directory / path.name, field, finished
        with patch.object(installation, 'JOURNALS', journals), \
                patch.object(self.setup, 'INSTALLED', self.work / 'installed-apps'), \
                patch.object(self.setup, 'BASE', self.work / 'ls2'), \
                patch.object(self.setup, 'HOOK', self.work / 'hooks/start'):
            self.round_trip()

    def finish_rollback(self, store, host):
        from system_updater import cli
        with installation.device_operation('system-update', recovery=True, ownership=self.owner(), read=self.read):
            pass
        self.expect('system-update', 'rolled-back', False)

        # Model the TV daemon's file owner on a non-root POSIX test host.
        def daemon_stat(fd):
            st = os.fstat(fd)
            return SimpleNamespace(st_uid=0, st_mode=st.st_mode, st_nlink=st.st_nlink)

        operation = partial(installation.device_operation, ownership=self.owner(), read=self.read)
        host.components_present = lambda: host.verify_baseline(host.prior)
        daemon_os = SimpleNamespace(**vars(os))
        daemon_os.fstat = daemon_stat
        with patch.object(cli, 'os', daemon_os), \
                patch.object(installation, 'device_operation', operation), \
                patch.object(installation, 'retry_staging_at_startup'):
            cli.worker(store, host)
        self.assertEqual(store.read('transaction')['homeResumePhase'], 'rolled-back')

    def round_trip(self):
        harness, first, last, slots, slot = self.signed_products()
        variant = 'no-root'
        prior = first['releases'][variant]
        self.apps = {}
        self.install_root('a'*32)
        clean = self.remove('a'*32)
        self.store(self.work / 'deploy').write('deploy', dict(
            version=1, app=self.setup.APPS['root'], stage='cancellation-admitted'))
        self.store(self.work / 'journal').write('bootstrap', {'phase': 'cancellation-admitted'})

        # A standalone install has no Desktop no-root lease. Read the actual
        # fixture IPKs referenced by the authenticated prior catalog.
        for component in prior['components']:
            app = component['application']
            raw = harness['asset'](self.prior[0], component)
            self.apps[app] = json.loads(package.data_files(raw)['usr/palm/applications/'+app+'/appinfo.json'])
        self.assertEqual(set(self.apps), set(unified_no_root.PAIR))
        self.check_pair()
        retained = self.expect('clean-removal', 'verified-clean', False)
        with self.assertRaises(installation.Busy):
            with self.setup.bootstrap_operation('no-root', False, self.check_pair, self.owner(), self.read):
                self.fail('An unrelated bootstrap claimed the standalone removal')
        self.assertEqual(self.owner().status(), retained)
        print('Root removed → standalone pair → enable-system-updates (verified-clean, terminal=false)', flush=True)
        with self.assertRaises(InterruptedError):
            with self.bootstrap() as lease:
                reserved = lease['id']
                raise InterruptedError('lost reply before bootstrap journal')
        self.expect('system-bootstrap', 'reserved', False)
        with self.bootstrap() as lease:
            self.assertEqual(lease['id'], reserved)
            self.store(self.work / 'journal').write('bootstrap', {'phase': 'complete'})
        self.expect('system-bootstrap', 'complete', True)
        self.assertEqual(self.owner().store.read('clean-removal-'+'a'*32), clean)

        print('Signed update → offline rollback → removal → Root', flush=True)
        with installation.device_operation('system-update', ownership=self.owner(), read=self.read):
            self.expect('system-update', 'reserved', False)
        result = harness['exercise'](
            self.work, self.target[0], self.public, variant, prior, last['releases'][variant],
            self.prior[0], self.target[0], slots, check_again=True, on_rollback=self.finish_rollback)
        self.assertEqual(result['productPhase'], 'rolled-back')
        for key in ('originalFilesRestored', 'profileRestored', 'offlineRollback', 'helperSettingsRestored'):
            self.assertIs(result[key], True, key)
        self.assertEqual(slots.active(), slot)
        self.expect('system-update', 'rolled-back', True)
        second = self.remove('b'*32)
        self.assertEqual(second['original']['components']['system-update']['phase'], 'rolled-back')
        self.install_root('c'*32, second)


if __name__ == '__main__':
    suite = unittest.TestSuite([ReleaseTransitions('test_round_trip')])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful() or bool(result.skipped) or result.testsRun != 1)
