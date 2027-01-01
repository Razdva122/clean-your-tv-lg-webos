"""Install/boot/removal contract for the Home Chooser development pair."""
import os
from unittest.mock import patch

import test_external_home as chooser
import test_native_input as native
import helper_bridge
import package_identity

CARD = 'click.cytv.root.home'


class SplitCardInput(chooser.ExternalHomeCase):
    write_lease = chooser.ExternalHomeCliTests.write_lease
    call = native.NativeInputTests.call
    saved = native.NativeInputTests.saved

    def setUp(self):
        super().setUp()
        # Keep the sibling installer lease private to this test.
        self.root = self.root/'root'
        self.root.mkdir(mode=0o700)
        self.baseline = dict(type='HDMI_3', appId='com.webos.app.hdmi3')
        self.last = dict(self.baseline)
        self.devices, self.calls = [], []
        self.startup, self.fault_hook = 'on', None
        self.app = dict(id=CARD, defaultWindowType='card', transparent=False,
                        supportGIP=True, appCategory=['home'], cytvProductGeneration=2)
        self.status = dict(chooser.NEVER, candidate=CARD)
        self.helper = dict(blocked=False)
        self.chooser = self.root/'chooser'
        self.chooser.mkdir()
        d = self.cli.d
        for target, name, value in (
            (d, 'STATE', self.root), (d, 'CANDIDATE', CARD),
            (d, 'FAILSAFE', self.root/'failsafe'), (d, 'TARGET', self.root/'override'),
            (d, 'sam_transport', lambda: self), (self.cli, 'SPLIT_CARD_INPUT', True),
            (self.cli, 'CHOOSER_APP', self.chooser), (self.cli, 'gate_backend', lambda: None),
            (self.cli, '_status', lambda gate: self.status),
            (helper_bridge, 'require_idle', lambda: self.helper),
            (package_identity, 'identity', lambda owner, **kw: self.app)
        ):
            item = patch.object(target, name, value)
            self.patches.append(item)
            item.start()

    def install(self):
        return self.cli.main('external-home', 'home-chooser', chooser.OPERATION)

    def test_explicit_migration_startup_does_not_change_home_or_rearm_itself(self):
        with self.assertRaises(ValueError):
            self.cli.manual_card_input('card-on')
        self.cli.main('external-home', 'home-chooser')
        self.assertFalse(self.cli.main('status')['card_startup'])
        self.assertFalse(self.calls)
        self.assertEqual(self.cli.manual_card_input('card-on')['native_input'], 'active')
        self.assertTrue(self.cli.main('status')['card_startup'])
        self.last = dict(type='HDMI_2', appId='com.webos.app.hdmi2')
        self.assertEqual(self.cli.manual_card_input('card-off')['native_input'], 'disabled')
        self.assertEqual(self.last['type'], 'HDMI_2')
        self.assertFalse(self.cli.main('status')['card_startup'])
        self.startup = 'off'
        self.assertEqual(self.cli.manual_card_input('card-on')['native_input'], 'preserved-startup-setting')
        self.assertFalse(self.devices)
        self.assertFalse((self.root/'persistent-intent.json').exists())
        self.write_lease('readback')
        with self.assertRaises(RuntimeError):
            self.cli.manual_card_input('card-on')

    def test_manual_choice_preserves_input_changed_while_registering(self):
        self.cli.main('external-home', 'home-chooser')
        def change(method, payload):
            if method == 'addDevice':
                self.last = dict(type='HDMI_2', appId='com.webos.app.hdmi2')
        self.fault_hook = change
        self.assertEqual(self.cli.manual_card_input('card-on')['native_input'], 'preserved-startup-setting')
        self.assertEqual(self.last['type'], 'HDMI_2')
        self.assertFalse(self.devices)
        self.assertEqual(self.saved()['phase'], 'disabled')
        self.assertNotIn('setLastInput', [key for key, value in self.calls])

    def test_setup_retry_boot_and_removal_without_sam_mutations(self):
        self.write_lease('readback')
        self.assertEqual(self.install()['native_input'], 'active')
        self.assertEqual(self.last, dict(type='MVPD_IP', appId=CARD))
        self.assertEqual(self.saved()['baseline'], self.baseline)
        self.assertEqual(self.install()['native_input'], 'active')
        self.assertEqual([m for m, _ in self.calls].count('addDevice'), 1)
        self.assertEqual([m for m, _ in self.calls].count('setLastInput'), 1)
        self.write_lease('complete', terminal=True)
        self.assertEqual(self.cli.main('boot'), 'external-home')
        self.assertEqual(self.saved()['phase'], 'active')
        self.assertFalse((self.root/'persistent-intent.json').exists())
        self.assertFalse((self.root/'profile-trial.json').exists())
        self.assertEqual(self.cli.main('restore'), 'absent')
        self.assertEqual(self.saved()['phase'], 'disabled')
        self.assertEqual(self.last, self.baseline)
        self.assertEqual(self.devices, [])
        self.assertLessEqual({m for m, _ in self.calls}, {
            'getSystemSettings', 'getAllInputStatus', 'getLastInput',
            'setLastInput', 'addDevice', 'deleteDevice'})

    def test_desktop_card_requires_chooser_permission_and_visible_entry(self):
        self.write_lease('readback')
        self.app.pop('cytvProductGeneration')
        self.app.update(cytvSplitDesktop=True, visible=True)
        with self.assertRaisesRegex(ValueError, 'Verified Root CARD'):
            self.install()
        self.app.update(requiredPermissions=['org.webosbrew.homechooser.applications'])
        self.assertEqual(self.install()['native_input'], 'active')

    def test_external_record_alone_does_not_authorize_selection(self):
        self.cli.main('external-home', 'home-chooser')
        self.write_lease('readback', record=dict(home_manager=None))
        with self.assertRaises(ValueError):
            self.install()
        self.assertFalse(self.calls)

    def test_disabled_startup_is_preserved(self):
        self.write_lease('readback')
        self.startup = 'off'
        self.assertEqual(self.install()['native_input'], 'preserved-startup-setting')
        self.assertEqual(self.last, self.baseline)
        self.assertFalse(self.devices)

    def test_retry_cannot_override_new_source_or_rearm_after_explicit_restore(self):
        self.write_lease('readback')
        self.install()
        hdmi = dict(type='HDMI_2', appId='com.webos.app.hdmi2')
        self.last = hdmi
        self.install()
        self.cli.main('restore')
        self.assertEqual(self.last, hdmi)
        with self.assertRaisesRegex(ValueError, 'requires recovery'):
            self.install()
        self.assertFalse(self.devices)

    def test_lost_add_response_is_recovered_without_replay(self):
        self.write_lease('readback')
        def fault(method, payload):
            if method == 'addDevice':
                self.devices.append(dict(appId=CARD, id='MVPD_IP-' + CARD))
                raise TimeoutError('lost ack')
        self.fault_hook = fault
        with self.assertRaises(TimeoutError):
            self.install()
        self.fault_hook = None
        self.assertEqual(self.saved()['phase'], 'adding')
        with self.assertRaisesRegex(ValueError, 'requires recovery'):
            self.install()
        self.cli.main('restore')
        self.assertFalse(self.devices)
        self.assertEqual([m for m, _ in self.calls].count('addDevice'), 1)

    def test_changed_card_unverified_state_and_emergency_block_do_not_select(self):
        self.write_lease('readback')
        for change in (patch.dict(self.app, defaultWindowType='popup'),
                       patch.dict(self.app, supportGIP=False),
                       patch.dict(self.status, journal_exists=True),
                       patch.dict(self.status, recovery={'integrity_verified': False}),
                       patch.dict(self.helper, blocked=True)):
            with change, self.assertRaises(ValueError):
                self.install()
        self.cli.d.FAILSAFE.touch()
        with self.assertRaises(ValueError):
            self.install()
        self.assertFalse(self.calls)
        self.assertFalse(os.path.lexists(self.record_path))
