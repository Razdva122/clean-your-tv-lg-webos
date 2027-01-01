"""Current Root CARD inventory and lifecycle. No vendor calls or private data."""
import hashlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch, Mock

from cytv.package import ipk
from homebrew.transition.components import bind_text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import deploy
import install_device

CARD = 'click.cytv.root.home'
OVERLAY = 'click.cytv.root.overlay'


class SplitOverlayDelivery(unittest.TestCase):
    def setUp(self):
        module = types.ModuleType('bound_overlay_package')
        path = ROOT/'updater/package.py'
        exec(compile(bind_text('root-edition/updater/package.py', path.read_text()),
                     str(path), 'exec'), vars(module))
        self.module = module
        p = self.prefix = module.PREFIX
        self.assertEqual(p, 'usr/palm/applications/' + CARD + '/')
        self.assertEqual(module.COMPANIONS[OVERLAY], 'overlay')
        self.overlay = dict(id=OVERLAY, type='web', version='1.0.2', main='index.html',
                            appCategory=['home'], defaultWindowType='overlay', visible=False,
                            resolution='1920x1080', requiredACG=['application.launcher'],
                            transparent=True, handlesRelaunch=True, keepAlive=True)
        self.files = {
            p+'appinfo.json': json.dumps(dict(self.overlay, id=CARD, defaultWindowType='card',
                cytvProductGeneration=2, transparent=False)).encode(),
            p+'index.html': b'Root',
            p+'split-card.js': b'card', p+'split-routing.js': b'routing',
            module.INFO: json.dumps(dict(id=CARD, version='1.0.2', app=CARD, services=[])).encode(),
        }
        self.sources = {}
        for name in ('appinfo.json', 'index.html', 'apps.js', 'config.js', 'app-library.js',
                     'compat-LICENSE.txt', 'compat-polyfills.js', 'home-root-icon.png',
                     'home-root-largeIcon.png', 'split-overlay.css', 'split-overlay.js'):
            path = p + ('overlay-companion/files/' if name in ('index.html', 'appinfo.json') else '') + name
            self.sources[name] = path
            self.files[path] = name.encode()

    def package(self):
        self.files[self.sources['appinfo.json']] = json.dumps(self.overlay).encode()
        self.files[self.prefix+'overlay-companion/manifest.json'] = json.dumps(
            dict(schema=1, version='1.0.2', files=self.sources)).encode()
        raw = ipk(CARD, '1.0.2', self.files)
        return raw, dict(version='1.0.2', size=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    def test_projected_payload_uses_canonical_layout_and_has_no_service(self):
        raw, descriptor = self.package()
        self.module.inspect_package(raw, descriptor)
        profile = {'apps.js': b'new apps', 'config.js': b'new layout', 'icons/a.png': b'new icon'}
        selected = self.module.root_companions(raw, descriptor, profile_files=profile)
        self.assertIsNone(selected[self.module.RIBBON])
        version, files = selected[OVERLAY]
        self.assertEqual(version, '1.0.2')
        self.assertFalse(any(name.startswith('usr/palm/services/') for name in files))
        meta = json.loads(files['usr/palm/packages/' + OVERLAY + '/packageinfo.json'])
        self.assertEqual(meta, dict(id=OVERLAY, app=OVERLAY, services=[], version=version))
        for name, data in profile.items():
            self.assertEqual(files['usr/palm/applications/' + OVERLAY + '/' + name], data)

    def test_wrong_window_owner_permissions_and_resolution_rejected(self):
        for field, value in (('id', self.module.RIBBON), ('defaultWindowType', 'popup'),
                             ('version', '2.0.0'), ('transparent', False), ('resolution', '1280x720'),
                             ('requiredACG', ['application.query']), ('requiredPermissions', ['extra']),
                             ('appCategory', []), ('privilegedJail', True)):
            with self.subTest(field=field), patch.dict(self.overlay, {field: value}), self.assertRaises(ValueError):
                self.module.inspect_package(*self.package())

    def test_incomplete_dual_and_replaced_catalog_rejected(self):
        self.package()
        with patch.dict(self.files):
            del self.files[self.prefix+'overlay-companion/manifest.json']
            with self.assertRaises(ValueError):
                self.module.companion_files(self.files, self.prefix, OVERLAY)
        with patch.dict(self.files, {self.prefix+'ribbon-companion/manifest.json': b'{}'}), self.assertRaises(ValueError):
            self.module.root_companions(*self.package())
        with patch.dict(self.sources, {'apps.js': self.prefix+'config.js'}), self.assertRaises(ValueError):
            self.module.root_companions(*self.package())

    def test_chooser_rechecked_before_startup_input_and_native_result_required(self):
        device = install_device.LocalDevice.__new__(install_device.LocalDevice)
        device.require_selected_runtime = Mock()
        device.validate_root_driver = Mock()
        device.require_lg_home_selected = Mock(side_effect=ValueError('selection changed'))
        with patch.object(install_device, 'APP', CARD), patch.object(
                install_device, 'read_journal', return_value={'companion': OVERLAY}), patch.object(
                deploy, 'python_command', return_value='/python'), patch.object(deploy, 'command') as command:
            with self.assertRaisesRegex(ValueError, 'selection changed'):
                device.record_external_home('/payload', 'a'*32)
            command.assert_not_called()
            device.require_lg_home_selected.side_effect = None
            command.return_value = {'result': {'external_home': 'home-chooser'}}
            with self.assertRaisesRegex(ValueError, 'startup_input_unconfirmed'):
                device.record_external_home('/payload', 'a'*32)
