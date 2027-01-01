"""Build an offline Home Chooser pair with current Root identities."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def build(output, inventory, version, resolution):
    from homebrew.transition.components import bind_sources
    from homebrew.transition.root import isolated, run_tree
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused output directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with isolated() as tree:
        bind_sources(tree)
        run_tree(tree, 'root-edition/build.py', '--output', str(output),
                 '--version', version, '--resolution', resolution, '--home-chooser',
                 '--single-tile', '--split-inventory', str(inventory.resolve()))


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
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--version', default='0.0.1')
    parser.add_argument('--resolution', choices=('1920x1080', '1280x720'), default='1920x1080')
    parser.add_argument('--check', action='store_true', help='Smoke-test the built pair with local Chrome')
    args = parser.parse_args()
    build(args.output, args.inventory, args.version, args.resolution)
    if args.check:
        check(args.output)
