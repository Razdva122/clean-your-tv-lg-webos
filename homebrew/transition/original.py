"""Reconstruct the original desktop System channel separately from clean packages."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

from .root import ROOT
from homebrew.payload import checked_bundle

BUNDLES = ('root', 'root-720p', 'root-updater', 'system-updater')
FILES = ('launcher.ipk', 'launcher-720p.ipk', 'helper.ipk', 'updater.ipk')
CATALOG = 'original-bootstrap-manifest.json'
SIGNED = {'system-bootstrap-v1.json', *('system-update-' + variant + '.json'
          for variant in ('root', 'no-root', 'root-720p', 'no-root-720p'))}


def members(payload):
    names = set(FILES)
    for folder in BUNDLES:
        names.update(folder + '/' + name for name in checked_bundle(payload / folder))
    return names


def verify_supervisor(directory, desktop_files):
    """The channel must deliver the supervisor embedded in the pinned desktop."""
    expected = {key.removeprefix('original-updater/'): digest for key, digest in desktop_files.items()
                if key.startswith('original-updater/')}
    actual = {name: record['sha256'] for name, record in checked_bundle(directory).items()}
    if not expected or actual != expected:
        raise ValueError('Original System Updater differs from the desktop installer')


def stage(payload, destination):
    from cytv import package
    manifest = package.verify_payload(payload)
    if manifest.get('canonical_root') or manifest.get('single_tile'):
        raise ValueError('Expected original desktop payload')
    desktop = destination.parent
    files = json.loads((desktop / 'payload.json').read_bytes())['files']
    verify_supervisor(desktop / 'original-updater', files)
    for name in members(payload):
        if name.startswith('system-updater/'):
            continue
        source = payload / package.safe_name(name)
        if hashlib.sha256(source.read_bytes()).hexdigest() != manifest['files'][name]:
            raise ValueError('Original package differs from candidate')
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    # Copy the exact desktop bundle instead of relying on cross-OS compressor output.
    shutil.copytree(desktop / 'original-updater', destination / 'system-updater')


def prepare(payload, output, versions):
    """Use only the original trusted builder, never a tool from the downloaded archive."""
    from cytv import package
    if package.ROOT_APP != 'com.cleanyourtv.root.preview':
        raise ValueError('Wrong tools for original desktop packages')
    if {p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_file()} != members(payload):
        raise ValueError('Unexpected original package inventory')
    manifest = json.loads((payload.parent / 'payload.json').read_bytes())
    verify_supervisor(payload / 'system-updater', manifest['files'])
    qa = runpy.run_path(str(ROOT / 'scripts/root-candidate-feeds.py'))
    release = 'v' + versions['release']
    notes = (ROOT / 'docs' / ('RELEASE-' + versions['release'] + '.md')).read_text(encoding='utf-8')[:3800]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve() / 'original'
        qa['prepare_catalog'](dict(release=release, versions=versions), payload, folder,
                              single_tile=False, notes=notes)
        catalog = json.loads((folder / 'system-bootstrap-manifest.json').read_bytes())
        sources = {}
        for variant in catalog['releases'].values():
            for component in variant['components']:
                name = component['url'].rsplit('/', 1)[1]
                target = name
                if component['name'] == 'root-infrastructure':
                    target = 'original-' + name
                    component['url'] = component['url'].rsplit('/', 1)[0] + '/' + target
                sources[target] = folder / name
        engine = catalog['engine']['url'].rsplit('/', 1)[1]
        sources[engine] = folder / engine
        for name, source in sources.items():
            with (output / name).open('xb') as stream:
                stream.write(source.read_bytes())
        with (output / CATALOG).open('xb') as stream:
            stream.write(json.dumps(catalog, indent=2).encode() + b'\n')
        return catalog


def sign(folder, output, signing):
    from .archives import tool_env
    from .public import SIGNING_ENV
    env = tool_env()
    env.update({k: signing[k] for k in SIGNING_ENV if k in signing})
    subprocess.run(['node', 'scripts/original-system.cjs', str((folder / CATALOG).resolve()),
                    str(output.resolve())], check=True, cwd=ROOT, env=env)
