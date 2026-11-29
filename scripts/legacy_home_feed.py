"""Bind legacy Home update eligibility to the exact packages being signed."""
import hashlib
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cytv.package import companion_protocol, data_files

HOME = 'com.gathin.tvhome'
PREFIX = 'usr/palm/applications/' + HOME + '/'


def projected_ribbon(files):
    if companion_protocol(files, HOME) != 3:
        return None
    parser = runpy.run_path(str(ROOT / 'root-edition/updater/package.py'))
    return parser['companion_files'](files, PREFIX, parser['NO_ROOT_RIBBON'])


def legacy_home_fields(files):
    if projected_ribbon(files) is not None:
        return {'schema': 2, 'requires': 'system-updater'}
    return {'schema': 1}


def verify_package(folder, descriptor):
    name = descriptor['url'].rsplit('/', 1)[-1]
    version = descriptor['home']
    suffixes = {'1920x1080': '_all.ipk', '1280x720': '_720p_all.ipk'}
    expected = {HOME + '_' + version + suffix: resolution for resolution, suffix in suffixes.items()}
    if name not in expected or '/' in version or '\\' in version:
        raise ValueError('Invalid legacy Home package name')
    path = folder / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError('Invalid legacy Home package')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != descriptor['sha256']:
        raise ValueError('Legacy Home package digest mismatch')
    files = data_files(raw)
    info = json.loads(files[PREFIX + 'appinfo.json'])
    actual = {key: descriptor[key] for key in ('schema', 'requires') if key in descriptor}
    if (info.get('id') != HOME or info.get('version') != version
            or info.get('resolution', '1920x1080') != expected[name]
            or info.get('cytvProductGeneration', 1) != 1 or actual != legacy_home_fields(files)):
        raise ValueError('Legacy Home descriptor does not match its package')


if __name__ == '__main__':
    for descriptor in json.load(sys.stdin):
        verify_package(Path(sys.argv[1]), descriptor)
