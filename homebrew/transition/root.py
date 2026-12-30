"""Build the private single-tile Root variant from an isolated source tree."""
import argparse
from contextlib import contextmanager
import json
import os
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


def desktop_reference(output):
    with isolated() as tree:
        run_tree(tree, 'scripts/build-cytv.py', '--single-tile', '--payload-only')
        shutil.copytree(tree / 'build/cytv/payload', output)


def build(output):
    from cytv.python_runtime import prime_cache
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused output directory')
    runtime = prime_cache(ROOT / 'build/homebrew-python', print)
    with isolated() as tree:
        versions = json.loads((tree / 'release-versions.json').read_bytes())

        def run(*args):
            run_tree(tree, *args)

        run('root-edition/build.py', '--single-tile', '--output', 'build/root', '--version', versions['root'])
        run('root-edition/build_updater.py', '--output', 'build/updater')
        run('system-updater/build.py', '--single-tile', '--output', 'build/supervisor')
        package_installer(tree, runtime, fresh=False)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tree / 'build/installer', output)


def package_installer(tree, runtime, *, fresh):
    run_tree(tree, '-c', """from homebrew.build import build_payload, build_installer, APP_ID
import sys
from pathlib import Path
if APP_ID != sys.argv[2]:
    raise ValueError('Wrong tile identity')
if sys.argv[4] == 'fresh':
    root = Path('build/components')
    build_payload(root/'root', root/'root-updater', root/'system-updater',
                  Path(sys.argv[1]), 'build/payload', root_only=True)
else:
    build_payload('build/root', 'build/updater', 'build/supervisor', Path(sys.argv[1]), 'build/payload')
ipk = build_installer('build/payload', 'build/installer', sys.argv[3], fresh_recovery=True)
# Use the canonical offline validator with the same isolated identity as Setup.
import runpy, json
gate = runpy.run_path('scripts/homebrew-manifest.py')
tag = 'v' + json.loads(Path('release-versions.json').read_bytes())['release']
meta = gate['manifest'](ipk.read_bytes(), gate['ASSETS'] + tag + '/' + ipk.name,
                        'https://cytv.click/get/root.png', gate['REPOSITORY'])
(ipk.parent / gate['MANIFEST_NAME']).write_text(json.dumps(meta, sort_keys=True, indent=2))
""", str(runtime), INSTALLER, VERSION, 'fresh' if fresh else 'reference')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--desktop-reference', action='store_true')
    args = parser.parse_args()
    (desktop_reference if args.desktop_reference else build)(args.output)
