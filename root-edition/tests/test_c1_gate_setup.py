"""The developer entry point validates locally before any SSH effect."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('c1_setup', ROOT/'setup_gate.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class SetupTests(unittest.TestCase):
    def test_unreviewed_install_never_connects(self):
        run = Mock()
        with patch('setup.ssh_options', return_value=['test-tv']), \
                patch('deploy.verify_bundle', side_effect=ValueError('not experimental')):
            with self.assertRaises(ValueError):
                setup.execute('install', 'test-tv', ROOT, run=run)
        run.assert_not_called()

    def test_legacy_mount_bundle_is_recovery_only_and_never_uploaded(self):
        run = Mock()
        with patch('setup.ssh_options', return_value=['test-tv']), \
                patch('deploy.verify_bundle', return_value={'files': {}}), \
                patch('deploy.checked_file', return_value=b'{"home_backend":"c1-native-gate","experimental":true}'):
            with self.assertRaisesRegex(ValueError, 'current compositor bundle'):
                setup.execute('install', 'test-tv', ROOT, run=run)
        run.assert_not_called()

    def test_native_install_preflight_rejects_legacy_mount_bundle(self):
        from install_device import LocalDevice

        release = b'{"home_backend":"c1-native-gate","experimental":true}'
        with patch('deploy.require_device'), patch('deploy.require_node'), \
                patch('deploy.verify_bundle', return_value={'files': {}}) as verify, \
                patch('install_device.safe_bytes', return_value=release), \
                patch('updater.bootstrap.verify_bundle') as updater:
            with self.assertRaisesRegex(ValueError, 'current compositor bundle'):
                LocalDevice().preflight(
                    ROOT, {'prepare_supervisor': False}, product=False, compositor=True
                )
        verify.assert_called_once_with(ROOT/'root', allow_experimental=True)
        updater.assert_not_called()

    def test_recovery_uses_retained_driver_and_explicit_backend(self):
        run = Mock()
        with patch('setup.ssh_options', return_value=['test-tv']):
            setup.execute('restore', 'test-tv', run=run)
        argv = run.call_args.args[0]
        self.assertEqual(argv[:2], ['ssh', 'test-tv'])
        self.assertIn('/var/lib/clean-your-tv-root/deploy.py restore --experimental-c1-gate', argv[-1])
        self.assertIn('unset PYTHONHOME PYTHONPATH', argv[-1])

    def test_unsupported_mode_never_connects(self):
        run = Mock()
        with self.assertRaises(ValueError):
            setup.execute('update', 'test-tv', run=run)
        run.assert_not_called()
