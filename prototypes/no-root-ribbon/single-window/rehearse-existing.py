"""Offline product update, repeat check and rollback from the archived b512 installer."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cytv import package

ARCHIVE = 'da6865b36365235de7632ca635a0f5215b70422180d56a37c5c55b96aaf3d92d'
PREFIX = 'cytv.app/Contents/Resources/payload/'


def archived_payload(zip_path, target):
    with zip_path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != ARCHIVE:
            raise ValueError('Different predecessor desktop archive')
        with zipfile.ZipFile(stream) as archive:
            for name in archive.namelist():
                if not name.startswith(PREFIX) or name.endswith('/'):
                    continue
                rel = package.safe_name(name[len(PREFIX):])
                if rel in ('launcher.ipk', 'launcher-720p.ipk', 'helper.ipk') or rel.startswith('system-updater/'):
                    path = target / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.read(name))
    reader = target/'system-updater/system_updater'
    for folder, source, names in [
        (reader, ROOT/'system-updater', ('core.py', 'device.py', 'policy.js', 'bootstrap.py',
                                          'bootstrap-trust.js', 'engine-policy.js', 'activation.py')),
        (reader/'support', ROOT/'root-edition/updater', ('package.py', 'profile.py', 'store.py')),
    ]:
        for name in names:
            if (source/name).read_bytes() != (folder/name).read_bytes():
                raise ValueError('Current rehearsal differs from original reader: '+name)


def stage(build, payload, output, resolution, tag, private_key):
    output.mkdir()
    manifest, packages = build(payload, 'no-root', tag, local=False, notes='Offline rehearsal.',
                               graphics=resolution, single_tile=True)
    for component in manifest['components']:
        name = component['url'].rsplit('/', 1)[1]
        (output/package.safe_name(name)).write_bytes(packages[component['name']])
    raw = json.dumps(manifest).encode()
    signature = subprocess.check_output(['openssl', 'dgst', '-sha256', '-sign', str(private_key)], input=raw)
    proof = {name:base64.b64encode(value).decode() for name,value in [('payload',raw), ('signature',signature)]}
    suffix = '-720p' if resolution == '1280x720' else ''
    (output/('system-update-v2-no-root'+suffix+'.json')).write_text(json.dumps(proof))
    return manifest


def run(predecessor, payload):
    harness = runpy.run_path(str(ROOT/'tests/system_updates/product_rehearsal.py'))
    release_set = runpy.run_path(str(ROOT/'system-updater/build.py'))['release_set']
    with tempfile.TemporaryDirectory() as name:
        work = Path(name).resolve()
        original = work / 'predecessor'
        archived_payload(predecessor, original)
        private = work/'disposable.pem'
        subprocess.run(['openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048',
                        '-out',str(private)], check=True, capture_output=True)
        public = subprocess.check_output(['openssl','pkey','-in',str(private),'-pubout']).decode()
        origin = SimpleNamespace(active=lambda:original/'system-updater')
        for variant, resolution, suffix in [('no-root','1920x1080',''), ('no-root-720p','1280x720','-720p')]:
            old, new = work/('prior'+suffix), work/('candidate'+suffix)
            prior = stage(release_set, original, old, resolution, 'v9000.5.1', private)
            candidate = stage(release_set, payload, new, resolution, 'v9000.5.2', private)
            home = package.data_files((payload/('launcher'+suffix+'.ipk')).read_bytes())
            popup = package.data_files((payload/('ribbon'+suffix+'.ipk')).read_bytes())
            prefix = 'usr/palm/applications/com.gathin.tvhome/'
            info = json.loads(home[prefix+'appinfo.json'])
            support = harness['support']
            recipe = support.companion_files(home, prefix, support.NO_ROOT_RIBBON)
            if (info.get('defaultWindowType') != 'popup' or info.get('transparent') is not True
                    or info.get('resolution') != resolution or candidate['supervisor'] != 3
                    or candidate['minimumSupervisorVersion'] != '1.2.12' or recipe[1] != popup):
                raise ValueError('Home and standalone companion do not match the wire-3 contract')
            case = work/variant
            case.mkdir()
            result = harness['exercise'](case, new, public, variant, prior, candidate, old, new, origin,
                                          check_again=True)
            print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--predecessor', type=Path, required=True)
    cli.add_argument('--payload', type=Path, required=True)
    args = cli.parse_args()
    run(args.predecessor, args.payload)
