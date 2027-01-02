"""Root split OTA admission and health checks without touching live inputs."""
from unittest.mock import Mock, patch

from test_device import DeviceBase
from system_updater.support import package


class RootSplitUpdate(DeviceBase):
    def setUp(self):
        super().setUp()
        self.candidate = dict(edition='root', schema=2, supervisor=4,
                              components=[dict(name='root', version='2.0.0', application='click.cytv.root.home')])
        self.prior = dict(edition='root', schema=2, supervisor=3,
                           components=[dict(name='root', version='1.0.0', application='click.cytv.root.home')])
        self.tx = dict(edition='root', candidate=self.candidate, prior=self.prior)
        self.saver, self.popup, self.overlay = package.SCREENSAVER, package.RIBBON, package.OVERLAY
        self.new = {self.saver: ('1.0.0', {}), self.popup: None, self.overlay: ('2.0.0', {})}
        self.old = {self.saver: ('1.0.0', {}), self.popup: ('1.0.0', {}), self.overlay: None}
        self.device.companion_targets = lambda tx, rollback: (self.old, self.new) if rollback else (self.new, self.old)
        self.device._root_integrity = lambda: None
        self.device.require_stock_chooser = lambda: None
        chooser = self.device.installed_root/'usr/palm/applications/org.webosbrew.homechooser'
        chooser.mkdir()
        lg = 'com.webos.app.home'
        self.status = dict(external_home='home-chooser', persistent_enable_available=False,
                           journal_exists=False, intent=None,
                           effective=dict(sam_home=lg, profiles=dict(defaultApps=dict(categories=dict(home=lg)),
                                                                    idleApp=dict(appId=lg, support=True))))
        self.device.runtime = lambda mode: self.status

    def test_chooser_and_complete_prior_companion_set_are_required(self):
        with patch.object(package, 'installed_companion', return_value=True) as matches:
            self.device.check_root_transition(self.candidate, self.prior)
            matches.assert_any_call(self.device.installed_root, None, self.device.uid, self.overlay)
            for change in (dict(external_home=None), dict(intent={'enabled': False}), dict(journal_exists=True),
                           dict(effective={'profiles': {}})):
                with patch.dict(self.status, change), self.assertRaises(ValueError):
                    self.device.check_root_transition(self.candidate, self.prior)
            matches.return_value = False
            with self.assertRaisesRegex(ValueError, 'rollback baseline'):
                self.device.check_root_transition(self.candidate, self.prior)

    def test_reject_legacy_offer_mixed_recipe_and_unannounced_split(self):
        with patch.object(package, 'installed_companion', return_value=True):
            with self.assertRaisesRegex(ValueError, 'protocol mismatch'):
                self.device.check_root_transition(dict(self.candidate, supervisor=3), self.prior)
            with patch.dict(self.new, {self.popup:self.old[self.popup]}), self.assertRaises(ValueError):
                self.device.check_root_transition(self.candidate, self.prior)
            self.new, self.old = self.old, self.new
            with self.assertRaisesRegex(ValueError, 'compatible System Update'):
                self.device.check_root_transition(self.prior, self.candidate)

    def test_migration_requires_new_component_versions(self):
        with patch.object(package, 'installed_companion', return_value=True):
            self.candidate['components'][0]['version'] = '1.0.0'
            with self.assertRaisesRegex(ValueError, 'new Home'):
                self.device.check_root_transition(self.candidate, self.prior)

    def test_completed_rollback_withdraws_only_when_reverting_to_popup(self):
        device = self.device
        device.require_normal_root = device.check_legacy = device.snapshot_mutable = lambda: None
        device._guard = Mock()
        device.rpc = Mock()
        device.runtime = Mock(side_effect=lambda mode, *args: self.status if mode == 'status' else 'absent')
        tx = dict(self.tx, id='a'*32, phase='rolling-back', resumeCycle='rollback')
        device.suspend(tx)
        device.runtime.assert_called_with('suspend-popup-rollback', tx['id'])
        self.old = self.new
        device.suspend(tx)
        device.runtime.assert_called_with('suspend-update', tx['id'])

    def test_sam_metadata_must_match_both_windows_after_rollback_or_commit(self):
        with patch.object(package, 'installed_companion', return_value=True):
            for rollback in (True, False):
                version = '1.0.0' if rollback else '2.0.0'
                windows = {'click.cytv.root.home': 'popup' if rollback else 'card',
                           self.overlay: 'overlay', self.popup: 'popup'}
                def rpc(uri, payload):
                    app = payload['id']
                    return dict(returnValue=True, appInfo=dict(id=app, version=version,
                                                                defaultWindowType=windows[app]))
                self.device.rpc = rpc
                self.assertTrue(self.device.verify_screensaver(self.tx, rollback))
                windows['click.cytv.root.home'] = 'card' if rollback else 'popup'
                self.assertFalse(self.device.verify_screensaver(self.tx, rollback))
