"""Desktop admission after a completed removal and a later LG Home reset."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_clean_removal as removal
from clean_removal import STOCK_HOME


class DesktopCleanChooser(unittest.TestCase):
    fixture = removal.PartialDeviceRemoval.fixture
    no_root_successor_fixture = removal.PartialDeviceRemoval.no_root_successor_fixture

    def setUp(self):
        driver, identifier, root, calls, present, binding = self.no_root_successor_fixture()
        self.driver, self.root = driver, root
        self.key = 'clean-removal-' + identifier
        self.defaults = {'home': STOCK_HOME}
        self.profiles = dict(defaultApps=dict(categories=dict(home=STOCK_HOME)),
                             idleApp=dict(appId=STOCK_HOME, support=True))
        self.chooser = dict(installed=True, launcher_active=False, external_home=False)
        device = driver.device
        original = device.rpc

        def rpc(method, data):
            if method.endswith('/getSystemSettings'):
                return dict(returnValue=True, settings=dict(defaultApps=self.defaults))
            if method.endswith('/getProfiles'):
                return dict(returnValue=True, profiles=self.profiles)
            if method == 'com.gathin.tvhome.renewal/disable':
                return dict(returnValue=True, state={'enabled': False})
            return original(method, data)

        device.rpc = rpc
        self.enterContext(patch.object(device, 'log'))
        self.enterContext(patch.object(device, 'home_chooser_state', return_value=self.chooser))
        result = driver.clean_remove(identifier, expected_lease=binding['lease'])
        if result['stage'] == 'restart-required':
            device.current_boot = '22222222-2222-2222-2222-222222222222'
            result = driver.clean_remove(identifier, result['removal'], binding['lease'])
        self.assertEqual(result['stage'], 'verified-clean', result.get('last_failure'))
        self.assertEqual(result['routes'], [STOCK_HOME]*3)
        self.receipt = driver.store.read(self.key)
        self.defaults['home'] = None

    def test_reset_after_removal_does_not_change_the_saved_proof(self):
        for home in (None, '', STOCK_HOME):
            self.defaults['home'] = home
            self.assertEqual(self.driver.inspect().get('chooser_stock_verified', False), home != STOCK_HOME)
            self.assertEqual(self.driver.store.read(self.key), self.receipt)

    def test_only_inactive_chooser_and_matching_stock_profiles(self):
        for target, change in (
                (self.defaults, dict(home=False)), (self.defaults, dict(home='other')),
                (self.profiles['defaultApps']['categories'], dict(home='other')),
                (self.profiles['idleApp'], dict(appId='other')), (self.profiles['idleApp'], dict(support=False)),
                (self.chooser, dict(installed=False)), (self.chooser, dict(launcher_active=True)),
                (self.chooser, dict(launcher_active=None)), (self.chooser, dict(external_home=True))):
            with self.subTest(change=change), patch.dict(target, change), self.assertRaises(ValueError):
                self.driver.inspect()
        self.defaults.clear()
        with self.assertRaises(ValueError):
            self.driver.inspect()

    def test_recheck_before_archiving_refuses_changed_profiles(self):
        record = self.driver._clean_record(self.driver.ownership.status())
        self.assertEqual(record['routes'], {'mode': 'chooser-stock'})
        self.profiles['idleApp']['support'] = False
        with self.assertRaises(ValueError):
            self.driver.device.verify_clean(record)

    def test_override_or_active_root_cannot_be_accepted(self):
        import install_device
        exists = install_device.os.path.lexists
        def with_override(path):
            return str(path) == '/var/webos-profile/override/clean-your-tv-root.json' or exists(path)
        with patch.object(install_device.os.path, 'lexists', side_effect=with_override), self.assertRaises(ValueError):
            self.driver.inspect()
        root = install_device.checked_store(self.root, self.driver.store.uid)
        root.write('deploy', dict(version=1, app=install_device.APP, stage='installed-recovery-only'))
        with self.assertRaises(ValueError):
            self.driver.inspect()

    def test_earlier_or_changed_records_do_not_qualify(self):
        for change in (dict(done=[]), dict(profileless_cleanup_eligible=False),
                       dict(routes=['other', STOCK_HOME, STOCK_HOME]),
                       dict(result=dict(self.receipt['result'], verified_clean=False))):
            self.driver.store.write(self.key, dict(self.receipt, **change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.driver.inspect()

    def test_real_successor_retains_original_lease_binding(self):
        import provision
        device = self.driver.device
        def deploy(payload, options):
            with patch.object(provision, 'secure', lambda path: (Path(self.driver.store.root)/path.name).read_bytes()):
                self.assertTrue(provision.chooser_install_pending())
                self.driver.store.write(self.key, dict(self.receipt, done=[]))
                self.assertFalse(provision.chooser_install_pending())
        with patch.object(device, 'preflight'), patch.object(device, 'inspect', return_value={'state': 'fresh'}), \
                patch.object(device, 'deploy', side_effect=deploy) as submitted, patch.object(device, 'updater'), \
                patch.object(device, 'readback', return_value={'verified': True}):
            fresh = self.driver.install('7'*32, device.payload)
        self.assertEqual(fresh['state'], 'complete', fresh)
        submitted.assert_called_once()
