"""Build an offline Home Chooser pair with current Root identities."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def build(output, inventory, version, resolution, *, installer_cache=None):
    from homebrew.transition.components import bind_sources, verify_ipk
    from homebrew.transition.root import isolated, run_tree
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused output directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with isolated() as tree:
        bind_sources(tree)
        run_tree(tree, 'root-edition/build.py', '--output', str(output),
                 '--version', version, '--resolution', resolution, '--home-chooser',
                 '--single-tile', *(['--split-inventory', str(inventory.resolve())] if inventory else ['--split-overlay', '--export-split']))

        from cytv import package_identity as ids
        package, = (output / 'root').glob('*.ipk')
        verify_ipk(package.read_bytes(), ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution, split=True)
        if installer_cache:
            from cytv.python_runtime import prime_cache
            from homebrew.transition.root import package_installer
            runtime = prime_cache(installer_cache.resolve(), print)
            components = tree / 'build/components'
            shutil.copytree(output / 'root', components / 'root')
            run_tree(tree, 'root-edition/build_updater.py', '--output', str(components / 'root-updater'))
            run_tree(tree, 'system-updater/build.py', '--single-tile', '--output', str(components / 'system-updater'))
            package_installer(tree, runtime, fresh=True)
            installer, = (tree / 'build/installer').glob('*.ipk')
            shutil.copyfile(installer, output / installer.name)
            with (output / 'SHA256SUMS').open('a') as sums:
                sums.write(hashlib.sha256(installer.read_bytes()).hexdigest() + '  ' + installer.name + '\n')


def check(output):
    """Only serve web assets from the locally built packages to the test browser."""
    from cytv.package import data_files
    with tempfile.TemporaryDirectory() as tmp:
        dirs = []
        for app, folder, kind in [('click.cytv.root.home', output / 'root', 'card'),
                                  ('click.cytv.root.overlay', output, 'overlay')]:
            package, = folder.glob(app + '_*_all.ipk')
            prefix = 'usr/palm/applications/' + app + '/'
            files = data_files(package.read_bytes())
            info = json.loads(files[prefix + 'appinfo.json'])
            if (info['id'] != app or info['defaultWindowType'] != kind or
                    info['appCategory'] != ['home'] or info['transparent'] != (kind == 'overlay') or
                    (kind == 'card') != (prefix + 'overlay-companion/manifest.json' in files) or
                    prefix + 'root-window.js' in files or prefix + 'ribbon-companion/manifest.json' in files):
                raise ValueError('Unexpected split package identity or window')
            dest = Path(tmp) / app
            dirs.append(str(dest))
            for name, raw in files.items():
                if name.startswith(prefix):
                    path = dest / name[len(prefix):]
                    if not path.resolve().is_relative_to(dest.resolve()):
                        raise ValueError('Unsafe web asset')
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw)
        subprocess.run(['node', str(Path(__file__).with_name('check-split.cjs')), *dirs], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, help='Private development only. Omit for device-local discovery.')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--version', default='0.0.1')
    parser.add_argument('--resolution', choices=('1920x1080', '1280x720'), default='1920x1080')
    parser.add_argument('--check', action='store_true', help='Smoke-test the built pair with local Chrome')
    parser.add_argument('--installer-cache', type=Path, help='Build the offline Homebrew installer with this private Python cache')
    args = parser.parse_args()
    build(args.output, args.inventory, args.version, args.resolution, installer_cache=args.installer_cache)
    if args.check:
        check(args.output)
