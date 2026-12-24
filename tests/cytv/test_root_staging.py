"""Fixed internal Root staging; no removable-media paths or firmware allowlists."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from cytv import root_staging
from cytv.errors import UserError


class RootStagingTests(unittest.TestCase):
    def test_removal_on_nonsticky_ramfs_uses_checked_internal_disk(self):
        remote = Mock()
        remote.run.side_effect = ['858458f6', '0 41ff', 'ef53', 'CYTV_ROOT_STAGE_READY',
                                  'disk 90000 100 89900 1% /var', 'CYTV_ROOT_STAGE_READY']
        stage = root_staging.create(remote, 'product', required=4096, clean_removal=True)
        self.assertRegex(stage, root_staging.ROOT + '/cytv-product-[a-f0-9]{32}$')
        self.assertIn('df -Pk /var/lib', remote.run.call_args_list[4].args[0])
        self.assertIn(stage.split('/')[-1], remote.run.call_args.args[0])
        self.assertFalse(any('mkdir /tmp/' in call.args[0] for call in remote.run.call_args_list))

    def test_nonsticky_ramfs_with_full_disk_never_falls_back_to_tmp(self):
        remote = Mock()
        remote.run.side_effect = ['858458f6', '0 41ff', 'ef53', 'CYTV_ROOT_STAGE_READY',
                                  'disk 90000 89999 1 99% /var']
        with self.assertRaises(UserError):
            root_staging.create(remote, 'product', required=4096, clean_removal=True)
        self.assertIn('df -Pk /var/lib', remote.run.call_args.args[0])

    def test_only_confirmed_ramfs_selects_persistent_staging(self):
        for ramfs in (False, True):
            remote = Mock()
            remote.run.return_value = 'CYTV_ROOT_STAGE_READY'
            with patch('cytv.storage._tmp_is_ramfs', return_value=ramfs), patch.object(root_staging, 'inspect') as inspect, patch('cytv.storage.check'):
                stage = root_staging.create(remote, 'c1-root')
            self.assertRegex(stage, (root_staging.ROOT if ramfs else '/tmp') + r'/cytv-c1-root-[a-f0-9]{32}$')
            self.assertEqual(inspect.call_count, int(ramfs))

    def test_removal_checks_the_actual_scratch_parent_before_creating_a_stage(self):
        for reply in ('0 41ff', '0 a1ff', '0 81ed', '1000 43ff', '', '0 43ff\nPRIVATE', None):
            with self.subTest(reply=repr(reply)):
                remote = Mock()
                remote.__dict__['_cytv_root_ramfs'] = False
                remote.run.side_effect = [reply]
                with self.assertRaises(UserError) as error:
                    root_staging.create(remote, 'product', clean_removal=True)
                self.assertEqual(error.exception.reason_code, 'cleanup-scratch-unverified')
                self.assertNotIn('PRIVATE', str(error.exception))
                remote.run.assert_called_once_with("LC_ALL=C stat -c '%u %f' /tmp", timeout=5)

        remote = Mock()
        remote.run.side_effect = ConnectionResetError()
        with self.assertRaises(ConnectionResetError):
            root_staging.check_cleanup_scratch(remote)

        for reply in ('0 41ed', '0 43ff\n'):
            remote = Mock()
            remote.__dict__['_cytv_root_ramfs'] = False
            remote.run.side_effect = [reply, '']
            stage = root_staging.create(remote, 'product', clean_removal=True)
            self.assertEqual(remote.run.call_args.args[0], 'umask 077; mkdir ' + stage)

    def test_unknown_temporary_type_never_falls_back_to_ram(self):
        for reply in ('', 'PRIVATE', OSError('unavailable')):
            remote = Mock(); remote.run.side_effect = [reply]
            with self.assertRaises(UserError):
                root_staging.create(remote, 'product', required=1024)
            remote.upload.assert_not_called()

    def test_verified_ramfs_decision_survives_later_unavailable_type_probe(self):
        remote = Mock(); remote.__dict__['_cytv_root_ramfs'] = True
        remote.run.return_value = 'CYTV_ROOT_STAGE_READY'
        with patch.object(root_staging, 'inspect'), patch('cytv.storage.check'):
            stage = root_staging.create(remote, 'product')
        self.assertTrue(stage.startswith(root_staging.ROOT+'/'))
        self.assertFalse(any('stat -f' in call.args[0] for call in remote.run.call_args_list))

    def test_missing_capability_proof_stops_before_upload(self):
        remote = Mock()
        remote.run.return_value = ''
        with self.assertRaises(UserError):
            root_staging.inspect(remote)
        remote.upload.assert_not_called()

    def test_unknown_stage_kind_and_cleanup_paths_are_rejected(self):
        for kind in ('../foreign', 'private', 'product;touch x'):
            with self.assertRaises(ValueError):
                root_staging.create(Mock(), kind)
        for base in ('/tmp', root_staging.ROOT):
            self.assertTrue(root_staging.product_path(base+'/cytv-product-'+'a'*32))
        for path in ('/mnt/usb/cytv-product-'+'a'*32, root_staging.ROOT+'/../cytv-product-'+'a'*32, root_staging.ROOT+'/cytv-product-'+'A'*32):
            self.assertFalse(root_staging.product_path(path))

    def test_persistent_retirement_is_inventory_bound_and_legacy_staging_is_kept(self):
        remote = Mock(); remote.run.return_value = 'CYTV_ROOT_STAGE_READY'
        stage = root_staging.ROOT+'/cytv-c1-root-'+'a'*32
        root_staging.retire(remote, stage, {'bundle.json':b'{}'})
        import hashlib
        command = remote.run.call_args.args[0]
        self.assertIn('bundle.json', command)
        root_staging.retire(remote, stage, digests={'bundle.json': hashlib.sha256(b'{}').hexdigest()})
        self.assertEqual(remote.run.call_args.args[0], command)
        remote.reset_mock()
        with self.assertRaises(ValueError):
            root_staging.retire(remote, stage, digests={'bundle.json': 'unverified'})
        remote.run.assert_not_called()
        root_staging.retire(remote, '/tmp/cytv-c1-root-'+'a'*32, {'bundle.json':b'{}'})
        remote.run.assert_not_called()
        with self.assertRaises(ValueError):
            root_staging.retire(remote, '/var/lib/foreign', {})

    @unittest.skipUnless(os.name == 'posix', 'TV staging fixture requires POSIX ownership and file modes')
    def test_real_script_refuses_foreign_directory_and_never_changes_its_mode(self):
        # Run the exact JS operation with a temporary test anchor and current UID.
        with tempfile.TemporaryDirectory() as temp:
            anchor = Path(temp)
            root = anchor/'clean-your-tv-root-staging'
            source = root_staging.PROGRAM.replace("'/var/lib'", json.dumps(str(anchor))).replace('uid!==0', 'uid!=='+str(os.getuid())).replace('process.getuid()!==0', 'process.getuid()!=='+str(os.getuid()))
            # The fixture anchor models the protected /var/lib boundary.
            source = source.replace("if(parent==='/')break", "if(parent===anchor)break")
            command = ['node', '-e', source, json.dumps({'root':str(root),'name':'cytv-product-'+'a'*32})]
            result = subprocess.run(command, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(root.stat().st_mode & 0o777, 0o700)
            self.assertEqual((root/('cytv-product-'+'a'*32)).stat().st_mode & 0o777, 0o700)
            nested = root/('cytv-product-'+'a'*32)/'runtime'
            nested.mkdir(mode=0o700)
            guard = nested/'c1-keyfilter-guard'
            guard.write_bytes(b'guardian')
            guard.chmod(0o700)
            root.chmod(0o777)
            result = subprocess.run(command, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(root.stat().st_mode & 0o777, 0o777)
