#!/usr/bin/env python3
"""Check the candidate installer Engine against the latest signed public Engine."""
import json
from pathlib import Path
import runpy
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
release = runpy.run_path(str(ROOT / 'scripts/prepare-release.py'))
builder = runpy.run_path(str(ROOT / 'system-updater/build.py'))


def published_generation(meta):
    names = [a['name'] for a in meta['assets'] if a['name'].startswith('system-bootstrap-v')]
    if names == ['system-bootstrap-v1.json']:
        return 1
    if (sorted(names) == ['system-bootstrap-v1.json', 'system-bootstrap-v2.json']
            and any(a['name'] == 'original-bootstrap-manifest.json' for a in meta['assets'])):
        return 2
    if names == ['system-bootstrap-v2.json']:
        return 2
    raise ValueError('Expected exactly one published bootstrap generation')


def published_engine(meta, folder, *, generation=1, tools=ROOT):
    tag = meta['tag_name']
    if meta['draft'] is not False or meta['prerelease'] is not False or not tag.startswith('v'):
        raise ValueError('Expected a published stable release')
    release['version'](tag[1:])
    envelope = release['download'](meta, f'system-bootstrap-v{generation}.json', folder)
    if generation == 1:
        catalog = json.loads(subprocess.check_output(
            ['node', str(ROOT / 'system-updater/engine-policy.js'), 'verify'],
            input=json.dumps({'proof': json.loads(envelope)}).encode()
        ))
    elif generation == 2:
        catalog = json.loads(subprocess.check_output(['node', '-e', """
const fs = require('fs');
const policy = require('./engine-policy.js');
const key = fs.readFileSync('bootstrap-public.pem');
process.stdout.write(JSON.stringify(policy.verify(JSON.parse(fs.readFileSync(0)), key, 2)));
"""], input=envelope, cwd=tools / 'system-updater'))
    else:
        raise ValueError('Unsupported Engine generation')
    engine = catalog['engine']
    name = 'system-engine_' + engine['version'] + '.tar.gz'
    if engine['url'] != release['URL'] + tag + '/' + name:
        raise ValueError('Signed Engine catalog is for a different release')
    raw = release['download'](meta, name, folder)
    if len(raw) != engine['size'] or release['digest'](raw) != engine['sha256']:
        raise ValueError('Published Engine archive differs from signed catalog')
    return engine


def check_candidate(bundle, prior):
    # The public Engine archive is generated directly from this installer bundle.
    raw = builder['engine_archive'](bundle)
    manifest = json.loads((bundle / 'bundle.json').read_bytes())
    current = {'version': manifest['engine_version'], 'size': len(raw), 'sha256': release['digest'](raw)}
    release['verify_engine_transition'](current, raw, raw, prior)
    return current


def main():
    meta = json.loads(release['gh']('api', 'repos/' + release['REPO'] + '/releases/latest'))
    with tempfile.TemporaryDirectory(prefix='cytv-engine-preflight-') as tmp:
        folder = Path(tmp).resolve()
        generation = published_generation(meta)
        if generation == 2 and any(a['name'] == 'system-bootstrap-v1.json' for a in meta['assets']):
            prior = published_engine(meta, folder, generation=1)
            original = folder / 'original'
            builder['build'](original)
            check_candidate(original, prior)
        from homebrew.transition.desktop import isolated, prepare, run_tree
        with isolated() as tree:
            prepare(tree)
            prior = published_engine(meta, folder, generation=generation, tools=tree)
            print(f"Published {meta['tag_name']} Engine {prior['version']} SHA-256 {prior['sha256']}", flush=True)
            for name, flags in (('system-updater', []), ('pair-system-updater', ['--single-tile'])):
                bundle = folder / name
                run_tree(tree, 'system-updater/build.py', '--output', str(bundle), *flags)
                # Compare only the matching signed channel. Both archives
                # still have to pass the complete bundle integrity check.
                current = check_candidate(bundle, prior if generation == (2 if flags else 1) else None)
                print(f"{name} Engine {current['version']} SHA-256 {current['sha256']}")


if __name__ == '__main__':
    main()
