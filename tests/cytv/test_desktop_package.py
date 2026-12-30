import os
import hashlib
import runpy
import shutil
import sys
import tempfile
import unittest
import zipfile
import json
from pathlib import Path
from unittest.mock import Mock, patch


class FrozenDesktopInstallTests(unittest.TestCase):
    def test_setup_checks_declared_files_before_selecting_a_tv(self):
        from cytv import cli
        from cytv.desktop import DesktopConsole
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = root / 'payload'
            payload.mkdir()
            fixture = b'synthetic installer resource'
            (payload / 'payload.json').write_text(json.dumps({
                'files': {'fallback.png': hashlib.sha256(fixture).hexdigest()},
            }))
            events = []
            write = DesktopConsole(lambda kind, value: events.append((kind, value)))
            args = ['install', '--data-dir', str(root / 'data'), '--language', 'en']
            with patch.object(sys, 'frozen', True, create=True), \
                 patch.object(sys, '_MEIPASS', str(root), create=True), \
                 patch('cytv.cli.choose_profile', side_effect=EOFError) as choose, \
                 patch('cytv.transport.SSH') as ssh:
                self.assertEqual(cli.main(args, write=write), 2)
                self.assertIn(('error', 'Use a complete installer build.'), events)
                choose.assert_not_called()
                ssh.assert_not_called()

                # An ordinary distribution need not advertise experimental Root Beta.
                (payload / 'fallback.png').write_bytes(fixture)
                for edition in ('no-root', 'root'):
                    self.assertEqual(cli.main(args + ['--edition', edition], write=write), 130)
                self.assertEqual(choose.call_count, 2)
                ssh.assert_not_called()

                # The strict packaged entry point also verifies the actual manifest.
                offline_args = ['cytv-desktop', '--check-payload', '--data-dir', str(root / 'data')]
                with patch.object(sys, 'argv', offline_args), self.assertRaises(SystemExit) as passed:
                    runpy.run_module('cytv.desktop_entry', run_name='__main__')
                self.assertEqual(passed.exception.code, 0)

            # The earlier availability check still requires a full integrity check before sign-in.
            (payload / 'fallback.png').write_bytes(b'tampered')
            events.clear()
            with patch.object(sys, 'frozen', True, create=True), \
                 patch.object(sys, '_MEIPASS', str(root), create=True), \
                 patch('cytv.transport.SSH.connect') as connect:
                self.assertEqual(cli.main(
                    args + ['--host', '192.0.2.55', '--edition', 'no-root', '--yes', '--non-interactive'],
                    write=write), 2)
                self.assertIn(('error', 'Use a complete installer build.'), events)
                connect.assert_not_called()

    def test_doctor_report_and_restore_remain_available_with_an_incomplete_payload(self):
        from cytv import cli
        from cytv.desktop import DesktopConsole
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(sys, 'frozen', True, create=True), \
             patch.object(sys, '_MEIPASS', directory, create=True), \
             patch('cytv.cli.Installer') as installer:
            installer.return_value.status.return_value = {'device': {'helper_state': 'stopped'}}
            installer.return_value.restore.return_value = {'restored': True}
            args = ['--host', '192.0.2.55', '--edition', 'no-root', '--data-dir', directory]
            events = []
            write = DesktopConsole(lambda kind, value: events.append((kind, value)))
            self.assertEqual(cli.main(['doctor', '--report', *args], write=write,
                                      connect=lambda *args: Mock()), 0)
            report = next(value for kind, value in events if kind == 'report')
            self.assertEqual(json.loads(Path(report).read_text())['phase'], 'doctor-complete')
            self.assertEqual(cli.main(['restore', '--yes', *args], write=write,
                                      connect=lambda *args: Mock()), 0)
            installer.return_value.restore.assert_called_once_with()


class WindowsDesktopPackageTests(unittest.TestCase):
    def test_windows_build_is_windowed_and_archive_keeps_runtime(self):
        root = Path(__file__).resolve().parents[2]
        packaging = runpy.run_path(str(root / 'scripts/desktop_packaging.py'))
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            def ffmpeg_args(root):
                directory = root / 'build/cytv/ffmpeg'
                directory.mkdir(parents=True)
                binary = directory / 'ffmpeg.exe'
                binary.write_bytes(b'FFmpeg package fixture')
                notice = directory / 'LICENSE.txt'
                notice.write_text('GNU GENERAL PUBLIC LICENSE fixture')
                return ['--add-binary', str(binary) + os.pathsep + 'ffmpeg', '--add-data', str(notice) + os.pathsep + 'ffmpeg']
            def run(command, **kwargs):
                if 'PyInstaller' in command:
                    specs=[command[i+1] for i,v in enumerate(command) if v=='--add-data']
                    trusted=Path(next(v for v in specs if v.endswith(os.pathsep+'cytv/tv')).rsplit(os.pathsep,1)[0])
                    for name in ('contract-events','state-permissions'):
                        self.assertEqual((trusted/(name+'.js')).read_bytes(), (root/'native/app'/(name+'.js')).read_bytes())
                    self.assertIn('--windowed', command)
                    self.assertIn('--onedir', command)
                    self.assertIn('--icon', command)
                    self.assertIn('--add-binary', command)
                    frozen = project / 'dist/desktop/cytv-desktop'
                    (frozen / '_internal/payload').mkdir(parents=True)
                    (frozen / 'cytv-desktop.exe').write_bytes(b'MZ-test-GUI')
                    (frozen / '_internal/Qt6Widgets.dll').write_bytes(b'qt-runtime')
                    ffmpeg = command[command.index('--add-binary') + 1].split(os.pathsep)[0]
                    (frozen / '_internal/ffmpeg').mkdir()
                    shutil.copyfile(ffmpeg, frozen / '_internal/ffmpeg/ffmpeg.exe')
                    shutil.copyfile(Path(ffmpeg).with_name('LICENSE.txt'), frozen / '_internal/ffmpeg/LICENSE.txt')
                    (frozen / '_internal/payload/payload.json').write_text('{}')
            with patch('sys.platform', 'win32'), patch('platform.machine', return_value='AMD64'), patch('subprocess.run', side_effect=run) as invoke, patch.dict(packaging['build_desktop'].__globals__, {'ffmpeg_bundle_args': ffmpeg_args}):
                packaging['build_desktop'](project, project / 'payload', {}, '0.2.11')
            archive = project / 'dist/cytv-windows-x64-desktop.zip'
            self.assertTrue(archive.is_file(), 'Windows GUI packaging was skipped')
            with zipfile.ZipFile(archive) as bundle:
                self.assertEqual(bundle.read('cytv-desktop/_internal/Qt6Widgets.dll'), b'qt-runtime')
                self.assertIn('cytv-desktop/cytv-desktop.exe', bundle.namelist())
                self.assertIn('cytv-desktop/_internal/ffmpeg/ffmpeg.exe', bundle.namelist())
                self.assertIn(b'GNU GENERAL PUBLIC LICENSE', bundle.read('cytv-desktop/_internal/ffmpeg/LICENSE.txt'))
                self.assertEqual(json.loads(bundle.read('cytv-desktop/version.json'))['cytv'], '0.2.11')
            self.assertTrue(any('--smoke-test' in c.args[0] for c in invoke.call_args_list))


@unittest.skipIf(os.name == 'nt', 'Debian package tree requires POSIX symlinks and permissions')
class DesktopPackageTests(unittest.TestCase):
    def test_frozen_cli_adapter_preserves_terminal_error_color(self):
        from cytv.terminal import Console
        with patch('sys.argv', ['cytv-desktop', '--check-payload']), \
             patch('cytv.terminal.supports_ansi', return_value=True), \
             patch.dict(os.environ, {}, clear=True), patch('cytv.cli.main', return_value=0) as main, \
             self.assertRaises(SystemExit):
            runpy.run_module('cytv.desktop_entry', run_name='__main__')
        console = main.call_args.kwargs['write']
        self.assertIsInstance(console, Console)
        self.assertTrue(console.color)

    def test_installed_launcher_uses_packaged_executable_without_terminal(self):
        root = Path(__file__).resolve().parents[2]
        packaging = runpy.run_path(str(root / 'scripts/desktop_packaging.py'))
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            frozen = directory / 'frozen'
            frozen.mkdir()
            (frozen / 'cytv-desktop').write_bytes(b'fake executable')
            (frozen / 'libQt.so').write_bytes(b'fake library')
            (frozen / 'libQt.so.6').symlink_to('libQt.so')
            tree = packaging['deb_tree'](root, frozen, '0.2.0', directory / 'deb')
            desktop = (tree / 'usr/share/applications/cytv.desktop').read_text()
            self.assertIn('Terminal=false\n', desktop)
            command = next(line[5:] for line in desktop.splitlines() if line.startswith('Exec='))
            executable = tree / command.lstrip('/')
            self.assertTrue(executable.is_file())
            self.assertTrue(executable.stat().st_mode & 0o111)
            self.assertTrue((tree / 'opt/clean-your-tv/libQt.so.6').is_symlink())
            control = (tree / 'DEBIAN/control').read_text()
            self.assertIn('Architecture: amd64', control)
            self.assertIn('libxcb-cursor0', control)
            self.assertFalse((tree / 'DEBIAN/postinst').exists())
            self.assertEqual((tree / 'usr/share/icons/hicolor/256x256/apps/cytv.png').read_bytes(),
                             (root / 'assets/icons/installer-256.png').read_bytes())


class ConsoleMediaExclusionTests(unittest.TestCase):
    def test_console_freeze_excludes_unused_wallpaper_encoder_wheel(self):
        from contextlib import nullcontext
        root=Path(__file__).resolve().parents[2]
        build=runpy.run_path(str(root/'scripts/build-cytv.py'))
        payload_build = Mock(return_value=nullcontext(root/'payload-fixture'))
        with patch.dict(build['main'].__globals__,{'_payload_build':payload_build}),patch('sys.argv',['build-cytv.py']),patch('subprocess.run') as invoke:
            build['main']()
        payload_build.assert_called_once_with(single_tile=False, unified_no_root=False)
        freeze=invoke.call_args_list[0].args[0]
        self.assertIn('--exclude-module',freeze)
        self.assertEqual(freeze[freeze.index('--exclude-module')+1],'imageio_ffmpeg')
