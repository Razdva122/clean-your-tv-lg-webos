"""Interruption and admission tests for the pinned one-time Setup conversion."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from cytv import root_ota_reader as reader, upgrade_root_reader as host


@unittest.skipUnless(hasattr(os, 'O_NOFOLLOW'), 'webOS filesystem primitives')
class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.old = {'service.js': b'service', 'system_updater/policy.js': b'old',
                    'package_data.py': b'before', 'system-updater.ipk': b'same ipk'}
        self.new = dict(self.old, **{'system_updater/policy.js': b'new', 'package_data.py': b'after'})
        self.source = self.bundle(self.old)
        self.target = self.bundle(self.new)
        self.size = len(self.old['system-updater.ipk'])
        self.guard = mock.Mock()
        self.seed()

    def bundle(self, files):
        return {'files': {k: reader.sha(v) for k, v in files.items()}}

    def seed(self):
        reader.populate(self.root, self.source, self.old, self.size)
        (self.root / 'current-root.json').write_bytes(b'unchanged')
        (self.root / 'profile').write_bytes(b'profile')

    def convert(self, apply=True):
        return reader.transition(self.root, self.source, self.target, self.new, self.size, apply, self.guard)

    def test_check_does_not_change_reader(self):
        self.assertEqual(self.convert(False), 'eligible')
        self.assertFalse((self.root / reader.ORIGIN).exists())
        self.assertEqual((self.root / 'code/package_data.py').read_bytes(), b'before')

    def test_interruption_after_every_commit_point(self):
        original = (self.root / 'bootstrap-bundle.json').read_bytes()
        for stop in range(1, 6):
            with self.subTest(stop=stop):
                (self.root / reader.ORIGIN).unlink(missing_ok=True)
                self.seed()
                real = reader.write
                count = 0

                def interrupt(*args):
                    nonlocal count
                    real(*args)
                    count += 1
                    if count == stop:
                        raise InterruptedError

                with mock.patch.object(reader, 'write', interrupt):
                    with self.assertRaises(InterruptedError):
                        self.convert()
                self.assertEqual(self.convert(False), 'current' if stop == 5 else 'resume')
                self.convert()
                self.assertEqual(self.convert(), 'current')
                backup = json.loads((self.root / reader.ORIGIN).read_bytes())
                self.assertEqual(backup['anchor'], json.loads(original))
                self.assertEqual(backup['receipt']['code'], reader.inventory(self.source))
                self.assertEqual(json.loads((self.root / 'infrastructure.json').read_bytes())['code'],
                                 reader.inventory(self.target))
                self.assertEqual((self.root / 'current-root.json').read_bytes(), b'unchanged')
                self.assertEqual((self.root / 'profile').read_bytes(), b'profile')

    def test_guard_refusal(self):
        self.guard.side_effect = ValueError('pending operation')
        with self.assertRaisesRegex(ValueError, 'pending operation'):
            self.convert()
        self.assertFalse((self.root / reader.ORIGIN).exists())

    def test_missing_origin(self):
        (self.root / 'code/package_data.py').write_bytes(b'after')
        with self.assertRaisesRegex(ValueError, 'unowned'):
            self.convert()

    def test_out_of_order(self):
        (self.root / 'code/system_updater/policy.js').write_bytes(b'new')
        with self.assertRaisesRegex(ValueError, 'out of order'):
            self.convert()

    def test_unknown_code(self):
        (self.root / 'code/service.js').write_bytes(b'foreign')
        with self.assertRaisesRegex(ValueError, 'unrecognized'):
            self.convert()

    def test_unverified_origin(self):
        (self.root / reader.ORIGIN).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'backup'):
            self.convert()

    def test_different_system_ipk(self):
        self.target['files']['system-updater.ipk'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'different supervisor'):
            self.convert()

    def test_indirect_file(self):
        path = self.root / 'code/service.js'
        path.unlink()
        path.symlink_to(self.root / 'profile')
        with self.assertRaises(OSError):
            self.convert()

    def test_wrong_setup_pin(self):
        (self.root / 'click.cytv.installer_1.0.7_all.ipk').write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'wrong published'):
            host.release(self.root, '1.0.7')

    def test_completed_transition_still_requires_ownership(self):
        self.convert()
        self.guard.side_effect = ValueError('pending')
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.convert()

    def test_changed_receipt(self):
        path = self.root / 'infrastructure.json'
        path.write_bytes(path.read_bytes().replace(b'"schema": 1', b'"schema": true'))
        with self.assertRaisesRegex(ValueError, 'foreign'):
            self.convert()


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.prior = dict(schema=2, supervisor=1, edition='root', release='v0.0.0', components=[
            dict(name='root', application='click.cytv.root.home', local=True, version='0.34.3'),
            dict(name='root-infrastructure', local=True, version='0.34.3')])
        self.store, self.device = mock.Mock(), mock.Mock()
        self.store.read.return_value = self.prior
        self.device.verify_baseline.return_value = True

    def test_local_setup_baseline(self):
        reader.original_root(self.store, self.device)
        self.device.verify_baseline.assert_called_once_with(self.prior)
        self.device.require_split_owner.assert_called_once_with()

    def test_wrong_version(self):
        self.prior['components'][0]['version'] = '0.35.0'
        with self.assertRaisesRegex(ValueError, 'unexpected'):
            reader.original_root(self.store, self.device)

    def test_already_changed(self):
        self.store.read.side_effect = [self.prior, dict(self.prior, release='v1.40.0')]
        with self.assertRaisesRegex(ValueError, 'original'):
            reader.original_root(self.store, self.device)

    def test_cache_mismatch(self):
        self.device.verify_baseline.return_value = False
        with self.assertRaisesRegex(ValueError, 'cache'):
            reader.original_root(self.store, self.device)


class OfferTests(unittest.TestCase):
    def setUp(self):
        self.catalog = dict(schema=2, engine=dict(version='2.0.5', sha256=reader.ENGINE), releases={
            key: dict(release='v1.41.1', supervisor=4, edition='root', components=[
                dict(name='root', version='0.35.0', sha256=digest),
                dict(name='root-infrastructure', version='0.35.0', sha256=reader.INFRA)])
            for key, digest in reader.HOME.items()})

    def test_patch_preserving_both_variants(self):
        reader.check_catalog(self.catalog)

    def test_mixed_target(self):
        self.catalog['releases']['root-720p']['release'] = 'v1.41.0'
        with self.assertRaisesRegex(ValueError, 'changed Root offer'):
            reader.check_catalog(self.catalog)

    def test_rebuilt_payload(self):
        self.catalog['releases']['root']['components'][0]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'payload'):
            reader.check_catalog(self.catalog)

    def test_unknown_release(self):
        for item in self.catalog['releases'].values():
            item['release'] = 'v1.42.0'
        with self.assertRaisesRegex(ValueError, 'target release'):
            reader.check_catalog(self.catalog)


class ConsoleTests(unittest.TestCase):
    def test_verify_offline_never_opens_profile(self):
        with mock.patch.object(host, 'program', return_value=b'pass') as program, \
                mock.patch.object(host.state, 'Store') as store, mock.patch('builtins.print'):
            host.main(['--packages', 'dir', '--verify-packages'])
        program.assert_called_once_with(Path('dir'), 'check')
        store.assert_not_called()

    def test_no_implicit_apply(self):
        for args in (['--host', 'tv', '--app'], ['--verify-packages', '--apply'],
                     ['--host', 'tv', '--apply', '--rehearse']):
            with self.subTest(args=args), mock.patch('sys.stderr'), self.assertRaises(SystemExit) as exc:
                host.main(['--packages', 'dir', *args])
            self.assertEqual(exc.exception.code, 2)
