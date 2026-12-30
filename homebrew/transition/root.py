"""Build the private single-tile Root variant from an isolated source tree."""
import argparse
from contextlib import contextmanager
import os
import runpy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from cytv.package_identity import ROOT_INSTALLER as INSTALLER

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = 'io.github.razdva122.cytvinstaller'
VERSION = '1.0.6'
# Each variant has exactly one recovery caller. Never add an alternate caller
# to the desktop supervisor or the already published offline package.
BINDINGS = {
    'cytv/no_root_cleanup.py': 1,
    'cytv/package.py': 1,
    'homebrew/app/appinfo.json': 1,
    'homebrew/app/bridge.js': 1,
    'homebrew/bootstrap.js': 1,
    'homebrew/build.py': 1,
    'homebrew/runtime.js': 1,
    'launcher/app-library.js': 1,
    'root-edition/cleanup_tail.js': 1,
    'root-edition/installation.py': 1,
    'root-edition/ui/root-post-install.js': 2,
    'root-edition/ui/root-settings.js': 1,
    'system-updater/service.js': 3,
    'system-updater/setup.py': 1,
    'system-updater/supervisor_io.py': 1,
}


def bind(source, destination):
    for name, count in BINDINGS.items():
        raw = (source / name).read_bytes()
        if raw.count(ORIGINAL.encode()) != count or INSTALLER.encode() in raw:
            raise ValueError('Unexpected installer binding in ' + name)
        (destination / name).write_bytes(raw.replace(ORIGINAL.encode(), INSTALLER.encode()))


@contextmanager
def isolated():
    work = ROOT / 'build'
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        tree = Path(tmp)
        tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT)
        for name in tracked.decode().split('\0'):
            if not name:
                continue
            src = ROOT / name
            if src.is_symlink() or not src.is_file():
                raise ValueError('Expected regular build input ' + name)
            dest = tree / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dest)
        bind(ROOT, tree)
        # Shared builders use git ls-files to exclude local state.
        subprocess.run(['git', 'init', '-q'], cwd=tree, check=True)
        subprocess.run(['git', 'update-index', '--add', '-z', '--stdin'],
                       input=tracked, cwd=tree, check=True)
        (tree / 'node_modules').symlink_to(ROOT / 'node_modules', target_is_directory=True)
        (tree / 'build').mkdir()
        yield tree


def run_tree(tree, *args):
    env = dict(os.environ, PYTHONPATH=str(tree), RELEASE_SOURCE_ROOT=str(tree))
    subprocess.run([sys.executable, *args], cwd=tree, check=True, env=env)


@contextmanager
def catalog_reader():
    """Load the repository's IPK reader with the exact clean Setup identity."""
    from homebrew.transition.components import bind_text
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        for name in BINDINGS:
            (tree / name).parent.mkdir(exist_ok=True, parents=True)
        bind(ROOT, tree)
        for name in ('homebrew/build.py', 'system-updater/service.js'):
            path = tree / name
            path.write_bytes(bind_text(name, path.read_bytes().decode('utf-8')).encode('utf-8'))
        original_path = sys.path[:]
        try:
            yield tree, runpy.run_path(str(tree / 'homebrew/build.py'))
        finally:
            sys.path[:] = original_path


def desktop_reference(output):
    # The independent desktop job builds generation 2 from source. It must
    # never extract the installer or reuse the visible generation 1 Home.
    from homebrew.transition.components import build as build_components
    build_components(output, with_ota=True)


def build(output):
    from cytv.python_runtime import prime_cache
    from homebrew.transition.components import build_components
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused output directory')
    runtime = prime_cache(ROOT / 'build/homebrew-python', print)
    with isolated() as tree:
        build_components(tree)
        package_installer(tree, runtime, fresh=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tree / 'build/installer', output)


def package_installer(tree, runtime, *, fresh):
    if fresh is not True:
        raise ValueError('The clean Root catalog requires a fresh installation')
    run_tree(tree, '-c', """from homebrew.build import build_payload, build_installer, APP_ID
import sys
from pathlib import Path
if APP_ID != sys.argv[2]:
    raise ValueError('Wrong tile identity')
root = Path('build/components')
build_payload(root/'root', root/'root-updater', root/'system-updater',
              Path(sys.argv[1]), 'build/payload', root_only=True)
ipk = build_installer('build/payload', 'build/installer', sys.argv[3], fresh_recovery=True)
# Use the canonical offline validator with the same isolated identity as Setup.
import runpy, json
gate = runpy.run_path('scripts/homebrew-manifest.py')
tag = 'v' + json.loads(Path('release-versions.json').read_bytes())['release']
meta = gate['manifest'](ipk.read_bytes(), gate['ASSETS'] + tag + '/' + ipk.name,
                        'https://cytv.click/get/root.png', gate['REPOSITORY'])
(ipk.parent / gate['MANIFEST_NAME']).write_bytes(json.dumps(meta, sort_keys=True, indent=2).encode('utf-8'))
""", str(runtime), INSTALLER, VERSION)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--desktop-reference', action='store_true')
    args = parser.parse_args()
    (desktop_reference if args.desktop_reference else build)(args.output)
