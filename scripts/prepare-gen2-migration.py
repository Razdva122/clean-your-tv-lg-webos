#!/usr/bin/env python3
"""Prepare unsigned local bridge and Ribbon signing inputs from real generation-2 packages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
check = runpy.run_path(str(ROOT / 'scripts/check-gen2-migration.py'))
build = check['build']
ORIGINAL_SOURCE = '24599b87e63c2bdb32bad3ba53e90a6a31d75e53'
ORIGINAL_SHA = '3ff569b278212115327278cff49777173b4291e89dc32ca5769ca33f38ebf7e3'
PREFIX = 'cytv.app/Contents/Resources/payload/'


def file_hash(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
    return digest.hexdigest()


def read_predecessor(archive, destination):
    with Path(archive).open('rb') as source:
        if file_hash(source) != ORIGINAL_SHA:
            raise ValueError('Unrecognized gen2 predecessor archive')
        source.seek(0)
        with zipfile.ZipFile(source) as z:
            raw = z.read(PREFIX + 'payload.json')
            manifest = json.loads(raw)
            for name, sha in manifest['files'].items():
                if (name not in ('launcher.ipk', 'launcher-720p.ipk', 'helper.ipk')
                        and not name.startswith(('root/', 'root-720p/'))):
                    continue
                check['package'].safe_name(name)
                data = z.read(PREFIX + name)
                if check['digest'](data) != sha:
                    raise ValueError('Original package manifest digest differs: ' + name)
                path = destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            return {'source': ORIGINAL_SOURCE, 'archive_sha256': ORIGINAL_SHA,
                    'payload_manifest_sha256': check['digest'](raw)}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def latest_inputs(bridge, target):
    return {'system-bootstrap-v2.json.unsigned': bridge, **{
        'system-update-v2-' + variant + '.json.unsigned': target['releases'][variant]
        for variant in check['VARIANTS']
    }}


def prepare_stage(folder, payload, bundle, engine, tag, bridge):
    folder.mkdir()
    manifests = {}
    for variant in check['VARIANTS']:
        edition = variant.removesuffix('-720p')
        resolution = '1280x720' if variant.endswith('-720p') else '1920x1080'
        manifest, files = build['release_set'](payload, edition, tag, local=False,
            notes='Unpublished local migration candidate.', graphics=resolution, single_tile=True)
        manifests[variant] = manifest
        for component in manifest['components']:
            name = component['url'].rsplit('/', 1)[1]
            file = folder / name
            data = files[component['name']]
            if file.exists() and file.read_bytes() != data:
                raise ValueError('Conflicting release asset: ' + name)
            file.write_bytes(data)
    catalog = build['engine_catalog'](engine, manifests, tag, single_tile=True)
    (folder / catalog['engine']['url'].rsplit('/', 1)[1]).write_bytes(engine)
    check['verify_assets'](folder, tag, bundle, catalog, bridge)
    write_json(folder / 'system-bootstrap-manifest.json', catalog)
    write_json(folder / 'system-manifests.json', manifests)
    return catalog


def prepare(archive, payload, output, bridge_tag, target_tag):
    if os.path.lexists(output):
        raise FileExistsError(output)
    for tag in (bridge_tag, target_tag):
        if not tag.startswith('v'):
            raise ValueError('Expected a vX.Y.Z candidate tag')
        check['version'](tag[1:])
    if check['version'](target_tag[1:]) <= check['version'](bridge_tag[1:]):
        raise ValueError('Target release must follow the bridge')
    bundle = payload / 'system-updater'
    check['setup']['verify_bundle'](bundle)
    engine = build['engine_archive'](bundle)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        temp = Path(tmp)
        original = temp / 'original'
        provenance = read_predecessor(archive, original)
        stage = temp / 'release-inputs'
        stage.mkdir()
        first = prepare_stage(stage / 'bridge', original, bundle, engine, bridge_tag, True)
        last = prepare_stage(stage / 'target', payload, bundle, engine, target_tag, False)
        if check['version'](first['engine']['version']) <= (2, 0, 0):
            raise ValueError('Bridge requires an engine newer than the genuine predecessor')
        check['verify_forward'](bridge_tag, first, target_tag, last)
        latest = stage / 'latest-signing-inputs'
        latest.mkdir()
        for name, value in latest_inputs(first, last).items():
            write_json(latest / name, value)
        files = {}
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                with path.open('rb') as stream:
                    files[path.relative_to(stage).as_posix()] = file_hash(stream)
        write_json(stage / 'PROVENANCE.json', {
            'schema': 1, 'signed': False, 'predecessor': provenance,
            'preparation_checkout': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'supplied_installer_bundle_sha256': check['digest']((bundle / 'bundle.json').read_bytes()),
            'bridge_tag': bridge_tag, 'target_tag': target_tag, 'files': files
        })
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predecessor-zip', type=Path, required=True)
    parser.add_argument('--target-payload', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--bridge-tag', required=True)
    parser.add_argument('--target-tag', required=True)
    args = parser.parse_args()
    prepare(args.predecessor_zip, args.target_payload, args.output, args.bridge_tag, args.target_tag)
