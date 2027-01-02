"""Rehearse Desktop Root from two digest-pinned CLI files without TV or release keys."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SIGN = """
const fs = require('node:fs'), crypto = require('node:crypto');
const policy = require('./system-updater/policy');
const raw = fs.readFileSync(0);
const {privateKey, publicKey} = crypto.generateKeyPairSync('rsa', {modulusLength: 2048});
const proof = {payload: raw.toString('base64'),
               signature: crypto.sign('sha256', raw, privateKey).toString('base64')};
policy.verify(proof, publicKey, 1);
const name = policy.feedName('root', process.argv[2], 1);
fs.writeFileSync(process.argv[1] + '/' + name, JSON.stringify(proof), {flag: 'wx'});
process.stdout.write(publicKey.export({type: 'spki', format: 'pem'}));
"""


def extract(cli, digest, folder):
    from PyInstaller.archive.readers import CArchiveReader
    from cytv.package import safe_name, verify_payload
    tools = runpy.run_path(str(ROOT / 'scripts/root-candidate-feeds.py'))
    if cli.stat().st_size > tools['MAX_CLI_ARCHIVE'] or hashlib.sha256(cli.read_bytes()).hexdigest() != digest:
        raise ValueError('CLI digest or size mismatch')
    archive = CArchiveReader(str(cli))
    for name, _ in tools['payload_entries'](archive.toc):
        dest = folder / safe_name(name.replace('\\', '/')[len('payload/'):])
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(archive.extract(name))
    if verify_payload(folder).get('canonical_root') is not True:
        raise ValueError('Expected clean Desktop Root')


def stage_product(build, payload, output, tag, resolution):
    manifest, files = build['release_set'](payload, 'root', tag, local=False, graphics=resolution,
                                           notes='Offline Desktop test only.')
    if manifest['schema'] != 1 or manifest['supervisor'] != 3:
        raise ValueError('Expected Desktop Root with Ribbon protocol 3')
    output.mkdir()
    for item in manifest['components']:
        (output / item['url'].split('/')[-1]).write_bytes(files[item['name']])
    return manifest


def exercise():
    build = runpy.run_path('system-updater/build.py')
    harness = runpy.run_path('tests/system_updates/product_rehearsal.py')
    # The slot is fixed. Product checks use the candidate's actual path inventory.
    slots = SimpleNamespace(active=lambda: Path('build/new/system-updater').resolve())
    for resolution, variant in [('1920x1080', 'root'), ('1280x720', 'root-720p')]:
        stage = Path('build') / variant
        stage.mkdir()
        old, new = stage / 'prior', stage / 'candidate'
        first, last = [stage_product(build, Path('build') / folder, out, tag, resolution)
                       for folder, out, tag in [('old', old, sys.argv[2]), ('new', new, sys.argv[3])]]
        key = subprocess.check_output(['node', '-e', SIGN, str(stage), resolution],
                                      input=json.dumps(last).encode(), timeout=30).decode()
        result = harness['exercise'](stage, stage, key, variant, first, last, old, new, slots)
        print(json.dumps(dict(result, test_signature=True, tv_verified=False, release_acceptance=False,
                              prior=first['release'], candidate=last['release'],
                              hashes={x['name']: x['sha256'] for x in last['components']})))


def main():
    from homebrew.transition.desktop import prepare
    from homebrew.transition.root import isolated, run_tree
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ('prior', 'candidate'):
        parser.add_argument('--' + side, nargs=3, metavar=('CLI', 'SHA256', 'TAG'), required=True)
    args = parser.parse_args()
    with isolated() as tree:
        prepare(tree)
        for (cli, digest, _), folder in [(args.prior, 'old'), (args.candidate, 'new')]:
            extract(Path(cli), digest, tree / 'build' / folder)
        run_tree(tree, 'tests/system_updates/desktop_rehearsal.py', '--exercise', args.prior[2], args.candidate[2])


if __name__ == '__main__':
    if sys.argv[1:2] == ['--exercise']:
        exercise()
    else:
        main()
