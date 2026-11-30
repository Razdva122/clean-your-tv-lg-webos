#!/usr/bin/env python3
"""Check two independently signed, pinned generation-2 release sets offline."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cytv import package

build = runpy.run_path(str(ROOT / 'system-updater/build.py'))
setup = runpy.run_path(str(ROOT / 'system-updater/setup.py'))
recipes = runpy.run_path(str(ROOT / 'root-edition/updater/package.py'))
VARIANTS = ('root', 'root-720p', 'no-root', 'no-root-720p')
VERIFY = """
const fs = require('node:fs');
const data = JSON.parse(fs.readFileSync(0));
const engine = require(data.reader + '/engine-policy');
const policy = require(data.reader + '/policy');
const catalog = engine.verify(data.envelope, data.bootstrapKey, 2);
for (const [variant, feed] of Object.entries(data.feeds)) {
  const manifest = policy.verify(feed, data.productKey, 2);
  if (!require('node:util').isDeepStrictEqual(manifest, catalog.releases[variant]))
    throw Error('Signed product manifest differs from bootstrap');
}
process.stdout.write(JSON.stringify(catalog));
"""


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}', value):
        raise ValueError('Invalid component or engine version')
    return tuple(map(int, value.split('.')))


def signed_stage(stage, reader, bridge, bootstrap_key, product_key):
    folder, tag, pin, bundle = stage
    folder, bundle = Path(folder), Path(bundle)
    read = setup['safe']
    raw = read(folder / 'system-bootstrap-v2.json')
    if len(raw) > 524288 or digest(raw) != pin:
        raise ValueError('Unexpected bootstrap catalog pin')
    feeds = {}
    channel = {'system-bootstrap-v2.json': raw} if bridge else {}
    for variant in VARIANTS:
        name = 'system-update-v2-' + variant + '.json'
        data = read(folder / name)
        if len(data) > 131072:
            raise ValueError('Oversized signed product manifest')
        feeds[variant] = json.loads(data)
        if not bridge:
            channel[name] = data
    args = dict(envelope=json.loads(raw), feeds=feeds, reader=str(reader), bootstrapKey=bootstrap_key, productKey=product_key)
    checked = subprocess.run(['node', '-e', VERIFY], cwd=ROOT, input=json.dumps(args).encode(), capture_output=True)
    if checked.returncode:
        raise ValueError('Could not verify signed product manifest or bootstrap catalog')
    catalog = json.loads(checked.stdout)
    verify_assets(folder, tag, bundle, catalog, bridge)
    return catalog, channel


def verify_assets(folder, tag, bundle, catalog, bridge):
    read = setup['safe']
    engine = catalog['engine']

    def asset(item):
        name = item['url'].rsplit('/', 1)[1]
        data = read(folder / name)
        if len(data) != item['size'] or digest(data) != item['sha256']:
            raise ValueError('Signed asset size or digest differs: ' + name)
        return data

    if any(m['release'] != tag for m in catalog['releases'].values()):
        raise ValueError('Signed catalog release tag differs from selection')
    engine_raw = asset(engine)
    inventory = setup['verify_bundle'](bundle)
    if (inventory.get('product_schema') != 2 or inventory.get('engine_version') != engine['version']
            or build['engine_archive'](bundle) != engine_raw):
        raise ValueError('Signed archive differs from generation-2 installer engine')
    if bridge:
        # Stage B uses the direct product verifier already in the confirmed slot.
        # Run reviewed host code only after matching its bytes and trust root.
        files = recipes['archive'](engine_raw)
        if (files.get('system_updater/policy.js') != read(ROOT / 'system-updater/policy.js')
                or files.get('system_updater/release-public.pem') != read(ROOT / 'updater-service/release-public.pem')):
            raise ValueError('Authenticated bridge product reader or trust root differs from the reviewed verifier')

    versions = {}
    infrastructure_paths = setup['infrastructure_paths'](bundle)
    for variant, manifest in catalog['releases'].items():
        if not bridge and (manifest['supervisor'] != 3 or manifest.get('minimumSupervisorVersion') != '1.2.12'):
            raise ValueError('Target needs the signed Ribbon protocol and supervisor minimum')
        resolution = '1280x720' if variant.endswith('-720p') else '1920x1080'
        for item in manifest['components']:
            data = asset(item)
            name = item['name']
            component = 'root' if name == 'root-infrastructure' else name
            if versions.setdefault(component, item['version']) != item['version']:
                raise ValueError('Component version differs across signed graphics variants')
            if name == 'root-infrastructure':
                suffix = ('', '_720p') if resolution == '1280x720' else ('',)
                filenames = {'root-infrastructure_' + item['version'] + s + '.tar.gz' for s in suffix}
                if (item['url'].rsplit('/', 1)[1] not in filenames
                        or set(recipes['archive'](data)) != set(infrastructure_paths)):
                    raise ValueError('Invalid signed infrastructure asset')
                continue
            if build['component'](name, data, False, tag, resolution, single_tile=True) != item:
                raise ValueError('Signed package identity or graphics mismatch')
            if name in ('root', 'home'):
                app = item['application']
                files = package.data_files(data)
                prefix = 'usr/palm/applications/' + app + '/'
                protocol = package.companion_protocol(files, app)
                if (protocol != manifest['supervisor']
                        or (protocol < 3 and prefix + 'ribbon-card.js' in files)):
                    raise ValueError('Signed package protocol differs from its companion recipe')
                recipes['companion_files'](files, prefix)
                if protocol == 3:
                    popup = recipes['RIBBON' if name == 'root' else 'NO_ROOT_RIBBON']
                    recipes['companion_files'](files, prefix, popup)


def verify_migration(bridge, target, from_engine, *, bootstrap_key=None, product_key=None, latest=None):
    bootstrap_key = bootstrap_key or (ROOT / 'system-updater/bootstrap-public.pem').read_text()
    product_key = product_key or (ROOT / 'updater-service/release-public.pem').read_text()
    # Exact three reader sources from the gen2 developer build 24599b87e63c2bdb32bad3ba53e90a6a31d75e53.
    # The fixture stores the original UTF-8 files by name, in sorted compact JSON.
    raw = gzip.decompress((ROOT / 'scripts/gen2-predecessor-readers.json.gz').read_bytes())
    if digest(raw) != '53f64690ca3698a421bb95ac4a858b3f057ea52b57500a7f694d35fbb9d8cc09':
        raise ValueError('Pinned predecessor sources have changed')
    with tempfile.TemporaryDirectory() as tmp:
        reader = Path(tmp).resolve()
        for name, contents in json.loads(raw).items():
            (reader / name).write_bytes(contents.encode())
        (reader / 'product-generation.json').write_bytes(b'2\n')
        first, bridge_feed = signed_stage(bridge, reader, True, bootstrap_key, product_key)
    if version(first['engine']['version']) <= version(from_engine):
        raise ValueError('Bridge needs a newer signed engine than the starting installation')
    last, target_feeds = signed_stage(target, ROOT / 'system-updater', False, bootstrap_key, product_key)
    verify_forward(bridge[1], first, target[1], last)
    if latest is not None:
        latest = Path(latest)
        if os.path.lexists(latest):
            raise FileExistsError(latest)
        with tempfile.TemporaryDirectory(dir=latest.parent) as tmp:
            stage = Path(tmp) / 'latest'
            stage.mkdir()
            for name, data in {**bridge_feed, **target_feeds}.items():
                (stage / name).write_bytes(data)
            stage.rename(latest)
    return bridge[1], target[1]


def verify_forward(bridge_tag, first, target_tag, last):
    if version(target_tag[1:]) <= version(bridge_tag[1:]):
        raise ValueError('Target release must follow bridge release')
    def forward(old, new):
        if (version(new['version']) < version(old['version'])
                or (old['version'] == new['version'] and old['sha256'] != new['sha256'])):
            raise ValueError('Version regression or changed bytes at an unchanged version')
    # The split channel serves only stage A's engine catalog. The two release
    # URLs have distinct tags, but both must identify the same engine.
    if any(first['engine'][key] != last['engine'][key] for key in first['engine'] if key != 'url'):
        raise ValueError('Stage B requires the exact confirmed bridge engine')
    for variant in VARIANTS:
        target_items = {item['name']: item for item in last['releases'][variant]['components']}
        for old in first['releases'][variant]['components']:
            forward(old, target_items[old['name']])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('bridge', 'target'):
        parser.add_argument('--' + name, nargs=4, required=True,
                            metavar=('SIGNED_DIR', 'TAG', 'CATALOG_SHA256', 'INSTALLER_BUNDLE'))
    parser.add_argument('--from-engine', required=True, help='verified engine version on starting installation')
    parser.add_argument('--latest', type=Path, help='write the five verified static channel assets to a new directory')
    args = parser.parse_args()
    try:
        previous, current = verify_migration(args.bridge, args.target, args.from_engine, latest=args.latest)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, 'Gen2 migration preflight refused: ' + str(error) + '\n')
    print(f'Verified signed assets for {previous} through {current}, both editions at both resolutions.')
