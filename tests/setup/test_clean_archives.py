"""Offline release checks. CYTV_CLEAN_PAYLOAD selects an already validated CLI payload."""
import io
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import tarfile
import tempfile
import unittest
import warnings
import zipfile

from homebrew.transition import archives


ROOT = Path(__file__).resolve().parents[2]
VERSIONS = json.loads((ROOT / 'release-versions.json').read_bytes())


class CleanArchives(unittest.TestCase):
    def test_pair_and_root_layouts_are_disjoint(self):
        names = archives.zip_paths(VERSIONS)
        self.assertEqual(len(names), 6)
        self.assertEqual(set(names.values()), {'unified-no-root/' + name for name in (
            'manifest.json', 'launcher.ipk', 'launcher-720p.ipk', 'overlay.ipk', 'overlay-720p.ipk', 'helper.ipk')})
        self.assertFalse(any(name.startswith('com.') for name in names))
        directories = archives.ROOT_DIRS
        self.assertEqual(len(set(directories.values())), len(directories))
        for component in ('root-c1', 'root-updater'):
            recovery = 'beta-removal/' + component
            self.assertEqual(directories[recovery], recovery)
        for suffix in ('', '-720p'):
            self.assertEqual(directories['root-chooser' + suffix], 'root-chooser' + suffix)
            self.assertEqual(directories['root' + suffix], 'root-candidate' + suffix)
            self.assertEqual(directories['pair-catalog/root' + suffix], 'pair-catalog/root' + suffix)
        self.assertNotIn('pair-system-updater', directories)

    def test_original_supervisor_bound_to_installer(self):
        from homebrew.transition import original
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            (directory / 'entry').write_bytes(b'trusted')
            (directory / 'bundle.json').write_text(json.dumps({'files': {'entry': archives.digest(b'trusted')}}))
            files = {'original-updater/' + p.name: archives.digest(p.read_bytes()) for p in directory.iterdir()}
            original.verify_supervisor(directory, files)
            files['original-updater/entry'] = archives.digest(b'other')
            with self.assertRaisesRegex(ValueError, 'differs from the desktop'):
                original.verify_supervisor(directory, files)

    def test_reject_unsafe_zip_and_tar_members(self):
        for names, mode, limit in [
                (['../outside'], stat.S_IFREG, 10),
                (['file', 'file'], stat.S_IFREG, 10),
                (['link'], stat.S_IFLNK, 10),
                (['oversize'], stat.S_IFREG, 1)]:
            data = io.BytesIO()
            with zipfile.ZipFile(data, 'w') as archive, warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                for name in names:
                    entry = zipfile.ZipInfo(name)
                    entry.external_attr = mode << 16
                    archive.writestr(entry, b'xx')
            with zipfile.ZipFile(data) as archive, self.assertRaises(ValueError):
                list(archives._members(archive, limit))
        for member_type in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE):
            entry = tarfile.TarInfo('file')
            entry.type = member_type
            with self.assertRaises(ValueError):
                list(archives._members([entry], 10))

    def test_mixed_or_changed_archive_rejected_before_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for name in archives.archive_names(VERSIONS):
                (path / name).write_bytes(b'original')
            build = {'versions': VERSIONS, 'tag': 'v' + VERSIONS['release'],
                     'archive_sha256': archives.archive_hashes(path, VERSIONS), 'product_schema': 1}
            with self.assertRaisesRegex(ValueError, 'archive identity'):
                archives.verify_archives(path, build)
            build['product_schema'] = 2
            (path / archives.archive_names(VERSIONS)[1]).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'archive identity'):
                archives.verify_archives(path, build)

    @unittest.skipUnless(os.environ.get('CYTV_CLEAN_PAYLOAD'), 'requires an already built canonical CLI')
    def test_only_card_and_overlay_in_current_home_packages(self):
        from cytv.package import data_files
        payload = Path(os.environ['CYTV_CLEAN_PAYLOAD'])
        for suffix in ('', '-720p'):
            for folder in ('root', 'root-c1', 'root-chooser', 'pair-catalog/root', 'unified-no-root'):
                with self.subTest(folder=folder, suffix=suffix):
                    if folder == 'unified-no-root':
                        packages = [payload / folder / (name + suffix + '.ipk') for name in ('launcher', 'overlay')]
                    else:
                        packages = list((payload / (folder + suffix)).glob('*.ipk'))
                        self.assertEqual(len(packages), 1)
                    windows = {}
                    for package in packages:
                        for name, data in data_files(package.read_bytes()).items():
                            if name.endswith('/appinfo.json'):
                                info = json.loads(data)
                                if info['id'].endswith(('.home', '.overlay')):
                                    windows[info['id']] = info['defaultWindowType']
                            if name.endswith(('.js', '.html')) and 'screensaver' not in name:
                                for marker in (b'RibbonPopup', b'NoRootHomeWindow', b'RootHomeWindow', b'ribbonPopup('):
                                    self.assertNotIn(marker, data, name)
                    base = 'click.cytv.' if folder == 'unified-no-root' else 'click.cytv.root.'
                    self.assertEqual(windows, {base + 'home': 'card', base + 'overlay': 'overlay'})

    @unittest.skipUnless(os.environ.get('CYTV_CLEAN_PAYLOAD'), 'requires an already built canonical CLI')
    def test_full_archive_roundtrip(self):
        payload = Path(os.environ['CYTV_CLEAN_PAYLOAD']).resolve()
        release = runpy.run_path(str(ROOT / 'scripts/assemble-release.py'))
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            staging = path / archives.archive_names(VERSIONS)[1].removesuffix('.tar.gz')
            staging.mkdir()
            source = subprocess.check_output(['git', 'archive', commit], cwd=ROOT)
            with tarfile.open(fileobj=io.BytesIO(source)) as archive:
                archive.extractall(staging, filter='data')
            (staging / 'build').mkdir()
            if os.environ.get('CYTV_ORIGINAL_PAYLOAD'):
                from homebrew.transition import original
                both = path.resolve() / 'combined'
                import shutil
                shutil.copytree(payload, both)
                original.stage(Path(os.environ['CYTV_ORIGINAL_PAYLOAD']).resolve(), both / 'original-system')
                payload = both
            archives.stage_root(payload, staging / 'build')
            release['write_outer_archives'](payload, staging, path, VERSIONS, commit)
            archives.prepare_catalog(payload, path / 'unsigned', VERSIONS)
            expected = {p.name: p.read_bytes() for p in (path / 'unsigned').iterdir()}
            engine = json.loads(expected['system-bootstrap-manifest.json'])['engine']
            build = {'tag': 'v' + VERSIONS['release'], 'versions': VERSIONS, 'source_commit': commit,
                     'archive_sha256': archives.archive_hashes(path, VERSIONS),
                     'system_engine': engine, 'product_schema': 2}
            if os.environ.get('CYTV_ORIGINAL_PAYLOAD'):
                catalog = json.loads(expected[original.CATALOG])
                self.assertEqual(catalog['schema'], 1)
                build['original_engine'] = catalog['engine']
                self.assertEqual(catalog['releases']['root']['components'][0]['application'],
                                 'com.cleanyourtv.root.preview')
                subprocess.run(['node', 'tests/system_updates/original-system.cjs', str(path / 'unsigned')],
                               check=True, cwd=ROOT)
            files = archives.verify_archives(path, build, expected_files=expected)
            self.assertEqual(engine['bootstrap'], 2)
            self.assertEqual(files, expected)
