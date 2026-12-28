"""Developer Mode storage fallback and original-artifact recovery."""
import hashlib
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

from cytv import no_root_observer as observer, operations, package, storage
from cytv.errors import UserError
from tests.cytv import test_operations


HOME = 'usr/palm/applications/com.gathin.tvhome/'
SAVER = 'usr/palm/applications/com.cleanyourtv.screensaver/'


def install_media(installer, available_kib):
    """Keep the real Ribbon descriptors, but use small fixture popup resources."""
    manifest, payload = installer.manifest, installer.payload
    files = package.data_files((payload / 'launcher.ipk').read_bytes())
    files[HOME + 'index.html'] = b'<!DOCTYPE html><html lang="en"></html>'
    for path in ['builtin-themes.json', 'builtin-theme-files.json', 'themes/ribbon/cytv-theme.json']:
        files[HOME + path] = (Path('launcher') / path).read_bytes()
    theme = json.loads(files[HOME + 'themes/ribbon/cytv-theme.json'])
    for variant in theme['wallpaperVideo']['variants']:
        path = 'themes/ribbon/' + variant['path']
        files[HOME + path] = (Path('launcher') / path).read_bytes()
    files[HOME + 'wallpapers/black-hole-stream.mp4'] = b'stream'
    files[HOME + 'unrelated.mp4'] = b'preserve'
    from scripts.screensaver_package import add_companion_resources
    info = dict(id=package.SCREENSAVER_APP, version='0.0.3', type='web', main='index.html',
                visible=False, defaultWindowType='popup')
    popup = {'appinfo.json': json.dumps(info).encode(), 'index.html': b'<!DOCTYPE html><html></html>'}
    for name in ('icon.png', 'compat-polyfills.js', 'compat-LICENSE.txt', 'renderer.js', 'settings.js', 'style.css'):
        popup[name] = name.encode()
    for scene in ('alpine', 'ribbon'):
        for suffix in ('-photo.jpg', '-video.mp4', '-video-1080p.mp4', '-CREDITS.txt', '-LICENSE.txt'):
            popup['backgrounds/' + scene + suffix] = (scene + suffix).encode()
    for variant in theme['wallpaperVideo']['variants']:
        key = 'backgrounds/ribbon-video' + ('-1080p' if variant['quality'] == '1080p' else '') + '.mp4'
        popup[key] = files[HOME + 'themes/ribbon/' + variant['path']]
    add_companion_resources(files, HOME, 'screensaver-companion', info, popup)
    saver = {SAVER + name: raw for name, raw in popup.items()}
    saver['usr/palm/packages/com.cleanyourtv.screensaver/packageinfo.json'] = json.dumps(
        dict(id=info['id'], version=info['version'], app=info['id'], services=[])).encode()
    installer.confirm_lightweight = lambda: True
    manifest.update(screensaver='screensaver.ipk', screensaver_version=info['version'], lightweight_media=1)
    for name, data in [('launcher.ipk', package.ipk(operations.HOME, manifest['home_version'], files)),
                       ('screensaver.ipk', package.ipk(info['id'], info['version'], saver))]:
        (payload / name).write_bytes(data)
        manifest['files'][name] = hashlib.sha256(data).hexdigest()
    original = installer.remote.run

    def run(command, **kwargs):
        if command == 'LC_ALL=C df -Pk /media/developer':
            return f'/dev/apps 200000 100000 {available_kib} 50% /media/developer'
        return original(command, **kwargs)
    installer.remote.run = run


class LightweightTests(unittest.TestCase):
    def setUp(self):
        fixture = test_operations.OperationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.installer = fixture.installer(test_operations.Remote())
        self.inventory = fixture.inventory
        inventory = dict(present=[], blocked=[], root_present=[], footprints=[], startup_services=[],
                         staging_ids=[], legacy_registered=[], resident_installer=False,
                         protected_targets=[], external_update_hint=None)
        device = patch('cytv.no_root_cleanup._device', return_value=inventory)
        self.device = device.start()
        self.addCleanup(device.stop)
        self.messages = []
        self.installer.progress = self.messages.append

    def pending(self):
        return self.installer.store.pending(self.installer.profile)

    def selected(self, kib):
        install_media(self.installer, kib)
        self.installer.continue_no_root = lambda pending: pending
        with patch.object(observer, 'begin', side_effect=lambda i, a, bundles, *args, **kw: bundles), \
                patch.object(observer, 'continue_operation', side_effect=lambda i, pending, **kw: pending):
            selected = self.installer.install(self.inventory, 'paired')
        return {name: package.data_files(raw) for name, raw in selected.items()}

    def test_shortfall_selects_consistent_home_and_reversible_companion(self):
        artifacts = self.selected(45000)
        home, saver = artifacts['launcher.ipk'], artifacts['screensaver.ipk']
        self.assertIn(HOME + 'unrelated.mp4', home)
        self.assertNotIn(HOME + 'wallpapers/black-hole-stream.mp4', home)
        self.assertFalse(any('/videos/4k-' in name for name in home))
        self.assertIn(SAVER + 'backgrounds/ribbon-video-1080p.mp4', saver)
        self.assertNotIn(SAVER + 'backgrounds/ribbon-video.mp4', saver)
        self.assertIn(SAVER + 'backgrounds/ribbon-photo.jpg', saver)
        self.assertEqual(home[HOME + 'apps.js'], package.inventory_script(self.inventory) +
                         package.connection_marker('developer-mode'))
        registry = json.loads(home[HOME + 'builtin-themes.json'])
        entry = next(t for t in registry['themes'] if t['id'] == 'builtin:ribbon')
        descriptor = home[HOME + entry['url']]
        self.assertEqual(entry['digest'], hashlib.sha256(descriptor).hexdigest())
        self.assertEqual([v['quality'] for v in json.loads(descriptor)['wallpaperVideo']['variants']], ['1080p'])
        self.assertFalse(any('/videos/4k-' in path for path in json.loads(home[HOME + 'builtin-theme-files.json'])))
        support = runpy.run_path('root-edition/updater/package.py')
        self.assertEqual(support['companion_files'](home, HOME), ('0.0.3', saver))
        recipe = HOME + 'screensaver-companion/manifest.json'
        original = json.loads(home[recipe])
        for invalid in [dict(original, schema=1), dict(original, schema=True),
                        dict(original, files={k: v for k, v in original['files'].items()
                                              if k != 'backgrounds/alpine-video-1080p.mp4'})]:
            with self.assertRaises(ValueError):
                support['companion_files']({**home, recipe: json.dumps(invalid)}, HOME)
        with self.assertRaises(ValueError):
            support['companion_files']({support['SCREENSAVER_RECIPE']: home[recipe]})
        with self.assertRaises(ValueError):
            support['companion_files']({**home, HOME + 'index.html': b'<html></html>'}, HOME)
        self.assertTrue(any('1080p' in line for line in self.messages))
        self.assertTrue(any('shortfall' in line and 'shortfall 0.0' not in line for line in self.messages))

    def test_consent_required_before_receipt(self):
        install_media(self.installer, 45000)
        for callback, error in [(None, storage.TVStorageShortfall), (lambda: False, EOFError)]:
            self.installer.confirm_lightweight = callback
            with self.assertRaises(error):
                self.installer.install(self.inventory, 'paired')
            self.assertIsNone(self.pending())
            self.assertFalse(self.installer.remote.uploads)

        def changed():
            self.installer.remote.installed.append({'id': operations.HOME, 'version': '9.9.9'})
            return True
        self.installer.confirm_lightweight = changed
        with self.assertRaises(storage.TVStorageShortfall):
            self.installer.install(self.inventory, 'paired')
        self.assertIsNone(self.pending())
        self.assertFalse(self.installer.remote.uploads)

    def test_root_dispatch_never_selects_no_root_media(self):
        self.installer.profile['edition'] = 'root'
        self.installer.confirm_lightweight = lambda: self.fail('unexpected media offer')
        with patch.object(self.installer, 'select_graphics'), patch.object(self.installer, 'preflight'), \
                patch.object(self.installer, 'install_root', return_value='root') as root:
            self.assertEqual(self.installer.install(self.inventory), 'root')
            root.assert_called_once_with(self.inventory, False, None)

    def test_normal_capacity_retains_4k(self):
        artifacts = self.selected(160000)
        self.assertIn(HOME + 'wallpapers/black-hole-stream.mp4', artifacts['launcher.ipk'])
        self.assertIn(SAVER + 'backgrounds/ribbon-video.mp4', artifacts['screensaver.ipk'])

    def test_shared_volume_charges_scratch_and_one_reserve_for_selected_files(self):
        from cytv.lightweight import compact
        install_media(self.installer, 45000)
        full = {p.name: p.read_bytes() for p in self.installer.payload.glob('*.ipk')}
        small = compact(full)
        budget = storage.install_budget(small).requirements
        needed = sum(budget.values()) + storage.RESERVE
        available = (needed - 1) // 1024
        original = self.installer.remote.run

        def shared(command, **kwargs):
            if command.startswith('LC_ALL=C df -Pk '):
                return f'/dev/shared 200000 100000 {available} 50% /'
            return original(command, **kwargs)

        self.installer.remote.run = shared
        with self.assertRaises(storage.TVStorageShortfall) as caught:
            self.installer._no_root_packages(full)
        row, = caught.exception.measurements
        self.assertEqual(row['required_bytes'], needed)
        available += 1
        self.assertEqual(self.installer._no_root_packages(full)[0], small)

    def test_legacy_and_root_ssh_keep_the_original_budget_on_shortfall(self):
        bundles = {package.SCREENSAVER_IPK: b'fixture'}
        for connection, recipe in [('developer-mode', None), ('root-ssh', 1)]:
            with self.subTest(connection=connection):
                self.installer.profile['connection'] = connection
                self.installer.manifest['lightweight_media'] = recipe
                with patch.object(storage, 'install', side_effect=storage.TVStorageShortfall([], [])) as check:
                    with self.assertRaises(storage.TVStorageShortfall):
                        self.installer._no_root_packages(bundles)
                    check.assert_called_once_with(self.installer.remote, bundles, self.installer.progress,
                                                  root=False, no_root_root_ssh=connection == 'root-ssh')
                self.assertFalse(self.installer.remote.calls)

    def test_desktop_inventory_can_pass_without_a_verified_1080p_offer(self):
        from cytv import cli, diagnostics
        from cytv.desktop import DesktopConsole

        installer = self.installer
        install_media(installer, 45000)
        remote = installer.remote
        remote.close = lambda: None
        (installer.payload / 'fallback.png').write_bytes(b'fallback')
        self.device.return_value['legacy_registrations_unverified'] = True
        for catalogs, inputs, reason in [(False, True, 'app-catalogs'), (True, False, 'tv-inputs'),
                                         (True, True, 'installation-state')]:
            directory = installer.store.root / reason
            events = []
            with self.subTest(reason=reason), patch('cytv.tv.SSAP') as ssap, \
                    patch('cytv.cli.package.verify_payload', return_value=installer.manifest), \
                    patch('cytv.installer_update.offer', return_value=True), patch.object(observer, 'begin') as begin:
                tv = ssap.return_value.__enter__.return_value
                tv.inventory.return_value = self.inventory
                tv.key = 'paired'
                tv.inputs_available = inputs
                tv.clear_media_catalogs = catalogs
                result = cli.interactive_main(
                    ['install', '--host', '192.0.2.10', '--edition', 'no-root', '--language', 'en',
                     '--data-dir', str(directory)], payload_root=installer.payload,
                    connect=lambda *a, **kw: remote, inspect=lambda *a: {}, ask=lambda _: 'y',
                    write=DesktopConsole(lambda kind, value: events.append((kind, value))))
                self.assertEqual(result, 2, events)
                begin.assert_not_called()
                self.assertFalse(remote.uploads)
                path, = (directory / 'reports').glob('diagnostic-*.json')
                report = json.loads(path.read_text())
                self.assertEqual(report['media_blocker'], reason)
                self.assertEqual(report['reason_code'], 'tv-storage-full')
                self.assertTrue(report['storage_shortfalls'])
                self.assertIsNone(report['pending'])
                message = storage.MEDIA_BLOCKERS[reason]
                self.assertTrue(any(k == 'error' and message in v for k, v in events))
                self.assertIn(message, diagnostics.issue_draft(report)['body'])
                if reason == 'installation-state':
                    detail = 'legacy-unverified'
                    self.assertEqual(report['media_blocker_detail'], detail)
                    self.assertEqual(report['previous_attempt_failure']['media_blocker_detail'], detail)
                    self.assertIn(storage.MEDIA_DETAILS[detail], diagnostics.issue_draft(report)['body'])
                    report['media_blocker_detail'] = ['PRIVATE']
                    self.assertNotIn('PRIVATE', diagnostics.issue_draft(report)['body'])
                report['media_blocker'] = ['PRIVATE']
                self.assertNotIn('PRIVATE', diagnostics.issue_draft(report)['body'])

    def test_both_too_large_report_smallest_safe_budget_before_staging(self):
        with self.assertRaises(storage.TVStorageShortfall) as caught:
            self.selected(16000)
        self.assertEqual(caught.exception.media_blocker, 'compact-shortfall')
        row, = caught.exception.measurements
        self.assertLess(row['required_bytes'], 45000 * 1024)
        self.assertGreater(row['required_bytes'], storage.RESERVE)
        self.assertIsNone(self.pending())
        self.assertFalse(self.installer.remote.uploads)

    def test_unknown_capacity_never_admits_a_fallback(self):
        with self.assertRaises(UserError) as caught:
            self.selected('unknown')
        self.assertEqual(caught.exception.reason_code, 'tv-storage-unavailable')
        self.assertIsNone(self.pending())
        self.assertFalse(self.installer.remote.uploads)

    def test_existing_install_never_gets_a_different_same_version_package(self):
        self.installer.remote.installed.append({'id': operations.HOME, 'version': '1.2.2'})
        with self.assertRaises(storage.TVStorageShortfall) as caught:
            self.selected(45000)
        self.assertEqual(caught.exception.media_blocker, 'installation-state')
        self.assertEqual(caught.exception.media_blocker_detail, 'project-listed')
        self.assertIsNone(self.pending())
        self.assertFalse(self.installer.remote.uploads)

    def test_public_only_requires_complete_evidence_and_no_other_conflicts(self):
        from cytv import lightweight, no_root_cleanup
        observed = self.device.return_value
        public = list(no_root_cleanup.APPS[:3])
        observed.update(legacy_layout=True, legacy_public_only=True, legacy_registrations_unverified=True,
                        legacy_registration_absent=public)
        for key, value, reason in [
                ('legacy_registration_absent', public[:2], 'legacy-unverified'),
                ('legacy_registration_absent', public[:2] + public[:1], 'legacy-unverified'),
                ('legacy_public_only', 1, 'legacy-unverified'),
                ('legacy_layout', False, 'legacy-unverified'),
                ('blocked', ['PRIVATE'], 'inspection-blocked'),
                ('root_present', ['PRIVATE'], 'root-path'),
                ('resident_installer', True, 'installer-state'),
                ('staging_ids', ['PRIVATE'], 'installer-state'),
                ('external_update_hint', 'installing', 'update-state'),
                ('protected_targets', ['PRIVATE'], 'project-path'),
                ('footprints', ['PRIVATE'], 'project-path'),
                ('startup_services', ['PRIVATE'], 'registration'),
                ('present', ['PRIVATE'], 'project-residue')]:
            with self.subTest(key=key), patch.dict(observed, {key: value}):
                self.assertEqual(lightweight.installation_blocker(self.installer), reason)
        self.assertIsNone(self.pending())
        self.assertFalse(self.installer.remote.uploads)

    def test_unlisted_files_keep_the_full_shortfall_before_and_after_consent(self):
        install_media(self.installer, 45000)
        original = self.installer.remote.run

        def run(command, **kwargs):
            if remains and 'CYTV_REMAINS' in command:
                return 'CYTV_REMAINS'
            return original(command, **kwargs)

        def confirm():
            nonlocal remains
            self.assertFalse(remains)
            remains = True
            return True

        self.installer.remote.run = run
        self.installer.confirm_lightweight = confirm
        for initially_present in (True, False):
            remains = initially_present
            with self.subTest(initially_present=initially_present):
                with self.assertRaises(storage.TVStorageShortfall) as caught:
                    self.installer.install(self.inventory, 'paired')
                self.assertTrue(remains)
                self.assertEqual(caught.exception.media_blocker, 'installation-state')
                self.assertEqual(caught.exception.media_blocker_detail, 'project-path')
                row, = caught.exception.measurements
                self.assertEqual(row['available_bytes'], 45000 * 1024)
                self.assertGreater(row['required_bytes'], row['available_bytes'])
                self.assertIsNone(self.pending())
                self.assertFalse(self.installer.remote.uploads)

    def test_interrupted_full_install_cannot_trigger_selection_again(self):
        self.installer.store.begin(self.installer.profile, 'install')
        original = self.pending()
        with self.assertRaises(UserError) as caught:
            self.selected(45000)
        self.assertEqual(caught.exception.reason_code, 'pending-operation')
        self.assertEqual(self.pending(), original)
        self.assertFalse(self.installer.remote.calls)

    def test_mismatched_popup_stops_before_new_receipt(self):
        install_media(self.installer, 45000)
        path = self.installer.payload / 'screensaver.ipk'
        files = package.data_files(path.read_bytes())
        files[SAVER + 'backgrounds/ribbon-photo.jpg'] = b'changed'
        raw = package.ipk(package.SCREENSAVER_APP, '0.0.3', files)
        path.write_bytes(raw)
        self.installer.manifest['files'][path.name] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, 'Mismatched screensaver'):
            self.installer.install(self.inventory, 'paired')
        self.assertIsNone(self.pending())
        self.assertFalse(self.installer.remote.uploads)
