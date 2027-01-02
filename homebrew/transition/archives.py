"""Unsigned clean-release archives. Treat downloaded bundles as data only."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from cytv import package, package_identity as ids
from homebrew.payload import checked_bundle
from homebrew.transition.desktop import verify_embedded
from homebrew.transition.root import ROOT


# Preserve the regular Desktop recovery layout. The single-tile packages are
# reference data only; never place them in build/root-candidate.
ROOT_DIRS = {
    'root': 'root-candidate', 'root-720p': 'root-candidate-720p',
    'beta-removal/root-c1': 'beta-removal/root-c1',
    'beta-removal/root-updater': 'beta-removal/root-updater',
    'root-chooser': 'root-chooser', 'root-chooser-720p': 'root-chooser-720p',
    'root-c1': 'root-c1', 'root-c1-720p': 'root-c1-720p',
    'root-updater': 'root-updater', 'system-updater': 'system-updater',
    'pair-catalog/root': 'pair-catalog/root', 'pair-catalog/root-720p': 'pair-catalog/root-720p',
}
MIB = 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive_names(versions):
    for key in ('home', 'root', 'helper', 'release'):
        if not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}', versions[key]):
            raise ValueError('Invalid archive version')
    return ('clean-your-tv-no-root-' + versions['home'] + '.zip',
            'clean-your-tv-root-' + versions['root'] + '.tar.gz')


def zip_paths(versions):
    return {
        ids.HOME + '_' + versions['home'] + '_all.ipk': 'unified-no-root/launcher.ipk',
        ids.HOME + '_' + versions['home'] + '_720p_all.ipk': 'unified-no-root/launcher-720p.ipk',
        ids.HOME_OVERLAY + '_' + versions['home'] + '_all.ipk': 'unified-no-root/overlay.ipk',
        ids.HOME_OVERLAY + '_' + versions['home'] + '_720p_all.ipk': 'unified-no-root/overlay-720p.ipk',
        ids.HELPER + '_' + versions['helper'] + '_arm.ipk': 'unified-no-root/helper.ipk',
        'manifest.json': 'unified-no-root/manifest.json',
    }


def documents(versions):
    return ('docs/MANUAL_INSTALL.md', 'docs/INSTALL.md', 'docs/CLI.md',
            'docs/RELEASE-' + versions['release'] + '.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md')


def zip_entries(payload, versions):
    entries = {name: payload / path for name, path in zip_paths(versions).items()}
    entries.update({name: ROOT / name for name in documents(versions)})
    bundle = payload / 'pair-system-updater'
    for name in checked_bundle(bundle):
        entries['system-updater/' + name] = bundle / name
    return entries


def stage_root(payload, destination):
    shutil.copyfile(payload / 'payload.json', destination / 'payload.json')
    if (payload / 'original-system').is_dir():
        shutil.copytree(payload / 'original-system', destination / 'original-system')
    for folder, target in ROOT_DIRS.items():
        checked_bundle(payload / folder)
        shutil.copytree(payload / folder, destination / target)


def _members(archive, limit):
    """Bound even ignored source entries; never extract an outer archive."""
    total = 0
    seen = set()
    is_zip = isinstance(archive, zipfile.ZipFile)
    for entry in archive.infolist() if is_zip else archive:
        name = package.safe_name(entry.filename if is_zip else entry.name)
        if name == '.' or name in seen or len(seen) >= 30000:
            raise ValueError('Invalid or duplicate archive member: ' + name)
        seen.add(name)
        if is_zip:
            size = entry.file_size
            regular = stat.S_ISREG(entry.external_attr >> 16)
        else:
            if entry.isdir() and entry.size == 0:
                continue
            size = entry.size
            regular = entry.isfile() and not entry.issparse()
        total += size
        if not regular or not 0 <= size <= 96 * MIB or total > limit:
            raise ValueError('Unsafe release archive member: ' + name)
        yield name, entry


def _source_inventory(commit):
    if not re.fullmatch('[a-f0-9]{40}', commit):
        raise ValueError('Expected exact release source commit')
    result = {}
    with tempfile.TemporaryFile() as source:
        subprocess.run(['git', 'archive', commit], cwd=ROOT, check=True, stdout=source, env=tool_env())
        source.seek(0)
        with tarfile.open(fileobj=source, mode='r:') as archive:
            for name, entry in _members(archive, 384 * MIB):
                result[name] = digest(archive.extractfile(entry).read())
    return result


def _restore(folder, versions, payload, commit):
    """Restore only the CLI files needed for the two release channels."""
    zip_name, tar_name = archive_names(versions)
    names = set()

    def save(name, raw):
        dest = payload / package.safe_name(name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(raw)
        names.add(name)

    paths = zip_paths(versions)
    docs = set(documents(versions))
    with zipfile.ZipFile(folder / zip_name) as archive:
        for name, entry in _members(archive, 128 * MIB):
            raw = archive.read(entry)
            if name in docs:
                docs.remove(name)
                if raw != (ROOT / name).read_bytes():
                    raise ValueError('Unexpected release document: ' + name)
            elif name.startswith('system-updater/'):
                save('pair-' + name, raw)
            elif name in paths:
                save(paths.pop(name), raw)
            else:
                raise ValueError('Unexpected No-root ZIP member: ' + name)
    if paths or docs:
        raise ValueError('Incomplete No-root ZIP')

    prefix = tar_name.removesuffix('.tar.gz') + '/'
    sources = _source_inventory(commit)
    with tarfile.open(folder / tar_name, 'r|gz') as archive:
        for name, entry in _members(archive, 768 * MIB):
            if not name.startswith(prefix):
                raise ValueError('Unexpected Root archive prefix')
            relative = name[len(prefix):]
            if not relative.startswith('build/'):
                if sources.pop(relative, None) != digest(archive.extractfile(entry).read()):
                    raise ValueError('Root source differs from release commit: ' + relative)
                continue
            target = relative[len('build/'):]
            if target.startswith('original-system/'):
                save(target, archive.extractfile(entry).read())
                names.remove(target)
                continue
            if target == 'payload.json':
                save(target, archive.extractfile(entry).read())
                continue
            for folder_name, target_dir in ROOT_DIRS.items():
                if target.startswith(target_dir + '/'):
                    save(folder_name + target[len(target_dir):], archive.extractfile(entry).read())
                    break
            else:
                raise ValueError('Unexpected Root build member: ' + target)
    if sources:
        raise ValueError('Missing Root release source')
    manifest = json.loads((payload / 'payload.json').read_bytes())
    prefixes = tuple(name + '/' for name in (*ROOT_DIRS, 'unified-no-root', 'pair-system-updater'))
    expected = {name for name in manifest['files'] if name.startswith(prefixes)}
    if names != expected | {'payload.json'}:
        raise ValueError('Incomplete or unexpected release payload')
    if {name for name in names if name.startswith('unified-no-root/')} != set(zip_paths(versions).values()):
        raise ValueError('Unexpected pair package')
    for name in expected:
        if manifest['files'][name] != digest((payload / name).read_bytes()):
            raise ValueError('Archive differs from CLI inventory: ' + name)
    for folder_name in (*ROOT_DIRS, 'pair-system-updater'):
        checked_bundle(payload / folder_name)
    verify_embedded(lambda name: (payload / package.safe_name(name)).read_bytes(), manifest, versions)
    for folder_name in ('root', 'root-720p', 'root-c1', 'root-c1-720p', 'root-chooser', 'root-chooser-720p'):
        source = payload / folder_name
        meta = json.loads((source / 'bundle.json').read_bytes())
        raw = (source / package.safe_name(meta['package'])).read_bytes()
        info = json.loads(package.data_files(raw)['usr/palm/applications/' + ids.ROOT_HOME + '/appinfo.json'])
        generation = info.get('cytvProductGeneration', 1)
        if type(generation) is not int or generation != 1 or info.get('visible', True) is not True:
            raise ValueError('Incorrect Desktop Root generation: ' + folder_name)


def tool_env():
    return {key: os.environ[key] for key in ('PATH', 'HOME', 'TMPDIR', 'LANG') if key in os.environ}


@contextmanager
def trusted_tools():
    """Only trusted source is executable. Git never inherits credentials from the signing job."""
    env = tool_env()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, env=env, text=True).strip()
    with tempfile.TemporaryDirectory() as tmp:
        tools = Path(tmp).resolve() / 'trusted'
        try:
            subprocess.run([sys.executable, '-I', '-B', '-c', """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from homebrew.transition.qa import bind_tools
bind_tools(Path(sys.argv[1]), sys.argv[2])
""", str(tools), head], cwd=ROOT, check=True, env=env)
            yield tools
        finally:
            if (tools / '.git').is_file():
                subprocess.run(['git', 'worktree', 'remove', '--force', str(tools)], check=True, cwd=ROOT, env=env)


def prepare_catalog(payload, output, versions):
    """Bind the trusted release checkout. Candidate code never enters sys.path."""
    with trusted_tools() as tools:
        subprocess.run([sys.executable, '-I', '-B', '-c', """
import json, runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
payload, output = map(Path, sys.argv[1:3])
versions = json.loads(sys.argv[3])
if versions != json.loads(Path('release-versions.json').read_bytes()):
    raise ValueError('Release versions differ from trusted checkout')
qa = runpy.run_path('scripts/root-candidate-feeds.py')
builder = runpy.run_path('system-updater/build.py')
desktop = json.loads((payload / 'system-updater/bundle.json').read_bytes())
qa['check_system_bundle'](desktop, 1, builder['ENGINE_VERSION'])
builder['engine_archive'](payload / 'system-updater')
stage = Path(sys.argv[4])
qa['stage_pair_catalog'](payload, stage, json.loads((payload / 'payload.json').read_bytes()))
notes = Path('docs/RELEASE-' + versions['release'] + '.md').read_text(encoding='utf-8')[:3800]
if not notes.strip():
    raise ValueError('Empty public release notes')
qa['prepare_catalog']({'versions': versions, 'release': 'v' + versions['release']},
                      stage, output, single_tile=True, clean_pair=True, notes=notes)
""", str(payload.resolve()), str(output.resolve()), json.dumps(versions), str(tools.parent / 'projection')], check=True, cwd=tools, env=tool_env())


    if (payload / 'original-system').is_dir():
        from .original import prepare
        prepare(payload / 'original-system', output, versions)


def archive_hashes(folder, versions):
    result = {}
    for name in archive_names(versions):
        with (folder / name).open('rb') as stream:
            sha = hashlib.sha256()
            for chunk in iter(lambda: stream.read(MIB), b''):
                sha.update(chunk)
            result[name] = sha.hexdigest()
    return result


def verify_archives(folder, build, *, expected_files=None):
    """Recreate unsigned OTA bytes for exact comparison before protected preparation."""
    versions = build['versions']
    if (build.get('product_schema') != 2 or build['tag'] != 'v' + versions['release']
            or archive_hashes(folder, versions) != build['archive_sha256']):
        raise ValueError('Unexpected release archive identity')
    with tempfile.TemporaryDirectory() as tmp:
        payload = Path(tmp).resolve() / 'payload'
        output = payload.parent / 'unsigned'
        _restore(folder, versions, payload, build['source_commit'])
        prepare_catalog(payload, output, versions)
        files = {path.name: path.read_bytes() for path in output.iterdir()}
    engine = json.loads(files['system-bootstrap-manifest.json'])['engine']
    from .original import CATALOG
    if (CATALOG in files) != ('original_engine' in build) or (
            CATALOG in files and json.loads(files[CATALOG])['engine'] != build['original_engine']):
        raise ValueError('Original engine differs from the release inventory')
    if build.get('system_engine') != engine or expected_files is not None and files != expected_files:
        raise ValueError('Release archive and System catalog differ')
    return files
